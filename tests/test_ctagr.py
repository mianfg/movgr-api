import json
from datetime import date, datetime
from pathlib import Path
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


def test_day_times_picks_the_stop_nucleo_column():
    fixture = json.loads((Path(__file__).parent / "fixtures" / "ctagr_horarios_963.json").read_text())
    planner = ctagr._current_planner(fixture, date(2026, 12, 18))
    assert planner is not None
    destino, horas = ctagr._day_times(planner, 1, "El Chaparral", date(2026, 12, 18).weekday())
    assert destino == "El Chaparral"
    assert horas[0] == "08:15"
    assert "14:15" in horas
    # Saturday: the timetable only runs Monday to Friday
    assert ctagr._day_times(planner, 1, "El Chaparral", date(2026, 12, 19).weekday())[1] == []


def test_day_times_unknown_nucleo_is_none():
    fixture = json.loads((Path(__file__).parent / "fixtures" / "ctagr_horarios_963.json").read_text())
    planner = ctagr._current_planner(fixture, date(2026, 12, 18))
    assert ctagr._day_times(planner, 1, "Nowhere", 0) is None


def test_stop_offset_learns_gap_from_live_services():
    assert ctagr._stop_offset(["14:10", "15:40"], ["14:19"]) == 9
    assert ctagr._stop_offset(["14:23", "16:23"], ["14:17"]) == -6
    assert ctagr._stop_offset(["10:00"], ["14:17"]) == 0


def test_shift_drops_times_that_leave_the_day():
    assert ctagr._shift(["23:55", "00:05", "10:00"], 10) == ["00:15", "10:10"]
