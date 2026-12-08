# Weeklix demo

Weeklix sends small wholesalers a short weekly sales report by email.
This demo takes a messy sales sheet, cleans it, finds what matters, writes a plain-English
summary, and builds both an email and a dashboard.

## The files (one per step)

| File | What it does |
|---|---|
| `read_data.py` | Reads a CSV / Excel file or a public Google Sheet link (all columns as text). |
| `clean_data.py` | Fixes dates, product names, numbers, missing values; drops duplicates and junk rows; flags refunds. Prints a cleaning log. |
| `analyze.py` | Pure pandas. Picks the latest full week (Mon–Sun) and works out the key numbers. |
| `summary.py` | Sends **only those numbers** to Gemini for 3–5 insight cards (opportunity / problem / risk, each with a "What to do"). With no API key, it uses a template instead. |
| `briefing.py` | Turns the numbers into a briefing: the verdict sentence, the status badge (Good week / Watch out / Tough week), the email subject, and the actions ranked by estimated AED value. |
| `brand.py` | The Weeklix brand: colours, fonts and number formats, shared by the email and dashboard. |
| `send_email.py` | Builds the HTML email and saves it as `weekly_report.html`. It can also send it by SMTP. |
| `dashboard.py` | Streamlit dashboard (Plotly charts): KPI and insight cards, trend, products, categories, growing/falling, customers. The data source is in **Settings** at the bottom. |
| `.streamlit/config.toml` | The dashboard's brand theme. |
| `main.py` | Runs steps 1–5 in one go. |

Sample data: `Weeklix sample sales.csv` (the messy original) and `Weeklix sample sales 2.csv`
(the same sales with different column names, `dd.mm.yyyy` dates and no category column, used to
test that the column mapping works).

## Setup (Windows, one time)

Open **PowerShell** in this folder (in File Explorer: click the address bar, type `powershell`, press Enter).

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

If `Activate.ps1` is blocked with a "running scripts is disabled" error, run this once, then try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Next time you open PowerShell, you only need `.venv\Scripts\Activate.ps1`.

