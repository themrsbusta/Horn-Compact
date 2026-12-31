"""Compare OS256 originals with OS239 imported textures. Read-only SSH, in-memory payloads."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont, features, __version__ as pillow_version

# Reuse the previous auditor's pixel and edge metrics without changing it.
dependency=Path("G:/Horn-Compact/HC-RASTER-IMPORT-AUDIT-PANTHER-B-247/analyze.py")
if hashlib.sha256(dependency.read_bytes()).hexdigest() != "15bdc79c212626a01afea8427a846680cd6e743b85f1557943ab13ae1d99517a":
    raise ValueError("Auditor OS247 divergente")
sys.path.insert(0, str(dependency.parent))
from analyze import decode, metrics, sha, require

ROOT=Path(__file__).resolve().parent
SOURCE={"png":"2a479a03a70b65f8ff029b846a891a1a68a57ceca78758825c1e61e1c362bba2",
        "jpeg":"77981df980288d2ae11a87792d22b623122674266e2a6b8ef370f8e7462e20d1"}
IMPORTED={"png":"7dcc13c3520d6cb7f07b2a4174f75ab588b6d120e35a7976f385d03615fc63fe",
          "jpeg":"ba6cd62204d91666db2f77e408a16d3ca40e6867f4d5e8fdb9efc81b383f354f"}
REMOTE=r"""
import base64,hashlib,io,json,pathlib,struct,zipfile
root=pathlib.Path('/home/busta/armazenamento/HD-NTFS/Horn-Compact')
sha=lambda b:hashlib.sha256(b).hexdigest()
def bundle(name,expected):
 b=(root/name).read_bytes()
 assert sha(b)==expected
 return zipfile.ZipFile(io.BytesIO(b))
def enc(b):return base64.b64encode(b).decode('ascii')
out={}
with bundle('HC-GC-ART-INPUTS-256-5a5b88b3a6e85f5a-88b34c46.zip','5a5b88b3a6e85f5a7f1b575362a8b48fe7c0f7e4f0b471604be3d9504fcb49e7') as z:
 manifest=json.loads(z.read('docs/hc-art-inputs-256.json'))['files']
 for kind,ext in [('png','png'),('jpeg','jpg')]:
  name='docs/agents/gc-c-231-lean-runtime/fixture/assets/color.'+ext
  b=z.read(name)
  assert sha(b)==manifest[name]['sha256'] and len(b)==manifest[name]['bytes']
  out['source_'+kind]=enc(b)
 # Source files and import sidecars exist. No imported STEX for sprite25d in OS256.
 out['sprite_inventory']=[n for n in z.namelist() if n.startswith('benchmarks/mahjong36/sprite25d/assets/') and n.endswith(('.png','.jpg','.stex'))]
with bundle('HC-GC-MEDIA-PROBE-APK-239-37e5a063494676b7-8435d3ad.zip','37e5a063494676b77631697ce384b7b806b1aed0a618cb90870b6cb33adbb4cf') as z:
 for label,pin in [('os196','cde90b7f6ed91d4a04fe7626e94bf3805fd57a085bf02e7e4b6c01531dc469a3'),('os220','312c1bcbe7077cfb066df8289a297d83a330179828339c517f27d9a613594d02')]:
  apk=z.read('artifacts/experiments/hc-media-probe-os196-os220-239/'+label+'.apk')
  assert sha(apk)==pin
  with zipfile.ZipFile(io.BytesIO(apk)) as a:
   for kind,path in [('png','assets/.import/color.png-8d1faf43719192dc613b9c85ecbda131.stex'),('jpeg','assets/.import/color.jpg-c4b2bd175f6b2a62cc83c97ee1c44a26.stex')]:
    b=a.read(path)
    assert b[:4]==b'GDST' and b[28:32]==b'PNG ' and struct.unpack_from('<I',b,24)[0]+28==len(b)
    out[label+'_'+kind]=enc(b[32:])
   assert a.read('assets/raw/color-jpeg.bin')==base64.b64decode(out['source_jpeg'])
   out[label+'_sprite_entries']=[n for n in a.namelist() if 'sprite25d' in n or any(v in n for v in ('badge.png-','badge.jpg-','actor.png-','pillar.png-'))]
