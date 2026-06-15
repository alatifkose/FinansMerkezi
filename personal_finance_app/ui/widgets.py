"""Ortak UI bileşenleri."""

from typing import Callable, List, Optional

from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ui.theme import COLORS, STATUS_COLORS
from utils.date_utils import format_date, parse_date, today
from utils.money_utils import format_money


def show_error(parent, title: str, message: str) -> None:
    QMessageBox.critical(parent, title, message)


def show_info(parent, title: str, message: str) -> None:
    QMessageBox.information(parent, title, message)


def show_warning(parent, title: str, message: str) -> None:
    QMessageBox.warning(parent, title, message)


def confirm_delete(parent, item_name: str = "kayıt") -> bool:
    reply = QMessageBox.question(
        parent,
        "Silme Onayı",
        f"Bu {item_name} silinecek. Emin misiniz?",
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    return reply == QMessageBox.Yes


def confirm_action(parent, title: str, message: str) -> bool:
    reply = QMessageBox.question(
        parent, title, message, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
    )
    return reply == QMessageBox.Yes


class SummaryCard(QFrame):
    def __init__(
        self,
        title: str,
        value: str = "0,00 TL",
        value_class: str = "card-value",
        parent=None,
    ):
        super().__init__(parent)
        self.setProperty("class", "card")
        self.setStyleSheet(
            f"""
            QFrame {{
                background-color: {COLORS['bg_card']};
                border: 1px solid {COLORS['border']};
                border-radius: 10px;
            }}
            """
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        self.title_label = QLabel(title)
        self.title_label.setProperty("class", "card-title")
        self.title_label.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 12px;")

        self.value_label = QLabel(value)
        self._set_value_style(value_class)

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def _set_value_style(self, value_class: str) -> None:
        color_map = {
            "card-value": COLORS["text_primary"],
            "card-value-success": COLORS["success"],
            "card-value-danger": COLORS["danger"],
            "card-value-accent": COLORS["accent"],
        }
        color = color_map.get(value_class, COLORS["text_primary"])
        self.value_label.setStyleSheet(
            f"color: {color}; font-size: 20px; font-weight: bold;"
        )

    def set_value(self, value: str, value_class: str = "card-value") -> None:
        self.value_label.setText(value)
        self._set_value_style(value_class)


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 8)
        layout.setSpacing(4)

        title_label = QLabel(title)
        title_label.setStyleSheet(
            f"font-size: 22px; font-weight: bold; color: {COLORS['text_primary']};"
        )
        layout.addWidget(title_label)

        if subtitle:
            sub = QLabel(subtitle)
            sub.setStyleSheet(f"color: {COLORS['text_secondary']}; font-size: 13px;")
            layout.addWidget(sub)


class ActionBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 8)
        self.layout.setSpacing(8)
        self.layout.addStretch()

    def add_button(self, text: str, callback: Callable, style: str = "") -> QPushButton:
        btn = QPushButton(text)
        if style:
            btn.setProperty("class", style)
        btn.clicked.connect(callback)
        self.layout.insertWidget(self.layout.count() - 1, btn)
        return btn

    def add_widget(self, widget: QWidget) -> None:
        self.layout.insertWidget(self.layout.count() - 1, widget)


