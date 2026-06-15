"""Sol menü sidebar."""

from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QFrame, QLabel, QListWidget, QListWidgetItem, QVBoxLayout

from ui.theme import COLORS

MENU_ITEMS = [
    ("dashboard", "Dashboard"),
    ("banks", "Bankalar"),
    ("payments", "Ödeme Planı"),
    ("debts", "Borçlar"),
    ("transactions", "Para Hareketleri"),
    ("expenses", "Harcamalar"),
    ("trade", "Trade"),
    ("reports", "Raporlar"),
]


class Sidebar(QFrame):
    page_changed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(220)
        self.setStyleSheet(
            f"""
            QFrame {{
                background-color: {COLORS['bg_sidebar']};
                border-right: 1px solid {COLORS['border']};
            }}
            """
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QLabel("Kişisel Finans\nMerkezi")
        header.setStyleSheet(
            f"""
            color: {COLORS['accent']};
            font-size: 16px;
            font-weight: bold;
            padding: 24px 16px 20px 16px;
            background-color: {COLORS['bg_sidebar']};
            """
        )
        layout.addWidget(header)

        self.menu = QListWidget()
        self.menu.setStyleSheet(
            f"""
            QListWidget {{
                background-color: {COLORS['bg_sidebar']};
                border: none;
                outline: none;
                padding: 8px;
            }}
            QListWidget::item {{
                color: {COLORS['text_secondary']};
                padding: 12px 16px;
                border-radius: 8px;
                margin: 2px 4px;
            }}
            QListWidget::item:selected {{
                background-color: {COLORS['bg_selected']};
                color: {COLORS['text_primary']};
                font-weight: bold;
            }}
            QListWidget::item:hover {{
                background-color: {COLORS['bg_hover']};
                color: {COLORS['text_primary']};
            }}
            """
        )

        for key, label in MENU_ITEMS:
            item = QListWidgetItem(label)
            item.setData(256, key)
            self.menu.addItem(item)

        self.menu.currentRowChanged.connect(self._on_selection)
        layout.addWidget(self.menu)

        footer = QLabel("v1.0 MVP")
        footer.setStyleSheet(
            f"color: {COLORS['text_muted']}; font-size: 11px; padding: 16px;"
        )
        layout.addWidget(footer)

        self.menu.setCurrentRow(0)

    def _on_selection(self, index: int) -> None:
        if index < 0:
            return
        item = self.menu.item(index)
        key = item.data(256)
        self.page_changed.emit(key)

    def select_page(self, key: str) -> None:
        for i in range(self.menu.count()):
            if self.menu.item(i).data(256) == key:
                self.menu.setCurrentRow(i)
                break
