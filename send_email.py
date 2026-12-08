"""
Weeklix - Step 7: Build the weekly briefing email.

- Always saves the email as weekly_report.html (open it in your browser to preview).
- Optionally sends it with SMTP, using the settings in your .env file.

It reads like a note from a personal analyst: a one-line verdict first, one big number,
then the 3 things to do this week, ranked by what they are worth.

How this HTML is written (email apps are much fussier than browsers):
- Layout uses TABLES, and every style is INLINE (style="..."). Gmail removes <style> blocks
  in many cases, so nothing here depends on one. No JavaScript, no web fonts:
  Georgia for the headline and big numbers, Arial for everything else.
- Outlook for Windows uses Microsoft Word to draw emails. The <!--[if mso]> ... <![endif]-->
  comments are only read by Outlook, and give it fixed-width "ghost" tables so the layout holds.
- The button is about 260px on a computer and full width on a phone WITHOUT media queries:
  min-width:260px; max-width:100%; width:calc((480px - 100%) * 480);
  When the email is wider than 480px the calc() gives a negative (invalid) width, so min-width
  wins. When it is narrower, calc() gives a huge width, so max-width wins (full width).
- The small 12-week chart next to the big number is made of table cells (no images),
  because Gmail and Outlook block SVG and many block images by default.

Run on its own:
    python send_email.py "Weeklix sample sales.csv"           (just save the file)
    python send_email.py "Weeklix sample sales.csv" --send    (save AND send)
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
FONT = b.EMAIL_FONT
SERIF = b.EMAIL_SERIF
NUMS = "font-variant-numeric:tabular-nums;"  # numbers line up (where the email app supports it)


def esc(text) -> str:
    return html.escape(str(text))


def make_briefing(results: dict, summary: dict) -> dict:
    """Everything the email needs, worked out once: the ranked plan and the verdict."""
    plan = br.action_plan(results, summary)
    return {"plan": plan, "verdict": br.verdict(results, plan)}


# ---------------------------------------------------------------------------
# Small building blocks
# ---------------------------------------------------------------------------

def badge_html(verdict: dict) -> str:
    """'● Good week' in green (amber for 'Watch out', red for 'Tough week')."""
    colour = b.STATUS_COLOURS[verdict["status"]]
    return (f'<span style="display:inline-block;padding:4px 11px;border-radius:999px;'
            f'background-color:{b.PILL_BACKGROUND[colour]};color:{colour};font-family:{FONT};'
            f'font-size:12px;line-height:16px;font-weight:bold;">&#9679;&nbsp;{esc(verdict["label"])}</span>')


def mini_chart_html(values: list, width: int = 112, height: int = 44) -> str:
    """A tiny 12-week column chart from table cells. This week's column is teal."""
    top = max(values) or 1
    bar = max(int((width - 2 * (len(values) - 1)) / len(values)), 3)
    cells = ""
    for i, v in enumerate(values):
        h = max(int(round(v / top * height)), 2)
        colour = b.TEAL if i == len(values) - 1 else "#C9DCDA"
        gap = "" if i == len(values) - 1 else "padding-right:2px;"
        cells += (f'<td valign="bottom" style="{gap}vertical-align:bottom;">'
                  f'<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>'
                  f'<td width="{bar}" height="{h}" bgcolor="{colour}" style="width:{bar}px;height:{h}px;'
                  f'background-color:{colour};font-size:0;line-height:0;mso-line-height-rule:exactly;">&nbsp;</td>'
                  f'</tr></table></td>')
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" style="height:{height}px;">'
            f'<tr>{cells}</tr></table>')


def stats_row_html(results: dict) -> str:
    """Orders, vs last week, normal week: one quiet line, separated by space (wraps cleanly on phones)."""
    return " ".join(
        f'<span style="display:inline-block;white-space:nowrap;margin-right:20px;">'
        f'<span style="color:{b.MUTED};">{esc(label)}</span>'
        f'&nbsp;<span style="color:{colour};font-weight:bold;{NUMS}">{esc(value)}</span></span>'
        for label, value, colour in b.hero_stats(results))


def warning_html(text: str) -> str:
    """A slim note with an amber line on the left."""
    return f"""
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:18px;">
  <tr><td style="border-left:3px solid {b.WARN};padding:2px 0 2px 14px;font-family:{FONT};
                 font-size:14px;line-height:21px;color:{b.MUTED};{NUMS}">{esc(text)}</td></tr>
</table>"""


