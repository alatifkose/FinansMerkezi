"""Kredi kartı dönem içi harcama ekleme penceresi."""

from datetime import date
from typing import Optional

from models.credit_card_transaction import (
    TRANSACTION_CATEGORIES,
    TRANSACTION_TYPES,
    CreditCardTransaction,
)
from services.credit_card_service import CreditCardService
from services.finance_service import FinanceService
from ui.widgets import FormDialog, show_error
from utils.date_utils import today


def card_transaction_dialog(
    parent,
    card_id: int,
    service: Optional[FinanceService] = None,
) -> bool:
    finance = service or FinanceService()
    card = finance.get_financial_product(card_id)
    if not card or card.product_type != "Kredi Kartı":
        show_error(parent, "Hata", "Geçerli bir kredi kartı seçin.")
        return False

    dlg = FormDialog(f"Harcama Ekle — {card.product_name}", parent)
    dlg.add_date("date", "Tarih", today())
    dlg.add_line("desc", "Açıklama")
    dlg.add_combo("category", "Kategori", TRANSACTION_CATEGORIES)
    dlg.add_money("amount", "Tutar", 0)
    dlg.add_combo("type", "İşlem Tipi", TRANSACTION_TYPES)
    dlg.add_text("note", "Not")

    if not dlg.exec_():
        return False

    if not dlg.validate_dates(parent, ("date", "Tarih")):
        return False
    desc = dlg.get_line("desc")
    if not desc:
        show_error(parent, "Hata", "Açıklama zorunludur.")
        return False
    amount = dlg.get_money("amount")
    if amount <= 0:
        show_error(parent, "Hata", "Tutar 0'dan büyük olmalıdır.")
        return False

    txn_date = dlg.get_date("date")
    if not isinstance(txn_date, date):
        show_error(parent, "Hata", "Geçerli bir tarih girin.")
        return False

    txn = CreditCardTransaction(
        credit_card_product_id=card_id,
        transaction_date=txn_date,
        description=desc,
        category=dlg.get_combo("category"),
        amount=amount,
        transaction_type=dlg.get_combo("type"),
        note=dlg.get_text("note"),
    )
    CreditCardService().add_transaction(txn)
    return True
