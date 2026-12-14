"""Komponen antarmuka Streamlit: CSS, sidebar, filter global, kartu KPI, insight, footer."""
from __future__ import annotations

import base64
import html
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from utils import config
from utils.analytics import (
    Filters,
    compute_kpis,
    daily_totals,
    period_frame,
    province_table,
    resolve_provinces,
    scope_frame,
)
from utils.data_loader import load_clean
from utils.formatting import format_date, format_decimal, format_int, format_number, format_percent

KEY_DATE, KEY_ISLANDS, KEY_PROVINCES, KEY_INDICATOR, KEY_NUMFMT = "f_date", "f_islands", "f_provinces", "f_indicator", "num_fmt"


# --------------------------------------------------------------------------- #
# Tema & aset
# --------------------------------------------------------------------------- #
def inject_css() -> None:
    """Muat stylesheet kustom."""
    try:
        css = config.CSS_PATH.read_text(encoding="utf-8")
    except OSError:
        st.warning("File assets/style.css tidak ditemukan; tampilan memakai tema default.")
        return
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def _logo_data_uri() -> str:
    """Logo sebagai data-URI agar dapat disisipkan pada HTML sidebar."""
    try:
        return "data:image/png;base64," + base64.b64encode(config.LOGO_PATH.read_bytes()).decode()
    except OSError:
        return ""


# --------------------------------------------------------------------------- #
# Filter global
# --------------------------------------------------------------------------- #
def _defaults(df: pd.DataFrame) -> dict:
    return {
        KEY_DATE: (df["date"].min().date(), df["date"].max().date()),
        KEY_ISLANDS: [],
        KEY_PROVINCES: [],
        KEY_INDICATOR: config.DEFAULT_INDICATOR,
        KEY_NUMFMT: "Lengkap",
    }


def reset_filters() -> None:
    """Callback tombol Reset: kembalikan semua filter global ke nilai awal."""
    for key, value in _defaults(load_clean()).items():
        st.session_state[key] = value


def get_filters(df: pd.DataFrame | None = None) -> Filters:
    """Baca filter global dari session state (dengan nilai awal bila belum ada)."""
    df = load_clean() if df is None else df
    for key, value in _defaults(df).items():
        st.session_state.setdefault(key, value)
    dmin, dmax = df["date"].min(), df["date"].max()
    raw = st.session_state[KEY_DATE]
    if isinstance(raw, (list, tuple)):
        start = raw[0] if len(raw) >= 1 else dmin
        end = raw[1] if len(raw) >= 2 else dmax  # pengguna baru memilih tanggal awal
    else:
        start, end = raw, dmax
    start = max(pd.Timestamp(start), dmin)
    end = min(pd.Timestamp(end), dmax)
    if start > end:
        start, end = end, start
    return Filters(start=start, end=end, islands=tuple(st.session_state[KEY_ISLANDS]),
                   provinces=tuple(st.session_state[KEY_PROVINCES]), indicator=st.session_state[KEY_INDICATOR])


def number_mode() -> str:
    """Preferensi format angka: 'Lengkap' atau 'Ringkas'."""
    return st.session_state.get(KEY_NUMFMT, "Lengkap")


