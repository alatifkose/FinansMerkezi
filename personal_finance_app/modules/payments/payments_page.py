"""Ödeme Planı modülü."""

from PyQt5.QtWidgets import QComboBox, QHBoxLayout, QLabel, QTabWidget

from models.payment import Payment, ODEME_DURUMLARI, ODEME_KATEGORILERI, ODEME_TIPLERI
from modules.payments.template_dialogs import (
    format_generation_summary,
    generation_range_dialog,
    template_dialog,
)
from services.finance_service import FinanceService
from services.payment_service import PaymentService
from services.payment_template_service import PaymentTemplateService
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
from utils.date_utils import format_date, format_day, today
from utils.money_utils import format_money, validate_positive_amount


class PaymentsPage(ScrollablePage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = PaymentService()
        self.template_service = PaymentTemplateService()
        self.finance_service = FinanceService()
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.content_layout.addWidget(
            PageHeader("Ödeme Planı", "Vadesi gelen ve gelecek ödemelerin takibi")
        )

        self.tabs = QTabWidget()
        self.content_layout.addWidget(self.tabs)

        self.payments_tab = self._build_payments_tab()
        self.templates_tab = self._build_templates_tab()
        self.tabs.addTab(self.payments_tab, "Ödemeler")
        self.tabs.addTab(self.templates_tab, "Ödeme Şablonları")
        self.tabs.currentChanged.connect(self._on_tab_changed)

    def _build_payments_tab(self):
        from PyQt5.QtWidgets import QWidget, QVBoxLayout

        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)

        self.payment_action_bar = ActionBar()
        self.payment_action_bar.add_button("Ödeme Ekle", self._add, "primary")
        self.payment_action_bar.add_button("Düzenle", self._edit)
        self.payment_action_bar.add_button("Sil", self._delete, "danger")
        self.payment_action_bar.add_button("Ödendi", self._mark_paid, "success")
        self.payment_action_bar.add_button("Kısmi Ödendi", self._mark_partial)

        self.filter_durum = QComboBox()
        self.filter_durum.addItem("Tüm Durumlar", "")
        for d in ODEME_DURUMLARI:
            self.filter_durum.addItem(d, d)
        self.filter_durum.currentIndexChanged.connect(self.refresh_payments)
        self.payment_action_bar.add_widget(QLabel("Durum:"))
        self.payment_action_bar.add_widget(self.filter_durum)

        self.filter_kategori = QComboBox()
        self.filter_kategori.addItem("Tüm Kategoriler", "")
        for k in ODEME_KATEGORILERI:
            self.filter_kategori.addItem(k, k)
        self.filter_kategori.currentIndexChanged.connect(self.refresh_payments)
        self.payment_action_bar.add_widget(QLabel("Kategori:"))
        self.payment_action_bar.add_widget(self.filter_kategori)

        layout.addWidget(self.payment_action_bar)

        self.table = create_table([
            "ID", "Tarih", "Kurum", "Açıklama", "Kategori",
            "Tutar", "Kişi", "Durum", "Ödeme Tipi",
        ])
        layout.addWidget(self.table)
        return widget

    def _build_templates_tab(self):
        from PyQt5.QtWidgets import QWidget, QVBoxLayout

        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)

        self.template_action_bar = ActionBar()
        self.template_action_bar.add_button(
            "Şablon Ekle", self._add_template, "primary"
        )
        self.template_action_bar.add_button("Düzenle", self._edit_template)
        self.template_action_bar.add_button("Sil", self._delete_template, "danger")
        self.template_action_bar.add_button("Aktif/Pasif", self._toggle_template)
        self.template_action_bar.add_button(
            "Seçili Şablondan Ödeme Üret", self._generate_selected, "primary"
        )
        self.template_action_bar.add_button(
            "Tüm Aktif Şablonlardan Ödeme Üret", self._generate_all_active, "primary"
        )
        layout.addWidget(self.template_action_bar)

        self.template_table = create_table([
            "ID", "Şablon Adı", "Kurum", "Kategori", "Tutar", "Kişi",
            "Ödeme Günü", "Başlangıç", "Bitiş", "Durum",
        ])
        layout.addWidget(self.template_table)
        return widget

    def _on_tab_changed(self, index: int) -> None:
        if index == 0:
            self.refresh_payments()
        else:
            self.refresh_templates()

    def refresh(self) -> None:
        self.refresh_payments()
        self.refresh_templates()

    def refresh_payments(self) -> None:
        durum = self.filter_durum.currentData() or ""
        kategori = self.filter_kategori.currentData() or ""
        payments = self.service.get_all(durum=durum, kategori=kategori)

        clear_table(self.table)
        for p in payments:
            set_table_row(self.table, self.table.rowCount(), [
                p.id, format_date(p.tarih), p.kurum, p.aciklama,
                p.kategori, format_money(p.tutar), p.kisi, p.durum, p.odeme_tipi,
            ], status_col=7)

    def refresh_templates(self) -> None:
        templates = self.template_service.get_all()
        clear_table(self.template_table)
        for t in templates:
            set_table_row(
                self.template_table,
                self.template_table.rowCount(),
                [
                    t.id, t.template_name, t.institution, t.category,
                    format_money(t.amount), t.person, format_day(t.payment_day),
                    format_date(t.start_date), format_date(t.end_date),
                    "Aktif" if t.is_active else "Pasif",
                ],
                status_col=9,
                sort_values=[
                    t.id, t.template_name.lower(), t.institution.lower(),
                    t.category.lower(), t.amount, t.person.lower(),
                    t.payment_day, t.start_date.toordinal(), 
                    t.end_date.toordinal() if t.end_date else 0,
                    1 if t.is_active else 0,
                ],
            )

    def _payment_dialog(self, payment: Payment = None) -> Payment:
        dlg = FormDialog("Ödeme Düzenle" if payment else "Ödeme Ekle", self)
        if payment and payment.template_id:
            dlg.form.addRow(QLabel("Kaynak"), QLabel("Şablondan üretildi"))
        dlg.add_date("tarih", "Tarih", payment.tarih if payment else today())
        dlg.add_line("kurum", "Kurum", payment.kurum if payment else "")
        dlg.add_line("aciklama", "Açıklama", payment.aciklama if payment else "")
        dlg.add_combo("kategori", "Kategori", ODEME_KATEGORILERI,
                      payment.kategori if payment else "Diğer")
        dlg.add_money("tutar", "Tutar", payment.tutar if payment else 0)
        dlg.add_line("kisi", "Kişi", payment.kisi if payment else "")
        dlg.add_combo("durum", "Durum", ODEME_DURUMLARI,
                      payment.durum if payment else "Bekliyor")
        dlg.add_combo("tip", "Ödeme Tipi", ODEME_TIPLERI,
                      payment.odeme_tipi if payment else "Tek Seferlik")
        dlg.add_text("not", "Not", payment.not_ if payment else "")

        if dlg.exec_():
            if not dlg.get_line("kurum"):
                show_error(self, "Hata", "Kurum alanı zorunludur.")
                return None
            if not dlg.validate_dates(self, ("tarih", "Tarih")):
                return None
            amount = validate_positive_amount(dlg.get_money("tutar"))
            if amount is None:
                show_error(self, "Hata", "Geçerli bir tutar giriniz.")
                return None
            return Payment(
                id=payment.id if payment else None,
                tarih=dlg.get_date("tarih"),
                kurum=dlg.get_line("kurum"),
                aciklama=dlg.get_line("aciklama"),
                kategori=dlg.get_combo("kategori"),
                tutar=float(amount),
                kisi=dlg.get_line("kisi"),
                durum=dlg.get_combo("durum"),
                odeme_tipi=dlg.get_combo("tip"),
                related_financial_product_id=(
                    payment.related_financial_product_id if payment else None
                ),
                template_id=payment.template_id if payment else None,
                not_=dlg.get_text("not"),
                created_at=payment.created_at if payment else None,
            )
        return None

    def _add(self) -> None:
        p = self._payment_dialog()
        if p:
            self.service.create(p)
            show_info(self, "Başarılı", "Ödeme eklendi.")
            self.refresh_payments()

    def _edit(self) -> None:
        pid = get_selected_row_id(self.table)
        if not pid:
            show_error(self, "Uyarı", "Lütfen bir ödeme seçin.")
            return
        existing = self.service.get(pid)
        p = self._payment_dialog(existing)
        if p:
            self.service.update(p)
            show_info(self, "Başarılı", "Ödeme güncellendi.")
            self.refresh_payments()

    def _delete(self) -> None:
        pid = get_selected_row_id(self.table)
        if not pid:
            show_error(self, "Uyarı", "Lütfen bir ödeme seçin.")
            return
        if confirm_delete(self, "ödeme"):
            self.service.delete(pid)
            show_info(self, "Başarılı", "Ödeme silindi.")
            self.refresh_payments()

    def _mark_paid(self) -> None:
        pid = get_selected_row_id(self.table)
        if not pid:
            show_error(self, "Uyarı", "Lütfen bir ödeme seçin.")
            return
        self.service.mark_paid(pid)
        self.refresh_payments()

    def _mark_partial(self) -> None:
        pid = get_selected_row_id(self.table)
        if not pid:
            show_error(self, "Uyarı", "Lütfen bir ödeme seçin.")
            return
        self.service.mark_partial(pid)
        self.refresh_payments()

    def _add_template(self) -> None:
        template = template_dialog(self, self.finance_service)
        if template:
            self.template_service.create(template)
            show_info(self, "Başarılı", "Ödeme şablonu eklendi.")
            self.refresh_templates()

    def _edit_template(self) -> None:
        tid = get_selected_row_id(self.template_table)
        if not tid:
            show_error(self, "Uyarı", "Lütfen bir şablon seçin.")
            return
        existing = self.template_service.get(tid)
        template = template_dialog(self, self.finance_service, existing)
        if template:
            self.template_service.update(template)
            show_info(self, "Başarılı", "Ödeme şablonu güncellendi.")
            self.refresh_templates()

    def _delete_template(self) -> None:
        tid = get_selected_row_id(self.template_table)
        if not tid:
            show_error(self, "Uyarı", "Lütfen bir şablon seçin.")
            return
        if confirm_delete(self, "ödeme şablonu"):
            self.template_service.delete(tid)
            show_info(self, "Başarılı", "Ödeme şablonu silindi.")
            self.refresh_templates()

    def _toggle_template(self) -> None:
        tid = get_selected_row_id(self.template_table)
        if not tid:
            show_error(self, "Uyarı", "Lütfen bir şablon seçin.")
            return
        self.template_service.toggle_active(tid)
        self.refresh_templates()

    def _generate_selected(self) -> None:
        tid = get_selected_row_id(self.template_table)
        if not tid:
            show_error(self, "Uyarı", "Lütfen bir şablon seçin.")
            return
        date_range = generation_range_dialog(self)
        if not date_range:
            return
        start, end = date_range
        result = self.template_service.generate_for_template_id(tid, start, end)
        show_info(self, "Ödeme Üretimi", format_generation_summary(result))
        self.refresh_payments()

    def _generate_all_active(self) -> None:
        date_range = generation_range_dialog(self)
        if not date_range:
            return
        start, end = date_range
        result = self.template_service.generate_all_active(start, end)
        show_info(self, "Ödeme Üretimi", format_generation_summary(result))
        self.refresh_payments()
