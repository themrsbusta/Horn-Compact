"""Paired vector animation capture validator. Python standard library only."""
import argparse, copy, hashlib, importlib.util, json, re, sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=Path("G:/Horn-Compact")
OLD=ROOT/"HC-SVG-ANIMATION-OS220-PANTHER-C-252"
REV=ROOT/"HC-SVG-ANIMATION-OS220-REVIEW-PANTHER-C-256"
OLD_SEAL="2a83e73ccfbd6fb199a9b616e3a00f4f4714378506cbc95d38a3ad79f9f1ac7e"
REV_SEAL="fa23a1a23090a249a32cba64b206facd2feb3a70e7bf002832a277df46393a6b"
HEX=re.compile(r"[0-9a-f]{64}\Z")
BG=[20,25,36]

def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def canonical(o): return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def unique(pairs):
    d={}
    for k,v in pairs:
        require(k not in d,"duplicate JSON key "+k);d[k]=v
    return d
def parse(b): return json.loads(b,object_pairs_hook=unique)
def sealed(root,seal,names):
    raw=(root/"SHA256SUMS").read_bytes()
    require(sha(raw)==seal,"seal "+str(root))
    entries={}
    for line in raw.decode("utf-8-sig").splitlines():
        if len(line)>66:
            n=line[66:].replace(chr(92),"/").lstrip("*")
            require(n not in entries,"duplicate manifest entry");entries[n]=line[:64]
    for n in names: require(sha((root/n).read_bytes())==entries.get(n),"sealed file "+n)
    return entries
def old_module():
    sealed(OLD,OLD_SEAL,["animate.py"])
    spec=importlib.util.spec_from_file_location("hc252",OLD/"animate.py")
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def profile(name):
    a=old_module()
    if name=="os252":
        a.verify(a.S,["oracle.py"]+["fixtures/"+c+".svg" for c in a.CASES]+
                 ["reference/"+c+".rgba" for c in a.CASES])
        src={c:sha((a.S/"fixtures"/(c+".svg")).read_bytes()) for c in a.CASES}
        p=dict(name=name,width=a.W,height=a.H,cases=list(a.CASES),ticks=list(a.TICKS),
               tick_unit="1/60-second",contract_sha256=sha((OLD/"animate.py").read_bytes()),
               sources=src,background=BG)
    elif name=="os256":
        sealed(REV,REV_SEAL,["review.py","metrics.json"])
        m=parse((REV/"metrics.json").read_bytes())
        p=dict(name=name,width=96,height=64,cases=["badge"],ticks=[f["ms"] for f in m["frames"]],
               tick_unit="millisecond",contract_sha256=sha((REV/"review.py").read_bytes()),
               sources=m["source_sha256"],archive_sha256=m["archive_sha256"],background=BG)
    else: raise ValueError("unknown profile")
    return p
def requested(p,t):
    return (t*1000000+30)//60 if p["tick_unit"]=="1/60-second" else t*1000
def pairs(p): return [(c,t) for c in p["cases"] for t in p["ticks"]]
def integer(v): return type(v) is int and v>=0
def digest(v): return isinstance(v,str) and bool(HEX.fullmatch(v))
def frame_name(c,t): return f"{c}-{t}"
def base_receipt(p,kind,native):
    return dict(format="hc265-capture/1",kind=kind,native_sha256=native,
        profile=p["name"],profile_sha256=sha(canonical(p)),width=p["width"],height=p["height"],
        pixel_format="RGBA8",orientation="top-down",background=BG,
        alpha_format="coverage-u8-pre-background",clock="animation-us-and-monotonic-wall-us",
        engine="synthetic-model",backend="cpu",device="in-memory",frames=[])
