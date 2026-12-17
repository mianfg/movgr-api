import csv
import json
import os
from datetime import date, datetime

from src.cache import get_cached, set_cached
from src.gtfs import _DATA_DIR
from src.services.bus import inspect_parada_upstream

# Busy stops (several lines, day and night services), checked against Rober every time.
SAMPLE_STOPS = [300, 116, 115, 9, 375, 382]
GTFS_WARN_DAYS = 30
CACHE_KEY = "health:bus"
CACHE_TTL = 30


def _gtfs_days_left() -> int:
    path = os.path.join(_DATA_DIR, "bus", "calendar.txt")
    with open(path, encoding="utf-8-sig") as f:
        end = max(datetime.strptime(r["end_date"], "%Y%m%d").date() for r in csv.DictReader(f))
    return (end - date.today()).days


def check_bus() -> dict:
    """Contrast our parser with Rober's raw HTML.

    Empty stops are normal (night or day services), so emptiness alone never fails:
    it fails when Rober shows rows we do not parse, when the page layout changes,
    when Rober is unreachable, or when the GTFS calendar has expired.
    """
    cached = get_cached(CACHE_KEY)
    if cached:
        return json.loads(cached)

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

    days_left = _gtfs_days_left()
    if days_left < 0:
        problems.append("gtfs_expired")

    with_rows = sum(1 for v in stops.values() if v.get("raw_rows", 0) > 0)
    result = {
        "status": "fail" if problems else "ok",
        "problems": problems,
        "stops_with_arrivals": with_rows,
        "idle": not problems and with_rows == 0,
        "gtfs_days_left": days_left,
        "gtfs_warning": 0 <= days_left < GTFS_WARN_DAYS,
        "stops": stops,
    }
    set_cached(CACHE_KEY, json.dumps(result), CACHE_TTL)
    return result
