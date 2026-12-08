"""
Weeklix - Step 3: Clean the messy sales data.

Input : the raw table from read_data.py (every column is text).
Output: a clean pandas DataFrame with these columns:
        date, product, category, qty, unit_price, amount, customer, payment, is_refund

Run on its own to see the cleaning log:
    python clean_data.py "Weeklix sample sales.csv"
"""
import difflib
import re
import sys
from collections import Counter

import pandas as pd

from read_data import read_data

# Every shop names its columns differently ("Qty", "Quantity Sold", "Units"...).
# For each column we need, these are the names we recognise. They are written in lowercase
# without spaces or symbols, because we simplify the sheet's headers the same way
# ("Invoice Date" -> "invoicedate", "Cat." -> "cat").
COLUMN_SYNONYMS = {
    "date":       ["date", "invoicedate", "billdate", "orderdate", "saledate", "salesdate",
                   "transactiondate", "txndate", "day"],
    "product":    ["product", "productname", "item", "itemname", "itemdescription", "description",
                   "sku", "article", "goods"],
    "category":   ["category", "cat", "productcategory", "itemcategory", "group", "itemgroup",
                   "productgroup", "department", "type"],
    "qty":        ["qty", "quantity", "quantitysold", "qtysold", "units", "unitssold", "pcs",
                   "pieces", "nos", "count"],
    "unit_price": ["unitprice", "price", "rate", "sellingprice", "priceperunit", "unitrate",
                   "unitcost", "mrp"],
    "amount":     ["amount", "amt", "total", "totalamount", "linetotal", "value", "netamount",
                   "salesamount", "salesvalue", "invoicevalue", "subtotal", "sales"],
    "customer":   ["customer", "customername", "party", "partyname", "client", "clientname",
                   "buyer", "account", "accountname", "shop"],
    "payment":    ["paymentmode", "payment", "paymentmethod", "paymenttype", "mode", "paidby",
                   "terms"],
}
REQUIRED = ["date", "product"]          # without these we can't do anything
NUMBERS = ["qty", "unit_price", "amount"]  # we need at least 2 of these 3

# Text that really means "no value".
MISSING_MARKERS = {"", "#N/A", "N/A", "NA", "NAN", "NONE", "NULL", "-"}

# If Qty x Price differs from Amount by more than this share, we trust Qty x Price.
# (Small differences are normal: the unit price in the sheet is rounded.)
AMOUNT_TOLERANCE = 0.02  # 2%


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def is_missing(value) -> bool:
    """True if a cell is empty or holds a 'no value' marker like #N/A."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return True
    return str(value).strip().upper() in MISSING_MARKERS


def to_number(value):
    """Turn text like 'AED 1,900.80' into 1900.8. Returns None if it isn't a number."""
    if is_missing(value):
        return None
    text = str(value).upper().replace("AED", "").replace(",", "").strip()
    try:
        return float(text)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Column mapping: work out which column in the sheet is which
# ---------------------------------------------------------------------------

def simplify_header(name) -> str:
    """'Invoice Date' -> 'invoicedate',  'Cat.' -> 'cat',  ' Qty ' -> 'qty'."""
    return re.sub(r"[^a-z]", "", str(name).lower())


def map_columns(headers, verbose: bool = True) -> dict:
    """Decide which sheet column means date, product, qty, etc.

    Returns {our_name: sheet_column}, e.g. {"date": "Invoice Date", "product": "Item", ...}

    Round 1: exact matches   ("Rate" -> unit_price, because "rate" is in its list).
    Round 2: partial matches ("Item Rate (AED)" contains "rate"). The longest matching
             word wins, so "Product Category" goes to category, not product.
    Each sheet column is used only once.
    """
    simple = {h: simplify_header(h) for h in headers}
    mapping = {}

    # Round 1: exact matches.
    for field, names in COLUMN_SYNONYMS.items():
        for header, s in simple.items():
            if s in names and header not in mapping.values():
                mapping[field] = header
                break

    # Round 2: partial matches, trying the longest (most specific) words first.
    candidates = sorted(((len(word), field, word) for field, names in COLUMN_SYNONYMS.items()
                         for word in names), reverse=True)
    for _, field, word in candidates:
        if field in mapping or len(word) < 3:
            continue
        for header, s in simple.items():
            if header not in mapping.values() and word in s:
                mapping[field] = header
                break

    if verbose:
        print("\n=== Column mapping ===")
        for field in COLUMN_SYNONYMS:
            print(f"  {field:<11} <- {mapping[field]!r}" if field in mapping
                  else f"  {field:<11} <- (not found)")
        unused = [h for h in headers if h not in mapping.values()]
        if unused:
            print(f"  ignored columns: {unused}")

    # Stop early, with a clear message, if the sheet is missing something essential.
    missing = [f for f in REQUIRED if f not in mapping]
    if missing:
        raise ValueError(f"Could not find a column for: {missing}. Columns in the sheet: {list(headers)}")
    if sum(f in mapping for f in NUMBERS) < 2:
        raise ValueError(f"Need at least two of Qty / Price / Amount. Columns in the sheet: {list(headers)}")
    return mapping


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------

