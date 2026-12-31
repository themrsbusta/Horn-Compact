"""Verifica o raster nativo sem processamento opcional contra as outras rotas."""
import argparse
import json
from pathlib import Path
from PIL import Image,ImageDraw
from run_native import unpack
from extract import sha,ASSETS,SCALES
from analyze import read,diff,composite,B,OUT,ROOT

def calculate():
    meta=json.loads((OUT/"native-metadata.json").read_text(encoding="utf8"))
    imported_meta=json.loads((OUT/"import-metadata.json").read_text(encoding="utf8"))
    if set(meta)!={n+"-"+t for n in ASSETS for t,_ in SCALES}:raise ValueError("inventário")
    rows=[];sheet=Image.new("RGB",(1050,720),"#343a40");draw=ImageDraw.Draw(sheet)
    for row,n in enumerate(ASSETS):
        for col,(tag,scale) in enumerate(SCALES):
            key=n+"-"+tag;m=meta[key];mi=imported_meta[key]
            if m["scale"]!=scale or m["source_sha256"]!=mi["staged_sha256"]:raise ValueError("origem "+key)
            cfg=m["import_config"]
            for s in ("compress/mode=3","process/fix_alpha_border=false","detect_3d=false","svg/scale="+str(scale)):
                if s not in cfg:raise ValueError("config "+key+" "+s)
            raw=(OUT/"native-stex"/(key+".stex")).read_bytes()
            if sha(raw)!=m["stex_sha256"]:raise ValueError("hash "+key)
            native,header=unpack(raw)
            png=read(OUT/"native"/(key+".png"))
            if header!=m["header"] or native.size!=png.size or native.tobytes()!=png.tobytes():
                raise ValueError("pixels "+key)
            imp=read(OUT/"png"/(key+".png"))
            qtag={"100":"1","075":"0.75","050":"0.5"}[tag]
            qt=read(B/(n+"-"+qtag+"-full.png"))
            alpha_a=native.getchannel("A").tobytes();alpha_b=imp.getchannel("A").tobytes()
            alpha_diff=sum(a!=b for a,b in zip(alpha_a,alpha_b))
            visible={}
            for label,color in (("light","#f1ede2"),("dark","#182332")):
                visible[label]=diff(composite(native,color),composite(imp,color))
            rows.append(dict(key=key,scale=scale,size=list(native.size),native_vs_imported=diff(native,imp),
                native_vs_qt=diff(native,qt),alpha_changed_by_import=alpha_diff,
                native_vs_imported_composited=visible))
            x=col*350;y=row*180
            draw.text((x+8,y+4),f"{key} | nativo / importado / Qt",fill="white")
            for i,im in enumerate((native,imp,qt)):
                bg=Image.new("RGBA",im.size,"#f1ede2")
                ImageDraw.Draw(bg).rectangle((0,im.height//2,im.width,im.height),fill="#182332")
                sheet.paste(Image.alpha_composite(bg,im).convert("RGB"),(x+8+i*112,y+24))
    return dict(format="hc-godot-native-raster/1",rows=rows,
        limits=["Godot ImageLoader through the same texture importer, with optional processing disabled.",
                "Not an independent rasterizer or an Android gameplay measurement."]),sheet

def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write",action="store_true");g.add_argument("--verify",action="store_true")
    a=p.parse_args();result,sheet=calculate()
    if a.write:
        with (OUT/"native-comparison.json").open("x",encoding="utf8") as f:json.dump(result,f,indent=2,ensure_ascii=False);f.write("\n")
        with (OUT/"native-comparison.png").open("xb") as f:sheet.save(f,format="PNG")
    else:
        if result!=json.loads((OUT/"native-comparison.json").read_text(encoding="utf8")):raise ValueError("métricas")
        if sheet.convert("RGBA").tobytes()!=read(OUT/"native-comparison.png").tobytes():raise ValueError("folha")
    print("12 rasters nativos conferidos.")
if __name__=="__main__":main()
