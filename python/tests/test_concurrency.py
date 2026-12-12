import asyncio
from uuid import uuid4

from httpx import AsyncClient

REQUEST_COUNT = 60
ORDER_PAISE = 1_000_000
INITIAL_PAISE = 10_000_000


async def test_concurrent_orders_never_overdraw_one_user(client: AsyncClient) -> None:
    user_id = f"conc-{uuid4().hex}"
    created = await client.post(
        "/admin/users",
        json={"user_id": user_id, "available": "100000.00"},
    )
    assert created.status_code == 201

    async def place(index: int) -> tuple[int, dict[str, object]]:
        response = await client.post(
            "/orders",
            json={
                "user_id": user_id,
                "symbol": "TCS",
                "side": "BUY",
                "qty": 10,
                "limit_price": "1000.00",
            },
            headers={"Idempotency-Key": f"{user_id}:concurrent-{index}"},
        )
        return response.status_code, response.json()

    results = await asyncio.gather(*(place(i) for i in range(REQUEST_COUNT)))
    successes = [body for status, body in results if status == 201]
    failures = [body for status, body in results if status != 201]

    assert len(successes) == INITIAL_PAISE // ORDER_PAISE
    assert all(body == {"error": "insufficient funds"} for body in failures)
    assert len({body["order_id"] for body in successes}) == len(successes)

    funds = (await client.get(f"/users/{user_id}/funds")).json()
    assert funds == {
        "user_id": user_id,
        "available": "0.00",
        "on_hold": "100000.00",
        "used": "0.00",
    }
