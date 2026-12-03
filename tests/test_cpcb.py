from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from ingestion import cpcb

FIXTURES = Path(__file__).parent / "fixtures"


def test_ncr_bulletin_finds_delhi_on_page_two():
    # Delhi is listed as District="OuterNorth", City/Town="Delhi" on page 2
    entry = cpcb.parse_bulletin((FIXTURES / "cpcb_ncr_2026_10_26.pdf").read_bytes(), date(2026, 10, 26))
    assert entry == {"date": "2026-10-26", "aqi": 174, "category": "Moderate",
                     "pollutant": "PM2.5, PM10", "stations": ""}


def test_national_bulletin_fallback_reads_split_subscripts_and_stations():
    entry = cpcb.parse_bulletin((FIXTURES / "cpcb_national_2026_10_25.pdf").read_bytes(), date(2026, 10, 25))
    assert entry["aqi"] == 153
    assert entry["pollutant"] == "PM10"   # cell text is "PM\n10"
    assert entry["stations"] == "52/59"


def test_stale_bulletin_is_rejected():
    with pytest.raises(ValueError, match="dated 2026-10-26"):
        cpcb.parse_bulletin((FIXTURES / "cpcb_ncr_2026_10_26.pdf").read_bytes(), date(2026, 10, 25))


@pytest.mark.parametrize("raw, expected", [
    ("PM2.5, PM10", "PM2.5, PM10"),
    ("PM\n2.5, PM\n10", "PM2.5, PM10"),
    ("OZONE,PM10", "PM10, O3"),
    ("O3", "O3"),
    ("PM10", "PM10"),          # the old substring matcher returned "PM2.5, PM10" here
    ("NO2", "NO2"),
    ("", ""),
    (None, ""),
])
def test_normalise_pollutants(raw, expected):
    assert cpcb.normalise_pollutants(raw) == expected


def test_upsert_replaces_a_failed_day(tmp_path):
    csv_path = tmp_path / "aqi.csv"
    pd.DataFrame([{"date": "2026-10-25", "aqi": None, "category": None, "pollutant": None}]).to_csv(csv_path, index=False)
    cpcb.upsert_aqi({"date": "2026-10-25", "aqi": 153, "category": "Moderate", "pollutant": "PM10",
                     "stations": "", "source": "test"}, csv_path)
    cpcb.upsert_aqi({"date": "2026-10-24", "aqi": 191, "category": "Moderate", "pollutant": "PM2.5",
                     "stations": "", "source": "test"}, csv_path)
    df = pd.read_csv(csv_path)
    assert list(df["date"]) == ["2026-10-24", "2026-10-25"]
    assert list(df["aqi"]) == [191, 153]
    assert list(df.columns) == cpcb.CSV_COLUMNS


# ------------------------------------------------- new cpcb.gov.in file API --
def test_bulletin_urls_match_new_cpcb_site():
    from ingestion.cpcb_common import build_cpcb_urls
    ncr, national = build_cpcb_urls("2026_12_02")
    # national link copied from cpcb.gov.in's AQI bulletin page
    assert national == ("https://cpcb.gov.in/backend/api/public-files?code="
                        "ZGFpbHlfYXFpX2J1bGxldGluL0FRSV9CdWxsZXRpbl8yMDI2MTIwMi5wZGY%3D")
    # path returned by /backend/api/today-delhi-ncr-aqi-bulletin-report
    assert ncr == ("https://cpcb.gov.in/backend/api/public-files?code="
                   "ZGFpbHlfYXFpX2J1bGxldGluX2RlbGhpX25jci9OQ1JfQVFJX0J1bGxldGluXzIwMjZfMTJfMDIucGRm")


def _fake_get(responses):
    calls = []

    def fake(url, **_):
        calls.append(url)
        result = next((v for k, v in responses.items() if k in url), None)
        if isinstance(result, Exception):
            raise result
        return result
    return fake, calls


def test_fetch_prefers_new_site_ncr(monkeypatch):
    fake, calls = _fake_get({"public-files": b"%PDF-new"})
    monkeypatch.setattr(cpcb, "_get", fake)
    assert cpcb.fetch_bulletin(date(2026, 12, 2)) == (b"%PDF-new", "CPCB NCR bulletin")
    assert len(calls) == 1


def test_fetch_falls_back_to_old_site_then_national(monkeypatch):
    # new NCR missing (403 -> None), old site has it
    fake, calls = _fake_get({"oldwebsite": b"%PDF-old"})
    monkeypatch.setattr(cpcb, "_get", fake)
    assert cpcb.fetch_bulletin(date(2026, 12, 2)) == (b"%PDF-old", "CPCB NCR bulletin")
    assert "oldwebsite" in calls[-1] and "Delhi-NCR" in calls[-1]


def test_dead_old_site_does_not_block_new_national(monkeypatch):
    import requests
    from ingestion.cpcb_common import build_cpcb_urls
    _, national = build_cpcb_urls("2026_12_02")
    fake, _ = _fake_get({national: b"%PDF-nat", "oldwebsite": requests.ConnectionError("gone")})
    monkeypatch.setattr(cpcb, "_get", fake)
    assert cpcb.fetch_bulletin(date(2026, 12, 2)) == (b"%PDF-nat", "CPCB national bulletin")


def test_nothing_published_raises_not_found(monkeypatch):
    import requests
    fake, _ = _fake_get({"oldwebsite": requests.ConnectionError("gone")})
    monkeypatch.setattr(cpcb, "_get", fake)
    with pytest.raises(cpcb.BulletinNotFound):
        cpcb.fetch_bulletin(date(2026, 12, 3))
