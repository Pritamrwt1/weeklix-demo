"""
Weeklix brand: colours, number formats and shared building blocks.

The email (send_email.py) and the dashboard (dashboard.py) both import from here,
so they always look and read like one product. Change a colour here and it changes
everywhere.

Rule: green, red and amber are used ONLY to mean something
(up, down, warning). Never as decoration.
"""
import os

# --- Colours -----------------------------------------------------------------
BACKGROUND = "#FAF9F6"   # warm off-white page
CARD = "#FFFFFF"         # cards
BORDER = "#E8E6E1"       # 1px card borders and dividers
INK = "#1C2430"          # headings and main numbers
MUTED = "#5B6472"        # secondary text
FAINT = "#8A919C"        # tiny labels, axis text
TEAL = "#0F5E5A"         # the ONE brand accent: logo, links, button, main chart line
TEAL_SOFT = "#E7F0EF"    # very light teal (soft fills)
GREY_BAR = "#D9D6CF"     # neutral bars in charts

UP = "#1E7F4F"           # green = going up / opportunity
DOWN = "#B3261E"         # red = going down / problem
WARN = "#B7791F"         # amber = warning / risk

# Light backgrounds for the small "pills" (same meaning, softer colour).
PILL_BACKGROUND = {UP: "#E8F3EC", DOWN: "#F9E9E7", WARN: "#FBF3E3", MUTED: "#F0EFEB"}

# What each insight type means, and its colour bar.
INSIGHT_COLOURS = {"opportunity": UP, "problem": DOWN, "risk": WARN}
INSIGHT_LABELS = {"opportunity": "Opportunity", "problem": "Problem", "risk": "Risk"}

# Fonts: Inter on the dashboard; email apps can't load web fonts, so email uses Arial.
DASHBOARD_FONT = "Inter, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif"
EMAIL_FONT = "Arial, Helvetica, sans-serif"


def business_name(default: str = "your business") -> str:
    """The client's business name, from .env / Streamlit secrets (BUSINESS_NAME)."""
    return os.getenv("BUSINESS_NAME", "").strip() or default


# --- Number and date formats ---------------------------------------------------

def aed(value: float) -> str:
    """41549.01 -> 'AED 41,549'."""
    return f"AED {value:,.0f}"


def aed_short(value: float) -> str:
    """41549 -> 'AED 41.5K',  950 -> 'AED 950',  1250000 -> 'AED 1.25M'. For charts."""
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        return f"{sign}AED {value / 1_000_000:.2f}M".replace(".00M", "M")
    if value >= 1_000:
        text = f"{value / 1_000:.1f}".rstrip("0").rstrip(".")
        return f"{sign}AED {text}K"
    return f"{sign}AED {value:,.0f}"


def week_label(results: dict) -> str:
    """'30 Nov 2026' + '06 Dec 2026' -> 'Week of 30 Nov – 6 Dec'."""
    def short(text):  # '06 Dec 2026' -> '6 Dec'
        day, month, _year = text.split()
        return f"{int(day)} {month}"
    return f"Week of {short(results['week_start'])} – {short(results['week_end'])}"


# --- Change "pills" --------------------------------------------------------------

def pill(change, suffix: str, is_percent: bool = True) -> dict:
    """Describe a small coloured change label, e.g. ('▲ 10% vs normal week', green).
    Returns {"text": ..., "colour": ..., "background": ...}."""
    if change is None:
        return {"text": f"– {suffix}", "colour": MUTED, "background": PILL_BACKGROUND[MUTED]}
    number = f"{abs(change):.0f}%" if is_percent else f"{abs(change):,.0f}"
    if round(change) > 0:
        arrow, colour = "▲", UP
    elif round(change) < 0:
        arrow, colour = "▼", DOWN
    else:
        arrow, colour, number = "", MUTED, "no change"
    text = f"{arrow} {number} {suffix}".strip()
    return {"text": text, "colour": colour, "background": PILL_BACKGROUND[colour]}


def kpi_cards(results: dict) -> list:
    """The 3 headline cards, shared by the email and the dashboard.
    Each card: label, value, pill (the change), and an optional small note."""
    avg_now = results["average_order_value"]
    avg_before = results.get("previous_average_order_value")
    avg_change = ((avg_now - avg_before) / avg_before * 100) if avg_before else None

    # Every card gets a small "Last week: ..." note, so the cards line up.
    return [
        {"label": "Sales this week", "value": aed(results["total_sales"]),
         "pill": pill(results["change_vs_4_week_average_pct"], "vs normal week"),
         "note": f"Last week: {aed(results['previous_week_sales'])}"},
        {"label": "Orders", "value": f"{results['orders']:,}",
         "pill": pill(results["orders"] - results["previous_week_orders"], "vs last week", is_percent=False),
         "note": f"Last week: {results['previous_week_orders']:,}"},
        {"label": "Average order", "value": aed(avg_now),
         "pill": pill(avg_change, "vs last week"),
         "note": f"Last week: {aed(avg_before)}" if avg_before else ""},
    ]


def warning_text(results: dict):
    """The amber note shown when last week was unusual (or None if it wasn't)."""
    if not results["last_week_was_unusual"]:
        return None
    from summary import comparison_note  # imported here to avoid a circular import
    return comparison_note(results)
