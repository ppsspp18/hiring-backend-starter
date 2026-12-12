CREATE TABLE IF NOT EXISTS users (
    user_id     TEXT PRIMARY KEY,
    available   BIGINT NOT NULL,
    on_hold     BIGINT NOT NULL,
    used        BIGINT NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (available >= 0 AND on_hold >= 0 AND used >= 0)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id     TEXT PRIMARY KEY,
    user_id      TEXT NOT NULL REFERENCES users(user_id),
    symbol       TEXT NOT NULL,
    side         TEXT NOT NULL CHECK (side = 'BUY'),
    qty          INTEGER NOT NULL CHECK (qty > 0),
    limit_price  BIGINT NOT NULL CHECK (limit_price > 0),
    filled_qty   INTEGER NOT NULL DEFAULT 0 CHECK (filled_qty >= 0),
    spent        BIGINT NOT NULL DEFAULT 0 CHECK (spent >= 0),
    status       TEXT NOT NULL CHECK (status IN ('OPEN', 'PARTIALLY_FILLED', 'FILLED', 'CANCELLED')),
    cancelled_at TIMESTAMPTZ,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (filled_qty <= qty)
);

CREATE INDEX IF NOT EXISTS orders_user_idx ON orders(user_id);

CREATE TABLE IF NOT EXISTS fills (
    fill_id    TEXT PRIMARY KEY,
    order_id   TEXT NOT NULL REFERENCES orders(order_id),
    seq        INTEGER NOT NULL CHECK (seq > 0),
    qty        INTEGER NOT NULL CHECK (qty > 0),
    price      BIGINT NOT NULL CHECK (price >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS fills_order_idx ON fills(order_id);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    key          TEXT PRIMARY KEY,
    request_hash TEXT NOT NULL,
    order_id     TEXT NOT NULL REFERENCES orders(order_id),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS money_movements (
    id               BIGSERIAL PRIMARY KEY,
    user_id          TEXT NOT NULL,
    order_id         TEXT,
    fill_id          TEXT,
    kind             TEXT NOT NULL CHECK (kind IN ('HOLD', 'FILL', 'CANCEL', 'LATE_FILL')),
    amount           BIGINT NOT NULL CHECK (amount >= 0),
    available_before BIGINT NOT NULL,
    available_after  BIGINT NOT NULL,
    on_hold_before   BIGINT NOT NULL,
    on_hold_after    BIGINT NOT NULL,
    used_before      BIGINT NOT NULL,
    used_after       BIGINT NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS movements_user_idx ON money_movements(user_id);
CREATE INDEX IF NOT EXISTS movements_order_idx ON money_movements(order_id);
