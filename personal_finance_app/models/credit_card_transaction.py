"""Kredi kartı dönem içi işlem modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date

TRANSACTION_TYPES = ["Harcama", "İade", "Ücret/Komisyon", "Diğer"]
TRANSACTION_STATUSES = ["Dönem İçi", "Ekstreleşti", "İptal"]

TRANSACTION_CATEGORIES = [
    "Market",
    "Giyim",
    "Elektronik",
    "Yakıt",
    "Restoran",
    "Sağlık",
    "Ulaşım",
    "Eğlence",
    "Fatura",
    "Diğer",
]


@dataclass
class CreditCardTransaction:
    credit_card_product_id: int
    transaction_date: date
    description: str
    amount: float
    transaction_type: str = "Harcama"
    category: str = "Diğer"
    status: str = "Dönem İçi"
    statement_id: Optional[int] = None
    note: str = ""
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @property
    def signed_amount(self) -> float:
        if self.transaction_type == "İade":
            return -abs(self.amount)
        return abs(self.amount)

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "CreditCardTransaction":
        return cls(
            id=row["id"],
            credit_card_product_id=row["credit_card_product_id"],
            transaction_date=from_db_date(row["transaction_date"]),
            description=row.get("description") or "",
            category=row.get("category") or "Diğer",
            amount=float(row.get("amount") or 0),
            transaction_type=row.get("transaction_type") or "Harcama",
            status=row.get("status") or "Dönem İçi",
            statement_id=row.get("statement_id"),
            note=row.get("note") or "",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "credit_card_product_id": self.credit_card_product_id,
            "transaction_date": to_db_date(self.transaction_date),
            "description": self.description,
            "category": self.category,
            "amount": abs(self.amount),
            "transaction_type": self.transaction_type,
            "status": self.status,
            "statement_id": self.statement_id,
            "note": self.note,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
