from contextlib import closing
import streamlit as st
from core.config_manager import load
from core.database import connect
from views import dashboard, settings

st.set_page_config(page_title="InfraGuard", layout="wide", page_icon="🛡️")
st.markdown(
    """<style>.block-container{padding-top:3.5rem}
[data-testid=stMetric]{background:#122238;border:1px solid #203752;border-radius:12px;padding:12px}
[data-testid=stMetricValue]{font-size:1.55rem}
</style>""",
    unsafe_allow_html=True,
)
st.sidebar.title("◈ InfraGuard")
st.sidebar.caption("HOST OPERATIONS   /   LOCAL")
page = st.sidebar.radio(
    "Workspace",
    [
        "Overview",
        "System Monitoring",
        "Process Monitoring",
        "Service Health",
        "Incident Management",
        "Recovery History",
        "Reports",
        "Settings",
    ],
    label_visibility="collapsed",
)
c = load()
st.sidebar.divider()
st.sidebar.caption(f"Refresh every {c['interval']}s  ·  UTC")
st.sidebar.info(
    "Dry run"
    if c["dry_run"]
    else "Automatic recovery" if c["automatic"] else "Manual recovery"
)
st.header(page)


@st.fragment(run_every=c["interval"])
def live():
    with closing(connect()) as db:
        dashboard.render(page, db, load())


if page == "Settings":
    settings.render(c)
else:
    live()