def validate(m,read,p,pin):
    require(digest(pin),"invalid native pin")
    require(m.get("format")=="hc265-capture/1","receipt format")
    require(m.get("kind") in ("synthetic","runtime"),"capture kind")
    require(m.get("native_sha256")==pin,"native identity")
    for k,v in dict(profile=p["name"],profile_sha256=sha(canonical(p)),width=p["width"],
          height=p["height"],pixel_format="RGBA8",orientation="top-down",background=BG,
          alpha_format="coverage-u8-pre-background",clock="animation-us-and-monotonic-wall-us").items():
        require(m.get(k)==v,"contract "+k)
    for k in ("engine","backend","device"):
        require(isinstance(m.get(k),str) and m[k].strip(),"renderer "+k)
    if m["kind"]=="runtime":
        require(all(m[k] not in ("synthetic-model","cpu","in-memory") for k in ("engine","device"))
                and m["backend"]!="cpu","synthetic renderer labelled runtime")
    expected=pairs(p);fs=m.get("frames")
    require(isinstance(fs,list) and len(fs)==len(expected),"frame count")
    out={};last={}
    for f,(c,t) in zip(fs,expected):
        require(f.get("case")==c and type(f.get("tick")) is int and f["tick"]==t,"frame order/id")
        e,w=f.get("elapsed_us"),f.get("capture_us")
        require(integer(e) and integer(w),"invalid clock")
        if c in last: require(e>last[c][0] and w>last[c][1],"non-increasing clock "+c)
        last[c]=(e,w)
        stem=frame_name(c,t);buf=[]
        for ext,n in (("rgba",p["width"]*p["height"]*4),("alpha",p["width"]*p["height"])):
            name=stem+"."+ext
            require(f.get(ext)==name and digest(f.get(ext+"_sha256")),"file identity "+name)
            b=read(name)
            require(len(b)==n and sha(b)==f[ext+"_sha256"],"file hash/size "+name)
            if ext=="rgba": require(all(x==255 for x in b[3::4]),"background must be opaque")
            buf.append(b)
        out[c,t]=(f,buf[0],buf[1])
    return out
def metric(a,b,w,h,channels,tol):
    require(len(a)==len(b)==w*h*channels,"metric size")
    maximum=0;count=0;box=None
    for i in range(w*h):
        d=max(abs(a[i*channels+k]-b[i*channels+k]) for k in range(channels))
        maximum=max(maximum,d)
        if d>tol:
            x,y=i%w,i//w;count+=1
            if box is None: box=[x,y,x+1,y+1]
            else: box=[min(box[0],x),min(box[1],y),max(box[2],x+1),max(box[3],y+1)]
    return dict(max_error=maximum,divergent_pixels=count,bbox_xyxy=box)
def compare(ma,ra,mb,rb,p,pina,pinb,tol=3,time_tol=2000,wall_tol=None):
    require(type(tol) is int and 0<=tol<=255 and integer(time_tol)
            and (wall_tol is None or integer(wall_tol)),"tolerances")
    a=validate(ma,ra,p,pina);b=validate(mb,rb,p,pinb)
    for k in ("kind","engine","backend","device"):
        require(ma[k]==mb[k],"unmatched "+k)
    rows=[]
    for c,t in pairs(p):
        fa,ia,aa=a[c,t];fb,ib,ab=b[c,t]
        goal=requested(p,t)
        drift=[abs(fa["elapsed_us"]-goal),abs(fb["elapsed_us"]-goal)]
        delta=abs(fa["elapsed_us"]-fb["elapsed_us"])
        wall=abs(fa["capture_us"]-fb["capture_us"])
        rgb=metric(ia,ib,p["width"],p["height"],4,tol)
        alpha=metric(aa,ab,p["width"],p["height"],1,tol)
        passed=(not rgb["divergent_pixels"] and not alpha["divergent_pixels"]
                and max(drift)<=time_tol and delta<=time_tol
                and (wall_tol is None or wall<=wall_tol))
        rows.append(dict(case=c,tick=t,requested_us=goal,baseline_drift_us=drift[0],
                         candidate_drift_us=drift[1],pair_delta_us=delta,
                         wall_delta_us=wall,rgba=rgb,alpha=alpha,passed=passed))
    return dict(format="hc265-report/1",kind=ma["kind"],profile=p["name"],
                profile_sha256=sha(canonical(p)),baseline_native=pina,candidate_native=pinb,
                renderer={k:ma[k] for k in ("engine","backend","device")},
                tolerance=dict(channel=tol,time_us=time_tol,wall_us=wall_tol),
                passed=all(r["passed"] for r in rows),frames=rows,
                limitation="Hashes and receipts do not authenticate capture origin or prove runtime performance.")
def disk_reader(root):
    root=root.resolve(strict=True)
    def read(n):
        require(re.fullmatch(r"[a-z0-9_-]+\.(rgba|alpha)",n) is not None,"unsafe name")
        f=root/n
        require(not f.is_symlink() and f.resolve(strict=True).parent==root and f.is_file(),"unsafe file")
        require(f.stat().st_size<=16*1024*1024,"oversized frame")
        return f.read_bytes()
    return read
def receipt(root):
    f=root/"capture.json"
    require(not f.is_symlink() and f.stat().st_size<=4*1024*1024,"unsafe receipt")
    return parse(f.read_bytes())
