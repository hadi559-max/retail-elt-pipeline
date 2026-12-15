import pytest
from fastapi.testclient import TestClient

import pipeline.mock_api.app as api


@pytest.fixture
def client(orders_file, monkeypatch):
    monkeypatch.setattr(api, "ORDERS_FILE", orders_file)
    monkeypatch.setattr(api, "FAULT_RATE", 0.0)
    api._orders.cache_clear()
    yield TestClient(api.app)
    api._orders.cache_clear()


def test_pages_overlap_by_one_record(client):
    first = client.get("/v1/orders", params={"page_size": 4}).json()
    second = client.get("/v1/orders", params={"page_size": 4, "cursor": first["next_cursor"]}).json()
    assert first["data"][-1] == second["data"][0]  # the planted overlap


def test_as_of_hides_future_versions(client):
    r = client.get("/v1/orders", params={"as_of": "2026-01-05T23:59:59Z"}).json()
    assert [o["order_id"] for o in r["data"]] == ["SO-1", "SO-2", "SO-3", "SO-4", "SO-5"]
    assert r["next_cursor"] is None


def test_updated_since_returns_the_late_return(client):
    r = client.get("/v1/orders", params={"updated_since": "2026-01-10T00:00:00Z"}).json()
    assert [(o["order_id"], o["status"]) for o in r["data"]] == [("SO-3", "returned")]


def test_fault_injection_returns_503(client, monkeypatch):
    monkeypatch.setattr(api, "FAULT_RATE", 1.0)
    assert client.get("/v1/orders").status_code == 503
