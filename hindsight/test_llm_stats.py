"""Tests for llm_stats.py: the CSV merge is idempotent and the 7-day judgement fires
on the peer's line."""

from __future__ import annotations

import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import llm_stats  # noqa: E402

TODAY = date(2026, 12, 11)


def row(
    day: str,
    scope: str,
    calls: int,
    errors: int = 0,
    at_cap: int = 0,
    mx: int = 0,
    slow: int = 0,
    max_ms: int = 0,
) -> dict:
    return {
        "date": day,
        "scope": scope,
        "calls": calls,
        "errors": errors,
        "at_cap": at_cap,
        "max_output": mx,
        "slow": slow,
        "max_ms": max_ms,
    }


class MergeTest(unittest.TestCase):
    def test_same_day_scope_is_replaced_not_appended(self):
        existing = [row("2026-12-11", "consolidation", 10)]
        fresh = [row("2026-12-11", "consolidation", 20)]
        merged = llm_stats.merge(existing, fresh, TODAY)
        self.assertEqual(
            [(r["date"], r["scope"], r["calls"]) for r in merged],
            [("2026-12-11", "consolidation", 20)],
        )

    def test_other_days_and_scopes_are_kept(self):
        existing = [
            row("2026-12-10", "consolidation", 5),
            row("2026-12-11", "reflect", 3),
        ]
        fresh = [row("2026-12-11", "consolidation", 20)]
        merged = llm_stats.merge(existing, fresh, TODAY)
        self.assertEqual(len(merged), 3)
        self.assertIn(row("2026-12-10", "consolidation", 5), merged)
        self.assertIn(row("2026-12-11", "reflect", 3), merged)

    def test_rows_older_than_keep_window_are_pruned(self):
        oldest_kept = (TODAY - timedelta(days=llm_stats.KEEP_DAYS - 1)).isoformat()
        too_old = (TODAY - timedelta(days=llm_stats.KEEP_DAYS)).isoformat()
        merged = llm_stats.merge(
            [row(oldest_kept, "reflect", 1), row(too_old, "reflect", 1)], [], TODAY
        )
        self.assertEqual([r["date"] for r in merged], [oldest_kept])

    def test_output_is_sorted_by_date_then_scope(self):
        merged = llm_stats.merge(
            [row("2026-12-11", "reflect", 1)],
            [row("2026-12-11", "consolidation", 1), row("2026-12-10", "reflect", 1)],
            TODAY,
        )
        self.assertEqual(
            [(r["date"], r["scope"]) for r in merged],
            [
                ("2026-12-10", "reflect"),
                ("2026-12-11", "consolidation"),
                ("2026-12-11", "reflect"),
            ],
        )

    def test_duration_columns_survive_merge(self):
        merged = llm_stats.merge(
            [], [row("2026-12-11", "reflect", 3, slow=1, max_ms=421_000)], TODAY
        )
        self.assertEqual((merged[0]["slow"], merged[0]["max_ms"]), (1, 421_000))

    def test_csv_round_trip_keeps_duration_columns(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "stats.csv")
            rows = [row("2026-12-11", "reflect", 3, slow=1, max_ms=421_000)]
            llm_stats.write(path, rows)
            back = llm_stats.read(path)
            self.assertEqual(list(back[0]), llm_stats.FIELDS)
            self.assertEqual(
                (back[0]["scope"], back[0]["slow"], back[0]["max_ms"]),
                ("reflect", "1", "421000"),
            )


class JudgementTest(unittest.TestCase):
    def test_below_rate_is_silent(self):
        rows = [row("2026-12-11", "consolidation", 1000, at_cap=5)]
        self.assertIsNone(llm_stats.judgement(rows, TODAY))

    def test_rate_above_line_but_few_calls_is_silent(self):
        rows = [row("2026-12-11", "reflect", 27, at_cap=2)]
        self.assertIsNone(llm_stats.judgement(rows, TODAY))

    def test_threshold_is_exclusive_on_both_measures(self):
        at_line = [row("2026-12-11", "consolidation", 300, at_cap=3)]  # exactly 1.0%, exactly 300
        self.assertIsNone(llm_stats.judgement(at_line, TODAY))
        over_line = [row("2026-12-11", "consolidation", 300, at_cap=4)]
        self.assertIsNotNone(llm_stats.judgement(over_line, TODAY))

    def test_rows_older_than_seven_days_do_not_count(self):
        inside = (TODAY - timedelta(days=llm_stats.WINDOW_DAYS - 1)).isoformat()
        outside = (TODAY - timedelta(days=llm_stats.WINDOW_DAYS)).isoformat()
        rows = [
            row(inside, "consolidation", 300, at_cap=4),
            row(outside, "consolidation", 3000, at_cap=100),
        ]
        text = llm_stats.judgement(rows, TODAY)
        self.assertIsNotNone(text)
        self.assertIn("300 次", text)

    def test_line_names_the_replay_folder(self):
        rows = [row("2026-12-11", "consolidation", 400, at_cap=8)]
        self.assertIn("replay_variants.py", llm_stats.judgement(rows, TODAY))


