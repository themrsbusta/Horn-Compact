"""Compara a importação Godot real com Qt e redução de referência em CPU."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image,ImageDraw
from extract import decode_stex,sha,ASSETS,SCALES
ROOT=Path(__file__).resolve().parent
OUT=ROOT/"results"/"run02"
B=ROOT.parent/"HC-MAHJONG-LOWRES-B327"/"results"
IDENT=ROOT.parent/"HC-MAHJONG-LOWRES-REVIEW-PANTHER-327"/"source-identity.json"

def read(p):
    with Image.open(p) as im:return im.convert("RGBA")
def diff(a,b):
    if a.size!=b.size or a.mode!=b.mode:raise ValueError("imagens incompatíveis")
    x,y=a.tobytes(),b.tobytes()
    d=[abs(i-j) for i,j in zip(x,y)]
    return dict(pixels=sum(any(d[i:i+4]) for i in range(0,len(d),4)),
        max_rgba=[max(d[c::4]) for c in range(4)],mae_rgba=[sum(d[c::4])/(len(d)//4) for c in range(4)])
def composite(a,color):
    return Image.alpha_composite(Image.new("RGBA",a.size,color),a)
def geometry(a):
    alpha=a.getchannel("A")
    return dict(bbox=alpha.getbbox(),alpha_sum=sum(alpha.getdata()))
def verify():
    meta=json.loads((OUT/"import-metadata.json").read_text(encoding="utf8"))
    identity=json.loads(IDENT.read_text(encoding="utf8"))
    expected={n+"-"+t for n in ASSETS for t,_ in SCALES}
    if set(meta)!=expected:raise ValueError("inventário de metadados")
    sheet=Image.new("RGB",(1020,720),"#343a40");draw=ImageDraw.Draw(sheet)
    rows=[]
    for row,name in enumerate(ASSETS):
        base=read(OUT/"png"/(name+"-100.png"))
        for col,(tag,scale) in enumerate(SCALES):
            key=name+"-"+tag;m=meta[key]
            if m["scale"]!=scale or m["original_sha256"]!=identity[name]["sha256"]:
                raise ValueError("origem "+key)
            data=(OUT/"stex"/(key+".stex")).read_bytes()
            if sha(data)!=m["stex_sha256"]:raise ValueError("hash "+key)
            decoded,header=decode_stex(data)
            godot=read(OUT/"png"/(key+".png"))
            if decoded.tobytes()!=godot.tobytes() or decoded.size!=godot.size or header!=m["header"]:
                raise ValueError("decodificação "+key)
            size=tuple(round(x*scale) for x in base.size)
            if godot.size!=size:raise ValueError("escala "+key)
            qtag={"100":"1","075":"0.75","050":"0.5"}[tag]
            qt=read(B/(name+"-"+qtag+"-full.png"))
            smooth=base.resize(size,Image.Resampling.BILINEAR)
            bg={}
            for label,color in (("light","#f1ede2"),("dark","#182332")):
                bg[label]=diff(composite(godot,color),composite(qt,color))
            rows.append(dict(asset=name,scale=scale,size=list(size),rgba_bytes=size[0]*size[1]*4,
                godot_vs_qt=diff(godot,qt),godot_vs_smooth_base=diff(godot,smooth),
                composites_vs_qt=bg,godot_geometry=geometry(godot),qt_geometry=geometry(qt)))
            x=col*340;y=row*180
            draw.text((x+8,y+4),f"{name} {scale:g}x | Godot / Qt",fill="white")
            for j,im in enumerate((godot,qt)):
                bgim=Image.new("RGBA",im.size,"#f1ede2")
                ImageDraw.Draw(bgim).rectangle((0,im.height//2,im.width,im.height),fill="#182332")
                sheet.paste(Image.alpha_composite(bgim,im).convert("RGB"),(x+10+j*155,y+24))
    result=dict(format="hc-godot-svg-import/1",engine="Godot 3.6 official desktop",
        renderer_context="GLES2, AMD Radeon RX 6600, render loop disabled",
        source_note="SVG staged with one trailing newline to force reimport",
        rows=rows,limits=["Desktop importer only, no Android or in-game visual test.",
                          "No RAM, CPU or GPU performance benchmark.",
                          "Qt and Godot use different rasterizers."])
    return json.loads(json.dumps(result)),sheet

def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--write",action="store_true");g.add_argument("--verify",action="store_true")
    a=p.parse_args();result,sheet=verify()
    if a.write:
        with (OUT/"metrics.json").open("x",encoding="utf8") as f:json.dump(result,f,indent=2,ensure_ascii=False);f.write("\n")
        with (OUT/"comparison.png").open("xb") as f:sheet.save(f,format="PNG")
    else:
        if result!=json.loads((OUT/"metrics.json").read_text(encoding="utf8")):raise ValueError("métricas")
        if read(OUT/"comparison.png").tobytes()!=sheet.convert("RGBA").tobytes():raise ValueError("folha")
    print("12 importações verificadas.")
if __name__=="__main__":main()
