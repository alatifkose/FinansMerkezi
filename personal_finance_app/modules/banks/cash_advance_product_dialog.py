"""Taksitli Nakit Avans formu."""

from typing import List, Optional, Tuple

from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from models.financial_product import FinancialProduct
from models.financial_product_installment import FinancialProductInstallment
from modules.banks.cash_advance_schedule_widget import CashAdvanceScheduleWidget
from services.finance_service import FinanceService
from services.installment_cash_advance_service import InstallmentCashAdvanceService
from services.installment_service import InstallmentService
from ui.widgets import create_date_edit, create_day_spin, create_money_spin, show_error, show_info
from utils.date_utils import today

SCHEDULE_TAB_INDEX = 1


def _linked_bank_combo(
    parent_layout: QFormLayout,
    service: FinanceService,
    current_id: Optional[int] = None,
) -> Tuple[QComboBox, List[Optional[int]]]:
    accounts = service.get_all_bank_accounts()
    labels: List[str] = []
    ids: List[Optional[int]] = []
    for acc in accounts:
        labels.append(acc.display_label)
        ids.append(acc.id)
    if not labels:
        labels, ids = ["Kayıtlı hesap yok"], [None]
    combo = QComboBox()
    combo.addItems(labels)
    if current_id and current_id in ids:
        combo.setCurrentIndex(ids.index(current_id))
    parent_layout.addRow("Bağlı Banka", combo)
    return combo, ids


def _linked_card_combo(
    parent_layout: QFormLayout,
    cash_svc: InstallmentCashAdvanceService,
    linked_account_id: Optional[int],
    current_card_id: Optional[int] = None,
) -> Tuple[QComboBox, List[Optional[int]]]:
    cards = cash_svc.get_card_products_for_bank(linked_account_id)
    labels: List[str] = []
    ids: List[Optional[int]] = []
    for p in cards:
        labels.append(f"{p.product_name} (Avans: {p.cash_advance_limit:,.2f})")
        ids.append(p.id)
    if not labels:
        labels, ids = ["Bu bankaya ait kredi kartı yok"], [None]
    combo = QComboBox()
    combo.addItems(labels)
    if current_card_id and current_card_id in ids:
        combo.setCurrentIndex(ids.index(current_card_id))
    parent_layout.addRow("Bağlı Kredi Kartı", combo)
    return combo, ids


