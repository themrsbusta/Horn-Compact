"""Validate the owned OS233 temporary inventory and queue it for CleanUp Express."""
import hashlib
import json
import os
from pathlib import Path
import stat
import psutil

ROOT = Path(__file__).resolve().parent
STAGE = ROOT.parent / "HC-HQ2X-VISUAL-233-RUN-PANTHER.tempd"
TOOLS = Path("C:/Users/Busta/Documents/ChatGPT/PC Local - RyzenNavi/CleanUp-Express")

def main():
    plan = json.loads((ROOT / "cleanup-plan.json").read_text(encoding="utf8"))
    manifest = STAGE / "cleanup.yaml"
    assert manifest.read_bytes() == (ROOT / "cleanup-plan.json").read_bytes()
    assert json.loads((STAGE / "stage.json").read_text())["owner"] == "Panther"
    expected = {Path(e["path"]): e["sha256"] for e in plan["files"]}
    dirs = [Path(p) for p in plan["directories"]]
    assert dirs == [STAGE / "assets", STAGE]
    assert all(p.is_relative_to(STAGE) for p in expected)
    actual_files, actual_dirs = set(), set()
    for p in [STAGE, *STAGE.rglob("*")]:
        s = p.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
            raise ValueError("Link inesperado: " + str(p))
        if stat.S_ISDIR(s.st_mode):
            actual_dirs.add(p)
        elif stat.S_ISREG(s.st_mode):
            actual_files.add(p)
        else:
            raise ValueError("Entrada inesperada: " + str(p))
    assert actual_files == set(expected) | {manifest} and actual_dirs == set(dirs)
    for p, h in expected.items():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == h, str(p)
    ignore = {os.getpid(), *(p.pid for p in psutil.Process().parents())}
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        if p.pid in ignore:
            continue
        try:
            if (p.info["name"] or "").lower() == "cleanupexpress.exe":
                raise RuntimeError("CleanUp Express em execução")
            cmd = " ".join(p.info["cmdline"] or []).replace("/", "\\").lower()
            if str(STAGE).lower() in cmd:
                raise RuntimeError("Temporário em uso por PID " + str(p.pid))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    exe = TOOLS / json.loads((TOOLS / "companion_config.json").read_text(encoding="utf8"))["app_path"]
    assert exe.is_file()
    queue = exe.parent / "lista.txt"
    assert not queue.exists() or not queue.read_text(encoding="utf8").strip()
    paths = [str(p) for p in sorted(expected)] + [str(manifest)] + [str(p) for p in dirs]
    queue.write_text("\n".join(paths) + "\n", encoding="utf8")
    print("Queued", len(paths), "approved paths")

if __name__ == "__main__":
    main()
