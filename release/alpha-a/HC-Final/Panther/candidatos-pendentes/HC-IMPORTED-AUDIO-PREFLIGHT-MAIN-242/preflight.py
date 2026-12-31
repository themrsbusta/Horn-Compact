"""Inspect local FFmpeg decoder capabilities without opening or creating audio."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

DECODERS = ("pcm_u8", "pcm_s16le", "pcm_s24le", "pcm_s32le",
            "pcm_f32le", "pcm_f64le", "vorbis", "opus")
DEMUXERS = ("wav", "ogg")

def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def run(exe, *args):
    p = subprocess.run([str(exe), "-hide_banner", *args], capture_output=True,
                       text=True, encoding="utf8", errors="replace", timeout=20)
    return p.returncode, (p.stdout + "\n" + p.stderr).strip()

def inspect(name, explicit):
    path = Path(explicit or shutil.which(name) or "")
    if not path.is_file():
        return {"available": False, "reason": "executable_not_found"}
    path = path.resolve(strict=True)
    code, version = run(path, "-version")
    result = dict(available=code == 0 and version.startswith(name + " version "),
                  path=str(path), bytes=path.stat().st_size,
                  sha256=file_sha(path), version_line=version.splitlines()[0] if version else "",
                  version_exit_code=code)
    if name == "ffmpeg" and result["available"]:
        caps = {}
        for kind, names in (("decoder", DECODERS), ("demuxer", DEMUXERS)):
            for item in names:
                rc, text = run(path, "-h", kind + "=" + item)
                pattern = r"(?im)^" + kind + r"\s+" + re.escape(item) + r"\s*\["
                caps[kind + ":" + item] = dict(declared=rc == 0 and bool(re.search(pattern, text)),
                    exit_code=rc, first_line=text.splitlines()[0] if text else "")
        result["capabilities"] = caps
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ffmpeg")
    p.add_argument("--ffprobe")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    result = dict(format="hc-audio-preflight/1", scope="capability_queries_only",
                  ffmpeg=inspect("ffmpeg", args.ffmpeg), ffprobe=inspect("ffprobe", args.ffprobe),
                  audio_decoded=False, audio_generated=False,
                  limits=["Declared support does not prove successful decoding of the source.",
                          "WAV bit depth and Ogg codec depend on the actual files.",
                          "OS231 and OS239 are required for the directed comparison."])
    raw = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf8", newline="\n") as f:
            f.write(raw)
    else:
        print(raw, end="")

if __name__ == "__main__":
    main()
