import copy
import json
import hashlib
import re
import unittest
from pathlib import Path
from analyze import analyze, SCHEDULE

ROOT = Path(__file__).resolve().parent


def fixture(mode="active"):
    frames = []
    for i in range(200):
        pause = 30 <= i < 50 or 75 <= i < 95 or 120 <= i < 140
        frames.append(dict(frame=i, elapsed_us=i*16667, delta_us=16667,
            playing_nodes=144 if mode == "active" and i < 165 else 0,
            paused_nodes=144 if mode == "active" and pause else 0,
            assigned_streams=144 if i < 180 else 0, simulated_pause=pause, app_paused=False))
    return dict(format="hc144/1", codec="wav", mode=mode, players=144,
        events=[dict(frame=i, kind=k, simulated=True) for i,k in SCHEDULE],
        frames=frames, live_nodes_after_release=0, system_events_to_date=[])


class Tests(unittest.TestCase):
    def test_active_and_negative(self):
        for mode in ("active", "negative"):
            self.assertTrue(analyze(fixture(mode))["passed"])

    def test_negative_detects_play(self):
        d = fixture("negative")
        d["frames"][5]["playing_nodes"] = 1
        self.assertFalse(analyze(d)["passed"])

    def test_missing_frame_and_event(self):
        d = fixture()
        d["frames"].pop()
        d["events"].pop()
        self.assertFalse(analyze(d)["passed"])

    def test_leak_and_wrong_order(self):
        d = fixture()
        d["live_nodes_after_release"] = 1
        d["events"][1]["simulated"] = False
        self.assertFalse(analyze(d)["passed"])

    def test_pause_and_stop_checks(self):
        d = fixture()
        d["frames"][35]["paused_nodes"] = 0
        d["frames"][170]["playing_nodes"] = 1
        self.assertFalse(analyze(d)["passed"])

    def test_script_schedule(self):
        script = (ROOT / "app/lifecycle.gd").read_text(encoding="utf-8-sig")
        match = re.search(r"const ACTIONS = \{([^}]+)\}", script)
        self.assertIsNotNone(match)
        actions = [(int(n), kind) for n, kind in re.findall(r'(\d+):"([^"]+)"', match.group(1))]
        self.assertEqual(actions, SCHEDULE[1:-1])
        self.assertIn("const END_FRAME = 200", script)
        self.assertIn('record_event("case_end")', script)

    def test_assets(self):
        d = json.loads((ROOT / "asset-provenance.json").read_text(encoding="utf-8-sig"))
        contract = json.loads((ROOT / "app/audio-contract.json").read_text(encoding="utf-8-sig"))
        for fmt in ("wav", "ogg"):
            expected = []
            for row in d["pieces"]:
                name = row["id"] + "." + fmt
                b = (ROOT / "app/audio" / fmt / name).read_bytes()
                self.assertEqual(hashlib.sha256(b).hexdigest(), row[fmt + "_sha256"])
                expected.append("res://audio/" + fmt + "/" + name)
            self.assertEqual(contract[fmt], expected)


if __name__ == "__main__":
    unittest.main()
