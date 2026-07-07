from __future__ import annotations

from pathlib import Path
import queue
import threading
from typing import Any

from px4_param_tool.core.param_diff import build_param_diffs
from px4_param_tool.core.param_enum import format_value_label, load_enum_map, render_value_help
from px4_param_tool.core.param_model import ParamMeta, load_param_meta
from px4_param_tool.core.params_file import ParamsDocument, read_params_file, write_params_file
from px4_param_tool.core.report_generator import write_diff_report
from px4_param_tool.mavlink.document_adapter import mavlink_params_to_document
from px4_param_tool.mavlink.param_reader import MavlinkConnectionConfig, read_all_params
from px4_param_tool.mavlink.param_writer import ParamWriteRequest, ParamWriteResult, write_params
from px4_param_tool.ui.qt_compat import load_qt_binding

PROFILE_PATH = Path(__file__).resolve().parents[1] / "profiles" / "px4_param_profile.json"
ENUM_MAP_PATH = Path(__file__).resolve().parents[1] / "profiles" / "px4_enum_map.json"


def run(argv: list[str]) -> int:
    try:
        binding = load_qt_binding()
    except ImportError as exc:
        raise SystemExit(str(exc)) from exc

    app = binding.QApplication(argv)
    window = MainWindow(binding)
    window.resize(1500, 820)
    window.show()
    return app.exec()


