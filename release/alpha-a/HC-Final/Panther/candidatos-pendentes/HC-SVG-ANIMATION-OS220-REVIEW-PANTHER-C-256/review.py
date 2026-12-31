"""Restricted CPU model of selected OS256 contracts. No Godot execution."""
import base64, hashlib, importlib.util, json, math, shlex, subprocess, sys
import xml.etree.ElementTree as ET
from pathlib import Path

P = Path(__file__).resolve().parent
OLD = Path("G:/Horn-Compact/HC-SVG-ANIMATION-OS220-PANTHER-C-252")
ARCHIVE = "/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-ART-INPUTS-256-5a5b88b3a6e85f5a-88b34c46.zip"
ARCHIVE_SHA = "5a5b88b3a6e85f5a7f1b575362a8b48fe7c0f7e4f0b471604be3d9504fcb49e7"
OLD_SEAL = "2a83e73ccfbd6fb199a9b616e3a00f4f4714378506cbc95d38a3ad79f9f1ac7e"
BASE = "benchmarks/mahjong36/sprite25d/assets/"
FILES = ["engine/addons/hc_anim/" + n for n in
         ("vector_player.gd","timeline.gd","scheduler.gd","sprite_renderer.gd","player.gd")]
FILES += [BASE + n for n in ("actor_frames.tres","badge.svg","floor.svg")]
FILES += ["docs/vector-android-ab-verification.json"]
W,H = 96,64
BG = (20,25,36)
TICKS = (0,125,250,375,500,750,999,1000,1125,1500,1999,2000)
def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok, message):
    if not ok: raise ValueError(message)
def load():
    # Only named small members are returned; no archive or APK is copied.
    code = """
import base64,hashlib,json,zipfile
p=%r
with open(p,'rb') as f:
 h=hashlib.sha256()
 for b in iter(lambda:f.read(1048576),b''): h.update(b)
assert h.hexdigest()==%r
with zipfile.ZipFile(p) as z:
 names=%r
 m=json.loads(z.read('docs/hc-art-inputs-256.json'))['files']
 out={}
 for n in names:
  assert z.getinfo(n).file_size <= 131072
  b=z.read(n)
  assert n in m and len(b)==m[n]['bytes'] and hashlib.sha256(b).hexdigest()==m[n]['sha256']
  out[n]=base64.b64encode(b).decode()
 print(json.dumps(out))
""" % (ARCHIVE, ARCHIVE_SHA, FILES)
    cmd = ["C:/Windows/System32/OpenSSH/ssh.exe","-o","BatchMode=yes",
           "-o","ConnectTimeout=10","busta@192.168.0.17",
           "python3 -B -c " + shlex.quote(code)]
    r = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return {n:base64.b64decode(v) for n,v in json.loads(r.stdout).items()}
def old_helpers():
    require(sha((OLD/"SHA256SUMS").read_bytes())==OLD_SEAL,"OS252 seal")
    manifest = {line[66:].replace(chr(92),"/").lstrip("*"):line[:64]
                for line in (OLD/"SHA256SUMS").read_text(encoding="utf-8-sig").splitlines()
                if len(line)>66}
    require(sha((OLD/"animate.py").read_bytes())==manifest["animate.py"],"OS252 helper")
    spec=importlib.util.spec_from_file_location("hc252_model", OLD/"animate.py")
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod
def parse_badge(raw):
    root=ET.fromstring(raw)
    require(root.attrib.get("viewBox")=="0 0 96 64","badge viewport")
    shapes=[]
    for e in root:
        kind=e.tag.rsplit("}",1)[-1]
        if kind=="rect":
            require(tuple(e.get(k) for k in ("x","y","width","height"))==("0","0","96","64"),"rect")
            pts=((0,0),(96,0),(96,64),(0,64))
        elif kind=="polygon":
            pts=tuple(tuple(map(float,p.split(","))) for p in e.attrib["points"].split())
        else: raise ValueError("unsupported badge shape "+kind)
        col=tuple(bytes.fromhex(e.attrib["fill"].removeprefix("#")))
        require(len(col)==3,"fill")
        shapes.append((pts,col))
    return shapes
def inside(poly,x,y):
    odd=False
    for (ax,ay),(bx,by) in zip(poly,poly[1:]+poly[:1]):
        if (ay>y)!=(by>y) and x < (bx-ax)*(y-ay)/(by-ay)+ax: odd=not odd
    return odd
