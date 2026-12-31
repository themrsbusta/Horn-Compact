"""Cross-check the captured metrics with Panther C's independent region measurer."""
import importlib.util
import json
from pathlib import Path
import sys
import zipfile
import analyze

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
VERIFIER = Path("G:/Horn-Compact/HC-ATLAS-FILTER-BLEED-VERIFY-PANTHER-C-216/verify.py")


def main():
    import hashlib
    digest = lambda b: hashlib.sha256(b).hexdigest()
    manifest = (VERIFIER.parent/"SHA256SUMS").read_bytes()
    if (digest(manifest) != "40ae35321849028f26d908b739e669cfcd49606f323c27e1bdadfacd56d50d9d"
        or digest(VERIFIER.read_bytes()) != "5141cd6d108d39c019c434b5b967c8d17ea6ace2789fb5c4342a65fe17df2f40"):
        raise ValueError("Independent verifier changed")
    spec = importlib.util.spec_from_file_location("panther_c_verify", VERIFIER)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)
    report = json.loads((ROOT/"results/metrics.json").read_bytes())
    with zipfile.ZipFile(ROOT/"results/captures.zip") as z:
        capture = json.loads(z.read("capture.json"))
        lookup = {(r["pattern"],r["scale"],r["phase"],r["config"]):r for r in capture["records"]}
        for r in report["cases"]:
            p,s,h,c = (r[k] for k in ("pattern","scale","phase","config"))
            a = z.read(lookup[p,s,h,"reference-nearest" if c=="nearest" else "reference-linear"]["file"])
            b = z.read(lookup[p,s,h,c]["file"])
            masks = {k:[] for k in ("edge","interior","outside")}
            for y in range(20):
                for x in range(20):
                    u,v = (x+.5-3-h)/s,(y+.5-3-h)/s
                    area = "outside" if not (0<=u<4 and 0<=v<2) else (
                        "interior" if 1<=u<3 and .5<=v<1.5 else "edge")
                    for k in masks:
                        masks[k].append(k==area)
            for area, mask in masks.items():
                measured = verifier.measure(a,b,20,20,mask,3)
                expected = r["metrics"][area]
                if (measured["max_rgba"] != expected["max_abs_rgba"]
                    or measured["divergent_by_rgba"] != expected["changed_by_channel"]
                    or measured["divergent_pixels"] != expected["changed_pixels"]
                    or measured["region_pixels"] != expected["sampled_pixels"]):
                    raise ValueError("Metric disagreement: "+str((p,s,h,c,area)))
    print(json.dumps(dict(cases=len(report["cases"]),regions_checked=3*len(report["cases"]),
                          verifier_sha256=analyze.sha(VERIFIER.read_bytes()),matched=True)))


if __name__ == "__main__":
    main()
