"""Extrai e verifica as texturas Godot importadas, sem executar a engine."""
import argparse
import hashlib
import io
import json
import re
import runpy
import struct
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parent
ASSETS=("tile","raio","fogo","vento")
SCALES=(("100",1),("075",.75),("050",.5))

def sha(b):return hashlib.sha256(b).hexdigest()
def decode_stex(data):
    if len(data)<36:raise ValueError("stex curto")
    magic,w,cw,h,ch,flags,fmt,mips,n=struct.unpack_from("<4sHHHHIIII",data)
    if magic!=b"GDST" or cw or ch or mips!=1 or n!=len(data)-28:
        raise ValueError("cabeçalho stex não suportado")
    tag=data[28:32]
    if tag not in (b"WEBP",b"PNG "):raise ValueError("codec stex não suportado "+repr(tag))
    with Image.open(io.BytesIO(data[32:])) as im:
        im.load()
        if im.size!=(w,h):raise ValueError("dimensões do payload")
        return im.convert("RGBA"),dict(width=w,height=h,flags=flags,format=fmt,mips=mips,
                                       payload_bytes=n,codec=im.format)

def newbytes(p,data):
    with p.open("xb") as f:f.write(data)

def extract(stage,out,sources):
    import xml.etree.ElementTree as ET
    for name in ("stex","png"):
        folder=out/name
        if folder.exists() and any(folder.iterdir()):raise FileExistsError(folder)
        folder.mkdir(exist_ok=True)
    metadata={}
    for name in ASSETS:
        original=sources[name]
        dimensions=tuple(int(ET.fromstring(original).attrib[x]) for x in ("width","height"))
        for tag,scale in SCALES:
            key=name+"-"+tag
            staged=(stage/(key+".svg")).read_bytes()
            if staged!=original+b"\n":raise ValueError("fonte alterada "+key)
            text=(stage/(key+".svg.import")).read_text(encoding="utf8")
            m=re.search(r"(?m)^svg/scale=([^\r\n]+)",text)
            dest=re.search(r'(?m)^path="res://(\.import/[^"]+\.stex)"',text)
            if not m or float(m.group(1))!=scale or not dest:raise ValueError("metadados "+key)
            if 'importer="texture"' not in text or 'source_file="res://'+key+'.svg"' not in text:
                raise ValueError("contrato import "+key)
            data=(stage/dest.group(1)).read_bytes()
            im,header=decode_stex(data)
            if im.size!=tuple(round(v*scale) for v in dimensions):raise ValueError("escala não aplicada "+key)
            newbytes(out/"stex"/(key+".stex"),data)
            with (out/"png"/(key+".png")).open("xb") as f:im.save(f,format="PNG")
            metadata[key]=dict(scale=scale,original_sha256=sha(original),staged_sha256=sha(staged),
                stex_sha256=sha(data),header=header,import_config=text)
    newbytes(out/"import-metadata.json",(json.dumps(metadata,indent=2,ensure_ascii=False)+"\n").encode())
    return metadata

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--stage",choices=("work-02.tempd",),required=True)
    a=p.parse_args()
    B=ROOT.parent/"HC-MAHJONG-LOWRES-B327"/"fixture.py"
    inputs=runpy.run_path(str(B))["inputs"]()
    sources={n:inputs["benchmarks/mahjong36/"+("assets/" if n=="tile" else "effect_assets/")+n+".svg"] for n in ASSETS}
    extract(ROOT/a.stage,ROOT/"results"/"run02",sources)
    print("12 texturas importadas extraídas e verificadas.")
if __name__=="__main__":main()
