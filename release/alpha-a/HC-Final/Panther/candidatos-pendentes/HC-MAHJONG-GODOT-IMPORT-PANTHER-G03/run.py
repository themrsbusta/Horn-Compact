"""Importa SVGs em Godot 3.6 e preserva os .stex reais. Nunca remove arquivos."""
import argparse
import hashlib
import io
import json
import os
import re
import runpy
import shutil
import struct
import subprocess
from pathlib import Path
from PIL import Image

ROOT=Path(__file__).resolve().parent
GODOT=ROOT.parent/"Toolchain-Godot-3.6"/"Godot_v3.6-stable_win64.exe"
B=ROOT.parent/"HC-MAHJONG-LOWRES-B327"/"fixture.py"
ASSETS=("tile","raio","fogo","vento")
SCALES=(("100",1),("075",.75),("050",.5))
STAGES=("work-01.tempd","work-02.tempd","work-03.tempd")

def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,text):
    with p.open("x",encoding="utf8",newline="\n") as f:f.write(text)


def manifest():
    paths=[]
    for name in STAGES:
        stage=ROOT/name
        if not stage.exists():continue
        children=sorted(stage.rglob("*"),key=lambda p:(-len(p.parts),str(p)))
        for p in children:
            if p.is_symlink() or getattr(p.lstat(),"st_file_attributes",0)&0x400:
                raise RuntimeError("Link inesperado no staging")
        paths.extend(p for p in children if p.is_file())
    for name in STAGES:
        stage=ROOT/name
        if stage.exists():
            dirs=sorted((p for p in stage.rglob("*") if p.is_dir()),key=lambda p:(-len(p.parts),str(p)))
            paths.extend(dirs);paths.append(stage)
    body="project: Horn Compact\ntask: HC-MAHJONG-GODOT-IMPORT-G03\nstatus: approved_staging_only\napproved_for_deletion:\n"
    body+="".join("  - "+json.dumps(p.as_posix(),ensure_ascii=False)+"\n" for p in paths) if paths else "  []\n"
    (ROOT/"cleanup.yaml").write_text(body,encoding="utf8")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--stage",required=True,choices=("work-02.tempd",))
    a=ap.parse_args()
    stage=ROOT/a.stage;out=ROOT/"results"/"run02"
    if stage.exists() or out.exists():ap.error("Staging e saída devem ser novos")
    with GODOT.open("rb") as f:
        digest=hashlib.file_digest(f,"sha256").hexdigest()
    if digest!="aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97":
        raise RuntimeError("Binário Godot diferente do verificado")
    inputs=runpy.run_path(str(B))["inputs"]()
    sources={n:inputs["benchmarks/mahjong36/"+("assets/" if n=="tile" else "effect_assets/")+n+".svg"] for n in ASSETS}
    stage.mkdir();out.mkdir(parents=True)
    env=os.environ.copy()
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    try:
        for key in ("APPDATA","LOCALAPPDATA","TEMP","TMP"):
            folder=stage/("env-"+key.lower());folder.mkdir()
            write(folder/".gdignore","")
            env[key]=str(folder)
        write(stage/"project.godot",'config_version=4\n[application]\nconfig/name="HC Import G03"\n[rendering]\nquality/driver/driver_name="GLES2"\n')
        for name in ASSETS:
            for tag,scale in SCALES:
                (stage/(name+"-"+tag+".svg")).write_bytes(sources[name])
        manifest()
        common=[str(GODOT),"--path",str(stage),"--no-window","--disable-render-loop","--audio-driver","Dummy","--video-driver","GLES2","--editor","--quit"]
        def run(label):
            try:
                p=subprocess.run(common,cwd=stage,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90,creationflags=flags)
            except subprocess.TimeoutExpired as e:
                write(out/(label+".log"),(e.stdout or b"").decode("utf8",errors="replace"))
                raise
            log=p.stdout.decode("utf8",errors="replace");write(out/(label+".log"),log)
            if p.returncode or "SCRIPT ERROR" in log or "ERROR:" in log:raise RuntimeError(label+" falhou")
            if "Godot Engine v3.6" not in log:raise RuntimeError("versão inesperada")
        run("import-initial")
        for name in ASSETS:
            for tag,scale in SCALES:
                p=stage/(name+"-"+tag+".svg.import")
                text,n=re.subn(r"(?m)^svg/scale=[^\r\n]+","svg/scale="+str(scale),p.read_text(encoding="utf8"))
                if n!=1:raise RuntimeError("svg/scale ausente")
                p.write_text(text,encoding="utf8")
                # Espaço final força a reimportação sem mudar os elementos SVG.
                (stage/(name+"-"+tag+".svg")).write_bytes(sources[name]+b"\n")
        run("import-scaled")
        from extract import extract
        extract(stage,out,sources)
    finally:manifest()
    print("12 texturas importadas e decodificadas dos .stex reais.")
if __name__=="__main__":main()
