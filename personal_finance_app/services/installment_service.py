"""Finansal ürün taksit planı servisi."""

from dataclasses import dataclass
from datetime import date
from typing import List, Optional, Tuple

from database.db import Database, get_db
from models.financial_product import FinancialProduct
from models.financial_product_installment import (
    FinancialProductInstallment,
    INSTALLMENT_STATUSES,
)
from utils.date_utils import is_overdue, to_db_date
from utils.decimal_utils import amounts_equal, is_zero, money, money_sum, to_float

_INSTALLMENT_FIELDS = (
    "financial_product_id", "installment_no", "due_date", "installment_amount",
    "principal_amount", "interest_amount", "kkdf_amount", "bsmv_amount",
    "other_cost_amount", "remaining_principal_after", "status", "paid_date",
    "actual_paid_amount", "actual_principal_paid", "note",
    "cash_advance_limit_release_amount", "created_at", "updated_at",
)


@dataclass
class ScheduleValidationResult:
    is_valid: bool
    errors: List[str]


class InstallmentService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()

    def get_by_product(self, product_id: int) -> List[FinancialProductInstallment]:
        rows = self.db.fetchall(
            """SELECT * FROM financial_product_installments
               WHERE financial_product_id = ?
               ORDER BY installment_no""",
            (product_id,),
        )
        return [FinancialProductInstallment.from_row(r) for r in rows]

    def get(self, installment_id: int) -> Optional[FinancialProductInstallment]:
        row = self.db.fetchone(
            "SELECT * FROM financial_product_installments WHERE id = ?",
            (installment_id,),
        )
        return FinancialProductInstallment.from_row(row) if row else None

    def has_paid_installments(self, product_id: int) -> bool:
        row = self.db.fetchone(
            """SELECT COUNT(*) AS cnt FROM financial_product_installments
               WHERE financial_product_id = ? AND status = 'Ödendi'""",
            (product_id,),
        )
        return bool(row and row["cnt"] > 0)

    def validate_schedule(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
        expected_count: Optional[int] = None,
    ) -> ScheduleValidationResult:
        errors: List[str] = []
        count = expected_count if expected_count is not None else product.installment_count

        if count != len(installments):
            errors.append(
                f"Taksit sayısı ({count}) ile plan satır sayısı ({len(installments)}) eşit değil."
            )

        seen_nos = set()
        prev_date: Optional[date] = None
        for inst in sorted(installments, key=lambda x: x.installment_no):
            if inst.installment_no in seen_nos:
                errors.append(f"Taksit numarası tekrarlanıyor: {inst.installment_no}")
            seen_nos.add(inst.installment_no)

            if prev_date and inst.due_date < prev_date:
                errors.append(
                    f"Taksit {inst.installment_no}: tarih kronolojik sırada değil."
                )
            prev_date = inst.due_date

            components = (
                money(inst.principal_amount)
                + money(inst.interest_amount)
                + money(inst.kkdf_amount)
                + money(inst.bsmv_amount)
                + money(inst.other_cost_amount)
            )
            if not amounts_equal(components, inst.installment_amount):
                errors.append(
                    f"Taksit {inst.installment_no}: taksit tutarı bileşenlerin toplamına eşit değil."
                )

        total_installment = money_sum(i.installment_amount for i in installments)
        total_principal = money_sum(i.principal_amount for i in installments)
        expected_repayment = money(product.total_repayment_amount)
        expected_principal = money(product.principal_amount)

        if not amounts_equal(total_installment, expected_repayment):
            errors.append(
                "Tüm taksit tutarlarının toplamı toplam geri ödeme tutarına eşit değil."
            )
        if not amounts_equal(total_principal, expected_principal):
            errors.append(
                "Tüm anapara paylarının toplamı kullandırım ana parasına eşit değil."
            )

        if installments:
            last = max(installments, key=lambda x: x.installment_no)
            if not is_zero(last.remaining_principal_after):
                errors.append(
                    f"Son taksit ({last.installment_no}) sonrası kalan anapara 0,00 olmalı."
                )

        return ScheduleValidationResult(is_valid=not errors, errors=errors)

    def compute_totals_from_installments(
        self, installments: List[FinancialProductInstallment]
    ) -> dict:
        unpaid = [i for i in installments if i.status != "Ödendi"]
        paid = [i for i in installments if i.status == "Ödendi"]
        first_unpaid = next(
            (i for i in sorted(installments, key=lambda x: x.installment_no) if i.status != "Ödendi"),
            None,
        )
        return {
            "total_repayment_amount": to_float(money_sum(i.installment_amount for i in installments)),
            "remaining_principal_amount": to_float(money_sum(i.principal_amount for i in unpaid)),
            "remaining_repayment_amount": to_float(money_sum(i.installment_amount for i in unpaid)),
            "installment_count": len(installments),
            "paid_installment_count": len(paid),
            "installment_amount": (
                first_unpaid.installment_amount if first_unpaid else 0.0
            ),
            "total_interest": to_float(money_sum(i.interest_amount for i in installments)),
            "total_kkdf": to_float(money_sum(i.kkdf_amount for i in installments)),
            "total_bsmv": to_float(money_sum(i.bsmv_amount for i in installments)),
            "total_other_cost": to_float(money_sum(i.other_cost_amount for i in installments)),
        }

    def recalculate_product_totals(self, product_id: int) -> None:
        product_row = self.db.fetchone(
            "SELECT product_type FROM financial_products WHERE id = ?", (product_id,)
        )
        if product_row and product_row["product_type"] == "Taksitli Nakit Avans":
            from services.installment_cash_advance_service import InstallmentCashAdvanceService
            InstallmentCashAdvanceService(self.db)._recalculate_totals(product_id)
            return
        if product_row and product_row["product_type"] == "Taksitli Kart Harcaması":
            from services.installment_card_purchase_service import InstallmentCardPurchaseService
            InstallmentCardPurchaseService(self.db)._recalculate_totals(product_id)
            return
        installments = self.get_by_product(product_id)
        totals = self.compute_totals_from_installments(installments)
        self.db.execute(
            """UPDATE financial_products SET
               total_repayment_amount = ?,
               remaining_principal_amount = ?,
               remaining_repayment_amount = ?,
               remaining_debt = ?,
               installment_count = ?,
               paid_installment_count = ?,
               installment_amount = ?,
               updated_at = datetime('now')
               WHERE id = ?""",
            (
                totals["total_repayment_amount"],
                totals["remaining_principal_amount"],
                totals["remaining_repayment_amount"],
                totals["remaining_repayment_amount"],
                totals["installment_count"],
                totals["paid_installment_count"],
                totals["installment_amount"],
                product_id,
            ),
        )
        self.db.commit()

    def _insert_installment(self, inst: FinancialProductInstallment) -> int:
        data = inst.to_dict()
        placeholders = ", ".join(["?"] * len(_INSTALLMENT_FIELDS))
        fields = ", ".join(_INSTALLMENT_FIELDS)
        self.db.execute(
            f"INSERT INTO financial_product_installments ({fields}) VALUES ({placeholders})",
            tuple(data[f] for f in _INSTALLMENT_FIELDS),
        )
        return self.db.last_insert_id()

    def _update_installment(self, inst: FinancialProductInstallment) -> None:
        data = inst.to_dict()
        sets = ", ".join(f"{f}=?" for f in _INSTALLMENT_FIELDS if f not in ("created_at",))
        values = [data[f] for f in _INSTALLMENT_FIELDS if f not in ("created_at",)]
        values.append(inst.id)
        self.db.execute(
            f"UPDATE financial_product_installments SET {sets} WHERE id=?",
            tuple(values),
        )

    def save_installments(
        self,
        product_id: int,
        installments: List[FinancialProductInstallment],
        preserve_paid: bool = True,
    ) -> None:
        existing = {i.id: i for i in self.get_by_product(product_id) if i.id}
        incoming_ids = {i.id for i in installments if i.id}

        for inst in installments:
            inst.financial_product_id = product_id
            if inst.id and inst.id in existing:
                if preserve_paid and existing[inst.id].is_paid:
                    continue
                self._update_installment(inst)
            else:
                inst.id = self._insert_installment(inst)

        for old_id, old_inst in existing.items():
            if old_id not in incoming_ids:
                if preserve_paid and old_inst.is_paid:
                    continue
                self.db.execute(
                    "DELETE FROM financial_product_installments WHERE id = ?",
                    (old_id,),
                )

        self.db.commit()
        self.recalculate_product_totals(product_id)

    def delete_by_product(self, product_id: int) -> None:
        self.db.execute(
            "DELETE FROM financial_product_installments WHERE financial_product_id = ?",
            (product_id,),
        )
        self.db.commit()

    def mark_paid(
        self,
        installment_id: int,
        paid_date: date,
        actual_paid_amount: float,
        actual_principal_paid: float,
    ) -> FinancialProductInstallment:
        inst = self.get(installment_id)
        if not inst:
            raise ValueError("Taksit bulunamadı.")

        inst.status = "Ödendi"
        inst.paid_date = paid_date
        inst.actual_paid_amount = to_float(money(actual_paid_amount))
        inst.actual_principal_paid = to_float(money(actual_principal_paid))
        self._update_installment(inst)
        self.db.commit()
        self.recalculate_product_totals(inst.financial_product_id)
        return inst

    def sync_overdue_status(self) -> None:
        today_str = to_db_date(date.today())
        self.db.execute(
            """UPDATE financial_product_installments
               SET status = 'Gecikti', updated_at = datetime('now')
               WHERE status = 'Bekliyor' AND due_date < ?""",
            (today_str,),
        )
        self.db.commit()

    def get_summary(self, product_id: int) -> dict:
        installments = self.get_by_product(product_id)
        totals = self.compute_totals_from_installments(installments)
        product_row = self.db.fetchone(
            "SELECT * FROM financial_products WHERE id = ?", (product_id,)
        )
        product = FinancialProduct.from_row(product_row) if product_row else None
        return {
            **totals,
            "principal_amount": product.principal_amount if product else 0.0,
            "opened_kmh_limit": product.opened_kmh_limit if product else 0.0,
            "opened_cash_advance_limit": product.opened_cash_advance_limit if product else 0.0,
            "remaining_installments": (
                product.remaining_installments if product else 0
            ),
        }
