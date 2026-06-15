"""Banka hesapları, finansal ürünler ve genel finans servisi."""

from typing import Dict, List, Optional

from database.db import Database, get_db
from models.bank_account import BankAccount
from models.expense import Expense
from models.financial_product import FinancialProduct
from models.transaction import Transaction
from utils.decimal_utils import money, to_float

_PRODUCT_FIELDS = (
    "product_type", "bank_name", "linked_account_id", "product_name", "currency",
    "limit_amount", "used_amount", "debt_amount", "available_amount",
    "cash_advance_limit", "cash_advance_used", "interest_rate",
    "statement_day", "due_day", "statement_date", "due_date", "installment_date",
    "installment_amount", "installment_day",
    "principal_amount", "remaining_debt", "total_repayment_amount",
    "remaining_principal_amount", "remaining_repayment_amount",
    "installment_count", "paid_installment_count", "linked_kmh_product_id",
    "linked_credit_card_product_id", "purchase_type", "purchase_category",
    "total_interest_fee", "card_debt_includes_installments",
    "blocked_cash_advance_amount",
    "remaining_blocked_cash_advance_amount",
    "disbursement_date", "monthly_interest_rate", "schedule_complete",
    "credit_type", "start_date", "maturity_date", "description", "is_active",
    "created_at", "updated_at",
)


