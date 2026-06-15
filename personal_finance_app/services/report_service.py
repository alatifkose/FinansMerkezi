"""Rapor servisi."""

from typing import Dict, List, Optional

from database.db import Database, get_db
from services.debt_service import DebtService
from services.finance_service import FinanceService
from services.payment_service import PaymentService
from services.trade_service import TradeService
from utils.date_utils import month_end, month_start, to_db_date


class ReportService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()
        self.payment_service = PaymentService(self.db)
        self.debt_service = DebtService(self.db)
        self.finance_service = FinanceService(self.db)
        self.trade_service = TradeService(self.db)

    def monthly_payment_total(self) -> float:
        return self.payment_service.get_monthly_total()

    def payment_by_person(self) -> Dict[str, float]:
        return self.payment_service.get_totals_by_person()

    def payment_by_institution(self) -> Dict[str, float]:
        return self.payment_service.get_totals_by_institution()

    def total_debt_report(self) -> Dict[str, float]:
        return self.debt_service.get_total_all_debts()

    def bank_liquidity_report(self) -> Dict[str, float]:
        return self.finance_service.get_account_totals(aktif_only=True)

    def expense_category_report(
        self, tarih_bas: str = "", tarih_bit: str = ""
    ) -> Dict[str, float]:
        if not tarih_bas:
            tarih_bas = to_db_date(month_start())
        if not tarih_bit:
            tarih_bit = to_db_date(month_end())
        rows = self.db.fetchall(
            """SELECT kategori, COALESCE(SUM(tutar), 0) AS total
               FROM expenses
               WHERE tarih >= ? AND tarih <= ?
               GROUP BY kategori ORDER BY total DESC""",
            (tarih_bas, tarih_bit),
        )
        return {r["kategori"]: float(r["total"]) for r in rows}

    def vehicle_expense_report(
        self, tarih_bas: str = "", tarih_bit: str = ""
    ) -> Dict[str, float]:
        if not tarih_bas:
            tarih_bas = to_db_date(month_start())
        if not tarih_bit:
            tarih_bit = to_db_date(month_end())
        rows = self.db.fetchall(
            """SELECT alt_kategori, COALESCE(SUM(tutar), 0) AS total
               FROM expenses
               WHERE kategori = 'Araç' AND tarih >= ? AND tarih <= ?
               GROUP BY alt_kategori ORDER BY total DESC""",
            (tarih_bas, tarih_bit),
        )
        return {r["alt_kategori"] or "Belirtilmemiş": float(r["total"]) for r in rows}

    def trade_balance_history(
        self, trade_account_id: int, limit: int = 50
    ) -> List[Dict]:
        snapshots = self.trade_service.get_snapshots(trade_account_id, limit)
        return [
            {
                "tarih": s.tarih,
                "bakiye": s.bakiye,
                "gunluk_degisim": s.gunluk_degisim,
                "aylik_degisim": s.aylik_degisim,
                "toplam_degisim": s.toplam_degisim,
                "not": s.not_,
            }
            for s in snapshots
        ]
