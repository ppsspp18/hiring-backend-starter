import pytest
from app.domain.errors import DomainError
from app.domain.money import (
    MAX_PAISE,
    average_price_paise,
    checked_amount,
    format_money,
    parse_money,
)


@pytest.mark.parametrize(
    ("text", "paise"),
    [
        ("0.00", 0),
        ("1.05", 105),
        ("1995.35", 199535),
        ("00010.00", 1000),
    ],
)
def test_parse_money(text: str, paise: int) -> None:
    assert parse_money(text) == paise
    assert format_money(paise) == f"{paise // 100}.{paise % 100:02d}"


@pytest.mark.parametrize(
    "value",
    ["1", "1.2", "1.234", "1.2.3", "", " 1.00", "1.00 ", "-1.00", "1,00", "abc", 1.0, 100, None],
)
def test_parse_money_rejects_non_canonical_values(value: object) -> None:
    with pytest.raises(ValueError):
        parse_money(value)


def test_format_money_keeps_paisa_precision() -> None:
    assert format_money(997675) == "9976.75"
    assert format_money(5) == "0.05"


def test_average_price_rounds_half_up_without_floats() -> None:
    assert average_price_paise(0, 0) == 0
    assert average_price_paise(3992675, 20) == 199634
    assert average_price_paise(2995000, 15) == 199667


def test_checked_amount_rejects_bigint_overflow() -> None:
    assert checked_amount(2, 3) == 6
    with pytest.raises(DomainError, match="out of range"):
        checked_amount(MAX_PAISE, 2)
