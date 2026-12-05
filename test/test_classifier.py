"""Unit tests for the pure classifier functions (stdlib unittest only)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.classifier import (  # noqa: E402
    classify_drop,
    is_misreport,
    summarise,
)

DROP = "2026-12-05T14:25:00+08:00"


def _obs(**overrides):
    obs = {
        "channel": "phone-browser",
        "last_user_activity_at": "2026-12-05T14:20:00+08:00",
        "last_heartbeat_at": "2026-12-05T14:24:30+08:00",
        "drop_at": DROP,
        "backgrounded": True,
        "explicit_takeover": False,
    }
    obs.update(overrides)
    return obs


class TestClassifyDrop(unittest.TestCase):
    def test_explicit_takeover_is_high_confidence(self):
        result = classify_drop(_obs(explicit_takeover=True))
        self.assertEqual(result["verdict"], "user_takeover")
        self.assertEqual(result["confidence"], "high")

    def test_recent_user_activity_is_takeover_low(self):
        result = classify_drop(
            _obs(last_user_activity_at="2026-12-05T14:24:45+08:00"))
        self.assertEqual(result["verdict"], "user_takeover")
        self.assertEqual(result["confidence"], "low")

    def test_stale_heartbeat_is_channel_drop_high(self):
        result = classify_drop(
            _obs(last_user_activity_at="2026-12-05T14:00:00+08:00",
                 last_heartbeat_at="2026-12-05T14:20:00+08:00"))
        self.assertEqual(result["verdict"], "channel_drop")
        self.assertEqual(result["confidence"], "high")

    def test_no_heartbeat_ever_is_channel_drop_low(self):
        result = classify_drop(
            _obs(last_user_activity_at="2026-12-05T14:00:00+08:00",
                 last_heartbeat_at=None))
        self.assertEqual(result["verdict"], "channel_drop")
        self.assertEqual(result["confidence"], "low")

    def test_fresh_heartbeat_and_old_activity_is_unknown(self):
        result = classify_drop(_obs())
        self.assertEqual(result["verdict"], "unknown")
        self.assertEqual(result["confidence"], "low")
        self.assertTrue(result["evidence"])

    def test_missing_drop_at_raises(self):
        obs = _obs()
        del obs["drop_at"]
        with self.assertRaises(ValueError):
            classify_drop(obs)

    def test_invalid_timestamp_raises(self):
        with self.assertRaises(ValueError):
            classify_drop(_obs(drop_at="not-a-time"))


class TestSummarise(unittest.TestCase):
    def test_counts_per_verdict(self):
        records = [
            {"verdict": "user_takeover"},
            {"verdict": "channel_drop"},
            {"verdict": "channel_drop"},
            {"verdict": "unknown"},
        ]
        counts = summarise(records)
        self.assertEqual(counts, {"user_takeover": 1, "channel_drop": 2,
                                  "unknown": 1, "total": 4})

    def test_empty_list_is_all_zero(self):
        counts = summarise([])
        self.assertEqual(counts["total"], 0)


class TestIsMisreport(unittest.TestCase):
    def test_claim_disagreeing_with_verdict_is_misreport(self):
        self.assertTrue(is_misreport(
            {"verdict": "channel_drop", "claimed": "user_takeover"}))

    def test_claim_agreeing_with_verdict_is_not(self):
        self.assertFalse(is_misreport(
            {"verdict": "channel_drop", "claimed": "channel_drop"}))

    def test_unknown_verdict_is_never_a_misreport(self):
        self.assertFalse(is_misreport(
            {"verdict": "unknown", "claimed": "user_takeover"}))

    def test_missing_claim_is_not_a_misreport(self):
        self.assertFalse(is_misreport({"verdict": "channel_drop"}))


if __name__ == "__main__":
    unittest.main()
