"""
Weeklix - Step 6: The full dashboard (Streamlit).

Run it with:
    python -m streamlit run dashboard.py

It opens in your browser at http://localhost:8501

Settings (API key, data source) come from:
  - the .env file when running on your computer, or
  - Streamlit "secrets" when deployed on Streamlit Community Cloud.
"""
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from analyze import add_week_column, analyze
from clean_data import clean_data
from read_data import read_data
from summary import comparison_note, make_summary

st.set_page_config(page_title="Weeklix weekly report", page_icon="📊", layout="wide")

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

BLUE = "#257de0"  # one colour for every chart: each chart shows one thing
DEFAULT_SOURCE = os.getenv("DATA_SOURCE", "Weeklix sample sales.csv")


# ---------------------------------------------------------------------------
# Load and process the data.
# Cached so it doesn't redo the work on every click. The cache refreshes when:
#   - the local file is saved again (its "last modified" time changes), or
#   - 10 minutes have passed (needed for Google Sheets, which we can't watch).
# ---------------------------------------------------------------------------

def resolve_source(text: str) -> str:
    """Check the data source typed in the sidebar, and return it in a form we can read.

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


def aed(value: float) -> str:
    return f"AED {value:,.0f}"


def bar_chart(data: pd.DataFrame, label: str, value: str, height: int = 260):
    """A simple horizontal bar chart, sorted from biggest to smallest, with hover tooltips."""
    return (
        alt.Chart(data)
        .mark_bar(color=BLUE, cornerRadiusEnd=4, height={"band": 0.7})
        .encode(
            x=alt.X(f"{value}:Q", title="Sales (AED)", axis=alt.Axis(format=",.0f", grid=False)),
            y=alt.Y(f"{label}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=250)),
            tooltip=[alt.Tooltip(f"{label}:N"), alt.Tooltip(f"{value}:Q", format=",.0f", title="Sales (AED)")],
        )
        .properties(height=height)
    )


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

typed = st.sidebar.text_input("Data source (file name or Google Sheet link)", DEFAULT_SOURCE)
try:
    source = resolve_source(typed)
    clean, results = load(source, file_version(source))
except Exception as error:
    st.error(f"Could not read the data: {error}")
    st.stop()

st.title("📊 Weekly sales report")
st.caption(f"Week of {results['week_start']} to {results['week_end']}  •  compared with the week of "
           f"{results['previous_week_start']}")

# --- 1. The summary, at the top ----------------------------------------------
summary = get_summary(results)
with st.container(border=True):
    st.subheader("This week in 30 seconds")
    for bullet in summary["bullets"]:
        st.markdown("- " + bullet.replace("Action:", "**Action:**"))

# --- 2. Headline numbers -------------------------------------------------------
col1, col2, col3 = st.columns(3)
pct = results["sales_change_pct"]
avg_pct = results["change_vs_4_week_average_pct"]
col1.metric("Total sales", aed(results["total_sales"]),
            f"{pct:+.0f}% vs last week" if pct is not None else None)
col2.metric("vs a normal week", f"{avg_pct:+.0f}%" if avg_pct is not None else "-",
            help=f"Compared with the average of the previous 4 weeks "
                 f"({aed(results['average_previous_4_weeks'])} a week).")
col3.metric("Orders", results["orders"],
            f"{results['orders'] - results['previous_week_orders']:+d} vs last week")
st.caption(f"Normal week (average of the previous 4): {aed(results['average_previous_4_weeks'])}  •  "
           f"Average order: {aed(results['average_order_value'])}  •  "
           f"Refunds this week: {results['refunds_count']} ({aed(abs(results['refunds_amount']))}), "
           f"{results['refunds_all_weeks_count']} across all weeks "
           f"({aed(abs(results['refunds_all_weeks_amount']))})")

# If last week was unusual, explain it, so "+58% vs last week" isn't misread.
if results["last_week_was_unusual"]:
    st.warning(comparison_note(results), icon="⚠️")

# --- 3. Weekly sales trend -------------------------------------------------------
st.subheader("Weekly sales trend")
st.caption(f"Dashed line = a normal week ({aed(results['average_previous_4_weeks'])}, "
           f"the average of the 4 weeks before this one)")
trend =pd.DataFrame({"Week of": list(results["weekly_totals"].keys()),
                      "Sales": list(results["weekly_totals"].values())})
trend_chart = (
    alt.Chart(trend)
    .mark_line(color=BLUE, strokeWidth=2, point=alt.OverlayMarkDef(color=BLUE, size=60))
    .encode(
        x=alt.X("Week of:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Sales:Q", title="Sales (AED)", axis=alt.Axis(format=",.0f"),
                scale=alt.Scale(zero=True)),
        tooltip=["Week of", alt.Tooltip("Sales:Q", format=",.0f", title="Sales (AED)")],
    )
    .properties(height=280)
)
# A dashed grey line = a "normal week" (average of the 4 weeks before this one).
normal = pd.DataFrame({"y": [results["average_previous_4_weeks"]]})
normal_line = alt.Chart(normal).mark_rule(color="#999999", strokeDash=[4, 4]).encode(y="y:Q")
st.altair_chart(trend_chart + normal_line, width="stretch")

# --- 4. Products and categories this week --------------------------------------
this_week = add_week_column(clean)
this_week = this_week[this_week["week"] == pd.Timestamp(results["week_start"])]

left, right = st.columns(2)
with left:
    st.subheader("Products this week")
    products = this_week.groupby("product", as_index=False)["amount"].sum()
    st.altair_chart(bar_chart(products, "product", "amount", height=360), width="stretch")
with right:
    st.subheader("Sales by category")
    if list(results["category_sales"]) == ["Uncategorized"]:
        st.info("This sheet has no category column, so there is no category split.")
    else:
        categories = pd.DataFrame({"category": list(results["category_sales"].keys()),
                                   "amount": list(results["category_sales"].values())})
        st.altair_chart(bar_chart(categories, "category", "amount", height=360), width="stretch")

# --- 5. Watch list: trends and possible stock-outs -----------------------------
st.subheader("Watch list")
w1, w2, w3 = st.columns(3)
with w1:
    st.markdown("**📈 Growing (last 4 weeks vs 4 before)**")
    for p in results["growing_over_last_4_weeks"]:
        st.markdown(f"{p['product']}: **+{p['change_pct']:.0f}%**")
        names = ", ".join(c["customer"] for c in p["offer_to"]["customers"])
        if names:
            st.caption(f"Offer to: {names} ({p['offer_to']['reason']})")
with w2:
    st.markdown("**📉 Falling (last 4 weeks vs 4 before)**")
    for p in results["declining_over_last_4_weeks"]:
        st.markdown(f"{p['product']}: **{p['change_pct']:.0f}%**")
        names = ", ".join(c["customer"] for c in p["lost_customers"]["customers"])
        if names:
            st.caption(f"Call: {names} ({p['lost_customers']['reason']})")
with w3:
    st.markdown("**⚠️ Weeks with zero sales (possible stock-out)**")
    for p in results["possible_stockouts_this_week"]:
        st.markdown(f"{p['product']}: **no sales this week**")
        st.caption(f"Keep at least {p['suggested_minimum_stock_units']} units "
                   f"(sells ~{p['average_weekly_units']} a week)")
    for p in results["zero_sales_weeks_last_4_weeks"]:
        st.markdown(f"{p['product']}: no sales in week of **{p['week_with_no_sales']}**")
        st.caption(f"Keep at least {p['suggested_minimum_stock_units']} units "
                   f"(sells ~{p['average_weekly_units']} a week)")
    if not (results["possible_stockouts_this_week"] or results["zero_sales_weeks_last_4_weeks"]):
        st.markdown("None 🎉")

# --- 6. One product over time ---------------------------------------------------
st.subheader("One product, week by week")
all_weeks = add_week_column(clean)
watch = (results["declining_over_last_4_weeks"] + results["growing_over_last_4_weeks"])
products_list = sorted(clean["product"].unique())
default = products_list.index(watch[0]["product"]) if watch else 0
chosen = st.selectbox("Product", products_list, index=default)
weekly = (all_weeks[all_weeks["product"] == chosen].groupby("week")["amount"].sum()
          .reindex(pd.date_range(all_weeks["week"].min(), pd.Timestamp(results["week_start"]), freq="7D"),
                   fill_value=0)
          .rename_axis("week").reset_index())
weekly["Week of"] = weekly["week"].dt.strftime("%d %b")
product_chart = (
    alt.Chart(weekly)
    .mark_bar(color=BLUE, cornerRadiusEnd=4)
    .encode(
        x=alt.X("Week of:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("amount:Q", title="Sales (AED)", axis=alt.Axis(format=",.0f")),
        tooltip=["Week of", alt.Tooltip("amount:Q", format=",.0f", title="Sales (AED)")],
    )
    .properties(height=260)
)
st.altair_chart(product_chart, width="stretch")

# --- 7. Top customers ----------------------------------------------------------
st.subheader("Top customers this week")
customers = pd.DataFrame(results["top_customers"])
c1, c2 = st.columns([3, 2])
with c1:
    st.altair_chart(bar_chart(customers, "customer", "sales"), width="stretch")
with c2:
    table = pd.DataFrame({
        "Customer": customers["customer"],
        "Sales (AED)": customers["sales"].map(lambda v: f"{v:,.0f}"),
        "Orders": customers["orders"],
    })
    st.dataframe(table, hide_index=True, width="stretch")

# --- 8. The clean data (for checking) -------------------------------------------
with st.expander("See the cleaned sales data"):
    st.dataframe(clean, hide_index=True, width="stretch")
