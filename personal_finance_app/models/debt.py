"""Borç modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date

BORC_TIPLERI = ["Ben Borçluyum", "Bana Borçlu"]

BORC_CINSLERI = [
    "TL",
    "Gram Altın",
    "Çeyrek Altın",
    "Dolar",
    "Euro",
    "Diğer",
]

BORC_DURUMLARI = ["Açık", "Kısmi Ödendi", "Kapandı", "Gecikti"]


@dataclass
class Debt:
    borc_tipi: str
    alacakli_borclu_adi: str
    borc_cinsi: str
    ana_tutar: float
    kalan_tutar: float
    odenen_tutar: float = 0.0
    baslangic_tarihi: Optional[date] = None
    vade_tarihi: Optional[date] = None
    faizli_mi: bool = False
    faiz_orani: float = 0.0
    durum: str = "Açık"
    aciklama: str = ""
    not_: str = ""
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Debt":
        return cls(
            id=row["id"],
            borc_tipi=row["borc_tipi"],
            alacakli_borclu_adi=row["alacakli_borclu_adi"],
            borc_cinsi=row["borc_cinsi"],
            ana_tutar=float(row["ana_tutar"]),
            odenen_tutar=float(row["odenen_tutar"]),
            kalan_tutar=float(row["kalan_tutar"]),
            baslangic_tarihi=from_db_date(row.get("baslangic_tarihi")),
            vade_tarihi=from_db_date(row.get("vade_tarihi")),
            faizli_mi=bool(row["faizli_mi"]),
            faiz_orani=float(row.get("faiz_orani") or 0),
            durum=row["durum"],
            aciklama=row.get("aciklama") or "",
            not_=row.get("notlar") or "",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "borc_tipi": self.borc_tipi,
            "alacakli_borclu_adi": self.alacakli_borclu_adi,
            "borc_cinsi": self.borc_cinsi,
            "ana_tutar": self.ana_tutar,
            "odenen_tutar": self.odenen_tutar,
            "kalan_tutar": self.kalan_tutar,
            "baslangic_tarihi": to_db_date(self.baslangic_tarihi),
            "vade_tarihi": to_db_date(self.vade_tarihi),
            "faizli_mi": 1 if self.faizli_mi else 0,
            "faiz_orani": self.faiz_orani,
            "durum": self.durum,
            "aciklama": self.aciklama,
            "notlar": self.not_,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
