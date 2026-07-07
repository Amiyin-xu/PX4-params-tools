from __future__ import annotations

import struct

from px4_param_tool.core.param_model import RawParam
from px4_param_tool.mavlink.document_adapter import format_mavlink_param_value, mavlink_params_to_document
from px4_param_tool.mavlink.param_reader import _decode_param_id


def _bytewise_float(fmt: str, value: int) -> float:
    payload = struct.pack("<" + fmt, value).ljust(4, b"\x00")
    return struct.unpack("<f", payload)[0]


def test_format_mavlink_param_value_decodes_px4_bytewise_integer_types() -> None:
    assert format_mavlink_param_value(_bytewise_float("i", 1), 6) == "1"
    assert format_mavlink_param_value(_bytewise_float("i", 1500), 6) == "1500"
    assert format_mavlink_param_value(_bytewise_float("h", -12), 4) == "-12"
    assert format_mavlink_param_value(_bytewise_float("H", 65535), 3) == "65535"


def test_format_mavlink_param_value_preserves_float_types() -> None:
    assert format_mavlink_param_value(1.25, 9) == "1.25"
    assert format_mavlink_param_value(-0.0, 9) == "0"


def test_decode_param_id_handles_bytes_and_padding() -> None:
    assert _decode_param_id(b"COM_RC_IN_MODE\x00\x00") == "COM_RC_IN_MODE"
    assert _decode_param_id("EKF2_GPS_CTRL\x00") == "EKF2_GPS_CTRL"


def test_mavlink_params_to_document_builds_px4_params_document() -> None:
    document = mavlink_params_to_document(
        [
            RawParam(1, 1, "RTL_RETURN_ALT", "60", 9),
            RawParam(1, 1, "COM_RC_IN_MODE", "1", 6),
        ],
        source="COM3",
    )

    assert document.is_px4
    assert list(document.params) == ["COM_RC_IN_MODE", "RTL_RETURN_ALT"]
    assert document.params["COM_RC_IN_MODE"].value == "1"
    assert document.headers["Vehicle"] == "COM3"


def test_serial_endpoint_detection() -> None:
    from px4_param_tool.mavlink.param_reader import _looks_like_serial_endpoint

    assert _looks_like_serial_endpoint("COM3")
    assert _looks_like_serial_endpoint("/dev/ttyUSB0")
    assert not _looks_like_serial_endpoint("udpin:0.0.0.0:14550")
    assert not _looks_like_serial_endpoint("tcp:127.0.0.1:5760")


def test_format_mavlink_param_value_handles_float_nan_and_infinity() -> None:
    assert format_mavlink_param_value(float("nan"), 9) == "nan"
    assert format_mavlink_param_value(float("inf"), 9) == "inf"
    assert format_mavlink_param_value(float("-inf"), 9) == "-inf"


def test_close_mavlink_connection_ignores_close_errors() -> None:
    from px4_param_tool.mavlink.param_reader import _close_mavlink_connection

    class BrokenClose:
        def __init__(self) -> None:
            self.called = False

        def close(self) -> None:
            self.called = True
            raise RuntimeError("close failed")

    master = BrokenClose()
    _close_mavlink_connection(master)

    assert master.called


def test_encode_mavlink_param_value_uses_px4_bytewise_integer_encoding() -> None:
    from px4_param_tool.mavlink.document_adapter import encode_mavlink_param_value

    encoded = encode_mavlink_param_value("1500", 6)

    assert format_mavlink_param_value(encoded, 6) == "1500"


def test_mavlink_values_equal_handles_integer_and_float_types() -> None:
    from px4_param_tool.mavlink.document_adapter import mavlink_values_equal

    assert mavlink_values_equal("2", "2.0", 6)
    assert mavlink_values_equal("1.000001", "1.000002", 9)
    assert not mavlink_values_equal("2", "3", 6)


def test_write_one_sends_param_set_and_accepts_confirmed_value() -> None:
    from px4_param_tool.mavlink.document_adapter import encode_mavlink_param_value
    from px4_param_tool.mavlink.param_writer import ParamWriteRequest, ParamWriteStatus, _write_one

    class Ack:
        param_id = "COM_RC_IN_MODE"
        param_type = 6
        param_value = encode_mavlink_param_value("2", 6)

    class FakeMav:
        def __init__(self) -> None:
            self.sent: tuple[object, ...] | None = None

        def param_set_send(self, *args: object) -> None:
            self.sent = args

    class FakeMaster:
        def __init__(self) -> None:
            self.mav = FakeMav()
            self._used = False

        def recv_match(self, *args: object, **kwargs: object) -> object | None:
            if self._used:
                return None
            self._used = True
            return Ack()

    master = FakeMaster()
    request = ParamWriteRequest("COM_RC_IN_MODE", "1", "2", 6)

    result = _write_one(master, 1, 1, request)

    assert result.status == ParamWriteStatus.SUCCESS
    assert result.confirmed_value == "2"
    assert master.mav.sent is not None
    assert master.mav.sent[2] == b"COM_RC_IN_MODE"