def action_html(number: int, a: dict) -> str:
    """One numbered action: coloured bar for its type, heading, what it's worth, detail, what to do."""
    colour = b.INSIGHT_COLOURS[a["kind"]]
    detail = a["detail"] if a["heading"] == a["title"] else f'{a["title"]}. {a["detail"]}'
    worth = ""
    if a["worth"]:
        worth = (f'<div style="margin-top:10px;font-family:{FONT};font-size:12px;line-height:16px;color:{b.MUTED};">Worth about</div>'
                 f'<div style="font-family:{SERIF};font-size:26px;line-height:32px;color:{b.INK};{NUMS}">'
                 f'{esc(b.aed(a["worth"]))}<span style="font-family:{FONT};font-size:12px;color:{b.MUTED};">'
                 f'&nbsp;&nbsp;{esc(a["worth_label"])}</span></div>')
    return f"""
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:22px;">
  <tr>
    <td width="30" valign="top" style="width:30px;font-family:{SERIF};font-size:24px;line-height:26px;color:{b.FAINT};">{number}</td>
    <td width="3" style="width:3px;background-color:{colour};font-size:0;line-height:0;">&nbsp;</td>
    <td valign="top" style="padding:0 0 2px 16px;font-family:{FONT};">
      <div style="font-size:12px;line-height:16px;font-weight:bold;color:{colour};">{b.INSIGHT_LABELS[a["kind"]]}</div>
      <div style="font-size:17px;line-height:24px;font-weight:bold;color:{b.INK};margin-top:2px;">{esc(a["heading"])}</div>
      {worth}
      <div style="font-size:15px;line-height:23px;color:{b.MUTED};margin-top:8px;{NUMS}">{esc(detail)}</div>
      <div style="font-size:15px;line-height:23px;color:{b.TEAL};margin-top:6px;"><strong>What to do:</strong> {esc(a["action"])}</div>
    </td>
  </tr>
</table>"""


def button_html(url: str) -> str:
    """Teal button: about 260px on a computer, full width on a phone (Fab Four trick)."""
    return f"""
<!--[if mso]><table role="presentation" align="left" cellpadding="0" cellspacing="0" border="0"><tr><td width="260"><![endif]-->
<div style="display:inline-block;min-width:260px;max-width:100%;width:calc((480px - 100%) * 480);">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">
    <tr><td align="center" bgcolor="{b.TEAL}" style="background-color:{b.TEAL};border-radius:8px;">
      <a href="{esc(url)}" target="_blank"
         style="display:block;padding:14px 24px;font-family:{FONT};font-size:15px;line-height:20px;
                font-weight:bold;color:#FFFFFF;text-decoration:none;text-align:center;">
        Open your dashboard &rarr;</a>
    </td></tr>
  </table>
</div>
<!--[if mso]></td></tr></table><![endif]-->"""


def divider() -> str:
    return f'<tr><td style="padding:30px 0 0 0;"><div style="border-top:1px solid {b.BORDER};font-size:0;line-height:0;">&nbsp;</div></td></tr>'


# ---------------------------------------------------------------------------
# The whole email
# ---------------------------------------------------------------------------

