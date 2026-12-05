import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "auto"), str(ROOT / "render")]
from validate_history import historical_report, validate_plan
from validate_scores import validate_scores
from validate_video import check_duration

PLAN = ROOT / "runs/2026-12-04_1804/plan.json"


class PlanValidationTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(PLAN.read_text(encoding="utf-8"))

    def test_corrected_plan_and_explicit_limited_coverage(self):
        report = validate_plan(self.plan)
        self.assertEqual(report["structural_status"], "passed")
        self.assertEqual(report["historical"]["status"], "partial")
        self.assertTrue(report["historical"]["unchecked_fields"])

    def test_winner_cannot_stay_two_all(self):
        self.plan["segments"][7]["scene"]["score_after"] = "2:2"
        self.assertTrue(any("score_after" in e for e in validate_scores(self.plan)))

    def test_false_chronology_rejected(self):
        self.plan["segments"][7]["scene"]["minute"] = "90+1'"
        errors = validate_scores(self.plan)
        self.assertTrue(any("out of order" in e for e in errors))
        self.assertTrue(any("Historical" in e for e in errors))

    def test_coherent_wrong_goal_order_rejected_by_reference(self):
        goals = self.plan["segments"][3]["scene"]["goals"]
        goals[1]["scorer"], goals[2]["scorer"] = goals[2]["scorer"], goals[1]["scorer"]
        self.assertTrue(any("Historical goal sequence" in e for e in validate_scores(self.plan)))

    def test_wrong_assist_with_matching_actor_and_number_rejected(self):
        sc = self.plan["segments"][7]["scene"]
        sc["assist"]["name"] = "David Silva"
        next(a for a in sc["play"]["actors"] if a.get("role") == "assist")["name"] = "David Silva"
        self.assertTrue(any("Historical assist" in e for e in validate_scores(self.plan)))

    def test_wrong_actor_name_with_same_number_rejected(self):
        sc = self.plan["segments"][7]["scene"]
        next(a for a in sc["play"]["actors"] if a.get("role") == "scorer")["name"] = "Carlos Tevez"
        self.assertTrue(any("Actor identity" in e for e in validate_scores(self.plan)))

    def test_wrong_actor_team_rejected(self):
        sc = self.plan["segments"][7]["scene"]
        next(a for a in sc["play"]["actors"] if a.get("role") == "scorer")["team"] = "def"
        self.assertTrue(validate_scores(self.plan))

    def test_wrong_final_touch_rejected(self):
        self.plan["segments"][7]["scene"]["play"]["touches"][-1]["by"] = "assist"
        self.assertTrue(any("Final scoring touch" in e for e in validate_scores(self.plan)))

    def test_wrong_squad_number_even_when_actors_agree(self):
        sc = self.plan["segments"][5]["scene"]
        sc["scorer"]["num"] = 9
        next(a for a in sc["play"]["actors"] if a.get("role") == "scorer")["num"] = 9
        self.assertTrue(any("Historical scorer" in e for e in validate_scores(self.plan)))

    def test_reference_does_not_depend_on_aguero_in_topic(self):
        self.plan.pop("match_id")
        self.plan["topic"] = "Manchester City - QPR 2012"
        self.plan["segments"][7]["scene"]["scorer"]["name"] = "Tevez"
        self.assertTrue(any("Historical" in e for e in validate_scores(self.plan)))

    def test_unknown_match_cannot_claim_historical_verification(self):
        self.plan.pop("match_id")
        self.plan["topic"] = self.plan["title"] = "Other match"
        self.plan.pop("match_date")
        self.plan["teams"]["A"]["name"] = "Other club"
        self.plan["historically_verified"] = True
        self.assertEqual(historical_report(self.plan)["status"], "unverified")
        self.assertEqual(historical_report(self.plan)["checked_fields"], [])

    def test_wrong_clock_rejected(self):
        self.plan["segments"][7]["scene"]["goal_clock"] = "92:20"
        self.assertTrue(any("clock" in e for e in validate_scores(self.plan)))

    def test_wrong_date_rejected(self):
        self.plan["match_date"] = "2012-05-14"
        self.assertTrue(any("date" in e for e in validate_scores(self.plan)))

    def test_real_build_entry_rejects_before_voice_or_output(self):
        import build
        self.plan["segments"][7]["scene"]["score_after"] = "2:2"
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "not-created"
            module = SimpleNamespace(PLAN=self.plan)
            with patch.object(sys, "argv", ["build.py", "episode_auto", str(out)]), \
                    patch.object(build.importlib, "import_module", return_value=module), \
                    patch.object(build, "make_voice") as voice:
                with self.assertRaisesRegex(ValueError, "validation failed"):
                    build.main()
                voice.assert_not_called()
                self.assertFalse(out.exists())

    def test_real_renderer_changes_visible_score_and_clock(self):
        with patch.dict(os.environ, {"PLAN": str(PLAN)}):
            sys.modules.pop("episode_auto", None)
            episode = importlib.import_module("episode_auto")
            episode.WT[7] = [(5.0, "ab!")]
            before = episode.SCENES[7](1.0, 8.0, "s7x")
            after = episode.SCENES[7](7.0, 8.0, "s7x")
            self.assertIn("2 : 2", before)
            self.assertNotIn("3 : 2", before)
            self.assertIn("3 : 2", after)
            self.assertIn("93:20", after)
            self.assertIn("SCHEMATISCHE REKONSTRUKTION", after)
            self.assertIn("BALOTELLI", before)
            self.assertGreaterEqual(episode.EXTRA[7], 1.2)
            import math
            goal_frame = math.ceil((5.0 + 0.05) * 30)
            last_before = episode.SCENES[7]((goal_frame - 1) / 30, 8.0, "s7x")
            first_after = episode.SCENES[7](goal_frame / 30, 8.0, "s7x")
            self.assertIn("2 : 2", last_before)
            self.assertIn("3 : 2", first_after)
            self.assertIn("93:20", first_after)

    def test_real_planner_entry_uses_trusted_topic_before_acceptance(self):
        import plan as planner
        topic = "Premier League 2012: Manchester City – QPR 3:2 (Agüero in der 94. Minute)"
        for change in ("scorer", "minute"):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as d:
                candidate = json.loads(PLAN.read_text(encoding="utf-8"))
                for key in ("topic", "match_id", "match_date"):
                    candidate.pop(key, None)
                candidate["title"] = "Generated title without match identity"
                first = candidate["segments"][3]["scene"]["goals"][0]
                first[change] = "Carlos Tevez" if change == "scorer" else "38'"
                out = Path(d) / "plan.json"
                with patch.object(sys, "argv", ["plan.py", str(out), "--topic", topic]), \
                        patch.dict(os.environ, {"DRY_RUN": "1", "REPLACE": "0", "GEMINI_API_KEY": "mock-only"}), \
                        patch.object(planner, "wiki_sources", return_value=("", [])), \
                        patch.object(planner, "gemini", return_value=json.dumps(candidate)) as generate:
                    with self.assertRaisesRegex(SystemExit, "Historical goal sequence"):
                        planner.main()
                    self.assertEqual(generate.call_count, 5)
                    self.assertFalse(out.exists())

    def test_shot_cue_ab_prefers_word_over_aber(self):
        with patch.dict(os.environ, {"PLAN": str(PLAN)}):
            import episode_auto as episode
            import episode_istanbul as replay
            times = [(2.0, "aber"), (5.0, "ab!")]
            episode.WT[7] = times
            replay.WT[7] = times
            self.assertEqual(episode.wt("s7x", "ab", -1), 5.0)
            self.assertEqual(replay.wt("s7x", "ab", -1), 5.0)

    def test_score_in_first_frame_after_full_goal_line_crossing(self):
        with patch.dict(os.environ, {"PLAN": str(PLAN)}):
            import episode_auto as episode
            episode.WT[7] = [(6.424770642201835, "ab!")]
            before = episode.SCENES[7](6.4366666666666665, 8.2, "s7x")
            after = episode.SCENES[7](6.47, 8.2, "s7x")
            self.assertIn("2 : 2", before)
            self.assertIn("3 : 2", after)
            self.assertIn("93:20", after)


