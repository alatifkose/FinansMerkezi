"""Para formatlama ve doğrulama yardımcıları."""

import re
from decimal import Decimal, InvalidOperation
from typing import Optional, Union

Number = Union[int, float, Decimal, str, None]


def parse_amount(value: Number) -> Optional[Decimal]:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("TL", "").replace("₺", "").strip()
    text = text.replace(".", "").replace(",", ".")
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def validate_positive_amount(value: Number, allow_zero: bool = False) -> Optional[Decimal]:
    amount = parse_amount(value)
    if amount is None:
        return None
    if allow_zero:
        if amount < 0:
            return None
    elif amount <= 0:
        return None
    return amount


def format_money(value: Number, currency: str = "TL") -> str:
    amount = parse_amount(value)
    if amount is None:
        return f"0,00 {currency}"
    negative = amount < 0
    amount = abs(amount)
    quantized = amount.quantize(Decimal("0.01"))
    parts = f"{quantized:.2f}".split(".")
    integer_part = parts[0]
    decimal_part = parts[1]
    formatted_int = _format_thousands(integer_part)
    result = f"{formatted_int},{decimal_part} {currency}"
    if negative:
        result = f"-{result}"
    return result


def _format_thousands(integer_str: str) -> str:
    if len(integer_str) <= 3:
        return integer_str
    groups = []
    while integer_str:
        groups.insert(0, integer_str[-3:])
        integer_str = integer_str[:-3]
    return ".".join(groups)


def format_money_plain(value: Number) -> str:
    return format_money(value).replace(" TL", "")
