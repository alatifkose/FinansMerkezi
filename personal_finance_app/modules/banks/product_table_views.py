"""Finansal ürün alt sekme tablo tanımları ve satır oluşturma."""

from typing import Dict, List, Optional, Tuple

from models.financial_product import FinancialProduct
from services.finance_service import FinanceService
from services.credit_card_service import CreditCardService
from services.installment_card_purchase_service import InstallmentCardPurchaseService
from services.installment_cash_advance_service import InstallmentCashAdvanceService
from services.installment_overdraft_service import InstallmentOverdraftService
from ui.widgets import set_table_row
from utils.date_utils import format_date, format_day
from utils.money_utils import format_money

PRODUCT_SUB_TABS = [
    ("Tümü", ""),
    ("KMH", "KMH"),
    ("Kredi Kartları", "Kredi Kartı"),
    ("Taksitli Kart Harcamaları", "Taksitli Kart Harcaması"),
    ("Taksitli KMH", "Taksitli KMH"),
    ("Taksitli Nakit Avans", "Taksitli Nakit Avans"),
    ("Krediler", "Kredi"),
    ("Diğer", "Diğer"),
]

PRODUCT_TABLE_HEADERS: Dict[str, List[str]] = {
    "Tümü": [
        "ID", "Ürün Tipi", "Banka", "Ürün Adı", "Ana Para / Limit",
        "Kullanılan / Borç", "Kalan Anapara", "Kalan Geri Ödeme",
        "Taksit Tutarı", "Kalan Taksit", "Durum",
    ],
    "KMH": [
        "ID", "Banka", "Ürün Adı", "KMH Limiti", "Normal Kullanılan",
        "Taksitli KMH Blokesi", "Kullanılabilir KMH", "Hesap Kesim Günü",
        "Son Ödeme Günü", "Durum",
    ],
    "Kredi Kartları": [
        "ID", "Banka", "Kart Adı", "Kart Limiti", "Açık Ekstre Borcu",
        "Dönem İçi Harcama", "Taksit Borcu", "Toplam Kart Yükü",
        "Kullanılabilir Kart Limiti", "Nakit Avans Limiti",
        "Nakit Avans Kullanılan", "Kullanılabilir Nakit Avans",
        "Ekstre Kesim Günü", "Son Ödeme Günü", "Durum",
    ],
    "Taksitli Kart Harcamaları": [
        "ID", "Banka", "Bağlı Kart", "Harcama Adı", "Harcama Türü",
        "Ana Tutar", "Toplam Geri Ödeme", "Kalan Geri Ödeme",
        "Taksit Tutarı", "Toplam Taksit", "Ödenen Taksit", "Kalan Taksit",
        "İlk Taksit", "Vade Bitiş", "Durum",
    ],
    "Taksitli KMH": [
        "ID", "Banka", "Bağlı KMH", "Ürün Adı", "Ana Para",
        "Toplam Geri Ödeme", "Kalan Anapara", "Kalan Geri Ödeme",
        "Taksit Tutarı", "Toplam Taksit", "Ödenen Taksit", "Kalan Taksit",
        "Vade Bitiş", "Durum",
    ],
    "Taksitli Nakit Avans": [
        "ID", "Banka", "Bağlı Kredi Kartı", "Ürün Adı", "Ana Para",
        "Toplam Geri Ödeme", "Kalan Geri Ödeme", "Kalan Nakit Avans Blokesi",
        "Taksit Tutarı", "Toplam Taksit", "Ödenen Taksit", "Kalan Taksit",
        "Vade Bitiş", "Durum",
    ],
    "Krediler": [
        "ID", "Banka", "Kredi Adı", "Kredi Türü", "Ana Para",
        "Toplam Geri Ödeme", "Kalan Anapara", "Kalan Geri Ödeme",
        "Taksit Tutarı", "Toplam Taksit", "Ödenen Taksit", "Kalan Taksit",
        "Vade Bitiş", "Durum",
    ],
    "Diğer": [
        "ID", "Banka/Kurum", "Ürün Adı", "Limit", "Kullanılan",
        "Borç", "Açıklama", "Durum",
    ],
}


def product_status(product: FinancialProduct) -> str:
    if product.is_installment_product and not product.schedule_complete:
        return "Taslak"
    return "Aktif" if product.is_active else "Pasif"


