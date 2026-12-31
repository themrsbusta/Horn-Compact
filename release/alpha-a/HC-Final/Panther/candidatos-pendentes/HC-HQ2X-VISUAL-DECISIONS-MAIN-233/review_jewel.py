"""Bounded local review. Stop only the isolated worker started by this task."""
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request
import psutil

ROOT = Path(__file__).resolve().parent
BRIDGE = "G:/HAME/Bridge/codigo/src/bridge.py"
HOME = "G:/HAME/Bridge/estado"
TASK = "panther-hc-hq2x-visual-233-20261230"
ENV = dict(os.environ, HAME_BRIDGE_URL="http://127.0.0.1:8095", PYTHONDONTWRITEBYTECODE="1")

def cli(*args):
    p = subprocess.run(["C:/Python311/python.exe", "-B", BRIDGE, "--home", HOME, *args],
                       env=ENV, capture_output=True, timeout=30,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace"))
    return json.loads(p.stdout)

def workers():
    found = {}
    for p in psutil.process_iter(["pid", "cmdline", "create_time"]):
        try:
            args = p.info["cmdline"] or []
            if any(str(x).replace("\\", "/").lower() == BRIDGE.lower() for x in args) and "worker" in args:
                found[p.pid] = p.info["create_time"]
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return found

def main():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(ENV["HAME_BRIDGE_URL"] + "/health", timeout=5) as r:
        health = json.load(r)
    if health.get("status") != "ok" or health.get("version") != "1.1-beta.2-panthera-mcp":
        raise RuntimeError("Versão HAME inesperada")
    if workers() or any(t["state"] in ("queued", "running") for t in cli("list")):
        raise RuntimeError("Há trabalho preexistente; não iniciar outro worker")
    if (ROOT / "review.json").exists():
        raise FileExistsError("Parecer já registrado")
    started = time.time()
    cli("submit-task", "--task-id", TASK, "--task",
        "Revise criticamente as recomendações visuais com base nas observações fornecidas. "
        "Indique riscos concretos e uma verificação mínima. Não execute ações nem alegue inspeção visual própria.",
        "--input-text",
        "Horn Compact Godot 3.6. OS211 gerou no editor desktop HQ2x e bilinear para 12 ícones. "
        "Minha revisão qualitativa recomenda HQ2x já gerado para checked, button_focus, close, dropdown, "
        "toggle_on, toggle_off e updown pela definição de traços. Bilinear para arrow_down, unchecked, "
        "button_normal e tree_bg pela suavidade. error_icon tem duas saídas idênticas e transparentes. "
        "A intenção é remover HQ2x em execução e preservar imagens estáticas se adequadas. "
        "Não houve teste Android nem medição de memória. Que risco ou condição pode mudar estas escolhas? "
        "Responda em português de forma breve e identifique qualquer humor com [humor] ou [ironia].",
        "--notify-on")
    result, stop = None, "not_requested"
    try:
        until = time.monotonic() + 210
        while time.monotonic() < until:
            row = cli("status", TASK)
            if row["state"] in ("completed", "failed", "needs_attention"):
                result = row
                break
            time.sleep(2)
        if result is None:
            raise TimeoutError("Parecer local não terminou")
    finally:
        current = workers()
        pending = [t for t in cli("list") if t["state"] in ("queued", "running") and t["id"] != TASK]
        ours = {pid: t for pid, t in current.items() if t >= started}
        if len(ours) == 1 and len(current) == 1 and not pending:
            cli("stop")
            deadline = time.monotonic() + 15
            while workers() and time.monotonic() < deadline:
                time.sleep(.5)
            stop = "confirmed" if not workers() else "requested"
        else:
            stop = "not_requested_to_preserve_other_work"
    data = dict(health=health, worker_stop=stop, state=result["state"], result=result.get("result"),
                task_id=TASK, hame_preexisting=True, review_scope="text_only")
    with (ROOT / "review.json").open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(dict(state=data["state"], worker_stop=stop)))

if __name__ == "__main__":
    main()
