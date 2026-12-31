"""Inspect existing OS230 APKs in the private archive. No build or execution."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ARCHIVE = "/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-CANVAS-LEAN-APK-230-2d0b0b8867f97cb0-aeb65c4c.zip"
EXPECTED = {
    "os196.apk": "e9d962d8ecbfd32bcf7def82b376d1c7c7fd6a47198d5657bde3d60f8d004a37",
    "os220.apk": "9d2b47d16363060cef11c8b6682904ca0cfa460b4a6ef38f69ab9b7d5c6c0a8a",
}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def inspect():
    result = {"archive": ARCHIVE, "archive_sha256": digest(Path(ARCHIVE).read_bytes()), "apks": []}
    if result["archive_sha256"] != "2d0b0b8867f97cb023aa714fb50f7515fb64c9151ef6cfce22b6c16ef9331f04":
        raise ValueError("Arquivo privado alterado")
    with zipfile.ZipFile(ARCHIVE) as outer:
        for base, expected in EXPECTED.items():
            matches = [n for n in outer.namelist() if n.rsplit("/", 1)[-1] == base]
            if len(matches) != 1:
                raise ValueError("APK missing or ambiguous: " + base)
            data = outer.read(matches[0])
            if digest(data) != expected:
                raise ValueError("APK hash mismatch: " + base)
            with zipfile.ZipFile(io.BytesIO(data)) as apk:
                named, literals, textures = [], [], []
                for name in sorted(apk.namelist()):
                    if not name.startswith("assets/"):
                        continue
                    body = apk.read(name)
                    if any(x in name.lower() for x in ("bc1", "dxt", "s3tc", ".dds")):
                        named.append(name)
                    if any(x in body.upper() for x in (b"DXT1", b"BC1", b"S3TC", b"BC1_PROBE", b"BC1_FIXTURE")):
                        literals.append(name)
                    if name.endswith((".stex", ".dds", ".ctex")):
                        textures.append(dict(name=name, sha256=digest(body), header=body[:16].hex()))
                result["apks"].append(dict(name=base, sha256=expected, named_hits=named,
                                           literal_hits=literals, textures=textures))
    result["status"] = "blocked_no_identified_bc1_fixture"
    result["limits"] = [
        "A inspeção de nomes, literais e cabeçalhos não demonstra ausência de toda textura BC1.",
        "Nenhuma fixture BC1 dirigida foi identificada nos dois APKs.",
        "Sem execução, sem confirmação de extensão S3TC ou fallback no dispositivo.",
    ]
    return result

if __name__ == "__main__":
    if "--inspect" in sys.argv:
        print(json.dumps(inspect(), ensure_ascii=True))
    else:
        ssh = "C:/Windows/System32/OpenSSH/ssh.exe"
        p = subprocess.run([ssh, "-o", "BatchMode=yes", "busta@192.168.0.17",
                            "python3", "-", "--inspect"],
                           input=Path(__file__).read_bytes(), capture_output=True, check=True)
        print(json.dumps(json.loads(p.stdout), indent=2, ensure_ascii=False))
