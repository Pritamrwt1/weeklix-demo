"""
Weeklix - Step 7: Build the weekly report email.

- Always saves the email as weekly_report.html (open it in your browser to preview).
- Optionally sends it with SMTP, using the settings in your .env file.

The email is kept short on purpose: header cards, up to 5 bullets, one button.

Email apps (Gmail, Outlook...) ignore most modern CSS, so this HTML uses simple
tables and inline styles. The three header cards are "inline-block" boxes: side by
side on a computer, and they stack on top of each other on a narrow phone screen.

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

from summary import MAX_BULLETS

load_dotenv()

OUTPUT_FILE = "weekly_report.html"
BLUE, GREEN, RED, GREY = "#257de0", "#008a17", "#c0392b", "#666666"


def aed(value: float) -> str:
    return f"AED {value:,.0f}"


def change_text(pct):
    """+58.3 -> ('▲ 58%', green).  -12 -> ('▼ 12%', red)."""
    if pct is None:
        return "-", GREY
    if pct >= 0:
        return f"&#9650; {pct:.0f}%", GREEN   # &#9650; is the ▲ symbol
    return f"&#9660; {abs(pct):.0f}%", RED     # &#9660; is the ▼ symbol


def header_card(label: str, value: str, note: str, value_color: str = "#191919") -> str:
    """One of the small number cards at the top of the email."""
    return f"""<div class="card" style="display:inline-block;vertical-align:top;width:100%;max-width:170px;margin:4px;">
  <div style="background:#f4f7fb;border-radius:8px;padding:14px 10px;text-align:center;">
    <div style="font-size:12px;color:{GREY};text-transform:uppercase;letter-spacing:.5px;">{label}</div>
    <div style="font-size:24px;font-weight:bold;color:{value_color};margin-top:4px;">{value}</div>
    <div style="font-size:12px;color:{GREY};margin-top:2px;">{note}</div>
  </div>
</div>"""


def build_email_html(results: dict, summary: dict) -> str:
    """Return the full HTML of the email as a string."""
    dashboard_url = os.getenv("DASHBOARD_URL", "http://localhost:8501")

    # --- Header cards: this week's sales + the fair comparison -----------------
    week_change, week_color = change_text(results["sales_change_pct"])
    avg_change, avg_color = change_text(results["change_vs_4_week_average_pct"])
    cards = (
        header_card("Sales this week", aed(results["total_sales"]), f"{results['orders']} orders")
        + header_card("vs last week", week_change, aed(results["previous_week_sales"]), week_color)
        + header_card("vs a normal week", avg_change,
                      f"4-week avg {aed(results['average_previous_4_weeks'])}", avg_color)
    )

    # If last week was unusual, say why right under the cards, so "+58%" isn't misread.
    note = ""
    if results["last_week_was_unusual"]:
        stockouts = results["products_out_of_stock_last_week"]
        if stockouts and results["last_week_vs_its_normal_pct"] < 0:
            reason = (f"Last week was low because {html.escape(', '.join(stockouts))} "
                      f"{'was' if len(stockouts) == 1 else 'were'} out of stock")
        else:
            reason = "Last week was unusual"
        note = (f'<div style="font-size:13px;color:#7a5a00;background:#fff7e0;border-radius:6px;'
                f'padding:8px 12px;margin:8px 4px 0 4px;text-align:left;">'
                f'&#9888; {reason}, so the &ldquo;normal week&rdquo; comparison is the fairer one.</div>')

    # --- Summary bullets (max 5). "Action: ..." is in bold so it stands out. ---
    items = ""
    for bullet in summary["bullets"][:MAX_BULLETS]:
        text = html.escape(bullet)
        if "Action:" in text:
            what, action = text.split("Action:", 1)
            text = f'{what}<br><strong style="color:{BLUE};">Action:</strong> <strong>{action.strip()}</strong>'
        items += f'<li style="margin-bottom:12px;">{text}</li>'

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Your weekly sales report</title>
<style>
  /* Phones: less padding, cards full width. Email apps that ignore this still look fine. */
  @media (max-width: 480px) {{
    .pad {{ padding-left: 16px !important; padding-right: 16px !important; }}
    .card {{ max-width: 100% !important; margin: 4px 0 !important; }}
  }}
</style>
</head>
<body style="margin:0;padding:0;background:#eef1f5;font-family:Arial,Helvetica,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#eef1f5;padding:16px 0;">
    <tr><td align="center" style="padding:0 8px;">
      <table role="presentation" width="600" cellpadding="0" cellspacing="0"
             style="max-width:600px;width:100%;background:#ffffff;border-radius:10px;">

        <!-- Header -->
        <tr><td class="pad" style="background:{BLUE};padding:20px 28px;border-radius:10px 10px 0 0;">
          <div style="color:#ffffff;font-size:13px;opacity:.85;">WEEKLIX</div>
          <div style="color:#ffffff;font-size:22px;font-weight:bold;margin-top:4px;">Your weekly sales report</div>
          <div style="color:#ffffff;font-size:14px;margin-top:4px;">{results['week_start']} to {results['week_end']}</div>
        </td></tr>

        <!-- Header cards -->
        <tr><td class="pad" align="center" style="padding:18px 24px 4px 24px;">
          {cards}
          {note}
        </td></tr>

        <!-- Summary -->
        <tr><td class="pad" style="padding:14px 28px 0 28px;">
          <div style="font-size:17px;font-weight:bold;color:#191919;margin-bottom:10px;">What you need to know</div>
          <ul style="padding-left:20px;margin:0;font-size:15px;line-height:1.5;color:#333333;">{items}</ul>
        </td></tr>

        <!-- Button -->
        <tr><td class="pad" align="center" style="padding:12px 28px 28px 28px;">
          <table role="presentation" cellpadding="0" cellspacing="0"><tr>
            <td style="background:{BLUE};border-radius:6px;">
              <a href="{html.escape(dashboard_url)}"
                 style="display:inline-block;color:#ffffff;text-decoration:none;font-weight:bold;
                        font-size:16px;padding:14px 32px;">View full dashboard</a>
            </td>
          </tr></table>
        </td></tr>

      </table>
    </td></tr>
  </table>
</body>
</html>"""


def save_email(email_html: str, path: str = OUTPUT_FILE) -> str:
    """Save the email to a file and return the file path."""
    with open(path, "w", encoding="utf-8") as file:
        file.write(email_html)
    return path


def send_email(email_html: str, subject: str) -> None:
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
    message.attach(MIMEText("Your weekly sales report is ready. Please view this email in HTML.", "plain"))
    message.attach(MIMEText(email_html, "html"))

    with smtplib.SMTP(host, port, timeout=30) as server:
        server.starttls()             # encrypt the connection
        server.login(user, password)
        server.sendmail(sender, [a.strip() for a in to.split(",")], message.as_string())
    print(f"Email sent to {to}")


def email_subject(results: dict) -> str:
    return f"Your weekly sales: {aed(results['total_sales'])} ({results['week_start']} to {results['week_end']})"


if __name__ == "__main__":
    from analyze import analyze
    from clean_data import clean_data
    from read_data import read_data
    from summary import make_summary

    args = [a for a in sys.argv[1:] if a != "--send"]
    source = args[0] if args else "Weeklix sample sales.csv"
    results = analyze(clean_data(read_data(source), verbose=False))
    email_html = build_email_html(results, make_summary(results))
    print(f"Saved: {save_email(email_html)}")
    if "--send" in sys.argv:
        send_email(email_html, email_subject(results))
