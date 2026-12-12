# API contract

This contract is fixed so our replay tool can run against every submission.
How you implement it (storage, locking, money type, order states) is up to you.

- Base URL: `http://localhost:8000`
- All bodies are JSON.
- Money is always a string with two decimals, for example `"1995.35"`, in requests and responses.
- Errors: any 4xx or 5xx with body `{"error": "<short reason>"}`.

## GET /healthz

`200 {"ok": true}`

## POST /admin/users

Creates or resets a user. Test setup only.

Request: `{"user_id": "U1", "available": "50000.00"}`
Response: `201` with the funds object below.

## POST /orders

Header: `Idempotency-Key: <string>` (required)

Request:

```json
{"user_id": "U1", "symbol": "TCS", "side": "BUY", "qty": 20, "limit_price": "2000.00"}
```

Response: `201` with the order object. You choose the status codes for rejections and replays.

## POST /orders/{order_id}/cancel

Response: the order object, or an error.

## POST /exchange/fills

Request:

```json
{"fill_id": "f1", "order_id": "<id>", "seq": 1, "qty": 5, "price": "1990.00"}
```

Response: `200` (any body), or an error.

## GET /orders/{order_id}

Order object:

```json
{
  "order_id": "<id>",
  "user_id": "U1",
  "symbol": "TCS",
  "side": "BUY",
  "qty": 20,
  "limit_price": "2000.00",
  "filled_qty": 5,
  "avg_price": "1990.00",
  "status": "<your states>"
}
```

## GET /users/{user_id}/funds

```json
{"user_id": "U1", "available": "10000.00", "on_hold": "40000.00", "used": "0.00"}
```
