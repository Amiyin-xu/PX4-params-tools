from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
import logging

from px4_param_tool.core.param_model import RawParam

LOGGER = logging.getLogger(__name__)


class ParamsFileError(ValueError):
    pass


@dataclass(slots=True)
class ParamsDocument:
    comments: list[str] = field(default_factory=list)
    headers: dict[str, str] = field(default_factory=dict)
    params: OrderedDict[str, RawParam] = field(default_factory=OrderedDict)

    @property
    def is_px4(self) -> bool:
        return self.headers.get("Stack", "").strip() == "PX4 Pro"

    def set_value(self, name: str, value: str) -> None:
        if name not in self.params:
            raise KeyError(name)
        param = self.params[name]
        self.params[name] = RawParam(
            vehicle_id=param.vehicle_id,
            component_id=param.component_id,
            name=param.name,
            value=value,
            mav_type=param.mav_type,
        )

    def clone(self) -> ParamsDocument:
        return ParamsDocument(
            comments=list(self.comments),
            headers=dict(self.headers),
            params=OrderedDict((name, RawParam(param.vehicle_id, param.component_id, param.name, param.value, param.mav_type)) for name, param in self.params.items()),
        )


def read_params_file(path: str | Path, *, require_px4: bool = True) -> ParamsDocument:
    document = ParamsDocument()
    source = Path(path)

    for line_number, raw_line in enumerate(source.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("#"):
            document.comments.append(raw_line)
            _parse_header_line(line, document.headers)
            continue

        parts = line.split()
        if len(parts) < 5:
            raise ParamsFileError(f"Invalid params line {line_number}: expected at least 5 columns")

        try:
            param = RawParam(
                vehicle_id=int(parts[0]),
                component_id=int(parts[1]),
                name=parts[2],
                value=parts[3],
                mav_type=int(parts[4]),
            )
        except ValueError as exc:
            raise ParamsFileError(f"Invalid params line {line_number}: {raw_line}") from exc

        if param.name in document.params:
            LOGGER.warning("Duplicate parameter %s at line %s; using the last value", param.name, line_number)
        document.params[param.name] = param

    if require_px4 and not document.is_px4:
        raise ParamsFileError("当前工具仅支持 PX4 参数文件，暂不支持其他飞控参数。")

    return document


def write_params_file(document: ParamsDocument, path: str | Path) -> None:
    destination = Path(path)
    lines = _normalized_comments(document)
    lines.extend(_format_param(param) for param in document.params.values())
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _parse_header_line(line: str, headers: dict[str, str]) -> None:
    content = line[1:].strip()
    if ":" not in content:
        return
    key, value = content.split(":", 1)
    headers[key.strip()] = value.strip()


def _normalized_comments(document: ParamsDocument) -> list[str]:
    if document.comments:
        comments = list(document.comments)
    else:
        comments = [
            "# Onboard parameters for Vehicle 1",
            "#",
            f"# Stack: {document.headers.get('Stack', 'PX4 Pro')}",
            f"# Vehicle: {document.headers.get('Vehicle', 'Unknown')}",
            f"# Version: {document.headers.get('Version', 'Unknown')}",
            "#",
            "# Vehicle-Id Component-Id Name Value Type",
        ]

    if not any("Vehicle-Id Component-Id Name Value Type" in line for line in comments):
        comments.extend(["#", "# Vehicle-Id Component-Id Name Value Type"])
    return comments


def _format_param(param: RawParam) -> str:
    return f"{param.vehicle_id}\t{param.component_id}\t{param.name}\t{param.value}\t{param.mav_type}"


