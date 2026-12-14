"""Konfigurasi terpusat: path, palet warna, katalog indikator, dan konstanta domain.

Semua path dibangun relatif terhadap root proyek menggunakan ``pathlib`` sehingga
aplikasi dapat dijalankan dari komputer mana pun tanpa mengubah kode.
"""
from __future__ import annotations

from pathlib import Path

# --------------------------------------------------------------------------- #
# Path
# --------------------------------------------------------------------------- #
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
ASSETS_DIR = ROOT_DIR / "assets"

RAW_CSV = RAW_DIR / "covid_19_indonesia_time_series_all.csv"
CLEAN_CSV = PROCESSED_DIR / "covid_clean.csv"
NATIONAL_CSV = PROCESSED_DIR / "covid_national.csv"
QUALITY_CSV = PROCESSED_DIR / "data_quality_report.csv"
ANOMALY_CSV = PROCESSED_DIR / "anomaly_log.csv"
AUDIT_JSON = PROCESSED_DIR / "audit_summary.json"

GEOJSON_PATH = ASSETS_DIR / "indonesia_provinces.geojson"
CSS_PATH = ASSETS_DIR / "style.css"
LOGO_PATH = ASSETS_DIR / "logo.png"

# --------------------------------------------------------------------------- #
# Identitas aplikasi
# --------------------------------------------------------------------------- #
APP_TITLE = "Indonesia COVID-19 Analytics Dashboard"
APP_SUBTITLE = "Indonesia Health Analytics"
DATA_SOURCE_NOTE = (
    "covid_19_indonesia_time_series_all.csv (data harian COVID-19 Indonesia "
    "tingkat provinsi)"
)

# --------------------------------------------------------------------------- #
# Konstanta domain
# --------------------------------------------------------------------------- #
LEVEL_PROVINCE = "Province"
LEVEL_COUNTRY = "Country"
EXPECTED_PROVINCES = 34

# Ambang minimum kasus kumulatif agar rasio (CFR, recovery) dibandingkan antarprovinsi.
MIN_CASES_FOR_RATIO = 1000

# Kode provinsi BPS (dipakai sebagai kunci penghubung ke GeoJSON).
PROVINCE_CODES: dict[str, int] = {
    "Aceh": 11, "Sumatera Utara": 12, "Sumatera Barat": 13, "Riau": 14,
    "Jambi": 15, "Sumatera Selatan": 16, "Bengkulu": 17, "Lampung": 18,
    "Kepulauan Bangka Belitung": 19, "Kepulauan Riau": 21, "DKI Jakarta": 31,
    "Jawa Barat": 32, "Jawa Tengah": 33, "Daerah Istimewa Yogyakarta": 34,
    "Jawa Timur": 35, "Banten": 36, "Bali": 51, "Nusa Tenggara Barat": 52,
    "Nusa Tenggara Timur": 53, "Kalimantan Barat": 61, "Kalimantan Tengah": 62,
    "Kalimantan Selatan": 63, "Kalimantan Timur": 64, "Kalimantan Utara": 65,
    "Sulawesi Utara": 71, "Sulawesi Tengah": 72, "Sulawesi Selatan": 73,
    "Sulawesi Tenggara": 74, "Gorontalo": 75, "Sulawesi Barat": 76,
    "Maluku": 81, "Maluku Utara": 82, "Papua": 91, "Papua Barat": 92,
}

# Pemetaan nama kolom mentah -> nama kolom bersih (snake_case).
COLUMN_MAP: dict[str, str] = {
    "Date": "date",
    "Location ISO Code": "iso_code",
    "Location": "province",
    "New Cases": "new_cases",
    "New Deaths": "new_deaths",
    "New Recovered": "new_recovered",
    "New Active Cases": "new_active",
    "Total Cases": "total_cases",
    "Total Deaths": "total_deaths",
    "Total Recovered": "total_recovered",
    "Total Active Cases": "total_active",
    "Island": "island",
    "Time Zone": "time_zone",
    "Special Status": "special_status",
    "Total Regencies": "total_regencies",
    "Total Cities": "total_cities",
    "Total Districts": "total_districts",
    "Total Urban Villages": "total_urban_villages",
    "Total Rural Villages": "total_rural_villages",
    "Area (km2)": "area_km2",
    "Population": "population",
    "Population Density": "density",
    "Longitude": "lon",
    "Latitude": "lat",
    "New Cases per Million": "new_cases_pm",
    "Total Cases per Million": "total_cases_pm",
    "New Deaths per Million": "new_deaths_pm",
    "Total Deaths per Million": "total_deaths_pm",
    "Total Deaths per 100rb": "total_deaths_per_100k",
    "Growth Factor of New Cases": "growth_new_cases",
    "Growth Factor of New Deaths": "growth_new_deaths",
}

