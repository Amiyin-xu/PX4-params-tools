from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
import json


class ParamAction(StrEnum):
    NO_CHANGE = "NO_CHANGE"
    UPDATE = "UPDATE"
    SKIP_NOT_IN_WHITELIST = "SKIP_NOT_IN_WHITELIST"
    SKIP_DANGEROUS = "SKIP_DANGEROUS"
    MISSING_ON_VEHICLE = "MISSING_ON_VEHICLE"
    MISSING_IN_FILE = "MISSING_IN_FILE"
    TYPE_MISMATCH = "TYPE_MISMATCH"
    VALIDATION_FAILED = "VALIDATION_FAILED"


@dataclass(slots=True)
class RawParam:
    vehicle_id: int
    component_id: int
    name: str
    value: str
    mav_type: int


@dataclass(slots=True)
class ParamMeta:
    name: str
    name_cn: str
    group: str
    unit: str | None
    value_type: str
    min_value: float | None
    max_value: float | None
    default_visible: bool
    expert: bool
    risk_level: str
    description_cn: str
    reboot_required: bool
    enum: dict[str, str] | None = None


@dataclass(slots=True)
class ParamDiff:
    name: str
    name_cn: str
    current_value: str
    target_value: str
    mav_type: int
    group: str
    risk_level: str
    action: ParamAction
    message: str


def load_param_meta(path: str | Path) -> dict[str, ParamMeta]:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    metas: dict[str, ParamMeta] = {}
    for name, item in data.items():
        metas[name] = ParamMeta(
            name=name,
            name_cn=item["name_cn"],
            group=item["group"],
            unit=item.get("unit"),
            value_type=item["value_type"],
            min_value=item.get("min"),
            max_value=item.get("max"),
            default_visible=item.get("default_visible", True),
            expert=item.get("expert", False),
            risk_level=item.get("risk_level", "normal"),
            description_cn=item.get("description_cn", ""),
            reboot_required=item.get("reboot_required", False),
            enum=item.get("enum"),
        )
    return metas


