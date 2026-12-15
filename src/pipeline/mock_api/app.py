"""A mock e-commerce orders API that behaves like a real, slightly unreliable one.

It serves the Online Store orders written by the generator. Each order version
appears with its own `updated_at`, so a status change (returned, cancelled)
shows up as a newer copy of the same order.

Realistic problems on purpose:
- About 3% of calls fail with HTTP 503 (set FAULT_RATE to change it).
- Pages overlap: each page repeats the last record of the previous page,
  as many cursor APIs do when records share a timestamp.
- Only orders updated before SIMULATED_NOW are visible, so a daily run sees
  the business grow day by day.

Run: uvicorn pipeline.mock_api.app:app --port 8000
"""

from __future__ import annotations

import base64
import gzip
import json
import os
import random
from bisect import bisect_left, bisect_right
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="Brightvale Store API (mock)", version="1.0")

ORDERS_FILE = Path(os.getenv("ORDERS_FILE", "data/generated/store_api/orders.jsonl.gz"))
FAULT_RATE = float(os.getenv("FAULT_RATE", "0.03"))
_rng = random.Random(int(os.getenv("FAULT_SEED", "7")))


@lru_cache(maxsize=1)
def _orders() -> tuple[list[str], list[dict]]:
    with gzip.open(ORDERS_FILE, "rt", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    rows.sort(key=lambda o: (o["updated_at"], o["order_id"]))
    return [o["updated_at"] for o in rows], rows


def _encode(pos: int) -> str:
    return base64.urlsafe_b64encode(str(pos).encode()).decode()


def _decode(cursor: str) -> int:
    try:
        return int(base64.urlsafe_b64decode(cursor.encode()).decode())
    except Exception as e:
        raise HTTPException(400, "bad cursor") from e


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/v1/orders")
def list_orders(
    updated_since: str = Query("1970-01-01T00:00:00Z", description="ISO timestamp, exclusive"),
    page_size: int = Query(500, ge=1, le=1000),
    cursor: str | None = None,
    as_of: str | None = Query(None, description="Override SIMULATED_NOW for this call"),
) -> dict:
    if FAULT_RATE and _rng.random() < FAULT_RATE:
        raise HTTPException(503, "upstream busy, retry later")
    keys, rows = _orders()
    now = as_of or os.getenv("SIMULATED_NOW", "2099-01-01T00:00:00Z")
    end = bisect_right(keys, now)
    start = _decode(cursor) if cursor else bisect_right(keys, updated_since)
    if cursor and start > 0:
        start -= 1  # overlap: repeat the previous page's last record
    stop = min(start + page_size, end)
    data = rows[start:stop]
    next_cursor = _encode(stop) if stop < end else None
    return {"data": data, "next_cursor": next_cursor, "as_of": now, "count": len(data)}


@app.get("/v1/orders/count")
def count(updated_since: str = "1970-01-01T00:00:00Z", as_of: str | None = None) -> dict:
    keys, _ = _orders()
    now = as_of or os.getenv("SIMULATED_NOW", "2099-01-01T00:00:00Z")
    return {"count": max(0, bisect_right(keys, now) - bisect_left(keys, updated_since))}
