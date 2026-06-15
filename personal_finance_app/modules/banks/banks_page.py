"""Bankalar / Hesaplar modülü."""

from PyQt5.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from models.bank_account import BANK_ACCOUNT_TYPES
from models.financial_product import PRODUCT_TYPES
from models.financial_product import merge_simple_product_update
from modules.banks.bank_dialogs import (
    bank_account_dialog,
    financial_product_dialog,
    pick_and_create_product,
)
from modules.banks.card_transaction_dialog import card_transaction_dialog
from modules.banks.entity_detail_dialog import show_bank_detail, show_product_detail
from modules.banks.statement_cut_dialog import statement_cut_dialog
from modules.banks.product_table_views import (
    PRODUCT_SUB_TABS,
    PRODUCT_TABLE_HEADERS,
    ProductTableFiller,
    _type_for_tab,
)
from services.credit_service import CreditService
from services.credit_card_service import CreditCardService
from services.installment_cash_advance_service import InstallmentCashAdvanceService
from services.installment_card_purchase_service import InstallmentCardPurchaseService
from services.installment_overdraft_service import InstallmentOverdraftService
from services.finance_service import FinanceService
from ui.widgets import (
    ActionBar,
    PageHeader,
    ScrollablePage,
    SummaryCard,
    clear_table,
    confirm_delete,
    create_table,
    get_selected_row_id,
    set_table_row,
    show_error,
    show_info,
)
from utils.money_utils import format_money
from utils.save_errors import report_save_error


PRODUCT_ADD_BUTTON_LABELS = {
    "Tümü": "Finansal Ürün Ekle",
    "KMH": "KMH Ekle",
    "Kredi Kartları": "Kredi Kartı Ekle",
    "Taksitli Kart Harcamaları": "Taksitli Kart Harcaması Ekle",
    "Taksitli KMH": "Taksitli KMH Ekle",
    "Taksitli Nakit Avans": "Taksitli Nakit Avans Ekle",
    "Krediler": "Kredi Ekle",
    "Diğer": "Diğer Ürün Ekle",
}


