"""Pembersihan data (preprocessing) COVID-19 Indonesia.

Prinsip:
* Data mentah di ``data/raw`` tidak pernah diubah.
* Nilai historis tidak diubah secara diam-diam; anomali ditandai (flag) dan didokumentasikan.
* Missing value tidak diisi nol; observasi yang tidak ada tidak dibuat-buat.
* Rasio (CFR, Recovery Rate) dihitung ulang dari nilai kumulatif yang valid.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from utils import config
from utils.data_validation import (
    add_anomaly_flags,
    anomaly_summary,
    build_anomaly_log,
    build_quality_report,
    coverage_by_date,
    incomplete_coverage_report,
    reconcile_national_vs_provincial,
)

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Pembacaan & konversi tipe
# --------------------------------------------------------------------------- #
def read_raw(path: Path | str = config.RAW_CSV) -> pd.DataFrame:
    """Baca CSV mentah (UTF-8 dengan BOM). Memberi pesan jelas jika berkas tidak ada."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"Dataset mentah tidak ditemukan: {path}. Ekstrak 'covid_19_indonesia_time_series_all.csv' "
            f"dari berkas ZIP ke folder data/raw/."
        )
    return pd.read_csv(path, encoding="utf-8-sig")


def parse_percent(series: pd.Series) -> pd.Series:
    """Ubah teks persentase ('51.28%') menjadi float (51.28). Nilai tak valid -> NaN."""
    cleaned = series.astype("string").str.strip().str.rstrip("%").str.replace(",", ".", regex=False)
    return pd.to_numeric(cleaned, errors="coerce").astype("float64")


def normalize_province_name(name: str) -> str:
    """Normalisasi spasi pada nama provinsi (nama resmi dataset dipertahankan)."""
    return " ".join(str(name).split())


def _parse_dates(series: pd.Series) -> pd.Series:
    """Konversi kolom tanggal berformat m/d/YYYY; gagal parsing -> error eksplisit."""
    parsed = pd.to_datetime(series, format="%m/%d/%Y", errors="coerce")
    if parsed.isna().any():
        raise ValueError(f"{int(parsed.isna().sum())} nilai Date tidak dapat dikonversi (format m/d/YYYY).")
    return parsed


def _to_clean_frame(raw_level: pd.DataFrame) -> pd.DataFrame:
    """Rename kolom, konversi tipe, dan hitung ulang rasio untuk satu level wilayah."""
    df = raw_level.copy()
    df["Date"] = _parse_dates(df["Date"])

    for src, dst in config.PERCENT_COLUMNS.items():
        df[dst] = parse_percent(df[src])

    df = df.rename(columns=config.COLUMN_MAP)
    keep = [c for c in config.COLUMN_MAP.values() if c in df.columns] + list(config.PERCENT_COLUMNS.values())
    df = df[keep].copy()

    int_cols = ["new_cases", "new_deaths", "new_recovered", "new_active",
                "total_cases", "total_deaths", "total_recovered", "total_active"]
    for col in int_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    float_cols = [c for c in df.columns if c not in int_cols + ["date", "iso_code", "province", "island",
                                                                  "time_zone", "special_status"]]
    for col in float_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Rasio dihitung ulang dari nilai kumulatif; tidak valid -> NaN (bukan 0).
    tc = df["total_cases"].where(df["total_cases"] > 0)
    cfr = df["total_deaths"] / tc * 100
    crr = df["total_recovered"] / tc * 100
    df["cfr"] = cfr.where(df["total_deaths"] <= df["total_cases"])
    df["crr"] = crr.where(df["total_recovered"] <= df["total_cases"])
    return df


# --------------------------------------------------------------------------- #
# Pembersihan tingkat provinsi & nasional
# --------------------------------------------------------------------------- #
def clean_provincial(raw: pd.DataFrame) -> pd.DataFrame:
    """Bersihkan baris ``Location Level == Province`` dan tambahkan flag anomali serta cakupan."""
    level = raw["Location Level"].astype(str).str.strip()
    prov_raw = raw.loc[level.eq(config.LEVEL_PROVINCE)]
    if prov_raw.empty:
        raise ValueError("Tidak ada baris dengan Location Level == 'Province'.")

    df = _to_clean_frame(prov_raw)
    df["province"] = df["province"].map(normalize_province_name)

    dup = df.duplicated(["date", "province"], keep=False)
    if dup.any():  # tidak ada pada dataset ini; ditangani demi ketahanan
        logger.warning("%d baris duplikat (date, province) ditemukan; baris pertama dipertahankan.", int(dup.sum()))
        df = df.drop_duplicates(["date", "province"], keep="first")

    unknown = sorted(set(df["province"]) - set(config.PROVINCE_CODES))
    if unknown:
        raise ValueError(f"Provinsi tidak dikenali (tidak ada pada tabel kode): {unknown}")
    df["province_code"] = df["province"].map(config.PROVINCE_CODES).astype("int64")

    df = add_anomaly_flags(df)
    cov = coverage_by_date(df).set_index("date")["provinces_reported"]
    df["provinces_reported"] = df["date"].map(cov).astype("int64")
    df["coverage_complete"] = df["provinces_reported"] >= config.EXPECTED_PROVINCES
    return df.sort_values(["date", "province"], ignore_index=True)


