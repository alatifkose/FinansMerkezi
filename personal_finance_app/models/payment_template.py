"""Ödeme şablonu modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date

RECURRENCE_TYPES = ["Aylık"]


@dataclass
class PaymentTemplate:
    template_name: str
    institution: str
    category: str
    amount: float
    payment_day: int
    start_date: date
    description: str = ""
    person: str = ""
    recurrence_type: str = "Aylık"
    end_date: Optional[date] = None
    related_financial_product_id: Optional[int] = None
    note: str = ""
    is_active: bool = True
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "PaymentTemplate":
        return cls(
            id=row["id"],
            template_name=row["template_name"],
            institution=row["institution"],
            description=row.get("description") or "",
            category=row["category"],
            amount=float(row["amount"]),
            person=row.get("person") or "",
            recurrence_type=row.get("recurrence_type") or "Aylık",
            payment_day=int(row["payment_day"]),
            start_date=from_db_date(row["start_date"]),
            end_date=from_db_date(row.get("end_date")),
            related_financial_product_id=row.get("related_financial_product_id"),
            note=row.get("note") or "",
            is_active=bool(row["is_active"]),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "template_name": self.template_name,
            "institution": self.institution,
            "description": self.description,
            "category": self.category,
            "amount": self.amount,
            "person": self.person,
            "recurrence_type": self.recurrence_type,
            "payment_day": self.payment_day,
            "start_date": to_db_date(self.start_date),
            "end_date": to_db_date(self.end_date),
            "related_financial_product_id": self.related_financial_product_id,
            "note": self.note,
            "is_active": 1 if self.is_active else 0,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
