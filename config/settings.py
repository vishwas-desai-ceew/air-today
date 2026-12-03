from datetime import datetime, time, timedelta
import tempfile
from pathlib import Path

import pytz

# The CPCB/IMD bulletin is published daily around 18:00 IST. Before this
# cutoff, "today" still refers to yesterday's bulletin data. This was
# previously reimplemented independently in 4 places with 3 different
# (partly wrong) values - this is the single source of truth now.
EFFECTIVE_DATE_CUTOFF = time(17, 57)  # 5:57 PM IST

IST = pytz.timezone("Asia/Kolkata")

# ---- Paths: every module used to recompute these on its own ----
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

CPCB_AQI_CSV = DATA_DIR / "delhi_aqi_cpcb.csv"
ARCHIVE_JSON = DATA_DIR / "archive.json"
GRAP_DIR = DATA_DIR / "grap"  # one JSON per winter season, written by ingestion/grap_orders.py
ARCHIVE_TEMP = DATA_DIR / "archive_temp.json"
INSIGHTS_JSON = DATA_DIR / "insights_today.json"
MISSING_FORECAST_DAYS = DATA_DIR / "missing_forecast_days.txt"
METEO_HOURLY_CSV = DATA_DIR / "meteo_api_hourly.csv"
AQEWS_AQI_CSV = DATA_DIR / "AQEWS_AQI_forecast.csv"
AQEWS_PM25_CSV = DATA_DIR / "AQEWS_PM25_forecast.csv"
AQEWS_PM10_CSV = DATA_DIR / "AQEWS_PM10_forecast.csv"
AQEWS_BULLETIN_JSON = DATA_DIR / "aqews_bulletin.json"  # full text of the day's AQEWS bulletin
AQEWS_CATEGORY_CSV = DATA_DIR / "AQI_forecast_category.csv"
VENTILATION_CSV = DATA_DIR / "ventilation_index_forecast.csv"
AQEWS_BULLETIN_DAYS_CSV = DATA_DIR / "aqews_bulletin_days.csv"  # day cards: sky, temps, wind, MD, VI
AQEWS_SOURCES_JSON = DATA_DIR / "aqews_source_apportionment.json"  # DSS shares of Delhi PM2.5
AQEWS_RTSA_JSON = DATA_DIR / "aqews_rtsa.json"  # RTSA Delhi: source-type shares, every date AQEWS shows
# Day-by-day history of both source apportionments, keyed by date. The files
# above hold only the latest run; these keep every day ingestion/aqews.py has seen.
AQEWS_DSS_ARCHIVE_JSON = DATA_DIR / "aqews_dss_archive.json"
AQEWS_RTSA_ARCHIVE_JSON = DATA_DIR / "aqews_rtsa_archive.json"
AQEWS_STATIONS_JSON = DATA_DIR / "aqews_station_aqi.json"  # AQEWS "Live station AQI" ticker (CPCB stations)
# Paddy residue burning events from the ICAR-IARI CREAMS daily bulletin (ingestion/creams.py).
CREAMS_FIRES_CSV = DATA_DIR / "creams_fires.csv"  # date, state, events (every season 2020 onwards)
CREAMS_EVENTS_CSV = DATA_DIR / "creams_fire_events.csv"  # one row per fire: district, lat/lon, satellite, FRP
CREAMS_BULLETIN_JSON = DATA_DIR / "creams_bulletin.json"  # latest bulletin: number, dates, URL, highlights
# The states the headline counts (Overview card, Key insights, daily update) cover.
CREAMS_HEADLINE_STATES = ["Punjab", "Haryana"]
IMD_BULLETIN_PDF = DATA_DIR / "imd_bulletin_today.pdf"
PIPELINE_STATUS_JSON = DATA_DIR / "pipeline_status.json"
# Delhi hourly PM2.5 / PM10, in the shape signalsfunc returns (observation_hour_start,
# PM25[, PM10]). A sample file for now; the pipeline will write the live one here.
SIGNALS_HOURLY_CSV = DATA_DIR / "signalsfunc_pm25_sample_data.csv"
# Live Delhi hourly PM2.5 + PM10 from signalsfunc.read_cpcb (Earthmetry), refreshed at
# most once an hour by ingestion/cpcb_hourly.py. The sample file above is the fallback.
CPCB_HOURLY_CACHE = Path(tempfile.gettempdir()) / "aq_winter_cpcb_delhi_hourly.csv"

# ---- Location + upstream URLs ----
DELHI_LAT, DELHI_LON = 28.6448, 77.216721

AQEWS_HOME_URL = "https://ews.tropmet.res.in/"
AQEWS_10DAY_URL = "https://ews.tropmet.res.in/10_days_forecast.php"
IMD_BULLETIN_URL = "https://nwp.imd.gov.in/silam/aqbulletin.pdf"
CREAMS_PAGE_URL = "https://creams.iari.res.in/?page_id=1123"
OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

HTTP_HEADERS = {"User-Agent": "CEEW-AirToday/1.0 (+https://www.ceew.in)"}


def has_cpcb_bulletin(day, csv_path=None) -> bool:
    """True when data/delhi_aqi_cpcb.csv already holds an AQI value for `day`."""
    import csv
    try:
        with open(csv_path or CPCB_AQI_CSV, newline="") as f:
            return any(r.get("date") == day.isoformat() and (r.get("aqi") or "").strip()
                       for r in csv.DictReader(f))
    except OSError:
        return False


def effective_today(now=None, csv_path=None):
    """The date whose CPCB bulletin is "today's": the calendar date once its
    bulletin has been fetched (CPCB now publishes around 16:00 IST) or after
    the cutoff, the previous day before that."""
    now = now or datetime.now(IST)
    if now.time() >= EFFECTIVE_DATE_CUTOFF or has_cpcb_bulletin(now.date(), csv_path):
        return now.date()
    return (now - timedelta(days=1)).date()
