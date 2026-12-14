# dep-admission

> 开源依赖准入评审算子：把《开源 Agent 依赖准入评审表 · 五问量尺版》做成可执行、可留痕的输入侧供应链闸门。
>
> 白皮书：https://www.huodouai.com/whitepaper/dependency-admission-checklist-20261128.html

每个外部依赖、插件或来稿接入前过一遍：先过五道硬门槛（一票否决），再答五问量尺（过 / 存疑 / 不过），最后落三档分流。

## 判定规则

1. **五道硬门槛**（任一不过 → 暂缓接入，不进五问）：
   - 许可证兼容：MIT / Apache-2.0 / BSD 直接用；LGPL、MPL 走隔离调用；GPL、AGPL 须先完成传染性评估；无许可证禁入。
   - 维护活跃：近 6 个月有实质代码提交（仅文档、CI 机器人提交不算）。
   - 贡献集中度：单一厂商占比 ≥ 70% 必须有分叉预案。
   - 维护方商业路线已核查。
   - 协议支持度：MCP / A2A 原生支持，或适配成本 ≤ 1 天。
2. **五问量尺**：真问题 / 证据可验证 / 对位主线 / 架构级还是表层 / 成本与许可。任一不过或对位主线为空 → 忽略（沉底）；有存疑 → 暂缓。
3. **三档分流**：五问全过且架构级 → 提案候选（提交决策者定版）；五问全过且表层 → 吸收归档。

## 安装与使用

```bash
pip install dep-admission

# 评审一份依赖声明清单（退出码：0 放行 / 1 暂缓 / 2 忽略，可接 CI）
dep-admission check manifest.json
dep-admission check manifest.json --json   # 机器可读报告

# 查询许可证归类口径
dep-admission license lgpl-3.0

# 内置自检
dep-admission selftest
```

清单示例（`manifest.json`）：

```json
{
  "dependency": "example-lib",
  "license": "MIT",
  "last_code_commit": "2026-11-30",
  "commit_kind": "code",
  "single_vendor_ratio": 0.4,
  "fork_plan": false,
  "vendor_route_checked": true,
  "protocol_support": "native",
  "five_questions": {
    "real_problem": {"answer": "pass", "note": "接入前有真实需求"},
    "verifiable_evidence": {"answer": "pass", "note": "本地实测可复现"},
    "mainline_alignment": {"answer": "pass", "mainlines": ["判据封装线"]},
    "architectural": {"level": "architectural", "answer": "pass"},
    "cost_and_license": {"answer": "pass", "note": "周折算可承担"}
  }
}
```

Python API：

```python
from dep_admission import review

report = review(manifest_dict)
print(report["verdict"], report["reason"], report["exit_code"])
```

## 边界声明（诚实边界，随版声明）

- **不联网核实事实**：许可证归类、活跃度、占比等均以声明方提供的清单字段为准，工具只做规则判定与留痕，不替你核实声明真伪。
- **不替代决策者**：提案候选仍须提交定版，工具只给分流档位与理由。
- **红线**：凭据、证件号、密钥类信息不入评审档案；外部工具接入前先过网关、沙箱、动作校验三道防线；开源 ≠ 可信。

## 与 criterion-kit 的关系

[criterion-kit](https://github.com/tanbopiao/criterion-kit) 管输出侧（交付物 vs 验收判据的机械核验）；dep-admission 管输入侧（外部依赖接入前的准入闸门）。两者组成进出双闸，互补不重叠。

## License

Apache-2.0
