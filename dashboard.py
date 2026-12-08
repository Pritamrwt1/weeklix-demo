"""
Weeklix - Step 6: The full dashboard (Streamlit).

Run it with:
    python -m streamlit run dashboard.py

It opens in your browser at http://localhost:8501

Settings (API key, data source, business name) come from:
  - the .env file when running on your computer, or
  - Streamlit "secrets" when deployed on Streamlit Community Cloud.

Design: colours and number formats come from brand.py, the same file the email uses,
so the email and dashboard look like one product. The page reads like an analyst's
weekly briefing: a verdict first, then the actions ranked by what they are worth. Charts use Plotly with one shared
"weeklix" chart style (see make_chart_template below).
"""
import base64
import hashlib
import html
import math
import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
from dotenv import load_dotenv

# Our own modules. Streamlit re-runs THIS file on every visit, but keeps other modules it has
# already imported in memory. After an update (e.g. a new push to Streamlit Cloud) that can mix
# new dashboard code with old helper code and crash. Reloading them (dependencies first) prevents it.
import importlib

import read_data, clean_data, analyze as analyze_module, brand, summary, briefing  # noqa: E401
for module in (read_data, clean_data, analyze_module, brand, summary, briefing):
    importlib.reload(module)

import brand as b
import briefing as br
from analyze import add_week_column, analyze
from clean_data import clean_data
from read_data import read_data
from summary import make_summary

st.set_page_config(page_title="Weeklix weekly report", page_icon=":material/insights:", layout="wide")

APP_DIR = Path(__file__).resolve().parent  # the folder this file is in
load_dotenv(APP_DIR / ".env")             # on your computer: settings from .env


def load_streamlit_secrets() -> None:
    """On Streamlit Cloud there is no .env file. Settings are typed into the app's
    'Secrets' box instead. We copy them into the environment, so summary.py and the rest
    of the code read them exactly like .env values. (Nothing secret is written in the code.)"""
    try:
        for key, value in st.secrets.items():
            if isinstance(value, (str, int, float)):
                os.environ.setdefault(key, str(value))
    except Exception:
        pass  # no secrets set up (normal when running locally with .env)


load_streamlit_secrets()
DEFAULT_SOURCE = os.getenv("DATA_SOURCE", "Weeklix sample sales.csv")
esc = html.escape


# ---------------------------------------------------------------------------
# Page style (CSS). Hides Streamlit's own menu/footer and applies the brand.
# ---------------------------------------------------------------------------

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Fraunces:opsz,wght@9..144,400;9..144,500&display=swap');

/* Brand fonts: Inter for text, Fraunces (a serif) for the headline and big numbers */
html, body, .stApp, .stMarkdown, button, input, textarea, select {{ font-family: {b.DASHBOARD_FONT}; }}
.stApp {{ background: {b.BACKGROUND}; color: {b.INK}; }}
.wx-serif {{ font-family: {b.DASHBOARD_SERIF}; font-weight: 400; letter-spacing: -0.01em; }}
.wx-num, .wx-table td, .wx-serif {{ font-variant-numeric: tabular-nums lining-nums; }}

/* Hide Streamlit's menu, header bar, "Deploy" button, footer and running indicator */
#MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"], .stDeployButton {{ display: none !important; }}

/* Page width and spacing */
.block-container, [data-testid="stMainBlockContainer"] {{ max-width: 1100px; padding: 2.5rem 1.5rem 4rem 1.5rem; }}
[data-testid="stVerticalBlock"] {{ gap: 0.75rem; }}

/* Type scale: hero 40 / section 20 / body 15 / labels 12 */
.wx-top {{ font-size: 12px; color: {b.MUTED}; }}
.wx-brand {{ color: {b.TEAL}; font-weight: 700; font-size: 15px; margin-right: 10px; }}
.wx-badge {{ display: inline-block; padding: 4px 11px; border-radius: 999px; font-size: 12px; font-weight: 600; margin-top: 40px; }}
.wx-verdict {{ font-size: 40px; line-height: 1.22; color: {b.INK}; margin: 14px 0 0 0; max-width: 860px; }}
.wx-label {{ font-size: 12px; color: {b.MUTED}; }}
.wx-h2 {{ color: {b.INK}; font-weight: 600; font-size: 20px; margin: 0 0 4px 0; }}
.wx-h2-sub {{ color: {b.MUTED}; font-size: 15px; margin: 0 0 14px 0; }}
.wx-body {{ font-size: 15px; line-height: 1.55; color: {b.MUTED}; }}

