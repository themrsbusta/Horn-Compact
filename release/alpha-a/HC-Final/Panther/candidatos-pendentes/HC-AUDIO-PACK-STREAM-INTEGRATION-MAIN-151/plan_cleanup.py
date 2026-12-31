"""Plan and verify approved cleanup of Main Panther's OS144/145/148/151 work."""
import argparse,hashlib,json,socket,stat
from pathlib import Path
BASE=Path("G:/Horn-Compact").resolve()
CONFIG=Path("C:/Users/Busta/Documents/ChatGPT/PC Local - RyzenNavi/CleanUp-Express/companion_config.json")
GROUPS={
 "144":("HC-AUDIO-LIFECYCLE-INTEGRATION-MAIN-144",[
 "HC-ANDROID-BUILD-MAIN-144.tempd","HC-ANDROID-BUILD-FILE-MAIN-144.tempd",
 "HC-ANDROID-CAPTURE-MAIN-144.tempd","HC-ANDROID-CAPTURE-RETRY-MAIN-144.tempd",
 "HC-ANDROID-CAPTURE-LEAN-MAIN-144.tempd","HC-ANDROID-CAPTURE-VERIFIED-MAIN-144.tempd",
 "HC-ANDROID-FILES-CAPTURE-MAIN-144.tempd"],["HC-AUDIO-LIFECYCLE-INTEGRATION-MAIN-144/plan_cleanup.py"]),
 "145":("HC-SVG-ATLAS-ALPHA-INTEGRATION-MAIN-145",[
 "HC-ANDROID-AVD-MAIN-144-145.tempd","HC-ANDROID-BUILD-MAIN-145.tempd",
 "HC-ANDROID-BUILD-FILE-MAIN-145.tempd","HC-ANDROID-CAPTURE-MAIN-145.tempd"],["HC-SVG-ATLAS-ALPHA-INTEGRATION-MAIN-145/plan_cleanup.py"]),
 "148":("HC-MAHJONG-MEMORY-INTEGRATION-MAIN-148",[
 "HC-INPUT-MAIN-148-151.tempd","HC-ANDROID-SIGNER-MAIN-148.tempd",
 "HC-MAHJONG-TIMELINE-CAPTURE-MAIN-148.tempd","HC-MAHJONG-TIMELINE-R1-MAIN-148.tempd"],[
 "HC-MAHJONG-MEMORY-INTEGRATION-MAIN-148/build_android.py"]),
 "151":("HC-AUDIO-PACK-STREAM-INTEGRATION-MAIN-151",[
 "HC-ANDROID-AVD-MAIN-148-151.tempd","HC-ANDROID-AVD-MAIN-151.tempd",
 "HC-ANDROID-BUILD-MAIN-151.tempd","HC-AUDIO-PACK-CAPTURE-MAIN-151.tempd",
 "HC-ANDROID-TOOLCHAIN-MAIN-144-145.tempd"],[])}
def enc(x):return (json.dumps(x,indent=2,ensure_ascii=False)+"\n").encode()
def sha(p):
 h=hashlib.sha256()
 with p.open("rb") as f:
  for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
 return h.hexdigest()
def no_active():
 for port in (5039,5582,5583):
  with socket.socket() as s:
   if s.connect_ex(("127.0.0.1",port))==0:raise RuntimeError("Test port active "+str(port))
def inspect(task):
 project,trees,extra=GROUPS[task];files=[];dirs=[]
 def visit(p):
  s=p.lstat()
  if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&0x400:raise ValueError("Reparse "+str(p))
  if "\n" in str(p) or "\r" in str(p):raise ValueError("Invalid path")
  if stat.S_ISDIR(s.st_mode):
   for child in sorted(p.iterdir()):visit(child)
   dirs.append(str(p))
  elif stat.S_ISREG(s.st_mode):
   row=dict(path=str(p),bytes=s.st_size,mtime_ns=s.st_mtime_ns)
   if s.st_size<=1024*1024:row["sha256"]=sha(p)
   files.append(row)
  else:raise ValueError("Unexpected type "+str(p))
 for name in trees:
  p=BASE/name
  if p.parent!=BASE or not name.endswith(".tempd") or not (p/"stage.json").is_file():raise ValueError("Missing marker "+name)
  marker=json.loads((p/"stage.json").read_text(encoding="utf-8-sig"))
  if marker.get("owner","Main Panther")!="Main Panther":raise ValueError("Unexpected owner")
  visit(p)
 for rel in extra:
  p=BASE/rel
  allowed={"HC-AUDIO-LIFECYCLE-INTEGRATION-MAIN-144/plan_cleanup.py","HC-SVG-ATLAS-ALPHA-INTEGRATION-MAIN-145/plan_cleanup.py","HC-MAHJONG-MEMORY-INTEGRATION-MAIN-148/build_android.py"}
  if rel not in allowed or not p.is_file():raise ValueError("Unexpected extra")
  visit(p)
 dirs.sort(key=lambda p:(-len(Path(p).parts),p))
 return dict(project="Horn Compact",task=task,owner="Main Panther",status="planned",files=files,directories_after_files=dirs)
