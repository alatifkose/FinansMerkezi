"""Kredi kartı ekstre, dönem içi harcama ve limit hesap servisi."""

from datetime import date
from typing import Dict, List, Optional, Tuple

from database.db import Database, get_db
from models.credit_card_statement import CreditCardStatement, STATEMENT_STATUSES
from models.credit_card_transaction import CreditCardTransaction, TRANSACTION_STATUSES
from models.financial_product import FinancialProduct
from models.payment import Payment
from services.finance_service import FinanceService
from services.installment_card_purchase_service import InstallmentCardPurchaseService
from services.payment_service import PaymentService
from utils.date_utils import compute_statement_due_date, is_overdue, today, to_db_date
from utils.decimal_utils import money, to_float


class CreditCardService:
    _TXN_FIELDS = (
        "credit_card_product_id", "transaction_date", "description", "category",
        "amount", "transaction_type", "status", "statement_id", "note",
        "created_at", "updated_at",
    )
    _STMT_FIELDS = (
        "credit_card_product_id", "statement_date", "due_date", "statement_amount",
        "status", "payment_id", "note", "created_at", "updated_at",
    )

    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()
        self.finance = FinanceService(self.db)
        self.payments = PaymentService(self.db)
        self.card_purchase = InstallmentCardPurchaseService(self.db)

    def open_statement_total(self, card_id: int) -> float:
        rows = self.db.fetchall(
            """SELECT statement_amount FROM credit_card_statements
               WHERE credit_card_product_id = ?
                 AND status IN ('Bekliyor', 'Gecikti')""",
            (card_id,),
        )
        return to_float(money(sum(float(r["statement_amount"]) for r in rows)))

    def period_spending_net(self, card_id: int) -> float:
        rows = self.db.fetchall(
            """SELECT amount, transaction_type FROM credit_card_transactions
               WHERE credit_card_product_id = ? AND status = 'Dönem İçi'""",
            (card_id,),
        )
        total = 0.0
        for row in rows:
            amt = float(row["amount"] or 0)
            if row["transaction_type"] == "İade":
                total -= amt
            else:
                total += amt
        return to_float(money(total))

    def installment_debt(self, card_id: int, purchase_map: Optional[Dict[int, float]] = None) -> float:
        card = self.finance.get_financial_product(card_id)
        if not card:
            return 0.0
        purchase_map = purchase_map or self.card_purchase.remaining_repayment_by_card()
        return self.card_purchase.installment_debt_for_card(card, purchase_map)

    def get_card_metrics(
        self,
        card: FinancialProduct,
        purchase_map: Optional[Dict[int, float]] = None,
    ) -> Dict[str, float]:
        if not card.id:
            return {
                "open_statement": 0.0,
                "period_spending": 0.0,
                "installment_debt": 0.0,
                "total_load": 0.0,
                "available_limit": max(0.0, card.limit_amount),
            }
        open_stmt = self.open_statement_total(card.id)
        period = self.period_spending_net(card.id)
        installment = self.installment_debt(card.id, purchase_map)
        total_load = to_float(money(open_stmt) + money(period) + money(installment))
        available = max(0.0, to_float(money(card.limit_amount) - money(total_load)))
        return {
            "open_statement": open_stmt,
            "period_spending": period,
            "installment_debt": installment,
            "total_load": total_load,
            "available_limit": available,
        }

    def card_limit_available(
        self,
        card: FinancialProduct,
        purchase_map: Optional[Dict[int, float]] = None,
    ) -> float:
        return self.get_card_metrics(card, purchase_map)["available_limit"]

    def total_card_load(
        self,
        card: FinancialProduct,
        purchase_map: Optional[Dict[int, float]] = None,
    ) -> float:
        return self.get_card_metrics(card, purchase_map)["total_load"]

    def add_transaction(self, txn: CreditCardTransaction) -> int:
        txn.status = "Dönem İçi"
        data = txn.to_dict()
        placeholders = ", ".join(["?"] * len(self._TXN_FIELDS))
        fields = ", ".join(self._TXN_FIELDS)
        self.db.execute(
            f"INSERT INTO credit_card_transactions ({fields}) VALUES ({placeholders})",
            tuple(data[f] for f in self._TXN_FIELDS),
        )
        self.db.commit()
        return self.db.last_insert_id()

    def get_transactions(
        self, card_id: int, status: Optional[str] = None
    ) -> List[CreditCardTransaction]:
        sql = "SELECT * FROM credit_card_transactions WHERE credit_card_product_id = ?"
        params: list = [card_id]
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY transaction_date DESC, id DESC"
        return [CreditCardTransaction.from_row(r) for r in self.db.fetchall(sql, tuple(params))]

    def get_statements(self, card_id: int) -> List[CreditCardStatement]:
        rows = self.db.fetchall(
            """SELECT * FROM credit_card_statements
               WHERE credit_card_product_id = ?
               ORDER BY statement_date DESC, id DESC""",
            (card_id,),
        )
        return [CreditCardStatement.from_row(r) for r in rows]

    def get_statement(self, statement_id: int) -> Optional[CreditCardStatement]:
        row = self.db.fetchone(
            "SELECT * FROM credit_card_statements WHERE id = ?", (statement_id,)
        )
        return CreditCardStatement.from_row(row) if row else None

    def create_statement_with_payment(
        self,
        card: FinancialProduct,
        statement_date: date,
        statement_amount: float,
        due_date: Optional[date] = None,
        note: str = "",
    ) -> int:
        if statement_amount <= 0:
            raise ValueError("Ekstre tutarı 0'dan büyük olmalıdır.")
        due = due_date or compute_statement_due_date(statement_date, card.due_day)
        stmt = CreditCardStatement(
            credit_card_product_id=card.id,
            statement_date=statement_date,
            due_date=due,
            statement_amount=statement_amount,
            status="Gecikti" if is_overdue(due) else "Bekliyor",
            note=note,
        )
        data = stmt.to_dict()
        placeholders = ", ".join(["?"] * len(self._STMT_FIELDS))
        fields = ", ".join(self._STMT_FIELDS)
        self.db.execute(
            f"INSERT INTO credit_card_statements ({fields}) VALUES ({placeholders})",
            tuple(data[f] for f in self._STMT_FIELDS),
        )
        stmt_id = self.db.last_insert_id()
        payment_id = self._create_statement_payment(card, stmt_id, due, statement_amount)
        self.db.execute(
            "UPDATE credit_card_statements SET payment_id = ? WHERE id = ?",
            (payment_id, stmt_id),
        )
        self.db.commit()
        return stmt_id

    def create_initial_statement(
        self, card_id: int, amount: float, due_day: Optional[int] = None
    ) -> Optional[int]:
        if amount <= 0:
            return None
        card = self.finance.get_financial_product(card_id)
        if not card:
            return None
        stmt_date = today()
        due = compute_statement_due_date(stmt_date, due_day or card.due_day)
        return self.create_statement_with_payment(
            card, stmt_date, amount, due_date=due, note="İlk ekstre borcu"
        )

    def preview_statement_cut(
        self, card_id: int, statement_date: Optional[date] = None
    ) -> Tuple[FinancialProduct, float, date, date]:
        card = self.finance.get_financial_product(card_id)
        if not card:
            raise ValueError("Kredi kartı bulunamadı.")
        stmt_date = statement_date or today()
        net = self.period_spending_net(card_id)
        if net <= 0:
            raise ValueError("Ekstre oluşturulacak dönem içi borç yok.")
        due = compute_statement_due_date(stmt_date, card.due_day)
        return card, net, stmt_date, due

    def cut_statement(
        self, card_id: int, statement_date: Optional[date] = None
    ) -> int:
        card, net, stmt_date, due = self.preview_statement_cut(card_id, statement_date)
        stmt_id = self.create_statement_with_payment(card, stmt_date, net, due_date=due)
        self.db.execute(
            """UPDATE credit_card_transactions
               SET status = 'Ekstreleşti', statement_id = ?, updated_at = datetime('now')
               WHERE credit_card_product_id = ? AND status = 'Dönem İçi'""",
            (stmt_id, card_id),
        )
        self.db.commit()
        return stmt_id

    def _create_statement_payment(
        self,
        card: FinancialProduct,
        statement_id: int,
        due_date: date,
        amount: float,
    ) -> int:
        existing = self.db.fetchone(
            "SELECT id FROM payments WHERE related_statement_id = ?",
            (statement_id,),
        )
        if existing:
            return existing["id"]
        kurum = card.bank_name or self.finance.get_product_bank_display(card)
        payment = Payment(
            tarih=due_date,
            kurum=kurum,
            aciklama=f"{card.product_name} - Kredi Kartı Ekstresi",
            kategori="Kredi Kartı",
            tutar=amount,
            durum="Gecikti" if is_overdue(due_date) else "Bekliyor",
            odeme_tipi="Tek Seferlik",
            related_financial_product_id=card.id,
            related_statement_id=statement_id,
        )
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
                data["related_installment_id"], statement_id,
                data["template_id"], data["notlar"],
                data["created_at"], data["updated_at"],
            ),
        )
        self.db.commit()
        return self.db.last_insert_id()

    def mark_statement_paid(self, statement_id: int, paid_date: Optional[date] = None) -> None:
        stmt = self.get_statement(statement_id)
        if not stmt or stmt.status == "Ödendi":
            return
        self.db.execute(
            """UPDATE credit_card_statements
               SET status = 'Ödendi', updated_at = datetime('now')
               WHERE id = ?""",
            (statement_id,),
        )
        if stmt.payment_id:
            self.payments.mark_paid(stmt.payment_id)
        self.db.commit()

    def on_payment_status_changed(self, payment_id: int) -> None:
        payment = self.payments.get(payment_id)
        if not payment or not payment.related_statement_id:
            return
        if payment.durum == "Ödendi":
            self.db.execute(
                """UPDATE credit_card_statements
                   SET status = 'Ödendi', updated_at = datetime('now')
                   WHERE id = ? AND status != 'Ödendi'""",
                (payment.related_statement_id,),
            )
            self.db.commit()

    def sync_overdue_statements(self) -> None:
        today_str = to_db_date(today())
        self.db.execute(
            """UPDATE credit_card_statements
               SET status = 'Gecikti', updated_at = datetime('now')
               WHERE status = 'Bekliyor' AND due_date < ?""",
            (today_str,),
        )
        self.db.commit()