/* Sections are separated by whitespace and a thin line, not boxes */
.wx-section {{ border-top: 1px solid {b.BORDER}; padding-top: 30px; margin-top: 34px; }}

/* Hero number with its small 12-week chart */
.wx-hero {{ display: flex; align-items: flex-end; gap: 24px; margin-top: 34px; flex-wrap: wrap; }}
.wx-big {{ font-size: 56px; line-height: 1; color: {b.INK}; margin-top: 6px; }}
.wx-mini {{ display: flex; align-items: flex-end; gap: 3px; height: 48px; padding-bottom: 6px; }}
.wx-mini div {{ width: 8px; border-radius: 2px 2px 0 0; }}
.wx-stats {{ font-size: 15px; color: {b.MUTED}; margin-top: 16px; display: flex; flex-wrap: wrap; gap: 6px 22px; }}
.wx-stats b {{ font-weight: 600; }}
.wx-note {{ border-left: 3px solid {b.WARN}; padding: 3px 0 3px 14px; margin-top: 18px; max-width: 860px;
           color: {b.MUTED}; font-size: 15px; line-height: 1.55; }}

/* Numbered actions: number | coloured bar | text | what it's worth */
.wx-action {{ display: grid; grid-template-columns: 40px 3px 1fr 220px; column-gap: 18px; padding: 22px 0; }}
.wx-action + .wx-action {{ border-top: 1px solid {b.BORDER}; }}
.wx-action-n {{ font-size: 30px; line-height: 1; color: {b.FAINT}; grid-column: 1; grid-row: 1 / span 2; }}
.wx-action-bar {{ border-radius: 2px; grid-column: 2; grid-row: 1 / span 2; }}
.wx-action-head {{ grid-column: 3; grid-row: 1; }}
.wx-action-body {{ grid-column: 3; grid-row: 2; }}
.wx-kind {{ font-size: 12px; font-weight: 600; }}
.wx-action-title {{ font-size: 18px; font-weight: 600; color: {b.INK}; margin: 2px 0 6px 0; line-height: 1.35; }}
.wx-todo {{ font-size: 15px; line-height: 1.55; color: {b.TEAL}; margin-top: 6px; }}
.wx-worth {{ grid-column: 4; grid-row: 1 / span 2; text-align: right; }}
.wx-worth .wx-serif {{ font-size: 34px; line-height: 1.1; color: {b.INK}; margin: 2px 0; }}
.wx-good {{ font-size: 15px; line-height: 1.55; color: {b.MUTED}; margin-top: 10px; }}
.wx-good b {{ color: {b.UP}; }}

/* Tables: thin lines only */
.wx-table-wrap {{ overflow-x: auto; }}
.wx-table {{ width: 100%; border-collapse: collapse; font-size: 15px; }}
.wx-table th {{ text-align: left; color: {b.MUTED}; font-weight: 500; font-size: 12px;
               padding: 10px 12px 10px 0; border-bottom: 1px solid {b.BORDER}; white-space: nowrap; }}
.wx-table td {{ padding: 14px 12px 14px 0; border-bottom: 1px solid {b.BORDER}; color: {b.INK}; vertical-align: middle; }}
.wx-table .r {{ text-align: right; white-space: nowrap; padding-right: 0; }}
.wx-table .muted {{ color: {b.MUTED}; font-size: 13px; }}
.wx-rank {{ color: {b.FAINT}; width: 28px; }}
.wx-pill {{ display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12px;
           font-weight: 600; white-space: nowrap; font-variant-numeric: tabular-nums; }}

/* Expanders (data table, settings) */
[data-testid="stExpander"] details {{ background: transparent; border: none; border-top: 1px solid {b.BORDER}; border-radius: 0; }}
[data-testid="stExpander"] summary {{ color: {b.MUTED}; font-size: 15px; padding-left: 0; }}

