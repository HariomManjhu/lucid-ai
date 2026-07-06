"""
visualizations/dream_charts.py
-------------------------------
Plotly chart builders for dream and lucid dreaming data.
"""

import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from collections import Counter

from visualizations.sleep_charts import THEME_LAYOUT, PURPLE, BLUE, TEAL, ORANGE, PINK, _empty_figure


def lucid_rate_chart(dream_timeseries: list[dict]) -> go.Figure:
    """
    Rolling 7-day lucid dream rate over time (percentage).
    Plotted against raw daily lucidity as dots for context.
    """
    if not dream_timeseries:
        return _empty_figure("No dream data yet")

    df = pd.DataFrame(dream_timeseries)
    df["date"]     = pd.to_datetime(df["date"])
    df["is_lucid"] = df["is_lucid"].astype(int)
    df = df.sort_values("date")

    # One row per day — aggregate multiple dreams
    daily = df.groupby("date")["is_lucid"].agg(["sum", "count"]).reset_index()
    daily.columns = ["date", "lucid_count", "dream_count"]
    daily["lucid_pct"] = daily["lucid_count"] / daily["dream_count"] * 100

    # 7-day rolling average
    daily["rolling_pct"] = daily["lucid_pct"].rolling(7, min_periods=1).mean()

    fig = go.Figure()

    # Shaded area under rolling average
    fig.add_trace(go.Scatter(
        x=daily["date"],
        y=daily["rolling_pct"],
        fill="tozeroy",
        fillcolor="rgba(124,92,252,0.12)",
        line=dict(color=PURPLE, width=2.5),
        name="7-day rolling avg",
        hovertemplate="<b>%{x|%b %d}</b><br>7-day lucid rate: %{y:.0f}%<extra></extra>",
    ))

    # Raw daily dots
    lucid_days = daily[daily["lucid_count"] > 0]
    fig.add_trace(go.Scatter(
        x=lucid_days["date"],
        y=lucid_days["lucid_pct"],
        mode="markers",
        name="Lucid night",
        marker=dict(color=TEAL, size=8, symbol="star"),
        hovertemplate="<b>%{x|%b %d}</b><br>Lucid! 🌟<extra></extra>",
    ))

    fig.update_layout(**THEME_LAYOUT)
    fig.update_layout(
        title=dict(text="Lucid Dream Rate (Rolling 7-day)", font=dict(size=14)),
        yaxis_title="Lucid Rate (%)",
        yaxis=dict(range=[0, 105]),
    )
    return fig


def recall_quality_chart(dream_timeseries: list[dict]) -> go.Figure:
    """Bar chart of dream recall quality over time."""
    if not dream_timeseries:
        return _empty_figure("No dream data yet")

    df = pd.DataFrame(dream_timeseries).dropna(subset=["recall_quality"])
    if df.empty:
        return _empty_figure("No recall data yet")

    df["date"] = pd.to_datetime(df["date"])

    # Colour by quality level
    quality_colours = {1: ORANGE, 2: "#f7c948", 3: BLUE, 4: PURPLE, 5: TEAL}
    colours = [quality_colours.get(int(q), PURPLE) for q in df["recall_quality"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["date"],
        y=df["recall_quality"],
        marker_color=colours,
        hovertemplate="<b>%{x|%b %d}</b><br>Recall: %{y}/10<extra></extra>",
    ))

    fig.update_layout(**THEME_LAYOUT)
    fig.update_layout(
        title=dict(text="Dream Recall Quality", font=dict(size=14)),
        yaxis=dict(range=[0, 10.5], tickvals=list(range(1, 11))),
        showlegend=False,
    )
    return fig


def emotional_tone_donut(dream_timeseries: list[dict]) -> go.Figure:
    """Donut chart of dream emotional tone distribution."""
    tones = [d["emotional_tone"] for d in dream_timeseries if d.get("emotional_tone")]
    if not tones:
        return _empty_figure("No emotional tone data yet")

    counts = Counter(tones)
    tone_labels = {
        "positive": "😊 Positive", "neutral":  "😐 Neutral",
        "anxious":  "😰 Anxious",  "fearful":  "😨 Fearful",
        "exciting": "🤩 Exciting", "sad":      "😢 Sad",
        "mixed":    "🌀 Mixed",
    }
    colour_map = {
        "positive": TEAL,  "neutral":  BLUE,
        "anxious":  ORANGE, "fearful": PINK,
        "exciting": "#f7c948", "sad":  "#667eea",
        "mixed":    PURPLE,
    }

    labels  = [tone_labels.get(k, k) for k in counts.keys()]
    colours = [colour_map.get(k, PURPLE) for k in counts.keys()]

    fig = go.Figure(go.Pie(
        labels=labels,
        values=list(counts.values()),
        hole=0.55,
        marker=dict(colors=colours, line=dict(color="#0d0f1a", width=2)),
        hovertemplate="<b>%{label}</b><br>%{value} dreams (%{percent})<extra></extra>",
        textfont=dict(size=12),
    ))

    fig.update_layout(**THEME_LAYOUT)
    fig.update_layout(
        title=dict(text="Dream Emotional Tone", font=dict(size=14)),
        legend=dict(orientation="v", x=1, y=0.5),
    )
    return fig


