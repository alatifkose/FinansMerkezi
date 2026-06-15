"""Taksitli Kart Harcaması formu."""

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

from models.financial_product import (
    FinancialProduct,
    PURCHASE_CATEGORIES,
    PURCHASE_TYPES,
)
from models.financial_product_installment import FinancialProductInstallment
from modules.banks.card_purchase_schedule_widget import CardPurchaseScheduleWidget
from services.finance_service import FinanceService
from services.installment_card_purchase_service import InstallmentCardPurchaseService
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


def _linked_card_combo(parent_layout: QFormLayout) -> QComboBox:
    combo = QComboBox()
    parent_layout.addRow("Bağlı Kredi Kartı", combo)
    return combo


class CardPurchaseProductDialog(QDialog):
    def __init__(
        self,
        parent,
        finance_service: FinanceService,
        product: Optional[FinancialProduct] = None,
    ):
        super().__init__(parent)
        self.finance_service = finance_service
        self.purchase_service = InstallmentCardPurchaseService()
        self.installment_service = InstallmentService()
        self.existing = product
        self._linked_ids: List[Optional[int]] = []
        self._card_ids: List[Optional[int]] = []
        self._existing_installments: List[FinancialProductInstallment] = []
        self._syncing_rows = False

        self.setWindowTitle(
            "Taksitli Kart Harcaması Düzenle" if product else "Taksitli Kart Harcaması Ekle"
        )
        self.setMinimumSize(920, 700)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.schedule_widget = CardPurchaseScheduleWidget()

        self.info_tab = QWidget()
        self.info_form = QFormLayout(self.info_tab)
        self._build_info_tab(product)
        self.tabs.addTab(self.info_tab, "Ürün Bilgileri")

        schedule_tab = QWidget()
        sched_layout = QVBoxLayout(schedule_tab)
        self.btn_validate = QPushButton("Planı Doğrula")
        self.btn_validate.clicked.connect(self._validate_plan)
        sched_layout.addWidget(self.btn_validate)
        sched_layout.addWidget(self.schedule_widget)
        self.tabs.addTab(schedule_tab, "Taksit Planı")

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
        self.purchase_type_combo = QComboBox()
        self.purchase_type_combo.addItems(PURCHASE_TYPES)
        if product and product.purchase_type:
            idx = self.purchase_type_combo.findText(product.purchase_type)
            if idx >= 0:
                self.purchase_type_combo.setCurrentIndex(idx)

        self.principal_spin = create_money_spin()
        self.principal_spin.setValue(product.principal_amount if product else 0)
        self.total_repayment_spin = create_money_spin()
        self.total_repayment_spin.setValue(
            product.total_repayment_amount if product and product.total_repayment_amount else 0
        )
        self.cost_spin = create_money_spin()
        fee = product.total_interest_fee if product else 0.0
        if product and not fee and product.total_repayment_amount and product.principal_amount:
            fee = max(0.0, product.total_repayment_amount - product.principal_amount)
        self.cost_spin.setValue(fee)

        self.installment_count_spin = create_day_spin(1)
        self.installment_count_spin.setRange(1, 360)
        self.installment_count_spin.setSuffix(" taksit")
        self.installment_count_spin.setValue(
            product.installment_count if product and product.installment_count else 1
        )
        self.transaction_date = create_date_edit(
            product.disbursement_date or product.start_date if product else today()
        )
        self.first_installment_date = create_date_edit(
            product.installment_date if product else None
        )
        self.maturity_date = create_date_edit(product.maturity_date if product else None)

        self.category_combo = QComboBox()
        self.category_combo.addItems(PURCHASE_CATEGORIES)
        if product and product.purchase_category:
            idx = self.category_combo.findText(product.purchase_category)
            if idx >= 0:
                self.category_combo.setCurrentIndex(idx)

        self.desc_edit = QLineEdit(product.description if product else "")
        self.active_combo = QComboBox()
        self.active_combo.addItems(["Aktif", "Pasif"])
        self.active_combo.setCurrentIndex(0 if (product.is_active if product else True) else 1)

        self.linked_combo, self._linked_ids = _linked_bank_combo(
            self.info_form, self.finance_service, product.linked_account_id if product else None
        )
        self.linked_combo.currentIndexChanged.connect(self._on_bank_changed)
        self.card_combo = _linked_card_combo(self.info_form)

        self.info_form.addRow("Harcama Adı", self.name_edit)
        self.info_form.addRow("Harcama Türü", self.purchase_type_combo)
        self.info_form.addRow("Harcama Ana Tutarı", self.principal_spin)
        self.info_form.addRow("Toplam Geri Ödeme", self.total_repayment_spin)
        self.info_form.addRow("Toplam Faiz / Masraf", self.cost_spin)
        self.info_form.addRow("Taksit Sayısı", self.installment_count_spin)
        self.info_form.addRow("İşlem Tarihi", self.transaction_date)
        self.info_form.addRow("İlk Taksit Tarihi", self.first_installment_date)
        self.info_form.addRow("Vade Bitiş Tarihi", self.maturity_date)
        self.info_form.addRow("Kategori", self.category_combo)
        self.info_form.addRow("Açıklama", self.desc_edit)
        self.info_form.addRow("Durum", self.active_combo)

        self.purchase_type_combo.currentTextChanged.connect(self._on_purchase_type_changed)
        self.installment_count_spin.valueChanged.connect(self._on_installment_count_changed)
        self.principal_spin.valueChanged.connect(self._on_amounts_changed)
        self.total_repayment_spin.valueChanged.connect(self._on_amounts_changed)

        self._refresh_card_combo(product.linked_credit_card_product_id if product else None)
        self._on_purchase_type_changed(self.purchase_type_combo.currentText())

    def _current_linked_account_id(self) -> Optional[int]:
        idx = self.linked_combo.currentIndex()
        if idx < 0 or idx >= len(self._linked_ids):
            return None
        return self._linked_ids[idx]

    def _refresh_card_combo(self, select_card_id: Optional[int] = None) -> None:
        linked_id = self._current_linked_account_id()
        cards = self.purchase_service.get_card_products_for_bank(linked_id)
        self.card_combo.blockSignals(True)
        self.card_combo.clear()
        self._card_ids = []
        for p in cards:
            self.card_combo.addItem(f"{p.product_name} (Limit: {p.limit_amount:,.2f} TL)")
            self._card_ids.append(p.id)
        if self._card_ids:
            if select_card_id and select_card_id in self._card_ids:
                self.card_combo.setCurrentIndex(self._card_ids.index(select_card_id))
            elif len(self._card_ids) == 1:
                self.card_combo.setCurrentIndex(0)
        else:
            self.card_combo.addItem("Bu bankaya ait kredi kartı yok")
            self._card_ids = [None]
        self.card_combo.blockSignals(False)

    def _on_bank_changed(self) -> None:
        self._refresh_card_combo()

    def _on_purchase_type_changed(self, purchase_type: str) -> None:
        if purchase_type == "Peşin Fiyatına Taksit":
            self.total_repayment_spin.blockSignals(True)
            self.total_repayment_spin.setValue(self.principal_spin.value())
            self.total_repayment_spin.blockSignals(False)
            self.cost_spin.blockSignals(True)
            self.cost_spin.setValue(0.0)
            self.cost_spin.setEnabled(False)
            self.cost_spin.blockSignals(False)
        else:
            self.cost_spin.setEnabled(True)
        self._update_schedule_expected_amounts()

    def _on_amounts_changed(self) -> None:
        if self.purchase_type_combo.currentText() == "Peşin Fiyatına Taksit":
            self.total_repayment_spin.blockSignals(True)
            self.total_repayment_spin.setValue(self.principal_spin.value())
            self.total_repayment_spin.blockSignals(False)
            self.cost_spin.blockSignals(True)
            self.cost_spin.setValue(0.0)
            self.cost_spin.blockSignals(False)
        else:
            self.cost_spin.blockSignals(True)
            self.cost_spin.setValue(
                max(0.0, self.total_repayment_spin.value() - self.principal_spin.value())
            )
            self.cost_spin.blockSignals(False)
        self._update_schedule_expected_amounts()

    def _on_installment_count_changed(self, count: int) -> None:
        if self._syncing_rows:
            return
        self._sync_schedule_rows(count)

    def _sync_schedule_rows(self, count: Optional[int] = None) -> None:
        if not hasattr(self, "schedule_widget"):
            return
        if count is None:
            count = self.installment_count_spin.value()
        self._syncing_rows = True
        try:
            self.schedule_widget.sync_row_count(int(count))
        finally:
            self._syncing_rows = False

    def _update_schedule_expected_amounts(self) -> None:
        if not hasattr(self, "schedule_widget"):
            return
        self.schedule_widget.set_expected_amounts(
            self.principal_spin.value(),
            self.total_repayment_spin.value(),
            self.cost_spin.value(),
        )

    def _validate_basic_fields(self) -> bool:
        if not self.name_edit.text().strip():
            show_error(self, "Hata", "Harcama adı zorunludur.")
            return False
        if not self._current_linked_account_id():
            show_error(self, "Hata", "Bağlı banka seçilmelidir.")
            return False
        if not self._card_ids or not self._card_ids[self.card_combo.currentIndex()]:
            show_error(self, "Hata", "Bağlı kredi kartı seçilmelidir.")
            return False
        return True

    def _build_product(self) -> FinancialProduct:
        from ui.widgets import date_from_edit

        linked_id = self._current_linked_account_id()
        card_id = self._card_ids[self.card_combo.currentIndex()]
        total_repayment = self.total_repayment_spin.value()
        principal = self.principal_spin.value()
        return FinancialProduct(
            id=self.existing.id if self.existing else None,
            product_type="Taksitli Kart Harcaması",
            linked_account_id=linked_id,
            linked_credit_card_product_id=card_id,
            product_name=self.name_edit.text().strip(),
            purchase_type=self.purchase_type_combo.currentText(),
            purchase_category=self.category_combo.currentText(),
            principal_amount=principal,
            total_repayment_amount=total_repayment,
            total_interest_fee=self.cost_spin.value(),
            installment_count=self.installment_count_spin.value(),
            disbursement_date=date_from_edit(self.transaction_date),
            start_date=date_from_edit(self.transaction_date),
            installment_date=date_from_edit(self.first_installment_date),
            maturity_date=date_from_edit(self.maturity_date),
            description=self.desc_edit.text().strip(),
            is_active=self.active_combo.currentText() == "Aktif",
            schedule_complete=self.existing.schedule_complete if self.existing else False,
            created_at=self.existing.created_at if self.existing else None,
        )

    def _prompt_go_to_schedule(self, count: int) -> bool:
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Information)
        msg.setWindowTitle("Taksit Planı Eksik")
        msg.setText(
            f"Taksit planı henüz tamamlanmadı. {count} taksit için plan bilgilerini girin."
        )
        go_btn = msg.addButton("Taksit Planına Git", QMessageBox.AcceptRole)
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
            result = self.purchase_service.validate_schedule(product, installments)
            if result.is_valid:
                show_info(self, "Doğrulama", "Taksit planı geçerli.")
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
            show_error(self, "Hata", "Son taksit sonrası kalan borç 0,00 olmalıdır.")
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
            self.purchase_service.save_product_with_schedule(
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
            fallback = date_from_edit(self.first_installment_date) or date_from_edit(
                self.transaction_date
            ) or today()
            installments = self.schedule_widget.get_installments(
                product.id, self._existing_installments,
                require_dates=False, fallback_date=fallback,
            )
            self.purchase_service.save_product_draft(
                product, installments, is_new=not bool(self.existing and self.existing.id)
            )
            self.accept()
        except ValueError as exc:
            show_error(self, "Hata", str(exc))


def card_purchase_product_dialog(
    parent,
    finance_service: FinanceService,
    product: Optional[FinancialProduct] = None,
) -> bool:
    try:
        dlg = CardPurchaseProductDialog(parent, finance_service, product)
        return dlg.exec_() == QDialog.Accepted
    except Exception as exc:
        from utils.save_errors import report_save_error

        report_save_error(parent, exc, "Taksitli Kart Harcaması Formu")
        return False
