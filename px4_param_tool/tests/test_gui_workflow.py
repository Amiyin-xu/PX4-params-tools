from __future__ import annotations

import os
from pathlib import Path
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from px4_param_tool.core.params_file import read_params_file
from px4_param_tool.ui.main_window import MainWindow
from px4_param_tool.ui.qt_compat import load_qt_binding

ROOT = Path(__file__).resolve().parents[2]
SAMPLE = ROOT / "px4_param_tool" / "tests" / "fixtures" / "px4_sample.params"
_BINDING = load_qt_binding()
_APP = _BINDING.QApplication.instance() or _BINDING.QApplication(sys.argv)
_WINDOWS: list[MainWindow] = []


def _make_window() -> MainWindow:
    window = MainWindow(_BINDING)
    _WINDOWS.append(window)
    window._document = read_params_file(SAMPLE)
    window._original_document = window._document.clone()
    window._target_values = {name: param.value for name, param in window._document.params.items()}
    window._path = SAMPLE
    window._populate_groups()
    window._refresh_modified_list()
    return window


def test_search_filters_parameters() -> None:
    window = _make_window()

    window.expert_check.setChecked(True)
    window.search_edit.setText("gps")

    assert window.table.rowCount() > 0
    visible_names = set(window._visible_names)
    assert "COM_ARM_WO_GPS" in visible_names or "EKF2_GPS_CTRL" in visible_names


def test_modified_panel_tracks_and_reopens_changed_param() -> None:
    window = _make_window()

    window._active_single_name = "COM_RC_IN_MODE"
    window._refresh_table()
    original = window.table.item(0, 2).text()
    new_value = "2" if original != "2" else "3"
    window.table.item(0, 3).setText(new_value)

    assert "COM_RC_IN_MODE" in window._modified_names
    assert window.modified_list.count() == 1

    window.modified_list.setCurrentRow(window._modified_names.index("COM_RC_IN_MODE"))

    assert window._active_single_name == "COM_RC_IN_MODE"
    assert window.table.rowCount() == 1
    assert window.table.item(0, 1).text() == "COM_RC_IN_MODE"
    assert window.table.item(0, 3).text() == new_value

    second_value = "3" if new_value != "3" else "2"
    window.table.item(0, 3).setText(second_value)

    assert window._target_values["COM_RC_IN_MODE"] == second_value
    assert second_value in window.modified_list.item(0).text()


def test_reverting_value_removes_modified_param() -> None:
    window = _make_window()

    window._active_single_name = "COM_RC_IN_MODE"
    window._refresh_table()
    original = window.table.item(0, 2).text()
    new_value = "2" if original != "2" else "3"
    window.table.item(0, 3).setText(new_value)
    assert "COM_RC_IN_MODE" in window._modified_names

    window.table.item(0, 3).setText(original)

    assert "COM_RC_IN_MODE" not in window._modified_names
    assert window.modified_list.count() == 0





def test_load_mavlink_document_resets_state_and_uses_mavlink_source_label() -> None:
    from px4_param_tool.core.param_model import RawParam
    from px4_param_tool.mavlink.document_adapter import mavlink_params_to_document

    window = _make_window()
    document = mavlink_params_to_document([RawParam(1, 1, "COM_RC_IN_MODE", "1", 6)], source="COM3")

    window._load_document(document, path=None, source_label="MAVLink: COM3")

    assert window._path is None
    assert "COM_RC_IN_MODE" in window._target_values
    assert window.status_label.text().startswith("已加载：MAVLink: COM3")


def test_write_result_success_updates_current_value_and_clears_modified_panel() -> None:
    from px4_param_tool.mavlink.param_writer import ParamWriteResult, ParamWriteStatus

    window = _make_window()
    window._active_single_name = "COM_RC_IN_MODE"
    window._refresh_table()
    original = window.table.item(0, 2).text()
    new_value = "2" if original != "2" else "3"
    window.table.item(0, 3).setText(new_value)
    assert "COM_RC_IN_MODE" in window._modified_names

    result = ParamWriteResult(
        name="COM_RC_IN_MODE",
        current_value=original,
        target_value=new_value,
        confirmed_value=new_value,
        mav_type=6,
        status=ParamWriteStatus.SUCCESS,
        message="写入成功",
    )
    window._handle_write_results([result], show_dialog=False)

    assert window._document.params["COM_RC_IN_MODE"].value == new_value
    assert window._original_document.params["COM_RC_IN_MODE"].value == new_value
    assert "COM_RC_IN_MODE" not in window._modified_names
    assert window.modified_list.count() == 0


def test_write_result_failure_keeps_modified_param() -> None:
    from px4_param_tool.mavlink.param_writer import ParamWriteResult, ParamWriteStatus

    window = _make_window()
    window._active_single_name = "COM_RC_IN_MODE"
    window._refresh_table()
    original = window.table.item(0, 2).text()
    new_value = "2" if original != "2" else "3"
    window.table.item(0, 3).setText(new_value)

    result = ParamWriteResult(
        name="COM_RC_IN_MODE",
        current_value=original,
        target_value=new_value,
        confirmed_value=original,
        mav_type=6,
        status=ParamWriteStatus.VALUE_MISMATCH,
        message="飞控回传值不一致",
    )
    window._handle_write_results([result], show_dialog=False)

    assert window._document.params["COM_RC_IN_MODE"].value == original
    assert "COM_RC_IN_MODE" in window._modified_names
    assert window.modified_list.count() == 1