/* Phones */
@media (max-width: 640px) {{
  .block-container, [data-testid="stMainBlockContainer"] {{ padding: 1.5rem 1.1rem 3rem 1.1rem; }}
  .wx-badge {{ margin-top: 26px; }}
  .wx-verdict {{ font-size: 30px; }}
  .wx-big {{ font-size: 44px; }}
  .wx-action {{ grid-template-columns: 26px 3px 1fr; column-gap: 14px; }}
  .wx-action-n {{ font-size: 24px; }}
  .wx-action-n, .wx-action-bar {{ grid-row: 1 / span 3; }}
  .wx-worth {{ grid-column: 3; grid-row: 2; text-align: left; margin: 4px 0 8px 0; }}
  .wx-worth .wx-serif {{ font-size: 28px; }}
  .wx-action-body {{ grid-row: 3; }}
  .wx-hide-sm {{ display: none; }}
}}
</style>
"""
st.html(CSS)


# ---------------------------------------------------------------------------
# Data (cached). Refreshes when the file changes, or every 10 minutes for Google Sheets.
# ---------------------------------------------------------------------------

def resolve_source(text: str) -> str:
    """Check the data source typed in Settings, and return it in a form we can read.

    For safety (the app may be on the public internet), we only allow:
      - a public Google Sheets link, or
      - a CSV / Excel file inside the app's own folder.
    So nobody can type a path to some other file on the server and read it."""
    text = text.strip().strip('"')
    if "docs.google.com/spreadsheets" in text:
        return text
    path = (APP_DIR / text).resolve()
    if APP_DIR not in path.parents or path.suffix.lower() not in (".csv", ".xlsx", ".xls"):
        raise ValueError("Use a public Google Sheets link, or the name of a CSV / Excel file "
                         "in the app folder.")
    if not path.exists():
        raise ValueError(f"File not found in the app folder: {path.name}")
    return str(path)


def file_version(source: str) -> float:
    """The file's last-modified time, or 0 for a Google Sheet link."""
    return os.path.getmtime(source) if os.path.exists(source) else 0


def code_version() -> str:
    """A fingerprint of our own .py files. Passed to the cached functions below, so after a code
    update (e.g. a new push to Streamlit Cloud) old cached results are never reused."""
    digest = hashlib.md5()
    for path in sorted(APP_DIR.glob("*.py")):
        digest.update(path.read_bytes())
    return digest.hexdigest()


@st.cache_data(ttl=600, show_spinner="Reading and cleaning the sales data...")
def load(source: str, version: float, code: str):  # 'version' and 'code' only make changes refresh the cache
    clean = clean_data(read_data(source), verbose=False)
    results = analyze(clean)
    return clean, results


@st.cache_data(show_spinner="Writing the summary...")
def get_summary(results: dict, code: str):
    return make_summary(results)


# ---------------------------------------------------------------------------
# Charts: one shared Plotly style
# ---------------------------------------------------------------------------

LABEL_SIZE = 12   # the smallest text anywhere on the page
CHART_TEXT = 13   # labels written on the charts


def make_chart_template() -> go.layout.Template:
    """Calm, uncluttered charts: no borders, only light horizontal lines, small grey labels."""
    axis = dict(showline=False, zeroline=False, ticks="", tickfont=dict(size=LABEL_SIZE, color=b.MUTED),
                title=dict(text=""), automargin=True)  # automargin: make room for the labels
    return go.layout.Template(layout=dict(
        font=dict(family=b.DASHBOARD_FONT, size=LABEL_SIZE, color=b.MUTED),
        colorway=[b.TEAL], showlegend=False,
        margin=dict(l=4, r=12, t=24, b=8),
        xaxis=dict(axis, showgrid=False),
        yaxis=dict(axis, showgrid=True, gridcolor="#ECEAE4", gridwidth=1),
        hoverlabel=dict(bgcolor=b.CARD, bordercolor=b.BORDER,
                        font=dict(family=b.DASHBOARD_FONT, color=b.INK, size=LABEL_SIZE)),
    ))


pio.templates["weeklix"] = make_chart_template()
pio.templates.default = "weeklix"
CHART_CONFIG = {"displayModeBar": False, "responsive": True}


def finish(fig: go.Figure) -> go.Figure:
    """Charts sit straight on the page (no card). Streamlit paints its own theme colour
    behind charts unless the figure sets one itself, so we set the page colour here."""
    fig.update_layout(template="weeklix", paper_bgcolor=b.BACKGROUND, plot_bgcolor=b.BACKGROUND)
    return fig


