"""
Weeklix - Step 7: Build the weekly briefing email.

- Always saves the email as weekly_report.html (open it in your browser to preview).
- Optionally sends it with SMTP, using the settings in your .env file.

It looks like a modern transactional email (think Stripe or Revolut): a light grey
background, one white card, the verdict, three small KPI tiles, the 3 things to do
this week ranked by what each is worth, and a button to the dashboard.

How this HTML is written (email apps are much fussier than browsers):
- Layout uses TABLES, and every style is INLINE (style="..."). No JavaScript, no web fonts.
- The only <style> block holds a few phone rules (stack the KPI tiles, full-width button).
  Email apps that drop it still get a correct layout: the tiles just stay side by side.
- Outlook for Windows uses Microsoft Word to draw emails. The <!--[if mso]> ... <![endif]-->
  comments are only read by Outlook, and give it a fixed 600px width so the layout holds.
- The small sparkline is made of table cells (no images), because Gmail and Outlook
  block SVG and many block images by default.

Run on its own:
    python send_email.py                  (just save weekly_report.html)
    python send_email.py --test           (save AND send a test copy to your own inbox)
    python send_email.py --send           (save AND send to EMAIL_TO)
    python send_email.py "my_sales.csv" --test
"""
import html
import os
import smtplib
import sys
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv

import brand as b
import briefing as br

load_dotenv()

OUTPUT_FILE = "weekly_report.html"
SANS = b.EMAIL_FONT
SERIF = b.EMAIL_SERIF
NUMS = "font-variant-numeric:tabular-nums;"  # numbers line up (where the email app supports it)
ROW = 'role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"'


def esc(text) -> str:
    return html.escape(str(text))


def make_briefing(results: dict, summary: dict) -> dict:
    """Everything the email needs, worked out once: the ranked plan and the verdict."""
    plan = br.action_plan(results, summary)
    return {"plan": plan, "verdict": br.verdict(results, plan)}


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------

CARD_WIDTH = 600    # the white card
INNER = 536         # the card minus its 32px padding on each side
TILE = 168          # one KPI tile: 3 x 168 + 2 x 16 gaps = 536

# A few phone-only rules. Everything still works without them (some email apps drop <style>).
MOBILE_CSS = """
@media only screen and (max-width: 620px) {
  .wx-outer { padding: 12px 10px 0 10px !important; }
  .wx-card { padding: 20px 16px !important; border-radius: 10px !important; }
  .wx-tile { display: block !important; width: 100% !important; box-sizing: border-box; }
  .wx-gap { display: block !important; width: 100% !important; height: 8px !important; }
  .wx-half { display: inline-block !important; width: 48% !important; box-sizing: border-box; }
  .wx-gap-h { display: inline-block !important; width: 4% !important; height: 1px !important; }
  .wx-btn, .wx-btn tbody, .wx-btn tr, .wx-btn td, .wx-btn a { display: block !important; width: 100% !important; box-sizing: border-box; text-align: center !important; }
  .wx-verdict { font-size: 20px !important; line-height: 27px !important; padding-top: 14px !important; }
  .wx-small-sm { font-size: 12.5px !important; line-height: 18px !important; }
  .wx-act-row { padding: 12px 0 !important; }
  .wx-hide-sm { display: none !important; }
  .wx-show-sm { display: block !important; max-height: none !important; overflow: visible !important; }
}
"""


def pct_of(new: float, old: float):
    """The same rounding as analyze.py: percentage change, or None if 'old' is zero."""
    return None if not old else round((new - old) / abs(old) * 100, 1)


def pill(text: str, pct) -> str:
    """A small rounded change pill: green up, red down, grey flat."""
    colour, background = b.change_colours(pct)
    return (f'<span style="display:inline-block;padding:2px 8px;border-radius:10px;background-color:{background};'
            f'color:{colour};font-family:{SANS};font-size:12px;line-height:16px;font-weight:bold;{NUMS}'
            f'white-space:nowrap;">{esc(text)}</span>')


