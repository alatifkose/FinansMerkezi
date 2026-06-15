"""Decimal tabanlı para hesapları."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable, Optional, Union

TWO_PLACES = Decimal("0.01")
TOLERANCE = Decimal("0.02")

Number = Union[int, float, Decimal, str, None]


def to_decimal(value: Number) -> Decimal:
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def money(value: Number) -> Decimal:
    return to_decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def money_sum(values: Iterable[Number]) -> Decimal:
    total = Decimal("0")
    for v in values:
        total += money(v)
    return money(total)


def to_float(value: Decimal) -> float:
    return float(money(value))


def amounts_equal(a: Number, b: Number, tolerance: Decimal = TOLERANCE) -> bool:
    return abs(money(a) - money(b)) <= tolerance


def is_zero(value: Number, tolerance: Decimal = TOLERANCE) -> bool:
    return abs(money(value)) <= tolerance
