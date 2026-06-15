"""Ana pencere."""

from PyQt5.QtWidgets import QHBoxLayout, QMainWindow, QStackedWidget, QWidget

from modules.banks.banks_page import BanksPage
from modules.dashboard.dashboard_page import DashboardPage
from modules.debts.debts_page import DebtsPage
from modules.expenses.expenses_page import ExpensesPage
from modules.payments.payments_page import PaymentsPage
from modules.reports.reports_page import ReportsPage
from modules.trade.trade_page import TradePage
from modules.transactions.transactions_page import TransactionsPage
from ui.sidebar import Sidebar
from ui.theme import DARK_STYLESHEET


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Kişisel Finans Merkezi")
        self.setMinimumSize(1200, 750)
        self.resize(1400, 850)
        self.setStyleSheet(DARK_STYLESHEET)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.page_changed.connect(self._on_page_changed)
        layout.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack)

        self.pages = {
            "dashboard": DashboardPage(),
            "banks": BanksPage(),
            "payments": PaymentsPage(),
            "debts": DebtsPage(),
            "transactions": TransactionsPage(),
            "expenses": ExpensesPage(),
            "trade": TradePage(),
            "reports": ReportsPage(),
        }

        for key in [
            "dashboard", "banks", "payments", "debts",
            "transactions", "expenses", "trade", "reports",
        ]:
            self.stack.addWidget(self.pages[key])

        self._page_keys = list(self.pages.keys())
        self.sidebar.select_page("dashboard")

    def _on_page_changed(self, key: str) -> None:
        if key in self.pages:
            idx = self._page_keys.index(key)
            self.stack.setCurrentIndex(idx)
            page = self.pages[key]
            if hasattr(page, "refresh"):
                page.refresh()

            if key == "dashboard":
                self._refresh_dashboard_sources()

    def _refresh_dashboard_sources(self) -> None:
        dashboard = self.pages["dashboard"]
        if hasattr(dashboard, "refresh"):
            dashboard.refresh()