def main():
 p=argparse.ArgumentParser();p.add_argument("--mode",choices=("plan","prepare","finish"),required=True);a=p.parse_args()
 root=BASE/"cleanup.yaml";no_active()
 if a.mode=="plan":
  if json.loads(root.read_text(encoding="utf-8-sig")).get("status")!="completed":raise ValueError("Another cleanup pending")
  plans={t:inspect(t) for t in GROUPS}
  snapshot=dict(format="hc-shared-cleanup/1",projects=plans)
  raw=enc(snapshot);digest=hashlib.sha256(raw).hexdigest()
  snap=BASE/("cleanup-executed-main151-"+digest[:12]+".yaml")
  with snap.open("xb") as f:f.write(raw)
  for t,plan in plans.items():
   out=BASE/GROUPS[t][0]
   (out/"cleanup.yaml").write_bytes(enc(plan));(out/"cleanup-executed.yaml").write_bytes(enc(plan))
  root.write_bytes(enc(dict(project="Horn Compact",task="144-145-148-151",status="planned",
                            snapshot=str(snap),snapshot_sha256=digest)))
  print("PLAN",sum(len(x["files"]) for x in plans.values()),sum(len(x["directories_after_files"]) for x in plans.values()),digest)
  return
 state=json.loads(root.read_text(encoding="utf-8-sig"));snap=Path(state["snapshot"])
 if sha(snap)!=state["snapshot_sha256"]:raise ValueError("Snapshot mismatch")
 plans=json.loads(snap.read_text(encoding="utf-8"))["projects"]
 cfg=json.loads(CONFIG.read_text(encoding="utf-8-sig"));exe=(CONFIG.parent/cfg["app_path"]).resolve()
 if exe!=(CONFIG.parent/"dist/CleanUpExpress.exe").resolve() or not exe.is_file():raise ValueError("Unexpected cleanup executable")
 listing=exe.parent/"lista.txt"
 if a.mode=="prepare":
  if listing.read_text(encoding="utf-8-sig").strip():raise ValueError("Cleanup list not empty")
  if any(inspect(t)!=plans[t] for t in GROUPS):raise ValueError("Targets changed")
  files=[r["path"] for v in plans.values() for r in v["files"]]
  dirs=[r for v in plans.values() for r in v["directories_after_files"]]
  dirs.sort(key=lambda p:(-len(Path(p).parts),p))
  targets=files+dirs
  if len(targets)!=len(set(targets)):raise ValueError("Duplicate target")
  listing.write_text("\n".join(targets)+"\n",encoding="utf-8")
  print("PREPARED",len(targets),str(listing));return
 conclusion=(exe.parent/"conclusion.txt").read_text(encoding="utf-8-sig")
 if "status: completed" not in conclusion or listing.read_text(encoding="utf-8-sig").strip():raise ValueError("Cleanup not completed")
 remaining=[n for v in plans.values() for n in [r["path"] for r in v["files"]]+v["directories_after_files"] if Path(n).exists()]
 if remaining:raise ValueError("Targets remain "+repr(remaining[:5]))
 receipts={}
 for t,plan in plans.items():
  out=BASE/GROUPS[t][0]
  receipt=dict(format="hc-cleanup-result/1",task=t,status="completed",files=len(plan["files"]),
               directories=len(plan["directories_after_files"]),all_targets_absent=True,
               snapshot=str(snap),snapshot_sha256=state["snapshot_sha256"],conclusion=conclusion)
  (out/"cleanup-result.json").write_bytes(enc(receipt))
  (out/"cleanup.yaml").write_bytes(enc(dict(project="Horn Compact",task=t,status="completed",files=[],
                    directories_after_files=[],receipt="cleanup-result.json",snapshot_sha256=state["snapshot_sha256"])))
  receipts[t]=dict(files=receipt["files"],directories=receipt["directories"])
 root.write_bytes(enc(dict(project="Horn Compact",task="144-145-148-151",status="completed",
                            snapshot=str(snap),snapshot_sha256=state["snapshot_sha256"],receipts=receipts)))
 print("FINISHED",json.dumps(receipts))
if __name__=="__main__":main()

