import gzip
import json
from pathlib import Path

import pytest


@pytest.fixture
def orders_file(tmp_path: Path) -> Path:
    """Ten order versions, one of them a later return of order SO-3."""
    rows = []
    for i in range(1, 10):
        ts = f"2026-01-0{i}T10:00:00Z"
        rows.append({"order_id": f"SO-{i}", "created_at": ts, "updated_at": ts, "status": "completed",
                     "customer": {"customer_id": "C1", "ship_state": "CA", "ship_zip3": "941"},
                     "shipping_fee": 0.0, "lines": [{"sku": "BV-IMM-001", "quantity": 1, "unit_list_price": 20.0, "unit_discount": 0.0}]})
    rows.append(dict(rows[2], status="returned", updated_at="2026-01-12T09:00:00Z"))
    p = tmp_path / "orders.jsonl.gz"
    with gzip.open(p, "wt") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return p
