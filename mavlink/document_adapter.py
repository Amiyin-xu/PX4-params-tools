from __future__ import annotations

from collections import OrderedDict
from datetime import datetime
from typing import Iterable
import math
import struct

from px4_param_tool.core.param_model import RawParam
from px4_param_tool.core.params_file import ParamsDocument

MAV_PARAM_TYPE_UINT8 = 1
MAV_PARAM_TYPE_INT8 = 2
MAV_PARAM_TYPE_UINT16 = 3
MAV_PARAM_TYPE_INT16 = 4
MAV_PARAM_TYPE_UINT32 = 5
MAV_PARAM_TYPE_INT32 = 6
MAV_PARAM_TYPE_UINT64 = 7
MAV_PARAM_TYPE_INT64 = 8
MAV_PARAM_TYPE_REAL32 = 9
MAV_PARAM_TYPE_REAL64 = 10

_INTEGER_FORMATS = {
    MAV_PARAM_TYPE_UINT8: "B",
    MAV_PARAM_TYPE_INT8: "b",
    MAV_PARAM_TYPE_UINT16: "H",
    MAV_PARAM_TYPE_INT16: "h",
    MAV_PARAM_TYPE_UINT32: "I",
    MAV_PARAM_TYPE_INT32: "i",
}


def mavlink_params_to_document(params: Iterable[RawParam], *, source: str = "MAVLink") -> ParamsDocument:
    """Build a ParamsDocument from parameters read from a MAVLink vehicle."""
    ordered = OrderedDict((param.name, param) for param in sorted(params, key=lambda item: item.name))
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return ParamsDocument(
        comments=[
            "# Onboard parameters for Vehicle 1",
            "#",
            "# Stack: PX4 Pro",
            f"# Vehicle: {source}",
            f"# Version: Read via MAVLink at {now}",
            "#",
            "# Vehicle-Id Component-Id Name Value Type",
        ],
        headers={"Stack": "PX4 Pro", "Vehicle": source, "Version": f"Read via MAVLink at {now}"},
        params=ordered,
    )


def format_mavlink_param_value(value: object, mav_type: int) -> str:
    """Format MAVLink PARAM_VALUE data for QGC .params compatibility."""
    numeric = float(value)
    if mav_type in _INTEGER_FORMATS:
        return str(_decode_bytewise_integer(numeric, mav_type))

    if math.isnan(numeric):
        return "nan"
    if math.isinf(numeric):
        return "inf" if numeric > 0 else "-inf"
    if mav_type in (MAV_PARAM_TYPE_REAL32, MAV_PARAM_TYPE_REAL64):
        text = f"{numeric:.8g}"
        if text == "-0":
            return "0"
        return text
    return f"{numeric:.8g}"


def encode_mavlink_param_value(value: str, mav_type: int) -> float:
    """Encode a UI/QGC parameter value for MAVLink PARAM_SET."""
    if mav_type in _INTEGER_FORMATS:
        return _encode_bytewise_integer(int(float(value)), mav_type)
    return float(value)


def mavlink_values_equal(left: str, right: str, mav_type: int, *, tolerance: float = 1e-5) -> bool:
    if mav_type in _INTEGER_FORMATS:
        try:
            return int(float(left)) == int(float(right))
        except ValueError:
            return left.strip().lower() == right.strip().lower()
    try:
        left_float = float(left)
        right_float = float(right)
    except ValueError:
        return left.strip().lower() == right.strip().lower()
    if math.isnan(left_float) or math.isnan(right_float):
        return math.isnan(left_float) and math.isnan(right_float)
    return abs(left_float - right_float) <= tolerance


def _decode_bytewise_integer(value: float, mav_type: int) -> int:
    packed = struct.pack("<f", value)
    return int(struct.unpack("<" + _INTEGER_FORMATS[mav_type], packed[: struct.calcsize(_INTEGER_FORMATS[mav_type])])[0])


def _encode_bytewise_integer(value: int, mav_type: int) -> float:
    payload = struct.pack("<" + _INTEGER_FORMATS[mav_type], value).ljust(4, b"\x00")
    return float(struct.unpack("<f", payload)[0])
