"""
Weeklix - Step 5: Write the week's insights in plain English.

The summary is a list of 3 to 5 "insight cards". Each card is a small dictionary:
    {
      "kind":   "opportunity" | "problem" | "risk",   (green / red / amber bar)
      "title":  "Kawashi Steel Pan 28cm ran out of stock",
      "detail": "No sales in the week of 23 Nov. It normally sells about 312 units ...",
      "action": "Keep at least 470 units in stock ...",
    }

- We send ONLY the numbers from analyze.py to Google Gemini (never the raw sales rows).
- If there is no GEMINI_API_KEY, or the API call fails, or the AI writes a number we
  didn't give it, we quietly use a template-based summary instead.
  The client never sees which one was used; we only log it in the terminal.

Run on its own:
    python summary.py "Weeklix sample sales.csv"
"""
import json
import os
import re
import sys

from dotenv import load_dotenv

load_dotenv()  # reads the .env file in this folder (if there is one)

DEFAULT_MODEL = "gemini-2.5-flash"
MAX_INSIGHTS = 5
KINDS = ("opportunity", "problem", "risk")
NUMBER = r"\d+(?:,\d{3})*(?:\.\d+)?"  # matches 41549, 41,549 or 9.6

PROMPT = """You write a weekly sales report for a busy owner of a small wholesale business in Dubai.

Below are this week's numbers as JSON. Money is in AED. Weeks run Monday to Sunday.

STRICT RULES ABOUT NUMBERS:
- Use ONLY numbers that appear in the JSON. Never invent, estimate or calculate new figures.
- You may round them (e.g. 41549.01 -> "AED 41,549", 9.6 -> "10%").
- Never guess reasons that are not in the data.

WHAT TO WRITE: 3 to 5 insights, most important first. The report already shows total sales,
orders and the comparison with last week at the top, so do NOT write an insight just to repeat them.
Each insight has:
- "kind": "opportunity" (something to grow), "problem" (something going wrong now)
  or "risk" (something that could go wrong again, e.g. a past stock-out).
- "title": a short headline, max 8 words, e.g. "Kawashi Steel Pan 28cm ran out of stock".
- "detail": ONE sentence with the key numbers.
- "action": ONE specific thing to do, starting with a verb. Do not start with "Action:".
- "about": the exact product or customer name from the JSON that the insight is about.

What to cover:
- Stock-outs ("zero_sales_weeks_last_4_weeks" or "possible_stockouts_this_week"): mention the
  "average_weekly_units" and say to keep at least "suggested_minimum_stock_units" units in stock.
- Growing products: name the customers in "offer_to" and say to offer the product to them.
  Follow "offer_to.reason" exactly: only say a customer "hasn't bought it" if the reason says they bought none.
- Falling products: name the customers in "lost_customers" and say to call them and ask why.
  Follow "lost_customers.reason" exactly: only say "stopped buying" if the reason says so.
- The best customer from "top_customers".
Plain, simple English. Short sentences. No jargon, no markdown, no emojis.
Do NOT mention the report's date range.

Reply with ONLY a JSON list, like:
[{{"kind": "risk", "title": "...", "detail": "...", "action": "...", "about": "..."}}]

Numbers:
{numbers}
"""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def aed(value: float) -> str:
    """Format money like 'AED 41,549'."""
    return f"AED {value:,.0f}"


def join_names(names: list) -> str:
    """['A', 'B', 'C'] -> 'A, B and C'."""
    names = list(names)
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def short_date(text: str) -> str:
    """'23 Nov 2026' -> '23 Nov'."""
    return " ".join(text.split()[:2])


def comparison_note(r: dict) -> str:
    """The fair comparison in one or two sentences. Used by the email and dashboard.
    e.g. 'Up 58% on last week, but last week was low because Kawashi Steel Pan 28cm was out
    of stock. Compared with a normal week, sales are up 10%.'"""
    def up_down(pct):
        return f"up {pct:.0f}%" if pct >= 0 else f"down {abs(pct):.0f}%"

    week_pct = r["sales_change_pct"]
    avg_pct = r["change_vs_4_week_average_pct"]
    if week_pct is None or avg_pct is None:
        return ""

    text = f"{up_down(week_pct).capitalize()} on last week"
    if r["last_week_was_unusual"]:
        low_or_high = "low" if r["last_week_vs_its_normal_pct"] < 0 else "high"
        if r["products_out_of_stock_last_week"] and low_or_high == "low":
            products = join_names(r["products_out_of_stock_last_week"])
            verb = "was" if len(r["products_out_of_stock_last_week"]) == 1 else "were"
            text += f", but last week was low because {products} {verb} out of stock"
        else:
            text += f", but last week was unusually {low_or_high}"
    text += f". Compared with a normal week (average of the previous 4), sales are {up_down(avg_pct)}."
    return text


