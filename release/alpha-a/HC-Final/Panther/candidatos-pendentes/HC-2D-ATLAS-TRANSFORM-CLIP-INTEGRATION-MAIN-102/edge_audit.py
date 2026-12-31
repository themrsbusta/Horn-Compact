"""Inspect atlas edge sensitivity in actual OS102 RGBA captures."""
import argparse,json,math
from pathlib import Path
from compare import load

def pixel(data,x,y):
    p=(y*128+x)*4
    return data[p:p+4]

def edge_distance(x,y,draw):
    px,py=draw["pos"];sx,sy=draw["scale"];w,h=draw["src"][2:]
    a=math.radians(draw["angle"]);dx=x+0.5-px;dy=y+0.5-py
    u=(math.cos(a)*dx+math.sin(a)*dy)/sx
    v=(-math.sin(a)*dx+math.cos(a)*dy)/sy
    return min(w/2-abs(u),h/2-abs(v))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cases",type=Path,required=True)
    p.add_argument("--capture",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    cases={c["id"]:c for c in json.loads(a.cases.read_text(encoding="utf8"))["cases"]}
    meta,images=load(a.capture)
    if set(cases)!=set(meta):raise ValueError("Case mismatch")
    rows=[]
    for name,image in images.items():
        x,y,w,h=meta[name]["roi"];bg=pixel(image,127,95)
        drawn=sum(pixel(image,i,j)!=bg for j in range(y,y+h) for i in range(x,x+w))
        if not drawn:raise ValueError("Empty case: "+name)
        scissor=cases[name].get("scissor")
        leakage=0
        if scissor:
            sx,sy,sw,sh=scissor
            leakage=sum(pixel(image,i,j)!=bg for j in range(96) for i in range(128)
                        if not (sx<=i<sx+sw and sy<=j<sy+sh))
            if leakage:raise ValueError("Geometric clipping leak: "+name+" "+str(leakage))
        rows.append({"id":name,"roi_drawn_pixels":drawn,"scissor_outside_pixels":leakage,"background_rgba":list(bg),
                     "left_edge_drawn":sum(pixel(image,0,j)!=bg for j in range(96)),
                     "top_edge_drawn":sum(pixel(image,i,0)!=bg for i in range(128))})
    pairs=[]
    for label,filt,clipped,unclipped in [
        ("crop","nearest","crop_clip_nearest","crop_unclipped_nearest"),
        ("crop","linear","crop_clip_linear","crop_unclipped_linear"),
        ("magnified","linear","edge_clip_linear","edge_bleed_linear")]:
        c=cases[clipped];u=cases[unclipped]
        if len(c["draws"])!=1 or len(u["draws"])!=1:raise ValueError("Expected one draw")
        cd=dict(c["draws"][0]);ud=dict(u["draws"][0]);cd.pop("clip");ud.pop("clip")
        if cd!=ud:raise ValueError("Unmatched crop pair")
        x,y,w,h=c["roi"];edge=interior=outside=maximum=0
        for j in range(y,y+h):
            for i in range(x,x+w):
                pa,pb=pixel(images[clipped],i,j),pixel(images[unclipped],i,j)
                delta=max(abs(v-z) for v,z in zip(pa,pb));maximum=max(maximum,delta)
                if not delta:continue
                d=edge_distance(i,j,cd)
                if d<0:outside+=1
                elif d<=1.5:edge+=1
                else:interior+=1
        pairs.append({"case":label,"filter":filt,"edge_band_texels":1.5,"changed_edge_pixels":edge,
                      "changed_interior_pixels":interior,"changed_outside_pixels":outside,
                      "max_channel_delta":maximum})
    probes=[]
    border=(0,235,255);neighbor=(255,24,72)
    direction=[n-b for n,b in zip(neighbor,border)]
    norm=sum(v*v for v in direction)
    for name in ("edge_clip_linear","edge_bleed_linear","edge_inset_linear"):
        sample=list(pixel(images[name],32,32))
        projection=sum((v-b)*d for v,b,d in zip(sample,border,direction))/norm
        probes.append({"id":name,"xy":[32,32],"rgba":sample,"neighbor_projection":projection})
    filters=[]
    for kind in ("magnify","rotate"):
        im_a,im_b=images[kind+"_nearest"],images[kind+"_linear"]
        count=sum(im_a[i:i+4]!=im_b[i:i+4] for i in range(0,len(im_a),4))
        if not count:raise ValueError("Filter pair has no visible difference: "+kind)
        filters.append({"case":kind,"changed_pixels":count,"max_channel_delta":max(abs(x-y) for x,y in zip(im_a,im_b))})
    result={"format":"hc102-edge-audit/1","cases":rows,"clip_uv_pairs":pairs,"border_probes":probes,
            "filter_differences":filters,"border_reference":{"rgb":border,"neighbor_rgb":neighbor},
            "scope":"Neighbor projection is a proxy at a single magnified border sample. Geometric scissor is checked outside its rectangle."}
    with a.output.open("x",encoding="utf8") as f:json.dump(result,f,indent=2);f.write("\n")
if __name__=="__main__":main()
