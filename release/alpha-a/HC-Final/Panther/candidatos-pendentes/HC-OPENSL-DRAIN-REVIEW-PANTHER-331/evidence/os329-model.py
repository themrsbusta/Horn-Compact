"""Explore OpenSL shutdown interleavings and generate an unadopted source patch.

This is a finite sequentially consistent model, not a device or C++ race test.
"""
import argparse
from collections import deque
import difflib
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "sources/godot36-gles2-canvas-only/godot-3.6-stable/platform/android"
CPP = BASE / "audio_driver_opensl.cpp"
HDR = BASE / "audio_driver_opensl.h"
PATCH = ROOT / "patches/hc-opensl-callback-drain-329.patch"
REPORT = ROOT / "docs/hc-opensl-callback-drain-329.json"
PIN = ("56f328fa2f8c52864a0544ce1865167d4fb4f04a23c38e1feb32717cc90d956f",
       "4d87c518765e4ffb8f47892af7cefcb674fb5cf0c072dfd5fd6c0af8da10aeb6")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def replace(s, old, new, count=1):
    if s.count(old) != count:
        raise ValueError("Unexpected source structure: " + old)
    return s.replace(old, new)

def candidate():
    if (sha(CPP.read_bytes()), sha(HDR.read_bytes())) != PIN:
        raise ValueError("Source identity changed")
    c, h = (p.read_text(encoding="utf-8-sig") for p in (CPP, HDR))
    h = replace(h, "\tMutex mutex;\n",
                "\tMutex mutex;\n\tMutex playback_callback_mutex;\n\tMutex capture_callback_mutex;\n")
    for signature, name in (
        ("void AudioDriverOpenSL::_buffer_callback(\n\t\tSLAndroidSimpleBufferQueueItf queueItf) {", "playback"),
        ("void AudioDriverOpenSL::_record_buffer_callback(SLAndroidSimpleBufferQueueItf queueItf) {", "capture"),
    ):
        c = replace(c, signature, signature + "\n\tMutexLock callback_lock(" + name + "_callback_mutex);")
    c = replace(c, "\tstopping.store(true);\n\tactive = false;",
                "\tstopping.store(true);\n"
                "\t// Drain callbacks before destroying OpenSL objects or freeing buffers.\n"
                "\t{ MutexLock playback_drain(playback_callback_mutex); }\n"
                "\t{ MutexLock capture_drain(capture_callback_mutex); }\n\tactive = false;")
    chunks = []
    for path, original, changed in ((CPP, CPP.read_text(encoding="utf-8-sig"), c),
                                    (HDR, HDR.read_text(encoding="utf-8-sig"), h)):
        name = "platform/android/" + path.name
        chunks.extend(difflib.unified_diff(original.splitlines(keepends=True), changed.splitlines(keepends=True),
                                           fromfile="a/" + name, tofile="b/" + name))
    return "".join(chunks)

def explore(guarded):
    # callback stage, finish stage, stopping, lock owner, destroyed, freed, violations
    initial = (0, 0, False, "", False, False, ())
    queue = deque([(initial, [])])
    seen, witnesses, terminal = set(), {}, 0
    while queue:
        state, trace = queue.popleft()
        if state in seen:
            continue
        seen.add(state)
        c, f, stop, lock, destroyed, freed, bad = state
        for issue in bad:
            witnesses.setdefault(issue, trace)
        if c == (6 if guarded else 4) and f == (5 if guarded else 3):
            terminal += 1
        moves = []
        if guarded:
            if c == 0 and not lock: moves.append(("callback lock", (1,f,stop,"C",destroyed,freed,bad)))
            if c == 1: moves.append(("callback initial check", (5 if stop else 2,f,stop,lock,destroyed,freed,bad)))
            if c == 2: moves.append(("callback use buffers", (3,f,stop,lock,destroyed,freed,bad+(("use_after_free",) if freed else ()))))
            if c == 3: moves.append(("callback final check", (5 if stop else 4,f,stop,lock,destroyed,freed,bad)))
            if c == 4: moves.append(("callback enqueue", (5,f,stop,lock,destroyed,freed,bad+(("enqueue_after_destroy",) if destroyed else ()))))
            if c == 5: moves.append(("callback unlock", (6,f,stop,"",destroyed,freed,bad)))
            if f == 0: moves.append(("finish stop", (c,1,True,lock,destroyed,freed,bad)))
            if f == 1 and not lock: moves.append(("finish drain lock", (c,2,stop,"F",destroyed,freed,bad)))
            if f == 2: moves.append(("finish drain unlock", (c,3,stop,"",destroyed,freed,bad)))
            if f == 3: moves.append(("finish destroy", (c,4,stop,lock,True,freed,bad)))
            if f == 4: moves.append(("finish free", (c,5,stop,lock,destroyed,True,bad)))
        else:
            if c == 0: moves.append(("callback initial check", (4 if stop else 1,f,stop,lock,destroyed,freed,bad)))
            if c == 1: moves.append(("callback use buffers", (2,f,stop,lock,destroyed,freed,bad+(("use_after_free",) if freed else ()))))
            if c == 2: moves.append(("callback final check", (4 if stop else 3,f,stop,lock,destroyed,freed,bad)))
            if c == 3: moves.append(("callback enqueue", (4,f,stop,lock,destroyed,freed,bad+(("enqueue_after_destroy",) if destroyed else ()))))
            if f == 0: moves.append(("finish stop", (c,1,True,lock,destroyed,freed,bad)))
            if f == 1: moves.append(("finish destroy", (c,2,stop,lock,True,freed,bad)))
            if f == 2: moves.append(("finish free", (c,3,stop,lock,destroyed,True,bad)))
        for label, nxt in moves:
            queue.append((nxt, trace + [label]))
    return {"states": len(seen), "terminal_states": terminal, "witnesses": witnesses}

def evidence():
    patch = candidate()
    unsafe, guarded = explore(False), explore(True)
    if set(unsafe["witnesses"]) != {"use_after_free", "enqueue_after_destroy"} or guarded["witnesses"]:
        raise ValueError("Unexpected model result")
    return patch, {"format": "hc-opensl-callback-drain-329/1", "status": "candidate_model_only",
                   "source_sha256": list(PIN), "patch_sha256": sha(patch.encode()),
                   "unguarded": unsafe, "guarded": guarded,
                   "limits": ["One callback and one shutdown per model run, sequentially consistent atomic flag.",
                              "Playback and capture share this abstract ordering; each has a separate mutex.",
                              "No Android execution, native build, reentrancy or device callback contract proof.",
                              "Patch is experimental and is not applied to the runtime."]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    patch, report = evidence()
    if args.write:
        with PATCH.open("x", encoding="utf-8", newline="\n") as f: f.write(patch)
        with REPORT.open("x", encoding="utf-8", newline="\n") as f: json.dump(report, f, indent=2); f.write("\n")
    else:
        if PATCH.read_text(encoding="utf-8") != patch or json.loads(REPORT.read_text(encoding="utf-8")) != report:
            raise ValueError("Evidence differs")
    print("Model verified:", report["status"], "unguarded", report["unguarded"]["states"],
          "guarded", report["guarded"]["states"])

if __name__ == "__main__":
    main()

