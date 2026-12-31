"""Run OS109 independent CPU/Godot checks with isolated temporary state."""
import argparse,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
ROOT=Path(__file__).resolve().parent
ENGINE_SHA="aa19acae5bbc67bd7b79e20328ae2d7e2c2bb8589a2934c43c9126d742f60c97"
HIDDEN=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(cmd,env):
    r=subprocess.run(list(map(str,cmd)),capture_output=True,env=env,timeout=180,creationflags=HIDDEN)
    return r.returncode,(r.stdout+r.stderr).decode("utf8",errors="replace")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--stage",type=Path,required=True);p.add_argument("--engine",type=Path,required=True)
    a=p.parse_args();stage=a.stage.resolve();engine=a.engine.resolve()
    if stage.exists() or not stage.name.endswith(".tempd") or sha(engine)!=ENGINE_SHA:p.error("New .tempd and verified engine required")
    outs=("diff.json","negative-diff.json","gles2-diff.json","captures.zip","contact-sheet.png","contact-index.json","host-summary.json")
    if any((ROOT/n).exists() for n in outs):p.error("Results already exist")
    stage.mkdir(parents=True)
    (stage/"stage.json").write_text(json.dumps({"task":109,"purpose":"Godot paint validation"}),encoding="utf8")
    project=stage/"project";shutil.copytree(ROOT/"scene",project)
    target=project/"fixture";target.mkdir()
    for n in ("fixture.json","labels.bin","coverage.bin","manifest.json"):
        shutil.copyfile(ROOT/"reference"/n,target/n)
    env=os.environ.copy()
    for key in ("APPDATA","LOCALAPPDATA","TEMP","TMP"):
        d=stage/("env-"+key.lower());d.mkdir();env[key]=str(d)
    cmd=[engine,"--path",project,"--no-window","--video-driver","GLES3","--audio-driver","Dummy"]
    def engine_run(args,name,extra=None,driver="GLES3"):
        e=env.copy()
        if extra:e.update(extra)
        local_cmd=cmd.copy();local_cmd[local_cmd.index("--video-driver")+1]=driver
        code,log=run(local_cmd+args,e)
        (stage/(name+".log")).write_text(log,encoding="utf8")
        if code or "SCRIPT ERROR:" in log or "ERROR:" in log or "HC109_FAIL" in log:raise ValueError(name+": "+log[-1800:])
        return log
    engine_run(["--editor","--quit"],"import")
    for name,negative,out,driver in (("gles3-positive","0","diff.json","GLES3"),("gles3-negative","1","negative-diff.json","GLES3"),("gles2-positive","0","gles2-diff.json","GLES2")):
        log=engine_run([],name,{"HC109_OUTPUT":str(stage/name),"HC109_NEGATIVE":negative},driver)
        if "HC109_DONE 8" not in log:raise ValueError("Incomplete "+name)
        args=[sys.executable,"-B",ROOT/"render_diff.py","--reference",ROOT/"reference","--capture",stage/name,"--output",ROOT/out]
        if negative=="1":args.append("--expect-difference")
        code,log=run(args,env)
        if code:raise ValueError("Comparison "+name+": "+log[-1600:])
    code,log=run([sys.executable,"-B",ROOT/"contact_sheet.py","--capture",stage/"gles3-positive",
                  "--output",ROOT/"contact-sheet.png","--index",ROOT/"contact-index.json"],env)
    if code:raise ValueError("Contact sheet: "+log)
    with ZipFile(ROOT/"captures.zip","x",ZIP_DEFLATED) as z:
        for name in ("gles3-positive","gles3-negative","gles2-positive"):
            for f in sorted((stage/name).iterdir()):
                if f.is_file():z.write(f,name+"/"+f.name)
        for f in sorted(stage.glob("*.log")):z.write(f,"logs/"+f.name)
    report=json.loads((ROOT/"diff.json").read_text())
    summary={"task":109,"passed":report["passed"],"cases":len(report["cases"]),"tolerance":2,
             "max_error":max(x["max_error"] for x in report["cases"]),"engine_sha256":ENGINE_SHA,
             "captures_sha256":sha(ROOT/"captures.zip"),"scope":"Godot desktop GLES3 partial and GLES2 full fallback versus independent CPU; Android/HC runtime untested"}
    with (ROOT/"host-summary.json").open("x",encoding="utf8") as f:json.dump(summary,f,indent=2);f.write("\n")
    print(json.dumps(summary))
if __name__=="__main__":main()
