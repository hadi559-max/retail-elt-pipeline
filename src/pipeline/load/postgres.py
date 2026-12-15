"""Load raw and landed files into the warehouse `raw` schema.

Design choices a reviewer should see:
- Every column lands as text. Typing happens in dbt staging, where a bad value
  fails a test with a clear message instead of crashing the load at 3 a.m.
- A manifest table records each file key with its row count and SHA-256, so a
  rerun never loads the same file twice.
- Header aliases absorb known schema drift (a partner renaming `ship_date` to
  `ship_dt`). A column nobody has seen before is added as a new text column
  and logged, rather than failing the run.
- Each row keeps `_source_key` and `_loaded_at`, so any number in a report can
  be traced back to the file it came from.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import io
import logging
import os
import re
from dataclasses import dataclass

import psycopg
from psycopg import sql

from pipeline.storage import ObjectStore

log = logging.getLogger(__name__)

HEADER_ALIASES = {"ship_dt": "ship_date", "shipdate": "ship_date", "sku_code": "sku"}

# key pattern -> raw table
ROUTES: list[tuple[str, str]] = [
    (r"^raw/store_orders/.+\.jsonl\.gz$", "store_orders"),
    (r"^landing/distributors/shipments_.+\.csv$", "distributor_shipments"),
    (r"^landing/marketplace/settlement_.+\.csv$", "marketplace_settlements"),
    (r"^landing/crm/field_calls_.+\.csv$", "crm_field_calls"),
    (r"^landing/wms/inventory_.+\.csv$", "wms_inventory"),
    (r"^landing/erp/(?P<name>[a-z_]+)\.csv$", "erp_{name}"),
    (r"^landing/crm/(?P<name>[a-z_]+)\.csv$", "crm_{name}"),
]


def dsn_from_env() -> str:
    return os.getenv("WAREHOUSE_DSN", "postgresql://postgres@localhost:5432/shop")


def route(key: str) -> str | None:
    for pattern, table in ROUTES:
        m = re.match(pattern, key)
        if m:
            return table.format(**m.groupdict())
    return None


def _norm(col: str) -> str:
    c = re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_")
    return HEADER_ALIASES.get(c, c)


@dataclass
class LoadResult:
    key: str
    table: str
    rows: int
    new_columns: list[str]


def ensure_schema(conn: psycopg.Connection) -> None:
    conn.execute("create schema if not exists raw")
    conn.execute(
        """create table if not exists raw._load_manifest (
               source_key text primary key,
               target_table text not null,
               row_count integer not null,
               sha256 text not null,
               source_columns text,
               loaded_at timestamptz not null default now())"""
    )
    conn.execute(
        """create table if not exists raw.store_orders (
               payload jsonb not null,
               _source_key text not null,
               _loaded_at timestamptz not null default now())"""
    )


def _ensure_text_table(conn: psycopg.Connection, table: str, columns: list[str]) -> list[str]:
    conn.execute(
        sql.SQL("create table if not exists raw.{} (_source_key text not null, _loaded_at timestamptz not null default now())").format(
            sql.Identifier(table)
        )
    )
    existing = {r[0] for r in conn.execute(
        "select column_name from information_schema.columns where table_schema='raw' and table_name=%s", (table,))}
    added = []
    for c in columns:
        if c not in existing:
            conn.execute(sql.SQL("alter table raw.{} add column {} text").format(sql.Identifier(table), sql.Identifier(c)))
            added.append(c)
    return added


def _load_csv(conn: psycopg.Connection, key: str, table: str, data: bytes) -> tuple[int, list[str], str]:
    text = data.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))
    original = next(reader)
    header = [_norm(h) for h in original]
    if len(set(header)) != len(header):
        raise ValueError(f"{key}: duplicate column names after normalising: {header}")
    added = _ensure_text_table(conn, table, header)
    if added and conn.execute(sql.SQL("select exists(select 1 from raw.{})").format(sql.Identifier(table))).fetchone()[0]:
        log.warning("schema change in %s: new columns %s (from %s)", table, added, key)
    cols = sql.SQL(", ").join(sql.Identifier(c) for c in [*header, "_source_key"])
    n = 0
    with conn.cursor().copy(sql.SQL("copy raw.{} ({}) from stdin").format(sql.Identifier(table), cols)) as cp:
        for row in reader:
            if not any(row):
                continue
            cp.write_row([v if v != "" else None for v in row] + [key])
            n += 1
    return n, added, ",".join(original)


def _load_jsonl(conn: psycopg.Connection, key: str, data: bytes) -> int:
    n = 0
    with conn.cursor().copy("copy raw.store_orders (payload, _source_key) from stdin") as cp:
        for line in gzip.decompress(data).decode().splitlines():
            if line.strip():
                cp.write_row([line, key])
                n += 1
    return n


def load_new_files(store: ObjectStore, dsn: str | None = None, prefixes: tuple[str, ...] = ("raw/", "landing/")) -> list[LoadResult]:
    results: list[LoadResult] = []
    with psycopg.connect(dsn or dsn_from_env(), autocommit=False) as conn:
        ensure_schema(conn)
        conn.commit()
        done = {r[0] for r in conn.execute("select source_key from raw._load_manifest")}
        for prefix in prefixes:
            for key in store.list_keys(prefix):
                table = route(key)
                if table is None or key in done:
                    continue
                data = store.get_bytes(key)
                try:
                    if table == "store_orders":
                        n, added, cols = _load_jsonl(conn, key, data), [], None
                    else:
                        n, added, cols = _load_csv(conn, key, table, data)
                    conn.execute(
                        "insert into raw._load_manifest (source_key, target_table, row_count, sha256, source_columns)"
                        " values (%s,%s,%s,%s,%s)",
                        (key, table, n, hashlib.sha256(data).hexdigest(), cols),
                    )
                    conn.commit()  # one transaction per file: a bad file never half-loads
                except Exception:
                    conn.rollback()
                    log.exception("failed to load %s", key)
                    raise
                results.append(LoadResult(key, table, n, added))
    log.info("loaded %d files, %d rows", len(results), sum(r.rows for r in results))
    return results
