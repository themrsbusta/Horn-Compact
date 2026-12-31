import os,sys,time,json,socket,subprocess,shutil
from pathlib import Path
import psutil
import argparse
p=argparse.ArgumentParser()
p.add_argument("--toolchain",type=Path,required=True)
p.add_argument("--session",type=Path,required=True)
a=p.parse_args()
TOOL=a.toolchain.resolve();ROOT=a.session.resolve()
if ROOT.exists() or not ROOT.name.endswith(".tempd"):raise ValueError("New .tempd session required")
ROOT.mkdir(parents=True)
(ROOT/"stage.json").write_text(json.dumps(dict(task="148-151",owner="Main Panther",purpose="isolated emulator")))
ADB_SRC=TOOL/"current/platform-tools"
SDK=ROOT/"sdk";ADB=SDK/"platform-tools"/"adb.exe"
EMU=TOOL/"emulator/emulator/emulator.exe";IMAGE=TOOL/"image/x86"
FLAGS=subprocess.CREATE_NO_WINDOW|subprocess.CREATE_NEW_PROCESS_GROUP
def free(port):
    with socket.socket() as s:return s.connect_ex(("127.0.0.1",port))!=0
def listener(port):
    rows=subprocess.check_output(["netstat","-ano","-p","tcp"],creationflags=subprocess.CREATE_NO_WINDOW,text=True)
    for line in rows.splitlines():
        v=line.split()
        if len(v)>=5 and v[1].endswith(":"+str(port)) and v[3]=="LISTENING":return psutil.Process(int(v[4]))
    return None
def run(args,env,timeout=30):
    return subprocess.run(list(map(str,args)),env=env,capture_output=True,timeout=timeout,
                          creationflags=subprocess.CREATE_NO_WINDOW,text=True,errors="replace")
def main():
    for port in (5039,5582,5583):
        if not free(port):raise RuntimeError("Port already in use "+str(port))
    ADB.parent.mkdir(parents=True,exist_ok=True)
    for n in ("adb.exe","AdbWinApi.dll","AdbWinUsbApi.dll"):shutil.copyfile(ADB_SRC/n,ADB.parent/n)
    avd=ROOT/"avd";avd.mkdir(exist_ok=True);device=avd/"hc128.avd";device.mkdir(exist_ok=True)
    (avd/"hc128.ini").write_text("avd.ini.encoding=UTF-8\npath="+str(device)+"\ntarget=android-28\n")
    (device/"config.ini").write_text("avd.ini.encoding=UTF-8\navd.id=hc128\navd.ini.displayname=hc128\n"+
      "hw.device.name=manual\nhw.cpu.arch=x86\nabi.type=x86\ntag.id=google_apis\n"+
      "image.sysdir.1="+str(IMAGE)+"\nhw.ramSize=1536\nhw.cpu.ncore=2\n"+
      "hw.lcd.width=480\nhw.lcd.height=800\nhw.lcd.density=160\n"+
      "hw.gpu.enabled=yes\nhw.gpu.mode=swiftshader_indirect\ndisk.dataPartition.size=2G\n")
    env=os.environ.copy()
    for k in ("HOME","USERPROFILE","ANDROID_USER_HOME","ANDROID_EMULATOR_HOME"):
        d=ROOT/("env-"+k.lower());d.mkdir(exist_ok=True);env[k]=str(d)
    env.update(ANDROID_AVD_HOME=str(avd),ANDROID_SDK_ROOT=str(SDK),ANDROID_HOME=str(SDK),
               ADB_SERVER_SOCKET="tcp:127.0.0.1:5039",ANDROID_ADB_SERVER_PORT="5039",
               ADB_MDNS_AUTO_CONNECT="0",PATH=str(ADB.parent)+os.pathsep+env.get("PATH",""))
    for k in ("TEMP","TMP","APPDATA","LOCALAPPDATA"):
        d=ROOT/("env-"+k.lower());d.mkdir(exist_ok=True);env[k]=str(d)
    adb=[ADB,"-H","127.0.0.1","-P","5039"]
    start=run([ADB,"-L","tcp:5039","--one-device","__hc_no_usb__","start-server"],env)
    if start.returncode:raise RuntimeError(start.stderr)
    server=listener(5039)
    if not server or Path(server.exe()).resolve()!=ADB.resolve():raise RuntimeError("Unexpected ADB owner")
    proc=None
    try:
        with (ROOT/"emulator.stdout.log").open("xb") as out,(ROOT/"emulator.stderr.log").open("xb") as err:
            args=[EMU,"-avd","hc128","-sysdir",IMAGE,"-no-window","-no-audio","-no-snapshot",
                  "-no-boot-anim","-no-sim","-no-metrics","-gpu","swiftshader_indirect",
                  "-accel","on","-memory","1536","-cores","2","-port","5582"]
            proc=subprocess.Popen(list(map(str,args)),env=env,stdout=out,stderr=err,creationflags=FLAGS)
            identity=psutil.Process(proc.pid)
            record=dict(emulator_pid=proc.pid,emulator_started=identity.create_time(),
                        emulator_exe=identity.exe(),adb_pid=server.pid,adb_started=server.create_time(),
                        adb_exe=server.exe(),serial="emulator-5582",adb_port=5039)
            (ROOT/"owned-processes.json").write_text(json.dumps(record,indent=2))
            print("STARTED",json.dumps(record),flush=True)
            until=time.monotonic()+600
            while time.monotonic()<until:
                if proc.poll() is not None:raise RuntimeError("Emulator exited "+str(proc.returncode))
                r=run(adb+["-s","emulator-5582","shell","getprop","sys.boot_completed"],env,15)
                if r.returncode==0 and r.stdout.strip()=="1":break
                time.sleep(5)
            else:raise RuntimeError("Boot timeout")
            (ROOT/"boot-ready.json").write_text(json.dumps(dict(serial="emulator-5582",boot=True)))
            print("BOOT_READY",flush=True)
            until=time.monotonic()+1800
            while time.monotonic()<until and not (ROOT/"stop.request").exists() and proc.poll() is None:time.sleep(2)
    finally:
        if proc and proc.poll() is None:
            try:run(adb+["-s","emulator-5582","emu","kill"],env,20)
            except Exception:pass
            try:proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                if identity.is_running() and identity.create_time()==record["emulator_started"]:
                    for child in identity.children(recursive=True):
                        if child.is_running():child.terminate()
                    proc.terminate();proc.wait(timeout=15)
        current=listener(5039)
        if current and current.pid==server.pid and current.create_time()==server.create_time() and Path(current.exe()).resolve()==ADB.resolve():
            run(adb+["kill-server"],env,20)
        print("OWNED_PROCESSES_STOPPED",flush=True)
if __name__=="__main__":main()
