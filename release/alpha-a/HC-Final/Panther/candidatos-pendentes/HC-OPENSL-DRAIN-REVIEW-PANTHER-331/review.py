"""Revisão determinística e sem execução OpenSL do candidato OS331."""
import argparse
import hashlib
import io
import json
import runpy
import subprocess
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
E=ROOT/"evidence"
BASE=ROOT.parent/"HC-OPENSL-LIFECYCLE-REVIEW-PANTHER-306"
ARCHIVE="/home/busta/armazenamento/HD-NTFS/Horn-Compact/HC-GC-OPENSL-DRAIN-CANDIDATE-331-90bbc68b17e04c95-889a11e2.zip"
ARCHIVE_SHA="90bbc68b17e04c95bdad156c9bc4c25bb6dfd4ac1e8cc515ba6a70e1682c8212"

def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok,why):
    if not ok: raise ValueError(why)

class RecursiveLock:
    """Modelo de std::recursive_mutex, com aquisição sem espera."""
    def __init__(self): self.owner=None; self.depth=0
    def take(self,thread):
        if self.owner not in (None,thread): return False
        self.owner=thread;self.depth+=1
        return True
    def release(self,thread):
        require(self.owner==thread and self.depth>0,"unlock inválido")
        self.depth-=1
        if not self.depth:self.owner=None

class State:
    def __init__(self):
        self.locks={k:RecursiveLock() for k in ("playback","capture")}
        self.stop=False;self.generation=0;self.live={0};self.trace=[]
    def note(self,s):self.trace.append(s)
    def enter(self,channel,thread):
        ok=self.locks[channel].take(thread)
        self.note(f"{thread} lock {channel}: {ok}")
        if not ok:return "waiting"
        if self.stop:
            self.note(f"{thread} observes stop")
            self.locks[channel].release(thread)
            return "stopped"
        self.note(f"{thread} observes running")
        return "running"
    def leave(self,channel,thread):
        self.locks[channel].release(thread);self.note(f"{thread} unlock {channel}")
    def stop_now(self):self.stop=True;self.note("finish sets stopping")
    def drain(self,channel,thread):
        lock=self.locks[channel]
        if not lock.take(thread):
            self.note(f"{thread} waits for {channel}");return False
        self.note(f"{thread} drains {channel}")
        lock.release(thread);return True
    def destroy(self):
        self.live.discard(self.generation);self.note("finish destroys current generation")
    def use(self,generation):
        ok=generation in self.live
        self.note(f"access generation {generation}: {'live' if ok else 'dead'}")
        return ok
    def reopen(self):
        self.generation+=1;self.live.add(self.generation);self.stop=False
        self.note("init opens next generation and clears stopping")

def cycle_in(graph):
    def visit(node,path):
        if node in path:return path[path.index(node):]+[node]
        for nxt in graph.get(node,()):
            cycle=visit(nxt,path+[node])
            if cycle:return cycle
        return []
    for node in graph:
        cycle=visit(node,[])
        if cycle:return cycle
    return []

def scenarios():
    result={}
    for channel in ("playback","capture"):
        s=State()
        require(s.enter(channel,"callback")=="running","entry")
        s.stop_now()
        require(not s.drain(channel,"finish"),"cross-thread drain should wait")
        require(s.use(0),"resource must remain live while callback owns lock")
        s.leave(channel,"callback")
        for ch in ("playback","capture"):require(s.drain(ch,"finish"),"drain")
        s.destroy()
        require(s.enter(channel,"late")=="stopped","stop guard")
        result["ordinary_"+channel]=dict(outcome="drained",trace=s.trace)
    s=State()
    require(s.enter("playback","same_thread")=="running","entry")
    s.stop_now()
    for ch in ("playback","capture"):require(s.drain(ch,"same_thread"),"recursive drain")
    s.destroy()
    require(not s.use(0),"reentrant counterexample")
    s.leave("playback","same_thread")
    result["reentrant_finish"]=dict(outcome="conditional_invalid_access",
        assumption="finish é chamado na mesma thread dentro do callback; alcançabilidade não demonstrada",trace=s.trace)
    s=State()
    require(s.enter("playback","callback")=="running","entry")
    s.note("Enqueue waits synchronously for callback on another thread")
    require(s.enter("playback","nested")=="waiting","nested must wait")
    graph={"callback":["nested"],"nested":["callback"]}
    cycle=cycle_in(graph);require(cycle,"wait cycle")
    result["cross_thread_reentry"]=dict(outcome="conditional_wait_cycle",cycle=cycle,
        assumption="Enqueue aguarda callback em outra thread; contrato não demonstrado",trace=s.trace)
    s=State()
    s.note("old callback pending before entering lock")
    s.stop_now()
    for ch in ("playback","capture"):require(s.drain(ch,"finish"),"drain")
    s.destroy();s.reopen()
    require(s.enter("playback","old_callback")=="running","guard reopened")
    require(not s.use(0),"old generation should be invalid")
    s.leave("playback","old_callback")
    result["restart"]=dict(outcome="conditional_stale_generation",
        assumption="callback antigo pode chegar após Destroy e novo init",trace=s.trace)
    result["capture_stop"]=dict(outcome="source_path_not_drained",
        assumption="callback de captura ainda pode ocorrer após Stop/Clear",
        trace=["capture callback pending","capture_stop stops and clears without stopping flag or capture drain",
               "capture_start replaces recordBufferQueueItf","old callback reads member queue rather than queueItf"],
        requires_runtime_proof=True)
    return result