class BanksPage(ScrollablePage):
    SUMMARY_CARD_DEFS = [
        ("nakit", "Toplam Nakit", "card-value"),
        ("kmh_limit", "Toplam KMH Limiti", "card-value"),
        ("kmh_avail", "Kullanılabilir KMH", "card-value"),
        ("kart_limit", "Toplam Kart Limiti", "card-value"),
        ("kart_avail", "Kullanılabilir Kart Limiti", "card-value"),
        ("avans_limit", "Toplam Nakit Avans Limiti", "card-value"),
        ("avans_avail", "Kullanılabilir Nakit Avans", "card-value"),
        ("likidite", "Toplam Likidite", "card-value-accent"),
        ("kmh_borc", "Toplam KMH Borcu", "card-value-danger"),
        ("kart_borc", "Toplam Kredi Kartı Borcu", "card-value-danger"),
        ("kredi_borc", "Toplam Kredi Borcu", "card-value-danger"),
        ("banka_borc", "Bankalara Toplam Borç", "card-value-danger"),
    ]

    BANK_HEADERS = [
        "ID", "Banka", "Hesap Tipi", "Hesap Adı", "Para Birimi",
        "Nakit Bakiye", "Durum",
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = FinanceService()
        self.overdraft_service = InstallmentOverdraftService()
        self.table_filler = ProductTableFiller(self.service, self.overdraft_service)
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.content_layout.addWidget(
            PageHeader(
                "Bankalar / Hesaplar",
                "Banka hesapları ve finansal ürünler ayrı takip edilir",
            )
        )

        totals_layout = QGridLayout()
        totals_layout.setSpacing(10)
        self.total_cards = {}
        for idx, (key, title, style) in enumerate(self.SUMMARY_CARD_DEFS):
            card = SummaryCard(title, value_class=style)
            self.total_cards[key] = card
            totals_layout.addWidget(card, idx // 4, idx % 4)
        self.content_layout.addLayout(totals_layout)

        self._build_filter_widgets()

        self.tabs = QTabWidget()

        self.bank_tab_container = QWidget()
        self.bank_layout = QVBoxLayout(self.bank_tab_container)
        self.bank_layout.setContentsMargins(0, 0, 0, 0)
        self.bank_layout.setSpacing(4)
        self.bank_action_bar = ActionBar()
        self.bank_action_bar.add_button("Banka Ekle", self._add_bank, "primary")
        self.bank_action_bar.add_button("Düzenle", self._edit_selected)
        self.bank_action_bar.add_button("Detay", self._show_bank_detail)
        self.bank_action_bar.add_button("Sil", self._delete_selected, "danger")
        self.bank_action_bar.add_button("Aktif/Pasif", self._toggle_selected)
        self.bank_action_bar.layout.setContentsMargins(0, 0, 0, 4)
        self.bank_layout.addWidget(self.bank_action_bar)
        self.bank_table = create_table(self.BANK_HEADERS, sortable=True)
        self.bank_layout.addWidget(self.bank_table)
        self.tabs.addTab(self.bank_tab_container, "Banka Hesapları")

        self.product_tab_container = QWidget()
        self.product_layout = QVBoxLayout(self.product_tab_container)
        self.product_layout.setContentsMargins(0, 0, 0, 0)
        self.product_layout.setSpacing(4)
        self.product_action_bar = ActionBar()
        self.product_add_btn = self.product_action_bar.add_button(
            PRODUCT_ADD_BUTTON_LABELS["Tümü"], self._add_product_contextual, "primary"
        )
        self.product_spend_btn = self.product_action_bar.add_button(
            "Harcama Ekle", self._add_card_transaction
        )
        self.product_cut_btn = self.product_action_bar.add_button(
            "Ekstre Kes", self._cut_card_statement
        )
        self.product_spend_btn.setVisible(False)
        self.product_cut_btn.setVisible(False)
        self.product_action_bar.add_button("Düzenle", self._edit_selected)
        self.product_action_bar.add_button("Detay", self._show_detail)
        self.product_action_bar.add_button("Sil", self._delete_selected, "danger")
        self.product_action_bar.add_button("Aktif/Pasif", self._toggle_selected)
        self.product_action_bar.layout.setContentsMargins(0, 0, 0, 4)
        self.product_layout.addWidget(self.product_action_bar)
        self.product_sub_tabs = QTabWidget()
        self.product_tables = {}
        for label, _ptype in PRODUCT_SUB_TABS:
            table = create_table(PRODUCT_TABLE_HEADERS[label], sortable=True)
            self.product_tables[label] = table
            self.product_sub_tabs.addTab(table, label)
        self.product_sub_tabs.currentChanged.connect(self._on_product_sub_tab_changed)
        self.product_layout.addWidget(self.product_sub_tabs)
        self.tabs.addTab(self.product_tab_container, "Finansal Ürünler")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.content_layout.addWidget(self.tabs)
        self._attach_filters_to_active_tab()
        self._on_tab_changed(0)

    def _build_filter_widgets(self) -> None:
        self.filter_widget = QWidget()
        filter_layout = QHBoxLayout(self.filter_widget)
        filter_layout.setContentsMargins(0, 0, 0, 0)
        filter_layout.setSpacing(8)

        self.filter_bank_search = QLineEdit()
        self.filter_bank_search.setPlaceholderText("Banka ara...")
        self.filter_bank_search.setClearButtonEnabled(True)
        self.filter_bank_search.textChanged.connect(self._refresh_current_table)
        self.lbl_bank_search = QLabel("Banka Ara:")
        filter_layout.addWidget(self.lbl_bank_search)
        filter_layout.addWidget(self.filter_bank_search)

        self.filter_bank_combo = QComboBox()
        self.filter_bank_combo.currentIndexChanged.connect(self._refresh_current_table)
        self.lbl_bank_filter = QLabel("Banka Filtresi:")
        filter_layout.addWidget(self.lbl_bank_filter)
        filter_layout.addWidget(self.filter_bank_combo)

        self.filter_account_type = QComboBox()
        self.filter_account_type.addItem("Tümü", "")
        for t in BANK_ACCOUNT_TYPES:
            self.filter_account_type.addItem(t, t)
        self.filter_account_type.currentIndexChanged.connect(self._refresh_current_table)
        self.lbl_account_type = QLabel("Hesap Tipi:")
        filter_layout.addWidget(self.lbl_account_type)
        filter_layout.addWidget(self.filter_account_type)

        self.filter_product_type = QComboBox()
        self.filter_product_type.addItem("Tümü", "")
        for t in PRODUCT_TYPES:
            self.filter_product_type.addItem(t, t)
        self.filter_product_type.currentIndexChanged.connect(self._refresh_current_table)
        self.lbl_product_type = QLabel("Ürün Tipi:")
        filter_layout.addWidget(self.lbl_product_type)
        filter_layout.addWidget(self.filter_product_type)

        self.filter_active = QComboBox()
        self.filter_active.addItem("Tümü", "")
        self.filter_active.addItem("Aktif", "Aktif")
        self.filter_active.addItem("Pasif", "Pasif")
        self.filter_active.currentIndexChanged.connect(self._refresh_current_table)
        self.lbl_active = QLabel("Aktif/Pasif:")
        filter_layout.addWidget(self.lbl_active)
        filter_layout.addWidget(self.filter_active)
        filter_layout.addStretch()

    def _attach_filters_to_active_tab(self) -> None:
        parent = self.filter_widget.parentWidget()
        if parent and parent.layout():
            parent.layout().removeWidget(self.filter_widget)

        target_layout = (
            self.bank_layout if self.tabs.currentIndex() == 0 else self.product_layout
        )
        target_layout.insertWidget(1, self.filter_widget)

    def _on_tab_changed(self, index: int) -> None:
        self._attach_filters_to_active_tab()
        if index == 1:
            self._update_product_add_button()
        self._update_filter_visibility()
        self._refresh_current_table()

    def _on_product_sub_tab_changed(self, _index: int) -> None:
        self._update_filter_visibility()
        self._update_product_add_button()
        self._refresh_product_tables()

    def _update_product_add_button(self) -> None:
        label = self.product_sub_tabs.tabText(self.product_sub_tabs.currentIndex())
        self.product_add_btn.setText(PRODUCT_ADD_BUTTON_LABELS.get(label, "Finansal Ürün Ekle"))
        is_cards = label == "Kredi Kartları"
        self.product_spend_btn.setVisible(is_cards)
        self.product_cut_btn.setVisible(is_cards)

    def _update_filter_visibility(self) -> None:
        is_bank_tab = self.tabs.currentIndex() == 0
        is_products_all = (
            not is_bank_tab and self.product_sub_tabs.currentIndex() == 0
        )

        for widget in (
            self.lbl_bank_search,
            self.filter_bank_search,
            self.lbl_bank_filter,
            self.filter_bank_combo,
            self.lbl_active,
            self.filter_active,
        ):
            widget.setVisible(True)

        self.lbl_account_type.setVisible(is_bank_tab)
        self.filter_account_type.setVisible(is_bank_tab)

        self.lbl_product_type.setVisible(is_products_all)
        self.filter_product_type.setVisible(is_products_all)

    def _filter_params(self) -> dict:
        return {
            "banka_ara": self.filter_bank_search.text().strip(),
            "banka_filtre": self.filter_bank_combo.currentData() or "",
            "aktif_filter": self.filter_active.currentData() or "",
        }

    def refresh(self) -> None:
        self._reload_bank_filter_combo()
        self._refresh_summary_cards()
        self._refresh_current_table()

    def _reload_bank_filter_combo(self) -> None:
        current = self.filter_bank_combo.currentData()
        self.filter_bank_combo.blockSignals(True)
        self.filter_bank_combo.clear()
        self.filter_bank_combo.addItem("Tümü", "")
        for bank in self.service.get_bank_names():
            self.filter_bank_combo.addItem(bank, bank)
        if current:
            idx = self.filter_bank_combo.findData(current)
            if idx >= 0:
                self.filter_bank_combo.setCurrentIndex(idx)
        self.filter_bank_combo.blockSignals(False)

    def _refresh_current_table(self) -> None:
        if self.tabs.currentIndex() == 0:
            self._refresh_bank_table()
        else:
            self._refresh_product_tables()

    def _get_current_product_table(self):
        return self.product_sub_tabs.currentWidget()

    def _products_for_sub_tab(self, label: str, products: list) -> list:
        if label == "Tümü":
            type_filter = self.filter_product_type.currentData() or ""
            if type_filter:
                return [p for p in products if p.product_type == type_filter]
            return products
        ptype = _type_for_tab(label)
        return [p for p in products if p.product_type == ptype]

    def _refresh_product_tables(self) -> None:
        params = self._filter_params()
        products = self.service.get_all_financial_products(urun_tipi="", **params)
        blocking_map = self.overdraft_service.blocking_principal_by_kmh()

        for label, table in self.product_tables.items():
            clear_table(table)
            tab_products = self._products_for_sub_tab(label, products)
            self.table_filler.populate(label, table, tab_products, blocking_map)
            table.resizeColumnsToContents()

    def _refresh_bank_table(self) -> None:
        params = self._filter_params()
        accounts = self.service.get_all_bank_accounts(
            hesap_tipi=self.filter_account_type.currentData() or "",
            **params,
        )
        clear_table(self.bank_table)
        for acc in accounts:
            set_table_row(
                self.bank_table,
                self.bank_table.rowCount(),
                [
                    acc.id, acc.bank_name, acc.account_type, acc.account_name,
                    acc.currency, format_money(acc.cash_balance),
                    "Aktif" if acc.is_active else "Pasif",
                ],
                status_col=6,
                sort_values=[
                    acc.id, acc.bank_name.lower(), acc.account_type.lower(),
                    acc.account_name.lower(), acc.currency.lower(),
                    acc.cash_balance, 1 if acc.is_active else 0,
                ],
            )

    def _refresh_summary_cards(self) -> None:
        totals = self.service.get_account_totals(aktif_only=True)
        mapping = {
            "nakit": ("nakit_bakiye", "card-value"),
            "kmh_limit": ("kmh_limiti", "card-value"),
            "kmh_avail": ("kullanilabilir_kmh", "card-value"),
            "kart_limit": ("kredi_karti_limiti", "card-value"),
            "kart_avail": ("kullanilabilir_kart_limiti", "card-value"),
            "avans_limit": ("nakit_avans_limiti", "card-value"),
            "avans_avail": ("kullanilabilir_nakit_avans", "card-value"),
            "likidite": ("toplam_likidite", "card-value-accent"),
            "kmh_borc": ("kmh_kullanilan", "card-value-danger"),
            "kart_borc": ("kredi_karti_borcu", "card-value-danger"),
            "kredi_borc": ("kredi_kalan_borc", "card-value-danger"),
            "banka_borc": ("bankalara_toplam_borc", "card-value-danger"),
        }
        for key, (field, style) in mapping.items():
            self.total_cards[key].set_value(format_money(totals[field]), style)

    def _is_bank_tab(self) -> bool:
        return self.tabs.currentIndex() == 0

    def _add_bank(self) -> None:
        try:
            acc = bank_account_dialog(self, self.service)
            if acc:
                self.service.create_bank_account(acc)
                self.refresh()
        except Exception as exc:
            report_save_error(self, exc, "Banka Kayıt Hatası")

    def _add_product_contextual(self) -> None:
        try:
            label = self.product_sub_tabs.tabText(self.product_sub_tabs.currentIndex())
            if label == "Tümü":
                result = pick_and_create_product(self, self.service)
            else:
                result = financial_product_dialog(
                    self, self.service, _type_for_tab(label)
                )
            if result == "saved":
                self.refresh()
            elif result:
                initial_stmt = getattr(result, "_initial_statement_amount", 0.0)
                pid = self.service.create_financial_product(result)
                if result.product_type == "Kredi Kartı" and initial_stmt > 0:
                    CreditCardService().create_initial_statement(
                        pid, initial_stmt, result.due_day
                    )
                self.refresh()
        except Exception as exc:
            report_save_error(self, exc, "Finansal Ürün Kayıt Hatası")

    def _add_card_transaction(self) -> None:
        table = self._get_current_product_table()
        pid = get_selected_row_id(table)
        if not pid:
            show_error(self, "Uyarı", "Lütfen bir kredi kartı seçin.")
            return
        try:
            if card_transaction_dialog(self, pid, self.service):
                self.refresh()
        except Exception as exc:
            report_save_error(self, exc, "Harcama Kayıt Hatası")

    def _cut_card_statement(self) -> None:
        table = self._get_current_product_table()
        pid = get_selected_row_id(table)
        if not pid:
            show_error(self, "Uyarı", "Lütfen bir kredi kartı seçin.")
            return
        try:
            if statement_cut_dialog(self, pid, self.service):
                self.refresh()
        except Exception as exc:
            report_save_error(self, exc, "Ekstre Kes Hatası")

    def _show_bank_detail(self) -> None:
        acc_id = get_selected_row_id(self.bank_table)
        if not acc_id:
            show_error(self, "Uyarı", "Lütfen bir banka hesabı seçin.")
            return
        show_bank_detail(self, self.service, acc_id)

    def _show_detail(self) -> None:
        table = self._get_current_product_table()
        pid = get_selected_row_id(table)
        if not pid:
            show_error(self, "Uyarı", "Lütfen bir finansal ürün seçin.")
            return
        show_product_detail(self, self.service, pid)

    def _edit_selected(self) -> None:
        try:
            if self._is_bank_tab():
                acc_id = get_selected_row_id(self.bank_table)
                if not acc_id:
                    show_error(self, "Uyarı", "Lütfen bir banka hesabı seçin.")
                    return
                existing = self.service.get_bank_account(acc_id)
                if not existing:
                    show_error(self, "Hata", "Banka hesabı bulunamadı.")
                    return
                acc = bank_account_dialog(self, self.service, existing)
                if acc:
                    self.service.update_bank_account(acc)
                    self.refresh()
            else:
                table = self._get_current_product_table()
                pid = get_selected_row_id(table)
                if not pid:
                    show_error(self, "Uyarı", "Lütfen bir finansal ürün seçin.")
                    return
                existing = self.service.get_financial_product(pid)
                if not existing:
                    show_error(self, "Hata", "Finansal ürün bulunamadı.")
                    return
                result = financial_product_dialog(
                    self, self.service, existing.product_type, existing
                )
                if result == "saved":
                    self.refresh()
                elif result:
                    merged = merge_simple_product_update(existing, result)
                    self.service.update_financial_product(merged)
                    self.refresh()
        except Exception as exc:
            report_save_error(self, exc, "Kayıt Hatası")

    def _delete_selected(self) -> None:
        try:
            if self._is_bank_tab():
                acc_id = get_selected_row_id(self.bank_table)
                if not acc_id:
                    show_error(self, "Uyarı", "Lütfen bir banka hesabı seçin.")
                    return
                if confirm_delete(self, "banka hesabı"):
                    self.service.delete_bank_account(acc_id)
                    show_info(self, "Başarılı", "Banka hesabı silindi.")
                    self.refresh()
            else:
                table = self._get_current_product_table()
                pid = get_selected_row_id(table)
                if not pid:
                    show_error(self, "Uyarı", "Lütfen bir finansal ürün seçin.")
                    return
                if confirm_delete(self, "finansal ürün"):
                    existing = self.service.get_financial_product(pid)
                    if existing and existing.is_installment_product:
                        if existing.product_type == "Taksitli KMH":
                            svc = InstallmentOverdraftService()
                        elif existing.product_type == "Taksitli Nakit Avans":
                            svc = InstallmentCashAdvanceService()
                        elif existing.product_type == "Taksitli Kart Harcaması":
                            svc = InstallmentCardPurchaseService()
                        else:
                            svc = CreditService()
                        ok, msg = svc.can_delete(pid)
                        if not ok:
                            show_error(self, "Silinemez", msg)
                            return
                        svc.delete_draft(pid)
                    else:
                        self.service.delete_financial_product(pid)
                    show_info(self, "Başarılı", "Finansal ürün silindi.")
                    self.refresh()
        except Exception as exc:
            report_save_error(self, exc, "Silme Hatası")

    def _toggle_selected(self) -> None:
        try:
            if self._is_bank_tab():
                acc_id = get_selected_row_id(self.bank_table)
                if not acc_id:
                    show_error(self, "Uyarı", "Lütfen bir banka hesabı seçin.")
                    return
                self.service.toggle_bank_account_active(acc_id)
                self.refresh()
            else:
                table = self._get_current_product_table()
                pid = get_selected_row_id(table)
                if not pid:
                    show_error(self, "Uyarı", "Lütfen bir finansal ürün seçin.")
                    return
                self.service.toggle_financial_product_active(pid)
                self.refresh()
        except Exception as exc:
            report_save_error(self, exc, "Durum Güncelleme Hatası")
