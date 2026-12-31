"""Confere as fontes fixadas no Argos contra os metadados importados."""
import json
import runpy
from pathlib import Path
from extract import ASSETS,SCALES,sha
ROOT=Path(__file__).resolve().parent
B=ROOT.parent/"HC-MAHJONG-LOWRES-B327"/"fixture.py"
def main():
    src=runpy.run_path(str(B))["inputs"]()
    meta=json.loads((ROOT/"results/run02/import-metadata.json").read_text(encoding="utf8"))
    for n in ASSETS:
        raw=src["benchmarks/mahjong36/"+("assets/" if n=="tile" else "effect_assets/")+n+".svg"]
        for tag,scale in SCALES:
            m=meta[n+"-"+tag]
            if m["original_sha256"]!=sha(raw) or m["staged_sha256"]!=sha(raw+b"\n") or m["scale"]!=scale:
                raise ValueError("origem incompatível "+n+"-"+tag)
    print("12 referências de origem conferidas.")
if __name__=="__main__":main()
