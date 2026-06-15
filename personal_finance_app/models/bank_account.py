"""Banka hesabı modeli — yalnızca nakit/bakiye tutulan hesaplar."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional

BANK_ACCOUNT_TYPES = [
    "Vadesiz TL Hesabı",
    "Vadesiz Döviz Hesabı",
    "Altın Hesabı",
    "Banka Kartı",
    "Diğer",
]

CURRENCIES = [
    "TRY",
    "USD",
    "EUR",
    "GBP",
    "Gram Altın",
    "Çeyrek Altın",
    "Cumhuriyet Altını",
    "Diğer",
]


@dataclass
class BankAccount:
    bank_name: str
    account_type: str
    account_name: str
    currency: str = "TRY"
    cash_balance: float = 0.0
    description: str = ""
    is_active: bool = True
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @property
    def display_label(self) -> str:
        return f"{self.bank_name} - {self.account_name} - {self.currency}"

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "BankAccount":
        return cls(
            id=row["id"],
            bank_name=row["bank_name"],
            account_type=row["account_type"],
            account_name=row["account_name"],
            currency=row["currency"],
            cash_balance=float(row["cash_balance"]),
            description=row.get("description") or "",
            is_active=bool(row["is_active"]),
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "bank_name": self.bank_name,
            "account_type": self.account_type,
            "account_name": self.account_name,
            "currency": self.currency,
            "cash_balance": self.cash_balance,
            "description": self.description,
            "is_active": 1 if self.is_active else 0,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
