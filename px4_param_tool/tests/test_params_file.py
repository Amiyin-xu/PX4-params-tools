from __future__ import annotations

from pathlib import Path

import pytest

from px4_param_tool.core.params_file import ParamsFileError, read_params_file, write_params_file

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "px4_param_tool" / "tests" / "fixtures" / "px4_sample.params"


def test_read_px4_params_file() -> None:
    document = read_params_file(SAMPLE)

    assert document.is_px4
    assert document.headers["Stack"] == "PX4 Pro"
    assert document.headers["Vehicle"] == "Quadrotor"
    assert len(document.params) == 5
    assert document.params["BAT1_N_CELLS"].value == "4"
    assert document.params["RTL_RETURN_ALT"].mav_type == 9


def test_write_params_file_round_trip(tmp_path: Path) -> None:
    document = read_params_file(SAMPLE)
    document.set_value("RTL_RETURN_ALT", "50.000000000000000000")
    output = tmp_path / "round_trip.params"

    write_params_file(document, output)
    reloaded = read_params_file(output)

    assert reloaded.is_px4
    assert len(reloaded.params) == 5
    assert reloaded.params["RTL_RETURN_ALT"].value == "50.000000000000000000"


def test_reject_non_px4_file(tmp_path: Path) -> None:
    path = tmp_path / "ardu.params"
    path.write_text("# Stack: ArduPilot\n1\t1\tFOO\t1\t6\n", encoding="utf-8")

    with pytest.raises(ParamsFileError):
        read_params_file(path)