def nice_ticks(top: float, count: int = 4) -> list:
    """Round axis steps like 0, 10K, 20K, 30K... so the labels read 'AED 10K', not 'AED 9.87K'."""
    raw = max(top, 1) / count                    # e.g. 48,000 / 4 = 12,000
    magnitude = 10 ** math.floor(math.log10(raw))  # 10,000
    step = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= raw)  # 20,000
    return [step * i for i in range(math.ceil(top / step) + 1)]  # 0, 20K, 40K, 60K


def rgba(hex_colour: str, alpha: float) -> str:
    h = hex_colour.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{alpha})"


def trend_chart(labels: list, values: list, normal: float = None, dip=None, height: int = 320) -> go.Figure:
    """Straight teal line with a soft fill, a dashed 'normal week' line, the current week
    labelled, and (if there was one) the stock-out week labelled."""
    ticks = nice_ticks(max(max(values), normal or 0) * 1.25)  # headroom for the labels
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=labels, y=values, mode="lines", line=dict(color=b.TEAL, width=2.5, shape="linear"),
        fill="tozeroy", fillcolor=rgba(b.TEAL, 0.07),
        customdata=[b.aed(v) for v in values], hovertemplate="Week of %{x}<br><b>%{customdata}</b><extra></extra>"))
    fig.add_trace(go.Scatter(  # the current (last) week, highlighted
        x=[labels[-1]], y=[values[-1]], mode="markers",
        marker=dict(size=11, color=b.TEAL, line=dict(color=b.BACKGROUND, width=2.5)), hoverinfo="skip", cliponaxis=False))
    # Its value, right-aligned and lifted above the line with a short leader line,
    # so it never runs off the edge or sits on top of the line on a phone.
    fig.add_annotation(x=labels[-1], y=values[-1], text=f"<b>{b.aed_short(values[-1])}</b>",
                       showarrow=True, arrowhead=0, arrowwidth=1, arrowcolor=b.FAINT, ax=0, ay=-44,
                       xanchor="right", yanchor="bottom", standoff=6,
                       font=dict(color=b.INK, size=CHART_TEXT, family=b.DASHBOARD_FONT))
    if dip and dip[0] in labels:  # e.g. ('23 Nov', 'Kawashi out of stock')
        week, text = dip
        fig.add_trace(go.Scatter(x=[week], y=[values[labels.index(week)]], mode="markers", hoverinfo="skip",
                                 marker=dict(size=8, color=b.BACKGROUND, line=dict(color=b.WARN, width=2))))
        fig.add_annotation(x=week, y=values[labels.index(week)], text=text, showarrow=False,  # left of the dip
                           xanchor="right", yanchor="middle", xshift=-10,
                           font=dict(color=b.WARN, size=CHART_TEXT, family=b.DASHBOARD_FONT))
    if normal:
        fig.add_hline(y=normal, line=dict(color="#A3A8B0", width=1.2, dash="dash"))
    fig.update_yaxes(range=[0, ticks[-1]], tickvals=ticks, ticktext=[b.aed_short(t) if t else "" for t in ticks],
                     tickfont=dict(size=CHART_TEXT))
    # A little extra room on the right, so the label over the last point is never cut off.
    fig.update_xaxes(tickangle=0, nticks=7, range=[-0.15, len(labels) - 0.75], tickfont=dict(size=CHART_TEXT))
    fig.update_layout(height=height, hovermode="x")
    return finish(fig)


def change_text(now: float, before: float) -> str:
    """'▲ 12%' in green, '▼ 30%' in red, for the end of a bar. 'was 0' if it sold nothing last week."""
    if not before:
        return f"<span style='color:{b.UP}'>was 0</span>"
    pct = (now - before) / before * 100
    if round(pct) == 0:
        return f"<span style='color:{b.MUTED}'>no change</span>"
    colour, arrow = (b.UP, "▲") if pct > 0 else (b.DOWN, "▼")
    return f"<span style='color:{colour}'>{arrow} {abs(pct):.0f}%</span>"


