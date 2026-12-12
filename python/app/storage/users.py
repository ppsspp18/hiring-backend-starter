from typing import Any

import psycopg

from app.domain.models import Funds
from app.errors import ApiError

_FUND_COLUMNS = "available, on_hold, used"


def _funds_from_row(row: tuple[Any, ...]) -> Funds:
    return Funds(available=int(row[0]), on_hold=int(row[1]), used=int(row[2]))


async def get_funds(conn: psycopg.AsyncConnection[Any], user_id: str) -> Funds:
    async with conn.cursor() as cur:
        await cur.execute(
            f"SELECT {_FUND_COLUMNS} FROM users WHERE user_id = %s",
            (user_id,),
        )
        row = await cur.fetchone()
    if row is None:
        raise ApiError(404, "user not found")
    return _funds_from_row(row)


async def lock_funds(conn: psycopg.AsyncConnection[Any], user_id: str) -> Funds:
    async with conn.cursor() as cur:
        await cur.execute(
            f"SELECT {_FUND_COLUMNS} FROM users WHERE user_id = %s FOR UPDATE",
            (user_id,),
        )
        row = await cur.fetchone()
    if row is None:
        raise ApiError(404, "user not found")
    return _funds_from_row(row)


async def update_funds(
    conn: psycopg.AsyncConnection[Any],
    user_id: str,
    funds: Funds,
) -> None:
    await conn.execute(
        """
        UPDATE users
        SET available = %s, on_hold = %s, used = %s, updated_at = now()
        WHERE user_id = %s
        """,
        (funds.available, funds.on_hold, funds.used, user_id),
    )


async def create_or_reset(
    conn: psycopg.AsyncConnection[Any],
    user_id: str,
    available: int,
) -> Funds:
    async with conn.transaction():
        await conn.execute(
            "DELETE FROM idempotency_keys "
            "WHERE order_id IN (SELECT order_id FROM orders WHERE user_id = %s)",
            (user_id,),
        )
        await conn.execute(
            "DELETE FROM fills WHERE order_id IN (SELECT order_id FROM orders WHERE user_id = %s)",
            (user_id,),
        )
        await conn.execute("DELETE FROM orders WHERE user_id = %s", (user_id,))
        await conn.execute("DELETE FROM money_movements WHERE user_id = %s", (user_id,))
        await conn.execute(
            """
            INSERT INTO users (user_id, available, on_hold, used)
            VALUES (%s, %s, 0, 0)
            ON CONFLICT (user_id) DO UPDATE
            SET available = EXCLUDED.available, on_hold = 0, used = 0, updated_at = now()
            """,
            (user_id, available),
        )
    return Funds(available=available, on_hold=0, used=0)
