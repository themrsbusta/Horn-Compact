"""Fast OS256 profile protocol smoke test; artificial pixels, not captures."""
import json, sys
import comparator as c

p=c.profile("os256")
pin=c.sha(b"test-only-A")
pinb=c.sha(b"test-only-B")
a=c.base_receipt(p,"synthetic",pin)
data={}
w,h=p["width"],p["height"]
for case,tick in c.pairs(p):
    rgba=bytes((20,25,36,255))*(w*h)
    alpha=bytes([tick%256])*(w*h)
    stem=c.frame_name(case,tick)
    rn,an=stem+".rgba",stem+".alpha"
    data[rn]=rgba;data[an]=alpha
    us=c.requested(p,tick)
    a["frames"].append(dict(case=case,tick=tick,elapsed_us=us,capture_us=us+100,
        rgba=rn,alpha=an,rgba_sha256=c.sha(rgba),alpha_sha256=c.sha(alpha)))
import copy
b=copy.deepcopy(a);b["native_sha256"]=pinb
def run(m,buf):
    return c.compare(a,data.__getitem__,m,buf.__getitem__,p,pin,pinb)
assert run(b,data)["passed"]
bad=copy.deepcopy(b);buf=data.copy();f=bad["frames"][3]
buf[f["alpha"]]=bytes([0])*(w*h)
f["alpha_sha256"]=c.sha(buf[f["alpha"]])
assert not run(bad,buf)["passed"]
bad=copy.deepcopy(b);bad["frames"][1]["elapsed_us"]+=5000
assert not run(bad,data)["passed"]
result=dict(format="hc265-profile-smoke/1",profile="os256",kind="synthetic",
    profile_sha256=c.sha(c.canonical(p)),frames=len(c.pairs(p)),
    positive=True,alpha_negative=True,time_negative=True,passed=True)
if len(sys.argv)>1:
    with open(sys.argv[1],"x",encoding="utf8") as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write(chr(10))
print(json.dumps(result))
