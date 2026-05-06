"""
Tariff Shock Tracker — Streamlit Dashboard
Did the 2025 tariffs raise prices? Which sectors were hit hardest?
"""
import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from data.fetch import fetch_data, TARIFF_EVENTS, IMPORT_PRICE_SERIES, CPI_SERIES
from analysis.event_study import (
    pct_change_yoy, index_to_100, event_window_changes, compute_pass_through
)

st.set_page_config(
    page_title="Tariff Shock Tracker",
    page_icon="📦",
    layout="wide",
)

BLUE   = "#3B82F6"
RED    = "#EF4444"
GREEN  = "#22C55E"
ORANGE = "#F97316"
GRAY   = "#6B7280"
PURPLE = "#8B5CF6"

SECTOR_COLORS = {
    "All Imports":         BLUE,
    "Ex-Petroleum":        PURPLE,
    "Consumer Goods":      ORANGE,
    "Automotive":          RED,
    "Industrial Supplies": GREEN,
    "Semiconductors":      GRAY,
}

# ── Load data ────────────────────────────────────────────────────────────────
@st.cache_data(ttl=3600)
def load():
    return fetch_data()

with st.spinner("Loading FRED data..."):
    data = load()

imports = data["imports"]
cpi     = data["cpi"]

# Latest values
latest_import = imports["All Imports"].dropna().iloc[-1]
latest_date   = imports.dropna(how="all").index[-1].strftime("%B %Y")
yoy_all       = pct_change_yoy(imports["All Imports"]).dropna().iloc[-1]
yoy_consumer  = pct_change_yoy(imports["Consumer Goods"]).dropna().iloc[-1]
yoy_auto      = pct_change_yoy(imports["Automotive"]).dropna().iloc[-1]
yoy_cpi       = pct_change_yoy(cpi["CPI: All Items"]).dropna().iloc[-1]

# ── Header ────────────────────────────────────────────────────────────────────
st.title("Tariff Shock Tracker")
st.caption(
    "Did the 2025 tariffs raise import prices and consumer prices? "
    "Monthly data from FRED (BLS Import Price Indexes + CPI)."
)

# ── KPI Row ───────────────────────────────────────────────────────────────────
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("All Imports YoY",    f"{yoy_all:+.1f}%",      help=f"As of {latest_date}")
k2.metric("Consumer Goods YoY", f"{yoy_consumer:+.1f}%", help=f"As of {latest_date}")
k3.metric("Automotive YoY",     f"{yoy_auto:+.1f}%",     help=f"As of {latest_date}")
k4.metric("CPI All Items YoY",  f"{yoy_cpi:+.1f}%",      help=f"As of {latest_date}")
k5.metric("Data Through",       latest_date)

st.divider()

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs([
    "Import Price Timeline",
    "Sector Breakdown",
    "Pass-Through to Consumers",
    "Event Study",
])

# ── Tab 1: Import Price Timeline ──────────────────────────────────────────────
with tab1:
    st.subheader("Import Price Index — Year-over-Year Change (%)")
    st.caption("Rebased to Jan 2025 = 100 to show relative changes since tariffs began")

    col1, col2 = st.columns([4, 1])
    with col2:
        show_events = st.toggle("Show tariff events", value=True)
        sectors = st.multiselect(
            "Sectors",
            options=list(IMPORT_PRICE_SERIES.keys()),
            default=["All Imports", "Consumer Goods", "Automotive"],
        )

    with col1:
        rebased = pd.DataFrame({
            s: index_to_100(imports[s], base_date="2025-01-01")
            for s in sectors if s in imports.columns
        })
        rebased = rebased[rebased.index >= "2023-01-01"]

        fig = go.Figure()
        for sector in sectors:
            if sector not in rebased.columns:
                continue
            fig.add_trace(go.Scatter(
                x=rebased.index, y=rebased[sector],
                name=sector,
                line=dict(color=SECTOR_COLORS.get(sector, BLUE), width=2),
                mode="lines",
            ))

        if show_events:
            for date_str, label in TARIFF_EVENTS.items():
                ts = pd.Timestamp(date_str)
                if ts < rebased.index[0] or ts > rebased.index[-1] + pd.DateOffset(months=2):
                    continue
                fig.add_shape(type="line", x0=ts, x1=ts, y0=0, y1=1,
                              xref="x", yref="paper",
                              line=dict(color=RED, width=1, dash="dot"))
                fig.add_annotation(x=ts, y=1.02, xref="x", yref="paper",
                                   text=label.split("—")[0].strip()[:25],
                                   showarrow=False, font=dict(size=8, color=RED),
                                   textangle=-45, xanchor="left")

        fig.add_hline(y=100, line_dash="dash", line_color=GRAY, line_width=1)
        fig.update_layout(
            height=450, hovermode="x unified",
            yaxis_title="Index (Jan 2025 = 100)",
            legend=dict(orientation="h", y=-0.15),
            margin=dict(t=40, r=20),
        )
        st.plotly_chart(fig, use_container_width=True)

    st.info(
        "**Reading this chart:** A value above 100 means import prices are higher than "
        "they were in January 2025 — before most tariffs took effect. "
        "Steep rises after the red dotted lines indicate a tariff shock."
    )

