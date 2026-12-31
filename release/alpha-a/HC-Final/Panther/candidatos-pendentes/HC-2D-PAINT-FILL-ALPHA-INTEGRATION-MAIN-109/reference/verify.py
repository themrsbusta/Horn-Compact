"""Verifica os arquivos publicados usando a fixture binaria. Sem dependencias externas."""
import argparse
import hashlib
import json
from pathlib import Path
from reference import flood,compose,view,bbox

ROOT=Path(__file__).resolve().parent
def sha(data): return hashlib.sha256(data).hexdigest()

def verify():
    cfg=json.loads((ROOT/"fixture.json").read_text(encoding="utf8"))
    w,h=cfg["width"],cfg["height"]
    if (w,h)!=(64,48): raise ValueError("dimensoes")
    labels=(ROOT/"labels.bin").read_bytes()
    coverage=(ROOT/"coverage.bin").read_bytes()
    if len(labels)!=w*h or len(coverage)!=w*h or set(labels)!={0,1,2,3}:
        raise ValueError("buffers")
    if sha(labels)!=cfg["labels_sha256"] or sha(coverage)!=cfg["coverage_sha256"]:
        raise ValueError("hash dos buffers")
    manifest=json.loads((ROOT/"manifest.json").read_text(encoding="utf8"))
    if len(manifest["cases"])!=8: raise ValueError("manifesto")
    filled=bytearray(w*h)
    previous=None
    rows=[]
    for step in range(4):
        item=cfg["steps"][step]
        if item["step"]!=step: raise ValueError("ordem")
        if step:
            seed=cfg["seeds"][str(step)]
            if item["seed"]!=seed or labels[seed[1]*w+seed[0]]!=step:
                raise ValueError("seed")
            filled=flood(labels,w,h,seed,filled)
        elif item["seed"] is not None: raise ValueError("seed blank")
        paint=compose(filled,coverage,cfg["ink_rgb"],cfg["palette"])
        if (ROOT/f"paint-{step}.rgba").read_bytes()!=paint:
            raise ValueError("paint "+str(step))
        changed=None if previous is None else bbox(previous,paint,w,h)
        if changed!=item["bbox"]: raise ValueError("bbox "+str(step))
        for scale in (1,2):
            n=step*2+scale-1
            case=manifest["cases"][n]
            name=f"expected-{n}"
            if (case["id"],case["width"],case["height"],case["roi"],case["filter"],
                case["elapsed_us"],case["step"],case["scale"]) != (name,128,96,[0,0,128,96],"nearest",0,step,scale):
                raise ValueError("case "+str(n))
            image=view(paint,w,h,cfg["bg_rgb"],scale)
            if (ROOT/(name+".rgba")).read_bytes()!=image: raise ValueError(name)
            rows.append({"step":step,"scale":scale,"paint_sha256":sha(paint),
                         "expected_sha256":sha(image),"bbox":changed})
        previous=paint
    correct=flood(labels,w,h,cfg["seeds"]["1"])
    leaked=flood(labels,w,h,cfg["seeds"]["1"],respect_label=False)
    leak_count=sum(a!=b for a,b in zip(correct,leaked))
    if not leak_count or leaked[24*w+32]!=1 or correct[24*w+32]!=0:
        raise ValueError("negativo de vazamento nao detectado")
    badpaint=compose(leaked,coverage,cfg["ink_rgb"],cfg["palette"])
    goodpaint=compose(correct,coverage,cfg["ink_rgb"],cfg["palette"])
    return {"format":"hc109-verification/1","passed":True,"rows":rows,
            "negative":{"leaked_pixels":leak_count,"paint_bbox":bbox(goodpaint,badpaint,w,h),
                        "leaky_paint_sha256":sha(badpaint)}}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    r=verify()
    if a.output:
        with a.output.open("x",encoding="utf8") as f: json.dump(r,f,indent=2);f.write("\n")
    print(json.dumps({"passed":r["passed"],"cases":len(r["rows"]),"negative":r["negative"]}))
