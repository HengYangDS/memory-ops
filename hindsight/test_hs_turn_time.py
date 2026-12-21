"""Tests for hs_turn_time. Run with Hindsight's own Python:
  "<uv tools>/hindsight-embed/bin/python" -I -m unittest discover -s <this folder> -p 'test_*.py'
(-I keeps the user site out; the test adds this folder to sys.path itself.)"""

import asyncio
import json
import os
import sys
import unittest
from datetime import UTC, datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from hs_turn_time import TurnTimeValidator, newest_turn_time, redate  # noqa: E402

    _IMPORT_ERROR = None
except ModuleNotFoundError as error:  # the host's own interpreter has no hindsight_api
    _IMPORT_ERROR = error

NOW = datetime(2026, 11, 25, 7, 30, tzinfo=UTC)


def jsonl(*stamps, content=None):
    return "\n".join(
        json.dumps({"role": "user", "content": content or f"turn {i}", "timestamp": s})
        for i, s in enumerate(stamps)
    )


@unittest.skipIf(
    _IMPORT_ERROR is not None, f"hs_turn_time runs inside Hindsight's Python: {_IMPORT_ERROR}"
)
class Redate(unittest.TestCase):
    def test_append_slice_moves_to_newest_turn(self):
        item = {
            "content": jsonl("2026-11-25T07:01:02.345Z", "2026-11-25T07:05:00Z"),
            "event_date": "2026-11-14T08:03:00Z",
            "update_mode": "append",
            "document_id": "conversation:x",
        }
        out, why = redate(item, NOW)
        self.assertEqual((out["event_date"], why), ("2026-11-25T07:05:00+00:00", "moved"))
        self.assertEqual(out["update_mode"], "append")
        self.assertEqual(item["event_date"], "2026-11-14T08:03:00Z")  # input untouched

    def test_replace_with_ref_line_uses_newest_not_first(self):
        content = jsonl("2026-11-14T08:03:00Z", "2026-11-20T10:00:00Z", "2026-11-25T06:59:59Z")
        out, _ = redate({"content": content, "event_date": "2026-11-14T08:03:00Z"}, NOW)
        self.assertEqual(out["event_date"], "2026-11-25T06:59:59+00:00")

    def test_quoted_timestamps_inside_a_turn_are_ignored(self):
        pasted = json.dumps(
            {"event": "x", "timestamp": "2026-11-25T07:20:00Z"}
        )  # newer, but inside content
        content = jsonl("2026-11-24T10:00:00Z", content="log line: " + pasted)
        self.assertEqual(newest_turn_time(content), datetime(2026, 11, 24, 10, 0, tzinfo=UTC))
        self.assertIsNone(
            newest_turn_time(pasted + "\nplain")
        )  # a JSON line without a role is not a turn

    def test_never_moves_backward_or_by_seconds(self):
        self.assertEqual(
            redate(
                {"content": jsonl("2026-11-20T00:00:00Z"), "event_date": "2026-11-25T00:00:00Z"},
                NOW,
            ),
            (None, "current"),
        )
        self.assertEqual(
            redate(
                {"content": jsonl("2026-11-25T07:00:30Z"), "event_date": "2026-11-25T07:00:00Z"},
                NOW,
            ),
            (None, "current"),
        )

    def test_no_turn_times_or_explicit_no_date_unchanged(self):
        self.assertEqual(
            redate({"content": "plain text, no turns", "event_date": "2026-11-14T08:03:00Z"}, NOW),
            (None, "no_turns"),
        )
        self.assertEqual(
            redate({"content": jsonl("2026-11-25T07:00:00Z"), "event_date": None}, NOW),
            (None, "no_date"),
        )

    def test_future_turn_time_ignored(self):
        self.assertEqual(
            redate(
                {"content": jsonl("2026-12-25T00:00:00Z"), "event_date": "2026-11-14T08:03:00Z"},
                NOW,
            ),
            (None, "future"),
        )

    def test_missing_event_date_gets_turn_time(self):
        out, _ = redate({"content": jsonl("2026-11-25T07:00:00+08:00")}, NOW)
        self.assertEqual(out["event_date"], "2026-11-25T07:00:00+08:00")

    def test_datetime_event_date_and_offsets(self):
        sent = datetime(2026, 11, 14, 8, 3, tzinfo=UTC)
        out, _ = redate({"content": jsonl("2026-11-25T15:00:00+08:00"), "event_date": sent}, NOW)
        self.assertEqual(
            newest_turn_time(jsonl("2026-11-25T15:00:00+08:00")),
            datetime(2026, 11, 25, 7, 0, tzinfo=UTC),
        )
        self.assertTrue(out["event_date"].startswith("2026-11-25T15:00:00"))

    def test_validator_rewrites_only_what_changes_and_counts(self):
        class Ctx:
            bank_id = "coding-agent::test"
            contents = [
                {"content": jsonl("2025-11-25T07:05:00Z"), "event_date": "2025-11-14T08:03:00Z"},
                {"content": "no turns", "event_date": "2025-11-14T08:03:00Z"},
            ]

        v = TurnTimeValidator({})
        res = asyncio.run(v.validate_retain(Ctx()))
        self.assertTrue(res.allowed)
        self.assertEqual(res.contents[0]["event_date"], "2025-11-25T07:05:00+00:00")
        self.assertEqual(res.contents[1]["event_date"], "2025-11-14T08:03:00Z")
        self.assertEqual((v._counts["seen"], v._counts["moved"], v._counts["no_turns"]), (2, 1, 1))
        Ctx.contents = [{"content": "no turns"}]
        self.assertIsNone(asyncio.run(v.validate_retain(Ctx())).contents)


if __name__ == "__main__":
    unittest.main()
