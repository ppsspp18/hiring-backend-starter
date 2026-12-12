from collections.abc import Sequence
from dataclasses import replace
from typing import Any
from uuid import uuid4

import psycopg

from app.domain.models import MovementKind, Order, OrderStatus, PlaceOrderCommand
from app.domain.orders import cancel_order as cancel_order_rules
from app.domain.orders import hold_for_order
from app.errors import ApiError
from app.storage import audit, idempotency, users
from app.storage.audit import Movement

_ORDER_COLUMNS = "order_id, user_id, symbol, side, qty, limit_price, filled_qty, spent, status"
_SELECT_ORDER = f"SELECT {_ORDER_COLUMNS} FROM orders WHERE order_id = %s"
_SELECT_ORDER_FOR_UPDATE = f"{_SELECT_ORDER} FOR UPDATE"


def _row_to_order(row: Sequence[Any]) -> Order:
    return Order(
        order_id=str(row[0]),
        user_id=str(row[1]),
        symbol=str(row[2]),
        side=str(row[3]),
        qty=int(row[4]),
        limit_price=int(row[5]),
        filled_qty=int(row[6]),
        spent=int(row[7]),
        status=OrderStatus(str(row[8])),
    )


async def _fetch_order(
    conn: psycopg.AsyncConnection[Any],
    order_id: str,
    *,
    for_update: bool,
) -> Order | None:
    sql = _SELECT_ORDER_FOR_UPDATE if for_update else _SELECT_ORDER
    async with conn.cursor() as cur:
        await cur.execute(sql, (order_id,))
        row = await cur.fetchone()
    if row is None:
        return None
    return _row_to_order(row)


async def get_order(conn: psycopg.AsyncConnection[Any], order_id: str) -> Order:
    order = await _fetch_order(conn, order_id, for_update=False)
    if order is None:
        raise ApiError(404, "order not found")
    return order


async def fetch_order_for_update(
    conn: psycopg.AsyncConnection[Any],
    order_id: str,
) -> Order | None:
    return await _fetch_order(conn, order_id, for_update=True)


async def place_order(
    conn: psycopg.AsyncConnection[Any],
    command: PlaceOrderCommand,
    idempotency_key: str,
    request_hash: str,
) -> Order:
    movement: Movement | None = None
    order: Order | None = None
    async with conn.transaction():
        await idempotency.lock_key(conn, idempotency_key)
        existing = await idempotency.find(conn, idempotency_key)
        if existing is not None:
            stored_hash, stored_order_id = existing
            if stored_hash != request_hash:
                raise ApiError(409, "idempotency key reused with different request")
            original = await _fetch_order(conn, stored_order_id, for_update=False)
            if original is None:
                raise ApiError(500, "idempotency record has no order")
            # The stored response always represents the just-placed, still-unfilled order.
            return replace(original, filled_qty=0, spent=0, status=OrderStatus.OPEN)

        funds = await users.lock_funds(conn, command.user_id)
        hold = hold_for_order(funds, command.qty, command.limit_price)
        order = Order(
            order_id=uuid4().hex,
            user_id=command.user_id,
            symbol=command.symbol,
            side=command.side,
            qty=command.qty,
            limit_price=command.limit_price,
            filled_qty=0,
            spent=0,
            status=OrderStatus.OPEN,
        )
        await users.update_funds(conn, command.user_id, hold.funds)
        await _insert_order(conn, order)
        await idempotency.store(conn, idempotency_key, request_hash, order.order_id)
        movement = Movement(
            user_id=command.user_id,
            order_id=order.order_id,
            fill_id=None,
            kind=MovementKind.HOLD,
            amount=hold.amount,
            before=funds,
            after=hold.funds,
        )
        await audit.record(conn, movement)

    if order is None:
        raise ApiError(500, "order was not created")
    if movement is not None:
        audit.log(movement)
    return order


async def cancel_order(conn: psycopg.AsyncConnection[Any], order_id: str) -> Order:
    movement: Movement | None = None
    cancelled: Order | None = None
    async with conn.transaction():
        order = await _fetch_order(conn, order_id, for_update=True)
        if order is None:
            raise ApiError(404, "order not found")
        funds = await users.lock_funds(conn, order.user_id)
        outcome = cancel_order_rules(order, funds)
        if not outcome.changed:
            return outcome.order
        await users.update_funds(conn, order.user_id, outcome.funds)
        await _mark_cancelled(conn, order.order_id)
        cancelled = outcome.order
        movement = Movement(
            user_id=order.user_id,
            order_id=order.order_id,
            fill_id=None,
            kind=MovementKind.CANCEL,
            amount=outcome.amount,
            before=funds,
            after=outcome.funds,
        )
        await audit.record(conn, movement)

    if cancelled is None:
        raise ApiError(500, "order was not cancelled")
    if movement is not None:
        audit.log(movement)
    return cancelled


async def _insert_order(conn: psycopg.AsyncConnection[Any], order: Order) -> None:
    await conn.execute(
        """
        INSERT INTO orders (
            order_id, user_id, symbol, side, qty, limit_price, filled_qty, spent, status
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            order.order_id,
            order.user_id,
            order.symbol,
            order.side,
            order.qty,
            order.limit_price,
            order.filled_qty,
            order.spent,
            order.status.value,
        ),
    )


async def update_after_fill(conn: psycopg.AsyncConnection[Any], order: Order) -> None:
    await conn.execute(
        """
        UPDATE orders
        SET filled_qty = %s, spent = %s, status = %s, updated_at = now()
        WHERE order_id = %s
        """,
        (order.filled_qty, order.spent, order.status.value, order.order_id),
    )


async def _mark_cancelled(conn: psycopg.AsyncConnection[Any], order_id: str) -> None:
    await conn.execute(
        """
        UPDATE orders
        SET status = 'CANCELLED', cancelled_at = now(), updated_at = now()
        WHERE order_id = %s
        """,
        (order_id,),
    )
