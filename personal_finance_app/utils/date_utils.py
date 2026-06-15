"""Tarih yardımcı fonksiyonları."""

from datetime import date, datetime, timedelta
from typing import Optional

DATE_FORMAT = "%d.%m.%Y"
DB_DATE_FORMAT = "%Y-%m-%d"


def today() -> date:
    return date.today()


def format_day(day: Optional[int]) -> str:
    if day is None:
        return ""
    return f"{day}. gün"


def date_for_day_in_month(year: int, month: int, day: int) -> date:
    """Ayın belirli günü için tarih; kısa aylarda son güne kısar."""
    import calendar

    max_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, max_day))


def format_date(d: Optional[date]) -> str:
    if d is None:
        return ""
    if isinstance(d, datetime):
        d = d.date()
    return d.strftime(DATE_FORMAT)


def parse_date(value: str) -> Optional[date]:
    if not value or not value.strip():
        return None
    value = value.strip()
    for fmt in (DATE_FORMAT, DB_DATE_FORMAT, "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def to_db_date(d: Optional[date]) -> Optional[str]:
    if d is None:
        return None
    return d.strftime(DB_DATE_FORMAT)


def from_db_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return datetime.strptime(value, DB_DATE_FORMAT).date()
    except ValueError:
        return parse_date(value)


def month_start(d: Optional[date] = None) -> date:
    d = d or today()
    return date(d.year, d.month, 1)


def month_end(d: Optional[date] = None) -> date:
    d = d or today()
    if d.month == 12:
        return date(d.year, 12, 31)
    next_month = date(d.year, d.month + 1, 1)
    return next_month - timedelta(days=1)


def days_from_today(days: int) -> date:
    return today() + timedelta(days=days)


def is_in_current_month(d: date) -> bool:
    t = today()
    return d.year == t.year and d.month == t.month


def add_months(d: date, months: int) -> date:
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    return date_for_day_in_month(year, month, d.day)


def months_in_range(start: date, end: date):
    """[start, end] aralığındaki her ay için (yıl, ay) üretir."""
    if start > end:
        return
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        yield year, month
        month += 1
        if month > 12:
            month = 1
            year += 1


def compute_statement_due_date(statement_date: date, due_day: Optional[int]) -> date:
    """Ekstre tarihine göre son ödeme tarihini hesaplar."""
    if not due_day:
        return statement_date
    if due_day >= statement_date.day:
        return date_for_day_in_month(
            statement_date.year, statement_date.month, due_day
        )
    next_month = add_months(date(statement_date.year, statement_date.month, 1), 1)
    return date_for_day_in_month(next_month.year, next_month.month, due_day)


def card_installment_payment_date(
    installment_date: date, due_day: Optional[int]
) -> date:
    """Taksit dönemine göre kart son ödeme gününde ödeme tarihi."""
    if due_day is None:
        return installment_date
    return date_for_day_in_month(
        installment_date.year, installment_date.month, due_day
    )


def is_overdue(d: date) -> bool:
    return d < today()
