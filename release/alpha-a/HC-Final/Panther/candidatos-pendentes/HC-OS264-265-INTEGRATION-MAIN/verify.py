"""Verify sealed deliveries and rerun the bounded synthetic comparator tests."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(BASE/"HC-PRIVATE-PUBLISH-REVISION-PANTHER-B"))
import publish as publisher

B="HC-JPEG-DISCREPANCY-PANTHER-B-264"
C="HC-VECTOR-RUNTIME-COMPARATOR-PANTHER-C-265"
SEALS={B:"33b0314fae62860ff429604ef9ec3c6c34285ba10567998706e9ba4d30a3d1a9",
       C:"52b6391899cbfcc41c7f105cf46e571f1dd790ea689bc68d08e294759214fb41"}
def sha(b): return hashlib.sha256(b).hexdigest()
def main():
    plans={}
    for name,seal in SEALS.items():
        if sha((BASE/name/"SHA256SUMS").read_bytes())!=seal: raise ValueError("Selo divergente "+name)
        plan=publisher.build(BASE,name)
        plans[name]={"seal_sha256":seal,"plan_sha256":publisher.r.digest(publisher.r.encode(plan)),
                     "entries":len(plan["entries"])}
    metrics=json.loads((BASE/B/"results/metrics.json").read_text(encoding="utf8"))["comparisons"]
    expected={"png_source_vs_import196":0,"jpeg_source_pillow_vs_import196":60,
              "jpeg_source_ffmpeg_vs_import196":256,"jpeg_source_pillow_vs_ffmpeg":255,
              "jpeg_import196_vs_220":0}
    for k,v in expected.items():
        if metrics[k]["different_pixels"]!=v: raise ValueError("Métrica divergente "+k)
    tests=[]
    for args in (["comparator.py","selftest"],["test_os256.py"]):
        result=subprocess.run([sys.executable,"-B",str(BASE/C/args[0]),*args[1:]],
                              capture_output=True,timeout=60,check=True)
        data=json.loads(result.stdout)
        if data.get("passed") is not True: raise ValueError("Teste falhou")
        tests.append(data)
    report={"format":"hc-integration-verification/1","plans":plans,"jpeg_checks":expected,
            "synthetic_tests":tests,"runtime_verified":False,"android_captures_verified":False}
    (ROOT/"verification.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print("Selo e testes verificados",len(plans),len(tests))
if __name__=="__main__": main()
