import logging
from dataclasses import dataclass
from typing import Any

import psycopg

from app.domain.models import Funds, MovementKind

logger = logging.getLogger("money")


@dataclass(frozen=True, slots=True)
class Movement:
    user_id: str
    order_id: str
    fill_id: str | None
    kind: MovementKind
    amount: int
    before: Funds
    after: Funds


async def record(conn: psycopg.AsyncConnection[Any], movement: Movement) -> None:
    await conn.execute(
        """
        INSERT INTO money_movements (
            user_id, order_id, fill_id, kind, amount,
            available_before, available_after,
            on_hold_before, on_hold_after,
            used_before, used_after
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            movement.user_id,
            movement.order_id,
            movement.fill_id,
            movement.kind.value,
            movement.amount,
            movement.before.available,
            movement.after.available,
            movement.before.on_hold,
            movement.after.on_hold,
            movement.before.used,
            movement.after.used,
        ),
    )


def log(movement: Movement) -> None:
    # Emitted after commit so a rolled-back transaction never produces a false money log.
    logger.info(
        "money_movement kind=%s user_id=%s order_id=%s fill_id=%s amount_paise=%d "
        "available=%d->%d on_hold=%d->%d used=%d->%d",
        movement.kind.value,
        movement.user_id,
        movement.order_id,
        movement.fill_id or "-",
        movement.amount,
        movement.before.available,
        movement.after.available,
        movement.before.on_hold,
        movement.after.on_hold,
        movement.before.used,
        movement.after.used,
    )