def insight(kind: str, title: str, detail: str, action: str, about: str = "") -> dict:
    """'about' = the exact product or customer name (used to rank actions by value)."""
    return {"kind": kind, "title": title, "detail": detail, "action": action, "about": about}


# ---------------------------------------------------------------------------
# Option A: Gemini
# ---------------------------------------------------------------------------

def gemini_summary(results: dict, api_key: str) -> list:
    """Ask Gemini for the insights. Returns a list of insight dictionaries."""
    from google import genai  # imported here so the template mode works without it
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        contents=PROMPT.format(numbers=json.dumps(results, indent=2)),
        config=types.GenerateContentConfig(response_mime_type="application/json"),  # reply as JSON
    )

    # Check the reply has the shape we expect, and tidy it.
    items = json.loads(response.text or "[]")
    insights = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        kind = str(item.get("kind", "")).strip().lower()
        parts = [str(item.get(k, "")).replace("**", "").strip() for k in ("title", "detail", "action")]
        if kind in KINDS and all(parts):
            parts[2] = re.sub(r"^(action|what to do)\s*:\s*", "", parts[2], flags=re.I)
            insights.append(insight(kind, *parts, about=str(item.get("about", "")).strip()))
    if not insights:
        raise ValueError("Gemini returned no usable insights.")

    insights = insights[:MAX_INSIGHTS]
    texts = [f"{i['title']} {i['detail']} {i['action']}" for i in insights]
    made_up = invented_numbers(texts, results)
    if made_up:
        raise ValueError(f"Gemini used numbers that are not in our data: {made_up}")
    return insights


def all_numbers_in(data) -> list:
    """Collect every number inside the results dictionary (including numbers inside text,
    like '200' in 'Feah Body Spray 200ml' or '23' in '23 Nov 2026')."""
    found = []
    if isinstance(data, bool):
        return found
    if isinstance(data, (int, float)):
        found.append(abs(float(data)))
    elif isinstance(data, str):
        found += [float(n.replace(",", "")) for n in re.findall(NUMBER, data)]
    elif isinstance(data, dict):
        for key, value in data.items():
            found += all_numbers_in(key) + all_numbers_in(value)
    elif isinstance(data, list):
        for value in data:
            found += all_numbers_in(value)
    return found


def invented_numbers(texts: list, results: dict) -> list:
    """Return any number in the texts that does NOT match a number we gave the AI.
    Rounding is fine (41,549 matches 41549.01; 10% matches 9.6). Small counts up to 12
    (like '4 weeks' or '3 customers') are always allowed."""
    known = all_numbers_in(results)
    suspicious = []
    for text in texts:
        for token in re.findall(NUMBER, text):
            number = float(token.replace(",", ""))
            if number <= 12:
                continue
            if not any(abs(number - k) <= max(1, k * 0.01) for k in known):
                suspicious.append(token)
    return suspicious


# ---------------------------------------------------------------------------
# Option B: simple template (no AI)
# ---------------------------------------------------------------------------

