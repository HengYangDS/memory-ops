"""Tests for hindsight-gateway.py's pure helpers. Run with:
  /opt/homebrew/bin/python3.14 -I -m unittest discover -s hindsight -p 'test_hindsight_gateway.py'
Nothing here reads the real API, the database or the Claude settings."""

import ast
import asyncio
import errno
import importlib.util
import json
import pathlib
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent


def load():
    spec = importlib.util.spec_from_file_location(
        "hindsight_gateway", HERE / "hindsight-gateway.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Gateway(unittest.TestCase):
    def setUp(self):
        self.gw = load()
        self.cfg = self.gw.load(str(HERE / "hindsight-gateway.toml"))

    def test_no_bank_is_excluded(self):
        self.assertEqual(self.cfg["excluded"], [])

    def test_only_banks_with_waiting_facts_are_consolidated(self):
        waiting = {"a": 3, "coding-agent::yheng": 710, "b": 0, "c": 1}
        self.assertEqual(
            self.gw.allowed(waiting, self.cfg["excluded"]),
            {"a": 3, "coding-agent::yheng": 710, "c": 1},
        )

    def test_the_cost_at_list_price_matches_the_12_24_clearance(self):
        self.assertAlmostEqual(
            self.gw.yuan({"in": 12637050, "out": 1089746}, self.cfg), 13.02, places=2
        )

    def test_stops_at_once_on_401_or_403_and_after_three_failures_in_a_row(self):
        self.assertEqual(self.gw.stop_on_failure("401", 1), "status 401")
        self.assertEqual(self.gw.stop_on_failure("403", 1), "status 403")
        self.assertEqual(self.gw.stop_on_failure("500", 2), "")
        self.assertEqual(self.gw.stop_on_failure("500", 3), "three failures in a row")
        self.assertEqual(self.gw.stop_on_failure(None, 3), "three failures in a row")

    def test_the_state_file_is_replaced_whole(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        cfg = dict(self.cfg, state=tmp / "sub" / "state.json")
        self.gw.write_state(cfg, status="running", started=1)
        self.gw.write_state(cfg, status="ok", started=1, finished=2)
        self.assertEqual(json.loads(cfg["state"].read_text())["status"], "ok")
        self.assertFalse((tmp / "sub" / "state.json.tmp").exists())

    def test_both_scripts_parse_on_the_gateway_interpreter(self):
        # The gateway job runs under hindsight-embed's Python 3.13 and loads hindsight-night.py;
        # 3.14-only syntax there fails the whole nightly run (2026-12-25 00:30, line 195).
        for name in ("hindsight-gateway.py", "hindsight-night.py"):
            ast.parse((HERE / name).read_text(), feature_version=(3, 13))

    def test_a_full_port_pool_is_retried_and_other_errors_are_not(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        cfg = dict(self.cfg, log=tmp / "log")
        tries = []

        def flaky():
            tries.append(1)
            if len(tries) < 3:
                raise OSError(errno.EADDRNOTAVAIL, "Can't assign requested address")
            return "ok"

        self.assertEqual(self.gw.retry_ports(flaky, cfg, "x", attempts=5, wait=0), "ok")
        self.assertEqual(len(tries), 3)
        self.assertEqual(cfg["log"].read_text().count("retry"), 2)
        with self.assertRaises(OSError) as refused:
            self.gw.retry_ports(
                lambda: (_ for _ in ()).throw(OSError(errno.ECONNREFUSED, "refused")),
                cfg,
                "x",
                wait=0,
            )
        self.assertEqual(refused.exception.errno, errno.ECONNREFUSED)
        with self.assertRaises(OSError):
            self.gw.retry_ports(
                lambda: (_ for _ in ()).throw(OSError(errno.EADDRNOTAVAIL, "full")),
                cfg,
                "x",
                attempts=2,
                wait=0,
            )

    def test_the_api_key_helper_output_is_stripped(self):
        self.assertEqual(self.gw.api_key("printf 'sk-test\\n'"), "sk-test")

    def test_the_async_retry_waits_for_a_free_port(self):
        tmp = pathlib.Path(tempfile.mkdtemp())
        cfg = dict(self.cfg, log=tmp / "log")
        calls = []

        async def flaky():
            calls.append(1)
            if len(calls) == 1:
                raise OSError(errno.EADDRNOTAVAIL, "Can't assign requested address")
            return 7

        got = asyncio.run(self.gw.retry_ports_async(flaky, cfg, "x", attempts=3, wait=0))
        self.assertEqual((got, len(calls)), (7, 2))


if __name__ == "__main__":
    unittest.main()
