from collections import Counter
from datetime import datetime, timedelta, tzinfo
from typing import Any, Dict, List, Tuple

import plotly.graph_objects as go

from theme import THEMES
from time_utils import to_local

# --- Streak Metrics Calculator ---

def calculate_journal_streaks(entries: List[Dict[str, Any]], tz: tzinfo) -> Tuple[int, int]:
    """
    Calculates the current streak and maximum streak of consecutive journaling days,
    counted in the user's time zone.
    """
    if not entries:
        return 0, 0

    local_times = (to_local(entry.get("created_at"), tz) for entry in entries)
    dates = {local.date() for local in local_times if local}

    if not dates:
        return 0, 0

    sorted_dates = sorted(list(dates), reverse=True)
    today = datetime.now(tz).date()
    yesterday = today - timedelta(days=1)

    # If the user hasn't journaled today or yesterday, the current streak is 0
    if sorted_dates[0] != today and sorted_dates[0] != yesterday:
        current_streak = 0
    else:
        current_streak = 1
        for i in range(len(sorted_dates) - 1):
            diff = (sorted_dates[i] - sorted_dates[i+1]).days
            if diff == 1:
                current_streak += 1
            elif diff > 1:
                break

    # Calculate Max Streak
    max_streak = 0
    temp_streak = 0
    
    # Sort ascending to calculate max streak
    sorted_asc_dates = sorted(list(dates))
    if sorted_asc_dates:
        temp_streak = 1
        max_streak = 1
        for i in range(len(sorted_asc_dates) - 1):
            diff = (sorted_asc_dates[i+1] - sorted_asc_dates[i]).days
            if diff == 1:
                temp_streak += 1
            elif diff > 1:
                max_streak = max(max_streak, temp_streak)
                temp_streak = 1
        max_streak = max(max_streak, temp_streak)

    return current_streak, max_streak

# --- Charts ---

def _style(fig: go.Figure, theme: str, title: str) -> go.Figure:
    """Apply the app theme's colours and fonts to a chart."""
    colors = THEMES[theme]
    axis = dict(gridcolor=colors["border"], linecolor=colors["border"], zeroline=False,
                tickfont=dict(color=colors["text-muted"]), title_font=dict(color=colors["text-muted"]))
    fig.update_layout(
        title=dict(text=title, x=0.03, font=dict(size=17, color=colors["text"], family=colors["font-heading"])),
        font=dict(color=colors["text"], family=colors["font-body"]),
        paper_bgcolor=colors["surface-raised"],
        plot_bgcolor=colors["surface-raised"],
        hoverlabel=dict(bgcolor=colors["surface-high"], font_color=colors["text"], bordercolor=colors["border"]),
        margin=dict(l=20, r=20, t=50, b=20),
        height=360,
    )
    fig.update_xaxes(automargin=True, **axis)
    fig.update_yaxes(automargin=True, **axis)
    return fig

def _empty_chart(theme: str, title: str, message: str) -> go.Figure:
    fig = _style(go.Figure(), theme, title)
    fig.add_annotation(text=message, xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False,
                       font=dict(size=14, color=THEMES[theme]["text-muted"]))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig

def generate_mood_trend_chart(entries: List[Dict[str, Any]], tz: tzinfo, theme: str) -> go.Figure:
    """Line chart of mood scores over time, in the user's time zone."""
    title = "Mood over time"
    points = []
    for entry in entries:
        local = to_local(entry.get("created_at"), tz)
        if local:
            # Plotly has no time zones, so give it the user's local clock time
            points.append((local.replace(tzinfo=None), entry.get("mood_score", 5), entry.get("mood_category", "–")))
    if not points:
        return _empty_chart(theme, title, "Save a reflection to see your mood here.")

    points.sort(key=lambda point: point[0])
    dates, scores, moods = zip(*points)
    fig = go.Figure(go.Scatter(
        x=dates, y=scores, text=moods, mode="lines+markers",
        line=dict(color=THEMES[theme]["primary"], width=3),
        marker=dict(size=8, color=THEMES[theme]["chart-marker"]),
        hovertemplate="%{x|%d %b %Y, %H:%M}<br>%{text}: %{y}/10<extra></extra>",
    ))
    _style(fig, theme, title)
    fig.update_yaxes(range=[0.5, 10.5], dtick=1, title_text="Mood (1–10)")
    if dates[0].date() == dates[-1].date():
        # One day only: show that day instead of fractions of a second
        fig.update_xaxes(range=[dates[0].date(), dates[0].date() + timedelta(days=1)], tickformat="%H:%M\n%d %b")
    return fig

def generate_theme_distribution_chart(entries: List[Dict[str, Any]], theme: str) -> go.Figure:
    """Bar chart of the ten most common reflection themes."""
    title = "Most common themes"
    counts = Counter(
        tag.strip().title() for entry in entries for tag in entry.get("theme_tags") or [] if tag.strip()
    )
    if not counts:
        return _empty_chart(theme, title, "Save a reflection to see your themes here.")

    names, totals = zip(*reversed(counts.most_common(10)))
    fig = go.Figure(go.Bar(
        x=totals, y=names, orientation="h",
        marker=dict(color=THEMES[theme]["primary"]),
        hovertemplate="%{y}: %{x}<extra></extra>",
    ))
    _style(fig, theme, title)
    fig.update_xaxes(tickformat="d", nticks=6, rangemode="tozero", title_text="Reflections")
    return fig
