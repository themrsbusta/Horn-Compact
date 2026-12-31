"""Measure bounded Godot 3.6 SVG loads. Temporary files stay in .tempd."""
import base64
import argparse
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import statistics
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat, __version__ as PIL_VERSION

sys.dont_write_bytecode = True
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
STAGE=BASE/"HC-SVG-SCALE-BUDGET-277-MAIN.tempd"
GODOT=BASE/"Toolchain-Godot-3.6/Godot_v3.6-stable_win64.exe"
GODOT_SHA="aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97"
USERDIR=Path(os.environ["APPDATA"])/"Godot/app_userdata/HC OS277 SVG probe"
SSH="C:/Windows/System32/OpenSSH/ssh.exe"
REMOTE=r'''
import base64,hashlib,io,json,zipfile
from pathlib import Path
p=Path('/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-ART-INPUTS-256-5a5b88b3a6e85f5a-88b34c46.zip')
raw=p.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='5a5b88b3a6e85f5a7f1b575362a8b48fe7c0f7e4f0b471604be3d9504fcb49e7'
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 m=json.loads(z.read('docs/hc-art-inputs-256.json'))['files']
 out={}
 for k,n in {'color':'docs/agents/gc-c-231-lean-runtime/fixture/assets/color.svg','badge':'benchmarks/mahjong36/sprite25d/assets/badge.svg','floor':'benchmarks/mahjong36/sprite25d/assets/floor.svg'}.items():
  b=z.read(n);assert hashlib.sha256(b).hexdigest()==m[n]['sha256'] and len(b)==m[n]['bytes']
  out[k]={'path':n,'sha256':m[n]['sha256'],'data':base64.b64encode(b).decode()}
 print(json.dumps(out))
'''
CONFIG='''config_version=4
[application]
config/name="HC OS277 SVG probe"
[logging]
file_logging/enable_file_logging=false
file_logging/enable_file_logging.pc=false
[rendering]
quality/driver/driver_name="GLES2"
'''
FACTORS=(1,0.5,2)
SCALE_SEAL="82b08db1e92bf831123e92dff59371b6512282b57714fb619e77638f562c3e92"

def sha(b): return hashlib.sha256(b).hexdigest()
def dump(path,data): path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod
def verify_project(root,seal):
    sums=(root/"SHA256SUMS").read_bytes()
    if sha(sums)!=seal: raise ValueError("Selo divergente "+str(root))
    expected={}
    for line in sums.decode("utf8").splitlines():
        digest,name=line.split("  ",1)
        if Path(name).is_absolute() or ".." in Path(name).parts: raise ValueError("Caminho inválido")
        expected[name]=digest
    actual={p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.rglob("*")
            if p.is_file() and p.name!="SHA256SUMS" and not p.is_symlink()}
    if actual!=expected: raise ValueError("Inventário divergente "+str(root))
def sources():
    p=subprocess.run([SSH,"-o","BatchMode=yes","busta@192.168.0.17","python3 -B -"],
                     input=REMOTE.encode(),capture_output=True,check=True,timeout=45,
                     creationflags=subprocess.CREATE_NO_WINDOW)
    return json.loads(p.stdout)
def manifest():
    files=[STAGE/n for n in ("input.svg","render.rgba","probe.gd","project.godot","cleanup.yaml")]
    paths=[p for p in files if p.exists()]
    if USERDIR.exists():
        if USERDIR.is_symlink() or list(USERDIR.iterdir()): raise ValueError("Diretório Godot inesperado")
        paths.append(USERDIR)
    paths.append(STAGE)
    (STAGE/"cleanup.yaml").write_text("project: Horn Compact\ntask: OS277\npaths:\n"+
        "".join("  - "+json.dumps(str(p))+"\n" for p in paths),encoding="utf8")
def metrics(a,b):
    if a.size!=b.size: raise ValueError("Dimensões divergentes")
    d=ImageChops.difference(a,b)
    channels=d.split()
    mx=channels[0]
    for c in channels[1:]: mx=ImageChops.lighter(mx,c)
    hist=mx.histogram()
    return {"different_pixels":sum(hist[1:]),"over_3_pixels":sum(hist[4:]),
            "max_channel_error":max(i for i,n in enumerate(hist) if n),
            "mean_absolute_rgba":sum(ImageStat.Stat(d).mean)/4,
            "alpha_different_pixels":sum(channels[3].histogram()[1:])}
