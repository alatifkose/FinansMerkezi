"""Taksitli Nakit Avans ödeme planı tablosu."""

from datetime import date
from typing import List, Optional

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
    "Sıra", "Tarih", "Taksit Tutarı", "Limit Açan Tutar",
    "Faiz / Masraf", "Taksit Sonrası Kalan Bloke", "Durum", "Not",
]

COL_RELEASE = 3
COL_COST = 4
COL_REMAINING_BLOCK = 5
COL_STATUS = 6
COL_NOTE = 7


class CashAdvanceScheduleWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._expected_repayment = 0.0
        self._expected_blocked = 0.0
        self._updating = False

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
        self.lbl_inst_entered = QLabel("0,00 TL")
        self.lbl_inst_expected = QLabel("0,00 TL")
        self.lbl_release_entered = QLabel("0,00 TL")
        self.lbl_release_expected = QLabel("0,00 TL")
        totals_grid.addWidget(QLabel("Girilen Taksit Toplamı:"), 0, 0)
        totals_grid.addWidget(self.lbl_inst_entered, 0, 1)
        totals_grid.addWidget(QLabel("Beklenen Toplam Geri Ödeme:"), 0, 2)
        totals_grid.addWidget(self.lbl_inst_expected, 0, 3)
        totals_grid.addWidget(QLabel("Girilen Limit Açan Toplamı:"), 1, 0)
        totals_grid.addWidget(self.lbl_release_entered, 1, 1)
        totals_grid.addWidget(QLabel("Beklenen Bloke Tutarı:"), 1, 2)
        totals_grid.addWidget(self.lbl_release_expected, 1, 3)
        layout.addWidget(totals_box)

    def set_expected_amounts(self, total_repayment: float, blocked_amount: float) -> None:
        self._expected_repayment = total_repayment
        self._expected_blocked = blocked_amount or total_repayment
        self.lbl_inst_expected.setText(format_money(total_repayment))
        self.lbl_release_expected.setText(format_money(self._expected_blocked))
        self._recalculate_remaining_blocked()
        self._update_totals_display()

    def sync_row_count(self, count: int) -> None:
        while self.table.rowCount() < count:
            self._add_row(self.table.rowCount() + 1)
        while self.table.rowCount() > count:
            self.table.removeRow(self.table.rowCount() - 1)
        self._recalculate_remaining_blocked()

    def load_installments(self, installments: List[FinancialProductInstallment]) -> None:
        self.table.setRowCount(0)
        for inst in installments:
            self._add_row(inst.installment_no, inst)
        self._recalculate_remaining_blocked()
        self._update_totals_display()

    def set_paid_rows_readonly(self, installments: List[FinancialProductInstallment]) -> None:
        paid_nos = {i.installment_no for i in installments if i.is_paid}
        for row in range(self.table.rowCount()):
            no_item = self.table.item(row, 0)
            if no_item and int(no_item.text()) in paid_nos:
                for col in range(self.table.columnCount()):
                    item = self.table.item(row, col)
                    if item:
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                        item.setBackground(QColor("#2a3a5c"))

    def _add_row_manual(self) -> None:
        self._add_row(self.table.rowCount() + 1)

    def delete_selected(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)
            self._renumber_rows()
            self._recalculate_remaining_blocked()
            self._update_totals_display()

    def _renumber_rows(self) -> None:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item:
                item.setText(str(row + 1))

    def _parse_money(self, text: str) -> float:
        cleaned = text.replace("TL", "").replace(".", "").replace(",", ".").strip()
        try:
            return float(cleaned) if cleaned else 0.0
        except ValueError:
            return 0.0

    def _set_item(self, row: int, col: int, value: str, editable: bool = True) -> None:
        item = QTableWidgetItem(value)
        if not editable:
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        self.table.setItem(row, col, item)

    def _add_row(
        self, installment_no: int, inst: Optional[FinancialProductInstallment] = None
    ) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        release = (
            inst.cash_advance_limit_release_amount or inst.installment_amount
            if inst else 0.0
        )
        cost = (
            (inst.interest_amount + inst.other_cost_amount) if inst else 0.0
        )
        self._set_item(row, 0, str(installment_no), editable=False)
        self._set_item(row, 1, format_date(inst.due_date) if inst else "")
        self._set_item(row, 2, format_money(inst.installment_amount) if inst else "0,00 TL")
        self._set_item(row, 3, format_money(release) if inst else "0,00 TL")
        self._set_item(row, 4, format_money(cost) if inst else "0,00 TL")
        self._set_item(row, 5, "0,00 TL", editable=False)
        self._set_item(row, 6, inst.status if inst else "Bekliyor")
        self._set_item(row, 7, inst.note if inst else "")
        self._recalculate_remaining_blocked()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating:
            return
        row, col = item.row(), item.column()
        if col == 2:
            release_item = self.table.item(row, COL_RELEASE)
            if release_item and not self._parse_money(release_item.text()):
                release_item.setText(item.text())
        self._recalculate_remaining_blocked()
        self._update_totals_display()

    def _recalculate_remaining_blocked(self) -> None:
        self._updating = True
        try:
            running = to_float(money(self._expected_blocked))
            for row in range(self.table.rowCount()):
                release_item = self.table.item(row, COL_RELEASE)
                inst_item = self.table.item(row, 2)
                release = self._parse_money(release_item.text() if release_item else "0")
                if not release and inst_item:
                    release = self._parse_money(inst_item.text())
                    if release_item:
                        release_item.setText(format_money(release))
                running = to_float(money(running) - money(release))
                self._set_item(row, COL_REMAINING_BLOCK, format_money(running), editable=False)
        finally:
            self._updating = False

    def _update_totals_display(self) -> None:
        inst_total = 0.0
        release_total = 0.0
        for row in range(self.table.rowCount()):
            inst_item = self.table.item(row, 2)
            rel_item = self.table.item(row, COL_RELEASE)
            if inst_item:
                inst_total += self._parse_money(inst_item.text())
            if rel_item:
                release_total += self._parse_money(rel_item.text())
        self.lbl_inst_entered.setText(format_money(inst_total))
        self.lbl_release_entered.setText(format_money(release_total))

    def is_schedule_incomplete(self, expected_count: int) -> bool:
        if self.table.rowCount() != expected_count:
            return True
        for row in range(self.table.rowCount()):
            date_item = self.table.item(row, 1)
            if not date_item or not date_item.text().strip():
                return True
            if parse_date(date_item.text()) is None:
                return True
        return False

    def is_last_remaining_zero(self) -> bool:
        if self.table.rowCount() == 0:
            return False
        last = self.table.item(self.table.rowCount() - 1, COL_REMAINING_BLOCK)
        if not last:
            return False
        return is_zero(self._parse_money(last.text()))

    def validate_dates(self, parent) -> bool:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 1)
            text = item.text().strip() if item else ""
            if not text or parse_date(text) is None:
                show_error(parent, "Hata", f"Taksit {row + 1} için geçerli tarih girin (gg.AA.yyyy).")
                return False
        return True

    def get_installments(
        self,
        product_id: Optional[int],
        existing: List[FinancialProductInstallment],
        require_dates: bool = True,
        fallback_date: Optional[date] = None,
    ) -> List[FinancialProductInstallment]:
        existing_by_no = {i.installment_no: i for i in existing}
        result: List[FinancialProductInstallment] = []
        for row in range(self.table.rowCount()):
            no = int(self.table.item(row, 0).text())
            date_text = self.table.item(row, 1).text().strip()
            due = parse_date(date_text) if date_text else None
            if not due and not require_dates:
                due = fallback_date or date.today()
            if not due:
                raise ValueError(f"Taksit {no} için tarih zorunludur.")
            inst_amount = self._parse_money(self.table.item(row, 2).text())
            release = self._parse_money(self.table.item(row, COL_RELEASE).text())
            if not release:
                release = inst_amount
            cost = self._parse_money(self.table.item(row, COL_COST).text())
            remaining_block = self._parse_money(self.table.item(row, COL_REMAINING_BLOCK).text())
            status = self.table.item(row, COL_STATUS).text() if self.table.item(row, COL_STATUS) else "Bekliyor"
            note = self.table.item(row, COL_NOTE).text() if self.table.item(row, COL_NOTE) else ""
            old = existing_by_no.get(no)
            result.append(
                FinancialProductInstallment(
                    id=old.id if old else None,
                    financial_product_id=product_id or 0,
                    installment_no=no,
                    due_date=due,
                    installment_amount=inst_amount,
                    principal_amount=0.0,
                    interest_amount=cost,
                    other_cost_amount=0.0,
                    remaining_principal_after=remaining_block,
                    cash_advance_limit_release_amount=release,
                    status=status,
                    note=note,
                    paid_date=old.paid_date if old else None,
                    actual_paid_amount=old.actual_paid_amount if old else None,
                    actual_principal_paid=old.actual_principal_paid if old else None,
                    created_at=old.created_at if old else None,
                )
            )
        return result