def file_sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def selftest():
    # Reuse the OS252 vector oracle. All capture buffers stay in memory.
    a=old_module();p=profile("os252")
    a.verify(a.S,["oracle.py"]+["fixtures/"+c+".svg" for c in a.CASES])
    spec=importlib.util.spec_from_file_location("hc121",a.S/"oracle.py")
    o=importlib.util.module_from_spec(spec);spec.loader.exec_module(o)
    pin=sha(b"synthetic baseline");pinb=sha(b"synthetic candidate")
    ma=base_receipt(p,"synthetic",pin);data={}
    for c in p["cases"]:
        cmds=o.compile_svg(a.S/"fixtures"/(c+".svg"))
        for t in p["ticks"]:
            rgba,alpha=a.vector(o,cmds,a.pose(t))
            stem=frame_name(c,t);rn=stem+".rgba";an=stem+".alpha"
            data[rn]=rgba;data[an]=alpha
            us=requested(p,t)
            ma["frames"].append(dict(case=c,tick=t,elapsed_us=us,capture_us=us+100,
                rgba=rn,alpha=an,rgba_sha256=sha(rgba),alpha_sha256=sha(alpha)))
    mb=copy.deepcopy(ma);mb["native_sha256"]=pinb
    run=lambda m,d: compare(ma,data.__getitem__,m,d.__getitem__,p,pin,pinb)
    require(run(mb,data)["passed"],"positive")
    results={"positive":True}
    for ext in ("rgba","alpha"):
        m=copy.deepcopy(mb);d=data.copy();f=m["frames"][0];n=f[ext]
        buf=bytearray(d[n]);buf[0]=(buf[0]+80)%256;d[n]=bytes(buf);f[ext+"_sha256"]=sha(d[n])
        require(not run(m,d)["passed"],ext+" negative");results[ext+"_negative"]=True
    m=copy.deepcopy(mb);m["frames"][1]["elapsed_us"]+=5000
    require(not run(m,data)["passed"],"time negative");results["time_negative"]=True
    for label,mut in (("order",lambda m:m["frames"].reverse()),
                      ("hash",lambda m:m["frames"][0].update(rgba_sha256="0"*64)),
                      ("backend",lambda m:m.update(backend="other")),
                      ("missing",lambda m:m["frames"].pop())):
        m=copy.deepcopy(mb);mut(m)
        try: run(m,data)
        except ValueError: results[label+"_rejected"]=True
        else: raise ValueError(label+" not rejected")
    return dict(format="hc265-selftest/1",passed=True,tests=results,
                kind="synthetic",frames=len(pairs(p)),profile_sha256=sha(canonical(p)))
def main():
    ap=argparse.ArgumentParser()
    sub=ap.add_subparsers(dest="cmd",required=True)
    d=sub.add_parser("describe");d.add_argument("profile",choices=["os252","os256"])
    s=sub.add_parser("selftest");s.add_argument("--output",type=Path)
    c=sub.add_parser("compare");c.add_argument("--profile",choices=["os252","os256"],required=True)
    for side in ("baseline","candidate"):
        c.add_argument("--"+side,type=Path,required=True)
        c.add_argument("--"+side+"-sha256",required=True)
        c.add_argument("--"+side+"-binary",type=Path)
    c.add_argument("--tolerance",type=int,default=3)
    c.add_argument("--time-tolerance-us",type=int,default=2000)
    c.add_argument("--wall-tolerance-us",type=int)
    c.add_argument("--output",type=Path,required=True)
    q=ap.parse_args()
    if q.cmd=="describe":
        p=profile(q.profile);print(json.dumps(dict(profile=p,sha256=sha(canonical(p))),indent=2));return 0
    if q.cmd=="selftest": result=selftest()
    else:
        for side in ("baseline","candidate"):
            path=getattr(q,side+"_binary");pin=getattr(q,side+"_sha256")
            require(digest(pin),"invalid "+side+" pin")
            if path: require(file_sha(path)==pin,side+" binary hash")
        result=compare(receipt(q.baseline),disk_reader(q.baseline),
          receipt(q.candidate),disk_reader(q.candidate),profile(q.profile),
          q.baseline_sha256,q.candidate_sha256,q.tolerance,q.time_tolerance_us,q.wall_tolerance_us)
        result["binary_files_checked"]={s:bool(getattr(q,s+"_binary")) for s in ("baseline","candidate")}
    if q.output:
        with q.output.open("x",encoding="utf8") as f: json.dump(result,f,indent=2,sort_keys=True);f.write("\n")
    else: print(json.dumps(result,indent=2))
    return 0 if result["passed"] else 1
if __name__=="__main__":
    try: sys.exit(main())
    except (ValueError,KeyError,OSError,TypeError) as e:
        print("invalid:",e,file=sys.stderr);sys.exit(2)
