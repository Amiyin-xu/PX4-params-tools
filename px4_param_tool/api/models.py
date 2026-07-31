from __future__ import annotations

from dataclasses import dataclass

from px4_param_tool.core.param_model import RawParam


@dataclass(frozen=True, slots=True)
class ParamValue:
    """A parameter value read from the flight controller."""

    name: str
    value: str
    mav_type: int
    vehicle_id: int
    component_id: int

    @classmethod
    def from_raw(cls, param: RawParam) -> ParamValue:
        return cls(
            name=param.name,
            value=param.value,
            mav_type=param.mav_type,
            vehicle_id=param.vehicle_id,
            component_id=param.component_id,
        )


@dataclass(frozen=True, slots=True)
class WriteItemResult:
    """The confirmed result for one PARAM_SET request."""

    name: str
    original_value: str
    requested_value: str
    confirmed_value: str | None
    mav_type: int
    status: str
    message: str

    @property
    def success(self) -> bool:
        return self.status == "success"


@dataclass(frozen=True, slots=True)
class WriteBatchResult:
    """Summary and per-parameter results for one batch write."""

    results: tuple[WriteItemResult, ...]

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def succeeded(self) -> int:
        return sum(item.success for item in self.results)

    @property
    def failed(self) -> int:
        return self.total - self.succeeded

    @property
    def success(self) -> bool:
        return self.failed == 0
