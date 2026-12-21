"""Tests for the read-only Hindsight audit scripts: they import and expose main."""

import importlib.util
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve().parent


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Audits(unittest.TestCase):
    def test_audits_import_and_expose_main(self):
        for name in ("date_audit", "duplicate_audit"):
            with self.subTest(name=name):
                self.assertTrue(callable(load(name).main))
