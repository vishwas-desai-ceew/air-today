"""RTSA - Delhi: the AQEWS real-time source apportionment of Delhi's PM2.5, by
source type (vehicles, biomass burning, secondary aerosols, ...), scraped from
the AQEWS home page by ingestion/aqews.py. Shown as a donut chart in a pop-up
on the AQEWS page, beside the DSS pop-up (views/source_apportionment.py).

Unlike the DSS, which mixes Delhi sectors with NCR districts, RTSA groups
PM2.5 by source type only, so there is no Delhi/outside split here; slices
keep the colours AQEWS gives them. The latest date on AQEWS is often a day
in progress ("Only from 1 AM to 9 AM"); it is marked and not picked by default.
"""
from datetime import date, datetime
from html import escape

import plotly.graph_objects as go
import streamlit as st

from config.settings import IST
from views import data
from views.charts import base_layout, show_chart
from views.widgets import side_points, src

DAYS_SHOWN = 7      # date pills: the most recent days on AQEWS or in the archive
STALE_DAYS = 3
FALLBACK = ["#4ebeee", "#e9b221", "#07950f", "#1d6fd6", "#5833ff", "#8f63b6", "#e05a74", "#088996", "#4d4d4d"]


def split_name(name):
    """'Biomass burning (Stubble burning, Domestic ...)' -> ('Biomass burning', 'Stubble burning, Domestic ...')."""
    head, sep, rest = name.partition(" (")
    return (head.strip(), rest.rstrip(")").strip()) if sep else (name.strip(), "")


def default_day(days):
    """Index of the latest complete day, else the latest day."""
    for i in range(len(days) - 1, -1, -1):
        if not days[i].get("partial"):
            return i
    return len(days) - 1


def _colours(sources):
    return [s.get("colour") or FALLBACK[i % len(FALLBACK)] for i, s in enumerate(sources)]


def rtsa_pie(sources, height=320):
    colours = _colours(sources)
    fig = go.Figure(go.Pie(
        labels=[split_name(s["source"])[0] for s in sources], values=[s["percent"] for s in sources],
        marker=dict(colors=colours, line=dict(color="#ffffff", width=2)),
        hole=0.58, sort=False, direction="clockwise", rotation=90,
        texttemplate=[f"{s['percent']:.0f}%" if s["percent"] >= 4 else "" for s in sources],
        textfont=dict(size=12, color="#ffffff"), insidetextorientation="horizontal",
        hovertemplate="%{label}: <b>%{value:.1f}%</b> of PM2.5<extra></extra>",
    ))
    base_layout(fig, height=height, legend=False)
    fig.update_layout(margin=dict(l=8, r=8, t=8, b=8), hovermode="closest")
    top = sources[0]
    fig.add_annotation(
        text=(f"<b style='font-size:24px;color:#0d2440'>{top['percent']:.0f}%</b><br>"
              f"<span style='font-size:12px'>{escape(split_name(top['source'])[0])}</span>"),
        showarrow=False, x=0.5, y=0.5, font=dict(color="#46607f"))
    return fig


def legend_html(day):
    def pm(v, sd):
        return f"{v:.1f}%" + (f" <small>± {sd:.1f}</small>" if sd is not None else "")
    rows = []
    for s, c in zip(day["sources"], _colours(day["sources"])):
        head, detail = split_name(s["source"])
        rows.append(f"<div class='sa-legend-row'><i style='background:{c}'></i>"
                    f"<span>{escape(head)}{f'<small>{escape(detail)}</small>' if detail else ''}</span>"
                    f"<b>{pm(s['percent'], s.get('sd'))}</b></div>")
        if head.lower() == "secondary inorganic" and day.get("secondary_inorganic"):
            rows += [f"<div class='sa-legend-row rt-sub'><span>{escape(c2['component'])}</span>"
                     f"<b>{pm(c2['percent'], c2.get('sd'))}</b></div>" for c2 in day["secondary_inorganic"]]
    return "<div class='sa-legend rt-legend'><div>" + "".join(rows) + "</div></div>"


def _label(d):
    day = date.fromisoformat(d["date"])
    return f"{day.day} {day:%b}" + ("*" if d.get("partial") else "")


def render_rtsa():
    """Body of the RTSA - Delhi pop-up on the AQEWS page."""
    rt = data.aqews_rtsa()
    days = [d for d in rt.get("days") or [] if d.get("sources")][-DAYS_SHOWN:]
    if not days:
        st.info("The AQEWS real-time source apportionment (RTSA - Delhi) has not been downloaded yet.")
        return
    labels = [_label(d) for d in days]
    picked = st.pills("Date", labels, default=labels[default_day(days)], key="rtsa_day",
                      label_visibility="collapsed") or labels[default_day(days)]
    d = days[labels.index(picked)]
    day = date.fromisoformat(d["date"])
    period = f"PM2.5 by source type, {day:%a %d %b %Y}"
    if d.get("partial"):
        period += f" · <i>{escape(d.get('partial_note') or 'day in progress')}</i>"
    st.markdown(f"<div class='pol-period'>{period}</div>", unsafe_allow_html=True)
    show_chart(rtsa_pie(d["sources"], height=300), key="aqews_rtsa_pie", mobile_height=280)
    st.markdown(legend_html(d), unsafe_allow_html=True)

    top = d["sources"][0]
    secondary = sum(s["percent"] for s in d["sources"] if s["source"].lower().startswith("secondary"))
    points = [f"Largest source: <b>{escape(split_name(top['source'])[0])}</b>, {top['percent']:.1f}%."]
    if secondary:
        points.append(f"Secondary particles (formed in the air from gases): <b>{secondary:.1f}%</b>.")
    points.append("Estimates published on AQEWS, not direct measurements; ± is the standard deviation AQEWS "
                  "gives. AQEWS notes the results carry uncertainty from atmospheric processes, source "
                  "profiles and observations.")
    if any(x.get("partial") for x in days):
        points.append("* Day in progress: AQEWS has data only for part of the day.")
    if (datetime.now(IST).date() - date.fromisoformat(days[-1]["date"])).days > STALE_DAYS:
        points.append(f"<i>The latest estimate saved from AQEWS is for {date.fromisoformat(days[-1]['date']):%d %b %Y}.</i>")
    fetched = (d.get("fetched_at") or rt.get("fetched_at") or "")[:16].replace("T", " ")
    st.markdown(side_points(points)
                + f"<div class='chart-source'>Source: {src('aqews_rtsa')}"
                + (f" · fetched {escape(fetched)} IST" if fetched else "") + "</div>",
                unsafe_allow_html=True)


@st.dialog("Delhi's PM2.5 by source type (RTSA)", width="large")
def rtsa_dialog():
    render_rtsa()


def render_rtsa_button():
    if st.button("Source apportionment (RTSA Delhi)", key="open_aqews_rtsa", icon=":material/pie_chart:"):
        rtsa_dialog()
