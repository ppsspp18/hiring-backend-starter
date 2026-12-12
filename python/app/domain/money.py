import re

from app.domain.errors import DomainError

MAX_PAISE = 2**63 - 1

_MONEY_RE = re.compile(r"^(\d+)\.(\d{2})$")


def parse_money(value: object) -> int:
    if not isinstance(value, str):
        raise ValueError("money must be a string")
    match = _MONEY_RE.fullmatch(value)
    if match is None:
        raise ValueError("money must have exactly two decimals")
    paise = int(match.group(1)) * 100 + int(match.group(2))
    if paise > MAX_PAISE:
        raise ValueError("money out of range")
    return paise


def format_money(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    absolute = abs(paise)
    return f"{sign}{absolute // 100}.{absolute % 100:02d}"


def average_price_paise(spent: int, filled_qty: int) -> int:
    if filled_qty == 0:
        return 0
    # Round half up using integers only; the average is display data, not a balance.
    return (2 * spent + filled_qty) // (2 * filled_qty)


def checked_amount(qty: int, price: int) -> int:
    amount = qty * price
    if amount > MAX_PAISE:
        raise DomainError("amount out of range")
    return amount
