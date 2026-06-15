"""Taksitli Nakit Avans ürün servisi."""

from typing import Dict, List, Optional, Tuple

from database.db import Database, get_db
from models.financial_product import FinancialProduct
from models.financial_product_installment import FinancialProductInstallment
from services.credit_service import CreditService
from services.finance_service import FinanceService
from services.installment_service import InstallmentService, ScheduleValidationResult
from utils.decimal_utils import amounts_equal, is_zero, money, money_sum, to_float


class InstallmentCashAdvanceService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()
        self.finance = FinanceService(self.db)
        self.installments = InstallmentService(self.db)
        self.credit = CreditService(self.db)

    def get_card_products_for_bank(
        self, linked_account_id: Optional[int]
    ) -> List[FinancialProduct]:
        if not linked_account_id:
            return []
        products = self.finance.get_all_financial_products(aktif_filter="Aktif")
        return [
            p for p in products
            if p.product_type == "Kredi Kartı" and p.linked_account_id == linked_account_id
        ]

    def validate_schedule(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
    ) -> ScheduleValidationResult:
        errors: List[str] = []
        count = product.installment_count

        if count != len(installments):
            errors.append(
                f"Taksit sayısı ({count}) ile plan satır sayısı ({len(installments)}) eşit değil."
            )

        if not product.linked_credit_card_product_id:
            errors.append("Taksitli Nakit Avans için bağlı kredi kartı seçilmelidir.")

        total_installment = money_sum(i.installment_amount for i in installments)
        expected_repayment = money(product.total_repayment_amount)
        if not amounts_equal(total_installment, expected_repayment):
            errors.append(
                "Tüm taksit tutarlarının toplamı toplam geri ödeme tutarına eşit değil."
            )

        blocked = money(product.blocked_cash_advance_amount or product.total_repayment_amount)
        total_release = money_sum(
            (i.cash_advance_limit_release_amount or i.installment_amount)
            for i in installments
        )
        if not amounts_equal(total_release, blocked):
            errors.append(
                "Limit açan tutarların toplamı bloke edilen nakit avans tutarına eşit değil."
            )

        if installments:
            running_blocked = to_float(blocked)
            for inst in sorted(installments, key=lambda x: x.installment_no):
                release = to_float(
                    money(inst.cash_advance_limit_release_amount or inst.installment_amount)
                )
                running_blocked = to_float(money(running_blocked) - money(release))
                inst.remaining_principal_after = running_blocked
            if not is_zero(running_blocked):
                errors.append("Son taksit sonrası kalan bloke 0,00 olmalı.")

        return ScheduleValidationResult(is_valid=not errors, errors=errors)

    def blocking_by_card(self, aktif_only: bool = True) -> Dict[int, float]:
        aktif_filter = "Aktif" if aktif_only else ""
        products = self.finance.get_all_financial_products(aktif_filter=aktif_filter)
        blocking: Dict[int, float] = {}
        for p in products:
            if p.product_type != "Taksitli Nakit Avans" or not p.linked_credit_card_product_id:
                continue
            if not p.counts_in_summary_totals():
                continue
            card_id = p.linked_credit_card_product_id
            blocked = p.remaining_blocked_cash_advance_amount
            if not blocked and p.blocked_cash_advance_amount:
                blocked = p.blocked_cash_advance_amount
            blocking[card_id] = blocking.get(card_id, 0.0) + blocked
        return blocking

    def cash_advance_available(
        self, card: FinancialProduct, blocking_map: Optional[Dict[int, float]] = None
    ) -> float:
        blocking_map = blocking_map or self.blocking_by_card()
        blocked = blocking_map.get(card.id, 0.0)
        return max(
            0.0,
            to_float(
                money(card.cash_advance_limit)
                - money(card.cash_advance_used)
                - money(blocked)
            ),
        )

    def _apply_blocked_totals(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
    ) -> None:
        unpaid = [i for i in installments if i.status != "Ödendi"]
        product.blocked_cash_advance_amount = product.total_repayment_amount
        product.remaining_repayment_amount = to_float(
            money_sum(i.installment_amount for i in unpaid)
        )
        product.remaining_debt = product.remaining_repayment_amount
        product.remaining_blocked_cash_advance_amount = to_float(
            money_sum(
                (i.cash_advance_limit_release_amount or i.installment_amount)
                for i in unpaid
            )
        )
        product.remaining_principal_amount = product.principal_amount
        paid = [i for i in installments if i.status == "Ödendi"]
        product.paid_installment_count = len(paid)
        product.installment_count = len(installments)
        first_unpaid = next(
            (i for i in sorted(installments, key=lambda x: x.installment_no) if i.status != "Ödendi"),
            None,
        )
        product.installment_amount = (
            first_unpaid.installment_amount if first_unpaid else 0.0
        )

    def save_product_with_schedule(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
        is_new: bool,
    ) -> Tuple[int, int, int]:
        validation = self.validate_schedule(product, installments)
        if not validation.is_valid:
            raise ValueError("\n".join(validation.errors))

        product.schedule_complete = True
        product.disbursement_date = product.disbursement_date or product.start_date
        product.blocked_cash_advance_amount = product.total_repayment_amount
        self._apply_blocked_totals(product, installments)

        if is_new:
            product_id = self.finance.create_financial_product(product)
        else:
            self.finance.update_financial_product(product)
            product_id = product.id

        for inst in installments:
            if not inst.cash_advance_limit_release_amount:
                inst.cash_advance_limit_release_amount = inst.installment_amount

        self.installments.save_installments(product_id, installments, preserve_paid=True)
        self._recalculate_totals(product_id)
        created, skipped = self.credit.payment_sync.sync_product_payments(
            self.finance.get_financial_product(product_id)
        )
        return product_id, created, skipped

    def save_product_draft(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
        is_new: bool,
    ) -> int:
        product.schedule_complete = False
        product.remaining_repayment_amount = 0.0
        product.remaining_blocked_cash_advance_amount = 0.0
        product.remaining_debt = 0.0
        product.paid_installment_count = 0
        product.disbursement_date = product.disbursement_date or product.start_date

        if is_new:
            product_id = self.finance.create_financial_product(product)
        else:
            self.finance.update_financial_product(product)
            product_id = product.id

        if installments:
            for inst in installments:
                if not inst.cash_advance_limit_release_amount:
                    inst.cash_advance_limit_release_amount = inst.installment_amount
            self.installments.save_installments(
                product_id, installments, preserve_paid=True
            )
        return product_id

    def _recalculate_totals(self, product_id: int) -> None:
        product = self.finance.get_financial_product(product_id)
        if not product:
            return
        installments = self.installments.get_by_product(product_id)
        self._apply_blocked_totals(product, installments)
        self.finance.update_financial_product(product)

    def can_delete(self, product_id: int) -> Tuple[bool, str]:
        return self.credit.can_delete(product_id)

    def delete_draft(self, product_id: int) -> None:
        self.credit.delete_draft(product_id)

    def mark_installment_paid(
        self,
        installment_id: int,
        paid_date,
        actual_paid_amount: float,
        actual_principal_paid: float,
    ) -> None:
        inst = self.installments.get(installment_id)
        if not inst:
            raise ValueError("Taksit bulunamadı.")
        release = inst.cash_advance_limit_release_amount or inst.installment_amount
        self.installments.mark_paid(
            installment_id, paid_date, actual_paid_amount, actual_principal_paid
        )
        self._recalculate_totals(inst.financial_product_id)
        self.credit.payment_sync.on_installment_marked_paid(
            installment_id, paid_date, actual_paid_amount, actual_principal_paid
        )
