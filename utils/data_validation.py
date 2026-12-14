"""Audit dan validasi kualitas data: laporan kualitas, anomali, cakupan, rekonsiliasi.

Modul ini TIDAK mengubah data; semua fungsi hanya memeriksa dan melaporkan.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from utils.config import EXPECTED_PROVINCES, LEVEL_COUNTRY, LEVEL_PROVINCE

# --------------------------------------------------------------------------- #
# Anomali pada data bersih tingkat provinsi
# --------------------------------------------------------------------------- #
ANOMALY_FLAGS: dict[str, str] = {
    "flag_recovered_gt_cases": "Total Sembuh > Total Kasus",
    "flag_deaths_gt_cases": "Total Kematian > Total Kasus",
    "flag_negative_total_active": "Total Kasus Aktif negatif",
    "flag_negative_new_active": "Kasus Aktif Baru negatif (revisi pencatatan)",
    "flag_new_vs_diff": "Kasus Baru != selisih Total Kasus harian",
    "flag_cumulative_decrease": "Nilai kumulatif turun dibanding hari sebelumnya",
}

ANOMALY_TREATMENT: dict[str, str] = {
    "flag_recovered_gt_cases": "Nilai asli dipertahankan; Recovery Rate hasil hitung ulang = kosong (tidak valid).",
    "flag_deaths_gt_cases": "Nilai asli dipertahankan; CFR hasil hitung ulang = kosong (tidak valid).",
    "flag_negative_total_active": "Nilai asli dipertahankan; ditandai sebagai anomali, tidak dihapus.",
    "flag_negative_new_active": "Nilai asli dipertahankan; konsisten dengan revisi pencatatan (Sembuh+Meninggal > Kasus Baru).",
    "flag_new_vs_diff": "Nilai asli dipertahankan; selisih didokumentasikan.",
    "flag_cumulative_decrease": "Nilai asli dipertahankan; ditandai sebagai revisi data.",
}


def add_anomaly_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Tambahkan kolom flag boolean anomali ke dataframe provinsi (tanpa mengubah nilai asli)."""
    out = df.sort_values(["province", "date"]).copy()
    g = out.groupby("province", sort=False)

    out["flag_recovered_gt_cases"] = out["total_recovered"] > out["total_cases"]
    out["flag_deaths_gt_cases"] = out["total_deaths"] > out["total_cases"]
    out["flag_negative_total_active"] = out["total_active"] < 0
    out["flag_negative_new_active"] = out["new_active"] < 0

    diff_cases = g["total_cases"].diff()
    # Observasi pertama setiap provinsi tidak punya pembanding -> tidak ditandai.
    out["flag_new_vs_diff"] = diff_cases.notna() & (diff_cases != out["new_cases"])
    cum_dec = pd.Series(False, index=out.index)
    for col in ("total_cases", "total_deaths", "total_recovered"):
        cum_dec |= g[col].diff() < 0
    out["flag_cumulative_decrease"] = cum_dec
    return out


BENIGN_FLAGS = {"flag_negative_new_active"}


def build_anomaly_log(df: pd.DataFrame, include_benign: bool = False) -> pd.DataFrame:
    """Daftar anomali per baris (Tanggal, Provinsi, jenis, nilai terkait, perlakuan).

    ``Kasus Aktif Baru negatif`` (revisi pencatatan yang wajar, >12 ribu baris) hanya
    diringkas jumlahnya (lihat ``anomaly_summary``) kecuali ``include_benign=True``.
    """
    records = []
    detail_cols = {
        "flag_recovered_gt_cases": ("total_recovered", "total_cases"),
        "flag_deaths_gt_cases": ("total_deaths", "total_cases"),
        "flag_negative_total_active": ("total_active",),
        "flag_negative_new_active": ("new_active",),
        "flag_new_vs_diff": ("new_cases", "total_cases"),
        "flag_cumulative_decrease": ("total_cases", "total_deaths", "total_recovered"),
    }
    for flag, label in ANOMALY_FLAGS.items():
        if flag in BENIGN_FLAGS and not include_benign:
            continue
        sub = df.loc[df[flag], ["date", "province", *detail_cols[flag]]]
        if sub.empty:
            continue
        detail = sub[list(detail_cols[flag])].astype(str).agg(
            lambda r: "; ".join(f"{c}={v}" for c, v in r.items()), axis=1
        )
        records.append(pd.DataFrame({
            "Tanggal": sub["date"].dt.strftime("%Y-%m-%d"),
            "Provinsi": sub["province"],
            "Jenis Anomali": label,
            "Nilai Terkait": detail,
            "Perlakuan": ANOMALY_TREATMENT[flag],
        }))
    if not records:
        return pd.DataFrame(columns=["Tanggal", "Provinsi", "Jenis Anomali", "Nilai Terkait", "Perlakuan"])
    return pd.concat(records, ignore_index=True).sort_values(["Jenis Anomali", "Tanggal", "Provinsi"])


