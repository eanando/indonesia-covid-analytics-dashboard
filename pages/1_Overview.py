"""Halaman 1 — Overview: KPI, tren harian, peringkat provinsi, insight, kondisi data."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from utils import config, ui  # noqa: E402
from utils import visualization as viz  # noqa: E402
from utils.data_loader import load_clean, load_national  # noqa: E402
from utils.data_validation import reconcile_national_vs_provincial  # noqa: E402
from utils.formatting import format_date, format_decimal, format_int, format_percent  # noqa: E402
from utils.insights import overview_insights  # noqa: E402


@st.cache_data(show_spinner=False)
def _reconciliation() -> pd.DataFrame:
    """Rekonsiliasi nasional vs jumlah provinsi (seluruh data; tidak mengikuti filter)."""
    return reconcile_national_vs_provincial(load_clean(), load_national())


ctx = ui.load_context()
ui.page_header("Halaman 1 · Overview", "Indonesia COVID-19 Overview",
               "Gambaran umum pandemi COVID-19 di Indonesia berdasarkan data tingkat provinsi: indikator utama, "
               "tren harian, provinsi dengan beban tertinggi, dan insight otomatis yang mengikuti filter aktif.")
ui.filter_chips(ctx)

if ctx.empty:
    ui.empty_state()
    ui.footer()
    st.stop()

# ---------------------------------------------------------------- KPI
ui.section("Indikator Utama",
           "Nilai kumulatif adalah observasi terakhir yang valid per provinsi pada tanggal akhir filter, lalu dijumlahkan antarprovinsi "
           "(tidak dijumlahkan antarhari).")
ui.kpi_grid(ui.overview_kpi_cards(ctx))

# ---------------------------------------------------------------- Tren harian
ui.section("Perkembangan Harian", "Garis tipis = nilai harian, garis tebal = rata-rata bergerak 7 hari (trailing). Hari pertama tanpa 7 observasi tidak memiliki rata-rata.")
c1, c2 = st.columns(2)
with c1:
    ui.plot(viz.fig_daily_with_ma(ctx.daily, "new_cases", "Perkembangan Kasus Baru Harian", "Kasus baru per hari",
                                  config.SERIES_COLORS["cases"], height=460), key="ov_new_cases")
with c2:
    ui.plot(viz.fig_deaths_recovered(ctx.daily, height=460), key="ov_deaths_recovered")

# ---------------------------------------------------------------- Top 10
ui.section("10 Provinsi Teratas", f"Nilai kumulatif per {format_date(ctx.f.end)} pada provinsi yang masuk filter.")
c3, c4 = st.columns(2)
with c3:
    ui.plot(viz.fig_bar_top(ctx.tbl, "total_cases", "10 Provinsi dengan Total Kasus Tertinggi", "Total kasus terkonfirmasi",
                            config.SERIES_COLORS["cases"], 10, "kasus"), key="ov_top_cases")
with c4:
    ui.plot(viz.fig_bar_top(ctx.tbl, "total_deaths", "10 Provinsi dengan Kematian Tertinggi", "Total kematian",
                            config.SERIES_COLORS["deaths"], 10, "jiwa"), key="ov_top_deaths")

# ---------------------------------------------------------------- Insight + kondisi data
left, right = st.columns([3, 2])
with left:
    ui.section("Analytical Insights", "Dihitung otomatis dari data pada filter aktif.")
    ui.render_insights(overview_insights(ctx.tbl, ctx.daily, ctx.period, ctx.f, ctx.kpis))

with right:
    ui.section("Ringkasan Kondisi Data")
    p = ctx.period
    last_day = ctx.daily.iloc[-1] if not ctx.daily.empty else None
    rows = [
        ("Baris data dalam periode", format_int(len(p))),
        ("Provinsi pada cakupan", f"{ctx.kpis['n_provinces']} dari {config.EXPECTED_PROVINCES}"),
        ("Provinsi melapor di tanggal akhir", f"{int(last_day['provinces_reported'])} provinsi ({format_date(last_day['date'])})" if last_day is not None else "–"),
        ("Provinsi memakai nilai as-of", format_int(ctx.kpis["n_stale"])),
        ("Baris Sembuh > Kasus", format_int(int(p["flag_recovered_gt_cases"].sum()))),
        ("Baris Kematian > Kasus", format_int(int(p["flag_deaths_gt_cases"].sum()))),
        ("Baris Total Aktif negatif", format_int(int(p["flag_negative_total_active"].sum()))),
        ("Baris Aktif Baru negatif", format_int(int(p["flag_negative_new_active"].sum()))),
    ]
    table = "".join(f"<tr><td style='padding:.25rem .6rem .25rem 0;color:#5B6B7F'>{k}</td><td style='text-align:right;font-weight:600'>{v}</td></tr>" for k, v in rows)
    ui.note(f"<table style='width:100%;font-size:.86rem'>{table}</table>")
    st.caption("Anomali dipertahankan apa adanya dan ditandai (bukan dihapus). Lihat halaman Data Explorer untuk laporan lengkap.")

# ---------------------------------------------------------------- Rekonsiliasi nasional
with st.expander("Validasi data nasional vs jumlah provinsi (seluruh data, tidak mengikuti filter)"):
    recon = _reconciliation()
    last = recon.iloc[-1]
    gap = last["total_cases_selisih"]
    pct = gap / last["total_cases_nat"] * 100 if last["total_cases_nat"] else float("nan")
    st.markdown(
        f"Pada **{format_date(last['date'])}** (tanggal terakhir yang dimiliki kedua level), total kasus nasional = **{format_int(last['total_cases_nat'])}** "
        f"dan jumlah 34 provinsi (nilai terakhir per provinsi) = **{format_int(last['total_cases_prov'])}**; selisih **{format_int(gap)}** kasus "
        f"({format_percent(pct, 2)}). Rata-rata selisih absolut kasus baru harian: **{format_decimal(recon['new_cases_selisih'].abs().mean(), 1)}** kasus."
    )
    st.markdown("Karena angka nasional **tidak identik** dengan penjumlahan provinsi, dashboard tidak mencampur keduanya. "
                "Seluruh KPI, peringkat, dan grafik memakai data provinsi; data nasional hanya dipakai sebagai pembanding diagnostik ini.")
    ui.plot(viz.fig_national_vs_provincial(recon), key="ov_recon")

ui.footer()
