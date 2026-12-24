"""Tests for hindsight-gateway.py's pure helpers. Run with:
  /opt/homebrew/bin/python3.14 -I -m unittest discover -s <this folder> -p 'test_hindsight_gateway.py'
Nothing here reads the real API, the database or the Claude settings."""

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

    def test_the_two_kept_back_banks_are_excluded(self):
        self.assertEqual(
            set(self.cfg["excluded"]),
            {"coding-agent::yheng", "coding-agent::data-department-recruitment"},
        )

    def test_only_banks_with_waiting_facts_and_not_excluded_are_consolidated(self):
        waiting = {"a": 3, "coding-agent::yheng": 710, "b": 0, "c": 1}
        self.assertEqual(self.gw.allowed(waiting, self.cfg["excluded"]), {"a": 3, "c": 1})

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


if __name__ == "__main__":
    unittest.main()
