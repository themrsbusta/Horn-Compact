"""Importação Godot sem processamento opcional, para referência de raster."""
import argparse
import hashlib
import json
import os
import re
import runpy
import struct
import subprocess
from pathlib import Path
from PIL import Image
import run
from extract import sha, newbytes
ROOT=Path(__file__).resolve().parent
STAGE=ROOT/"work-03.tempd"
OUT=ROOT/"results/run02"

def unpack(data):
    if len(data)<20:raise ValueError("stex curto")
    magic,w,cw,h,ch,flags,fmt=struct.unpack_from("<4sHHHHII",data)
    if magic!=b"GDST" or cw or ch or fmt!=100663301 or flags!=4 or len(data)!=20+w*h*4:
        raise ValueError("stex não é RGBA8 bruto "+str((magic,w,h,fmt,len(data))))
    return Image.frombytes("RGBA",(w,h),data[20:]),dict(width=w,height=h,flags=flags,format=fmt)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--resume",action="store_true")
    args=ap.parse_args()
    if args.resume and not (STAGE/"project.godot").is_file():raise ValueError("staging próprio ausente")
    if (STAGE.exists() and not args.resume) or any((OUT/n).exists() for n in ("native","native-stex","native-metadata.json","native-import.log")):
        raise FileExistsError("staging ou saída nativos já existem")
    with run.GODOT.open("rb") as f:pin=hashlib.file_digest(f,"sha256").hexdigest()
    if pin!="aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97":raise ValueError("Godot diferente")
    inputs=runpy.run_path(str(run.B))["inputs"]()
    sources={n:inputs["benchmarks/mahjong36/"+("assets/" if n=="tile" else "effect_assets/")+n+".svg"] for n in run.ASSETS}
    metadata=json.loads((OUT/"import-metadata.json").read_text(encoding="utf8"))
    STAGE.mkdir(exist_ok=args.resume)
    env=os.environ.copy()
    try:
        for key in ("APPDATA","LOCALAPPDATA","TEMP","TMP"):
            folder=STAGE/("env-"+key.lower());folder.mkdir(exist_ok=args.resume)
            (folder/".gdignore").write_text("",encoding="utf8");env[key]=str(folder)
        (STAGE/"project.godot").write_text('config_version=4\n[application]\nconfig/name="HC Native Raster G03"\n[rendering]\nquality/driver/driver_name="GLES2"\n',encoding="utf8")
        for n in run.ASSETS:
            for tag,scale in run.SCALES:
                key=n+"-"+tag
                if sha(sources[n])!=metadata[key]["original_sha256"]:raise ValueError("origem "+key)
                (STAGE/(key+".svg")).write_bytes(sources[n]+b"\n")
                cfg=metadata[key]["import_config"]
                for opt,val in (("compress/mode","3"),("process/fix_alpha_border","false"),("detect_3d","false")):
                    cfg,count=re.subn(r"(?m)^"+re.escape(opt)+r"=[^\r\n]+",opt+"="+val,cfg)
                    if count!=1:raise ValueError("opção "+opt)
                (STAGE/(key+".svg.import")).write_text(cfg,encoding="utf8")
        run.manifest()
        cmd=[str(run.GODOT),"--path",str(STAGE),"--no-window","--disable-render-loop","--audio-driver","Dummy","--video-driver","GLES2","--editor","--quit"]
        try:
            p=subprocess.run(cmd,cwd=STAGE,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except subprocess.TimeoutExpired as e:
            newbytes(OUT/"native-import.log",e.stdout or b"");raise
        log=p.stdout.decode("utf8",errors="replace")
        newbytes(OUT/"native-import.log",log.encode())
        if p.returncode or "Godot Engine v3.6" not in log or "ERROR:" in log:raise RuntimeError("importação nativa falhou")
        for d in ("native","native-stex"):(OUT/d).mkdir()
        result={}
        for n in run.ASSETS:
            for tag,scale in run.SCALES:
                key=n+"-"+tag
                cfg=(STAGE/(key+".svg.import")).read_text(encoding="utf8")
                for opt in ("compress/mode=3","process/fix_alpha_border=false","detect_3d=false"):
                    if opt not in cfg:raise ValueError("configuração "+key+" "+opt)
                dest=re.search(r'(?m)^path="res://(\.import/[^"]+\.stex)"',cfg)
                if not dest:raise ValueError("remap "+key)
                data=(STAGE/dest.group(1)).read_bytes()
                im,header=unpack(data)
                expected=metadata[key]["header"]
                if im.size!=(expected["width"],expected["height"]):raise ValueError("dimensão "+key)
                newbytes(OUT/"native-stex"/(key+".stex"),data)
                with (OUT/"native"/(key+".png")).open("xb") as f:im.save(f,format="PNG")
                result[key]=dict(scale=scale,source_sha256=sha(sources[n]+b"\n"),stex_sha256=sha(data),header=header,import_config=cfg)
        newbytes(OUT/"native-metadata.json",(json.dumps(result,indent=2,ensure_ascii=False)+"\n").encode())
    finally:run.manifest()
    print("12 rasters nativos sem correção de bordas extraídos.")
if __name__=="__main__":main()
