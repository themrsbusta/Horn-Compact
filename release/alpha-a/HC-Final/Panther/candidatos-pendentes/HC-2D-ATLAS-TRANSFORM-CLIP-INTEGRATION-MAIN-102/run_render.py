"""Run deterministic Godot 3.6 atlas captures and independent comparisons."""
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
ROOT=Path(__file__).resolve().parent
ENGINE_SHA="aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97"
HIDDEN=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(cmd,env=None,timeout=120):
    r=subprocess.run(list(map(str,cmd)),capture_output=True,env=env,timeout=timeout,creationflags=HIDDEN)
    return r.returncode,(r.stdout+r.stderr).decode("utf8",errors="replace")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--stage",required=True,type=Path);p.add_argument("--engine",required=True,type=Path)
    a=p.parse_args();stage=a.stage.resolve();engine=a.engine.resolve()
    if stage.exists() or not stage.name.endswith(".tempd") or sha(engine)!=ENGINE_SHA:
        p.error("Use a new .tempd directory and the verified engine")
    outputs=("diff-repeat.json","negative-shift.json","edge-audit.json","captures.zip","contact-sheet.png","contact-index.json","host-summary.json")
    if any((ROOT/n).exists() for n in outputs):p.error("Results already exist")
    stage.mkdir(parents=True)
    (stage/"stage.json").write_text(json.dumps({"task":102,"purpose":"desktop atlas validation"}),encoding="utf8")
    project=stage/"project";shutil.copytree(ROOT/"scene",project)
    env=os.environ.copy()
    for key in ("APPDATA","LOCALAPPDATA","TEMP","TMP"):
        d=stage/("env-"+key.lower());d.mkdir();env[key]=str(d)
    cmd=[engine,"--path",project,"--no-window","--video-driver","GLES2","--audio-driver","Dummy"]
    def engine_run(args,label,extra=None):
        e=env.copy()
        if extra:e.update(extra)
        code,log=run(cmd+args,e)
        (stage/(label+".log")).write_text(log,encoding="utf8")
        if code or "SCRIPT ERROR:" in log or "ERROR:" in log or "HC102_FAIL" in log:
            raise ValueError(label+": "+log[-1800:])
        return log
    engine_run(["--editor","--quit"],"import")
    for name in ("control-a","control-b"):
        log=engine_run([],name,{"HC102_OUTPUT":str(stage/name)})
        if "HC102_DONE" not in log:raise ValueError("Incomplete capture "+name)
    def check(out,shift):
        code,log=run([sys.executable,"-B",ROOT/"compare.py","--control",stage/"control-a",
                      "--candidate",stage/"control-b","--output",ROOT/out,"--shift-x",str(shift)],env)
        report=json.loads((ROOT/out).read_text(encoding="utf8"))
        if shift:
            if code!=1 or report.get("negative_detected") is not True:raise ValueError("Negative not detected: "+log)
        elif code or not report["passed"]:raise ValueError("Repeat mismatch: "+log)
    check("diff-repeat.json",0);check("negative-shift.json",1)
    code,log=run([sys.executable,"-B",ROOT/"edge_audit.py","--cases",project/"cases.json",
                  "--capture",stage/"control-a","--output",ROOT/"edge-audit.json"],env)
    if code:raise ValueError("Edge audit: "+log)
    code,log=run([sys.executable,"-B",ROOT/"contact_sheet.py","--capture",stage/"control-a",
                  "--output",ROOT/"contact-sheet.png","--index",ROOT/"contact-index.json"],env)
    if code:raise ValueError("Contact sheet: "+log)
    with ZipFile(ROOT/"captures.zip","x",ZIP_DEFLATED) as z:
        for name in ("control-a","control-b"):
            for f in sorted((stage/name).iterdir()):
                if f.is_file():z.write(f,name+"/"+f.name)
        for f in sorted(stage.glob("*.log")):z.write(f,"logs/"+f.name)
    summary={"task":102,"passed":True,"engine_sha256":ENGINE_SHA,"captures_sha256":sha(ROOT/"captures.zip"),
             "diff_sha256":sha(ROOT/"diff-repeat.json"),"negative_detected":True,
             "scope":"Godot 3.6 desktop reference repeatability; HC runtime and Android untested"}
    with (ROOT/"host-summary.json").open("x",encoding="utf8") as f:json.dump(summary,f,indent=2);f.write("\n")
    print(json.dumps(summary))
if __name__=="__main__":main()
