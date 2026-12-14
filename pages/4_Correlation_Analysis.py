"""Halaman 4 — Correlation & Analytics: korelasi, scatter, bubble, perbandingan indikator."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from utils import config, ui  # noqa: E402
from utils import visualization as viz  # noqa: E402
from utils.analytics import correlation, interpret_correlation, lagged_daily_pairs  # noqa: E402
from utils.formatting import format_decimal, format_int  # noqa: E402
from utils.insights import correlation_insight  # noqa: E402

LABELS = {
    "population": "Populasi", "density": "Kepadatan Penduduk (jiwa/km²)", "total_cases": "Total Kasus",
    "total_deaths": "Total Kematian", "total_recovered": "Total Sembuh", "total_cases_pm": "Kasus per Sejuta",
    "total_deaths_pm": "Kematian per Sejuta", "ratio_total_deaths": "CFR (%)", "ratio_total_recovered": "Recovery Rate (%)",
}
MAX_POINTS = 8000

ctx = ui.load_context()
ui.page_header("Halaman 4 · Correlation & Analytics", "Health Data Analytics",
               "Eksplorasi hubungan antarindikator pada tingkat provinsi (nilai per tanggal akhir) dan tingkat provinsi-hari. "
               "Korelasi menggambarkan keterkaitan statistik, bukan sebab-akibat.")
ui.filter_chips(ctx)

if ctx.empty:
    ui.empty_state()
    ui.footer()
    st.stop()

tbl = ctx.tbl
n_prov = len(tbl)

ui.section("Pengaturan Analisis")
k1, k2, k3, k4 = st.columns([1.2, 1, 1, 1])
method_label = k1.radio("Metode korelasi", ["Spearman (disarankan)", "Pearson"], horizontal=False,
                        help="Spearman berbasis peringkat sehingga tahan terhadap sebaran miring dan pencilan (mis. DKI Jakarta). "
                             "Pearson mengukur hubungan linear dan sensitif terhadap pencilan.")
method = "spearman" if method_label.startswith("Spearman") else "pearson"
log_axes = k2.checkbox("Sumbu logaritmik (scatter provinsi)", value=True,
                       help="Disarankan karena nilai antarprovinsi sangat timpang. Titik bernilai ≤ 0 tidak dapat digambar pada skala log.")
smooth = k3.checkbox("Harian: rata-rata 7 hari", value=True, help="Meredam pola pelaporan harian pada pasangan kasus–kematian.")
lag = k4.slider("Harian: jeda kematian (hari)", 0, 28, 0, help="Membandingkan kasus hari t dengan kematian hari t + jeda.")

if n_prov < 3:
    ui.note("Korelasi tingkat provinsi memerlukan minimal 3 provinsi. Perluas filter pulau/provinsi untuk melihat analisis ini. "
            "Analisis harian di bawah tetap ditampilkan bila datanya cukup.", "warn")

# ---------------------------------------------------------------- Hitung lima pasangan
pairs_def = [
    ("Total Kasus × Populasi", tbl["population"], tbl["total_cases"], "provinsi"),
    ("Kasus per Sejuta × Kepadatan Penduduk", tbl["density"], tbl["total_cases_pm"], "provinsi"),
    ("Total Kematian × Total Kasus", tbl["total_cases"], tbl["total_deaths"], "provinsi"),
    ("Recovery Rate × Case Fatality Rate", tbl["ratio_total_deaths"], tbl["ratio_total_recovered"], "provinsi"),
]
daily_pairs = lagged_daily_pairs(ctx.period, lag=lag, smooth=smooth)
results = []
for name, x, y, level in pairs_def:
    results.append((name, level, correlation(x, y, "spearman"), correlation(x, y, "pearson")))
results.append((f"Kasus Baru × Kematian Baru (jeda {lag} hari)", "provinsi-hari",
                correlation(daily_pairs["new_cases"], daily_pairs["new_deaths"], "spearman"),
                correlation(daily_pairs["new_cases"], daily_pairs["new_deaths"], "pearson")))

rows = []
for name, level, sp, pe in results:
    chosen = sp if method == "spearman" else pe
    rows.append({
        "Pasangan Variabel": name, "Level Observasi": level, "n": chosen["n"],
        "Spearman r": sp["r"], "Pearson r": pe["r"],
        f"p-value ({'Spearman' if method == 'spearman' else 'Pearson'})": chosen["p"],
        "Interpretasi": interpret_correlation(chosen["r"]),
    })
ui.section("Ringkasan Koefisien Korelasi", f"Interpretasi memakai metode terpilih (<b>{method_label.split(' ')[0]}</b>). "
           "Provinsi-hari = tiap baris provinsi pada tanggal tertentu; observasi saling berkaitan sehingga p-value cenderung terlalu optimistis.")
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", column_config={
    "n": st.column_config.NumberColumn(format="%d"), "Spearman r": st.column_config.NumberColumn(format="%.3f"),
    "Pearson r": st.column_config.NumberColumn(format="%.3f"),
    f"p-value ({'Spearman' if method == 'spearman' else 'Pearson'})": st.column_config.NumberColumn(format="%.2e")})
ui.note("<b>Peringatan:</b> korelasi bukan kausalitas. Koefisien di atas hanya menggambarkan keterkaitan statistik pada data yang dipilih; "
        "faktor pelaporan, cakupan pengujian, dan perbedaan populasi dapat memengaruhi pola tanpa menunjukkan hubungan sebab-akibat.", "warn")

tab_heat, tab_scatter, tab_bubble = st.tabs(["Heatmap Korelasi", "Scatter Plot", "Bubble Chart & Perbandingan Indikator"])

# ---------------------------------------------------------------- Heatmap
with tab_heat:
    ui.section("Matriks Korelasi Antarindikator Provinsi", f"Metode {method_label.split(' ')[0]}; n = {format_int(n_prov)} provinsi (pasangan lengkap per sel).")
    if n_prov >= 3:
        cols = list(LABELS)
        corr = tbl[cols].corr(method=method).rename(index=LABELS, columns=LABELS)
        ui.plot(viz.fig_corr_heatmap(corr, f"Korelasi {method_label.split(' ')[0]} Antarindikator (per provinsi)"), key="co_heat")
        st.caption("Sel kosong berarti pasangan tidak dapat dihitung (data valid < 2 titik atau tidak bervariasi).")
    else:
        st.info("Pilih minimal 3 provinsi untuk menampilkan matriks korelasi.")

# ---------------------------------------------------------------- Scatter
with tab_scatter:
    ui.section("Scatter Plot Hubungan Antarvariabel", "Warna = pulau. Garis putus-putus = garis pas linear ilustratif (bukan model prediktif).")
    if n_prov >= 3:
        a, b = st.columns(2)
        with a:
            ui.plot(viz.fig_scatter(tbl, "population", "total_cases", "Populasi (jiwa)", "Total kasus", "Total Kasus vs Populasi", log_x=log_axes, log_y=log_axes), key="co_s1")
        with b:
            ui.plot(viz.fig_scatter(tbl, "density", "total_cases_pm", "Kepadatan penduduk (jiwa/km²)", "Total kasus per sejuta penduduk", "Kasus per Sejuta vs Kepadatan Penduduk", log_x=log_axes, log_y=False), key="co_s2")
        c, d = st.columns(2)
        with c:
            ui.plot(viz.fig_scatter(tbl, "total_cases", "total_deaths", "Total kasus", "Total kematian", "Total Kematian vs Total Kasus", log_x=log_axes, log_y=log_axes), key="co_s3")
        with d:
            ui.plot(viz.fig_scatter(tbl, "ratio_total_deaths", "ratio_total_recovered", "Case Fatality Rate (%)", "Recovery Rate (%)", "Recovery Rate vs Case Fatality Rate"), key="co_s4")
    else:
        st.info("Pilih minimal 3 provinsi untuk scatter plot tingkat provinsi.")

    st.markdown("**Kasus baru vs kematian baru (provinsi-hari)**")
    if len(daily_pairs) >= 3:
        shown = daily_pairs.sample(MAX_POINTS, random_state=0) if len(daily_pairs) > MAX_POINTS else daily_pairs
        fig = viz.fig_scatter(shown, "new_cases", "new_deaths",
                              "Kasus baru per hari" + (" (rata-rata 7 hari)" if smooth else ""),
                              f"Kematian baru per hari{f' (t + {lag} hari)' if lag else ''}" + (" (rata-rata 7 hari)" if smooth else ""),
                              "Kasus Baru vs Kematian Baru", color=None, fit_line=False, height=420)
        fig.update_traces(marker=dict(size=5, opacity=0.35))
        ui.plot(fig, key="co_s5")
        if len(daily_pairs) > MAX_POINTS:
            st.caption(f"Grafik menampilkan sampel acak {format_int(MAX_POINTS)} dari {format_int(len(daily_pairs))} pasangan; koefisien dihitung dari seluruh pasangan.")
    else:
        st.info("Data harian tidak cukup untuk pasangan ini pada filter yang dipilih.")

# ---------------------------------------------------------------- Bubble
with tab_bubble:
    ui.section("Bubble Chart Antarprovinsi", "Pilih sumbu dan ukuran gelembung untuk membandingkan indikator antarprovinsi.")
    if n_prov >= 2:
        opts = list(LABELS)
        b1, b2, b3 = st.columns(3)
        xk = b1.selectbox("Sumbu X", opts, index=opts.index("density"), format_func=LABELS.get)
        yk = b2.selectbox("Sumbu Y", opts, index=opts.index("total_cases_pm"), format_func=LABELS.get)
        sk = b3.selectbox("Ukuran gelembung", opts, index=opts.index("population"), format_func=LABELS.get)
        ui.plot(viz.fig_scatter(tbl, xk, yk, LABELS[xk], LABELS[yk], f"{LABELS[yk]} vs {LABELS[xk]} (ukuran: {LABELS[sk]})",
                                size=sk, log_x=log_axes and xk not in ("ratio_total_deaths", "ratio_total_recovered"),
                                log_y=False, fit_line=False, height=520), key="co_bubble")
        st.caption("Gelembung dengan nilai ukuran ≤ 0 atau kosong tidak digambar. Sumbu Y linear; sumbu X mengikuti pengaturan skala log di atas (kecuali rasio).")
    else:
        st.info("Pilih minimal 2 provinsi untuk bubble chart.")

ui.section("Analytical Insights", "Satu kalimat per pasangan variabel, dihitung dari data aktif.")
ui.render_insights([correlation_insight(name, sp if method == "spearman" else pe) for name, _, sp, pe in results])
ui.footer()
