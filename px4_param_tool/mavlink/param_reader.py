from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Callable

from px4_param_tool.core.param_model import RawParam
from px4_param_tool.mavlink.document_adapter import format_mavlink_param_value

ProgressCallback = Callable[[int, int, str], None]

_GCS_SYSTEM_ID = 255
_GCS_COMPONENT_ID = 190
_GCS_HEARTBEAT_INTERVAL = 1.0
_PARAM_REQUEST_RETRY_INTERVAL = 3.0
_PARAM_REQUEST_MAX_ATTEMPTS = 3


class MavlinkReadError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class MavlinkConnectionConfig:
    endpoint: str
    baud: int = 115200
    heartbeat_timeout: float = 10.0
    param_timeout: float = 20.0
    idle_timeout: float = 3.0


def read_all_params(config: MavlinkConnectionConfig, progress: ProgressCallback | None = None) -> list[RawParam]:
    """Read all vehicle parameters through MAVLink PARAM_REQUEST_LIST."""
    try:
        from pymavlink import mavutil
    except ImportError as exc:
        raise MavlinkReadError("缺少 pymavlink，请先运行：python -m pip install pymavlink") from exc

    _ensure_serial_dependency(config.endpoint)

    master = None
    _emit(progress, 0, 0, "正在连接飞控...")
    try:
        try:
            master = mavutil.mavlink_connection(
                config.endpoint,
                baud=config.baud,
                autoreconnect=False,
                source_system=_GCS_SYSTEM_ID,
                source_component=getattr(mavutil.mavlink, "MAV_COMP_ID_MISSIONPLANNER", _GCS_COMPONENT_ID),
            )
            heartbeat = _wait_for_autopilot_heartbeat(master, mavutil.mavlink, config.heartbeat_timeout)
        except ModuleNotFoundError as exc:
            if exc.name == "serial":
                raise MavlinkReadError("缺少 pyserial，串口连接请先运行：python -m pip install pyserial") from exc
            raise
        except MavlinkReadError:
            raise
        except Exception as exc:
            message = str(exc)
            if "permission" in message.lower() or "access is denied" in message.lower():
                raise MavlinkReadError(f"无法打开串口 {config.endpoint}：端口可能被 QGroundControl 或其他程序占用，请关闭占用程序后重试。原始错误：{exc}") from exc
            raise MavlinkReadError(f"连接失败或未收到心跳：{exc}") from exc

        target_system = getattr(heartbeat, "get_srcSystem", lambda: master.target_system)()
        target_component = getattr(heartbeat, "get_srcComponent", lambda: master.target_component)()
        if not target_system:
            target_system = master.target_system or 1
        if not target_component:
            target_component = master.target_component or 1

        _emit(progress, 0, 0, f"已收到飞控心跳，系统 {target_system}，组件 {target_component}，开始请求参数...")

        params: dict[str, RawParam] = {}
        expected_count = 0
        last_message_time = time.monotonic()
        deadline = last_message_time + config.param_timeout
        next_heartbeat_time = last_message_time + _GCS_HEARTBEAT_INTERVAL
        next_request_time = last_message_time
        request_attempts = 0
        request_component = getattr(mavutil.mavlink, "MAV_COMP_ID_ALL", 0)

        while True:
            now = time.monotonic()
            if expected_count and len(params) >= expected_count:
                break
            if params and now - last_message_time > config.idle_timeout:
                break

            if now >= next_heartbeat_time:
                _send_gcs_heartbeat(master, mavutil.mavlink)
                next_heartbeat_time = now + _GCS_HEARTBEAT_INTERVAL

            if not params and now >= next_request_time:
                if request_attempts >= _PARAM_REQUEST_MAX_ATTEMPTS:
                    raise MavlinkReadError(
                        f"等待参数超时：发送 {_PARAM_REQUEST_MAX_ATTEMPTS} 次 PARAM_REQUEST_LIST 后仍未收到 PARAM_VALUE。"
                    )
                request_attempts += 1
                _send_gcs_heartbeat(master, mavutil.mavlink)
                master.mav.param_request_list_send(target_system, request_component)
                _emit(
                    progress,
                    0,
                    0,
                    f"正在请求参数列表（第 {request_attempts} / {_PARAM_REQUEST_MAX_ATTEMPTS} 次）...",
                )
                next_request_time = now + _PARAM_REQUEST_RETRY_INTERVAL

            if now > deadline and not params:
                raise MavlinkReadError("等待参数超时：没有收到 PARAM_VALUE。")

            msg = master.recv_match(type="PARAM_VALUE", blocking=True, timeout=0.5)
            if msg is None:
                continue

            last_message_time = time.monotonic()
            name = _decode_param_id(getattr(msg, "param_id", ""))
            if not name:
                continue

            mav_type = int(getattr(msg, "param_type", 0))
            value = format_mavlink_param_value(getattr(msg, "param_value", 0), mav_type)
            component_id = int(getattr(msg, "get_srcComponent", lambda: target_component)() or target_component)
            params[name] = RawParam(
                vehicle_id=int(target_system),
                component_id=component_id,
                name=name,
                value=value,
                mav_type=mav_type,
            )

            expected_count = max(expected_count, int(getattr(msg, "param_count", 0) or 0))
            _emit(progress, len(params), expected_count, f"正在读取参数 {len(params)} / {expected_count or '?'}")

        if not params:
            raise MavlinkReadError("没有读取到任何参数。")

        _emit(progress, len(params), expected_count or len(params), "参数读取完成。")
        return list(params.values())
    finally:
        _close_mavlink_connection(master)


