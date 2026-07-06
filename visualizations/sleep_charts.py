"""
visualizations/sleep_charts.py
-------------------------------
Plotly chart builders for sleep-related data.

Design rules:
  - Every function returns a plotly.graph_objects.Figure.
  - All figures use the shared DARK_THEME layout — consistent with the CSS.
  - Never import Streamlit here — pure Plotly only.
  - Callers pass pre-fetched data (list[dict]) — no DB access inside charts.
"""

import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
from collections import defaultdict


# ── Shared theme ──────────────────────────────────────────────────────────────
THEME_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif", size=12),
    xaxis=dict(showgrid=True, zeroline=False),
    yaxis=dict(showgrid=True, zeroline=False),
    margin=dict(l=40, r=20, t=40, b=40),
    legend=dict(
        bgcolor="rgba(0,0,0,0)",
        bordercolor="rgba(124,92,252,0.3)",
        borderwidth=1,
    ),
)

PURPLE  = "#7c5cfc"
BLUE    = "#5b8fff"
TEAL    = "#00d4aa"
ORANGE  = "#ff6b35"
PINK    = "#f72585"


def sleep_duration_chart(timeseries: list[dict]) -> go.Figure:
    """
    Bar chart of nightly sleep duration over time.
    Bars are coloured green/amber/red by duration target (7-9h optimal).
    """
    if not timeseries:
        return _empty_figure("No sleep data yet")

    df = pd.DataFrame(timeseries).dropna(subset=["sleep_hours"])
    if df.empty:
        return _empty_figure("No sleep duration data yet")

    # Colour coding: <6h red, 6-7h amber, 7-9h green, >9h blue
    colours = []
    for h in df["sleep_hours"]:
        if h < 6:
            colours.append(ORANGE)
        elif h < 7:
            colours.append("#f7c948")
        elif h <= 9:
            colours.append(TEAL)
        else:
            colours.append(BLUE)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["date"],
        y=df["sleep_hours"],
        marker_color=colours,
        hovertemplate="<b>%{x}</b><br>Sleep: %{y:.1f}h<extra></extra>",
        name="Sleep",
    ))

    # Target zone
    fig.add_hrect(
        y0=7, y1=9,
        fillcolor="rgba(0,212,170,0.06)",
        line=dict(color=TEAL, width=0),
        annotation_text="Optimal (7-9h)",
        annotation_font=dict(color=TEAL, size=10),
    )

    fig.update_layout(
        **THEME_LAYOUT,
        title=dict(text="Nightly Sleep Duration", font=dict(size=14)),
        yaxis_title="Hours",
        showlegend=False,
    )
    return fig


def sleep_quality_chart(timeseries: list[dict]) -> go.Figure:
    """Line chart of sleep quality ratings with a smoothed trend line."""
    if not timeseries:
        return _empty_figure("No sleep quality data yet")

    df = pd.DataFrame(timeseries).dropna(subset=["sleep_quality"])
    if df.empty:
        return _empty_figure("No sleep quality data yet")

    fig = go.Figure()

    # Raw values
    fig.add_trace(go.Scatter(
        x=df["date"],
        y=df["sleep_quality"],
        mode="lines+markers",
        name="Quality",
        line=dict(color=PURPLE, width=2),
        marker=dict(size=6, color=PURPLE),
        hovertemplate="<b>%{x}</b><br>Quality: %{y}/10<extra></extra>",
    ))

    # Rolling average (if enough data)
    if len(df) >= 5:
        df["rolling"] = df["sleep_quality"].rolling(5, center=True, min_periods=3).mean()
        fig.add_trace(go.Scatter(
            x=df["date"],
            y=df["rolling"],
            mode="lines",
            name="7-day avg",
            line=dict(color=TEAL, width=2, dash="dot"),
            hoverinfo="skip",
        ))

    fig.update_layout(**THEME_LAYOUT)
    fig.update_layout(
        title=dict(text="Sleep Quality Over Time", font=dict(size=14)),
        yaxis=dict(range=[0.5, 10.5], tickvals=list(range(1, 11))),
    )
    return fig


def weekday_sleep_chart(timeseries: list[dict]) -> go.Figure:
    """
    Radar/bar chart showing average sleep hours by day of week.
    Reveals weekly rhythm patterns — e.g. WBTB on weekends.
    """
    if not timeseries:
        return _empty_figure("No data")

    df = pd.DataFrame(timeseries).dropna(subset=["sleep_hours"])
    if df.empty:
        return _empty_figure("No data")

    df["day"] = pd.to_datetime(df["date"]).dt.day_name()
    day_order  = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    day_avg    = df.groupby("day")["sleep_hours"].mean().reindex(day_order)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=day_avg.index.tolist(),
        y=day_avg.values,
        marker=dict(
            color=day_avg.values,
            colorscale=[[0, ORANGE], [0.5, PURPLE], [1, TEAL]],
            showscale=False,
        ),
        hovertemplate="<b>%{x}</b><br>Avg: %{y:.1f}h<extra></extra>",
    ))

    fig.update_layout(
        **THEME_LAYOUT,
        title=dict(text="Avg Sleep by Day of Week", font=dict(size=14)),
        yaxis_title="Hours",
        showlegend=False,
    )
    return fig


def sleep_vs_quality_scatter(timeseries: list[dict]) -> go.Figure:
    """
    Scatter plot: sleep duration (x) vs sleep quality (y).
    Helps identify the user's personal sweet spot.
    """
    df = pd.DataFrame(timeseries).dropna(subset=["sleep_hours", "sleep_quality"])
    if len(df) < 5:
        return _empty_figure("Need at least 5 data points")

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df["sleep_hours"],
        y=df["sleep_quality"],
        mode="markers",
        marker=dict(
            size=10,
            color=PURPLE,
            opacity=0.7,
            line=dict(color="rgba(124,92,252,0.3)", width=1),
        ),
        hovertemplate=(
            "<b>%{customdata}</b><br>Sleep: %{x:.1f}h<br>Quality: %{y}/10<extra></extra>"
        ),
        customdata=df["date"],
    ))

    fig.update_layout(**THEME_LAYOUT)
    fig.update_layout(
        title=dict(text="Sleep Duration vs. Quality", font=dict(size=14)),
        xaxis_title="Sleep Duration (h)",
        yaxis=dict(range=[0.5, 10.5], tickvals=list(range(1, 11))),
    )
    return fig


def _empty_figure(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=message, xref="paper", yref="paper",
        x=0.5, y=0.5, showarrow=False,
        font=dict(color="#b0bec5", size=14),
    )
    fig.update_layout(**THEME_LAYOUT, xaxis_visible=False, yaxis_visible=False)
    return fig