# ── Tab 2: Sector Breakdown ───────────────────────────────────────────────────
with tab2:
    st.subheader("Import Price Change by Sector Since Liberation Day")
    st.caption("April 2, 2025 — the broadest tariff action in modern US history")

    liberation_day = pd.Timestamp("2025-04-01")
    latest_obs     = imports.dropna(how="all").index[-1]

    sector_changes = []
    for sector in IMPORT_PRICE_SERIES.keys():
        if sector not in imports.columns:
            continue
        s     = imports[sector].dropna()
        pre   = s.asof(liberation_day)
        post  = s.asof(latest_obs)
        yoy   = pct_change_yoy(s).dropna()
        yoy_v = yoy.iloc[-1] if len(yoy) > 0 else None
        if not pd.isna(pre) and not pd.isna(post):
            sector_changes.append({
                "Sector":            sector,
                "Change Since Apr 2025": round((post / pre - 1) * 100, 2),
                "YoY Change (%)":    round(yoy_v, 2) if yoy_v else None,
                "Latest Index":      round(post, 1),
            })

    df_sectors = pd.DataFrame(sector_changes).sort_values("Change Since Apr 2025", ascending=False)

    col_a, col_b = st.columns([3, 2])
    with col_a:
        fig = px.bar(
            df_sectors, x="Change Since Apr 2025", y="Sector",
            orientation="h",
            color="Change Since Apr 2025",
            color_continuous_scale=["#22C55E", "#FACC15", "#EF4444"],
            text="Change Since Apr 2025",
            labels={"Change Since Apr 2025": "Price Change (%)"},
        )
        fig.update_traces(texttemplate="%{text:+.1f}%", textposition="outside")
        fig.update_layout(coloraxis_showscale=False, height=340,
                          yaxis=dict(categoryorder="total ascending"))
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        st.dataframe(
            df_sectors.rename(columns={"Change Since Apr 2025": "Since Apr 2 (%)"}),
            hide_index=True, use_container_width=True,
        )

    # YoY comparison across all sectors
    st.subheader("Year-over-Year Change — All Sectors Over Time")
    yoy_df = pd.DataFrame({
        s: pct_change_yoy(imports[s])
        for s in IMPORT_PRICE_SERIES if s in imports.columns
    })
    yoy_df = yoy_df[yoy_df.index >= "2023-01-01"]

    fig2 = go.Figure()
    for sector in yoy_df.columns:
        fig2.add_trace(go.Scatter(
            x=yoy_df.index, y=yoy_df[sector], name=sector,
            line=dict(color=SECTOR_COLORS.get(sector, BLUE), width=2),
        ))
    fig2.add_hline(y=0, line_dash="dash", line_color=GRAY, line_width=1)
    for date_str, label in TARIFF_EVENTS.items():
        ts = pd.Timestamp(date_str)
        if ts < yoy_df.index[0]:
            continue
        fig2.add_shape(type="line", x0=ts, x1=ts, y0=0, y1=1,
                       xref="x", yref="paper",
                       line=dict(color=RED, width=1, dash="dot"))
    fig2.update_layout(height=380, hovermode="x unified",
                       yaxis_title="YoY % Change",
                       legend=dict(orientation="h", y=-0.15))
    st.plotly_chart(fig2, use_container_width=True)

