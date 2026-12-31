"""Prepare and run the isolated Godot GLES2 atlas-filter test."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
ENGINE = Path("G:/Horn-Compact/Toolchain-Godot-3.6/Godot_v3.6-stable_win64.exe")
ENGINE_SHA = "aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97"
GENERATOR = Path("G:/Horn-Compact/HC-2D-ATLAS-TRANSFORM-CLIP-INTEGRATION-MAIN-102/generate_atlas.py")
GENERATOR_SHA = "73921d1dfac8b709eaf3f00df2d13f2daef80aeb3d247aa360f0f9f860b554d7"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(stage):
    if stage.exists() or not stage.name.endswith(".tempd"):
        raise ValueError("A new .tempd directory is required")
    if sha(GENERATOR) != GENERATOR_SHA:
        raise ValueError("Atlas generator changed")
    spec = importlib.util.spec_from_file_location("hc102_generator", GENERATOR)
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    stage.mkdir(parents=True)
    project = stage / "project"
    project.mkdir()
    (stage / "atlas102.rgba").write_bytes(generator.atlas_rgba())
    (project / "project.godot").write_text(
        'config_version=4\n[application]\nconfig/name="HC216 Atlas Filter"\n'
        'run/main_scene="res://main.tscn"\n[rendering]\nquality/driver/driver_name="GLES2"\n',
        encoding="utf8")
    (project / "main.tscn").write_text(
        '[gd_scene load_steps=2 format=2]\n'
        '[ext_resource path="res://render.gd" type="Script" id=1]\n'
        '[node name="Main" type="Node"]\nscript = ExtResource( 1 )\n', encoding="utf8")
    (stage / "stage.json").write_text(json.dumps(
        dict(task="HC-ATLAS-FILTER-BLEED-216", owner="Panther", generator_sha256=GENERATOR_SHA,
             render_sha256=sha(ROOT/"render.gd"))), encoding="utf8")
    print("Stage prepared. Link render.gd with Colonel before running.")


def execute(stage, repeat=False):
    project = stage / "project"
    linked = project / "render.gd"
    receipt = json.loads((stage / "stage.json").read_text(encoding="utf8"))
    if receipt["owner"] != "Panther" or not linked.is_symlink() or sha(linked) != receipt["render_sha256"]:
        raise ValueError("Verified Colonel link required")
    if sha(ENGINE) != ENGINE_SHA or (stage / "capture").exists() or ((ROOT / "results").exists() and not repeat):
        raise ValueError("Pinned engine and new output required")
    env = dict(os.environ, HC216_OUTPUT=str(stage/"capture"), HC216_ATLAS=str(stage/"atlas102.rgba"))
    for key in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
        folder = stage / ("env-" + key.lower())
        folder.mkdir(exist_ok=True)
        env[key] = str(folder)
    cmd = [str(ENGINE), "--path", str(project), "--no-window", "--video-driver", "GLES2",
           "--audio-driver", "Dummy"]
    # The scene uses built-in resources and a script, so no editor import is needed.
    for label, extra in (("capture", []),):
        p = subprocess.run(cmd + extra, env=env, capture_output=True, timeout=300,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        log = p.stdout + p.stderr
        (stage / (label + ".log")).write_bytes(log)
        if p.returncode or b"SCRIPT ERROR:" in log or b"ERROR:" in log:
            raise RuntimeError(label + ": " + log[-1500:].decode(errors="replace"))
    if not (stage / "capture/capture.json").is_file():
        raise ValueError("Capture receipt absent")
    print("Capture complete:", stage / "capture")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--stage", type=Path, required=True)
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--repeat", action="store_true")
    a = p.parse_args()
    if a.prepare:
        prepare(a.stage.resolve())
    else:
        execute(a.stage.resolve(), a.repeat)
