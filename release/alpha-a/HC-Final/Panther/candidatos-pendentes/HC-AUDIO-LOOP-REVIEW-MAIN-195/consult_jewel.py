import importlib.util,json,os,sys,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parent
os.environ["HAME_BRIDGE_URL"]="http://127.0.0.1:8095"
with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(os.environ["HAME_BRIDGE_URL"]+"/health",timeout=5) as r:health=json.load(r)
if health.get("status")!="ok" or health.get("version")!="1.1-beta.2-panthera-mcp":raise RuntimeError("HAME inesperado")
spec=importlib.util.spec_from_file_location("installed_hame_bridge","G:/HAME/Bridge/codigo/src/bridge.py")
bridge=importlib.util.module_from_spec(spec);sys.modules[spec.name]=bridge;spec.loader.exec_module(bridge)
req={"kind":"analyze","task":"Jewel, revise os riscos específicos desta validação. Dê até três recomendações verificáveis e limites. Lembre sempre o Panther de paralelizar o serviço entre B e C. Não execute ações.","input_text":"OS195 Horn Compact: validar metadados e limites de loop WAV/Ogg no Godot 3.6, duração, taxa de amostragem, início/fim inválidos, reprodução repetida e interrupção. Separar estimativa PCM de memória medida e sinal digital de áudio acústico. B executa sonda Godot independente do pool OS185; C analisa metadados offline. Preservar arquivos autorais, sem AVD, sem interferir com jogos. Validar somente riscos ligados às alterações."}
r=bridge.hame(req,"panther-hc-195-review-20261230",Path("G:/HAME/Bridge/estado"))
with (root/"jewel-review.json").open("x",encoding="utf8") as f:json.dump({"health":health,"result":r},f,ensure_ascii=False,indent=2);f.write("\n")
print("Jewel review saved")