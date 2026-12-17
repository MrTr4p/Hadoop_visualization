import threading
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from flask import Flask, render_template, request
from plotly.offline import get_plotlyjs

HERE = Path(__file__).parent
HIVE_DIR = HERE.parent / "data/hive"
HIVE_DONE = HIVE_DIR / "last_run"
PLOTLY_FILE = HERE / "static/plotly.min.js"

GREEN = "#22a22a"
MAGENTA = "#e620e6"
LIME = "#4cc94c"
TEAL = "#5bb8bd"
SALMON = "#fbb497"

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
RANGES = {7: "Last 7 days", 30: "Last 30 days", 90: "Last 90 days", 365: "Last year"}

pio.templates["dashboard"] = go.layout.Template(
    layout=dict(
        font=dict(family="DM Sans, Arial", size=12, color="#3b3b3b"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        colorway=[GREEN, MAGENTA],
        height=360,
        xaxis=dict(showgrid=False),
        yaxis=dict(gridcolor="#dce5d6", tickformat="~s"),
        hoverlabel=dict(bgcolor="#111111", font_color="white"),
        margin=dict(l=48, r=12, t=12, b=36),
        showlegend=False,
    )
)
pio.templates.default = "plotly_white+dashboard"

if not PLOTLY_FILE.exists():
    PLOTLY_FILE.write_text(get_plotlyjs(), encoding="utf-8")


def read_export(name, columns):
    file = HIVE_DIR / name / "000000_0"
    if not file.exists() or file.stat().st_size == 0:
        return pd.DataFrame(columns=columns)
    return pd.read_csv(file, names=columns, dtype=str)


def read_views():
    hive = read_export("model", ["article", "date", "views", "edits"])
    hive["date"] = pd.to_datetime(hive["date"], format="%Y%m%d")
    hive["views"] = pd.to_numeric(hive["views"])
    hive["article"] = hive["article"].str.replace("_", " ")
    return hive.pivot(index="date", columns="article", values="views")


hive = {"version": None}
hive_lock = threading.Lock()


def load_hive():
    if HIVE_DONE.exists():
        version = HIVE_DONE.stat().st_mtime
    else:
        version = 0

    with hive_lock:
        if hive["version"] != version:
            hive["views"] = read_views()
            hive["edits"] = read_export("latest_edits", ["article", "day", "time", "user", "bot"]).to_dict("records")
            hive["version"] = version
    return hive["views"], hive["edits"]


load_hive()
app = Flask(__name__)


@app.template_filter()
def number(value):
    return f"{value:,.0f}"


@app.template_filter()
def short_number(value):
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:.2f}B"
    return f"{value / 1_000_000:.2f}M"


@app.template_filter()
def date(value):
    return value.strftime("%d %b %Y")


def to_html(fig):
    fig.update_xaxes(title="")
    fig.update_yaxes(title="")
    return fig.to_html(full_html=False, include_plotlyjs=False, config={"displayModeBar": False})


def summary(all_views, daily):
    average = daily.rolling(7).mean()
    return {
        "start": daily.index[0],
        "end": daily.index[-1],
        "total": daily.sum(),
        "latest": daily.iloc[-1],
        "latest_change": (daily.iloc[-1] / daily.iloc[-2] - 1) * 100,
        "average": average.iloc[-1],
        "average_change": (average.iloc[-1] / average.iloc[-8] - 1) * 100,
        "articles": all_views.shape[1],
        "articles_latest": all_views.iloc[-1].count(),
        "last_30_days": daily.tail(30).sum(),
    }


def top_articles(all_views):
    totals = all_views.sum()
    articles = []
    for name, total in totals.nlargest(10).items():
        articles.append((name, total, total / totals.sum() * 100))
    return articles


def find_peak(all_views):
    article = all_views.max().idxmax()
    day = all_views[article].idxmax()
    two_weeks = pd.Timedelta(days=14)
    return all_views.loc[day - two_weeks : day + two_weeks, article].dropna()


