from dataclasses import replace

from app.domain.errors import InsufficientFunds, InvalidFill, InvalidOrder, OrderStateConflict
from app.domain.models import (
    CancelOutcome,
    FillOutcome,
    Funds,
    HoldOutcome,
    MovementKind,
    Order,
    OrderStatus,
)
from app.domain.money import checked_amount


def hold_for_order(funds: Funds, qty: int, limit_price: int) -> HoldOutcome:
    if qty <= 0:
        raise InvalidOrder("quantity must be positive")
    if limit_price <= 0:
        raise InvalidOrder("limit price must be positive")
    amount = checked_amount(qty, limit_price)
    if funds.available < amount:
        raise InsufficientFunds("insufficient funds")
    return HoldOutcome(
        funds=Funds(
            available=funds.available - amount,
            on_hold=funds.on_hold + amount,
            used=funds.used,
        ),
        amount=amount,
    )


def apply_fill(order: Order, funds: Funds, qty: int, price: int) -> FillOutcome:
    if qty <= 0:
        raise InvalidFill("fill quantity must be positive")
    if price < 0:
        raise InvalidFill("fill price must be non-negative")
    if price > order.limit_price:
        raise InvalidFill("fill price above limit price")
    if order.filled_qty + qty > order.qty:
        raise InvalidFill("fill exceeds order quantity")

    spend = checked_amount(qty, price)
    if order.status is OrderStatus.CANCELLED:
        # The hold was already released, so the exchange execution is funded from available cash.
        if funds.available < spend:
            raise InsufficientFunds("insufficient available funds for late fill")
        new_funds = Funds(
            available=funds.available - spend,
            on_hold=funds.on_hold,
            used=funds.used + spend,
        )
        kind = MovementKind.LATE_FILL
        status = OrderStatus.CANCELLED
    else:
        release = checked_amount(qty, order.limit_price)
        refund = release - spend
        new_funds = Funds(
            available=funds.available + refund,
            on_hold=funds.on_hold - release,
            used=funds.used + spend,
        )
        kind = MovementKind.FILL
        filled = order.filled_qty + qty
        status = OrderStatus.FILLED if filled == order.qty else OrderStatus.PARTIALLY_FILLED

    return FillOutcome(
        order=replace(
            order,
            filled_qty=order.filled_qty + qty,
            spent=order.spent + spend,
            status=status,
        ),
        funds=new_funds,
        amount=spend,
        kind=kind,
    )


def cancel_order(order: Order, funds: Funds) -> CancelOutcome:
    if order.status is OrderStatus.CANCELLED:
        return CancelOutcome(order=order, funds=funds, amount=0, changed=False)
    if order.status is OrderStatus.FILLED:
        raise OrderStateConflict("order already filled")

    remaining = order.qty - order.filled_qty
    amount = checked_amount(remaining, order.limit_price)
    return CancelOutcome(
        order=replace(order, status=OrderStatus.CANCELLED),
        funds=Funds(
            available=funds.available + amount,
            on_hold=funds.on_hold - amount,
            used=funds.used,
        ),
        amount=amount,
        changed=True,
    )