def template_summary(r: dict) -> list:
    """Build the insight cards with plain Python rules. Returns a list of dictionaries."""
    insights = []

    # 1. Stock-outs, with a suggested minimum stock level.
    #    Out of stock THIS week = a problem now. A past stock-out = a risk it happens again.
    if r["possible_stockouts_this_week"]:
        p = r["possible_stockouts_this_week"][0]
        insights.append(insight(
            "problem", f"{p['product']} sold nothing this week",
            f"It normally sells about {p['average_weekly_units']} units "
            f"({aed(p['usual_weekly_sales'])}) a week, so it may be out of stock.",
            f"Check stock today, and keep at least {p['suggested_minimum_stock_units']} units from now on.",
            p["product"]))
    elif r["zero_sales_weeks_last_4_weeks"]:
        p = r["zero_sales_weeks_last_4_weeks"][0]
        # Not in this week's stock-out list = it is selling again this week.
        back = "" if any(x["product"] == p["product"] for x in r["possible_stockouts_this_week"])             else " and is selling again this week"
        insights.append(insight(
            "risk", f"{p['product']} ran out of stock",
            f"It ran out in the week of {short_date(p['week_with_no_sales'])}{back}. It normally sells "
            f"about {p['average_weekly_units']} units a week.",  # its AED value is shown as "worth about"
            f"Keep at least {p['suggested_minimum_stock_units']} units in stock and reorder "
            f"as soon as you drop below that.", p["product"]))

    # 2. Growing product: who to offer it to.
    if r["growing_over_last_4_weeks"]:
        p = max(r["growing_over_last_4_weeks"], key=lambda x: x["last_4_weeks"])  # most money at stake
        detail = f"{aed(p['last_4_weeks'])} in the last 4 weeks, up {p['change_pct']:.0f}% on the 4 weeks before."
        names = [c["customer"] for c in p["offer_to"]["customers"]]
        if names and p["offer_to"]["reason"].startswith("bought none"):
            verb = "hasn't" if len(names) == 1 else "haven't"
            detail += f" {join_names(names)} {verb} bought it in the last 4 weeks."
            action = "Offer it to them on your next call."
        elif names:
            spent = [c["spent_last_4_weeks"] for c in p["offer_to"]["customers"]]
            detail += (f" {join_names(names)} spent the least on it in those 4 weeks "
                       f"({aed(min(spent))} to {aed(max(spent))} each).")
            action = "Offer it to them on your next call."
        else:
            action = "Order extra stock so you don't run out."
        insights.append(insight("opportunity", f"{p['product']} is growing", detail, action, p["product"]))

    # 3. Falling product: who stopped (or cut back) buying it.
    if r["declining_over_last_4_weeks"]:
        p = r["declining_over_last_4_weeks"][0]
        detail = (f"Down {abs(p['change_pct']):.0f}% in the last 4 weeks "
                  f"({aed(p['previous_4_weeks'])} to {aed(p['last_4_weeks'])}).")
        lost = p["lost_customers"]["customers"]
        if lost and p["lost_customers"]["reason"].startswith("stopped"):
            detail += (f" {join_names([c['customer'] for c in lost])} used to buy it "
                       f"but bought none in the last 4 weeks.")
        elif lost:
            first = lost[0]
            detail += (f" {first['customer']} cut back the most ({aed(first['spent_previous_4_weeks'])} "
                       f"to {aed(first['spent_last_4_weeks'])})")
            others = [c["customer"] for c in lost[1:]]
            detail += f", then {join_names(others)}." if others else "."
        who = "them" if lost else "your buyers"
        insights.append(insight("problem", f"{p['product']} sales dropped sharply", detail,
                                f"Call {who} and ask why: price, quality, or a competitor?", p["product"]))

    # 4. Best customer.
    if r["top_customers"]:
        c = r["top_customers"][0]
        insights.append(insight("opportunity", f"{c['customer']} was your best customer",
                                f"{aed(c['sales'])} from {c['orders']} orders this week.",
                                "Thank them, and offer a deal on a bigger next order.", c["customer"]))

    # If it was a quiet week with little to say, at least report the headline numbers.
    if len(insights) < 3:
        pct = r["change_vs_4_week_average_pct"]
        kind = "opportunity" if (pct or 0) >= 0 else "problem"
        trend = "above" if (pct or 0) >= 0 else "below"
        insights.insert(0, insight(
            kind, f"Sales were {trend} a normal week",
            f"{aed(r['total_sales'])} from {r['orders']} orders"
            + (f", {abs(pct):.0f}% {trend} the average of the previous 4 weeks." if pct is not None else "."),
            "Look at what sold best this week and stock up on it for next week."))

    return insights[:MAX_INSIGHTS]


# ---------------------------------------------------------------------------
# The function other files use
# ---------------------------------------------------------------------------

def make_summary(results: dict) -> dict:
    """Return {"insights": [...], "source": "..."}.

    Uses Gemini if a key is set; otherwise (or if Gemini fails) the template.
    'source' is for the terminal log only. Never show it to the client."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
    if not api_key:
        reason = "no GEMINI_API_KEY found (.env file or Streamlit secrets)"
    else:
        try:
            insights = gemini_summary(results, api_key)
            print(f"[summary] Source: Gemini AI (model: {model})")
            return {"insights": insights, "source": "Gemini AI"}
        except Exception as error:  # e.g. no internet, wrong key, wrong model, made-up numbers
            reason = f"Gemini call failed: {' '.join(str(error).split())[:200]}"

    print(f"[summary] Source: template fallback. Reason: {reason}")
    return {"insights": template_summary(results), "source": f"template fallback ({reason})"}


def as_text(summary: dict) -> str:
    """The insights as plain text (for the terminal and the plain-text email)."""
    lines = []
    for i in summary["insights"]:
        lines.append(f"[{i['kind'].upper()}] {i['title']}\n  {i['detail']}\n  What to do: {i['action']}")
    return "\n\n".join(lines)


if __name__ == "__main__":
    from analyze import analyze
    from clean_data import clean_data
    from read_data import read_data

    source = sys.argv[1] if len(sys.argv) > 1 else "Weeklix sample sales.csv"
    summary = make_summary(analyze(clean_data(read_data(source), verbose=False)))
    print()
    print(as_text(summary))