class FinanceService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()

    # --- Bank Account CRUD ---

    def get_all_bank_accounts(
        self,
        banka_ara: str = "",
        banka_filtre: str = "",
        hesap_tipi: str = "",
        aktif_filter: str = "",
    ) -> List[BankAccount]:
        sql = "SELECT * FROM bank_accounts WHERE 1=1"
        params: list = []
        if banka_filtre:
            sql += " AND bank_name = ?"
            params.append(banka_filtre)
        if banka_ara:
            sql += " AND LOWER(bank_name) LIKE LOWER(?)"
            params.append(f"%{banka_ara.strip()}%")
        if hesap_tipi:
            sql += " AND account_type = ?"
            params.append(hesap_tipi)
        if aktif_filter == "Aktif":
            sql += " AND is_active = 1"
        elif aktif_filter == "Pasif":
            sql += " AND is_active = 0"
        sql += " ORDER BY bank_name, account_name"
        return [BankAccount.from_row(r) for r in self.db.fetchall(sql, tuple(params))]

    def get_all_accounts(self, aktif_only: bool = False, **kwargs) -> List[BankAccount]:
        """Geriye dönük uyumluluk — yalnızca banka hesapları."""
        aktif_filter = "Aktif" if aktif_only else kwargs.pop("aktif_filter", "")
        return self.get_all_bank_accounts(aktif_filter=aktif_filter, **kwargs)

    def get_bank_account(self, account_id: int) -> Optional[BankAccount]:
        row = self.db.fetchone("SELECT * FROM bank_accounts WHERE id = ?", (account_id,))
        return BankAccount.from_row(row) if row else None

    def get_account(self, account_id: int) -> Optional[BankAccount]:
        return self.get_bank_account(account_id)

    def create_bank_account(self, account: BankAccount) -> int:
        data = account.to_dict()
        self.db.execute(
            """INSERT INTO bank_accounts
               (bank_name, account_type, account_name, currency, cash_balance,
                description, is_active, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["bank_name"], data["account_type"], data["account_name"],
                data["currency"], data["cash_balance"], data["description"],
                data["is_active"], data["created_at"], data["updated_at"],
            ),
        )
        self.db.commit()
        return self.db.last_insert_id()

    def update_bank_account(self, account: BankAccount) -> None:
        data = account.to_dict()
        self.db.execute(
            """UPDATE bank_accounts SET
               bank_name=?, account_type=?, account_name=?, currency=?,
               cash_balance=?, description=?, is_active=?, updated_at=?
               WHERE id=?""",
            (
                data["bank_name"], data["account_type"], data["account_name"],
                data["currency"], data["cash_balance"], data["description"],
                data["is_active"], data["updated_at"], account.id,
            ),
        )
        self.db.commit()

    def delete_bank_account(self, account_id: int) -> None:
        self.db.execute("DELETE FROM bank_accounts WHERE id = ?", (account_id,))
        self.db.commit()

    def toggle_bank_account_active(self, account_id: int) -> None:
        self.db.execute(
            "UPDATE bank_accounts SET is_active = CASE is_active WHEN 1 THEN 0 ELSE 1 END WHERE id = ?",
            (account_id,),
        )
        self.db.commit()

    # --- Financial Product CRUD ---

    def get_all_financial_products(
        self,
        banka_ara: str = "",
        banka_filtre: str = "",
        urun_tipi: str = "",
        aktif_filter: str = "",
    ) -> List[FinancialProduct]:
        sql = """
            SELECT fp.* FROM financial_products fp
            LEFT JOIN bank_accounts ba ON fp.linked_account_id = ba.id
            WHERE 1=1
        """
        params: list = []
        if banka_filtre:
            sql += " AND ba.bank_name = ?"
            params.append(banka_filtre)
        if banka_ara:
            sql += " AND LOWER(ba.bank_name) LIKE LOWER(?)"
            params.append(f"%{banka_ara.strip()}%")
        if urun_tipi:
            sql += " AND fp.product_type = ?"
            params.append(urun_tipi)
        if aktif_filter == "Aktif":
            sql += " AND fp.is_active = 1"
        elif aktif_filter == "Pasif":
            sql += " AND fp.is_active = 0"
        sql += " ORDER BY fp.product_name"
        return [FinancialProduct.from_row(r) for r in self.db.fetchall(sql, tuple(params))]

    def get_product_bank_display(self, product: FinancialProduct) -> str:
        if not product.linked_account_id:
            return product.bank_name or "Bağlı banka yok"
        acc = self.get_bank_account(product.linked_account_id)
        if not acc:
            return "Bağlı banka bulunamadı"
        return acc.display_label

    def _sync_product_bank_from_linked(self, product: FinancialProduct) -> None:
        if product.linked_account_id:
            acc = self.get_bank_account(product.linked_account_id)
            if acc:
                product.bank_name = acc.bank_name
                product.currency = acc.currency

    def get_financial_product(self, product_id: int) -> Optional[FinancialProduct]:
        row = self.db.fetchone(
            "SELECT * FROM financial_products WHERE id = ?", (product_id,)
        )
        return FinancialProduct.from_row(row) if row else None

    def get_kmh_products_for_linked_account(
        self,
        linked_account_id: Optional[int],
        aktif_only: bool = True,
    ) -> List[FinancialProduct]:
        """Bağlı banka hesabına göre aktif KMH ürünlerini döner (linked_account_id eşleşmesi)."""
        if not linked_account_id:
            return []
        sql = (
            "SELECT * FROM financial_products "
            "WHERE product_type = 'KMH' AND linked_account_id = ?"
        )
        params: list = [linked_account_id]
        if aktif_only:
            sql += " AND is_active = 1"
        sql += " ORDER BY product_name"
        rows = self.db.fetchall(sql, tuple(params))
        return [FinancialProduct.from_row(r) for r in rows]

    def get_card_products_for_linked_account(
        self,
        linked_account_id: Optional[int],
        aktif_only: bool = True,
    ) -> List[FinancialProduct]:
        """Bağlı banka hesabına göre aktif kredi kartı ürünlerini döner."""
        if not linked_account_id:
            return []
        sql = (
            "SELECT * FROM financial_products "
            "WHERE product_type = 'Kredi Kartı' AND linked_account_id = ?"
        )
        params: list = [linked_account_id]
        if aktif_only:
            sql += " AND is_active = 1"
        sql += " ORDER BY product_name"
        rows = self.db.fetchall(sql, tuple(params))
        return [FinancialProduct.from_row(r) for r in rows]

    def create_financial_product(self, product: FinancialProduct) -> int:
        self._sync_product_bank_from_linked(product)
        if product.linked_account_id and not self.get_bank_account(product.linked_account_id):
            raise ValueError(
                "Bağlı banka hesabı bulunamadı. Lütfen geçerli bir banka hesabı seçin."
            )
        data = product.to_dict()
        placeholders = ", ".join(["?"] * len(_PRODUCT_FIELDS))
        fields = ", ".join(_PRODUCT_FIELDS)
        try:
            self.db.execute(
                f"INSERT INTO financial_products ({fields}) VALUES ({placeholders})",
                tuple(data[f] for f in _PRODUCT_FIELDS),
            )
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            raise RuntimeError(
                f"Finansal ürün kaydedilemedi ({product.product_type}): {exc}"
            ) from exc
        return self.db.last_insert_id()

    def update_financial_product(self, product: FinancialProduct) -> None:
        if not product.id:
            raise ValueError("Güncellenecek ürünün id değeri eksik.")
        self._sync_product_bank_from_linked(product)
        if product.linked_account_id and not self.get_bank_account(product.linked_account_id):
            raise ValueError(
                "Bağlı banka hesabı bulunamadı. Lütfen geçerli bir banka hesabı seçin."
            )
        data = product.to_dict()
        sets = ", ".join(f"{f}=?" for f in _PRODUCT_FIELDS if f not in ("created_at",))
        values = [data[f] for f in _PRODUCT_FIELDS if f not in ("created_at",)]
        values.append(product.id)
        try:
            self.db.execute(
                f"UPDATE financial_products SET {sets} WHERE id=?",
                tuple(values),
            )
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            raise RuntimeError(
                f"Finansal ürün güncellenemedi ({product.product_type}): {exc}"
            ) from exc

    def delete_financial_product(self, product_id: int) -> None:
        self.db.execute("DELETE FROM financial_products WHERE id = ?", (product_id,))
        self.db.commit()

    def toggle_financial_product_active(self, product_id: int) -> None:
        self.db.execute(
            "UPDATE financial_products SET is_active = CASE is_active WHEN 1 THEN 0 ELSE 1 END WHERE id = ?",
            (product_id,),
        )
        self.db.commit()

    def get_bank_names(self) -> List[str]:
        rows = self.db.fetchall(
            "SELECT DISTINCT bank_name AS name FROM bank_accounts ORDER BY name"
        )
        return [r["name"] for r in rows if r["name"]]

    def get_account_totals(self, aktif_only: bool = True) -> Dict[str, float]:
        from services.installment_overdraft_service import InstallmentOverdraftService
        from services.installment_cash_advance_service import InstallmentCashAdvanceService
        from services.installment_card_purchase_service import InstallmentCardPurchaseService
        from services.credit_card_service import CreditCardService

        aktif_filter = "Aktif" if aktif_only else ""
        accounts = self.get_all_bank_accounts(aktif_filter=aktif_filter)
        products = self.get_all_financial_products(aktif_filter=aktif_filter)
        overdraft_svc = InstallmentOverdraftService(self.db)
        cash_adv_svc = InstallmentCashAdvanceService(self.db)
        card_purchase_svc = InstallmentCardPurchaseService(self.db)
        card_svc = CreditCardService(self.db)
        card_svc.sync_overdue_statements()
        blocking_map = overdraft_svc.blocking_principal_by_kmh(aktif_only=aktif_only)
        card_blocking_map = cash_adv_svc.blocking_by_card(aktif_only=aktif_only)
        purchase_remaining_map = card_purchase_svc.remaining_repayment_by_card(
            aktif_only=aktif_only
        )

        normal_kmh = [p for p in products if p.product_type == "KMH"]
        taksitli_kmh = [
            p for p in products
            if p.product_type == "Taksitli KMH" and p.counts_in_summary_totals()
        ]
        card_products = [p for p in products if p.product_type == "Kredi Kartı"]
        credit_products = [
            p for p in products
            if p.product_type == "Kredi" and p.counts_in_summary_totals()
        ]
        tna_products = [
            p for p in products
            if p.product_type == "Taksitli Nakit Avans" and p.counts_in_summary_totals()
        ]

        toplam_nakit = sum(a.cash_balance for a in accounts)

        kmh_limit = sum(p.limit_amount for p in normal_kmh)
        kmh_avail = sum(
            overdraft_svc.kmh_available(p, blocking_map) for p in normal_kmh
        )
        kmh_borc = sum(
            overdraft_svc.kmh_total_usage(p, blocking_map) for p in normal_kmh
        )

        kart_limit = sum(p.limit_amount for p in card_products)
        kart_borc = 0.0
        kart_avail = 0.0
        for p in card_products:
            metrics = card_svc.get_card_metrics(p, purchase_remaining_map)
            kart_borc += metrics["total_load"]
            kart_avail += metrics["available_limit"]
        kart_borc = to_float(money(kart_borc))

        avans_limit = sum(p.cash_advance_limit for p in card_products)
        avans_avail = sum(
            cash_adv_svc.cash_advance_available(p, card_blocking_map)
            for p in card_products
        )

        taksitli_kmh_remaining_repayment = sum(
            p.effective_remaining_repayment() for p in taksitli_kmh
        )
        kredi_borc = sum(
            p.effective_remaining_repayment() for p in credit_products
        )
        tna_borc = sum(
            p.effective_remaining_repayment() for p in tna_products
        )

        normal_kmh_used = sum(p.used_amount for p in normal_kmh)
        toplam_likidite = toplam_nakit + kmh_avail + avans_avail
        bankalara_borc = (
            normal_kmh_used
            + taksitli_kmh_remaining_repayment
            + kart_borc
            + kredi_borc
            + tna_borc
        )

        return {
            "nakit_bakiye": toplam_nakit,
            "kmh_limiti": kmh_limit,
            "kullanilabilir_kmh": kmh_avail,
            "kredi_karti_limiti": kart_limit,
            "kullanilabilir_kart_limiti": kart_avail,
            "nakit_avans_limiti": avans_limit,
            "kullanilabilir_nakit_avans": avans_avail,
            "toplam_likidite": toplam_likidite,
            "kmh_kullanilan": kmh_borc,
            "kredi_karti_borcu": kart_borc,
            "kredi_kalan_borc": kredi_borc,
            "bankalara_toplam_borc": bankalara_borc,
        }

    # --- Transaction CRUD ---

    def get_all_transactions(
        self,
        tarih_bas: str = "",
        tarih_bit: str = "",
        hareket_tipi: str = "",
        kisi_kurum: str = "",
        hesap_id: Optional[int] = None,
    ) -> List[Transaction]:
        sql = "SELECT * FROM transactions WHERE 1=1"
        params: list = []
        if tarih_bas:
            sql += " AND tarih >= ?"
            params.append(tarih_bas)
        if tarih_bit:
            sql += " AND tarih <= ?"
            params.append(tarih_bit)
        if hareket_tipi:
            sql += " AND hareket_tipi = ?"
            params.append(hareket_tipi)
        if kisi_kurum:
            sql += " AND kisi_kurum LIKE ?"
            params.append(f"%{kisi_kurum}%")
        if hesap_id:
            sql += " AND (kaynak_hesap_id = ? OR hedef_hesap_id = ?)"
            params.extend([hesap_id, hesap_id])
        sql += " ORDER BY tarih DESC, id DESC"
        rows = self.db.fetchall(sql, tuple(params))
        return [Transaction.from_row(r) for r in rows]

    def get_transaction(self, tx_id: int) -> Optional[Transaction]:
        row = self.db.fetchone("SELECT * FROM transactions WHERE id = ?", (tx_id,))
        return Transaction.from_row(row) if row else None

    def create_transaction(self, tx: Transaction) -> int:
        data = tx.to_dict()
        self.db.execute(
            """INSERT INTO transactions
               (tarih, hareket_tipi, kaynak_hesap_id, hedef_hesap_id, kisi_kurum,
                tutar, para_birimi, aciklama, ilgili_borc_id, ilgili_trade_hesap_id,
                notlar, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["tarih"], data["hareket_tipi"], data["kaynak_hesap_id"],
                data["hedef_hesap_id"], data["kisi_kurum"], data["tutar"],
                data["para_birimi"], data["aciklama"], data["ilgili_borc_id"],
                data["ilgili_trade_hesap_id"], data["notlar"],
                data["created_at"], data["updated_at"],
            ),
        )
        self.db.commit()
        return self.db.last_insert_id()

    def update_transaction(self, tx: Transaction) -> None:
        data = tx.to_dict()
        self.db.execute(
            """UPDATE transactions SET
               tarih=?, hareket_tipi=?, kaynak_hesap_id=?, hedef_hesap_id=?,
               kisi_kurum=?, tutar=?, para_birimi=?, aciklama=?,
               ilgili_borc_id=?, ilgili_trade_hesap_id=?, notlar=?, updated_at=?
               WHERE id=?""",
            (
                data["tarih"], data["hareket_tipi"], data["kaynak_hesap_id"],
                data["hedef_hesap_id"], data["kisi_kurum"], data["tutar"],
                data["para_birimi"], data["aciklama"], data["ilgili_borc_id"],
                data["ilgili_trade_hesap_id"], data["notlar"], data["updated_at"],
                tx.id,
            ),
        )
        self.db.commit()

    def delete_transaction(self, tx_id: int) -> None:
        self.db.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        self.db.commit()

    # --- Expense CRUD ---

    def get_all_expenses(
        self,
        kategori: str = "",
        alt_kategori: str = "",
        tarih_bas: str = "",
        tarih_bit: str = "",
    ) -> List[Expense]:
        sql = "SELECT * FROM expenses WHERE 1=1"
        params: list = []
        if kategori:
            sql += " AND kategori = ?"
            params.append(kategori)
        if alt_kategori:
            sql += " AND alt_kategori = ?"
            params.append(alt_kategori)
        if tarih_bas:
            sql += " AND tarih >= ?"
            params.append(tarih_bas)
        if tarih_bit:
            sql += " AND tarih <= ?"
            params.append(tarih_bit)
        sql += " ORDER BY tarih DESC, id DESC"
        rows = self.db.fetchall(sql, tuple(params))
        return [Expense.from_row(r) for r in rows]

    def get_expense(self, expense_id: int) -> Optional[Expense]:
        row = self.db.fetchone("SELECT * FROM expenses WHERE id = ?", (expense_id,))
        return Expense.from_row(row) if row else None

    def _ensure_expense_schema(self) -> None:
        from database.schema import _migrate_expense_schema
        conn = self.db.connect()
        _migrate_expense_schema(conn)
        conn.commit()

    def _effective_balance_effect(self, expense: Expense) -> float:
        if not expense.affects_balance:
            return 0.0
        if expense.balance_effect_amount > 0:
            return float(expense.balance_effect_amount)
        return float(expense.tutar)

    def _apply_balance_delta(self, account_id: int, delta: float) -> int:
        if not delta:
            return 0
        account = self.get_bank_account(account_id)
        if not account:
            raise ValueError(
                "Seçili banka hesabı bulunamadı, bakiye güncellenemedi."
            )
        old_balance = float(account.cash_balance)
        rows_updated = self.db.execute_rowcount(
            """UPDATE bank_accounts
               SET cash_balance = cash_balance + ?,
                   updated_at = datetime('now')
               WHERE id = ?""",
            (delta, account_id),
        )
        updated = self.get_bank_account(account_id)
        new_balance = float(updated.cash_balance) if updated else old_balance + delta
        print(
            f"[expense] balance_delta account_id={account_id} "
            f"delta={delta} old={old_balance} new={new_balance} "
            f"rows_updated={rows_updated}"
        )
        if rows_updated == 0:
            raise ValueError(
                "Seçili banka hesabı bulunamadı, bakiye güncellenemedi."
            )
        return rows_updated

    def _plan_expense_balance_update(
        self, old: Expense, new: Expense
    ) -> tuple:
        """Bakiye düzeltmelerini ve yeni balance_effect_amount değerini hesaplar."""
        old_aff = old.affects_balance
        new_aff = new.affects_balance
        old_acct = old.odeme_hesabi_id
        new_acct = new.odeme_hesabi_id
        old_effect = self._effective_balance_effect(old)
        new_amount = float(new.tutar)

        adjustments: list = []
        new_effect = 0.0
        applied_delta = 0.0

        if not old_aff and not new_aff:
            pass
        elif old_aff and not new_aff:
            if old_acct and old_effect:
                adjustments.append((old_acct, old_effect))
                applied_delta += old_effect
            new_effect = 0.0
        elif not old_aff and new_aff:
            if not new_acct:
                raise ValueError(
                    "Banka bakiyesinden düşmek için ödeme hesabı seçilmelidir."
                )
            adjustments.append((new_acct, -new_amount))
            applied_delta -= new_amount
            new_effect = new_amount
        elif old_aff and new_aff:
            if not new_acct:
                raise ValueError(
                    "Banka bakiyesinden düşmek için ödeme hesabı seçilmelidir."
                )
            if old_acct == new_acct:
                delta = old_effect - new_amount
                if delta:
                    adjustments.append((old_acct, delta))
                    applied_delta += delta
                new_effect = new_amount
            else:
                if old_acct and old_effect:
                    adjustments.append((old_acct, old_effect))
                    applied_delta += old_effect
                adjustments.append((new_acct, -new_amount))
                applied_delta -= new_amount
                new_effect = new_amount

        print(f"[expense-edit] old_affects_balance = {old_aff}")
        print(f"[expense-edit] new_affects_balance = {new_aff}")
        print(f"[expense-edit] old_account_id = {old_acct}")
        print(f"[expense-edit] new_account_id = {new_acct}")
        print(f"[expense-edit] old_balance_effect_amount = {old_effect}")
        print(f"[expense-edit] new_amount = {new_amount}")
        print(f"[expense-edit] applied_delta = {applied_delta}")
        print(f"[expense-edit] adjustments = {adjustments}")

        return adjustments, new_effect

    def _deduct_expense_from_account(
        self, account_id: int, amount: float
    ) -> int:
        account = self.get_bank_account(account_id)
        if not account:
            raise ValueError(
                "Seçili banka hesabı bulunamadı, bakiye güncellenemedi."
            )
        old_balance = float(account.cash_balance)
        expense_amount = float(amount)
        rows_updated = self.db.execute_rowcount(
            """UPDATE bank_accounts
               SET cash_balance = cash_balance - ?,
                   updated_at = datetime('now')
               WHERE id = ?""",
            (expense_amount, account_id),
        )
        updated = self.get_bank_account(account_id)
        new_balance = float(updated.cash_balance) if updated else old_balance - expense_amount
        print(f"[expense] affects_balance = True")
        print(f"[expense] selected_account_id = {account_id}")
        print(f"[expense] old_cash_balance = {old_balance}")
        print(f"[expense] expense_amount = {expense_amount}")
        print(f"[expense] new_cash_balance = {new_balance}")
        print(f"[expense] rows_updated = {rows_updated}")
        if rows_updated == 0:
            raise ValueError(
                "Seçili banka hesabı bulunamadı, bakiye güncellenemedi."
            )
        return rows_updated

    def _restore_expense_to_account(
        self, account_id: int, amount: float
    ) -> int:
        account = self.get_bank_account(account_id)
        if not account:
            raise ValueError(
                "Seçili banka hesabı bulunamadı, bakiye güncellenemedi."
            )
        old_balance = float(account.cash_balance)
        expense_amount = float(amount)
        rows_updated = self.db.execute_rowcount(
            """UPDATE bank_accounts
               SET cash_balance = cash_balance + ?,
                   updated_at = datetime('now')
               WHERE id = ?""",
            (expense_amount, account_id),
        )
        updated = self.get_bank_account(account_id)
        new_balance = float(updated.cash_balance) if updated else old_balance + expense_amount
        print(f"[expense] restore selected_account_id = {account_id}")
        print(f"[expense] restore old_cash_balance = {old_balance}")
        print(f"[expense] restore expense_amount = {expense_amount}")
        print(f"[expense] restore new_cash_balance = {new_balance}")
        print(f"[expense] restore rows_updated = {rows_updated}")
        if rows_updated == 0:
            raise ValueError(
                "Seçili banka hesabı bulunamadı, bakiye güncellenemedi."
            )
        return rows_updated

    def create_expense(self, expense: Expense) -> int:
        self._ensure_expense_schema()
        if expense.affects_balance and not expense.odeme_hesabi_id:
            raise ValueError(
                "Banka bakiyesinden düşmek için ödeme hesabı seçilmelidir."
            )
        data = expense.to_dict()
        print(f"[expense] create affects_balance = {expense.affects_balance}")
        print(f"[expense] create odeme_hesabi_id = {expense.odeme_hesabi_id}")
        print(f"[expense] create tutar = {expense.tutar}")
        print(f"[expense] create affects_balance_db = {data['affects_balance']}")
        conn = self.db.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            if expense.affects_balance and expense.odeme_hesabi_id:
                self._deduct_expense_from_account(
                    expense.odeme_hesabi_id, expense.tutar
                )
            else:
                print(f"[expense] affects_balance = False")
            conn.execute(
                """INSERT INTO expenses
                   (tarih, kategori, alt_kategori, tutar, odeme_hesabi_id,
                    affects_balance, balance_effect_amount, aciklama, notlar,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    data["tarih"], data["kategori"], data["alt_kategori"],
                    data["tutar"], data["odeme_hesabi_id"],
                    data["affects_balance"],
                    data["tutar"] if expense.affects_balance else 0.0,
                    data["aciklama"], data["notlar"],
                    data["created_at"], data["updated_at"],
                ),
            )
            expense_id = self.db.last_insert_id()
            conn.commit()
            saved = self.get_expense(expense_id)
            if saved:
                print(f"[expense] saved affects_balance = {saved.affects_balance}")
            return expense_id
        except Exception as exc:
            conn.rollback()
            raise RuntimeError(f"Harcama kaydedilemedi: {exc}") from exc

    def update_expense(self, expense: Expense) -> None:
        if not expense.id:
            raise ValueError("Güncellenecek harcamanın id değeri eksik.")
        self._ensure_expense_schema()
        old = self.get_expense(expense.id)
        if not old:
            raise ValueError("Güncellenecek harcama bulunamadı.")
        data = expense.to_dict()
        conn = self.db.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            adjustments, new_effect = self._plan_expense_balance_update(old, expense)
            for account_id, delta in adjustments:
                self._apply_balance_delta(account_id, delta)
            conn.execute(
                """UPDATE expenses SET
                   tarih=?, kategori=?, alt_kategori=?, tutar=?,
                   odeme_hesabi_id=?, affects_balance=?, balance_effect_amount=?,
                   aciklama=?, notlar=?, updated_at=?
                   WHERE id=?""",
                (
                    data["tarih"], data["kategori"], data["alt_kategori"],
                    data["tutar"], data["odeme_hesabi_id"],
                    data["affects_balance"], new_effect,
                    data["aciklama"], data["notlar"],
                    data["updated_at"], expense.id,
                ),
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            raise RuntimeError(f"Harcama güncellenemedi: {exc}") from exc

    def delete_expense(self, expense_id: int) -> None:
        self._ensure_expense_schema()
        expense = self.get_expense(expense_id)
        conn = self.db.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            if expense and expense.affects_balance and expense.odeme_hesabi_id:
                restore_amount = self._effective_balance_effect(expense)
                if restore_amount:
                    self._apply_balance_delta(
                        expense.odeme_hesabi_id, restore_amount
                    )
            conn.execute(
                "DELETE FROM expenses WHERE id = ?", (expense_id,)
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            raise RuntimeError(f"Harcama silinemedi: {exc}") from exc

    def get_expense_totals(
        self, kategori: str = "", tarih_bas: str = "", tarih_bit: str = ""
    ) -> float:
        sql = "SELECT COALESCE(SUM(tutar), 0) AS total FROM expenses WHERE 1=1"
        params: list = []
        if kategori:
            sql += " AND kategori = ?"
            params.append(kategori)
        if tarih_bas:
            sql += " AND tarih >= ?"
            params.append(tarih_bas)
        if tarih_bit:
            sql += " AND tarih <= ?"
            params.append(tarih_bit)
        row = self.db.fetchone(sql, tuple(params))
        return float(row["total"]) if row else 0.0
