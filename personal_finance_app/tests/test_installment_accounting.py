"""Taksitli KMH ve normal kredi muhasebe testleri."""

import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import Database
from models.financial_product import FinancialProduct
from models.financial_product_installment import FinancialProductInstallment
from services.credit_service import CreditService
from services.finance_service import FinanceService
from services.installment_card_purchase_service import InstallmentCardPurchaseService
from services.installment_overdraft_service import InstallmentOverdraftService
from services.installment_service import InstallmentService
from models.credit_card_transaction import CreditCardTransaction
from services.credit_card_service import CreditCardService
from services.payment_service import PaymentService
from utils.date_utils import card_installment_payment_date, compute_statement_due_date
from utils.decimal_utils import amounts_equal, money


def _make_installments_taksitli_kmh():
    return [
        FinancialProductInstallment(
            financial_product_id=0, installment_no=1, due_date=date(2026, 1, 15),
            installment_amount=47197.54, principal_amount=38398.33,
            interest_amount=6768.63, kkdf_amount=1015.29, bsmv_amount=1015.29,
            remaining_principal_after=88086.67,
        ),
        FinancialProductInstallment(
            financial_product_id=0, installment_no=2, due_date=date(2026, 2, 15),
            installment_amount=47197.54, principal_amount=43067.82,
            interest_amount=3176.70, kkdf_amount=476.51, bsmv_amount=476.51,
            remaining_principal_after=45018.85,
        ),
        FinancialProductInstallment(
            financial_product_id=0, installment_no=3, due_date=date(2026, 3, 15),
            installment_amount=47197.53, principal_amount=45018.85,
            interest_amount=1675.90, kkdf_amount=251.39, bsmv_amount=251.39,
            remaining_principal_after=0.00,
        ),
    ]


class InstallmentAccountingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db = Database(self.tmp.name)
        self.db.initialize()
        self.finance = FinanceService(self.db)
        self.overdraft = InstallmentOverdraftService(self.db)
        self.credit = CreditService(self.db)
        self.installments = InstallmentService(self.db)

        bank_id = self.finance.create_bank_account(
            __import__("models.bank_account", fromlist=["BankAccount"]).BankAccount(
                bank_name="Test Bank",
                account_type="Vadesiz TL Hesabı",
                account_name="TEST",
                currency="TRY",
            )
        )
        self.bank_id = bank_id
        self.kmh_id = self.finance.create_financial_product(
            FinancialProduct(
                product_type="KMH",
                linked_account_id=bank_id,
                product_name="Test KMH",
                limit_amount=140000.0,
                used_amount=0.0,
            )
        )

    def tearDown(self):
        self.db.close()
        os.unlink(self.tmp.name)

    def test_taksitli_kmh_limits(self):
        installments = _make_installments_taksitli_kmh()
        product = FinancialProduct(
            product_type="Taksitli KMH",
            linked_account_id=self.bank_id,
            linked_kmh_product_id=self.kmh_id,
            product_name="Taksitli KMH Test",
            principal_amount=126485.00,
            total_repayment_amount=141592.61,
            installment_count=3,
            disbursement_date=date(2025, 12, 1),
            maturity_date=date(2026, 3, 15),
        )
        self.overdraft.save_product_with_schedule(product, installments, is_new=True)

        tk = self.finance.get_all_financial_products(urun_tipi="Taksitli KMH")[0]
        self.assertTrue(amounts_equal(tk.remaining_principal_amount, 126485.00))
        self.assertTrue(amounts_equal(tk.remaining_repayment_amount, 141592.61))

        totals = self.finance.get_account_totals()
        self.assertTrue(amounts_equal(totals["kullanilabilir_kmh"], 13515.00))

        inst1 = self.installments.get_by_product(tk.id)[0]
        self.overdraft.mark_installment_paid(
            inst1.id, date(2026, 1, 15), 47197.54, 38398.33
        )

        tk = self.finance.get_financial_product(tk.id)
        self.assertTrue(amounts_equal(tk.remaining_principal_amount, 88086.67))
        self.assertTrue(amounts_equal(tk.remaining_repayment_amount, 94395.07))

        totals = self.finance.get_account_totals()
        self.assertTrue(amounts_equal(totals["kullanilabilir_kmh"], 51913.33))

        kmh = self.finance.get_financial_product(self.kmh_id)
        opened = money(tk.principal_amount) - money(tk.remaining_principal_amount)
        self.assertTrue(amounts_equal(opened, 38398.33))
        self.assertTrue(amounts_equal(kmh.used_amount, 0))

    def test_normal_credit_no_kmh_effect(self):
        first_principal = 16114.23
        first_installment = 49079.39
        interest = first_installment - first_principal

        installments = [
            FinancialProductInstallment(
                financial_product_id=0, installment_no=1, due_date=date(2026, 1, 10),
                installment_amount=first_installment,
                principal_amount=first_principal,
                interest_amount=interest,
                remaining_principal_after=0.0,
            ),
        ]
        product = FinancialProduct(
            product_type="Kredi",
            linked_account_id=self.bank_id,
            product_name="Test Kredi",
            credit_type="İhtiyaç Kredisi",
            principal_amount=first_principal,
            total_repayment_amount=first_installment,
            installment_count=1,
            disbursement_date=date(2025, 12, 1),
            maturity_date=date(2026, 1, 10),
        )
        self.credit.save_product_with_schedule(product, installments, is_new=True)

        avail_before = self.finance.get_account_totals()["kullanilabilir_kmh"]
        credit = self.finance.get_all_financial_products(urun_tipi="Kredi")[-1]
        inst1 = self.installments.get_by_product(credit.id)[0]
        self.credit.mark_installment_paid(
            inst1.id, date(2026, 1, 10), first_installment, first_principal
        )

        avail_after = self.finance.get_account_totals()["kullanilabilir_kmh"]
        self.assertTrue(amounts_equal(avail_before, avail_after))
        credit = self.finance.get_financial_product(credit.id)
        self.assertTrue(amounts_equal(credit.remaining_principal_amount, 0))
        self.assertTrue(amounts_equal(credit.remaining_repayment_amount, 0))


    def test_card_purchase_limit_scenarios(self):
        from services.credit_card_service import CreditCardService

        card_id = self.finance.create_financial_product(
            FinancialProduct(
                product_type="Kredi Kartı",
                linked_account_id=self.bank_id,
                product_name="Test Kart",
                limit_amount=100000.0,
                due_day=20,
            )
        )
        CreditCardService(self.db).create_initial_statement(card_id, 10000.0, 20)
        cp_svc = InstallmentCardPurchaseService(self.db)
        installments = [
            FinancialProductInstallment(
                financial_product_id=0,
                installment_no=1,
                due_date=date(2026, 7, 5),
                installment_amount=25000.0,
                principal_amount=25000.0,
                remaining_principal_after=0.0,
            ),
        ]
        purchase = FinancialProduct(
            product_type="Taksitli Kart Harcaması",
            linked_account_id=self.bank_id,
            linked_credit_card_product_id=card_id,
            product_name="Test Harcama",
            purchase_type="Peşin Fiyatına Taksit",
            principal_amount=25000.0,
            total_repayment_amount=25000.0,
            installment_count=1,
            disbursement_date=date(2026, 6, 1),
            installment_date=date(2026, 7, 5),
            maturity_date=date(2026, 7, 5),
        )
        cp_svc.save_product_with_schedule(purchase, installments, is_new=True)

        card = self.finance.get_financial_product(card_id)
        purchase_map = cp_svc.remaining_repayment_by_card()
        self.assertTrue(amounts_equal(cp_svc.installment_debt_for_card(card, purchase_map), 25000.0))
        self.assertTrue(amounts_equal(cp_svc.total_card_load(card, purchase_map), 35000.0))
        self.assertTrue(amounts_equal(cp_svc.card_limit_available(card, purchase_map), 65000.0))

        totals = self.finance.get_account_totals()
        self.assertTrue(amounts_equal(totals["kredi_karti_borcu"], 35000.0))
        self.assertTrue(amounts_equal(totals["kullanilabilir_kart_limiti"], 65000.0))

    def test_card_purchase_payment_date_uses_card_due_day(self):
        pay_date = card_installment_payment_date(date(2026, 7, 5), 20)
        self.assertEqual(pay_date, date(2026, 7, 20))
        feb_date = card_installment_payment_date(date(2026, 2, 10), 31)
        self.assertEqual(feb_date, date(2026, 2, 28))

    def test_statement_due_date_rules(self):
        self.assertEqual(
            compute_statement_due_date(date(2026, 6, 13), 22),
            date(2026, 6, 22),
        )
        self.assertEqual(
            compute_statement_due_date(date(2026, 6, 25), 22),
            date(2026, 7, 22),
        )

    def test_period_spending_and_statement_cut(self):
        card_svc = CreditCardService(self.db)
        card_id = self.finance.create_financial_product(
            FinancialProduct(
                product_type="Kredi Kartı",
                linked_account_id=self.bank_id,
                product_name="Harcama Kart",
                limit_amount=50000.0,
                due_day=22,
            )
        )
        card_svc.add_transaction(
            CreditCardTransaction(
                credit_card_product_id=card_id,
                transaction_date=date(2026, 6, 10),
                description="Market",
                amount=1500.0,
                transaction_type="Harcama",
            )
        )
        card = self.finance.get_financial_product(card_id)
        metrics = card_svc.get_card_metrics(card)
        self.assertTrue(amounts_equal(metrics["period_spending"], 1500.0))
        self.assertTrue(amounts_equal(metrics["open_statement"], 0.0))
        self.assertTrue(amounts_equal(metrics["available_limit"], 48500.0))

        payments_before = PaymentService(self.db).get_all()
        stmt_id = card_svc.cut_statement(card_id, date(2026, 6, 13))
        self.assertIsNotNone(stmt_id)
        metrics_after = card_svc.get_card_metrics(card)
        self.assertTrue(amounts_equal(metrics_after["period_spending"], 0.0))
        self.assertTrue(amounts_equal(metrics_after["open_statement"], 1500.0))

        payments_after = PaymentService(self.db).get_all()
        self.assertEqual(len(payments_after), len(payments_before) + 1)
        stmt = card_svc.get_statement(stmt_id)
        self.assertEqual(stmt.due_date, date(2026, 6, 22))
        linked = [p for p in payments_after if p.related_statement_id == stmt_id]
        self.assertEqual(len(linked), 1)
        self.assertTrue(amounts_equal(linked[0].tutar, 1500.0))


if __name__ == "__main__":
    unittest.main()
