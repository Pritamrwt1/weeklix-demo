"""
Weeklix - Step 4: Turn clean sales data into a small set of numbers.

Pure pandas, no AI. The output is a plain dictionary of numbers and names,
which is ALL we send to the AI in summary.py (never the raw sales rows).

Weeks run Monday to Sunday.

Run on its own:
    python analyze.py "Weeklix sample sales.csv"
"""
import json
import sys

import pandas as pd

TOP_N = 3                 # how many top / bottom products to show
TOP_CUSTOMERS = 5         # how many top customers to show
TREND_WEEKS = 4           # "last month" = the last 4 weeks
NORMALLY_SELLS = 0.75     # a product "normally sells" if it sold in 75%+ of past weeks
MIN_CHANGE_PCT = 20       # only flag a product as growing / falling if it moved 20%+ ...
MIN_CHANGE_AED = 1000     # ... AND by at least AED 1,000 (stops alerts about tiny products)
UNUSUAL_WEEK = 20         # a week is "unusual" if it is 20%+ above/below the 4 weeks before it
SAFETY_WEEKS = 1.5        # minimum stock = 1.5 weeks of average sales (one week + a 50% buffer)
CUSTOMERS_TO_NAME = 3     # how many customers to name in an action
# Customers we can't phone or email, so we never suggest them in actions.
NOT_CONTACTABLE = {"Walk-in", "Unknown"}


def add_week_column(df: pd.DataFrame) -> pd.DataFrame:
    """Add a 'week' column = the Monday that starts each sale's week."""
    df = df.copy()
    df["week"] = df["date"].dt.to_period("W-SUN").dt.start_time
    return df


def latest_full_week(df: pd.DataFrame) -> pd.Timestamp:
    """The Monday of the most recent week that has all 7 days in the data.
    If the data ends on a Sunday, that week is complete. Otherwise we use the week before."""
    last_day = df["date"].max()
    week_start = last_day.to_period("W-SUN").start_time
    if last_day.dayofweek != 6:  # 6 = Sunday
        week_start -= pd.Timedelta(weeks=1)
    return week_start


def pct_change(new: float, old: float):
    """Percentage change from old to new, rounded. None if old is zero."""
    if old == 0:
        return None
    return round((new - old) / abs(old) * 100, 1)


def product_rows(series: pd.Series) -> list:
    """Turn a 'product -> sales' series into a list of small dictionaries."""
    return [{"product": name, "sales": round(float(value), 2)} for name, value in series.items()]


def regular_customers(df: pd.DataFrame) -> list:
    """Customers who bought something in most weeks (and that we can actually contact)."""
    sales = df[~df["is_refund"]]
    share_of_weeks = sales.groupby("customer")["week"].nunique() / sales["week"].nunique()
    regulars = share_of_weeks[share_of_weeks >= NORMALLY_SELLS].index
    return [c for c in regulars if c not in NOT_CONTACTABLE]


def spend_per_customer(df: pd.DataFrame, product: str, weeks, customers: list) -> pd.Series:
    """How much each customer spent on one product during the given weeks (0 if nothing)."""
    rows = df[(df["product"] == product) & df["week"].isin(weeks) & ~df["is_refund"]]
    return rows.groupby("customer")["amount"].sum().reindex(customers, fill_value=0)


def customers_to_offer(df, product, recent_weeks, regulars) -> dict:
    """For a GROWING product: which regular customers should we offer it to?

    First choice: regulars who bought NONE of it in the last 4 weeks.
    If every regular already buys it, we name the ones who bought the LEAST of it instead.
    """
    spend = spend_per_customer(df, product, recent_weeks, regulars)
    not_buying = spend[spend == 0]
    if len(not_buying):
        chosen, reason = not_buying, "bought none in the last 4 weeks"
    else:
        chosen, reason = spend.sort_values(), "bought the least in the last 4 weeks"
    return {
        "reason": reason,
        "customers": [{"customer": c, "spent_last_4_weeks": round(float(v), 2)}
                      for c, v in chosen.head(CUSTOMERS_TO_NAME).items()],
    }


