"""Raporlar modülü."""

from PyQt5.QtWidgets import QComboBox, QGroupBox, QTabWidget, QVBoxLayout

from services.report_service import ReportService
from services.trade_service import TradeService
from ui.widgets import (
    PageHeader,
    ScrollablePage,
    clear_table,
    create_table,
    set_table_row,
)
from utils.date_utils import format_date
from utils.money_utils import format_money


class ReportsPage(ScrollablePage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = ReportService()
        self.trade_service = TradeService()
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.content_layout.addWidget(
            PageHeader("Raporlar", "Finansal özet ve analiz raporları")
        )

        self.tabs = QTabWidget()
        self.content_layout.addWidget(self.tabs)

        self._add_payment_tab()
        self._add_debt_tab()
        self._add_liquidity_tab()
        self._add_expense_tab()
        self._add_vehicle_tab()
        self._add_trade_tab()

    def _make_report_table(self, headers: list) -> tuple:
        widget = ScrollablePage()
        table = create_table(headers)
        widget.content_layout.addWidget(table)
        return widget, table

    def _add_payment_tab(self) -> None:
        tab = QTabWidget()

        w1, t1 = self._make_report_table(["Kişi", "Toplam Ödeme"])
        self.payment_person_table = t1
        tab.addTab(w1, "Kişiye Göre")

        w2, t2 = self._make_report_table(["Kurum", "Toplam Ödeme"])
        self.payment_inst_table = t2
        tab.addTab(w2, "Kuruma Göre")

        w3 = ScrollablePage()
        from PyQt5.QtWidgets import QLabel
        from ui.theme import COLORS
        self.monthly_payment_label = QLabel()
        self.monthly_payment_label.setStyleSheet(
            f"font-size: 24px; font-weight: bold; color: {COLORS['accent']}; padding: 20px;"
        )
        w3.content_layout.addWidget(self.monthly_payment_label)
        tab.addTab(w3, "Aylık Toplam")

        self.tabs.addTab(tab, "Ödemeler")

    def _add_debt_tab(self) -> None:
        w, t = self._make_report_table(["Borç Cinsi", "Kalan Toplam"])
        self.debt_table = t
        self.tabs.addTab(w, "Borçlar")

    def _add_liquidity_tab(self) -> None:
        w, t = self._make_report_table(["Kalem", "Tutar"])
        self.liquidity_table = t
        self.tabs.addTab(w, "Banka Likidite")

    def _add_expense_tab(self) -> None:
        w, t = self._make_report_table(["Kategori", "Toplam Harcama"])
        self.expense_table = t
        self.tabs.addTab(w, "Harcama Kategorileri")

    def _add_vehicle_tab(self) -> None:
        w, t = self._make_report_table(["Alt Kategori", "Toplam"])
        self.vehicle_table = t
        self.tabs.addTab(w, "Araç Giderleri")

    def _add_trade_tab(self) -> None:
        widget = ScrollablePage()
        layout = widget.content_layout

        selector_row = QComboBox()
        self.trade_selector = selector_row
        self.trade_selector.currentIndexChanged.connect(self._load_trade_history)
        layout.addWidget(selector_row)

        self.trade_history_table = create_table([
            "Tarih", "Bakiye", "Günlük", "Aylık", "Toplam", "Not",
        ])
        layout.addWidget(self.trade_history_table)
        self.tabs.addTab(widget, "Trade Geçmişi")

    def refresh(self) -> None:
        self._load_payments()
        self._load_debts()
        self._load_liquidity()
        self._load_expenses()
        self._load_vehicle()
        self._load_trade_accounts()

    def _load_payments(self) -> None:
        clear_table(self.payment_person_table)
        for kisi, total in self.service.payment_by_person().items():
            set_table_row(self.payment_person_table, self.payment_person_table.rowCount(),
                          [kisi, format_money(total)])

        clear_table(self.payment_inst_table)
        for kurum, total in self.service.payment_by_institution().items():
            set_table_row(self.payment_inst_table, self.payment_inst_table.rowCount(),
                          [kurum, format_money(total)])

        monthly = self.service.monthly_payment_total()
        self.monthly_payment_label.setText(
            f"Bu Ay Toplam Ödeme: {format_money(monthly)}"
        )

    def _load_debts(self) -> None:
        clear_table(self.debt_table)
        for cins, total in self.service.total_debt_report().items():
            set_table_row(self.debt_table, self.debt_table.rowCount(),
                          [cins, f"{total:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")])

    def _load_liquidity(self) -> None:
        report = self.service.bank_liquidity_report()
        clear_table(self.liquidity_table)
        labels = {
            "nakit_bakiye": "Toplam Nakit Bakiye",
            "kmh_limiti": "Toplam KMH Limiti",
            "kullanilabilir_kmh": "Kullanılabilir KMH",
            "kredi_karti_limiti": "Toplam Kart Limiti",
            "kullanilabilir_kart_limiti": "Kullanılabilir Kart Limiti (likiditeye dahil değil)",
            "nakit_avans_limiti": "Toplam Nakit Avans Limiti",
            "kullanilabilir_nakit_avans": "Kullanılabilir Nakit Avans",
            "toplam_likidite": "Toplam Erişilebilir Likidite",
            "kmh_kullanilan": "Toplam KMH Borcu",
            "kredi_karti_borcu": "Toplam Kredi Kartı Borcu",
            "kredi_kalan_borc": "Toplam Kredi Borcu",
            "bankalara_toplam_borc": "Bankalara Toplam Borç",
        }
        for key, label in labels.items():
            set_table_row(self.liquidity_table, self.liquidity_table.rowCount(),
                          [label, format_money(report.get(key, 0))])

    def _load_expenses(self) -> None:
        clear_table(self.expense_table)
        for kat, total in self.service.expense_category_report().items():
            set_table_row(self.expense_table, self.expense_table.rowCount(),
                          [kat, format_money(total)])

    def _load_vehicle(self) -> None:
        clear_table(self.vehicle_table)
        for alt, total in self.service.vehicle_expense_report().items():
            set_table_row(self.vehicle_table, self.vehicle_table.rowCount(),
                          [alt, format_money(total)])

    def _load_trade_accounts(self) -> None:
        accounts = self.trade_service.get_all_accounts()
        current = self.trade_selector.currentData()
        self.trade_selector.blockSignals(True)
        self.trade_selector.clear()
        for acc in accounts:
            self.trade_selector.addItem(acc.hesap_adi, acc.id)
        if current:
            idx = self.trade_selector.findData(current)
            if idx >= 0:
                self.trade_selector.setCurrentIndex(idx)
        self.trade_selector.blockSignals(False)
        self._load_trade_history()

    def _load_trade_history(self) -> None:
        acc_id = self.trade_selector.currentData()
        clear_table(self.trade_history_table)
        if not acc_id:
            return
        history = self.service.trade_balance_history(acc_id)
        for row in history:
            set_table_row(self.trade_history_table, self.trade_history_table.rowCount(), [
                format_date(row["tarih"]), format_money(row["bakiye"]),
                format_money(row["gunluk_degisim"]), format_money(row["aylik_degisim"]),
                format_money(row["toplam_degisim"]), row["not"],
            ])
