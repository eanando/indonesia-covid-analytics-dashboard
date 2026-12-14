"""Pembangun grafik Plotly dengan tema Premium Healthcare Analytics yang konsisten."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from utils import config
from utils.analytics import indicator_column
from utils.formatting import format_compact, format_date, format_decimal, format_int, format_indicator_value

C = config.COLORS
FONT = "Inter, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"

SCALES = {
    "Teal": [[0, "#E6F6F6"], [0.25, "#A9E0DE"], [0.5, "#4FC1BE"], [0.75, "#0F9D9A"], [1, "#075B5A"]],
    "Reds": [[0, "#FCEBEA"], [0.25, "#F5BDB9"], [0.5, "#E88983"], [0.75, "#D9534F"], [1, "#8F1F1C"]],
    "Greens": [[0, "#E8F6EE"], [0.25, "#B5E3C9"], [0.5, "#6CC596"], [0.75, "#2FA36B"], [1, "#16643F"]],
    "Oranges": [[0, "#FDF3E1"], [0.25, "#F8DDA6"], [0.5, "#F1BE62"], [0.75, "#E8A33D"], [1, "#9A5F0C"]],
}
DIVERGING = [[0, "#D9534F"], [0.5, "#FFFFFF"], [1, "#0F9D9A"]]


# --------------------------------------------------------------------------- #
# Gaya dasar
# --------------------------------------------------------------------------- #
def style(fig: go.Figure, title: str | None = None, x_title: str | None = None, y_title: str | None = None,
          height: int = 380, legend: bool = True, hovermode: str | None = None) -> go.Figure:
    """Terapkan tema konsisten: font, grid halus, legenda horizontal, separator angka Indonesia."""
    fig.update_layout(
        title=dict(text=title, x=0.01, xanchor="left", font=dict(size=16, color=C["navy"], family=FONT)) if title else None,
        font=dict(family=FONT, size=12, color=C["navy"]),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=10, r=20, t=60 if title else 20, b=10),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, title_text="",
                    font=dict(size=11)),
        separators=",.",
        hoverlabel=dict(bgcolor="white", font=dict(family=FONT, size=12, color=C["navy"]), bordercolor=C["grid"]),
    )
    if hovermode:
        fig.update_layout(hovermode=hovermode)
    fig.update_xaxes(showgrid=False, linecolor=C["grid"], tickfont=dict(size=11), automargin=True)
    fig.update_yaxes(gridcolor=C["grid"], zeroline=False, tickfont=dict(size=11), automargin=True)
    if x_title is not None:
        fig.update_xaxes(title_text=x_title, title_font=dict(size=12, color=C["slate"]))
    if y_title is not None:
        fig.update_yaxes(title_text=y_title, title_font=dict(size=12, color=C["slate"]))
    return fig


def empty_figure(message: str = "Tidak ada data untuk filter yang dipilih.", height: int = 320) -> go.Figure:
    """Grafik kosong dengan pesan (dipakai ketika filter menghasilkan 0 baris)."""
    fig = go.Figure()
    fig.add_annotation(text=message, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                       font=dict(size=14, color=C["slate"]))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style(fig, height=height, legend=False)


def add_surge_bands(fig: go.Figure, periods: list[dict], row: int | None = None, col: int | None = None) -> go.Figure:
    """Tambahkan pita latar pada periode lonjakan terdeteksi."""
    for p in periods:
        kwargs = dict(x0=p["start"], x1=p["end"], fillcolor=C["amber"], opacity=0.13, line_width=0, layer="below",
                      annotation_text=f"Lonjakan #{p['nomor']}", annotation_position="top left",
                      annotation_font=dict(size=10, color=C["slate"]))
        if row:
            kwargs.update(row=row, col=col or 1)
        fig.add_vrect(**kwargs)
    return fig


# --------------------------------------------------------------------------- #
# Deret waktu
# --------------------------------------------------------------------------- #
def fig_daily_with_ma(daily: pd.DataFrame, column: str, title: str, y_title: str, color: str,
                      periods: list[dict] | None = None, height: int = 380) -> go.Figure:
    """Garis harian (tipis) + rata-rata bergerak 7 hari (tebal)."""
    if daily.empty:
        return empty_figure()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=daily["date"], y=daily[column], name="Harian", mode="lines",
                             line=dict(color=color, width=1), opacity=0.45,
                             hovertemplate="%{y:,.0f}<extra>Harian</extra>"))
    fig.add_trace(go.Scatter(x=daily["date"], y=daily[f"{column}_ma7"], name="Rata-rata 7 hari", mode="lines",
                             line=dict(color=color, width=2.8),
                             hovertemplate="%{y:,.0f}<extra>Rata-rata 7 hari</extra>"))
    if periods:
        add_surge_bands(fig, periods)
    return style(fig, title, "Tanggal", y_title, height, hovermode="x unified")


def fig_deaths_recovered(daily: pd.DataFrame, height: int = 460) -> go.Figure:
    """Dua panel bertumpuk (skala sumbu terpisah) untuk kematian dan kesembuhan harian."""
    if daily.empty:
        return empty_figure()
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1,
                        subplot_titles=("Kematian baru per hari", "Kesembuhan baru per hari"))
    for row, (col, color, name) in enumerate([("new_deaths", config.SERIES_COLORS["deaths"], "Kematian"),
                                              ("new_recovered", config.SERIES_COLORS["recovered"], "Sembuh")], start=1):
        fig.add_trace(go.Scatter(x=daily["date"], y=daily[col], mode="lines", name=f"{name} harian",
                                 line=dict(color=color, width=1), opacity=0.4,
                                 hovertemplate="%{y:,.0f}<extra>" + name + " harian</extra>"), row=row, col=1)
        fig.add_trace(go.Scatter(x=daily["date"], y=daily[f"{col}_ma7"], mode="lines", name=f"{name} (rata-rata 7 hari)",
                                 line=dict(color=color, width=2.6),
                                 hovertemplate="%{y:,.0f}<extra>" + name + " (7 hari)</extra>"), row=row, col=1)
    style(fig, "Perkembangan Kematian dan Kesembuhan Harian", None, None, height, hovermode="x unified")
    fig.update_yaxes(title_text="Jiwa / hari", row=1, col=1, title_font=dict(size=12, color=C["slate"]))
    fig.update_yaxes(title_text="Orang / hari", row=2, col=1, title_font=dict(size=12, color=C["slate"]))
    fig.update_xaxes(title_text="Tanggal", row=2, col=1, title_font=dict(size=12, color=C["slate"]))
    for ann in fig.layout.annotations:
        ann.update(font=dict(size=12, color=C["slate"]), x=0.0, xanchor="left")
    return fig


def fig_cumulative(cum: pd.DataFrame, column: str, title: str, y_title: str, color: str, log_y: bool = False,
                   height: int = 380) -> go.Figure:
    """Garis kumulatif (area ringan)."""
    if cum.empty:
        return empty_figure()
    fig = go.Figure(go.Scatter(x=cum["date"], y=cum[column], mode="lines", fill="tozeroy",
                               line=dict(color=color, width=2.6), fillcolor=_rgba(color, 0.12),
                               hovertemplate="%{y:,.0f}<extra></extra>", name=title))
    style(fig, title, "Tanggal", y_title, height, legend=False, hovermode="x unified")
    if log_y:
        fig.update_yaxes(type="log")
    return fig


def fig_trend_compare(long: pd.DataFrame, title: str, y_title: str, height: int = 420) -> go.Figure:
    """Perbandingan tren antarprovinsi (format panjang: date, province, value)."""
    if long.empty:
        return empty_figure()
    order = long.groupby("province")["value"].max().sort_values(ascending=False).index.tolist()
    fig = px.line(long, x="date", y="value", color="province", category_orders={"province": order},
                  color_discrete_sequence=config.QUALITATIVE)
    fig.update_traces(line=dict(width=2.2), hovertemplate="%{y:,.1f}<extra>%{fullData.name}</extra>")
    return style(fig, title, "Tanggal", y_title, height, hovermode="x unified")


# --------------------------------------------------------------------------- #
# Ranking & perbandingan provinsi
# --------------------------------------------------------------------------- #
def fig_bar_top(tbl: pd.DataFrame, column: str, title: str, x_title: str, color: str, n: int = 10,
                unit: str = "", height: int | None = None, ascending: bool = False) -> go.Figure:
    """Bar chart horizontal peringkat provinsi (nilai tertinggi di atas)."""
    d = tbl.dropna(subset=[column])
    if d.empty:
        return empty_figure()
    d = d.sort_values(column, ascending=ascending).head(n).iloc[::-1]
    labels = [format_indicator_value(v, unit) for v in d[column]]
    fig = go.Figure(go.Bar(x=d[column], y=d["province"], orientation="h", marker_color=color,
                           text=labels, textposition="outside", cliponaxis=False,
                           customdata=labels, hovertemplate="<b>%{y}</b><br>%{customdata}<extra></extra>"))
    h = height or max(300, 28 * len(d) + 110)
    style(fig, title, x_title, None, h, legend=False)
    fig.update_xaxes(showgrid=True, gridcolor=C["grid"])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=11))
    fig.update_layout(margin=dict(l=10, r=70, t=60, b=10))
    return fig


def fig_triple_bars(tbl: pd.DataFrame, n: int = 10, height: int | None = None) -> go.Figure:
    """Perbandingan kasus, kematian, dan sembuh pada provinsi dengan kasus terbanyak (3 panel, skala terpisah)."""
    d = tbl.sort_values("total_cases", ascending=False).head(n).iloc[::-1]
    if d.empty:
        return empty_figure()
    fig = make_subplots(rows=1, cols=3, shared_yaxes=True, horizontal_spacing=0.03,
                        subplot_titles=("Kasus terkonfirmasi", "Kematian", "Sembuh"))
    for i, (col, color) in enumerate([("total_cases", config.SERIES_COLORS["cases"]),
                                      ("total_deaths", config.SERIES_COLORS["deaths"]),
                                      ("total_recovered", config.SERIES_COLORS["recovered"])], start=1):
        fig.add_trace(go.Bar(x=d[col], y=d["province"], orientation="h", marker_color=color,
                             customdata=[format_int(v) for v in d[col]],
                             hovertemplate="<b>%{y}</b><br>%{customdata}<extra></extra>"), row=1, col=i)
    style(fig, f"Perbandingan Kasus, Kematian, dan Kesembuhan ({len(d)} Provinsi dengan Kasus Terbanyak)", None, None,
          height or max(340, 30 * len(d) + 130), legend=False)
    for ann in fig.layout.annotations:
        ann.update(font=dict(size=12, color=C["slate"]))
    fig.update_xaxes(showgrid=True, gridcolor=C["grid"], tickformat=".2s", title_text="Jumlah (kumulatif)",
                     title_font=dict(size=11, color=C["slate"]))
    fig.update_yaxes(showgrid=False)
    return fig


# --------------------------------------------------------------------------- #
# Peta
# --------------------------------------------------------------------------- #
def fig_choropleth(tbl: pd.DataFrame, geojson: dict, label: str, spec: dict, log_scale: bool = False,
                   height: int = 520) -> go.Figure:
    """Peta choropleth provinsi. Provinsi di luar filter digambar abu-abu sebagai konteks.

    Kunci penghubung: ``feature.id`` pada GeoJSON = nama provinsi pada dataset.
    """
    col = indicator_column(label)
    unit = spec["unit"]
    all_names = [f["id"] for f in geojson["features"]]

    fig = go.Figure()
    fig.add_trace(go.Choropleth(geojson=geojson, locations=all_names, z=[0] * len(all_names), featureidkey="id",
                                colorscale=[[0, "#E7EDF3"], [1, "#E7EDF3"]], showscale=False, hoverinfo="skip",
                                marker=dict(line=dict(color="white", width=0.5))))
    d = tbl.dropna(subset=[col])
    if d.empty:
        fig.add_annotation(text="Tidak ada nilai yang tersedia untuk indikator ini.", x=0.5, y=0.5, xref="paper",
                           yref="paper", showarrow=False, font=dict(size=14, color=C["slate"]))
    else:
        values = d[col].astype(float)
        use_log = bool(log_scale and (values > 0).all() and values.max() > values.min())
        z = np.log10(values) if use_log else values
        colorbar = dict(title=dict(text=unit if unit != "per sejuta" else "per sejuta", font=dict(size=11)),
                        thickness=12, len=0.7, outlinewidth=0, tickfont=dict(size=10))
        if use_log:
            lo, hi = math.floor(z.min()), math.ceil(z.max())
            ticks = list(range(lo, hi + 1))
            colorbar.update(tickvals=ticks, ticktext=[format_compact(10 ** t) for t in ticks])
            colorbar["title"]["text"] = f"{unit} (skala log)"
        hover = [format_indicator_value(v, unit) for v in values]
        fig.add_trace(go.Choropleth(
            geojson=geojson, locations=d["province"], z=z, featureidkey="id",
            colorscale=SCALES.get(spec["scale"], SCALES["Teal"]), colorbar=colorbar,
            marker=dict(line=dict(color="white", width=0.6)),
            customdata=np.column_stack([hover, d["island"].astype(str)]),
            hovertemplate="<b>%{location}</b><br>" + label + ": %{customdata[0]}<br>Pulau: %{customdata[1]}<extra></extra>",
        ))
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    style(fig, f"Peta Persebaran: {label}", None, None, height, legend=False)
    fig.update_layout(margin=dict(l=0, r=0, t=50, b=0))
    return fig


# --------------------------------------------------------------------------- #
# Korelasi & hubungan variabel
# --------------------------------------------------------------------------- #
def fig_corr_heatmap(corr: pd.DataFrame, title: str, height: int = 520) -> go.Figure:
    """Heatmap matriks korelasi (-1..1)."""
    if corr.empty:
        return empty_figure()
    fig = go.Figure(go.Heatmap(z=corr.values, x=corr.columns, y=corr.index, zmin=-1, zmax=1, colorscale=DIVERGING,
                               text=np.round(corr.values, 2), texttemplate="%{text:.2f}", textfont=dict(size=11),
                               colorbar=dict(title="r", thickness=12, outlinewidth=0),
                               hovertemplate="%{y}<br>%{x}<br>r = %{z:.2f}<extra></extra>"))
    style(fig, title, None, None, height, legend=False)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(tickangle=-35, showgrid=False)
    return fig


def fig_scatter(df: pd.DataFrame, x: str, y: str, x_title: str, y_title: str, title: str, color: str | None = "island",
                size: str | None = None, log_x: bool = False, log_y: bool = False, fit_line: bool = True,
                height: int = 430) -> go.Figure:
    """Scatter/bubble antarprovinsi. Garis pas linear bersifat ilustratif (pada skala log bila sumbu log)."""
    d = df.dropna(subset=[x, y]).copy()
    if size:
        d = d.dropna(subset=[size])
        d = d[d[size] > 0]
    if log_x:
        d = d[d[x] > 0]
    if log_y:
        d = d[d[y] > 0]
    if d.empty:
        return empty_figure()
    fig = px.scatter(d, x=x, y=y, color=color, size=size, size_max=42 if size else None, hover_name="province",
                     color_discrete_map=config.ISLAND_COLORS if color == "island" else None,
                     category_orders={"island": config.ISLAND_ORDER} if color == "island" else None,
                     log_x=log_x, log_y=log_y)
    fig.update_traces(marker=dict(opacity=0.8, line=dict(width=0.8, color="white"),
                                  **({} if size else dict(size=11))))
    if fit_line and len(d) >= 3 and d[x].nunique() > 1:
        xs = np.log10(d[x]) if log_x else d[x]
        ys = np.log10(d[y]) if log_y else d[y]
        slope, intercept = np.polyfit(xs, ys, 1)
        grid = np.linspace(xs.min(), xs.max(), 50)
        fitted = slope * grid + intercept
        fig.add_trace(go.Scatter(x=10 ** grid if log_x else grid, y=10 ** fitted if log_y else fitted, mode="lines",
                                 name="Garis pas linear (ilustratif)", line=dict(color=C["slate"], width=1.6, dash="dash"),
                                 hoverinfo="skip"))
    style(fig, title, x_title, y_title, height, hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=C["grid"])
    return fig


# --------------------------------------------------------------------------- #
# Kualitas data
# --------------------------------------------------------------------------- #
def fig_coverage(cov: pd.DataFrame, expected: int = config.EXPECTED_PROVINCES, height: int = 300) -> go.Figure:
    """Jumlah provinsi yang memiliki observasi per tanggal."""
    if cov.empty:
        return empty_figure()
    fig = go.Figure(go.Scatter(x=cov["date"], y=cov["provinces_reported"], mode="lines", line=dict(color=C["teal"], width=2.4),
                               fill="tozeroy", fillcolor=_rgba(C["teal"], 0.12),
                               hovertemplate="%{y} provinsi<extra></extra>"))
    fig.add_hline(y=expected, line_dash="dot", line_color=C["slate"], annotation_text=f"Lengkap = {expected} provinsi",
                  annotation_position="bottom right", annotation_font=dict(size=10, color=C["slate"]))
    style(fig, "Cakupan Data: Jumlah Provinsi yang Memiliki Observasi per Tanggal", "Tanggal", "Jumlah provinsi", height,
          legend=False, hovermode="x unified")
    fig.update_yaxes(range=[0, expected + 3])
    return fig


def fig_missing_bar(report: pd.DataFrame, height: int = 320) -> go.Figure:
    """Persentase missing value per kolom (hanya kolom yang memiliki missing)."""
    d = report[report["Jumlah Missing"] > 0].sort_values("Persen Missing")
    if d.empty:
        return empty_figure("Tidak ada missing value pada data yang ditampilkan.", height)
    fig = go.Figure(go.Bar(x=d["Persen Missing"], y=d["Kolom"], orientation="h", marker_color=C["amber"],
                           text=[f"{format_decimal(v, 1)}%" for v in d["Persen Missing"]], textposition="outside",
                           cliponaxis=False, hovertemplate="<b>%{y}</b><br>%{x:.2f}% missing<extra></extra>"))
    style(fig, "Persentase Missing Value per Kolom", "Persen missing (%)", None, max(height, 28 * len(d) + 110), legend=False)
    fig.update_xaxes(range=[0, min(100, d["Persen Missing"].max() * 1.2 + 1)], showgrid=True, gridcolor=C["grid"])
    fig.update_yaxes(showgrid=False)
    fig.update_layout(margin=dict(l=10, r=60, t=60, b=10))
    return fig


def fig_national_vs_provincial(recon: pd.DataFrame, height: int = 320) -> go.Figure:
    """Selisih harian total kasus kumulatif: nasional dikurangi jumlah provinsi (diagnostik rekonsiliasi)."""
    if recon.empty:
        return empty_figure()
    fig = go.Figure(go.Scatter(x=recon["date"], y=recon["total_cases_selisih"], mode="lines",
                               line=dict(color=C["navy_2"], width=2), fill="tozeroy",
                               fillcolor=_rgba(C["navy_2"], 0.10),
                               hovertemplate="%{y:,.0f} kasus<extra></extra>"))
    fig.add_hline(y=0, line_color=C["slate"], line_width=1)
    return style(fig, "Selisih Total Kasus: Nasional − Jumlah Provinsi (per tanggal)", "Tanggal", "Selisih (kasus)", height,
                 legend=False, hovermode="x unified")


# --------------------------------------------------------------------------- #
# Util
# --------------------------------------------------------------------------- #
def _rgba(hex_color: str, alpha: float) -> str:
    """Hex '#RRGGBB' -> 'rgba(r,g,b,a)'."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"
