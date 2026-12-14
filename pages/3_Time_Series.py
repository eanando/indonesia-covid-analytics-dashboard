"""Halaman 3 — Time Series: tren harian, kumulatif, perbandingan provinsi, periode lonjakan."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from utils import config, ui  # noqa: E402
from utils import visualization as viz  # noqa: E402
from utils.analytics import cumulative_totals, detect_surge_periods, indicator_timeseries, peak_window, province_peaks  # noqa: E402
from utils.formatting import format_date, format_int  # noqa: E402
from utils.insights import time_series_insights  # noqa: E402

ctx = ui.load_context()
ui.page_header("Halaman 3 · Time Series", "COVID-19 Trend & Pandemic Waves",
               "Telusuri tren harian dan kumulatif, bandingkan provinsi, dan lihat periode lonjakan yang terdeteksi dari pola data "
               "(bukan penetapan resmi gelombang pandemi).")
ui.filter_chips(ctx)

if ctx.empty or ctx.daily.empty:
    ui.empty_state()
    ui.footer()
    st.stop()

with st.expander("Parameter deteksi periode lonjakan", expanded=False):
    st.markdown("Metode: puncak lokal pada **rata-rata bergerak 7 hari kasus baru** dipilih jika *prominence*-nya cukup besar; "
                "batas periode ditentukan saat rata-rata turun ke persentase tertentu dari puncaknya.")
    p1, p2 = st.columns(2)
    prominence = p1.slider("Prominence minimum (% dari puncak MA-7 tertinggi)", 5, 50, 15, 5) / 100
    boundary = p2.slider("Batas periode: MA-7 turun ke (% dari puncaknya)", 20, 80, 50, 5) / 100
    show_bands = st.checkbox("Tampilkan highlight periode lonjakan pada grafik", value=True)

periods = detect_surge_periods(ctx.daily, prominence, boundary)
bands = periods if show_bands else None

tab_daily, tab_cum, tab_cmp, tab_surge = st.tabs(["Harian", "Kumulatif", "Perbandingan Provinsi", "Periode Lonjakan"])

with tab_daily:
    ui.section("Tren Harian", "Garis tipis = harian; garis tebal = rata-rata bergerak 7 hari. Pita kuning = periode lonjakan terdeteksi.")
    ui.plot(viz.fig_daily_with_ma(ctx.daily, "new_cases", "Kasus Baru Harian", "Kasus baru per hari", config.SERIES_COLORS["cases"], bands, 340), key="ts_cases")
    ui.plot(viz.fig_daily_with_ma(ctx.daily, "new_deaths", "Kematian Baru Harian", "Kematian baru per hari", config.SERIES_COLORS["deaths"], bands, 340), key="ts_deaths")
    ui.plot(viz.fig_daily_with_ma(ctx.daily, "new_recovered", "Kesembuhan Baru Harian", "Sembuh baru per hari", config.SERIES_COLORS["recovered"], bands, 340), key="ts_recovered")
    last = ctx.daily.iloc[-1]
    if last["provinces_reported"] < len(ctx.provinces):
        ui.note(f"Cakupan data tanggal terakhir ({format_date(last['date'])}) hanya <b>{int(last['provinces_reported'])}</b> dari "
                f"{len(ctx.provinces)} provinsi terpilih; nilai harian pada tanggal itu dapat tampak lebih rendah karena cakupan, bukan karena tren.", "warn")

with tab_cum:
    ui.section("Kasus Kumulatif", "Jumlah nilai kumulatif provinsi per tanggal (nilai terakhir diteruskan hanya setelah observasi terakhir provinsi).")
    cum = cumulative_totals(ctx.scope, ctx.f.start)
    metric = st.radio("Metrik", ["Kasus", "Kematian", "Sembuh"], horizontal=True, key="ts_cum_metric")
    colmap = {"Kasus": ("total_cases", config.SERIES_COLORS["cases"], "Kasus terkonfirmasi"),
              "Kematian": ("total_deaths", config.SERIES_COLORS["deaths"], "Kematian"),
              "Sembuh": ("total_recovered", config.SERIES_COLORS["recovered"], "Sembuh")}
    c, color, name = colmap[metric]
    log_y = st.checkbox("Skala logaritmik pada sumbu Y", value=False, key="ts_cum_log")
    ui.plot(viz.fig_cumulative(cum, c, f"{name} Kumulatif", f"{name} (kumulatif)", color, log_y, 400), key="ts_cumulative")

with tab_cmp:
    ui.section("Perbandingan Tren Antarprovinsi", f"Indikator mengikuti filter global: <b>{ctx.f.indicator}</b>.")
    ranked = ctx.tbl.sort_values("total_cases", ascending=False)["province"].tolist()
    chosen = st.multiselect("Provinsi yang dibandingkan (maks. 10)", ranked, default=ranked[:5], max_selections=10, key="ts_cmp_prov")
    spec = config.INDICATORS[ctx.f.indicator]
    smooth = True
    if spec["kind"] in ("period", "period_pm"):
        smooth = st.checkbox("Haluskan dengan rata-rata bergerak 7 hari", value=True, key="ts_cmp_smooth")
    if not chosen:
        st.info("Pilih minimal satu provinsi.")
    else:
        long = indicator_timeseries(ctx.scope, ctx.f.indicator, chosen, ctx.f.start, smooth)
        unit = spec["unit"]
        suffix = " (rata-rata 7 hari)" if spec["kind"] in ("period", "period_pm") and smooth else ""
        ui.plot(viz.fig_trend_compare(long, f"Perbandingan Tren: {ctx.f.indicator}{suffix}", f"{ctx.f.indicator} ({unit})"), key="ts_compare")
        if spec["kind"] == "ratio":
            st.caption("Rasio dihitung ulang tiap hari dari nilai kumulatif; hari dengan pembilang > penyebut atau tanpa kasus dikosongkan. Rasio awal pandemi sangat fluktuatif karena penyebut kecil.")

with tab_surge:
    ui.section("Periode Lonjakan Terdeteksi", "Berdasarkan parameter pada panel di atas. Hasil bersifat deskriptif atas pola data yang dipilih.")
    if periods:
        tbl = pd.DataFrame([{
            "Periode": f"#{p['nomor']}", "Mulai": p["start"], "Selesai": p["end"], "Durasi (hari)": p["days"],
            "Puncak MA-7 (kasus/hari)": p["peak_ma7"], "Tanggal Puncak MA-7": p["peak_date"],
            "Kasus Harian Tertinggi": p["peak_daily"], "Total Kasus Baru dalam Periode": p["total_cases"]} for p in periods])
        st.dataframe(tbl, hide_index=True, width="stretch", column_config={
            "Mulai": st.column_config.DateColumn(format="DD/MM/YYYY"), "Selesai": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Tanggal Puncak MA-7": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Puncak MA-7 (kasus/hari)": st.column_config.NumberColumn(format="%d"),
            "Kasus Harian Tertinggi": st.column_config.NumberColumn(format="%d"),
            "Total Kasus Baru dalam Periode": st.column_config.NumberColumn(format="%d")})
    else:
        st.info("Tidak ada periode lonjakan terdeteksi pada rentang ini dengan parameter saat ini. Perlebar rentang tanggal atau turunkan prominence.")
    peaks = province_peaks(ctx.period)
    if not peaks.empty:
        st.markdown("**Puncak per provinsi** (10 teratas menurut kasus harian tertinggi)")
        top = peaks.sort_values("peak_daily", ascending=False).head(10)[
            ["province", "peak_daily", "peak_daily_date", "peak_ma7", "peak_ma7_date", "peak_daily_per_million"]]
        top.columns = ["Provinsi", "Kasus Harian Tertinggi", "Tanggal", "Puncak MA-7", "Tanggal MA-7", "Puncak Harian per Sejuta"]
        st.dataframe(top, hide_index=True, width="stretch", column_config={
            "Kasus Harian Tertinggi": st.column_config.NumberColumn(format="%d"), "Puncak MA-7": st.column_config.NumberColumn(format="%.0f"),
            "Tanggal": st.column_config.DateColumn(format="DD/MM/YYYY"), "Tanggal MA-7": st.column_config.DateColumn(format="DD/MM/YYYY"),
            "Puncak Harian per Sejuta": st.column_config.NumberColumn(format="%.1f")})

ui.section("Analytical Insights", "Dihitung dari data pada filter aktif.")
peaks_all = province_peaks(ctx.period)
ui.render_insights(time_series_insights(ctx.daily, periods, peak_window(ctx.daily, "new_cases", 28), peaks_all, len(ctx.provinces)))
ui.footer()
