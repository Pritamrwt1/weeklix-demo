"""
Weeklix - run everything in one go.

    python main.py                                   (uses the sample file)
    python main.py "my_sales.xlsx"                   (any CSV / Excel file)
    python main.py "https://docs.google.com/spreadsheets/d/..."   (a public Google Sheet)
    python main.py --send                            (also email the report via SMTP)
    python main.py --test                            (email a test copy to your own inbox)

Steps:
  1. read_data.py   -> read the raw sheet
  2. clean_data.py  -> fix the mess (prints a cleaning log)
  3. analyze.py     -> calculate the weekly numbers
  4. summary.py     -> short summary (Gemini, or a template if no API key)
  5. send_email.py  -> save weekly_report.html (and optionally send it)
  The dashboard is separate:  python -m streamlit run dashboard.py
"""
import os
import sys

from dotenv import load_dotenv

from analyze import analyze
from clean_data import clean_data
from read_data import read_data
from send_email import build_email_html, email_subject, plain_text_version, save_email, send_email
from summary import as_text, make_summary

load_dotenv()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    source = args[0] if args else os.getenv("DATA_SOURCE", "Weeklix sample sales.csv")

    print(f"1. Reading: {source}")
    raw = read_data(source)

    print("2. Cleaning...")
    clean = clean_data(raw)

    print("3. Analysing...")
    results = analyze(clean)
    print(f"   Week {results['week_start']} to {results['week_end']}: "
          f"AED {results['total_sales']:,.0f} from {results['orders']} orders")

    print("4. Writing the summary...")
    summary = make_summary(results)  # logs who wrote it: "[summary] Source: ..."
    print()
    print("   " + as_text(summary).replace("\n", "\n   ") + "\n")

    print("5. Building the email...")
    email_html = build_email_html(results, summary)
    print(f"   Saved: {save_email(email_html)}  (open it in your browser to preview)")
    if "--send" in sys.argv or "--test" in sys.argv:
        send_email(email_html, email_subject(results, summary), plain_text_version(results, summary),
                   test="--test" in sys.argv)

    print("\nDone! To see the dashboard, run:  python -m streamlit run dashboard.py")


if __name__ == "__main__":
    main()
