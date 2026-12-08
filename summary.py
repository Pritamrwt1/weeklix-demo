"""
Weeklix - Step 5: Write a short plain-English summary of the week.

- We send ONLY the numbers from analyze.py to Google Gemini (never the raw sales rows).
- If there is no GEMINI_API_KEY in the .env file, or the API call fails, or the AI
  writes a number we didn't give it, we quietly use a template-based summary instead.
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
MAX_BULLETS = 5
NUMBER = r"\d+(?:,\d{3})*(?:\.\d+)?"  # matches 41549, 41,549 or 9.6

PROMPT = """You write a weekly sales report for a busy owner of a small wholesale business in Dubai.

Below are this week's numbers as JSON. Money is in AED. Weeks run Monday to Sunday.

STRICT RULES ABOUT NUMBERS:
- Use ONLY numbers that appear in the JSON. Never invent, estimate or calculate new figures.
- You may round them (e.g. 41549.01 -> "AED 41,549", 9.6 -> "10%").
- Never guess reasons that are not in the data.

WHAT TO WRITE: 3 to 5 bullet points, most important first.
- Plain, simple English. Short sentences. No jargon.
- Each bullet = what happened (with its key number) + ONE specific action, written as "Action: ...".
- Do NOT mention the report's date range (it is already in the email header).
- First bullet: ONE short sentence with total sales, orders, "change_vs_4_week_average_pct"
  (vs a normal week) and "sales_change_pct" (vs last week), then the action. Do NOT explain why
  last week was unusual: the report already shows that in a separate box above the bullets.
- Stock-outs ("zero_sales_weeks_last_4_weeks" or "possible_stockouts_this_week"): give the
  "average_weekly_units" and tell them to keep at least "suggested_minimum_stock_units" units in stock.
- Growing products: name the customers in "offer_to" and tell the owner to offer the product to them.
  Follow "offer_to.reason" exactly: only say a customer "hasn't bought it" if the reason says they bought none.
- Falling products: name the customers in "lost_customers" and tell the owner to call them and ask why.
  Follow "lost_customers.reason" exactly: only say "stopped buying" if the reason says so.
