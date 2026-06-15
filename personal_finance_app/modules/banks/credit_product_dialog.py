"""Kredi ve Taksitli KMH formları."""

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
    CREDIT_TYPES,
    FinancialProduct,
)
from models.financial_product_installment import FinancialProductInstallment
from modules.banks.installment_schedule_widget import InstallmentScheduleWidget
from services.credit_service import CreditService
from services.finance_service import FinanceService
from services.installment_overdraft_service import InstallmentOverdraftService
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
    if current_id and current_id not in [a.id for a in accounts]:
        labels.append("Bağlı banka bulunamadı")
        ids.append(None)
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


def _linked_kmh_combo(
    parent_layout: QFormLayout,
) -> QComboBox:
    combo = QComboBox()
    parent_layout.addRow("Bağlı KMH", combo)
    return combo


def _log_kmh_lookup(
    linked_id: Optional[int],
    finance_service: FinanceService,
    kmh_products: List[FinancialProduct],
) -> None:
    acc = finance_service.get_bank_account(linked_id) if linked_id else None
    print("--- Taksitli KMH: Bağlı KMH arama ---")
    print("Seçilen banka hesabı:")
    print(f"  id: {linked_id}")
    print(f"  banka adı: {acc.bank_name if acc else '—'}")
    print(f"Bulunan KMH sayısı: {len(kmh_products)}")
    for p in kmh_products:
        print(
            f"  - ürün id: {p.id}, ürün adı: {p.product_name}, "
            f"linked_account_id: {p.linked_account_id}"
        )
    print("------------------------------------")


