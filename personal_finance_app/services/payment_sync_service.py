"""Ödeme planı — taksit senkronizasyon servisi."""

from datetime import date
from typing import Optional

from database.db import Database, get_db
from models.financial_product import FinancialProduct
from models.payment import Payment
from services.finance_service import FinanceService
from services.installment_service import InstallmentService
from services.payment_service import PaymentService
from utils.date_utils import card_installment_payment_date, is_overdue, to_db_date
from utils.decimal_utils import money, to_float


class PaymentSyncService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()
        self.payment_service = PaymentService(self.db)
        self.installment_service = InstallmentService(self.db)
        self.finance_service = FinanceService(self.db)

    def _card_purchase_payment_date(self, product: FinancialProduct, inst):
        card = (
            self.finance_service.get_financial_product(
                product.linked_credit_card_product_id
            )
            if product.linked_credit_card_product_id
            else None
        )
        if not card or not inst.due_date:
            return inst.due_date
        return card_installment_payment_date(inst.due_date, card.due_day)

    def _payment_category(self, product_type: str) -> str:
        if product_type == "Taksitli KMH":
            return "KMH Taksit"
        if product_type == "Taksitli Nakit Avans":
            return "Taksitli Nakit Avans"
        if product_type == "Taksitli Kart Harcaması":
            return "Taksitli Kart Harcaması"
        return "Kredi Taksit"

    def payment_exists_for_installment(self, installment_id: int) -> bool:
        row = self.db.fetchone(
            "SELECT id FROM payments WHERE related_installment_id = ?",
            (installment_id,),
        )
        return row is not None

    def get_payment_for_installment(self, installment_id: int) -> Optional[Payment]:
        row = self.db.fetchone(
            "SELECT * FROM payments WHERE related_installment_id = ?",
            (installment_id,),
        )
        return Payment.from_row(row) if row else None

    def _card_purchase_payment_meta(
        self, product: FinancialProduct, inst
    ) -> tuple:
        pay_date = self._card_purchase_payment_date(product, inst)
        card = (
            self.finance_service.get_financial_product(
                product.linked_credit_card_product_id
            )
            if product.linked_credit_card_product_id
            else None
        )
        card_name = card.product_name if card else "Kart"
        aciklama = f"{card_name} - {product.product_name} - Taksit {inst.installment_no}"
        kurum = product.bank_name or (card.bank_name if card else "Banka")
        return pay_date, kurum, aciklama

    def sync_product_payments(self, product: FinancialProduct) -> tuple[int, int]:
        if not product.id or not product.is_installment_product:
            return 0, 0
        if not product.schedule_complete:
            return 0, 0

        installments = self.installment_service.get_by_product(product.id)
        created = 0
        skipped = 0
        kurum = product.bank_name or "Banka"
        is_card_purchase = product.product_type == "Taksitli Kart Harcaması"

        for inst in installments:
            if is_card_purchase:
                pay_date, kurum, aciklama = self._card_purchase_payment_meta(
                    product, inst
                )
            else:
                pay_date = inst.due_date
                aciklama = f"{product.product_name} - Taksit {inst.installment_no}"

            if inst.id and self.payment_exists_for_installment(inst.id):
                if is_card_purchase:
                    existing = self.get_payment_for_installment(inst.id)
                    if existing:
                        self.db.execute(
                            """UPDATE payments SET
                               tarih = ?, kurum = ?, aciklama = ?,
                               updated_at = datetime('now')
                               WHERE id = ?""",
                            (
                                to_db_date(pay_date),
                                kurum,
                                aciklama,
                                existing.id,
                            ),
                        )
                        self.db.commit()
                skipped += 1
                continue

            durum = "Gecikti" if is_overdue(pay_date) else "Bekliyor"
            payment = Payment(
                tarih=pay_date,
                kurum=kurum,
                aciklama=aciklama,
                kategori=self._payment_category(product.product_type),
                tutar=inst.installment_amount,
                durum=durum,
                odeme_tipi="Taksitli Borç",
                related_financial_product_id=product.id,
                related_installment_id=inst.id,
            )
            self.payment_service.create(payment)
            created += 1

        return created, skipped

    def mark_installment_paid_from_payment(
        self,
        payment_id: int,
        paid_date: Optional[date] = None,
    ) -> None:
        payment = self.payment_service.get(payment_id)
        if not payment or not payment.related_installment_id:
            return
        if payment.durum != "Ödendi":
            return

        inst = self.installment_service.get(payment.related_installment_id)
        if not inst or inst.is_paid:
            return

        pay_date = paid_date or payment.tarih
        self.installment_service.mark_paid(
            inst.id,
            pay_date,
            payment.tutar,
            inst.principal_amount,
        )

    def mark_payment_paid_from_installment(
        self,
        installment_id: int,
        paid_date: date,
        actual_paid_amount: float,
        actual_principal_paid: float,
    ) -> None:
        payment = self.get_payment_for_installment(installment_id)
        if not payment or payment.durum == "Ödendi":
            return

        self.payment_service.mark_paid(payment.id)
        self.db.execute(
            """UPDATE payments SET
               tarih = ?, tutar = ?, updated_at = datetime('now')
               WHERE id = ?""",
            (to_db_date(paid_date), to_float(money(actual_paid_amount)), payment.id),
        )
        self.db.commit()

    def on_payment_status_changed(self, payment_id: int) -> None:
        payment = self.payment_service.get(payment_id)
        if not payment:
            return
        if payment.related_statement_id:
            from services.credit_card_service import CreditCardService
            CreditCardService(self.db).on_payment_status_changed(payment_id)
        if not payment.related_installment_id:
            return
        if payment.durum == "Ödendi":
            self.mark_installment_paid_from_payment(payment_id)

    def on_installment_marked_paid(
        self,
        installment_id: int,
        paid_date: date,
        actual_paid_amount: float,
        actual_principal_paid: float,
    ) -> None:
        self.mark_payment_paid_from_installment(
            installment_id, paid_date, actual_paid_amount, actual_principal_paid
        )

    def delete_product_payments(self, product_id: int) -> None:
        rows = self.db.fetchall(
            "SELECT id FROM payments WHERE related_financial_product_id = ?",
            (product_id,),
        )
        for row in rows:
            self.payment_service.delete(row["id"])
