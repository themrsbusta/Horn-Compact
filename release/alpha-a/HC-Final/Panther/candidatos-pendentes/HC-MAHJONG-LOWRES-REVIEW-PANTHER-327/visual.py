"""Verificação independente dos PNGs B327 e referência reduzida em CPU."""
import argparse
import hashlib
import io
import json
import math
import os
import re
import subprocess
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from PySide6 import QtCore, QtGui

ROOT=Path(__file__).resolve().parent
B=ROOT.parent/"HC-MAHJONG-LOWRES-B327"
OUT=ROOT/"results"
B_SEAL="ceaae2125eaa71139c5bc57f2ae86371fb7f8c4125c5ac06f74c0ce1f42d1888"
N327="HC-GC-MAHJONG-ASSET-INPUTS-327-4710f687150891de-e6e5e46a.zip"
N324="HC-GC-SOURCE-BOUND-MAHJONG-324-c64415c4169026d1-e161b2c6.zip"
H327="4710f687150891de18d0dace9c547b29d668782c50add32a6d7baeb7c49d87db"
H324="c64415c4169026d184b6887c5bbb0ec8ca109c8b9caf0a17ecbf1a7965d79013"
ASSETS=("tile","raio","fogo","vento")
SCALES=(1,.75,.5)

def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read_png(p):
    with Image.open(p) as im:return im.convert("RGBA")
def verify_b():
    sums=(B/"SHA256SUMS").read_bytes()
    require(sha(sums)==B_SEAL,"selo B327")
    for line in sums.decode("utf8").splitlines():
        h,n=line.split("  ",1)
        require(sha((B/n).read_bytes())==h,"arquivo B327 "+n)

def archive_inputs():
    import xml.etree.ElementTree as ET
    def get(name,h):
        path="/home/busta/armazenamento/HD-NTFS/Horn-Compact/"+name
        raw=subprocess.check_output(["C:/Windows/System32/OpenSSH/ssh.exe","-o","BatchMode=yes",
             "busta@192.168.0.17","cat "+path],timeout=90)
        require(sha(raw)==h,"ZIP "+name)
        return zipfile.ZipFile(io.BytesIO(raw))
    with get(N324,H324) as z:
        snap=json.loads(z.read("docs/agents/gc-b-315-source-bound/snapshot.json"))["original"]
    with get(N327,H327) as z:
        man=json.loads(z.read("EVIDENCE-MANIFEST.json"))["files"]
        for n,v in man.items():
            data=z.read(n)
            require(sha(data)==v["sha256"] and len(data)==v["bytes"],"membro "+n)
        out={}
        for name in ASSETS:
            rel=("assets/" if name=="tile" else "effect_assets/")+name+".svg"
            raw=z.read("benchmarks/mahjong36/"+rel)
            require(sha(raw)==snap[rel],"snapshot "+rel)
            root=ET.fromstring(raw)
            colors=sorted({v.lower() for e in root.iter() for k,v in e.attrib.items()
                           if k in ("fill","stroke") and re.fullmatch(r"#[0-9a-fA-F]{6}",v)})
            out[name]=dict(source=rel,sha256=sha(raw),width=int(root.attrib["width"]),
                           height=int(root.attrib["height"]),palette=colors)
        return out