def sparkline_html(values: list, dip_index, height: int = 22) -> str:
    """A tiny 12-week bar chart from table cells. This week is teal; a stock-out week amber."""
    top = max(values) or 1
    cells = ""
    for i, v in enumerate(values):
        h = max(int(round(v / top * height)), 2)
        colour = b.TEAL if i == len(values) - 1 else b.WARN if i == dip_index else b.GREY_BAR
        gap = "" if i == len(values) - 1 else "padding-right:2px;"
        cells += (f'<td valign="bottom" style="{gap}vertical-align:bottom;">'
                  f'<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>'
                  f'<td width="5" height="{h}" bgcolor="{colour}" style="width:5px;height:{h}px;'
                  f'background-color:{colour};border-radius:1px;font-size:0;line-height:0;'
                  f'mso-line-height-rule:exactly;">&nbsp;</td></tr></table></td>')
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="height:{height}px;">'
            f'<tr>{cells}</tr></table>')


def header_html(results: dict) -> str:
    """The Weeklix wordmark on the left, the week on the right."""
    return f"""
<tr><td style="padding:0 0 20px 0;">
  <table {ROW}><tr>
    <td valign="middle" style="font-family:{SANS};">
      <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
        <td width="22" height="22" bgcolor="{b.TEAL}" align="center" valign="middle" style="width:22px;height:22px;background-color:{b.TEAL};border-radius:6px;color:#FFFFFF;font-family:{SANS};font-size:13px;line-height:22px;font-weight:bold;">W</td>
        <td style="padding-left:8px;font-family:{SANS};font-size:16px;line-height:22px;font-weight:bold;color:{b.NAVY};letter-spacing:-0.2px;">Weeklix</td>
      </tr></table></td>
    <td valign="middle" align="right" style="font-family:{SANS};font-size:13px;line-height:18px;color:{b.MUTED};white-space:nowrap;">{esc(b.week_label(results))}</td>
  </tr></table></td></tr>"""


def status_html(verdict: dict, plan: dict) -> str:
    """A tinted strip: '● Good week' on the left, 'Two to fix, one to grab.' on the right."""
    colour = b.text_colour(b.STATUS_COLOURS[verdict["status"]])
    background = b.STATUS_BACKGROUNDS[verdict["status"]]
    counts = br.plan_line(plan).split(". ")[0]
    right = (f'<td align="right" class="wx-hide-sm" style="padding:9px 14px;font-family:{SANS};font-size:13px;'
             f'line-height:18px;color:{colour};">{esc(counts)}</td>' if counts else "")
    return f"""
<tr><td>
  <table {ROW} bgcolor="{background}" style="background-color:{background};border-radius:8px;"><tr>
    <td style="padding:9px 14px;font-family:{SANS};font-size:13px;line-height:18px;font-weight:bold;color:{colour};">&#9679;&nbsp; {esc(verdict["label"])}</td>
    {right}
  </tr></table></td></tr>"""


def tile_html(label: str, value: str, change: str, sub: str = "", sub_on_phone: bool = True,
              half: bool = False) -> str:
    """One KPI tile: a small label, the number, a change pill line, and an optional extra line."""
    return f"""<td class="wx-tile{' wx-half' if half else ''}" width="{TILE}" valign="top" bgcolor="{b.SUBTLE}" style="width:{TILE}px;background-color:{b.SUBTLE};border-radius:10px;padding:14px 14px 13px 14px;font-family:{SANS};">
      <div style="font-size:12px;line-height:16px;color:{b.MUTED};">{esc(label)}</div>
      <div style="font-size:22px;line-height:28px;font-weight:bold;color:{b.NAVY};letter-spacing:-0.4px;white-space:nowrap;padding-top:3px;{NUMS}">{esc(value)}</div>
      <div style="padding-top:6px;font-size:12px;line-height:18px;color:{b.MUTED};">{change}</div>
      {f'<div{"" if sub_on_phone else ' class="wx-hide-sm"'} style="padding-top:8px;font-size:12px;line-height:16px;color:{b.MUTED};">{sub}</div>' if sub else ""}
    </td>"""