def ease(t,curve):
    if curve=="linear": return t
    if curve=="smoothstep": return t*t*(3-2*t)
    if curve=="step": return float(t>=1)
    raise ValueError(curve)
def sample(ms,step=False):
    # Synthetic tracks, duration 1000ms, two cycles. Mirrors Timeline.sample.
    t=1.0 if ms>=2000 else (ms%1000)/1000
    u=ease(t,"step" if step else "smoothstep")
    lin=lambda a,b:a+(b-a)*u
    return (lin(0,12),lin(0,4),lin(1,.75),lin(1,.4))
def events_at_advances(advances):
    events=((0,"start"),(250,"quarter"),(1000,"end"))
    elapsed=0; started=False; out=[]
    for d in advances:
        target=min(2000,elapsed+d)
        for cycle in range(2):
            for at,name in events:
                absolute=cycle*1000+at
                if (not started and absolute==0) or elapsed<absolute<=target:
                    out.append((absolute,cycle,name))
        elapsed=target; started=True
    return out
def sprite_state(raw):
    s=raw.decode("utf-8-sig")
    import re
    regions=[tuple(map(int,m)) for m in re.findall(
        r"region\s*=\s*Rect2\(\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\s*\)",s)]
    require(len(regions)==16 and len(set(regions))==16,"atlas regions")
    require(all(w==h==64 for x,y,w,h in regions),"atlas region size")
    require(s.count("filter_clip = true")==16,"filter_clip")
    import re
    anim=re.findall(r'"name":\s*"(\w+)",\s*"speed":\s*([\d.]+)',s)
    require(len(anim)==4 and all(float(v)==8 for _,v in anim),"animation speed")
    import re
    lists=re.findall(r'"frames":\s*\[([^\]]+)\],\s*"loop":\s*(true|false),\s*"name":\s*"(\w+)",\s*"speed":\s*([\d.]+)',s)
    require(len(lists)==4 and all(loop=="true" and float(speed)==8 for _,loop,_,speed in lists),"sprite loops")
    mapping={name:[int(x)-1 for x in re.findall(r"SubResource\(\s*(\d+)\s*\)",frames)]
             for frames,loop,name,speed in lists}
    require(all(len(v)==4 and all(0<=i<16 for i in v) for v in mapping.values()),"sprite frame references")
    return regions, mapping
def byte(x): return max(0,min(255,int(x+.5)))
def make_tex(shape):
    pts,col=shape
    return [(tuple(col)+(255,)) if inside(pts,x+.5,y+.5) else (0,0,0,0)
            for y in range(H) for x in range(W)]
def texel(tex,x,y):
    return tex[max(0,min(H-1,y))*W+max(0,min(W-1,x))]
def texture_sample(tex,x,y,linear):
    if not linear: return texel(tex,math.floor(x),math.floor(y))
    x-=.5;y-=.5;ix=math.floor(x);iy=math.floor(y);fx=x-ix;fy=y-iy
    samples=((texel(tex,ix,iy),(1-fx)*(1-fy)),(texel(tex,ix+1,iy),fx*(1-fy)),
             (texel(tex,ix,iy+1),(1-fx)*fy),(texel(tex,ix+1,iy+1),fx*fy))
    return tuple(sum(p[k]*w for p,w in samples) for k in range(4))
def render(shapes,textures,pose,mode):
    dx,dy,scale,opacity=pose
    out=bytearray(); alpha=bytearray()
    for y in range(H):
        for x in range(W):
            lx=(x+.5-dx)/scale; ly=(y+.5-dy)/scale
            rgb=list(BG); total=0.
            if 0<=lx<W and 0<=ly<H:
                for (pts,col),tex in zip(shapes,textures):
                    if not (0<=lx<W and 0<=ly<H): continue
                    if mode=="vector":
                        if not inside(pts,lx,ly): continue
                        c=(*col,255)
                    else: c=texture_sample(tex,lx,ly,mode=="linear")
                    a=c[3]/255*opacity
                    rgb=[c[k]*a+rgb[k]*(1-a) for k in range(3)]
                    total=a+total*(1-a)
            out.extend((*map(byte,rgb),255)); alpha.append(byte(total*255))
    return bytes(out),bytes(alpha)
