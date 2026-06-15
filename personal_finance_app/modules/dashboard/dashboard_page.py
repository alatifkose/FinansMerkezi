"""Dashboard modülü."""

from PyQt5.QtWidgets import QGridLayout, QLabel

from services.debt_service import DebtService
from services.finance_service import FinanceService
from services.payment_service import PaymentService
from services.trade_service import TradeService
from ui.theme import COLORS
from ui.widgets import PageHeader, ScrollablePage, SummaryCard
from utils.money_utils import format_money


class DashboardPage(ScrollablePage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.finance_service = FinanceService()
        self.payment_service = PaymentService()
        self.debt_service = DebtService()
        self.trade_service = TradeService()
        self.cards = {}
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.content_layout.addWidget(
            PageHeader("Dashboard", "Finansal durumunuzun genel özeti")
        )

        section1 = QLabel("Nakit Varlıklar")
        section1.setStyleSheet(
            f"color: {COLORS['accent']}; font-size: 14px; font-weight: bold; margin-top: 8px;"
        )
        self.content_layout.addWidget(section1)

        grid1 = QGridLayout()
        grid1.setSpacing(12)
        self.cards["nakit"] = SummaryCard("Toplam Nakit Banka Bakiyesi")
        self.cards["kmh"] = SummaryCard("Toplam Kullanılabilir KMH")
        self.cards["nakit_avans"] = SummaryCard("Toplam Kullanılabilir Nakit Avans")
        self.cards["likidite"] = SummaryCard("Toplam Erişilebilir Likidite", value_class="card-value-accent")
        self.cards["kart_limit"] = SummaryCard("Kullanılabilir Kart Limiti (bilgi)")
        grid1.addWidget(self.cards["nakit"], 0, 0)
        grid1.addWidget(self.cards["kmh"], 0, 1)
        grid1.addWidget(self.cards["nakit_avans"], 0, 2)
        grid1.addWidget(self.cards["likidite"], 0, 3)
        grid1.addWidget(self.cards["kart_limit"], 1, 0)
        self.content_layout.addLayout(grid1)

        section2 = QLabel("Borçlar ve Ödemeler")
        section2.setStyleSheet(
            f"color: {COLORS['danger']}; font-size: 14px; font-weight: bold; margin-top: 8px;"
        )
        self.content_layout.addWidget(section2)

        grid2 = QGridLayout()
        grid2.setSpacing(12)
        self.cards["borc"] = SummaryCard("Toplam Borç (TL)", value_class="card-value-danger")
        self.cards["bu_ay"] = SummaryCard("Bu Ay Ödenecek Toplam")
        self.cards["bu_ay_kalan"] = SummaryCard("Bu Ay Kalan Ödeme", value_class="card-value-danger")
        self.cards["geciken"] = SummaryCard("Geciken Ödeme Toplamı", value_class="card-value-danger")
        self.cards["yaklasan"] = SummaryCard("7 Gün İçindeki Ödemeler")
        grid2.addWidget(self.cards["borc"], 0, 0)
        grid2.addWidget(self.cards["bu_ay"], 0, 1)
        grid2.addWidget(self.cards["bu_ay_kalan"], 0, 2)
        grid2.addWidget(self.cards["geciken"], 0, 3)
        grid2.addWidget(self.cards["yaklasan"], 1, 0)
        self.content_layout.addLayout(grid2)

        section3 = QLabel("Trade Hesabı")
        section3.setStyleSheet(
            f"color: {COLORS['success']}; font-size: 14px; font-weight: bold; margin-top: 8px;"
        )
        self.content_layout.addWidget(section3)

        grid3 = QGridLayout()
        grid3.setSpacing(12)
        self.cards["trade_bakiye"] = SummaryCard("Son Trade Bakiyesi", value_class="card-value-success")
        self.cards["trade_aylik"] = SummaryCard("Trade Aylık Değişim")
        grid3.addWidget(self.cards["trade_bakiye"], 0, 0)
        grid3.addWidget(self.cards["trade_aylik"], 0, 1)
        self.content_layout.addLayout(grid3)

        self.content_layout.addStretch()

    def refresh(self) -> None:
        totals = self.finance_service.get_account_totals(aktif_only=True)
        pay_summary = self.payment_service.get_dashboard_summary()
        debt_total = self.debt_service.get_total_debt_tl()
        trade_summary = self.trade_service.get_dashboard_trade_summary()

        self.cards["nakit"].set_value(format_money(totals["nakit_bakiye"]))
        self.cards["kmh"].set_value(format_money(totals["kullanilabilir_kmh"]))
        self.cards["nakit_avans"].set_value(
            format_money(totals["kullanilabilir_nakit_avans"])
        )
        self.cards["likidite"].set_value(
            format_money(totals["toplam_likidite"]), "card-value-accent"
        )
        self.cards["kart_limit"].set_value(format_money(totals["kullanilabilir_kart_limiti"]))
        self.cards["borc"].set_value(format_money(debt_total), "card-value-danger")
        self.cards["bu_ay"].set_value(format_money(pay_summary["bu_ay_toplam"]))
        self.cards["bu_ay_kalan"].set_value(
            format_money(pay_summary["bu_ay_kalan"]), "card-value-danger"
        )
        self.cards["geciken"].set_value(
            format_money(pay_summary["geciken_toplam"]), "card-value-danger"
        )
        self.cards["yaklasan"].set_value(format_money(pay_summary["bugun_7_gun"]))

        trade_monthly = trade_summary["aylik_degisim"]
        monthly_class = (
            "card-value-success" if trade_monthly >= 0 else "card-value-danger"
        )
        self.cards["trade_bakiye"].set_value(
            format_money(trade_summary["son_bakiye"]), "card-value-success"
        )
        self.cards["trade_aylik"].set_value(format_money(trade_monthly), monthly_class)
