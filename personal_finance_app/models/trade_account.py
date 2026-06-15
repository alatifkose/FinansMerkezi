"""Trade hesabı modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date


@dataclass
class TradeAccount:
    hesap_adi: str
    araci_kurum: str = ""
    para_birimi: str = "TRY"
    baslangic_tarihi: Optional[date] = None
    baslangic_sermayesi: float = 0.0
    aktif_mi: bool = True
    aciklama: str = ""
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "TradeAccount":
        return cls(
            id=row["id"],
            hesap_adi=row["hesap_adi"],
            araci_kurum=row.get("araci_kurum") or "",
            para_birimi=row["para_birimi"],
            baslangic_tarihi=from_db_date(row.get("baslangic_tarihi")),
            baslangic_sermayesi=float(row["baslangic_sermayesi"]),
            aktif_mi=bool(row["aktif_mi"]),
            aciklama=row.get("aciklama") or "",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "hesap_adi": self.hesap_adi,
            "araci_kurum": self.araci_kurum,
            "para_birimi": self.para_birimi,
            "baslangic_tarihi": to_db_date(self.baslangic_tarihi),
            "baslangic_sermayesi": self.baslangic_sermayesi,
            "aktif_mi": 1 if self.aktif_mi else 0,
            "aciklama": self.aciklama,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
