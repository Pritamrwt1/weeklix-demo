"""
Weeklix: turn the week's numbers and insights into a personal briefing.

Shared by the email and the dashboard:
  - verdict(): a status badge ("Good week" / "Watch out" / "Tough week"), a one-sentence
    verdict, and the email subject line.
  - action_plan(): the insights ranked by estimated AED value ("3 things to do this week"),
    plus a short "Good news" line.

Every number here comes from analyze.py. Nothing is invented: the "worth about" values
are simple, explainable estimates:
  - Stock-out:        what the product normally sells in a week (lost each week it's missing)
  - Falling product:  how much less it sells per week than in the 4 weeks before
  - Growing product:  how much more it sells per week than in the 4 weeks before
"""
import re

from brand import aed

ACTIONS_SHOWN = 3
NUMBER_WORDS = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}

# Status rules (sales vs a normal week, and how many problems were found)
TOUGH_WEEK_PCT = -10   # sales 10%+ below normal = tough week


def short_name(product: str) -> str:
    """'Kawashi Steel Pan 28cm' -> 'Kawashi Steel Pan' (drops sizes like 28cm, 200ml, 50pk)."""
    words = product.split()
    while len(words) > 1 and re.search(r"\d", words[-1]):
        words.pop()
    return " ".join(words)


def round_to_hundred(value: float) -> int:
    return int(round(value / 100.0) * 100)


# ---------------------------------------------------------------------------
# What each insight is about, and what acting on it is worth
# ---------------------------------------------------------------------------

def _subject(item: dict, r: dict) -> str:
    """The product or customer an insight is about. The template (and usually Gemini) says so in
    'about'; if that is missing or not a name we know, look for a known name in the text.
    Products are searched before customers, because an insight about a product often also
    mentions customers (e.g. 'Durasonic Earphones ... Dar Es Salaam Wholesale ...')."""
    products = [p["product"] for p in r["possible_stockouts_this_week"] + r["zero_sales_weeks_last_4_weeks"]
                + r["growing_over_last_4_weeks"] + r["declining_over_last_4_weeks"]]
    customers = [c["customer"] for c in r["top_customers"]]
    if item.get("about") in products + customers:
        return item["about"]
    for text in (item["title"], f"{item['title']} {item['detail']}"):  # the title first: it names the subject
        for names in (products, customers):
            for name in sorted(names, key=len, reverse=True):  # longest first: most specific match
                if name in text:
                    return name
    return ""


def value_of(item: dict, r: dict) -> dict:
    """Describe one insight as an action: heading, short verb (for the verdict) and its value."""
    about = _subject(item, r)
    stock = {p["product"]: p for p in r["possible_stockouts_this_week"] + r["zero_sales_weeks_last_4_weeks"]}
    falling = {p["product"]: p for p in r["declining_over_last_4_weeks"]}
    growing = {p["product"]: p for p in r["growing_over_last_4_weeks"]}
    top_customer = r["top_customers"][0]["customer"] if r["top_customers"] else None

    if about in stock and item["kind"] in ("risk", "problem"):
        return {"topic": "stock", "about": about, "heading": f"Restock {about}",
                "verb": f"restock {short_name(about)}",
                "worth": round_to_hundred(stock[about]["usual_weekly_sales"]), "worth_label": "a week in lost sales"}
    if about in falling:
        p = falling[about]
        return {"topic": "falling", "about": about, "heading": f"Sales of {about} are falling: find out why",
                "verb": f"find out why {short_name(about)} is falling",
                "worth": round_to_hundred((p["previous_4_weeks"] - p["last_4_weeks"]) / 4),
                "worth_label": "a week in lost sales"}
    if about in growing:
        p = growing[about]
        return {"topic": "growing", "about": about, "heading": f"Sell more {about}",
                "verb": f"sell more {short_name(about)}",
                "worth": round_to_hundred((p["last_4_weeks"] - p["previous_4_weeks"]) / 4),
                "worth_label": "a week in extra sales"}
    if about and about == top_customer:
        return {"topic": "customer", "about": about, "heading": item["title"], "verb": "", "worth": None,
                "worth_label": ""}
    return {"topic": "other", "about": about, "heading": item["title"],
            "verb": item["title"][:1].lower() + item["title"][1:], "worth": None, "worth_label": ""}