def bar_chart(names: list, values: list, changes: list = None, highlight: int = 3) -> go.Figure:
    """Horizontal bars: light grey, with the top few in teal, value labels (and changes) at the end."""
    rows = sorted(zip(names, values, changes or [""] * len(names)), key=lambda p: p[1])  # biggest at the top
    names, values, changes = [p[0] for p in rows], [p[1] for p in rows], [p[2] for p in rows]
    colours = [b.TEAL if i >= len(values) - highlight else b.GREY_BAR for i in range(len(values))]
    labels = [f"{b.aed_short(v)}" + (f"&nbsp;&nbsp;{c}" if c else "") for v, c in zip(values, changes)]
    fig = go.Figure(go.Bar(
        x=values, y=names, orientation="h", marker=dict(color=colours, line=dict(width=0)),
        text=labels, textposition="outside", cliponaxis=False, width=0.6,
        textfont=dict(size=LABEL_SIZE, color=b.MUTED),
        customdata=[b.aed(v) for v in values], hovertemplate="%{y}<br><b>%{customdata}</b><extra></extra>"))
    fig.update_xaxes(visible=False, range=[0, max(values) * (2.0 if changes and any(changes) else 1.5)])
    fig.update_yaxes(showgrid=False, tickfont=dict(size=13, color=b.INK), ticksuffix="  ")
    fig.update_layout(height=36 * len(values) + 30, bargap=0.3, margin=dict(t=8))
    return finish(fig)


def sparkline(values: list, colour: str, width: int = 110, height: int = 30) -> str:
    """A tiny line chart (no axes), for table rows."""
    top, low = max(values), min(values)
    span = (top - low) or 1
    points = [(i * (width - 6) / max(len(values) - 1, 1) + 3,
               height - 4 - (v - low) / span * (height - 8)) for i, v in enumerate(values)]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    x_end, y_end = points[-1]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
           f'<polyline points="{path}" fill="none" stroke="{colour}" stroke-width="1.8" '
           f'stroke-linejoin="round" stroke-linecap="round"/>'
           f'<circle cx="{x_end:.1f}" cy="{y_end:.1f}" r="2.6" fill="{colour}"/></svg>')
    # Streamlit removes raw <svg> tags for safety, so we show it as a small image instead.
    data = base64.b64encode(svg.encode()).decode()
    return f'<img src="data:image/svg+xml;base64,{data}" width="{width}" height="{height}" alt="">'


# ---------------------------------------------------------------------------
# HTML pieces (same content as the email)
# ---------------------------------------------------------------------------

def pill_html(p: dict) -> str:
    return (f'<span class="wx-pill" style="background:{p["background"]};color:{p["colour"]};">'
            f'{esc(p["text"])}</span>')


def hero_html(results: dict, verdict: dict, warning) -> str:
    """Status badge, the verdict sentence, the big sales number with its 12-week mini chart."""
    colour = b.STATUS_COLOURS[verdict["status"]]
    weeks = b.last_weeks(results)
    top = max(weeks) or 1
    bars = "".join(f'<div style="height:{max(v / top * 42, 2):.0f}px;background:'
                   f'{b.TEAL if i == len(weeks) - 1 else "#C9DCDA"}" title="{esc(b.aed(v))}"></div>'
                   for i, v in enumerate(weeks))
    stats = "".join(f'<span>{esc(label)} <b style="color:{c}" class="wx-num">{esc(value)}</b></span>'
                    for label, value, c in b.hero_stats(results))
    return (f'<div class="wx-badge" style="background:{b.PILL_BACKGROUND[colour]};color:{colour}">'
            f'&#9679;&nbsp;{esc(verdict["label"])}</div>'
            f'<div class="wx-verdict wx-serif">{esc(verdict["sentence"])}</div>'
            f'<div class="wx-hero"><div><div class="wx-label">Sales this week</div>'
            f'<div class="wx-big wx-serif">{esc(b.aed(results["total_sales"]))}</div></div>'
            f'<div><div class="wx-mini" title="Last {len(weeks)} weeks">{bars}</div>'
            f'<div class="wx-label">Last {len(weeks)} weeks</div></div></div>'
            f'<div class="wx-stats">{stats}</div>'
            + (f'<div class="wx-note">{esc(warning)}</div>' if warning else ""))


