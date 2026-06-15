"""Ödeme şablonu servisi."""

from dataclasses import dataclass
from datetime import date
from typing import List, Optional, Tuple

from database.db import Database, get_db
from models.payment import Payment
from models.payment_template import PaymentTemplate
from services.payment_service import PaymentService
from utils.date_utils import (
    date_for_day_in_month,
    is_overdue,
    months_in_range,
    to_db_date,
)


@dataclass
class GenerationResult:
    created: int = 0
    skipped: int = 0
    templates_processed: int = 0


_TEMPLATE_FIELDS = (
    "template_name", "institution", "description", "category", "amount",
    "person", "recurrence_type", "payment_day", "start_date", "end_date",
    "related_financial_product_id", "note", "is_active", "created_at", "updated_at",
)


class PaymentTemplateService:
    def __init__(self, db: Optional[Database] = None):
        self.db = db or get_db()
        self.payment_service = PaymentService(self.db)

    def get_all(self, aktif_only: bool = False) -> List[PaymentTemplate]:
        sql = "SELECT * FROM payment_templates WHERE 1=1"
        params: list = []
        if aktif_only:
            sql += " AND is_active = 1"
        sql += " ORDER BY template_name"
        return [PaymentTemplate.from_row(r) for r in self.db.fetchall(sql, tuple(params))]

    def get(self, template_id: int) -> Optional[PaymentTemplate]:
        row = self.db.fetchone(
            "SELECT * FROM payment_templates WHERE id = ?", (template_id,)
        )
        return PaymentTemplate.from_row(row) if row else None

    def create(self, template: PaymentTemplate) -> int:
        data = template.to_dict()
        placeholders = ", ".join(["?"] * len(_TEMPLATE_FIELDS))
        fields = ", ".join(_TEMPLATE_FIELDS)
        self.db.execute(
            f"INSERT INTO payment_templates ({fields}) VALUES ({placeholders})",
            tuple(data[f] for f in _TEMPLATE_FIELDS),
        )
        self.db.commit()
        return self.db.last_insert_id()

    def update(self, template: PaymentTemplate) -> None:
        data = template.to_dict()
        sets = ", ".join(f"{f}=?" for f in _TEMPLATE_FIELDS if f != "created_at")
        values = [data[f] for f in _TEMPLATE_FIELDS if f != "created_at"]
        values.append(template.id)
        self.db.execute(
            f"UPDATE payment_templates SET {sets} WHERE id=?",
            tuple(values),
        )
        self.db.commit()

    def delete(self, template_id: int) -> None:
        self.db.execute(
            "DELETE FROM payment_templates WHERE id = ?", (template_id,)
        )
        self.db.commit()

    def toggle_active(self, template_id: int) -> None:
        self.db.execute(
            """UPDATE payment_templates
               SET is_active = CASE is_active WHEN 1 THEN 0 ELSE 1 END,
                   updated_at = datetime('now')
               WHERE id = ?""",
            (template_id,),
        )
        self.db.commit()

    def payment_exists(self, template_id: int, pay_date: date) -> bool:
        row = self.db.fetchone(
            "SELECT id FROM payments WHERE template_id = ? AND tarih = ?",
            (template_id, to_db_date(pay_date)),
        )
        return row is not None

    def _dates_for_template(
        self, template: PaymentTemplate, range_start: date, range_end: date
    ) -> List[date]:
        if template.recurrence_type != "Aylık":
            return []

        effective_start = max(range_start, template.start_date)
        effective_end = range_end
        if template.end_date:
            effective_end = min(effective_end, template.end_date)

        if effective_start > effective_end:
            return []

        dates: List[date] = []
        for year, month in months_in_range(effective_start, effective_end):
            pay_date = date_for_day_in_month(year, month, template.payment_day)
            if pay_date < effective_start or pay_date > effective_end:
                continue
            if pay_date < template.start_date:
                continue
            if template.end_date and pay_date > template.end_date:
                continue
            dates.append(pay_date)
        return dates

    def generate_from_template(
        self,
        template: PaymentTemplate,
        range_start: date,
        range_end: date,
    ) -> Tuple[int, int]:
        created = 0
        skipped = 0

        for pay_date in self._dates_for_template(template, range_start, range_end):
            if self.payment_exists(template.id, pay_date):
                skipped += 1
                continue

            durum = "Gecikti" if is_overdue(pay_date) else "Bekliyor"
            payment = Payment(
                tarih=pay_date,
                kurum=template.institution,
                aciklama=template.description,
                kategori=template.category,
                tutar=template.amount,
                kisi=template.person,
                durum=durum,
                odeme_tipi="Aylık Tekrarlayan",
                related_financial_product_id=template.related_financial_product_id,
                template_id=template.id,
                not_=template.note,
            )
            self.payment_service.create(payment)
            created += 1

        return created, skipped

    def generate_for_template_id(
        self,
        template_id: int,
        range_start: date,
        range_end: date,
    ) -> GenerationResult:
        template = self.get(template_id)
        if not template:
            return GenerationResult()
        created, skipped = self.generate_from_template(
            template, range_start, range_end
        )
        return GenerationResult(
            created=created,
            skipped=skipped,
            templates_processed=1,
        )

    def generate_all_active(
        self,
        range_start: date,
        range_end: date,
    ) -> GenerationResult:
        result = GenerationResult()
        for template in self.get_all(aktif_only=True):
            created, skipped = self.generate_from_template(
                template, range_start, range_end
            )
            result.created += created
            result.skipped += skipped
            result.templates_processed += 1
        return result
