"""
Weeklix - Step 6: The full dashboard (Streamlit).

Run it with:
    python -m streamlit run dashboard.py

It opens in your browser at http://localhost:8501

Settings (API key, data source, business name) come from:
  - the .env file when running on your computer, or
  - Streamlit "secrets" when deployed on Streamlit Community Cloud.

Design: colours and number formats come from brand.py, the same file the email uses,
so the email and dashboard look like one product. Charts use Plotly with one shared
"weeklix" chart style (see make_chart_template below).
"""
import base64
import html
import math
import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st
from dotenv import load_dotenv

import brand as b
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
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* Brand font everywhere (icons keep their own font) */
html, body, .stApp, .stMarkdown, button, input, textarea, select {{ font-family: {b.DASHBOARD_FONT}; }}
.stApp {{ background: {b.BACKGROUND}; color: {b.INK}; }}

/* Hide Streamlit's menu, header bar, "Deploy" button, footer and running indicator */
#MainMenu, footer, header[data-testid="stHeader"], [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stStatusWidget"], .stDeployButton {{ display: none !important; }}

/* Page width and spacing */
.block-container, [data-testid="stMainBlockContainer"] {{
  max-width: 1100px; padding: 2.75rem 1.5rem 4rem 1.5rem;
}}
[data-testid="stVerticalBlock"] {{ gap: 0.75rem; }}

/* Numbers line up in columns */
.wx-num, .wx-table td, .wx-kpi-value {{ font-variant-numeric: tabular-nums; }}

/* Header */
.wx-brand {{ color: {b.TEAL}; font-weight: 700; font-size: 15px; letter-spacing: .2px; }}
.wx-title {{ color: {b.INK}; font-weight: 700; font-size: 30px; line-height: 1.2; margin: 18px 0 4px 0; letter-spacing: -0.3px; }}
.wx-sub {{ color: {b.MUTED}; font-size: 15px; }}

/* Section headings */
.wx-h2 {{ color: {b.INK}; font-weight: 600; font-size: 19px; margin: 36px 0 2px 0; letter-spacing: -0.1px; }}
.wx-h2-sub {{ color: {b.MUTED}; font-size: 13.5px; margin: 0 0 10px 0; }}

/* Cards */
.wx-card {{ background: {b.CARD}; border: 1px solid {b.BORDER}; border-radius: 12px; }}
.wx-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-top: 26px; }}
.wx-kpi {{ padding: 18px 20px; }}
.wx-kpi-label {{ color: {b.MUTED}; font-size: 13.5px; }}
.wx-kpi-value {{ color: {b.INK}; font-size: 30px; font-weight: 700; margin: 4px 0 10px 0; letter-spacing: -0.4px; }}
.wx-kpi-note {{ color: {b.MUTED}; font-size: 12.5px; margin-top: 8px; }}
.wx-pill {{ display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12.5px;
           font-weight: 600; white-space: nowrap; font-variant-numeric: tabular-nums; }}

/* Warning note: slim amber line on the left */
.wx-note {{ border-left: 3px solid {b.WARN}; padding: 4px 0 4px 14px; margin-top: 16px;
           color: {b.MUTED}; font-size: 14px; line-height: 1.55; }}
.wx-note strong {{ color: {b.WARN}; margin-right: 8px; }}

/* Insight cards */
.wx-insights {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 14px; }}
.wx-insight {{ display: flex; overflow: hidden; }}
.wx-insight-bar {{ width: 4px; flex: 0 0 4px; }}
.wx-insight-body {{ padding: 16px 20px; }}
.wx-insight-kind {{ font-size: 11.5px; font-weight: 600; letter-spacing: .3px; }}
.wx-insight-title {{ color: {b.INK}; font-size: 16px; font-weight: 600; margin-top: 2px; line-height: 1.35; }}
.wx-insight-detail {{ color: {b.MUTED}; font-size: 14px; line-height: 1.55; margin-top: 6px; }}
.wx-insight-action {{ color: {b.TEAL}; font-size: 14px; line-height: 1.55; margin-top: 8px; }}

/* Tables */
.wx-table-wrap {{ overflow-x: auto; }}
.wx-table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
.wx-table th {{ text-align: left; color: {b.FAINT}; font-weight: 500; font-size: 12px;
               padding: 12px 16px; border-bottom: 1px solid {b.BORDER}; white-space: nowrap; }}
