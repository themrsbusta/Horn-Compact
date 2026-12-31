"""Collect and analyze OS144 Android case files and host lifecycle receipts."""
import argparse,json,shutil,statistics
from pathlib import Path
import analyze
ROOT=Path(__file__).resolve().parent
def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf8") as f:json.dump(data,f,indent=2,allow_nan=False);f.write("\n")
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--control",type=Path,required=True);p.add_argument("--lean",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True);a=p.parse_args()
    result={"format":"hc144-integration/1","profiles":{},"limitations":[
      "Android API 28 x86 AVD with ARMv7 translation; host audio disabled. Engine bus meters are not acoustic measurements.",
      "Android pause/resume is exercised with active WAV players; Ogg and further pause/resume are simulated at engine level.",
      "Stop and release are tested; OS process shutdown uses force-stop after capture."]}
    for name,src in (("control",a.control),("lean",a.lean)):
        target=a.output/name;target.mkdir(parents=True,exist_ok=False)
        for file in src.iterdir():
            if file.is_file():shutil.copyfile(file,target/file.name)
        receipt=json.loads((src/"receipt.json").read_text(encoding="utf8"))
        cycles=receipt["actual_cycles"]
        cycle_ok=len(cycles)==3 and all(
            x["cycle"]==i+1 and x["pid"]==cycles[0]["pid"] and
            x["paused"]["kind"]=="app_paused" and x["resumed"]["kind"]=="app_resumed" and
            x["paused"]["snapshot"]["playing_nodes"]==144 and
            x["paused"]["snapshot"]["paused_nodes"]==144 and
            x["resumed"]["snapshot"]["playing_nodes"]==144 and
            x["resumed"]["snapshot"]["paused_nodes"]==0 and
            x["paused"]["time_us"]<x["resumed"]["time_us"]
            for i,x in enumerate(cycles))
        cases={}
        for codec,mode in sorted(analyze.CASES):
            data=json.loads((src/(codec+"-"+mode+".json")).read_text(encoding="utf8"))
            row=analyze.analyze(data)
            frames=data["frames"]
            windows={}
            if mode=="active":
                for start,end in ((21,30),(50,60),(95,105),(140,150)):
                    vals=[f["bus_left_db"] for f in frames if start<=f["frame"]<end and
                          isinstance(f.get("bus_left_db"),(int,float))]
                    windows[str(start)]={"max_bus_db":max(vals) if vals else None,
                                         "signal_observed":any(x>-100 for x in vals)}
            row["recovery_windows"]=windows
            row["live_nodes_after_release"]=data["live_nodes_after_release"]
            cases[codec+"-"+mode]=row
        result["profiles"][name]={"cycles_verified":cycle_ok,"cases":cases,
            "passed":cycle_ok and all(x["passed"] for x in cases.values())}
    result["passed"]=all(x["passed"] for x in result["profiles"].values())
    dump(a.output/"analysis.json",result)
    for n,r in result["profiles"].items():
        print(n,"cycles",r["cycles_verified"],"passed",r["passed"])
        for c,v in r["cases"].items():
            print(c,"pass",v["passed"],"errors",len(v["errors"]),"stop",v["stop_playing_nodes"][:4],
                  "p95ms",round(v["frame_ms_p95"],2),"windows",v["recovery_windows"])
    return 0 if result["passed"] else 1
if __name__=="__main__":raise SystemExit(main())

