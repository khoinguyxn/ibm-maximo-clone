from decimal import Decimal

import pytest

from app.common.money import format_money, validate_money


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        (Decimal("500000"), "500.000,00 ₫"),
        (Decimal("-50"), "-50,00 ₫"),
        (Decimal("0"), "0,00 ₫"),
        (Decimal("1000.5"), "1.000,50 ₫"),
        (Decimal("9999999999.99"), "9.999.999.999,99 ₫"),
    ],
)
def test_format_money_vi_vn(amount: Decimal, expected: str) -> None:
    assert format_money(amount) == expected


@pytest.mark.parametrize(
    "bad",
    [Decimal("-1"), Decimal("100.001"), Decimal("10000000000.00"), Decimal("NaN")],
)
def test_validate_money_rejects_negative_precision_and_overflow(bad: Decimal) -> None:
    with pytest.raises(ValueError):
        validate_money(bad)


def test_validate_money_accepts_zero_and_ceiling() -> None:
    assert validate_money(Decimal("0")) == Decimal("0")
    assert validate_money(Decimal("9999999999.99")) == Decimal("9999999999.99")
