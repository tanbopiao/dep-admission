# -*- coding: utf-8 -*-
"""dep_admission.tests — unittest 套件，覆盖 selftest 全部用例并补充 CLI。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from dep_admission import (  # noqa: E402
    HARD_GATE_DEFERRED,
    VERDICT_ABSORB,
    VERDICT_IGNORE,
    VERDICT_PROPOSAL,
    review,
)
import dep_admission  # noqa: E402
from dep_admission import selftest as st  # noqa: E402


class TriageTest(unittest.TestCase):
    REVIEW_DAY = date(2026, 12, 14)

    def _run(self, **overrides):
        return review(st._manifest(**overrides), review_date=self.REVIEW_DAY)

    def test_all_pass_architectural(self):
        self.assertEqual(self._run()["verdict"], VERDICT_PROPOSAL)

    def test_all_pass_surface(self):
        fq = st._manifest()["five_questions"]
        fq["architectural"]["level"] = "surface"
        self.assertEqual(self._run(five_questions=fq)["verdict"],
                         VERDICT_ABSORB)

    def test_no_license_deferred(self):
        report = self._run(license="Proprietary-XYZ")
        self.assertEqual(report["verdict"], HARD_GATE_DEFERRED)
        self.assertEqual(report["five_questions"], [])

    def test_stale_maintenance_deferred(self):
        report = self._run(last_code_commit="2025-01-01")
        self.assertEqual(report["verdict"], HARD_GATE_DEFERRED)

    def test_docs_only_deferred(self):
        self.assertEqual(self._run(commit_kind="docs")["verdict"],
                         HARD_GATE_DEFERRED)

    def test_high_ratio_without_fork_deferred(self):
        report = self._run(single_vendor_ratio=0.9)
        self.assertEqual(report["verdict"], HARD_GATE_DEFERRED)

    def test_high_ratio_with_fork_passes(self):
        self.assertEqual(self._run(single_vendor_ratio=0.9,
                                   fork_plan=True)["verdict"],
                         VERDICT_PROPOSAL)

    def test_vendor_route_deferred(self):
        self.assertEqual(self._run(vendor_route_checked=False)["verdict"],
                         HARD_GATE_DEFERRED)

    def test_protocol_days_boundary(self):
        self.assertEqual(self._run(protocol_support="adaptation",
                                   adaptation_days=1)["verdict"],
                         VERDICT_PROPOSAL)
        self.assertEqual(self._run(protocol_support="adaptation",
                                   adaptation_days=2)["verdict"],
                         HARD_GATE_DEFERRED)

    def test_copyleft_assessment_required(self):
        self.assertEqual(self._run(license="GPL-3.0")["verdict"],
                         HARD_GATE_DEFERRED)
        self.assertEqual(self._run(license="GPL-3.0",
                                   copyleft_assessed=True)["verdict"],
                         VERDICT_PROPOSAL)

    def test_question_fail_ignores(self):
        fq = st._manifest()["five_questions"]
        fq["verifiable_evidence"]["answer"] = "fail"
        self.assertEqual(self._run(five_questions=fq)["verdict"],
                         VERDICT_IGNORE)

    def test_empty_mainlines_ignores(self):
        fq = st._manifest()["five_questions"]
        fq["mainline_alignment"]["mainlines"] = []
        self.assertEqual(self._run(five_questions=fq)["verdict"],
                         VERDICT_IGNORE)

    def test_doubt_defers(self):
        fq = st._manifest()["five_questions"]
        fq["real_problem"]["answer"] = "doubt"
        self.assertEqual(self._run(five_questions=fq)["verdict"],
                         HARD_GATE_DEFERRED)

    def test_arch_unclear_defers(self):
        fq = st._manifest()["five_questions"]
        fq["architectural"]["level"] = "unclear"
        self.assertEqual(self._run(five_questions=fq)["verdict"],
                         HARD_GATE_DEFERRED)

    def test_exit_codes(self):
        self.assertEqual(self._run()["exit_code"], 0)
        self.assertEqual(self._run(commit_kind="docs")["exit_code"], 1)
        fq = st._manifest()["five_questions"]
        fq["real_problem"]["answer"] = "fail"
        self.assertEqual(self._run(five_questions=fq)["exit_code"], 2)


class SelftestParityTest(unittest.TestCase):
    def test_builtin_selftest_green(self):
        self.assertEqual(st.run_selftest(verbose=False), 0)
        self.assertGreaterEqual(len(st.all_cases()), 15)


class CliTest(unittest.TestCase):
    ROOT = os.path.dirname(os.path.dirname(
        os.path.abspath(dep_admission.__file__)))

    def _write(self, payload):
        handle = tempfile.NamedTemporaryFile("w", suffix=".json",
                                             delete=False,
                                             encoding="utf-8")
        json.dump(payload, handle, ensure_ascii=False)
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_check_json_output(self):
        path = self._write(st._manifest())
        proc = subprocess.run(
            [sys.executable, "-m", "dep_admission", "check", path, "--json"],
            capture_output=True, text=True,
            cwd=self.ROOT)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["verdict"], VERDICT_PROPOSAL)

    def test_check_deferred_exit_code(self):
        path = self._write(st._manifest(license="None"))
        proc = subprocess.run(
            [sys.executable, "-m", "dep_admission", "check", path],
            capture_output=True, text=True,
            cwd=self.ROOT)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("暂缓", proc.stdout)

    def test_license_subcommand(self):
        proc = subprocess.run(
            [sys.executable, "-m", "dep_admission", "license", "LGPL-3.0"],
            capture_output=True, text=True,
            cwd=self.ROOT)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["category"], "isolation")


if __name__ == "__main__":
    unittest.main()