def create_table(headers: List[str], parent=None, sortable: bool = False) -> QTableWidget:
    table = QTableWidget(parent)
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QTableWidget.SelectRows)
    table.setSelectionMode(QTableWidget.SingleSelection)
    table.setEditTriggers(QTableWidget.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setStretchLastSection(True)
    if sortable:
        table.setSortingEnabled(True)
        table.horizontalHeader().setSortIndicatorShown(True)
    return table


class SortableTableItem(QTableWidgetItem):
    """Para ve sayı formatlı hücrelerde doğru sıralama için."""

    def __init__(self, text: str, sort_value=None):
        super().__init__(text)
        self.setFlags(self.flags() & ~Qt.ItemIsEditable)
        if sort_value is not None:
            self.setData(Qt.UserRole, sort_value)

    def __lt__(self, other):
        if isinstance(other, QTableWidgetItem):
            self_val = self.data(Qt.UserRole)
            other_val = other.data(Qt.UserRole)
            if self_val is not None and other_val is not None:
                try:
                    return self_val < other_val
                except TypeError:
                    return str(self_val) < str(other_val)
        return super().__lt__(other)


def set_table_row(
    table: QTableWidget,
    row: int,
    values: List,
    status_col: int = -1,
    sort_values: Optional[List] = None,
) -> None:
    was_sorting = table.isSortingEnabled()
    if was_sorting:
        table.setSortingEnabled(False)

    table.insertRow(row)
    for col, val in enumerate(values):
        sort_val = sort_values[col] if sort_values and col < len(sort_values) else None
        if sort_val is not None:
            item = SortableTableItem(str(val) if val is not None else "", sort_val)
        else:
            item = QTableWidgetItem(str(val) if val is not None else "")
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        if status_col >= 0 and col == status_col:
            color = STATUS_COLORS.get(str(val), COLORS["text_primary"])
            item.setForeground(QColor(color))
        table.setItem(row, col, item)

    if was_sorting:
        table.setSortingEnabled(True)


def clear_table(table: QTableWidget) -> None:
    was_sorting = table.isSortingEnabled()
    if was_sorting:
        table.setSortingEnabled(False)
    table.setRowCount(0)
    if was_sorting:
        table.setSortingEnabled(True)


def get_selected_row_id(table: QTableWidget, id_col: int = 0) -> Optional[int]:
    row = table.currentRow()
    if row < 0:
        return None
    item = table.item(row, id_col)
    if item and item.text():
        try:
            return int(item.text())
        except ValueError:
            return None
    return None


def validate_date_edit(
    parent, date_edit: QDateEdit, label: str, allow_empty: bool = True
) -> bool:
    text = date_edit.lineEdit().text().strip()
    if allow_empty and (not text or text == "—"):
        return True
    if not text:
        if allow_empty:
            return True
        show_error(parent, "Hata", f"{label} zorunludur.")
        return False
    if parse_date(text) is None:
        show_error(
            parent,
            "Hata",
            f"{label} geçersiz. Lütfen gg.AA.yyyy formatında girin.",
        )
        return False
    return True


def create_date_edit(default_date=None, allow_empty: bool = True):
    de = QDateEdit()
    de.setCalendarPopup(True)
    de.setDisplayFormat("dd.MM.yyyy")
    de.setKeyboardTracking(True)
    de.setMinimumDate(QDate(1900, 1, 1))
    if default_date:
        de.setDate(QDate(default_date.year, default_date.month, default_date.day))
    elif allow_empty:
        de.setDate(QDate(1900, 1, 1))
        de.setSpecialValueText("—")
    else:
        d = today()
        de.setDate(QDate(d.year, d.month, d.day))
    return de


def date_from_edit(date_edit: QDateEdit, allow_empty: bool = True):
    from datetime import date
    qd = date_edit.date()
    d = date(qd.year(), qd.month(), qd.day())
    if allow_empty and d == date(1900, 1, 1):
        return None
    return d


def create_day_spin(default_day: Optional[int] = None) -> QSpinBox:
    spin = QSpinBox()
    spin.setRange(1, 31)
    spin.setSuffix(". gün")
    spin.setValue(default_day if default_day else 1)
    return spin


def create_money_spin(max_val: float = 999999999.99) -> QDoubleSpinBox:
    spin = QDoubleSpinBox()
    spin.setRange(0, max_val)
    spin.setDecimals(2)
    spin.setSuffix(" TL")
    spin.setGroupSeparatorShown(True)
    return spin


class FormDialog(QDialog):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        self.form = QFormLayout()
        self.form.setSpacing(12)
        self.fields = {}

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(self.form)
        layout.addWidget(buttons)

    def add_line(self, key: str, label: str, value: str = "") -> QLineEdit:
        w = QLineEdit(value)
        self.form.addRow(label, w)
        self.fields[key] = w
        return w

    def add_text(self, key: str, label: str, value: str = "") -> QTextEdit:
        w = QTextEdit()
        w.setPlainText(value)
        w.setMaximumHeight(80)
        self.form.addRow(label, w)
        self.fields[key] = w
        return w

    def add_combo(self, key: str, label: str, items: List[str], current: str = "") -> QComboBox:
        w = QComboBox()
        w.addItems(items)
        if current:
            idx = w.findText(current)
            if idx >= 0:
                w.setCurrentIndex(idx)
        self.form.addRow(label, w)
        self.fields[key] = w
        return w

    def add_date(self, key: str, label: str, default_date=None) -> QDateEdit:
        w = create_date_edit(default_date)
        self.form.addRow(label, w)
        self.fields[key] = w
        return w

    def add_day_spin(self, key: str, label: str, value: Optional[int] = None) -> QSpinBox:
        w = create_day_spin(value)
        self.form.addRow(label, w)
        self.fields[key] = w
        return w

    def add_money(self, key: str, label: str, value: float = 0.0) -> QDoubleSpinBox:
        w = create_money_spin()
        w.setValue(value)
        self.form.addRow(label, w)
        self.fields[key] = w
        return w

    def get_line(self, key: str) -> str:
        return self.fields[key].text().strip()

    def get_text(self, key: str) -> str:
        return self.fields[key].toPlainText().strip()

    def get_combo(self, key: str) -> str:
        return self.fields[key].currentText()

    def get_date(self, key: str, allow_empty: bool = True):
        return date_from_edit(self.fields[key], allow_empty=allow_empty)

    def get_day(self, key: str) -> int:
        return self.fields[key].value()

    def validate_dates(self, parent, *fields: tuple) -> bool:
        for key, label in fields:
            if not validate_date_edit(parent, self.fields[key], label):
                return False
        return True

    def get_money(self, key: str) -> float:
        return self.fields[key].value()


class ScrollablePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        self.content = QWidget()
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(24, 20, 24, 20)
        self.content_layout.setSpacing(16)

        scroll.setWidget(self.content)
        outer.addWidget(scroll)
