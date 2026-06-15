"""Finansal ürün modeli — KMH, kredi kartı, kredi vb."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date
from utils.decimal_utils import money, to_float

PRODUCT_TYPES = [
    "KMH",
    "Kredi Kartı",
    "Kredi",
    "Taksitli KMH",
    "Taksitli Kart Harcaması",
    "Taksitli Nakit Avans",
    "Diğer",
]

INSTALLMENT_PRODUCT_TYPES = (
    "Kredi",
    "Taksitli KMH",
    "Taksitli Kart Harcaması",
    "Taksitli Nakit Avans",
)

PURCHASE_TYPES = ["Peşin Fiyatına Taksit", "Faizli Taksit"]

PURCHASE_CATEGORIES = [
    "Araç",
    "Ev",
    "Elektronik",
    "Sağlık",
    "Market",
    "Giyim",
    "Mobilya",
    "Beyaz Eşya",
    "Diğer",
]

CREDIT_TYPES = [
    "İhtiyaç Kredisi",
    "Tüketici Kredisi",
    "Taşıt Kredisi",
    "Konut Kredisi",
    "Taksitli Kredi",
    "Diğer",
]


@dataclass
class FinancialProduct:
    product_type: str
    product_name: str
    bank_name: str = ""
    currency: str = "TRY"
    linked_account_id: Optional[int] = None
    limit_amount: float = 0.0
    used_amount: float = 0.0
    debt_amount: float = 0.0
    available_amount: float = 0.0
    cash_advance_limit: float = 0.0
    cash_advance_used: float = 0.0
    interest_rate: float = 0.0
    statement_day: Optional[int] = None
    due_day: Optional[int] = None
    statement_date: Optional[date] = None
    due_date: Optional[date] = None
    installment_date: Optional[date] = None
    installment_amount: float = 0.0
    installment_day: Optional[int] = None
    principal_amount: float = 0.0
    remaining_debt: float = 0.0
    total_repayment_amount: float = 0.0
    remaining_principal_amount: float = 0.0
    remaining_repayment_amount: float = 0.0
    installment_count: int = 0
    paid_installment_count: int = 0
    linked_kmh_product_id: Optional[int] = None
    linked_credit_card_product_id: Optional[int] = None
    purchase_type: Optional[str] = None
    purchase_category: Optional[str] = None
    total_interest_fee: float = 0.0
    card_debt_includes_installments: bool = True
    blocked_cash_advance_amount: float = 0.0
    remaining_blocked_cash_advance_amount: float = 0.0
    disbursement_date: Optional[date] = None
    monthly_interest_rate: float = 0.0
    schedule_complete: bool = False
    credit_type: Optional[str] = None
    start_date: Optional[date] = None
    maturity_date: Optional[date] = None
    description: str = ""
    is_active: bool = True
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @property
    def is_installment_product(self) -> bool:
        return self.product_type in INSTALLMENT_PRODUCT_TYPES

    @property
    def remaining_installments(self) -> int:
        return max(0, self.installment_count - self.paid_installment_count)

    @property
    def opened_kmh_limit(self) -> float:
        if self.product_type != "Taksitli KMH":
            return 0.0
        return to_float(
            money(self.principal_amount) - money(self.remaining_principal_amount)
        )

    @property
    def opened_cash_advance_limit(self) -> float:
        if self.product_type != "Taksitli Nakit Avans":
            return 0.0
        blocked = self.blocked_cash_advance_amount or self.total_repayment_amount
        return to_float(money(blocked) - money(self.remaining_blocked_cash_advance_amount))

    def recalculate_available(self) -> None:
        if self.product_type == "KMH":
            self.available_amount = max(0.0, self.limit_amount - self.used_amount)
        elif self.product_type == "Kredi Kartı":
            self.available_amount = max(0.0, self.limit_amount - self.debt_amount)
        elif self.product_type in INSTALLMENT_PRODUCT_TYPES:
            self.available_amount = 0.0
        else:
            self.available_amount = max(0.0, self.limit_amount - self.used_amount)

    @property
    def kullanilabilir_kart_limiti(self) -> float:
        if self.product_type != "Kredi Kartı":
            return 0.0
        return max(0.0, self.limit_amount - self.debt_amount)

    @property
    def kullanilabilir_nakit_avans(self) -> float:
        if self.product_type != "Kredi Kartı":
            return 0.0
        return max(0.0, self.cash_advance_limit - self.cash_advance_used)

    @property
    def kullanilabilir_kmh(self) -> float:
        if self.product_type != "KMH":
            return 0.0
        return max(0.0, self.limit_amount - self.used_amount)

    def payment_schedule_day(self, kind: str = "due") -> Optional[int]:
        mapping = {
            "due": self.due_day,
            "statement": self.statement_day,
            "installment": self.installment_day,
        }
        return mapping.get(kind)

    def effective_remaining_repayment(self) -> float:
        if self.remaining_repayment_amount:
            return self.remaining_repayment_amount
        return self.remaining_debt

    def effective_remaining_principal(self) -> float:
        if self.remaining_principal_amount:
            return self.remaining_principal_amount
        return self.principal_amount if self.is_installment_product else 0.0

    def counts_in_summary_totals(self) -> bool:
        """Özet kart ve limit hesaplarına dahil edilsin mi?"""
        if not self.is_installment_product:
            return False
        if self.schedule_complete:
            return True
        if self.installment_count == 0 and (
            self.remaining_debt > 0 or self.remaining_repayment_amount > 0
        ):
            return True
        return False

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "FinancialProduct":
        return cls(
            id=row["id"],
            product_type=row["product_type"],
            bank_name=row.get("bank_name") or "",
            linked_account_id=row.get("linked_account_id"),
            product_name=row["product_name"],
            currency=row.get("currency") or "TRY",
            limit_amount=float(row.get("limit_amount") or 0),
            used_amount=float(row.get("used_amount") or 0),
            debt_amount=float(row.get("debt_amount") or 0),
            available_amount=float(row.get("available_amount") or 0),
            cash_advance_limit=float(row.get("cash_advance_limit") or 0),
            cash_advance_used=float(row.get("cash_advance_used") or 0),
            interest_rate=float(row.get("interest_rate") or 0),
            statement_day=row.get("statement_day"),
            due_day=row.get("due_day"),
            statement_date=from_db_date(row.get("statement_date")),
            due_date=from_db_date(row.get("due_date")),
            installment_date=from_db_date(row.get("installment_date")),
            installment_amount=float(row.get("installment_amount") or 0),
            installment_day=row.get("installment_day"),
            principal_amount=float(row.get("principal_amount") or 0),
            remaining_debt=float(row.get("remaining_debt") or 0),
            total_repayment_amount=float(row.get("total_repayment_amount") or 0),
            remaining_principal_amount=float(row.get("remaining_principal_amount") or 0),
            remaining_repayment_amount=float(row.get("remaining_repayment_amount") or 0),
            installment_count=int(row.get("installment_count") or 0),
            paid_installment_count=int(row.get("paid_installment_count") or 0),
            linked_kmh_product_id=row.get("linked_kmh_product_id"),
            linked_credit_card_product_id=row.get("linked_credit_card_product_id"),
            purchase_type=row.get("purchase_type"),
            purchase_category=row.get("purchase_category"),
            total_interest_fee=float(row.get("total_interest_fee") or 0),
            card_debt_includes_installments=bool(
                row.get("card_debt_includes_installments", 1)
            ),
            blocked_cash_advance_amount=float(row.get("blocked_cash_advance_amount") or 0),
            remaining_blocked_cash_advance_amount=float(
                row.get("remaining_blocked_cash_advance_amount") or 0
            ),
            disbursement_date=from_db_date(row.get("disbursement_date")),
            monthly_interest_rate=float(row.get("monthly_interest_rate") or 0),
            schedule_complete=bool(row.get("schedule_complete")),
            credit_type=row.get("credit_type"),
            start_date=from_db_date(row.get("start_date")),
            maturity_date=from_db_date(row.get("maturity_date")),
            description=row.get("description") or "",
            is_active=bool(row["is_active"]),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        self.recalculate_available()
        now = datetime.now().isoformat()
        return {
            "product_type": self.product_type,
            "bank_name": self.bank_name,
            "linked_account_id": self.linked_account_id,
            "product_name": self.product_name,
            "currency": self.currency,
            "limit_amount": self.limit_amount,
            "used_amount": self.used_amount,
            "debt_amount": self.debt_amount,
            "available_amount": self.available_amount,
            "cash_advance_limit": self.cash_advance_limit,
            "cash_advance_used": self.cash_advance_used,
            "interest_rate": self.interest_rate,
            "statement_day": self.statement_day,
            "due_day": self.due_day,
            "statement_date": to_db_date(self.statement_date),
            "due_date": to_db_date(self.due_date),
            "installment_date": to_db_date(self.installment_date),
            "installment_amount": self.installment_amount,
            "installment_day": self.installment_day,
            "principal_amount": to_float(money(self.principal_amount)),
            "remaining_debt": self.remaining_debt,
            "total_repayment_amount": to_float(money(self.total_repayment_amount)),
            "remaining_principal_amount": to_float(money(self.remaining_principal_amount)),
            "remaining_repayment_amount": to_float(money(self.remaining_repayment_amount)),
            "installment_count": self.installment_count,
            "paid_installment_count": self.paid_installment_count,
            "linked_kmh_product_id": self.linked_kmh_product_id,
            "linked_credit_card_product_id": self.linked_credit_card_product_id,
            "purchase_type": self.purchase_type,
            "purchase_category": self.purchase_category,
            "total_interest_fee": to_float(money(self.total_interest_fee)),
            "card_debt_includes_installments": (
                1 if self.card_debt_includes_installments else 0
            ),
            "blocked_cash_advance_amount": to_float(money(self.blocked_cash_advance_amount)),
            "remaining_blocked_cash_advance_amount": to_float(
                money(self.remaining_blocked_cash_advance_amount)
            ),
            "disbursement_date": to_db_date(self.disbursement_date),
            "monthly_interest_rate": self.monthly_interest_rate,
            "schedule_complete": 1 if self.schedule_complete else 0,
            "credit_type": self.credit_type,
            "start_date": to_db_date(self.start_date),
            "maturity_date": to_db_date(self.maturity_date),
            "description": self.description,
            "is_active": 1 if self.is_active else 0,
            "created_at": self.created_at or now,
            "updated_at": now,
        }


def merge_simple_product_update(
    existing: FinancialProduct, updated: FinancialProduct
) -> FinancialProduct:
    """KMH / Kredi Kartı / Diğer formlarından gelen kısmi kaydı mevcut veriyle birleştirir."""
    preserve = (
        "total_repayment_amount", "remaining_principal_amount",
        "remaining_repayment_amount", "installment_count", "paid_installment_count",
        "linked_kmh_product_id", "linked_credit_card_product_id",
        "purchase_type", "purchase_category", "total_interest_fee",
        "blocked_cash_advance_amount", "remaining_blocked_cash_advance_amount",
        "purchase_type", "purchase_category", "total_interest_fee",
        "schedule_complete", "credit_type", "start_date", "maturity_date",
        "monthly_interest_rate", "disbursement_date", "installment_date",
        "installment_day", "remaining_debt", "principal_amount",
        "installment_amount", "statement_date", "due_date", "currency",
    )
    updated.id = existing.id
    updated.created_at = existing.created_at
    updated.product_type = existing.product_type
    for field in preserve:
        setattr(updated, field, getattr(existing, field))
    return updated