print(json.dumps(out))
"""

def font(size):
    p=Path("C:/Windows/Fonts/segoeui.ttf")
    return ImageFont.truetype(str(p),size) if p.exists() else ImageFont.load_default()

def render(rows,path,replace=False):
    cell=250; h=260
    canvas=Image.new("RGB",(cell*3,h*len(rows)),"#222832")
    d=ImageDraw.Draw(canvas)
    for y,(label,ims) in enumerate(rows):
        d.text((10,y*h+4),label,font=font(17),fill="white")
        for x,(title,im) in enumerate(ims):
            left=x*cell+10
            d.text((left,y*h+30),title,font=font(14),fill="#d2dbe5")
            im=im.resize((192,192),Image.Resampling.NEAREST)
            bg=Image.new("RGBA",im.size,"#565e68")
            bd=ImageDraw.Draw(bg)
            for yy in range(0,192,12):
                for xx in range(0,192,12):
                    if (xx//12+yy//12)%2:bd.rectangle((xx,yy,xx+11,yy+11),fill="#78828d")
            bg.alpha_composite(im)
            canvas.paste(bg.convert("RGB"),(left,y*h+55))
    with path.open("wb" if replace else "xb") as f:canvas.save(f,format="PNG")

def alpha(im):
    a=im.getchannel("A")
    return {"range":list(a.getextrema()),"nonopaque":sum(v<255 for v in a.getdata())}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--replace",action="store_true")
    args=ap.parse_args()
    require(features.check_codec("jpg") and features.check_codec("zlib"),"JPEG/zlib indisponivel")
    r=subprocess.run(["C:/Windows/System32/OpenSSH/ssh.exe","-o","BatchMode=yes","-o","ConnectTimeout=5",
                      "192.168.0.17","python3 -B -"],input=REMOTE.encode(),capture_output=True,timeout=90,check=True)
    data=json.loads(r.stdout)
    images={}; hashes={}
    for kind in ("png","jpeg"):
        for prefix,pins in (("source",SOURCE),("os196",IMPORTED),("os220",IMPORTED)):
            name=prefix+"_"+kind
            raw=base64.b64decode(data[name],validate=True)
            require(sha(raw)==pins[kind],"Hash divergente: "+name)
            images[name]=decode(raw);hashes[name]=sha(raw)
            require(images[name].size==(16,16),"Dimensoes inesperadas")
    require(not data["os196_sprite_entries"] and not data["os220_sprite_entries"],"Revisar pares sprite")
    report={"pillow":pillow_version,"sha256":hashes,
            "source_bundle_sha256":"5a5b88b3a6e85f5a7f1b575362a8b48fe7c0f7e4f0b471604be3d9504fcb49e7",
            "apk_bundle_sha256":"37e5a063494676b77631697ce384b7b806b1aed0a618cb90870b6cb33adbb4cf",
            "alpha":{n:alpha(im) for n,im in images.items()},"comparisons":{},"scale":{},
            "sprite25d":"Sem STEX correspondente no bundle OS256 ou nos APKs OS239; excluido da comparacao.",
            "sprite_sources":data["sprite_inventory"]}
    rows=[];scaled_rows=[]
    for kind in ("png","jpeg"):
        src=images["source_"+kind];a=images["os196_"+kind];b=images["os220_"+kind]
        report["comparisons"][kind]={"source_vs_196":metrics(src,a),"source_vs_220":metrics(src,b),
                                      "196_vs_220":metrics(a,b)}
        rows.append((kind.upper()+" | 16 x 16",[("Original",src),("OS196 STEX",a),("OS220 STEX",b)]))
        for label,mode in (("nearest",Image.Resampling.NEAREST),("bilinear",Image.Resampling.BILINEAR)):
            x,y,z=(im.resize((32,32),mode) for im in (src,a,b))
            report["scale"][kind+"_"+label]={"source_vs_196":metrics(x,y),"196_vs_220":metrics(y,z)}
            scaled_rows.append((kind.upper()+" | "+label+" 2x",[("Original",x),("OS196 STEX",y),("OS220 STEX",z)]))
    args.output.mkdir(parents=True,exist_ok=args.replace)
    render(rows,args.output/"comparison.png",args.replace)
    render(scaled_rows,args.output/"scale.png",args.replace)
    with (args.output/"metrics.json").open("w" if args.replace else "x",encoding="utf8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False);f.write("\n")
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__":main()
