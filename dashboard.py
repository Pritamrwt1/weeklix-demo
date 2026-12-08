"""
Weeklix - Step 6: The dashboard (Streamlit), laid out like a Power BI report.

Run it with:
    python -m streamlit run dashboard.py

It opens in your browser at http://localhost:8501

Settings (API key, data source, business name) come from:
  - the .env file when running on your computer, or
  - Streamlit "secrets" when deployed on Streamlit Community Cloud.

Layout: a light grey canvas with white tiles. A top bar holds three slicers (Week, Category,
Customer); every number and chart below is worked out again from the filtered sales rows,
with the same analyze.py logic the email uses. Tabs: Overview (one screen, no scrolling on
a 1920x1080 screen), Products, Customers, Data.

Design: colours and number formats come from brand.py, the same file the email uses.
Charts use Plotly with one shared "weeklix" chart style (see make_chart_template below).
"""
import base64
import hashlib
import html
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
from analyze import add_week_column, analyze, latest_full_week
from clean_data import clean_data
from read_data import read_data
from summary import make_summary, template_summary

st.set_page_config(page_title="Weeklix weekly report", page_icon=":material/insights:", layout="wide",
                   initial_sidebar_state="collapsed")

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
# Page style (CSS): the grey canvas, white tiles, and hiding Streamlit's own chrome.
# ---------------------------------------------------------------------------

GAP = 16  # px between tiles, and inside each tile