def kpis_html(results: dict) -> str:
    """Three tiles in a row (stacked on phones): sales, vs a normal week, orders."""
    weeks = b.last_weeks(results)
    labels = list(results["weekly_totals"].keys())[-len(weeks):]
    dip = br.stock_out_dip(results)
    dip_index = labels.index(dip[0]) if dip and dip[0] in labels else None

    # 1. Sales this week, vs last week (and say so if last week was a stock-out week)
    week_pct = results["sales_change_pct"]
    context = br.last_week_context(results)
    sales_change = (f'{pill(b.signed_pct(week_pct), week_pct)}&nbsp; vs last week' if week_pct is not None
                    else "no sales last week")
    spark = sparkline_html(weeks, dip_index)
    if context:  # e.g. "Last week: a stock-out week", so the big jump isn't over-read
        spark += (f'<div style="padding-top:5px;font-size:12px;line-height:16px;color:{b.WARN_TEXT};">'
                  f'Last week was {esc(context)}</div>')

    # 2. Against a normal week (the average of the 4 weeks before)
    pct = results["change_vs_4_week_average_pct"]
    normal = results["average_previous_4_weeks"]
    difference = results["total_sales"] - normal
    normal_value = b.signed_pct(pct) if pct is not None else "n/a"
    normal_change = (f'{pill(("+" if difference >= 0 else "−") + b.aed_short(abs(difference)), pct)}&nbsp; a week'
                     if pct is not None else "")
    normal_sub = f"Normal week: {esc(b.aed(normal))}"

    # 3. Orders, vs last week
    orders_pct = pct_of(results["orders"], results["previous_week_orders"])
    orders_change = (f'{pill(b.signed_pct(orders_pct), orders_pct)}&nbsp; vs last week' if orders_pct is not None
                     else "")
    orders_sub = f"Average order {esc(b.aed(results['average_order_value']))}"

    gap = f'<td class="wx-gap" width="16" style="width:16px;font-size:0;line-height:0;">&nbsp;</td>'
    return f"""
<tr><td style="padding:22px 0 0 0;">
  <table {ROW}><tr>
    {tile_html("Sales this week", b.aed(results["total_sales"]), sales_change, spark)}
    {gap}
    {tile_html("vs a normal week", normal_value, normal_change, normal_sub, sub_on_phone=False, half=True)}
    {gap.replace('wx-gap', 'wx-gap-h')}
    {tile_html("Orders", f'{results["orders"]:,}', orders_change, orders_sub, sub_on_phone=False, half=True)}
  </tr></table></td></tr>"""


def action_html(number: int, a: dict, first: bool) -> str:
    """One thing to do: a teal number, a bold title, one line of detail, what to do, and its value."""
    kind_colour = b.text_colour(b.INSIGHT_COLOURS[a["kind"]])
    worth = (f'<div style="font-size:12px;line-height:16px;color:{b.MUTED};">Worth about</div>'
             f'<div style="font-size:15px;line-height:20px;font-weight:bold;color:{b.NAVY};white-space:nowrap;{NUMS}">'
             f'{esc(b.aed(a["worth"]))}<span style="font-size:12px;font-weight:normal;color:{b.MUTED};">/week</span></div>'
             if a["worth"] else "")
    # On phones the value moves under the title (hidden on desktop; email apps without <style> skip it)
    phone_worth = (f'<div class="wx-show-sm" style="display:none;max-height:0;overflow:hidden;mso-hide:all;'
                   f'font-size:13px;line-height:19px;color:{b.MUTED};padding-top:2px;{NUMS}">Worth about '
                   f'<b style="color:{b.NAVY};">{esc(b.aed(a["worth"]))}/week</b></div>' if a["worth"] else "")
    return f"""
<tr><td class="wx-act-row" style="padding:14px 0;{'' if first else f'border-top:1px solid {b.BORDER};'}">
  <table {ROW}><tr>
    <td width="34" valign="top" style="width:34px;padding-top:1px;">
      <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
        <td width="24" height="24" align="center" valign="middle" bgcolor="{b.TEAL}" style="width:24px;height:24px;border-radius:12px;background-color:{b.TEAL};color:#FFFFFF;font-family:{SANS};font-size:12px;line-height:24px;font-weight:bold;">{number}</td>
      </tr></table></td>
    <td valign="top" style="font-family:{SANS};">
      <div style="font-size:15px;line-height:21px;font-weight:bold;color:{b.NAVY};">{esc(a["heading"])}</div>
      {phone_worth}
      <div class="wx-small-sm" style="font-size:13px;line-height:19px;color:{b.MUTED};padding-top:2px;">{esc(a["detail"])}</div>
      <div class="wx-small-sm" style="font-size:13px;line-height:19px;color:{b.NAVY};padding-top:4px;"><b>What to do:</b> {esc(a["action"])}</div>
      <div class="wx-hide-sm" style="font-size:12px;line-height:16px;color:{kind_colour};font-weight:bold;padding-top:4px;letter-spacing:0.3px;">{esc(b.INSIGHT_LABELS[a["kind"]].upper())}</div>
    </td>
    <td width="104" valign="top" align="right" class="wx-hide-sm" style="width:104px;padding-left:12px;font-family:{SANS};text-align:right;">{worth}</td>
  </tr></table></td></tr>"""


