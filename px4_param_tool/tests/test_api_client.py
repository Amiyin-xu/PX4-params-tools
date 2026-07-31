from __future__ import annotations

import pytest

from px4_param_tool.api import PX4ParamClient, PX4ParameterError
from px4_param_tool.core.param_model import RawParam
from px4_param_tool.mavlink.param_writer import ParamWriteResult, ParamWriteStatus


def _raw_params() -> list[RawParam]:
    return [
        RawParam(1, 1, "COM_RC_IN_MODE", "1", 6),
        RawParam(1, 1, "EKF2_GPS_CTRL", "7", 6),
    ]


def test_read_all_params_returns_public_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("px4_param_tool.api.client.read_all_params", lambda config, progress=None: _raw_params())
    client = PX4ParamClient("COM3")

    params = client.read_all_params()

    assert params["COM_RC_IN_MODE"].value == "1"
    assert params["COM_RC_IN_MODE"].mav_type == 6


def test_get_param_automatically_reads_first(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def fake_read(config: object, progress: object = None) -> list[RawParam]:
        nonlocal calls
        calls += 1
        return _raw_params()

    monkeypatch.setattr("px4_param_tool.api.client.read_all_params", fake_read)
    client = PX4ParamClient("COM3")

    assert client.get_param("EKF2_GPS_CTRL").value == "7"
    assert calls == 1


def test_write_params_builds_requests_and_updates_successful_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("px4_param_tool.api.client.read_all_params", lambda config, progress=None: _raw_params())
    captured = []

    def fake_write(config: object, requests: list[object], progress: object = None) -> list[ParamWriteResult]:
        captured.extend(requests)
        return [
            ParamWriteResult("COM_RC_IN_MODE", "1", "2", "2", 6, ParamWriteStatus.SUCCESS, "写入成功"),
            ParamWriteResult("EKF2_GPS_CTRL", "7", "3", "7", 6, ParamWriteStatus.VALUE_MISMATCH, "值不一致"),
        ]

    monkeypatch.setattr("px4_param_tool.api.client.write_params", fake_write)
    client = PX4ParamClient("COM3")

    result = client.write_params({"COM_RC_IN_MODE": 2, "EKF2_GPS_CTRL": 3})

    assert [request.target_value for request in captured] == ["2", "3"]
    assert result.total == 2
    assert result.succeeded == 1
    assert result.failed == 1
    assert not result.success
    assert client.get_param("COM_RC_IN_MODE").value == "2"
    assert client.get_param("EKF2_GPS_CTRL").value == "7"


def test_write_rejects_unknown_parameter_before_sending(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("px4_param_tool.api.client.read_all_params", lambda config, progress=None: _raw_params())
    client = PX4ParamClient("COM3")

    with pytest.raises(PX4ParameterError, match="不存在参数"):
        client.write_param("NOT_A_PARAM", 1)


def test_write_rejects_invalid_integer_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("px4_param_tool.api.client.read_all_params", lambda config, progress=None: _raw_params())
    client = PX4ParamClient("COM3")

    with pytest.raises(PX4ParameterError, match="目标值无效"):
        client.write_param("COM_RC_IN_MODE", "abc")