**Optional:** open `.env` in Notepad (`notepad .env`) and add your `GEMINI_API_KEY` (free at
https://aistudio.google.com/apikey). Without a key, everything still works and the summary comes from a template.

## Run it

```powershell
# Everything: clean, analyse, summarise, save weekly_report.html
python main.py

# Open the email preview in your browser
start weekly_report.html

# The dashboard (opens http://localhost:8501; press Ctrl+C in PowerShell to stop it)
python -m streamlit run dashboard.py
```

> **Why `python -m streamlit`?** On many Windows setups, typing just `streamlit` gives
> *"streamlit is not recognized"*. Python's `Scripts` folder, where the `streamlit` command lives,
> isn't on the PATH. `python -m streamlit` always works because it goes through Python itself.

Use other data:

```powershell
python main.py "Weeklix sample sales 2.csv"
python main.py "my_sales.xlsx"
python main.py "https://docs.google.com/spreadsheets/d/YOUR_SHEET_ID/edit"
```

In the dashboard, open the app with `?settings=1` and type a file name into Settings. For safety, it only accepts CSV / Excel
files **inside this folder** or a public Google Sheets link.

Test the email in your own inbox first. For Gmail, put your address in `SMTP_USER` and a Google
"App password" in `SMTP_PASSWORD` in `.env` (Google Account > Security > 2-Step Verification >
App passwords). `SMTP_HOST` can stay empty: Gmail is the default.

```powershell
python send_email.py --test      # one copy to TEST_EMAIL_TO, or to SMTP_USER if that is empty
```

Send it for real to the client (`EMAIL_TO`):

```powershell
python main.py --send
```

Each step can also run on its own, which is handy while learning:

```powershell
python read_data.py "Weeklix sample sales.csv"
python clean_data.py "Weeklix sample sales.csv"
python analyze.py "Weeklix sample sales.csv"
python summary.py "Weeklix sample sales.csv"
python send_email.py "Weeklix sample sales.csv"
```

## Cleaning rules worth knowing

- **Column names:** the cleaner works out which column is which, and prints the mapping it chose, e.g.
  `qty <- 'Quantity Sold'`. It knows common names such as Invoice Date, Item, Rate, Total,
  Party Name and Mode (see `COLUMN_SYNONYMS` in `clean_data.py`; add your client's names there).
  It needs a date and a product column, plus at least two of Qty / Price / Amount. Missing
  category → "Uncategorized"; missing customer or payment → "Unknown".
- **Dates:** `2026-09-14`, `14-Sep-26`, `14 Sep 2026`, `14/09/2026`, `14.09.2026` and `09/14/2026`
  are all understood.
  When a date could be read either way (like `05/10/2026`), it is read **day-first**. The exception
  is when day-first gives a date outside the period covered by the unambiguous dates; then month-first
  is used. The sample file needs this: `12/01/2026` read day-first would be 12 January 2026, months
  before the data starts, so it must mean 1 December.
- **Amounts:** if Qty × Price differs from Amount by more than 2%, the amount is replaced by Qty × Price.
  Small gaps are normal because the price in the sheet is rounded. In the sample, the refund rows had
  amounts for only 1 unit, so they get corrected.
- **Orders:** the sheet has no order number, so each sale line counts as one order.
- **Refunds:** kept, with a negative amount, and marked `is_refund = True`. Sales totals are net of refunds.
  The cleaning log prints how many refund rows there are across all weeks. The sample has 12, but
  none in the latest week, so the report correctly shows 0 refunds *this week*.

## How the report decides things

- **Only meaningful changes are flagged:** a product counts as growing or falling only if it moved by
  **at least 20% AND at least AED 1,000** (`MIN_CHANGE_PCT` and `MIN_CHANGE_AED` in `analyze.py`).
  This keeps small products with small swings out of the report.
- **Fair comparison:** this week is compared with last week AND with a "normal week", which is the
  average of the previous 4 weeks. Last week is "unusual" if it was 20%+ above or below the 4 weeks
  before it. If a product sold nothing last week, that is named as the reason.
- **Minimum stock:** for a product with a zero-sales week, the suggestion is 1.5 weeks of its average
  weekly units sold (one week plus a 50% buffer), rounded up to the nearest 10. Change `SAFETY_WEEKS`
  in `analyze.py` to adjust.
- **Who to offer a growing product to:** regular customers (who buy in most weeks, not Walk-in) who
  bought none of it in the last 4 weeks. If every regular already buys it, the report names the ones
  who bought the least.
- **Who to call about a falling product:** customers who bought it in the 4 weeks before but not in
  the last 4. If nobody stopped completely, the report names the ones who cut back the most.

## Design

One brand for both, set in `brand.py`: white cards on a light grey canvas, navy text, teal
(`#0F5E5A`) for the brand and the current week, and green / red / amber used only to mean up,
down and warning. Set `BUSINESS_NAME` in `.env` (or Streamlit secrets) to show the client's name.

**The email** looks like a modern transactional email (Stripe / Revolut style): one white 600px card
on `#F2F2EF`, the Weeklix wordmark and the week, a coloured status strip (**Good week**, **Watch out**
or **Tough week**), the verdict in Georgia, three KPI tiles (sales with a 12-week sparkline, vs a
normal week, orders) with change pills, the 3 things to do ranked by what each is worth, a "Good
news" line and a teal button. It is built from tables with inline styles, no scripts and no web
fonts, so it works in Gmail and Outlook. A small `<style>` block only adds phone rules (stacked
tiles, full-width button); email apps that drop it still show a correct layout.

**The dashboard** is a one-screen, Power BI-style report (fits 1920x1080 without scrolling):
- A top bar with three slicers: **Week**, **Category** and **Customer**. Every number and chart is
  worked out again from the filtered rows with the same `analyze.py` logic. The full latest view
  uses the Gemini summary (the same text as the email); sliced views use the instant template.
- Tabs: **Overview** (5 KPI cards with sparklines; sales trend with the normal-week line and the
  stock-out week labelled; the 3 things to do; top products; sales by category; top customers;
  a product x week heatmap; growing and falling products), **Products**, **Customers**, **Data**
  (the cleaned rows, with a CSV download).
- One Plotly template for every chart (Inter, no axis lines, tooltips like "AED 41.5K").
  Inter is self-hosted in `static/fonts`.
- Streamlit's menu, footer and Deploy button are hidden. On Streamlit Community Cloud the
  "Manage app" button is drawn outside the app and only shown to you (the owner), not to clients.
- The data-source setting is hidden from clients; open the app with `?settings=1` to change it.

**How "worth about" is worked out**: only from `analyze.py`'s numbers. A stock-out is worth what the
product normally sells in a week; a falling or growing product is worth the weekly difference vs the
4 weeks before. The email subject and inbox preview come from the verdict, e.g.
*"Good week: sales up 10%. 2 things to fix."*

Screenshots of this design are in `screenshots/final/`; earlier rounds are in `screenshots/`.

## The AI summary (Gemini)

- Put your key in `.env` as `GEMINI_API_KEY=...`. Only the numbers from `analyze.py` are sent, never the sales rows.
- The AI is told to use only those numbers. As a safety check, if its reply contains a number that
  isn't in our data (allowing for rounding), the reply is thrown away and the template is used.
- If there's no key, the API fails, or the check fails, the template summary is used silently.
  The client never sees which one wrote it. The terminal shows which one was used, and why:
  ```
  [summary] Source: Gemini AI (model: gemini-2.5-flash)
  [summary] Source: template fallback. Reason: no GEMINI_API_KEY found (.env file or Streamlit secrets)
  [summary] Source: template fallback. Reason: Gemini call failed: 400 INVALID_ARGUMENT ...
  ```
  On Streamlit Cloud, these lines appear in **Manage app → logs**.

## What the sample report finds

For the week of 30 Nov – 6 Dec 2026:

- Sales were AED 41,549: **up 58% on last week**, but last week was low because Kawashi Steel Pan
  was out of stock. **Compared with a normal week, sales are up 10%.**
- **Kawashi Steel Pan 28cm** sold nothing in the week of 23 Nov. It sells about 312 units a week,
  so the suggestion is to keep at least 470 in stock.
- **Feah Body Spray 200ml** grew 39% over the last 4 weeks. Every customer already buys it, so the
  report names the three who buy the least: Lagos Imports Ltd, Kampala Traders and Muscat Supplies.
- **Durasonic Earphones** fell 67% over the last 4 weeks. No customer stopped completely; Nairobi Mart
  cut back the most (AED 1,966 down to AED 460).

## Put the dashboard online (Streamlit Community Cloud, free)

> ⚠️ **Privacy first.** A Streamlit Community Cloud app is **public by default**: anyone with the
> link can see it. The sample data is fake, so that's fine for a demo. For a real client, make the
> app private (step 4) and use a private GitHub repo.

### 1. Put the code on GitHub

Create a free account at https://github.com, then click **New repository**, name it (e.g.
`weeklix-demo`), choose **Private**, and click **Create repository**. Then in PowerShell, in this folder:

```powershell
git init
git add .
git status
```

Check the `git status` list. It must **not** include `.env` or `.streamlit/secrets.toml`
(`.gitignore` keeps them out). Then:

```powershell
git commit -m "Weeklix demo"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/weeklix-demo.git
git push -u origin main
```

(Prefer clicking to typing? GitHub Desktop does the same: **File → Add local repository**, then **Publish**.)

### 2. Create the app

1. Go to https://share.streamlit.io and sign in with GitHub.
2. Click **Create app** → **Deploy a public app from GitHub** (or "from a repo").
3. Repository: `YOUR-USERNAME/weeklix-demo`, Branch: `main`, Main file path: `dashboard.py`.
4. Open **Advanced settings**:
   - **Python version:** 3.12 (or newer).
   - **Secrets:** paste the lines from `.streamlit/secrets.toml.example` with your real key:
     ```toml
     BUSINESS_NAME = "Your client's business name"
     GEMINI_API_KEY = "your-real-key"
     GEMINI_MODEL = "gemini-2.5-flash"
     DATA_SOURCE = "Weeklix sample sales.csv"
     ```
5. Click **Deploy**. Streamlit installs `requirements.txt` and starts the app (a few minutes the first time).

### 3. Point the email button at it

Copy the app's address (like `https://weeklix-demo.streamlit.app`) into your **local** `.env`:

```
DASHBOARD_URL=https://weeklix-demo.streamlit.app
```

Then `python main.py` builds an email whose "View full dashboard" button opens the online version.

### 4. Make it private (for real client data)

In the app: **Share** (top right) → under "Who can view this app", choose **Only specific people**
and add their email addresses.

### Updating the app later

Change the code on your computer, then:

```powershell
git add .
git commit -m "Describe the change"
git push
```

Streamlit Cloud redeploys automatically within a minute or two. To change the key or data source,
edit **App → Settings → Secrets**; no code change is needed.

**Where the API key lives:** on your computer in `.env`, online in Streamlit **Secrets**. Never in
the code and never on GitHub. `dashboard.py` copies the Secrets into the same settings that `.env`
provides, so the rest of the code works the same in both places.
