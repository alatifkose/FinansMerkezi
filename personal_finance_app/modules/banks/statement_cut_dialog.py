"""Kredi kartı ekstre kesme onay penceresi."""

from datetime import date
from typing import Optional

from PyQt5.QtWidgets import QFormLayout, QLabel, QVBoxLayout, QWidget

from services.credit_card_service import CreditCardService
from services.finance_service import FinanceService
from ui.widgets import FormDialog, show_error, show_info
from utils.date_utils import today
from utils.money_utils import format_money


def statement_cut_dialog(
    parent,
    card_id: int,
    service: Optional[FinanceService] = None,
) -> bool:
    finance = service or FinanceService()
    card_svc = CreditCardService()
    try:
        card, net, stmt_date, due = card_svc.preview_statement_cut(card_id)
    except ValueError as exc:
        show_error(parent, "Ekstre Kes", str(exc))
        return False

    dlg = FormDialog(f"Ekstre Kes — {card.product_name}", parent)
    dlg.add_date("stmt_date", "Ekstre Tarihi", stmt_date)

    preview = QWidget()
    form = QFormLayout(preview)
    form.addRow("Kart", QLabel(card.product_name))
    form.addRow("Dönem İçi Harcama Toplamı", QLabel(format_money(net)))
    form.addRow("Son Ödeme Tarihi", QLabel(due.strftime("%d.%m.%Y")))
    form.addRow("Oluşturulacak Ekstre Tutarı", QLabel(format_money(net)))
    dlg.form.addRow(preview)

    def refresh_preview():
        picked = dlg.get_date("stmt_date")
        if not isinstance(picked, date):
            return
        try:
            _, new_net, _, new_due = card_svc.preview_statement_cut(card_id, picked)
        except ValueError:
            return
        rows = form.rowCount()
        for i in range(rows):
            label_item = form.itemAt(i, QFormLayout.LabelRole)
            field_item = form.itemAt(i, QFormLayout.FieldRole)
            if label_item and field_item:
                lbl = label_item.widget()
                if lbl and lbl.text() == "Son Ödeme Tarihi":
                    field_item.widget().setText(new_due.strftime("%d.%m.%Y"))
                elif lbl and lbl.text() == "Oluşturulacak Ekstre Tutarı":
                    field_item.widget().setText(format_money(new_net))

    dlg.fields["stmt_date"].dateChanged.connect(refresh_preview)

    if not dlg.exec_():
        return False

    if not dlg.validate_dates(parent, ("stmt_date", "Ekstre Tarihi")):
        return False

    stmt_date_val = dlg.get_date("stmt_date")
    if not isinstance(stmt_date_val, date):
        show_error(parent, "Hata", "Geçerli bir ekstre tarihi girin.")
        return False

    try:
        card_svc.cut_statement(card_id, stmt_date_val)
    except ValueError as exc:
        show_error(parent, "Ekstre Kes", str(exc))
        return False

    show_info(parent, "Başarılı", "Ekstre kesildi ve ödeme planına eklendi.")
    return True
