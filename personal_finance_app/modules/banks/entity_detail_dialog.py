"""Banka hesabı ve finansal ürün detay pencereleri."""

from PyQt5.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from models.bank_account import BankAccount
from models.financial_product import FinancialProduct, INSTALLMENT_PRODUCT_TYPES
from services.credit_card_service import CreditCardService
from services.finance_service import FinanceService
from services.installment_card_purchase_service import InstallmentCardPurchaseService
from services.installment_cash_advance_service import InstallmentCashAdvanceService
from services.installment_overdraft_service import InstallmentOverdraftService
from services.installment_service import InstallmentService
from ui.theme import COLORS
from ui.widgets import clear_table, create_table, set_table_row, show_error, show_info
from utils.date_utils import format_date, format_day
from utils.money_utils import format_money

DETAIL_TITLES = {
    "KMH": "KMH Detayı",
    "Kredi Kartı": "Kredi Kartı Detayı",
    "Taksitli KMH": "Taksitli KMH Detayı",
    "Taksitli Kart Harcaması": "Taksitli Kart Harcaması Detayı",
    "Taksitli Nakit Avans": "Taksitli Nakit Avans Detayı",
    "Kredi": "Kredi Detayı",
    "Diğer": "Diğer Ürün Detayı",
}


def _detail_stylesheet() -> str:
    return f"""
    QDialog {{
        background-color: {COLORS['bg_primary']};
        color: {COLORS['text_primary']};
    }}
    QLabel {{
        color: {COLORS['text_primary']};
    }}
    QTabWidget::pane {{
        border: 1px solid {COLORS['border']};
        background: {COLORS['bg_card']};
    }}
    QTabBar::tab {{
        background: {COLORS['bg_secondary']};
        color: {COLORS['text_secondary']};
        padding: 8px 16px;
        margin-right: 2px;
    }}
    QTabBar::tab:selected {{
        background: {COLORS['bg_card']};
        color: {COLORS['text_primary']};
    }}
    """


def _add_rows(form: QFormLayout, rows: list) -> None:
    for label, value in rows:
        val_lbl = QLabel(str(value))
        val_lbl.setWordWrap(True)
        val_lbl.setStyleSheet(f"color: {COLORS['text_primary']};")
        lbl = QLabel(label)
        lbl.setStyleSheet(f"color: {COLORS['text_secondary']}; font-weight: bold;")
        form.addRow(lbl, val_lbl)


def _format_ts(value: str) -> str:
    if not value:
        return "—"
    try:
        return value.replace("T", " ")[:19]
    except Exception:
        return value


class EntityDetailDialog(QDialog):
    def __init__(self, parent, title: str, content: QWidget):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(800, 600)
        self.setStyleSheet(_detail_stylesheet())
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


def show_bank_detail(parent, service: FinanceService, account_id: int) -> None:
    acc = service.get_bank_account(account_id)
    if not acc:
        show_error(parent, "Hata", "Banka hesabı bulunamadı.")
        return
    tab = QWidget()
    form = QFormLayout(tab)
    form.setContentsMargins(20, 20, 20, 20)
    _add_rows(form, [
        ("Banka Adı", acc.bank_name),
        ("Hesap Tipi", acc.account_type),
        ("Hesap Adı", acc.account_name),
        ("Para Birimi", acc.currency),
        ("Nakit Bakiye", format_money(acc.cash_balance)),
        ("Açıklama", acc.description or "—"),
        ("Durum", "Aktif" if acc.is_active else "Pasif"),
        ("Oluşturulma", _format_ts(acc.created_at)),
        ("Güncellenme", _format_ts(acc.updated_at)),
    ])
    dlg = EntityDetailDialog(parent, "Banka Hesap Detayı", tab)
    dlg.exec_()


def _build_installment_plan_tab(service: FinanceService, product_id: int) -> QWidget:
    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(8, 8, 8, 8)
    inst_svc = InstallmentService()
    plan_table = create_table([
        "Sıra", "Tarih", "Taksit Tutarı", "Anapara", "Faiz", "KKDF", "BSMV",
        "Diğer Masraf", "Kalan Anapara", "Durum", "Ödeme Tarihi",
    ])
    for inst in inst_svc.get_by_product(product_id):
        set_table_row(plan_table, plan_table.rowCount(), [
            inst.installment_no,
            format_date(inst.due_date),
            format_money(inst.installment_amount),
            format_money(inst.principal_amount),
            format_money(inst.interest_amount),
            format_money(inst.kkdf_amount),
            format_money(inst.bsmv_amount),
            format_money(inst.other_cost_amount),
            format_money(inst.remaining_principal_after),
            inst.status,
            format_date(inst.paid_date),
        ])
    layout.addWidget(plan_table)
    return tab


