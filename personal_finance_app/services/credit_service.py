"""Normal kredi ürün servisi."""

from typing import List, Optional, Tuple

from database.db import Database, get_db
from models.financial_product import FinancialProduct
from models.financial_product_installment import FinancialProductInstallment
from services.finance_service import FinanceService
from services.installment_service import InstallmentService, ScheduleValidationResult
from services.payment_sync_service import PaymentSyncService


class CreditService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()
        self.finance = FinanceService(self.db)
        self.installments = InstallmentService(self.db)
        self.payment_sync = PaymentSyncService(self.db)

    def validate_schedule(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
    ) -> ScheduleValidationResult:
        return self.installments.validate_schedule(product, installments)

    def save_product_with_schedule(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
        is_new: bool,
    ) -> Tuple[int, int, int]:
        validation = self.validate_schedule(product, installments)
        if not validation.is_valid:
            raise ValueError("\n".join(validation.errors))

        totals = self.installments.compute_totals_from_installments(installments)
        product.total_repayment_amount = totals["total_repayment_amount"]
        product.remaining_principal_amount = totals["remaining_principal_amount"]
        product.remaining_repayment_amount = totals["remaining_repayment_amount"]
        product.remaining_debt = totals["remaining_repayment_amount"]
        product.installment_count = totals["installment_count"]
        product.paid_installment_count = totals["paid_installment_count"]
        product.installment_amount = totals["installment_amount"]
        product.schedule_complete = True
        product.disbursement_date = product.disbursement_date or product.start_date

        if is_new:
            product_id = self.finance.create_financial_product(product)
        else:
            self.finance.update_financial_product(product)
            product_id = product.id

        self.installments.save_installments(
            product_id, installments, preserve_paid=True
        )
        self.installments.recalculate_product_totals(product_id)
        created, skipped = self.payment_sync.sync_product_payments(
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
        product.remaining_principal_amount = 0.0
        product.remaining_repayment_amount = 0.0
        product.remaining_debt = 0.0
        product.paid_installment_count = 0
        product.disbursement_date = product.disbursement_date or product.start_date

        if is_new:
            product_id = self.finance.create_financial_product(product)
        else:
            self.finance.update_financial_product(product)
            product_id = product.id

        if installments:
            self.installments.save_installments(
                product_id, installments, preserve_paid=True
            )
        return product_id

    def can_delete(self, product_id: int) -> Tuple[bool, str]:
        if self.installments.has_paid_installments(product_id):
            return False, "Ödenmiş taksit bulunan ürün silinemez. Pasife alınması önerilir."
        return True, ""

    def delete_draft(self, product_id: int) -> None:
        ok, msg = self.can_delete(product_id)
        if not ok:
            raise ValueError(msg)
        self.payment_sync.delete_product_payments(product_id)
        self.installments.delete_by_product(product_id)
        self.finance.delete_financial_product(product_id)

    def mark_installment_paid(
        self,
        installment_id: int,
        paid_date,
        actual_paid_amount: float,
        actual_principal_paid: float,
    ) -> None:
        self.installments.mark_paid(
            installment_id, paid_date, actual_paid_amount, actual_principal_paid
        )
        self.payment_sync.on_installment_marked_paid(
            installment_id, paid_date, actual_paid_amount, actual_principal_paid
        )