def metrics(a,b):
    require(a.size==b.size and a.mode==b.mode=="RGBA","imagem incompatível")
    x,y=a.tobytes(),b.tobytes()
    dif=[abs(i-j) for i,j in zip(x,y)]
    return dict(different_pixels=sum(any(dif[i:i+4]) for i in range(0,len(dif),4)),
                max_abs_rgba=[max(dif[c::4]) for c in range(4)],
                mae_rgba=[sum(dif[c::4])/(len(dif)//4) for c in range(4)])

def qresize(im,size):
    q=QtGui.QImage(im.tobytes(),im.width,im.height,im.width*4,QtGui.QImage.Format.Format_RGBA8888).copy()
    q=q.scaled(size[0],size[1],QtCore.Qt.AspectRatioMode.IgnoreAspectRatio,
               QtCore.Qt.TransformationMode.SmoothTransformation).convertToFormat(QtGui.QImage.Format.Format_RGBA8888)
    return Image.frombytes("RGBA",size,bytes(q.constBits()))

def components(points,w,h):
    left=set(points);sizes=[]
    while left:
        p=left.pop();todo=[p];size=0
        while todo:
            x,y=todo.pop();size+=1
            for n in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                if n in left:left.remove(n);todo.append(n)
        sizes.append(size)
    return sorted((n for n in sizes if n>=2),reverse=True)

def geometry(im,palette):
    rgb=[tuple(bytes.fromhex(c[1:])) for c in palette]
    groups=[set() for _ in rgb];alpha=im.getchannel("A")
    for i,(r,g,b,a) in enumerate(im.getdata()):
        if a<128 or not rgb:continue
        k=min(range(len(rgb)),key=lambda j:sum((v-z)**2 for v,z in zip((r,g,b),rgb[j])))
        groups[k].add((i%im.width,i//im.width))
    return dict(alpha_bbox=alpha.getbbox(),alpha_sum=sum(alpha.getdata()),
                colors={c:dict(pixels=len(g),components_ge2=components(g,im.width,im.height))
                        for c,g in zip(palette,groups)})

def composite(im,color):
    bg=Image.new("RGBA",im.size,color);return Image.alpha_composite(bg,im)

def calculate(identity,save=False):
    rows=json.loads((B/"results/metrics.json").read_text(encoding="utf8"))["records"]
    lookup={(Path(r["asset"]).stem,r["scale"]):r for r in rows}
    require(set(lookup)=={(n,s) for n in ASSETS for s in SCALES} and len(rows)==12,"inventário")
    sheet=Image.new("RGB",(1020,4*180),"#343a40");draw=ImageDraw.Draw(sheet)
    cases=[];images={}
    for row,name in enumerate(ASSETS):
        base=read_png(B/"results"/f"{name}-1-full.png")
        for col,scale in enumerate(SCALES):
            key=f"{name}-{scale:g}";r=lookup[(name,scale)]
            require(r["sha256"]==identity[name]["sha256"],"hash SVG "+name)
            full=read_png(B/"results"/f"{key}-full.png")
            clipped=read_png(B/"results"/f"{key}-clip.png")
            size=(r["width"],r["height"])
            require(full.size==clipped.size==size,"dimensões "+key)
            require(sha(full.tobytes())==r["full_rgba_sha256"] and
                    sha(clipped.tobytes())==r["clip_rgba_sha256"],"pixels "+key)
            ref=qresize(base,size)
            delta=metrics(full,ref)
            expected=r["direct_svg_vs_smooth_1x"]
            require(delta["different_pixels"]==expected["different_pixels"] and
                    delta["max_abs_rgba"]==expected["max_abs_rgba"] and
                    all(math.isclose(x,y,abs_tol=1e-9) for x,y in zip(delta["mae_rgba"],expected["mae_rgba"])),
                    "métrica direta/referência "+key)
            inset=r["clip_inset"]
            for y in range(size[1]):
                for x in range(size[0]):
                    inside=inset<=x<size[0]-inset and inset<=y<size[1]-inset
                    require(clipped.getpixel((x,y))[3]==(full.getpixel((x,y))[3] if inside else 0),
                            "máscara "+key)
            crop=metrics(clipped,full)
            require(crop["different_pixels"]==r["negative_ignored_clip"]["different_pixels"]>0,
                    "negativo recorte "+key)
            opaque=full.copy();opaque.putalpha(255)
            require(metrics(full,opaque)["different_pixels"]==r["negative_opaque_alpha"]["different_pixels"]>0,
                    "negativo alpha "+key)
            backgrounds={}
            for label,color in (("light","#f1ede2"),("dark","#182332")):
                a=read_png(B/"results"/f"{key}-{label}-full.png")
                b=read_png(B/"results"/f"{key}-{label}-clip.png")
                m=metrics(a,b)
                require(m==r["background_clip_difference"][label],"composição "+key+" "+label)
                backgrounds[label]=metrics(composite(full,color),composite(ref,color))
            case=dict(asset=name,scale=scale,size=list(size),rgba_bytes=size[0]*size[1]*4,
                      direct_vs_reference=delta,backgrounds=backgrounds,
                      direct_geometry=geometry(full,identity[name]["palette"]),
                      reference_geometry=geometry(ref,identity[name]["palette"]),
                      negative_alpha_pixels=r["negative_opaque_alpha"]["different_pixels"],
                      negative_clip_pixels=crop["different_pixels"])
            # Normalize tuple-valued bounding boxes for JSON round trips.
            cases.append(case)
            images[key+"-reference.png"]=ref
            x=col*340;y=row*180
            draw.text((x+8,y+4),f"{name} {scale:g}x | direto / 1x reduzido",fill="white")
            for k,im in enumerate((full,ref)):
                bx=x+10+k*155;by=y+24
                bg=Image.new("RGBA",im.size,"#f1ede2")
                ImageDraw.Draw(bg).rectangle((0,im.height//2,im.width,im.height),fill="#182332")
                bg=Image.alpha_composite(bg,im).convert("RGB")
                sheet.paste(bg,(bx,by))
    images["comparison.png"]=sheet
    summary=dict(format="hc-mahjong-visual-review/1",source_327_sha256=H327,source_324_sha256=H324,
                 b_seal=B_SEAL,qt=QtCore.qVersion(),cases=cases,
                 limitations=["Qt raster versus smooth downsample, not Godot import or GLES2.",
                              "Color components and alpha bounds are descriptive proxies, not human legibility.",
                              "No color management or Android performance measurement."])
    return json.loads(json.dumps(summary)),images

def main():
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--create",action="store_true")
    group.add_argument("--verify",action="store_true")
    p.add_argument("--archives",action="store_true")
    a=p.parse_args()
    verify_b()
    if a.create:
        require(a.archives,"criação exige verificação dos arquivos de origem")
        require(not OUT.exists(),"destino já existe")
        identity=archive_inputs()
        (ROOT/"source-identity.json").write_text(json.dumps(identity,indent=2)+"\n",encoding="utf8")
        summary,images=calculate(identity)
        OUT.mkdir()
        for n,im in images.items():im.save(OUT/n)
        (OUT/"metrics.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    else:
        identity=json.loads((ROOT/"source-identity.json").read_text(encoding="utf8"))
        if a.archives:require(identity==archive_inputs(),"identidade de origem")
        summary,images=calculate(identity)
        require(summary==json.loads((OUT/"metrics.json").read_text(encoding="utf8")),"métricas")
        for n,im in images.items():
            actual=read_png(OUT/n)
            require(actual.size==im.size and actual.tobytes()==im.convert("RGBA").tobytes(),"imagem "+n)
    print("12 casos verificados, 12 referências e folha comparativa.")

if __name__=="__main__":main()
