import streamlit as st
from core.config_manager import LIMITS, RESOURCES, save


def render(c: dict):
    with st.form("settings"):
        st.subheader("Thresholds · warning and critical (%)")
        for key in RESOURCES:
            c[key] = list(st.slider(key.title(), 1, 100, tuple(c[key])))
        cols = st.columns(2)
        for i, (key, (low, high)) in enumerate(LIMITS.items()):
            c[key] = cols[i % 2].number_input(
                key.replace("_", " ").title(), low, high, c[key]
            )
        st.caption(
            "Interval and alert cooldown are in seconds. Keep monitored services listed until their incidents resolve."
        )
        c["services"] = [
            x.strip()
            for x in st.text_input(
                "Service names, comma separated", ", ".join(c["services"])
            ).split(",")
            if x.strip()
        ]
        c["allowlist"] = st.multiselect("Recovery allowlist", ["demo"], c["allowlist"])
        c["automatic"] = st.checkbox("Automatic recovery", c["automatic"])
        c["dry_run"] = st.checkbox("Dry run", c["dry_run"])
        if st.form_submit_button("Save settings", type="primary"):
            try:
                save(c)
            except (ValueError, OSError) as e:
                st.error(f"Check settings: {e}")
            else:
                st.rerun()