def _linked_kmh_name(service: FinanceService, product: FinancialProduct) -> str:
    if not product.linked_kmh_product_id:
        return "—"
    kmh = service.get_financial_product(product.linked_kmh_product_id)
    if not kmh:
        return "Bağlı KMH bulunamadı"
    return kmh.product_name


def _linked_card_name(service: FinanceService, product: FinancialProduct) -> str:
    if not product.linked_credit_card_product_id:
        return "—"
    card = service.get_financial_product(product.linked_credit_card_product_id)
    if not card:
        return "Bağlı kart bulunamadı"
    return card.product_name


def _principal_or_limit(product: FinancialProduct) -> float:
    if product.product_type in ("KMH", "Kredi Kartı", "Diğer"):
        return product.limit_amount
    return product.principal_amount


def _used_or_debt(product: FinancialProduct) -> float:
    if product.product_type == "KMH":
        return product.used_amount
    if product.product_type == "Kredi Kartı":
        return product.debt_amount
    if product.product_type == "Diğer":
        return product.used_amount or product.debt_amount
    if product.product_type == "Taksitli KMH":
        return product.effective_remaining_principal()
    if product.product_type == "Taksitli Nakit Avans":
        return product.remaining_blocked_cash_advance_amount or product.blocked_cash_advance_amount
    if product.product_type == "Taksitli Kart Harcaması":
        return product.effective_remaining_repayment()
    if product.product_type == "Kredi":
        return product.effective_remaining_repayment()
    return 0.0


