"""Düzenlenebilir taksit planı tablosu."""

from datetime import date
from typing import Callable, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models.financial_product_installment import FinancialProductInstallment
from ui.widgets import show_error
from utils.date_utils import format_date, parse_date
from utils.decimal_utils import amounts_equal, is_zero, money, money_sum, to_float
from utils.money_utils import format_money

HEADERS = [
    "Sıra", "Tarih", "Taksit Tutarı", "Anapara", "Faiz",
    "KKDF", "BSMV", "Diğer Masraf", "Kalan Anapara",
]

COL_REMAINING = 8
COL_PRINCIPAL = 3


class InstallmentScheduleWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._principal_amount = 0.0
        self._expected_repayment = 0.0
        self._updating = False
        self._on_totals_changed: Optional[Callable] = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        btn_row = QHBoxLayout()
        self.btn_add = QPushButton("Taksit Satırı Ekle")
        self.btn_del = QPushButton("Seçili Satırı Sil")
        self.btn_add.clicked.connect(self._add_row_manual)
        self.btn_del.clicked.connect(self.delete_selected)
        btn_row.addWidget(self.btn_add)
        btn_row.addWidget(self.btn_del)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.table = QTableWidget(0, len(HEADERS))
        self.table.setHorizontalHeaderLabels(HEADERS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self.table)

        totals_box = QWidget()
        totals_grid = QGridLayout(totals_box)
        totals_grid.setColumnStretch(1, 1)
        totals_grid.setColumnStretch(3, 1)

        self.lbl_inst_entered = QLabel("0,00 TL")
        self.lbl_inst_expected = QLabel("0,00 TL")
        self.lbl_inst_diff = QLabel("0,00 TL")
        self.lbl_prin_entered = QLabel("0,00 TL")
        self.lbl_prin_expected = QLabel("0,00 TL")
        self.lbl_prin_diff = QLabel("0,00 TL")

        totals_grid.addWidget(QLabel("Girilen Taksit Toplamı:"), 0, 0)
        totals_grid.addWidget(self.lbl_inst_entered, 0, 1)
        totals_grid.addWidget(QLabel("Beklenen Toplam Geri Ödeme:"), 0, 2)
        totals_grid.addWidget(self.lbl_inst_expected, 0, 3)
        totals_grid.addWidget(QLabel("Fark:"), 1, 0)
        totals_grid.addWidget(self.lbl_inst_diff, 1, 1)
        totals_grid.addWidget(QLabel("Girilen Anapara Toplamı:"), 2, 0)
        totals_grid.addWidget(self.lbl_prin_entered, 2, 1)
        totals_grid.addWidget(QLabel("Beklenen Ana Para:"), 2, 2)
        totals_grid.addWidget(self.lbl_prin_expected, 2, 3)
        totals_grid.addWidget(QLabel("Fark:"), 3, 0)
        totals_grid.addWidget(self.lbl_prin_diff, 3, 1)
        layout.addWidget(totals_box)

    def set_expected_amounts(self, principal: float, total_repayment: float) -> None:
        self._principal_amount = principal
        self._expected_repayment = total_repayment
        self.lbl_inst_expected.setText(format_money(total_repayment))
        self.lbl_prin_expected.setText(format_money(principal))
        self._recalculate_remaining_principal()
        self._update_totals_display()

    def set_on_totals_changed(self, callback: Callable) -> None:
        self._on_totals_changed = callback

    def _set_item(
        self, row: int, col: int, value: str, editable: bool = True
    ) -> None:
        item = QTableWidgetItem(value)
        if not editable:
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            item.setBackground(QColor("#2a2d35"))
        self.table.setItem(row, col, item)

    def sync_row_count(self, count: int, keep_data: bool = True) -> None:
        count = max(1, int(count))
        self._updating = True
        try:
            existing_rows: List[dict] = []
            if keep_data:
                for row in range(self.table.rowCount()):
                    existing_rows.append({
                        "date": self._cell_text(row, 1),
                        "amounts": [
                            self._cell_text(row, c)
                            for c in range(2, COL_REMAINING)
                        ],
                    })

            self.table.setRowCount(0)
            for i in range(count):
                data = existing_rows[i] if i < len(existing_rows) else None
                self._insert_row(i + 1, data)
            self._recalculate_remaining_principal()
            self._update_totals_display()
        finally:
            self._updating = False

    def _insert_row(self, installment_no: int, data: Optional[dict] = None) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self._set_item(row, 0, str(installment_no), editable=False)
        if data:
            self._set_item(row, 1, data.get("date", ""))
            for col_offset, val in enumerate(data.get("amounts", [])):
                self._set_item(row, 2 + col_offset, val or "0,00")
        else:
            self._set_item(row, 1, "")
            for col in range(2, COL_REMAINING):
                self._set_item(row, col, "0,00")
        self._set_item(row, COL_REMAINING, "0,00", editable=False)

    def _add_row_manual(self) -> None:
        self.add_row()
        self._update_totals_display()

    def add_row(self, inst: Optional[FinancialProductInstallment] = None) -> None:
        self._updating = True
        try:
            row = self.table.rowCount()
            self.table.insertRow(row)
            no = inst.installment_no if inst else row + 1
            self._set_item(row, 0, str(no), editable=False)
            self._set_item(row, 1, format_date(inst.due_date) if inst else "")
            self._set_item(
                row, 2,
                format_money(inst.installment_amount).replace(" TL", "") if inst else "0,00",
            )
            self._set_item(
                row, 3,
                format_money(inst.principal_amount).replace(" TL", "") if inst else "0,00",
            )
            self._set_item(
                row, 4,
                format_money(inst.interest_amount).replace(" TL", "") if inst else "0,00",
            )
            self._set_item(
                row, 5,
                format_money(inst.kkdf_amount).replace(" TL", "") if inst else "0,00",
            )
            self._set_item(
                row, 6,
                format_money(inst.bsmv_amount).replace(" TL", "") if inst else "0,00",
            )
            self._set_item(
                row, 7,
                format_money(inst.other_cost_amount).replace(" TL", "") if inst else "0,00",
            )
            remaining = (
                format_money(inst.remaining_principal_after).replace(" TL", "")
                if inst else "0,00"
            )
            self._set_item(row, COL_REMAINING, remaining, editable=False)
        finally:
            self._updating = False
        self._recalculate_remaining_principal()

    def delete_selected(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)
            self._renumber()
            self._recalculate_remaining_principal()
            self._update_totals_display()

    def _renumber(self) -> None:
        self._updating = True
        try:
            for row in range(self.table.rowCount()):
                item = self.table.item(row, 0)
                if item:
                    item.setText(str(row + 1))
        finally:
            self._updating = False

    def _cell_text(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text().strip() if item else ""

    def _cell_decimal(self, row: int, col: int):
        text = self._cell_text(row, col)
        if not text:
            return money(0)
        cleaned = text.replace("TL", "").replace("₺", "").strip()
        cleaned = cleaned.replace(".", "").replace(",", ".")
        try:
            return money(cleaned)
        except Exception:
            return money(0)

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating:
            return
        if item.column() == COL_PRINCIPAL:
            self._recalculate_remaining_principal()
        self._update_totals_display()

    def _recalculate_remaining_principal(self) -> None:
        self._updating = True
        try:
            remaining = money(self._principal_amount)
            for row in range(self.table.rowCount()):
                principal = self._cell_decimal(row, COL_PRINCIPAL)
                remaining = money(remaining - principal)
                item = self.table.item(row, COL_REMAINING)
                if item:
                    item.setText(format_money(to_float(remaining)).replace(" TL", ""))
        finally:
            self._updating = False

    def _set_diff_label(self, label: QLabel, diff) -> None:
        label.setText(format_money(to_float(diff)))
        if is_zero(diff):
            label.setStyleSheet("color: #a0a0a0;")
        else:
            label.setStyleSheet("color: #e74c3c; font-weight: bold;")

    def _update_totals_display(self) -> None:
        inst_total = money_sum(
            self._cell_decimal(r, 2) for r in range(self.table.rowCount())
        )
        prin_total = money_sum(
            self._cell_decimal(r, COL_PRINCIPAL) for r in range(self.table.rowCount())
        )
        self.lbl_inst_entered.setText(format_money(to_float(inst_total)))
        self.lbl_prin_entered.setText(format_money(to_float(prin_total)))
        self._set_diff_label(
            self.lbl_inst_diff,
            inst_total - money(self._expected_repayment),
        )
        self._set_diff_label(
            self.lbl_prin_diff,
            prin_total - money(self._principal_amount),
        )
        if self._on_totals_changed:
            self._on_totals_changed()

    def row_count(self) -> int:
        return self.table.rowCount()

    def is_last_remaining_zero(self) -> bool:
        if self.table.rowCount() == 0:
            return False
        last = self.table.rowCount() - 1
        return is_zero(self._cell_decimal(last, COL_REMAINING))

    def has_valid_dates(self) -> bool:
        for row in range(self.table.rowCount()):
            if not parse_date(self._cell_text(row, 1)):
                return False
        return True

    def is_row_empty(self, row: int) -> bool:
        if parse_date(self._cell_text(row, 1)):
            return False
        for col in range(2, COL_REMAINING):
            if not is_zero(self._cell_decimal(row, col)):
                return False
        return True

    def is_schedule_incomplete(self, expected_count: int) -> bool:
        if self.table.rowCount() != expected_count:
            return True
        for row in range(self.table.rowCount()):
            if self.is_row_empty(row):
                return True
        return False

    def load_installments(self, installments: List[FinancialProductInstallment]) -> None:
        self.table.setRowCount(0)
        for inst in installments:
            self.add_row(inst)
        self._update_totals_display()

    def get_installments(
        self,
        product_id: Optional[int] = None,
        existing: Optional[List[FinancialProductInstallment]] = None,
        require_dates: bool = True,
        fallback_date: Optional[date] = None,
    ) -> List[FinancialProductInstallment]:
        from datetime import date as date_cls

        existing_map = {i.installment_no: i for i in (existing or [])}
        result: List[FinancialProductInstallment] = []
        placeholder = fallback_date or date_cls.today()

        for row in range(self.table.rowCount()):
            no = int(to_float(self._cell_decimal(row, 0)) or row + 1)
            due = parse_date(self._cell_text(row, 1))
            if not due:
                if require_dates:
                    raise ValueError(
                        f"Satır {row + 1}: geçerli tarih girin (gg.AA.yyyy)."
                    )
                if self.is_row_empty(row):
                    continue
                due = placeholder
            old = existing_map.get(no)
            result.append(
                FinancialProductInstallment(
                    id=old.id if old else None,
                    financial_product_id=product_id or (
                        old.financial_product_id if old else 0
                    ),
                    installment_no=no,
                    due_date=due,
                    installment_amount=to_float(self._cell_decimal(row, 2)),
                    principal_amount=to_float(self._cell_decimal(row, COL_PRINCIPAL)),
                    interest_amount=to_float(self._cell_decimal(row, 4)),
                    kkdf_amount=to_float(self._cell_decimal(row, 5)),
                    bsmv_amount=to_float(self._cell_decimal(row, 6)),
                    other_cost_amount=to_float(self._cell_decimal(row, 7)),
                    remaining_principal_after=to_float(
                        self._cell_decimal(row, COL_REMAINING)
                    ),
                    status=old.status if old else "Bekliyor",
                    paid_date=old.paid_date if old else None,
                    actual_paid_amount=old.actual_paid_amount if old else None,
                    actual_principal_paid=old.actual_principal_paid if old else None,
                    note=old.note if old else "",
                    created_at=old.created_at if old else None,
                )
            )
        return result

    def set_paid_rows_readonly(
        self, installments: List[FinancialProductInstallment]
    ) -> None:
        paid_nos = {i.installment_no for i in installments if i.is_paid}
        self._updating = True
        try:
            for row in range(self.table.rowCount()):
                no = int(to_float(self._cell_decimal(row, 0)) or 0)
                if no in paid_nos:
                    for col in range(1, self.table.columnCount()):
                        if col == COL_REMAINING:
                            continue
                        item = self.table.item(row, col)
                        if item:
                            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        finally:
            self._updating = False

    def validate_dates(self, parent) -> bool:
        for row in range(self.table.rowCount()):
            if not parse_date(self._cell_text(row, 1)):
                show_error(parent, "Hata", f"Satır {row + 1}: geçerli tarih girin.")
                return False
        return True
