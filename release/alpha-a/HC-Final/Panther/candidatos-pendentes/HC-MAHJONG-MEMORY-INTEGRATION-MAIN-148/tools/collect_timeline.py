"""Run OS148 matched APKs on the owned AVD and collect monotonic PSS timelines."""
import argparse,hashlib,json,math,os,re,shutil,subprocess,time,zipfile
from pathlib import Path
from collect_android import Device,check,FLAGS,write
from android_memory import parse_meminfo
ROOT=Path(__file__).resolve().parents[1]
PKG="com.panthera.hc.sdkconsumer"
ACT="com.panthera.hc.sdkconsumer.GodotApp"
EXPECTED={
 "stock":("f936884b93ad4277f3ccb49cf3632de9c2e2d7b484b33a7e268a5159be9e6275","558fea8535ba33f28c51500be1e0b1e10fb3ae3c04e2566b9c7204f1c1e7b4ad"),
 "v17":("827dc1d6601a36f048f667378c9be404d6da85c04976dabe68b97208988faa3d","377319d62fdf7775cebbe5976cc448ccaaa0ef5b5e4a4a238d9b5d0c21621f19")}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def identity():
 payloads={}
 for name,(apksha,nativesha) in EXPECTED.items():
  p=ROOT/"inputs"/(name+".apk")
  if sha(p)!=apksha:raise ValueError("APK identity "+name)
  with zipfile.ZipFile(p) as z:
   if hashlib.sha256(z.read("lib/armeabi-v7a/libgodot_android.so")).hexdigest()!=nativesha:raise ValueError("Native identity")
   payloads[name]={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()
        if not n.endswith("/") and not n.startswith("lib/") and not n.upper().startswith("META-INF/")}
 if payloads["stock"]!=payloads["v17"]:raise ValueError("Different non-native payloads")
 return payloads
def frames(log):
 chunks={}
 for m in re.finditer(r"HC_FRAME_SAMPLES (\{[^\r\n]*\})",log):
  x=json.loads(m[1]);i=x["index"];v=x["values_ms"]
  if i in chunks or not v or any(type(t) not in (float,int) or not math.isfinite(t) or t<=0 for t in v):
   raise ValueError("Invalid frame chunk")
  chunks[i]=v
 out=[]
 for i,v in sorted(chunks.items()):
  if i!=len(out):raise ValueError("Missing frame chunk")
  out.extend(v)
 if len(out)!=900:raise ValueError("Expected 900 frames, got "+str(len(out)))
 return out
def installed(d):
 p=d.shell("pm","path",PKG,ok=False)
 if not p.startswith("package:"):return None
 path=p.splitlines()[0][8:]
 if not re.fullmatch(r"/data/app/[A-Za-z0-9_~+./=-]+/base\.apk",path):raise ValueError("Unexpected APK path")
 h=d.shell("sha256sum",path).split()[0]
 if len(h)!=64:raise ValueError("Missing installed hash")
 return h