# ── Tab 3: Pass-Through to Consumers ─────────────────────────────────────────
with tab3:
    st.subheader("Did Import Price Increases Reach Consumers?")
    st.caption(
        "Pass-through rate = CPI change / Import price change since Oct 2024. "
        "Rate of 1.0 = full pass-through. Rate of 0.5 = companies absorbed half the cost."
    )

    pt_df = compute_pass_through(imports, cpi)
    pt_df = pt_df.dropna(subset=["pass_through_rate"])

    # Show CPI vs Import price changes
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Import Price Change Since Oct 2024**")
        pre_date = pd.Timestamp("2024-10-01")
        latest   = imports.dropna(how="all").index[-1]
        imp_changes = []
        for s in IMPORT_PRICE_SERIES:
            if s not in imports.columns:
                continue
            pre  = imports[s].asof(pre_date)
            post = imports[s].asof(latest)
            if not pd.isna(pre) and not pd.isna(post):
                imp_changes.append({"Sector": s, "Change (%)": round((post/pre-1)*100, 2)})
        imp_df = pd.DataFrame(imp_changes).sort_values("Change (%)", ascending=False)
        fig = px.bar(imp_df, x="Sector", y="Change (%)",
                     color="Change (%)",
                     color_continuous_scale=["#22C55E", "#FACC15", "#EF4444"],
                     text="Change (%)")
        fig.update_traces(texttemplate="%{text:+.1f}%", textposition="outside")
        fig.update_layout(coloraxis_showscale=False, height=320, showlegend=False,
                          xaxis_tickangle=-20)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("**CPI Component Change Since Oct 2024**")
        cpi_changes = []
        for s in CPI_SERIES:
            if s not in cpi.columns:
                continue
            pre  = cpi[s].asof(pre_date)
            post = cpi[s].asof(latest)
            if not pd.isna(pre) and not pd.isna(post):
                cpi_changes.append({"Component": s.replace("CPI: ", ""), "Change (%)": round((post/pre-1)*100, 2)})
        cpi_df = pd.DataFrame(cpi_changes).sort_values("Change (%)", ascending=False)
        fig2 = px.bar(cpi_df, x="Component", y="Change (%)",
                      color="Change (%)",
                      color_continuous_scale=["#22C55E", "#FACC15", "#EF4444"],
                      text="Change (%)")
        fig2.update_traces(texttemplate="%{text:+.1f}%", textposition="outside")
        fig2.update_layout(coloraxis_showscale=False, height=320, showlegend=False,
                           xaxis_tickangle=-20)
        st.plotly_chart(fig2, use_container_width=True)

    # Pass-through heatmap
    st.subheader("Pass-Through Rate Matrix")
    pivot = pt_df.pivot(index="import_sector", columns="cpi_component",
                         values="pass_through_rate")
    pivot.columns = [c.replace("CPI: ", "") for c in pivot.columns]
    fig3 = px.imshow(
        pivot, text_auto=".2f",
        color_continuous_scale=["#3B82F6", "#FACC15", "#EF4444"],
        zmin=0, zmax=1,
        labels=dict(x="CPI Component", y="Import Sector", color="Pass-Through Rate"),
        aspect="auto",
    )
    fig3.update_layout(height=350)
    st.plotly_chart(fig3, use_container_width=True)
    st.info(
        "**Pass-through rate > 0.5:** More than half of import price increases reached consumers. "
        "**Rate < 0.5:** Companies absorbed most of the tariff cost (margin compression). "
        "**Rate > 1.0:** Consumer prices rose more than import prices — other factors amplifying the shock."
    )

# ── Tab 4: Event Study ────────────────────────────────────────────────────────
with tab4:
    st.subheader("Price Level at Each Tariff Event")
    st.caption("How did import prices change in the months following each major tariff action?")

    selected_sector = st.selectbox(
        "Select import price sector",
        options=list(IMPORT_PRICE_SERIES.keys()),
        index=0,
    )

    if selected_sector in imports.columns:
        event_df = event_window_changes(imports[selected_sector])
        event_df = event_df.dropna(subset=["index_at_event"])

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=imports.index,
            y=imports[selected_sector],
            name="Price Index",
            line=dict(color=BLUE, width=2),
        ))
        for _, row in event_df.iterrows():
            ts = pd.Timestamp(row["event_date"])
            fig.add_shape(type="line", x0=ts, x1=ts, y0=0, y1=1,
                          xref="x", yref="paper",
                          line=dict(color=RED, width=1.5, dash="dot"))
            fig.add_annotation(
                x=ts, y=1.03, xref="x", yref="paper",
                text=row["event_label"][:30],
                showarrow=False, font=dict(size=7.5, color=RED),
                textangle=-40, xanchor="left",
            )
        fig.update_layout(height=420, hovermode="x unified",
                          yaxis_title="Price Index",
                          margin=dict(t=60))
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("Event Summary Table")
        display_df = event_df[["event_date", "event_label", "index_at_event",
                                "yoy_at_event", "cumulative_change"]].copy()
        display_df.columns = ["Date", "Event", "Index at Event",
                               "YoY % at Event", "Cumulative 6M Change (%)"]
        st.dataframe(display_df, hide_index=True, use_container_width=True)