class MainWindow:
    def __init__(self, binding: Any) -> None:
        self._qt = binding.Qt
        self._qcolor = binding.QColor
        self._file_dialog = binding.QFileDialog
        self._message_box = binding.QMessageBox
        self._table_item = binding.QTableWidgetItem
        self._document: ParamsDocument | None = None
        self._original_document: ParamsDocument | None = None
        self._path: Path | None = None
        self._metas = load_param_meta(PROFILE_PATH)
        self._enum_map = load_enum_map(ENUM_MAP_PATH)
        self._visible_names: list[str] = []
        self._modified_names: list[str] = []
        self._target_values: dict[str, str] = {}
        self._active_single_name: str | None = None
        self._mavlink_queue: queue.Queue[tuple[Any, ...]] = queue.Queue()
        self._mavlink_thread: threading.Thread | None = None

        self.window = binding.QMainWindow()
        self.window.setWindowTitle(f"PX4 参数配置助手 Demo ({binding.name})")

        root = binding.QWidget()
        layout = binding.QVBoxLayout(root)
        toolbar = binding.QHBoxLayout()

        self.open_button = binding.QPushButton("打开")
        self.save_button = binding.QPushButton("保存")
        self.save_as_button = binding.QPushButton("另存为")
        self.report_button = binding.QPushButton("导出差异报告")
        self.connection_combo = binding.QComboBox()
        self.connection_combo.addItems(["串口", "UDP监听", "TCP"])
        self.connection_edit = binding.QLineEdit("COM3")
        self.connection_edit.setMinimumWidth(170)
        self.baud_spin = binding.QSpinBox()
        self.baud_spin.setRange(1200, 921600)
        self.baud_spin.setValue(115200)
        self.baud_spin.setSingleStep(57600)
        self.read_mavlink_button = binding.QPushButton("读取飞控参数")
        self.write_mavlink_button = binding.QPushButton("一键导入")
        self.progress_bar = binding.QProgressBar()
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(0)
        self.progress_bar.setMaximumWidth(180)
        self.expert_check = binding.QCheckBox("专家模式")
        self.search_edit = binding.QLineEdit()
        self.search_edit.setPlaceholderText("搜索参数名 / 中文名 / 分组 / 说明")
        self.search_edit.setMinimumWidth(260)
        self.status_label = binding.QLabel("未打开文件")

        toolbar.addWidget(self.open_button)
        toolbar.addWidget(self.save_button)
        toolbar.addWidget(self.save_as_button)
        toolbar.addWidget(self.report_button)
        toolbar.addWidget(binding.QLabel("连接"))
        toolbar.addWidget(self.connection_combo)
        toolbar.addWidget(self.connection_edit)
        toolbar.addWidget(binding.QLabel("波特率"))
        toolbar.addWidget(self.baud_spin)
        toolbar.addWidget(self.read_mavlink_button)
        toolbar.addWidget(self.write_mavlink_button)
        toolbar.addWidget(self.progress_bar)
        toolbar.addWidget(self.expert_check)
        toolbar.addWidget(binding.QLabel("搜索"))
        toolbar.addWidget(self.search_edit)
        toolbar.addStretch(1)
        toolbar.addWidget(self.status_label)

        content = binding.QHBoxLayout()
        left_panel = binding.QVBoxLayout()
        self.group_title = binding.QLabel("参数分组")
        self.group_list = binding.QListWidget()
        self.group_list.setMaximumWidth(300)
        self.modified_title = binding.QLabel("已修改参数 (0)")
        self.modified_list = binding.QListWidget()
        self.modified_list.setMaximumWidth(300)
        self.modified_list.setMinimumHeight(180)

        left_panel.addWidget(self.group_title)
        left_panel.addWidget(self.group_list, 2)
        left_panel.addWidget(self.modified_title)
        left_panel.addWidget(self.modified_list, 1)

        table_panel = binding.QVBoxLayout()
        self.table = binding.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["中文名", "参数名", "当前值", "目标值", "单位", "风险", "说明"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)

        self.value_help_label = binding.QLabel("选中带枚举/位掩码的参数后，这里会显示每个值对应的功能。")
        self.value_help_label.setWordWrap(True)
        self.value_help_label.setMinimumHeight(150)
        self.value_help_label.setStyleSheet("QLabel { background: #f7f7f7; border: 1px solid #d0d0d0; padding: 8px; }")

        table_panel.addWidget(self.table, 1)
        table_panel.addWidget(self.value_help_label)

        content.addLayout(left_panel)
        content.addLayout(table_panel, 1)
        layout.addLayout(toolbar)
        layout.addLayout(content, 1)

        self.window.setCentralWidget(root)

        self.open_button.clicked.connect(self._open_file)
        self.save_button.clicked.connect(self._save)
        self.save_as_button.clicked.connect(self._save_as)
        self.report_button.clicked.connect(self._export_report)
        self.read_mavlink_button.clicked.connect(self._read_mavlink_params)
        self.write_mavlink_button.clicked.connect(self._write_modified_params)
        self.connection_combo.currentTextChanged.connect(self._connection_type_changed)
        self.group_list.currentTextChanged.connect(self._group_selected)
        self.modified_list.currentRowChanged.connect(self._modified_selected)
        self.expert_check.stateChanged.connect(self._expert_mode_changed)
        self.search_edit.textChanged.connect(self._search_changed)
        self.table.itemChanged.connect(self._target_changed)
        self.table.itemSelectionChanged.connect(self._update_value_help)
        self._mavlink_timer = binding.QTimer(self.window)
        self._mavlink_timer.setInterval(100)
        self._mavlink_timer.timeout.connect(self._poll_mavlink_queue)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.window, name)

    def _connection_type_changed(self) -> None:
        connection_type = self.connection_combo.currentText()
        if connection_type == "串口":
            self.connection_edit.setText("COM3")
            self.baud_spin.setEnabled(True)
        elif connection_type == "UDP监听":
            self.connection_edit.setText("udpin:0.0.0.0:14550")
            self.baud_spin.setEnabled(False)
        else:
            self.connection_edit.setText("tcp:127.0.0.1:5760")
            self.baud_spin.setEnabled(False)

    def _write_modified_params(self) -> None:
        if self._mavlink_thread and self._mavlink_thread.is_alive():
            return
        if not self._document:
            self._message_box.information(self.window, "没有可导入内容", "请先读取飞控参数或打开参数文件。")
            return

        requests = self._build_write_requests()
        if not requests:
            self._message_box.information(self.window, "没有可导入内容", "当前没有已修改参数。")
            return
        if not self._confirm_write_requests(requests):
            return

        endpoint = self.connection_edit.text().strip()
        if not endpoint:
            self._message_box.warning(self.window, "连接配置错误", "请填写 MAVLink 连接地址，例如 COM3 或 udpin:0.0.0.0:14550。")
            return

        config = MavlinkConnectionConfig(endpoint=endpoint, baud=int(self.baud_spin.value()))
        self.read_mavlink_button.setEnabled(False)
        self.write_mavlink_button.setEnabled(False)
        self.progress_bar.setRange(0, len(requests))
        self.progress_bar.setValue(0)
        self.status_label.setText("正在导入已修改参数...")

        def worker() -> None:
            try:
                results = write_params(config, requests, progress=lambda current, total, message: self._mavlink_queue.put(("write_progress", current, total, message)))
                self._mavlink_queue.put(("write_done", results))
            except Exception as exc:
                self._mavlink_queue.put(("write_error", str(exc)))

        self._mavlink_thread = threading.Thread(target=worker, name="px4-param-mavlink-writer", daemon=True)
        self._mavlink_thread.start()
        self._mavlink_timer.start()

    def _build_write_requests(self) -> list[ParamWriteRequest]:
        if not self._document:
            return []

        from px4_param_tool.core.param_validation import validate_value

        requests: list[ParamWriteRequest] = []
        for name in self._modified_names:
            if name not in self._document.params or name not in self._metas:
                continue
            param = self._document.params[name]
            target = self._target_values.get(name, param.value)
            validation = validate_value(target, self._metas[name], param.mav_type)
            if not validation.ok:
                self._message_box.warning(self.window, "参数校验失败", validation.message)
                return []
            requests.append(ParamWriteRequest(name=name, current_value=self._original_value(name), target_value=target, mav_type=param.mav_type, component_id=param.component_id))
        return requests

    def _confirm_write_requests(self, requests: list[ParamWriteRequest]) -> bool:
        lines = ["即将通过 MAVLink 写入以下参数：", ""]
        lines.extend(f"{request.name}: {request.current_value} -> {request.target_value}" for request in requests)
        lines.extend(["", "确认后将逐项写入飞控，并等待飞控回传确认。是否继续？"])
        yes = self._standard_button("Yes")
        no = self._standard_button("No")
        result = self._message_box.question(self.window, "确认导入到飞控", "\n".join(lines), yes | no, no)
        return result == yes

    def _standard_button(self, name: str) -> Any:
        standard_button = getattr(self._message_box, "StandardButton", None)
        if standard_button is not None:
            return getattr(standard_button, name)
        return getattr(self._message_box, name)
    def _read_mavlink_params(self) -> None:
        if self._mavlink_thread and self._mavlink_thread.is_alive():
            return

        endpoint = self.connection_edit.text().strip()
        if not endpoint:
            self._message_box.warning(self.window, "连接配置错误", "请填写 MAVLink 连接地址，例如 COM3 或 udpin:0.0.0.0:14550。")
            return

        config = MavlinkConnectionConfig(endpoint=endpoint, baud=int(self.baud_spin.value()))
        self.read_mavlink_button.setEnabled(False)
        self.write_mavlink_button.setEnabled(False)
        self.progress_bar.setRange(0, 0)
        self.status_label.setText("正在读取飞控参数...")

        def worker() -> None:
            try:
                params = read_all_params(config, progress=lambda current, total, message: self._mavlink_queue.put(("progress", current, total, message)))
                document = mavlink_params_to_document(params, source=endpoint)
                self._mavlink_queue.put(("done", document, endpoint))
            except Exception as exc:
                self._mavlink_queue.put(("error", str(exc)))

        self._mavlink_thread = threading.Thread(target=worker, name="px4-param-mavlink-reader", daemon=True)
        self._mavlink_thread.start()
        self._mavlink_timer.start()

    def _poll_mavlink_queue(self) -> None:
        while not self._mavlink_queue.empty():
            event = self._mavlink_queue.get_nowait()
            kind = event[0]
            if kind == "progress":
                _, current, total, message = event
                if total:
                    self.progress_bar.setRange(0, int(total))
                    self.progress_bar.setValue(min(int(current), int(total)))
                else:
                    self.progress_bar.setRange(0, 0)
                self.status_label.setText(str(message))
            elif kind == "done":
                _, document, endpoint = event
                self._load_document(document, path=None, source_label=f"MAVLink: {endpoint}")
                self.progress_bar.setRange(0, max(1, len(document.params)))
                self.progress_bar.setValue(len(document.params))
                self.status_label.setText(f"已从飞控读取 {len(document.params)} 个参数：{endpoint}")
                self.read_mavlink_button.setEnabled(True)
                self.write_mavlink_button.setEnabled(True)
                self._mavlink_timer.stop()
            elif kind == "write_progress":
                _, current, total, message = event
                self.progress_bar.setRange(0, int(total))
                self.progress_bar.setValue(min(int(current), int(total)))
                self.status_label.setText(str(message))
            elif kind == "write_done":
                _, results = event
                self._handle_write_results(results)
                self.read_mavlink_button.setEnabled(True)
                self.write_mavlink_button.setEnabled(True)
                self._mavlink_timer.stop()
            elif kind == "write_error":
                _, message = event
                self.progress_bar.setRange(0, 1)
                self.progress_bar.setValue(0)
                self.status_label.setText("导入到飞控失败")
                self.read_mavlink_button.setEnabled(True)
                self.write_mavlink_button.setEnabled(True)
                self._mavlink_timer.stop()
                self._message_box.critical(self.window, "导入到飞控失败", str(message))
            elif kind == "error":
                _, message = event
                self.progress_bar.setRange(0, 1)
                self.progress_bar.setValue(0)
                self.status_label.setText("读取飞控参数失败")
                self.read_mavlink_button.setEnabled(True)
                self.write_mavlink_button.setEnabled(True)
                self._mavlink_timer.stop()
                self._message_box.critical(self.window, "读取飞控参数失败", str(message))
    def _handle_write_results(self, results: list[ParamWriteResult], *, show_dialog: bool = True) -> None:
        success_count = 0
        for result in results:
            if not result.ok or not self._document:
                continue
            success_count += 1
            confirmed = result.confirmed_value or result.target_value
            if result.name in self._document.params:
                self._document.set_value(result.name, confirmed)
            if self._original_document and result.name in self._original_document.params:
                self._original_document.set_value(result.name, confirmed)
            self._target_values[result.name] = confirmed

        self._refresh_modified_list()
        self._refresh_table()
        self.progress_bar.setRange(0, max(1, len(results)))
        self.progress_bar.setValue(len(results))
        failed_count = len(results) - success_count
        self.status_label.setText(f"导入完成：成功 {success_count}，失败 {failed_count}")
        if show_dialog:
            self._message_box.information(self.window, "导入结果", self._format_write_results(results))

    def _format_write_results(self, results: list[ParamWriteResult]) -> str:
        success = [result for result in results if result.ok]
        failed = [result for result in results if not result.ok]
        lines = [f"写入完成：成功 {len(success)}，失败 {len(failed)}", ""]
        if success:
            lines.append("成功：")
            lines.extend(f"{result.name}: {result.current_value} -> {result.confirmed_value or result.target_value}" for result in success)
            lines.append("")
        if failed:
            lines.append("失败：")
            lines.extend(f"{result.name}: {result.current_value} -> {result.target_value}，{result.message}" for result in failed)
        return "\n".join(lines).strip()
    def _open_file(self) -> None:
        path, _ = self._file_dialog.getOpenFileName(self.window, "打开 PX4 参数文件", "", "PX4 Params (*.params);;All Files (*)")
        if not path:
            return
        try:
            document = read_params_file(path)
        except Exception as exc:
            self._message_box.critical(self.window, "打开失败", str(exc))
            return

        self._load_document(document, path=Path(path), source_label=Path(path).name)

    def _load_document(self, document: ParamsDocument, *, path: Path | None, source_label: str) -> None:
        self._document = document
        self._original_document = document.clone()
        self._target_values = {name: param.value for name, param in document.params.items()}
        self._modified_names = []
        self._active_single_name = None
        self._path = path
        self.search_edit.clear()
        self.modified_list.clear()
        self._populate_groups()
        self._refresh_modified_list()
        self.status_label.setText(f"已加载：{source_label}，参数 {len(document.params)} 个")

    def _populate_groups(self) -> None:
        self.group_list.blockSignals(True)
        self.group_list.clear()
        groups: list[str] = []
        for name, meta in self._metas.items():
            if not self._should_show(meta):
                continue
            if self._document and name not in self._document.params:
                continue
            if meta.group not in groups:
                groups.append(meta.group)

        self.group_list.addItems(groups)
        if groups:
            self.group_list.setCurrentRow(0)
        self.group_list.blockSignals(False)
        self._refresh_table()

    def _group_selected(self) -> None:
        self._active_single_name = None
        self.modified_list.blockSignals(True)
        self.modified_list.clearSelection()
        self.modified_list.blockSignals(False)
        self._refresh_table()

    def _expert_mode_changed(self) -> None:
        self._populate_groups()
        self._refresh_modified_list()

    def _search_changed(self) -> None:
        self._active_single_name = None
        self.modified_list.blockSignals(True)
        self.modified_list.clearSelection()
        self.modified_list.blockSignals(False)
        self._refresh_table()

    def _modified_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._modified_names):
            return
        name = self._modified_names[row]
        if name not in self._metas:
            return
        self._active_single_name = name
        self._refresh_table()

    def _refresh_table(self) -> None:
        if not self._document:
            return

        self.table.blockSignals(True)
        self.table.setRowCount(0)
        self._visible_names = []

        for name in self._names_for_current_view():
            meta = self._metas[name]
            param = self._document.params[name]
            row = self.table.rowCount()
            self.table.insertRow(row)
            target_value = self._target_values.get(name, param.value)
            values = [
                meta.name_cn,
                name,
                param.value,
                target_value,
                meta.unit or "",
                meta.risk_level,
                meta.description_cn,
            ]
            for column, value in enumerate(values):
                item = self._table_item(value)
                if column != 3:
                    item.setFlags(item.flags() & ~self._qt.ItemIsEditable)
                if column == 3 and self._is_modified(name):
                    item.setBackground(self._qcolor("#fff0b3"))
                self.table.setItem(row, column, item)
            self._visible_names.append(name)

        self.table.resizeColumnsToContents()
        self.table.blockSignals(False)
        self._update_value_help()
        self._update_status()

    def _target_changed(self, item: Any) -> None:
        if item.column() != 3:
            return
        if item.row() >= len(self._visible_names):
            return

        name = self._visible_names[item.row()]
        self._target_values[name] = item.text()
        if self._is_modified(name):
            item.setBackground(self._qcolor("#fff0b3"))
        else:
            item.setBackground(self._qcolor("#ffffff"))

        if self._active_single_name == name and not self._is_modified(name):
            self._active_single_name = None

        self._refresh_modified_list()
        self._update_value_help()
        self._update_status()

    def _save(self) -> None:
        if not self._document:
            return
        if not self._path:
            self._save_as()
            return
        if self._apply_table_values():
            write_params_file(self._document, self._path)
            self.status_label.setText(f"已保存：{self._path.name}，已修改 {len(self._modified_names)} 项")

    def _save_as(self) -> None:
        if not self._document:
            return
        path, _ = self._file_dialog.getSaveFileName(self.window, "另存为 PX4 参数文件", "", "PX4 Params (*.params);;All Files (*)")
        if not path:
            return
        if self._apply_table_values():
            self._path = Path(path)
            write_params_file(self._document, self._path)
            self.status_label.setText(f"已保存：{self._path.name}，已修改 {len(self._modified_names)} 项")

    def _export_report(self) -> None:
        if not self._document:
            return
        if not self._apply_table_values():
            return
        current = self._original_document.params if self._original_document else self._document.params
        diffs = build_param_diffs(current, self._document.params, self._metas, expert_mode=self.expert_check.isChecked(), include_unchanged=False)
        path, _ = self._file_dialog.getSaveFileName(self.window, "导出差异报告", "diff_report.md", "Markdown (*.md);;All Files (*)")
        if not path:
            return
        write_diff_report(diffs, path, source_path=str(self._path or ""))
        self.status_label.setText(f"已导出报告：{Path(path).name}，已修改 {len(self._modified_names)} 项")

    def _apply_table_values(self) -> bool:
        if not self._document:
            return False

        from px4_param_tool.core.param_validation import validate_value

        for name, value in self._target_values.items():
            if name not in self._metas or name not in self._document.params:
                continue
            meta = self._metas[name]
            param = self._document.params[name]
            validation = validate_value(value, meta, param.mav_type)
            if not validation.ok:
                self._message_box.warning(self.window, "参数校验失败", validation.message)
                return False
            self._document.set_value(name, value)
        return True

    def _names_for_current_view(self) -> list[str]:
        if not self._document:
            return []

        if self._active_single_name:
            name = self._active_single_name
            if name in self._metas and name in self._document.params:
                return [name]
            return []

        query = self.search_edit.text().strip().lower()
        if query:
            return [
                name for name, meta in self._metas.items()
                if name in self._document.params and self._should_show(meta) and self._matches_search(name, meta, query)
            ]

        group = self.group_list.currentItem().text() if self.group_list.currentItem() else ""
        return [
            name for name, meta in self._metas.items()
            if meta.group == group and name in self._document.params and self._should_show(meta)
        ]

    def _matches_search(self, name: str, meta: ParamMeta, query: str) -> bool:
        haystacks = [name, meta.name_cn, meta.group, meta.description_cn, meta.risk_level]
        enum_info = self._enum_map.get(name)
        if enum_info:
            haystacks.append(enum_info.description_cn)
            haystacks.extend(value.label_cn for value in enum_info.values.values())
            haystacks.extend(value.label_en for value in enum_info.values.values())
        return any(query in item.lower() for item in haystacks if item)

    def _refresh_modified_list(self) -> None:
        if not self._document:
            return

        selected_name = self._active_single_name
        self._modified_names = [
            name for name in self._metas
            if name in self._document.params and self._is_modified(name)
        ]

        self.modified_list.blockSignals(True)
        self.modified_list.clear()
        for name in self._modified_names:
            meta = self._metas[name]
            original = self._original_value(name)
            target = self._target_values.get(name, original)
            self.modified_list.addItem(f"{meta.name_cn}\n{name}: {original} -> {target}")
        self.modified_title.setText(f"已修改参数 ({len(self._modified_names)})")
        if selected_name in self._modified_names:
            self.modified_list.setCurrentRow(self._modified_names.index(selected_name))
        self.modified_list.blockSignals(False)

    def _is_modified(self, name: str) -> bool:
        return self._target_values.get(name, self._original_value(name)) != self._original_value(name)

    def _original_value(self, name: str) -> str:
        if self._original_document and name in self._original_document.params:
            return self._original_document.params[name].value
        if self._document and name in self._document.params:
            return self._document.params[name].value
        return ""

    def _should_show(self, meta: ParamMeta) -> bool:
        if meta.expert and not self.expert_check.isChecked():
            return False
        return meta.default_visible or self.expert_check.isChecked()

    def _format_value_label(self, name: str, value: str) -> str:
        if name not in self._enum_map:
            return ""
        return format_value_label(name, value, self._enum_map)

    def _update_value_help(self) -> None:
        selected = self.table.selectedItems()
        if not selected:
            self.value_help_label.setText("选中带枚举/位掩码的参数后，这里会显示每个值对应的功能。")
            return

        row = selected[0].row()
        if row >= len(self._visible_names):
            return
        name = self._visible_names[row]
        meta = self._metas[name]
        current = self._document.params[name].value if self._document and name in self._document.params else ""
        target = self._target_values.get(name, current)
        help_text = render_value_help(name, self._enum_map)
        self.value_help_label.setText(
            f"{meta.name_cn} / {name}\n"
            f"当前：{current}  {self._format_value_label(name, current)}\n"
            f"目标：{target}  {self._format_value_label(name, target)}\n\n"
            f"{help_text}"
        )

    def _update_status(self) -> None:
        if not self._document:
            self.status_label.setText("未打开文件")
            return
        source = self._path.name if self._path else "MAVLink"
        self.status_label.setText(
            f"{source}，参数 {len(self._document.params)} 个，显示 {len(self._visible_names)} 项，已修改 {len(self._modified_names)} 项"
        )









