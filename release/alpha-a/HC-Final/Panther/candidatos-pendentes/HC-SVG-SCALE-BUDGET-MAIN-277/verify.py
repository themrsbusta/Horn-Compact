"""Check the recorded measurements without rerunning Godot."""
import json
from pathlib import Path
import statistics

ROOT=Path(__file__).resolve().parent
def require(ok,msg):
    if not ok: raise ValueError(msg)
def main():
    m=json.loads((ROOT/"metrics.json").read_text(encoding="utf8"))
    rows=m["rows"]
    require(len(rows)==9 and {(r["asset"],r["factor"]) for r in rows}==
            {(a,f) for a in ("color","badge","floor") for f in (0.5,1,2)},"matriz")
    base={r["asset"]:r for r in rows if r["factor"]==1}
    for r in rows:
        w,h=r["size"];s=r["process"];n=r["negative_control"]
        require([w,h]==[round(v*r["factor"]) for v in base[r["asset"]]["size"]],"dimensão")
        require(r["rgba8_bytes"]==w*h*4,"payload")
        require(r["alpha_zero"]+r["alpha_partial"]+r["alpha_opaque"]==w*h,"alfa")
        require(n["different_pixels"]==n["alpha_different_pixels"]==1,"controle negativo")
        require(len(r["godot_load_samples_us"])==5 and
                r["godot_warm_median_us"]==statistics.median(r["godot_load_samples_us"][1:]),"tempo")
        require(s["sha256"]==m["godot_sha256"] and s["returncode"]==0 and not s["timed_out"]
                and s["sampled_peak_working_set_bytes"]>0,"processo")
    print("9 pontos e controles verificados")
if __name__=="__main__": main()
