"""Uji integritas data hasil preprocessing (pada dataset nyata)."""
import numpy as np
import pandas as pd

from utils import config
from utils.data_processing import parse_percent
from utils.data_validation import coverage_by_date, incomplete_coverage_report


def test_raw_shape(raw_df):
    assert raw_df.shape == (31822, 38)


def test_only_province_rows_and_no_national_mix(clean_df):
    assert clean_df["province"].nunique() == 34
    assert "Indonesia" not in set(clean_df["province"])
    assert len(clean_df) == 30893


def test_no_duplicates(clean_df):
    assert not clean_df.duplicated(["date", "province"]).any()


def test_date_range(clean_df):
    assert clean_df["date"].min() == pd.Timestamp("2020-03-01")
    assert clean_df["date"].max() == pd.Timestamp("2022-09-15")
    assert str(clean_df["date"].dtype).startswith("datetime64")


def test_percent_parsing():
    s = pd.Series(["51.28%", "0.00%", " 100.00% ", "abc", None])
    out = parse_percent(s)
    assert out.iloc[0] == 51.28 and out.iloc[1] == 0 and out.iloc[2] == 100
    assert np.isnan(out.iloc[3]) and np.isnan(out.iloc[4])


def test_ratios_recomputed_and_invalid_are_nan_not_zero(clean_df):
    bad = clean_df[clean_df["flag_recovered_gt_cases"]]
    assert len(bad) == 288 and bad["crr"].isna().all()
    bad_d = clean_df[clean_df["flag_deaths_gt_cases"]]
    assert len(bad_d) == 43 and bad_d["cfr"].isna().all()
    ok = clean_df[~clean_df["flag_deaths_gt_cases"]]
    assert np.allclose(ok["cfr"], ok["total_deaths"] / ok["total_cases"] * 100)
    assert ((clean_df["cfr"].dropna() >= 0) & (clean_df["cfr"].dropna() <= 100)).all()


def test_raw_values_not_altered(raw_df, clean_df):
    """Nilai kumulatif pada data bersih identik dengan data mentah (tidak ada perubahan diam-diam)."""
    raw = raw_df[raw_df["Location Level"] == "Province"].copy()
    raw["date"] = pd.to_datetime(raw["Date"], format="%m/%d/%Y")
    m = clean_df.merge(raw, left_on=["date", "province"], right_on=["date", "Location"])
    assert len(m) == len(clean_df)
    for a, b in [("total_cases", "Total Cases"), ("total_deaths", "Total Deaths"), ("total_recovered", "Total Recovered"),
                 ("new_active", "New Active Cases"), ("total_active", "Total Active Cases")]:
        assert (m[a] == m[b]).all(), a


def test_negative_new_active_kept(clean_df):
    assert (clean_df["new_active"] < 0).sum() == 12696  # tidak dihapus


def test_missing_not_filled_with_zero(clean_df):
    assert clean_df["growth_new_cases"].isna().sum() > 0
    assert clean_df["total_cities"].isna().sum() > 0


def test_cumulative_monotonic(clean_df):
    for col in ("total_cases", "total_deaths", "total_recovered"):
        assert (clean_df.sort_values(["province", "date"]).groupby("province")[col].diff().dropna() >= 0).all()


def test_coverage_report(clean_df):
    inc = incomplete_coverage_report(clean_df)
    assert len(inc) == 41
    last = inc[inc["pola"] == "Akhir data"]
    assert list(last["date"].dt.strftime("%Y-%m-%d")) == ["2022-09-15"] and int(last["provinsi_tercakup"].iloc[0]) == 32
    assert coverage_by_date(clean_df)["provinces_reported"].max() == 34


def test_geojson_matches_dataset(clean_df):
    import json
    g = json.loads(config.GEOJSON_PATH.read_text(encoding="utf-8"))
    ids = {f["id"] for f in g["features"]}
    assert ids == set(clean_df["province"])
    # kode BPS pada GeoJSON harus sama dengan tabel kode
    assert all(config.PROVINCE_CODES[f["id"]] == f["properties"]["kode"] for f in g["features"])


def test_geojson_geometry_contains_dataset_coordinates(clean_df):
    """Titik koordinat provinsi pada dataset harus berada dekat poligonnya (mendeteksi salah-lokasi)."""
    import json
    from shapely.geometry import Point, shape
    g = json.loads(config.GEOJSON_PATH.read_text(encoding="utf-8"))
    ref = clean_df.drop_duplicates("province").set_index("province")
    for f in g["features"]:
        geom = shape(f["geometry"])
        p = Point(ref.loc[f["id"], "lon"], ref.loc[f["id"], "lat"])
        assert geom.distance(p) < 1.0, f["id"]  # derajat; kepulauan memiliki titik pusat di laut
