"""Review measured OS277 results locally; preserve unrelated workers."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import time
import urllib.request

ROOT=Path(__file__).resolve().parent
HELPER=ROOT.parent/"HC-HQ2X-VISUAL-DECISIONS-MAIN-233/review_jewel.py"
spec=importlib.util.spec_from_file_location("local_helper",HELPER)
h=importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
TASK="panther-hc-svg-budget-277-20261231"

def active_other():
    with sqlite3.connect("file:G:/HAME/Bridge/estado/bridge.sqlite?mode=ro",uri=True,timeout=5) as db:
        return db.execute("SELECT count(*) FROM tasks WHERE state IN ('queued','running') AND id != ?",(TASK,)).fetchone()[0]

def main():
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(h.ENV["HAME_BRIDGE_URL"]+"/health",timeout=5) as r: health=json.load(r)
    if health.get("status")!="ok" or health.get("version")!="1.1-beta.2-panthera-mcp":
        raise RuntimeError("HAME inesperado")
    if h.workers() or active_other(): raise RuntimeError("Trabalho preexistente")
    if (ROOT/"review.json").exists(): raise FileExistsError("Parecer existente")
    rows=json.loads((ROOT/"metrics.json").read_text(encoding="utf8"))["rows"]
    brief=[{"asset":r["asset"],"factor":r["factor"],"size":r["size"],
            "rgba8_bytes":r["rgba8_bytes"],"warm_median_us":r["godot_warm_median_us"],
            "rss_bytes":r["process"]["sampled_peak_working_set_bytes"]} for r in rows]
    started=time.time()
    h.cli("submit-task","--task-id",TASK,"--task",
          "Revise a interpretação destas medidas de rasterização SVG. "
          "Identifique o risco técnico mais importante e uma verificação mínima.",
          "--input-text",
          "Godot 3.6 desktop, três SVG autorais OS256, escalas 1, 0.5 e 2. "
          "Cinco cargas por processo. RSS amostrado inclui inicialização e driver, "
          "RGBA8 é payload lógico. Sem medição GPU, energia ou Android. Dados: "+json.dumps(brief),
          "--notify-on")
    result=None;stop="not_requested"
    try:
        until=time.monotonic()+210
        while time.monotonic()<until:
            row=h.cli("status",TASK)
            if row["state"] in ("completed","failed","needs_attention"):
                result=row;break
            time.sleep(2)
        if result is None: raise TimeoutError("Consultar status antes de reenviar")
    finally:
        current=h.workers()
        ours={pid:t for pid,t in current.items() if t>=started}
        if len(ours)==len(current)==1 and not active_other() and result is not None:
            h.cli("stop")
            deadline=time.monotonic()+15
            while h.workers() and time.monotonic()<deadline: time.sleep(.5)
            stop="confirmed" if not h.workers() else "requested"
    out={"task_id":TASK,"health":health,"state":result["state"],
         "result":result.get("result"),"worker_stop":stop,"hame_preexisting":True}
    with (ROOT/"review.json").open("x",encoding="utf8") as f:
        json.dump(out,f,ensure_ascii=False,indent=2);f.write("\n")
    print(json.dumps({"state":out["state"],"worker_stop":stop}))
if __name__=="__main__": main()
