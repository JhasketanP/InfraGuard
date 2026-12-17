import time
import pandas as pd
import plotly.express as px
import streamlit as st

COLORS = ["#39D5B0", "#70A8FF", "#F4B967"]


def table(frame, name):
    out = frame.copy()
    for key in ("ts", "resolved", "last_try"):
        if key in out:
            out[key] = pd.to_datetime(out[key], unit="s", utc=True).dt.floor("s")
    st.dataframe(out.head(500), hide_index=True, width="stretch")
    st.download_button(
        "Download " + name + " CSV",
        out.to_csv(index=False),
        name + ".csv",
        "text/csv",
        key=name,
    )


def chart(frame, fields, title):
    data = frame.copy()
    data["UTC"] = pd.to_datetime(data.ts, unit="s", utc=True)
    fig = px.line(
        data,
        x="UTC",
        y=fields,
        color_discrete_sequence=COLORS,
        title=title,
        labels={"value": "", "variable": ""},
    )
    fig.update_layout(
        height=290,
        margin=dict(l=10, r=10, t=65, b=10),
        legend=dict(orientation="h", y=1.14, x=1, xanchor="right"),
        hovermode="x unified",
    )
    if "cpu" in fields:
        fig.update_yaxes(range=[0, 100])
    st.plotly_chart(fig, width="stretch")


def cards(items):
    for col, (key, value) in zip(st.columns(len(items)), items):
        col.metric(key, value)


def incidents(frame):
    active = frame.status != "RESOLVED"
    finished = frame.success.dropna()

    def avg(key):
        value = frame[key].mean()
        return "N/A" if pd.isna(value) else f"{value:.1f} s"

    cards(
        [
            ("Total", len(frame)),
            ("Active", active.sum()),
            ("Resolved", (~active).sum()),
            ("Recovery rate", f"{finished.mean():.0%}" if len(finished) else "N/A"),
            ("MTTD", avg("detection_s")),
            ("MTTR", avg("duration")),
        ]
    )
    if len(frame):
        for col, key in zip(st.columns(3), ["severity", "status", "resource"]):
            selected = col.multiselect(key.title(), frame[key].unique().tolist())
            if selected:
                frame = frame[frame[key].isin(selected)]
        dates = pd.to_datetime(frame.ts, unit="s", utc=True).dt.date
        span = (
            st.date_input("Detected between (UTC)", (dates.min(), dates.max()))
            if len(dates)
            else ()
        )
        if len(span) == 2:
            frame = frame[(dates >= span[0]) & (dates <= span[1])]
        if len(frame):
            st.plotly_chart(
                px.bar(
                    frame.groupby("severity").size().reset_index(name="count"),
                    x="severity",
                    y="count",
                    color="severity",
                    color_discrete_map={"CRITICAL": "#FF627A", "WARNING": "#F4B967"},
                    height=220,
                )
            )
    table(frame, "incidents")


def render(page, db, c):
    def read(sql, *args):
        return pd.read_sql_query(sql, db, params=args)

    latest = db.execute("select * from metrics order by ts desc limit 1").fetchone()
    if not latest:
        st.info("Waiting for a sample. Start python agent.py in a separate terminal.")
        return
    m = dict(latest)
    stale = time.time() - m["ts"] > max(10, c["interval"] * 3)
    st.caption(
        f"{m['hostname']}   /   Last sample {pd.Timestamp(m['ts'],unit='s',tz='UTC'):%d %b %Y · %H:%M:%S} UTC"
    )
    if stale:
        st.warning("Stale data. Check the agent log.")
    if page == "Process Monitoring":
        st.caption("Top 10 by CPU, then memory. CPU can exceed 100% across cores.")
        st.dataframe(read("select * from processes"), hide_index=True, width="stretch")
        return
    inc = read("select * from incidents order by id desc")
    if page == "Incident Management":
        return incidents(inc)
    if page == "Recovery History":
        return table(read("select * from recovery order by ts desc"), "recovery")
    services = read("select * from services where ts=?", m["ts"])
    if page == "Service Health":
        for idx, name in services.name.items():
            rows = inc[inc.resource == "service/" + name]
            services.loc[idx, "eligible"] = name in c["allowlist"]
            services.loc[idx, "attempts"] = rows.iloc[0].attempts if len(rows) else 0
            services.loc[idx, "last action"] = rows.iloc[0].action if len(rows) else "—"
        table(services, "services")
        if (
            db.execute(
                "select 1 from incidents where resource='service/demo' and status in ('OPEN','INVESTIGATING')"
            ).fetchone()
            and "demo" in c["allowlist"]
            and not stale
        ):
            if st.button(
                "Request demo restart" if not c["dry_run"] else "Request dry run"
            ):
                with db:
                    db.execute(
                        "insert or replace into control values(1,?)", (time.time(),)
                    )
                st.info("Queued for the next sample. Check Recovery History.")
        return
    if page == "Overview":
        active = inc[inc.status != "RESOLVED"]
        stopped = (services.status == "Stopped").sum()
        running = (services.status == "Running").sum()
        if stale:
            st.info("Health unknown")
        elif (active.severity == "CRITICAL").any():
            st.error("Critical · incident requires attention")
        elif len(active) or stopped:
            st.warning("Warning · check services and incidents")
        elif running < len(services):
            st.info("Resources healthy · partial service coverage")
        else:
            st.success("Healthy")
        net = "N/A" if m["up_kib_s"] is None else f"{m['up_kib_s']+m['down_kib_s']:.1f}"
        cards(
            [(k.title() + " %", m[k]) for k in ("cpu", "memory", "disk")]
            + [("Traffic KiB/s", net)]
        )
        cards(
            [
                (
                    "Uptime",
                    str(pd.Timedelta(seconds=m["uptime_s"])).replace("0 days ", ""),
                ),
                ("Active incidents", len(active)),
                ("Running", running),
                ("Stopped", stopped),
            ]
        )
        chart(
            read("select * from metrics where ts>=? order by ts", m["ts"] - 900),
            ["cpu", "memory", "disk"],
            "Resource use (%) · 15 min",
        )
        st.subheader("Recent alerts")
        table(read("select * from events order by rowid desc limit 12"), "alerts")
        return
    hours = st.selectbox("History · hours", [1, 6, 24, 72, 168, 336])
    start = time.time() - hours * 3600
    history = read("select * from metrics where ts>=? order by ts", start)
    if page == "System Monitoring":
        subset = history.iloc[:: max(1, len(history) // 3000)]
        chart(subset, ["cpu", "memory", "disk"], "Resource use (%)")
        chart(subset, ["up_kib_s", "down_kib_s"], "Network (KiB/s)")
        st.json(m)
    else:
        recent = inc[inc.ts >= start].copy()
        if len(recent):
            recent["hour"] = pd.to_datetime(recent.ts, unit="s", utc=True).dt.floor("h")
            st.plotly_chart(
                px.bar(
                    recent.groupby("hour").size().reset_index(name="count"),
                    x="hour",
                    y="count",
                    title="Incidents per hour",
                )
            )
            restored = recent[
                recent.resource.str.startswith("service/") & recent.duration.notna()
            ]
            if len(restored):
                st.plotly_chart(
                    px.bar(
                        restored,
                        x="id",
                        y="duration",
                        color="resource",
                        title="Service recovery (seconds)",
                    )
                )
        else:
            st.info("No incidents detected in this window.")
        st.caption("Preview limited to 500 rows. CSV includes the selected window.")
        table(history, "metrics")
        table(recent, "incidents")
        for key in ("services", "recovery"):
            table(read(f"select * from {key} where ts>=? order by ts desc", start), key)
