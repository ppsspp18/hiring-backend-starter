import hashlib
import json
from collections.abc import Mapping
from typing import Any

import psycopg


def hash_body(payload: Mapping[str, object]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def lock_key(conn: psycopg.AsyncConnection[Any], key: str) -> None:
    # Serializes concurrent retries of the same key; collisions only over-serialize.
    await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (key,))


async def find(conn: psycopg.AsyncConnection[Any], key: str) -> tuple[str, str] | None:
    async with conn.cursor() as cur:
        await cur.execute(
            "SELECT request_hash, order_id FROM idempotency_keys WHERE key = %s",
            (key,),
        )
        row = await cur.fetchone()
    if row is None:
        return None
    return str(row[0]), str(row[1])


async def store(
    conn: psycopg.AsyncConnection[Any],
    key: str,
    request_hash: str,
    order_id: str,
) -> None:
    await conn.execute(
        "INSERT INTO idempotency_keys (key, request_hash, order_id) VALUES (%s, %s, %s)",
        (key, request_hash, order_id),
    )
