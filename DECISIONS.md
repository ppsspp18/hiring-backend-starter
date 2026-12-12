# Decisions

One short paragraph each: what I chose, what I rejected, what it costs, and where it lives.

## Storage

Postgres 16 through psycopg 3 and plain SQL, with one `schema.sql` applied on startup
(`app/db.py:init_schema`). I rejected SQLite and in-memory storage because the row lock and CHECK
backstop must hold across processes. The cost is a database dependency and a new connection per
request (no pool yet). Repository functions own transactions; the API layer only adapts HTTP.

## Preventing double-spend under concurrency

`app/storage/orders.py:place_order` runs the key check, hold, order insert, and idempotency insert in
one transaction, and calls `app/storage/users.py:lock_funds`, which does `SELECT ... FOR UPDATE` on
the user row before comparing `available` with `qty * limit_price`. I rejected optimistic versioning
because it pushes retries into every caller. The cost is that all orders for one user serialize on
that row, which is acceptable for exact balances. `CHECK (available >= 0 AND on_hold >= 0 AND
used >= 0)` in `app/storage/schema.sql` is the database backstop.

## Money representation

Balances, holds, and fills are integer paise in Python `int` and Postgres `BIGINT`; strings are
parsed and formatted only at the API boundary (`app/domain/money.py`, `MoneyIn`/`MoneyOut` in
`app/api/models.py`). I rejected floats because binary fractions lose paise, and `Decimal` because it
still needs an explicit boundary conversion. The cost is that every amount must be converted
deliberately; `avg_price` is display-only and rounded half-up by `average_price_paise`, since a
weighted average may not be exactly two decimals.

## Idempotency (events 2 and 9)

`app/storage/idempotency.py` stores the `Idempotency-Key` and a SHA-256 of the canonical parsed body
in `idempotency_keys` (primary key on `key`) in the same transaction as the hold. Same key and hash
replay the original initial order response; same key with a different hash returns `409 {"error":
"idempotency key reused with different request"}`. I rejected a memory or Redis cache because it is
not atomic with the hold and is lost on restart. The cost is that keys are global and never expire,
so the table grows until a retention policy is added.

## Duplicate and out-of-order fills

`fill_id` is the primary key of `fills`; `app/storage/fills.py:apply_fill` locks the order and
inserts with `ON CONFLICT (fill_id) DO NOTHING RETURNING fill_id`, so a duplicate is a `200` no-op
with no money movement. `seq` is stored for tracing but is never used for ordering or uniqueness, so
a later sequence number may arrive first. I rejected sorting or buffering by `seq` because each
fill's money math depends only on the order's current `filled_qty`, not on earlier fills.

## Fill after cancel (event 11) and order states

States are `OPEN`, `PARTIALLY_FILLED`, `FILLED`, and `CANCELLED`. Cancel releases
`(qty - filled_qty) * limit_price`, sets `CANCELLED`, and is idempotent; cancelling a `FILLED` order
returns `409`. A fill after cancel is accepted because the exchange may have executed before the
cancel arrived: it spends `qty * price` from `available`, increments `used`, and leaves the status
`CANCELLED` so repeat cancels stay idempotent (`app/domain/orders.py:apply_fill` and
`cancel_order`). I rejected rejecting the late fill (it discards an execution the exchange owns) and
reopening the order (it makes cancel non-idempotent). The cost is that if the user already spent the
released cash, the late fill returns `409` and needs reconciliation; guaranteed settlement would
require a two-phase cancel that the fixed contract does not expose.

```text
                 POST /orders (hold qty * limit)
                              |
                              v
                         +---------+
                         |  OPEN   |
                         +---------+
                         /         \
            partial fill           cancel
                  v                   v
        +------------------+     +-----------+
        | PARTIALLY_FILLED |---->| CANCELLED |<---- cancel again: 200, no-op
        +------------------+     +-----------+
                  |                   |
          fill completes       late fill: spends
                  v              available, status
             +---------+          stays CANCELLED
             | FILLED  |               |
             +---------+               +-- self-loop
```

## Crash after hold, before reply

The hold, order insert, and idempotency row commit atomically before the response is built
(`app/storage/orders.py:place_order`). If the process dies after commit, the retry finds the
idempotency row and returns the original initial order without holding twice; if it dies before
commit, the whole transaction rolls back and the retry holds once. I rejected a two-step
create-then-reserve flow because a crash between the steps leaves an unfunded order. The cost is
that the original order snapshot, not the latest fills, is replayed for an idempotent retry.

## Money-movement logging

Every hold, fill, cancel, and late fill inserts a `money_movements` row with `user_id`, `order_id`,
`fill_id`, kind, amount in paise, and all before/after balances (`app/storage/audit.py:record`);
`audit.log` then emits the same fields through the standard `money` logger after the commit. Support
can answer "where did my money go on order A?" with one indexed query instead of reading code. I
rejected log-only because stdout is not durable or queryable. The cost is one extra insert and table
growth per movement.

## Anything else found in the brief

Event 4 (`k3`, BUY 2 INFY @ 1500.00) is correctly rejected: after A holds 40,000.00 and B holds
7,500.00, only 2,500.00 is available against the 3,000.00 requirement. The replay output is pasted in
`README.md`.
