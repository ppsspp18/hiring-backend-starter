from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Header

from app.api.models import (
    CreateUserRequest,
    FillRequest,
    FundsResponse,
    OkResponse,
    OrderResponse,
    PlaceOrderRequest,
)
from app.db import get_conn
from app.domain.models import PlaceOrderCommand
from app.storage import fills, idempotency, orders, users

DbConn = Annotated[psycopg.AsyncConnection[Any], Depends(get_conn)]

router = APIRouter()


@router.get("/healthz")
async def healthz() -> dict[str, bool]:
    return {"ok": True}


@router.post("/admin/users", status_code=201, response_model=FundsResponse)
async def create_user(body: CreateUserRequest, conn: DbConn) -> FundsResponse:
    funds = await users.create_or_reset(conn, body.user_id, body.available)
    return FundsResponse.from_domain(body.user_id, funds)


@router.post("/orders", status_code=201, response_model=OrderResponse)
async def place_order(
    body: PlaceOrderRequest,
    conn: DbConn,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> OrderResponse:
    command = PlaceOrderCommand(
        user_id=body.user_id,
        symbol=body.symbol,
        side=body.side,
        qty=body.qty,
        limit_price=body.limit_price,
    )
    request_hash = idempotency.hash_body(body.model_dump(mode="json"))
    order = await orders.place_order(conn, command, idempotency_key, request_hash)
    return OrderResponse.from_domain(order)


@router.post("/orders/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(order_id: str, conn: DbConn) -> OrderResponse:
    order = await orders.cancel_order(conn, order_id)
    return OrderResponse.from_domain(order)


@router.post("/exchange/fills", response_model=OkResponse)
async def exchange_fill(body: FillRequest, conn: DbConn) -> OkResponse:
    await fills.apply_fill(
        conn,
        fill_id=body.fill_id,
        order_id=body.order_id,
        seq=body.seq,
        qty=body.qty,
        price=body.price,
    )
    return OkResponse()


@router.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(order_id: str, conn: DbConn) -> OrderResponse:
    order = await orders.get_order(conn, order_id)
    return OrderResponse.from_domain(order)


@router.get("/users/{user_id}/funds", response_model=FundsResponse)
async def get_funds(user_id: str, conn: DbConn) -> FundsResponse:
    funds = await users.get_funds(conn, user_id)
    return FundsResponse.from_domain(user_id, funds)
