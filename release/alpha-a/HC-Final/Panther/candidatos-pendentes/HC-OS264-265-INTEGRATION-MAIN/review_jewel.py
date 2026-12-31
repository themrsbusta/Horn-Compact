"""Review acceptance criteria for the paired-capture comparator."""
import importlib.util
import json
import sqlite3
from pathlib import Path
import time
import urllib.request

ROOT=Path(__file__).resolve().parent
HELPER=ROOT.parent/"HC-HQ2X-VISUAL-DECISIONS-MAIN-233/review_jewel.py"
spec=importlib.util.spec_from_file_location("local_helper",HELPER)
h=importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
TASK="panther-hc-os265-acceptance-20261230"

def active_other():
    with sqlite3.connect("file:G:/HAME/Bridge/estado/bridge.sqlite?mode=ro",uri=True,timeout=5) as db:
        return db.execute("SELECT count(*) FROM tasks WHERE state IN ('queued','running') AND id != ?",(TASK,)).fetchone()[0]

def main():
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(h.ENV["HAME_BRIDGE_URL"]+"/health",timeout=5) as r:
        health=json.load(r)
    if health.get("status")!="ok" or health.get("version")!="1.1-beta.2-panthera-mcp":
        raise RuntimeError("HAME inesperado")
    if h.workers() or active_other():
        raise RuntimeError("Trabalho preexistente")
    if (ROOT/"review.json").exists(): raise FileExistsError("Parecer existente")
    started=time.time()
    h.cli("submit-task","--task-id",TASK,"--task",
          "Revise os critérios de aceitação de um comparador de capturas pareadas de animação. "
          "Identifique riscos concretos de falso positivo e sugira verificações mínimas.",
          "--input-text",
          "OS265 exige quadros e tempo pareados, ativos OS256 e modelo OS252. "
          "Não há capturas Android pareadas verificadas. O comparador deve validar identidade dos "
          "insumos, sequência temporal completa e alfa, com testes sintéticos positivo e negativo. "
          "Limites de RAM, CPU/GPU e fluidez continuam sem medição. Revisão textual sem execução.",
          "--notify-on")
    result=None
    stop="not_requested"
    try:
        until=time.monotonic()+210
        while time.monotonic()<until:
            row=h.cli("status",TASK)
            if row["state"] in ("completed","failed","needs_attention"):
                result=row
                break
            time.sleep(2)
        if result is None: raise TimeoutError("Consultar status antes de reenviar")
    finally:
        current=h.workers()
        pending=active_other()
        ours={pid:t for pid,t in current.items() if t>=started}
        if len(ours)==len(current)==1 and not pending and result is not None:
            h.cli("stop")
            deadline=time.monotonic()+15
            while h.workers() and time.monotonic()<deadline: time.sleep(.5)
            stop="confirmed" if not h.workers() else "requested"
    out={"task_id":TASK,"health":health,"state":result["state"],"result":result.get("result"),
         "worker_stop":stop,"hame_preexisting":True}
    with (ROOT/"review.json").open("x",encoding="utf8") as f:
        json.dump(out,f,ensure_ascii=False,indent=2);f.write("\n")
    print(json.dumps({"state":out["state"],"worker_stop":stop}))
if __name__=="__main__": main()