def parse_date_parts(text: str):
    """Read one date string.

    Returns (date, backup_date):
      - date        = our best reading (day-first when the format is ambiguous)
      - backup_date = the month-first reading, ONLY for ambiguous dates like 05/10/2026
    Returns (None, None) if the text isn't a date we understand.
    """
    text = str(text).strip()

    # Some sheets add a time: "2026-09-14 00:00:00" -> keep only the date part.
    text = re.sub(r"[ T]\d{1,2}:\d{2}(:\d{2})?$", "", text)

    # 2026-09-14 or 2026/09/14  (year first: never ambiguous)
    match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
    if match:
        year, month, day = (int(x) for x in match.groups())
        return make_date(year, month, day), None

    # 14-Sep-26, 14 Sep 2026, Sep 14, 2026  (month written as a word: never ambiguous)
    if re.search(r"[A-Za-z]{3}", text):
        for fmt in ("%d-%b-%y", "%d-%b-%Y", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d %b %y"):
            date = pd.to_datetime(text, format=fmt, errors="coerce")
            if pd.notna(date):
                return date, None
        return None, None

    # 14/09/2026, 09/14/2026, 14.09.2026, 14-09-2026  (could be day/month or month/day)
    match = re.fullmatch(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})", text)
    if match:
        a, b, year = (int(x) for x in match.groups())
        day_first = make_date(year, month=b, day=a)
        month_first = make_date(year, month=a, day=b)
        if a > 12:  # e.g. 14/09/2026 -> must be day-first
            return day_first, None
        if b > 12:  # e.g. 09/14/2026 -> must be month-first
            return month_first, None
        return day_first, month_first  # ambiguous: prefer day-first, keep a backup

    return None, None


def make_date(year, month, day):
    """Build a date, or return None if it doesn't exist (like 31 February)."""
    try:
        return pd.Timestamp(year=year, month=month, day=day)
    except ValueError:
        return None


def parse_dates(raw_dates: pd.Series, log: Counter) -> pd.Series:
    """Parse a whole column of mixed-format dates.

    Ambiguous dates (like 05/10/2026) are read day-first. But some rows in real
    sheets are typed US-style, so as a safety check: if the day-first reading falls
    OUTSIDE the period covered by the clear, unambiguous dates, and the month-first
    reading falls inside it, we use month-first instead.
    """
    parsed = [parse_date_parts(value) for value in raw_dates]

    # The date range we are confident about (from unambiguous dates only).
    sure_dates = [d for d, backup in parsed if d is not None and backup is None]
    if sure_dates:
        first_day, last_day = min(sure_dates), max(sure_dates)

    result = []
    for date, backup in parsed:
        if backup is not None and not sure_dates:  # nothing to compare with: just use day-first
            log["ambiguous dates read day-first"] += 1
        elif backup is not None:  # ambiguous date
            day_first_ok = first_day <= date <= last_day
            month_first_ok = first_day <= backup <= last_day
            if not day_first_ok and month_first_ok:
                date = backup
                log["ambiguous dates read month-first (day-first was outside the data period)"] += 1
            else:
                log["ambiguous dates read day-first"] += 1
        result.append(date)

    return pd.Series(result, index=raw_dates.index, dtype="datetime64[ns]")


# ---------------------------------------------------------------------------
# Product names
# ---------------------------------------------------------------------------

def name_key(name: str) -> str:
    """A 'fingerprint' for a product name: lowercase, no spaces.
    'FeahBody Spray 200ml' and 'FEAH BODY SPRAY 200ML' both become 'feahbodyspray200ml'."""
    return re.sub(r"\s+", "", name).lower()


