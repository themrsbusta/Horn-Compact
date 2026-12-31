"""Gera a fixture original em CPU. --check nao escreve arquivos."""
import argparse
import hashlib
import json
from pathlib import Path
from reference import flood,compose,view,bbox

ROOT=Path(__file__).resolve().parent
W,H=64,48
INK=[34,48,70]
BG=[20,25,36]
PALETTE={"1":[240,96,64,180],"2":[32,160,232,200],"3":[96,208,80,160]}
SEEDS={"1":[12,24],"2":[32,24],"3":[51,24]}

# Coordenadas em oitavos de pixel. Sem trigonometria ou ponto flutuante.
def inside(x,y,inset):
    x0,y0,x1,y1=24+inset,24+inset,488-inset,360-inset
    r=56-inset
    if x<x0 or x>x1 or y<y0 or y>y1: return False
    qx=max(x0+r,min(x,x1-r))
    qy=max(y0+r,min(y,y1-r))
    return (x-qx)**2+(y-qy)**2<=r*r

def triangle(v,period):
    v%=period
    return min(v,period-v)

def dividers(y):
    return (22*8+(triangle(y+12*8,32*8)-8*8)//4,
            42*8-(triangle(y+4*8,36*8)-9*8)//4)

def fixture_pixels():
    labels=bytearray()
    coverage=bytearray()
    for y in range(H):
        for x in range(W):
            cx,cy=x*8+4,y*8+4
            a,b=dividers(cy)
            labels.append(0 if not inside(cx,cy,12) else 1 if cx<a else 2 if cx<b else 3)
            count=0
            for oy in (1,3,5,7):
                for ox in (1,3,5,7):
                    sx,sy=x*8+ox,y*8+oy
                    d1,d2=dividers(sy)
                    if inside(sx,sy,0) and (not inside(sx,sy,12) or
                        abs(sx-d1)<=5 or abs(sx-d2)<=5):
                        count+=1
            coverage.append((2*count*255+16)//32)
    return bytes(labels),bytes(coverage)

def sha(data): return hashlib.sha256(data).hexdigest()
def js(data): return (json.dumps(data,ensure_ascii=False,indent=2)+"\n").encode("utf8")

def build():
    labels,coverage=fixture_pixels()
    files={"labels.bin":labels,"coverage.bin":coverage}
    fills=bytearray(W*H)
    steps=[]
    cases=[]
    previous=None
    for step in range(4):
        seed=None if step==0 else SEEDS[str(step)]
        if seed is not None: fills=flood(labels,W,H,seed,fills)
        paint=compose(fills,coverage,INK,PALETTE)
        files[f"paint-{step}.rgba"]=paint
        change=None if previous is None else bbox(previous,paint,W,H)
        steps.append({"step":step,"seed":seed,"bbox":change})
        for scale in (1,2):
            n=step*2+(scale-1)
            name=f"expected-{n}"
            files[name+".rgba"]=view(paint,W,H,BG,scale)
            cases.append({"id":name,"width":128,"height":96,"roi":[0,0,128,96],
                          "filter":"nearest","elapsed_us":0,"step":step,"scale":scale})
        previous=paint
    cfg={"format":"hc109-fixture/1","width":W,"height":H,"ink_rgb":INK,"bg_rgb":BG,
         "palette":PALETTE,"seeds":SEEDS,"bbox_format":"x,y,width,height in paint pixels; previous step",
         "steps":steps,"labels_sha256":sha(labels),"coverage_sha256":sha(coverage)}
    files["fixture.json"]=js(cfg)
    files["manifest.json"]=js({"format":"hc109-capture/1","cases":cases})
    return files

def main():
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--check",action="store_true")
    g.add_argument("--output",type=Path)
    a=p.parse_args()
    files=build()
    if a.check:
        bad=[n for n,data in files.items() if not (ROOT/n).is_file() or (ROOT/n).read_bytes()!=data]
        print(json.dumps({"passed":not bad,"mismatches":bad,"files":len(files)}))
        return 1 if bad else 0
    target=a.output.resolve()
    if not target.name.endswith(".tempd") or target.exists():
        p.error("Use diretorio .tempd novo")
    target.mkdir(parents=True)
    for name,data in files.items():
        with (target/name).open("xb") as f: f.write(data)
    print(target)
    return 0

if __name__=="__main__": raise SystemExit(main())
