"""Reuse sealed theme evidence and decisions without recertifying Godot."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
METRICS = BASE / "HC-STATIC-IMAGES-THEME-MAIN-247/static-metrics.json"
DECISIONS = BASE / "HC-HQ2X-VISUAL-DECISIONS-MAIN-233/decisions.json"
def sha(data):
    return hashlib.sha256(data).hexdigest()
def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def main():
    m, d = read(METRICS), read(DECISIONS)
    if sha((METRICS.parent / "SHA256SUMS").read_bytes()) != "a1781f454fc394acc7d5c2ecdc83b28e213d1f7ec059b29840cce36051578e32":
        raise ValueError("Selo OS247 divergente")
    if sha((DECISIONS.parent / "SHA256SUMS").read_bytes()) != "79b177812439cb6f11f2ecb84981644cf5c3f1c6fad329102c7b188667f3d666":
        raise ValueError("Selo das decisões divergente")
    if sha(DECISIONS.read_bytes()) != "5558953a2710e7a1c38d3446b7ed0f934e523e427a981ab7e99e75fa062a4f33":
        raise ValueError("Decisões divergentes")
    if sha(METRICS.read_bytes()) != "b35627517c959be7af10c1b99e24a5ff51e343c335cd57ceed17f87f377fc7f3":
        raise ValueError("Métricas divergentes")
    rows = {r["name"]: r for r in m["theme"]}
    choices = {r["name"]: r for r in d["rows"]}
    if len(rows) != 12 or set(rows) != set(choices):
        raise ValueError("Conjunto do tema divergente")
    payload = dict(format="hc-theme-decisions/2", metrics_sha256=sha(METRICS.read_bytes()),
                   decisions_sha256=sha(DECISIONS.read_bytes()),
                   theoretical_payloads=m["theoretical_theme_payloads"],
                   limits=["Sem medição de RAM, CPU ou GPU sob carga.",
                           "Escolhas visuais desktop; validação Android permanece aberta."],
                   rows=[])
    for name, row in rows.items():
        c = choices[name]
        if row["source"]["sha256"] != c["source_sha256"] or row["hq"]["sha256"] != c["hq_sha256"] or row["linear"]["sha256"] != c["linear_sha256"]:
            raise ValueError("Imagens de decisão divergentes: " + name)
        payload["rows"].append({"name":name, "choice":c["choice"], "reason":c["reason"],
                                "source_size":row["source"]["size"],
                                "source_rgba8_bytes":row["source"]["rgba8_bytes"],
                                "baked_rgba8_bytes":row["hq"]["rgba8_bytes"]})
    (ROOT / "theme-decisions.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print("Tema consolidado", len(payload["rows"]))
if __name__ == "__main__":
    main()
