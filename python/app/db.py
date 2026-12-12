from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import psycopg
from fastapi import Request

from app.config import Settings

SCHEMA_PATH = Path(__file__).parent / "storage" / "schema.sql"


async def init_schema(settings: Settings) -> None:
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = await psycopg.AsyncConnection.connect(settings.database_url)
    try:
        async with conn.transaction():
            for statement in _split_statements(schema):
                await conn.execute(statement)
    finally:
        await conn.close()


def _split_statements(schema: str) -> list[str]:
    # The schema contains only plain DDL, so splitting on semicolons is safe here.
    return [part.strip() for part in schema.split(";") if part.strip()]


async def get_conn(request: Request) -> AsyncIterator[psycopg.AsyncConnection[Any]]:
    settings: Settings = request.app.state.settings
    conn = await psycopg.AsyncConnection.connect(settings.database_url)
    try:
        yield conn
    finally:
        await conn.close()