def _close_mavlink_connection(master: object | None) -> None:
    if master is None:
        return
    close = getattr(master, "close", None)
    if close is None:
        return
    try:
        close()
    except Exception:
        pass


def _wait_for_autopilot_heartbeat(master: object, mavlink: object, timeout: float) -> object:
    """Announce this client as a GCS and wait for a flight-controller heartbeat."""
    deadline = time.monotonic() + timeout
    next_heartbeat_time = 0.0
    autopilot_invalid = int(getattr(mavlink, "MAV_AUTOPILOT_INVALID", 8))
    autopilot_component = int(getattr(mavlink, "MAV_COMP_ID_AUTOPILOT1", 1))

    while time.monotonic() < deadline:
        now = time.monotonic()
        if now >= next_heartbeat_time:
            _send_gcs_heartbeat(master, mavlink)
            next_heartbeat_time = now + _GCS_HEARTBEAT_INTERVAL

        msg = master.recv_match(type="HEARTBEAT", blocking=True, timeout=0.5)
        if msg is None:
            continue

        component_id = int(getattr(msg, "get_srcComponent", lambda: 0)() or 0)
        autopilot = getattr(msg, "autopilot", None)
        if component_id == autopilot_component or (autopilot is not None and int(autopilot) != autopilot_invalid):
            return msg

    raise MavlinkReadError("连接失败或未收到飞控心跳。已主动发送地面站心跳，但没有发现飞控组件。")


def _send_gcs_heartbeat(master: object, mavlink: object) -> None:
    """Send the GCS heartbeat used by PX4 USB CDC MAVLink detection."""
    master.mav.heartbeat_send(
        int(getattr(mavlink, "MAV_TYPE_GCS", 6)),
        int(getattr(mavlink, "MAV_AUTOPILOT_INVALID", 8)),
        0,
        0,
        int(getattr(mavlink, "MAV_STATE_ACTIVE", 4)),
    )


def _ensure_serial_dependency(endpoint: str) -> None:
    if not _looks_like_serial_endpoint(endpoint):
        return
    try:
        import serial  # noqa: F401
    except ImportError as exc:
        raise MavlinkReadError("缺少 pyserial，串口连接请先运行：python -m pip install pyserial") from exc


def _looks_like_serial_endpoint(endpoint: str) -> bool:
    value = endpoint.strip().lower()
    if value.startswith(("udp:", "udpin:", "udpout:", "tcp:", "tcpin:", "tcpout:")):
        return False
    return value.startswith("com") or value.startswith("/dev/") or ":" not in value


def _decode_param_id(raw: object) -> str:
    if isinstance(raw, bytes):
        return raw.split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
    return str(raw).split("\x00", 1)[0].strip()


def _emit(progress: ProgressCallback | None, current: int, total: int, message: str) -> None:
    if progress:
        progress(current, total, message)