def _build_cash_advance_plan_tab(service: FinanceService, product_id: int) -> QWidget:
    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(8, 8, 8, 8)
    inst_svc = InstallmentService()
    plan_table = create_table([
        "Sıra", "Tarih", "Taksit Tutarı", "Limit Açan Tutar", "Faiz / Masraf",
        "Kalan Bloke", "Durum", "Ödeme Tarihi", "Not",
    ])
    for inst in inst_svc.get_by_product(product_id):
        release = inst.cash_advance_limit_release_amount or inst.installment_amount
        set_table_row(plan_table, plan_table.rowCount(), [
            inst.installment_no,
            format_date(inst.due_date),
            format_money(inst.installment_amount),
            format_money(release),
            format_money(inst.interest_amount + inst.other_cost_amount),
            format_money(inst.remaining_principal_after),
            inst.status,
            format_date(inst.paid_date),
            inst.note or "—",
        ])
    layout.addWidget(plan_table)
    return tab


def _build_card_purchase_plan_tab(service: FinanceService, product_id: int) -> QWidget:
    from services.installment_card_purchase_service import InstallmentCardPurchaseService

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(8, 8, 8, 8)
    product = service.get_financial_product(product_id)
    card = (
        service.get_financial_product(product.linked_credit_card_product_id)
        if product and product.linked_credit_card_product_id
        else None
    )
    cp_svc = InstallmentCardPurchaseService()
    inst_svc = InstallmentService()
    plan_table = create_table([
        "Sıra", "Taksit Tarihi", "Kart Son Ödeme Günü",
        "Ödeme Planına Yansıyacak Tarih", "Taksit Tutarı", "Ana Tutar Payı",
        "Faiz / Masraf Payı", "Kalan Borç", "Durum", "Ödeme Tarihi", "Not",
    ])
    for inst in inst_svc.get_by_product(product_id):
        fee = inst.interest_amount + inst.other_cost_amount
        pay_plan_date = cp_svc.payment_date_for_installment(card, inst.due_date)
        set_table_row(plan_table, plan_table.rowCount(), [
            inst.installment_no,
            format_date(inst.due_date),
            format_day(card.due_day) if card else "—",
            format_date(pay_plan_date),
            format_money(inst.installment_amount),
            format_money(inst.principal_amount),
            format_money(fee),
            format_money(inst.remaining_principal_after),
            inst.status,
            format_date(inst.paid_date),
            inst.note or "—",
        ])
    layout.addWidget(plan_table)
    return tab


def _build_card_transactions_tab(card_id: int) -> QWidget:
    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(8, 8, 8, 8)
    card_svc = CreditCardService()
    table = create_table([
        "Tarih", "Açıklama", "Kategori", "Tutar", "İşlem Tipi", "Durum",
    ])
    for txn in card_svc.get_transactions(card_id):
        layout_sign = txn.signed_amount
        set_table_row(table, table.rowCount(), [
            format_date(txn.transaction_date),
            txn.description,
            txn.category,
            format_money(abs(layout_sign)),
            txn.transaction_type,
            txn.status,
        ])
    layout.addWidget(table)
    return tab


def _build_card_statements_tab(parent, card_id: int) -> QWidget:
    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(8, 8, 8, 8)
    card_svc = CreditCardService()
    table = create_table([
        "Ekstre Tarihi", "Son Ödeme Tarihi", "Ekstre Tutarı", "Durum",
    ])
    def mark_selected_paid():
        row = table.currentRow()
        if row < 0:
            show_error(parent, "Uyarı", "Lütfen bir ekstre seçin.")
            return
        fresh = card_svc.get_statements(card_id)
        if row >= len(fresh):
            show_error(parent, "Uyarı", "Lütfen bir ekstre seçin.")
            return
        stmt = fresh[row]
        if stmt.status == "Ödendi":
            show_error(parent, "Uyarı", "Bu ekstre zaten ödendi.")
            return
        if stmt.status == "İptal":
            show_error(parent, "Uyarı", "İptal edilmiş ekstre ödenemez.")
            return
        card_svc.mark_statement_paid(stmt.id)
        refresh_table()
        show_info(parent, "Başarılı", "Ekstre ödendi olarak işaretlendi.")

    def refresh_table():
        clear_table(table)
        for stmt in card_svc.get_statements(card_id):
            set_table_row(table, table.rowCount(), [
                format_date(stmt.statement_date),
                format_date(stmt.due_date),
                format_money(stmt.statement_amount),
                stmt.status,
            ])

    refresh_table()

    action_row = QHBoxLayout()
    mark_paid_btn = QPushButton("Seçili Ekstreyi Ödendi Yap")
    mark_paid_btn.setProperty("class", "primary")

    mark_paid_btn.clicked.connect(mark_selected_paid)
    action_row.addWidget(mark_paid_btn)
    action_row.addStretch()
    layout.addLayout(action_row)
    layout.addWidget(table)
    return tab


