"""Tests for hindsight-night.py's yield to the host queue (11-30). Run with:
  /opt/homebrew/bin/python3.14 -I -m unittest discover -s <this folder> -p 'test_hindsight_night.py'
Nothing here reads the real queue, the API or Ollama: each test replaces those calls."""

import datetime as dt
import errno
import importlib.util
import json
import os
import pathlib
import subprocess
import tempfile
import time
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
QUEUE = {
    "data": {
        "declaration": {"slots": 2},
        "queue": [{"state": "holding"}, {"state": "holding"}],
    }
}


def load():
    spec = importlib.util.spec_from_file_location("hindsight_night", HERE / "hindsight-night.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Yield(unittest.TestCase):
    def setUp(self):
        self.hn = load()
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.cfg = self.hn.load(str(HERE / "hindsight-night.toml"))
        self.cfg.update(
            log=self.tmp / "log",
            state=self.tmp / "state.json",
            gateway_state=self.tmp / "gateway.json",
        )
        hn = self.hn
        hn.readings = lambda: ("1", 2.0)
        self.real_rule9 = hn.rule9
        hn.rule9 = lambda: (15.0, "1")  # the host's own swap total and rules file stay out of tests
        hn.pending_by_bank = lambda c: {"b": 5}
        hn.api_env = lambda c: dict(hn.IDLE_KEYS)
        real_run, real_sleep = subprocess.run, time.sleep
        self.addCleanup(setattr, subprocess, "run", real_run)
        self.addCleanup(setattr, time, "sleep", real_sleep)
        self.real_run = real_run
        self.real_ethos_bin = hn.ethos_bin
        hn.ethos_bin = lambda c: ("/test/ethos", "")
        hn.time.sleep = lambda s: None
        hn.ollama_one_slot = lambda c: "parallel 1"
        hn.api = lambda c, m, p, body=None: {}
        hn.cancel = lambda c, k, settle: (1, "cancelled 1")
        hn.unload_models = lambda c, m, memory=False: list(m)
        hn.slice_model = lambda c, k: ["m"]
        self.queued = []

        def run(args, *a, **k):
            if "host" in args and "run" in args:
                self.queued.append((args, k))
                raise SystemExit("queued")
            raise AssertionError(args)

        hn.subprocess.run = run
        hn.load = lambda p: self.cfg
        hn.sys.argv = ["hindsight-night.py", "config"]

    def lines(self):
        return (self.tmp / "log").read_text().splitlines()

    def test_parse_queue(self):
        self.assertEqual(self.hn.parse_queue(json.dumps(QUEUE)), (2, 2, 0, {}))
        waiting = json.loads(json.dumps(QUEUE))
        waiting["data"]["queue"].append(
            {"state": "waiting", "pid": 7, "since": "2026-12-01T01:00:00+00:00"}
        )
        live, slots, n, times = self.hn.parse_queue(json.dumps(waiting))
        self.assertEqual((live, slots, n), (3, 2, 1))
        self.assertEqual(times[7].isoformat(), "2026-12-01T01:00:00+00:00")

    def test_a_wait_counts_only_while_the_slice_holds_its_slot(self):
        def at(hhmm):
            return self.hn.dt.datetime.fromisoformat(f"2026-12-01T{hhmm}:00+00:00")

        start, now = at("01:13"), at("01:35")
        self.assertEqual(
            self.hn.longest_wait({1: at("01:05"), 2: at("01:30")}, start, now), 22 * 60
        )
        self.assertEqual(self.hn.longest_wait({}, start, now), 0.0)

    def test_a_page_slice_reports_the_longest_wait_it_caused(self):
        self.hn.ops = lambda c, k: []
        long_ago = self.hn.dt.datetime(2000, 1, 1, tzinfo=self.hn.dt.timezone.utc)
        self.hn.queue_state = lambda c: ((3, 2, 1, {9: long_ago}), "")
        self.hn.longest_wait = lambda w, s, n: 16 * 60.0
        self.hn.in_window = lambda c, now: True
        self.hn.set_api = lambda c, pages: True
        self.cfg["page_sweep_wait_seconds"] = -1
        self.hn.slice_run(self.cfg, "pages")
        self.assertIn(
            "longest ticket wait during the slice 16.0 min OVER the reopen line",
            self.lines()[-1],
        )

    def test_failed_read_returns_reason(self):
        self.hn.ethos_bin = lambda c: ("/nonexistent/ethos", "")
        self.hn.subprocess.run = self.real_run
        self.assertEqual(self.hn.queue_state(self.cfg), (None, "FileNotFoundError"))

    def test_calm_takes_rule_9_from_the_rule_text(self):
        # 12-19 12:22: a slice queued at 18.4 GiB of swap used, above the 15.2 GiB that rule 9 asked
        # for since 12:15.
        # 12-21: the rule's limit is absolute, so the swap total no longer lowers it.
        qt, totals = self.hn.queue_ticket(), {"total": "19456.00M"}
        self.addCleanup(setattr, qt, "sysctl", qt.sysctl)
        self.addCleanup(setattr, qt, "rules_text", qt.rules_text)
        qt.sysctl = lambda name: (
            f"total = {totals['total']}  used = 1.00M  free = 1.00M  (encrypted)"
        )
        self.hn.rule9 = self.real_rule9
        cases = (("1", 15.1), ("1", 18.4), ("2", 1.0), ("1", None))
        self.assertEqual(
            [self.hn.calm(self.cfg, p, s) for p, s in cases], [True, True, False, False]
        )
        totals["total"] = "65536.00M"
        self.assertEqual(
            [self.hn.calm(self.cfg, "1", s) for s in (31.9, 32.0)],
            [True, False],
            "the cap whatever the total",
        )
        totals["total"] = "0.00M"
        self.assertEqual(
            [self.hn.calm(self.cfg, p, s) for p, s in (("1", 0.0), ("2", 0.0))],
            [True, False],
        )
        qt.rules_text = lambda: None
        self.assertEqual((self.hn.rule9(), self.hn.calm(self.cfg, "1", 1.0)), (None, False))

    def test_ethos_comes_from_queue_tickets_rule_at_the_ticket_root(self):
        asked = []
        found = {
            "/root/a": ("/pin/bin/ethos", "mise"),
            "/root/b": (None, "/root/b pins no ethos (x) and none is on PATH"),
        }
        self.hn.queue_ticket().find_ethos = lambda root, timeout: (
            asked.append((root, timeout)) or found[root]
        )
        got = [self.real_ethos_bin(dict(self.cfg, ticket_root=pathlib.Path(r))) for r in found]
        self.assertEqual(
            got,
            [
                ("/pin/bin/ethos", ""),
                (None, "/root/b pins no ethos (x) and none is on PATH"),
            ],
        )
        self.assertEqual(asked, [(r, self.cfg["queue_read_seconds"]) for r in found])
        self.hn.ethos_bin = self.real_ethos_bin
        self.assertEqual(
            self.hn.queue_state(dict(self.cfg, ticket_root=pathlib.Path("/root/b")))[1],
            found["/root/b"][1],
        )

    def test_the_repository_pin_resolves_under_launchds_environment(self):
        """The committed .config/mise answers `mise which ethos` with launchd's PATH and no other
        variable, given the
        file is trusted (here through MISE_TRUSTED_CONFIG_PATHS, on the host through `mise
        trust`)."""
        root, mise = HERE.parent, pathlib.Path("/opt/homebrew/bin/mise")
        if not (root / ".config/mise/config.toml").exists() or not mise.exists():
            self.skipTest("needs the repository's .config/mise and Homebrew's mise")
        env = {
            "HOME": os.environ["HOME"],
            "PATH": "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin",
            "MISE_TRUSTED_CONFIG_PATHS": str(root),
            "MISE_STATE_DIR": str(self.tmp / "mise-state"),
        }  # `which` records the file in its state's tracked list
        res = self.real_run(
            [str(mise), "which", "ethos"],
            cwd=root,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(
            (res.returncode, pathlib.Path(res.stdout.strip()).name),
            (0, "ethos"),
            res.stderr,
        )

    def test_minute_check_without_ethos_queues_nothing_and_says_so_once_an_hour(self):
        self.hn.ethos_bin = lambda c: (None, "ethos is not active")
        self.hn.queue_state = lambda c: self.fail("the queue is not read without ETHOS")
        clock = {"now": None}

        class Clock(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                return clock["now"]

        self.hn.dt = type(
            "dt",
            (),
            {
                "datetime": Clock,
                "date": dt.date,
                "time": dt.time,
                "timezone": dt.timezone,
                "timedelta": dt.timedelta,
            },
        )
        codes = []
        for hhmm in ((10, 5), (10, 6), (11, 0)):  # a 01:00 slot would open pages; 10:05 does not
            clock["now"] = dt.datetime(2026, 12, 19, *hhmm)
            codes.append(self.hn.main())
        self.assertEqual(codes, [1, 1, 1])
        self.assertEqual(self.queued, [])
        line = (
            f"NO ETHOS (ethos is not active); no slice is queued until "
            f"`mise which ethos` answers in {self.cfg['ticket_root']}, whose .config/mise "
            "pins it: `mise install --locked` there installs the pin (`mise use` would change it)"
        )
        self.assertEqual(
            [x.split(" ", 2) for x in self.lines()],
            [["2026-12-19", "10:05:00", line], ["2026-12-19", "11:00:00", line]],
        )

    def test_the_ticket_runs_the_ethos_that_mise_found(self):
        self.hn.queue_state = lambda c: ((1, 2, 0), "")
        with self.assertRaises(SystemExit):
            self.hn.main()
        self.assertEqual(self.queued[0][0][:3], ["/test/ethos", "host", "run"])

    def test_minute_check_waits_for_a_free_slot(self):
        self.hn.queue_state = lambda c: ((2, 2, 0), "")
        self.assertEqual(self.hn.main(), 0)
        self.assertEqual(self.hn.main(), 0)
        self.assertEqual(self.queued, [])
        self.assertEqual(sum("BUSY" in x for x in self.lines()), 1)
        self.hn.queue_state = lambda c: ((1, 2, 0), "")
        with self.assertRaises(SystemExit):
            self.hn.main()
        self.assertEqual(len(self.queued), 1)
        self.assertEqual(self.queued[0][1]["env"]["ETHOS_ACTOR"], "agent:hindsight-night")

    def test_minute_check_queues_when_the_read_fails(self):
        self.hn.queue_state = lambda c: (None, "TimeoutExpired")
        with self.assertRaises(SystemExit):
            self.hn.main()
        self.assertIn("queue read failed (TimeoutExpired); queued without it", self.lines()[0])

    def test_consolidation_yields_without_cooldown(self):
        self.hn.ops = lambda c, k: [("b", "op", "processing")]
        self.hn.queue_state = lambda c: ((3, 2, 1), "")
        self.hn.slice_run(self.cfg, "consolidation")
        self.assertIn("DONE consolidation (yield: 1 ticket waiting)", self.lines()[-1])
        self.assertNotIn("cooldown_until", json.loads((self.tmp / "state.json").read_text()))

    def test_failed_reads_are_logged_once_and_change_nothing(self):
        calls = {"n": 0}

        def ops(c, k):
            calls["n"] += 1
            return [] if calls["n"] > 3 else [("b", "op", "processing")]

        self.hn.ops = ops
        self.hn.queue_state = lambda c: (None, "no answer within 10 s")
        self.hn.slice_run(self.cfg, "consolidation")
        self.assertEqual(sum("queue read failed" in x for x in self.lines()), 1)
        self.assertIn("DONE consolidation (done)", self.lines()[-1])

    def test_a_yield_keeps_the_shared_model_and_a_memory_stop_frees_it(self):
        # 12-16: each yield stopped qwen3.8, which the symphron judge also uses; its calls abstained
        # while it reloaded.
        hn = load()
        hn.api_env = lambda c: {"HINDSIGHT_API_LLM_MODEL": "shared"}
        stopped = []
        hn.subprocess.run = lambda args, **k: stopped.append(args[-1])
        self.assertEqual(hn.unload_models(self.cfg, ["shared", "pages-only"]), ["pages-only"])
        self.assertEqual(hn.unload_models(self.cfg, ["shared"], memory=True), ["shared"])
        self.assertEqual(stopped, ["pages-only", "shared"])

    def test_pages_do_not_yield(self):
        self.hn.ops = lambda c, k: []
        self.hn.queue_state = lambda c: ((3, 2, 1), "")
        self.hn.in_window = lambda c, now: True
        self.hn.set_api = lambda c, pages: True
        self.cfg["page_sweep_wait_seconds"] = -1
        self.hn.slice_run(self.cfg, "pages")
        self.assertIn("DONE pages (done)", self.lines()[-1])

    def test_the_stop_is_logged_when_it_is_decided(self):
        # 12-01: yields were released 64 to 110 s after a wait began; the log showed only the DONE,
        # so the poll, the
        # cancel listing and the settle could not be told apart (the iteration-speed session's
        # reading).
        self.hn.ops = lambda c, k: [("b", "op", "processing")]
        self.hn.queue_state = lambda c: ((3, 2, 1), "")
        self.hn.slice_run(self.cfg, "consolidation")
        self.assertTrue(
            self.lines()[-2]
            .split(" ", 2)[2]
            .startswith("STOP consolidation (yield: 1 ticket waiting)")
        )

    def test_cancel_reports_how_long_listing_and_settling_took(self):
        hn = load()
        listed = {"n": 0}

        def ops(c, k):
            listed["n"] += 1
            return [("b", "op", "processing")] if listed["n"] == 1 else []

        hn.ops = ops
        hn.time.sleep = lambda s: None
        hn.api_env = lambda c: {"HINDSIGHT_API_CONSOLIDATION_WALL_TIMEOUT": "60"}
        hn.api = lambda c, m, p: {
            "status": "cancelled",
            "progress": {"at": "2999-01-01T00:00:00+00:00"},
        }
        n, out = hn.cancel(self.cfg, ["consolidation"], settle=True)
        self.assertEqual(n, 1)
        self.assertRegex(out, r"^cancelled 1; listing \d+ s; settle \d+ s$")


class PageSlices(unittest.TestCase):
    """More than one page slice a night (owner's D-127, 12-04 「1 每晚最多 4 轮」):
    another page slice follows only
    when the last one stopped on time or yielded with refreshes cancelled, consolidation runs
    between page slices,
    from the second page slice on a slice yields to a waiting ticket, and `page_slices_per_night`
    caps the night."""

    def setUp(self):
        Yield.setUp(self)
        self.hn.in_window = lambda c, now: True
        self.hn.set_api = lambda c, pages: True
        self.hn.queue_state = lambda c: ((1, 2, 0), "")
        self.cfg["page_slices_per_night"] = 4
        self.night = self.hn.night_of(self.cfg, self.hn.dt.datetime.now())

    def lines(self):
        return Yield.lines(self)

    def st(self):
        return json.loads((self.tmp / "state.json").read_text())

    def run_pages(self, before=None, cancelled=5, busy=False):
        if before is not None:
            (self.tmp / "state.json").write_text(json.dumps(before))
        self.hn.cancel = lambda c, k, settle: (
            cancelled,
            f"cancelled {cancelled}; listing 1 s",
        )
        if busy:
            # A ticket waits for the whole slice; the clock moves 31 s per read, so a slice that
            # does not yield
            # stops on time after one minute instead of spinning for thirty.
            self.hn.queue_state = lambda c: ((3, 2, 1), "")
            self.hn.ops = lambda c, k: [("b", "op", "pending")]
            self.cfg["page_sweep_wait_seconds"] = 10**6
            self.cfg["slice_minutes"] = 1
            ticks = iter(range(0, 10**6, 31))
            self.addCleanup(setattr, time, "time", time.time)
            self.hn.time.time = lambda: float(next(ticks))
        else:
            self.cfg["slice_minutes"] = 0  # the slice's time is up at once: a stop on time
        self.hn.slice_run(self.cfg, "pages")
        return self.st()

    def test_a_page_slice_stopped_on_time_with_refreshes_left_leaves_the_night_open(
        self,
    ):
        st = self.run_pages()
        self.assertNotEqual(st.get("pages_night"), self.night)
        self.assertEqual(st["pages_slices"], {"night": self.night, "count": 1})
        self.assertIn("page slice 1 of 4; another may follow", self.lines()[-1])

    def test_a_page_slice_with_nothing_left_closes_the_night(self):
        st = self.run_pages(cancelled=0)
        self.assertEqual(st["pages_night"], self.night)

    def test_the_last_allowed_page_slice_closes_the_night(self):
        st = self.run_pages(before={"pages_slices": {"night": self.night, "count": 3}})
        self.assertEqual(st["pages_slices"]["count"], 4)
        self.assertEqual(st["pages_night"], self.night)
        self.assertIn("page slice 4 of 4", self.lines()[-1])

    def test_a_count_from_another_night_does_not_carry_over(self):
        st = self.run_pages(before={"pages_slices": {"night": "2000-01-01", "count": 4}})
        self.assertEqual(st["pages_slices"], {"night": self.night, "count": 1})

    def test_without_the_setting_one_page_slice_a_night_as_before(self):
        del self.cfg["page_slices_per_night"]
        st = self.run_pages()
        self.assertEqual(st["pages_night"], self.night)

    def test_the_first_page_slice_does_not_yield(self):
        self.run_pages(busy=True)
        self.assertIn("DONE pages (time)", self.lines()[-1])

    def test_a_later_page_slice_yields_and_another_may_follow(self):
        st = self.run_pages(before={"pages_slices": {"night": self.night, "count": 1}}, busy=True)
        self.assertIn("DONE pages (yield: 1 ticket waiting)", self.lines()[-1])
        self.assertEqual(st["pages_slices"]["count"], 2)
        self.assertNotEqual(st.get("pages_night"), self.night)

    def test_a_page_slice_that_finished_closes_the_night(self):
        self.hn.ops = lambda c, k: []
        self.cfg["page_sweep_wait_seconds"] = -1
        self.hn.cancel = lambda c, k, settle: (5, "cancelled 5; listing 1 s")
        self.hn.slice_run(self.cfg, "pages")
        self.assertIn("DONE pages (done)", self.lines()[-1])
        self.assertEqual(self.st()["pages_night"], self.night)

    def test_a_page_slice_stopped_on_memory_closes_the_night_and_cools_down(self):
        reads = iter([("1", 2.0), ("2", 2.0)])
        self.hn.readings = lambda: next(reads)
        self.hn.ops = lambda c, k: [("b", "op", "pending")]
        self.hn.cancel = lambda c, k, settle: (5, "cancelled 5; listing 1 s")
        self.hn.slice_run(self.cfg, "pages")
        st = self.st()
        self.assertIn("DONE pages (pressure=2", self.lines()[-1])
        self.assertEqual(st["pages_night"], self.night)
        self.assertIn("cooldown_until", st)

    def test_a_page_slice_whose_reload_failed_closes_the_night(self):
        self.hn.set_api = lambda c, pages: False
        self.hn.cancel = lambda c, k, settle: (5, "cancelled 5; listing 1 s")
        self.hn.slice_run(self.cfg, "pages")
        self.assertIn("DONE pages (reload failed)", self.lines()[-1])
        self.assertEqual(self.st()["pages_night"], self.night)

    def decide(self, st, pending):
        now = self.hn.dt.datetime.now()
        return self.hn.decide(self.cfg, now, True, pending, st)

    def test_decide_queues_the_next_page_slice_when_nothing_is_pending(self):
        st = {
            "consolidated_night": self.night,
            "pages_slices": {"night": self.night, "count": 1},
            "last_slice": "pages",
        }
        self.assertEqual(self.decide(st, 0), "pages")

    def test_decide_runs_consolidation_between_page_slices(self):
        st = {
            "consolidated_night": self.night,
            "pages_slices": {"night": self.night, "count": 1},
            "last_slice": "pages",
        }
        self.assertEqual(self.decide(st, 5), "consolidation")
        st["last_slice"] = "consolidation"
        self.assertEqual(self.decide(st, 5), "pages")

    def test_decide_stops_once_the_night_is_closed(self):
        st = {
            "consolidated_night": self.night,
            "pages_night": self.night,
            "last_slice": "consolidation",
        }
        self.assertIsNone(self.decide(st, 0))

    def test_decide_honours_a_setting_lowered_or_removed_mid_night(self):
        st = {
            "consolidated_night": self.night,
            "pages_slices": {"night": self.night, "count": 1},
            "last_slice": "pages",
        }
        del self.cfg["page_slices_per_night"]
        self.assertIsNone(self.decide(st, 0))
        self.assertEqual(self.decide(st, 5), "consolidation")
        self.cfg["page_slices_per_night"] = 2
        self.assertEqual(self.decide(st, 0), "pages")

    def test_decide_without_the_setting_queues_the_first_page_slice_as_before(self):
        del self.cfg["page_slices_per_night"]
        self.assertEqual(self.decide({"consolidated_night": self.night}, 0), "pages")

    def test_the_slice_records_its_kind(self):
        self.hn.ops = lambda c, k: []
        self.hn.slice_run(self.cfg, "consolidation")
        self.assertEqual(self.st()["last_slice"], "consolidation")


class GatewayGate(unittest.TestCase):
    """The daily gateway job holds consolidation for the day (owner's D-240, 2026-12-24); a failed,
    missing or stale state leaves it to the local model."""

    def setUp(self):
        Yield.setUp(self)
        self.t = time.time()
        # The hold tests are about consolidation; pin the window off so a run inside 00:30-08:00
        # does not turn the held night into a page slice. The night test turns it back on.
        self.hn.in_window = lambda c, now: False

    def decide(self, **state):
        self.cfg["gateway_state"].write_text(json.dumps(state) if state else "")
        return self.hn.decide(self.cfg, self.hn.dt.datetime.now(), True, 5, {})

    def test_an_ok_run_holds_for_the_day_then_hands_back(self):
        self.assertIsNone(self.decide(status="ok", started=self.t - 3600, finished=self.t - 3000))
        self.assertEqual(self.decide(status="ok", finished=self.t - 27 * 3600), "consolidation")

    def test_failed_or_missing_or_unreadable_state_hands_over(self):
        self.assertEqual(self.decide(status="failed", reason="status 401"), "consolidation")
        self.assertEqual(self.decide(), "consolidation")
        self.cfg["gateway_state"].write_text("not json")
        self.assertEqual(self.decide(), "consolidation")

    def test_running_holds_while_fresh_and_hands_over_when_stale(self):
        self.assertIsNone(self.decide(status="running", started=self.t - 600))
        self.assertEqual(self.decide(status="running", started=self.t - 181 * 60), "consolidation")

    def test_while_held_pages_run_first_and_without_it_consolidation_does(self):
        self.hn.in_window = lambda c, now: True
        night = self.hn.night_of(self.cfg, self.hn.dt.datetime.now())
        st = {"pages_slices": {"night": night, "count": 1}, "last_slice": "pages"}
        self.assertEqual(
            self.hn.decide(self.cfg, self.hn.dt.datetime.now(), True, 5, st), "consolidation"
        )
        self.assertEqual(self.decide(status="ok", finished=self.t - 3000), "pages")
        st["last_slice"] = "consolidation"
        self.assertEqual(self.decide(status="ok", finished=self.t - 3000), "pages")

    def test_a_running_gateway_waits_before_a_page_slice(self):
        self.hn.in_window = lambda c, now: True
        self.assertIsNone(self.decide(status="running", started=self.t - 600))
        self.assertEqual(self.decide(status="ok", finished=self.t - 3000), "pages")


def page(pid, failed, refreshed, cap):
    def at(day):
        return f"{day}T08:30:00+00:00" if day else None

    return {
        "id": pid,
        "name": pid.title(),
        "max_tokens": cap,
        "last_refresh_failed_at": at(failed),
        "last_refreshed_at": at(refreshed),
    }


def fail(message, reason):
    return {
        "kind": "refresh_failed",
        "outcome": "refresh_failed_error",
        "failure_reason": reason,
        "error_message": message,
    }


class FakeAPI:
    """Hindsight's routes as the night job calls them, for one bank `b`; records every call."""

    def __init__(self, pages, history):
        self.pages, self.history, self.calls = pages, history, []
        self.succeed, self.fail_again, self.paused_count = set(), set(), 3

    def __call__(self, c, method, path, body=None):
        self.calls.append((method, path, body))
        if path.startswith("/v1/default/banks?"):
            return {"banks": [{"bank_id": "b"}]}
        if path.endswith("/stats"):
            return {"pending_consolidation": 0, "paused_mental_models": self.paused_count}
        if "/operations?" in path:
            return {"operations": []}
        if path.endswith("/mental-models?limit=1000"):
            return {
                "items": [dict(p, max_tokens=None) for p in self.pages.values()]
            }  # the list omits the cap
        pid = path.split("/mental-models/")[1].split("/")[0].split("?")[0]
        if path.endswith("/history"):
            return self.history.get(pid, [])
        if path.endswith("/refresh"):
            if pid in self.succeed:
                self.pages[pid]["last_refreshed_at"] = "2999-01-01T00:00:00+00:00"
            if pid in self.fail_again:
                self.pages[pid]["last_refresh_failed_at"] = "2999-01-01T00:00:00+00:00"
            return {"operation_id": "op-" + pid}
        return dict(self.pages[pid])

    def sent(self, method, suffix=""):
        return [
            (p.split("/mental-models/")[1], b)
            for m, p, b in self.calls
            if m == method and p.endswith(suffix)
        ]


class PausedRetry(unittest.TestCase):
    """Paused pages (owner's D-128, 12-04 「1 全部照做」): each page slice retries up to
    `paused_retry_per_slice` paused
    pages, oldest failure first, each at most once in `paused_retry_days`; a delta edit that failed
    is retried in full;
    a page's `max_tokens` is left as it is (it is only the length its text aims at); a page whose
    retry never ran is due
    again at the next page slice."""

    def setUp(self):
        Yield.setUp(self)
        hn = self.hn
        hn.in_window = lambda c, now: True
        hn.set_api = lambda c, pages: True
        hn.queue_state = lambda c: ((1, 2, 0), "")
        self.cfg.update(paused_retry_days=7, paused_retry_per_slice=2, page_slices_per_night=4)
        self.pages = {
            "old": page("old", "2026-10-04", "2026-10-03", 4096),
            "mid": page("mid", "2026-10-10", None, 2400),
            "new": page("new", "2026-11-29", "2026-11-01", 4096),
            "fine": page(
                "fine", "2026-10-01", "2026-12-01", 4096
            ),  # failed before its last success: not paused
        }
        self.history = {
            "old": [
                fail(
                    "OutputTooLongError: Native Ollama tool output exceeded the completion cap",
                    "unexpected_error",
                )
            ],
            "mid": [fail("DocumentContractError: document contract output refused", "no_answer")],
            "new": [
                fail(
                    "Task exceeded the 300s wall-clock limit for 'refresh_mental_model'",
                    "unexpected_error",
                )
            ],
        }
        self.fake = FakeAPI(self.pages, self.history)
        hn.api = self.fake
        self.now = time.time()

    def lines(self):
        return Yield.lines(self)

    def retry(self, st=None, deadline=None):
        return self.hn.retry_paused(
            self.cfg,
            st or {},
            self.now,
            self.now + 3600 if deadline is None else deadline,
        )

    def run_slice(self):
        self.cfg.update(
            slice_minutes=1, page_sweep_wait_seconds=-1
        )  # done after two quiet listings
        self.hn.slice_run(self.cfg, "pages")
        return json.loads((self.tmp / "state.json").read_text())

    def test_paused_follows_hindsights_own_rule(self):
        paused = self.hn.paused
        self.assertTrue(paused(self.pages["old"]))
        self.assertTrue(paused(self.pages["mid"]))  # never refreshed
        self.assertFalse(paused(self.pages["fine"]))
        self.assertFalse(paused(page("x", None, "2026-10-01", 4096)))

    def test_oldest_failures_first_and_at_most_the_slice_share(self):
        submitted, line = self.retry()
        self.assertEqual(sorted(submitted), ["mid", "old"])
        self.assertEqual(
            [p for p, b in self.fake.sent("POST", "/refresh")],
            ["old/refresh", "mid/refresh"],
        )
        self.assertIn("paused pages: 3 found; retried 2", line)

    def test_no_page_cap_is_changed_whatever_the_failure(self):
        _, line = self.retry()
        self.fake.calls.clear()
        self.retry({"paused_tried": {"old": self.now, "mid": self.now}})
        self.assertEqual([m for m, p, b in self.fake.calls if m not in ("GET", "POST")], [])
        self.assertEqual(self.fake.sent("POST", "/refresh"), [("new/refresh", None)])
        self.assertIn("retried 2: Old, Mid", line)

    def test_a_page_tried_this_week_waits_and_is_due_after_it(self):
        day = 86400
        submitted, _ = self.retry(
            {"paused_tried": {"old": self.now - 6 * day, "mid": self.now - 8 * day}}
        )
        self.assertEqual(sorted(submitted), ["mid", "new"])

    def test_a_failed_delta_edit_is_retried_in_full(self):
        for reason in (
            "delta_ops_failed",
            "delta_ops_all_skipped",
            "delta_not_applied",
            "structured_doc_unreadable",
        ):
            self.history["old"] = [fail("delta operations did not reach the document", reason)]
            self.fake.calls.clear()
            self.retry()
            self.assertEqual(
                self.fake.sent("POST", "/refresh"),
                [("old/refresh", {"mode": "full"}), ("mid/refresh", None)],
            )

    def test_nothing_starts_after_the_slice_end(self):
        self.assertEqual(self.retry(deadline=self.now - 1), ({}, ""))
        self.assertEqual(self.fake.sent("POST", "/refresh"), [])

    def test_a_page_is_not_started_once_the_slice_is_over(self):
        clock = iter(
            [self.now, self.now] + [self.now + 7200] * 5
        )  # the bank, the first page, then past the end
        self.addCleanup(setattr, time, "time", time.time)
        self.hn.time.time = lambda: next(clock)
        submitted, line = self.retry()
        self.assertEqual(list(submitted), ["old"])
        self.assertIn("Mid: not started, the slice's time is up", line)

    def test_a_bank_without_paused_pages_is_not_listed(self):
        self.fake.paused_count = 0
        self.assertEqual(self.retry(), ({}, ""))
        self.assertFalse([p for m, p, b in self.fake.calls if "mental-models" in p])

    def test_no_retry_when_the_reload_failed(self):
        self.hn.set_api = lambda c, pages: False
        self.run_slice()
        self.assertEqual(self.fake.sent("POST", "/refresh"), [])
        self.assertIn("DONE pages (reload failed)", self.lines()[-1])

    def test_without_the_setting_nothing_is_retried(self):
        del self.cfg["paused_retry_days"]
        self.assertEqual(self.retry(), ({}, ""))
        self.assertEqual(self.fake.calls, [])

    def test_an_api_error_on_one_page_does_not_stop_the_others(self):
        real = self.fake.__call__

        def flaky(c, method, path, body=None):
            if path.endswith("old/history"):
                raise OSError("boom")
            return real(c, method, path, body)

        self.hn.api = flaky
        submitted, line = self.retry()
        self.assertEqual(list(submitted), ["mid"])
        self.assertIn("Old: OSError", line)

    def test_a_page_slice_retries_records_and_settles(self):
        self.fake.succeed.add("old")
        st = self.run_slice()
        self.assertEqual(
            list(st["paused_tried"]), ["old"]
        )  # mid never ran: due again at the next page slice
        text = "\n".join(self.lines())
        self.assertIn("paused pages: 3 found; retried 2: Old, Mid", text)
        self.assertIn(
            "paused pages retried 2: 1 refreshed, 0 failed again, 1 not settled",
            self.lines()[-2],
        )
        self.assertTrue(self.lines()[-1].split(" ", 2)[2].startswith("DONE pages"))

    def test_a_page_that_failed_again_waits_a_week(self):
        self.fake.fail_again.add("mid")
        st = self.run_slice()
        self.assertEqual(sorted(st["paused_tried"]), ["mid"])
        self.assertIn("0 refreshed, 1 failed again, 1 not settled", self.lines()[-2])

    def test_a_page_that_cannot_be_read_after_the_slice_is_due_again(self):
        self.fake.succeed.update({"old", "mid"})
        real = self.fake.__call__
        settle = {"on": False}

        def api(c, method, path, body=None):
            if (
                settle["on"]
                and method == "GET"
                and "/mental-models/" in path
                and not path.endswith("/history")
            ):
                raise OSError("unreadable")
            if path.endswith("mid/refresh"):
                settle["on"] = True
            return real(c, method, path, body)

        self.hn.api = api
        st = self.run_slice()
        self.assertEqual(st.get("paused_tried"), {})
        self.assertIn("0 refreshed, 0 failed again, 2 not settled", self.lines()[-2])

    def test_old_marks_are_pruned(self):
        (self.tmp / "state.json").write_text(
            json.dumps({"paused_tried": {"gone": self.now - 30 * 86400}})
        )
        self.fake.succeed.update({"old", "mid"})
        self.assertEqual(sorted(self.run_slice()["paused_tried"]), ["mid", "old"])

    def test_api_sends_a_json_body(self):
        hn = load()
        seen = []

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"{}"

        real = hn.urllib.request.urlopen
        self.addCleanup(setattr, hn.urllib.request, "urlopen", real)
        hn.urllib.request.urlopen = lambda req, timeout: (seen.append(req), Resp())[1]
        token = self.tmp / "token.json"
        token.write_text("{}")
        cfg = dict(self.cfg, token_file=token)
        hn.api(cfg, "POST", "/x", {"mode": "full"})
        hn.api(cfg, "POST", "/y")
        self.assertEqual((seen[0].get_method(), seen[0].data), ("POST", b'{"mode": "full"}'))
        self.assertEqual((seen[1].get_method(), seen[1].data), ("POST", b""))

    def test_api_retries_when_no_localhost_port_is_free(self):
        hn = load()
        real = hn.urllib.request.urlopen
        self.addCleanup(setattr, hn.urllib.request, "urlopen", real)
        token = self.tmp / "token.json"
        token.write_text("{}")
        cfg = dict(self.cfg, token_file=token)
        resp, calls = mock.MagicMock(), []
        resp.__enter__.return_value.read.return_value = b"{}"

        def urlopen(req, timeout):
            calls.append(1)
            if len(calls) < 3:
                raise hn.urllib.error.URLError(OSError(errno.EADDRNOTAVAIL, "full"))
            return resp

        hn.urllib.request.urlopen = urlopen
        self.assertEqual(hn.api(cfg, "GET", "/x", attempts=5, wait=0), {})
        self.assertEqual(len(calls), 3)


if __name__ == "__main__":
    unittest.main()
