"""Pembuat insight otomatis. Seluruh kalimat dihitung dari data aktual dan mengikuti filter aktif.

Setiap fungsi mengembalikan daftar ``(level, teks)`` dengan level ``info`` | ``good`` | ``warn``.
Teks boleh memuat tag ``<b>``. Tidak ada angka contoh atau kesimpulan sebab-akibat.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from utils import config
from utils.analytics import Filters, indicator_column, interpret_correlation, trend_change
from utils.formatting import (
    format_date,
    format_decimal,
    format_indicator_value,
    format_int,
    format_percent,
)

Insight = tuple[str, str]


def _fmt_p(p: float) -> str:
    """Format p-value: sangat kecil -> '< 0,001'."""
    if p is None or np.isnan(p):
        return "–"
    return "< 0,001" if p < 0.001 else format_decimal(p, 3)


def _scope_label(f: Filters, n_prov: int) -> str:
    """Deskripsi cakupan filter untuk kalimat insight."""
    return f"{n_prov} provinsi terpilih, {format_date(f.start)} – {format_date(f.end)}"


# --------------------------------------------------------------------------- #
# Overview
# --------------------------------------------------------------------------- #
def overview_insights(tbl: pd.DataFrame, daily: pd.DataFrame, period: pd.DataFrame, f: Filters, kpis: dict) -> list[Insight]:
    """Insight untuk halaman Overview."""
    out: list[Insight] = []
    if tbl.empty or not kpis:
        return [("warn", "Tidak ada data untuk kombinasi filter ini. Ubah rentang tanggal atau pilihan wilayah.")]
    n = len(tbl)
    total = kpis["total_cases"]

    if n == 1:
        r = tbl.iloc[0]
        out.append(("info", f"<b>{r['province']}</b> mencatat <b>{format_int(r['total_cases'])}</b> kasus kumulatif per "
                            f"{format_date(f.end)} atau <b>{format_decimal(r['total_cases_pm'], 0)}</b> kasus per sejuta penduduk."))
    else:
        top = tbl.loc[tbl["total_cases"].idxmax()]
        share = top["total_cases"] / total * 100 if total > 0 else np.nan
        out.append(("info", f"<b>{top['province']}</b> memiliki jumlah kasus kumulatif tertinggi pada cakupan terpilih: "
                            f"<b>{format_int(top['total_cases'])}</b> kasus ({format_percent(share, 1)} dari total "
                            f"{format_int(total)} kasus pada {_scope_label(f, n)})."))
        topd = tbl.loc[tbl["total_deaths"].idxmax()]
        out.append(("info", f"Kematian kumulatif tertinggi tercatat di <b>{topd['province']}</b> "
                            f"(<b>{format_int(topd['total_deaths'])}</b> jiwa)."))

    if not daily.empty and daily["new_cases"].max() > 0:
        i = daily["new_cases"].idxmax()
        row = daily.loc[i]
        note = "" if row["provinces_reported"] == n else f" (data tanggal tersebut mencakup {int(row['provinces_reported'])} dari {n} provinsi)"
        out.append(("info", f"Lonjakan kasus harian terbesar pada periode terpilih terjadi pada <b>{format_date(row['date'])}</b> "
                            f"dengan <b>{format_int(row['new_cases'])}</b> kasus baru{note}."))
        j = daily["new_deaths"].idxmax()
        if daily.loc[j, "new_deaths"] > 0:
            out.append(("info", f"Kematian harian tertinggi tercatat pada <b>{format_date(daily.loc[j, 'date'])}</b> "
                                f"(<b>{format_int(daily.loc[j, 'new_deaths'])}</b> jiwa)."))

    if n >= 2:
        eligible = tbl[(tbl["total_cases"] >= config.MIN_CASES_FOR_RATIO) & tbl["ratio_total_deaths"].notna()]
        if len(eligible) >= 2:
            r = eligible.loc[eligible["ratio_total_deaths"].idxmax()]
            out.append(("info", f"<b>{r['province']}</b> memiliki Case Fatality Rate tertinggi, <b>{format_percent(r['ratio_total_deaths'])}</b>, "
                                f"di antara {len(eligible)} provinsi dengan ≥ {format_int(config.MIN_CASES_FOR_RATIO)} kasus dan data valid."))

    tc = trend_change(daily, "new_cases", 14)
    if tc:
        if np.isnan(tc["pct"]):
            out.append(("info", "Perubahan 14 hari terakhir tidak dapat dihitung karena 14 hari sebelumnya tidak memiliki kasus baru."))
        else:
            word = "naik" if tc["pct"] > 0 else "turun" if tc["pct"] < 0 else "tidak berubah"
            level = "warn" if tc["pct"] > 0 else "good"
            out.append((level, f"Pada 14 hari terakhir periode terpilih, kasus baru <b>{word} {format_percent(abs(tc['pct']), 1)}</b> "
                               f"dibanding 14 hari sebelumnya ({format_int(tc['recent'])} vs {format_int(tc['previous'])} kasus)."))

    out.extend(data_caveats(tbl, period, f, kpis))
    return out


def data_caveats(tbl: pd.DataFrame, period: pd.DataFrame, f: Filters, kpis: dict) -> list[Insight]:
    """Catatan keterbatasan data yang relevan dengan filter aktif."""
    out: list[Insight] = []
    if kpis.get("n_stale", 0) > 0:
        stale = tbl.loc[tbl["days_stale"] > 0, "province"].tolist()
        names = ", ".join(stale[:4]) + (f", dan {len(stale) - 4} lainnya" if len(stale) > 4 else "")
        out.append(("warn", f"Data tidak lengkap pada tanggal akhir: <b>{kpis['n_stale']}</b> dari {kpis['n_provinces']} provinsi ({names}) "
                            f"tidak memiliki observasi pada {format_date(f.end)}; nilai kumulatif memakai observasi terakhir yang tersedia."))
    if not period.empty:
        bad_rec = int(period["flag_recovered_gt_cases"].sum())
        bad_dead = int(period["flag_deaths_gt_cases"].sum())
        if bad_rec or bad_dead:
            out.append(("warn", f"Pada periode terpilih terdapat <b>{format_int(bad_rec)}</b> baris dengan Total Sembuh &gt; Total Kasus dan "
                                f"<b>{format_int(bad_dead)}</b> baris dengan Total Kematian &gt; Total Kasus. Baris ini dipertahankan, "
                                f"tetapi rasionya dikosongkan (tidak valid)."))
    if kpis.get("active_negative"):
        out.append(("warn", "Total Kasus Aktif agregat bernilai negatif pada tanggal akhir ini; angka berasal dari dataset (Total Kasus − Kematian − Sembuh) dan mencerminkan inkonsistensi pencatatan awal."))
    if np.isnan(kpis.get("recovery_rate", np.nan)) or np.isnan(kpis.get("cfr", np.nan)):
        out.append(("warn", "Salah satu rasio (Recovery Rate / CFR) tidak ditampilkan karena nilai agregatnya tidak valid pada tanggal akhir ini."))
    return out


# --------------------------------------------------------------------------- #
# Analisis provinsi
# --------------------------------------------------------------------------- #
def provincial_insights(tbl: pd.DataFrame, label: str, f: Filters) -> list[Insight]:
    """Insight untuk indikator terpilih pada halaman Provincial Analysis."""
    if tbl.empty:
        return [("warn", "Tidak ada provinsi pada cakupan filter ini.")]
    spec = config.INDICATORS[label]
    col = indicator_column(label)
    unit = spec["unit"]
    d = tbl.dropna(subset=[col]).sort_values(col, ascending=False)
    out: list[Insight] = []
    if d.empty:
        return [("warn", f"Indikator <b>{label}</b> tidak memiliki nilai valid pada cakupan filter ini.")]

    top = d.head(3)
    items = ", ".join(f"<b>{r['province']}</b> ({format_indicator_value(r[col], unit)})" for _, r in top.iterrows())
    out.append(("info", f"Berdasarkan <b>{label}</b>, provinsi tertinggi: {items}."))

    if len(d) >= 2:
        low = d.iloc[-1]
        out.append(("info", f"Nilai terendah pada cakupan ini ada di <b>{low['province']}</b> ({format_indicator_value(low[col], unit)}); "
                            f"rentang antarprovinsi: {format_indicator_value(low[col], unit)} – {format_indicator_value(d.iloc[0][col], unit)}."))
    if spec["kind"] in ("cum", "period") and len(d) >= 4 and d[col].sum() > 0:
        share = d.head(3)[col].sum() / d[col].sum() * 100
        out.append(("info", f"Tiga provinsi teratas menyumbang <b>{format_percent(share, 1)}</b> dari total {label.lower()} pada cakupan terpilih."))
    if d["island"].nunique() >= 2 and spec["kind"] in ("cum", "period"):
        by_island = d.groupby("island")[col].sum().sort_values(ascending=False)
        out.append(("info", f"Per pulau, nilai terbesar berada di <b>{by_island.index[0]}</b> ({format_indicator_value(by_island.iloc[0], unit)})."))
    missing = len(tbl) - len(d)
    if missing:
        out.append(("warn", f"{missing} provinsi tidak memiliki nilai valid untuk indikator ini (misalnya rasio tidak valid atau tidak ada observasi pada periode) dan tidak diberi warna pada peta."))
    return out


# --------------------------------------------------------------------------- #
# Time series
# --------------------------------------------------------------------------- #
def time_series_insights(daily: pd.DataFrame, periods: list[dict], window: dict | None, peaks: pd.DataFrame,
                         n_prov: int) -> list[Insight]:
    """Insight halaman Time Series."""
    out: list[Insight] = []
    if daily.empty:
        return [("warn", "Tidak ada data harian untuk filter ini.")]
    i = daily["new_cases"].idxmax()
    out.append(("info", f"Kasus harian tertinggi: <b>{format_int(daily.loc[i, 'new_cases'])}</b> kasus pada <b>{format_date(daily.loc[i, 'date'])}</b> "
                        f"(jumlah {int(daily.loc[i, 'provinces_reported'])} provinsi yang melapor pada tanggal itu)."))
    j = daily["new_deaths"].idxmax()
    out.append(("info", f"Kematian harian tertinggi: <b>{format_int(daily.loc[j, 'new_deaths'])}</b> jiwa pada <b>{format_date(daily.loc[j, 'date'])}</b>."))
    k = daily["new_recovered"].idxmax()
    out.append(("info", f"Kesembuhan harian tertinggi: <b>{format_int(daily.loc[k, 'new_recovered'])}</b> orang pada <b>{format_date(daily.loc[k, 'date'])}</b>."))
    if not peaks.empty:
        p = peaks.loc[peaks["peak_daily"].idxmax()]
        out.append(("info", f"Lonjakan harian tertinggi per provinsi: <b>{p['province']}</b> dengan <b>{format_int(p['peak_daily'])}</b> kasus pada {format_date(p['peak_daily_date'])}."))
        if len(peaks) > 1:
            q = peaks.loc[peaks["peak_daily_per_million"].idxmax()]
            out.append(("info", f"Dikoreksi ukuran populasi, lonjakan harian tertinggi ada di <b>{q['province']}</b>: "
                                f"<b>{format_decimal(q['peak_daily_per_million'], 1)}</b> kasus per sejuta penduduk pada {format_date(q['peak_daily_date'])}."))
    if window:
        out.append(("info", f"Periode {window['window']} hari dengan aktivitas tertinggi: <b>{format_date(window['start'])} – {format_date(window['end'])}</b> "
                            f"dengan total <b>{format_int(window['total'])}</b> kasus baru."))
    if periods:
        txt = "; ".join(f"#{p['nomor']}: {format_date(p['start'])} – {format_date(p['end'])} (puncak MA-7 {format_int(p['peak_ma7'])} kasus/hari pada {format_date(p['peak_date'])})" for p in periods)
        out.append(("info", f"Terdeteksi <b>{len(periods)}</b> periode lonjakan berdasarkan pola data: {txt}."))
    else:
        out.append(("info", "Tidak terdeteksi periode lonjakan dengan parameter saat ini pada rentang yang dipilih."))
    return out


# --------------------------------------------------------------------------- #
# Korelasi
# --------------------------------------------------------------------------- #
def correlation_insight(name: str, result: dict) -> Insight:
    """Kalimat insight untuk satu pasangan variabel."""
    method = "Spearman" if result["method"] == "spearman" else "Pearson"
    if np.isnan(result["r"]):
        return ("warn", f"<b>{name}</b>: korelasi tidak dapat dihitung (n = {format_int(result['n'])} pasangan data valid).")
    return ("info", f"<b>{name}</b>: koefisien {method} r = <b>{format_decimal(result['r'], 2)}</b> "
                    f"→ hubungan {interpret_correlation(result['r'])} (n = {format_int(result['n'])}, p {('' if result['p'] < 0.001 else '= ')}{_fmt_p(result['p'])}). "
                    f"Ini bukan bukti sebab-akibat.")
