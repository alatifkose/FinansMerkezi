"""Kredi kartı ekstre modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date

STATEMENT_STATUSES = ["Bekliyor", "Ödendi", "Gecikti", "İptal"]


@dataclass
class CreditCardStatement:
    credit_card_product_id: int
    statement_date: date
    due_date: date
    statement_amount: float
    status: str = "Bekliyor"
    payment_id: Optional[int] = None
    note: str = ""
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @property
    def is_open(self) -> bool:
        return self.status in ("Bekliyor", "Gecikti")

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "CreditCardStatement":
        return cls(
            id=row["id"],
            credit_card_product_id=row["credit_card_product_id"],
            statement_date=from_db_date(row["statement_date"]),
            due_date=from_db_date(row["due_date"]),
            statement_amount=float(row.get("statement_amount") or 0),
            status=row.get("status") or "Bekliyor",
            payment_id=row.get("payment_id"),
            note=row.get("note") or "",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "credit_card_product_id": self.credit_card_product_id,
            "statement_date": to_db_date(self.statement_date),
            "due_date": to_db_date(self.due_date),
            "statement_amount": self.statement_amount,
            "status": self.status,
            "payment_id": self.payment_id,
            "note": self.note,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
