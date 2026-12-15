import gzip
import json

import pytest
import requests

from pipeline.extract import store_api
from pipeline.extract.landing import land_drops
from pipeline.storage import LocalStore


class FakeResponse:
    def __init__(self, status: int, body: dict | None = None):
        self.status_code = status
        self._body = body or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class FakeSession:
    """Serves scripted responses in order and records the params it was called with."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append(dict(params or {}))
        return self.responses.pop(0)


def _order(i, ts):
    return {"order_id": f"SO-{i}", "updated_at": ts}


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(store_api.time, "sleep", lambda s: None)


def test_extract_retries_503_then_saves_batch_and_watermark(tmp_path):
    store = LocalStore(tmp_path)
    session = FakeSession([
        FakeResponse(503),
        FakeResponse(200, {"data": [_order(1, "2026-01-01T00:00:00Z"), _order(2, "2026-01-02T00:00:00Z")], "next_cursor": "c1"}),
        FakeResponse(200, {"data": [_order(2, "2026-01-02T00:00:00Z"), _order(3, "2026-01-03T00:00:00Z")], "next_cursor": None}),
    ])
    out = store_api.extract_orders(store, base_url="http://api", session=session)
    assert out["records"] == 4  # the overlap copy is kept in raw on purpose
    assert store_api.read_watermark(store) == "2026-01-03T00:00:00Z"
    lines = gzip.decompress(store.get_bytes(out["key"])).decode().splitlines()
    assert [json.loads(x)["order_id"] for x in lines] == ["SO-1", "SO-2", "SO-2", "SO-3"]
    assert session.calls[-1]["cursor"] == "c1"


def test_next_run_starts_from_watermark(tmp_path):
    store = LocalStore(tmp_path)
    store.put_bytes(store_api.STATE_KEY, json.dumps({"updated_since": "2026-01-03T00:00:00Z"}).encode())
    session = FakeSession([FakeResponse(200, {"data": [], "next_cursor": None})])
    out = store_api.extract_orders(store, base_url="http://api", session=session)
    assert session.calls[0]["updated_since"] == "2026-01-03T00:00:00Z"
    assert out["key"] is None and out["records"] == 0


def test_extract_gives_up_after_repeated_failures(tmp_path):
    session = FakeSession([FakeResponse(503)] * 6)
    with pytest.raises(store_api.ApiError):
        store_api.extract_orders(LocalStore(tmp_path), base_url="http://api", session=session)
    assert not LocalStore(tmp_path).exists(store_api.STATE_KEY)  # watermark untouched


def test_land_drops_is_idempotent_and_respects_month_cut_off(tmp_path):
    drops = tmp_path / "drops" / "distributors"
    drops.mkdir(parents=True)
    (drops / "shipments_D01_2026-09.csv").write_text("a\n1\n")
    (drops / "shipments_D01_2026-10.csv").write_text("a\n2\n")
    store = LocalStore(tmp_path / "lake")
    first = land_drops(store, tmp_path / "drops", up_to_month="2026-09")
    assert first["landed"] == ["landing/distributors/shipments_D01_2026-09.csv"]
    second = land_drops(store, tmp_path / "drops")
    assert second == {"landed": ["landing/distributors/shipments_D01_2026-10.csv"], "skipped": 1}
