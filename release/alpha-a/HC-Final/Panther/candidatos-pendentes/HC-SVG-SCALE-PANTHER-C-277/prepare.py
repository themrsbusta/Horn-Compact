"""Prepare and verify OS256 SVG derivatives; source bytes stay in memory."""
import argparse, base64, hashlib, json, shlex, subprocess
from pathlib import Path
from scale import inspect_svg, scale_svg, require

ROOT=Path(__file__).resolve().parent
ARCHIVE="/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-ART-INPUTS-256-5a5b88b3a6e85f5a-88b34c46.zip"
ARCHIVE_SHA="5a5b88b3a6e85f5a7f1b575362a8b48fe7c0f7e4f0b471604be3d9504fcb49e7"
BOARD_SHA="eb8578b6f0bf1d133b44cd31aa45b123528d2e4d262da04343dba04bc6d81656"
ASSETS={
 "badge":("benchmarks/mahjong36/sprite25d/assets/badge.svg","10172fb18c85d091d21d5ac44f80ab9c4ce12e3568a80fae1cf8ded07d160134"),
 "floor":("benchmarks/mahjong36/sprite25d/assets/floor.svg","08362f1fb7cb77da743750c4c2e23dc70908045ad433128c88e09c1cab150503"),
 "color":("docs/agents/gc-c-231-lean-runtime/fixture/assets/color.svg","4c8c9a436acd56e7470eb634a47935b4a455fb5224eccfa8fbf436586a3529ac")}
FACTORS={"half":"0.5","native":"1","double":"2"}
def sha(b):return hashlib.sha256(b).hexdigest()
def sources():
    code="""
import base64,hashlib,json,zipfile
p=%r
h=hashlib.sha256()
with open(p,'rb') as f:
 for b in iter(lambda:f.read(1048576),b''):h.update(b)
assert h.hexdigest()==%r
with zipfile.ZipFile(p) as z:
 m=json.loads(z.read('docs/hc-art-inputs-256.json'))['files']
 out={}
 for n in %r:
  assert z.getinfo(n).file_size<=1048576
  b=z.read(n)
  assert len(b)==m[n]['bytes'] and hashlib.sha256(b).hexdigest()==m[n]['sha256']
  out[n]=base64.b64encode(b).decode()
 print(json.dumps(out))
"""%(ARCHIVE,ARCHIVE_SHA,[v[0] for v in ASSETS.values()])
    r=subprocess.run(["C:/Windows/System32/OpenSSH/ssh.exe","-o","BatchMode=yes",
      "-o","ConnectTimeout=10","busta@192.168.0.17","python3 -B -c "+shlex.quote(code)],
      capture_output=True,text=True,check=True)
    data=json.loads(r.stdout);out={}
    for name,(member,h) in ASSETS.items():
        b=base64.b64decode(data[member],validate=True)
        require(sha(b)==h,"source hash "+name);out[name]=b
    return out
def dimensions(b):
    dims,view=inspect_svg(b)
    return [str(n) for n,u in dims],None if view is None else [str(n) for n in view]
def build():
    data=sources();files={}
    manifest=dict(format="hc277-svg-scale/1",archive=ARCHIVE,archive_sha256=ARCHIVE_SHA,
        board_sha256=BOARD_SHA,assets={})
    for name,b in data.items():
        size,view=dimensions(b)
        rec=dict(source=ASSETS[name][0],source_sha256=sha(b),source_bytes=len(b),
                 dimensions=size,viewBox=view,derivatives={})
        manifest["assets"][name]=rec
        for label,f in FACTORS.items():
            out=scale_svg(b,f);size2,view2=dimensions(out)
            path="scales/"+name+"/"+label+".svg"
            files[path]=out
            w,h=map(float,size2)
            require(w.is_integer() and h.is_integer(),"nonintegral raster dimensions")
            rec["derivatives"][label]=dict(factor=f,path=path,sha256=sha(out),bytes=len(out),
              dimensions=size2,viewBox=view2,rgba8_payload_bytes=int(w*h*4))
    files["assets.json"]=(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode()
    return files
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--check",action="store_true");q=ap.parse_args()
    files=build()
    for name,b in files.items():
        p=ROOT/name
        if q.check:require(p.read_bytes()==b,"output mismatch "+name)
        else:
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open("xb") as f:f.write(b)
    print(json.dumps(dict(files=len(files),checked=q.check)))
if __name__=="__main__":main()
