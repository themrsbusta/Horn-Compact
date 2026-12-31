"""Capture only the isolated, identity-checked Android emulator for OS144/145."""
import argparse,base64,hashlib,json,os,re,subprocess,time
from pathlib import Path
import psutil
FLAGS=subprocess.CREATE_NO_WINDOW
PKG="com.panthera.hc.sdkconsumer"
ACT=PKG+"/"+PKG+".GodotApp"
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,obj):
    with path.open("x",encoding="utf8") as f:json.dump(obj,f,indent=2,allow_nan=False);f.write("\n")
def check(session):
    r=json.loads((session/"owned-processes.json").read_text())
    for kind in ("emulator","adb"):
        p=psutil.Process(r[kind+"_pid"])
        if p.create_time()!=r[kind+"_started"] or Path(p.exe()).resolve()!=Path(r[kind+"_exe"]).resolve():
            raise RuntimeError("Owned process identity changed: "+kind)
    if r["serial"]!="emulator-5582" or r["adb_port"]!=5039:raise RuntimeError("Unexpected device")
    return r
class Device:
    def __init__(self,session):
        check(session)
        self.adb=session/"sdk/platform-tools/adb.exe"
        self.env=os.environ.copy()
        self.env.update(ADB_SERVER_SOCKET="tcp:127.0.0.1:5039",ADB_MDNS_AUTO_CONNECT="0")
        self.cmd=[str(self.adb),"-H","127.0.0.1","-P","5039","-s","emulator-5582"]
    def run(self,*args,timeout=45,ok=True):
        p=subprocess.run(self.cmd+list(map(str,args)),env=self.env,capture_output=True,text=True,
                         errors="replace",timeout=timeout,creationflags=FLAGS)
        if ok and p.returncode:raise RuntimeError(str(args)+": "+p.stdout+" "+p.stderr)
        return p.stdout.strip()
    def shell(self,*args,**kw):return self.run("shell",*args,**kw)
    def start(self):
        out=self.shell("am","start","-W","-a","android.intent.action.MAIN","-c",
                       "android.intent.category.LAUNCHER","-f","0x10200000","-n",ACT)
        if "Error" in out:raise RuntimeError(out)
        return out
    def installed(self):
        x=self.shell("pm","path",PKG,ok=False)
        return x.splitlines()[0].removeprefix("package:") if x.startswith("package:") else None
    def installed_hash(self,stage):
        p=self.installed()
        if not p:return None
        target=stage/("installed-"+str(time.time_ns())+".apk")
        self.run("pull",p,target,timeout=90)
        return sha(target.read_bytes())
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--session",type=Path,required=True)
    p.add_argument("--build",type=Path,required=True)
    p.add_argument("--stage",type=Path,required=True)
    p.add_argument("--task",choices=("144","145"),required=True)
    p.add_argument("--previous-sha")
    p.add_argument("--variant",choices=("both","control","lean"),default="both")
    a=p.parse_args()
    if not a.stage.name.endswith(".tempd") or a.stage.exists():raise ValueError("New .tempd stage required")
    a.stage.mkdir(parents=True)
    write(a.stage/"stage.json",dict(task=int(a.task),owner="Main Panther",purpose="isolated Android capture"))
    d=Device(a.session)
    props={k:d.shell("getprop",k) for k in ("ro.kernel.qemu","ro.product.cpu.abi","ro.product.cpu.abilist",
            "ro.build.version.sdk","ro.dalvik.vm.native.bridge","sys.boot_completed")}
    if props["ro.kernel.qemu"]!="1" or props["sys.boot_completed"]!="1":raise RuntimeError("Not booted emulator")
    write(a.stage/"device.json",props)
    current=d.installed_hash(a.stage)
    if current!=a.previous_sha:raise RuntimeError("Unexpected installed package hash: "+str(current))
    for variant in (("control","lean") if a.variant=="both" else (a.variant,)):
        check(a.session)
        apk=a.build/"apks"/(variant+".apk");expected=sha(apk.read_bytes())
        d.shell("am","force-stop",PKG)
        install=d.run("install","-r",apk,timeout=120)
        if "Success" not in install or d.installed_hash(a.stage)!=expected:raise RuntimeError("Install verification failed")
        out=a.stage/variant;out.mkdir()
        events=[];receipt=dict(apk_sha256=expected,install=install,serial="emulator-5582")
        logpath=out/"logcat.txt"
        with logpath.open("xb",buffering=0) as log:
            lp=subprocess.Popen(d.cmd+["logcat","-v","raw","-T","1","-s","godot:I","AndroidRuntime:E","libc:E"],
                                env=d.env,stdout=log,stderr=subprocess.STDOUT,creationflags=FLAGS)
            try:
                receipt["start"]=d.start()
                pos=0;pending=b"";lines=[];cycles=0;gate=False;done=False;deadline=time.monotonic()+300
                def read():
                    nonlocal pos,pending
                    with logpath.open("rb") as f:f.seek(pos);b=f.read();pos=f.tell()
                    parts=(pending+b).split(b"\n");pending=parts.pop()
                    return [s.decode("utf8","replace").strip() for s in parts]
                def wait_event(kind,offset,limit=25):
                    until=time.monotonic()+limit
                    while time.monotonic()<until:
                        new=read();lines.extend(new)
                        for line in lines[offset:]:
                            if "HC144_SYSTEM|" in line:
                                row=json.loads(line.split("HC144_SYSTEM|",1)[1])
                                if row["kind"]==kind:return row
                        time.sleep(.2)
                    raise RuntimeError("Missing actual Android event "+kind)
                while time.monotonic()<deadline:
                    new=read();lines.extend(new)
                    if any(("HC144_FAIL|" in l or "HC145_ERROR|" in l or "SCRIPT ERROR:" in l) for l in new):
                        raise RuntimeError("Godot error in log")
                    if a.task=="144" and not gate and any("HC144_READY|" in l for l in new):
                        gate=True
                        pid=d.shell("pidof",PKG)
                        if not pid:raise RuntimeError("Test process missing")
                        for n in range(3):
                            off=len(lines);d.shell("input","keyevent","3")
                            paused=wait_event("app_paused",off)
                            off=len(lines);d.start()
                            resumed=wait_event("app_resumed",off)
                            after=d.shell("pidof",PKG)
                            if after!=pid:raise RuntimeError("Process changed during resume")
                            events.append(dict(cycle=n+1,pid=pid,paused=paused,resumed=resumed))
                    if any(("HC144_DONE|" if a.task=="144" else "HC145_DONE") in l for l in new):
                        done=True;break
                    if lp.poll() is not None:raise RuntimeError("logcat ended")
                    time.sleep(.2)
                if not done:raise RuntimeError("Capture deadline")
            finally:
                d.shell("am","force-stop",PKG,ok=False)
                lp.terminate()
                try:lp.wait(timeout=10)
                except subprocess.TimeoutExpired:lp.kill();lp.wait()
        write(out/"host-receipt.json",dict(receipt=receipt,actual_cycles=events))
        lines=logpath.read_text(encoding="utf8",errors="replace").splitlines()
        lines=logpath.read_text(encoding="utf8",errors="replace").splitlines()
        tag="HC144_DONE|" if a.task=="144" else "HC145_DONE|"
        paths=[l.split(tag,1)[1].strip() for l in lines if tag in l]
        if len(paths)!=1:raise RuntimeError("Ambiguous completion path")
        remote=paths[0]
        prefix="/sdcard/Android/data/"+PKG+"/files/hc"+a.task+"-"
        if not remote.startswith(prefix) or not remote[len(prefix):].isdigit():raise RuntimeError("Unsafe output path")
        names=d.shell("ls","-1",remote).splitlines()
        expected=({"wav-active.json","wav-negative.json","ogg-active.json","ogg-negative.json","summary.json"}
                  if a.task=="144" else {n+".rgba" for n in ("atlas","atlas-dark","atlas-light","region-swap",
                        "alpha-change","scale-tile",*("tile-%02d"%i for i in range(8)))})
        if set(names)!=expected:raise RuntimeError("Unexpected output files "+str(names))
        for name in sorted(expected):
            target=out/name
            if target.exists():raise RuntimeError("Destination exists")
            d.run("pull",remote+"/"+name,target,timeout=90)
            if a.task=="145" and target.stat().st_size!=64*48*4:raise RuntimeError("Invalid RGBA size")
            if a.task=="144":json.loads(target.read_text(encoding="utf8"))
        receipt.update(actual_cycles=events,remote_path=remote,files=sorted(expected),completed=True)
        write(out/"receipt.json",receipt)
        print("CAPTURED",a.task,variant,flush=True)
    check(a.session)
if __name__=="__main__":main()