def weekday_rows(all_views):
    rows = all_views.stack().reset_index(name="views")
    rows["weekday"] = rows["date"].dt.day_of_week
    rows["month"] = rows["date"].dt.month
    return rows


def daily_chart(daily, days):
    days = min(days, len(daily) // 2)
    comparison = pd.DataFrame({
        "This period": daily.iloc[-days:].values,
        "Previous period": daily.iloc[-2 * days : -days].values,
    }, index=daily.index[-days:])

    fig = px.line(comparison, line_shape="spline")
    fig.update_layout(hovermode="x unified")
    return to_html(fig)


def last_month_chart(daily):
    last_30_days = daily.tail(30)
    fig = px.bar(x=last_30_days.index, y=last_30_days.values, labels={"x": "Date", "y": "Views"})
    fig.update_traces(marker_color=MAGENTA)
    fig.update_layout(height=110, margin=dict(l=0, r=0, t=0, b=0))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, range=[last_30_days.min() * 0.85, last_30_days.max()])
    return to_html(fig)


def next_day_chart(all_views):
    changes = all_views.diff()
    more = (changes > 0).sum().sum()
    same = (changes == 0).sum().sum()
    fewer = (changes < 0).sum().sum()
    total = more + same + fewer

    fig = px.pie(
        names=["More views", "Same views", "Fewer views"],
        values=[more, same, fewer],
        hole=0.6,
        color_discrete_sequence=[LIME, TEAL, SALMON],
    )
    fig.update_traces(sort=False)
    fig.add_annotation(text=f"Day pairs<br><b>{total / 1_000_000:.2f}M</b>", showarrow=False, font_size=16)
    fig.update_layout(height=300, showlegend=True)
    return to_html(fig)


def heatmap_chart(rows):
    pattern = rows.pivot_table(index="weekday", columns="month", values="views", aggfunc="median")
    fig = px.imshow(
        pattern,
        x=MONTHS,
        y=WEEKDAYS,
        labels={"x": "Month", "y": "Weekday", "color": "Median views"},
        color_continuous_scale=["#f1fbe9", "#9fdc8c", GREEN],
        aspect="auto",
    )
    fig.update_layout(coloraxis_showscale=False)
    return to_html(fig)


def weekday_chart(rows):
    weekday_views = rows.groupby("weekday")["views"].median()
    fig = px.bar(x=WEEKDAYS, y=weekday_views.values, labels={"x": "Weekday", "y": "Median views"}, text_auto=True)
    fig.update_traces(marker_color=MAGENTA)
    return to_html(fig)


def peak_chart(peak):
    fig = px.area(x=peak.index, y=peak.values, labels={"x": "Date", "y": "Views"})
    fig.add_scatter(x=[peak.idxmax()], y=[peak.max()], name="Peak", marker=dict(color=MAGENTA, size=12))
    return to_html(fig)


@app.route("/")
def dashboard():
    views, edits = load_hive()
    if hive["version"]:
        updated = datetime.fromtimestamp(hive["version"]).strftime("%d %b, %H:%M")
    else:
        updated = "never"

    if views.empty:
        return render_template("dashboard.html", waiting=True, updated=updated, edits=edits)

    all_views = views.asfreq("D")
    daily = all_views.sum(axis=1, min_count=1).dropna()
    rows = weekday_rows(all_views)
    peak = find_peak(all_views)

    days = request.args.get("days", 30, type=int)
    if days not in RANGES:
        days = 30

    return render_template(
        "dashboard.html",
        waiting=False,
        updated=updated,
        edits=edits,
        ranges=RANGES,
        days=days,
        summary=summary(all_views, daily),
        top_articles=top_articles(all_views),
        peak=peak,
        daily_chart=daily_chart(daily, days),
        last_month_chart=last_month_chart(daily),
        next_day_chart=next_day_chart(all_views),
        heatmap_chart=heatmap_chart(rows),
        weekday_chart=weekday_chart(rows),
        peak_chart=peak_chart(peak),
    )


if __name__ == "__main__":
    app.run(port=5000)
