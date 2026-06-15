"""Trade bakiye anlık görüntü modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date


@dataclass
class TradeBalanceSnapshot:
    trade_account_id: int
    tarih: date
    bakiye: float
    net_yatirilan_para: float = 0.0
    net_cekilen_para: float = 0.0
    gunluk_degisim: float = 0.0
    aylik_degisim: float = 0.0
    toplam_degisim: float = 0.0
    not_: str = ""
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "TradeBalanceSnapshot":
        return cls(
            id=row["id"],
            trade_account_id=row["trade_account_id"],
            tarih=from_db_date(row["tarih"]),
            bakiye=float(row["bakiye"]),
            net_yatirilan_para=float(row["net_yatirilan_para"]),
            net_cekilen_para=float(row["net_cekilen_para"]),
            gunluk_degisim=float(row["gunluk_degisim"]),
            aylik_degisim=float(row["aylik_degisim"]),
            toplam_degisim=float(row["toplam_degisim"]),
            not_=row.get("notlar") or "",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "trade_account_id": self.trade_account_id,
            "tarih": to_db_date(self.tarih),
            "bakiye": self.bakiye,
            "net_yatirilan_para": self.net_yatirilan_para,
            "net_cekilen_para": self.net_cekilen_para,
            "gunluk_degisim": self.gunluk_degisim,
            "aylik_degisim": self.aylik_degisim,
            "toplam_degisim": self.toplam_degisim,
            "notlar": self.not_,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
