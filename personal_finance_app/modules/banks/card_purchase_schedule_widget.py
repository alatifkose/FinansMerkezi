"""Taksitli Kart Harcaması taksit planı tablosu."""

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
from utils.decimal_utils import is_zero, money, money_sum, to_float
from utils.money_utils import format_money

HEADERS = [
    "Sıra", "Taksit Tarihi", "Taksit Tutarı", "Ana Tutar Payı",
    "Faiz / Masraf Payı", "Kalan Borç", "Durum", "Not",
]

COL_PRINCIPAL = 3
COL_FEE = 4
COL_REMAINING = 5
COL_STATUS = 6
COL_NOTE = 7


class CardPurchaseScheduleWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._expected_repayment = 0.0
        self._expected_principal = 0.0
        self._expected_fee = 0.0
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
        self.lbl_prin_entered = QLabel("0,00 TL")
        self.lbl_prin_expected = QLabel("0,00 TL")
        self.lbl_fee_entered = QLabel("0,00 TL")
        self.lbl_fee_expected = QLabel("0,00 TL")
        totals_grid.addWidget(QLabel("Girilen Taksit Toplamı:"), 0, 0)
        totals_grid.addWidget(self.lbl_inst_entered, 0, 1)
        totals_grid.addWidget(QLabel("Beklenen Toplam Geri Ödeme:"), 0, 2)
        totals_grid.addWidget(self.lbl_inst_expected, 0, 3)
        totals_grid.addWidget(QLabel("Girilen Ana Tutar Toplamı:"), 1, 0)
        totals_grid.addWidget(self.lbl_prin_entered, 1, 1)
        totals_grid.addWidget(QLabel("Beklenen Ana Tutar:"), 1, 2)
        totals_grid.addWidget(self.lbl_prin_expected, 1, 3)
        totals_grid.addWidget(QLabel("Girilen Faiz/Masraf Toplamı:"), 2, 0)
        totals_grid.addWidget(self.lbl_fee_entered, 2, 1)
        totals_grid.addWidget(QLabel("Beklenen Faiz/Masraf:"), 2, 2)
        totals_grid.addWidget(self.lbl_fee_expected, 2, 3)
        layout.addWidget(totals_box)

    def set_expected_amounts(
        self, principal: float, total_repayment: float, total_fee: float
    ) -> None:
        self._expected_principal = principal
        self._expected_repayment = total_repayment
        self._expected_fee = total_fee
        self.lbl_inst_expected.setText(format_money(total_repayment))
        self.lbl_prin_expected.setText(format_money(principal))
        self.lbl_fee_expected.setText(format_money(total_fee))
        self._recalculate_remaining_debt()
        self._update_totals_display()

    def sync_row_count(self, count: int) -> None:
        while self.table.rowCount() < count:
            self._add_row(self.table.rowCount() + 1)
        while self.table.rowCount() > count:
            self.table.removeRow(self.table.rowCount() - 1)
        self._recalculate_remaining_debt()

    def load_installments(self, installments: List[FinancialProductInstallment]) -> None:
        self.table.setRowCount(0)
        for inst in installments:
            self._add_row(inst.installment_no, inst)
        self._recalculate_remaining_debt()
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
            self._recalculate_remaining_debt()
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
        fee = (
            (inst.interest_amount + inst.other_cost_amount) if inst else 0.0
        )
        self._set_item(row, 0, str(installment_no), editable=False)
        self._set_item(row, 1, format_date(inst.due_date) if inst else "")
        self._set_item(row, 2, format_money(inst.installment_amount) if inst else "0,00 TL")
        self._set_item(row, 3, format_money(inst.principal_amount) if inst else "0,00 TL")
        self._set_item(row, 4, format_money(fee) if inst else "0,00 TL")
        self._set_item(row, 5, "0,00 TL", editable=False)
        self._set_item(row, 6, inst.status if inst else "Bekliyor")
        self._set_item(row, 7, inst.note if inst else "")
        self._recalculate_remaining_debt()

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating:
            return
        self._recalculate_remaining_debt()
        self._update_totals_display()

    def _recalculate_remaining_debt(self) -> None:
        self._updating = True
        try:
            running = to_float(money(self._expected_repayment))
            for row in range(self.table.rowCount()):
                inst_item = self.table.item(row, 2)
                inst_amount = self._parse_money(inst_item.text() if inst_item else "0")
                running = to_float(money(running) - money(inst_amount))
                self._set_item(row, COL_REMAINING, format_money(running), editable=False)
        finally:
            self._updating = False

    def _update_totals_display(self) -> None:
        inst_total = 0.0
        prin_total = 0.0
        fee_total = 0.0
        for row in range(self.table.rowCount()):
            inst_item = self.table.item(row, 2)
            prin_item = self.table.item(row, COL_PRINCIPAL)
            fee_item = self.table.item(row, COL_FEE)
            if inst_item:
                inst_total += self._parse_money(inst_item.text())
            if prin_item:
                prin_total += self._parse_money(prin_item.text())
            if fee_item:
                fee_total += self._parse_money(fee_item.text())
        self.lbl_inst_entered.setText(format_money(inst_total))
        self.lbl_prin_entered.setText(format_money(prin_total))
        self.lbl_fee_entered.setText(format_money(fee_total))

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
        last = self.table.item(self.table.rowCount() - 1, COL_REMAINING)
        if not last:
            return False
        return is_zero(self._parse_money(last.text()))

    def validate_dates(self, parent) -> bool:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 1)
            text = item.text().strip() if item else ""
            if not text or parse_date(text) is None:
                show_error(
                    parent, "Hata",
                    f"Taksit {row + 1} için geçerli tarih girin (gg.AA.yyyy).",
                )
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
            principal = self._parse_money(self.table.item(row, COL_PRINCIPAL).text())
            fee = self._parse_money(self.table.item(row, COL_FEE).text())
            remaining = self._parse_money(self.table.item(row, COL_REMAINING).text())
            status = (
                self.table.item(row, COL_STATUS).text()
                if self.table.item(row, COL_STATUS)
                else "Bekliyor"
            )
            note = (
                self.table.item(row, COL_NOTE).text()
                if self.table.item(row, COL_NOTE)
                else ""
            )
            old = existing_by_no.get(no)
            result.append(
                FinancialProductInstallment(
                    id=old.id if old else None,
                    financial_product_id=product_id or 0,
                    installment_no=no,
                    due_date=due,
                    installment_amount=inst_amount,
                    principal_amount=principal,
                    interest_amount=fee,
                    other_cost_amount=0.0,
                    remaining_principal_after=remaining,
                    status=status,
                    note=note,
                    paid_date=old.paid_date if old else None,
                    actual_paid_amount=old.actual_paid_amount if old else None,
                    actual_principal_paid=old.actual_principal_paid if old else None,
                    created_at=old.created_at if old else None,
                )
            )
        return result
