import pytest
from fastapi.testclient import TestClient

from app import app
from src.services import health

client = TestClient(app)


@pytest.fixture(autouse=True)
def _no_cache_no_network(monkeypatch):
    monkeypatch.setattr(health, "get_cached", lambda _k: None)
    monkeypatch.setattr(health, "set_cached", lambda *_a, **_k: None)
    monkeypatch.setattr(health, "_gtfs_days_left", lambda _feed: 100)
    monkeypatch.setattr(health.metro_service, "inspect_upstream", lambda: {"layout_ok": True})
    monkeypatch.setattr(
        health.ctagr_service,
        "inspect_upstream",
        lambda: {"layout_ok": True, "lineas": 75, "paradas": 851, "live_gps": "ok"},
    )
    monkeypatch.setattr(
        health, "inspect_parada_upstream", lambda _n: {"layout_ok": True, "raw_rows": 0, "parsed_rows": 0}
    )


def test_all_ok_and_idle_bus_is_not_a_failure():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["bus"]["idle"] is True


def test_bus_parser_mismatch_fails(monkeypatch):
    monkeypatch.setattr(
        health, "inspect_parada_upstream", lambda _n: {"layout_ok": True, "raw_rows": 3, "parsed_rows": 0}
    )
    r = client.get("/health/bus")
    assert r.status_code == 503
    assert "parser_mismatch:300" in r.json()["problems"]
    assert client.get("/health").json()["failing"] == ["bus"]


def test_bus_upstream_down_fails(monkeypatch):
    def boom(_n):
        raise ConnectionError

    monkeypatch.setattr(health, "inspect_parada_upstream", boom)
    assert "upstream_unreachable" in client.get("/health/bus").json()["problems"]


def test_metro_layout_change_fails(monkeypatch):
    monkeypatch.setattr(health.metro_service, "inspect_upstream", lambda: {"layout_ok": False})
    r = client.get("/health/metro")
    assert r.status_code == 503
    assert r.json()["problems"] == ["layout_changed"]


def test_metro_expired_gtfs_only_warns(monkeypatch):
    monkeypatch.setattr(health, "_gtfs_days_left", lambda _feed: -5)
    r = client.get("/health/metro")
    assert r.status_code == 200
    assert r.json()["gtfs_warning"] is True


def test_bus_expired_gtfs_fails(monkeypatch):
    monkeypatch.setattr(health, "_gtfs_days_left", lambda _feed: -5)
    assert "gtfs_expired" in client.get("/health/bus").json()["problems"]


def test_ctagr_down_fails(monkeypatch):
    def boom():
        raise ConnectionError

    monkeypatch.setattr(health.ctagr_service, "inspect_upstream", boom)
    assert client.get("/health/ctagr").status_code == 503
