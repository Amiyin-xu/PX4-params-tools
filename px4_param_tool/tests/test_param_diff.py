from __future__ import annotations

from pathlib import Path

from px4_param_tool.core.param_diff import build_param_diffs
from px4_param_tool.core.param_model import ParamAction, RawParam, load_param_meta
from px4_param_tool.core.params_file import read_params_file
from px4_param_tool.core.report_generator import render_diff_report

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "px4_param_tool" / "tests" / "fixtures" / "px4_sample.params"
PROFILE = ROOT / "px4_param_tool" / "profiles" / "px4_param_profile.json"


def test_build_update_diff() -> None:
    current = read_params_file(SAMPLE)
    target = read_params_file(SAMPLE)
    target.set_value("RTL_RETURN_ALT", "50.000000000000000000")
    metas = load_param_meta(PROFILE)

    diffs = build_param_diffs(current.params, target.params, metas, include_unchanged=False)
    rtl = next(diff for diff in diffs if diff.name == "RTL_RETURN_ALT")

    assert rtl.action == ParamAction.UPDATE
    assert rtl.name_cn == "返航高度"


def test_non_whitelist_is_skipped() -> None:
    metas = load_param_meta(PROFILE)
    current = {"UNKNOWN_PARAM": RawParam(1, 1, "UNKNOWN_PARAM", "1", 6)}
    target = {"UNKNOWN_PARAM": RawParam(1, 1, "UNKNOWN_PARAM", "2", 6)}

    diffs = build_param_diffs(current, target, metas)

    assert diffs[0].action == ParamAction.SKIP_NOT_IN_WHITELIST


def test_render_report() -> None:
    current = read_params_file(SAMPLE)
    target = read_params_file(SAMPLE)
    target.set_value("RTL_RETURN_ALT", "50.000000000000000000")
    metas = load_param_meta(PROFILE)
    diffs = build_param_diffs(current.params, target.params, metas, include_unchanged=False)

    report = render_diff_report(diffs, source_path=str(SAMPLE))

    assert "# PX4 参数差异报告" in report
    assert "RTL_RETURN_ALT" in report
    assert "返航高度" in report
