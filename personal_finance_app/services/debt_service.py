"""Borç yönetim servisi."""

from typing import Dict, List, Optional

from database.db import Database, get_db
from models.debt import Debt
from utils.date_utils import today, to_db_date


class DebtService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()

    def sync_overdue_status(self) -> None:
        today_str = to_db_date(today())
        self.db.execute(
            """UPDATE debts SET durum = 'Gecikti', updated_at = datetime('now')
               WHERE durum IN ('Açık', 'Kısmi Ödendi')
               AND vade_tarihi IS NOT NULL AND vade_tarihi < ?""",
            (today_str,),
        )
        self.db.commit()

    def get_all(self, borc_cinsi: str = "", kisi: str = "") -> List[Debt]:
        self.sync_overdue_status()
        sql = "SELECT * FROM debts WHERE 1=1"
        params: list = []
        if borc_cinsi:
            sql += " AND borc_cinsi = ?"
            params.append(borc_cinsi)
        if kisi:
            sql += " AND alacakli_borclu_adi LIKE ?"
            params.append(f"%{kisi}%")
        sql += " ORDER BY vade_tarihi ASC, id DESC"
        rows = self.db.fetchall(sql, tuple(params))
        return [Debt.from_row(r) for r in rows]

    def get(self, debt_id: int) -> Optional[Debt]:
        row = self.db.fetchone("SELECT * FROM debts WHERE id = ?", (debt_id,))
        return Debt.from_row(row) if row else None

    def create(self, debt: Debt) -> int:
        data = debt.to_dict()
        self.db.execute(
            """INSERT INTO debts
               (borc_tipi, alacakli_borclu_adi, borc_cinsi, ana_tutar, odenen_tutar,
                kalan_tutar, baslangic_tarihi, vade_tarihi, faizli_mi, faiz_orani,
                durum, aciklama, notlar, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["borc_tipi"], data["alacakli_borclu_adi"], data["borc_cinsi"],
                data["ana_tutar"], data["odenen_tutar"], data["kalan_tutar"],
                data["baslangic_tarihi"], data["vade_tarihi"],
                data["faizli_mi"], data["faiz_orani"], data["durum"],
                data["aciklama"], data["notlar"],
                data["created_at"], data["updated_at"],
            ),
        )
        self.db.commit()
        return self.db.last_insert_id()

    def update(self, debt: Debt) -> None:
        data = debt.to_dict()
        self.db.execute(
            """UPDATE debts SET
               borc_tipi=?, alacakli_borclu_adi=?, borc_cinsi=?, ana_tutar=?,
               odenen_tutar=?, kalan_tutar=?, baslangic_tarihi=?, vade_tarihi=?,
               faizli_mi=?, faiz_orani=?, durum=?, aciklama=?, notlar=?, updated_at=?
               WHERE id=?""",
            (
                data["borc_tipi"], data["alacakli_borclu_adi"], data["borc_cinsi"],
                data["ana_tutar"], data["odenen_tutar"], data["kalan_tutar"],
                data["baslangic_tarihi"], data["vade_tarihi"],
                data["faizli_mi"], data["faiz_orani"], data["durum"],
                data["aciklama"], data["notlar"], data["updated_at"], debt.id,
            ),
        )
        self.db.commit()

    def delete(self, debt_id: int) -> None:
        self.db.execute("DELETE FROM debts WHERE id = ?", (debt_id,))
        self.db.commit()

    def record_partial_payment(self, debt_id: int, amount: float) -> None:
        debt = self.get(debt_id)
        if not debt:
            return
        debt.odenen_tutar += amount
        debt.kalan_tutar = max(0.0, debt.ana_tutar - debt.odenen_tutar)
        if debt.kalan_tutar <= 0:
            debt.durum = "Kapandı"
            debt.kalan_tutar = 0.0
        else:
            debt.durum = "Kısmi Ödendi"
        self.update(debt)

    def close_debt(self, debt_id: int) -> None:
        debt = self.get(debt_id)
        if not debt:
            return
        debt.odenen_tutar = debt.ana_tutar
        debt.kalan_tutar = 0.0
        debt.durum = "Kapandı"
        self.update(debt)

    def get_totals_by_type(self) -> Dict[str, float]:
        rows = self.db.fetchall(
            """SELECT borc_cinsi, COALESCE(SUM(kalan_tutar), 0) AS total
               FROM debts WHERE durum NOT IN ('Kapandı')
               GROUP BY borc_cinsi"""
        )
        return {r["borc_cinsi"]: float(r["total"]) for r in rows}

    def get_totals_by_person(self) -> Dict[str, float]:
        rows = self.db.fetchall(
            """SELECT alacakli_borclu_adi, COALESCE(SUM(kalan_tutar), 0) AS total
               FROM debts WHERE durum NOT IN ('Kapandı')
               GROUP BY alacakli_borclu_adi"""
        )
        return {r["alacakli_borclu_adi"]: float(r["total"]) for r in rows}

    def get_total_debt_tl(self) -> float:
        self.sync_overdue_status()
        row = self.db.fetchone(
            """SELECT COALESCE(SUM(kalan_tutar), 0) AS total
               FROM debts WHERE borc_cinsi = 'TL' AND durum NOT IN ('Kapandı')"""
        )
        return float(row["total"]) if row else 0.0

    def get_total_all_debts(self) -> Dict[str, float]:
        return self.get_totals_by_type()
