from typing import Any

import psycopg

from app.domain.orders import apply_fill as apply_fill_rules
from app.errors import ApiError
from app.storage import audit, orders, users
from app.storage.audit import Movement


async def apply_fill(
    conn: psycopg.AsyncConnection[Any],
    *,
    fill_id: str,
    order_id: str,
    seq: int,
    qty: int,
    price: int,
) -> None:
    movement: Movement | None = None
    async with conn.transaction():
        order = await orders.fetch_order_for_update(conn, order_id)
        if order is None:
            raise ApiError(404, "order not found")

        async with conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO fills (fill_id, order_id, seq, qty, price)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (fill_id) DO NOTHING
                RETURNING fill_id
                """,
                (fill_id, order_id, seq, qty, price),
            )
            inserted = await cur.fetchone()
        if inserted is None:
            return

        funds = await users.lock_funds(conn, order.user_id)
        outcome = apply_fill_rules(order, funds, qty, price)
        await users.update_funds(conn, order.user_id, outcome.funds)
        await orders.update_after_fill(conn, outcome.order)
        movement = Movement(
            user_id=order.user_id,
            order_id=order.order_id,
            fill_id=fill_id,
            kind=outcome.kind,
            amount=outcome.amount,
            before=funds,
            after=outcome.funds,
        )
        await audit.record(conn, movement)

    if movement is not None:
        audit.log(movement)
