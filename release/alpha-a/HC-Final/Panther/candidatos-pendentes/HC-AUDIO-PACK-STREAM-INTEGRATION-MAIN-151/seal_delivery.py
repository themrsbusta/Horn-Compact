"""Seal Main Panther deliverables without modifying helper projects."""
from pathlib import Path
import hashlib,stat
BASE=Path("G:/Horn-Compact")
NAMES=['HC-AUDIO-LIFECYCLE-INTEGRATION-MAIN-144',
'HC-SVG-ATLAS-ALPHA-INTEGRATION-MAIN-145',
'HC-MAHJONG-MEMORY-INTEGRATION-MAIN-148',
'HC-AUDIO-PACK-STREAM-INTEGRATION-MAIN-151']
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""):h.update(b)
 return h.hexdigest()
for name in NAMES:
 root=BASE/name;manifest=root/"SHA256SUMS"
 if manifest.exists():raise ValueError("Manifest already exists: "+name)
 files=[]
 for p in sorted(root.rglob("*")):
  st=p.lstat()
  if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:raise ValueError("Reparse "+str(p))
  if p.is_file():files.append(p)
 text="".join(sha(p)+"  "+p.relative_to(root).as_posix()+"\\n" for p in files)
 text=text.replace("\\n","\n")
 with manifest.open("x",encoding="utf8",newline="\n") as f:f.write(text)
 for line in manifest.read_text(encoding="utf8").splitlines():
  h,n=line.split("  ",1)
  if sha(root/n)!=h:raise ValueError("Hash mismatch "+n)
 print(name,len(files),sha(manifest))
