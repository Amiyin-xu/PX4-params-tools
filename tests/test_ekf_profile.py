from __future__ import annotations

from pathlib import Path

from px4_param_tool.core.param_enum import format_value_label, load_enum_map, render_value_help
from px4_param_tool.core.param_model import load_param_meta

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "px4_param_tool" / "profiles" / "px4_param_profile.json"
ENUM_MAP = ROOT / "px4_param_tool" / "profiles" / "px4_enum_map.json"


def test_ekf_sensor_fusion_params_added() -> None:
    metas = load_param_meta(PROFILE)

    assert metas["EKF2_GPS_CTRL"].group == "专家：EKF / 传感器融合"
    assert metas["EKF2_GPS_CTRL"].value_type == "bitmask"
    assert metas["EKF2_GPS_CTRL"].expert
    assert metas["EKF2_EV_CTRL"].value_type == "bitmask"
    assert metas["EKF2_HGT_REF"].value_type == "enum"
    assert metas["EKF2_MAG_TYPE"].value_type == "enum"


def test_ekf_gps_ctrl_bitmask_label() -> None:
    enum_map = load_enum_map(ENUM_MAP)

    assert format_value_label("EKF2_GPS_CTRL", "7", enum_map) == "7 - 经纬度 + 高度 + 三维速度"
    help_text = render_value_help("EKF2_GPS_CTRL", enum_map)
    assert "位 0 / 数值 1：经纬度" in help_text
    assert "位 2 / 数值 4：三维速度" in help_text