CSS = f"""
<style>
@font-face {{ font-family: "Inter"; font-style: normal; font-weight: 100 900; font-display: swap;
             src: url("app/static/fonts/inter-latin.woff2") format("woff2"); }}
html, body, .stApp, .stMarkdown, button, input, textarea, select {{ font-family: {b.DASHBOARD_FONT}; }}
.stApp {{ background: {b.CANVAS}; color: {b.NAVY}; }}
.wx-num, .wx-table td, .wx-kpi-value {{ font-variant-numeric: tabular-nums; }}
:focus-visible {{ outline: 2px solid {b.TEAL}; outline-offset: 2px; }}

/* Hide Streamlit's menu, header bar, "Deploy" button, footer, running indicator and the
   Community Cloud badges (the "Manage app" button lives outside the app on Streamlit Cloud,
   is only shown to you as the owner, and can't be hidden from here; these rules catch the
   versions that are drawn inside the page). */
#MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stMainMenu"], .stDeployButton,
[data-testid="manage-app-button"], [class*="viewerBadge"], [class*="profileContainer"] {{ display: none !important; }}

/* The canvas: full width, 16px gutters */
.block-container, [data-testid="stMainBlockContainer"] {{ max-width: 100%; padding: 8px 16px 6px 16px; }}
[data-testid="stVerticalBlock"] {{ gap: {GAP}px; }}
[data-testid="stHorizontalBlock"] {{ gap: {GAP}px; }}

/* Tiles: every visual sits in a white card */
[class*="st-key-tile_"], .wx-tile {{ background: {b.CARD}; border-radius: 8px; padding: 14px 16px;
   box-shadow: 0 1px 2px rgba(28,36,48,0.06), 0 2px 6px rgba(28,36,48,0.05); box-sizing: border-box; }}
[class*="st-key-tile_"] {{ gap: 8px !important; }}
/* Tiles in one row are the same height */
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] {{ height: 100%; }}
[data-testid="stColumn"] [data-testid="stLayoutWrapper"]:has(> [class*="st-key-tile_"]) {{ flex: 1 1 auto; display: flex; flex-direction: column; }}
[data-testid="stColumn"] [class*="st-key-tile_"] {{ flex: 1 1 auto; }}
[class*="st-key-tile_"] [data-testid="stElementContainer"] {{ margin: 0; }}
.wx-tt {{ display: flex; justify-content: space-between; align-items: baseline; gap: 12px; font-size: 14px;
          font-weight: 650; color: {b.NAVY}; line-height: 20px; }}
.wx-tt small {{ font-size: 12px; font-weight: 400; color: {b.FAINT}; }}
.wx-muted {{ color: {b.MUTED}; }}

/* Top bar */
.st-key-tile_topbar {{ padding: 10px 16px !important; }}
.wx-brand {{ display: flex; align-items: center; gap: 12px; min-height: 40px; }}
.wx-logo {{ width: 32px; height: 32px; border-radius: 8px; background: {b.TEAL}; color: #fff; font-weight: 700;
           font-size: 17px; display: flex; align-items: center; justify-content: center; flex: none; }}
.wx-brand-name {{ font-size: 16px; font-weight: 700; line-height: 19px; color: {b.NAVY}; }}
.wx-brand-sub {{ font-size: 12px; line-height: 16px; color: {b.MUTED}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.wx-chip {{ display: inline-flex; align-items: center; gap: 6px; padding: 2px 9px; border-radius: 999px; font-size: 12px;
           font-weight: 650; line-height: 18px; }}
.wx-chip::before {{ content: ""; width: 6px; height: 6px; border-radius: 50%; background: currentColor; }}
.st-key-tile_topbar [data-testid="stWidgetLabel"] p {{ font-size: 12px; color: {b.MUTED}; }}
.st-key-tile_topbar [data-baseweb="select"] > div {{ min-height: 36px; }}
.st-key-tile_topbar [data-baseweb="select"] span {{ font-size: 14px; }}

/* Tabs */
[data-testid="stTabs"] [data-baseweb="tab-list"] {{ gap: 4px; }}
[data-testid="stTabs"] button[data-baseweb="tab"] {{ height: 34px; padding: 0 14px; }}
[data-testid="stTabs"] button[data-baseweb="tab"] p {{ font-size: 14px; font-weight: 600; }}
[data-testid="stTabs"] [data-baseweb="tab-panel"] {{ padding-top: 12px; }}
[data-testid="stTabs"] {{ margin-top: -6px; }}

/* KPI cards */
.wx-kpis {{ display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: {GAP}px; }}
.wx-kpi {{ display: flex; flex-direction: column; gap: 3px; }}
.wx-kpi-label {{ font-size: 13px; font-weight: 600; color: {b.MUTED}; }}
.wx-kpi-row {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; }}
.wx-kpi-value {{ font-size: 28px; line-height: 34px; font-weight: 700; letter-spacing: -0.02em; color: {b.NAVY}; white-space: nowrap; }}
.wx-kpi-foot {{ font-size: 12px; color: {b.MUTED}; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
.wx-delta {{ font-weight: 700; padding: 1px 7px; border-radius: 999px; white-space: nowrap; }}
.wx-note {{ color: {b.WARN_TEXT}; }}

/* Action list */
.wx-acts {{ display: flex; flex-direction: column; }}
.wx-act {{ display: grid; grid-template-columns: 26px minmax(0, 1fr) auto; column-gap: 10px; padding: 7px 0;
          border-top: 1px solid {b.BORDER}; }}
.wx-act:first-child {{ border-top: none; padding-top: 2px; }}
.wx-act-n {{ width: 22px; height: 22px; border-radius: 50%; background: {b.TEAL}; color: #fff; font-size: 12px;
            font-weight: 700; display: flex; align-items: center; justify-content: center; margin-top: 1px; }}
.wx-act-title {{ font-size: 14px; font-weight: 650; line-height: 20px; color: {b.NAVY}; }}
.wx-act-text {{ font-size: 12.5px; line-height: 18px; color: {b.MUTED}; margin-top: 2px; display: -webkit-box;
               -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; }}
.wx-act-do {{ color: {b.NAVY}; -webkit-line-clamp: 1; }}
.wx-act-worth {{ text-align: right; font-size: 11px; color: {b.FAINT}; line-height: 14px; white-space: nowrap; }}
.wx-act-worth b {{ display: block; font-size: 15px; line-height: 20px; color: {b.NAVY}; }}
.wx-good {{ margin-top: 2px; padding: 8px 10px; border-radius: 6px; background: {b.UP_BG}; font-size: 12.5px;
           line-height: 17px; color: {b.NAVY}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.wx-good b {{ color: {b.UP}; }}

/* Tables */
.wx-table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
.wx-table th {{ text-align: left; color: {b.FAINT}; font-weight: 600; font-size: 12px; padding: 0 8px 6px 0;
               border-bottom: 1px solid {b.BORDER}; white-space: nowrap; }}
.wx-table td {{ padding: 5px 8px 5px 0; border-bottom: 1px solid {b.BORDER}; color: {b.NAVY}; vertical-align: middle; }}
.wx-table tr:last-child td {{ border-bottom: none; }}
.wx-table .r {{ text-align: right; white-space: nowrap; }}
.wx-table th:last-child, .wx-table td:last-child {{ padding-right: 0; }}
.wx-table .sub {{ color: {b.FAINT}; font-size: 11.5px; line-height: 15px; }}
.wx-name {{ font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 220px; }}
.wx-bar {{ position: relative; }}
.wx-bar span {{ position: relative; z-index: 1; }}
.wx-bar i {{ position: absolute; left: 0; top: 4px; bottom: 4px; background: {b.TEAL_LIGHT}; border-radius: 3px; }}
.wx-empty {{ font-size: 13px; color: {b.MUTED}; padding: 12px 0; }}

/* Smaller screens: KPI cards wrap; Streamlit stacks the columns by itself on phones */
@media (max-width: 1200px) {{ .wx-kpis {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
@media (max-width: 640px) {{
  .block-container, [data-testid="stMainBlockContainer"] {{ padding: 8px 10px 24px 10px; }}
  .wx-kpis {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }}
  .wx-kpis > :first-child {{ grid-column: span 2; }}
  .wx-kpi-value {{ font-size: 22px; line-height: 28px; }}
  .wx-kpi-row svg, .wx-kpi-row img {{ width: 64px; }}
  .wx-hide-sm {{ display: none; }}
  .wx-name {{ max-width: 140px; }}
  .wx-good {{ white-space: normal; }}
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
def load(source: str, version: float, code: str) -> pd.DataFrame:  # 'version', 'code': refresh the cache
    return clean_data(read_data(source), verbose=False)


@st.cache_data(show_spinner=False)
def sliced(clean: pd.DataFrame, week: pd.Timestamp, categories: tuple, customers: tuple):
    """The sales rows the slicers keep (up to the end of the chosen week), and analyze() on them."""
    rows = clean
    if categories:
        rows = rows[rows["category"].isin(categories)]
    if customers:
        rows = rows[rows["customer"].isin(customers)]
    rows = rows[rows["date"] < week + pd.Timedelta(days=7)]
    return rows, analyze(rows, week_start=week)


@st.cache_data(show_spinner="Writing the summary...")
def get_summary(results: dict, code: str, full_view: bool):
    """The written insights. The full, latest view uses Gemini (the same text as the email);
    sliced views use the instant template, so moving a slicer never waits on (or pays for) the AI."""
    return make_summary(results) if full_view else {"insights": template_summary(results), "source": "template"}


def weekly_metrics(rows: pd.DataFrame, weeks: pd.DatetimeIndex) -> pd.DataFrame:
    """One row per week: sales, orders, average order and active customers (for the KPI sparklines).
    Sales and orders are counted exactly like analyze.py (refunds reduce sales; sale lines = orders)."""
    weekly = add_week_column(rows)
    sales_rows = weekly[~weekly["is_refund"]]
    out = pd.DataFrame(index=weeks)
    out["sales"] = weekly.groupby("week")["amount"].sum().reindex(weeks, fill_value=0)
    out["orders"] = sales_rows.groupby("week").size().reindex(weeks, fill_value=0)
    out["aov"] = (out["sales"] / out["orders"].where(out["orders"] > 0)).fillna(0)
    out["customers"] = sales_rows.groupby("week")["customer"].nunique().reindex(weeks, fill_value=0)
    out["normal"] = out["sales"].shift(1).rolling(4).mean()  # the 4 weeks before each week
    out["vs_normal"] = (out["sales"] / out["normal"] - 1) * 100
    return out


# ---------------------------------------------------------------------------
# Charts: one shared Plotly style
# ---------------------------------------------------------------------------

def make_chart_template() -> go.layout.Template:
    """White tiles, Inter, no axis lines, the faintest gridlines, AED tooltips."""
    axis = dict(showline=False, zeroline=False, ticks="", tickfont=dict(size=11, color=b.FAINT),
                title=dict(text=""), automargin=True, showgrid=False)
    return go.layout.Template(layout=dict(
        font=dict(family=b.DASHBOARD_FONT, size=12, color=b.MUTED),
        colorway=[b.TEAL, b.NAVY] + b.CATEGORY_COLOURS, showlegend=False,
        paper_bgcolor=b.CARD, plot_bgcolor=b.CARD,
        margin=dict(l=0, r=0, t=4, b=0), barcornerradius=3,
        xaxis=axis, yaxis=dict(axis, gridcolor=b.GRIDLINE, gridwidth=1),
        hoverlabel=dict(bgcolor=b.NAVY, bordercolor=b.NAVY,
                        font=dict(family=b.DASHBOARD_FONT, color="#FFFFFF", size=12)),
        legend=dict(font=dict(size=11, color=b.MUTED), bgcolor="rgba(0,0,0,0)"),
    ))


pio.templates["weeklix"] = make_chart_template()
pio.templates.default = "weeklix"
CHART_CONFIG = {"displayModeBar": False, "responsive": True}


def show(fig: go.Figure) -> None:
    fig.update_layout(template="weeklix", paper_bgcolor=b.CARD, plot_bgcolor=b.CARD)  # else Streamlit paints grey
    st.plotly_chart(fig, config=CHART_CONFIG, theme=None, width="stretch")


def week_text(day: pd.Timestamp) -> str:
    return f"{day.day} {day:%b}"


def trend_chart(metrics: pd.DataFrame, dip, height: int) -> go.Figure:
    """Weekly sales bars (this week teal, a stock-out week amber) with the normal-week line."""
    weeks = metrics.index[-12:]
    m = metrics.loc[weeks]
    labels = [week_text(w) for w in weeks]
    dip_label = week_text(pd.Timestamp(f"{dip[0]} {weeks[-1].year}")) if dip else None
    colours = [b.TEAL if i == len(weeks) - 1 else b.WARN if labels[i] == dip_label else b.GREY_BAR
               for i in range(len(weeks))]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=labels, y=m["sales"], name="Weekly sales", marker=dict(color=colours),
                         customdata=[b.aed_short(v) for v in m["sales"]],
                         hovertemplate="Week of %{x}<br><b>%{customdata}</b><extra></extra>"))
    fig.add_trace(go.Scatter(x=labels, y=m["normal"], name="Normal week", mode="lines",
                             line=dict(color=b.NAVY, width=2, dash="dot"), connectgaps=False,
                             customdata=[b.aed_short(v) if pd.notna(v) else "" for v in m["normal"]],
                             hovertemplate="Normal week<br><b>%{customdata}</b><extra></extra>"))
    last = m["sales"].iloc[-1]
    fig.add_annotation(x=labels[-1], y=last, text=f"<b>{b.aed_short(last)}</b>", showarrow=False, yanchor="bottom",
                       yshift=4, font=dict(size=12, color=b.TEAL))
    if dip_label in labels:
        y = m["sales"].iloc[labels.index(dip_label)]
        fig.add_annotation(x=dip_label, y=y, text=dip[1], showarrow=True, arrowhead=0, arrowwidth=1,
                           arrowcolor=b.WARN, ax=-24, ay=-30, xanchor="right", yanchor="bottom",
                           font=dict(size=11, color=b.WARN_TEXT), bgcolor="#FFFFFF")
    top = max(m["sales"].max(), m["normal"].max(skipna=True) if m["normal"].notna().any() else 0) * 1.22
    ticks = [top / 3 * i for i in range(4)]
    fig.update_yaxes(range=[0, top], tickvals=ticks[1:], ticktext=[b.aed_short(t) for t in ticks[1:]], showgrid=True)
    fig.update_layout(height=height, bargap=0.35, showlegend=True, hovermode="closest",
                      legend=dict(orientation="h", x=1, xanchor="right", y=1.12, yanchor="bottom"),
                      margin=dict(t=22))
    return fig


def change_label(now: float, before: float) -> str:
    if not before:
        return f"<span style='color:{b.FAINT}'>new</span>"
    pct = (now - before) / abs(before) * 100
    colour = b.FAINT if round(pct) == 0 else b.UP if pct > 0 else b.DOWN
    arrow = "" if round(pct) == 0 else "▲ " if pct > 0 else "▼ "
    return f"<span style='color:{colour}'>{arrow}{abs(pct):.0f}%</span>"


def products_chart(now: pd.Series, before: pd.Series, height: int) -> go.Figure:
    """Top products this week as horizontal bars, with the change on last week at the end."""
    rows = now.sort_values().tail(8)
    labels = [f"<b>{b.aed_short(v)}</b>  {change_label(v, before.get(p, 0))}" for p, v in rows.items()]
    fig = go.Figure(go.Bar(
        x=rows.values, y=[br.short_name(p) for p in rows.index], orientation="h", marker=dict(color=b.TEAL),
        text=labels, textposition="outside", cliponaxis=False, width=0.66, textfont=dict(size=11, color=b.NAVY),
        customdata=[[p, b.aed_short(v), b.aed_short(before.get(p, 0))] for p, v in rows.items()],
        hovertemplate="%{customdata[0]}<br><b>%{customdata[1]}</b> this week<br>%{customdata[2]} last week<extra></extra>"))
    fig.update_xaxes(visible=False, range=[0, (rows.max() or 1) * 1.7])
    fig.update_yaxes(tickfont=dict(size=11.5, color=b.NAVY), ticksuffix=" ")
    fig.update_layout(height=height, bargap=0.3)
    return fig


def category_donut(categories: dict, total: float, height: int) -> go.Figure:
    """Sales by category: the top 5 in fixed colours, the rest folded into 'Other' (grey)."""
    items = sorted(categories.items(), key=lambda kv: kv[1], reverse=True)
    items = [(c, v) for c, v in items if v > 0]
    top, rest = items[:5], sum(v for _, v in items[5:])
    names = [c for c, _ in top] + (["Other"] if rest > 0 else [])
    values = [v for _, v in top] + ([rest] if rest > 0 else [])
    colours = b.CATEGORY_COLOURS[:len(top)] + ([b.OTHER_COLOUR] if rest > 0 else [])
    share = [v / (sum(values) or 1) * 100 for v in values]
    fig = go.Figure(go.Pie(
        labels=[f"{n}  <b>{b.aed_short(v)}</b>  <span style='color:{b.FAINT}'>{s:.0f}%</span>"
                for n, v, s in zip(names, values, share)],
        values=values, hole=0.68, sort=False, direction="clockwise",
        marker=dict(colors=colours, line=dict(color="#FFFFFF", width=2)), textinfo="none",
        customdata=[[n, b.aed_short(v), f"{s:.0f}%"] for n, v, s in zip(names, values, share)],
        hovertemplate="%{customdata[0]}<br><b>%{customdata[1]}</b> · %{customdata[2]}<extra></extra>",
        domain=dict(x=[0, 0.46])))
    fig.add_annotation(x=0.23, y=0.5, xref="paper", yref="paper", showarrow=False, xanchor="center", yanchor="middle",
                       text=f"<b style='font-size:17px;color:{b.NAVY}'>{b.aed_short(total)}</b><br>"
                            f"<span style='font-size:11px;color:{b.FAINT}'>this week</span>")
    fig.update_layout(height=height, showlegend=True,
                      legend=dict(x=0.5, xanchor="left", y=0.5, yanchor="middle", font=dict(size=11.5, color=b.NAVY),
                                  itemclick=False, itemdoubleclick=False))
    return fig


def heatmap(product_weeks: pd.DataFrame, height: int) -> go.Figure:
    """Product x week. Each cell = that week's sales as a share of the product's own 12-week average:
    red = far below normal (a stock-out is 0%), grey = normal, teal = above normal."""
    data = product_weeks.iloc[:, -12:]
    data = data.loc[data.sum(axis=1).sort_values(ascending=False).index]
    usual = data.mean(axis=1).where(lambda s: s > 0)
    index = data.div(usual, axis=0).fillna(0).clip(upper=2)
    weeks = [week_text(w) for w in data.columns]
    names = [br.short_name(p) for p in data.index]
    text = [["out" if v <= 0 else "" for v in row] for row in data.values]
    hover = [[[p, b.aed_short(v), f"{v / u * 100:.0f}%" if u and u == u else "n/a"]
              for v in row] for p, row, u in zip(data.index, data.values, usual.values)]
    fig = go.Figure(go.Heatmap(
        z=index.values, x=weeks, y=names, zmin=0, zmax=2, xgap=2, ygap=2,
        # Within about ±30% of usual stays grey, so only real drops (and stock-outs) stand out.
        colorscale=[[0, b.DOWN], [0.2, "#E59D91"], [0.36, "#F2F3F4"], [0.66, "#F2F3F4"], [0.85, "#A9CFCB"], [1, b.TEAL]],
        text=text, texttemplate="%{text}", textfont=dict(size=10, color="#FFFFFF"),
        customdata=hover, showscale=False,
        hovertemplate="%{customdata[0]}<br>Week of %{x}: <b>%{customdata[1]}</b><br>"
                      "%{customdata[2]} of its usual week<extra></extra>"))
    fig.update_yaxes(autorange="reversed", tickfont=dict(size=11, color=b.NAVY), ticksuffix=" ",
                     tickmode="array", tickvals=names)  # every product named, even on a phone
    fig.update_xaxes(side="top", tickfont=dict(size=10.5, color=b.FAINT))
    fig.update_layout(height=height)
    return fig


def sparkline(values, colour: str = b.TEAL, width: int = 96, height: int = 30, fill: bool = True) -> str:
    """A tiny line chart (no axes) as an <img>, for KPI cards and table rows."""
    values = [float(v) if pd.notna(v) else None for v in values]
    points = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(points) < 2:
        return ""
    top, low = max(v for _, v in points), min(v for _, v in points)
    span = (top - low) or 1
    xy = [(i * (width - 6) / (len(values) - 1) + 3, height - 4 - (v - low) / span * (height - 8)) for i, v in points]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    area = (f'<polygon points="{xy[0][0]:.1f},{height} {path} {xy[-1][0]:.1f},{height}" fill="{colour}" '
            f'fill-opacity="0.10"/>' if fill else "")
    x_end, y_end = xy[-1]
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
           f'{area}<polyline points="{path}" fill="none" stroke="{colour}" stroke-width="1.6" '
           f'stroke-linejoin="round" stroke-linecap="round"/>'
           f'<circle cx="{x_end:.1f}" cy="{y_end:.1f}" r="2.6" fill="{colour}"/></svg>')
    # Streamlit removes raw <svg> tags for safety, so we show it as a small image instead.
    data = base64.b64encode(svg.encode()).decode()
    return f'<img src="data:image/svg+xml;base64,{data}" width="{width}" height="{height}" alt="">'


# ---------------------------------------------------------------------------
# HTML pieces
# ---------------------------------------------------------------------------

def pct_of(new: float, old: float):
    return None if not old else round((new - old) / abs(old) * 100, 1)


def delta_html(pct, against: str = "vs last week") -> str:
    """'▲ 58%' in a green pill (or ▼ red), then 'vs last week'."""
    if pct is None:
        return f'<span class="wx-muted">no {against.replace("vs ", "")} to compare</span>'
    colour, background = b.change_colours(pct)
    arrow = "" if round(pct) == 0 else "▲ " if pct > 0 else "▼ "
    return (f'<span class="wx-delta" style="color:{colour};background:{background}">{arrow}{abs(pct):.0f}%</span>'
            f'<span>{esc(against)}</span>')


def kpi_card(label: str, value: str, foot: str, spark: str) -> str:
    return (f'<div class="wx-tile wx-kpi"><div class="wx-kpi-label">{esc(label)}</div>'
            f'<div class="wx-kpi-row"><div class="wx-kpi-value">{esc(value)}</div>{spark}</div>'
            f'<div class="wx-kpi-foot">{foot}</div></div>')


def kpis_html(r: dict, metrics: pd.DataFrame) -> str:
    last12 = metrics.iloc[-12:]
    context = br.last_week_context(r)
    note = f' <span class="wx-note">· last week was {esc(context)}</span>' if context else ""
    pct = r["change_vs_4_week_average_pct"]
    customers_now, customers_before = (int(metrics["customers"].iloc[-1]),
                                       int(metrics["customers"].iloc[-2]) if len(metrics) > 1 else 0)
    normal_colour = b.change_colours(pct)[0] if pct is not None else b.MUTED
    cards = [
        kpi_card("Sales this week", b.aed(r["total_sales"]), delta_html(r["sales_change_pct"]) + note,
                 sparkline(last12["sales"])),
        kpi_card("vs normal week", b.signed_pct(pct) if pct is not None else "n/a",
                 f'<span>Normal week <b style="color:{b.NAVY}">{esc(b.aed(r["average_previous_4_weeks"]))}</b></span>',
                 sparkline(last12["vs_normal"], normal_colour)),
        kpi_card("Orders", f'{r["orders"]:,}', delta_html(pct_of(r["orders"], r["previous_week_orders"])),
                 sparkline(last12["orders"])),
        kpi_card("Average order", b.aed(r["average_order_value"]),
                 delta_html(pct_of(r["average_order_value"], r["previous_average_order_value"])),
                 sparkline(last12["aov"])),
        kpi_card("Active customers", f"{customers_now:,}", delta_html(pct_of(customers_now, customers_before)),
                 sparkline(last12["customers"])),
    ]
    return f'<div class="wx-kpis">{"".join(cards)}</div>'


def title_html(title: str, note: str = "") -> str:
    return f'<div class="wx-tt"><span>{esc(title)}</span><small>{note}</small></div>'


def actions_html(plan: dict) -> str:
    rows = ""
    for n, a in enumerate(plan["actions"], start=1):
        worth = (f'<div class="wx-act-worth">Worth about<b>{esc(b.aed(a["worth"]))}</b>/week</div>'
                 if a["worth"] else '<div></div>')
        rows += (f'<div class="wx-act"><div class="wx-act-n">{n}</div><div>'
                 f'<div class="wx-act-title">{esc(a["heading"])}</div>'
                 f'<div class="wx-act-text" title="{esc(a["detail"])}">{esc(a["detail"])}</div>'
                 f'<div class="wx-act-text wx-act-do" title="{esc(a["action"])}"><b>What to do:</b> {esc(a["action"])}</div>'
                 f'</div>{worth}</div>')
    if not rows:
        rows = '<div class="wx-empty">Nothing urgent in this view. Enjoy the week.</div>'
    return f'<div class="wx-acts">{rows}</div>'


def customers_table(rows: list, total: float, compact: bool = True) -> str:
    """Customers with data bars behind their sales."""
    if not rows:
        return '<div class="wx-empty">No sales in this view.</div>'
    top = max(c["sales"] for c in rows) or 1
    body = ""
    for n, c in enumerate(rows, start=1):
        width = max(c["sales"], 0) / top * 100
        change = (f'<td class="r wx-hide-sm">{change_label(c["sales"], c.get("before", 0))}</td>'
                  if not compact else "")
        body += (f'<tr><td class="wx-muted" style="width:18px">{n}</td><td><div class="wx-name">{esc(c["customer"])}</div></td>'
                 f'<td class="wx-bar" style="width:42%"><i style="width:{width:.0f}%"></i>'
                 f'<span><b>{esc(b.aed(c["sales"]))}</b></span></td>'
                 f'<td class="r">{c["orders"]}</td>{change}'
                 f'<td class="r wx-muted">{c["sales"] / (total or 1) * 100:.0f}%</td></tr>')
    extra = '<th class="r wx-hide-sm">vs last wk</th>' if not compact else ""
    return (f'<table class="wx-table"><thead><tr><th></th><th>Customer</th><th>Sales</th>'
            f'<th class="r">Orders</th>{extra}<th class="r">Share</th></tr></thead><tbody>{body}</tbody></table>')


def movers_table(r: dict, product_weeks: pd.DataFrame) -> str:
    """Products growing / falling over 4 weeks (from analyze.py), with a 12-week sparkline."""
    moving = ([(p, "up") for p in r["growing_over_last_4_weeks"]]
              + [(p, "down") for p in r["declining_over_last_4_weeks"]])
    if not moving:
        return ('<div class="wx-empty">No product moved 20% and AED 1,000 or more over the last 4 weeks '
                'in this view.</div>')
    body = ""
    for p, direction in moving:
        colour, background = (b.UP, b.UP_BG) if direction == "up" else (b.DOWN, b.DOWN_BG)
        who = p.get("offer_to") or p.get("lost_customers") or {}
        names = ", ".join(c["customer"] for c in who.get("customers", []))
        verb = "Offer to" if direction == "up" else "Call"
        arrow = "▲" if direction == "up" else "▼"
        series = product_weeks.loc[p["product"]].values[-12:] if p["product"] in product_weeks.index else []
        body += (f'<tr><td><div class="wx-name">{esc(p["product"])}</div>'
                 + (f'<div class="sub wx-name">{verb}: {esc(names)}</div>' if names else "")
                 + f'</td><td><span class="wx-delta" style="color:{colour};background:{background}">'
                 f'{arrow} {abs(p["change_pct"]):.0f}%</span></td>'
                 f'<td class="wx-hide-sm">{sparkline(series, colour, width=90, height=26, fill=False)}</td>'
                 f'<td class="r"><b>{esc(b.aed(p["last_4_weeks"]))}</b><div class="sub">was {esc(b.aed(p["previous_4_weeks"]))}</div></td></tr>')
    return (f'<table class="wx-table"><thead><tr><th>Product</th><th>4 weeks</th><th class="wx-hide-sm">12 weeks</th>'
            f'<th class="r">Last 4 weeks</th></tr></thead><tbody>{body}</tbody></table>')


def tile(key: str):
    """A white tile (styled by the CSS above through its key)."""
    return st.container(key=f"tile_{key}")


def week_range(day: pd.Timestamp) -> str:
    end = day + pd.Timedelta(days=6)
    return f"{week_text(day)} – {week_text(end)} {end.year}"


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

# The data source is chosen in "Settings" (only shown with ?settings=1 in the address, so
# clients never see it), but it is needed here at the TOP, so we read it from session_state.
st.session_state.setdefault("data_source", DEFAULT_SOURCE)
try:
    source = resolve_source(st.session_state["data_source"])
    clean = load(source, file_version(source), code_version())
    load_error = None
except Exception as error:
    load_error = str(error)

business = b.business_name()

if load_error is None:
    # --- Top bar: logo, business, slicers -------------------------------------------------
    latest = latest_full_week(clean)
    first = clean["date"].min().to_period("W-SUN").start_time
    all_weeks = list(pd.date_range(first, latest, freq="7D"))
    week_options = all_weeks[4:][::-1] or all_weeks[::-1]  # weeks with 4 weeks before them, newest first

    with st.container(key="tile_topbar"):
        brand_col, week_col, cat_col, cust_col = st.columns([2.6, 1.2, 1.4, 1.4], vertical_alignment="center")
        brand_slot = brand_col.empty()
        week = week_col.selectbox("Week", week_options, format_func=lambda w: f"Week: {week_range(w)}",
                                  key="week", label_visibility="collapsed")
        categories = tuple(cat_col.multiselect("Category", sorted(clean["category"].unique()), key="categories",
                                               placeholder="Category: All", label_visibility="collapsed"))
        customers = tuple(cust_col.multiselect("Customer", sorted(clean["customer"].unique()), key="customers",
                                               placeholder="Customer: All", label_visibility="collapsed"))

    rows, results = sliced(clean, week, categories, customers)
    full_view = week == latest and not categories and not customers
    plan = br.action_plan(results, get_summary(results, code_version(), full_view))
    verdict = br.verdict(results, plan)
    status = verdict["status"]
    scope = "All sales" if not (categories or customers) else "Filtered: " + ", ".join(categories + customers)
    brand_slot.html(
        f'<div class="wx-brand"><div class="wx-logo">W</div><div style="min-width:0">'
        f'<div class="wx-brand-name">{esc(business)} <span class="wx-chip" style="margin-left:6px;'
        f'color:{b.text_colour(b.STATUS_COLOURS[status])};background:{b.STATUS_BACKGROUNDS[status]}">'
        f'{esc(verdict["label"])}</span></div>'
        f'<div class="wx-brand-sub" title="{esc(verdict["sentence"])}">Weeklix weekly report · {esc(scope)}</div>'
        f'</div></div>')

    # Shared tables for the tabs
    weekly = add_week_column(rows)
    weeks_index = pd.DatetimeIndex(pd.date_range(weekly["week"].min(), week, freq="7D")) if len(weekly) else \
        pd.DatetimeIndex([week])
    metrics = weekly_metrics(rows, weeks_index)
    product_weeks = (weekly.pivot_table(index="product", columns="week", values="amount", aggfunc="sum", fill_value=0)
                     .reindex(columns=weeks_index, fill_value=0))
    this_week = weekly[weekly["week"] == week]
    last_week = weekly[weekly["week"] == week - pd.Timedelta(days=7)]
    products_now = this_week.groupby("product")["amount"].sum()
    products_before = last_week.groupby("product")["amount"].sum()

    overview, products_tab, customers_tab, data_tab = st.tabs(["Overview", "Products", "Customers", "Data"])

    # --- Overview: one screen ---------------------------------------------------------------
    with overview:
        st.html(kpis_html(results, metrics))

        left, right = st.columns([2, 1])
        with left, tile("trend"):
            st.html(title_html("Sales trend", f"Last {min(len(metrics), 12)} weeks · normal week = average of the 4 weeks before"))
            show(trend_chart(metrics, br.stock_out_dip(results), height=214))
        with right, tile("actions"):
            st.html(title_html(br.actions_heading(len(plan["actions"])), "ranked by what each is worth"))
            st.html(actions_html(plan))

        c1, c2, c3 = st.columns(3)
        with c1, tile("products"):
            st.html(title_html("Top products", "this week · change vs last week"))
            if len(products_now):
                show(products_chart(products_now, products_before, height=172))
            else:
                st.html('<div class="wx-empty">No sales in this view.</div>')
        with c2, tile("categories"):
            st.html(title_html("Sales by category", "this week"))
            if results["category_sales"] and list(results["category_sales"]) != ["Uncategorized"]:
                show(category_donut(results["category_sales"], results["total_sales"], height=172))
            else:
                st.html('<div class="wx-empty">No category split in this view.</div>')
        with c3, tile("customers"):
            st.html(title_html("Top customers", "this week"))
            st.html(customers_table(results["top_customers"], results["total_sales"]))

        c1, c2 = st.columns([3, 2])
        with c1, tile("heatmap"):
            st.html(title_html("Product × week", "each week vs the product's usual week · "
                               f"<span style='color:{b.DOWN}'>■</span> below "
                               f"<span style='color:{b.TEAL}'>■</span> above · “out” = no sales"))
            show(heatmap(product_weeks, height=186))
        with c2, tile("movers"):
            st.html(title_html("Growing and falling", "last 4 weeks vs the 4 before"))
            st.html(movers_table(results, product_weeks))

    # --- Products ---------------------------------------------------------------------------------
    with products_tab:
        left, right = st.columns([3, 2])
        with left, tile("product_table"):
            st.html(title_html("All products", "this week"))
            table = pd.DataFrame({
                "Product": product_weeks.index,
                "Category": [clean.loc[clean["product"] == p, "category"].iloc[0] for p in product_weeks.index],
                "This week": product_weeks[week].values,
                "Last week": products_before.reindex(product_weeks.index, fill_value=0).values,
                "Usual week": product_weeks.iloc[:, -13:-1].mean(axis=1).values if product_weeks.shape[1] > 1 else 0,
                "Last 12 weeks": [list(v) for v in product_weeks.iloc[:, -12:].values],
            }).sort_values("This week", ascending=False)
            table["vs last week"] = [pct_of(n, o) for n, o in zip(table["This week"], table["Last week"])]
            top_value = float(table["This week"].max() or 1)
            st.dataframe(
                table, hide_index=True, width="stretch", height=460,
                column_order=["Product", "Category", "This week", "vs last week", "Last week", "Usual week", "Last 12 weeks"],
                column_config={
                    "This week": st.column_config.ProgressColumn(format="AED %.0f", min_value=0, max_value=top_value),
                    "Last week": st.column_config.NumberColumn(format="AED %.0f"),
                    "Usual week": st.column_config.NumberColumn(format="AED %.0f"),
                    "vs last week": st.column_config.NumberColumn(format="%+.0f%%"),
                    "Last 12 weeks": st.column_config.BarChartColumn(color=b.TEAL),
                })
        with right, tile("product_one"):
            st.html(title_html("One product, week by week"))
            names = list(product_weeks.index) or sorted(clean["product"].unique())
            chosen = st.selectbox("Product", names, label_visibility="collapsed", key="product_pick")
            one = metrics.copy()
            one["sales"] = product_weeks.loc[chosen] if chosen in product_weeks.index else 0
            one["normal"] = one["sales"].shift(1).rolling(4).mean()
            show(trend_chart(one, None, height=380))

    # --- Customers --------------------------------------------------------------------------------
    with customers_tab:
        left, right = st.columns([3, 2])
        with left, tile("customer_table"):
            st.html(title_html("Customers", "this week, with the change vs last week"))
            sales_rows = this_week[~this_week["is_refund"]]
            per = (this_week.groupby("customer")["amount"].sum().to_frame("sales")
                   .join(sales_rows.groupby("customer").size().rename("orders")).fillna(0)
                   .sort_values("sales", ascending=False))
            before = last_week.groupby("customer")["amount"].sum()
            rows_list = [{"customer": c, "sales": float(v["sales"]), "orders": int(v["orders"]),
                          "before": float(before.get(c, 0))} for c, v in per.iterrows()]
            st.html(customers_table(rows_list, results["total_sales"], compact=False))
            st.html(f'<div class="wx-tt"><small>Refunds this week: {results["refunds_count"]} '
                    f'({esc(b.aed(abs(results["refunds_amount"])))}) · all weeks in view: '
                    f'{results["refunds_all_weeks_count"]} ({esc(b.aed(abs(results["refunds_all_weeks_amount"])))})'
                    f'</small></div>')
        with right, tile("customer_trend"):
            st.html(title_html("Active customers", "customers who bought each week"))
            fig = go.Figure(go.Bar(x=[week_text(w) for w in metrics.index[-12:]], y=metrics["customers"].iloc[-12:],
                                   marker=dict(color=[b.GREY_BAR] * (min(len(metrics), 12) - 1) + [b.TEAL]),
                                   hovertemplate="Week of %{x}<br><b>%{y} customers</b><extra></extra>"))
            fig.update_yaxes(showgrid=True, dtick=2)
            fig.update_layout(height=300, bargap=0.35)
            show(fig)

    # --- Data -----------------------------------------------------------------------------------------
    with data_tab, tile("data"):
        st.html(title_html("Cleaned sales rows", f"{len(rows):,} rows in this view, up to {week_range(week)}"))
        st.dataframe(rows.sort_values("date", ascending=False), hide_index=True, width="stretch", height=560,
                     column_config={"date": st.column_config.DateColumn("Date", format="D MMM YYYY"),
                                    "amount": st.column_config.NumberColumn("Amount", format="AED %.2f"),
                                    "unit_price": st.column_config.NumberColumn("Unit price", format="%.2f")})
        st.download_button("Download as CSV", rows.to_csv(index=False).encode("utf-8"),
                           file_name="weeklix_sales_view.csv", mime="text/csv")
else:
    with tile("error"):
        st.html(f'<div class="wx-brand"><div class="wx-logo">W</div><div class="wx-brand-name">'
                f'This week\'s report could not be prepared.</div></div>'
                f'<p class="wx-muted">The sales sheet could not be read. Reply to your weekly email and we will fix it. '
                f'<small>(Detail: {esc(load_error)})</small></p>')

# --- Settings: for you, not the client. Open the dashboard with ?settings=1 to see it. --
if st.query_params.get("settings") == "1":
    with st.expander("Settings"):
        st.text_input("Data source: a CSV / Excel file name in the app folder, or a public Google Sheet link",
                      key="data_source")
