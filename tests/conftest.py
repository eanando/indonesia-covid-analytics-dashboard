"""Fixture bersama. Sumber data nyata dipakai bila tersedia; fixture sintetis kecil hanya untuk uji unit logika."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from utils import config  # noqa: E402


@pytest.fixture(scope="session")
def raw_df():
    from utils.data_processing import read_raw
    if not config.RAW_CSV.exists():
        pytest.skip("Dataset mentah tidak tersedia")
    return read_raw()


@pytest.fixture(scope="session")
def clean_df(raw_df):
    from utils.data_processing import clean_provincial
    return clean_provincial(raw_df)


@pytest.fixture()
def toy_df():
    """Panel kecil sintetis (2 provinsi x 4 hari) KHUSUS untuk menguji logika; bukan data dashboard."""
    rows = []
    for prov, island, pop, tc in [("A", "Jawa", 1_000_000, [1, 3, 6, 10]), ("B", "Papua", 500_000, [0 + 1, 1, 2, 2])]:
        prev = 0
        for i, total in enumerate(tc):
            rows.append(dict(date=pd.Timestamp("2021-01-01") + pd.Timedelta(days=i), province=prov, island=island,
                             population=pop, density=10.0, area_km2=100, lat=0.0, lon=0.0, province_code=1,
                             new_cases=total - prev, new_deaths=0, new_recovered=0, new_active=total - prev,
                             total_cases=total, total_deaths=total // 5, total_recovered=total // 2,
                             total_active=total - total // 5 - total // 2))
            prev = total
    return pd.DataFrame(rows)