def actions_html(plan: dict) -> str:
    """'3 things to do this week', numbered, each with what it's worth."""
    rows = ""
    for n, a in enumerate(plan["actions"], start=1):
        colour = b.INSIGHT_COLOURS[a["kind"]]
        detail = a["detail"] if a["heading"] == a["title"] else f'{a["title"]}. {a["detail"]}'
        worth = (f'<div class="wx-label">Worth about</div><div class="wx-serif">{esc(b.aed(a["worth"]))}</div>'
                 f'<div class="wx-label">{esc(a["worth_label"])}</div>') if a["worth"] else ""
        rows += (f'<div class="wx-action"><div class="wx-action-n wx-serif">{n}</div>'
                 f'<div class="wx-action-bar" style="background:{colour}"></div>'
                 f'<div class="wx-action-head"><div class="wx-kind" style="color:{colour}">{b.INSIGHT_LABELS[a["kind"]]}</div>'
                 f'<div class="wx-action-title">{esc(a["heading"])}</div></div>'
                 f'<div class="wx-worth">{worth}</div>'
                 f'<div class="wx-action-body"><div class="wx-body wx-num">{esc(detail)}</div>'
                 f'<div class="wx-todo"><strong>What to do:</strong> {esc(a["action"])}</div></div></div>')
    good = (f'<div class="wx-good wx-num"><b>Good news.</b> {esc(plan["good_news"])}</div>'
            if plan["good_news"] else "")
    return (f'<div class="wx-section"><div class="wx-h2">{esc(br.actions_heading(len(plan["actions"])))}</div>'
            f'<div class="wx-h2-sub">Ranked by what they are worth to you.</div>{rows}{good}</div>')


def heading(title: str, subtitle: str = "") -> None:
    st.html(f'<div class="wx-section"><div class="wx-h2">{esc(title)}</div>'
            + (f'<div class="wx-h2-sub">{esc(subtitle)}</div>' if subtitle else "") + '</div>')


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

# The data source is chosen in "Settings" at the BOTTOM of the page (clients don't need it),
# but it is needed here at the TOP, so we read the remembered value from session_state.
st.session_state.setdefault("data_source", DEFAULT_SOURCE)
try:
    source = resolve_source(st.session_state["data_source"])
    clean, results = load(source, file_version(source), code_version())
    load_error = None
except Exception as error:
    load_error = str(error)

