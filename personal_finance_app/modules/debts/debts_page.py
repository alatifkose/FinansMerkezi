"""Borçlar modülü."""

from PyQt5.QtWidgets import QComboBox, QInputDialog, QLabel

from models.debt import Debt, BORC_CINSLERI, BORC_DURUMLARI, BORC_TIPLERI
from services.debt_service import DebtService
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


class DebtsPage(ScrollablePage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.service = DebtService()
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        self.content_layout.addWidget(
            PageHeader("Borçlar", "Kişi ve kurum borçlarının takibi")
        )

        self.action_bar = ActionBar()
        self.action_bar.add_button("Borç Ekle", self._add, "primary")
        self.action_bar.add_button("Düzenle", self._edit)
        self.action_bar.add_button("Sil", self._delete, "danger")
        self.action_bar.add_button("Kısmi Ödeme", self._partial_pay)
        self.action_bar.add_button("Kapat", self._close, "success")

        self.filter_cins = QComboBox()
        self.filter_cins.addItem("Tüm Cinsler", "")
        for c in BORC_CINSLERI:
            self.filter_cins.addItem(c, c)
        self.filter_cins.currentIndexChanged.connect(self.refresh)
        self.action_bar.add_widget(QLabel("Cins:"))
        self.action_bar.add_widget(self.filter_cins)

        self.content_layout.addWidget(self.action_bar)

        self.table = create_table([
            "ID", "Tip", "Alacaklı/Borçlu", "Cins", "Ana Tutar",
            "Ödenen", "Kalan", "Başlangıç", "Vade", "Durum",
        ])
        self.content_layout.addWidget(self.table)

    def refresh(self) -> None:
        cins = self.filter_cins.currentData() or ""
        debts = self.service.get_all(borc_cinsi=cins)

        clear_table(self.table)
        for d in debts:
            unit = " TL" if d.borc_cinsi == "TL" else f" {d.borc_cinsi}"
            set_table_row(self.table, self.table.rowCount(), [
                d.id, d.borc_tipi, d.alacakli_borclu_adi, d.borc_cinsi,
                f"{d.ana_tutar:,.2f}{unit}".replace(",", "X").replace(".", ",").replace("X", "."),
                f"{d.odenen_tutar:,.2f}{unit}".replace(",", "X").replace(".", ",").replace("X", "."),
                f"{d.kalan_tutar:,.2f}{unit}".replace(",", "X").replace(".", ",").replace("X", "."),
                format_date(d.baslangic_tarihi), format_date(d.vade_tarihi), d.durum,
            ], status_col=9)

    def _debt_dialog(self, debt: Debt = None) -> Debt:
        dlg = FormDialog("Borç Düzenle" if debt else "Borç Ekle", self)
        dlg.add_combo("tip", "Borç Tipi", BORC_TIPLERI,
                      debt.borc_tipi if debt else BORC_TIPLERI[0])
        dlg.add_line("kisi", "Alacaklı/Borçlu Adı",
                     debt.alacakli_borclu_adi if debt else "")
        dlg.add_combo("cins", "Borç Cinsi", BORC_CINSLERI,
                      debt.borc_cinsi if debt else "TL")
        dlg.add_money("ana", "Ana Tutar", debt.ana_tutar if debt else 0)
        dlg.add_money("odenen", "Ödenen Tutar", debt.odenen_tutar if debt else 0)
        dlg.add_date("baslangic", "Başlangıç Tarihi",
                     debt.baslangic_tarihi if debt else today())
        dlg.add_date("vade", "Vade Tarihi", debt.vade_tarihi if debt else today())
        dlg.add_combo("durum", "Durum", BORC_DURUMLARI,
                      debt.durum if debt else "Açık")
        dlg.add_text("aciklama", "Açıklama", debt.aciklama if debt else "")
        dlg.add_text("not", "Not", debt.not_ if debt else "")

        if dlg.exec_():
            if not dlg.get_line("kisi"):
                show_error(self, "Hata", "Alacaklı/Borçlu adı zorunludur.")
                return None
            ana = validate_positive_amount(dlg.get_money("ana"))
            if ana is None:
                show_error(self, "Hata", "Geçerli bir ana tutar giriniz.")
                return None
            odenen = dlg.get_money("odenen")
            if odenen < 0:
                show_error(self, "Hata", "Ödenen tutar negatif olamaz.")
                return None
            kalan = max(0.0, float(ana) - odenen)
            return Debt(
                id=debt.id if debt else None,
                borc_tipi=dlg.get_combo("tip"),
                alacakli_borclu_adi=dlg.get_line("kisi"),
                borc_cinsi=dlg.get_combo("cins"),
                ana_tutar=float(ana),
                odenen_tutar=odenen,
                kalan_tutar=kalan,
                baslangic_tarihi=dlg.get_date("baslangic"),
                vade_tarihi=dlg.get_date("vade"),
                durum=dlg.get_combo("durum"),
                aciklama=dlg.get_text("aciklama"),
                not_=dlg.get_text("not"),
                created_at=debt.created_at if debt else None,
            )
        return None

    def _add(self) -> None:
        d = self._debt_dialog()
        if d:
            self.service.create(d)
            show_info(self, "Başarılı", "Borç eklendi.")
            self.refresh()

    def _edit(self) -> None:
        did = get_selected_row_id(self.table)
        if not did:
            show_error(self, "Uyarı", "Lütfen bir borç seçin.")
            return
        existing = self.service.get(did)
        d = self._debt_dialog(existing)
        if d:
            self.service.update(d)
            show_info(self, "Başarılı", "Borç güncellendi.")
            self.refresh()

    def _delete(self) -> None:
        did = get_selected_row_id(self.table)
        if not did:
            show_error(self, "Uyarı", "Lütfen bir borç seçin.")
            return
        if confirm_delete(self, "borç"):
            self.service.delete(did)
            show_info(self, "Başarılı", "Borç silindi.")
            self.refresh()

    def _partial_pay(self) -> None:
        did = get_selected_row_id(self.table)
        if not did:
            show_error(self, "Uyarı", "Lütfen bir borç seçin.")
            return
        amount, ok = QInputDialog.getDouble(
            self, "Kısmi Ödeme", "Ödeme tutarı:", 0, 0, 999999999, 2
        )
        if ok and amount > 0:
            self.service.record_partial_payment(did, amount)
            show_info(self, "Başarılı", "Kısmi ödeme kaydedildi.")
            self.refresh()

    def _close(self) -> None:
        did = get_selected_row_id(self.table)
        if not did:
            show_error(self, "Uyarı", "Lütfen bir borç seçin.")
            return
        self.service.close_debt(did)
        show_info(self, "Başarılı", "Borç kapatıldı.")
        self.refresh()
