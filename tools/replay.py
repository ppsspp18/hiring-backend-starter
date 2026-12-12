#!/usr/bin/env python3
"""Replays the hiring-day event sequence against a service that follows CONTRACT.md.

Usage: python3 tools/replay.py [base_url]
Python 3.9+, standard library only.
"""
import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")


def call(method, path, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read().decode()
            status = r.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        status = e.code
    except urllib.error.URLError as e:
        sys.exit(f"cannot reach {BASE}: {e.reason}")
    try:
        payload = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        payload = raw
    return status, payload


def order(key, symbol, qty, price):
    body = {"user_id": "U1", "symbol": symbol, "side": "BUY", "qty": qty, "limit_price": price}
    return call("POST", "/orders", body, {"Idempotency-Key": key})


def fill(fill_id, order_id, seq, qty, price):
    body = {"fill_id": fill_id, "order_id": order_id, "seq": seq, "qty": qty, "price": price}
    return call("POST", "/exchange/fills", body)


def oid(payload):
    return payload.get("order_id") if isinstance(payload, dict) else None


def show(step, label, res):
    status, payload = res
    print(f"#{step:<2} {label:<44} -> {status} {json.dumps(payload)}")


def main():
    show(0, "setup U1 available 50000.00",
         call("POST", "/admin/users", {"user_id": "U1", "available": "50000.00"}))

    r = order("k1", "TCS", 20, "2000.00")
    show(1, "place k1 BUY 20 TCS @ 2000.00 (A)", r)
    a = oid(r[1])
    show(2, "place k1 again, same body", order("k1", "TCS", 20, "2000.00"))
    r = order("k2", "INFY", 5, "1500.00")
    show(3, "place k2 BUY 5 INFY @ 1500.00 (B)", r)
    b = oid(r[1])
    show(4, "place k3 BUY 2 INFY @ 1500.00", order("k3", "INFY", 2, "1500.00"))

    if not a or not b:
        sys.exit("orders A and B must return order_id; stopping")

    show(5, "fill f1 A seq1 5 @ 1990.00", fill("f1", a, 1, 5, "1990.00"))
    show(6, "fill f1 again (duplicate)", fill("f1", a, 1, 5, "1990.00"))
    show(7, "fill f3 A seq3 10 @ 2000.00", fill("f3", a, 3, 10, "2000.00"))
    show(8, "fill f2 A seq2 5 @ 1995.35", fill("f2", a, 2, 5, "1995.35"))
    show(9, "place k2 again, body BUY 50 INFY @ 1500.00", order("k2", "INFY", 50, "1500.00"))
    show(10, "cancel B", call("POST", f"/orders/{b}/cancel"))
    show(11, "fill f4 B seq1 5 @ 1500.00 (after cancel)", fill("f4", b, 1, 5, "1500.00"))

    print("\nFINAL")
    show(12, "funds U1", call("GET", "/users/U1/funds"))
    show(13, "order A", call("GET", f"/orders/{a}"))
    show(14, "order B", call("GET", f"/orders/{b}"))


if __name__ == "__main__":
    main()