def button_html(url: str) -> str:
    """A rounded teal button, centred (full width on phones)."""
    return f"""
<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" class="wx-btn" style="margin:0 auto;"><tr>
  <td bgcolor="{b.TEAL}" align="center" style="background-color:{b.TEAL};border-radius:8px;">
    <a href="{esc(url)}" target="_blank" style="display:inline-block;padding:13px 26px;font-family:{SANS};font-size:15px;line-height:20px;font-weight:bold;color:#FFFFFF;text-decoration:none;border-radius:8px;">Open your dashboard &rarr;</a>
  </td></tr></table>"""


# ---------------------------------------------------------------------------
# The whole email
# ---------------------------------------------------------------------------

def build_email_html(results: dict, summary: dict) -> str:
    """Return the full HTML of the email as a string."""
    dashboard_url = os.getenv("DASHBOARD_URL", "http://localhost:8501")
    business = b.business_name()
    brief = make_briefing(results, summary)
    plan, verdict = brief["plan"], brief["verdict"]

    actions = "".join(action_html(n, a, n == 1) for n, a in enumerate(plan["actions"], start=1))
    good_news = (f'<tr><td style="padding:14px 0 0 0;"><table {ROW} bgcolor="{b.SUBTLE}" style="background-color:{b.SUBTLE};'
                 f'border-radius:8px;"><tr><td style="padding:11px 14px;font-family:{SANS};font-size:13px;line-height:19px;'
                 f'color:{b.NAVY};"><b style="color:{b.UP};">Good news:</b> {esc(plan["good_news"])}</td></tr></table>'
                 f'</td></tr>' if plan["good_news"] else "")
    canvas = b.EMAIL_CANVAS

    return f"""<!DOCTYPE html>
<html lang="en" xmlns="http://www.w3.org/1999/xhtml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="x-apple-disable-message-reformatting">
<meta name="color-scheme" content="light">
<meta name="supported-color-schemes" content="light">
<title>{esc(verdict["subject"])}</title>
<!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
<style>{MOBILE_CSS}</style>
</head>
<body style="margin:0;padding:0;background-color:{canvas};-webkit-text-size-adjust:100%;">
<!-- Preheader: the line an inbox shows next to the subject. Hidden in the email itself. -->
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;font-size:1px;line-height:1px;color:{canvas};">{esc(verdict["sentence"])}{"&#847;&zwnj;&nbsp;" * 40}</div>
<table {ROW} bgcolor="{canvas}" style="background-color:{canvas};">
  <tr><td align="center" class="wx-outer" style="padding:32px 16px 0 16px;">
    <!--[if mso]><table role="presentation" width="{CARD_WIDTH}" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->
    <table {ROW} style="max-width:{CARD_WIDTH}px;">
      <tr><td class="wx-card" bgcolor="{b.CARD}" style="background-color:{b.CARD};border-radius:12px;padding:32px;border:1px solid {b.BORDER};">
        <table {ROW}>
          {header_html(results)}
          {status_html(verdict, plan)}

          <!-- The verdict -->
          <tr><td class="wx-verdict" style="padding:18px 0 0 0;font-family:{SERIF};font-size:24px;line-height:32px;color:{b.NAVY};">{esc(verdict["sentence"])}</td></tr>

          {kpis_html(results)}

          <!-- The things to do, ranked by what they're worth -->
          <tr><td style="padding:28px 0 4px 0;font-family:{SANS};font-size:17px;line-height:24px;font-weight:bold;color:{b.NAVY};">{esc(br.actions_heading(len(plan["actions"])))}</td></tr>
          <tr><td><table {ROW}>{actions}</table></td></tr>
          {good_news}

          <tr><td align="center" style="padding:24px 0 0 0;text-align:center;">{button_html(dashboard_url)}</td></tr>
        </table>
      </td></tr>
      <tr><td align="center" style="padding:18px 16px 32px 16px;font-family:{SANS};font-size:12px;line-height:18px;color:{b.MUTED};">
        Prepared by Weeklix for {esc(business)} &middot; Reply to this email with any question.<br>
        You get this briefing every Monday morning.</td></tr>
    </table>
    <!--[if mso]></td></tr></table><![endif]-->
  </td></tr>
</table>
</body>
</html>"""