def clean_national(raw: pd.DataFrame) -> pd.DataFrame:
    """Bersihkan baris nasional (``Location Level == Country``). Hanya untuk pembanding/diagnostik."""
    level = raw["Location Level"].astype(str).str.strip()
    nat_raw = raw.loc[level.eq(config.LEVEL_COUNTRY)]
    df = _to_clean_frame(nat_raw)
    keep = ["date", "province", "new_cases", "new_deaths", "new_recovered", "new_active",
            "total_cases", "total_deaths", "total_recovered", "total_active", "population", "cfr", "crr"]
    df = df[keep].rename(columns={"province": "location"}).sort_values("date", ignore_index=True)
    return df


# --------------------------------------------------------------------------- #
# Pipeline lengkap
# --------------------------------------------------------------------------- #
def run_preprocessing(raw_path: Path | str = config.RAW_CSV,
                      out_dir: Path | str = config.PROCESSED_DIR) -> dict:
    """Jalankan seluruh pipeline dan simpan hasil ke ``out_dir``.

    Output: covid_clean.csv, covid_national.csv, data_quality_report.csv,
    anomaly_log.csv, audit_summary.json. File mentah tidak disentuh.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    raw = read_raw(raw_path)
    prov = clean_provincial(raw)
    nat = clean_national(raw)

    quality = build_quality_report(raw)
    anomalies = build_anomaly_log(prov)
    recon = reconcile_national_vs_provincial(prov, nat)
    incomplete = incomplete_coverage_report(prov)

    out_prov = prov.copy()
    out_prov["date"] = out_prov["date"].dt.strftime("%Y-%m-%d")
    out_prov.to_csv(out_dir / "covid_clean.csv", index=False)
    nat_out = nat.copy()
    nat_out["date"] = nat_out["date"].dt.strftime("%Y-%m-%d")
    nat_out.to_csv(out_dir / "covid_national.csv", index=False)
    quality.to_csv(out_dir / "data_quality_report.csv", index=False)
    anomalies.to_csv(out_dir / "anomaly_log.csv", index=False)

    last = prov.sort_values("date").groupby("province").tail(1)
    summary = {
        "baris_mentah": int(len(raw)),
        "kolom_mentah": int(raw.shape[1]),
        "baris_provinsi": int(len(prov)),
        "baris_nasional": int(len(nat)),
        "provinsi": int(prov["province"].nunique()),
        "rentang_provinsi": [str(prov["date"].min().date()), str(prov["date"].max().date())],
        "rentang_nasional": [str(nat["date"].min().date()), str(nat["date"].max().date())],
        "duplikat_baris_identik_mentah": int(raw.duplicated().sum()),
        "duplikat_date_provinsi": int(prov.duplicated(["date", "province"]).sum()),
        "tanggal_cakupan_tidak_lengkap": int(len(incomplete)),
        "tanggal_cakupan_tidak_lengkap_akhir_data": incomplete.loc[incomplete["pola"] == "Akhir data", "date"]
            .dt.strftime("%Y-%m-%d").tolist(),
        "anomali": anomaly_summary(prov)[["Jenis Anomali", "Jumlah Baris"]].set_index("Jenis Anomali")["Jumlah Baris"].to_dict(),
        "total_kasus_provinsi_nilai_terakhir_valid": int(last["total_cases"].sum()),
        "total_kasus_nasional_tanggal_terakhir": int(nat.iloc[-1]["total_cases"]),
        "tanggal_terakhir_bersama_nasional_provinsi": str(recon["date"].iloc[-1].date()),
        "selisih_total_kasus_nasional_minus_provinsi_tanggal_bersama": int(recon["total_cases_selisih"].iloc[-1]),
        "rata2_selisih_absolut_kasus_baru_harian": round(float(recon["new_cases_selisih"].abs().mean()), 1),
    }
    (out_dir / "audit_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Preprocessing selesai: %s", summary)
    return summary
