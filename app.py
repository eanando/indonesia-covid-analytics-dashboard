"""Entry point: Indonesia COVID-19 Analytics Dashboard.

Jalankan dengan:  streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st  # noqa: E402

from utils import config, ui  # noqa: E402
from utils.data_loader import load_clean  # noqa: E402

st.set_page_config(
    page_title=config.APP_TITLE,
    page_icon=str(config.LOGO_PATH) if config.LOGO_PATH.exists() else None,
    layout="wide",
    initial_sidebar_state="expanded",
)
ui.inject_css()

PAGES = [
    st.Page("pages/1_Overview.py", title="Overview", icon=":material/dashboard:", url_path="overview", default=True),
    st.Page("pages/2_Provincial_Analysis.py", title="Provincial Analysis", icon=":material/map:", url_path="provincial"),
    st.Page("pages/3_Time_Series.py", title="Time Series", icon=":material/show_chart:", url_path="time-series"),
    st.Page("pages/4_Correlation_Analysis.py", title="Correlation & Analytics", icon=":material/scatter_plot:", url_path="correlation"),
    st.Page("pages/5_Data_Explorer.py", title="Data Explorer", icon=":material/table_view:", url_path="data-explorer"),
]

try:
    load_clean()
except FileNotFoundError as exc:  # dataset mentah belum ditempatkan
    st.error(str(exc), icon=":material/error:")
    st.stop()

navigation = st.navigation(PAGES, position="hidden")
ui.render_sidebar(PAGES)
navigation.run()
