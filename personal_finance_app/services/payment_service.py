"""Ödeme planı servisi."""

from datetime import date
from typing import Dict, List, Optional

from database.db import Database, get_db
from models.payment import Payment, ODEME_DURUMLARI
from utils.date_utils import (
    days_from_today,
    is_in_current_month,
    is_overdue,
    month_end,
    month_start,
    today,
    to_db_date,
)


class PaymentService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()

    def sync_overdue_status(self) -> None:
        today_str = to_db_date(today())
        self.db.execute(
            """UPDATE payments SET durum = 'Gecikti', updated_at = datetime('now')
               WHERE durum = 'Bekliyor' AND tarih < ?""",
            (today_str,),
        )
        self.db.commit()

    def get_all(
        self,
        kisi: str = "",
        kurum: str = "",
        kategori: str = "",
        durum: str = "",
        tarih_bas: str = "",
        tarih_bit: str = "",
    ) -> List[Payment]:
        self.sync_overdue_status()
        sql = "SELECT * FROM payments WHERE 1=1"
        params: list = []
        if kisi:
            sql += " AND kisi LIKE ?"
            params.append(f"%{kisi}%")
        if kurum:
            sql += " AND kurum LIKE ?"
            params.append(f"%{kurum}%")
        if kategori:
            sql += " AND kategori = ?"
            params.append(kategori)
        if durum:
            sql += " AND durum = ?"
            params.append(durum)
        if tarih_bas:
            sql += " AND tarih >= ?"
            params.append(tarih_bas)
        if tarih_bit:
            sql += " AND tarih <= ?"
            params.append(tarih_bit)
        sql += " ORDER BY tarih ASC"
        rows = self.db.fetchall(sql, tuple(params))
        return [Payment.from_row(r) for r in rows]

    def get_pending(self) -> List[Payment]:
        return self.get_all(durum="Bekliyor")

    def get_this_month(self) -> List[Payment]:
        return self.get_all(
            tarih_bas=to_db_date(month_start()),
            tarih_bit=to_db_date(month_end()),
        )

    def get_next_7_days(self) -> List[Payment]:
        return self.get_all(
            tarih_bas=to_db_date(today()),
            tarih_bit=to_db_date(days_from_today(7)),
        )

    def get(self, payment_id: int) -> Optional[Payment]:
        row = self.db.fetchone("SELECT * FROM payments WHERE id = ?", (payment_id,))
        return Payment.from_row(row) if row else None

    def create(self, payment: Payment) -> int:
        if is_overdue(payment.tarih) and payment.durum == "Bekliyor":
            payment.durum = "Gecikti"
        data = payment.to_dict()
        self.db.execute(
            """INSERT INTO payments
               (tarih, kurum, aciklama, kategori, tutar, kisi, durum, odeme_tipi,
                ilgili_hesap_id, related_financial_product_id, related_installment_id,
                related_statement_id, template_id, notlar, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["tarih"], data["kurum"], data["aciklama"], data["kategori"],
                data["tutar"], data["kisi"], data["durum"], data["odeme_tipi"],
                data["ilgili_hesap_id"], data["related_financial_product_id"],
                data["related_installment_id"], data["related_statement_id"],
                data["template_id"], data["notlar"],
                data["created_at"], data["updated_at"],
            ),
        )
        self.db.commit()
        return self.db.last_insert_id()

    def update(self, payment: Payment) -> None:
        old = self.get(payment.id) if payment.id else None
        if is_overdue(payment.tarih) and payment.durum == "Bekliyor":
            payment.durum = "Gecikti"
        data = payment.to_dict()
        self.db.execute(
            """UPDATE payments SET
               tarih=?, kurum=?, aciklama=?, kategori=?, tutar=?, kisi=?,
               durum=?, odeme_tipi=?, ilgili_hesap_id=?, related_financial_product_id=?,
               related_installment_id=?, related_statement_id=?, template_id=?, notlar=?, updated_at=?
               WHERE id=?""",
            (
                data["tarih"], data["kurum"], data["aciklama"], data["kategori"],
                data["tutar"], data["kisi"], data["durum"], data["odeme_tipi"],
                data["ilgili_hesap_id"], data["related_financial_product_id"],
                data["related_installment_id"], data["related_statement_id"],
                data["template_id"], data["notlar"],
                data["updated_at"], payment.id,
            ),
        )
        self.db.commit()
        if old and old.durum != "Ödendi" and payment.durum == "Ödendi":
            from services.payment_sync_service import PaymentSyncService
            PaymentSyncService(self.db).on_payment_status_changed(payment.id)

    def delete(self, payment_id: int) -> None:
        self.db.execute("DELETE FROM payments WHERE id = ?", (payment_id,))
        self.db.commit()

    def mark_paid(self, payment_id: int) -> None:
        self.db.execute(
            "UPDATE payments SET durum='Ödendi', updated_at=datetime('now') WHERE id=?",
            (payment_id,),
        )
        self.db.commit()
        from services.payment_sync_service import PaymentSyncService
        PaymentSyncService(self.db).on_payment_status_changed(payment_id)

    def mark_partial(self, payment_id: int) -> None:
        self.db.execute(
            "UPDATE payments SET durum='Kısmi Ödendi', updated_at=datetime('now') WHERE id=?",
            (payment_id,),
        )
        self.db.commit()

    def get_monthly_total(self) -> float:
        payments = self.get_this_month()
        return sum(
            p.tutar for p in payments
            if p.durum not in ("İptal",)
        )

    def get_remaining_this_month(self) -> float:
        payments = self.get_this_month()
        return sum(
            p.tutar for p in payments
            if p.durum in ("Bekliyor", "Gecikti", "Kısmi Ödendi")
        )

    def get_overdue_total(self) -> float:
        self.sync_overdue_status()
        row = self.db.fetchone(
            "SELECT COALESCE(SUM(tutar), 0) AS total FROM payments WHERE durum = 'Gecikti'"
        )
        return float(row["total"]) if row else 0.0

    def get_upcoming_total(self, days: int = 7) -> float:
        payments = self.get_all(
            tarih_bas=to_db_date(today()),
            tarih_bit=to_db_date(days_from_today(days)),
            durum="Bekliyor",
        )
        return sum(p.tutar for p in payments)

    def get_totals_by_person(self) -> Dict[str, float]:
        rows = self.db.fetchall(
            """SELECT kisi, COALESCE(SUM(tutar), 0) AS total
               FROM payments WHERE durum != 'İptal'
               GROUP BY kisi ORDER BY total DESC"""
        )
        return {r["kisi"] or "Belirtilmemiş": float(r["total"]) for r in rows}

    def get_totals_by_institution(self) -> Dict[str, float]:
        rows = self.db.fetchall(
            """SELECT kurum, COALESCE(SUM(tutar), 0) AS total
               FROM payments WHERE durum != 'İptal'
               GROUP BY kurum ORDER BY total DESC"""
        )
        return {r["kurum"]: float(r["total"]) for r in rows}

    def get_dashboard_summary(self) -> Dict[str, float]:
        self.sync_overdue_status()
        this_month = self.get_this_month()
        return {
            "bu_ay_toplam": sum(
                p.tutar for p in this_month if p.durum != "İptal"
            ),
            "bu_ay_kalan": sum(
                p.tutar for p in this_month
                if p.durum in ("Bekliyor", "Gecikti", "Kısmi Ödendi")
            ),
            "geciken_toplam": self.get_overdue_total(),
            "bugun_7_gun": self.get_upcoming_total(7),
        }