def action_plan(results: dict, summary: dict) -> dict:
    """Rank the insights by estimated value. Returns {"actions": [...], "good_news": str or None}.
    Each action = the insight + heading, verb, worth, worth_label."""
    actions = []
    for item in summary["insights"]:
        info = value_of(item, results)
        if info["topic"] == "customer":
            continue  # the best customer becomes the "Good news" line, not a to-do
        actions.append({**item, **info})
    actions.sort(key=lambda a: a["worth"] or 0, reverse=True)

    good_news = None
    if results["top_customers"]:
        c = results["top_customers"][0]
        good_news = (f"{c['customer']} was your best customer this week: {aed(c['sales'])} from "
                     f"{c['orders']} orders. Worth a thank-you call.")
    return {"actions": actions[:ACTIONS_SHOWN], "good_news": good_news}


def plan_line(plan: dict) -> str:
    """'Two to fix, one to grab. Ranked by what each is worth to you.' (matches the verdict's count)."""
    fix = sum(1 for a in plan["actions"] if a["kind"] in ("problem", "risk"))
    grab = len(plan["actions"]) - fix
    words = {0: "nothing", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
    parts = ([f"{words.get(fix, fix)} to fix"] if fix else []) + ([f"{words.get(grab, grab)} to grab"] if grab else [])
    if not parts:
        return ""
    text = ", ".join(parts)
    return f"{text[0].upper()}{text[1:]}. Ranked by what each is worth to you."


def last_week_context(results: dict):
    """Why last week is not a fair comparison: 'a stock-out week', 'an unusual week', or None."""
    if not results["last_week_was_unusual"]:
        return None
    if results["products_out_of_stock_last_week"] and (results["last_week_vs_its_normal_pct"] or 0) < 0:
        return "a stock-out week"
    return "an unusual week"


def briefing_date(results: dict) -> str:
    """The Monday after the week: '06 Dec 2026' -> 'Monday 7 December 2026'."""
    from datetime import datetime, timedelta
    day = datetime.strptime(results["week_end"], "%d %b %Y") + timedelta(days=1)
    return f"{day:%A} {day.day} {day:%B %Y}"


def actions_heading(count: int) -> str:
    if count == 0:
        return "Nothing urgent this week"
    words = {1: "One thing", 2: "Two things", 3: "Three things", 4: "Four things", 5: "Five things"}
    return f"{words.get(count, f'{count} things')} to do this week"


# ---------------------------------------------------------------------------
# The verdict
# ---------------------------------------------------------------------------

def verdict(results: dict, plan: dict) -> dict:
    """Returns {"status", "label", "sentence", "subject"}.

    status:  "good"  = sales at or above normal, and at most 1 problem
             "watch" = everything in between
             "tough" = sales 10%+ below normal, or below normal with 2+ problems
    """
    pct = results["change_vs_4_week_average_pct"]
    problems = sum(1 for a in plan["actions"] if a["kind"] == "problem")
    to_fix = [a for a in plan["actions"] if a["kind"] in ("problem", "risk")]

    if pct is not None and (pct <= TOUGH_WEEK_PCT or (pct < 0 and problems >= 2)):
        status, label, opening = "tough", "Tough week", "A tough week."
    elif pct is not None and pct >= 0 and problems <= 1:
        status, label, opening = "good", "Good week", "A good week."
    else:
        status, label, opening = "watch", "Watch out", "A mixed week."

    if pct is None:
        sales = f"Sales were {aed(results['total_sales'])}."
        sales_short = f"sales {aed(results['total_sales'])}"
    elif round(pct) == 0:
        sales, sales_short = "Sales are in line with a normal week.", "sales normal"
    else:
        direction = "above" if pct > 0 else "below"
        sales = f"Sales are {abs(pct):.0f}% {direction} normal."
        sales_short = f"sales {'up' if pct > 0 else 'down'} {abs(pct):.0f}%"

    if not to_fix:
        todo, todo_short = "Nothing needs fixing.", "Nothing to fix."
    elif len(to_fix) == 1:
        todo, todo_short = f"One thing needs action: {to_fix[0]['verb']}.", "1 thing to fix."
    else:
        todo = f"{NUMBER_WORDS.get(len(to_fix), len(to_fix))} things need action, top priority: {to_fix[0]['verb']}."
        todo_short = f"{len(to_fix)} things to fix."

    return {"status": status, "label": label,
            "sentence": f"{opening} {sales} {todo}",
            "subject": f"{label}: {sales_short}. {todo_short}"}


def stock_out_dip(results: dict):
    """The past week where a product sold nothing, for labelling the trend chart.
    Returns ('23 Nov', 'Kawashi out of stock') or None."""
    if not results["zero_sales_weeks_last_4_weeks"]:
        return None
    p = results["zero_sales_weeks_last_4_weeks"][0]
    week = " ".join(p["week_with_no_sales"].split()[:2])
    return week, f"{p['product'].split()[0]} out of stock"
