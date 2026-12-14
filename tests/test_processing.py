"""Uji unit fungsi analitik, format, dan insight."""
import numpy as np
import pandas as pd
import pytest

from utils import analytics as an
from utils.analytics import Filters
from utils.formatting import format_compact, format_date, format_decimal, format_int, format_percent, safe_ratio

F = lambda s, e, **kw: Filters(pd.Timestamp(s), pd.Timestamp(e), **kw)


# ----------------------------------------------------------- formatting
def test_formatting():
    assert format_int(1250000) == "1.250.000"
    assert format_compact(125000) == "125K"
    assert format_compact(1250000) == "1,25M"
    assert format_decimal(1234.5) == "1.234,50"
    assert format_percent(2.4567) == "2,46%"
    assert format_date("2021-07-12") == "12 Jul 2021"
    assert format_int(np.nan) == "–"


def test_safe_ratio_no_division_by_zero():
    assert np.isnan(safe_ratio(5, 0))
    assert np.isnan(safe_ratio(6, 5))  # pembilang > penyebut -> tidak valid
    assert safe_ratio(1, 4) == 25.0


# ----------------------------------------------------------- snapshot / KPI (data sintetis kecil)
def test_snapshot_uses_last_value_not_sum_over_days(toy_df):
    f = F("2021-01-01", "2021-01-04")
    tbl = an.province_table(an.scope_frame(toy_df, f), f)
    k = an.compute_kpis(tbl)
    assert k["total_cases"] == 10 + 2  # nilai terakhir A + B, BUKAN penjumlahan antarhari
    assert k["new_cases_period"] == 12


def test_kpi_follows_end_date(toy_df):
    f = F("2021-01-01", "2021-01-02")
    k = an.compute_kpis(an.province_table(an.scope_frame(toy_df, f), f))
    assert k["total_cases"] == 3 + 1


def test_period_start_changes_period_sum_not_cumulative(toy_df):
    f = F("2021-01-03", "2021-01-04")
    k = an.compute_kpis(an.province_table(an.scope_frame(toy_df, f), f))
    assert k["total_cases"] == 12 and k["new_cases_period"] == (6 - 3) + (10 - 6) + 1 + 0


def test_stale_province_is_as_of_not_zero(toy_df):
    d = toy_df[~((toy_df.province == "B") & (toy_df.date == "2021-01-04"))]
    f = F("2021-01-01", "2021-01-04")
    tbl = an.province_table(an.scope_frame(d, f), f)
    assert tbl.set_index("province").loc["B", "days_stale"] == 1
    assert an.compute_kpis(tbl)["total_cases"] == 10 + 2 and an.compute_kpis(tbl)["n_stale"] == 1


def test_island_and_province_filters(toy_df):
    assert an.resolve_provinces(toy_df, ("Papua",), ()) == ["B"]
    assert an.resolve_provinces(toy_df, (), ("A",)) == ["A"]
    assert an.resolve_provinces(toy_df, ("Papua",), ("A",)) == []
    f = F("2021-01-01", "2021-01-04", islands=("Papua",))
    assert an.compute_kpis(an.province_table(an.scope_frame(toy_df, f), f))["total_cases"] == 2


def test_empty_selection_returns_empty_table(toy_df):
    f = F("2021-01-01", "2021-01-04", provinces=("Z",))
    assert an.province_table(an.scope_frame(toy_df, f), f).empty


def test_cumulative_totals_forward_fill_only_trailing(toy_df):
    d = toy_df[~((toy_df.province == "B") & (toy_df.date == "2021-01-04"))]
    cum = an.cumulative_totals(d, pd.Timestamp("2021-01-01"))
    assert cum["total_cases"].iloc[-1] == 10 + 2  # B diteruskan dari hari sebelumnya, bukan nol


# ----------------------------------------------------------- korelasi
def test_correlation_basic():
    x = pd.Series([1, 2, 3, 4, 5.0]); y = x * 2
    r = an.correlation(x, y, "pearson")
    assert r["n"] == 5 and r["r"] == pytest.approx(1.0)
    assert np.isnan(an.correlation(x, pd.Series([1.0] * 5))["r"])  # konstan
    assert np.isnan(an.correlation(x.iloc[:2], y.iloc[:2])["r"])  # n < 3
    assert "kuat" in an.interpret_correlation(0.7) and "negatif" in an.interpret_correlation(-0.5)


# ----------------------------------------------------------- pada data nyata
def test_real_kpis_match_independent_calc(clean_df):
    f = F("2020-03-01", "2022-09-15")
    k = an.compute_kpis(an.province_table(an.scope_frame(clean_df, f), f))
    last = clean_df.sort_values("date").groupby("province").tail(1)
    assert k["total_cases"] == last["total_cases"].sum() == 6397357
    assert k["total_deaths"] == 157893 and k["n_stale"] == 2
    assert k["cfr"] == pytest.approx(157893 / 6397357 * 100)


def test_real_peak_values(clean_df):
    f = F("2020-03-01", "2022-09-15")
    daily = an.daily_totals(an.period_frame(an.scope_frame(clean_df, f), f))
    assert daily.loc[daily.new_cases.idxmax(), "date"] == pd.Timestamp("2022-02-16")
    assert daily["new_cases"].max() == 64718


def test_surge_detection_finds_ordered_periods(clean_df):
    f = F("2020-03-01", "2022-09-15")
    daily = an.daily_totals(an.period_frame(an.scope_frame(clean_df, f), f))
    periods = an.detect_surge_periods(daily)
    assert len(periods) == 3
    assert all(p["start"] <= p["peak_date"] <= p["end"] for p in periods)
    assert all(a["end"] < b["start"] for a, b in zip(periods, periods[1:]))
    assert an.detect_surge_periods(daily.iloc[:10]) == []


def test_indicator_table_has_no_inf(clean_df):
    f = F("2020-03-01", "2022-09-15")
    tbl = an.province_table(an.scope_frame(clean_df, f), f)
    from utils import config
    for label in config.INDICATORS:
        v = an.indicator_values(tbl, label)
        assert not np.isinf(v.dropna()).any(), label


def test_insights_follow_filters(clean_df):
    from utils.insights import overview_insights

    def run(f):
        scope = an.scope_frame(clean_df, f); period = an.period_frame(scope, f)
        tbl = an.province_table(scope, f)
        return overview_insights(tbl, an.daily_totals(period), period, f, an.compute_kpis(tbl))
    all_txt = " ".join(t for _, t in run(F("2020-03-01", "2022-09-15")))
    sul_txt = " ".join(t for _, t in run(F("2020-03-01", "2021-12-31", islands=("Sulawesi",))))
    assert "DKI Jakarta" in all_txt and "DKI Jakarta" not in sul_txt and all_txt != sul_txt
    assert "Sulawesi Selatan" in sul_txt
    empty = run(F("2020-03-01", "2022-09-15", provinces=("Tidak Ada",)))
    assert empty and empty[0][0] == "warn"


def test_province_peaks_per_million(clean_df):
    f = F("2020-03-01", "2022-09-15")
    peaks = an.province_peaks(an.period_frame(an.scope_frame(clean_df, f), f))
    assert len(peaks) == 34 and (peaks["peak_daily_per_million"] > 0).all()