def _build_linked_card_purchases_tab(service: FinanceService, card_id: int) -> QWidget:
    from services.installment_card_purchase_service import InstallmentCardPurchaseService

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(8, 8, 8, 8)
    cp_svc = InstallmentCardPurchaseService()
    table = create_table([
        "ID", "Harcama Adı", "Harcama Türü", "Ana Tutar",
        "Kalan Geri Ödeme", "Kalan Taksit", "Durum",
    ])
    for p in cp_svc.linked_purchases_for_card(card_id):
        status = "Taslak" if not p.schedule_complete else ("Aktif" if p.is_active else "Pasif")
        set_table_row(table, table.rowCount(), [
            p.id,
            p.product_name,
            p.purchase_type or "—",
            format_money(p.principal_amount),
            format_money(p.effective_remaining_repayment()),
            str(p.remaining_installments),
            status,
        ])
    layout.addWidget(table)
    return tab


def show_product_detail(parent, service: FinanceService, product_id: int) -> None:
    product = service.get_financial_product(product_id)
    if not product:
        show_error(parent, "Hata", "Finansal ürün bulunamadı.")
        return

    title = DETAIL_TITLES.get(product.product_type, "Ürün Detayı")
    container = QWidget()
    main_layout = QVBoxLayout(container)
    main_layout.setContentsMargins(0, 0, 0, 0)

    if product.product_type in INSTALLMENT_PRODUCT_TYPES:
        tabs = QTabWidget()
        summary_tab = QWidget()
        summary_form = QFormLayout(summary_tab)
        summary_form.setContentsMargins(20, 20, 20, 20)
        inst_svc = InstallmentService()
        summary = inst_svc.get_summary(product_id)
        rows = [
            ("Bağlı Banka", service.get_product_bank_display(product)),
            ("Ürün Adı", product.product_name),
            ("Ana Para", format_money(summary["principal_amount"])),
            ("Toplam Geri Ödeme", format_money(summary["total_repayment_amount"])),
            ("Kalan Anapara", format_money(summary["remaining_principal_amount"])),
            ("Kalan Geri Ödeme", format_money(summary["remaining_repayment_amount"])),
            ("Toplam Taksit", str(summary["installment_count"])),
            ("Ödenen Taksit", str(summary["paid_installment_count"])),
            ("Kalan Taksit", str(summary["remaining_installments"])),
            ("Vade Bitiş", format_date(product.maturity_date)),
            ("Durum", "Taslak" if not product.schedule_complete else ("Aktif" if product.is_active else "Pasif")),
        ]
        if product.product_type == "Taksitli KMH":
            kmh = (
                service.get_financial_product(product.linked_kmh_product_id)
                if product.linked_kmh_product_id else None
            )
            rows.extend([
                ("Bağlı KMH", kmh.product_name if kmh else "—"),
                ("KMH Limitini Bloke Eden Kalan Anapara", format_money(summary["remaining_principal_amount"])),
                ("Bugüne Kadar Açılan KMH Limiti", format_money(summary.get("opened_kmh_limit", 0))),
            ])
        elif product.product_type == "Taksitli Nakit Avans":
            card = (
                service.get_financial_product(product.linked_credit_card_product_id)
                if product.linked_credit_card_product_id else None
            )
            rows.extend([
                ("Bağlı Kredi Kartı", card.product_name if card else "—"),
                ("Bloke Edilen Nakit Avans", format_money(product.blocked_cash_advance_amount)),
                ("Kalan Nakit Avans Blokesi", format_money(product.remaining_blocked_cash_advance_amount)),
                ("Bugüne Kadar Açılan Nakit Avans", format_money(product.opened_cash_advance_limit)),
            ])
        elif product.product_type == "Taksitli Kart Harcaması":
            card = (
                service.get_financial_product(product.linked_credit_card_product_id)
                if product.linked_credit_card_product_id else None
            )
            rows = [
                ("Bağlı Banka", service.get_product_bank_display(product)),
                ("Bağlı Kredi Kartı", card.product_name if card else "—"),
                ("Harcama Adı", product.product_name),
                ("Harcama Türü", product.purchase_type or "—"),
                ("Ana Tutar", format_money(summary["principal_amount"])),
                ("Toplam Geri Ödeme", format_money(summary["total_repayment_amount"])),
                ("Toplam Faiz / Masraf", format_money(product.total_interest_fee)),
                ("Kalan Geri Ödeme", format_money(summary["remaining_repayment_amount"])),
                ("Toplam Taksit", str(summary["installment_count"])),
                ("Ödenen Taksit", str(summary["paid_installment_count"])),
                ("Kalan Taksit", str(summary["remaining_installments"])),
                ("İşlem Tarihi", format_date(product.disbursement_date)),
                ("İlk Taksit Tarihi", format_date(product.installment_date)),
                ("Vade Bitiş Tarihi", format_date(product.maturity_date)),
                ("Kategori", product.purchase_category or "—"),
                ("Durum", "Taslak" if not product.schedule_complete else ("Aktif" if product.is_active else "Pasif")),
            ]
        elif product.product_type == "Kredi":
            rows.insert(3, ("Kredi Türü", product.credit_type or "—"))
        _add_rows(summary_form, rows)
        tabs.addTab(summary_tab, "Ürün Özeti")
        if product.product_type == "Taksitli Nakit Avans":
            tabs.addTab(_build_cash_advance_plan_tab(service, product_id), "Taksit Planı")
        elif product.product_type == "Taksitli Kart Harcaması":
            tabs.addTab(_build_card_purchase_plan_tab(service, product_id), "Taksit Planı")
        else:
            tabs.addTab(_build_installment_plan_tab(service, product_id), "Taksit Planı")
        main_layout.addWidget(tabs)
    else:
        form = QFormLayout()
        wrapper = QWidget()
        wrapper.setLayout(form)
        form.setContentsMargins(20, 20, 20, 20)
        bank = service.get_product_bank_display(product)
        status = "Aktif" if product.is_active else "Pasif"

        if product.product_type == "KMH":
            overdraft = InstallmentOverdraftService()
            blocking = overdraft.blocking_principal_by_kmh().get(product.id, 0.0)
            avail = overdraft.kmh_available(product)
            rows = [
                ("Bağlı Banka", bank),
                ("Ürün Adı", product.product_name),
                ("KMH Limiti", format_money(product.limit_amount)),
                ("Normal Kullanılan", format_money(product.used_amount)),
                ("Taksitli KMH Blokesi", format_money(blocking)),
                ("Kullanılabilir KMH", format_money(avail)),
                ("Hesap Kesim Günü", format_day(product.statement_day)),
                ("Son Ödeme Günü", format_day(product.due_day)),
                ("Faiz Oranı", f"%{product.interest_rate:.2f}"),
                ("Durum", status),
            ]
        elif product.product_type == "Kredi Kartı":
            ca_svc = InstallmentCashAdvanceService()
            cp_svc = InstallmentCardPurchaseService()
            card_svc = CreditCardService()
            purchase_map = cp_svc.remaining_repayment_by_card()
            avail_avans = ca_svc.cash_advance_available(product)
            m = card_svc.get_card_metrics(product, purchase_map)
            tabs = QTabWidget()
            summary_tab = QWidget()
            summary_form = QFormLayout(summary_tab)
            summary_form.setContentsMargins(20, 20, 20, 20)
            _add_rows(summary_form, [
                ("Bağlı Banka", bank),
                ("Kart Adı", product.product_name),
                ("Kart Limiti", format_money(product.limit_amount)),
                ("Açık Ekstre Borcu", format_money(m["open_statement"])),
                ("Dönem İçi Harcama", format_money(m["period_spending"])),
                ("Taksit Borcu", format_money(m["installment_debt"])),
                ("Toplam Kart Yükü", format_money(m["total_load"])),
                ("Kullanılabilir Kart Limiti", format_money(m["available_limit"])),
                ("Nakit Avans Limiti", format_money(product.cash_advance_limit)),
                ("Nakit Avans Kullanılan", format_money(product.cash_advance_used)),
                ("Kullanılabilir Nakit Avans", format_money(avail_avans)),
                ("Ekstre Kesim Günü", format_day(product.statement_day)),
                ("Son Ödeme Günü", format_day(product.due_day)),
                ("Durum", status),
            ])
            tabs.addTab(summary_tab, "Özet")
            tabs.addTab(_build_card_transactions_tab(product_id), "Dönem İçi Harcamalar")
            tabs.addTab(_build_card_statements_tab(parent, product_id), "Ekstreler")
            tabs.addTab(
                _build_linked_card_purchases_tab(service, product_id),
                "Taksitli Harcamalar",
            )
            main_layout.addWidget(tabs)
            dlg = EntityDetailDialog(parent, title, container)
            dlg.exec_()
            return
        else:
            rows = [
                ("Banka/Kurum", bank),
                ("Ürün Adı", product.product_name),
                ("Limit", format_money(product.limit_amount)),
                ("Kullanılan", format_money(product.used_amount)),
                ("Borç", format_money(product.debt_amount)),
                ("Açıklama", product.description or "—"),
                ("Durum", status),
            ]
        _add_rows(form, rows)
        main_layout.addWidget(wrapper)

    dlg = EntityDetailDialog(parent, title, container)
    dlg.exec_()
