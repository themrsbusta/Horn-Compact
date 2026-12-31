"""Bounded desktop SVG probe against the exact OS256/OS239 inputs."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
STAGE = Path("G:/Horn-Compact/HC-OS256-SVG-247-MAIN.tempd")
GODOT = Path("G:/Horn-Compact/Toolchain-Godot-3.6/Godot_v3.6-stable_win64.exe")
GODOT_SHA = "aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97"
SSH = "C:/Windows/System32/OpenSSH/ssh.exe"
REMOTE = r'''
import base64,hashlib,io,json,zipfile
from pathlib import Path
base=Path('/home/busta/armazenamento/HD-NTFS/Horn-Compact')
sha=lambda b:hashlib.sha256(b).hexdigest()
def pinned(name,expected):
 b=(base/name).read_bytes()
 if sha(b)!=expected: raise ValueError('archive mismatch: '+name)
 return zipfile.ZipFile(io.BytesIO(b))
out={}
with pinned('HC-GC-ART-INPUTS-256-5a5b88b3a6e85f5a-88b34c46.zip','5a5b88b3a6e85f5a7f1b575362a8b48fe7c0f7e4f0b471604be3d9504fcb49e7') as z:
 m=json.loads(z.read('docs/hc-art-inputs-256.json'))['files']
 for key,name in {'color':'docs/agents/gc-c-231-lean-runtime/fixture/assets/color.svg','badge':'benchmarks/mahjong36/sprite25d/assets/badge.svg','floor':'benchmarks/mahjong36/sprite25d/assets/floor.svg'}.items():
  b=z.read(name)
  if sha(b)!=m[name]['sha256'] or len(b)!=m[name]['bytes']: raise ValueError(name)
  out[key]={'path':name,'sha256':sha(b),'base64':base64.b64encode(b).decode()}
with pinned('HC-GC-MEDIA-PROBE-APK-239-37e5a063494676b7-8435d3ad.zip','37e5a063494676b77631697ce384b7b806b1aed0a618cb90870b6cb33adbb4cf') as z:
 for apk,h in {'os196.apk':'cde90b7f6ed91d4a04fe7626e94bf3805fd57a085bf02e7e4b6c01531dc469a3','os220.apk':'312c1bcbe7077cfb066df8289a297d83a330179828339c517f27d9a613594d02'}.items():
  n,=[n for n in z.namelist() if n.rsplit('/',1)[-1]==apk]
  b=z.read(n)
  if sha(b)!=h: raise ValueError(apk)
  with zipfile.ZipFile(io.BytesIO(b)) as a:
   n,=[n for n in a.namelist() if '/color.svg-' in n and n.endswith('.stex')]
   t=a.read(n)
   if sha(t)!='5aff37c91a802f03bd8609b14a361f88da6fcaf7d9944e2c732fce87f061f640' or t[:4]!=b'GDST' or t[28:32]!=b'PNG ': raise ValueError('texture')
   p=t[t.index(b'\x89PNG\r\n\x1a\n'):]
   out[apk]={'path':n,'sha256':sha(t),'base64':base64.b64encode(p).decode()}
print(json.dumps(out))
'''
CONFIG = '''config_version=4
[application]
config/name="HC OS256 SVG probe"
[logging]
file_logging/enable_file_logging=false
file_logging/enable_file_logging.pc=false
[rendering]
quality/driver/driver_name="GLES2"
'''

def sha(b):
    return hashlib.sha256(b).hexdigest()

def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def main():
    if sha(GODOT.read_bytes()) != GODOT_SHA:
        raise ValueError("Godot executable identity changed")
    proc = subprocess.run([SSH, "-o", "BatchMode=yes", "busta@192.168.0.17", "python3 -"],
                          input=REMOTE.encode(), capture_output=True, timeout=40, check=True,
                          creationflags=subprocess.CREATE_NO_WINDOW)
    data = json.loads(proc.stdout)
    inputs = ["project.godot", "probe.gd", "color.svg", "badge.svg", "floor.svg", "cleanup.yaml"]
    outputs = [n + suffix for n in ("color", "badge", "floor") for suffix in (".rgba", ".fixed.rgba")]
    files = inputs + outputs
    if STAGE.exists():
        present = {p.name for p in STAGE.iterdir()}
        if not set(inputs).issubset(present) or not present.issubset(set(files)):
            raise ValueError("Stage contains unexpected entries")
        for name in ("color", "badge", "floor"):
            if (STAGE / (name + ".svg")).read_bytes() != base64.b64decode(data[name]["base64"]):
                raise ValueError("Stage source mismatch")
    else:
        STAGE.mkdir()
    # Inventory is explicit. The stage is removed only through CleanUp Express.
    (STAGE / "cleanup.yaml").write_text(
        "project: Horn Compact\ntask: OS256-SVG-247\npaths:\n" +
        "".join("  - " + json.dumps(str(STAGE / n)) + "\n" for n in files) +
        "  - " + json.dumps(str(STAGE)) + "\n", encoding="utf-8")
    (STAGE / "project.godot").write_text(CONFIG, encoding="utf-8")
    (STAGE / "probe.gd").write_bytes((ROOT / "probe.gd").read_bytes())
    for name in ("color", "badge", "floor"):
        (STAGE / (name + ".svg")).write_bytes(base64.b64decode(data[name]["base64"]))
    args = [str(GODOT), "--no-window", "--disable-render-loop", "--audio-driver", "Dummy",
            "--video-driver", "GLES2", "--path", str(STAGE), "--script", "res://probe.gd", "--quit"]
    run = subprocess.run(args, capture_output=True, timeout=45, creationflags=subprocess.CREATE_NO_WINDOW)
    lines = run.stdout.decode("utf-8", "replace").splitlines()
    rows = [json.loads(l.split("HC_SVG_RESULT ", 1)[1]) for l in lines if "HC_SVG_RESULT " in l]
    if run.returncode or len(rows) != 3 or b"SCRIPT ERROR" in run.stderr:
        raise RuntimeError("Godot failed: " + str(run.returncode) + " " +
                           run.stderr.decode("utf-8", "replace")[:1500])
    report = {"format": "hc-os256-svg/1", "godot_sha256": GODOT_SHA,
              "mode": "Godot 3.6 desktop Image.load, GLES2, no window",
              "sources": {n: {k:v for k,v in d.items() if k != "base64"} for n,d in data.items()},
              "renders": {}, "limits": ["Sem Android, medição de RAM/CPU/GPU ou teste em jogo.",
              "badge e floor não possuem correspondência STEX verificada na OS239."]}
    rendered = {}
    for row in rows:
        name = row["name"]
        if row["error"] != 0:
            report["renders"][name] = {"error": row["error"]}
            continue
        size = (row["width"], row["height"])
        raw = (STAGE / (name + ".rgba")).read_bytes()
        fixed = (STAGE / (name + ".fixed.rgba")).read_bytes()
        image = Image.frombytes("RGBA", size, raw)
        fixed_image = Image.frombytes("RGBA", size, fixed)
        rendered[name] = image
        alpha = image.getchannel("A").histogram()
        report["renders"][name] = {"size": size, "rgba_sha256": sha(raw),
                                   "rgba8_bytes": len(raw), "alpha_zero": alpha[0],
                                   "alpha_partial": sum(alpha[1:255]), "alpha_opaque": alpha[255],
                                   "fixed_rgba_sha256": sha(fixed), "fix_changes_bytes": sum(a!=b for a,b in zip(raw,fixed))}
        if name == "color":
            for apk in ("os196.apk", "os220.apk"):
                with Image.open(io.BytesIO(base64.b64decode(data[apk]["base64"]))) as src:
                    actual = src.convert("RGBA")
                if actual.size != size: raise ValueError("Imported SVG size mismatch")
                rendered[apk] = actual
                raw_actual = actual.tobytes()
                report["renders"][name][apk] = {
                    "different_pixels": sum(a != b for a,b in zip(image.getdata(), actual.getdata())),
                    "fixed_different_pixels": sum(a != b for a,b in zip(fixed_image.getdata(), actual.getdata())),
                    "mean_absolute_channel_error": sum(abs(a-b) for a,b in zip(raw,raw_actual))/len(raw),
                    "imported_rgba_sha256": sha(raw_actual)}
    dump(ROOT / "svg-comparison.json", report)
    if "color" in rendered:
        sheet = Image.new("RGB", (760, 540), "#242831")
        draw = ImageDraw.Draw(sheet)
        font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 16)
        for i, (key, title) in enumerate((("color","SVG original / Godot"),("os196.apk","STEX OS196"),("os220.apk","STEX OS220"))):
            if key not in rendered: continue
            im=rendered[key].resize((160,160), Image.Resampling.NEAREST)
            x=20+i*235
            draw.text((x,20),title,font=font,fill="white")
            sheet.paste(im,(x,50),im)
        draw.text((20,220),"SVGs sprite25d no Godot desktop · STEX correspondente não verificado",font=font,fill="white")
        for key, box, pos in (("badge",(96,64),(20,254)),("floor",(400,240),(170,254))):
            if key in rendered:
                im=rendered[key].resize(box, Image.Resampling.LANCZOS)
                sheet.paste(im,pos,im)
        draw.text((20,510),"Prévia reduzida do piso. Métricas e tamanhos em svg-comparison.json.",font=font,fill="white")
        sheet.save(ROOT / "svg-comparison.png")
    print(json.dumps(report["renders"], ensure_ascii=False))

if __name__ == "__main__":
    main()
