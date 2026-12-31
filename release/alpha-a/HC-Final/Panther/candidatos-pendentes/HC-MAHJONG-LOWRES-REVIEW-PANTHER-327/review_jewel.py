"""Consulta técnica local e limitada para as revisões OS327 e OS331."""
import json
import runpy
import time
import urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parent
H=runpy.run_path("G:/Horn-Compact/HC-HQ2X-VISUAL-DECISIONS-MAIN-233/review_jewel.py")
cli,workers=H["cli"],H["workers"]
TASK="panther-hc-os327-331-review-20261231"

def main():
    o=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with o.open("http://127.0.0.1:8095/health",timeout=5) as r:health=json.load(r)
    if health.get("status")!="ok" or health.get("version")!="1.1-beta.2-panthera-mcp":
        raise RuntimeError("Versão HAME inesperada")
    if workers() or any(t["state"] in ("queued","running") for t in cli("list")):
        raise RuntimeError("Trabalho preexistente; não iniciar outro worker")
    if (ROOT/"jewel-review.json").exists():raise FileExistsError("Parecer já registrado")
    started=time.time()
    cli("submit-task","--task-id",TASK,"--task",
        "Revise criticamente as duas conclusões técnicas. Aponte limitações e uma verificação mínima para cada uma. Não execute ações.",
        "--input-text",
        "Horn Compact, Godot 3.6. OS327: quatro SVGs, peça e três efeitos Mahjong, rasterizados em Qt a 1, 0,75 e 0,5. "
        "Comparei com redução suave do raster 1x. Na peça, cinco componentes vermelhos >=2 pixels preservados em ambas as rotas; "
        "há diferenças de pixels e limites de alfa em efeitos. Não houve importação Godot, GLES2 ou teste Android. "
        "OS331: patch mantém mutex durante callback e Enqueue; finish sinaliza parada e espera cada lock. "
        "Modelo condicional mostra reentrância com mutex recursivo de Godot 3.6, espera circular se Enqueue aguardar outro callback, "
        "e callback antigo após reinício se a plataforma o permitir. Não houve execução C++/OpenSL/Android. "
        "Quais riscos concretos merecem teste e quais conclusões não se sustentam só com esses dados?",
        "--notify-on")
    result=None;stop="not_requested"
    try:
        end=time.monotonic()+210
        while time.monotonic()<end:
            row=cli("status",TASK)
            if row["state"] in ("completed","failed","needs_attention"):
                result=row;break
            time.sleep(2)
        if result is None:raise TimeoutError("Parecer local não terminou")
    finally:
        current=workers()
        pending=[t for t in cli("list") if t["state"] in ("queued","running") and t["id"]!=TASK]
        ours={pid:t for pid,t in current.items() if t>=started}
        if len(ours)==1 and len(current)==1 and not pending:
            cli("stop")
            end=time.monotonic()+15
            while workers() and time.monotonic()<end:time.sleep(.5)
            stop="confirmed" if not workers() else "requested"
        else:stop="not_requested_to_preserve_other_work"
    data=dict(health=health,worker_stop=stop,state=result["state"],result=result.get("result"),
              task_id=TASK,hame_preexisting=True,review_scope="text_only")
    with (ROOT/"jewel-review.json").open("x",encoding="utf8") as f:
        json.dump(data,f,indent=2,ensure_ascii=False);f.write("\n")
    print(json.dumps(dict(state=data["state"],worker_stop=stop),ensure_ascii=False))
if __name__=="__main__":main()
