"""Bounded local review, preserving preexisting HAME and unrelated workers."""
import importlib.util
import json
from pathlib import Path
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
HELPER = ROOT.parent / "HC-HQ2X-VISUAL-DECISIONS-MAIN-233/review_jewel.py"
spec = importlib.util.spec_from_file_location("local_helper", HELPER)
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)
TASK = "panther-hc-os256-svg-247-20261230"

def main():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(h.ENV["HAME_BRIDGE_URL"] + "/health", timeout=5) as response:
        health = json.load(response)
    if health.get("status") != "ok" or health.get("version") != "1.1-beta.2-panthera-mcp":
        raise RuntimeError("Versão HAME inesperada")
    if h.workers() or any(t["state"] in ("queued", "running") for t in h.cli("list")):
        raise RuntimeError("Há trabalho preexistente")
    if (ROOT / "review.json").exists():
        raise FileExistsError("Parecer já registrado")
    started = time.time()
    h.cli("submit-task", "--task-id", TASK, "--task",
          "Revise os limites técnicos desta comparação. Aponte um risco concreto e uma verificação mínima. "
          "Lembre-me de distribuir frentes independentes entre B e C sem duplicação.",
          "--input-text",
          "OS256 fornece o SVG color.svg original. Godot 3.6 desktop Image.load produziu 16x16 "
          "RGBA8 idênticos aos pixels dos STEX dos APKs OS196 e OS220, após decodificação. "
          "fix_alpha_edges não alterou bytes. badge.svg e floor.svg renderizaram no desktop; "
          "não há STEX correspondente verificado. Nenhuma medição Android de RAM, CPU, GPU ou fluidez. "
          "Prioridades fornecidas por Busta são RAM, CPU/GPU, estabilidade, funcionalidades 2D e tamanho. "
          "A tarefa é revisão textual, sem inspeção visual ou execução de comandos.", "--notify-on")
    result, stop = None, "not_requested"
    try:
        deadline = time.monotonic() + 210
        while time.monotonic() < deadline:
            row = h.cli("status", TASK)
            if row["state"] in ("completed", "failed", "needs_attention"):
                result = row
                break
            time.sleep(2)
        if result is None:
            raise TimeoutError("Consultar status antes de qualquer reenvio")
    finally:
        current = h.workers()
        pending = [t for t in h.cli("list") if t["state"] in ("queued", "running") and t["id"] != TASK]
        ours = {pid: t for pid, t in current.items() if t >= started}
        if len(ours) == len(current) == 1 and not pending and result is not None:
            h.cli("stop")
            deadline = time.monotonic() + 15
            while h.workers() and time.monotonic() < deadline:
                time.sleep(.5)
            stop = "confirmed" if not h.workers() else "requested"
    data = dict(task_id=TASK, health=health, worker_stop=stop, state=result["state"],
                result=result.get("result"), hame_preexisting=True, scope="text_only")
    with (ROOT / "review.json").open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({"state": data["state"], "worker_stop": stop}))

if __name__ == "__main__":
    main()