def technique_effectiveness_chart(technique_stats: list[dict]) -> go.Figure:
    """
    Horizontal grouped bar chart: lucid rate and average execution quality
    per technique. Sorted by lucid rate descending.
    """
    if not technique_stats:
        return _empty_figure("No technique data yet — start logging to see comparisons")

    df = pd.DataFrame(technique_stats)
    df = df.sort_values("lucid_rate", ascending=True)

    fig = make_grouped_bars(df)
    return fig


def make_grouped_bars(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()

    fig.add_trace(go.Bar(
        y=df["technique"],
        x=df["lucid_rate"],
        name="Lucid Rate (%)",
        orientation="h",
        marker=dict(
            color=df["lucid_rate"],
            colorscale=[[0, ORANGE], [0.5, PURPLE], [1, TEAL]],
            showscale=False,
        ),
        hovertemplate="<b>%{y}</b><br>Lucid rate: %{x:.1f}%<br>Uses: %{customdata}<extra></extra>",
        customdata=df["uses"],
    ))

    fig.update_layout(**THEME_LAYOUT)
    fig.update_layout(
        title=dict(text="Technique Effectiveness (Lucid Rate %)", font=dict(size=14)),
        xaxis_title="Lucid Rate (%)",
        xaxis=dict(range=[0, 100]),
        showlegend=False,
        height=max(250, len(df) * 55),
    )
    return fig


def dream_signs_chart(dream_timeseries: list[dict]) -> go.Figure:
    """Horizontal bar chart of most common dream signs."""
    all_signs = []
    for d in dream_timeseries:
        all_signs.extend(d.get("dream_signs", []) or [])

    if not all_signs:
        return _empty_figure("No dream signs logged yet")

    counts = Counter(all_signs).most_common(15)
    signs  = [c[0] for c in reversed(counts)]
    values = [c[1] for c in reversed(counts)]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=signs,
        x=values,
        orientation="h",
        marker=dict(
            color=values,
            colorscale=[[0, BLUE], [1, PURPLE]],
            showscale=False,
        ),
        hovertemplate="<b>%{y}</b><br>Occurrences: %{x}<extra></extra>",
    ))

    fig.update_layout(
        **THEME_LAYOUT,
        title=dict(text="Most Common Dream Signs", font=dict(size=14)),
        xaxis_title="Occurrences",
        showlegend=False,
        height=max(250, len(signs) * 30),
    )
    return fig


def lucid_calendar_heatmap(dream_timeseries: list[dict]) -> go.Figure:
    """
    GitHub-style calendar heatmap of lucid nights over the past year.
    """
    if not dream_timeseries:
        return _empty_figure("No dream data yet")

    df = pd.DataFrame(dream_timeseries)
    df["date"]     = pd.to_datetime(df["date"])
    df["is_lucid"] = df["is_lucid"].astype(int)

    daily = df.groupby("date")["is_lucid"].max().reset_index()
    daily["week"]    = daily["date"].dt.isocalendar().week.astype(int)
    daily["weekday"] = daily["date"].dt.weekday        # 0=Mon
    daily["label"]   = daily["date"].dt.strftime("%b %d")

    # Cap weeks for display (last 26 weeks)
    recent = daily[daily["date"] >= daily["date"].max() - pd.Timedelta(weeks=26)]

    weekdays = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    fig = go.Figure(go.Scatter(
        x=recent["week"],
        y=recent["weekday"],
        mode="markers",
        marker=dict(
            symbol="square",
            size=12,
            color=recent["is_lucid"],
            colorscale=[[0, "#1a1e35"], [1, PURPLE]],
            showscale=False,
            line=dict(color="#0d0f1a", width=1),
        ),
        hovertemplate="<b>%{customdata}</b><br>%{text}<extra></extra>",
        text=["✨ Lucid!" if l else "No lucid" for l in recent["is_lucid"]],
        customdata=recent["label"],
    ))

    fig.update_layout(**THEME_LAYOUT)
    fig.update_layout(
        title=dict(text="Lucid Dream Calendar (Last 26 Weeks)", font=dict(size=14)),
        yaxis=dict(
            tickmode="array",
            tickvals=list(range(7)),
            ticktext=weekdays,
            autorange="reversed",
            gridcolor="rgba(0,0,0,0)",
        ),
        xaxis=dict(gridcolor="rgba(0,0,0,0)", title="Week"),
        height=230,
    )
    return fig
