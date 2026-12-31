"""Verify saved OS145 readbacks against the CPU oracle and produce straight-alpha previews."""
import argparse,json,shutil
from pathlib import Path
import analyze_atlas as a
ROOT=Path(__file__).resolve().parent
def straight(data):
    out=bytearray()
    for i in range(0,len(data),4):
        r,g,b,alpha=data[i:i+4]
        out.extend([min(255,(v*255+alpha//2)//alpha) if alpha else 0 for v in (r,g,b)])
        out.append(alpha)
    return bytes(out)
def main():
    p=argparse.ArgumentParser();p.add_argument("--capture",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    x=p.parse_args();x.output.mkdir(parents=True,exist_ok=False)
    refs=a.expected();cfg=a.o.config()
    norm=a.o.render(ROOT/"app/atlas-normalized.svg")==a.o.render(ROOT/"model/atlas.svg")
    mutant=a.o.render(ROOT/"app/atlas-alpha-normalized.svg")==a.o.render(ROOT/"model/atlas-alpha-mutant.svg")
    result={"format":"hc145-verification/1","tolerance":3,"normalization_matches_cpu":norm and mutant,
            "readback":"GLES2 transparent viewport returns premultiplied RGBA; compare to premultiplied CPU reference",
            "profiles":{},"cross_profile":{}}
    data={}
    for profile in ("control","lean"):
        src=x.capture/profile;dst=x.output/profile;dst.mkdir()
        data[profile]={};rows={}
        for name,ref in refs.items():
            raw=(src/(name+".rgba")).read_bytes();data[profile][name]=raw
            transparent=name in ("atlas","scale-tile") or name.startswith("tile-")
            target=a.premult(ref) if transparent else ref
            m=a.metric(raw,target);row={"reference_metric":m,"passed":m["divergent_pixels"]==0}
            if name in ("region-swap","alpha-change"):
                positive=(src/("atlas-dark.rgba" if name=="region-swap" else "atlas-light.rgba")).read_bytes()
                neg=a.metric(raw,positive)
                spec=next(s for s in cfg["negatives"] if s["id"]==name)
                row["negative_vs_positive"]=neg
                row["passed"] &= neg["divergent_pixels"]>0 and neg["bbox_xyxy"]==spec["bbox_xyxy"]
            rows[name]=row
            shutil.copyfile(src/(name+".rgba"),dst/(name+".rgba"))
            (dst/(name+".png")).write_bytes(a.o.png(straight(raw) if transparent else raw,a.W,a.H))
        shutil.copyfile(src/"receipt.json",dst/"receipt.json")
        shutil.copyfile(src/"logcat.txt",dst/"logcat.txt")
        result["profiles"][profile]=rows
    for name in refs:
        result["cross_profile"][name]=a.metric(data["control"][name],data["lean"][name])
    result["passed"]=result["normalization_matches_cpu"] and all(
        r["passed"] for p in result["profiles"].values() for r in p.values()) and all(
        r["divergent_pixels"]==0 for r in result["cross_profile"].values())
    (x.output/"verification.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    shutil.copyfile(x.capture/"device.json",x.output/"device.json")
    print("passed",result["passed"],"profiles",len(result["profiles"]),"cases per profile",len(refs))
    return 0 if result["passed"] else 1
if __name__=="__main__":raise SystemExit(main())