def png_bytes(im):
    f=io.BytesIO();im.save(f,format="PNG");return f.getvalue()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=ROOT,
                        help="Diretório novo para os resultados")
    out=parser.parse_args().output.resolve()
    if out==ROOT:
        if (out/"metrics.json").exists() or (out/"scales.png").exists():
            raise FileExistsError("Resultados existentes. Use --output com um diretório novo.")
    else:
        out.mkdir(parents=True,exist_ok=False)
    if sha(GODOT.read_bytes())!=GODOT_SHA: raise ValueError("Godot divergente")
    if STAGE.exists() or USERDIR.exists(): raise FileExistsError("Inspecione os caminhos de trabalho existentes")
    verify_project(BASE/"HC-SVG-PROCESS-MEASURE-PANTHER-B-277",
                   "6496c91860d6846e267efb9776364345ae44de274a92118be62ffd596549c6b0")
    verify_project(BASE/"HC-SVG-SCALE-PANTHER-C-277",SCALE_SEAL)
    src=sources()
    scaler=module(BASE/"HC-SVG-SCALE-PANTHER-C-277/scale.py","svg_scaler")
    meter=module(BASE/"HC-SVG-PROCESS-MEASURE-PANTHER-B-277/process_measure.py","process_meter")
    STAGE.mkdir()
    (STAGE/"project.godot").write_text(CONFIG,encoding="utf8")
    (STAGE/"probe.gd").write_bytes((ROOT/"probe.gd").read_bytes())
    manifest()
    rows=[]; thumbs=[]
    args=[str(GODOT),"--no-window","--disable-render-loop","--audio-driver","Dummy",
          "--video-driver","GLES2","--path",str(STAGE),"--script","res://probe.gd","--quit"]
    for name,entry in src.items():
        original=base64.b64decode(entry["data"])
        if sha(original)!=entry["sha256"]: raise ValueError("Fonte divergente")
        reference=None
        for factor in FACTORS:
            svg=original if factor==1 else scaler.scale_svg(original,factor)
            (STAGE/"input.svg").write_bytes(svg)
            manifest()
            stats,stdout,stderr=meter.run_measured(args,timeout=30)
            if stats["sha256"]!=GODOT_SHA or stats["timed_out"] or stats["returncode"]!=0 or any(
                s["truncated"] or not s["complete"] or s["error"] for s in stats["output"]):
                raise ValueError("Processo incompleto ou identidade divergente")
            if stats["sampled_peak_working_set_bytes"] is None or stats["cpu_seconds"] is None:
                raise ValueError("Memória ou CPU não medida")
            if isinstance(stdout,bytes): stdout=stdout.decode("utf8","replace")
            if isinstance(stderr,bytes): stderr=stderr.decode("utf8","replace")
            version=[line.strip() for line in stdout.splitlines() if "Godot Engine v3.6" in line]
            if len(version)!=1: raise ValueError("Versão Godot não identificada")
            marks=[line.split("HC277_RESULT ",1)[1] for line in stdout.splitlines() if "HC277_RESULT " in line]
            if len(marks)!=1 or "SCRIPT ERROR" in stderr: raise ValueError("Godot: "+stderr[:600])
            info=json.loads(marks[0])
            if info["error"]!=0: raise ValueError("Image.load falhou")
            size=(info["width"],info["height"])
            raw=(STAGE/"render.rgba").read_bytes()
            if len(raw)!=size[0]*size[1]*4: raise ValueError("Payload RGBA inválido")
            image=Image.frombytes("RGBA",size,raw)
            if reference is None: reference=image.copy()
            if size!=(round(reference.width*factor),round(reference.height*factor)):
                raise ValueError("Escala não corresponde à dimensão esperada")
            alpha=image.getchannel("A").histogram()
            resized=reference.resize(size,Image.Resampling.BILINEAR)
            neg=image.copy()
            pixel=neg.getpixel((0,0))
            neg.putpixel((0,0),(pixel[0]^128,pixel[1],pixel[2],pixel[3]^255))
            negative=metrics(image,neg)
            if negative["different_pixels"]!=1 or negative["alpha_different_pixels"]!=1:
                raise ValueError("Controle negativo não detectado")
            row={"asset":name,"factor":factor,"source_sha256":entry["sha256"],
                 "source_bytes":len(original),"scaled_svg_sha256":sha(svg),"scaled_svg_bytes":len(svg),
                 "size":list(size),"rgba8_bytes":len(raw),"rgba8_sha256":sha(raw),
                 "png_bytes_pillow":len(png_bytes(image)),"alpha_zero":alpha[0],
                 "alpha_partial":sum(alpha[1:255]),"alpha_opaque":alpha[255],
                 "godot_load_samples_us":info["load_samples_us"],
                 "godot_warm_median_us":statistics.median(info["load_samples_us"][1:]),
                 "godot_convert_us":info["convert_us"],
                 "godot_version":version[0],
                 "process":stats,"versus_bilinear_from_1x":metrics(image,resized),
                 "negative_control":negative}
            rows.append(row)
            thumb=image.copy();thumb.thumbnail((230,135),Image.Resampling.LANCZOS)
            thumbs.append((name,factor,thumb))
            manifest()
    sheet=Image.new("RGB",(770,540),"#242831")
    draw=ImageDraw.Draw(sheet);font=ImageFont.truetype("C:/Windows/Fonts/arial.ttf",16)
    for i,(name,factor,im) in enumerate(thumbs):
        x=15+(i%3)*250;y=12+(i//3)*175
        draw.text((x,y),f"{name}  {factor}x",font=font,fill="white")
        sheet.paste(im,(x,y+25),im)
    sheet.save(out/"scales.png")
    dump(out/"metrics.json",{"format":"hc-svg-scale-budget/1","godot_sha256":GODOT_SHA,
         "helper_seals":{"process":"6496c91860d6846e267efb9776364345ae44de274a92118be62ffd596549c6b0",
                         "scale":SCALE_SEAL},"command":args,
         "pillow":PIL_VERSION,"rows":rows,"limits":[
         "RSS é pico amostrado do processo inteiro, incluindo inicialização e driver.",
         "RGBA8 é payload lógico sem mipmaps, alocador ou residência GPU.",
         "Um processo por ponto com cinco cargas. Primeira carga separada da mediana das quatro seguintes. Tempos sujeitos a ruído e cache.",
         "Sem Android, energia, GPU ou fluidez medidos."]})
    manifest()
    print("Pontos medidos",len(rows))
if __name__=="__main__": main()