def customers_who_stopped(df, product, recent_weeks, earlier_weeks, regulars) -> dict:
    """For a DROPPING product: which customers stopped (or cut back) buying it?

    First choice: customers who bought it in the 4 weeks before, but NOT in the last 4 weeks.
    If nobody stopped completely, we name the ones whose spending on it fell the most.
    """
    before = spend_per_customer(df, product, earlier_weeks, regulars)
    now = spend_per_customer(df, product, recent_weeks, regulars)
    stopped = before[(before > 0) & (now == 0)].sort_values(ascending=False)
    if len(stopped):
        chosen, reason = stopped.index, "stopped buying it (nothing in the last 4 weeks)"
    else:
        fall = (before - now)
        chosen, reason = fall[fall > 0].sort_values(ascending=False).index, "cut back the most"
    return {
        "reason": reason,
        "customers": [{"customer": c,
                       "spent_previous_4_weeks": round(float(before[c]), 2),
                       "spent_last_4_weeks": round(float(now[c]), 2)}
                      for c in list(chosen)[:CUSTOMERS_TO_NAME]],
    }


def minimum_stock(df: pd.DataFrame, product: str) -> dict:
    """Suggest a minimum stock level from the average units sold per week.
    We only average the weeks that HAD sales, so a stock-out week doesn't pull the average down."""
    units = df[(df["product"] == product) & ~df["is_refund"]].groupby("week")["qty"].sum()
    avg_units = float(units[units > 0].mean())
    suggested = int(-(-avg_units * SAFETY_WEEKS // 10) * 10)  # round UP to the nearest 10
    return {"average_weekly_units": round(avg_units), "suggested_minimum_stock_units": suggested}


def analyze(df: pd.DataFrame, week_start=None) -> dict:
    """Calculate the weekly numbers. Returns a dictionary.

    week_start: the Monday of the week to report on. Leave it empty for the latest full week
    (the dashboard's Week slicer passes an earlier one)."""
    df = add_week_column(df)

    this_week = pd.Timestamp(week_start) if week_start is not None else latest_full_week(df)
    last_week = this_week - pd.Timedelta(weeks=1)
    df = df[df["week"] <= this_week]  # ignore any unfinished week at the end

    now = df[df["week"] == this_week]
    before = df[df["week"] == last_week]

    # A table: one row per product, one column per week, cells = sales (AED).
    # Weeks with no sales get 0, which is how we spot possible stock-outs.
    all_weeks = pd.date_range(df["week"].min(), this_week, freq="7D")
    weekly = (df.pivot_table(index="product", columns="week", values="amount",
                             aggfunc="sum", fill_value=0)
                .reindex(columns=all_weeks, fill_value=0))

    sales_now = weekly[this_week]
    sales_before = weekly[last_week]

    # --- Headline numbers ----------------------------------------------------
    total_now = float(now["amount"].sum())
    total_before = float(before["amount"].sum())
    orders_now = int((~now["is_refund"]).sum())  # each sale line counts as one order
    orders_before = int((~before["is_refund"]).sum())

    # --- Fair comparison: this week vs a "normal" week -------------------------
    # Comparing with last week alone can mislead (e.g. if last week had a stock-out).
    # So we also compare with the AVERAGE of the previous 4 weeks.
    weekly_total = weekly.sum()
    prev_4 = weekly_total[all_weeks[-1 - TREND_WEEKS:-1]]   # the 4 weeks before this week
    avg_prev_4 = float(prev_4.mean()) if len(prev_4) else 0.0

    # Was last week itself unusual? Compare it with the 4 weeks before IT.
    before_last = weekly_total[all_weeks[-2 - TREND_WEEKS:-2]]
    normal_before_last = float(before_last.mean()) if len(before_last) else 0.0
    last_week_vs_normal = pct_change(total_before, normal_before_last)
    last_week_unusual = last_week_vs_normal is not None and abs(last_week_vs_normal) >= UNUSUAL_WEEK

    # --- Top and bottom products this week ----------------------------------
    ranked = sales_now.sort_values(ascending=False)
    top_products = product_rows(ranked.head(TOP_N))
    bottom_products = product_rows(ranked.tail(TOP_N).sort_values())

    # --- Biggest gainers and losers vs last week (in AED) -------------------
    change = (sales_now - sales_before).sort_values()

    def change_rows(products):
        return [{
            "product": p,
            "this_week": round(float(sales_now[p]), 2),
            "last_week": round(float(sales_before[p]), 2),
            "change": round(float(change[p]), 2),
            "change_pct": pct_change(sales_now[p], sales_before[p]),
        } for p in products]

    def meaningful(new, old):
        """A change worth telling the owner about: big in AED AND big in %."""
        pct = pct_change(new, old)
        big_pct = pct is None or abs(pct) >= MIN_CHANGE_PCT  # None = it sold nothing before
        return abs(new - old) >= MIN_CHANGE_AED and big_pct

    worth_it = [p for p in change.index if meaningful(sales_now[p], sales_before[p])]
    gainers = change_rows([p for p in change.index[::-1] if p in worth_it and change[p] > 0][:TOP_N])
    losers = change_rows([p for p in change.index if p in worth_it and change[p] < 0][:TOP_N])

    # --- Monthly trend: last 4 weeks vs the 4 weeks before ------------------
    recent_weeks = all_weeks[-TREND_WEEKS:]
    earlier_weeks = all_weeks[-2 * TREND_WEEKS:-TREND_WEEKS]
    recent = weekly[recent_weeks].sum(axis=1)
    earlier = weekly[earlier_weeks].sum(axis=1)
    month_trend = pd.DataFrame({"last_4_weeks": recent, "previous_4_weeks": earlier})
    month_trend["change_pct"] = [pct_change(r, e) for r, e in zip(recent, earlier)]
    month_trend = month_trend.dropna().sort_values("change_pct")

    def trend_rows(rows):
        return [{
            "product": p,
            "last_4_weeks": round(float(r["last_4_weeks"]), 2),
            "previous_4_weeks": round(float(r["previous_4_weeks"]), 2),
            "change_pct": r["change_pct"],
        } for p, r in rows.iterrows()]

    # Only call it a trend if it moved by at least 20% AND at least AED 1,000.
    big_enough = (month_trend["last_4_weeks"] - month_trend["previous_4_weeks"]).abs() >= MIN_CHANGE_AED
    growing = trend_rows(month_trend[big_enough & (month_trend["change_pct"] >= MIN_CHANGE_PCT)]
                         .iloc[::-1].head(TOP_N))
    declining = trend_rows(month_trend[big_enough & (month_trend["change_pct"] <= -MIN_CHANGE_PCT)]
                           .head(TOP_N))

    # --- Possible stock-outs -------------------------------------------------
    # A product "normally sells" if it had sales in most weeks.
    # Then any week with ZERO sales (this week or in the last 4) is suspicious.
    weeks_with_sales = (weekly > 0).mean(axis=1)
    regular_products = weeks_with_sales[weeks_with_sales >= NORMALLY_SELLS].index
    avg_weekly = weekly.mean(axis=1)

    zero_this_week = [
        {"product": p, "usual_weekly_sales": round(float(avg_weekly[p]), 2), **minimum_stock(df, p)}
        for p in regular_products if sales_now[p] <= 0
    ]
    zero_recent_weeks = [
        {
            "product": p,
            "week_with_no_sales": week.strftime("%d %b %Y"),
            "usual_weekly_sales": round(float(avg_weekly[p]), 2),
            "sales_this_week": round(float(sales_now[p]), 2),
            **minimum_stock(df, p),
        }
        for p in regular_products for week in recent_weeks if weekly.loc[p, week] <= 0
    ]

    # Which products had NO sales last week? These explain an unusually low last week.
    stockouts_last_week = [p for p in regular_products if sales_before[p] <= 0]

    # --- Specific actions: which customers to call -----------------------------
    regular_custs = regular_customers(df)
    stocked_out = {s["product"] for s in zero_this_week + zero_recent_weeks}
    # A product that "grew" only because it was out of stock before isn't really growing.
    growing = [g for g in growing if g["product"] not in stocked_out]
    for g in growing:
        g["offer_to"] = customers_to_offer(df, g["product"], recent_weeks, regular_custs)
    for d in declining:
        d["lost_customers"] = customers_who_stopped(df, d["product"], recent_weeks,
                                                    earlier_weeks, regular_custs)

    # --- Top customers this week --------------------------------------------
    customers = (now.groupby("customer")
                    .agg(sales=("amount", "sum"), orders=("is_refund", lambda r: int((~r).sum())))
                    .sort_values("sales", ascending=False)
                    .head(TOP_CUSTOMERS))
    top_customers = [{"customer": c, "sales": round(float(r["sales"]), 2), "orders": int(r["orders"])}
                     for c, r in customers.iterrows()]

    # --- Refunds this week ---------------------------------------------------
    refunds = now[now["is_refund"]]
    all_refunds = df[df["is_refund"]]  # across every week, for context

    # --- Category split this week -------------------------------------------
    categories = now.groupby("category")["amount"].sum().sort_values(ascending=False)

    return {
        "currency": "AED",
        "week_start": this_week.strftime("%d %b %Y"),
        "week_end": (this_week + pd.Timedelta(days=6)).strftime("%d %b %Y"),
        "previous_week_start": last_week.strftime("%d %b %Y"),
        "total_sales": round(total_now, 2),
        "previous_week_sales": round(total_before, 2),
        "sales_change": round(total_now - total_before, 2),
        "sales_change_pct": pct_change(total_now, total_before),
        "average_previous_4_weeks": round(avg_prev_4, 2),
        "change_vs_4_week_average_pct": pct_change(total_now, avg_prev_4),
        "last_week_was_unusual": last_week_unusual,
        "last_week_vs_its_normal_pct": last_week_vs_normal,
        "products_out_of_stock_last_week": stockouts_last_week,
        "orders": orders_now,
        "previous_week_orders": orders_before,
        "average_order_value": round(total_now / orders_now, 2) if orders_now else 0,
        "previous_average_order_value": round(total_before / orders_before, 2) if orders_before else 0,
        "refunds_count": int(len(refunds)),
        "refunds_amount": round(float(refunds["amount"].sum()), 2),
        "refunds_all_weeks_count": int(len(all_refunds)),
        "refunds_all_weeks_amount": round(float(all_refunds["amount"].sum()), 2),
        "top_products": top_products,
        "bottom_products": bottom_products,
        "biggest_gainers_vs_last_week": gainers,
        "biggest_losers_vs_last_week": losers,
        "growing_over_last_4_weeks": growing,
        "declining_over_last_4_weeks": declining,
        "possible_stockouts_this_week": zero_this_week,
        "zero_sales_weeks_last_4_weeks": zero_recent_weeks,
        "top_customers": top_customers,
        "category_sales": {c: round(float(v), 2) for c, v in categories.items()},
        "weekly_totals": {w.strftime("%d %b"): round(float(v), 2) for w, v in weekly_total.items()},
    }


if __name__ == "__main__":
    from clean_data import clean_data
    from read_data import read_data

    source = sys.argv[1] if len(sys.argv) > 1 else "Weeklix sample sales.csv"
    results = analyze(clean_data(read_data(source), verbose=False))
    print(json.dumps(results, indent=2))
