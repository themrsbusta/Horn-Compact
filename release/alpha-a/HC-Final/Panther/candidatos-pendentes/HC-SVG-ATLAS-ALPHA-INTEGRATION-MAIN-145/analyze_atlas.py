"""Compare Android atlas readbacks with the independent CPU SVG oracle."""
import argparse,importlib.util,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("atlas_oracle",ROOT/"model/oracle.py")
o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o)
W,H=o.W,o.H
def padded(tile,rect=(0,0,14,20),scale=1):
    x,y,w,h=rect
    assert len(tile)==w*h*4
    out=bytearray(W*H*4)
    for j in range(h*scale):
        for i in range(w*scale):
            a=((j//scale)*w+i//scale)*4;b=((y+j)*W+x+i)*4
            out[b:b+4]=tile[a:a+4]
    return bytes(out)
def metric(a,b):
    assert len(a)==len(b)==W*H*4
    points=[];maximum=0
    for i in range(0,len(a),4):
        e=max(abs(x-y) for x,y in zip(a[i:i+4],b[i:i+4]));maximum=max(maximum,e)
        if e>3:points.append(((i//4)%W,(i//4)//W))
    box=None if not points else [min(x for x,y in points),min(y for x,y in points),
                                  max(x for x,y in points)+1,max(y for x,y in points)+1]
    return dict(max_error=maximum,divergent_pixels=len(points),bbox_xyxy=box)
def premult(data):
    return bytes(c for i in range(0,len(data),4) for c in o.premult_pixel(data[i:i+4]))
def expected():
    root=ROOT/"model/reference";cfg=o.config()
    atlas=(root/"atlas.rgba").read_bytes()
    refs={n:(root/(n+".rgba")).read_bytes() for n in ("atlas","atlas-dark","atlas-light")}
    for n in ("region-swap","alpha-change"):
        refs[n]=(root/"negatives"/(n+".rgba")).read_bytes()
    for t in cfg["tiles"]:
        n=t["id"];refs[n]=padded((root/"regions"/(n+".rgba")).read_bytes())
    refs["scale-tile"]=padded((root/"regions/tile-00.rgba").read_bytes(),(4,4,14,20),2)
    return refs
def run(capture,output):
    refs=expected();result={"format":"hc145-analysis/1","tolerance":3,"profiles":{},"cross_profile":{}}
    output.mkdir(parents=True,exist_ok=True)
    all_data={}
    for profile in ("control","lean"):
        data={n:(capture/profile/(n+".rgba")).read_bytes() for n in refs};all_data[profile]=data
        rows={}
        for n,ref in refs.items():
            actual=data[n];transparent=n=="atlas" or n=="scale-tile" or n.startswith("tile-")
            straight=metric(premult(actual),premult(ref)) if transparent else metric(actual,ref)
            gpu_premult=metric(actual,premult(ref)) if transparent else None
            row={"straight_rgba":straight}
            if transparent:row["premultiplied_readback"]=gpu_premult
            if n in ("region-swap","alpha-change"):
                positive=data["atlas-dark" if n=="region-swap" else "atlas-light"]
                row["negative_vs_positive"]=metric(actual,positive)
            rows[n]=row
            d=output/profile;d.mkdir(exist_ok=True)
            with (d/(n+".png")).open("xb") as f:f.write(o.png(actual,W,H))
        result["profiles"][profile]=rows
    for n in refs:
        a=all_data["control"][n];b=all_data["lean"][n]
        result["cross_profile"][n]=metric(a,b)
    with (output/"analysis.json").open("x",encoding="utf8") as f:json.dump(result,f,indent=2);f.write("\n")
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--capture",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();r=run(a.capture,a.output)
    for profile,rows in r["profiles"].items():
        print(profile)
        for n,row in rows.items():
            print(n,[(k,v["divergent_pixels"],v["max_error"],v["bbox_xyxy"]) for k,v in row.items()])
    print("cross",[(n,v["divergent_pixels"]) for n,v in r["cross_profile"].items()])

