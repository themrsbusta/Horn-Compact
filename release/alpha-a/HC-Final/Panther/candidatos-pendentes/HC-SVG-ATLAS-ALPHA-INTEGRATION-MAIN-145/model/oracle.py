"""Independent CPU oracle for the OS145 rectangular SVG atlas subset."""
import argparse
import json
import re
import struct
import xml.etree.ElementTree as ET
import zlib
from fractions import Fraction as F
from pathlib import Path

ROOT=Path(__file__).resolve().parent
NS="{http://www.w3.org/2000/svg}"
W,H=64,48

def require(ok,msg):
    if not ok: raise ValueError(msg)
def half(n):
    n=F(n)
    return (2*n.numerator+n.denominator)//(2*n.denominator)
def config():
    return json.loads((ROOT/"atlas.json").read_text(encoding="utf8"))
def parse(path):
    root=ET.parse(path).getroot()
    require(root.tag==NS+"svg" and root.attrib==dict(width="64",height="48",viewBox="0 0 64 48"),"Invalid SVG root")
    rects=[]
    for e in root:
        require(e.tag==NS+"rect" and len(e)==0 and
                set(e.attrib)=={"x","y","width","height","fill","fill-opacity"},"Unsupported SVG element")
        x,y,w,h=(int(e.attrib[k]) for k in ("x","y","width","height"))
        require(x>=0 and y>=0 and w>0 and h>0 and x+w<=W and y+h<=H,"Rectangle bounds")
        color=e.attrib["fill"]
        require(re.fullmatch(r"#[0-9a-fA-F]{6}",color),"Invalid color")
        rgb=tuple(int(color[i:i+2],16) for i in (1,3,5))
        alpha=F(e.attrib["fill-opacity"])
        require(0<=alpha<=1,"Invalid alpha")
        rects.append((x,y,w,h,rgb,alpha))
    return rects

def render(path):
    rects=parse(path)
    out=bytearray()
    for y in range(H):
        for x in range(W):
            a=F(0); prem=[F(0)]*3
            for rx,ry,rw,rh,rgb,alpha in rects:
                if rx<=x<rx+rw and ry<=y<ry+rh:
                    prem=[c*alpha+d*(1-alpha) for c,d in zip(rgb,prem)]
                    a=alpha+a*(1-alpha)
            out.extend([half(c/a) for c in prem] if a else [0,0,0])
            out.append(half(a*255))
    return bytes(out)

def composite(data,bg):
    require(len(data)%4==0 and len(bg)==3 and all(0<=x<=255 for x in bg),"Invalid image")
    out=bytearray()
    for i in range(0,len(data),4):
        a=F(data[i+3],255)
        out.extend(half(data[i+c]*a+bg[c]*(1-a)) for c in range(3))
        out.append(255)
    return bytes(out)

def crop(data,rect):
    x,y,w,h=rect
    require(len(data)==W*H*4 and 0<=x<x+w<=W and 0<=y<y+h<=H,"Invalid crop")
    return b"".join(data[(py*W+x)*4:(py*W+x+w)*4] for py in range(y,y+h))

def swap(data,a,b):
    ax,ay,aw,ah=a;bx,by,bw,bh=b
    require((aw,ah)==(bw,bh),"Swap dimensions")
    out=bytearray(data)
    for y in range(ah):
        ai=((ay+y)*W+ax)*4;bi=((by+y)*W+bx)*4
        out[ai:ai+aw*4]=data[bi:bi+bw*4]
        out[bi:bi+bw*4]=data[ai:ai+aw*4]
    return bytes(out)

def premult_pixel(p):
    return [half(F(p[c]*p[3],255)) for c in range(3)]+[p[3]]

def compare(a,b,width=W,height=H,mode="premultiplied",tolerance=3):
    require(width>0 and height>0 and len(a)==len(b)==width*height*4,"Invalid RGBA dimensions")
    require(mode in ("premultiplied","opaque") and 0<=tolerance<=255,"Invalid comparison")
    points=[];maximum=0
    for i in range(0,len(a),4):
        x,y=a[i:i+4],b[i:i+4]
        if mode=="opaque":
            require(x[3]==y[3]==255,"Expected opaque pixels")
        else:
            x,y=premult_pixel(x),premult_pixel(y)
        err=max(abs(u-v) for u,v in zip(x,y))
        maximum=max(maximum,err)
        if err>tolerance: points.append(((i//4)%width,(i//4)//width))
    box=None if not points else [min(x for x,y in points),min(y for x,y in points),
                                 max(x for x,y in points)+1,max(y for x,y in points)+1]
    return dict(max_error=maximum,divergent_pixels=len(points),bbox_xyxy=box)

def png(data,w,h):
    def chunk(tag,body):
        return struct.pack(">I",len(body))+tag+body+struct.pack(">I",zlib.crc32(tag+body)&0xffffffff)
    raw=b"".join(b"\0"+data[y*w*4:(y+1)*w*4] for y in range(h))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")

def outputs():
    cfg=config()
    atlas=render(ROOT/"atlas.svg")
    altered=render(ROOT/"atlas-alpha-mutant.svg")
    tiles={t["id"]:t["rect"] for t in cfg["tiles"]}
    require(len(tiles)==8,"Expected eight tiles")
    images={"atlas":(atlas,W,H)}
    for bgname,bg in cfg["backgrounds"].items():
        images["atlas-"+bgname]=(composite(atlas,bg),W,H)
    for name,rect in tiles.items():
        images["regions/"+name]=(crop(atlas,rect),rect[2],rect[3])
    wrong=swap(atlas,tiles["tile-00"],tiles["tile-01"])
    dark=cfg["backgrounds"]["dark"];light=cfg["backgrounds"]["light"]
    negs={"region-swap":composite(wrong,dark),"alpha-change":composite(altered,light)}
    refs={"region-swap":composite(atlas,dark),"alpha-change":composite(atlas,light)}
    evidence={}
    for n,data in negs.items():
        metrics=compare(refs[n],data,mode="opaque")
        spec=next(x for x in cfg["negatives"] if x["id"]==n)
        require(metrics["bbox_xyxy"]==spec["bbox_xyxy"] and metrics["divergent_pixels"]>0,
                "Negative region mismatch "+n+" "+str(metrics))
        evidence[n]=metrics
        images["negatives/"+n]=(data,W,H)
    out={}
    for name,(data,w,h) in images.items():
        out[name+".rgba"]=data
        out[name+".png"]=png(data,w,h)
    out["negative-metrics.json"]=(json.dumps(evidence,indent=2)+"\n").encode()
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--generate",action="store_true",help="Create new references")
    g.add_argument("--verify",action="store_true")
    g.add_argument("--compare",nargs=2,metavar=("REFERENCE","CAPTURE"))
    p.add_argument("--mode",choices=("premultiplied","opaque"),default="premultiplied")
    p.add_argument("--size",nargs=2,type=int,default=(W,H))
    p.add_argument("--tolerance",type=int,default=3)
    a=p.parse_args()
    if a.compare:
        m=compare(*(Path(x).read_bytes() for x in a.compare),*a.size,mode=a.mode,tolerance=a.tolerance)
        print(json.dumps(m));return int(m["divergent_pixels"]!=0)
    out=outputs()
    for name,data in out.items():
        path=ROOT/"reference"/name
        if a.generate:
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as f: f.write(data)
        else: require(path.read_bytes()==data,"Reference mismatch: "+name)
    print(json.dumps(dict(passed=True,files=len(out),tiles=8,negatives=2)))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
