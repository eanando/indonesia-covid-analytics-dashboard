"""Halaman 5 — Data Explorer: tabel interaktif, pencarian, unduhan, dan laporan kualitas data."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import math  # noqa: E402

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from utils import config, ui  # noqa: E402
from utils import visualization as viz  # noqa: E402
from utils.data_loader import load_anomaly_log, load_audit_summary, load_quality_report  # noqa: E402
from utils.data_validation import anomaly_summary, coverage_by_date, incomplete_coverage_report, missing_value_report  # noqa: E402
from utils.formatting import format_date, format_int  # noqa: E402

DEFAULT_COLS = ["date", "province", "island", "new_cases", "new_deaths", "new_recovered", "total_cases", "total_deaths",
                "total_recovered", "total_active", "cfr", "crr", "population"]


@st.cache_data(show_spinner=False)
def _csv_bytes(df: pd.DataFrame) -> bytes:
    """CSV UTF-8 (dengan BOM agar terbaca benar di Excel)."""
    out = df.copy()
    if "date" in out:
        out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    return out.to_csv(index=False).encode("utf-8-sig")


ctx = ui.load_context()
ui.page_header("Halaman 5 · Data Explorer", "Explore COVID-19 Data",
               "Jelajahi dataset yang sudah dibersihkan: cari, urutkan, saring, unduh, dan periksa kualitas data. "
               "Tabel mengikuti filter global (rentang tanggal, pulau, provinsi).")
ui.filter_chips(ctx)

data = ctx.period  # baris pada rentang tanggal & cakupan wilayah terpilih
if data.empty:
    ui.empty_state()
    ui.footer()
    st.stop()

ui.section("Tabel Data Interaktif")
s1, s2, s3 = st.columns([2, 1, 1])
query = s1.text_input("Cari (provinsi, pulau, atau kode ISO)", placeholder="mis. Jawa, ID-JK, Sulawesi Tenggara")
anom_mode = s2.selectbox("Anomali", ["Semua baris", "Hanya baris anomali", "Tanpa baris anomali"])
cols = st.multiselect("Kolom yang ditampilkan", list(data.columns), default=[c for c in DEFAULT_COLS if c in data.columns])
if not cols:
    cols = DEFAULT_COLS

view = data
if query.strip():
    q = query.strip().lower()
    mask = (view["province"].str.lower().str.contains(q, regex=False) | view["island"].str.lower().str.contains(q, regex=False)
            | view["iso_code"].str.lower().str.contains(q, regex=False))
    view = view[mask]
flag_cols = [c for c in view.columns if c.startswith("flag_") and c != "flag_negative_new_active"]
any_anom = view[flag_cols].any(axis=1)
if anom_mode == "Hanya baris anomali":
    view = view[any_anom]
elif anom_mode == "Tanpa baris anomali":
    view = view[~any_anom]
s3.metric("Baris cocok", format_int(len(view)))

o1, o2, o3 = st.columns([2, 1, 1])
sort_col = o1.selectbox("Urutkan menurut", cols, index=cols.index("date") if "date" in cols else 0)
descending = o2.radio("Arah", ["Menurun", "Menaik"], horizontal=True) == "Menurun"
page_size = o3.selectbox("Baris per halaman", [25, 50, 100, 250, 500], index=1)

view = view.sort_values([sort_col, "province"] if sort_col != "province" else ["province", "date"],
                        ascending=[not descending, True] if sort_col != "province" else [not descending, True], na_position="last")
total_pages = max(1, math.ceil(len(view) / page_size))
page = st.number_input(f"Halaman (1–{total_pages})", min_value=1, max_value=total_pages, value=1, step=1)
lo, hi = (page - 1) * page_size, min(page * page_size, len(view))
st.caption(f"Menampilkan baris {format_int(lo + 1 if len(view) else 0)}–{format_int(hi)} dari {format_int(len(view))}. "
           "Sel kosong = nilai tidak tersedia/tidak valid (bukan nol).")

st.dataframe(view.iloc[lo:hi][cols], hide_index=True, width="stretch", height=520, column_config={
    "date": st.column_config.DateColumn("date", format="DD/MM/YYYY"),
    "cfr": st.column_config.NumberColumn("cfr (%)", format="%.2f"),
    "crr": st.column_config.NumberColumn("crr (%)", format="%.2f"),
})

d1, d2 = st.columns(2)
d1.download_button("Unduh hasil filter (CSV)", data=_csv_bytes(view), file_name="covid_filtered.csv", mime="text/csv",
                   icon=":material/download:", width="stretch", help="Semua kolom dan seluruh baris yang cocok dengan filter & pencarian (bukan hanya halaman ini).")
try:
    d2.download_button("Unduh dataset bersih lengkap (CSV)", data=config.CLEAN_CSV.read_bytes(), file_name="covid_clean.csv",
                       mime="text/csv", icon=":material/download:", width="stretch")
except OSError:
    d2.warning("covid_clean.csv tidak ditemukan. Jalankan scripts/preprocess.py.")

# ---------------------------------------------------------------- Kualitas data
ui.section("Ringkasan Kualitas Data", "Audit dilakukan pada berkas mentah; pembersihan tidak mengubah nilai historis (anomali hanya ditandai).")
audit = load_audit_summary()
m1, m2, m3, m4 = st.columns(4)
m1.metric("Baris mentah / kolom", f"{format_int(audit['baris_mentah'])} / {audit['kolom_mentah']}")
m2.metric("Baris provinsi / nasional", f"{format_int(audit['baris_provinsi'])} / {format_int(audit['baris_nasional'])}")
m3.metric("Duplikat (baris identik / date+provinsi)", f"{audit['duplikat_baris_identik_mentah']} / {audit['duplikat_date_provinsi']}")
m4.metric("Tanggal cakupan < 34 provinsi", format_int(audit["tanggal_cakupan_tidak_lengkap"]))

tab_q, tab_a, tab_m, tab_c = st.tabs(["Laporan Kualitas (38 Kolom)", "Anomali", "Missing Value", "Cakupan Tanggal"])
with tab_q:
    quality = load_quality_report()
    st.dataframe(quality, hide_index=True, width="stretch", height=460)
    st.download_button("Unduh data_quality_report.csv", data=quality.to_csv(index=False).encode("utf-8-sig"),
                       file_name="data_quality_report.csv", mime="text/csv", icon=":material/download:")
with tab_a:
    st.markdown("**Ringkasan anomali pada seluruh dataset provinsi** (tidak mengikuti filter)")
    st.dataframe(anomaly_summary(ctx.df), hide_index=True, width="stretch")
    st.markdown("**Pada filter aktif**")
    st.dataframe(anomaly_summary(data), hide_index=True, width="stretch")
    log = load_anomaly_log()
    st.caption(f"Log per baris berisi {format_int(len(log))} anomali (tanpa 'Kasus Aktif Baru negatif' yang hanya diringkas karena merupakan revisi pencatatan yang wajar).")
    st.download_button("Unduh anomaly_log.csv", data=log.to_csv(index=False).encode("utf-8-sig"), file_name="anomaly_log.csv",
                       mime="text/csv", icon=":material/download:")
with tab_m:
    report = missing_value_report(view[cols])
    st.markdown("**Missing value pada kolom yang ditampilkan (setelah filter & pencarian)**")
    mc1, mc2 = st.columns([1, 1])
    with mc1:
        st.dataframe(report, hide_index=True, width="stretch", height=360)
    with mc2:
        ui.plot(viz.fig_missing_bar(report), key="ex_missing")
    st.caption("Kolom rasio (cfr, crr) kosong berarti pembilang > penyebut atau tanpa kasus; Growth Factor kosong bila pembagi tidak tersedia. Tidak ada yang diisi nol.")
with tab_c:
    cov = coverage_by_date(ctx.df)
    ui.plot(viz.fig_coverage(cov), key="ex_cov")
    inc = incomplete_coverage_report(ctx.df)
    awal, akhir = inc[inc["pola"] == "Awal data"], inc[inc["pola"] == "Akhir data"]
    st.markdown(
        f"- **Awal data:** {len(awal)} tanggal ({format_date(awal['date'].min())} – {format_date(awal['date'].max())}) belum mencakup 34 provinsi "
        f"karena provinsi baru muncul pada berkas saat pertama kali memiliki baris. Penyebab pastinya tidak dapat dipastikan dari data, sehingga **tidak diisi nol**.\n"
        f"- **Akhir data:** {len(akhir)} tanggal ({', '.join(format_date(d) for d in akhir['date'])}) hanya mencakup "
        f"{', '.join(str(n) for n in akhir['provinsi_tercakup'])} provinsi; nilai kumulatif memakai observasi terakhir tiap provinsi."
    )
ui.footer()