def plain_text_version(results: dict, summary: dict) -> str:
    """A plain-text copy, for email apps that don't show HTML (and for spam filters)."""
    brief = make_briefing(results, summary)
    plan, verdict = brief["plan"], brief["verdict"]
    lines = [f"WEEKLIX - {b.week_label(results)}", "", verdict["label"].upper(), "",
             verdict["sentence"], "", f"Sales this week: {b.aed(results['total_sales'])}"]
    warning = b.warning_text(results)
    if warning:
        lines.append(warning)
    lines += ["", br.actions_heading(len(plan["actions"])).upper(), br.plan_line(plan)]
    for n, a in enumerate(plan["actions"], start=1):
        worth = f" (worth about {b.aed(a['worth'])} {a['worth_label']})" if a["worth"] else ""
        lines += [f"{n}. {a['heading']}{worth}", f"   {a['detail']}", f"   What to do: {a['action']}"]
    if plan["good_news"]:
        lines += ["", f"Good news: {plan['good_news']}"]
    lines += ["", f"Open your dashboard: {os.getenv('DASHBOARD_URL', 'http://localhost:8501')}"]
    return "\n".join(lines)


def save_email(email_html: str, path: str = OUTPUT_FILE) -> str:
    """Save the email to a file and return the file path."""
    with open(path, "w", encoding="utf-8") as file:
        file.write(email_html)
    return path


def smtp_settings() -> dict:
    """SMTP settings from .env. Gmail is the default server, so for Gmail you only need
    SMTP_USER (your Gmail address) and SMTP_PASSWORD (a Google "App password")."""
    user = os.getenv("SMTP_USER", "").strip()
    return {"host": os.getenv("SMTP_HOST", "").strip() or "smtp.gmail.com",
            "port": int(os.getenv("SMTP_PORT", "").strip() or "587"),
            "user": user,
            "password": os.getenv("SMTP_PASSWORD", "").replace(" ", ""),  # Google shows app passwords in groups of 4
            "sender": os.getenv("EMAIL_FROM", "").strip() or user}


def send_email(email_html: str, subject: str, plain_text: str = "", test: bool = False) -> None:
    """Send the email with SMTP. All settings come from the .env file.

    test=True sends one copy to YOUR OWN inbox instead of the client's (TEST_EMAIL_TO, or
    SMTP_USER if that is empty), with "[Test]" in front of the subject."""
    s = smtp_settings()
    to = (os.getenv("TEST_EMAIL_TO", "").strip() or s["user"]) if test else os.getenv("EMAIL_TO", "").strip()
    if test:
        subject = f"[Test] {subject}"

    missing = [name for name, value in (("SMTP_USER", s["user"]), ("SMTP_PASSWORD", s["password"]),
                                        ("EMAIL_TO", to)) if not value]
    if missing:
        raise ValueError(f"Missing email settings in your .env file: {', '.join(missing)}. "
                         "For Gmail, set SMTP_USER to your Gmail address and SMTP_PASSWORD to an App password "
                         "(Google Account > Security > 2-Step Verification > App passwords).")

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = f"Weeklix <{s['sender']}>"
    message["To"] = to
    message.attach(MIMEText(plain_text or "Your weekly sales report is ready.", "plain", "utf-8"))
    message.attach(MIMEText(email_html, "html", "utf-8"))

    with smtplib.SMTP(s["host"], s["port"], timeout=30) as server:
        server.starttls()             # encrypt the connection
        server.login(s["user"], s["password"])
        server.sendmail(s["sender"], [a.strip() for a in to.split(",")], message.as_string())
    print(f"{'Test email' if test else 'Email'} sent to {to}")


def email_subject(results: dict, summary: dict) -> str:
    """e.g. 'Good week: sales up 10%. 2 things to fix.'"""
    return make_briefing(results, summary)["verdict"]["subject"]


if __name__ == "__main__":
    from analyze import analyze
    from clean_data import clean_data
    from read_data import read_data
    from summary import make_summary

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    source = args[0] if args else os.getenv("DATA_SOURCE", "Weeklix sample sales.csv")
    results = analyze(clean_data(read_data(source), verbose=False))
    summary = make_summary(results)
    email_html = build_email_html(results, summary)
    print(f"Saved: {save_email(email_html)}")
    if "--send" in sys.argv or "--test" in sys.argv:
        send_email(email_html, email_subject(results, summary), plain_text_version(results, summary),
                   test="--test" in sys.argv)
