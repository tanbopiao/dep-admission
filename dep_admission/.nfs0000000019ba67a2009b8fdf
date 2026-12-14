# -*- coding: utf-8 -*-
"""dep_admission.core — 开源依赖准入评审算子（输入侧供应链闸门）。

依据白皮书《开源 Agent 依赖准入评审表 · 五问量尺版》：
https://www.huodouai.com/whitepaper/dependency-admission-checklist-20261128.html

流程：五道硬门槛（一票否决）→ 五问量尺（三档答）→ 三档分流（提案候选 /
吸收归档 / 忽略）；硬门槛不过或有存疑一律「暂缓接入」。

边界：不联网抓取数据，许可证与活跃度均以声明方清单字段为准，工具只做
规则判定与留痕；不替代决策者定版。凭据、证件号、密钥不入评审档案。
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

HARD_GATE_DEFERRED = "deferred"
VERDICT_PROPOSAL = "proposal_candidate"
VERDICT_ABSORB = "absorb_archive"
VERDICT_IGNORE = "ignore"

GATE_LABELS = {
    "license": "许可证兼容",
    "maintenance": "维护活跃",
    "concentration": "贡献集中度",
    "vendor_route": "维护方商业路线",
    "protocol": "协议支持度",
}

QUESTION_KEYS = ("real_problem", "verifiable_evidence", "mainline_alignment",
                 "architectural", "cost_and_license")

PERMISSIVE = {
    "mit", "apache-2.0", "apache", "bsd", "bsd-2-clause", "bsd-3-clause",
    "isc", "unlicense", "0bsd", "zlib", "cc0-1.0", "cc0",
}
ISOLATION = {
    "lgpl", "lgpl-2.0", "lgpl-2.1", "lgpl-3.0", "mpl", "mpl-1.1",
    "mpl-2.0", "epl", "epl-1.0", "epl-2.0", "cddl",
}
COPYLEFT = {
    "gpl", "gpl-2.0", "gpl-3.0", "agpl", "agpl-3.0", "sspl", "commons-clause",
}
NO_LICENSE = {"none", "unlicensed", "no-license", "unknown", ""}

MAINTENANCE_WINDOW_DAYS = 183  # 近 6 个月
CONCENTRATION_THRESHOLD = 0.70  # 单一厂商占比阈值
PROTOCOL_ADAPTATION_DAY_LIMIT = 1  # 适配成本上限（天）

ANSWER_PASS, ANSWER_DOUBT, ANSWER_FAIL = "pass", "doubt", "fail"
ARCH_LEVELS = ("architectural", "surface", "unclear")

EXIT_PASS, EXIT_DEFERRED, EXIT_IGNORE = 0, 1, 2


def normalize_license(raw: str) -> str:
    """归一许可证标识：小写、去空格、常见别名收敛。"""
    text = (raw or "").strip().lower().replace(" ", "-")
    aliases = {
        "apache2.0": "apache-2.0", "apache2": "apache-2.0",
        "gplv3": "gpl-3.0", "gplv2": "gpl-2.0",
        "agplv3": "agpl-3.0", "lgplv3": "lgpl-3.0",
        "mpl2.0": "mpl-2.0", "the-unlicense": "unlicense",
    }
    return aliases.get(text, text)


def classify_license(raw: str) -> Dict[str, str]:
    """许可证归类：permissive / isolation / copyleft / none / unrecognized。"""
    lic = normalize_license(raw)
    if lic in NO_LICENSE:
        return {"license": lic, "category": "none",
                "guidance": "无许可证默认禁入。"}
    if lic in PERMISSIVE:
        return {"license": lic, "category": "permissive",
                "guidance": "MIT / Apache-2.0 / BSD 类，可直接用。"}
    if lic in ISOLATION:
        return {"license": lic, "category": "isolation",
                "guidance": "LGPL / MPL 类，走隔离调用。"}
    if lic in COPYLEFT:
        return {"license": lic, "category": "copyleft",
                "guidance": "GPL / AGPL 类，先评估传染性再定。"}
    if "-" in lic and lic.split("-")[0] in ("gpl", "lgpl", "agpl"):
        return {"license": lic, "category": "copyleft",
                "guidance": "GPL 族变体，先评估传染性再定。"}
    return {"license": lic, "category": "unrecognized",
            "guidance": "未识别许可证，按禁入处理并人工确认。"}


def _as_date(value: Any) -> Optional[date]:
    if isinstance(value, date):
        return value
    if isinstance(value, str) and re.match(r"^\d{4}-\d{2}-\d{2}$", value.strip()):
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            return None
    return None


def check_license_gate(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """硬门槛一：许可证兼容。copyleft 须已做传染性评估才算过。"""
    info = classify_license(manifest.get("license", ""))
    category = info["category"]
    if category == "permissive":
        return {"gate": "license", "passed": True, "detail": info["guidance"],
                "license": info["license"], "category": category}
    if category == "isolation":
        return {"gate": "license", "passed": True,
                "detail": info["guidance"] + "（须保持隔离调用边界）",
                "license": info["license"], "category": category}
    if category == "copyleft":
        assessed = bool(manifest.get("copyleft_assessed"))
        return {"gate": "license", "passed": assessed,
                "detail": info["guidance"] + ("传染性评估已完成。"
                          if assessed else "传染性评估缺失，暂缓。"),
                "license": info["license"], "category": category}
    return {"gate": "license", "passed": False, "detail": info["guidance"],
            "license": info["license"], "category": category}


def check_maintenance_gate(manifest: Dict[str, Any],
                           review_date: Optional[date] = None) -> Dict[str, Any]:
    """硬门槛二：近 6 个月有实质代码提交；仅文档、CI 机器人提交不算。"""
    review = review_date or date.today()
    last = _as_date(manifest.get("last_code_commit"))
    if last is None:
        return {"gate": "maintenance", "passed": False,
                "detail": "缺少最近代码提交日期（YYYY-MM-DD），无法核验。"}
    if str(manifest.get("commit_kind", "code")).strip().lower() not in ("code", "代码"):
        return {"gate": "maintenance", "passed": False,
                "detail": "近期提交仅文档或 CI 机器人，不算实质维护。"}
    window = timedelta(days=MAINTENANCE_WINDOW_DAYS)
    if review - last > window:
        return {"gate": "maintenance", "passed": False,
                "detail": "最近代码提交 %s 距评审日 %s 超过 6 个月。"
                          % (last.isoformat(), review.isoformat())}
    return {"gate": "maintenance", "passed": True,
            "detail": "最近代码提交 %s，在 6 个月窗口内。"
                      % last.isoformat()}


def check_concentration_gate(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """硬门槛三：单一厂商占比 ≥0.70 必须有分叉预案。"""
    ratio = manifest.get("single_vendor_ratio")
    if not isinstance(ratio, (int, float)) or isinstance(ratio, bool) \
            or not 0.0 <= float(ratio) <= 1.0:
        return {"gate": "concentration", "passed": False,
                "detail": "单一厂商占比缺失或不在 [0,1]，无法核验。"}
    ratio = float(ratio)
    if ratio < CONCENTRATION_THRESHOLD:
        return {"gate": "concentration", "passed": True,
                "detail": "单一厂商占比 %.0f%%，低于 %.0f%% 阈值。"
                          % (ratio * 100, CONCENTRATION_THRESHOLD * 100)}
    if manifest.get("fork_plan"):
        return {"gate": "concentration", "passed": True,
                "detail": "占比 %.0f%% 偏高，但已有分叉预案。"
                          % (ratio * 100)}
    return {"gate": "concentration", "passed": False,
            "detail": "占比 %.0f%% 超阈值且无分叉预案。"
                      % (ratio * 100)}


def check_vendor_route_gate(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """硬门槛四：强厂商控制的项目须先备好分叉或替代方案。"""
    if not manifest.get("vendor_route_checked"):
        return {"gate": "vendor_route", "passed": False,
                "detail": "维护方商业路线未核查。"}
    return {"gate": "vendor_route", "passed": True,
            "detail": "维护方商业路线已核查并备有预案。"}


def check_protocol_gate(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """硬门槛五：MCP / A2A 原生支持，或适配成本在一天工作量以内。"""
    support = str(manifest.get("protocol_support", "")).strip().lower()
    if support in ("native", "原生"):
        return {"gate": "protocol", "passed": True,
                "detail": "对 MCP / A2A 有原生支持。"}
    days = manifest.get("adaptation_days")
    if isinstance(days, (int, float)) and not isinstance(days, bool) \
            and 0 <= float(days) <= PROTOCOL_ADAPTATION_DAY_LIMIT:
        return {"gate": "protocol", "passed": True,
                "detail": "适配成本 %s 天，在上限以内。" % days}
    return {"gate": "protocol", "passed": False,
            "detail": "无原生支持且适配成本超过一天或未声明。"}


def check_hard_gates(manifest: Dict[str, Any],
                     review_date: Optional[date] = None) -> List[Dict[str, Any]]:
    """按白皮书顺序跑五道硬门槛。"""
    return [
        check_license_gate(manifest),
        check_maintenance_gate(manifest, review_date),
        check_concentration_gate(manifest),
        check_vendor_route_gate(manifest),
        check_protocol_gate(manifest),
    ]


def _norm_answer(value: Any) -> str:
    text = str(value or "").strip().lower()
    return {ANSWER_PASS: ANSWER_PASS, "过": ANSWER_PASS,
            ANSWER_DOUBT: ANSWER_DOUBT, "存疑": ANSWER_DOUBT,
            ANSWER_FAIL: ANSWER_FAIL, "不过": ANSWER_FAIL}.get(text, ANSWER_DOUBT)


def check_five_questions(manifest: Dict[str, Any]) -> List[Dict[str, Any]]:
    """五问量尺：每问三档（过 / 存疑 / 不过），逐问给判定与理由。"""
    raw = manifest.get("five_questions") or {}
    results: List[Dict[str, Any]] = []
    for key in QUESTION_KEYS:
        item = raw.get(key)
        if isinstance(item, dict):
            answer = _norm_answer(item.get("answer"))
            note = str(item.get("note", "")).strip()
            mainlines = item.get("mainlines") or []
        else:
            answer = _norm_answer(item)
            note, mainlines = "", []
        entry = {"question": key, "answer": answer, "note": note}
        if key == "mainline_alignment":
            entry["mainlines"] = [str(m) for m in mainlines if str(m).strip()]
            if answer == ANSWER_PASS and not entry["mainlines"]:
                entry["answer"] = ANSWER_FAIL
                entry["note"] = (entry["note"] + " " if entry["note"] else "") \
                    + "对位主线为空，按不过处理。"
        if key == "architectural":
            level = str(item.get("level") if isinstance(item, dict) else item
                        or "unclear").strip().lower()
            if level not in ARCH_LEVELS:
                level = "unclear"
            entry["level"] = level
            if level == "unclear":
                entry["answer"] = ANSWER_DOUBT
        results.append(entry)
    return results


def triage(gates: List[Dict[str, Any]],
           questions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """三档分流：硬门槛不过 → 暂缓；任一不过或主线全空 → 忽略；
    有存疑 → 暂缓；全过按第四问给提案候选（架构级）或吸收归档（表层）。"""
    failed_gates = [g["gate"] for g in gates if not g["passed"]]
    if failed_gates:
        return {"verdict": HARD_GATE_DEFERRED,
                "reason": "硬门槛不过：" + "、".join(
                    GATE_LABELS[g] for g in failed_gates) + "，一票否决。",
                "failed_gates": failed_gates}
    failed_q = [q["question"] for q in questions if q["answer"] == ANSWER_FAIL]
    if failed_q:
        return {"verdict": VERDICT_IGNORE,
                "reason": "五问任一不过（%s），热闹沉底。"
                          % "、".join(failed_q),
                "failed_questions": failed_q}
    doubtful = [q["question"] for q in questions if q["answer"] == ANSWER_DOUBT]
    if doubtful:
        return {"verdict": HARD_GATE_DEFERRED,
                "reason": "五问存在存疑（%s），暂缓待补证。"
                          % "、".join(doubtful),
                "doubtful_questions": doubtful}
    level = next(q["level"] for q in questions if q["question"] == "architectural")
    if level == "architectural":
        return {"verdict": VERDICT_PROPOSAL,
                "reason": "五问全过且为架构级，提交决策者定版走共建提案。"}
    return {"verdict": VERDICT_ABSORB,
            "reason": "五问全过且为表层，轻量化吸收完善自身体系。"}


def review(manifest: Dict[str, Any],
           review_date: Optional[date] = None) -> Dict[str, Any]:
    """完整评审：硬门槛 → 五问 → 分流，输出可留痕 JSON 报告。"""
    gates = check_hard_gates(manifest, review_date)
    questions: List[Dict[str, Any]] = []
    triage_result: Dict[str, Any] = {"verdict": HARD_GATE_DEFERRED,
                                     "reason": "硬门槛未全过，不进五问。"}
    if all(g["passed"] for g in gates):
        questions = check_five_questions(manifest)
        triage_result = triage(gates, questions)
    verdict = triage_result["verdict"]
    return {
        "dependency": str(manifest.get("dependency", "")).strip(),
        "review_date": (review_date or date.today()).isoformat(),
        "hard_gates": gates,
        "five_questions": questions,
        "verdict": verdict,
        "verdict_label": {"proposal_candidate": "提案候选",
                          "absorb_archive": "吸收归档",
                          "ignore": "忽略",
                          "deferred": "暂缓接入"}[verdict],
        "reason": triage_result["reason"],
        "exit_code": {VERDICT_PROPOSAL: EXIT_PASS,
                      VERDICT_ABSORB: EXIT_PASS,
                      HARD_GATE_DEFERRED: EXIT_DEFERRED,
                      VERDICT_IGNORE: EXIT_IGNORE}[verdict],
    }


def render_report(report: Dict[str, Any]) -> str:
    """人读版评审报告（留痕用，不含任何敏感字段）。"""
    lines = ["依赖准入评审：%s（%s）" % (report["dependency"] or "未命名",
                                      report["review_date"])]
    for gate in report["hard_gates"]:
        mark = "✓" if gate["passed"] else "✗"
        lines.append("  [%s] %s： %s" % (mark, GATE_LABELS[gate["gate"]],
                                         gate["detail"]))
    if report["five_questions"]:
        for q in report["five_questions"]:
            extra = q.get("level") or ""
            lines.append("  五问·%s： %s %s %s"
                         % (q["question"], q["answer"], extra, q["note"]))
    lines.append("判定：%s — %s" % (report["verdict_label"], report["reason"]))
    return "\n".join(lines)


def load_manifest(path: str) -> Dict[str, Any]:
    """读取依赖声明清单 JSON（UTF-8）。"""
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("清单必须是 JSON 对象")
    return data
