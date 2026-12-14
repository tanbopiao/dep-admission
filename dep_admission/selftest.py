# -*- coding: utf-8 -*-
"""dep-admission 内置自检：覆盖硬门槛、五问、分流与 CLI 报告。"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List

from .core import (
    HARD_GATE_DEFERRED,
    VERDICT_ABSORB,
    VERDICT_IGNORE,
    VERDICT_PROPOSAL,
    check_five_questions,
    classify_license,
    normalize_license,
    render_report,
    review,
)

REVIEW_DAY = date(2026, 12, 14)


def _manifest(**overrides: Any) -> Dict[str, Any]:
    base: Dict[str, Any] = {
        "dependency": "example-lib",
        "license": "MIT",
        "last_code_commit": "2026-11-30",
        "commit_kind": "code",
        "single_vendor_ratio": 0.4,
        "fork_plan": False,
        "vendor_route_checked": True,
        "protocol_support": "native",
        "five_questions": {
            "real_problem": {"answer": "pass", "note": "接入前有真实需求"},
            "verifiable_evidence": {"answer": "pass", "note": "本地实测可复现"},
            "mainline_alignment": {"answer": "pass",
                                   "mainlines": ["判据封装线"]},
            "architectural": {"level": "architectural",
                              "answer": "pass", "note": "治理结构层"},
            "cost_and_license": {"answer": "pass", "note": "周折算可承担"},
        },
    }
    base.update(overrides)
    return base


def _run(**overrides: Any) -> Dict[str, Any]:
    return review(_manifest(**overrides), review_date=REVIEW_DAY)


def case_all_pass_architectural() -> None:
    report = _run()
    assert report["verdict"] == VERDICT_PROPOSAL, report["reason"]
    assert report["exit_code"] == 0


def case_all_pass_surface() -> None:
    fq = _manifest()["five_questions"]
    fq["architectural"]["level"] = "surface"
    report = _run(five_questions=fq)
    assert report["verdict"] == VERDICT_ABSORB, report["reason"]


def case_no_license_rejected() -> None:
    report = _run(license="Unknown-Custom")
    assert report["verdict"] == HARD_GATE_DEFERRED
    assert not report["five_questions"]
    assert any(not g["passed"] and g["gate"] == "license"
               for g in report["hard_gates"])


def case_stale_maintenance_rejected() -> None:
    report = _run(last_code_commit="2025-01-01")
    assert report["verdict"] == HARD_GATE_DEFERRED
    assert any(g["gate"] == "maintenance" and not g["passed"]
               for g in report["hard_gates"])


def case_docs_only_commits_rejected() -> None:
    report = _run(commit_kind="docs")
    assert report["verdict"] == HARD_GATE_DEFERRED


def case_high_ratio_without_fork_rejected() -> None:
    report = _run(single_vendor_ratio=0.85, fork_plan=False)
    assert report["verdict"] == HARD_GATE_DEFERRED
    assert any(g["gate"] == "concentration" and not g["passed"]
               for g in report["hard_gates"])


def case_high_ratio_with_fork_passes() -> None:
    report = _run(single_vendor_ratio=0.85, fork_plan=True)
    assert report["verdict"] == VERDICT_PROPOSAL, report["reason"]


def case_vendor_route_unchecked() -> None:
    report = _run(vendor_route_checked=False)
    assert report["verdict"] == HARD_GATE_DEFERRED


def case_protocol_adaptation_within_limit() -> None:
    report = _run(protocol_support="adaptation", adaptation_days=1)
    assert report["verdict"] == VERDICT_PROPOSAL, report["reason"]


def case_protocol_adaptation_over_limit() -> None:
    report = _run(protocol_support="adaptation", adaptation_days=3)
    assert report["verdict"] == HARD_GATE_DEFERRED


def case_copyleft_requires_assessment() -> None:
    unassessed = _run(license="GPL-3.0")
    assert unassessed["verdict"] == HARD_GATE_DEFERRED
    assessed = _run(license="GPL-3.0", copyleft_assessed=True)
    assert assessed["verdict"] == VERDICT_PROPOSAL, assessed["reason"]


def case_question_fail_sinks() -> None:
    fq = _manifest()["five_questions"]
    fq["real_problem"]["answer"] = "fail"
    report = _run(five_questions=fq)
    assert report["verdict"] == VERDICT_IGNORE, report["reason"]


def case_empty_mainlines_sinks() -> None:
    fq = _manifest()["five_questions"]
    fq["mainline_alignment"]["mainlines"] = []
    questions = check_five_questions(_manifest(five_questions=fq))
    alignment = questions[2]
    assert alignment["answer"] == "fail", alignment
    report = _run(five_questions=fq)
    assert report["verdict"] == VERDICT_IGNORE, report["reason"]


def case_doubt_defers() -> None:
    fq = _manifest()["five_questions"]
    fq["cost_and_license"]["answer"] = "doubt"
    report = _run(five_questions=fq)
    assert report["verdict"] == HARD_GATE_DEFERRED, report["reason"]


def case_architectural_unclear_defers() -> None:
    fq = _manifest()["five_questions"]
    fq["architectural"]["level"] = "unclear"
    report = _run(five_questions=fq)
    assert report["verdict"] == HARD_GATE_DEFERRED, report["reason"]


def case_license_classification() -> None:
    assert classify_license("Apache-2.0")["category"] == "permissive"
    assert classify_license("mpl-2.0")["category"] == "isolation"
    assert classify_license("AGPLV3")["category"] == "copyleft"
    assert classify_license("")["category"] == "none"
    assert normalize_license("apache 2.0") == "apache-2.0"


def case_report_rendering() -> None:
    text = render_report(_run())
    assert "提案候选" in text and "✓" in text


def all_cases() -> List[str]:
    return [name for name in sorted(globals())
            if name.startswith("case_")]


def run_selftest(verbose: bool = False) -> int:
    cases = all_cases()
    failed: List[str] = []
    for name in cases:
        try:
            globals()[name]()
            if verbose:
                print("  ok  %s" % name)
        except AssertionError as exc:
            failed.append("%s: %s" % (name, exc))
    if verbose:
        print("selftest: %d/%d 通过" % (len(cases) - len(failed), len(cases)))
        for line in failed:
            print("  FAIL " + line)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(run_selftest(verbose=True))
