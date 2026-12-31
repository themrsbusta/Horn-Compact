"""Deterministic Godot 3 PCK v1 writer and independent structural reader."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SOURCE=Path("G:/Horn-Compact/HC-AUDIO-CONCURRENCY-FIXTURES-PANTHER-C-132")
def sha(b): return hashlib.sha256(b).hexdigest()
def md5(b): return hashlib.md5(b).digest()
def align(n,a=32): return (n+a-1)//a*a
def make_pack(entries):
    names=sorted(entries)
    table_size=sum(4+align(len(n.encode("utf8")),4)+8+8+16 for n in names)
    offset=align(88+table_size)
    table=bytearray();body=bytearray()
    for n in names:
        name=n.encode("utf8");data=entries[n]
        table+=struct.pack("<I",align(len(name),4))+name+bytes(align(len(name),4)-len(name))
        table+=struct.pack("<QQ",offset+len(body),len(data))+md5(data)
        body+=data
        body+=bytes(align(len(body))-len(body))
    # Header has 16 reserved uint32 values followed by the file count.
    header=struct.pack("<4sIIII",b"GDPC",1,3,6,0)+bytes(64)+struct.pack("<I",len(names))
    return header+table+bytes(offset-len(header)-len(table))+body

def read_pack(data):
    if len(data)<88 or data[:4]!=b"GDPC": raise ValueError("PCK header")
    version,major,minor,patch=struct.unpack_from("<IIII",data,4)
    if (version,major,minor)!=(1,3,6): raise ValueError("PCK version")
    count=struct.unpack_from("<I",data,84)[0];pos=88;records={}
    for _ in range(count):
        if pos+4>len(data): raise ValueError("Truncated table")
        length=struct.unpack_from("<I",data,pos)[0];pos+=4
        if not length or length%4 or pos+length+32>len(data): raise ValueError("Path length")
        name=data[pos:pos+length].rstrip(b"\0").decode("utf8");pos+=length
        offset,size=struct.unpack_from("<QQ",data,pos);digest=data[pos+16:pos+32];pos+=32
        if name in records or offset%32 or offset+size>len(data): raise ValueError("Invalid entry")
        records[name]=(offset,size,digest)
    out={}
    for name,(offset,size,digest) in records.items():
        if offset<pos: raise ValueError("Entry overlaps table")
        payload=data[offset:offset+size]
        if md5(payload)!=digest: raise ValueError("MD5 mismatch")
        out[name]=payload
    return out

def write_new(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:f.write(data)

def prepare(source):
    contract=json.loads((source/"contract.json").read_text(encoding="utf8"))
    selected=contract["pieces"][:2];entries={};cases=[]
    for piece in selected:
        for fmt in ("wav","ogg"):
            raw=(source/piece[fmt]).read_bytes()
            if sha(raw)!=piece[fmt+"_sha256"]: raise ValueError("Source hash mismatch")
            rel=fmt+"/"+piece["id"]+"."+fmt
            name="res://hc151/"+rel
            entries[name]=raw
            cases.append(dict(id=piece["id"]+"-"+fmt,format=fmt,path=name,sha256=sha(raw),
                              source=piece[fmt],rate=piece["rate"],channels=piece["channels"],
                              frames=piece["frames"],duration=piece["frames"]/piece["rate"]))
    pack=make_pack(entries)
    if read_pack(pack)!=entries: raise ValueError("Round trip failed")
    for name,data in entries.items():
        write_new(ROOT/"payload"/name.removeprefix("res://hc151/"),data)
    write_new(ROOT/"scene/fixtures.pck",pack)
    manifest=dict(format="hc151-stream/1",pack_sha256=sha(pack),source_contract_sha256=sha((source/"contract.json").read_bytes()),cases=cases)
    write_new(ROOT/"scene/contract.json",(json.dumps(manifest,indent=2)+"\n").encode())

if __name__=="__main__":
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--prepare",action="store_true")
    g.add_argument("--verify",action="store_true")
    p.add_argument("--source",type=Path,default=SOURCE)
    a=p.parse_args()
    if a.prepare: prepare(a.source)
    else:
        m=json.loads((ROOT/"scene/contract.json").read_text(encoding="utf8"))
        data=(ROOT/"scene/fixtures.pck").read_bytes();entries=read_pack(data)
        if sha(data)!=m["pack_sha256"]: raise ValueError("Pack hash")
        for c in m["cases"]:
            if sha(entries[c["path"]])!=c["sha256"]: raise ValueError("Payload hash")
        print("PCK verified",len(entries))
