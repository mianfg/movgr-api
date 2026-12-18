from datetime import datetime
from zoneinfo import ZoneInfo

from src.models.ctagr import LineaCtagr, LlegadasCtagr, ParadaCtagr, ProximoCtagr
from src.services import ctagr
from src.services.ctagr import _minutes_until
from src.services.live_activity import ctagr_content_state


def test_minutes_until_same_hour():
    now = datetime(2026, 9, 22, 17, 40, tzinfo=ZoneInfo("Europe/Madrid"))
    assert _minutes_until("17:48", now) == 8


def test_minutes_until_wraps_midnight():
    now = datetime(2026, 9, 22, 23, 50, tzinfo=ZoneInfo("Europe/Madrid"))
    assert _minutes_until("00:10", now) == 20


def test_ctagr_content_state_marks_live():
    arrivals = LlegadasCtagr(
        parada=ParadaCtagr(id="0124", nombre="Armilla"),
        proximos=[
            ProximoCtagr(
                linea=LineaCtagr(id="245", color="FFFFFF", text_color="15803d"),
                destino="Granada",
                hora="17:50",
                minutos=10,
                en_ruta=True,
            ),
            ProximoCtagr(
                linea=LineaCtagr(id="245", color="FFFFFF", text_color="15803d"),
                destino="Granada",
                hora="18:20",
                minutos=40,
                en_ruta=False,
            ),
        ],
    )
    state, _ = ctagr_content_state(arrivals, None)
    assert state["kind"] == "ctagr"
    assert state["subtitle"] == "Consorcio · en ruta"
    assert state["rows"][0]["badge"] == "245"
    assert "en ruta" in state["rows"][0]["title"]
    assert "stopNumber" not in state


def test_record_and_past_keeps_gone_services(monkeypatch):
    store: dict[str, str] = {}
    monkeypatch.setattr(ctagr, "kv_get", lambda key: store.get(key))
    monkeypatch.setattr(ctagr, "kv_set", lambda key, value, ttl=0: store.__setitem__(key, value))
    line = LineaCtagr(id="0117", nombre="Granada - P.Cubillas", color="FFFFFF", text_color="15803d")

    def svc(hora):
        return ProximoCtagr(linea=line, destino="Granada", hora=hora, minutos=0, sentido=2)

    tz = ZoneInfo("Europe/Madrid")
    first = datetime(2026, 12, 18, 14, 0, tzinfo=tz)
    assert ctagr._record_and_past("1147", [svc("14:19"), svc("14:52")], first) == []
    later = datetime(2026, 12, 18, 15, 0, tzinfo=tz)
    past = ctagr._record_and_past("1147", [svc("15:15")], later)
    assert [(p.hora, p.minutos) for p in past] == [("14:19", -41), ("14:52", -8)]


def test_record_and_past_ignores_tomorrow_services(monkeypatch):
    store: dict[str, str] = {}
    monkeypatch.setattr(ctagr, "kv_get", lambda key: store.get(key))
    monkeypatch.setattr(ctagr, "kv_set", lambda key, value, ttl=0: store.__setitem__(key, value))
    line = LineaCtagr(id="0117", color="FFFFFF", text_color="15803d")
    now = datetime(2026, 12, 18, 23, 50, tzinfo=ZoneInfo("Europe/Madrid"))
    item = ProximoCtagr(linea=line, destino="Granada", hora="00:30", minutos=40, sentido=2)
    assert ctagr._record_and_past("1147", [item], now) == []
    assert store == {}