class ProductTableFiller:
    def __init__(
        self,
        service: FinanceService,
        overdraft_service: InstallmentOverdraftService,
    ):
        self.service = service
        self.overdraft_service = overdraft_service

    def populate(
        self,
        tab_key: str,
        table,
        products: List[FinancialProduct],
        blocking_map: Optional[Dict[int, float]] = None,
    ) -> None:
        blocking_map = blocking_map or self.overdraft_service.blocking_principal_by_kmh()
        ca_svc = InstallmentCashAdvanceService()
        card_blocking_map = ca_svc.blocking_by_card()
        purchase_map = InstallmentCardPurchaseService().remaining_repayment_by_card()
        card_svc = CreditCardService()
        for product in products:
            row_data, sort_vals, status_col = self._build_row(
                tab_key, product, blocking_map, card_blocking_map, purchase_map, card_svc
            )
            set_table_row(
                table,
                table.rowCount(),
                row_data,
                status_col=status_col,
                sort_values=sort_vals,
            )

    def _build_row(
        self,
        tab_key: str,
        p: FinancialProduct,
        blocking_map: Dict[int, float],
        card_blocking_map: Dict[int, float],
        purchase_map: Dict[int, float],
        card_svc: CreditCardService,
    ) -> Tuple[list, list, int]:
        builders = {
            "Tümü": self._row_all,
            "KMH": lambda prod: self._row_kmh(prod, blocking_map),
            "Kredi Kartları": lambda prod: self._row_card(
                prod, card_blocking_map, purchase_map, card_svc
            ),
            "Taksitli Kart Harcamaları": self._row_taksitli_kart_harcamasi,
            "Taksitli KMH": self._row_taksitli_kmh,
            "Taksitli Nakit Avans": self._row_taksitli_nakit_avans,
            "Krediler": self._row_credit,
            "Diğer": self._row_other,
        }
        return builders[tab_key](p)

    def _row_all(self, p: FinancialProduct) -> Tuple[list, list, int]:
        bank = self.service.get_product_bank_display(p)
        status = product_status(p)
        if p.product_type in (
            "Taksitli KMH", "Kredi", "Taksitli Nakit Avans", "Taksitli Kart Harcaması",
        ):
            kalan_anapara = p.effective_remaining_principal()
            kalan_geri = p.effective_remaining_repayment()
            kalan_anapara_text = format_money(kalan_anapara)
            kalan_geri_text = format_money(kalan_geri)
        else:
            kalan_anapara = 0.0
            kalan_geri = 0.0
            kalan_anapara_text = "—"
            kalan_geri_text = "—"

        if p.is_installment_product:
            taksit_tutar = p.installment_amount
            kalan_taksit = p.remaining_installments
            taksit_text = format_money(taksit_tutar)
            taksit_sort = taksit_tutar
            kalan_taksit_text = str(kalan_taksit)
        else:
            taksit_sort = 0.0
            kalan_taksit = 0
            taksit_text = "—"
            kalan_taksit_text = "—"

        return (
            [
                p.id, p.product_type, bank, p.product_name,
                format_money(_principal_or_limit(p)),
                format_money(_used_or_debt(p)),
                kalan_anapara_text,
                kalan_geri_text,
                taksit_text,
                kalan_taksit_text,
                status,
            ],
            [
                p.id, p.product_type.lower(), bank.lower(), p.product_name.lower(),
                _principal_or_limit(p), _used_or_debt(p),
                kalan_anapara, kalan_geri, taksit_sort, kalan_taksit,
                1 if p.is_active else 0,
            ],
            10,
        )

    def _row_kmh(
        self, p: FinancialProduct, blocking_map: Dict[int, float]
    ) -> Tuple[list, list, int]:
        bank = self.service.get_product_bank_display(p)
        blocked = blocking_map.get(p.id, 0.0)
        avail = self.overdraft_service.kmh_available(p, blocking_map)
        status = product_status(p)
        return (
            [
                p.id, bank, p.product_name,
                format_money(p.limit_amount),
                format_money(p.used_amount),
                format_money(blocked),
                format_money(avail),
                format_day(p.statement_day),
                format_day(p.due_day),
                status,
            ],
            [
                p.id, bank.lower(), p.product_name.lower(),
                p.limit_amount, p.used_amount, blocked, avail,
                p.statement_day or 0, p.due_day or 0,
                1 if p.is_active else 0,
            ],
            9,
        )

    def _row_card(
        self,
        p: FinancialProduct,
        card_blocking_map: Dict[int, float],
        purchase_map: Dict[int, float],
        card_svc: CreditCardService,
    ) -> Tuple[list, list, int]:
        bank = self.service.get_product_bank_display(p)
        status = product_status(p)
        ca_svc = InstallmentCashAdvanceService()
        avail_avans = ca_svc.cash_advance_available(p, card_blocking_map)
        m = card_svc.get_card_metrics(p, purchase_map)
        return (
            [
                p.id, bank, p.product_name,
                format_money(p.limit_amount),
                format_money(m["open_statement"]),
                format_money(m["period_spending"]),
                format_money(m["installment_debt"]),
                format_money(m["total_load"]),
                format_money(m["available_limit"]),
                format_money(p.cash_advance_limit),
                format_money(p.cash_advance_used),
                format_money(avail_avans),
                format_day(p.statement_day),
                format_day(p.due_day),
                status,
            ],
            [
                p.id, bank.lower(), p.product_name.lower(),
                p.limit_amount, m["open_statement"], m["period_spending"],
                m["installment_debt"], m["total_load"], m["available_limit"],
                p.cash_advance_limit, p.cash_advance_used,
                avail_avans,
                p.statement_day or 0, p.due_day or 0,
                1 if p.is_active else 0,
            ],
            14,
        )

    def _row_taksitli_kart_harcamasi(self, p: FinancialProduct) -> Tuple[list, list, int]:
        bank = self.service.get_product_bank_display(p)
        status = product_status(p)
        return (
            [
                p.id, bank, _linked_card_name(self.service, p), p.product_name,
                p.purchase_type or "—",
                format_money(p.principal_amount),
                format_money(p.total_repayment_amount or p.effective_remaining_repayment()),
                format_money(p.effective_remaining_repayment()),
                format_money(p.installment_amount),
                str(p.installment_count),
                str(p.paid_installment_count),
                str(p.remaining_installments),
                format_date(p.installment_date),
                format_date(p.maturity_date),
                status,
            ],
            [
                p.id, bank.lower(), _linked_card_name(self.service, p).lower(),
                p.product_name.lower(), (p.purchase_type or "").lower(),
                p.principal_amount,
                p.total_repayment_amount or p.effective_remaining_repayment(),
                p.effective_remaining_repayment(),
                p.installment_amount, p.installment_count,
                p.paid_installment_count, p.remaining_installments,
                p.installment_date.toordinal() if p.installment_date else 0,
                p.maturity_date.toordinal() if p.maturity_date else 0,
                1 if p.is_active else 0,
            ],
            14,
        )

    def _row_taksitli_kmh(self, p: FinancialProduct) -> Tuple[list, list, int]:
        bank = self.service.get_product_bank_display(p)
        status = product_status(p)
        return (
            [
                p.id, bank, _linked_kmh_name(self.service, p), p.product_name,
                format_money(p.principal_amount),
                format_money(p.total_repayment_amount or p.effective_remaining_repayment()),
                format_money(p.effective_remaining_principal()),
                format_money(p.effective_remaining_repayment()),
                format_money(p.installment_amount),
                str(p.installment_count),
                str(p.paid_installment_count),
                str(p.remaining_installments),
                format_date(p.maturity_date),
                status,
            ],
            [
                p.id, bank.lower(), _linked_kmh_name(self.service, p).lower(),
                p.product_name.lower(), p.principal_amount,
                p.total_repayment_amount or p.effective_remaining_repayment(),
                p.effective_remaining_principal(),
                p.effective_remaining_repayment(),
                p.installment_amount, p.installment_count,
                p.paid_installment_count, p.remaining_installments,
                p.maturity_date.toordinal() if p.maturity_date else 0,
                1 if p.is_active else 0,
            ],
            13,
        )

    def _row_taksitli_nakit_avans(self, p: FinancialProduct) -> Tuple[list, list, int]:
        bank = self.service.get_product_bank_display(p)
        status = product_status(p)
        remaining_block = (
            p.remaining_blocked_cash_advance_amount or p.blocked_cash_advance_amount
        )
        return (
            [
                p.id, bank, _linked_card_name(self.service, p), p.product_name,
                format_money(p.principal_amount),
                format_money(p.total_repayment_amount or p.effective_remaining_repayment()),
                format_money(p.effective_remaining_repayment()),
                format_money(remaining_block),
                format_money(p.installment_amount),
                str(p.installment_count),
                str(p.paid_installment_count),
                str(p.remaining_installments),
                format_date(p.maturity_date),
                status,
            ],
            [
                p.id, bank.lower(), _linked_card_name(self.service, p).lower(),
                p.product_name.lower(), p.principal_amount,
                p.total_repayment_amount or p.effective_remaining_repayment(),
                p.effective_remaining_repayment(), remaining_block,
                p.installment_amount, p.installment_count,
                p.paid_installment_count, p.remaining_installments,
                p.maturity_date.toordinal() if p.maturity_date else 0,
                1 if p.is_active else 0,
            ],
            13,
        )

    def _row_credit(self, p: FinancialProduct) -> Tuple[list, list, int]:
        bank = self.service.get_product_bank_display(p)
        status = product_status(p)
        return (
            [
                p.id, bank, p.product_name, p.credit_type or "—",
                format_money(p.principal_amount),
                format_money(p.total_repayment_amount or p.effective_remaining_repayment()),
                format_money(p.effective_remaining_principal()),
                format_money(p.effective_remaining_repayment()),
                format_money(p.installment_amount),
                str(p.installment_count),
                str(p.paid_installment_count),
                str(p.remaining_installments),
                format_date(p.maturity_date),
                status,
            ],
            [
                p.id, bank.lower(), p.product_name.lower(),
                (p.credit_type or "").lower(), p.principal_amount,
                p.total_repayment_amount or p.effective_remaining_repayment(),
                p.effective_remaining_principal(),
                p.effective_remaining_repayment(),
                p.installment_amount, p.installment_count,
                p.paid_installment_count, p.remaining_installments,
                p.maturity_date.toordinal() if p.maturity_date else 0,
                1 if p.is_active else 0,
            ],
            13,
        )

    def _row_other(self, p: FinancialProduct) -> Tuple[list, list, int]:
        bank = self.service.get_product_bank_display(p)
        status = product_status(p)
        return (
            [
                p.id, bank, p.product_name,
                format_money(p.limit_amount),
                format_money(p.used_amount),
                format_money(p.debt_amount),
                p.description or "—",
                status,
            ],
            [
                p.id, bank.lower(), p.product_name.lower(),
                p.limit_amount, p.used_amount, p.debt_amount,
                (p.description or "").lower(),
                1 if p.is_active else 0,
            ],
            7,
        )


def _type_for_tab(tab_key: str) -> str:
    for label, ptype in PRODUCT_SUB_TABS:
        if label == tab_key:
            return ptype
    return ""
