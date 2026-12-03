import base64
from urllib.parse import quote

AQI_BINS = [0, 50, 100, 200, 300, 400, 500]
AQI_LABELS = ["Good", "Satisfactory", "Moderate", "Poor", "Very Poor", "Severe"]


# cpcb.gov.in moved to a new site in late 2026. Files are now served by an API
# that takes the storage path base64-encoded in `code`; a missing file returns
# 403 with a JSON body rather than 404. The old /upload/Downloads/ tree still
# answers on oldwebsite.cpcb.gov.in, which we keep as a fallback mirror.
CPCB_FILES_API = "https://cpcb.gov.in/backend/api/public-files"
CPCB_LEGACY_DOWNLOADS = "https://oldwebsite.cpcb.gov.in/upload/Downloads"


def cpcb_file_url(storage_path: str) -> str:
    """New-site download link for a storage path such as
    'daily_aqi_bulletin/AQI_Bulletin_20261202.pdf'."""
    code = base64.b64encode(storage_path.encode()).decode()
    return f"{CPCB_FILES_API}?code={quote(code, safe='')}"


def build_cpcb_urls(reqd_date: str) -> tuple[str, str]:
    """reqd_date format: YYYY_MM_DD. Returns (ncr_url, national_url) on the
    current cpcb.gov.in site."""
    ncr = cpcb_file_url(f"daily_aqi_bulletin_delhi_ncr/NCR_AQI_Bulletin_{reqd_date}.pdf")
    national = cpcb_file_url(f"daily_aqi_bulletin/AQI_Bulletin_{reqd_date.replace('_', '')}.pdf")
    return ncr, national


def build_legacy_cpcb_urls(reqd_date: str) -> tuple[str, str]:
    """Same two bulletins at their pre-2026 paths, now on oldwebsite.cpcb.gov.in."""
    ncr = f"{CPCB_LEGACY_DOWNLOADS}/Delhi-NCR/NCR_AQI_Bulletin_{reqd_date}.pdf"
    national = f"{CPCB_LEGACY_DOWNLOADS}/AQI_Bulletin_{reqd_date.replace('_', '')}.pdf"
    return ncr, national


def aqi_category(aqi) -> str | None:
    """CPCB National AQI category for a numeric index value."""
    try:
        value = float(aqi)
    except (TypeError, ValueError):
        return None
    for upper, label in zip(AQI_BINS[1:], AQI_LABELS):
        if value <= upper:
            return label
    return AQI_LABELS[-1]
