"""Request a bounded local Jewel review and stop only the worker started here."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request

import psutil

ROOT=Path(__file__).resolve().parent
BRIDGE="G:/HAME/Bridge/codigo/src/bridge.py"
HOME="G:/HAME/Bridge/estado"
PY="C:/Python311/python.exe"
TASK="panther-hc-222-review-20261230"
ENV=dict(os.environ,HAME_BRIDGE_URL="http://127.0.0.1:8095",PYTHONDONTWRITEBYTECODE="1")


def cli(*args):
    p=subprocess.run([PY,"-B",BRIDGE,"--home",HOME,*args],env=ENV,capture_output=True,
                     timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors="replace"))
    return json.loads(p.stdout)


def workers():
    found={}
    for p in psutil.process_iter(["pid","cmdline","create_time"]):
        try:
            args=p.info["cmdline"] or []
            if any(str(x).replace("\\","/").lower()==BRIDGE.lower() for x in args) and "worker" in args:
                found[p.pid]=p.info["create_time"]
        except (psutil.NoSuchProcess,psutil.AccessDenied):
            continue
    return found


def main():
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(ENV["HAME_BRIDGE_URL"]+"/health",timeout=5) as r:
        health=json.load(r)
    if health.get("status")!="ok" or health.get("version")!="1.1-beta.2-panthera-mcp":
        raise RuntimeError("Unexpected HAME version")
    if workers() or any(t["state"] in ("queued","running") for t in cli("list")):
        raise RuntimeError("A pre-existing bridge worker or task is active")
    if (ROOT/"review.json").exists():
        raise FileExistsError("Review already recorded")
    started=time.time()
    cli("submit-task","--task-id",TASK,"--task",
        "Revise os riscos concretos desta transformação DEX e sugira até três verificações úteis. Não execute ações.",
        "--input-text",
        "OS222 remove apenas debug DEX de um template Android. DEX 5008024 para 4874748 bytes. "
        "3723 classes, 8909 campos, 26362 métodos e 36 JNI preservados. "
        "Disassembly canônico sem debug idêntico, controle de instrução alterada rejeitado. "
        "APK controle 7477421, candidato 7326651 bytes, mesmo certificado local de teste, "
        "v1/v2 válidos, zipalign válido, manifesto, recursos e biblioteca nativa iguais. "
        "Sem dispositivo ou AVD. Sem renomear ou remover classes. "
        "Qual risco ainda importa e qual teste mínimo falta?",
        "--notify-on")
    result=None
    stop="not_requested"
    try:
        until=time.monotonic()+210
        while time.monotonic()<until:
            row=cli("status",TASK)
            if row["state"] in ("completed","failed","needs_attention"):
                result=row
                break
            time.sleep(2)
        if result is None:
            raise TimeoutError("Review did not finish")
    finally:
        current=workers()
        pending=[t for t in cli("list") if t["state"] in ("queued","running") and t["id"]!=TASK]
        ours={pid:t for pid,t in current.items() if t>=started}
        if result is not None and len(ours)==1 and len(current)==1 and not pending:
            cli("stop")
            deadline=time.monotonic()+15
            while workers() and time.monotonic()<deadline:
                time.sleep(.5)
            stop="confirmed" if not workers() else "requested"
        else:
            stop="not_requested_to_preserve_other_work"
    data=dict(health=health,worker_stop=stop,state=result["state"],result=result.get("result"),
              task_id=TASK,hame_preexisting=True)
    with (ROOT/"review.json").open("x",encoding="utf8") as f:
        json.dump(data,f,indent=2,ensure_ascii=False)
        f.write("\n")
    print(json.dumps(dict(state=data["state"],worker_stop=stop),ensure_ascii=False))


if __name__=="__main__":
    main()
