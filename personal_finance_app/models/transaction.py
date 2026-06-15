"""Para hareketi modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date

HAREKET_TIPLERI = [
    "Gelir",
    "Gider",
    "Transfer",
    "Borç Alma",
    "Borç Verme",
    "Borç Ödeme",
    "Trade Hesabına Para Gönderme",
    "Trade Hesabından Para Çekme",
    "Diğer",
]


@dataclass
class Transaction:
    tarih: date
    hareket_tipi: str
    tutar: float
    para_birimi: str = "TRY"
    kaynak_hesap_id: Optional[int] = None
    hedef_hesap_id: Optional[int] = None
    kisi_kurum: str = ""
    aciklama: str = ""
    ilgili_borc_id: Optional[int] = None
    ilgili_trade_hesap_id: Optional[int] = None
    not_: str = ""
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Transaction":
        return cls(
            id=row["id"],
            tarih=from_db_date(row["tarih"]),
            hareket_tipi=row["hareket_tipi"],
            kaynak_hesap_id=row.get("kaynak_hesap_id"),
            hedef_hesap_id=row.get("hedef_hesap_id"),
            kisi_kurum=row.get("kisi_kurum") or "",
            tutar=float(row["tutar"]),
            para_birimi=row["para_birimi"],
            aciklama=row.get("aciklama") or "",
            ilgili_borc_id=row.get("ilgili_borc_id"),
            ilgili_trade_hesap_id=row.get("ilgili_trade_hesap_id"),
            not_=row.get("notlar") or "",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "tarih": to_db_date(self.tarih),
            "hareket_tipi": self.hareket_tipi,
            "kaynak_hesap_id": self.kaynak_hesap_id,
            "hedef_hesap_id": self.hedef_hesap_id,
            "kisi_kurum": self.kisi_kurum,
            "tutar": self.tutar,
            "para_birimi": self.para_birimi,
            "aciklama": self.aciklama,
            "ilgili_borc_id": self.ilgili_borc_id,
            "ilgili_trade_hesap_id": self.ilgili_trade_hesap_id,
            "notlar": self.not_,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
