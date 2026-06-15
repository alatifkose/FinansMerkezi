"""Ödeme planı modeli."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Dict, Optional

from utils.date_utils import from_db_date, to_db_date

ODEME_KATEGORILERI = [
    "Kredi Kartı",
    "KMH Taksit",
    "Kredi Taksit",
    "Taksitli Nakit Avans",
    "Taksitli Kart Harcaması",
    "Kira",
    "Aidat",
    "Fatura",
    "Vergi",
    "Sigorta",
    "Diğer",
]

ODEME_DURUMLARI = [
    "Bekliyor",
    "Ödendi",
    "Gecikti",
    "Kısmi Ödendi",
    "Ertelendi",
    "İptal",
]

ODEME_TIPLERI = [
    "Tek Seferlik",
    "Aylık Tekrarlayan",
    "Taksitli Borç",
]


@dataclass
class Payment:
    tarih: date
    kurum: str
    tutar: float
    kategori: str = "Diğer"
    aciklama: str = ""
    kisi: str = ""
    durum: str = "Bekliyor"
    odeme_tipi: str = "Tek Seferlik"
    ilgili_hesap_id: Optional[int] = None
    related_financial_product_id: Optional[int] = None
    related_installment_id: Optional[int] = None
    related_statement_id: Optional[int] = None
    template_id: Optional[int] = None
    not_: str = ""
    id: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Payment":
        return cls(
            id=row["id"],
            tarih=from_db_date(row["tarih"]),
            kurum=row["kurum"],
            aciklama=row.get("aciklama") or "",
            kategori=row["kategori"],
            tutar=float(row["tutar"]),
            kisi=row.get("kisi") or "",
            durum=row["durum"],
            odeme_tipi=row["odeme_tipi"],
            ilgili_hesap_id=row.get("ilgili_hesap_id"),
            related_financial_product_id=row.get("related_financial_product_id"),
            related_installment_id=row.get("related_installment_id"),
            related_statement_id=row.get("related_statement_id"),
            template_id=row.get("template_id"),
            not_=row.get("notlar") or "",
            created_at=row.get("created_at"),
            updated_at=row.get("updated_at"),
        )

    def to_dict(self) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "tarih": to_db_date(self.tarih),
            "kurum": self.kurum,
            "aciklama": self.aciklama,
            "kategori": self.kategori,
            "tutar": self.tutar,
            "kisi": self.kisi,
            "durum": self.durum,
            "odeme_tipi": self.odeme_tipi,
            "ilgili_hesap_id": self.ilgili_hesap_id,
            "related_financial_product_id": self.related_financial_product_id,
            "related_installment_id": self.related_installment_id,
            "related_statement_id": self.related_statement_id,
            "template_id": self.template_id,
            "notlar": self.not_,
            "created_at": self.created_at or now,
            "updated_at": now,
        }