def standardize_products(names: pd.Series, log: Counter) -> pd.Series:
    """Merge spelling variants of the same product into one clean name."""
    # 1) Trim spaces and squash double spaces.
    tidy = names.str.strip().str.replace(r"\s+", " ", regex=True)

    # 2) Group names by their fingerprint, and count how often each spelling is used.
    spellings_by_key = {}
    for name in tidy:
        spellings_by_key.setdefault(name_key(name), Counter())[name] += 1

    # 3) Small typos (e.g. 'Feeh Body Spray') give a different fingerprint.
    #    Merge a rare fingerprint into a much more common, very similar one.
    key_counts = {key: sum(c.values()) for key, c in spellings_by_key.items()}
    common_keys = [k for k, n in key_counts.items() if n >= 5]
    merge_into = {}
    for key, count in key_counts.items():
        if count < 5:
            close = difflib.get_close_matches(key, common_keys, n=1, cutoff=0.9)
            if close and close[0] != key:
                merge_into[key] = close[0]

    # 4) The clean name for each group = its most common spelling
    #    (written with normal spacing, e.g. 'Feah Body Spray 200ml').
    def best_spelling(key):
        key = merge_into.get(key, key)
        spellings = spellings_by_key[key]
        # Prefer spellings that are not ALL CAPS and that have spaces.
        ranked = sorted(spellings.items(),
                        key=lambda item: (item[0].isupper(), -item[0].count(" "), -item[1]))
        return ranked[0][0]

    clean = tidy.map(lambda name: best_spelling(name_key(name)))
    log["product names fixed (spaces, case, typos)"] += int((clean != names).sum())
    return clean


# ---------------------------------------------------------------------------
# The main cleaning function
# ---------------------------------------------------------------------------

