"""Fungsi format angka, persentase, dan tanggal bergaya Indonesia."""
from __future__ import annotations

import math
from datetime import date, datetime

import pandas as pd

_MONTHS_ID = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
_DASH = "–"


def _is_missing(x) -> bool:
    """True jika ``x`` kosong (None/NaN/NaT)."""
    if x is None:
        return True
    try:
        return bool(pd.isna(x))
    except (TypeError, ValueError):
        return False


def format_int(x) -> str:
    """Format bilangan bulat dengan pemisah ribuan titik: 1250000 -> '1.250.000'."""
    if _is_missing(x):
        return _DASH
    return f"{int(round(float(x))):,}".replace(",", ".")


def format_decimal(x, digits: int = 2) -> str:
    """Format desimal gaya Indonesia: 1234.5 -> '1.234,50'."""
    if _is_missing(x):
        return _DASH
    s = f"{float(x):,.{digits}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def format_percent(x, digits: int = 2) -> str:
    """Format persentase: 2.4567 -> '2,46%'."""
    if _is_missing(x):
        return _DASH
    return f"{format_decimal(x, digits)}%"


def format_compact(x, digits: int = 2) -> str:
    """Format ringkas: 125000 -> '125K', 1250000 -> '1,25M', 1.2e9 -> '1,2B'."""
    if _is_missing(x):
        return _DASH
    value = float(x)
    sign = "-" if value < 0 else ""
    value = abs(value)
    for threshold, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if value >= threshold:
            text = format_decimal(value / threshold, digits).rstrip("0").rstrip(",")
            return f"{sign}{text}{suffix}"
    return f"{sign}{format_int(value)}"


def format_number(x, mode: str = "Lengkap", digits: int = 2) -> str:
    """Format angka sesuai preferensi pengguna ('Lengkap' atau 'Ringkas')."""
    return format_compact(x, digits) if mode == "Ringkas" else format_int(x)


def format_date(d, with_year: bool = True) -> str:
    """Format tanggal: 2021-07-12 -> '12 Jul 2021'."""
    if _is_missing(d):
        return _DASH
    if isinstance(d, str):
        d = pd.to_datetime(d)
    if isinstance(d, (pd.Timestamp, datetime, date)):
        base = f"{d.day} {_MONTHS_ID[d.month - 1]}"
        return f"{base} {d.year}" if with_year else base
    return str(d)


def format_indicator_value(x, unit: str, mode: str = "Lengkap") -> str:
    """Format nilai indikator sesuai satuannya."""
    if _is_missing(x):
        return _DASH
    if unit == "%":
        return format_percent(x, 2)
    if unit == "per sejuta":
        return format_decimal(x, 1)
    return format_number(x, mode)


def safe_ratio(numerator, denominator, scale: float = 100.0):
    """Rasio aman: mengembalikan NaN jika penyebut nol/kosong atau pembilang > penyebut."""
    if _is_missing(numerator) or _is_missing(denominator):
        return math.nan
    if denominator <= 0 or numerator < 0 or numerator > denominator:
        return math.nan
    return float(numerator) / float(denominator) * scale
