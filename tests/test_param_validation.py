from __future__ import annotations

from pathlib import Path

from px4_param_tool.core.param_model import load_param_meta
from px4_param_tool.core.param_validation import validate_value, values_equal

PROFILE = Path(__file__).resolve().parents[1] / "profiles" / "px4_param_profile.json"


def test_load_profile_metadata() -> None:
    metas = load_param_meta(PROFILE)

    assert metas["BAT1_N_CELLS"].name_cn == "电池串数"
    assert metas["RTL_RETURN_ALT"].group == "返航设置"
    assert metas["PWM_MAIN_FUNC1"].expert


def test_validate_range() -> None:
    metas = load_param_meta(PROFILE)

    assert validate_value("4", metas["BAT1_N_CELLS"], 6).ok
    assert not validate_value("20", metas["BAT1_N_CELLS"], 6).ok
    assert not validate_value("4.5", metas["BAT1_N_CELLS"], 6).ok


def test_float_values_equal_with_tolerance() -> None:
    assert values_equal("30.0000001", "30.0000002", 9)
    assert not values_equal("30.0", "31.0", 9)

