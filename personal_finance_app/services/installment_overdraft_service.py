"""Taksitli KMH ürün servisi."""

from typing import Dict, List, Optional, Tuple

from database.db import Database, get_db
from models.financial_product import FinancialProduct
from models.financial_product_installment import FinancialProductInstallment
from services.finance_service import FinanceService
from services.installment_service import InstallmentService, ScheduleValidationResult
from utils.decimal_utils import money, to_float


class InstallmentOverdraftService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()
        self.finance = FinanceService(self.db)
        self.installments = InstallmentService(self.db)

    def _credit_service(self):
        from services.credit_service import CreditService
        return CreditService(self.db)

    def get_kmh_products_for_bank(
        self, linked_account_id: Optional[int]
    ) -> List[FinancialProduct]:
        return self.finance.get_kmh_products_for_linked_account(
            linked_account_id, aktif_only=True
        )

    def validate_schedule(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
    ) -> ScheduleValidationResult:
        result = self.installments.validate_schedule(product, installments)
        if not product.linked_kmh_product_id:
            result.errors.append("Taksitli KMH için bağlı normal KMH seçilmelidir.")
            result.is_valid = False
        return result

    def blocking_principal_by_kmh(self, aktif_only: bool = True) -> Dict[int, float]:
        aktif_filter = "Aktif" if aktif_only else ""
        products = self.finance.get_all_financial_products(aktif_filter=aktif_filter)
        blocking: Dict[int, float] = {}
        for p in products:
            if p.product_type != "Taksitli KMH" or not p.linked_kmh_product_id:
                continue
            if not p.counts_in_summary_totals():
                continue
            kmh_id = p.linked_kmh_product_id
            blocking[kmh_id] = blocking.get(kmh_id, 0.0) + p.effective_remaining_principal()
        return blocking

    def kmh_available(
        self, kmh: FinancialProduct, blocking_map: Optional[Dict[int, float]] = None
    ) -> float:
        blocking_map = blocking_map or self.blocking_principal_by_kmh()
        blocked = blocking_map.get(kmh.id, 0.0)
        return max(
            0.0,
            to_float(money(kmh.limit_amount) - money(kmh.used_amount) - money(blocked)),
        )

    def kmh_total_usage(
        self, kmh: FinancialProduct, blocking_map: Optional[Dict[int, float]] = None
    ) -> float:
        blocking_map = blocking_map or self.blocking_principal_by_kmh()
        blocked = blocking_map.get(kmh.id, 0.0)
        return to_float(money(kmh.used_amount) + money(blocked))

    def save_product_with_schedule(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
        is_new: bool,
    ) -> Tuple[int, int, int]:
        if not product.linked_kmh_product_id:
            raise ValueError("Bağlı KMH seçilmelidir.")
        kmh = self.finance.get_financial_product(product.linked_kmh_product_id)
        if not kmh or kmh.product_type != "KMH":
            raise ValueError("Geçerli bir normal KMH ürünü seçilmelidir.")
        return self._credit_service().save_product_with_schedule(
            product, installments, is_new
        )

    def save_product_draft(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
        is_new: bool,
    ) -> int:
        if not product.linked_kmh_product_id:
            raise ValueError("Bağlı KMH seçilmelidir.")
        return self._credit_service().save_product_draft(product, installments, is_new)

    def can_delete(self, product_id: int) -> Tuple[bool, str]:
        return self._credit_service().can_delete(product_id)

    def delete_draft(self, product_id: int) -> None:
        self._credit_service().delete_draft(product_id)

    def mark_installment_paid(
        self,
        installment_id: int,
        paid_date,
        actual_paid_amount: float,
        actual_principal_paid: float,
    ) -> None:
        self._credit_service().mark_installment_paid(
            installment_id, paid_date, actual_paid_amount, actual_principal_paid
        )

    def opened_kmh_limit(self, product: FinancialProduct) -> float:
        return product.opened_kmh_limit
