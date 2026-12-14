"""Fungsi analitik murni (tanpa Streamlit): filter, snapshot, KPI, deret waktu, lonjakan, korelasi.

Konvensi penting
----------------
* Nilai kumulatif TIDAK dijumlahkan antarhari. KPI memakai observasi terakhir yang valid
  (as-of) per provinsi pada atau sebelum tanggal akhir filter, lalu dijumlahkan antarprovinsi.
* Nilai harian ("New ...") dijumlahkan sepanjang periode hanya untuk indikator berjenis periode.
* Provinsi yang tidak memiliki observasi tidak diisi nol; hasilnya kosong (NaN).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats
from scipy.signal import find_peaks

from utils import config
from utils.formatting import safe_ratio


# --------------------------------------------------------------------------- #
# Filter
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Filters:
    """Nilai filter global."""

    start: pd.Timestamp
    end: pd.Timestamp
    islands: tuple[str, ...] = ()
    provinces: tuple[str, ...] = ()
    indicator: str = config.DEFAULT_INDICATOR


def resolve_provinces(df: pd.DataFrame, islands: tuple[str, ...] = (), provinces: tuple[str, ...] = ()) -> list[str]:
    """Daftar provinsi aktif: irisan filter pulau dan provinsi (kosong = semua)."""
    allowed = df if not islands else df[df["island"].isin(islands)]
    names = sorted(allowed["province"].unique())
    if provinces:
        names = [p for p in names if p in set(provinces)]
    return names


def scope_frame(df: pd.DataFrame, f: Filters) -> pd.DataFrame:
    """Data provinsi/pulau terpilih dengan seluruh riwayat sampai tanggal akhir (``<= end``).

    Riwayat penuh diperlukan agar nilai kumulatif pada tanggal akhir benar.
    """
    names = resolve_provinces(df, f.islands, f.provinces)
    return df[df["province"].isin(names) & (df["date"] <= f.end)]


def period_frame(scope: pd.DataFrame, f: Filters) -> pd.DataFrame:
    """Bagian ``scope`` yang berada dalam rentang tanggal (``start <= date <= end``)."""
    return scope[scope["date"] >= f.start]


# --------------------------------------------------------------------------- #
# Snapshot & tabel provinsi
# --------------------------------------------------------------------------- #
def snapshot(scope: pd.DataFrame, end: pd.Timestamp | None = None) -> pd.DataFrame:
    """Observasi terakhir yang valid per provinsi (as-of ``end``).

    Kolom ``days_stale`` = selisih hari antara ``end`` dan tanggal observasi terakhir provinsi.
    """
    d = scope if end is None else scope[scope["date"] <= end]
    if d.empty:
        return d.assign(days_stale=pd.Series(dtype="int64"))
    idx = d.groupby("province")["date"].idxmax()
    snap = d.loc[idx].copy()
    ref = d["date"].max() if end is None else end
    snap["days_stale"] = (ref - snap["date"]).dt.days
    return snap


def indicator_column(label: str) -> str:
    """Nama kolom pada tabel provinsi untuk sebuah indikator."""
    spec = config.INDICATORS[label]
    kind = spec["kind"]
    if kind == "cum":
        return spec["col"]
    if kind == "cum_pm":
        return f"{spec['col']}_pm"
    if kind == "ratio":
        return f"ratio_{spec['num']}"
    if kind == "period":
        return f"{spec['col']}_period"
    if kind == "period_pm":
        return f"{spec['col']}_period_pm"
    raise KeyError(kind)


def _safe_ratio_series(num: pd.Series, den: pd.Series, scale: float = 100.0) -> pd.Series:
    """Rasio vektor: NaN jika penyebut <= 0 atau pembilang > penyebut atau pembilang < 0."""
    valid = (den > 0) & (num >= 0) & (num <= den)
    return (num / den.where(den > 0) * scale).where(valid)


def province_table(scope: pd.DataFrame, f: Filters) -> pd.DataFrame:
    """Tabel satu baris per provinsi berisi snapshot kumulatif, agregat periode, dan semua indikator."""
    snap = snapshot(scope, f.end)
    if snap.empty:
        return pd.DataFrame()
    cols = ["province", "province_code", "island", "population", "density", "area_km2", "lat", "lon",
            "date", "days_stale", "total_cases", "total_deaths", "total_recovered", "total_active"]
    tbl = snap[cols].rename(columns={"date": "last_date"}).reset_index(drop=True)

    period = period_frame(scope, f)
    agg = period.groupby("province").agg(
        new_cases_period=("new_cases", "sum"),
        new_deaths_period=("new_deaths", "sum"),
        new_recovered_period=("new_recovered", "sum"),
        days_in_period=("date", "nunique"),
    ).reset_index()
    tbl = tbl.merge(agg, on="province", how="left")

    pop = tbl["population"].where(tbl["population"] > 0)
    for col in ("total_cases", "total_deaths", "total_recovered", "total_active"):
        tbl[f"{col}_pm"] = tbl[col] / pop * 1e6
    tbl["ratio_total_deaths"] = _safe_ratio_series(tbl["total_deaths"], tbl["total_cases"])
    tbl["ratio_total_recovered"] = _safe_ratio_series(tbl["total_recovered"], tbl["total_cases"])
    for col in ("new_cases", "new_deaths", "new_recovered"):
        tbl[f"{col}_period_pm"] = tbl[f"{col}_period"] / pop * 1e6
    return tbl


def indicator_values(tbl: pd.DataFrame, label: str) -> pd.Series:
    """Nilai indikator terpilih per provinsi."""
    return tbl[indicator_column(label)]


# --------------------------------------------------------------------------- #
# KPI
# --------------------------------------------------------------------------- #
def compute_kpis(tbl: pd.DataFrame) -> dict:
    """Hitung KPI agregat dari tabel provinsi (snapshot as-of tanggal akhir)."""
    if tbl.empty:
        return {}
    tc = float(tbl["total_cases"].sum())
    td = float(tbl["total_deaths"].sum())
    tr = float(tbl["total_recovered"].sum())
    ta = float(tbl["total_active"].sum())
    return {
        "total_cases": tc,
        "total_deaths": td,
        "total_recovered": tr,
        "total_active": ta,
        "recovery_rate": safe_ratio(tr, tc),
        "cfr": safe_ratio(td, tc),
        "new_cases_period": float(tbl["new_cases_period"].sum(min_count=1)) if tbl["new_cases_period"].notna().any() else np.nan,
        "new_deaths_period": float(tbl["new_deaths_period"].sum(min_count=1)) if tbl["new_deaths_period"].notna().any() else np.nan,
        "new_recovered_period": float(tbl["new_recovered_period"].sum(min_count=1)) if tbl["new_recovered_period"].notna().any() else np.nan,
        "n_provinces": int(len(tbl)),
        "n_stale": int((tbl["days_stale"] > 0).sum()),
        "active_negative": bool(ta < 0),
    }


# --------------------------------------------------------------------------- #
# Deret waktu agregat
# --------------------------------------------------------------------------- #
def daily_totals(period: pd.DataFrame) -> pd.DataFrame:
    """Total harian (jumlah provinsi terpilih) + rata-rata bergerak 7 hari (trailing).

    ``provinces_reported`` = jumlah provinsi yang memiliki observasi pada tanggal tersebut.
    """
    if period.empty:
        return pd.DataFrame(columns=["date", "new_cases", "new_deaths", "new_recovered", "provinces_reported"])
    daily = period.groupby("date").agg(
        new_cases=("new_cases", "sum"),
        new_deaths=("new_deaths", "sum"),
        new_recovered=("new_recovered", "sum"),
        provinces_reported=("province", "nunique"),
    ).reset_index()
    for col in ("new_cases", "new_deaths", "new_recovered"):
        daily[f"{col}_ma7"] = daily[col].rolling(7, min_periods=7).mean()
    return daily


def cumulative_totals(scope: pd.DataFrame, start: pd.Timestamp) -> pd.DataFrame:
    """Total kumulatif harian (kasus, kematian, sembuh) dari panel provinsi.

    Provinsi yang berhenti muncul pada tanggal terakhir diteruskan dengan nilai terakhirnya
    (as-of) agar total tidak turun secara semu. Sebelum observasi pertama provinsi,
    nilainya tidak ada (bukan nol).
    """
    out = {}
    for col in ("total_cases", "total_deaths", "total_recovered"):
        pv = scope.pivot(index="date", columns="province", values=col).ffill()
        out[col] = pv.sum(axis=1, min_count=1)
    res = pd.DataFrame(out).reset_index()
    return res[res["date"] >= start].reset_index(drop=True)


def indicator_timeseries(scope: pd.DataFrame, label: str, provinces: list[str], start: pd.Timestamp,
                         smooth: bool = True) -> pd.DataFrame:
    """Deret waktu indikator per provinsi dalam format panjang: date, province, value."""
    spec = config.INDICATORS[label]
    sub = scope[scope["province"].isin(provinces)]
    if sub.empty:
        return pd.DataFrame(columns=["date", "province", "value"])
    pop = sub.groupby("province")["population"].first()
    kind = spec["kind"]

    def piv(col: str, ffill: bool) -> pd.DataFrame:
        pv = sub.pivot(index="date", columns="province", values=col)
        return pv.ffill() if ffill else pv

    if kind == "cum":
        wide = piv(spec["col"], True)
    elif kind == "cum_pm":
        wide = piv(spec["col"], True) / pop * 1e6
    elif kind == "ratio":
        num, den = piv(spec["num"], True), piv(spec["den"], True)
        valid = (den > 0) & (num <= den)
        wide = (num / den.where(den > 0) * 100).where(valid)
    elif kind in ("period", "period_pm"):
        wide = piv(spec["col"], False)
        if kind == "period_pm":
            wide = wide / pop * 1e6
        if smooth:
            wide = wide.rolling(7, min_periods=7).mean()
    else:
        raise KeyError(kind)

    wide = wide[wide.index >= start]
    long = wide.rename_axis("date").reset_index().melt(id_vars="date", var_name="province", value_name="value")
    return long.dropna(subset=["value"]).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# Deteksi periode lonjakan
# --------------------------------------------------------------------------- #
def detect_surge_periods(daily: pd.DataFrame, prominence_frac: float = 0.15, boundary_frac: float = 0.5,
                         min_distance: int = 30) -> list[dict]:
    """Deteksi periode lonjakan dari rata-rata bergerak 7 hari kasus baru.

    Metode (dapat dijelaskan & diulang):
    1. Cari puncak lokal pada MA-7 dengan prominence >= ``prominence_frac`` x nilai MA-7 maksimum
       dan jarak antarpuncak >= ``min_distance`` hari.
    2. Batas periode: dari puncak, bergerak ke kiri/kanan sampai MA-7 turun ke
       ``boundary_frac`` x nilai puncak tersebut; dibatasi oleh titik terendah antar-puncak
       bila ada puncak tetangga.
    Hasil adalah *periode lonjakan berdasarkan pola data*, bukan penetapan resmi gelombang.
    """
    if daily.empty or "new_cases_ma7" not in daily:
        return []
    ma = daily["new_cases_ma7"].to_numpy(dtype=float)
    ma = np.nan_to_num(ma, nan=0.0)
    if len(ma) < 2 * min_distance or ma.max() <= 0:
        return []
    peaks, _ = find_peaks(ma, prominence=prominence_frac * ma.max(), distance=min_distance)
    if len(peaks) == 0:
        return []

    periods = []
    for k, pk in enumerate(peaks):
        thr = boundary_frac * ma[pk]
        left = pk
        while left > 0 and ma[left - 1] > thr:
            left -= 1
        right = pk
        while right < len(ma) - 1 and ma[right + 1] > thr:
            right += 1
        if k > 0:
            valley = peaks[k - 1] + int(np.argmin(ma[peaks[k - 1]:pk + 1]))
            left = max(left, valley)
        if k < len(peaks) - 1:
            valley = pk + int(np.argmin(ma[pk:peaks[k + 1] + 1]))
            right = min(right, valley)
        seg = daily.iloc[left:right + 1]
        periods.append({
            "nomor": k + 1,
            "start": seg["date"].iloc[0],
            "end": seg["date"].iloc[-1],
            "peak_date": daily["date"].iloc[pk],
            "peak_ma7": float(ma[pk]),
            "peak_daily": float(seg["new_cases"].max()),
            "total_cases": float(seg["new_cases"].sum()),
            "days": int(len(seg)),
        })
    return periods


def peak_window(daily: pd.DataFrame, column: str = "new_cases", window: int = 28) -> dict | None:
    """Jendela ``window`` hari berurutan dengan jumlah ``column`` terbesar."""
    if len(daily) < window:
        return None
    roll = daily[column].rolling(window, min_periods=window).sum()
    if roll.notna().sum() == 0:
        return None
    end_idx = int(roll.idxmax())
    pos = daily.index.get_loc(end_idx)
    return {
        "start": daily["date"].iloc[pos - window + 1],
        "end": daily["date"].iloc[pos],
        "total": float(roll.iloc[pos]),
        "window": window,
    }


def province_peaks(period: pd.DataFrame) -> pd.DataFrame:
    """Puncak harian & puncak MA-7 kasus baru per provinsi dalam periode."""
    rows = []
    for prov, g in period.sort_values("date").groupby("province"):
        ma = g["new_cases"].rolling(7, min_periods=7).mean()
        i_max = g["new_cases"].idxmax()
        row = {
            "province": prov,
            "peak_daily": float(g.loc[i_max, "new_cases"]),
            "peak_daily_date": g.loc[i_max, "date"],
            "population": float(g["population"].iloc[0]),
            "peak_ma7": float(ma.max()) if ma.notna().any() else np.nan,
            "peak_ma7_date": g.loc[ma.idxmax(), "date"] if ma.notna().any() else pd.NaT,
        }
        rows.append(row)
    out = pd.DataFrame(rows)
    if not out.empty:
        out["peak_daily_per_million"] = out["peak_daily"] / out["population"] * 1e6
    return out


def trend_change(daily: pd.DataFrame, column: str = "new_cases", window: int = 14) -> dict | None:
    """Bandingkan jumlah ``window`` hari terakhir dengan ``window`` hari sebelumnya."""
    if len(daily) < 2 * window:
        return None
    recent = float(daily[column].iloc[-window:].sum())
    prev = float(daily[column].iloc[-2 * window:-window].sum())
    pct = (recent - prev) / prev * 100 if prev > 0 else np.nan
    return {"recent": recent, "previous": prev, "pct": pct, "window": window}


# --------------------------------------------------------------------------- #
# Korelasi
# --------------------------------------------------------------------------- #
def interpret_correlation(r: float) -> str:
    """Interpretasi kekuatan korelasi berdasarkan |r| (konvensi umum)."""
    if r is None or np.isnan(r):
        return "tidak dapat dihitung"
    a = abs(r)
    strength = ("sangat lemah" if a < 0.2 else "lemah" if a < 0.4 else "sedang" if a < 0.6
                else "kuat" if a < 0.8 else "sangat kuat")
    direction = "positif" if r > 0 else "negatif" if r < 0 else "tanpa arah"
    return f"{strength} ({direction})"


def correlation(x: pd.Series, y: pd.Series, method: str = "spearman") -> dict:
    """Koefisien korelasi, p-value, dan jumlah observasi (pasangan lengkap saja)."""
    pair = pd.concat([x, y], axis=1).dropna()
    n = len(pair)
    result = {"method": method, "r": np.nan, "p": np.nan, "n": n}
    if n < 3 or pair.iloc[:, 0].nunique() < 2 or pair.iloc[:, 1].nunique() < 2:
        return result
    fn = stats.spearmanr if method == "spearman" else stats.pearsonr
    r, p = fn(pair.iloc[:, 0], pair.iloc[:, 1])
    result.update(r=float(r), p=float(p))
    return result


def lagged_daily_pairs(period: pd.DataFrame, lag: int = 0, smooth: bool = True) -> pd.DataFrame:
    """Pasangan (kasus baru hari t, kematian baru hari t+lag) per provinsi-hari.

    Jika ``smooth``: keduanya diratakan dengan rata-rata bergerak 7 hari per provinsi.
    """
    d = period.sort_values(["province", "date"])[["province", "date", "new_cases", "new_deaths"]].copy()
    g = d.groupby("province", sort=False)
    if smooth:
        d["new_cases"] = g["new_cases"].transform(lambda s: s.rolling(7, min_periods=7).mean())
        d["new_deaths"] = g["new_deaths"].transform(lambda s: s.rolling(7, min_periods=7).mean())
    if lag:
        d["new_deaths"] = d.groupby("province", sort=False)["new_deaths"].shift(-lag)
    return d.dropna(subset=["new_cases", "new_deaths"])