class DurationTests(unittest.TestCase):
    def probe(self, value, streams=None):
        data = dict(format=dict(duration=value), streams=streams or [])
        return patch("validate_video.subprocess.check_output", return_value=json.dumps(data))

    def test_exactly_eighty_seconds_allowed(self):
        with self.probe("80.000"):
            self.assertEqual(check_duration("unused.mp4"), 80)

    def test_one_millisecond_over_rejected(self):
        with self.probe("80.001"):
            with self.assertRaises(SystemExit):
                check_duration("unused.mp4")

    def test_longer_audio_stream_rejected(self):
        with self.probe("79.999", [{"duration": "80.001"}]):
            with self.assertRaises(SystemExit):
                check_duration("unused.mp4")

    def test_invalid_durations_rejected(self):
        for value in ("nan", "inf", "0", "-1"):
            with self.subTest(value=value), self.probe(value):
                with self.assertRaises(SystemExit):
                    check_duration("unused.mp4")

    def test_actual_ffprobe_rejects_real_81_second_mp4(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "too-long.mp4")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
                            "-i", "color=size=16x16:rate=1:duration=81", "-an",
                            "-c:v", "libx264", "-pix_fmt", "yuv420p", path], check=True)
            with self.assertRaises(SystemExit):
                check_duration(path)


if __name__ == "__main__":
    unittest.main()
