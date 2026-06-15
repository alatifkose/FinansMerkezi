"""Trade Hesabı Takibi modülü."""

from PyQt5.QtWidgets import (
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from models.trade_account import TradeAccount
from services.trade_service import TradeService
from ui.theme import COLORS
from ui.widgets import (
    ActionBar,
    FormDialog,
    PageHeader,
    ScrollablePage,
    SummaryCard,
    clear_table,
    confirm_action,
    confirm_delete,
    create_date_edit,
    create_money_spin,
    create_table,
    date_from_edit,
    get_selected_row_id,
    set_table_row,
    show_error,
    show_info,
)
from utils.date_utils import format_date, today
from utils.money_utils import format_money, validate_positive_amount


class TradePage(ScrollablePage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = TradeService()
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.content_layout.addWidget(
            PageHeader("Trade Hesabı", "Günlük bakiye takibi ve performans analizi")
        )

        # --- A) Trade Hesapları ---
        acc_group = QGroupBox("Trade Hesapları")
        acc_layout = QVBoxLayout(acc_group)

        acc_bar = ActionBar()
        acc_bar.add_button("Hesap Ekle", self._add_account, "primary")
        acc_bar.add_button("Düzenle", self._edit_account)
        acc_bar.add_button("Sil", self._delete_account, "danger")
        acc_bar.add_button("Aktif/Pasif", self._toggle_account)
        acc_layout.addWidget(acc_bar)

        self.accounts_table = create_table([
            "ID", "Hesap Adı", "Aracı Kurum", "Para Birimi",
            "Başlangıç Sermayesi", "Başlangıç Tarihi", "Durum",
        ])
        acc_layout.addWidget(self.accounts_table)
        self.content_layout.addWidget(acc_group)

        # --- Performans kartları ---
        perf_group = QGroupBox("Performans Özeti")
        perf_layout = QGridLayout(perf_group)
        perf_layout.setSpacing(10)
        self.perf_cards = {
            "baslangic": SummaryCard("Başlangıç Sermayesi"),
            "son": SummaryCard("Son Bakiye", value_class="card-value-accent"),
            "net_yat": SummaryCard("Net Yatırılan"),
            "net_cek": SummaryCard("Net Çekilen"),
            "nominal": SummaryCard("Nominal Değişim"),
            "duzeltilmis": SummaryCard("Düzeltilmiş Performans", value_class="card-value-success"),
            "gunluk": SummaryCard("Günlük Değişim"),
            "aylik": SummaryCard("Aylık Değişim"),
        }
        row = 0
        for key in ["baslangic", "son", "net_yat", "net_cek", "nominal", "duzeltilmis", "gunluk", "aylik"]:
            perf_layout.addWidget(self.perf_cards[key], row // 4, row % 4)
            row += 1
        self.content_layout.addWidget(perf_group)

        # --- B) Günlük Bakiye Kaydı ---
        bal_group = QGroupBox("Günlük Bakiye Kaydı")
        bal_layout = QVBoxLayout(bal_group)

        form_row = QHBoxLayout()
        form_row.addWidget(QLabel("Tarih:"))
        self.balance_date = create_date_edit(today())
        form_row.addWidget(self.balance_date)

        form_row.addWidget(QLabel("Trade Hesabı:"))
        self.balance_account = QComboBox()
        form_row.addWidget(self.balance_account)

        form_row.addWidget(QLabel("Güncel Bakiye:"))
        self.balance_amount = create_money_spin()
        form_row.addWidget(self.balance_amount)

        save_btn = QPushButton("Kaydet")
        save_btn.setProperty("class", "primary")
        save_btn.clicked.connect(self._save_balance)
        form_row.addWidget(save_btn)
        bal_layout.addLayout(form_row)

        self.balance_table = create_table([
            "Tarih", "Bakiye", "Günlük Değişim", "Aylık Değişim",
            "Toplam Değişim", "Not",
        ])
        bal_layout.addWidget(self.balance_table)
        self.content_layout.addWidget(bal_group)

        self.balance_account.currentIndexChanged.connect(self._load_snapshots)

    def refresh(self) -> None:
        accounts = self.service.get_all_accounts()
        clear_table(self.accounts_table)
        for acc in accounts:
            set_table_row(self.accounts_table, self.accounts_table.rowCount(), [
                acc.id, acc.hesap_adi, acc.araci_kurum, acc.para_birimi,
                format_money(acc.baslangic_sermayesi),
                format_date(acc.baslangic_tarihi),
                "Aktif" if acc.aktif_mi else "Pasif",
            ])

        current_id = self.balance_account.currentData()
        self.balance_account.blockSignals(True)
        self.balance_account.clear()
        for acc in accounts:
            if acc.aktif_mi:
                self.balance_account.addItem(acc.hesap_adi, acc.id)
        if current_id:
            idx = self.balance_account.findData(current_id)
            if idx >= 0:
                self.balance_account.setCurrentIndex(idx)
        self.balance_account.blockSignals(False)

        self._load_snapshots()
        self._load_performance()

    def _load_performance(self) -> None:
        acc_id = self.balance_account.currentData()
        if not acc_id:
            for card in self.perf_cards.values():
                card.set_value("—")
            return
        perf = self.service.get_performance(acc_id)
        self.perf_cards["baslangic"].set_value(format_money(perf.get("baslangic_sermayesi", 0)))
        self.perf_cards["son"].set_value(format_money(perf.get("son_bakiye", 0)), "card-value-accent")
        self.perf_cards["net_yat"].set_value(format_money(perf.get("net_yatirilan", 0)))
        self.perf_cards["net_cek"].set_value(format_money(perf.get("net_cekilen", 0)))
        nominal = perf.get("nominal_degisim", 0)
        adjusted = perf.get("duzeltilmis_performans", 0)
        self.perf_cards["nominal"].set_value(
            format_money(nominal),
            "card-value-success" if nominal >= 0 else "card-value-danger",
        )
        self.perf_cards["duzeltilmis"].set_value(
            format_money(adjusted),
            "card-value-success" if adjusted >= 0 else "card-value-danger",
        )
        gunluk = perf.get("gunluk_degisim", 0)
        aylik = perf.get("aylik_degisim", 0)
        self.perf_cards["gunluk"].set_value(
            format_money(gunluk),
            "card-value-success" if gunluk >= 0 else "card-value-danger",
        )
        self.perf_cards["aylik"].set_value(
            format_money(aylik),
            "card-value-success" if aylik >= 0 else "card-value-danger",
        )

    def _load_snapshots(self) -> None:
        acc_id = self.balance_account.currentData()
        clear_table(self.balance_table)
        if not acc_id:
            return
        snapshots = self.service.get_snapshots(acc_id)
        for s in snapshots:
            set_table_row(self.balance_table, self.balance_table.rowCount(), [
                format_date(s.tarih), format_money(s.bakiye),
                format_money(s.gunluk_degisim), format_money(s.aylik_degisim),
                format_money(s.toplam_degisim), s.not_,
            ])
        self._load_performance()

    def _account_dialog(self, account: TradeAccount = None) -> TradeAccount:
        dlg = FormDialog("Trade Hesabı Düzenle" if account else "Trade Hesabı Ekle", self)
        dlg.add_line("adi", "Hesap Adı", account.hesap_adi if account else "")
        dlg.add_line("kurum", "Aracı Kurum", account.araci_kurum if account else "")
        dlg.add_line("para", "Para Birimi", account.para_birimi if account else "TRY")
        dlg.add_date("baslangic_tarih", "Başlangıç Tarihi",
                     account.baslangic_tarihi if account else today())
        dlg.add_money("sermaye", "Başlangıç Sermayesi",
                      account.baslangic_sermayesi if account else 0)
        dlg.add_text("aciklama", "Açıklama", account.aciklama if account else "")

        if dlg.exec_():
            if not dlg.get_line("adi"):
                show_error(self, "Hata", "Hesap adı zorunludur.")
                return None
            return TradeAccount(
                id=account.id if account else None,
                hesap_adi=dlg.get_line("adi"),
                araci_kurum=dlg.get_line("kurum"),
                para_birimi=dlg.get_line("para") or "TRY",
                baslangic_tarihi=dlg.get_date("baslangic_tarih"),
                baslangic_sermayesi=dlg.get_money("sermaye"),
                aciklama=dlg.get_text("aciklama"),
                aktif_mi=account.aktif_mi if account else True,
                created_at=account.created_at if account else None,
            )
        return None

    def _add_account(self) -> None:
        acc = self._account_dialog()
        if acc:
            self.service.create_account(acc)
            show_info(self, "Başarılı", "Trade hesabı eklendi.")
            self.refresh()

    def _edit_account(self) -> None:
        acc_id = get_selected_row_id(self.accounts_table)
        if not acc_id:
            show_error(self, "Uyarı", "Lütfen bir trade hesabı seçin.")
            return
        existing = self.service.get_account(acc_id)
        acc = self._account_dialog(existing)
        if acc:
            self.service.update_account(acc)
            show_info(self, "Başarılı", "Trade hesabı güncellendi.")
            self.refresh()

    def _delete_account(self) -> None:
        acc_id = get_selected_row_id(self.accounts_table)
        if not acc_id:
            show_error(self, "Uyarı", "Lütfen bir trade hesabı seçin.")
            return
        if confirm_delete(self, "trade hesabı"):
            self.service.delete_account(acc_id)
            show_info(self, "Başarılı", "Trade hesabı silindi.")
            self.refresh()

    def _toggle_account(self) -> None:
        acc_id = get_selected_row_id(self.accounts_table)
        if not acc_id:
            show_error(self, "Uyarı", "Lütfen bir trade hesabı seçin.")
            return
        self.service.toggle_active(acc_id)
        self.refresh()

    def _save_balance(self) -> None:
        acc_id = self.balance_account.currentData()
        if not acc_id:
            show_error(self, "Hata", "Lütfen bir trade hesabı seçin.")
            return
        tarih = date_from_edit(self.balance_date)
        amount = validate_positive_amount(self.balance_amount.value(), allow_zero=True)
        if amount is None:
            show_error(self, "Hata", "Geçerli bir bakiye giriniz.")
            return

        existing = self.service.get_snapshot_for_date(acc_id, tarih)
        force = False
        if existing:
            if not confirm_action(
                self, "Mevcut Kayıt",
                "Bu tarih için zaten bakiye kaydı var. Güncellemek istiyor musunuz?",
            ):
                return
            force = True

        ok, msg = self.service.save_balance(
            acc_id, tarih, float(amount), force_update=force
        )
        if ok:
            show_info(self, "Başarılı", msg)
            self._load_snapshots()
        else:
            show_error(self, "Hata", msg)
