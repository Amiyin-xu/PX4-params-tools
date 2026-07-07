from __future__ import annotations

from pathlib import Path

from px4_param_tool.core.param_enum import format_value_label, load_enum_map, render_value_help
from px4_param_tool.core.param_model import load_param_meta
from px4_param_tool.core.param_validation import validate_value

ROOT = Path(__file__).resolve().parents[2]
ENUM_MAP = ROOT / "px4_param_tool" / "profiles" / "px4_enum_map.json"
PROFILE = ROOT / "px4_param_tool" / "profiles" / "px4_param_profile.json"


def test_load_enum_map_and_format_enum_value() -> None:
    enum_map = load_enum_map(ENUM_MAP)

    assert enum_map["COM_RC_IN_MODE"].value_kind == "enum"
    assert format_value_label("COM_RC_IN_MODE", "1", enum_map) == "1 - 仅 MAVLink 手柄 / MAVLink only"


def test_format_unknown_enum_value() -> None:
    enum_map = load_enum_map(ENUM_MAP)

    assert format_value_label("COM_RC_IN_MODE", "99", enum_map) == "99 - 未知值"


def test_format_bitmask_value() -> None:
    enum_map = load_enum_map(ENUM_MAP)

    assert format_value_label("SDLOG_PROFILE", "17", enum_map) == "17 - 默认日志集 + 高频日志"


def test_render_value_help() -> None:
    enum_map = load_enum_map(ENUM_MAP)
    help_text = render_value_help("COM_RC_IN_MODE", enum_map)

    assert "0：仅 RC 遥控器" in help_text
    assert "1：仅 MAVLink 手柄" in help_text


def test_enum_and_bitmask_validate_as_int() -> None:
    metas = load_param_meta(PROFILE)

    assert validate_value("1", metas["COM_RC_IN_MODE"], 6).ok
    assert not validate_value("1.5", metas["COM_RC_IN_MODE"], 6).ok
    assert validate_value("17", metas["SDLOG_PROFILE"], 6).ok
