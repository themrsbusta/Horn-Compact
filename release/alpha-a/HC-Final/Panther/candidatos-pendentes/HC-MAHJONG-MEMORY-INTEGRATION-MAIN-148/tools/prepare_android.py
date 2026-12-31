"""Prepare a new isolated Windows Android toolchain from pinned official archives."""
import argparse,hashlib,json,stat,urllib.request,zipfile
from pathlib import Path
ITEMS=[
 ("emulator","https://dl.google.com/android/repository/emulator-windows_x64-16970787.zip","d069eab462ea1da4a18e21b0887c4f95ea240ffba26a1760db056a6f1b0c0338"),
 ("image","https://dl.google.com/android/repository/sys-img/google_apis/x86-28_r12.zip","5c5473ca8f214425106fa957e6648068ad949e7cadce3cc0e16549721bfdad3b"),
 ("current","https://dl.google.com/android/repository/platform-tools_r37.0.3-win.zip","89d108360a3bf2924d3bea837239edaccc22fd6ff5befd3787c4348a9fe4f09d")]
def main():
    p=argparse.ArgumentParser();p.add_argument("--stage",type=Path,required=True);a=p.parse_args()
    root=a.stage.resolve()
    if root.exists() or not root.name.endswith(".tempd"):p.error("New .tempd required")
    root.mkdir(parents=True);(root/"stage.json").write_text(json.dumps(dict(owner="Main Panther",purpose="Android toolchain")))
    receipts=[]
    for name,url,expected in ITEMS:
        dest=root/(name+".zip");h=hashlib.sha256();size=0
        with urllib.request.urlopen(url,timeout=90) as src,dest.open("xb") as out:
            while True:
                data=src.read(1048576)
                if not data:break
                out.write(data);h.update(data);size+=len(data)
        if h.hexdigest()!=expected:raise ValueError("SHA256 mismatch: "+name)
        out=root/name;out.mkdir()
        with zipfile.ZipFile(dest) as z:
            for entry in z.infolist():
                rel=Path(entry.filename)
                if rel.is_absolute() or ".." in rel.parts or stat.S_ISLNK(entry.external_attr>>16):raise ValueError("Unsafe member")
            z.extractall(out)
        receipts.append(dict(name=name,url=url,sha256=expected,bytes=size))
    (root/"download-receipt.json").write_text(json.dumps(receipts,indent=2),"utf8")
if __name__=="__main__":main()
