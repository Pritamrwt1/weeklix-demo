"""
Weeklix - Step 2: Read the client's sales data.

Works two ways:
  1. A local file (CSV or Excel)       -> python read_data.py sample_sales.csv
  2. A Google Sheet shared by link      -> python read_data.py "https://docs.google.com/spreadsheets/d/....../edit"

For option 2, the sheet must be shared as "Anyone with the link can view".
(Later, for real clients, we'll switch to the Google Sheets API so sheets can stay private.)
"""
import re
import sys
import pandas as pd


def google_sheet_to_csv_url(url: str) -> str:
    """Turn a normal Google Sheets link into a direct CSV download link."""
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", url)
    if not match:
        raise ValueError("This doesn't look like a Google Sheets link.")
    sheet_id = match.group(1)
    gid = re.search(r"[#&?]gid=(\d+)", url)
    tab = f"&gid={gid.group(1)}" if gid else ""
    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv{tab}"


def read_data(source: str) -> pd.DataFrame:
    """Read data from a Google Sheet link or a local CSV/Excel file.
    Everything is read as text, because cleaning happens in Step 3."""
    if "docs.google.com/spreadsheets" in source:
        df = pd.read_csv(google_sheet_to_csv_url(source), dtype=str)
    elif source.lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(source, dtype=str)
    else:
        df = pd.read_csv(source, dtype=str)
    return df


def quick_report(df: pd.DataFrame) -> None:
    """Print a quick health check, so we can see how messy the data is."""
    print(f"\nRows: {len(df)}   Columns: {len(df.columns)}")
    print(f"Columns: {list(df.columns)}\n")
    print("First 5 rows:")
    print(df.head().to_string(index=False))
    print("\nEmpty cells per column:")
    print(df.isna().sum().to_string())
    print(f"\nExact duplicate rows: {df.duplicated().sum()}")


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else "sample_sales.csv"
    data = read_data(source)
    quick_report(data)
