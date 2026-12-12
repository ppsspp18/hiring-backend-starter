from typing import cast
from uuid import uuid4

from httpx import AsyncClient


def new_user() -> str:
    return f"U-{uuid4().hex}"


async def create_user(client: AsyncClient, user_id: str, available: str = "50000.00") -> None:
    response = await client.post(
        "/admin/users",
        json={"user_id": user_id, "available": available},
    )
    assert response.status_code == 201, response.text


async def place(
    client: AsyncClient,
    user_id: str,
    key: str,
    *,
    qty: int = 20,
    price: str = "2000.00",
    symbol: str = "TCS",
) -> dict[str, object]:
    response = await client.post(
        "/orders",
        json={
            "user_id": user_id,
            "symbol": symbol,
            "side": "BUY",
            "qty": qty,
            "limit_price": price,
        },
        headers={"Idempotency-Key": f"{user_id}:{key}"},
    )
    assert response.status_code == 201, response.text
    return cast(dict[str, object], response.json())


async def fill(
    client: AsyncClient,
    fill_id: str,
    order_id: object,
    seq: int,
    qty: int,
    price: str,
) -> int:
    response = await client.post(
        "/exchange/fills",
        json={
            "fill_id": f"{order_id}:{fill_id}",
            "order_id": order_id,
            "seq": seq,
            "qty": qty,
            "price": price,
        },
    )
    return response.status_code


async def test_place_order_moves_funds_to_hold(client: AsyncClient) -> None:
    user_id = new_user()
    await create_user(client, user_id)

    order = await place(client, user_id, "k1")

    assert order["status"] == "OPEN"
    assert order["filled_qty"] == 0
    funds = (await client.get(f"/users/{user_id}/funds")).json()
    assert funds == {
        "user_id": user_id,
        "available": "10000.00",
        "on_hold": "40000.00",
        "used": "0.00",
    }
    fetched = (await client.get(f"/orders/{order['order_id']}")).json()
    assert fetched == order


async def test_idempotent_replay_returns_original_and_rejects_different_body(
    client: AsyncClient,
) -> None:
    user_id = new_user()
    await create_user(client, user_id)

    first = await place(client, user_id, "same-key")
    replay = await place(client, user_id, "same-key")

    assert replay == first
    funds = (await client.get(f"/users/{user_id}/funds")).json()
    assert funds["available"] == "10000.00"
    assert funds["on_hold"] == "40000.00"

    conflict = await client.post(
        "/orders",
        json={
            "user_id": user_id,
            "symbol": "INFY",
            "side": "BUY",
            "qty": 50,
            "limit_price": "1500.00",
        },
        headers={"Idempotency-Key": "same-key"},
    )
    assert conflict.status_code == 409
    assert conflict.json() == {"error": "idempotency key reused with different request"}


async def test_duplicate_and_out_of_order_fills(client: AsyncClient) -> None:
    user_id = new_user()
    await create_user(client, user_id)
    order = await place(client, user_id, "k1")
    order_id = order["order_id"]

    assert await fill(client, "f1", order_id, 1, 5, "1990.00") == 200
    assert await fill(client, "f1", order_id, 1, 5, "1990.00") == 200
    assert await fill(client, "f3", order_id, 3, 10, "2000.00") == 200
    assert await fill(client, "f2", order_id, 2, 5, "1995.35") == 200

    fetched = (await client.get(f"/orders/{order_id}")).json()
    assert fetched["status"] == "FILLED"
    assert fetched["filled_qty"] == 20
    assert fetched["avg_price"] == "1996.34"
    funds = (await client.get(f"/users/{user_id}/funds")).json()
    assert funds == {
        "user_id": user_id,
        "available": "10073.25",
        "on_hold": "0.00",
        "used": "39926.75",
    }


async def test_cancel_then_late_fill_spends_available_and_stays_cancelled(
    client: AsyncClient,
) -> None:
    user_id = new_user()
    await create_user(client, user_id)
    order = await place(client, user_id, "k2", qty=5, price="1500.00", symbol="INFY")
    order_id = order["order_id"]

    cancelled = await client.post(f"/orders/{order_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    assert await fill(client, "f4", order_id, 1, 5, "1500.00") == 200
    fetched = (await client.get(f"/orders/{order_id}")).json()
    assert fetched["status"] == "CANCELLED"
    assert fetched["filled_qty"] == 5
    funds = (await client.get(f"/users/{user_id}/funds")).json()
    assert funds == {
        "user_id": user_id,
        "available": "42500.00",
        "on_hold": "0.00",
        "used": "7500.00",
    }

    cancelled_again = await client.post(f"/orders/{order_id}/cancel")
    assert cancelled_again.status_code == 200
    assert cancelled_again.json()["status"] == "CANCELLED"


async def test_invalid_fill_terms_are_rejected(client: AsyncClient) -> None:
    user_id = new_user()
    await create_user(client, user_id)
    order = await place(client, user_id, "k1")
    order_id = order["order_id"]

    above_limit = await client.post(
        "/exchange/fills",
        json={"fill_id": "x", "order_id": order_id, "seq": 1, "qty": 1, "price": "2000.01"},
    )
    assert above_limit.status_code == 422
    assert above_limit.json() == {"error": "fill price above limit price"}

    too_large = await client.post(
        "/exchange/fills",
        json={"fill_id": "y", "order_id": order_id, "seq": 1, "qty": 21, "price": "2000.00"},
    )
    assert too_large.status_code == 422
    assert too_large.json() == {"error": "fill exceeds order quantity"}


async def test_malformed_money_is_rejected_at_the_boundary(client: AsyncClient) -> None:
    user_id = new_user()
    await create_user(client, user_id)

    response = await client.post(
        "/orders",
        json={
            "user_id": user_id,
            "symbol": "TCS",
            "side": "BUY",
            "qty": 1,
            "limit_price": "2000.0",
        },
        headers={"Idempotency-Key": "bad-money"},
    )
    assert response.status_code == 422
    assert response.json() == {"error": "invalid request"}
