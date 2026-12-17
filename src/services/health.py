import csv
import json
import os
from collections.abc import Callable
from datetime import date, datetime

from src.cache import get_cached, set_cached
from src.gtfs import _DATA_DIR
from src.services import ctagr as ctagr_service
from src.services import metro as metro_service
from src.services.bus import inspect_parada_upstream

# Busy stops (several lines, day and night services), checked against Rober every time.
SAMPLE_STOPS = [300, 116, 115, 9, 375, 382]
GTFS_WARN_DAYS = 30
CACHE_TTL = 30
MIN_LINEAS_CTAGR = 10
MIN_PARADAS_CTAGR = 100


def _gtfs_days_left(feed: str) -> int:
    path = os.path.join(_DATA_DIR, feed, "calendar.txt")
    with open(path, encoding="utf-8-sig") as f:
        end = max(datetime.strptime(r["end_date"], "%Y%m%d").date() for r in csv.DictReader(f))
    return (end - date.today()).days


def _gtfs(feed: str, problems: list[str], *, fatal: bool = True) -> dict:
    """GTFS freshness. Metro only uses stops and shapes (not the calendar), so there it is a warning."""
    days_left = _gtfs_days_left(feed)
    expired = days_left < 0
    if expired and fatal:
        problems.append("gtfs_expired")
    return {
        "gtfs_days_left": days_left,
        "gtfs_warning": expired or days_left < GTFS_WARN_DAYS,
    }


def _finish(problems: list[str], extra: dict) -> dict:
    return {"status": "fail" if problems else "ok", "problems": problems, **extra}


def check_bus() -> dict:
    """Contrast our parser with Rober's raw HTML.

    Empty stops are normal (night or day services), so emptiness alone never fails:
    it fails when Rober shows rows we do not parse, when the page layout changes,
    when Rober is unreachable, or when the GTFS calendar has expired.
    """
    problems: list[str] = []
    stops: dict[str, dict] = {}
    unreachable = 0
    for stop in SAMPLE_STOPS:
        try:
            info = inspect_parada_upstream(stop)
        except Exception as e:  # noqa: BLE001
            unreachable += 1
            stops[str(stop)] = {"error": type(e).__name__}
            continue
        stops[str(stop)] = info
        if not info["layout_ok"]:
            problems.append(f"layout_changed:{stop}")
        elif info["parsed_rows"] < info["raw_rows"]:
            problems.append(f"parser_mismatch:{stop}")

    if unreachable == len(SAMPLE_STOPS):
        problems.append("upstream_unreachable")

    gtfs = _gtfs("bus", problems)
    with_rows = sum(1 for v in stops.values() if v.get("raw_rows", 0) > 0)
    return _finish(
        problems,
        {
            "stops_with_arrivals": with_rows,
            "idle": not problems and with_rows == 0,
            **gtfs,
            "stops": stops,
        },
    )


def check_metro() -> dict:
    """The live table must have 5 cells per GTFS stop; otherwise rows would silently misalign."""
    problems: list[str] = []
    try:
        info = metro_service.inspect_upstream()
    except Exception as e:  # noqa: BLE001
        info = {"error": type(e).__name__}
        problems.append("upstream_unreachable")
    else:
        if not info["layout_ok"]:
            problems.append("layout_changed")
    return _finish(problems, {**_gtfs("metro", problems, fatal=False), "upstream": info})


def check_ctagr() -> dict:
    """The Consorcio (CTAN) API must answer and keep the fields we use. Live GPS is informational."""
    problems: list[str] = []
    try:
        info = ctagr_service.inspect_upstream()
    except Exception as e:  # noqa: BLE001
        info = {"error": type(e).__name__}
        problems.append("upstream_unreachable")
    else:
        if not info["layout_ok"]:
            problems.append("layout_changed")
        elif info["lineas"] < MIN_LINEAS_CTAGR or info["paradas"] < MIN_PARADAS_CTAGR:
            problems.append("network_too_small")
    return _finish(problems, {"upstream": info})


CHECKS: dict[str, Callable[[], dict]] = {"bus": check_bus, "metro": check_metro, "ctagr": check_ctagr}


def run_check(name: str) -> dict:
    """Run one check, cached briefly so monitors never hammer the upstream sites."""
    key = f"health:{name}"
    cached = get_cached(key)
    if cached:
        return json.loads(cached)
    result = CHECKS[name]()
    set_cached(key, json.dumps(result), CACHE_TTL)
    return result


def run_all() -> dict:
    results = {name: run_check(name) for name in CHECKS}
    failing = [name for name, r in results.items() if r["status"] != "ok"]
    return {"status": "fail" if failing else "ok", "failing": failing, **results}
