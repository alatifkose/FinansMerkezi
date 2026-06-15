"""Finansal ürün taksit planı modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date
from utils.decimal_utils import money, to_float

INSTALLMENT_STATUSES = [
    "Bekliyor",
    "Ödendi",
    "Gecikti",
    "Kısmi Ödendi",
    "İptal",
]


@dataclass
class FinancialProductInstallment:
    financial_product_id: int
    installment_no: int
    due_date: date
    installment_amount: float
    principal_amount: float
    interest_amount: float = 0.0
    kkdf_amount: float = 0.0
    bsmv_amount: float = 0.0
    other_cost_amount: float = 0.0
    remaining_principal_after: float = 0.0
    status: str = "Bekliyor"
    paid_date: Optional[date] = None
    actual_paid_amount: Optional[float] = None
    actual_principal_paid: Optional[float] = None
    note: str = ""
    cash_advance_limit_release_amount: float = 0.0
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @property
    def is_paid(self) -> bool:
        return self.status == "Ödendi"

    @property
    def components_total(self) -> float:
        return to_float(
            money(self.principal_amount)
            + money(self.interest_amount)
            + money(self.kkdf_amount)
            + money(self.bsmv_amount)
            + money(self.other_cost_amount)
        )

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "FinancialProductInstallment":
        return cls(
            id=row["id"],
            financial_product_id=row["financial_product_id"],
            installment_no=int(row["installment_no"]),
            due_date=from_db_date(row["due_date"]),
            installment_amount=float(row["installment_amount"]),
            principal_amount=float(row["principal_amount"]),
            interest_amount=float(row.get("interest_amount") or 0),
            kkdf_amount=float(row.get("kkdf_amount") or 0),
            bsmv_amount=float(row.get("bsmv_amount") or 0),
            other_cost_amount=float(row.get("other_cost_amount") or 0),
            remaining_principal_after=float(row.get("remaining_principal_after") or 0),
            status=row.get("status") or "Bekliyor",
            paid_date=from_db_date(row.get("paid_date")),
            actual_paid_amount=(
                float(row["actual_paid_amount"])
                if row.get("actual_paid_amount") is not None
                else None
            ),
            actual_principal_paid=(
                float(row["actual_principal_paid"])
                if row.get("actual_principal_paid") is not None
                else None
            ),
            note=row.get("note") or "",
            cash_advance_limit_release_amount=float(
                row.get("cash_advance_limit_release_amount") or 0
            ),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "financial_product_id": self.financial_product_id,
            "installment_no": self.installment_no,
            "due_date": to_db_date(self.due_date),
            "installment_amount": to_float(money(self.installment_amount)),
            "principal_amount": to_float(money(self.principal_amount)),
            "interest_amount": to_float(money(self.interest_amount)),
            "kkdf_amount": to_float(money(self.kkdf_amount)),
            "bsmv_amount": to_float(money(self.bsmv_amount)),
            "other_cost_amount": to_float(money(self.other_cost_amount)),
            "remaining_principal_after": to_float(money(self.remaining_principal_after)),
            "status": self.status,
            "paid_date": to_db_date(self.paid_date),
            "actual_paid_amount": (
                to_float(money(self.actual_paid_amount))
                if self.actual_paid_amount is not None
                else None
            ),
            "actual_principal_paid": (
                to_float(money(self.actual_principal_paid))
                if self.actual_principal_paid is not None
                else None
            ),
            "note": self.note,
            "cash_advance_limit_release_amount": to_float(
                money(self.cash_advance_limit_release_amount)
            ),
            "created_at": self.created_at or now,
            "updated_at": now,
        }