class DayRowsTest(unittest.TestCase):
    def test_a_scope_without_calls_gets_zeros(self):
        found = [
            {
                "scope": "reflect",
                "n": 3,
                "err": 1,
                "at_cap": 0,
                "mx": 900,
                "slow": 0,
                "mx_ms": 12_000,
            }
        ]
        self.assertEqual(
            llm_stats.day_rows(found, TODAY),
            [
                row("2026-12-11", "consolidation", 0),
                row("2026-12-11", "reflect", 3, errors=1, mx=900, max_ms=12_000),
            ],
        )


class StallTest(unittest.TestCase):
    def test_no_call_while_older_facts_wait_is_a_stall_and_anything_else_is_not(self):
        self.assertEqual(
            [llm_stats.stall(0, 1606), llm_stats.stall(1, 1606), llm_stats.stall(0, 0)],
            [
                "consolidation stalled: no consolidation call in 6 h while 1606 "
                "world/experience facts"
                " written before then wait; read the log of launchd job io.local.hindsight-night",
                None,
                None,
            ],
        )

    def test_the_window_is_in_the_query(self):
        self.assertEqual(llm_stats.STALL_SQL.count(f"interval '{llm_stats.STALL_HOURS} hours'"), 2)

    def test_held_by_the_gateway_is_not_a_stall(self):
        self.assertIsNone(llm_stats.stall(0, 1606, held=True))

    def test_main_writes_the_rows_then_exits_with_the_stall(self):
        import tempfile
        from unittest import mock

        answers = {
            llm_stats.SQL: [],
            llm_stats.STALL_SQL: [{"calls": 0, "waiting": 12}],
        }
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(llm_stats, "STATS", os.path.join(d, "stats.csv")),
            mock.patch.object(llm_stats.hsdb, "db", answers.__getitem__),
            mock.patch.object(llm_stats, "gateway_held", lambda: False),
            mock.patch("builtins.print"),
        ):
            with self.assertRaises(SystemExit) as stop:
                llm_stats.main()
            written = [(r["scope"], r["calls"]) for r in llm_stats.read(llm_stats.STATS)]
        self.assertEqual(
            (str(stop.exception), written),
            (llm_stats.stall(0, 12), [("consolidation", "0"), ("reflect", "0")]),
        )

    def test_main_stays_silent_when_the_gateway_holds_consolidation(self):
        import tempfile
        from unittest import mock

        answers = {
            llm_stats.SQL: [],
            llm_stats.STALL_SQL: [{"calls": 0, "waiting": 12}],
        }
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(llm_stats, "STATS", os.path.join(d, "stats.csv")),
            mock.patch.object(llm_stats.hsdb, "db", answers.__getitem__),
            mock.patch.object(llm_stats, "gateway_held", lambda: True),
            mock.patch("builtins.print"),
        ):
            llm_stats.main()
            rows = [(r["scope"], r["calls"]) for r in llm_stats.read(llm_stats.STATS)]
        self.assertEqual(rows, [("consolidation", "0"), ("reflect", "0")])

    def test_gateway_held_delegates_to_the_slice_jobs_rule_and_state(self):
        import json
        import pathlib
        import tempfile
        from unittest import mock

        with tempfile.TemporaryDirectory() as d:
            here = pathlib.Path(d)
            (here / "hindsight-night.py").write_text(
                "import json, pathlib\n"
                "def load(p): return {'state': pathlib.Path(p).with_suffix('')}\n"
                "def gateway_state(cfg, now):\n"
                "    return json.loads(cfg['state'].read_text())['ok'], False\n"
            )
            (here / "hindsight-night.toml").write_text("")
            (here / "hindsight-night").write_text(json.dumps({"ok": True}))
            with mock.patch.object(llm_stats, "HERE", here):
                self.assertTrue(llm_stats.gateway_held())
                (here / "hindsight-night").write_text(json.dumps({"ok": False}))
                self.assertFalse(llm_stats.gateway_held())


if __name__ == "__main__":
    unittest.main()