def one(d,session,stage,index,name,sampled):
 check(session)
 out=stage/("%02d-%s-%s"%(index,name,"sampled" if sampled else "baseline"));out.mkdir()
 apk=ROOT/"inputs"/(name+".apk")
 d.shell("am","force-stop",PKG)
 result=d.run("install","-r",apk,timeout=120)
 if "Success" not in result or installed(d)!=EXPECTED[name][0]:raise RuntimeError("Install identity")
 event=[];begin=time.monotonic_ns();marker=None;pid=None
 with (out/"live-logcat.txt").open("xb",buffering=0) as f:
  lp=subprocess.Popen(d.cmd+["logcat","-v","raw","-T","1","-s","godot:I","AndroidRuntime:E","libc:E"],
                      env=d.env,stdout=f,stderr=subprocess.STDOUT,creationflags=FLAGS)
  try:
   launch=d.shell("am","start","-W","-n",PKG+"/"+ACT)
   launch_ns=time.monotonic_ns()-begin
   if "Error" in launch:raise RuntimeError(launch)
   pid=d.shell("pidof",PKG,ok=False)
   if not pid.isdigit():raise RuntimeError("Process absent after launch")
   due=[0,5,12,22] if sampled else []
   until=time.monotonic()+180
   while time.monotonic()<until:
    text=(out/"live-logcat.txt").read_text(encoding="utf8",errors="replace")
    now=time.monotonic_ns()
    if marker is None and "HC_SERVICES " in text:marker=now
    if marker is not None and due and (now-marker)/1e9>=due[0]:
     target=due.pop(0)
     if d.shell("pidof",PKG,ok=False)!=pid:raise RuntimeError("Process changed before PSS")
     start=time.monotonic_ns()
     mem=d.shell("dumpsys","meminfo",PKG,timeout=45)
     end=time.monotonic_ns()
     file="meminfo-%02d.txt"%target
     (out/file).write_text(mem+"\n",encoding="utf8")
     parsed=parse_meminfo(mem,PKG)
     if str(parsed["pid"])!=pid or d.shell("pidof",PKG,ok=False)!=pid:raise RuntimeError("PID changed during PSS")
     event.append(dict(target_s=target,from_launch_ms=(start-begin)/1e6,
          from_services_ms=(start-marker)/1e6,collection_ms=(end-start)/1e6,raw=file,**parsed))
    if "HC_BENCHMARK " in text:break
    if lp.poll() is not None:raise RuntimeError("logcat stopped")
    time.sleep(.2)
   else:raise RuntimeError("Benchmark timeout")
   time.sleep(1)
   log=d.run("logcat","-d","-v","threadtime","--pid="+pid,timeout=45)
   (out/"logcat.txt").write_text(log+"\n",encoding="utf8")
   matches=re.findall(r"HC_BENCHMARK (\{[^\r\n]*\})",log)
   if len(matches)!=1:raise RuntimeError("Missing or duplicate benchmark")
   report=json.loads(matches[0]);values=frames(log)
   if report.get("tile_count")!=144 or report.get("sample_frames")!=900 or report.get("quick") is not False:
    raise RuntimeError("Unexpected workload")
   if sampled and due:raise RuntimeError("Incomplete PSS timeline "+str(due))
   if re.search(r"SCRIPT ERROR|FATAL EXCEPTION|Fatal signal",log):raise RuntimeError("Runtime failure")
   write(out/"frames.json",values)
   write(out/"run.json",dict(format="hc148-run/1",index=index,profile=name,sampled=sampled,
       apk_sha256=EXPECTED[name][0],native_sha256=EXPECTED[name][1],pid=int(pid),
       launch_ms=launch_ns/1e6,launch=launch,service_marker_ms=(marker-begin)/1e6 if marker else None,
       samples=event,sampled_peak_pss_kib=max((e["total_pss_kib"] for e in event),default=None),
       report=report,complete=True))
  finally:
   d.shell("am","force-stop",PKG,ok=False);lp.terminate()
   try:lp.wait(timeout=10)
   except subprocess.TimeoutExpired:lp.kill();lp.wait()
 print("CAPTURED",index,name,"sampled" if sampled else "baseline",flush=True)
def main():
 p=argparse.ArgumentParser();p.add_argument("--session",type=Path,required=True);p.add_argument("--stage",type=Path,required=True)
 p.add_argument("--initial-sha")
 a=p.parse_args()
 if a.stage.exists() or not a.stage.name.endswith(".tempd"):raise ValueError("New .tempd required")
 identity();d=Device(a.session)
 if d.shell("getprop","ro.kernel.qemu")!="1" or d.shell("getprop","sys.boot_completed")!="1":raise ValueError("AVD not ready")
 if installed(d)!=a.initial_sha:raise ValueError("Unexpected initial installed package")
 a.stage.mkdir();write(a.stage/"stage.json",dict(owner="Main Panther",task=148,purpose="timeline capture"))
 mem=d.shell("cat","/proc/meminfo")
 (a.stage/"guest-meminfo.txt").write_text(mem+"\n",encoding="utf8")
 write(a.stage/"device.json",{k:d.shell("getprop",k) for k in
       ("ro.kernel.qemu","ro.product.cpu.abi","ro.product.cpu.abilist","ro.build.version.sdk","ro.dalvik.vm.native.bridge")})
 schedule=[("stock",False),("v17",False),("stock",True),("v17",True),
           ("v17",True),("stock",True),("stock",True),("v17",True)]
 previous=a.initial_sha
 for i,(name,sampled) in enumerate(schedule,1):
  if installed(d)!=previous:raise RuntimeError("Unexpected prior package")
  one(d,a.session,a.stage,i,name,sampled);previous=EXPECTED[name][0]
 check(a.session)
if __name__=="__main__":main()



