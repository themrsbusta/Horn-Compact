"""Read small verified OS239 raster payloads via SSH; retain only derived results."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile
from PIL import Image, features, __version__ as pillow_version
from analyze import decode, metrics, sheet, sha, require, PNG, JPEG, STEX

ROOT = Path(__file__).resolve().parent
REMOTE = r"""
import base64,hashlib,io,json,pathlib,struct,zipfile
p=pathlib.Path('/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-MEDIA-PROBE-APK-239-37e5a063494676b7-8435d3ad.zip')
sha=lambda b:hashlib.sha256(b).hexdigest()
b=p.read_bytes()
assert sha(b)=='37e5a063494676b77631697ce384b7b806b1aed0a618cb90870b6cb33adbb4cf'
out={}
with zipfile.ZipFile(io.BytesIO(b)) as outer:
 for label,expected in [('os196.apk','cde90b7f6ed91d4a04fe7626e94bf3805fd57a085bf02e7e4b6c01531dc469a3'),('os220.apk','312c1bcbe7077cfb066df8289a297d83a330179828339c517f27d9a613594d02')]:
  name='artifacts/experiments/hc-media-probe-os196-os220-239/'+label
  apk=outer.read(name)
  assert sha(apk)==expected
  with zipfile.ZipFile(io.BytesIO(apk)) as z:
   parts={'raw_jpeg':z.read('assets/raw/color-jpeg.bin')}
   for kind,path,expected_stex in [
    ('png','assets/.import/color.png-8d1faf43719192dc613b9c85ecbda131.stex','db670218ef1549d4bedba97442d374bd6eabf78a2261d44618fed8696780b7db'),
    ('jpeg','assets/.import/color.jpg-c4b2bd175f6b2a62cc83c97ee1c44a26.stex','29150280ffa7dd5d6633f3eefe0abf2e93c8903ad6b7ac5340876ad5cd2f9ad1')]:
    stex=z.read(path)
    assert sha(stex)==expected_stex and stex[:4]==b'GDST' and stex[28:32]==b'PNG '
    size=struct.unpack_from('<I',stex,24)[0]
    assert size+28==len(stex)
    parts[kind]=stex[32:]
   out[label]={k:base64.b64encode(v).decode('ascii') for k,v in parts.items()}
print(json.dumps(out))
"""

def find_png(root):
    # Search only regular local files and members of local ZIPs. Never extract.
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if d not in (".git",".godot","node_modules","__pycache__")
                   and not os.path.islink(os.path.join(base,d))]
        for name in files:
            p=Path(base)/name
            try:
                if p.suffix.lower() in (".zip",".apk"):
                    with zipfile.ZipFile(p) as z:
                        for item in z.infolist():
                            if item.file_size <= 100000 and item.filename.lower().endswith((".png",".bin")):
                                data=z.read(item)
                                if sha(data)==PNG:
                                    return str(p)+"!/"+item.filename,data
                elif p.stat().st_size <= 100000:
                    with p.open("rb") as f:
                        if f.read(8) != b"\x89PNG\r\n\x1a\n":
                            continue
                        f.seek(0);data=f.read()
                    if sha(data)==PNG:
                        return str(p),data
            except (OSError,zipfile.BadZipFile,RuntimeError):
                continue
    return None, None

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--replace",action="store_true")
    args=parser.parse_args()
    require(features.check_codec("jpg") and features.check_codec("zlib"),"Pillow sem JPEG/zlib")
    ssh="C:/Windows/System32/OpenSSH/ssh.exe"
    result=subprocess.run([ssh,"-o","BatchMode=yes","-o","ConnectTimeout=5",
                           "192.168.0.17","python3 -B -"],
                          input=REMOTE.encode(),capture_output=True,timeout=90,check=True)
    encoded=json.loads(result.stdout)
    images={}
    hashes={}
    expected={"raw_jpeg":JPEG,"png":"7dcc13c3520d6cb7f07b2a4174f75ab588b6d120e35a7976f385d03615fc63fe",
              "jpeg":"ba6cd62204d91666db2f77e408a16d3ca40e6867f4d5e8fdb9efc81b383f354f"}
    for label,parts in encoded.items():
        images[label]={};hashes[label]={}
        for kind,value in parts.items():
            b=base64.b64decode(value,validate=True)
            require(sha(b)==expected[kind],"Hash divergente: "+kind)
            im=decode(b)
            require(im.size==(16,16),"Dimensoes")
            images[label][kind]=im;hashes[label][kind]=sha(b)
    a,b=images["os196.apk"],images["os220.apk"]
    report={"pillow":pillow_version,"payload_sha256":hashes,
            "cross_profile":{k:metrics(a[k],b[k]) for k in a},
            "jpeg_original_vs_import":metrics(a["raw_jpeg"],a["jpeg"]),
            "alpha":{label:{kind:{"min":im.getchannel("A").getextrema()[0],
                                  "max":im.getchannel("A").getextrema()[1],
                                  "nonopaque_pixels":sum(v<255 for v in im.getchannel("A").getdata())}
                            for kind,im in profile.items()} for label,profile in images.items()}}
    rows=[("JPEG",[("Original JPEG",a["raw_jpeg"]),("OS196 STEX",a["jpeg"]),("OS220 STEX",b["jpeg"])]),
          ("PNG",[("OS196 STEX",a["png"]),("OS220 STEX",b["png"])])]
    location,raw=find_png(Path("G:/Horn-Compact"))
    report["original_png_location"]=location
    if raw:
        original=decode(raw)
        require(original.size==(16,16),"Dimensoes PNG original")
        report["png_original_vs_import"]=metrics(original,a["png"])
        rows[1][1].insert(0,("Original PNG",original))
    else:
        report["png_original_vs_import"]=None
    report["scale_diagnostics"]={}
    for kind in ("png","jpeg"):
        for name,mode in (("nearest",Image.Resampling.NEAREST),("bilinear",Image.Resampling.BILINEAR)):
            x,y=(profile[kind].resize((32,32),mode) for profile in (a,b))
            report["scale_diagnostics"][kind+"_"+name]=metrics(x,y)
    out=ROOT/"visual-results"
    scale_rows=[]
    for name,mode in (("nearest",Image.Resampling.NEAREST),("bilinear",Image.Resampling.BILINEAR)):
        scaled=[im.resize((32,32),mode) for im in (a["raw_jpeg"],a["jpeg"],b["jpeg"])]
        report["scale_diagnostics"]["jpeg_reference_vs_import_"+name]=metrics(scaled[0],scaled[1])
        scale_rows.append((name,[("JPEG original",scaled[0]),("OS196 STEX",scaled[1]),("OS220 STEX",scaled[2])]))
        scale_rows.append((name+" PNG",[(name+" OS196",a["png"].resize((32,32),mode)),
                                        (name+" OS220",b["png"].resize((32,32),mode))]))
    out.mkdir(exist_ok=args.replace)
    sheet(rows,out/"comparison.png",replace=args.replace)
    sheet(scale_rows,out/"scale.png",replace=args.replace)
    with (out/"metrics.json").open("w" if args.replace else "x",encoding="utf8") as f:
        json.dump(report,f,indent=2,ensure_ascii=False);f.write("\n")
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__":
    main()