def build_email_html(results: dict, summary: dict) -> str:
    """Return the full HTML of the email as a string."""
    dashboard_url = os.getenv("DASHBOARD_URL", "http://localhost:8501")
    business = b.business_name("")
    brief = make_briefing(results, summary)
    plan, verdict = brief["plan"], brief["verdict"]
    warning = b.warning_text(results)

    actions = "".join(action_html(n, a) for n, a in enumerate(plan["actions"], start=1))
    good_news = (f'<tr><td style="padding:26px 0 0 0;font-family:{FONT};font-size:15px;line-height:23px;color:{b.MUTED};{NUMS}">'
                 f'<strong style="color:{b.UP};">Good news.</strong> {esc(plan["good_news"])}</td></tr>'
                 if plan["good_news"] else "")

    return f"""<!DOCTYPE html>
<html lang="en" xmlns="http://www.w3.org/1999/xhtml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="x-apple-disable-message-reformatting">
<meta name="color-scheme" content="light">
<title>{esc(verdict["subject"])}</title>
<!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
</head>
<body style="margin:0;padding:0;background-color:{b.BACKGROUND};-webkit-text-size-adjust:100%;">
<!-- Preheader: the line an inbox shows next to the subject. Hidden in the email itself. -->
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;font-size:1px;line-height:1px;color:{b.BACKGROUND};">{esc(verdict["sentence"])}{"&#847;&zwnj;&nbsp;" * 40}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{b.BACKGROUND}" style="background-color:{b.BACKGROUND};">
  <tr><td align="center" style="padding:28px 20px 40px 20px;">
    <!--[if mso]><table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px;">

      <!-- Header: wordmark and week -->
      <tr><td style="font-family:{FONT};font-size:12px;line-height:18px;color:{b.MUTED};">
        <span style="font-size:15px;font-weight:bold;color:{b.TEAL};">Weeklix</span>
        &nbsp;&nbsp;{esc(b.week_label(results))}{(" &middot; " + esc(business)) if business else ""}
      </td></tr>

      <!-- Hero: status, verdict -->
      <tr><td style="padding:34px 0 0 0;">{badge_html(verdict)}</td></tr>
      <tr><td style="padding:14px 0 0 0;font-family:{SERIF};font-size:32px;line-height:41px;color:{b.INK};">{esc(verdict["sentence"])}</td></tr>

      <!-- Hero: one big number, its 12-week trend, and a quiet row of stats -->
      <tr><td style="padding:30px 0 0 0;">
        <table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr>
          <td valign="bottom" style="padding-right:22px;font-family:{FONT};">
            <div style="font-size:12px;line-height:16px;color:{b.MUTED};">Sales this week</div>
            <div style="font-family:{SERIF};font-size:44px;line-height:52px;color:{b.INK};{NUMS}white-space:nowrap;">{esc(b.aed(results["total_sales"]))}</div>
          </td>
          <td valign="bottom" style="padding-bottom:8px;">
            {mini_chart_html(b.last_weeks(results))}
          </td>
        </tr></table>
      </td></tr>
      <tr><td style="padding:12px 0 0 0;font-family:{FONT};font-size:14px;line-height:24px;">{stats_row_html(results)}</td></tr>
      {f'<tr><td>{warning_html(warning)}</td></tr>' if warning else ''}

      {divider()}

      <!-- The actions, ranked by what they're worth -->
      <tr><td style="padding:28px 0 0 0;font-family:{FONT};font-size:20px;line-height:28px;font-weight:bold;color:{b.INK};">{esc(br.actions_heading(len(plan["actions"])))}</td></tr>
      <tr><td>{actions}</td></tr>
      {good_news}

      <!-- Button -->
      <tr><td style="padding:32px 0 0 0;">{button_html(dashboard_url)}</td></tr>

      {divider()}

      <!-- Footer -->
      <tr><td style="padding:18px 0 0 0;font-family:{FONT};font-size:12px;line-height:18px;color:{b.FAINT};">
        Prepared by Weeklix for {esc(b.business_name())} &middot; Reply to this email with questions.
      </td></tr>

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
    stats = " | ".join(f"{label}: {value}" for label, value, _ in b.hero_stats(results))
    lines = [f"Weeklix - {b.week_label(results)}", "", verdict["sentence"], "",
             f"Sales this week: {b.aed(results['total_sales'])} ({stats})"]
    warning = b.warning_text(results)
    if warning:
        lines.append(warning)
    lines += ["", br.actions_heading(len(plan["actions"])).upper()]
    for n, a in enumerate(plan["actions"], start=1):
        worth = f" (worth about {b.aed(a['worth'])} {a['worth_label']})" if a["worth"] else ""
        lines += [f"{n}. {a['heading']}{worth}", f"   {a['detail']}", f"   What to do: {a['action']}"]
    if plan["good_news"]:
        lines += ["", f"Good news. {plan['good_news']}"]
    lines += ["", f"Open your dashboard: {os.getenv('DASHBOARD_URL', 'http://localhost:8501')}"]
    return "\n".join(lines)


def save_email(email_html: str, path: str = OUTPUT_FILE) -> str:
    """Save the email to a file and return the file path."""
    with open(path, "w", encoding="utf-8") as file:
        file.write(email_html)
    return path


def send_email(email_html: str, subject: str, plain_text: str = "") -> None:
    """Send the email with SMTP. All settings come from the .env file."""
    host = os.getenv("SMTP_HOST")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASSWORD")
    sender = os.getenv("EMAIL_FROM", user)
    to = os.getenv("EMAIL_TO")

    if not all([host, user, password, to]):
        raise ValueError("Missing SMTP settings. Fill in SMTP_HOST, SMTP_USER, SMTP_PASSWORD "
                         "and EMAIL_TO in your .env file.")

    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to
    message.attach(MIMEText(plain_text or "Your weekly sales report is ready.", "plain", "utf-8"))
    message.attach(MIMEText(email_html, "html", "utf-8"))

    with smtplib.SMTP(host, port, timeout=30) as server:
        server.starttls()             # encrypt the connection
        server.login(user, password)
        server.sendmail(sender, [a.strip() for a in to.split(",")], message.as_string())
    print(f"Email sent to {to}")


def email_subject(results: dict, summary: dict) -> str:
    """e.g. 'Good week: sales up 10%. 2 things to fix.'"""
    return make_briefing(results, summary)["verdict"]["subject"]


if __name__ == "__main__":
    from analyze import analyze
    from clean_data import clean_data
    from read_data import read_data
    from summary import make_summary

    args = [a for a in sys.argv[1:] if a != "--send"]
    source = args[0] if args else "Weeklix sample sales.csv"
    results = analyze(clean_data(read_data(source), verbose=False))
    summary = make_summary(results)
    email_html = build_email_html(results, summary)
    print(f"Saved: {save_email(email_html)}")
    if "--send" in sys.argv:
        send_email(email_html, email_subject(results, summary), plain_text_version(results, summary))
