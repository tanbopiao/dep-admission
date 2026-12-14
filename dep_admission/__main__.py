# -*- coding: utf-8 -*-
"""dep-admission 命令行入口。

用法：
  dep-admission check <manifest.json> [--json]
  dep-admission license <SPDX 标识>
  dep-admission selftest

退出码：0 放行（提案候选/吸收归档）；1 暂缓接入；2 忽略（沉底）。
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .core import classify_license, load_manifest, render_report, review
from .selftest import run_selftest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="dep-admission",
        description="开源依赖准入评审算子：五道硬门槛 → 五问量尺 → 三档分流",
    )
    parser.add_argument("--version", action="version",
                        version="dep-admission %s" % __version__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="评审一份依赖声明清单")
    p_check.add_argument("manifest", help="依赖声明清单 JSON 路径")
    p_check.add_argument("--json", action="store_true",
                         help="输出机器可读 JSON 报告")

    p_lic = sub.add_parser("license", help="查询许可证归类与口径")
    p_lic.add_argument("spdx", help="许可证标识，如 mit / lgpl-3.0")

    sub.add_parser("selftest", help="运行内置自检")

    args = parser.parse_args(argv)

    if args.command == "check":
        try:
            manifest = load_manifest(args.manifest)
        except (OSError, ValueError) as exc:
            print("清单读取失败：%s" % exc, file=sys.stderr)
            return 1
        report = review(manifest)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(render_report(report))
        return report["exit_code"]

    if args.command == "license":
        info = classify_license(args.spdx)
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0

    if args.command == "selftest":
        return run_selftest(verbose=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