.wx-table td {{ padding: 12px 16px; border-bottom: 1px solid #F1EFEA; color: {b.INK}; vertical-align: middle; }}
.wx-table tr:last-child td {{ border-bottom: none; }}
.wx-table .r {{ text-align: right; white-space: nowrap; }}
.wx-table .muted {{ color: {b.MUTED}; font-size: 13px; }}
.wx-rank {{ color: {b.FAINT}; width: 28px; }}

/* Charts sit on white cards */
[data-testid="stPlotlyChart"] {{ background: {b.CARD}; border: 1px solid {b.BORDER}; border-radius: 12px; padding: 14px 10px 6px 6px; }}

/* Expanders (data table, settings) */
[data-testid="stExpander"] details {{ background: {b.CARD}; border: 1px solid {b.BORDER}; border-radius: 12px; }}
[data-testid="stExpander"] summary {{ color: {b.MUTED}; font-size: 14px; }}

/* Phones */
@media (max-width: 640px) {{
  .block-container, [data-testid="stMainBlockContainer"] {{ padding: 1.75rem 1rem 3rem 1rem; }}
  .wx-title {{ font-size: 25px; }}
  .wx-insights {{ grid-template-columns: 1fr; }}
  .wx-hide-sm {{ display: none; }}
  .wx-table th, .wx-table td {{ padding: 10px 10px; }}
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


@st.cache_data(ttl=600, show_spinner="Reading and cleaning the sales data...")
def load(source: str, version: float):  # 'version' is only here so a changed file refreshes the cache
    clean = clean_data(read_data(source), verbose=False)
    results = analyze(clean)
    return clean, results


@st.cache_data(show_spinner="Writing the summary...")
def get_summary(results: dict):
    return make_summary(results)


# ---------------------------------------------------------------------------
# Charts: one shared Plotly style
# ---------------------------------------------------------------------------

def make_chart_template() -> go.layout.Template:
    """Calm, uncluttered charts: no borders, only light horizontal lines, small grey labels."""
    axis = dict(showline=False, zeroline=False, ticks="", tickfont=dict(size=11, color=b.FAINT),
                title=dict(text=""), automargin=True)  # automargin: make room for the labels
    return go.layout.Template(layout=dict(
        font=dict(family=b.DASHBOARD_FONT, size=12, color=b.MUTED),
        paper_bgcolor=b.CARD, plot_bgcolor=b.CARD,
        colorway=[b.TEAL], showlegend=False,
        margin=dict(l=8, r=16, t=16, b=8),
        xaxis=dict(axis, showgrid=False),
        yaxis=dict(axis, showgrid=True, gridcolor="#EFEDE8", gridwidth=1),
        hoverlabel=dict(bgcolor=b.CARD, bordercolor=b.BORDER, font=dict(family=b.DASHBOARD_FONT, color=b.INK, size=12)),
    ))


pio.templates["weeklix"] = make_chart_template()
pio.templates.default = "weeklix"
CHART_CONFIG = {"displayModeBar": False, "responsive": True}


def finish(fig: go.Figure) -> go.Figure:
    """Streamlit paints its own theme colour behind charts unless the figure sets one itself."""
    fig.update_layout(template="weeklix", paper_bgcolor=b.CARD, plot_bgcolor=b.CARD)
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


def trend_chart(labels: list, values: list, normal: float = None, height: int = 300) -> go.Figure:
    """Teal line with a soft fill, a dashed 'normal week' line, and the current week highlighted."""
    ticks = nice_ticks(max(max(values), normal or 0) * 1.12)
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=labels, y=values, mode="lines", line=dict(color=b.TEAL, width=2.5, shape="spline", smoothing=0.6),
        fill="tozeroy", fillcolor=rgba(b.TEAL, 0.07),
        customdata=[b.aed(v) for v in values], hovertemplate="Week of %{x}<br><b>%{customdata}</b><extra></extra>"))
    fig.add_trace(go.Scatter(  # the current (last) week, highlighted and labelled
        x=[labels[-1]], y=[values[-1]], mode="markers",
        marker=dict(size=11, color=b.TEAL, line=dict(color=b.CARD, width=2.5)), hoverinfo="skip", cliponaxis=False))
    # Its value, right-aligned above the point, so it never runs off the edge on a phone.
    fig.add_annotation(x=labels[-1], y=values[-1], text=b.aed_short(values[-1]), showarrow=False,
                       xanchor="right", yanchor="bottom", xshift=6, yshift=10,
                       font=dict(color=b.INK, size=12, family=b.DASHBOARD_FONT))
    if normal:
        fig.add_hline(y=normal, line=dict(color="#A3A8B0", width=1.2, dash="dash"))
    fig.update_yaxes(range=[0, ticks[-1]], tickvals=ticks, ticktext=[b.aed_short(t) if t else "" for t in ticks])
    # A little extra room on the right, so the label over the last point is never cut off.
    fig.update_xaxes(tickangle=0, nticks=8, range=[-0.15, len(labels) - 0.75])
    fig.update_layout(height=height, hovermode="x")
    return finish(fig)


def bar_chart(names: list, values: list, highlight: int = 3) -> go.Figure:
    """Horizontal bars: light grey, with the top few in teal, value labels at the end."""
    pairs = sorted(zip(names, values), key=lambda p: p[1])  # smallest at the bottom
    names, values = [p[0] for p in pairs], [p[1] for p in pairs]
    colours = [b.TEAL if i >= len(values) - highlight else b.GREY_BAR for i in range(len(values))]
    fig = go.Figure(go.Bar(
        x=values, y=names, orientation="h", marker=dict(color=colours, line=dict(width=0)),
        text=[b.aed_short(v) for v in values], textposition="outside", cliponaxis=False,
        textfont=dict(size=11.5, color=b.MUTED), width=0.62,
        customdata=[b.aed(v) for v in values], hovertemplate="%{y}<br><b>%{customdata}</b><extra></extra>"))
    fig.update_xaxes(visible=False, range=[0, max(values) * 1.5])  # room for the value labels
    fig.update_yaxes(showgrid=False, tickfont=dict(size=12.5, color=b.INK), ticksuffix="  ")
    fig.update_layout(height=34 * len(values) + 30, bargap=0.3)
    return finish(fig)


def sparkline(values: list, colour: str, width: int = 110, height: int = 30) -> str:
    """A tiny line chart as inline SVG (no axes), for table rows."""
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
# HTML pieces (same structure as the email)
# ---------------------------------------------------------------------------

def pill_html(p: dict) -> str:
    return (f'<span class="wx-pill" style="background:{p["background"]};color:{p["colour"]};">'
            f'{esc(p["text"])}</span>')


def kpis_html(cards: list) -> str:
    items = "".join(
        f'<div class="wx-card wx-kpi"><div class="wx-kpi-label">{esc(c["label"])}</div>'
        f'<div class="wx-kpi-value">{esc(c["value"])}</div>{pill_html(c["pill"])}'
        + (f'<div class="wx-kpi-note wx-num">{esc(c["note"])}</div>' if c["note"] else "")
        + '</div>' for c in cards)
    return f'<div class="wx-kpis">{items}</div>'


def insights_html(insights: list) -> str:
    cards = ""
    for i in insights:
        colour = b.INSIGHT_COLOURS[i["kind"]]
        cards += (f'<div class="wx-card wx-insight"><div class="wx-insight-bar" style="background:{colour}"></div>'
                  f'<div class="wx-insight-body">'
                  f'<div class="wx-insight-kind" style="color:{colour}">{b.INSIGHT_LABELS[i["kind"]]}</div>'
                  f'<div class="wx-insight-title">{esc(i["title"])}</div>'
                  f'<div class="wx-insight-detail wx-num">{esc(i["detail"])}</div>'
                  f'<div class="wx-insight-action"><strong>What to do:</strong> {esc(i["action"])}</div>'
                  f'</div></div>')
    return f'<div class="wx-insights">{cards}</div>'


def heading(title: str, subtitle: str = "") -> None:
    st.html(f'<div class="wx-h2">{esc(title)}</div>'
            + (f'<div class="wx-h2-sub">{esc(subtitle)}</div>' if subtitle else '<div style="height:8px"></div>'))


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

# The data source is chosen in "Settings" at the BOTTOM of the page (clients don't need it),
# but it is needed here at the TOP, so we read the remembered value from session_state.
st.session_state.setdefault("data_source", DEFAULT_SOURCE)
try:
    source = resolve_source(st.session_state["data_source"])
    clean, results = load(source, file_version(source))
    load_error = None
except Exception as error:
    load_error = str(error)

if load_error is None:
    summary = get_summary(results)
    business = b.business_name("")

    # --- Header -----------------------------------------------------------------
    st.html(f'<div class="wx-brand">Weeklix</div>'
            f'<div class="wx-title">{esc(business or "Weekly sales report")}</div>'
            f'<div class="wx-sub">{esc(b.week_label(results))}'
            f'{" &middot; Weekly sales report" if business else ""}</div>')

    # --- KPI cards + warning (same as the email) ---------------------------------
    warning = b.warning_text(results)
    st.html(kpis_html(b.kpi_cards(results))
            + (f'<div class="wx-note"><strong>Note</strong>{esc(warning)}</div>' if warning else ""))

    # --- Insight cards (same as the email) ----------------------------------------
    heading("What needs your attention")
    st.html(insights_html(summary["insights"]))

    # --- Sales trend ---------------------------------------------------------------
    labels = list(results["weekly_totals"].keys())
    values = list(results["weekly_totals"].values())
    heading("Sales trend", f"Weekly sales. The dashed line is a normal week "
                           f"(average of the previous 4 weeks: {b.aed(results['average_previous_4_weeks'])}).")
    st.plotly_chart(trend_chart(labels, values, results["average_previous_4_weeks"]),
                    config=CHART_CONFIG, theme=None, width="stretch")

    # --- Products and categories this week -------------------------------------------
    weekly = add_week_column(clean)
    this_week = weekly[weekly["week"] == pd.Timestamp(results["week_start"])]
    products = this_week.groupby("product")["amount"].sum()

    left, right = st.columns(2, gap="medium")
    with left:
        heading("Products this week", "Top 3 in teal")
        st.plotly_chart(bar_chart(list(products.index), list(products.values)),
                        config=CHART_CONFIG, theme=None, width="stretch")
    with right:
        heading("Sales by category", "Top 3 in teal")
        if list(results["category_sales"]) == ["Uncategorized"]:
            st.html(f'<div class="wx-card" style="padding:18px 20px;color:{b.MUTED};font-size:14px;">'
                    f'This sheet has no category column, so there is no category split.</div>')
        else:
            st.plotly_chart(bar_chart(list(results["category_sales"]), list(results["category_sales"].values())),
                            config=CHART_CONFIG, theme=None, width="stretch")

    # --- Growing and falling: table with sparklines -------------------------------------
    moving = ([(p, "up") for p in results["growing_over_last_4_weeks"]]
              + [(p, "down") for p in results["declining_over_last_4_weeks"]])
    if moving:
        heading("Growing and falling", "Last 4 weeks compared with the 4 weeks before. "
                                       "Only changes of 20%+ and AED 1,000+ are shown.")
        product_weeks = (weekly.pivot_table(index="product", columns="week", values="amount",
                                            aggfunc="sum", fill_value=0)
                         .reindex(columns=pd.date_range(weekly["week"].min(),
                                                        pd.Timestamp(results["week_start"]), freq="7D"),
                                  fill_value=0))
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
        st.html(f'<div class="wx-card wx-table-wrap"><table class="wx-table"><thead><tr>'
                f'<th>Product</th><th>Change</th><th class="wx-hide-sm">Last 12 weeks</th>'
                f'<th class="r">Last 4 weeks</th></tr></thead><tbody>{rows}</tbody></table></div>')

    # --- Top customers: ranked table ------------------------------------------------------
    heading("Top customers this week")
    total = results["total_sales"] or 1
    rows = "".join(
        f'<tr><td class="wx-rank">{n}</td><td style="font-weight:500">{esc(c["customer"])}</td>'
        f'<td class="r">{b.aed(c["sales"])}</td><td class="r">{c["orders"]}</td>'
        f'<td class="r muted wx-hide-sm">{c["sales"] / total * 100:.0f}%</td></tr>'
        for n, c in enumerate(results["top_customers"], start=1))
    st.html(f'<div class="wx-card wx-table-wrap"><table class="wx-table"><thead><tr>'
            f'<th></th><th>Customer</th><th class="r">Sales</th><th class="r">Orders</th>'
            f'<th class="r wx-hide-sm">Share of week</th></tr></thead><tbody>{rows}</tbody></table></div>')

    refunds = (f"Refunds this week: {results['refunds_count']} ({b.aed(abs(results['refunds_amount']))}). "
               f"Across all weeks: {results['refunds_all_weeks_count']} "
               f"({b.aed(abs(results['refunds_all_weeks_amount']))}).")
    st.html(f'<div class="wx-h2-sub" style="margin-top:10px">{refunds}</div>')

    # --- Extra detail, tucked away ------------------------------------------------------
    st.html('<div style="height:28px"></div>')
    with st.expander("Look at one product, week by week"):
        names = sorted(clean["product"].unique())
        chosen = st.selectbox("Product", names, label_visibility="collapsed")
        series = product_weeks.loc[chosen] if moving else (
            weekly[weekly["product"] == chosen].groupby("week")["amount"].sum())
        st.plotly_chart(trend_chart([w.strftime("%d %b") for w in series.index], list(series.values), height=260),
                        config=CHART_CONFIG, theme=None, width="stretch")
    with st.expander("See the cleaned sales data"):
        st.dataframe(clean, hide_index=True, width="stretch")
else:
    st.html(f'<div class="wx-brand">Weeklix</div><div class="wx-title">We couldn\'t load the sales data</div>'
            f'<div class="wx-note"><strong>Note</strong>{esc(load_error)}</div>')

# --- Settings (for you, not the client) ----------------------------------------------
with st.expander("Settings"):
    st.text_input("Data source: a CSV / Excel file name in the app folder, or a public Google Sheet link",
                  key="data_source")
