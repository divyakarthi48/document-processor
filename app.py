import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui

st.set_page_config(page_title="Document Processor", page_icon="assets/icon.svg", layout="wide")
st.logo("assets/logo.svg", icon_image="assets/icon.svg", size="large")
ui.setup()

pages = [
    st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
    st.Page("views/process.py", title="Process documents", icon=":material/upload_file:"),
    st.Page("views/saved.py", title="Saved documents", icon=":material/folder_open:"),
    st.Page("views/report.py", title="Report", icon=":material/bar_chart:"),
]
st.navigation(pages).run()