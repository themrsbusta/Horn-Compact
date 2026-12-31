"""Publish an immutable Panther board state to the private Argos directory."""
import hashlib, os, re, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
REMOTE="/home/busta/armazenamento/HD-NTFS/Horn-Compact"
SSH="C:/Windows/System32/OpenSSH/ssh.exe"
SFTP="C:/Windows/System32/OpenSSH/sftp.exe"
HOST="busta@192.168.0.17"
HIDDEN=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
def main():
    p=Path(sys.argv[1]).resolve()
    if p.parent!=ROOT or not re.fullmatch(r"state-(accepted|completed)\.yaml",p.name): raise ValueError("Unexpected state")
    digest=hashlib.sha256(p.read_bytes()).hexdigest()
    target=REMOTE+"/HC-PANTHER-STATE-102-"+p.stem+"-"+digest[:12]+".yaml"
    opts=["-o","BatchMode=yes","-o","ConnectTimeout=10",HOST]
    def remote(cmd):
        r=subprocess.run([SSH]+opts+[cmd],capture_output=True,timeout=120,creationflags=HIDDEN)
        if r.returncode: raise RuntimeError(r.stderr.decode(errors="replace"))
        return r.stdout.decode().strip()
    found=remote("if test -e "+target+"; then sha256sum "+target+"; fi")
    if found:
        if found.split()[0]!=digest: raise ValueError("Conflicting destination")
    else:
        r=subprocess.run([SFTP,"-b","-"]+opts,input=('put "'+p.as_posix()+'" "'+target+'"\n').encode(),
                         capture_output=True,timeout=120,creationflags=HIDDEN)
        if r.returncode: raise RuntimeError(r.stderr.decode(errors="replace"))
    result=remote("sha256sum "+target)
    if result.split()[0]!=digest: raise ValueError("Remote hash mismatch")
    print(result)
if __name__=="__main__":main()