class CreditProductDialog(QDialog):
    def __init__(
        self,
        parent,
        finance_service: FinanceService,
        product_type: str,
        product: Optional[FinancialProduct] = None,
    ):
        super().__init__(parent)
        self.finance_service = finance_service
        self.credit_service = CreditService()
        self.overdraft_service = InstallmentOverdraftService()
        self.installment_service = InstallmentService()
        self.product_type = product_type
        self.existing = product
        self._linked_ids: List[Optional[int]] = []
        self._kmh_ids: List[Optional[int]] = []
        self._existing_installments: List[FinancialProductInstallment] = []
        self._syncing_rows = False

        title = f"{product_type} Düzenle" if product else f"{product_type} Ekle"
        self.setWindowTitle(title)
        self.setMinimumSize(900, 680)

        layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)

        self.info_tab = QWidget()
        self.info_form = QFormLayout(self.info_tab)
        self._build_info_tab(product)
        self.tabs.addTab(self.info_tab, "Ürün Bilgileri")

        self.schedule_widget = InstallmentScheduleWidget()
        schedule_tab = QWidget()
        sched_layout = QVBoxLayout(schedule_tab)
        self.btn_validate = QPushButton("Planı Doğrula")
        self.btn_validate.clicked.connect(self._validate_plan)
        sched_layout.addWidget(self.btn_validate)
        sched_layout.addWidget(self.schedule_widget)
        self.tabs.addTab(schedule_tab, "Ödeme Planı")

        if product and product.id:
            self._existing_installments = self.installment_service.get_by_product(
                product.id
            )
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
            product.total_repayment_amount
            if product and product.total_repayment_amount
            else (product.remaining_debt if product else 0)
        )
        self.installment_count_spin = create_day_spin(1)
        self.installment_count_spin.setRange(1, 360)
        self.installment_count_spin.setSuffix(" taksit")
        count = product.installment_count if product and product.installment_count else 1
        self.installment_count_spin.setValue(count)
        self.disbursement_date = create_date_edit(
            product.disbursement_date or product.start_date if product else today()
        )
        self.maturity_date = create_date_edit(product.maturity_date if product else None)
        self.rate_spin = create_money_spin(100)
        self.rate_spin.setSuffix(" %")
        self.rate_spin.setValue(product.monthly_interest_rate if product else 0)
        self.desc_edit = QLineEdit(product.description if product else "")
        self.active_combo = QComboBox()
        self.active_combo.addItems(["Aktif", "Pasif"])
        self.active_combo.setCurrentIndex(
            0 if (product.is_active if product else True) else 1
        )

        self.linked_combo, self._linked_ids = _linked_bank_combo(
            self.info_form,
            self.finance_service,
            product.linked_account_id if product else None,
        )
        self.linked_combo.currentIndexChanged.connect(self._on_bank_changed)

        if self.product_type == "Kredi":
            self.credit_type_combo = QComboBox()
            self.credit_type_combo.addItems(CREDIT_TYPES)
            if product and product.credit_type:
                idx = self.credit_type_combo.findText(product.credit_type)
                if idx >= 0:
                    self.credit_type_combo.setCurrentIndex(idx)
            self.info_form.addRow("Kredi Türü", self.credit_type_combo)
            self.info_form.addRow("Kredi Adı", self.name_edit)
        else:
            self.kmh_combo = _linked_kmh_combo(self.info_form)
            self._kmh_ids: List[Optional[int]] = []
            self.info_form.addRow("Ürün Adı", self.name_edit)

        self.info_form.addRow("Kullandırım Tutarı / Ana Para", self.principal_spin)
        self.info_form.addRow("Toplam Geri Ödeme", self.total_repayment_spin)
        self.info_form.addRow("Taksit Sayısı", self.installment_count_spin)
        self.info_form.addRow("Kullandırım Tarihi", self.disbursement_date)
        self.info_form.addRow("Vade Bitiş Tarihi", self.maturity_date)
        self.info_form.addRow("Aylık Faiz Oranı", self.rate_spin)
        self.info_form.addRow("Açıklama", self.desc_edit)
        self.info_form.addRow("Durum", self.active_combo)

        self.installment_count_spin.valueChanged.connect(self._on_installment_count_changed)
        self.principal_spin.valueChanged.connect(self._update_schedule_expected_amounts)
        self.total_repayment_spin.valueChanged.connect(
            self._update_schedule_expected_amounts
        )

        if self.product_type == "Taksitli KMH":
            self._refresh_kmh_combo(
                product.linked_kmh_product_id if product else None
            )

    def _current_linked_account_id(self) -> Optional[int]:
        idx = self.linked_combo.currentIndex()
        if idx < 0 or idx >= len(self._linked_ids):
            return None
        return self._linked_ids[idx]

    def _refresh_kmh_combo(self, select_kmh_id: Optional[int] = None) -> None:
        if self.product_type != "Taksitli KMH" or not hasattr(self, "kmh_combo"):
            return
        linked_id = self._current_linked_account_id()
        kmh_products = self.overdraft_service.get_kmh_products_for_bank(linked_id)
        _log_kmh_lookup(linked_id, self.finance_service, kmh_products)

        self.kmh_combo.blockSignals(True)
        self.kmh_combo.clear()
        self._kmh_ids = []
        for p in kmh_products:
            self.kmh_combo.addItem(
                f"{p.product_name} (Limit: {p.limit_amount:,.2f} TL)"
            )
            self._kmh_ids.append(p.id)
        if self._kmh_ids:
            if select_kmh_id and select_kmh_id in self._kmh_ids:
                self.kmh_combo.setCurrentIndex(self._kmh_ids.index(select_kmh_id))
            elif len(self._kmh_ids) == 1:
                self.kmh_combo.setCurrentIndex(0)
        else:
            self.kmh_combo.addItem("Bu bankaya ait KMH yok")
            self._kmh_ids = [None]
        self.kmh_combo.blockSignals(False)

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
        self.schedule_widget.set_expected_amounts(
            self.principal_spin.value(),
            self.total_repayment_spin.value(),
        )

    def _on_bank_changed(self) -> None:
        if self.product_type != "Taksitli KMH" or not hasattr(self, "kmh_combo"):
            return
        self._refresh_kmh_combo()

    def _service(self):
        return (
            self.overdraft_service
            if self.product_type == "Taksitli KMH"
            else self.credit_service
        )

    def _validate_basic_fields(self) -> bool:
        if not self.name_edit.text().strip():
            show_error(self, "Hata", "Ürün adı zorunludur.")
            return False
        linked_id = self._linked_ids[self.linked_combo.currentIndex()]
        if not linked_id:
            show_error(self, "Hata", "Bağlı banka seçilmelidir.")
            return False
        if self.product_type == "Taksitli KMH":
            kmh_id = self._kmh_ids[self.kmh_combo.currentIndex()]
            if not kmh_id:
                show_error(self, "Hata", "Bağlı KMH seçilmelidir.")
                return False
        return True

    def _build_product(self) -> FinancialProduct:
        linked_id = self._linked_ids[self.linked_combo.currentIndex()]
        linked_kmh_id = None
        credit_type = None
        if self.product_type == "Kredi":
            credit_type = self.credit_type_combo.currentText()
        elif hasattr(self, "kmh_combo"):
            linked_kmh_id = self._kmh_ids[self.kmh_combo.currentIndex()]

        from ui.widgets import date_from_edit

        return FinancialProduct(
            id=self.existing.id if self.existing else None,
            product_type=self.product_type,
            linked_account_id=linked_id,
            linked_kmh_product_id=linked_kmh_id,
            product_name=self.name_edit.text().strip(),
            credit_type=credit_type,
            principal_amount=self.principal_spin.value(),
            total_repayment_amount=self.total_repayment_spin.value(),
            installment_count=self.installment_count_spin.value(),
            disbursement_date=date_from_edit(self.disbursement_date),
            start_date=date_from_edit(self.disbursement_date),
            maturity_date=date_from_edit(self.maturity_date),
            monthly_interest_rate=self.rate_spin.value(),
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
            f"Ödeme planı henüz tamamlanmadı. {count} taksit için "
            "ödeme planı bilgilerini girmeniz gerekiyor."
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
                self.existing.id if self.existing else None,
                self._existing_installments,
            )
            result = self._service().validate_schedule(product, installments)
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
                return
            show_error(
                self,
                "Eksik Plan",
                f"{expected_count} taksit için ödeme planı bilgilerini tamamlayın.",
            )
            return

        if not self.schedule_widget.is_last_remaining_zero():
            show_error(
                self,
                "Hata",
                "Son taksitin ardından kalan anapara 0,00 olmalıdır.",
            )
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
            self._service().save_product_with_schedule(
                product,
                installments,
                is_new=not bool(self.existing and self.existing.id),
            )
            self.accept()
        except ValueError as exc:
            if self.tabs.currentIndex() == 0:
                self._prompt_go_to_schedule(expected_count)
            else:
                show_error(self, "Kayıt Hatası", str(exc))

    def _save_draft(self) -> None:
        if not self._validate_basic_fields():
            return
        try:
            product = self._build_product()
            from ui.widgets import date_from_edit
            fallback = date_from_edit(self.disbursement_date) or today()
            installments = self.schedule_widget.get_installments(
                product.id,
                self._existing_installments,
                require_dates=False,
                fallback_date=fallback,
            )
            self._service().save_product_draft(
                product,
                installments,
                is_new=not bool(self.existing and self.existing.id),
            )
            show_info(
                self,
                "Taslak Kaydedildi",
                "Ürün taslak olarak kaydedildi. Ödeme planı tamamlanınca "
                "normal kayıt yapabilirsiniz.",
            )
            self.accept()
        except ValueError as exc:
            show_error(self, "Hata", str(exc))


def credit_product_dialog(
    parent,
    finance_service: FinanceService,
    product_type: str,
    product: Optional[FinancialProduct] = None,
) -> bool:
    dlg = CreditProductDialog(parent, finance_service, product_type, product)
    return dlg.exec_() == QDialog.Accepted