# Kolom persentase berformat string ("51.28%") pada data mentah.
PERCENT_COLUMNS: dict[str, str] = {
    "Case Fatality Rate": "cfr_raw",
    "Case Recovered Rate": "crr_raw",
}

# --------------------------------------------------------------------------- #
# Palet warna (Premium Healthcare Analytics)
# --------------------------------------------------------------------------- #
COLORS = {
    "navy": "#0B2545",
    "navy_2": "#13315C",
    "teal": "#0F9D9A",
    "teal_dark": "#0B7C7A",
    "cyan": "#22B8CF",
    "green": "#2FA36B",
    "amber": "#E8A33D",
    "red": "#D9534F",
    "slate": "#5B6B7F",
    "grid": "#E3ECF4",
    "bg": "#F3F8FC",
    "card": "#FFFFFF",
}

SERIES_COLORS = {
    "cases": COLORS["teal"],
    "deaths": COLORS["red"],
    "recovered": COLORS["green"],
    "active": COLORS["amber"],
    "ma": COLORS["navy_2"],
}

ISLAND_COLORS = {
    "Sumatera": "#0F9D9A",
    "Jawa": "#13315C",
    "Kalimantan": "#E8A33D",
    "Sulawesi": "#22B8CF",
    "Nusa Tenggara": "#2FA36B",
    "Maluku": "#9B6BCC",
    "Papua": "#D9534F",
}

QUALITATIVE = [
    "#0F9D9A", "#13315C", "#E8A33D", "#D9534F", "#22B8CF",
    "#2FA36B", "#9B6BCC", "#5B6B7F", "#F26B8A", "#7FB800",
]

# --------------------------------------------------------------------------- #
# Katalog indikator
# --------------------------------------------------------------------------- #
# kind:
#   cum        -> nilai kumulatif terakhir yang valid (as-of tanggal akhir)
#   cum_pm     -> nilai kumulatif per sejuta penduduk
#   ratio      -> persentase (num / den) * 100 dari nilai kumulatif valid
#   period     -> jumlah kejadian harian dalam rentang tanggal terpilih
#   period_pm  -> jumlah dalam periode per sejuta penduduk
INDICATORS: dict[str, dict] = {
    "Total Kasus Terkonfirmasi": dict(kind="cum", col="total_cases", unit="kasus", scale="Teal",
        help="Kasus kumulatif sampai tanggal akhir."),
    "Total Kematian": dict(kind="cum", col="total_deaths", unit="jiwa", scale="Reds",
        help="Kematian kumulatif sampai tanggal akhir."),
    "Total Sembuh": dict(kind="cum", col="total_recovered", unit="orang", scale="Greens",
        help="Kesembuhan kumulatif sampai tanggal akhir."),
    "Total Kasus Aktif": dict(kind="cum", col="total_active", unit="kasus", scale="Oranges",
        help="Kasus aktif menurut dataset (Total Kasus - Kematian - Sembuh)."),
    "Total Kasus per Sejuta Penduduk": dict(kind="cum_pm", col="total_cases", unit="per sejuta", scale="Teal",
        help="Kasus kumulatif dibagi populasi, dikali 1.000.000."),
    "Total Kematian per Sejuta Penduduk": dict(kind="cum_pm", col="total_deaths", unit="per sejuta", scale="Reds",
        help="Kematian kumulatif dibagi populasi, dikali 1.000.000."),
    "Case Fatality Rate (%)": dict(kind="ratio", num="total_deaths", den="total_cases", unit="%", scale="Reds",
        help="Total Kematian / Total Kasus x 100 (dihitung ulang; hanya nilai valid)."),
    "Recovery Rate (%)": dict(kind="ratio", num="total_recovered", den="total_cases", unit="%", scale="Greens",
        help="Total Sembuh / Total Kasus x 100 (dihitung ulang; hanya nilai valid)."),
    "Kasus Baru (dalam periode)": dict(kind="period", col="new_cases", unit="kasus", scale="Teal",
        help="Jumlah kasus baru harian dalam rentang tanggal terpilih."),
    "Kematian Baru (dalam periode)": dict(kind="period", col="new_deaths", unit="jiwa", scale="Reds",
        help="Jumlah kematian baru harian dalam rentang tanggal terpilih."),
    "Kasus Baru per Sejuta (dalam periode)": dict(kind="period_pm", col="new_cases", unit="per sejuta", scale="Teal",
        help="Kasus baru dalam periode per sejuta penduduk."),
}
DEFAULT_INDICATOR = "Total Kasus Terkonfirmasi"

ISLAND_ORDER = ["Sumatera", "Jawa", "Kalimantan", "Sulawesi", "Nusa Tenggara", "Maluku", "Papua"]
