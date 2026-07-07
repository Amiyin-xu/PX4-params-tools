from __future__ import annotations

from pathlib import Path

from px4_param_tool.core.param_enum import format_value_label, load_enum_map
from px4_param_tool.core.param_model import load_param_meta

ROOT = Path(__file__).resolve().parents[2]
PROFILE = ROOT / "px4_param_tool" / "profiles" / "px4_param_profile.json"
ENUM_MAP = ROOT / "px4_param_tool" / "profiles" / "px4_enum_map.json"


def test_expanded_profile_contains_test_stage_params() -> None:
    metas = load_param_meta(PROFILE)

    assert len(metas) >= 100
    assert metas["CBRK_USB_CHK"].group == "测试阶段 / 安全检查"
    assert metas["CBRK_USB_CHK"].expert
    assert metas["CBRK_USB_CHK"].risk_level == "danger"
    assert metas["COM_ARM_WO_GPS"].value_type == "enum"
    assert metas["SYS_HAS_GPS"].group == "测试阶段 / 传感器存在"
    assert metas["FD_ACT_EN"].group == "测试阶段 / 故障检测"


def test_expanded_profile_contains_output_mapping_and_links() -> None:
    metas = load_param_meta(PROFILE)

    assert metas["PWM_MAIN_MIN1"].group == "专家：输出 / PWM"
    assert metas["PWM_MAIN_MIN1"].expert
    assert metas["RC_MAP_ROLL"].group == "专家：遥控映射"
    assert metas["MAV_0_CONFIG"].group == "专家：通信链路"
    assert metas["SER_TEL1_BAUD"].group == "专家：通信链路"


def test_new_enum_labels_for_safety_params() -> None:
    enum_map = load_enum_map(ENUM_MAP)

    assert format_value_label("CBRK_USB_CHK", "197848", enum_map) == "197848 - 禁用 USB 连接检查 / Disable USB link check"
    assert format_value_label("COM_ARM_WO_GPS", "1", enum_map) == "1 - 允许解锁（带警告） / Allow arming (with warning)"
    assert format_value_label("SYS_HAS_GPS", "0", enum_map) == "0 - 否 / 禁用 / No / Disabled"
