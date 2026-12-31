"""Compare Godot OS109 captures with the independent CPU fixture."""
import argparse,json,hashlib
from pathlib import Path

def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--capture",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--tolerance",type=int,default=2)
    p.add_argument("--expect-difference",action="store_true")
    a=p.parse_args()
    if not 0<=a.tolerance<=255:p.error("Invalid tolerance")
    ref=json.loads((a.reference/"manifest.json").read_text(encoding="utf8"))
    cap=json.loads((a.capture/"manifest.json").read_text(encoding="utf8"))
    if len(ref["cases"])!=8 or len(cap["cases"])!=8:raise ValueError("Case count")
    expected={r["id"]:r for r in ref["cases"]}
    actual={r["id"]:r for r in cap["cases"]}
    if len(expected)!=8 or set(actual)!=set(expected):raise ValueError("Case IDs")
    rows=[]
    for name,r in expected.items():
        c=actual[name]
        if any(r[k]!=c[k] for k in ("width","height","roi","filter","step","scale")):raise ValueError("Metadata "+name)
        x=(a.reference/(name+".rgba")).read_bytes();y=(a.capture/(name+".rgba")).read_bytes()
        if len(x)!=128*96*4 or len(y)!=len(x):raise ValueError("RGBA length")
        errors=[max(abs(x[i+j]-y[i+j]) for j in range(4)) for i in range(0,len(x),4)]
        rows.append({"id":name,"step":r["step"],"scale":r["scale"],"max_error":max(errors),
                     "divergent_pixels":sum(e>a.tolerance for e in errors),"sha256":sha(y),
                     "elapsed_us":c["elapsed_us"]})
    paint=[]
    for step in range(4):
        x=(a.reference/("paint-%d.rgba"%step)).read_bytes()
        y=(a.capture/("paint-%d.rgba"%step)).read_bytes()
        if len(x)!=64*48*4 or len(y)!=len(x):raise ValueError("Paint length")
        paint.append({"step":step,"equal":x==y,"sha256":sha(y)})
    fixture=json.loads((a.reference/"fixture.json").read_text(encoding="utf8"))
    if len(cap["updates"])!=4:raise ValueError("Update count")
    for step,u in enumerate(cap["updates"]):
        if u["step"]!=step:raise ValueError("Update order")
        if not a.expect_difference and step and u["bbox"]!=fixture["steps"][step]["bbox"]:raise ValueError("BBox "+str(step))
        if any(type(u[k]) not in (int,float) or u[k]<0 for k in ("cpu_us","upload_call_us","static_bytes")):raise ValueError("Metrics")
    pixels=sum(r["divergent_pixels"] for r in rows)
    paint_equal=all(p["equal"] for p in paint)
    matched=pixels==0 and paint_equal
    ok=(not matched and pixels>0) if a.expect_difference else matched
    report={"format":"hc109-diff/1","passed":ok,"expected_difference":a.expect_difference,
            "tolerance":a.tolerance,"divergent_pixels":pixels,"cases":rows,"paint":paint,"updates":cap["updates"]}
    with a.output.open("x",encoding="utf8") as f:json.dump(report,f,indent=2);f.write("\n")
    print(json.dumps({"passed":ok,"divergent_pixels":pixels,"paint_equal":paint_equal}))
    if not ok:raise SystemExit(1)
if __name__=="__main__":main()
