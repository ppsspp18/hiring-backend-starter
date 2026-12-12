import pytest
from app.domain.errors import InsufficientFunds, InvalidFill, OrderStateConflict
from app.domain.models import Funds, MovementKind, Order, OrderStatus
from app.domain.orders import apply_fill, cancel_order, hold_for_order


def make_order(
    *,
    qty: int = 20,
    limit_price: int = 200_000,
    filled_qty: int = 0,
    spent: int = 0,
    status: OrderStatus = OrderStatus.OPEN,
) -> Order:
    return Order(
        order_id="A",
        user_id="U1",
        symbol="TCS",
        side="BUY",
        qty=qty,
        limit_price=limit_price,
        filled_qty=filled_qty,
        spent=spent,
        status=status,
    )


def total(funds: Funds) -> int:
    return funds.available + funds.on_hold + funds.used


def test_hold_moves_available_to_on_hold() -> None:
    funds = Funds(available=5_000_000, on_hold=0, used=0)

    outcome = hold_for_order(funds, qty=20, limit_price=200_000)

    assert outcome.amount == 4_000_000
    assert outcome.funds == Funds(available=1_000_000, on_hold=4_000_000, used=0)
    assert total(outcome.funds) == total(funds)


def test_hold_rejects_insufficient_funds() -> None:
    with pytest.raises(InsufficientFunds, match="insufficient funds"):
        hold_for_order(Funds(available=250_000, on_hold=0, used=0), qty=2, limit_price=150_000)


def test_partial_fill_releases_hold_and_returns_price_improvement() -> None:
    order = make_order()
    funds = Funds(available=1_000_000, on_hold=4_000_000, used=0)

    outcome = apply_fill(order, funds, qty=5, price=199_000)

    assert outcome.amount == 995_000
    assert outcome.kind is MovementKind.FILL
    assert outcome.funds == Funds(available=1_005_000, on_hold=3_000_000, used=995_000)
    assert outcome.order.filled_qty == 5
    assert outcome.order.spent == 995_000
    assert outcome.order.status is OrderStatus.PARTIALLY_FILLED
    assert total(outcome.funds) == total(funds)


def test_fill_completing_order_sets_filled() -> None:
    order = make_order(qty=5, filled_qty=2, spent=300_000, status=OrderStatus.PARTIALLY_FILLED)
    funds = Funds(available=0, on_hold=600_000, used=300_000)

    outcome = apply_fill(order, funds, qty=3, price=200_000)

    assert outcome.order.filled_qty == 5
    assert outcome.order.status is OrderStatus.FILLED


def test_fill_rejects_price_above_limit() -> None:
    with pytest.raises(InvalidFill, match="above limit"):
        apply_fill(make_order(), Funds(0, 0, 0), qty=1, price=200_001)


def test_fill_rejects_quantity_beyond_order() -> None:
    order = make_order(qty=5, filled_qty=3, status=OrderStatus.PARTIALLY_FILLED)
    with pytest.raises(InvalidFill, match="exceeds order quantity"):
        apply_fill(order, Funds(0, 0, 0), qty=3, price=200_000)


def test_late_fill_after_cancel_spends_available_and_keeps_cancel_status() -> None:
    order = make_order(qty=5, limit_price=150_000, status=OrderStatus.CANCELLED)
    funds = Funds(available=1_000_000, on_hold=0, used=0)

    outcome = apply_fill(order, funds, qty=5, price=150_000)

    assert outcome.kind is MovementKind.LATE_FILL
    assert outcome.funds == Funds(available=250_000, on_hold=0, used=750_000)
    assert outcome.order.status is OrderStatus.CANCELLED
    assert outcome.order.filled_qty == 5
    assert total(outcome.funds) == total(funds)


def test_late_fill_rejects_when_available_cannot_fund_it() -> None:
    order = make_order(qty=5, limit_price=150_000, status=OrderStatus.CANCELLED)
    with pytest.raises(InsufficientFunds, match="late fill"):
        apply_fill(order, Funds(available=100, on_hold=0, used=0), qty=5, price=150_000)


def test_cancel_releases_remaining_hold() -> None:
    order = make_order(qty=20, filled_qty=5, spent=995_000, status=OrderStatus.PARTIALLY_FILLED)
    funds = Funds(available=1_050_000, on_hold=3_000_000, used=995_000)

    outcome = cancel_order(order, funds)

    assert outcome.changed
    assert outcome.amount == 3_000_000
    assert outcome.funds == Funds(available=4_050_000, on_hold=0, used=995_000)
    assert outcome.order.status is OrderStatus.CANCELLED


def test_cancel_is_idempotent() -> None:
    order = make_order(status=OrderStatus.CANCELLED)
    funds = Funds(available=4_050_000, on_hold=0, used=995_000)

    outcome = cancel_order(order, funds)

    assert not outcome.changed
    assert outcome.amount == 0
    assert outcome.funds == funds
    assert outcome.order == order


def test_cancel_rejects_filled_order() -> None:
    order = make_order(qty=5, filled_qty=5, status=OrderStatus.FILLED)
    with pytest.raises(OrderStateConflict, match="already filled"):
        cancel_order(order, Funds(0, 0, 0))
