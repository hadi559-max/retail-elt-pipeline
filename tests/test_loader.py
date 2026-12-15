import os

import pytest

from pipeline.load.postgres import _norm, load_new_files, route
from pipeline.storage import LocalStore


@pytest.mark.parametrize("key,table", [
    ("raw/store_orders/extracted_at=1/orders.jsonl.gz", "store_orders"),
    ("landing/distributors/shipments_D01_2026-07.csv", "distributor_shipments"),
    ("landing/distributors/shipments_D05_2026-08_resend.csv", "distributor_shipments"),
    ("landing/marketplace/settlement_2026-07.csv", "marketplace_settlements"),
    ("landing/erp/products.csv", "erp_products"),
    ("landing/crm/field_calls_2026-07.csv", "crm_field_calls"),
    ("landing/crm/promotions.csv", "crm_promotions"),
    ("landing/other/unknown.csv", None),
])
def test_routes(key, table):
    assert route(key) == table


def test_header_aliases_absorb_schema_drift():
    assert _norm("ship_dt") == "ship_date"
    assert _norm(" Ship Date ") == "ship_date"
    assert _norm("Unit-Price") == "unit_price"


@pytest.mark.postgres
@pytest.mark.skipif(not os.getenv("WAREHOUSE_DSN"), reason="set WAREHOUSE_DSN to run against Postgres")
def test_loader_loads_once_and_handles_drift(tmp_path):
    import psycopg

    dsn = os.environ["WAREHOUSE_DSN"]
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("drop schema if exists raw cascade")
    store = LocalStore(tmp_path)
    store.put_bytes("landing/distributors/shipments_D01_2026-05.csv", b"ship_date,sku,quantity\n2026-05-04,BV-IMM-001,3\n")
    store.put_bytes("landing/distributors/shipments_D01_2026-06.csv", b"ship_dt,sku,quantity,new_col\n2026-06-01,BV-IMM-001,2,x\n")
    first = load_new_files(store, dsn)
    assert [r.rows for r in first] == [1, 1]
    assert first[1].new_columns == ["new_col"]
    assert load_new_files(store, dsn) == []  # nothing loads twice
    with psycopg.connect(dsn) as c:
        dates = [r[0] for r in c.execute("select ship_date from raw.distributor_shipments order by 1")]
    assert dates == ["2026-05-04", "2026-06-01"]
