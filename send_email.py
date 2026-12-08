"""
Weeklix - Step 7: Build the weekly report email.

- Always saves the email as weekly_report.html (open it in your browser to preview).
- Optionally sends it with SMTP, using the settings in your .env file.

How this HTML is written (email apps are much fussier than browsers):
- Layout uses TABLES, and every style is INLINE (style="..."). Gmail removes <style> blocks
  in many cases, so nothing here depends on one. No JavaScript, no web fonts (Arial instead).
- Outlook for Windows uses Microsoft Word to draw emails. The <!--[if mso]> ... <![endif]-->
  comments are only read by Outlook, and give it fixed-width "ghost" tables so the layout holds.
- The 3 KPI cards sit side by side on a computer and stack on a phone WITHOUT media queries.
  Each card uses:  min-width:33%;  max-width:100%;  width:calc((480px - 100%) * 480);
  When the email is wider than 480px the calc() gives a negative (invalid) width, so min-width
  wins (3 across). When it is narrower, calc() gives a huge width, so max-width wins (full width).
  This is a well-known trick called the "Fab Four" technique.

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
from summary import MAX_INSIGHTS, as_text

load_dotenv()

OUTPUT_FILE = "weekly_report.html"
FONT = b.EMAIL_FONT
NUMS = "font-variant-numeric:tabular-nums;"  # numbers line up (where the email app supports it)


def esc(text) -> str:
    return html.escape(str(text))


# ---------------------------------------------------------------------------
# Small building blocks
# ---------------------------------------------------------------------------

def pill_html(p: dict) -> str:
    """A small rounded change label, e.g. '▲ 10% vs normal week' in green."""
    return (f'<span style="display:inline-block;padding:3px 9px;border-radius:999px;'
            f'background-color:{p["background"]};color:{p["colour"]};font-size:12px;'
            f'line-height:16px;font-weight:bold;{NUMS}white-space:nowrap;">{esc(p["text"])}</span>')


def kpi_card_html(card: dict) -> str:
    """One KPI card (one of the 3 at the top)."""
    note = (f'<div style="font-size:12px;line-height:18px;color:{b.MUTED};margin-top:6px;{NUMS}">'
            f'{esc(card["note"])}</div>') if card["note"] else ""
    return f"""
<div style="display:inline-block;vertical-align:top;min-width:33.33%;max-width:100%;width:calc((480px - 100%) * 480);">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td style="padding:5px;">
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
           style="background-color:{b.CARD};border:1px solid {b.BORDER};border-radius:12px;">
      <tr><td style="padding:16px 18px;font-family:{FONT};text-align:left;">
        <div style="font-size:13px;line-height:18px;color:{b.MUTED};">{esc(card["label"])}</div>
        <div style="font-size:26px;line-height:34px;font-weight:bold;color:{b.INK};margin:4px 0 8px 0;{NUMS}">{esc(card["value"])}</div>
        {pill_html(card["pill"])}
        {note}
      </td></tr>
    </table>
  </td></tr></table>
</div>"""


def kpi_row_html(cards: list) -> str:
    """The 3 KPI cards, with Outlook 'ghost table' columns around them."""
    inner = ""
    for i, card in enumerate(cards):
        inner += ('<!--[if mso]><td width="184" valign="top"><![endif]-->'
                  + kpi_card_html(card) + '<!--[if mso]></td><![endif]-->')
    return ('<div style="font-size:0;text-align:left;">'
            '<!--[if mso]><table role="presentation" width="552" cellpadding="0" cellspacing="0" border="0"><tr><![endif]-->'
            + inner + '<!--[if mso]></tr></table><![endif]--></div>')


def warning_html(text: str) -> str:
    """A slim note with an amber line on the left."""
    return f"""
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="margin-top:14px;">
  <tr><td style="border-left:3px solid {b.WARN};padding:4px 0 4px 14px;font-family:{FONT};
                 font-size:13px;line-height:20px;color:{b.MUTED};{NUMS}">
    <strong style="color:{b.WARN};">Note</strong>&nbsp;&nbsp;{esc(text)}
  </td></tr>
</table>"""


def insight_card_html(item: dict) -> str:
    """One insight card: coloured bar on the left, title, detail, 'What to do' line."""
    colour = b.INSIGHT_COLOURS[item["kind"]]
    label = b.INSIGHT_LABELS[item["kind"]]
    return f"""
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
       style="background-color:{b.CARD};border:1px solid {b.BORDER};border-radius:12px;margin-bottom:12px;">
  <tr>
    <td width="4" style="width:4px;background-color:{colour};border-radius:12px 0 0 12px;font-size:0;line-height:0;">&nbsp;</td>
    <td style="padding:16px 20px;font-family:{FONT};">
      <div style="font-size:11px;line-height:16px;font-weight:bold;color:{colour};letter-spacing:0.3px;">{label}</div>
      <div style="font-size:16px;line-height:22px;font-weight:bold;color:{b.INK};margin-top:2px;">{esc(item["title"])}</div>
      <div style="font-size:14px;line-height:21px;color:{b.MUTED};margin-top:6px;{NUMS}">{esc(item["detail"])}</div>
      <div style="font-size:14px;line-height:21px;color:{b.TEAL};margin-top:8px;">
        <strong>What to do:</strong> {esc(item["action"])}
      </div>
    </td>
  </tr>
