from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import time
from typing import Callable

from px4_param_tool.mavlink.document_adapter import encode_mavlink_param_value, format_mavlink_param_value, mavlink_values_equal
from px4_param_tool.mavlink.param_reader import (
    MavlinkConnectionConfig,
    MavlinkReadError,
    _close_mavlink_connection,
    _decode_param_id,
    _ensure_serial_dependency,
    _send_gcs_heartbeat,
    _wait_for_autopilot_heartbeat,
)

ProgressCallback = Callable[[int, int, str], None]


class ParamWriteStatus(StrEnum):
    SUCCESS = "SUCCESS"
    TIMEOUT = "TIMEOUT"
    VALUE_MISMATCH = "VALUE_MISMATCH"
    SEND_FAILED = "SEND_FAILED"


@dataclass(frozen=True, slots=True)
class ParamWriteRequest:
    name: str
    current_value: str
    target_value: str
    mav_type: int
    component_id: int = 1


@dataclass(frozen=True, slots=True)
class ParamWriteResult:
    name: str
    current_value: str
    target_value: str
    confirmed_value: str
    mav_type: int
    status: ParamWriteStatus
    message: str

    @property
    def ok(self) -> bool:
        return self.status == ParamWriteStatus.SUCCESS


def write_params(config: MavlinkConnectionConfig, requests: list[ParamWriteRequest], progress: ProgressCallback | None = None) -> list[ParamWriteResult]:
    """Write changed parameters and wait for PARAM_VALUE confirmation."""
    if not requests:
        return []

    try:
        from pymavlink import mavutil
    except ImportError as exc:
        raise MavlinkReadError("缺少 pymavlink，请先运行：python -m pip install pymavlink") from exc

    _ensure_serial_dependency(config.endpoint)
    master = None
    _emit(progress, 0, len(requests), "正在连接飞控...")
    try:
        try:
            master = mavutil.mavlink_connection(
                config.endpoint,
                baud=config.baud,
                autoreconnect=False,
                source_system=255,
                source_component=getattr(mavutil.mavlink, "MAV_COMP_ID_MISSIONPLANNER", 190),
            )
            heartbeat = _wait_for_autopilot_heartbeat(master, mavutil.mavlink, config.heartbeat_timeout)
        except MavlinkReadError:
            raise
        except Exception as exc:
            message = str(exc)
            if "permission" in message.lower() or "access is denied" in message.lower():
                raise MavlinkReadError(f"无法打开串口 {config.endpoint}：端口可能被 QGroundControl 或其他程序占用，请关闭占用程序后重试。原始错误：{exc}") from exc
            raise MavlinkReadError(f"连接失败或未收到心跳：{exc}") from exc

        target_system = getattr(heartbeat, "get_srcSystem", lambda: master.target_system)() or master.target_system or 1
        target_component = getattr(heartbeat, "get_srcComponent", lambda: master.target_component)() or master.target_component or 1
        results: list[ParamWriteResult] = []

        for index, request in enumerate(requests, start=1):
            _emit(progress, index - 1, len(requests), f"正在写入 {index} / {len(requests)}：{request.name}")
            _send_gcs_heartbeat(master, mavutil.mavlink)
            result = _write_one(
                master,
                target_system,
                target_component,
                request,
                heartbeat=lambda: _send_gcs_heartbeat(master, mavutil.mavlink),
            )
            results.append(result)
            _emit(progress, index, len(requests), f"已完成 {index} / {len(requests)}：{request.name}，{result.message}")

        return results
    finally:
        _close_mavlink_connection(master)


def _write_one(
    master: object,
    target_system: int,
    target_component: int,
    request: ParamWriteRequest,
    heartbeat: Callable[[], None] | None = None,
) -> ParamWriteResult:
    try:
        encoded_value = encode_mavlink_param_value(request.target_value, request.mav_type)
        master.mav.param_set_send(
            int(target_system),
            int(request.component_id or target_component),
            request.name.encode("ascii", errors="ignore"),
            encoded_value,
            int(request.mav_type),
        )
    except Exception as exc:
        return ParamWriteResult(
            request.name,
            request.current_value,
            request.target_value,
            "",
            request.mav_type,
            ParamWriteStatus.SEND_FAILED,
            f"发送失败：{exc}",
        )

    deadline = time.monotonic() + 3.0
    next_heartbeat_time = time.monotonic() + 1.0
    last_confirmed = ""
    while time.monotonic() < deadline:
        now = time.monotonic()
        if heartbeat is not None and now >= next_heartbeat_time:
            heartbeat()
            next_heartbeat_time = now + 1.0
        msg = master.recv_match(type="PARAM_VALUE", blocking=True, timeout=0.2)
        if msg is None:
            continue
        name = _decode_param_id(getattr(msg, "param_id", ""))
        if name != request.name:
            continue

        confirmed_type = int(getattr(msg, "param_type", request.mav_type) or request.mav_type)
        last_confirmed = format_mavlink_param_value(getattr(msg, "param_value", 0), confirmed_type)
        if mavlink_values_equal(last_confirmed, request.target_value, confirmed_type):
            return ParamWriteResult(
                request.name,
                request.current_value,
                request.target_value,
                last_confirmed,
                confirmed_type,
                ParamWriteStatus.SUCCESS,
                "写入成功",
            )
        return ParamWriteResult(
            request.name,
            request.current_value,
            request.target_value,
            last_confirmed,
            confirmed_type,
            ParamWriteStatus.VALUE_MISMATCH,
            f"飞控回传值为 {last_confirmed}，与目标值不一致",
        )

    return ParamWriteResult(
        request.name,
        request.current_value,
        request.target_value,
        last_confirmed,
        request.mav_type,
        ParamWriteStatus.TIMEOUT,
        "等待飞控确认超时",
    )


def _emit(progress: ProgressCallback | None, current: int, total: int, message: str) -> None:
    if progress:
        progress(current, total, message)


