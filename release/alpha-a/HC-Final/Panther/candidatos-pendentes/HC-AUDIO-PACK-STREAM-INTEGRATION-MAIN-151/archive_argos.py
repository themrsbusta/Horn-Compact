"""Transfer sealed private Horn Compact projects to Argos without overwriting existing files."""
import hashlib,os,shlex,stat,subprocess
from pathlib import Path
BASE=Path("G:/Horn-Compact")
REMOTE="/home/busta/armazenamento/HD-NTFS/Horn-Compact"
NAMES=[
 "HC-AUDIO-LIFECYCLE-INTEGRATION-MAIN-144","HC-SVG-ATLAS-ALPHA-INTEGRATION-MAIN-145",
 "HC-MAHJONG-MEMORY-INTEGRATION-MAIN-148","HC-AUDIO-PACK-STREAM-INTEGRATION-MAIN-151",
 "HC-AUDIO-LIFECYCLE-PANTHER-B-144","HC-SVG-ATLAS-ALPHA-PANTHER-C-145",
 "HC-AUDIO-LIFECYCLE-AUDIT-PANTHER-B-144","HC-SVG-ATLAS-ALPHA-AUDIT-PANTHER-C-145"]
SSH="C:/Windows/System32/OpenSSH/ssh.exe";SFTP="C:/Windows/System32/OpenSSH/sftp.exe"
OPTS=["-o","BatchMode=yes","-o","ConnectTimeout=10","busta@192.168.0.17"]
FLAGS=subprocess.CREATE_NO_WINDOW
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1048576),b""):h.update(b)
 return h.hexdigest()
def ssh(cmd):
 r=subprocess.run([SSH,*OPTS,cmd],capture_output=True,timeout=600,creationflags=FLAGS)
 if r.returncode:raise RuntimeError(r.stderr.decode(errors="replace"))
 return r.stdout.decode("utf8")
def local(root):
 expected={}
 for line in (root/"SHA256SUMS").read_text(encoding="utf8").splitlines():
  digest,rel=line.split("  ",1)
  if Path(rel).is_absolute() or ".." in Path(rel).parts or rel in expected or sha(root/rel)!=digest:
   raise ValueError("Invalid manifest "+rel)
  expected[rel]=digest
 actual=set()
 for p in root.rglob("*"):
  s=p.lstat()
  if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&0x400:raise ValueError("Reparse "+str(p))
  if p.is_file():actual.add(p.relative_to(root).as_posix())
 if actual!=set(expected)|{"SHA256SUMS"}:raise ValueError("Unexpected local files "+root.name)
 expected["SHA256SUMS"]=sha(root/"SHA256SUMS")
 return expected
def inventory(targets):
 cmds=[]
 for target in targets:
  q=shlex.quote(target)
  cmds.append("printf '%s\\n' "+shlex.quote("BEGIN "+target)+
   "; if test -L "+q+"; then exit 9; elif test -d "+q+
   "; then find "+q+" -type l -print; find "+q+" -type f -exec sha256sum {} +; elif test -e "+q+"; then exit 9; fi")
 out=ssh("set -e; "+"; ".join(cmds));data={t:{} for t in targets};current=None
 for line in out.splitlines():
  if line.startswith("BEGIN "):
   current=line[6:]
   if current not in data:raise ValueError("Unexpected inventory")
   continue
  h,sep,path=line.partition("  ")
  if current is None or not sep or len(h)!=64 or not path.startswith(current+"/"):raise ValueError("Unexpected remote link or path")
  data[current][path[len(current)+1:]]=h
 return data
def main():
 entries={n:local(BASE/n) for n in NAMES}
 targets={n:REMOTE+"/"+n for n in NAMES}
 found=inventory(list(targets.values()))
 conflicts=[n for n,t in targets.items() if any(entries[n].get(k)!=v for k,v in found[t].items())]
 if conflicts:
  for n in conflicts:targets[n]+="-"+entries[n]["SHA256SUMS"][:8]
  alternate=inventory([targets[n] for n in conflicts]);found.update(alternate)
  for n in conflicts:
   if any(entries[n].get(k)!=v for k,v in found[targets[n]].items()):raise ValueError("Conflicting destination "+n)
 dirs=set();commands=[]
 for n,target in targets.items():
  dirs.add(target)
  for rel in sorted(entries[n]):
   if any(c in rel for c in '\n\r"*?[]\\'):raise ValueError("Unsupported filename "+rel)
   parent=Path(rel).parent
   while str(parent)!=".":dirs.add(target+"/"+parent.as_posix());parent=parent.parent
   if rel not in found[target]:
    commands.append('put "'+(BASE/n/rel).as_posix()+'" "'+target+"/"+rel+'"')
 ssh("mkdir -p "+" ".join(shlex.quote(d) for d in sorted(dirs,key=len)))
 if commands:
  r=subprocess.run([SFTP,"-b","-",*OPTS],input=("\n".join(commands)+"\n").encode(),capture_output=True,
                   timeout=1200,creationflags=FLAGS)
  if r.returncode:raise RuntimeError(r.stderr.decode(errors="replace"))
 cmd="set -e; "+"; ".join("(cd "+shlex.quote(t)+" && sha256sum -c --quiet SHA256SUMS && sha256sum SHA256SUMS)" for t in targets.values())
 print(ssh(cmd),end="")
if __name__=="__main__":main()

