from __future__ import annotations

from dataclasses import dataclass

from px4_param_tool.core.param_model import ParamMeta, RawParam

MAV_PARAM_TYPE_INT32 = 6
MAV_PARAM_TYPE_REAL32 = 9


@dataclass(slots=True)
class ValidationResult:
    ok: bool
    message: str = ""


def validate_value(value: str, meta: ParamMeta, mav_type: int | None = None) -> ValidationResult:
    expected_type = _expected_value_type(meta, mav_type)

    try:
        numeric_value = _parse_numeric(value, expected_type)
    except ValueError:
        return ValidationResult(False, f"{meta.name_cn} 的值必须是 {expected_type}")

    if meta.min_value is not None and numeric_value < meta.min_value:
        return ValidationResult(False, f"{meta.name_cn} 不能小于 {meta.min_value}")
    if meta.max_value is not None and numeric_value > meta.max_value:
        return ValidationResult(False, f"{meta.name_cn} 不能大于 {meta.max_value}")

    return ValidationResult(True)


def validate_param(param: RawParam, meta: ParamMeta) -> ValidationResult:
    return validate_value(param.value, meta, param.mav_type)


def values_equal(left: str, right: str, mav_type: int, *, tolerance: float = 1e-5) -> bool:
    if mav_type == MAV_PARAM_TYPE_REAL32:
        try:
            return abs(float(left) - float(right)) <= tolerance
        except ValueError:
            return left == right

    if mav_type == MAV_PARAM_TYPE_INT32:
        try:
            return int(float(left)) == int(float(right))
        except ValueError:
            return left == right

    return left == right


def _expected_value_type(meta: ParamMeta, mav_type: int | None) -> str:
    if meta.value_type in {"enum", "bitmask"}:
        return "int"
    if meta.value_type in {"int", "float", "bool"}:
        return meta.value_type
    if mav_type == MAV_PARAM_TYPE_INT32:
        return "int"
    if mav_type == MAV_PARAM_TYPE_REAL32:
        return "float"
    return meta.value_type


def _parse_numeric(value: str, value_type: str) -> float:
    if value_type == "int":
        parsed = float(value)
        if not parsed.is_integer():
            raise ValueError(value)
        return int(parsed)
    if value_type == "bool":
        parsed = float(value)
        if parsed not in (0, 1):
            raise ValueError(value)
        return int(parsed)
    return float(value)



