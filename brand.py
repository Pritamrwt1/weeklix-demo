"""
Weeklix brand: clean, modern product UI (think Stripe receipts and a Power BI report).

The email (send_email.py) and the dashboard (dashboard.py) both import from here, so they
always look like one product. Change a colour here and it changes everywhere.

Rules:
- White cards on a light grey canvas. Teal is the brand colour (buttons, the current week).
- Green, red and amber are used ONLY to mean something (up / opportunity, down / problem,
  warning / risk). Never as decoration.
- Every text colour below has at least 4.5:1 contrast on white (WCAG AA).
"""
import os

# --- Colours -----------------------------------------------------------------
EMAIL_CANVAS = "#F2F2EF"  # the grey around the email card
CANVAS = "#F3F2F1"        # the dashboard canvas (Power BI grey)
CARD = "#FFFFFF"          # tiles and the email card
BACKGROUND = CARD         # kept for older code: the surface charts sit on
SUBTLE = "#F7F7F5"        # table headers, hover rows, KPI tiles in the email
BORDER = "#E6E4E0"        # hairlines between rows, tile borders
RULE = BORDER
NAVY = "#1C2430"          # headings, big numbers, body text              (15.4:1)
INK = NAVY
MUTED = "#5B6573"         # secondary text                                (5.9:1)
FAINT = "#6B7480"         # small labels, axis text                       (4.8:1)
TEAL = "#0F5E5A"          # brand: buttons, the current week in charts    (7.6:1)
TEAL_LIGHT = "#E3EFEE"    # teal tint: number circles, selected states
GREY_BAR = "#C9CFD6"      # neutral bars in charts
GRIDLINE = "#EDEBE8"      # the faintest chart rules

UP = "#1E7B46"            # green  = up / opportunity                    (5.4:1)
DOWN = "#C23B32"          # red    = down / problem                      (4.9:1)
WARN = "#D9962B"          # amber  = warning / risk (marks and fills only)
UP_BG = "#E6F3EB"         # pill / strip backgrounds
DOWN_BG = "#FBE9E7"
WARN_BG = "#FBF1DF"

# Text versions of the meaning colours (amber is too light for text).
UP_TEXT = UP
WARN_TEXT = "#8A5A0E"     #                                               (5.6:1)

# Categories in the donut, in this fixed order (biggest first), then "Other" in grey.
CATEGORY_COLOURS = ["#009B86", "#257DE0", "#F47230", "#6A4CE2", "#E05A95"]  # checked for colour-blind safety
OTHER_COLOUR = "#D5D9DE"


def text_colour(colour: str) -> str:
    """The readable text version of a meaning colour."""
    return {UP: UP_TEXT, WARN: WARN_TEXT}.get(colour, colour)


# What each action type means.
INSIGHT_COLOURS = {"opportunity": UP, "problem": DOWN, "risk": WARN}
INSIGHT_LABELS = {"opportunity": "Opportunity", "problem": "Problem", "risk": "Risk"}

# The status label beside the verdict.
STATUS_COLOURS = {"good": UP, "watch": WARN, "tough": DOWN}
STATUS_BACKGROUNDS = {"good": UP_BG, "watch": WARN_BG, "tough": DOWN_BG}

# Fonts. The dashboard self-hosts Inter (static/fonts). Email apps can't load web fonts,
# so the email uses system fonts: Georgia for the verdict, the platform sans for the rest.
DASHBOARD_FONT = "Inter, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
DASHBOARD_SERIF = DASHBOARD_FONT
EMAIL_FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
EMAIL_SERIF = "Georgia, 'Times New Roman', serif"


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


# --- Changes ---------------------------------------------------------------------

def signed_pct(pct) -> str:
    """9.6 -> '+10%', -30.2 -> '−30%', 0 -> '0%'."""
    return f"{'+' if pct > 0 else '−' if pct < 0 else ''}{abs(pct):.0f}%"


def change_colours(pct):
    """(text colour, background) for a change pill. Grey when there is no change to show."""
    if pct is None or round(pct) == 0:
        return MUTED, SUBTLE
    return (UP, UP_BG) if pct > 0 else (DOWN, DOWN_BG)


def last_weeks(results: dict, count: int = 12) -> list:
    """The last few weekly sales totals, oldest first (for the small hero sparkline)."""
    return list(results["weekly_totals"].values())[-count:]


def warning_text(results: dict):
    """The amber note shown when last week was unusual (or None if it wasn't)."""
    if not results["last_week_was_unusual"]:
        return None
    from summary import comparison_note  # imported here to avoid a circular import
    return comparison_note(results)