def run():
    old=old_helpers(); data=load()
    shapes=parse_badge(data[BASE+"badge.svg"])
    textures=[make_tex(s) for s in shapes]
    regions,mapping=sprite_state(data[BASE+"actor_frames.tres"])
    floor=ET.fromstring(data[BASE+"floor.svg"])
    from collections import Counter
    floor_counts=dict(Counter(e.tag.rsplit("}",1)[-1] for e in floor.iter()))
    require(inside(((0,0),(4,0),(4,4),(0,4)),2,2),"polygon interior")
    require(not inside(((0,0),(4,0),(4,4),(0,4)),5,2),"polygon exterior")
    require(sample(0)==sample(1000) and sample(2000)==(12,4,.75,.4),"cycle endpoint")
    whole=events_at_advances([2000]); chunks=events_at_advances([0,250,750,0,1000,0])
    require(whole==chunks and len(whole)==6,"event partition or duplicate")
    metrics=[]; sheets=[]; negative_count=0
    for ms in TICKS:
        po=sample(ms)
        frames=[render(shapes,textures,po,m) for m in ("vector","nearest","linear")]
        neg=render(shapes,textures,sample(ms,True),"vector")
        alpha_neg=render(shapes,textures,(*po[:3],1.0),"vector")
        rows=[f[0] for f in frames]+[neg[0]]
        sheets.append(rows)
        d=lambda a,b,ch=4:old.diff(a,b,ch,W,H)
        # SpriteFrames is a separate clock, not driven by vector_player.
        sprite_index=(ms//125)%4
        item=dict(ms=ms,pose=po,sprite_frame=sprite_index,
                  sprite_regions={name:regions[indices[sprite_index]] for name,indices in mapping.items()},
                  sha256={k:sha(v) for k,v in zip(("vector","nearest","linear","step_negative"),rows)},
                  nearest=d(rows[0],rows[1]),linear=d(rows[0],rows[2]),
                  step_negative=d(rows[0],rows[3]),
                  opacity_negative=d(frames[0][0],alpha_neg[0]),
                  opacity_negative_alpha=d(frames[0][1],alpha_neg[1],1),
                  nearest_alpha=d(frames[0][1],frames[1][1],1),
                  linear_alpha=d(frames[0][1],frames[2][1],1))
        negative_count+=bool(item["step_negative"]["divergent_pixels"])
        metrics.append(item)
    require(negative_count>0,"step negative insensitive")
    require(any(m["linear_alpha"]["divergent_pixels"] for m in metrics),"alpha sensitivity")
    # 4 rows, 6 columns per sheet; columns follow TICKS in order.
    images={}
    for start in (0,6):
        group=sheets[start:start+6]
        pixels=b"".join(b"".join(group[col][row][y*W*4:(y+1)*W*4]
                       for col in range(len(group))) for row in range(4) for y in range(H))
        images["sheet-%d.png"%start]=old.png(W*len(group),H*4,pixels)
    result=dict(format="hc256-vector-review/1",archive_sha256=ARCHIVE_SHA,
        source_sha256={n:sha(b) for n,b in data.items()},
        os252_manifest_sha256=OLD_SEAL,os252_helper_sha256=sha((OLD/"animate.py").read_bytes()),
        floor_elements=floor_counts,atlas_regions=regions,animations=mapping,
        event_trace=whole,partition_invariant=True,threshold_per_channel=3,
        frames=metrics,sheets={n:sha(b) for n,b in images.items()},
        runtime_executed=False)
    return result,images
if __name__=="__main__":
    result,images=run()
    encoded=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
    outputs={"metrics.json":encoded,**images}
    if "--check" in sys.argv:
        for n,b in outputs.items(): require((P/n).read_bytes()==b,"output "+n)
    elif "--refresh" in sys.argv:
        prior=json.loads((P/"metrics.json").read_bytes())
        require(set(prior["sheets"])==set(outputs)-{"metrics.json"},"prior output set")
        for n,h in prior["sheets"].items(): require(sha((P/n).read_bytes())==h,"prior sheet "+n)
        for n,b in outputs.items(): (P/n).write_bytes(b)
    else:
        for n,b in outputs.items():
            with (P/n).open("xb") as f:f.write(b)
    print(json.dumps(dict(frames=len(result["frames"]),
          negative_detected=sum(bool(f["step_negative"]["divergent_pixels"]) for f in result["frames"]),
          checked="--check" in sys.argv)))
