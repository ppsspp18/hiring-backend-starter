# Order hold and fill service

FastAPI + Pydantic v2 service that owns the money flow for BUY limit orders. A place-order blocks
`qty * limit_price` in the user's `on_hold` balance, and exchange fills turn that hold into `used`
spend while returning any price improvement to `available`. All money is exact integer paise.

The HTTP contract is fixed in [CONTRACT.md](CONTRACT.md). Design choices and their trade-offs are in
[DECISIONS.md](DECISIONS.md).

## Run the service

One command from the repository root:

```bash
docker compose up
```

This starts Postgres 16 and the API on `http://localhost:8000`; the schema is applied automatically
at startup. Rebuild after code changes with `docker compose up --build`.

To run the API outside Docker instead:

```bash
cd python
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --port 8000
```

The local default is `DATABASE_URL=postgresql://app:app@localhost:5432/orders`, matching the
Postgres service in `docker-compose.yml`. Copy `python/.env.example` if you need other settings.

## Replay the hiring-day sequence

In another terminal:

```bash
python3 tools/replay.py
```

## Tests and tooling

Start the database first, then run the tests from `python/`:

```bash
docker compose up -d postgres
cd python
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pytest
ruff check app tests
mypy --strict app tests
```

The suite includes domain unit tests and an integration test that fires 60 concurrent
`POST /orders` requests for one user with `asyncio.gather`, asserting that exactly the affordable
number succeed and that `available + on_hold + used` is conserved.

## Layout

| Path | Responsibility |
|------|----------------|
| `python/app/api/` | FastAPI routers and Pydantic request/response models only |
| `python/app/domain/` | Pure money conversion, order states, hold/fill/cancel rules |
| `python/app/storage/` | `schema.sql`, SQL, transactions, idempotency, audit log |
| `python/app/config.py` | Settings read from environment variables |
| `python/tests/` | Domain unit tests, API flow tests, concurrency test |

## Replay output

```text
#0  setup U1 available 50000.00                  -> 201 {"user_id": "U1", "available": "50000.00", "on_hold": "0.00", "used": "0.00"}
#1  place k1 BUY 20 TCS @ 2000.00 (A)            -> 201 {"order_id": "24e13f18a7fd449bb30f0b0b99a8c818", "user_id": "U1", "symbol": "TCS", "side": "BUY", "qty": 20, "limit_price": "2000.00", "filled_qty": 0, "avg_price": "0.00", "status": "OPEN"}
#2  place k1 again, same body                    -> 201 {"order_id": "24e13f18a7fd449bb30f0b0b99a8c818", "user_id": "U1", "symbol": "TCS", "side": "BUY", "qty": 20, "limit_price": "2000.00", "filled_qty": 0, "avg_price": "0.00", "status": "OPEN"}
#3  place k2 BUY 5 INFY @ 1500.00 (B)            -> 201 {"order_id": "c3624c9080ed49a284d9bd41ec6db7c6", "user_id": "U1", "symbol": "INFY", "side": "BUY", "qty": 5, "limit_price": "1500.00", "filled_qty": 0, "avg_price": "0.00", "status": "OPEN"}
#4  place k3 BUY 2 INFY @ 1500.00                -> 409 {"error": "insufficient funds"}
#5  fill f1 A seq1 5 @ 1990.00                   -> 200 {"ok": true}
#6  fill f1 again (duplicate)                    -> 200 {"ok": true}
#7  fill f3 A seq3 10 @ 2000.00                  -> 200 {"ok": true}
#8  fill f2 A seq2 5 @ 1995.35                   -> 200 {"ok": true}
#9  place k2 again, body BUY 50 INFY @ 1500.00   -> 409 {"error": "idempotency key reused with different request"}
#10 cancel B                                     -> 200 {"order_id": "c3624c9080ed49a284d9bd41ec6db7c6", "user_id": "U1", "symbol": "INFY", "side": "BUY", "qty": 5, "limit_price": "1500.00", "filled_qty": 0, "avg_price": "0.00", "status": "CANCELLED"}
#11 fill f4 B seq1 5 @ 1500.00 (after cancel)    -> 200 {"ok": true}

FINAL
#12 funds U1                                     -> 200 {"user_id": "U1", "available": "2573.25", "on_hold": "0.00", "used": "47426.75"}
#13 order A                                      -> 200 {"order_id": "24e13f18a7fd449bb30f0b0b99a8c818", "user_id": "U1", "symbol": "TCS", "side": "BUY", "qty": 20, "limit_price": "2000.00", "filled_qty": 20, "avg_price": "1996.34", "status": "FILLED"}
#14 order B                                      -> 200 {"order_id": "c3624c9080ed49a284d9bd41ec6db7c6", "user_id": "U1", "symbol": "INFY", "side": "BUY", "qty": 5, "limit_price": "1500.00", "filled_qty": 5, "avg_price": "1500.00", "status": "CANCELLED"}
```
