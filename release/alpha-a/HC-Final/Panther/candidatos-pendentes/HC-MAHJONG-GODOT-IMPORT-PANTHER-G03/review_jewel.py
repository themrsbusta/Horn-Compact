"""Revisão técnica local da importação, com ciclo de vida limitado."""
import json
import runpy
import time
import urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
h=runpy.run_path("G:/Horn-Compact/HC-HQ2X-VISUAL-DECISIONS-MAIN-233/review_jewel.py")
cli,workers=h["cli"],h["workers"]
TASK="panther-hc-mahjong-godot-g03-review-20261231"
def main():
    op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open("http://127.0.0.1:8095/health",timeout=5) as r:health=json.load(r)
    if health.get("status")!="ok" or health.get("version")!="1.1-beta.2-panthera-mcp":raise RuntimeError("HAME incompatível")
    if workers() or any(t["state"] in ("queued","running") for t in cli("list")):raise RuntimeError("Trabalho preexistente")
    if (ROOT/"jewel-review.json").exists():raise FileExistsError("parecer já existe")
    started=time.time()
    cli("submit-task","--task-id",TASK,"--task","Revise as conclusões técnicas e indique limitações concretas e a próxima verificação mínima. Não execute ações.",
        "--input-text",
        "Horn Compact Godot 3.6. Quatro SVGs Mahjong importados pelo editor Godot desktop a 1, 0,75 e 0,5. "
        "Conferi 12 contêineres .stex e decodifiquei os pixels reais. Os tamanhos em RGBA são 49.152/27.648/12.288 bytes para a peça "
        "e 16.384/9.216/4.096 por efeito. Comparei com Qt sobre fundos claro e escuro. Há diferenças de pixels e alguns limites de alfa. "
        "O contexto GLES2 abriu na RX 6600 com render loop desativado. Não houve cena em jogo, Android ou medição de memória/desempenho. "
        "O editor manteve detect_3d=true. Quais conclusões são justificadas e que riscos visuais ou de importação precisam de verificação?", "--notify-on")
    result=None;stop="not_requested"
    try:
        end=time.monotonic()+210
        while time.monotonic()<end:
            row=cli("status",TASK)
            if row["state"] in ("completed","failed","needs_attention"):result=row;break
            time.sleep(2)
        if result is None:raise TimeoutError("parecer não terminou")
    finally:
        current=workers()
        pending=[t for t in cli("list") if t["state"] in ("queued","running") and t["id"]!=TASK]
        ours={pid:t for pid,t in current.items() if t>=started}
        if len(ours)==1 and len(current)==1 and not pending:
            cli("stop");end=time.monotonic()+15
            while workers() and time.monotonic()<end:time.sleep(.5)
            stop="confirmed" if not workers() else "requested"
        else:stop="not_requested_to_preserve_other_work"
    data=dict(health=health,worker_stop=stop,state=result["state"],result=result.get("result"),task_id=TASK,hame_preexisting=True)
    with (ROOT/"jewel-review.json").open("x",encoding="utf8") as f:
        json.dump(data,f,indent=2,ensure_ascii=False);f.write("\n")
    print(json.dumps(dict(state=data["state"],worker_stop=stop)))
if __name__=="__main__":main()
