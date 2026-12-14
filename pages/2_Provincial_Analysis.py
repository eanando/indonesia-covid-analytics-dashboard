"""Halaman 2 — Provincial Analysis: peta choropleth, peringkat, perbandingan, tabel."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from utils import config, ui  # noqa: E402
from utils import visualization as viz  # noqa: E402
from utils.analytics import indicator_column  # noqa: E402
from utils.data_loader import load_geojson  # noqa: E402
from utils.formatting import format_date  # noqa: E402
from utils.insights import provincial_insights  # noqa: E402

ctx = ui.load_context()
ui.page_header("Halaman 2 · Provincial Analysis", "Provincial Comparison & Geographic Analysis",
               "Bandingkan provinsi secara geografis dan numerik. Pilih indikator, pulau, provinsi, dan rentang tanggal pada filter global di sidebar.")
ui.filter_chips(ctx)

if ctx.empty:
    ui.empty_state()
    ui.footer()
    st.stop()

label = ctx.f.indicator
spec = config.INDICATORS[label]
col = indicator_column(label)
kind_note = {
    "cum": f"nilai kumulatif per {format_date(ctx.f.end)}",
    "cum_pm": f"nilai kumulatif per {format_date(ctx.f.end)} dibagi populasi",
    "ratio": f"rasio dari nilai kumulatif per {format_date(ctx.f.end)}; provinsi dengan rasio tidak valid dikosongkan",
    "period": f"jumlah harian pada {format_date(ctx.f.start)} – {format_date(ctx.f.end)}",
    "period_pm": f"jumlah dalam periode {format_date(ctx.f.start)} – {format_date(ctx.f.end)} dibagi populasi",
}[spec["kind"]]

ui.section(f"Peta & Peringkat — {label}", f"{spec['help']} Dasar perhitungan: {kind_note}.")
ctl1, ctl2 = st.columns([1, 2])
with ctl1:
    log_scale = st.checkbox("Skala warna logaritmik", value=spec["kind"] in ("cum", "period"),
                            help="Membantu membedakan provinsi kecil ketika nilai sangat timpang (mis. DKI Jakarta).")
with ctl2:
    n_max = len(ctx.tbl)
    rank_n = n_max if n_max <= 3 else st.slider("Jumlah provinsi pada peringkat", 3, n_max, min(15, n_max))

map_col, rank_col = st.columns([3, 2])
with map_col:
    try:
        geojson = load_geojson()
        ui.plot(viz.fig_choropleth(ctx.tbl, geojson, label, spec, log_scale=log_scale), key="pa_map")
    except (OSError, ValueError) as exc:
        st.warning(f"Peta tidak dapat dimuat ({exc}). Ditampilkan grafik peringkat sebagai gantinya.")
with rank_col:
    ui.plot(viz.fig_bar_top(ctx.tbl, col, f"Peringkat Provinsi: {label}", f"{label} ({spec['unit']})",
                            config.COLORS["teal"], rank_n, spec["unit"], height=520), key="pa_rank")

ui.section("Analytical Insights", "Ringkasan otomatis untuk indikator dan cakupan yang dipilih.")
ui.render_insights(provincial_insights(ctx.tbl, label, ctx.f))

ui.section("Perbandingan Kasus, Kematian, dan Kesembuhan",
           "Tiga panel memakai skala sumbu masing-masing agar kematian tetap terbaca di samping kasus.")
n_cmp = len(ctx.tbl) if len(ctx.tbl) <= 3 else st.slider("Jumlah provinsi pada perbandingan", 3, len(ctx.tbl), min(10, len(ctx.tbl)), key="pa_cmp_n")
ui.plot(viz.fig_triple_bars(ctx.tbl, n_cmp), key="pa_triple")

ui.section("Tabel Perbandingan Antarprovinsi", f"Diurutkan menurut {label}. Klik judul kolom untuk mengurutkan ulang.")
t = ctx.tbl.sort_values(col, ascending=False, na_position="last").reset_index(drop=True)
view = t.assign(rank=range(1, len(t) + 1))[[
    "rank", "province", "island", "population", "total_cases", "total_deaths", "total_recovered", "total_active",
    "total_cases_pm", "ratio_total_deaths", "ratio_total_recovered", "new_cases_period", "last_date"]]
view = view.rename(columns={
    "rank": "Peringkat", "province": "Provinsi", "island": "Pulau", "population": "Populasi", "total_cases": "Total Kasus",
    "total_deaths": "Total Kematian", "total_recovered": "Total Sembuh", "total_active": "Kasus Aktif",
    "total_cases_pm": "Kasus per Sejuta", "ratio_total_deaths": "CFR (%)", "ratio_total_recovered": "Recovery Rate (%)",
    "new_cases_period": "Kasus Baru (periode)", "last_date": "Data Terakhir"})
st.dataframe(
    view, hide_index=True, width="stretch", height=min(740, 38 * (len(view) + 1) + 4),
    column_config={
        "Populasi": st.column_config.NumberColumn(format="%d"),
        "Total Kasus": st.column_config.NumberColumn(format="%d"),
        "Total Kematian": st.column_config.NumberColumn(format="%d"),
        "Total Sembuh": st.column_config.NumberColumn(format="%d"),
        "Kasus Aktif": st.column_config.NumberColumn(format="%d"),
        "Kasus per Sejuta": st.column_config.NumberColumn(format="%.1f"),
        "CFR (%)": st.column_config.NumberColumn(format="%.2f"),
        "Recovery Rate (%)": st.column_config.NumberColumn(format="%.2f"),
        "Kasus Baru (periode)": st.column_config.NumberColumn(format="%d"),
        "Data Terakhir": st.column_config.DateColumn(format="DD/MM/YYYY"),
    },
)
st.caption("Sel kosong = nilai tidak valid atau tidak tersedia (bukan nol). "
           "'Data Terakhir' lebih awal dari tanggal akhir filter berarti provinsi tersebut tidak memiliki observasi pada tanggal akhir.")
ui.footer()