def anomaly_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Ringkasan jumlah baris anomali per jenis (hanya untuk dataframe yang diberikan)."""
    rows = []
    n = len(df)
    for flag, label in ANOMALY_FLAGS.items():
        if flag in df.columns:
            count = int(df[flag].sum())
            rows.append({
                "Jenis Anomali": label,
                "Jumlah Baris": count,
                "Persen dari Baris": round(count / n * 100, 3) if n else np.nan,
                "Perlakuan": ANOMALY_TREATMENT[flag],
            })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Cakupan tanggal
# --------------------------------------------------------------------------- #
def coverage_by_date(df: pd.DataFrame) -> pd.DataFrame:
    """Jumlah provinsi yang memiliki observasi pada setiap tanggal."""
    cov = df.groupby("date")["province"].nunique().rename("provinces_reported").reset_index()
    cov["is_complete"] = cov["provinces_reported"] >= EXPECTED_PROVINCES
    return cov


def incomplete_coverage_report(df: pd.DataFrame) -> pd.DataFrame:
    """Daftar tanggal dengan cakupan < 34 provinsi, dikelompokkan menurut pola.

    * ``Awal data``  : provinsi belum muncul di berkas (tanggal sebelum semua provinsi
      memiliki baris pertama). Penyebab pastinya (belum ada kasus vs belum dilaporkan)
      tidak dapat dipastikan dari data, sehingga TIDAK diisi nol.
    * ``Akhir data`` : provinsi yang sebelumnya melapor berhenti muncul pada tanggal tersebut.
    """
    cov = coverage_by_date(df)
    first_full = cov.loc[cov["is_complete"], "date"].min()
    incomplete = cov.loc[~cov["is_complete"]].copy()
    incomplete["pola"] = np.where(incomplete["date"] < first_full, "Awal data", "Akhir data")
    return incomplete.rename(columns={"provinces_reported": "provinsi_tercakup"})


# --------------------------------------------------------------------------- #
# Rekonsiliasi nasional vs jumlah provinsi
# --------------------------------------------------------------------------- #
def reconcile_national_vs_provincial(prov: pd.DataFrame, nat: pd.DataFrame) -> pd.DataFrame:
    """Bandingkan baris nasional dengan penjumlahan provinsi per tanggal (hanya diagnostik)."""
    cols = ["new_cases", "new_deaths", "new_recovered"]
    cum_cols = ["total_cases", "total_deaths", "total_recovered"]
    prov_sum = prov.groupby("date")[cols].sum()

    # Kumulatif provinsi memakai nilai terakhir (as-of) agar provinsi yang belum/tidak
    # lagi melapor tidak menurunkan total secara semu.
    panels = {c: prov.pivot(index="date", columns="province", values=c).ffill().sum(axis=1) for c in cum_cols}
    prov_cum = pd.DataFrame(panels)

    nat_idx = nat.set_index("date")
    joined = prov_sum.join(prov_cum).join(nat_idx[cols + cum_cols], lsuffix="_prov", rsuffix="_nat", how="inner")
    for c in cols + cum_cols:
        joined[f"{c}_selisih"] = joined[f"{c}_nat"] - joined[f"{c}_prov"]
    return joined.reset_index()


# --------------------------------------------------------------------------- #
# Laporan kualitas data (untuk file mentah)
# --------------------------------------------------------------------------- #
def _numeric_min_max(series: pd.Series):
    """Min/maks untuk kolom numerik; NaN untuk kolom non-numerik."""
    if pd.api.types.is_numeric_dtype(series):
        return series.min(), series.max()
    return np.nan, np.nan


def build_quality_report(raw: pd.DataFrame) -> pd.DataFrame:
    """Bangun laporan kualitas kolom-per-kolom untuk dataset mentah (38 kolom).

    Kolom hasil: Nama Kolom, Tipe Data, Jumlah Missing, Persen Missing,
    Missing (Level Provinsi), Jumlah Nilai Unik, Nilai Minimum, Nilai Maksimum,
    Status Validasi, Catatan.
    """
    level = raw["Location Level"].astype(str).str.strip()
    is_prov = level.eq(LEVEL_PROVINCE)
    prov = raw.loc[is_prov]

    rows = []
    for col in raw.columns:
        s = raw[col]
        n_missing = int(s.isna().sum())
        n_missing_prov = int(prov[col].isna().sum())
        vmin, vmax = _numeric_min_max(s)

        status, note = "Valid", ""
        if n_missing == len(raw):
            status, note = "Kosong", "Seluruh nilai kosong; kolom tidak dipakai pada dashboard."
        elif n_missing > 0 and n_missing_prov == 0:
            status = "Valid (missing struktural)"
            note = "Missing hanya pada baris level Country (kolom tidak berlaku untuk nasional)."
        elif col == "Special Status":
            status = "Valid (missing struktural)"
            note = "Kosong untuk provinsi tanpa status khusus; bukan data hilang."
        elif col.startswith("Growth Factor"):
            status = "Perlu perhatian"
            note = ("Missing umumnya muncul saat pembagi kemungkinan nol; penyebab pasti tidak dapat "
                    "dipastikan dari data sehingga tidak diimputasi.")
        elif n_missing_prov > 0:
            status = "Perlu perhatian"
            note = "Terdapat missing pada baris provinsi; tidak diimputasi."

        if col in ("Case Fatality Rate", "Case Recovered Rate"):
            status = "Perlu validasi"
            note = ("Tersimpan sebagai teks berakhiran '%'. Dikonversi ke angka dan dihitung ulang dari "
                    "nilai kumulatif; nilai tidak valid (pembilang > penyebut) dikosongkan.")
        if col == "New Active Cases":
            neg = int((pd.to_numeric(s, errors="coerce") < 0).sum())
            status = "Valid dengan catatan"
            note = f"{neg} baris bernilai negatif (revisi pencatatan); dipertahankan."
        if col == "Total Active Cases":
            neg = int((pd.to_numeric(s, errors="coerce") < 0).sum())
            if neg:
                status = "Anomali"
                note = f"{neg} baris bernilai negatif (Total Kasus - Kematian - Sembuh < 0); dipertahankan dan ditandai."
        if col == "Total Recovered":
            tr = pd.to_numeric(prov["Total Recovered"], errors="coerce")
            tc = pd.to_numeric(prov["Total Cases"], errors="coerce")
            bad = int((tr > tc).sum())
            if bad:
                status = "Anomali"
                note = f"{bad} baris provinsi: Total Sembuh > Total Kasus; dipertahankan dan ditandai."
        if col == "Total Deaths":
            td = pd.to_numeric(prov["Total Deaths"], errors="coerce")
            tc = pd.to_numeric(prov["Total Cases"], errors="coerce")
            bad = int((td > tc).sum())
            if bad:
                status = "Anomali"
                note = f"{bad} baris provinsi: Total Kematian > Total Kasus; dipertahankan dan ditandai."
        if col == "City or Regency":
            note = "Kolom kosong 100%; tidak disertakan pada dataset bersih."
        if col in ("Location Level", "Country", "Continent"):
            note = note or "Kolom konstan/penanda level; tidak disertakan pada dataset bersih."

        rows.append({
            "Nama Kolom": col,
            "Tipe Data": str(s.dtype),
            "Jumlah Missing": n_missing,
            "Persen Missing": round(n_missing / len(raw) * 100, 2),
            "Missing (Level Provinsi)": n_missing_prov,
            "Jumlah Nilai Unik": int(s.nunique(dropna=True)),
            "Nilai Minimum": vmin,
            "Nilai Maksimum": vmax,
            "Status Validasi": status,
            "Catatan": note,
        })
    return pd.DataFrame(rows)


def missing_value_report(df: pd.DataFrame) -> pd.DataFrame:
    """Laporan missing value untuk sembarang dataframe (dipakai di Data Explorer)."""
    total = len(df)
    rep = pd.DataFrame({
        "Kolom": df.columns,
        "Jumlah Missing": [int(df[c].isna().sum()) for c in df.columns],
    })
    rep["Persen Missing"] = (rep["Jumlah Missing"] / total * 100).round(2) if total else np.nan
    return rep.sort_values("Jumlah Missing", ascending=False, ignore_index=True)
