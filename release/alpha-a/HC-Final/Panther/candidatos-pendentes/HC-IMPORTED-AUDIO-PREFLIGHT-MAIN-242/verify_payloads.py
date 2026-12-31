"""Verify OS239 payloads and compare existing audio in memory. No audio files are written."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import wave
import zipfile

ARCHIVE = "/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-MEDIA-PROBE-APK-239-37e5a063494676b7-8435d3ad.zip"
ARCHIVE_SHA = "37e5a063494676b77631697ce384b7b806b1aed0a618cb90870b6cb33adbb4cf"
APK_SHA = {
    "os196.apk": "cde90b7f6ed91d4a04fe7626e94bf3805fd57a085bf02e7e4b6c01531dc469a3",
    "os220.apk": "312c1bcbe7077cfb066df8289a297d83a330179828339c517f27d9a613594d02",
}
WAV_SOURCE = "083296c435755912c84667e3acc2191f821c68e3b8114e861e9642dc307d2b35"
OGG_SOURCE = "589ccc4462aff78e056b0db5152f07cb4614699493451b70df5abf9a84ff3444"
SAMPLE_SHA = "5f21e659f5c7eee4c91092c964b10b72614b16d7bab54f4d4bf9e3918cd26f8b"
OGGSTR_SHA = "e1df9c3362aea6e9ad698d5c28119823a1f19f9fe4163242d53e720d382e9596"
FFMPEG = Path("C:/Python311/Scripts/ffmpeg.exe")
FFPROBE = Path("C:/Python311/Scripts/ffprobe.exe")
FFMPEG_SHA = "ed8f66cb877087a96f5bbb40a2944f0e764f2ad8870d5cb647360d912e62bc07"
FFPROBE_SHA = "df0199f606faa88e9ad192732a7c3987acfb647663534c297772e17730611a08"
REFERENCE = Path("G:/Horn-Compact/HC-CODEC-ROUNDTRIP-PANTHER-36/samples/reference.pcm")
REFERENCE_SHA = "e702c03e6652b1e11073569aeea5408a0519268da42554fb591070772a0971ad"
REMOTE_SAMPLES = Path("/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-CODEC-ROUNDTRIP-PANTHER-36-a71f/samples")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def remote():
    archive = Path(ARCHIVE).read_bytes()
    if sha(archive) != ARCHIVE_SHA:
        raise ValueError("Archive hash mismatch")
    reference = (REMOTE_SAMPLES / "reference.pcm").read_bytes()
    source_ogg = (REMOTE_SAMPLES / "audio.ogg").read_bytes()
    source_manifest = json.loads((REMOTE_SAMPLES / "manifest.json").read_text(encoding="utf8"))
    if (sha(reference) != REFERENCE_SHA or sha(source_ogg) != OGG_SOURCE or
            source_manifest["sha256"]["reference.pcm"] != REFERENCE_SHA or
            source_manifest["sha256"]["audio.ogg"] != OGG_SOURCE):
        raise ValueError("Original Ogg PCM reference mismatch")
    rows, payloads = [], []
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        manifest_name, = [n for n in z.namelist() if n.endswith("/verification-v3.json")]
        report = json.loads(z.read(manifest_name))
        if (report["resources"]["wav"]["source_sha256"] != WAV_SOURCE or
                report["resources"]["ogg"]["source_sha256"] != OGG_SOURCE):
            raise ValueError("Source hashes disagree with OS239 verification")
        for apk, expected in APK_SHA.items():
            matches = [n for n in z.namelist() if n.rsplit("/", 1)[-1] == apk]
            if len(matches) != 1:
                raise ValueError("Ambiguous APK")
            data = z.read(matches[0])
            if sha(data) != expected:
                raise ValueError("APK hash mismatch")
            with zipfile.ZipFile(io.BytesIO(data)) as a:
                names = a.namelist()
                sample_name, = [n for n in names if n.endswith(".sample") and "/tone.wav-" in n]
                oggstr_name, = [n for n in names if n.endswith(".oggstr") and "/tone.ogg-" in n]
                sample = a.read(sample_name)
                oggstr = a.read(oggstr_name)
                ogg = a.read("assets/raw/tone-ogg.bin")
                if (sha(sample), sha(oggstr), sha(ogg)) != (SAMPLE_SHA, OGGSTR_SHA, OGG_SOURCE):
                    raise ValueError("Audio resource hash mismatch")
                # This parser is deliberately restricted to the exact pinned RSRC resource.
                if (sample[:4] != b"RSRC" or struct.unpack_from("<4I", sample, 309) != (3, 2, 31, 44100)
                        or struct.unpack_from("<6I", sample, 44425) != (3, 3, 1, 7, 3, 22050)
                        or sample[-4:] != b"RSRC"):
                    raise ValueError("Unexpected AudioStreamSample layout")
                pcm = sample[325:44425]
                wav = io.BytesIO()
                with wave.open(wav, "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(22050)
                    w.writeframes(pcm)
                if sha(wav.getvalue()) != WAV_SOURCE:
                    raise ValueError("Canonical WAV does not match recorded source hash")
                offset = oggstr.find(ogg)
                if offset < 0 or oggstr.count(ogg) != 1:
                    raise ValueError("Original Ogg not uniquely embedded")
                rows.append(dict(apk=apk, apk_sha256=expected, sample_member=sample_name,
                                 sample_sha256=sha(sample), pcm_sha256=sha(pcm),
                                 reconstructed_wav_sha256=sha(wav.getvalue()),
                                 oggstr_member=oggstr_name, oggstr_sha256=sha(oggstr),
                                 embedded_ogg_offset=offset, ogg_sha256=sha(ogg)))
                payloads.append((pcm, ogg, oggstr[offset:offset+len(ogg)]))
    if payloads[0] != payloads[1]:
        raise ValueError("Control and candidate audio differ")
    return dict(rows=rows, pcm=base64.b64encode(payloads[0][0]).decode("ascii"),
                reference_pcm=base64.b64encode(reference).decode("ascii"),
                ogg=base64.b64encode(payloads[0][1]).decode("ascii"),
                imported_ogg=base64.b64encode(payloads[0][2]).decode("ascii"))

def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()

def metrics(reference, decoded, rate):
    import numpy as np
    x = np.asarray(reference, dtype=np.float64)
    y = np.asarray(decoded, dtype=np.float64)
    if not len(x) or not len(y) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Empty or nonfinite PCM")
    n = len(x) + len(y) - 1
    size = 1 << (n - 1).bit_length()
    cross = np.fft.irfft(np.fft.rfft(y, size) * np.conj(np.fft.rfft(x, size)), size)
    ex = np.concatenate(([0.0], np.cumsum(x*x)))
    ey = np.concatenate(([0.0], np.cumsum(y*y)))
    limit = min(2048, len(x)-1, len(y)-1)
    candidates = []
    for lag in range(-limit, limit+1):
        lo, hi = max(0, -lag), min(len(x), len(y)-lag)
        energy = (ex[hi]-ex[lo]) * (ey[hi+lag]-ey[lo+lag])
        if energy > 0:
            candidates.append((float(cross[lag % size] / np.sqrt(energy)), lag))
    lag = max(candidates)[1]
    best_correlation = max(candidates)[0]
    def dominant_frequency(v):
        spectrum = np.abs(np.fft.rfft(v * np.hanning(len(v))))
        return float(np.argmax(spectrum) * rate / len(v))
    def overlap(lag):
        lo, hi = max(0, -lag), min(len(x), len(y)-lag)
        a, b = x[lo:hi], y[lo+lag:hi+lag]
        err = b-a
        rms = float(np.sqrt(np.mean(err*err)))
        signal = float(np.sqrt(np.mean(a*a)))
        return dict(frames=len(a), reference_start=lo, decoded_start=lo+lag,
                    rms_error=rms, mean_absolute_error=float(np.mean(np.abs(err))),
                    max_absolute_error=float(np.max(np.abs(err))),
                    snr_db=None if rms == 0 or signal == 0 else float(20*np.log10(signal/rms)))
    return dict(reference_frames=len(x), decoded_frames=len(y),
                reference_peak=float(np.max(np.abs(x))), decoded_peak=float(np.max(np.abs(y))),
                reference_rms=float(np.sqrt(np.mean(x*x))), decoded_rms=float(np.sqrt(np.mean(y*y))),
                reference_dominant_hz=dominant_frequency(x), decoded_dominant_hz=dominant_frequency(y),
                reference_at_full_scale=int(np.count_nonzero((x <= -1) | (x >= 32767/32768))),
                decoded_at_or_beyond_full_scale=int(np.count_nonzero(np.abs(y) >= 1)),
                lag_search_frames=limit, best_lag_frames=lag,
                best_lag_correlation=best_correlation, lag_at_search_boundary=abs(lag) == limit,
                zero_lag_correlation=float(np.dot(x[:min(len(x),len(y))], y[:min(len(x),len(y))]) /
                    np.sqrt(np.dot(x[:min(len(x),len(y))], x[:min(len(x),len(y))]) *
                            np.dot(y[:min(len(x),len(y))], y[:min(len(x),len(y))]))),
                lag_definition="decoded[j + lag] compared with reference[j]",
                zero_lag=overlap(0), best_lag=overlap(lag))

def local():
    import numpy as np
    if file_sha(FFMPEG) != FFMPEG_SHA or file_sha(FFPROBE) != FFPROBE_SHA:
        raise ValueError("Decoder executable hash changed")
    cmd = ["C:/Windows/System32/OpenSSH/ssh.exe", "-o", "BatchMode=yes",
           "busta@192.168.0.17", "python3", "-", "--remote"]
    p = subprocess.run(cmd, input=Path(__file__).read_bytes(), capture_output=True,
                       check=True, timeout=60)
    payload = json.loads(p.stdout)
    pcm = base64.b64decode(payload["pcm"], validate=True)
    ogg = base64.b64decode(payload["ogg"], validate=True)
    imported_ogg = base64.b64decode(payload["imported_ogg"], validate=True)
    if sha(ogg) != OGG_SOURCE or imported_ogg != ogg or sha(pcm) != payload["rows"][0]["pcm_sha256"]:
        raise ValueError("Stream integrity failure")
    p = subprocess.run([str(FFPROBE), "-v", "error", "-show_entries",
                        "stream=codec_name,sample_rate,channels,duration:format=format_name,duration",
                        "-of", "json", "-i", "pipe:0"], input=ogg, capture_output=True,
                       check=True, timeout=30)
    probe = json.loads(p.stdout)
    stream, = probe["streams"]
    def decode(data):
        p = subprocess.run([str(FFMPEG), "-v", "error", "-nostdin", "-i", "pipe:0",
                            "-map", "0:a:0", "-c:a", "pcm_f64le", "-f", "f64le", "pipe:1"],
                           input=data, capture_output=True, check=True, timeout=30)
        if p.stderr or len(p.stdout) % 8 or not p.stdout:
            raise ValueError("Decoder reported an error or invalid PCM")
        return p.stdout
    original_pcm = decode(ogg)
    imported_pcm = decode(imported_ogg)
    if original_pcm != imported_pcm:
        raise ValueError("Decoded Ogg differs from the original Ogg reference")
    if int(stream["sample_rate"]) != 22050 or int(stream["channels"]) != 1:
        raise ValueError("Reference and decoded sample rate/channel mismatch")
    source_pcm = base64.b64decode(payload["reference_pcm"], validate=True)
    if sha(source_pcm) != REFERENCE_SHA:
        raise ValueError("Original Ogg PCM reference mismatch")
    if REFERENCE.exists() and REFERENCE.read_bytes() != source_pcm:
        raise ValueError("Local and archived PCM references differ")
    x = np.frombuffer(source_pcm, dtype="<i2").astype(np.float64) / 32768
    y = np.frombuffer(imported_pcm, dtype="<f8")
    result = dict(format="hc-audio-payload-comparison/1", archive_sha256=ARCHIVE_SHA,
                  resources=payload["rows"], ffmpeg_sha256=FFMPEG_SHA, ffprobe_sha256=FFPROBE_SHA,
                  ogg_reference_path=(REMOTE_SAMPLES / "reference.pcm").as_posix(),
                  ffprobe=probe, wav_reference_comparison=dict(rate=22050, channels=1, bits=16,
                      frames=len(pcm)//2, seconds=len(pcm)/2/22050,
                      source_wav_sha256=WAV_SOURCE, canonical_wav_hash_equal=True),
                  decoded=dict(rate=22050, channels=1, frames=len(y), seconds=len(y)/22050,
                               float64_sha256=sha(imported_pcm)),
                  ogg_reference_comparison=dict(encoded_bytes_equal=True,
                      decoded_pcm_bytes_equal=True, decoded_pcm_sha256=sha(original_pcm),
                      decoded_differing_samples=0, original_pcm_sha256=REFERENCE_SHA,
                      original_pcm_metrics=metrics(x, y, 22050)),
                  limits=["Comparação de payloads, sem execução Android.",
                          "O WAV canônico em memória coincide com o hash original registrado.",
                          "O Ogg original está incorporado byte a byte no recurso importado.",
                          "WAV e Ogg usam referências de origem distintas.",
                          "Diferenças de codec com perdas e atraso não demonstram regressão por si só.",
                          "Nenhum arquivo de áudio foi gravado."])
    return result

if __name__ == "__main__":
    if "--remote" in sys.argv:
        print(json.dumps(remote(), separators=(",", ":")))
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("--output", type=Path)
        args = parser.parse_args()
        raw = json.dumps(local(), indent=2, ensure_ascii=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf8", newline="\n") as f:
                f.write(raw)
        else:
            print(raw, end="")
