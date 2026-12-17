from pathlib import Path

from bs4 import BeautifulSoup

from services.bus import _parse_proximos

FIXTURE = Path(__file__).parent / "fixtures" / "rober_parada.html"


def test_parse_proximos_rober_layout():
    soup = BeautifulSoup(FIXTURE.read_text(encoding="utf-8"), "html.parser")
    proximos = _parse_proximos(soup)
    assert [(p.linea.id, p.minutos) for p in proximos] == [("U3", 0), ("N3", 1), ("21", 4)]


def test_parse_proximos_empty_page():
    assert _parse_proximos(BeautifulSoup("<div class='message'>Sin servicio</div>", "html.parser")) == []


def test_health_bus_endpoint_shape(monkeypatch):
    from fastapi.testclient import TestClient

    from app import app
    from src.services import health

    monkeypatch.setattr(health, "get_cached", lambda _k: None)
    monkeypatch.setattr(health, "set_cached", lambda *_a, **_k: None)
    monkeypatch.setattr(health, "_gtfs_days_left", lambda: 100)
    client = TestClient(app)

    monkeypatch.setattr(
        health, "inspect_parada_upstream", lambda _n: {"layout_ok": True, "raw_rows": 0, "parsed_rows": 0}
    )
    r = client.get("/health/bus")
    assert r.status_code == 200
    assert r.json()["idle"] is True

    monkeypatch.setattr(
        health, "inspect_parada_upstream", lambda _n: {"layout_ok": True, "raw_rows": 3, "parsed_rows": 0}
    )
    r = client.get("/health/bus")
    assert r.status_code == 503
    assert r.json()["status"] == "fail"
    assert "parser_mismatch:300" in r.json()["problems"]

    def boom(_n):
        raise ConnectionError

    monkeypatch.setattr(health, "inspect_parada_upstream", boom)
    r = client.get("/health/bus")
    assert r.status_code == 503
    assert "upstream_unreachable" in r.json()["problems"]


def test_llegadas_includes_gtfs_stop_data(monkeypatch):
    from types import SimpleNamespace

    from src.services import bus

    html = FIXTURE.read_text(encoding="utf-8")
    monkeypatch.setattr(bus, "get_cached", lambda _k: None)
    monkeypatch.setattr(bus, "set_cached", lambda *_a, **_k: None)
    monkeypatch.setattr(bus, "__perform_request", lambda _n: SimpleNamespace(text=html), raising=False)
    result = bus.get_llegadas_parada(300)
    assert result.parada.lat is not None
    assert result.parada.lineas
    assert len(result.proximos) == 3
