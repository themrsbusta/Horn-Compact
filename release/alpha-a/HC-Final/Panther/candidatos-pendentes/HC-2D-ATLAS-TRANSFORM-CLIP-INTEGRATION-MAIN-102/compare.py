"""Comparador RGBA8 OS102. Somente biblioteca padrao."""
import argparse
import json
import math
import re
import sys
from pathlib import Path

W,H=128,96
ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z")
FILTERS=("nearest","linear")

def integer(x): return type(x) is int

def validate_manifest(m):
    if not isinstance(m,dict) or not isinstance(m.get("cases"),list) or not m["cases"]:
        raise ValueError("Manifesto sem casos")
    cases={}
    folded=set()
    for c in m["cases"]:
        if not isinstance(c,dict): raise ValueError("Caso invalido")
        name=c.get("id")
        if not isinstance(name,str) or not ID.fullmatch(name) or name.casefold() in folded:
            raise ValueError("ID invalido ou duplicado")
        if not integer(c.get("width")) or not integer(c.get("height")) or (c["width"],c["height"])!=(W,H):
            raise ValueError("Dimensoes devem ser 128x96")
        roi=c.get("roi")
        if not isinstance(roi,list) or len(roi)!=4 or not all(integer(v) for v in roi):
            raise ValueError("ROI invalida")
        x,y,w,h=roi
        if x<0 or y<0 or w<=0 or h<=0 or x+w>W or y+h>H:
            raise ValueError("ROI fora da imagem")
        if c.get("filter") not in FILTERS: raise ValueError("Filtro invalido")
        elapsed=c.get("elapsed_us")
        if type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed<0:
            raise ValueError("Tempo invalido")
        cases[name]=c
        folded.add(name.casefold())
    return cases

def load(folder):
    manifest=folder/"manifest.json"
    if manifest.is_symlink(): raise ValueError("Manifesto nao pode ser link")
    cases=validate_manifest(json.loads(manifest.read_text(encoding="utf-8-sig")))
    expected={name+".rgba" for name in cases}
    actual={p.name for p in folder.iterdir() if p.suffix.lower()==".rgba"}
    if expected!=actual: raise ValueError("Nomes RGBA ausentes ou extras")
    images={}
    for name in cases:
        path=folder/(name+".rgba")
        if path.is_symlink() or not path.is_file(): raise ValueError("RGBA invalido")
        data=path.read_bytes()
        if len(data)!=W*H*4: raise ValueError("Comprimento RGBA invalido: "+name)
        images[name]=data
    return cases,images

def compare_case(a,b,roi,tolerance=0,shift_x=0):
    if len(a)!=W*H*4 or len(b)!=W*H*4: raise ValueError("Comprimento RGBA invalido")
    if not integer(tolerance) or not 0<=tolerance<=255: raise ValueError("Tolerancia invalida")
    if not integer(shift_x): raise ValueError("Deslocamento invalido")
    x,y,w,h=roi
    if not all(integer(v) for v in roi) or x<0 or y<0 or w<=0 or h<=0 or x+w>W or y+h>H:
        raise ValueError("ROI invalida")
    if x+shift_x<0 or x+w+shift_x>W: raise ValueError("ROI deslocada fora da imagem")
    max_error=0; divergent=0; total=0; box=None
    for py in range(y,y+h):
        for px in range(x,x+w):
            ai=(py*W+px)*4
            bi=(py*W+px+shift_x)*4
            error=max(abs(a[ai+c]-b[bi+c]) for c in range(4))
            max_error=max(max_error,error)
            total+=error
            if error>tolerance:
                divergent+=1
                box=[px,py,px,py] if box is None else [
                    min(box[0],px),min(box[1],py),max(box[2],px),max(box[3],py)]
    return {"pixels":w*h,"max_error":max_error,"mean_max_error":total/(w*h),
            "divergent_pixels":divergent,"fraction":divergent/(w*h),"bounds_inclusive":box}

def compare(control,candidate,tolerance=0,shift_x=0):
    ca,ia=control; cb,ib=candidate
    if set(ca)!=set(cb): raise ValueError("Conjuntos de casos diferentes")
    rows=[]
    for name,a in ca.items():
        b=cb[name]
        if any(a[k]!=b[k] for k in ("width","height","roi","filter")):
            raise ValueError("Metadados divergentes: "+name)
        metrics=compare_case(ia[name],ib[name],a["roi"],tolerance,shift_x)
        t0,t1=a["elapsed_us"],b["elapsed_us"]
        rows.append({"id":name,"roi":a["roi"],"filter":a["filter"],**metrics,
                     "time_us":{"control":t0,"candidate":t1,"delta":t1-t0,
                                "ratio":t1/t0 if t0 else None}})
    detected=any(r["divergent_pixels"] for r in rows)
    # Um deslocamento solicitado e um controle negativo. Resultado sem diferenca e inconclusivo.
    passed=not detected and shift_x==0
    return {"format":"hc102-diff/1","passed":passed,"tolerance":tolerance,"shift_x":shift_x,
            "negative_detected":detected if shift_x else None,
            "status":"negative_detected" if shift_x and detected else
                     "negative_inconclusive" if shift_x else "equal" if passed else "different",
            "rows":rows}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument("--control",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--tolerance",type=int,default=0)
    p.add_argument("--shift-x",type=int,default=0)
    a=p.parse_args(argv)
    try:
        if not 0<=a.tolerance<=255: raise ValueError("Tolerancia deve estar entre 0 e 255")
        result=compare(load(a.control),load(a.candidate),a.tolerance,a.shift_x)
        code=0 if result["passed"] else 1
    except (ValueError,KeyError,TypeError,OSError,UnicodeError) as e:
        result={"format":"hc102-diff/1","passed":False,"status":"invalid_input","error":str(e)}
        code=2
    try:
        with a.output.open("x",encoding="utf-8") as f:
            json.dump(result,f,indent=2,allow_nan=False);f.write("\n")
    except OSError as e:
        print(str(e),file=sys.stderr);return 2
    print(json.dumps({"passed":result["passed"],"status":result["status"]}))
    return code

if __name__=="__main__": raise SystemExit(main())