def render_sidebar(pages: list) -> None:
    """Sidebar: identitas, menu navigasi, filter global, dan info sumber data."""
    df = load_clean()
    for key, value in _defaults(df).items():
        st.session_state.setdefault(key, value)

    with st.sidebar:
        st.markdown(
            f"""<div class="brand"><img src="{_logo_data_uri()}" alt="logo">
            <div><div class="brand-title">Indonesia<br>Health Analytics</div>
            <div class="brand-sub">COVID-19 Dashboard</div></div></div>""",
            unsafe_allow_html=True,
        )
        st.markdown('<div class="side-section">Navigasi</div>', unsafe_allow_html=True)
        for page in pages:
            st.page_link(page)

        st.markdown('<div class="side-section">Filter Global</div>', unsafe_allow_html=True)
        st.date_input("Rentang tanggal", min_value=df["date"].min().date(), max_value=df["date"].max().date(),
                      key=KEY_DATE, format="DD/MM/YYYY",
                      help="Mengatur periode analisis. Nilai kumulatif dibaca pada tanggal akhir.")
        island_options = [i for i in config.ISLAND_ORDER if i in set(df["island"])]
        st.multiselect("Pulau", island_options, key=KEY_ISLANDS, placeholder="Semua pulau")
        chosen = st.session_state[KEY_ISLANDS]
        prov_options = sorted(df.loc[df["island"].isin(chosen), "province"].unique()) if chosen else sorted(df["province"].unique())
        st.session_state[KEY_PROVINCES] = [p for p in st.session_state[KEY_PROVINCES] if p in prov_options]
        st.multiselect("Provinsi", prov_options, key=KEY_PROVINCES, placeholder="Semua provinsi")
        st.selectbox("Indikator", list(config.INDICATORS), key=KEY_INDICATOR,
                     help="Dipakai pada peta, peringkat, dan perbandingan tren antarprovinsi.")
        st.radio("Format angka", ["Lengkap", "Ringkas"], key=KEY_NUMFMT, horizontal=True,
                 help="Lengkap: 1.250.000 · Ringkas: 1,25M")
        st.button("Reset Filter", on_click=reset_filters, width="stretch", icon=":material/restart_alt:")

        st.markdown('<div class="side-section">Sumber Data</div>', unsafe_allow_html=True)
        st.markdown(
            f"""<div class="side-note"><b>covid_19_indonesia_time_series_all.csv</b><br>
            Data harian tingkat provinsi, {df['province'].nunique()} provinsi.<br>
            Rentang: <b>{format_date(df['date'].min())} – {format_date(df['date'].max())}</b></div>""",
            unsafe_allow_html=True,
        )


# --------------------------------------------------------------------------- #
# Konteks halaman
# --------------------------------------------------------------------------- #
@dataclass
class PageContext:
    """Kumpulan data turunan filter aktif yang dipakai semua halaman."""

    df: pd.DataFrame
    f: Filters
    scope: pd.DataFrame
    period: pd.DataFrame
    tbl: pd.DataFrame
    daily: pd.DataFrame
    kpis: dict
    provinces: list[str]
    mode: str

    @property
    def empty(self) -> bool:
        return self.tbl.empty


def load_context() -> PageContext:
    """Bangun konteks halaman dari filter global."""
    df = load_clean()
    f = get_filters(df)
    scope = scope_frame(df, f)
    period = period_frame(scope, f)
    tbl = province_table(scope, f)
    daily = daily_totals(period)
    return PageContext(df=df, f=f, scope=scope, period=period, tbl=tbl, daily=daily,
                       kpis=compute_kpis(tbl), provinces=resolve_provinces(df, f.islands, f.provinces), mode=number_mode())


# --------------------------------------------------------------------------- #
# Elemen tampilan
# --------------------------------------------------------------------------- #
def page_header(eyebrow: str, title: str, description: str) -> None:
    """Banner judul halaman."""
    st.markdown(
        f"""<div class="page-hero"><div class="eyebrow">{html.escape(eyebrow)}</div>
        <h1>{html.escape(title)}</h1><p>{html.escape(description)}</p></div>""",
        unsafe_allow_html=True,
    )


def filter_chips(ctx: PageContext) -> None:
    """Ringkasan filter aktif (chip)."""
    f = ctx.f
    n = len(ctx.provinces)
    prov_txt = "Semua provinsi" if (not f.provinces and not f.islands) else f"{n} provinsi"
    isl_txt = "Semua pulau" if not f.islands else ", ".join(f.islands)
    chips = [
        ("Periode", f"{format_date(f.start)} – {format_date(f.end)}"),
        ("Pulau", isl_txt),
        ("Cakupan", prov_txt),
        ("Indikator", f.indicator),
    ]
    st.markdown('<div class="filter-chips">' + "".join(
        f'<span class="chip">{html.escape(k)}: <b>{html.escape(v)}</b></span>' for k, v in chips) + "</div>",
        unsafe_allow_html=True)


def section(title: str, caption: str = "") -> None:
    """Judul seksi dengan keterangan singkat."""
    st.markdown(f'<div class="section-title">{html.escape(title)}</div>', unsafe_allow_html=True)
    if caption:
        st.markdown(f'<div class="section-caption">{caption}</div>', unsafe_allow_html=True)


