"""Inspect DEX class, field, method and debug metadata without executing Android code."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib


def parse(data):
    def require(ok,msg):
        if not ok:raise ValueError(msg)
    require(len(data)>=112 and data[:4]==b"dex\n" and data[7]==0,"DEX magic")
    u32=lambda o:struct.unpack_from("<I",data,o)[0]
    u16=lambda o:struct.unpack_from("<H",data,o)[0]
    require(u32(32)==len(data) and u32(36)==112 and u32(40)==0x12345678,"DEX header")
    require(hashlib.sha1(data[32:]).digest()==data[12:32] and
            zlib.adler32(data[12:])&0xffffffff==u32(8),"DEX checksum")
    def leb(o):
        n=0
        for shift in range(0,35,7):
            x=data[o];o+=1;n|=(x&127)<<shift
            if x<128:return n,o
        raise ValueError("Invalid ULEB128")
    def string(index):
        require(index<u32(56),"String index")
        off=u32(u32(60)+index*4)
        _,off=leb(off)
        end=data.index(0,off)
        return data[off:end].decode("utf8",errors="surrogatepass")
    types=[string(u32(u32(68)+i*4)) for i in range(u32(64))]
    def typ(i):
        return None if i==0xffffffff else types[i]
    def typelist(off):
        return [] if not off else [types[u16(off+4+2*i)] for i in range(u32(off))]
    protos=[]
    for i in range(u32(72)):
        o=u32(76)+12*i
        protos.append("("+ "".join(typelist(u32(o+8)))+")"+types[u32(o+4)])
    fields=[]
    for i in range(u32(80)):
        o=u32(84)+8*i
        fields.append((types[u16(o)],string(u32(o+4)),types[u16(o+2)]))
    methods=[]
    for i in range(u32(88)):
        o=u32(92)+8*i
        methods.append((types[u16(o)],string(u32(o+4)),protos[u16(o+2)]))
    classes={}
    stats=dict(defined_classes=0,defined_fields=0,defined_methods=0,code_items=0,
               debug_items=0,native_methods=0,strings=u32(56),method_ids=u32(88))
    for i in range(u32(96)):
        o=u32(100)+32*i
        name=types[u32(o)];access=u32(o+4);superclass=typ(u32(o+8))
        entry=dict(access=access,superclass=superclass,interfaces=typelist(u32(o+12)),fields=[],methods=[])
        off=u32(o+24)
        if off:
            sizes=[]
            for _ in range(4):
                v,off=leb(off);sizes.append(v)
            for count in sizes[:2]:
                idx=0
                for _ in range(count):
                    diff,off=leb(off);idx+=diff
                    flags,off=leb(off)
                    owner,n,t=fields[idx];require(owner==name,"Field owner")
                    entry["fields"].append([n,t,flags]);stats["defined_fields"]+=1
            for count in sizes[2:]:
                idx=0
                for _ in range(count):
                    diff,off=leb(off);idx+=diff
                    flags,off=leb(off);code,off=leb(off)
                    owner,n,proto=methods[idx];require(owner==name,"Method owner")
                    entry["methods"].append([n,proto,flags])
                    stats["defined_methods"]+=1
                    if flags&0x100:stats["native_methods"]+=1
                    if code:
                        stats["code_items"]+=1
                        if u32(code+8):stats["debug_items"]+=1
        entry["fields"].sort();entry["methods"].sort()
        require(name not in classes,"Duplicate class")
        classes[name]=entry
    stats["defined_classes"]=len(classes)
    stats["bytes"]=len(data);stats["sha256"]=hashlib.sha256(data).hexdigest()
    return dict(stats=stats,classes=classes)


def main():
    p=argparse.ArgumentParser();p.add_argument("dex",type=Path);a=p.parse_args()
    print(json.dumps(parse(a.dex.read_bytes())["stats"],indent=2))


if __name__=="__main__":
    main()