if load_error is None:
    summary = get_summary(results, code_version())
    plan = br.action_plan(results, summary)
    verdict = br.verdict(results, plan)
    business = b.business_name("")

    # --- Hero: who and when, the verdict, the one big number --------------------------
    st.html(f'<div class="wx-top"><span class="wx-brand">Weeklix</span>{esc(b.week_label(results))}'
            f'{(" &middot; " + esc(business)) if business else ""}</div>'
            + hero_html(results, verdict, b.warning_text(results)))

    # --- The actions, ranked by what they're worth (same as the email) -------------------
    st.html(actions_html(plan))

    # --- Sales trend ---------------------------------------------------------------
    labels = list(results["weekly_totals"].keys())
    values = list(results["weekly_totals"].values())
    heading("Sales trend", f"Weekly sales. The dashed line is a normal week "
                           f"(average of the previous 4 weeks: {b.aed(results['average_previous_4_weeks'])}).")
    st.plotly_chart(trend_chart(labels, values, results["average_previous_4_weeks"], br.stock_out_dip(results)),
                    config=CHART_CONFIG, theme=None, width="stretch")

    # --- Products and categories this week -------------------------------------------
    weekly = add_week_column(clean)
    this_week_start = pd.Timestamp(results["week_start"])
    this_week = weekly[weekly["week"] == this_week_start]
    last_week = weekly[weekly["week"] == this_week_start - pd.Timedelta(days=7)]
    products = this_week.groupby("product")["amount"].sum().sort_values(ascending=False).head(8)
    before = last_week.groupby("product")["amount"].sum()
    changes = [change_text(products[p], before.get(p, 0)) for p in products.index]

    left, right = st.columns([3, 2], gap="large")
    with left:
        heading("Top products this week", "Top 3 in teal, with the change vs last week")
        st.plotly_chart(bar_chart(list(products.index), list(products.values), changes),
                        config=CHART_CONFIG, theme=None, width="stretch")
    with right:
        heading("Sales by category", "Top 3 in teal")
        if list(results["category_sales"]) == ["Uncategorized"]:
            st.html(f'<div class="wx-body">This sheet has no category column, so there is no category split.</div>')
        else:
            st.plotly_chart(bar_chart(list(results["category_sales"]), list(results["category_sales"].values())),
                            config=CHART_CONFIG, theme=None, width="stretch")

    # --- Growing and falling: table with sparklines -------------------------------------
    moving = ([(p, "up") for p in results["growing_over_last_4_weeks"]]
              + [(p, "down") for p in results["declining_over_last_4_weeks"]])
    product_weeks = (weekly.pivot_table(index="product", columns="week", values="amount",
                                        aggfunc="sum", fill_value=0)
                     .reindex(columns=pd.date_range(weekly["week"].min(), this_week_start, freq="7D"),
                              fill_value=0))
    if moving:
        heading("Growing and falling", "Last 4 weeks compared with the 4 weeks before. "
                                       "Only changes of 20%+ and AED 1,000+ are shown.")
        rows = ""
        for p, direction in moving:
            colour = b.UP if direction == "up" else b.DOWN
            who = p.get("offer_to") or p.get("lost_customers") or {}
            names = ", ".join(c["customer"] for c in who.get("customers", []))
            verb = "Offer to" if direction == "up" else "Call"
            rows += (f'<tr><td><div style="font-weight:600">{esc(p["product"])}</div>'
                     + (f'<div class="muted">{verb}: {esc(names)}</div>' if names else "")
                     + f'</td><td>{pill_html(b.pill(p["change_pct"], ""))}</td>'
                     f'<td class="wx-hide-sm">{sparkline(list(product_weeks.loc[p["product"]].values), colour)}</td>'
                     f'<td class="r">{b.aed(p["last_4_weeks"])}'
                     f'<div class="muted">was {b.aed(p["previous_4_weeks"])}</div></td></tr>')
        st.html(f'<div class="wx-table-wrap"><table class="wx-table"><thead><tr>'
                f'<th>Product</th><th>Change</th><th class="wx-hide-sm">Last 12 weeks</th>'
                f'<th class="r">Last 4 weeks</th></tr></thead><tbody>{rows}</tbody></table></div>')

    # --- Top customers: ranked table ------------------------------------------------------
    heading("Top customers this week")
    total = results["total_sales"] or 1
    rows = "".join(
        f'<tr><td class="wx-rank">{n}</td><td style="font-weight:500">{esc(c["customer"])}</td>'
        f'<td class="r">{b.aed(c["sales"])}</td><td class="r">{c["orders"]}</td>'
        f'<td class="r wx-hide-sm" style="color:{b.MUTED}">{c["sales"] / total * 100:.0f}%</td></tr>'
        for n, c in enumerate(results["top_customers"], start=1))
    st.html(f'<div class="wx-table-wrap"><table class="wx-table"><thead><tr>'
            f'<th></th><th>Customer</th><th class="r">Sales</th><th class="r">Orders</th>'
            f'<th class="r wx-hide-sm">Share of week</th></tr></thead><tbody>{rows}</tbody></table></div>')

    refunds = (f"Refunds this week: {results['refunds_count']} ({b.aed(abs(results['refunds_amount']))}). "
               f"Across all weeks: {results['refunds_all_weeks_count']} "
               f"({b.aed(abs(results['refunds_all_weeks_amount']))}).")
    st.html(f'<div class="wx-label" style="margin-top:6px">{refunds}</div>')

    # --- Extra detail, tucked away ------------------------------------------------------
    st.html('<div style="height:36px"></div>')
    with st.expander("Look at one product, week by week"):
        names = sorted(clean["product"].unique())
        chosen = st.selectbox("Product", names, label_visibility="collapsed")
        series = product_weeks.loc[chosen]
        st.plotly_chart(trend_chart([w.strftime("%d %b") for w in series.index], list(series.values), height=260),
                        config=CHART_CONFIG, theme=None, width="stretch")
    with st.expander("See the cleaned sales data"):
        st.dataframe(clean, hide_index=True, width="stretch")
else:
    st.html(f'<div class="wx-top"><span class="wx-brand">Weeklix</span></div>'
            f'<div class="wx-verdict wx-serif">We couldn\'t load the sales data.</div>'
            f'<div class="wx-note">{esc(load_error)}</div>')

# --- Settings (for you, not the client) ----------------------------------------------
with st.expander("Settings"):
    st.text_input("Data source: a CSV / Excel file name in the app folder, or a public Google Sheet link",
                  key="data_source")
