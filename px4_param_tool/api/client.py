from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import TypeAlias

from px4_param_tool.api.exceptions import PX4ConnectionError, PX4ParameterError
from px4_param_tool.api.models import ParamValue, WriteBatchResult, WriteItemResult
from px4_param_tool.mavlink.document_adapter import encode_mavlink_param_value
from px4_param_tool.mavlink.param_reader import MavlinkConnectionConfig, MavlinkReadError, read_all_params
from px4_param_tool.mavlink.param_writer import ParamWriteRequest, write_params

ProgressCallback: TypeAlias = Callable[[int, int, str], None]
ParameterTarget: TypeAlias = str | int | float


class PX4ParamClient:
    """Synchronous Python API for reading and writing one PX4 vehicle.

    Each operation opens its own MAVLink connection and releases it before
    returning. The latest parameter snapshot is cached to retain MAVLink types
    required by PARAM_SET.
    """

    def __init__(
        self,
        port: str,
        baudrate: int = 115200,
        *,
        heartbeat_timeout: float = 10.0,
        operation_timeout: float = 20.0,
        idle_timeout: float = 3.0,
    ) -> None:
        endpoint = port.strip()
        if not endpoint:
            raise ValueError("port cannot be empty")
        if baudrate <= 0:
            raise ValueError("baudrate must be greater than zero")

        self._config = MavlinkConnectionConfig(
            endpoint=endpoint,
            baud=baudrate,
            heartbeat_timeout=heartbeat_timeout,
            param_timeout=operation_timeout,
            idle_timeout=idle_timeout,
        )
        self._params: dict[str, ParamValue] = {}

    @property
    def port(self) -> str:
        return self._config.endpoint

    @property
    def baudrate(self) -> int:
        return self._config.baud

    def read_all_params(self, progress: ProgressCallback | None = None) -> dict[str, ParamValue]:
        """Read all parameters and replace the client's cached snapshot."""
        try:
            raw_params = read_all_params(self._config, progress=progress)
        except MavlinkReadError as exc:
            raise PX4ConnectionError(str(exc)) from exc

        self._params = {param.name: ParamValue.from_raw(param) for param in raw_params}
        return dict(self._params)

    def get_param(self, name: str, progress: ProgressCallback | None = None) -> ParamValue:
        """Return one cached parameter, reading the vehicle first if needed."""
        if not self._params:
            self.read_all_params(progress=progress)
        try:
            return self._params[name]
        except KeyError as exc:
            raise PX4ParameterError(f"飞控中不存在参数：{name}") from exc

    def write_param(
        self,
        name: str,
        value: ParameterTarget,
        progress: ProgressCallback | None = None,
    ) -> WriteItemResult:
        """Write one parameter and return its flight-controller confirmation."""
        return self.write_params({name: value}, progress=progress).results[0]

    def write_params(
        self,
        values: Mapping[str, ParameterTarget],
        progress: ProgressCallback | None = None,
    ) -> WriteBatchResult:
        """Immediately write a parameter batch and wait for each confirmation."""
        if not values:
            return WriteBatchResult(results=())
        if not self._params:
            self.read_all_params(progress=progress)

        requests = [self._build_write_request(name, value) for name, value in values.items()]
        try:
            raw_results = write_params(self._config, requests, progress=progress)
        except MavlinkReadError as exc:
            raise PX4ConnectionError(str(exc)) from exc

        results: list[WriteItemResult] = []
        for result in raw_results:
            status = result.status.value.lower()
            item = WriteItemResult(
                name=result.name,
                original_value=result.current_value,
                requested_value=result.target_value,
                confirmed_value=result.confirmed_value or None,
                mav_type=result.mav_type,
                status=status,
                message=result.message,
            )
            results.append(item)
            if item.success and item.confirmed_value is not None:
                previous = self._params[item.name]
                self._params[item.name] = ParamValue(
                    name=previous.name,
                    value=item.confirmed_value,
                    mav_type=item.mav_type,
                    vehicle_id=previous.vehicle_id,
                    component_id=previous.component_id,
                )

        return WriteBatchResult(results=tuple(results))

    def _build_write_request(self, name: str, value: ParameterTarget) -> ParamWriteRequest:
        try:
            current = self._params[name]
        except KeyError as exc:
            raise PX4ParameterError(f"飞控中不存在参数：{name}") from exc

        target = _format_target(value)
        try:
            encode_mavlink_param_value(target, current.mav_type)
        except (OverflowError, TypeError, ValueError) as exc:
            raise PX4ParameterError(f"参数 {name} 的目标值无效：{value!r}") from exc

        return ParamWriteRequest(
            name=name,
            current_value=current.value,
            target_value=target,
            mav_type=current.mav_type,
            component_id=current.component_id,
        )


def _format_target(value: ParameterTarget) -> str:
    if isinstance(value, bool):
        raise PX4ParameterError("布尔值不是有效的 PX4 参数值，请使用 0 或 1")
    return str(value).strip()
