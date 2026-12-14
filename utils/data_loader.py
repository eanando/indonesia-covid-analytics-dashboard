"""Pemuat data dengan caching Streamlit. Semua pembacaan file lewat modul ini."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from utils import config
from utils.data_processing import run_preprocessing


def read_clean_csv(path: Path | str = config.CLEAN_CSV) -> pd.DataFrame:
    """Baca ``covid_clean.csv`` dengan tipe yang benar (tanggal -> datetime)."""
    df = pd.read_csv(path, parse_dates=["date"])
    return df.sort_values(["date", "province"], ignore_index=True)


def ensure_processed() -> None:
    """Jalankan preprocessing otomatis jika berkas hasil belum ada."""
    needed = [config.CLEAN_CSV, config.NATIONAL_CSV, config.QUALITY_CSV, config.ANOMALY_CSV, config.AUDIT_JSON]
    if all(p.exists() for p in needed):
        return
    run_preprocessing(config.RAW_CSV, config.PROCESSED_DIR)


@st.cache_data(show_spinner="Memuat dataset…")
def load_clean() -> pd.DataFrame:
    """Dataset provinsi yang sudah dibersihkan."""
    ensure_processed()
    return read_clean_csv(config.CLEAN_CSV)


@st.cache_data(show_spinner=False)
def load_national() -> pd.DataFrame:
    """Data nasional (hanya untuk pembanding; tidak dijumlahkan dengan provinsi)."""
    ensure_processed()
    return pd.read_csv(config.NATIONAL_CSV, parse_dates=["date"])


@st.cache_data(show_spinner=False)
def load_quality_report() -> pd.DataFrame:
    """Laporan kualitas data (38 kolom mentah)."""
    ensure_processed()
    return pd.read_csv(config.QUALITY_CSV)


@st.cache_data(show_spinner=False)
def load_anomaly_log() -> pd.DataFrame:
    """Log anomali per baris."""
    ensure_processed()
    return pd.read_csv(config.ANOMALY_CSV)


@st.cache_data(show_spinner=False)
def load_audit_summary() -> dict:
    """Ringkasan audit (JSON)."""
    ensure_processed()
    return json.loads(config.AUDIT_JSON.read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False)
def load_geojson() -> dict:
    """GeoJSON batas provinsi; setiap fitur memiliki ``id`` = nama provinsi pada dataset."""
    return json.loads(config.GEOJSON_PATH.read_text(encoding="utf-8"))
