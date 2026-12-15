"""Incremental extract from the store orders API into the raw zone.

Each run asks for orders updated after the saved watermark, follows the cursor
until the last page, retries 503s and timeouts with backoff, and writes one
gzipped JSONL batch to `raw/store_orders/`. The watermark moves only after the
batch is safely stored, so a crash mid-run never skips data.

Duplicates from overlapping pages are kept in raw on purpose. Raw stays a
faithful copy of what the source sent; dbt removes them in staging and a test
proves it.
"""

from __future__ import annotations

import gzip
import io
import json
import logging
import os
import time
from datetime import UTC, datetime

import requests

from pipeline.storage import ObjectStore

log = logging.getLogger(__name__)
STATE_KEY = "state/store_orders_watermark.json"
EPOCH = "1970-01-01T00:00:00Z"


class ApiError(RuntimeError):
    pass


def _get_with_retry(session: requests.Session, url: str, params: dict, attempts: int = 6, base_delay: float = 0.5) -> dict:
    for i in range(attempts):
        try:
            r = session.get(url, params=params, timeout=30)
            if r.status_code in (429, 500, 502, 503, 504):
                raise ApiError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r.json()
        except (requests.ConnectionError, requests.Timeout, ApiError) as e:
            if i == attempts - 1:
                raise ApiError(f"giving up after {attempts} attempts: {e}") from e
            delay = base_delay * 2**i
            log.warning("retrying %s in %.1fs (%s)", url, delay, e)
            time.sleep(delay)
    raise AssertionError("unreachable")


def read_watermark(store: ObjectStore) -> str:
    if store.exists(STATE_KEY):
        return json.loads(store.get_bytes(STATE_KEY))["updated_since"]
    return EPOCH


def extract_orders(store: ObjectStore, base_url: str | None = None, as_of: str | None = None,
                   page_size: int = 500, session: requests.Session | None = None) -> dict:
    base_url = (base_url or os.getenv("STORE_API_URL", "http://localhost:8000")).rstrip("/")
    session = session or requests.Session()
    since = read_watermark(store)
    params: dict = {"updated_since": since, "page_size": page_size}
    if as_of:
        params["as_of"] = as_of

    buf = io.BytesIO()
    n_records = n_pages = 0
    high = since
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        cursor = None
        while True:
            if cursor:
                params["cursor"] = cursor
            page = _get_with_retry(session, f"{base_url}/v1/orders", params)
            n_pages += 1
            for rec in page["data"]:
                gz.write((json.dumps(rec, separators=(",", ":")) + "\n").encode())
                high = max(high, rec["updated_at"])
                n_records += 1
            cursor = page.get("next_cursor")
            if not cursor:
                break

    run_ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    key = None
    if n_records:
        key = f"raw/store_orders/extracted_at={run_ts}/orders.jsonl.gz"
        store.put_bytes(key, buf.getvalue())
        store.put_bytes(STATE_KEY, json.dumps({"updated_since": high, "last_key": key}).encode())
    summary = {"key": key, "records": n_records, "pages": n_pages, "from": since, "to": high}
    log.info("store orders extract: %s", summary)
    return summary