def verify(archive=False):
    mutex=(E/"godot-3.6-mutex.h.txt").read_bytes()
    require(sha(mutex)=="3362f5a1e16f4045fc019c7da04dd717450232445f467b67a1d7126320280622","mutex pin")
    require(b"using Mutex = MutexImpl<std::recursive_mutex>" in mutex,"recursive mutex")
    b=runpy.run_path(str(BASE/"audit.py"))
    e=BASE/"evidence"
    cpp=b["apply_diff"]((e/"original-opensl-cpp.txt").read_bytes(),(e/"os305.diff").read_bytes())
    header=b["infer_header"]((e/"original-opensl-h.txt").read_text(encoding="utf8")).encode()
    manifest=json.loads((E/"manifest.json").read_text(encoding="utf8"))
    mapping={"drain.patch":"patches/hc-opensl-callback-drain-329.patch",
             "os329-model.py":"tools/test-hc-opensl-callback-drain-329.py",
             "os329-report.json":"docs/hc-opensl-callback-drain-329.json",
             "os330-compile.json":"docs/hc-opensl-callback-compile-330.json"}
    for local,remote in mapping.items():
        data=(E/local).read_bytes()
        require(sha(data)==manifest["files"][remote]["sha256"],"evidence "+local)
    patch=(E/"drain.patch").read_bytes()
    cpatch,hpatch=patch.split(b"--- a/platform/android/audio_driver_opensl.h\n")
    changed_cpp=b["apply_diff"](cpp,cpatch)
    changed_h=b["apply_diff"](header,b"--- a/platform/android/audio_driver_opensl.h\n"+hpatch)
    comp=json.loads((E/"os330-compile.json").read_text(encoding="utf8"))
    require(sha(changed_cpp)==comp["candidate_sha256"]["audio_driver_opensl.cpp"],"CPP pin")
    require(sha(changed_h)==comp["candidate_sha256"]["audio_driver_opensl.h"],"header pin")
    model=runpy.run_path(str(E/"os329-model.py"))
    reported=json.loads((E/"os329-report.json").read_text(encoding="utf8"))
    for guarded,name in ((False,"unguarded"),(True,"guarded")):
        require(model["explore"](guarded)==reported[name],"OS329 model "+name)
    require(all(t["exit"]==0 for t in comp["targets"]),"syntax result")
    result=dict(status="static_review_only",archive_sha256=ARCHIVE_SHA,
        candidate_cpp_sha256=sha(changed_cpp),candidate_header_sha256=sha(changed_h),
        patch_sha256=sha(patch),mutex_header_sha256=sha(mutex),syntax_targets=[t["target"] for t in comp["targets"]],
        os329_guarded=reported["guarded"],os329_unguarded=reported["unguarded"],
        conditional_scenarios=scenarios(),runtime_verified=False)
    if archive:
        raw=subprocess.check_output(["C:/Windows/System32/OpenSSH/ssh.exe","-o","BatchMode=yes",
              "busta@192.168.0.17","cat "+ARCHIVE],timeout=60)
        require(sha(raw)==ARCHIVE_SHA,"archive pin")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for name,v in manifest["files"].items():
                data=z.read(name)
                require(sha(data)==v["sha256"] and len(data)==v["bytes"],"archive member "+name)
        result["archive_members_verified"]=len(manifest["files"])
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",action="store_true")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    data=json.dumps(verify(a.archive),indent=2,ensure_ascii=False)+"\n"
    if a.output:
        with a.output.open("x",encoding="utf8",newline="\n") as f:f.write(data)
    else: print(data,end="")
if __name__=="__main__":main()
