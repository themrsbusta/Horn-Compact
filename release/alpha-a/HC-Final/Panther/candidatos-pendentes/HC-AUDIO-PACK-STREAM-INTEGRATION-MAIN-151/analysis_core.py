"""Offline checks for a Godot OS151 report. Does not invoke the engine."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def analyze(report,contract):
    issues=[];rows=[]
    def check(ok,message):
        if not ok: issues.append(message)
    check(report.get("format")=="hc151-report/1","format")
    check(report.get("complete") is True and report.get("error")=="","incomplete")
    check(report.get("mounted") is True,"mount")
    check(report.get("missing_detected") is True,"missing resource negative")
    check(report.get("pack_sha256")==contract["pack_sha256"],"pack hash")
    check(bool(report.get("platform")) and bool(report.get("engine")),"platform/engine")
    expected={c["id"]:c for c in contract["cases"]}
    seen=set()
    for case in report.get("cases",[]):
        key=(case.get("id"),case.get("iteration"))
        if key in seen or key[0] not in expected or key[1] not in (0,1):
            issues.append("invalid or duplicate case "+str(key));continue
        seen.add(key);spec=expected[key[0]];prefix=str(key)+": "
        check(case.get("loaded") is True,prefix+"load")
        duration=case.get("duration",0)
        tol=0.03 if spec["format"]=="ogg" else 0.005
        check(abs(duration-spec["duration"])<=tol,prefix+"duration")
        samples=case.get("samples",[])
        before=[s for s in samples if s.get("phase")=="before_seek"]
        loop=[s for s in samples if s.get("phase")=="loop"]
        stopped=[s for s in samples if s.get("phase")=="stopped"]
        check(len(before)==1 and before[0].get("playing") is True,prefix+"start")
        check(len(stopped)==1 and stopped[0].get("playing") is False,prefix+"stop")
        check(bool(loop) and all(s.get("playing") is True for s in loop),prefix+"playing")
        check(all(-0.001<=s.get("position",-1)<=duration+0.05 for s in samples
                  if s.get("phase")!="stopped"),prefix+"position bounds")
        target=case.get("seek_target",-1);seek_ms=case.get("seek_ms",-1)
        check(0<=target<duration and seek_ms>=0,prefix+"seek target")
        early=[s for s in loop if 20<=s.get("ms",0)-seek_ms<=130]
        # Seek position may lag the audio mix. Compare to an interval, not a frame.
        before_pos=before[0].get("position",0) if before else 0
        before_ms=before[0].get("ms",seek_ms) if before else seek_ms
        seek_seen=any(
            abs(s["position"]-(target+(s["ms"]-seek_ms)/1000))<=0.065
            and s["position"]-(before_pos+(s["ms"]-before_ms)/1000)>=0.04
            for s in early if target+(s["ms"]-seek_ms)/1000<duration)
        check(seek_seen,prefix+"seek not observed")
        wraps=sum(a["position"]-b["position"]>duration*0.5 for a,b in zip(loop,loop[1:]))
        check(wraps>=1,prefix+"loop wrap not observed")
        check(case.get("released") is True,prefix+"resource retained at deadline")
        rows.append(dict(id=key[0],iteration=key[1],duration=duration,seek_observed=seek_seen,
                         wraps=wraps,release_ms=case.get("release_ms"),before=case.get("before"),
                         after=case.get("after"),load_ms=case.get("load_ms")))
    check(seen=={(n,i) for n in expected for i in (0,1)},"case inventory")
    return dict(passed=not issues,issues=issues,platform=report.get("platform"),
                engine=report.get("engine"),cases=rows)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    result=analyze(json.loads(a.report.read_text(encoding="utf8")),
                   json.loads((ROOT/"app/contract.json").read_text(encoding="utf8")))
    with a.output.open("x",encoding="utf8") as f:json.dump(result,f,indent=2);f.write("\n")
    raise SystemExit(0 if result["passed"] else 1)

