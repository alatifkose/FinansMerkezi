"""Harcamalar modülü."""

import traceback

from PyQt5.QtWidgets import QApplication, QCheckBox, QComboBox, QLabel

from models.expense import (
    Expense,
    HARCAMA_KATEGORILERI,
    alt_kategoriler_for,
)
from services.finance_service import FinanceService
from ui.widgets import (
    ActionBar,
    FormDialog,
    PageHeader,
    ScrollablePage,
    clear_table,
    confirm_action,
    confirm_delete,
    create_table,
    get_selected_row_id,
    set_table_row,
    show_error,
    show_info,
    show_warning,
)
from utils.date_utils import format_date, today
from utils.decimal_utils import to_float
from utils.money_utils import format_money, validate_positive_amount
from utils.save_errors import report_save_error


def _combo_account_id(combo: QComboBox):
    """Ödeme hesabı combobox'ından bank_accounts.id döndürür."""
    data = combo.currentData()
    if data is None:
        return None
    try:
        return int(data)
    except (TypeError, ValueError):
        return None


class ExpensesPage(ScrollablePage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = FinanceService()
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.content_layout.addWidget(
            PageHeader("Harcamalar", "Gider ve harcama takibi")
        )

        self.action_bar = ActionBar()
        self.action_bar.add_button("Harcama Ekle", self._add, "primary")
        self.action_bar.add_button("Düzenle", self._edit)
        self.action_bar.add_button("Sil", self._delete, "danger")

        self.filter_kategori = QComboBox()
        self.filter_kategori.addItem("Tüm Kategoriler", "")
        for k in HARCAMA_KATEGORILERI:
            self.filter_kategori.addItem(k, k)
        self.filter_kategori.currentIndexChanged.connect(self.refresh)
        self.action_bar.add_widget(QLabel("Kategori:"))
        self.action_bar.add_widget(self.filter_kategori)

        self.content_layout.addWidget(self.action_bar)

        self.table = create_table([
            "ID", "Tarih", "Kategori", "Alt Kategori",
            "Tutar", "Ödeme Hesabı", "Açıklama",
        ])
        self.content_layout.addWidget(self.table)

    def _account_names(self) -> dict:
        accounts = self.service.get_all_bank_accounts()
        return {a.id: a.display_label for a in accounts}

    def _refresh_related_pages(self) -> None:
        seen = set()
        for widget in [self.window(), *QApplication.topLevelWidgets()]:
            if widget is None or id(widget) in seen:
                continue
            seen.add(id(widget))
            pages = getattr(widget, "pages", None)
            if not pages:
                continue
            for key in ("banks", "dashboard"):
                page = pages.get(key)
                if page and hasattr(page, "refresh"):
                    page.refresh()

    def refresh(self) -> None:
        kategori = self.filter_kategori.currentData() or ""
        expenses = self.service.get_all_expenses(kategori=kategori)
        names = self._account_names()

        clear_table(self.table)
        for e in expenses:
            set_table_row(self.table, self.table.rowCount(), [
                e.id, format_date(e.tarih), e.kategori, e.alt_kategori,
                format_money(e.tutar),
                names.get(e.odeme_hesabi_id, "-"), e.aciklama,
            ])

    def _populate_alt_kategori(
        self, alt_combo: QComboBox, kategori: str, current: str = ""
    ) -> None:
        alts = alt_kategoriler_for(kategori)
        alt_combo.blockSignals(True)
        alt_combo.clear()
        alt_combo.addItems(alts)
        if current:
            idx = alt_combo.findText(current)
            if idx >= 0:
                alt_combo.setCurrentIndex(idx)
            else:
                alt_combo.setCurrentText(current)
        elif alts:
            alt_combo.setCurrentIndex(0)
        alt_combo.blockSignals(False)

    def _build_account_combo(self, expense: Expense = None) -> QComboBox:
        """Yalnızca bank_accounts kayıtlarını id ile listeler."""
        combo = QComboBox()
        combo.addItem("—", None)
        accounts = self.service.get_all_bank_accounts(aktif_filter="Aktif")
        for acc in accounts:
            combo.addItem(acc.display_label, acc.id)
        if expense and expense.odeme_hesabi_id:
            idx = combo.findData(expense.odeme_hesabi_id)
            if idx >= 0:
                combo.setCurrentIndex(idx)
        return combo

    def _expense_dialog(self, expense: Expense = None) -> Expense:
        if expense and expense.affects_balance:
            show_warning(
                self,
                "Bakiye Uyarısı",
                "Bu harcama banka bakiyesinden düşülmüş. "
                "Düzenleme bakiye üzerinde fark oluşturabilir.",
            )

        dlg = FormDialog("Harcama Düzenle" if expense else "Harcama Ekle", self)
        dlg.add_date("tarih", "Tarih", expense.tarih if expense else today())
        kategori_combo = dlg.add_combo(
            "kategori", "Kategori", HARCAMA_KATEGORILERI,
            expense.kategori if expense else HARCAMA_KATEGORILERI[0],
        )

        alt_combo = QComboBox()
        alt_combo.setEditable(True)
        dlg.form.addRow("Alt Kategori", alt_combo)
        dlg.fields["alt_kategori"] = alt_combo

        def on_kategori_change(kat: str) -> None:
            self._populate_alt_kategori(alt_combo, kat, "")

        kategori_combo.currentTextChanged.connect(on_kategori_change)
        self._populate_alt_kategori(
            alt_combo,
            kategori_combo.currentText(),
            expense.alt_kategori if expense else "",
        )

        dlg.add_money("tutar", "Tutar", expense.tutar if expense else 0)

        hesap_combo = self._build_account_combo(expense)
        dlg.form.addRow("Ödeme Hesabı", hesap_combo)
        dlg.fields["hesap"] = hesap_combo

        deduct_cb = QCheckBox("Banka bakiyesinden düş")
        deduct_cb.setChecked(expense.affects_balance if expense else False)
        dlg.form.addRow("", deduct_cb)

        dlg.add_line("aciklama", "Açıklama", expense.aciklama if expense else "")
        dlg.add_text("not", "Not", expense.not_ if expense else "")

        if dlg.exec_():
            amount = validate_positive_amount(dlg.get_money("tutar"))
            if amount is None:
                show_error(self, "Hata", "Geçerli bir tutar giriniz.")
                return None

            affects_balance = deduct_cb.isChecked()
            acc_id = _combo_account_id(hesap_combo)
            expense_amount = to_float(amount)

            print(f"[expense-ui] checkbox isChecked = {affects_balance}")
            print(f"[expense-ui] selected_account_id = {acc_id}")
            print(f"[expense-ui] expense_amount = {expense_amount}")
            print(f"[expense-ui] hesap currentText = {hesap_combo.currentText()}")
            print(f"[expense-ui] hesap currentData = {hesap_combo.currentData()}")

            if affects_balance and not acc_id:
                show_error(
                    self,
                    "Hata",
                    "Banka bakiyesinden düşmek için ödeme hesabı seçmelisiniz.",
                )
                return None

            if affects_balance and acc_id:
                account = self.service.get_bank_account(acc_id)
                if not account:
                    show_error(
                        self,
                        "Hata",
                        "Seçili banka hesabı bulunamadı, bakiye güncellenemedi.",
                    )
                    return None
                if account.cash_balance < expense_amount:
                    if not confirm_action(
                        self,
                        "Yetersiz Bakiye",
                        "Seçili hesap bakiyesi yetersiz. Yine de kaydetmek istiyor musunuz?",
                    ):
                        return None

            alt_text = alt_combo.currentText().strip()
            if not alt_text:
                show_error(self, "Hata", "Alt kategori seçin veya yazın.")
                return None

            return Expense(
                id=expense.id if expense else None,
                tarih=dlg.get_date("tarih"),
                kategori=dlg.get_combo("kategori"),
                alt_kategori=alt_text,
                tutar=expense_amount,
                odeme_hesabi_id=acc_id,
                affects_balance=affects_balance,
                aciklama=dlg.get_line("aciklama"),
                not_=dlg.get_text("not"),
                created_at=expense.created_at if expense else None,
            )
        return None

    def _save_expense(
        self, expense: Expense, is_new: bool, was_affecting: bool = False
    ) -> None:
        if is_new:
            self.service.create_expense(expense)
        else:
            self.service.update_expense(expense)
        self.refresh()
        if expense.affects_balance or was_affecting:
            self._refresh_related_pages()

    def _add(self) -> None:
        try:
            e = self._expense_dialog()
            if e:
                self._save_expense(e, is_new=True)
                show_info(self, "Başarılı", "Harcama eklendi.")
        except Exception as exc:
            traceback.print_exc()
            report_save_error(self, exc, "Harcama Kayıt Hatası")

    def _edit(self) -> None:
        try:
            eid = get_selected_row_id(self.table)
            if not eid:
                show_error(self, "Uyarı", "Lütfen bir harcama seçin.")
                return
            existing = self.service.get_expense(eid)
            e = self._expense_dialog(existing)
            if e:
                self._save_expense(
                    e,
                    is_new=False,
                    was_affecting=bool(existing and existing.affects_balance),
                )
                show_info(self, "Başarılı", "Harcama güncellendi.")
        except Exception as exc:
            traceback.print_exc()
            report_save_error(self, exc, "Harcama Kayıt Hatası")

    def _delete(self) -> None:
        try:
            eid = get_selected_row_id(self.table)
            if not eid:
                show_error(self, "Uyarı", "Lütfen bir harcama seçin.")
                return
            existing = self.service.get_expense(eid)
            if confirm_delete(self, "harcama"):
                self.service.delete_expense(eid)
                show_info(self, "Başarılı", "Harcama silindi.")
                self.refresh()
                if existing and existing.affects_balance:
                    self._refresh_related_pages()
        except Exception as exc:
            traceback.print_exc()
            report_save_error(self, exc, "Harcama Silme Hatası")
