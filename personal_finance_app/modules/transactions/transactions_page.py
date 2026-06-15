"""Para Hareketleri modülü."""

from PyQt5.QtWidgets import QComboBox, QLabel

from models.transaction import Transaction, HAREKET_TIPLERI
from services.finance_service import FinanceService
from services.trade_service import TradeService
from ui.widgets import (
    ActionBar,
    FormDialog,
    PageHeader,
    ScrollablePage,
    clear_table,
    confirm_delete,
    create_table,
    get_selected_row_id,
    set_table_row,
    show_error,
    show_info,
)
from utils.date_utils import format_date, today
from utils.money_utils import format_money, validate_positive_amount


class TransactionsPage(ScrollablePage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = FinanceService()
        self.trade_service = TradeService()
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.content_layout.addWidget(
            PageHeader("Para Hareketleri", "Gelir, gider ve transfer takibi")
        )

        self.action_bar = ActionBar()
        self.action_bar.add_button("Hareket Ekle", self._add, "primary")
        self.action_bar.add_button("Düzenle", self._edit)
        self.action_bar.add_button("Sil", self._delete, "danger")

        self.filter_tip = QComboBox()
        self.filter_tip.addItem("Tüm Tipler", "")
        for t in HAREKET_TIPLERI:
            self.filter_tip.addItem(t, t)
        self.filter_tip.currentIndexChanged.connect(self.refresh)
        self.action_bar.add_widget(QLabel("Tip:"))
        self.action_bar.add_widget(self.filter_tip)

        self.content_layout.addWidget(self.action_bar)

        self.table = create_table([
            "ID", "Tarih", "Tip", "Kaynak", "Hedef",
            "Kişi/Kurum", "Tutar", "Açıklama",
        ])
        self.content_layout.addWidget(self.table)

    def _account_names(self) -> dict:
        accounts = self.service.get_all_bank_accounts()
        return {a.id: a.display_label for a in accounts}

    def refresh(self) -> None:
        tip = self.filter_tip.currentData() or ""
        txs = self.service.get_all_transactions(hareket_tipi=tip)
        names = self._account_names()

        clear_table(self.table)
        for tx in txs:
            set_table_row(self.table, self.table.rowCount(), [
                tx.id, format_date(tx.tarih), tx.hareket_tipi,
                names.get(tx.kaynak_hesap_id, "-"),
                names.get(tx.hedef_hesap_id, "-"),
                tx.kisi_kurum, format_money(tx.tutar), tx.aciklama,
            ])

    def _tx_dialog(self, tx: Transaction = None) -> Transaction:
        accounts = self.service.get_all_bank_accounts(aktif_filter="Aktif")
        acc_labels = ["—"] + [a.display_label for a in accounts]
        acc_ids = [None] + [a.id for a in accounts]

        trade_accounts = self.trade_service.get_all_accounts(aktif_only=True)
        trade_labels = ["—"] + [t.hesap_adi for t in trade_accounts]
        trade_ids = [None] + [t.id for t in trade_accounts]

        dlg = FormDialog("Hareket Düzenle" if tx else "Hareket Ekle", self)
        dlg.add_date("tarih", "Tarih", tx.tarih if tx else today())
        dlg.add_combo("tip", "Hareket Tipi", HAREKET_TIPLERI,
                      tx.hareket_tipi if tx else HAREKET_TIPLERI[0])
        kaynak = dlg.add_combo("kaynak", "Kaynak Hesap", acc_labels)
        hedef = dlg.add_combo("hedef", "Hedef Hesap", acc_labels)
        if tx and tx.kaynak_hesap_id:
            idx = acc_ids.index(tx.kaynak_hesap_id) if tx.kaynak_hesap_id in acc_ids else 0
            kaynak.setCurrentIndex(idx)
        if tx and tx.hedef_hesap_id:
            idx = acc_ids.index(tx.hedef_hesap_id) if tx.hedef_hesap_id in acc_ids else 0
            hedef.setCurrentIndex(idx)

        dlg.add_line("kisi", "Kişi/Kurum", tx.kisi_kurum if tx else "")
        dlg.add_money("tutar", "Tutar", tx.tutar if tx else 0)
        dlg.add_line("aciklama", "Açıklama", tx.aciklama if tx else "")
        trade_combo = dlg.add_combo("trade", "İlgili Trade Hesabı", trade_labels)
        if tx and tx.ilgili_trade_hesap_id:
            idx = trade_ids.index(tx.ilgili_trade_hesap_id) if tx.ilgili_trade_hesap_id in trade_ids else 0
            trade_combo.setCurrentIndex(idx)
        dlg.add_text("not", "Not", tx.not_ if tx else "")

        dlg._acc_ids = acc_ids
        dlg._trade_ids = trade_ids

        if dlg.exec_():
            amount = validate_positive_amount(dlg.get_money("tutar"))
            if amount is None:
                show_error(self, "Hata", "Geçerli bir tutar giriniz.")
                return None
            kaynak_idx = kaynak.currentIndex()
            hedef_idx = hedef.currentIndex()
            trade_idx = trade_combo.currentIndex()
            return Transaction(
                id=tx.id if tx else None,
                tarih=dlg.get_date("tarih"),
                hareket_tipi=dlg.get_combo("tip"),
                kaynak_hesap_id=acc_ids[kaynak_idx],
                hedef_hesap_id=acc_ids[hedef_idx],
                kisi_kurum=dlg.get_line("kisi"),
                tutar=float(amount),
                aciklama=dlg.get_line("aciklama"),
                ilgili_trade_hesap_id=trade_ids[trade_idx],
                not_=dlg.get_text("not"),
                created_at=tx.created_at if tx else None,
            )
        return None

    def _add(self) -> None:
        tx = self._tx_dialog()
        if tx:
            self.service.create_transaction(tx)
            show_info(self, "Başarılı", "Hareket eklendi.")
            self.refresh()

    def _edit(self) -> None:
        tid = get_selected_row_id(self.table)
        if not tid:
            show_error(self, "Uyarı", "Lütfen bir hareket seçin.")
            return
        existing = self.service.get_transaction(tid)
        tx = self._tx_dialog(existing)
        if tx:
            self.service.update_transaction(tx)
            show_info(self, "Başarılı", "Hareket güncellendi.")
            self.refresh()

    def _delete(self) -> None:
        tid = get_selected_row_id(self.table)
        if not tid:
            show_error(self, "Uyarı", "Lütfen bir hareket seçin.")
            return
        if confirm_delete(self, "hareket"):
            self.service.delete_transaction(tid)
            show_info(self, "Başarılı", "Hareket silindi.")
            self.refresh()
