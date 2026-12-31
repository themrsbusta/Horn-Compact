"""Generate an original atlas and deterministic case schedule using only the stdlib."""
import argparse
import json
import math
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parent
SIZE = 32
WIDTH, HEIGHT = 128, 96
BORDERS = ((255,24,72),(0,235,255),(255,220,0),(104,32,255))

def atlas_pixel(x,y):
    tile = (y//16)*2+x//16
    u,v = x%16,y%16
    if u in (0,15) or v in (0,15):
        return (*BORDERS[tile],255)
    return (24+((u*13+tile*37)%208), 32+((v*17+tile*29)%208),
            28+((u//3+2*(v//3)+tile)%4)*56, 144 if (u+v+tile)%7 == 0 else 255)

def atlas_rgba():
    return bytes(c for y in range(SIZE) for x in range(SIZE) for c in atlas_pixel(x,y))

def png_bytes():
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
    rgba = atlas_rgba()
    rows = b"".join(b"\x00"+rgba[y*SIZE*4:(y+1)*SIZE*4] for y in range(SIZE))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",SIZE,SIZE,8,6,0,0,0))
            +chunk(b"IDAT",zlib.compress(rows,9))+chunk(b"IEND",b""))

if __name__=="__main__":
    target=ROOT/"scene"/"assets"/"atlas.png"
    data=png_bytes()
    if target.exists():
        if target.read_bytes()!=data:raise SystemExit("Atlas mismatch")
    else:
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as f:f.write(data)
    print(target,len(data))
