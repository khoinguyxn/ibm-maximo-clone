from decimal import Decimal

_CENTS = Decimal("0.01")
_MAX_MONEY = Decimal("9999999999.99")


def validate_money(value: Decimal) -> Decimal:
    if not value.is_finite() or value < 0 or value > _MAX_MONEY or value != value.quantize(_CENTS):
        raise ValueError(
            f"money must be between 0 and {_MAX_MONEY} with at most two decimal places"
        )
    return value


def format_money(amount: Decimal) -> str:
    quantized = amount.quantize(_CENTS)
    sign = "-" if quantized < 0 else ""
    integer, fraction = f"{abs(quantized):,.2f}".split(".")
    return f"{sign}{integer.replace(',', '.')},{fraction} ₫"
