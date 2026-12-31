"""Analyze HC144 JSON captures without Godot or Android."""
import argparse
import json
import math
import statistics
from pathlib import Path

COUNT = 144
SCHEDULE = [(0, "start"), (30, "pause"), (50, "resume"), (75, "pause"),
            (95, "resume"), (120, "pause"), (140, "resume"), (165, "stop"),
            (180, "release"), (200, "case_end")]
CASES = {(codec, mode) for codec in ("wav", "ogg") for mode in ("active", "negative")}


def analyze(data):
    errors = []
    codec, mode = data.get("codec"), data.get("mode")
    if data.get("format") != "hc144/1" or (codec, mode) not in CASES:
        errors.append("Invalid case identity")
    if data.get("players") != COUNT:
        errors.append("Invalid player count")
    events = data.get("events", [])
    if [(e.get("frame"), e.get("kind")) for e in events] != SCHEDULE:
        errors.append("Unexpected event schedule")
    if any(e.get("simulated") is not True for e in events):
        errors.append("Missing simulated event label")
    frames = data.get("frames", [])
    if [f.get("frame") for f in frames] != list(range(200)):
        errors.append("Incomplete or unordered frames")
    elapsed = [f.get("elapsed_us") for f in frames]
    if any(not isinstance(t, (float, int)) or not math.isfinite(t) for t in elapsed):
        errors.append("Invalid elapsed time")
    elif any(a > b for a, b in zip(elapsed, elapsed[1:])):
        errors.append("Non-monotonic elapsed time")
    samples = []
    for f in frames:
        t = f.get("frame", -1)
        playing = f.get("playing_nodes")
        paused = f.get("paused_nodes")
        assigned = f.get("assigned_streams")
        if any(type(n) is not int or not 0 <= n <= COUNT for n in (playing, paused, assigned)):
            errors.append("Invalid node counts at " + str(t))
            continue
        expected_pause = 30 <= t < 50 or 75 <= t < 95 or 120 <= t < 140
        if f.get("simulated_pause") != expected_pause:
            errors.append("Pause flag mismatch at " + str(t))
        if assigned != (COUNT if t < 180 else 0):
            errors.append("Assigned count mismatch at " + str(t))
        if mode == "active" and t < 165:
            expected_paused_nodes = COUNT if expected_pause or f.get("app_paused") else 0
            if paused != expected_paused_nodes:
                errors.append("Pause state mismatch at " + str(t))
        if mode == "negative" and paused != 0:
            errors.append("Negative paused at " + str(t))
        if 167 <= t < 180 and playing != 0:
            errors.append("Playing after stop grace at " + str(t))
        if mode == "negative" and playing != 0:
            errors.append("Negative playing at " + str(t))
        if t >= 182 and playing != 0:
            errors.append("Playing after release at " + str(t))
        if mode == "active" and t < 165 and not expected_pause and not f.get("app_paused") and playing == 0:
            errors.append("No active player at " + str(t))
        delta = f.get("delta_us")
        if isinstance(delta, (float, int)) and math.isfinite(delta) and delta >= 0:
            samples.append(delta / 1000)
        else:
            errors.append("Invalid delta at " + str(t))
    if data.get("live_nodes_after_release") != 0:
        errors.append("Live nodes after release")
    samples.sort()
    stop = [f.get("playing_nodes") for f in frames if 165 <= f.get("frame", -1) < 180]
    return {"codec": codec, "mode": mode, "passed": not errors, "errors": errors,
        "frame_ms_p50": statistics.median(samples) if samples else None,
        "frame_ms_p95": samples[max(0, math.ceil(len(samples)*.95)-1)] if samples else None,
        "stop_playing_nodes": stop, "strict_stop_zero": stop[0] == 0 if stop else None,
        "system_events_observed": len(data.get("system_events_to_date", [])),
        "paused_node_max": max((f.get("paused_nodes", 0) for f in frames), default=0)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--capture", required=True, type=Path)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    results = []
    for codec, mode in sorted(CASES):
        path = a.capture / (codec + "-" + mode + ".json")
        results.append(analyze(json.loads(path.read_text(encoding="utf-8-sig"))))
    summary = {"format": "hc144-analysis/1", "passed": all(r["passed"] for r in results),
               "cases": results}
    text = json.dumps(summary, indent=2, allow_nan=False)
    if a.output:
        with a.output.open("x", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text)
    return 0 if summary["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
