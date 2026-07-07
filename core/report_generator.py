from __future__ import annotations

from collections import Counter
from pathlib import Path

from px4_param_tool.core.param_model import ParamDiff


def render_diff_report(diffs: list[ParamDiff], *, source_path: str = "") -> str:
    action_counts = Counter(diff.action.value for diff in diffs)
    lines = [
        "# PX4 参数差异报告",
        "",
    ]
    if source_path:
        lines.append(f"- 参数文件：{source_path}")
    lines.extend(
        [
            f"- 差异总数：{len(diffs)}",
            f"- 待修改：{action_counts.get('UPDATE', 0)}",
            f"- 校验失败：{action_counts.get('VALIDATION_FAILED', 0)}",
            f"- 跳过：{action_counts.get('SKIP_NOT_IN_WHITELIST', 0) + action_counts.get('SKIP_DANGEROUS', 0)}",
            "",
            "## 明细",
            "",
            "| 中文名 | 参数名 | 当前值 | 目标值 | 风险 | 状态 | 说明 |",
            "|---|---|---:|---:|---|---|---|",
        ]
    )

    for diff in diffs:
        lines.append(
            f"| {diff.name_cn} | `{diff.name}` | {diff.current_value} | {diff.target_value} | {diff.risk_level} | {diff.action.value} | {diff.message} |"
        )

    return "\n".join(lines) + "\n"


def write_diff_report(diffs: list[ParamDiff], path: str | Path, *, source_path: str = "") -> None:
    Path(path).write_text(render_diff_report(diffs, source_path=source_path), encoding="utf-8")

