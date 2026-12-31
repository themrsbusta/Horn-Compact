"""Request a bounded textual review using the existing local HAME Bridge."""
import importlib.util
import argparse
import json
from pathlib import Path
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
HELPER = ROOT.parent / "HC-HQ2X-VISUAL-DECISIONS-MAIN-233/review_jewel.py"
TASK = "panther-hc-audio-preflight-242-20261230"

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", action="store_true")
    args = parser.parse_args()
    task = "panther-hc-audio-results-242-20261230" if args.results else TASK
    output = ROOT / ("review-results.json" if args.results else "review.json")
    spec = importlib.util.spec_from_file_location("jewel_local_helper", HELPER)
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(h.ENV["HAME_BRIDGE_URL"] + "/health", timeout=5) as r:
        health = json.load(r)
    if health.get("status") != "ok" or health.get("version") != "1.1-beta.2-panthera-mcp":
        raise RuntimeError("Versão HAME inesperada")
    if h.workers() or any(t["state"] in ("queued", "running") for t in h.cli("list")):
        raise RuntimeError("Há trabalho preexistente")
    if output.exists():
        raise FileExistsError("Parecer já registrado")
    started = time.time()
    context = (
          "OS242: os recursos WAV importados dos dois APKs tiveram o WAV canônico em memória "
          "com SHA igual ao original registrado. O Ogg importado contém os bytes exatos do Ogg "
          "original, ambos decodificados pelo mesmo FFmpeg com PCM idêntico. O PCM original "
          "específico do Ogg foi verificado no manifesto OS36. A 22050 Hz mono, 22050 quadros, "
          "correlação 0,99992784, atraso zero, SNR 38,40 dB, sem amostras em saturação. "
          "O WAV tem origem distinta do Ogg. Nenhum Android foi executado. "
          "Aponte uma limitação concreta dessa evidência e eventual erro de interpretação. "
          "Não execute ações. Identifique humor com [humor] ou [ironia]."
    ) if args.results else (
          "OS242 Horn Compact. FFmpeg e FFprobe locais têm versão e SHA registrados. "
          "FFmpeg declara demuxers WAV/Ogg e decodificadores PCM, Vorbis e Opus. "
          "Nenhum áudio foi aberto ou decodificado. A comparação de WAV com PCM e Ogg "
          "com referência aguarda OS231/239. Indique uma cautela concreta sobre "
          "alinhamento, perdas de codec e clipping. Não alegue validação do arquivo. "
          "Identifique humor com [humor] ou [ironia]."
    )
    h.cli("submit-task", "--task-id", task, "--task",
          "Revise a evidência de áudio e indique riscos de interpretação. Não execute ações.",
          "--input-text", context, "--notify-on")
    result, stop = None, "not_requested"
    try:
        deadline = time.monotonic() + 210
        while time.monotonic() < deadline:
            row = h.cli("status", task)
            if row["state"] in ("completed", "failed", "needs_attention"):
                result = row
                break
            time.sleep(2)
        if result is None:
            raise TimeoutError("Parecer local não terminou")
    finally:
        current = h.workers()
        pending = [t for t in h.cli("list") if t["state"] in ("queued", "running") and t["id"] != task]
        ours = {pid: t for pid, t in current.items() if t >= started}
        if len(ours) == 1 and len(current) == 1 and not pending:
            h.cli("stop")
            deadline = time.monotonic() + 15
            while h.workers() and time.monotonic() < deadline:
                time.sleep(.5)
            stop = "confirmed" if not h.workers() else "requested"
        else:
            stop = "not_requested_to_preserve_other_work"
    data = dict(task_id=task, health=health, state=result["state"], result=result.get("result"),
                worker_stop=stop, review_scope="text_only", hame_preexisting=True)
    with output.open("x", encoding="utf8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(dict(state=data["state"], worker_stop=stop)))

if __name__ == "__main__":
    main()
