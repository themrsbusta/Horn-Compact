"""Collect OS151 reports from the isolated AVD, preserving original bytes and APK identity."""
import argparse,json,re,subprocess,time,sys
from pathlib import Path
from collect_android import Device,check,write,sha,FLAGS
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from analysis_core import analyze
ROOT=Path(__file__).resolve().parents[1]
def one(d,session,stage,build,variant,previous):
 if d.installed_hash(stage)!=previous:raise ValueError("Unexpected installed APK")
 apk=build/"apks"/(variant+".apk");digest=sha(apk.read_bytes())
 d.shell("am","force-stop","com.panthera.hc.sdkconsumer")
 res=d.run("install","-r",apk,timeout=120)
 if "Success" not in res or d.installed_hash(stage)!=digest:raise RuntimeError("Installed identity")
 out=stage/variant;out.mkdir()
 with (out/"logcat.txt").open("xb",buffering=0) as f:
  lp=subprocess.Popen(d.cmd+["logcat","-v","raw","-T","1","-s","godot:I","AndroidRuntime:E","libc:E"],
                      env=d.env,stdout=f,stderr=subprocess.STDOUT,creationflags=FLAGS)
  try:
   launch=d.start();deadline=time.monotonic()+180;remote=None
   while time.monotonic()<deadline:
    text=(out/"logcat.txt").read_text(encoding="utf8",errors="replace")
    if "SCRIPT ERROR:" in text or "FATAL EXCEPTION" in text:raise RuntimeError("Godot error")
    matches=re.findall(r"HC151_DONE\|([^|\r\n]+)\|([^\r\n]+)",text)
    if matches:
     if len(matches)!=1:raise RuntimeError("Ambiguous completion")
     remote,complete=matches[0]
     if not re.fullmatch(r"/sdcard/Android/data/com\.panthera\.hc\.sdkconsumer/files/hc151-\d+-\d+",remote):
      raise RuntimeError("Invalid path")
     break
    if lp.poll() is not None:raise RuntimeError("logcat exited")
    time.sleep(.25)
   else:raise RuntimeError("OS151 timeout")
   d.run("pull",remote+"/report.json",out/"report.json",timeout=90)
   pack_hash=d.shell("sha256sum",remote+"/fixtures.pck").split()[0]
   contract=json.loads((ROOT/"app/contract.json").read_text(encoding="utf8"))
   if pack_hash!=contract["pack_sha256"]:raise ValueError("Staged PCK hash")
   report=json.loads((out/"report.json").read_text(encoding="utf8"))
   analysis=analyze(report,contract)
   write(out/"analysis.json",analysis)
   write(out/"receipt.json",dict(format="hc151-receipt/1",apk_sha256=digest,pack_sha256=pack_hash,
                                launch=launch,remote=remote,complete=report.get("complete"),passed=analysis["passed"]))
  finally:
   d.shell("am","force-stop","com.panthera.hc.sdkconsumer",ok=False);lp.terminate()
   try:lp.wait(timeout=10)
   except subprocess.TimeoutExpired:lp.kill();lp.wait()
 print("CAPTURED",variant,"passed",analysis["passed"],flush=True)
 return digest
def main():
 p=argparse.ArgumentParser();p.add_argument("--session",type=Path,required=True)
 p.add_argument("--build",type=Path,required=True);p.add_argument("--stage",type=Path,required=True)
 a=p.parse_args()
 if a.stage.exists() or not a.stage.name.endswith(".tempd"):raise ValueError("New .tempd required")
 d=Device(a.session)
 if d.shell("getprop","ro.kernel.qemu")!="1" or d.shell("getprop","sys.boot_completed")!="1":raise ValueError("AVD not booted")
 if d.installed():raise ValueError("Test package already present")
 a.stage.mkdir();write(a.stage/"stage.json",dict(owner="Main Panther",task=151,purpose="audio pack capture"))
 write(a.stage/"device.json",{k:d.shell("getprop",k) for k in ("ro.kernel.qemu","ro.product.cpu.abi",
            "ro.product.cpu.abilist","ro.build.version.sdk","ro.dalvik.vm.native.bridge")})
 previous=None
 for variant in ("control","lean"):
  check(a.session)
  previous=one(d,a.session,a.stage,a.build,variant,previous)
 check(a.session)
if __name__=="__main__":main()