- Output ONLY the bullets, each line starting with "- ". No title, no intro, no bold, no markdown.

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
    """The fair comparison in one or two sentences. Used by the summary, email and dashboard.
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


# ---------------------------------------------------------------------------
# Option A: Gemini
# ---------------------------------------------------------------------------

def gemini_summary(results: dict, api_key: str) -> list:
    """Ask Gemini for the bullet points. Returns a list of strings."""
    from google import genai  # imported here so the template mode works without it

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        contents=PROMPT.format(numbers=json.dumps(results, indent=2)),
    )

    # Keep only the bullet lines, without the leading "- " / "* " / "•".
    bullets = []
    for line in (response.text or "").splitlines():
        line = line.strip()
        if line[:1] in ("-", "*", "•"):
            bullets.append(line[1:].strip().replace("**", ""))
    if not bullets:
        raise ValueError("Gemini returned no bullet points.")

    bullets = bullets[:MAX_BULLETS]
    made_up = invented_numbers(bullets, results)
    if made_up:
        raise ValueError(f"Gemini used numbers that are not in our data: {made_up}")
    return bullets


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


def invented_numbers(bullets: list, results: dict) -> list:
    """Return any number in the bullets that does NOT match a number we gave the AI.
    Rounding is fine (41,549 matches 41549.01; 10% matches 9.6). Small counts up to 12
    (like '4 weeks' or '3 customers') are always allowed."""
    known = all_numbers_in(results)
    suspicious = []
    for bullet in bullets:
        for token in re.findall(NUMBER, bullet):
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
    """Build the bullet points with plain Python rules. Returns a list of strings."""
    bullets = []

    # 1. Headline: total sales + the fair comparison.
    avg_pct = r["change_vs_4_week_average_pct"]
    if r["last_week_was_unusual"] and r["products_out_of_stock_last_week"]:
        action = "Action: check stock of your best-sellers every Monday so no product runs out again."
    elif avg_pct is not None and avg_pct >= 0:
        action = "Action: look at what sold well this week and stock up on it for next week."
    else:
        action = "Action: call your top customers this week to win back orders."
    # Just the headline numbers: if last week was unusual, the email and dashboard explain
    # that in a separate warning box, so we don't repeat it here.
    def up_down(pct):
        return "-" if pct is None else (f"up {pct:.0f}%" if pct >= 0 else f"down {abs(pct):.0f}%")
    bullets.append(f"Sales were {aed(r['total_sales'])} from {r['orders']} orders: "
                   f"{up_down(avg_pct)} on a normal week and {up_down(r['sales_change_pct'])} "
                   f"on last week. {action}")

    # 2. Stock-outs, with a suggested minimum stock level.
    stockouts = r["possible_stockouts_this_week"] or r["zero_sales_weeks_last_4_weeks"]
    if stockouts:
        p = stockouts[0]
        when = (f"in the week of {short_date(p['week_with_no_sales'])}"
                if "week_with_no_sales" in p else "this week")
        bullets.append(f"{p['product']} sold nothing {when}, but it normally sells about "
                       f"{p['average_weekly_units']} units ({aed(p['usual_weekly_sales'])}) a week. "
                       f"Action: keep at least {p['suggested_minimum_stock_units']} units in stock "
                       f"and reorder as soon as you drop below that.")

    # 3. Growing product: who to offer it to.
    if r["growing_over_last_4_weeks"]:
        # The biggest seller among the growing products (most money at stake).
        p = max(r["growing_over_last_4_weeks"], key=lambda x: x["last_4_weeks"])
        text = (f"{p['product']} is growing: {aed(p['last_4_weeks'])} in the last 4 weeks, "
                f"up {p['change_pct']:.0f}% on the 4 weeks before.")
        names = [c["customer"] for c in p["offer_to"]["customers"]]
        if names and p["offer_to"]["reason"].startswith("bought none"):
            verb = "hasn't" if len(names) == 1 else "haven't"
            text += f" {join_names(names)} {verb} bought it in the last 4 weeks."
            text += " Action: offer it to them on your next call."
        elif names:
            spent = [c["spent_last_4_weeks"] for c in p["offer_to"]["customers"]]
            text += (f" {join_names(names)} bought the least of it "
                     f"(only {aed(min(spent))} to {aed(max(spent))} each)."
                     f" Action: offer it to them on your next call.")
        else:
            text += " Action: order extra stock so you don't run out."
        bullets.append(text)

    # 4. Falling product: who stopped (or cut back) buying it.
    if r["declining_over_last_4_weeks"]:
        p = r["declining_over_last_4_weeks"][0]
        text = (f"{p['product']} fell {abs(p['change_pct']):.0f}% in the last 4 weeks "
                f"({aed(p['previous_4_weeks'])} down to {aed(p['last_4_weeks'])}).")
        lost = p["lost_customers"]["customers"]
        if lost and p["lost_customers"]["reason"].startswith("stopped"):
            text += (f" {join_names([c['customer'] for c in lost])} used to buy it "
                     f"but bought none in the last 4 weeks.")
        elif lost:
            first = lost[0]
            text += (f" {first['customer']} cut back the most ({aed(first['spent_previous_4_weeks'])} "
                     f"down to {aed(first['spent_last_4_weeks'])})")
            others = [c["customer"] for c in lost[1:]]
            text += f", followed by {join_names(others)}." if others else "."
        who = "them" if lost else "your buyers"
        text += f" Action: call {who} and ask why: price, quality, or a competitor?"
        bullets.append(text)

    # 5. Best customer.
    if r["top_customers"]:
        c = r["top_customers"][0]
        bullets.append(f"{c['customer']} was your best customer this week: "
                       f"{aed(c['sales'])} from {c['orders']} orders. "
                       f"Action: thank them and offer a deal on a bigger next order.")

    return bullets[:MAX_BULLETS]


# ---------------------------------------------------------------------------
# The function other files use
# ---------------------------------------------------------------------------

def make_summary(results: dict) -> dict:
    """Return {"bullets": [...], "source": "..."}.

    Uses Gemini if a key is set; otherwise (or if Gemini fails) the template.
    'source' is for the terminal log only. Never show it to the client."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
    if not api_key:
        reason = "no GEMINI_API_KEY found (.env file or Streamlit secrets)"
    else:
        try:
            bullets = gemini_summary(results, api_key)
            print(f"[summary] Source: Gemini AI (model: {model})")
            return {"bullets": bullets, "source": "Gemini AI"}
        except Exception as error:  # e.g. no internet, wrong key, wrong model, made-up numbers
            reason = f"Gemini call failed: {' '.join(str(error).split())[:200]}"

    print(f"[summary] Source: template fallback. Reason: {reason}")
    return {"bullets": template_summary(results), "source": f"template fallback ({reason})"}


if __name__ == "__main__":
    from analyze import analyze
    from clean_data import clean_data
    from read_data import read_data

    source = sys.argv[1] if len(sys.argv) > 1 else "Weeklix sample sales.csv"
    summary = make_summary(analyze(clean_data(read_data(source), verbose=False)))
    print()
    for bullet in summary["bullets"]:
        print(f"- {bullet}\n")