def kpi_grid(cards: list[dict]) -> None:
    """Grid kartu KPI. Setiap kartu: label, value, sub, accent."""
    parts = []
    for c in cards:
        parts.append(
            f"""<div class="kpi-card" style="--accent:{c.get('accent', config.COLORS['teal'])}">
            <div class="kpi-label"><span class="kpi-dot"></span>{html.escape(c['label'])}</div>
            <div class="kpi-value">{c['value']}</div><div class="kpi-sub">{c.get('sub', '')}</div></div>"""
        )
    st.markdown(f'<div class="kpi-grid">{"".join(parts)}</div>', unsafe_allow_html=True)


def overview_kpi_cards(ctx: PageContext) -> list[dict]:
    """Enam KPI utama yang mengikuti filter aktif."""
    k, f, m = ctx.kpis, ctx.f, ctx.mode
    end = format_date(f.end)

    def plus(val):
        return "" if pd.isna(val) else f"+<b>{format_number(val, m)}</b> dalam periode terpilih"

    cr = config.COLORS
    return [
        dict(label="Total Confirmed Cases", value=format_number(k["total_cases"], m), accent=cr["teal"],
             sub=f"Kasus terkonfirmasi kumulatif per {end}. {plus(k['new_cases_period'])}"),
        dict(label="Total Deaths", value=format_number(k["total_deaths"], m), accent=cr["red"],
             sub=f"Kematian kumulatif per {end}. {plus(k['new_deaths_period'])}"),
        dict(label="Total Recovered", value=format_number(k["total_recovered"], m), accent=cr["green"],
             sub=f"Kesembuhan kumulatif per {end}. {plus(k['new_recovered_period'])}"),
        dict(label="Total Active Cases", value=format_number(k["total_active"], m), accent=cr["amber"],
             sub="Menurut dataset: Total Kasus − Kematian − Sembuh."),
        dict(label="Recovery Rate", value=format_percent(k["recovery_rate"]), accent=cr["cyan"],
             sub="Total Sembuh ÷ Total Kasus." if not pd.isna(k["recovery_rate"]) else "Tidak valid pada tanggal ini (Sembuh &gt; Kasus)."),
        dict(label="Case Fatality Rate", value=format_percent(k["cfr"]), accent=cr["navy_2"],
             sub="Total Kematian ÷ Total Kasus." if not pd.isna(k["cfr"]) else "Tidak valid pada tanggal ini."),
    ]


def render_insights(items: list[tuple[str, str]]) -> None:
    """Tampilkan daftar insight (level, teks)."""
    tags = {"info": "Insight", "good": "Positif", "warn": "Catatan"}
    for level, text in items:
        st.markdown(f'<div class="insight {level}"><span class="tag">{tags.get(level, "Insight")}</span>{text}</div>',
                    unsafe_allow_html=True)


def note(text: str, kind: str = "info") -> None:
    """Kotak catatan."""
    cls = "note-box warn" if kind == "warn" else "note-box"
    st.markdown(f'<div class="{cls}">{text}</div>', unsafe_allow_html=True)


def empty_state() -> None:
    """Pesan ketika filter tidak menghasilkan data."""
    st.warning("Tidak ada data untuk kombinasi filter saat ini. Perluas rentang tanggal atau pilihan wilayah, atau tekan **Reset Filter**.",
               icon=":material/filter_alt_off:")


def plot(fig, key: str | None = None) -> None:
    """Tampilkan grafik Plotly responsif dengan toolbar yang disederhanakan."""
    st.plotly_chart(fig, width="stretch", key=key,
                    config={"displaylogo": False, "responsive": True,
                            "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]})


def footer(extra: str = "") -> None:
    """Footer sumber data & catatan metodologi."""
    df = load_clean()
    st.markdown(
        f"""<div class="footer"><b>Sumber data:</b> covid_19_indonesia_time_series_all.csv — data harian COVID-19 Indonesia tingkat provinsi,
        {df['province'].nunique()} provinsi, {format_date(df['date'].min())} – {format_date(df['date'].max())}.
        Nilai kumulatif dibaca sebagai observasi terakhir yang valid per provinsi (tidak dijumlahkan antarhari); data nasional tidak dicampur dengan data provinsi.
        {extra}<br>Peta: batas provinsi GeoJSON (kode BPS) yang dicocokkan dengan nama provinsi pada dataset.
        Dibangun dengan Streamlit &amp; Plotly untuk tugas mata kuliah Visualisasi Data.</div>""",
        unsafe_allow_html=True,
    )
