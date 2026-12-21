"""Tests for hsdb.py: the child interpreter runs isolated, so the caller's cwd cannot
shadow a stdlib module."""

from __future__ import annotations

import json
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hsdb  # noqa: E402


class ChildIsolationTest(unittest.TestCase):
    def test_child_gets_dash_I_and_the_query(self):
        calls = []

        def fake(cmd, **kw):
            calls.append((cmd, kw))
            out = {"lsof": "4321\n", "ps": "HINDSIGHT_API_DATABASE_URL=postgres://x\n"}.get(
                cmd[0], json.dumps([{"a": 1}])
            )
            return types.SimpleNamespace(stdout=out, stderr="", returncode=0)

        with mock.patch.object(hsdb.subprocess, "run", fake):
            self.assertEqual(hsdb.db("select 1"), [{"a": 1}])

        cmd, kw = calls[-1]
        self.assertEqual(cmd[:3], [hsdb.PY, "-I", "-W"])
        self.assertEqual(kw["env"]["SQL"], "select 1")
        self.assertEqual(kw["env"]["HINDSIGHT_API_DATABASE_URL"], "postgres://x")


if __name__ == "__main__":
    unittest.main()
