"""Ödeme şablonu formları."""

from datetime import date
from typing import List, Optional, Tuple

from PyQt5.QtWidgets import QComboBox

from models.payment_template import PaymentTemplate, RECURRENCE_TYPES
from models.payment import ODEME_KATEGORILERI
from services.finance_service import FinanceService
from services.payment_template_service import GenerationResult
from ui.widgets import FormDialog, show_error
from utils.date_utils import add_months, today


def _product_combo(
    dlg: FormDialog,
    service: FinanceService,
    current_id: Optional[int] = None,
) -> Tuple[QComboBox, List[Optional[int]]]:
    products = service.get_all_financial_products(aktif_filter="Aktif")
    labels: List[str] = ["—"]
    ids: List[Optional[int]] = [None]

    for product in products:
        labels.append(f"{product.product_name} ({product.product_type})")
        ids.append(product.id)

    combo = dlg.add_combo("product", "Bağlı Finansal Ürün", labels)
    dlg._product_ids = ids
    if current_id and current_id in ids:
        combo.setCurrentIndex(ids.index(current_id))
    return combo, ids


def _selected_product_id(dlg: FormDialog) -> Optional[int]:
    idx = dlg.fields["product"].currentIndex()
    return dlg._product_ids[idx]


def template_dialog(
    parent,
    finance_service: FinanceService,
    template: PaymentTemplate = None,
) -> Optional[PaymentTemplate]:
    dlg = FormDialog(
        "Şablon Düzenle" if template else "Ödeme Şablonu Ekle",
        parent,
    )
    dlg.add_line("name", "Şablon Adı", template.template_name if template else "")
    dlg.add_line("institution", "Kurum", template.institution if template else "")
    dlg.add_line("description", "Açıklama", template.description if template else "")
    dlg.add_combo(
        "category", "Kategori", ODEME_KATEGORILERI,
        template.category if template else "Diğer",
    )
    dlg.add_money("amount", "Tutar", template.amount if template else 0)
    dlg.add_line("person", "Kişi", template.person if template else "")
    dlg.add_combo(
        "recurrence", "Tekrarlama Tipi", RECURRENCE_TYPES,
        template.recurrence_type if template else RECURRENCE_TYPES[0],
    )
    dlg.add_day_spin(
        "payment_day", "Ödeme Günü",
        template.payment_day if template else None,
    )
    dlg.add_date(
        "start", "Başlangıç Tarihi",
        template.start_date if template else today(),
    )
    dlg.add_date("end", "Bitiş Tarihi", template.end_date if template else None)
    _product_combo(
        dlg, finance_service,
        template.related_financial_product_id if template else None,
    )
    dlg.add_text("note", "Not", template.note if template else "")
    dlg.add_combo(
        "active", "Durum", ["Aktif", "Pasif"],
        "Aktif" if (template.is_active if template else True) else "Pasif",
    )

    if dlg.exec_():
        if not dlg.get_line("name") or not dlg.get_line("institution"):
            show_error(parent, "Hata", "Şablon adı ve kurum zorunludur.")
            return None
        if dlg.get_money("amount") < 0:
            show_error(parent, "Hata", "Tutar negatif olamaz.")
            return None
        if not dlg.validate_dates(
            parent,
            ("start", "Başlangıç Tarihi"),
            ("end", "Bitiş Tarihi"),
        ):
            return None

        start = dlg.get_date("start", allow_empty=False)
        end = dlg.get_date("end")
        if end and end < start:
            show_error(parent, "Hata", "Bitiş tarihi başlangıçtan önce olamaz.")
            return None

        return PaymentTemplate(
            id=template.id if template else None,
            template_name=dlg.get_line("name"),
            institution=dlg.get_line("institution"),
            description=dlg.get_line("description"),
            category=dlg.get_combo("category"),
            amount=dlg.get_money("amount"),
            person=dlg.get_line("person"),
            recurrence_type=dlg.get_combo("recurrence"),
            payment_day=dlg.get_day("payment_day"),
            start_date=start,
            end_date=end,
            related_financial_product_id=_selected_product_id(dlg),
            note=dlg.get_text("note"),
            is_active=dlg.get_combo("active") == "Aktif",
            created_at=template.created_at if template else None,
        )
    return None


def generation_range_dialog(parent) -> Optional[Tuple[date, date]]:
    dlg = FormDialog("Ödeme Üretim Aralığı", parent)
    dlg.add_date("start", "Başlangıç Tarihi", today())
    dlg.add_date("end", "Bitiş Tarihi", add_months(today(), 12))

    if dlg.exec_():
        if not dlg.validate_dates(
            parent,
            ("start", "Başlangıç Tarihi"),
            ("end", "Bitiş Tarihi"),
        ):
            return None
        start = dlg.get_date("start", allow_empty=False)
        end = dlg.get_date("end", allow_empty=False)
        if end < start:
            show_error(parent, "Hata", "Bitiş tarihi başlangıçtan önce olamaz.")
            return None
        return start, end
    return None


def format_generation_summary(result: GenerationResult) -> str:
    return (
        f"İşlenen şablon: {result.templates_processed}\n"
        f"Oluşturulan ödeme: {result.created}\n"
        f"Zaten mevcut (atlandı): {result.skipped}"
    )
