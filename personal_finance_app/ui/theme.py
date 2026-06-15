"""Koyu tema stilleri."""

COLORS = {
    "bg_primary": "#1a1a2e",
    "bg_secondary": "#16213e",
    "bg_card": "#1f2940",
    "bg_sidebar": "#0f1624",
    "bg_hover": "#2a3a5c",
    "bg_selected": "#3d5a80",
    "text_primary": "#e8e8e8",
    "text_secondary": "#a0a8b8",
    "text_muted": "#6b7280",
    "accent": "#4a9eff",
    "accent_hover": "#3b82f6",
    "success": "#22c55e",
    "success_bg": "#14532d33",
    "danger": "#ef4444",
    "danger_bg": "#7f1d1d33",
    "warning": "#f59e0b",
    "warning_bg": "#78350f33",
    "border": "#2d3748",
    "input_bg": "#1a2332",
    "table_alt": "#1a2235",
    "table_header": "#243049",
}

DARK_STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {COLORS['bg_primary']};
    color: {COLORS['text_primary']};
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 13px;
}}

QScrollArea {{
    border: none;
    background-color: transparent;
}}

QScrollBar:vertical {{
    background: {COLORS['bg_secondary']};
    width: 10px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical {{
    background: {COLORS['bg_hover']};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QLabel {{
    color: {COLORS['text_primary']};
    background: transparent;
}}
QLabel[class="title"] {{
    font-size: 22px;
    font-weight: bold;
    color: {COLORS['text_primary']};
}}
QLabel[class="subtitle"] {{
    font-size: 14px;
    color: {COLORS['text_secondary']};
}}
QLabel[class="card-title"] {{
    font-size: 12px;
    color: {COLORS['text_secondary']};
}}
QLabel[class="card-value"] {{
    font-size: 20px;
    font-weight: bold;
    color: {COLORS['text_primary']};
}}
QLabel[class="card-value-success"] {{
    font-size: 20px;
    font-weight: bold;
    color: {COLORS['success']};
}}
QLabel[class="card-value-danger"] {{
    font-size: 20px;
    font-weight: bold;
    color: {COLORS['danger']};
}}
QLabel[class="card-value-accent"] {{
    font-size: 20px;
    font-weight: bold;
    color: {COLORS['accent']};
}}

QPushButton {{
    background-color: {COLORS['bg_card']};
    color: {COLORS['text_primary']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 8px 16px;
    font-size: 13px;
}}
QPushButton:hover {{
    background-color: {COLORS['bg_hover']};
    border-color: {COLORS['accent']};
}}
QPushButton:pressed {{
    background-color: {COLORS['bg_selected']};
}}
QPushButton[class="primary"] {{
    background-color: {COLORS['accent']};
    color: white;
    border: none;
    font-weight: bold;
}}
QPushButton[class="primary"]:hover {{
    background-color: {COLORS['accent_hover']};
}}
QPushButton[class="danger"] {{
    background-color: {COLORS['danger']};
    color: white;
    border: none;
}}
QPushButton[class="success"] {{
    background-color: {COLORS['success']};
    color: white;
    border: none;
}}

QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QDateEdit {{
    background-color: {COLORS['input_bg']};
    color: {COLORS['text_primary']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 6px 10px;
    selection-background-color: {COLORS['accent']};
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QDateEdit:focus {{
    border-color: {COLORS['accent']};
}}

QComboBox {{
    background-color: {COLORS['input_bg']};
    color: {COLORS['text_primary']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 6px 10px;
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background-color: {COLORS['bg_card']};
    color: {COLORS['text_primary']};
    selection-background-color: {COLORS['bg_selected']};
    border: 1px solid {COLORS['border']};
}}

QTableWidget {{
    background-color: {COLORS['bg_card']};
    alternate-background-color: {COLORS['table_alt']};
    color: {COLORS['text_primary']};
    gridline-color: {COLORS['border']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    selection-background-color: {COLORS['bg_selected']};
}}
QTableWidget::item {{
    padding: 6px;
}}
QHeaderView::section {{
    background-color: {COLORS['table_header']};
    color: {COLORS['text_primary']};
    padding: 8px;
    border: none;
    border-right: 1px solid {COLORS['border']};
    border-bottom: 1px solid {COLORS['border']};
    font-weight: bold;
}}

QGroupBox {{
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 16px;
    font-weight: bold;
    color: {COLORS['text_secondary']};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}}

QFrame[class="card"] {{
    background-color: {COLORS['bg_card']};
    border: 1px solid {COLORS['border']};
    border-radius: 10px;
}}

QFrame[class="sidebar"] {{
    background-color: {COLORS['bg_sidebar']};
    border-right: 1px solid {COLORS['border']};
}}

QDialog {{
    background-color: {COLORS['bg_primary']};
}}

QMessageBox {{
    background-color: {COLORS['bg_primary']};
}}
QMessageBox QLabel {{
    color: {COLORS['text_primary']};
}}
"""

STATUS_COLORS = {
    "Bekliyor": COLORS["text_secondary"],
    "Ödendi": COLORS["success"],
    "Gecikti": COLORS["danger"],
    "Kısmi Ödendi": COLORS["warning"],
    "Ertelendi": COLORS["text_muted"],
    "İptal": COLORS["text_muted"],
    "Açık": COLORS["accent"],
    "Kapandı": COLORS["success"],
}