class CashAdvanceProductDialog(QDialog):
    def __init__(
        self,
        parent,
        finance_service: FinanceService,
        product: Optional[FinancialProduct] = None,
    ):
        super().__init__(parent)
        self.finance_service = finance_service
        self.cash_service = InstallmentCashAdvanceService()
        self.installment_service = InstallmentService()
        self.existing = product
        self._linked_ids: List[Optional[int]] = []
        self._card_ids: List[Optional[int]] = []
        self._existing_installments: List[FinancialProductInstallment] = []
        self._syncing_rows = False

        self.setWindowTitle(
            "Taksitli Nakit Avans Düzenle" if product else "Taksitli Nakit Avans Ekle"
        )
        self.setMinimumSize(900, 680)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.info_tab = QWidget()
        self.info_form = QFormLayout(self.info_tab)
        self._build_info_tab(product)
        self.tabs.addTab(self.info_tab, "Ürün Bilgileri")

        self.schedule_widget = CashAdvanceScheduleWidget()
        schedule_tab = QWidget()
        sched_layout = QVBoxLayout(schedule_tab)
        self.btn_validate = QPushButton("Planı Doğrula")
        self.btn_validate.clicked.connect(self._validate_plan)
        sched_layout.addWidget(self.btn_validate)
        sched_layout.addWidget(self.schedule_widget)
        self.tabs.addTab(schedule_tab, "Ödeme Planı")

        if product and product.id:
            self._existing_installments = self.installment_service.get_by_product(product.id)
            self.schedule_widget.load_installments(self._existing_installments)
            self.schedule_widget.set_paid_rows_readonly(self._existing_installments)
        else:
            self._sync_schedule_rows()

        self._update_schedule_expected_amounts()

        button_row = QHBoxLayout()
        self.btn_draft = QPushButton("Taslak Olarak Kaydet")
        self.btn_draft.clicked.connect(self._save_draft)
        button_row.addWidget(self.btn_draft)
        button_row.addStretch()
        self.buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        button_row.addWidget(self.buttons)
        layout.addLayout(button_row)

    def _build_info_tab(self, product: Optional[FinancialProduct]) -> None:
        self.name_edit = QLineEdit(product.product_name if product else "")
        self.principal_spin = create_money_spin()
        self.principal_spin.setValue(product.principal_amount if product else 0)
        self.total_repayment_spin = create_money_spin()
        self.total_repayment_spin.setValue(
            product.total_repayment_amount if product and product.total_repayment_amount else 0
        )
        self.cost_spin = create_money_spin()
        cost = 0.0
        if product and product.total_repayment_amount and product.principal_amount:
            cost = max(0.0, product.total_repayment_amount - product.principal_amount)
        self.cost_spin.setValue(cost)
        self.installment_count_spin = create_day_spin(1)
        self.installment_count_spin.setRange(1, 360)
        self.installment_count_spin.setSuffix(" taksit")
        self.installment_count_spin.setValue(
            product.installment_count if product and product.installment_count else 1
        )
        self.disbursement_date = create_date_edit(
            product.disbursement_date or product.start_date if product else today()
        )
        self.maturity_date = create_date_edit(product.maturity_date if product else None)
        self.desc_edit = QLineEdit(product.description if product else "")
        self.active_combo = QComboBox()
        self.active_combo.addItems(["Aktif", "Pasif"])
        self.active_combo.setCurrentIndex(0 if (product.is_active if product else True) else 1)

        self.linked_combo, self._linked_ids = _linked_bank_combo(
            self.info_form, self.finance_service, product.linked_account_id if product else None
        )
        self.linked_combo.currentIndexChanged.connect(self._on_bank_changed)
        self.card_combo, self._card_ids = _linked_card_combo(
            self.info_form,
            self.cash_service,
            product.linked_account_id if product else None,
            product.linked_credit_card_product_id if product else None,
        )

        self.info_form.addRow("Ürün Adı", self.name_edit)
        self.info_form.addRow("Kullanılan Nakit Avans / Ana Para", self.principal_spin)
        self.info_form.addRow("Toplam Geri Ödeme", self.total_repayment_spin)
        self.info_form.addRow("Toplam Faiz / Masraf", self.cost_spin)
        self.info_form.addRow("Taksit Sayısı", self.installment_count_spin)
        self.info_form.addRow("Kullandırım Tarihi", self.disbursement_date)
        self.info_form.addRow("Vade Bitiş Tarihi", self.maturity_date)
        self.info_form.addRow("Açıklama", self.desc_edit)
        self.info_form.addRow("Durum", self.active_combo)

        self.installment_count_spin.valueChanged.connect(self._on_installment_count_changed)
        self.total_repayment_spin.valueChanged.connect(self._update_schedule_expected_amounts)
        self.principal_spin.valueChanged.connect(self._on_principal_changed)

    def _on_principal_changed(self) -> None:
        self.cost_spin.blockSignals(True)
        self.cost_spin.setValue(
            max(0.0, self.total_repayment_spin.value() - self.principal_spin.value())
        )
        self.cost_spin.blockSignals(False)

    def _on_bank_changed(self) -> None:
        linked_id = self._linked_ids[self.linked_combo.currentIndex()]
        cards = self.cash_service.get_card_products_for_bank(linked_id)
        self.card_combo.clear()
        self._card_ids = []
        for p in cards:
            self.card_combo.addItem(f"{p.product_name} (Avans: {p.cash_advance_limit:,.2f})")
            self._card_ids.append(p.id)
        if not self._card_ids:
            self.card_combo.addItem("Bu bankaya ait kredi kartı yok")
            self._card_ids = [None]

    def _on_installment_count_changed(self, count: int) -> None:
        if self._syncing_rows:
            return
        self._sync_schedule_rows(count)

    def _sync_schedule_rows(self, count: Optional[int] = None) -> None:
        if count is None:
            count = self.installment_count_spin.value()
        self._syncing_rows = True
        try:
            self.schedule_widget.sync_row_count(int(count))
        finally:
            self._syncing_rows = False

    def _update_schedule_expected_amounts(self) -> None:
        total = self.total_repayment_spin.value()
        self.schedule_widget.set_expected_amounts(total, total)

    def _validate_basic_fields(self) -> bool:
        if not self.name_edit.text().strip():
            show_error(self, "Hata", "Ürün adı zorunludur.")
            return False
        if not self._linked_ids[self.linked_combo.currentIndex()]:
            show_error(self, "Hata", "Bağlı banka seçilmelidir.")
            return False
        if not self._card_ids[self.card_combo.currentIndex()]:
            show_error(self, "Hata", "Bağlı kredi kartı seçilmelidir.")
            return False
        return True

    def _build_product(self) -> FinancialProduct:
        from ui.widgets import date_from_edit

        linked_id = self._linked_ids[self.linked_combo.currentIndex()]
        card_id = self._card_ids[self.card_combo.currentIndex()]
        total_repayment = self.total_repayment_spin.value()
        return FinancialProduct(
            id=self.existing.id if self.existing else None,
            product_type="Taksitli Nakit Avans",
            linked_account_id=linked_id,
            linked_credit_card_product_id=card_id,
            product_name=self.name_edit.text().strip(),
            principal_amount=self.principal_spin.value(),
            total_repayment_amount=total_repayment,
            blocked_cash_advance_amount=total_repayment,
            remaining_blocked_cash_advance_amount=total_repayment,
            installment_count=self.installment_count_spin.value(),
            disbursement_date=date_from_edit(self.disbursement_date),
            start_date=date_from_edit(self.disbursement_date),
            maturity_date=date_from_edit(self.maturity_date),
            description=self.desc_edit.text().strip(),
            is_active=self.active_combo.currentText() == "Aktif",
            schedule_complete=self.existing.schedule_complete if self.existing else False,
            created_at=self.existing.created_at if self.existing else None,
        )

    def _prompt_go_to_schedule(self, count: int) -> bool:
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle("Ödeme Planı Eksik")
        msg.setText(
            f"Ödeme planı henüz tamamlanmadı. {count} taksit için plan bilgilerini girin."
        )
        go_btn = msg.addButton("Ödeme Planına Git", QMessageBox.AcceptRole)
        msg.addButton("İptal", QMessageBox.RejectRole)
        msg.exec_()
        if msg.clickedButton() == go_btn:
            self.tabs.setCurrentIndex(SCHEDULE_TAB_INDEX)
            return True
        return False

    def _validate_plan(self) -> None:
        if not self._validate_basic_fields():
            return
        try:
            product = self._build_product()
            installments = self.schedule_widget.get_installments(
                self.existing.id if self.existing else None, self._existing_installments
            )
            result = self.cash_service.validate_schedule(product, installments)
            if result.is_valid:
                show_info(self, "Doğrulama", "Ödeme planı geçerli.")
            else:
                show_error(self, "Doğrulama Hatası", "\n".join(result.errors))
        except ValueError as exc:
            show_error(self, "Hata", str(exc))

    def _save(self) -> None:
        if not self._validate_basic_fields():
            return
        expected_count = self.installment_count_spin.value()
        if self.schedule_widget.is_schedule_incomplete(expected_count):
            if self.tabs.currentIndex() == 0:
                self._prompt_go_to_schedule(expected_count)
            else:
                show_error(self, "Eksik Plan", f"{expected_count} taksit için planı tamamlayın.")
            return
        if not self.schedule_widget.is_last_remaining_zero():
            show_error(self, "Hata", "Son taksit sonrası kalan bloke 0,00 olmalıdır.")
            if self.tabs.currentIndex() == 0:
                self.tabs.setCurrentIndex(SCHEDULE_TAB_INDEX)
            return
        if not self.schedule_widget.validate_dates(self):
            if self.tabs.currentIndex() == 0:
                self.tabs.setCurrentIndex(SCHEDULE_TAB_INDEX)
            return
        try:
            product = self._build_product()
            installments = self.schedule_widget.get_installments(
                product.id, self._existing_installments
            )
            self.cash_service.save_product_with_schedule(
                product, installments, is_new=not bool(self.existing and self.existing.id)
            )
            self.accept()
        except ValueError as exc:
            show_error(self, "Kayıt Hatası", str(exc))

    def _save_draft(self) -> None:
        if not self._validate_basic_fields():
            return
        try:
            from ui.widgets import date_from_edit

            product = self._build_product()
            fallback = date_from_edit(self.disbursement_date) or today()
            installments = self.schedule_widget.get_installments(
                product.id, self._existing_installments,
                require_dates=False, fallback_date=fallback,
            )
            self.cash_service.save_product_draft(
                product, installments, is_new=not bool(self.existing and self.existing.id)
            )
            self.accept()
        except ValueError as exc:
            show_error(self, "Hata", str(exc))


def cash_advance_product_dialog(
    parent,
    finance_service: FinanceService,
    product: Optional[FinancialProduct] = None,
) -> bool:
    dlg = CashAdvanceProductDialog(parent, finance_service, product)
    return dlg.exec_() == QDialog.Accepted
