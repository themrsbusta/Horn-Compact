"""Verify the OS211 inputs and emit the manually reviewed OS233 decisions."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT = ROOT.parent / "HC-THEME-RESIZE-VISUAL-PANTHER-B-233"
REPORT_SHA = "3d0412c89599d2b4e71012c97c2e8797c0f1f739d56cb5a7b4de3e8ed36e7109"
CHOICES = {
    "arrow_down": ("bilinear", "O triângulo permanece reconhecível e a borda fica suave."),
    "checked": ("hq2x_baked", "O traço da marca fica mais definido na saída HQ2x existente."),
    "unchecked": ("bilinear", "O contorno permanece legível com cantos suaves."),
    "button_normal": ("bilinear", "O gradiente e a borda mantêm a forma com transição suave."),
    "button_focus": ("hq2x_baked", "A borda azul de foco fica mais definida."),
    "close": ("hq2x_baked", "O X fica mais nítido. Conferir contraste no fundo real."),
    "dropdown": ("hq2x_baked", "A ponta da seta fica mais definida na saída existente."),
    "tree_bg": ("bilinear", "A diferença é discreta e a transição do fundo é suave."),
    "toggle_on": ("hq2x_baked", "O texto ON e o anel colorido ficam mais definidos."),
    "toggle_off": ("hq2x_baked", "O texto OFF e o anel ficam mais definidos."),
    "error_icon": ("identical", "Saídas idênticas e transparentes. Verificar a intenção de uso antes de exibir."),
    "updown": ("hq2x_baked", "As duas setas ficam mais distintas na saída existente."),
}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = INPUT / "evidence/os211.json"
    if sha(report) != REPORT_SHA:
        raise ValueError("OS211 report hash mismatch")
    entries = json.loads(report.read_text(encoding="utf8"))["entries"]
    if len(entries) != len(CHOICES) or {e["name"] for e in entries} != set(CHOICES):
        raise ValueError("Unexpected OS211 element set")
    rows = []
    for e in entries:
        name = e["name"]
        for key, folder in (("source", "original"), ("hq", "hq"), ("linear", "linear")):
            if sha(INPUT / folder / (name + ".png")) != e[key + "_sha256"]:
                raise ValueError("Input hash mismatch: " + name + " " + key)
        choice, reason = CHOICES[name]
        rows.append(dict(name=name, choice=choice, reason=reason,
                         different_rgba_pixels=e["different_rgba_pixels"],
                         source_sha256=e["source_sha256"], hq_sha256=e["hq_sha256"],
                         linear_sha256=e["linear_sha256"]))
    result = dict(format="hc-hq2x-visual-decisions/1", source_report_sha256=REPORT_SHA,
                  scope="Revisão visual qualitativa das saídas desktop OS211.",
                  android_runtime_verified=False, rows=rows)
    data = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf8", newline="\n") as f:
            f.write(data)
    else:
        print(data, end="")

if __name__ == "__main__":
    main()
