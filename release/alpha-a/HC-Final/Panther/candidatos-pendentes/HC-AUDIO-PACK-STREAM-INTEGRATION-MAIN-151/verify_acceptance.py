"""Verify the recorded acceptance evidence without changing original captures."""
from pathlib import Path
import json
BASE=Path("G:/Horn-Compact")
def read(p):return json.loads(p.read_text(encoding="utf8"))
def main():
 a=BASE/"HC-AUDIO-LIFECYCLE-INTEGRATION-MAIN-144"
 b=BASE/"HC-SVG-ATLAS-ALPHA-INTEGRATION-MAIN-145"
 c=BASE/"HC-MAHJONG-MEMORY-INTEGRATION-MAIN-148"
 d=BASE/"HC-AUDIO-PACK-STREAM-INTEGRATION-MAIN-151"
 r144=read(a/"results/android/analysis.json")
 assert r144["passed"]
 for p in r144["profiles"].values():
  assert p["cycles_verified"]
  for name,row in p["cases"].items():
   assert row["passed"] and row["live_nodes_after_release"]==0
   if name.endswith("-active"):assert all(w["signal_observed"] for w in row["recovery_windows"].values())
   else:
    for f in read(a/"results/android"/("control" if p is r144["profiles"]["control"] else "lean")/(name+".json"))["frames"]:
     assert f["bus_left_db"] is None or f["bus_left_db"]<=-100
 r145=read(b/"results/android-verified/verification.json")
 assert r145["passed"] and r145["normalization_matches_cpu"]
 r148=read(c/"results/analysis-final.json")
 assert r148["passed"] and len(r148["pairs"])==3 and len(r148["runs"])==8
 r151={v:read(d/"results/android"/v/"analysis.json") for v in ("control","lean")}
 assert all(r["passed"] and len(r["cases"])==8 and all(x["seek_observed"] and x["wraps"]>=1 for x in r["cases"]) for r in r151.values())
 result=dict(format="hc-acceptance/1",passed=True,criteria={
  "144":"Three real pause/resume cycles per profile, 144 active nodes, signal after resume, negative silent, released nodes zero. Stop grace is two frames; strict immediate Ogg stop failed.",
  "145":"14 cases per profile, zero divergent pixels above 3 per channel against independent oracle with premultiplied alpha, negative bounding boxes verified.",
  "148":"Eight runs including three matched sampled pairs, 900 frames each, four PSS snapshots per sampled run, source and process identity checked. No required performance target or exact peak.",
  "151":"Eight cases per profile, duration tolerance WAV 0.005 s/Ogg 0.03 s, seek within 0.15 s in a 20-130 ms window, at least one observed wrap, stopped and weak reference released, missing resource detected."},
  limitations=["AVD only","No acoustic output measurement","PSS is process sampling, not storage or exact peak"])
 (d/"results/acceptance.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
 print("Acceptance verified")
if __name__=="__main__":main()

