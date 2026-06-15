"""Taksitli Kart Harcaması ürün servisi."""

from typing import Dict, List, Optional, Tuple

from database.db import Database, get_db
from models.financial_product import FinancialProduct, PURCHASE_TYPES
from models.financial_product_installment import FinancialProductInstallment
from services.credit_service import CreditService
from services.finance_service import FinanceService
from services.installment_service import InstallmentService, ScheduleValidationResult
from utils.date_utils import card_installment_payment_date
from utils.decimal_utils import amounts_equal, is_zero, money, money_sum, to_float


class InstallmentCardPurchaseService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()
        self.finance = FinanceService(self.db)
        self.installments = InstallmentService(self.db)
        self.credit = CreditService(self.db)

    def get_card_products_for_bank(
        self, linked_account_id: Optional[int]
    ) -> List[FinancialProduct]:
        return self.finance.get_card_products_for_linked_account(
            linked_account_id, aktif_only=True
        )

    def remaining_repayment_by_card(
        self, aktif_only: bool = True
    ) -> Dict[int, float]:
        """Bağlı aktif taksitli kart harcamalarının kalan geri ödeme toplamı (kart id)."""
        aktif_filter = "Aktif" if aktif_only else ""
        products = self.finance.get_all_financial_products(aktif_filter=aktif_filter)
        totals: Dict[int, float] = {}
        for p in products:
            if p.product_type != "Taksitli Kart Harcaması":
                continue
            if not p.is_active:
                continue
            if not p.linked_credit_card_product_id:
                continue
            remaining = p.effective_remaining_repayment()
            if remaining <= 0:
                continue
            card_id = p.linked_credit_card_product_id
            totals[card_id] = totals.get(card_id, 0.0) + remaining
        return totals

    def installment_debt_for_card(
        self,
        card: FinancialProduct,
        purchase_map: Optional[Dict[int, float]] = None,
    ) -> float:
        if card.product_type != "Kredi Kartı" or not card.id:
            return 0.0
        purchase_map = purchase_map or self.remaining_repayment_by_card()
        return purchase_map.get(card.id, 0.0)

    def total_card_load(
        self,
        card: FinancialProduct,
        purchase_map: Optional[Dict[int, float]] = None,
    ) -> float:
        if card.product_type != "Kredi Kartı":
            return 0.0
        from services.credit_card_service import CreditCardService
        return CreditCardService(self.db).total_card_load(card, purchase_map)

    def effective_card_debt(
        self,
        card: FinancialProduct,
        purchase_map: Optional[Dict[int, float]] = None,
    ) -> float:
        return self.total_card_load(card, purchase_map)

    def card_limit_available(
        self,
        card: FinancialProduct,
        purchase_map: Optional[Dict[int, float]] = None,
    ) -> float:
        if card.product_type != "Kredi Kartı":
            return 0.0
        from services.credit_card_service import CreditCardService
        return CreditCardService(self.db).card_limit_available(card, purchase_map)

    def payment_date_for_installment(
        self,
        card: Optional[FinancialProduct],
        installment_due_date,
    ):
        if not card or not installment_due_date:
            return installment_due_date
        return card_installment_payment_date(installment_due_date, card.due_day)

    def linked_purchases_for_card(
        self, card_id: int, aktif_only: bool = False
    ) -> List[FinancialProduct]:
        aktif_filter = "Aktif" if aktif_only else ""
        products = self.finance.get_all_financial_products(aktif_filter=aktif_filter)
        return [
            p
            for p in products
            if p.product_type == "Taksitli Kart Harcaması"
            and p.linked_credit_card_product_id == card_id
        ]

    def _fee_amount(self, inst: FinancialProductInstallment) -> float:
        return to_float(money(inst.interest_amount) + money(inst.other_cost_amount))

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
            errors.append("Taksitli Kart Harcaması için bağlı kredi kartı seçilmelidir.")

        if not product.purchase_type:
            errors.append("Harcama türü seçilmelidir.")
        elif product.purchase_type not in PURCHASE_TYPES:
            errors.append("Geçersiz harcama türü.")

        principal = money(product.principal_amount)
        total_repayment = money(product.total_repayment_amount)
        expected_fee = money(product.total_interest_fee)

        if product.purchase_type == "Peşin Fiyatına Taksit":
            if not amounts_equal(principal, total_repayment):
                errors.append(
                    "Peşin fiyatına taksitte harcama ana tutarı ile toplam geri ödeme eşit olmalıdır."
                )
            if not is_zero(expected_fee):
                errors.append("Peşin fiyatına taksitte toplam faiz / masraf 0 olmalıdır.")
        elif product.purchase_type == "Faizli Taksit":
            if total_repayment < principal:
                errors.append(
                    "Faizli taksitte toplam geri ödeme, harcama ana tutarından küçük olamaz."
                )
            calc_fee = to_float(total_repayment - principal)
            if not amounts_equal(money(calc_fee), expected_fee):
                errors.append(
                    "Toplam faiz / masraf = Toplam Geri Ödeme - Harcama Ana Tutarı olmalıdır."
                )

        total_installment = money_sum(i.installment_amount for i in installments)
        if not amounts_equal(total_installment, total_repayment):
            errors.append(
                "Tüm taksit tutarlarının toplamı toplam geri ödeme tutarına eşit değil."
            )

        total_principal = money_sum(i.principal_amount for i in installments)
        if not amounts_equal(total_principal, principal):
            errors.append(
                "Ana tutar paylarının toplamı harcama ana tutarına eşit değil."
            )

        total_fee = money_sum(self._fee_amount(i) for i in installments)
        if not amounts_equal(total_fee, expected_fee):
            errors.append(
                "Faiz / masraf paylarının toplamı toplam faiz / masraf tutarına eşit değil."
            )

        for inst in installments:
            parts = money_sum(
                [inst.principal_amount, inst.interest_amount, inst.other_cost_amount]
            )
            if not amounts_equal(parts, money(inst.installment_amount)):
                errors.append(
                    f"Taksit {inst.installment_no}: ana tutar + faiz/masraf = taksit tutarı olmalıdır."
                )

        if installments:
            running_debt = to_float(total_repayment)
            for inst in sorted(installments, key=lambda x: x.installment_no):
                running_debt = to_float(
                    money(running_debt) - money(inst.installment_amount)
                )
                inst.remaining_principal_after = running_debt
            if not is_zero(running_debt):
                errors.append("Son taksitten sonra kalan borç 0,00 olmalıdır.")

        return ScheduleValidationResult(is_valid=not errors, errors=errors)

    def _apply_totals(
        self,
        product: FinancialProduct,
        installments: List[FinancialProductInstallment],
    ) -> None:
        unpaid = [i for i in installments if i.status != "Ödendi"]
        paid = [i for i in installments if i.status == "Ödendi"]
        product.remaining_repayment_amount = to_float(
            money_sum(i.installment_amount for i in unpaid)
        )
        product.remaining_principal_amount = to_float(
            money_sum(i.principal_amount for i in unpaid)
        )
        product.remaining_debt = product.remaining_repayment_amount
        product.total_interest_fee = to_float(
            money(product.total_repayment_amount) - money(product.principal_amount)
        )
        product.paid_installment_count = len(paid)
        product.installment_count = len(installments)
        first_unpaid = next(
            (
                i
                for i in sorted(installments, key=lambda x: x.installment_no)
                if i.status != "Ödendi"
            ),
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
        product.total_interest_fee = to_float(
            money(product.total_repayment_amount) - money(product.principal_amount)
        )
        self._apply_totals(product, installments)

        if is_new:
            product_id = self.finance.create_financial_product(product)
        else:
            self.finance.update_financial_product(product)
            product_id = product.id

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
        product.remaining_principal_amount = 0.0
        product.remaining_debt = 0.0
        product.paid_installment_count = 0
        product.disbursement_date = product.disbursement_date or product.start_date
        product.total_interest_fee = to_float(
            money(product.total_repayment_amount) - money(product.principal_amount)
        )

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

    def _recalculate_totals(self, product_id: int) -> None:
        product = self.finance.get_financial_product(product_id)
        if not product:
            return
        installments = self.installments.get_by_product(product_id)
        self._apply_totals(product, installments)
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
        self.installments.mark_paid(
            installment_id, paid_date, actual_paid_amount, actual_principal_paid
        )
        self._recalculate_totals(inst.financial_product_id)
        self.credit.payment_sync.on_installment_marked_paid(
            installment_id, paid_date, actual_paid_amount, actual_principal_paid
        )
