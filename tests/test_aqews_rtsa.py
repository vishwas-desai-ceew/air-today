"""RTSA - Delhi (real-time source apportionment) from the AQEWS home page, and
the date-keyed archives that keep each day's DSS and RTSA estimate. Fixture
trimmed from the live page on 3 Dec 2026."""
from datetime import date
from pathlib import Path

import pytest

from ingestion import aqews
from ingestion.json_store import read_json

FIX = Path(__file__).parent / "fixtures"
RTSA_HTML = (FIX / "aqews_home_rtsa_2026_12_03.html").read_text()
NO_RTSA_HTML = (FIX / "aqews_home_cards_2026_11_10.html").read_text()


def test_rtsa_days_and_shares():
    rt = aqews.extract_rtsa(RTSA_HTML)
    assert [d["date"] for d in rt["days"]] == [
        "2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01", "2026-12-02"]
    assert rt["latest_date"] == "2026-12-02"
    for d in rt["days"]:
        assert round(sum(s["percent"] for s in d["sources"]), 1) == pytest.approx(100, abs=0.5)
    first = rt["days"][0]
    assert first["sources"][0] == {"source": "Secondary Organic", "percent": 28.25, "sd": 7.43, "colour": "#4ebeee"}


def test_rtsa_flags_the_day_in_progress():
    days = aqews.extract_rtsa(RTSA_HTML)["days"]
    assert [d["partial"] for d in days] == [False] * 5 + [True]
    assert days[-1]["partial_note"] == "Only from 1 AM to 9 AM"


def test_secondary_inorganic_breakdown_adds_up():
    d = aqews.extract_rtsa(RTSA_HTML)["days"][0]
    inorganic = next(s["percent"] for s in d["sources"] if s["source"] == "Secondary Inorganic")
    assert sum(c["percent"] for c in d["secondary_inorganic"]) == pytest.approx(inorganic, abs=0.05)


def test_page_without_rtsa_data_raises():
    # The 10 Nov page said "Real-time source contribution data is not available right now."
    with pytest.raises(ValueError):
        aqews.extract_rtsa(NO_RTSA_HTML)


def test_archive_keeps_past_days_and_fills_in_partial_ones(tmp_path):
    path = tmp_path / "rtsa_archive.json"
    aqews.archive_by_date(path, {"2026-12-01": {"partial": False, "v": 1}, "2026-12-02": {"partial": True, "v": 1}})
    # next day's run: 1 Dec has dropped off the page, 2 Dec is now complete, 3 Dec partial
    aqews.archive_by_date(path, {"2026-12-02": {"partial": False, "v": 2}, "2026-12-03": {"partial": True, "v": 2}})
    arc = read_json(path)
    assert list(arc) == ["2026-12-01", "2026-12-02", "2026-12-03"]
    assert arc["2026-12-01"]["v"] == 1 and arc["2026-12-02"] == {"partial": False, "v": 2}
    # a partial fetch never replaces a complete day
    aqews.archive_by_date(path, {"2026-12-02": {"partial": True, "v": 3}})
    assert read_json(path)["2026-12-02"]["v"] == 2


def test_dss_archive_is_one_entry_per_date(tmp_path):
    path = tmp_path / "dss_archive.json"
    sa = aqews.extract_source_apportionment(NO_RTSA_HTML, ref=date(2026, 11, 10))
    aqews.archive_by_date(path, {sa["date"]: sa})
    aqews.archive_by_date(path, {"2026-11-09": {**sa, "date": "2026-11-09"}})
    assert list(read_json(path)) == ["2026-11-08", "2026-11-09"]
