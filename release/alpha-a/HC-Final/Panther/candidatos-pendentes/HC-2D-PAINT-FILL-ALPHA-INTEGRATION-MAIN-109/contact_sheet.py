"""Make an RGBA8 PNG contact sheet from OS102 raw captures."""
import argparse,json,struct,zlib
from pathlib import Path
W,H=128,96
def load(folder):
    m=json.loads((folder/"manifest.json").read_text(encoding="utf8"))
    return {c["id"]:c for c in m["cases"]},{c["id"]:(folder/(c["id"]+".rgba")).read_bytes() for c in m["cases"]}
def chunk(tag,data):
    return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
def main():
    p=argparse.ArgumentParser()
    for n in ("capture","output","index"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();meta,images=load(a.capture)
    cols=3;gap=4;rows=(len(meta)+cols-1)//cols
    width=cols*(W+gap)+gap;height=rows*(H+gap)+gap
    canvas=bytearray(bytes((32,34,40,255))*(width*height));index=[]
    for n,name in enumerate(meta):
        x=gap+(n%cols)*(W+gap);y=gap+(n//cols)*(H+gap)
        for j in range(H):
            start=((y+j)*width+x)*4
            canvas[start:start+W*4]=images[name][j*W*4:(j+1)*W*4]
        index.append({"id":name,"rect":[x,y,W,H]})
    raw=b"".join(b"\0"+canvas[j*width*4:(j+1)*width*4] for j in range(height))
    png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw,9))+chunk(b"IEND",b"")
    with a.output.open("xb") as f:f.write(png)
    with a.index.open("x",encoding="utf8") as f:json.dump({"width":width,"height":height,"cases":index},f,indent=2);f.write("\n")
if __name__=="__main__":main()
