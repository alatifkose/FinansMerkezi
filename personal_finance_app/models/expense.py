"""Harcama modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from utils.date_utils import from_db_date, to_db_date

HARCAMA_KATEGORILERI = [
    "Araç",
    "Ev",
    "Market",
    "Yakıt",
    "Tamir-Bakım",
    "Sağlık",
    "Taşınma",
    "Faiz-Komisyon",
    "Trade Gideri",
    "Diğer",
]

ARAC_ALT_KATEGORILERI = [
    "Yakıt",
    "Tamir",
    "Parça",
    "Usta İşçilik",
    "Sigorta",
    "Vergi",
    "Muayene",
    "LPG",
    "Otopark",
    "Diğer",
]

EV_ALT_KATEGORILERI = [
    "Kira",
    "Aidat",
    "Fatura",
    "Eşya",
    "Tamir",
    "Diğer",
]

FAIZ_KOMISYON_ALT_KATEGORILERI = [
    "KMH Faizi",
    "Kredi Kartı Faizi",
    "EFT/Havale Ücreti",
    "Komisyon",
    "Diğer",
]

DIGER_ALT_KATEGORILERI = ["Diğer"]

ALT_KATEGORI_MAP = {
    "Araç": ARAC_ALT_KATEGORILERI,
    "Ev": EV_ALT_KATEGORILERI,
    "Faiz-Komisyon": FAIZ_KOMISYON_ALT_KATEGORILERI,
}


def alt_kategoriler_for(kategori: str) -> List[str]:
    return ALT_KATEGORI_MAP.get(kategori, DIGER_ALT_KATEGORILERI)


@dataclass
class Expense:
    tarih: date
    kategori: str
    tutar: float
    alt_kategori: str = ""
    odeme_hesabi_id: Optional[int] = None
    affects_balance: bool = False
    balance_effect_amount: float = 0.0
    aciklama: str = ""
    not_: str = ""
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Expense":
        return cls(
            id=row["id"],
            tarih=from_db_date(row["tarih"]),
            kategori=row["kategori"],
            alt_kategori=row.get("alt_kategori") or "",
            tutar=float(row["tutar"]),
            odeme_hesabi_id=row.get("odeme_hesabi_id"),
            affects_balance=bool(
                row.get("affects_balance") or row.get("deduct_from_balance")
            ),
            balance_effect_amount=float(row.get("balance_effect_amount") or 0),
            aciklama=row.get("aciklama") or "",
            not_=row.get("notlar") or "",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "tarih": to_db_date(self.tarih),
            "kategori": self.kategori,
            "alt_kategori": self.alt_kategori,
            "tutar": self.tutar,
            "odeme_hesabi_id": self.odeme_hesabi_id,
            "affects_balance": 1 if self.affects_balance else 0,
            "balance_effect_amount": self.balance_effect_amount,
            "aciklama": self.aciklama,
            "notlar": self.not_,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
