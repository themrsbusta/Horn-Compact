"""Transfer only the authorized reference APK from Argos into the isolated stage."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys

STAGE=Path("G:/Horn-Compact/HC-ANDROID-DEX-SHRINK-RUN-MAIN-222.tempd")
ARCHIVE="/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-MAHJONG-PAIR-208-1a61be0bec8183a2-207336cc.zip"
ARCHIVE_SHA="1a61be0bec8183a2722bac585854760c0b97b3af44cb665f503a2fb842e20459"
MEMBER="artifacts/experiments/hc-mahjong-os173-os181-208/reference-os173.apk"
APK_SHA="3204f9e012f3fdd764f7a17ce0243cd10afb44f14e57765a5fc1152638e55a31"
REMOTE=r'''
import hashlib,zipfile,sys
p,pin,member=sys.argv[1:]
with open(p,"rb") as f:
 h=hashlib.sha256()
 for b in iter(lambda:f.read(1048576),b""):h.update(b)
assert h.hexdigest()==pin
with zipfile.ZipFile(p) as z:sys.stdout.buffer.write(z.read(member))
'''


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--stage",type=Path,default=STAGE)
    args=ap.parse_args()
    root=args.stage.resolve()
    if not root.name.endswith(".tempd"):
        raise ValueError("Stage must end in .tempd")
    stage=json.loads((root/"stage.json").read_text(encoding="utf8"))
    if stage["owner"]!="Panther" or stage["task"]!="HC-ANDROID-DEX-SHRINK-222":
        raise ValueError("Unexpected stage")
    target=root/"reference.apk"
    if target.exists():
        raise FileExistsError(target)
    command="python3 -c "+shlex.quote(REMOTE)+" "+" ".join(map(shlex.quote,(ARCHIVE,ARCHIVE_SHA,MEMBER)))
    r=subprocess.run(["C:/Windows/System32/OpenSSH/ssh.exe","-o","BatchMode=yes",
        "-o","ConnectTimeout=10","busta@192.168.0.17",command],capture_output=True,
        timeout=180,creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors="replace"))
    if hashlib.sha256(r.stdout).hexdigest()!=APK_SHA:
        raise ValueError("Reference APK hash differs")
    with target.open("xb") as f:
        f.write(r.stdout)
    print("Verified reference APK",APK_SHA,len(r.stdout))


if __name__=="__main__":
    main()