</table>"""


def button_html(url: str) -> str:
    """Teal button: about 260px on a computer, full width on a phone (same Fab Four trick)."""
    return f"""
<!--[if mso]><table role="presentation" align="center" cellpadding="0" cellspacing="0" border="0"><tr><td width="260"><![endif]-->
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


# ---------------------------------------------------------------------------
# The whole email
# ---------------------------------------------------------------------------

def build_email_html(results: dict, summary: dict) -> str:
    """Return the full HTML of the email as a string."""
    dashboard_url = os.getenv("DASHBOARD_URL", "http://localhost:8501")
    business = b.business_name()
    insights = summary["insights"][:MAX_INSIGHTS]
    warning = b.warning_text(results)

    # The first line of text an inbox shows next to the subject ("preheader"). Hidden in the email.
    preheader = f"{b.aed(results['total_sales'])} this week. " + (insights[0]["title"] + "." if insights else "")

    cards = "".join(insight_card_html(i) for i in insights)

    return f"""<!DOCTYPE html>
<html lang="en" xmlns="http://www.w3.org/1999/xhtml" xmlns:o="urn:schemas-microsoft-com:office:office">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="x-apple-disable-message-reformatting">
<meta name="color-scheme" content="light">
<title>Your weekly sales report</title>
<!--[if mso]><noscript><xml><o:OfficeDocumentSettings><o:PixelsPerInch>96</o:PixelsPerInch></o:OfficeDocumentSettings></xml></noscript><![endif]-->
</head>
<body style="margin:0;padding:0;background-color:{b.BACKGROUND};-webkit-text-size-adjust:100%;">
<div style="display:none;max-height:0;overflow:hidden;mso-hide:all;font-size:1px;line-height:1px;color:{b.BACKGROUND};">{esc(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="{b.BACKGROUND}" style="background-color:{b.BACKGROUND};">
  <tr><td align="center" style="padding:28px 12px 36px 12px;">
    <!--[if mso]><table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->
    <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px;">

      <!-- Header: wordmark, title, week -->
      <tr><td style="padding:0 5px 20px 5px;font-family:{FONT};">
        <div style="font-size:15px;line-height:20px;font-weight:bold;color:{b.TEAL};letter-spacing:0.2px;">Weeklix</div>
        <div style="font-size:24px;line-height:32px;font-weight:bold;color:{b.INK};margin-top:18px;">Your weekly sales report</div>
        <div style="font-size:14px;line-height:20px;color:{b.MUTED};margin-top:4px;">{esc(b.week_label(results))}{(" &middot; " + esc(b.business_name(""))) if b.business_name("") else ""}</div>
      </td></tr>

      <!-- KPI cards -->
      <tr><td style="padding:0;">{kpi_row_html(b.kpi_cards(results))}</td></tr>

      <!-- Warning note (only when last week was unusual) -->
      {f'<tr><td style="padding:0 5px;">{warning_html(warning)}</td></tr>' if warning else ''}

      <!-- Insight cards -->
      <tr><td style="padding:28px 5px 4px 5px;font-family:{FONT};">
        <div style="font-size:17px;line-height:24px;font-weight:bold;color:{b.INK};margin-bottom:12px;">What needs your attention</div>
        {cards}
      </td></tr>

      <!-- Button -->
      <tr><td align="center" style="padding:12px 5px 8px 5px;">{button_html(dashboard_url)}</td></tr>

      <!-- Footer -->
      <tr><td style="padding:28px 5px 0 5px;border-top:0;font-family:{FONT};font-size:12px;line-height:18px;color:{b.FAINT};text-align:center;">
        Prepared by Weeklix for {esc(business)} &middot; Reply to this email with questions.
      </td></tr>

    </table>
    <!--[if mso]></td></tr></table><![endif]-->
  </td></tr>
</table>
</body>
</html>"""


def plain_text_version(results: dict, summary: dict) -> str:
    """A plain-text copy, for email apps that don't show HTML (and for spam filters)."""
    warning = b.warning_text(results)
    lines = [f"Your weekly sales report - {b.week_label(results)} - {b.business_name()}", ""]
    for card in b.kpi_cards(results):
        lines.append(f"{card['label']}: {card['value']} ({card['pill']['text']})")
    if warning:
        lines += ["", f"Note: {warning}"]
    lines += ["", as_text(summary), "", f"Open your dashboard: {os.getenv('DASHBOARD_URL', 'http://localhost:8501')}"]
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


def email_subject(results: dict) -> str:
    return f"Your weekly sales: {b.aed(results['total_sales'])} ({b.week_label(results)})"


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
        send_email(email_html, email_subject(results), plain_text_version(results, summary))
