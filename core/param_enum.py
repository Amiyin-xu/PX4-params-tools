from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json


@dataclass(slots=True)
class EnumValue:
    value: str
    label_cn: str
    label_en: str
    description_cn: str = ""
    description_en: str = ""
    risk_level: str = "normal"


@dataclass(slots=True)
class EnumInfo:
    name: str
    value_kind: str
    values: dict[str, EnumValue]
    description_cn: str = ""
    description_en: str = ""


def load_enum_map(path: str | Path) -> dict[str, EnumInfo]:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    enum_map: dict[str, EnumInfo] = {}
    for name, item in data.items():
        values: dict[str, EnumValue] = {}
        for value, value_item in item.get("values", {}).items():
            values[str(value)] = EnumValue(
                value=str(value),
                label_cn=value_item["label_cn"],
                label_en=value_item.get("label_en", ""),
                description_cn=value_item.get("description_cn", ""),
                description_en=value_item.get("description_en", ""),
                risk_level=value_item.get("risk_level", "normal"),
            )
        enum_map[name] = EnumInfo(
            name=name,
            value_kind=item.get("value_kind", "enum"),
            values=values,
            description_cn=item.get("description_cn", ""),
            description_en=item.get("description_en", ""),
        )
    return enum_map


def format_value_label(name: str, value: str, enum_map: dict[str, EnumInfo]) -> str:
    enum_info = enum_map.get(name)
    if not enum_info:
        return value

    if enum_info.value_kind == "bitmask":
        return _format_bitmask_value(value, enum_info)

    enum_value = enum_info.values.get(_normalize_int_string(value))
    if not enum_value:
        return f"{value} - 未知值"
    return _format_enum_value(enum_value)


def render_value_help(name: str, enum_map: dict[str, EnumInfo]) -> str:
    enum_info = enum_map.get(name)
    if not enum_info:
        return "当前参数没有配置值语义说明。"

    lines: list[str] = []
    if enum_info.description_cn:
        lines.extend([enum_info.description_cn, ""])

    if enum_info.value_kind == "bitmask":
        lines.append("按位组合值：目标值等于所选位的数值相加。例如 17 = 位 0 + 位 4。")
        lines.append("")
        for key in _sorted_numeric_keys(enum_info.values):
            value = enum_info.values[key]
            bit_value = 1 << int(key)
            lines.append(f"位 {key} / 数值 {bit_value}：{value.label_cn} ({value.label_en})")
            if value.description_cn:
                lines.append(f"  {value.description_cn}")
        return "\n".join(lines)

    lines.append("可选值：")
    for key in _sorted_numeric_keys(enum_info.values):
        value = enum_info.values[key]
        lines.append(f"{key}：{value.label_cn} ({value.label_en})")
        if value.description_cn:
            lines.append(f"  {value.description_cn}")
    return "\n".join(lines)


def _format_enum_value(value: EnumValue) -> str:
    label = value.label_cn
    if value.label_en:
        label = f"{label} / {value.label_en}"
    return f"{value.value} - {label}"


def _format_bitmask_value(raw_value: str, enum_info: EnumInfo) -> str:
    try:
        bitmask = int(float(raw_value))
    except ValueError:
        return f"{raw_value} - 无法解析组合值"

    enabled: list[str] = []
    for key in _sorted_numeric_keys(enum_info.values):
        bit = int(key)
        if bitmask & (1 << bit):
            enabled.append(enum_info.values[key].label_cn)

    if not enabled:
        return f"{raw_value} - 未启用任何选项"
    return f"{raw_value} - {' + '.join(enabled)}"


def _normalize_int_string(value: str) -> str:
    try:
        return str(int(float(value)))
    except ValueError:
        return value


def _sorted_numeric_keys(values: dict[str, EnumValue]) -> list[str]:
    return sorted(values, key=lambda item: int(item))

