from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class QtBinding:
    name: str
    Qt: Any
    QTimer: Any
    QColor: Any
    QApplication: Any
    QCheckBox: Any
    QComboBox: Any
    QFileDialog: Any
    QHBoxLayout: Any
    QLabel: Any
    QLineEdit: Any
    QListWidget: Any
    QMainWindow: Any
    QMessageBox: Any
    QProgressBar: Any
    QPushButton: Any
    QSpinBox: Any
    QTableWidget: Any
    QTableWidgetItem: Any
    QVBoxLayout: Any
    QWidget: Any


def load_qt_binding() -> QtBinding:
    errors: list[str] = []

    for name in ("PyQt6", "PyQt5", "PySide6"):
        try:
            return _load_binding(name)
        except ImportError as exc:
            errors.append(f"{name}: {exc}")

    message = "无法加载 Qt GUI 后端。\n" + "\n".join(errors)
    raise ImportError(message)


def _load_binding(name: str) -> QtBinding:
    if name == "PySide6":
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget
    elif name == "PyQt6":
        from PyQt6.QtCore import Qt, QTimer
        from PyQt6.QtGui import QColor
        from PyQt6.QtWidgets import QApplication, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget
    else:
        from PyQt5.QtCore import Qt, QTimer
        from PyQt5.QtGui import QColor
        from PyQt5.QtWidgets import QApplication, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox, QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget

    return QtBinding(
        name=name,
        Qt=Qt,
        QTimer=QTimer,
        QColor=QColor,
        QApplication=QApplication,
        QCheckBox=QCheckBox,
        QComboBox=QComboBox,
        QFileDialog=QFileDialog,
        QHBoxLayout=QHBoxLayout,
        QLabel=QLabel,
        QLineEdit=QLineEdit,
        QListWidget=QListWidget,
        QMainWindow=QMainWindow,
        QMessageBox=QMessageBox,
        QProgressBar=QProgressBar,
        QPushButton=QPushButton,
        QSpinBox=QSpinBox,
        QTableWidget=QTableWidget,
        QTableWidgetItem=QTableWidgetItem,
        QVBoxLayout=QVBoxLayout,
        QWidget=QWidget,
    )
