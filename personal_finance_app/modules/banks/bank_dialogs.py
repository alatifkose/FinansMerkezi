"""Banka ve finansal ürün formları."""

from typing import List, Optional, Tuple

from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
)

from models.bank_account import BankAccount, BANK_ACCOUNT_TYPES, CURRENCIES
from models.financial_product import (
    FinancialProduct,
    PRODUCT_TYPES,
    CREDIT_TYPES,
)
from modules.banks.card_purchase_product_dialog import card_purchase_product_dialog
from modules.banks.cash_advance_product_dialog import cash_advance_product_dialog
from modules.banks.credit_product_dialog import credit_product_dialog
from services.finance_service import FinanceService
from ui.widgets import FormDialog, show_error


class ProductTypePicker(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Finansal Ürün Tipi Seç")
        self.setMinimumWidth(320)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Eklenecek finansal ürün tipini seçin:"))
        self.combo = QComboBox()
        self.combo.addItems(PRODUCT_TYPES)
        layout.addWidget(self.combo)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_type(self) -> str:
        return self.combo.currentText()


def _active_combo(dlg: FormDialog, key: str, is_active: bool = True) -> QComboBox:
    return dlg.add_combo(key, "Durum", ["Aktif", "Pasif"], "Aktif" if is_active else "Pasif")


def _validate_money_fields(parent, **fields: float) -> bool:
    for label, value in fields.items():
        if value < 0:
            show_error(parent, "Hata", f"{label} negatif olamaz.")
            return False
    return True


def _linked_bank_combo(
    dlg: FormDialog, service: FinanceService, current_id: Optional[int] = None
) -> Tuple[QComboBox, List[Optional[int]]]:
    accounts = service.get_all_bank_accounts()
    labels: List[str] = []
    ids: List[Optional[int]] = []

    if current_id and current_id not in [a.id for a in accounts]:
        labels.append("Bağlı banka bulunamadı — yeniden seçin")
        ids.append(None)

    for acc in accounts:
        labels.append(acc.display_label)
        ids.append(acc.id)

    if not labels:
        labels = ["Kayıtlı banka hesabı yok"]
        ids = [None]

    combo = dlg.add_combo("linked", "Bağlı Banka", labels)
    dlg._linked_ids = ids
    if current_id and current_id in ids:
        combo.setCurrentIndex(ids.index(current_id))
    return combo, ids


def _require_linked_bank(parent, dlg: FormDialog) -> Optional[int]:
    idx = dlg.fields["linked"].currentIndex()
    linked_id = dlg._linked_ids[idx]
    if not linked_id:
        show_error(parent, "Hata", "Lütfen bir bağlı banka hesabı seçin.")
        return None
    return linked_id


def bank_account_dialog(
    parent, service: FinanceService, account: BankAccount = None
) -> Optional[BankAccount]:
    dlg = FormDialog("Banka Hesabı Düzenle" if account else "Banka Ekle", parent)
    dlg.add_line("bank", "Banka Adı", account.bank_name if account else "")
    dlg.add_combo(
        "type", "Hesap Tipi", BANK_ACCOUNT_TYPES,
        account.account_type if account else BANK_ACCOUNT_TYPES[0],
    )
    dlg.add_line("name", "Hesap Adı", account.account_name if account else "")
    dlg.add_combo(
        "currency", "Para Birimi", CURRENCIES,
        account.currency if account else "TRY",
    )
    dlg.add_money("balance", "Nakit Bakiye", account.cash_balance if account else 0)
    dlg.add_text("desc", "Açıklama", account.description if account else "")
    _active_combo(dlg, "active", account.is_active if account else True)

    if dlg.exec_():
        if not dlg.get_line("bank") or not dlg.get_line("name"):
            show_error(parent, "Hata", "Banka adı ve hesap adı zorunludur.")
            return None
        balance = dlg.get_money("balance")
        if not _validate_money_fields(parent, **{"Nakit bakiye": balance}):
            return None
        return BankAccount(
            id=account.id if account else None,
            bank_name=dlg.get_line("bank"),
            account_type=dlg.get_combo("type"),
            account_name=dlg.get_line("name"),
            currency=dlg.get_combo("currency"),
            cash_balance=balance,
            description=dlg.get_text("desc"),
            is_active=dlg.get_combo("active") == "Aktif",
            created_at=account.created_at if account else None,
        )
    return None


def _preserve_legacy_dates(
    result: FinancialProduct, product: Optional[FinancialProduct]
) -> FinancialProduct:
    if product:
        result.statement_date = product.statement_date
        result.due_date = product.due_date
        result.installment_date = product.installment_date
    return result


def _kmh_dialog(parent, service, product=None) -> Optional[FinancialProduct]:
    dlg = FormDialog("KMH Düzenle" if product else "KMH Ekle", parent)
    _linked_bank_combo(dlg, service, product.linked_account_id if product else None)
    dlg.add_line("name", "Ürün Adı", product.product_name if product else "")
    dlg.add_money("limit", "KMH Limiti", product.limit_amount if product else 0)
    dlg.add_money("used", "KMH Kullanılan", product.used_amount if product else 0)
    rate = dlg.add_money("rate", "Faiz Oranı (%)", product.interest_rate if product else 0)
    rate.setSuffix(" %")
    dlg.add_day_spin(
        "statement_day", "Hesap Kesim Günü",
        product.statement_day if product else None,
    )
    dlg.add_day_spin(
        "due_day", "Son Ödeme Günü",
        product.due_day if product else None,
    )
    dlg.add_text("desc", "Açıklama", product.description if product else "")
    _active_combo(dlg, "active", product.is_active if product else True)

    if dlg.exec_():
        linked_id = _require_linked_bank(parent, dlg)
        if not linked_id:
            return None
        if not dlg.get_line("name"):
            show_error(parent, "Hata", "Ürün adı zorunludur.")
            return None
        if not _validate_money_fields(
            parent,
            **{
                "KMH limiti": dlg.get_money("limit"),
                "KMH kullanılan": dlg.get_money("used"),
                "Faiz oranı": dlg.get_money("rate"),
            },
        ):
            return None
        return _preserve_legacy_dates(
            FinancialProduct(
                id=product.id if product else None,
                product_type="KMH",
                linked_account_id=linked_id,
                product_name=dlg.get_line("name"),
                limit_amount=dlg.get_money("limit"),
                used_amount=dlg.get_money("used"),
                interest_rate=dlg.get_money("rate"),
                statement_day=dlg.get_day("statement_day"),
                due_day=dlg.get_day("due_day"),
                description=dlg.get_text("desc"),
                is_active=dlg.get_combo("active") == "Aktif",
                created_at=product.created_at if product else None,
            ),
            product,
        )
    return None


def _credit_card_dialog(parent, service, product=None) -> Optional[FinancialProduct]:
    from services.credit_card_service import CreditCardService
    from services.installment_card_purchase_service import InstallmentCardPurchaseService

    dlg = FormDialog("Kredi Kartı Düzenle" if product else "Kredi Kartı Ekle", parent)
    _linked_bank_combo(dlg, service, product.linked_account_id if product else None)
    dlg.add_line("name", "Kart Adı", product.product_name if product else "")
    limit_spin = dlg.add_money("limit", "Kart Limiti", product.limit_amount if product else 0)

    card_svc = CreditCardService()
    purchase_map = InstallmentCardPurchaseService().remaining_repayment_by_card()
    if product and product.id:
        metrics = card_svc.get_card_metrics(product, purchase_map)
        initial_debt = metrics["open_statement"]
        debt_spin = dlg.add_money("debt", "Açık Ekstre Borcu (salt okunur)", initial_debt)
        debt_spin.setEnabled(False)
        ekstre_for_create = 0.0
    else:
        debt_spin = dlg.add_money("debt", "Ekstre Borcu", 0)
        ekstre_for_create = None

    avail_label = QLabel()
    avans_limit_spin = dlg.add_money(
        "avans_limit", "Nakit Avans Limiti", product.cash_advance_limit if product else 0
    )
    avans_used_spin = dlg.add_money(
        "avans_used", "Nakit Avans Kullanılan", product.cash_advance_used if product else 0
    )
    avans_avail_label = QLabel()
    dlg.form.addRow("Kullanılabilir Kart Limiti", avail_label)
    dlg.form.addRow("Kullanılabilir Nakit Avans", avans_avail_label)

    def update_calc():
        if product and product.id:
            limit_val = limit_spin.value()
            period = metrics["period_spending"]
            installment = metrics["installment_debt"]
            total = metrics["open_statement"] + period + installment
            avail = max(0.0, limit_val - total)
        else:
            debt_val = debt_spin.value()
            avail = max(0.0, limit_spin.value() - debt_val)
        avail_label.setText(
            f"{avail:,.2f} TL".replace(",", "X").replace(".", ",").replace("X", ".")
        )
        avans_avail_label.setText(
            f"{max(0, avans_limit_spin.value() - avans_used_spin.value()):,.2f} TL"
            .replace(",", "X").replace(".", ",").replace("X", ".")
        )

    limit_spin.valueChanged.connect(update_calc)
    if ekstre_for_create is None:
        debt_spin.valueChanged.connect(update_calc)
    avans_limit_spin.valueChanged.connect(update_calc)
    avans_used_spin.valueChanged.connect(update_calc)
    update_calc()

    dlg.add_day_spin(
        "statement_day", "Ekstre Kesim Günü",
        product.statement_day if product else None,
    )
    dlg.add_day_spin(
        "due_day", "Son Ödeme Günü",
        product.due_day if product else None,
    )
    dlg.add_text("desc", "Açıklama", product.description if product else "")
    _active_combo(dlg, "active", product.is_active if product else True)

    if dlg.exec_():
        linked_id = _require_linked_bank(parent, dlg)
        if not linked_id:
            return None
        if not dlg.get_line("name"):
            show_error(parent, "Hata", "Kart adı zorunludur.")
            return None
        validate_fields = {
            "Kart limiti": dlg.get_money("limit"),
            "Nakit avans limiti": dlg.get_money("avans_limit"),
            "Nakit avans kullanılan": dlg.get_money("avans_used"),
        }
        if ekstre_for_create is None:
            validate_fields["Ekstre borcu"] = dlg.get_money("debt")
        if not _validate_money_fields(parent, **validate_fields):
            return None
        ekstre_amount = dlg.get_money("debt") if ekstre_for_create is None else 0.0
        result = _preserve_legacy_dates(
            FinancialProduct(
                id=product.id if product else None,
                product_type="Kredi Kartı",
                linked_account_id=linked_id,
                product_name=dlg.get_line("name"),
                limit_amount=dlg.get_money("limit"),
                debt_amount=0.0,
                cash_advance_limit=dlg.get_money("avans_limit"),
                cash_advance_used=dlg.get_money("avans_used"),
                statement_day=dlg.get_day("statement_day"),
                due_day=dlg.get_day("due_day"),
                description=dlg.get_text("desc"),
                card_debt_includes_installments=False,
                is_active=dlg.get_combo("active") == "Aktif",
                created_at=product.created_at if product else None,
            ),
            product,
        )
        if ekstre_amount > 0 and not product:
            result._initial_statement_amount = ekstre_amount  # type: ignore[attr-defined]
        return result
    return None


def financial_product_dialog(
    parent,
    service: FinanceService,
    product_type: str,
    product: FinancialProduct = None,
):
    if product_type == "Taksitli Nakit Avans":
        if cash_advance_product_dialog(parent, service, product):
            return "saved"
        return None
    if product_type == "Taksitli Kart Harcaması":
        if card_purchase_product_dialog(parent, service, product):
            return "saved"
        return None
    if product_type in ("Kredi", "Taksitli KMH"):
        if credit_product_dialog(parent, service, product_type, product):
            return "saved"
        return None
    dialogs = {
        "KMH": _kmh_dialog,
        "Kredi Kartı": _credit_card_dialog,
        "Diğer": _other_product_dialog,
    }
    if product_type not in dialogs:
        show_error(parent, "Hata", f"Desteklenmeyen ürün tipi: {product_type}")
        return None
    return dialogs[product_type](parent, service, product)


def pick_and_create_product(parent, service: FinanceService):
    picker = ProductTypePicker(parent)
    if picker.exec_():
        return financial_product_dialog(parent, service, picker.selected_type())
    return None


def _other_product_dialog(parent, service, product=None) -> Optional[FinancialProduct]:
    dlg = FormDialog("Ürün Düzenle" if product else "Diğer Finansal Ürün Ekle", parent)
    _linked_bank_combo(dlg, service, product.linked_account_id if product else None)
    dlg.add_line("name", "Ürün Adı", product.product_name if product else "")
    dlg.add_line("info", "Ürün Açıklaması", product.description if product else "")
    dlg.add_money("limit", "Limit", product.limit_amount if product else 0)
    dlg.add_money("used", "Kullanılan", product.used_amount if product else 0)
    dlg.add_money("debt", "Borç", product.debt_amount if product else 0)
    dlg.add_text("desc", "Açıklama", product.description if product else "")
    _active_combo(dlg, "active", product.is_active if product else True)

    if dlg.exec_():
        linked_id = _require_linked_bank(parent, dlg)
        if not linked_id:
            return None
        if not dlg.get_line("name"):
            show_error(parent, "Hata", "Ürün adı zorunludur.")
            return None
        if not _validate_money_fields(
            parent,
            **{
                "Limit": dlg.get_money("limit"),
                "Kullanılan": dlg.get_money("used"),
                "Borç": dlg.get_money("debt"),
            },
        ):
            return None
        return FinancialProduct(
            id=product.id if product else None,
            product_type="Diğer",
            linked_account_id=linked_id,
            product_name=dlg.get_line("name"),
            limit_amount=dlg.get_money("limit"),
            used_amount=dlg.get_money("used"),
            debt_amount=dlg.get_money("debt"),
            description=dlg.get_text("desc") or dlg.get_line("info"),
            is_active=dlg.get_combo("active") == "Aktif",
            created_at=product.created_at if product else None,
        )
    return None

