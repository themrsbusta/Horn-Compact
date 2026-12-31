"""Optional DEX debug stripping for an Android build before APK signing."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from dex_info import parse

ROOT = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--work-dir", type=Path, required=True)
    p.add_argument("--enable", action="store_true")
    a = p.parse_args()
    work = a.work_dir.resolve()
    if not work.name.endswith(".tempd") or not work.is_dir():
        p.error("--work-dir must be an existing .tempd directory")
    if a.output.exists():
        p.error("Output must not exist")
    data = a.input.read_bytes()
    original = parse(data)
    if a.enable:
        tools = json.loads((ROOT / "toolchain.json").read_text(encoding="utf8"))
        paths = {}
        for key in ("java", "javac", "dexlib", "util", "baksmali", "guava", "failureaccess"):
            path = Path(tools[key]["path"])
            if sha(path.read_bytes()) != tools[key]["sha256"]:
                raise ValueError("Tool hash mismatch: " + key)
            paths[key] = path
        run = work / "dex-transform"
        run.mkdir(exist_ok=False)
        classes = run / "classes"; classes.mkdir()
        env = dict(os.environ, TEMP=str(run), TMP=str(run), TMPDIR=str(run))
        def execute(command):
            subprocess.run(list(map(str, command)), check=True, stdin=subprocess.DEVNULL,
                           timeout=240, env=env, capture_output=True)
        cp = os.pathsep.join(map(str, [classes] + [paths[k] for k in
                             ("dexlib", "util", "baksmali", "guava", "failureaccess")]))
        execute([paths["javac"], "-cp", cp, "-d", classes, ROOT / "StripDebug.java", ROOT / "CompareDex.java"])
        java = [paths["java"], "-Xmx1g", "-Djava.io.tmpdir=" + str(run), "-cp", cp]
        output = run / "stripped.dex"
        execute(java + ["StripDebug", a.input.resolve(), output])
        candidate = parse(output.read_bytes())
        if candidate["classes"] != original["classes"] or candidate["stats"]["debug_items"]:
            raise ValueError("Class contract or debug metadata mismatch")
        execute(java + ["CompareDex", a.input.resolve(), output])
        data = output.read_bytes()
    with a.output.open("xb") as f:
        f.write(data)
    print(json.dumps({"enabled": a.enable, "input_bytes": original["stats"]["bytes"],
                      "output_bytes": len(data), "sha256": sha(data)}))


if __name__ == "__main__":
    main()