def clean_data(raw: pd.DataFrame, verbose: bool = True) -> pd.DataFrame:
    """Clean the raw sales table and (optionally) print a cleaning log."""
    log = Counter()  # counts what we fixed / dropped, for the log at the end
    rows_in = len(raw)

    # --- 0. Work out which column is which, and rename to our short names ----
    mapping = map_columns(list(raw.columns), verbose=verbose)
    df = pd.DataFrame({field: raw[column] for field, column in mapping.items()})
    for field in COLUMN_SYNONYMS:            # columns the sheet doesn't have -> empty
        if field not in df.columns:
            df[field] = pd.Series([None] * len(raw), index=raw.index, dtype=object)
    df = df[list(COLUMN_SYNONYMS)]           # same column order every time

    # --- 1. Drop exact duplicate rows (same text in every column) -----------
    duplicates = df.duplicated()
    log["DROPPED: exact duplicate rows"] = int(duplicates.sum())
    df = df[~duplicates]

    # --- 2. Turn every 'no value' marker into a real empty value -------------
    df = df.apply(lambda col: col.map(lambda v: None if is_missing(v) else str(v).strip()))

    # --- 3. Drop empty rows and junk rows (TOTAL lines, notes) ---------------
    def junk_reason(row):
        if row.isna().all():
            return "empty rows"
        first_cell = str(row["date"] or "").lower()
        if row["product"] is None:  # no product = not a sale
            if "total" in first_cell:
                return "TOTAL rows"
            return "note / text rows"
        return None

    reasons = df.apply(junk_reason, axis=1)
    for reason, count in reasons.value_counts().items():
        log[f"DROPPED: {reason}"] = int(count)
    df = df[reasons.isna()].copy()

    # --- 4. Dates -------------------------------------------------------------
    df["date"] = parse_dates(df["date"], log)
    bad_dates = df["date"].isna()
    log["DROPPED: unreadable dates"] = int(bad_dates.sum())
    df = df[~bad_dates].copy()

    # --- 5. Numbers: strip 'AED' and commas -----------------------------------
    for col in ["qty", "unit_price", "amount"]:
        had_text = df[col].fillna("").str.contains(r"AED|,", case=False)
        log["numbers cleaned ('AED' or commas removed)"] += int(had_text.sum())
        df[col] = df[col].map(to_number).astype(float)

    # --- 6. Fill a missing Qty / Price / Amount from the other two -----------
    #        amount = qty x price   ->   qty = amount / price   ->   price = amount / qty
    fill_qty = df["qty"].isna() & df["unit_price"].notna() & df["amount"].notna() & (df["unit_price"] != 0)
    df.loc[fill_qty, "qty"] = (df.loc[fill_qty, "amount"] / df.loc[fill_qty, "unit_price"]).round()
    log["missing Qty filled (Amount / Price)"] = int(fill_qty.sum())

    fill_price = df["unit_price"].isna() & df["qty"].notna() & df["amount"].notna() & (df["qty"] != 0)
    df.loc[fill_price, "unit_price"] = (df.loc[fill_price, "amount"] / df.loc[fill_price, "qty"]).round(2)
    log["missing Price filled (Amount / Qty)"] = int(fill_price.sum())

    fill_amount = df["amount"].isna() & df["qty"].notna() & df["unit_price"].notna()
    df.loc[fill_amount, "amount"] = (df.loc[fill_amount, "qty"] * df.loc[fill_amount, "unit_price"]).round(2)
    log["missing Amount filled (Qty x Price)"] = int(fill_amount.sum())

    # Rows where two of the three numbers are missing can't be rescued.
    unusable = df[["qty", "unit_price", "amount"]].isna().any(axis=1)
    log["DROPPED: too many missing numbers to fix"] = int(unusable.sum())
    df = df[~unusable].copy()

    # --- 7. Fix amounts that don't match Qty x Price --------------------------
    expected = (df["qty"] * df["unit_price"]).round(2)
    gap = (expected - df["amount"]).abs()
    wrong = gap > (expected.abs() * AMOUNT_TOLERANCE + 0.01)
    df.loc[wrong, "amount"] = expected[wrong]
    log["wrong Amounts corrected to Qty x Price"] = int(wrong.sum())

    # --- 8. Product names and categories -------------------------------------
    df["product"] = standardize_products(df["product"], log)

    if "category" not in mapping:
        log["no category column: everything marked 'Uncategorized'"] = len(df)
    df["category"] = df["category"].astype("string").str.strip().str.title().astype(object)
    df.loc[df["category"].isna(), "category"] = None
    # Each product's usual category = the one it appears with most often.
    usual_category = (df.dropna(subset=["category"])
                        .groupby("product")["category"]
                        .agg(lambda cats: cats.mode().iloc[0]))
    missing_cat = df["category"].isna()
    df.loc[missing_cat, "category"] = df.loc[missing_cat, "product"].map(usual_category)
    log["missing categories filled from the product"] = int(df.loc[missing_cat, "category"].notna().sum())
    df["category"] = df["category"].fillna("Uncategorized")

    # --- 9. Customers and payment modes --------------------------------------
    df["customer"] = df["customer"].astype("string").str.strip().fillna("Unknown").astype(object)
    payment = df["payment"].astype("string").str.strip().str.title()
    log["payment modes tidied (e.g. 'CREDIT' -> 'Credit')"] = int((payment != df["payment"]).fillna(False).sum())
    df["payment"] = payment.fillna("Unknown").astype(object)

    # --- 10. Refunds: keep them, but flag them -------------------------------
    df["is_refund"] = (df["qty"] < 0) | (df["payment"] == "Refund")
    log["refunds kept and flagged"] = int(df["is_refund"].sum())

    df["qty"] = df["qty"].astype(int)
    df = df.sort_values("date").reset_index(drop=True)

    if verbose:
        print_log(log, rows_in, len(df))
        refunds = df[df["is_refund"]]
        print(f"Refund rows after cleaning (all weeks): {len(refunds)}, "
              f"total AED {refunds['amount'].sum():,.2f}\n")
    return df


def print_log(log: Counter, rows_in: int, rows_out: int) -> None:
    """Print a short, readable summary of what the cleaning did."""
    print("\n=== Cleaning log ===")
    print(f"Rows in : {rows_in}")
    print(f"Rows out: {rows_out}  ({rows_in - rows_out} dropped)\n")
    print("Dropped:")
    for reason, count in log.items():
        if reason.startswith("DROPPED") and count:
            print(f"  - {count:>4}  {reason.replace('DROPPED: ', '')}")
    print("Fixed:")
    for reason, count in log.items():
        if not reason.startswith("DROPPED") and count:
            print(f"  - {count:>4}  {reason}")
    print()


if __name__ == "__main__":
    source = sys.argv[1] if len(sys.argv) > 1 else "Weeklix sample sales.csv"
    clean = clean_data(read_data(source))
    print(clean.head(10).to_string(index=False))
    print(f"\nProducts: {sorted(clean['product'].unique())}")
    print(f"Dates: {clean['date'].min().date()} to {clean['date'].max().date()}")
