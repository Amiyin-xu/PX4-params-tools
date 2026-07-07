from __future__ import annotations

from collections.abc import Mapping

from px4_param_tool.core.param_model import ParamAction, ParamDiff, ParamMeta, RawParam
from px4_param_tool.core.param_validation import validate_value, values_equal


def build_param_diffs(
    current_params: Mapping[str, RawParam],
    target_params: Mapping[str, RawParam],
    metas: Mapping[str, ParamMeta],
    *,
    include_unchanged: bool = True,
    expert_mode: bool = False,
) -> list[ParamDiff]:
    diffs: list[ParamDiff] = []

    for name, target in target_params.items():
        meta = metas.get(name)
        current = current_params.get(name)

        if not meta:
            diffs.append(_diff(name, name, "", target.value, target.mav_type, "", "unknown", ParamAction.SKIP_NOT_IN_WHITELIST, "非白名单参数，默认跳过"))
            continue

        if meta.expert and not expert_mode:
            current_value = current.value if current else ""
            diffs.append(_diff(name, meta.name_cn, current_value, target.value, target.mav_type, meta.group, meta.risk_level, ParamAction.SKIP_DANGEROUS, "专家参数需要开启专家模式"))
            continue

        if not current:
            diffs.append(_diff(name, meta.name_cn, "", target.value, target.mav_type, meta.group, meta.risk_level, ParamAction.MISSING_ON_VEHICLE, "飞控当前参数中不存在"))
            continue

        if current.mav_type != target.mav_type:
            diffs.append(_diff(name, meta.name_cn, current.value, target.value, target.mav_type, meta.group, meta.risk_level, ParamAction.TYPE_MISMATCH, "参数类型不匹配"))
            continue

        validation = validate_value(target.value, meta, target.mav_type)
        if not validation.ok:
            diffs.append(_diff(name, meta.name_cn, current.value, target.value, target.mav_type, meta.group, meta.risk_level, ParamAction.VALIDATION_FAILED, validation.message))
            continue

        if values_equal(current.value, target.value, target.mav_type):
            if include_unchanged:
                diffs.append(_diff(name, meta.name_cn, current.value, target.value, target.mav_type, meta.group, meta.risk_level, ParamAction.NO_CHANGE, "无变化"))
            continue

        diffs.append(_diff(name, meta.name_cn, current.value, target.value, target.mav_type, meta.group, meta.risk_level, ParamAction.UPDATE, "待修改"))

    return diffs


def _diff(
    name: str,
    name_cn: str,
    current_value: str,
    target_value: str,
    mav_type: int,
    group: str,
    risk_level: str,
    action: ParamAction,
    message: str,
) -> ParamDiff:
    return ParamDiff(
        name=name,
        name_cn=name_cn,
        current_value=current_value,
        target_value=target_value,
        mav_type=mav_type,
        group=group,
        risk_level=risk_level,
        action=action,
        message=message,
    )

