"""Run the isolated Godot 3.6 sprite-atlas state probe."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "benchmarks/hc-sprite-atlas-138"
GODOT = ROOT / "deps/godot36-editor/Godot_v3.6-stable_win64.exe"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=ROOT / ".cleanup/HC-SPRITE-ATLAS-138/work")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/hc-sprite-atlas-138-desktop.json")
    args = parser.parse_args()
    work, output = args.work.resolve(), args.output.resolve()
    log = output.with_suffix(".log")
    manifest = work.parent / "cleanup.yaml"
    if not work.is_relative_to((ROOT / ".cleanup").resolve()) or work.parent == (ROOT / ".cleanup").resolve():
        raise ValueError("Work must be in a task directory under .cleanup")
    if any(p.exists() for p in (work, output, log, manifest)):
        raise FileExistsError("Preserving existing work and evidence")
    work.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text("schema_version: 1\nproject: Horn Compact\ntask: HC-SPRITE-ATLAS-138\n"
                        "entries:\n  - path: " + json.dumps(work.name) + "\n"
                        "    reason: Isolated Godot project and application data\n    state: pending\n", encoding="utf-8")
    shutil.copytree(SOURCE, work / "project")
    app = work / "appdata"
    app.mkdir()
    env = dict(os.environ, APPDATA=str(app), LOCALAPPDATA=str(app), XDG_DATA_HOME=str(app),
               XDG_CONFIG_HOME=str(app), XDG_CACHE_HOME=str(app))
    process = subprocess.run([str(GODOT), "--audio-driver", "Dummy", "--video-driver", "GLES2",
                              "--path", str(work / "project"), "--no-window"], capture_output=True,
                             timeout=60, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    raw = process.stdout + process.stderr
    output.parent.mkdir(parents=True, exist_ok=True)
    log.write_bytes(raw)
    lines = [line.split("HC138_RESULT ", 1)[1] for line in raw.decode("utf-8", "replace").splitlines()
             if "HC138_RESULT " in line]
    if len(lines) != 1:
        raise RuntimeError(raw.decode("utf-8", "replace")[-2000:])
    result = json.loads(lines[0])
    result.update({"exit_code": process.returncode, "godot_sha256": sha(GODOT),
                   "source_sha256": {p.name: sha(p) for p in sorted(SOURCE.iterdir()) if p.is_file()},
                   "scope": "desktop synthetic texture, sprite states and opacity queries; no Android"})
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"exit": process.returncode, "checks": len(result["checks"]), "failures": result["failures"]}))
    if process.returncode or b"SCRIPT ERROR:" in raw or b"ERROR:" in raw or result["failures"] or len(result["checks"]) != 10:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
