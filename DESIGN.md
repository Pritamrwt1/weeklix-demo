---
name: Weeklix — Clean report
source: brand.py, send_email.py, dashboard.py, .streamlit/config.toml, static/fonts
colors:
  email-canvas: "#F2F2EF"   # grey around the email card
  canvas: "#F3F2F1"         # dashboard canvas (Power BI grey), also slicer boxes
  card: "#FFFFFF"           # email card and every dashboard tile
  subtle: "#F7F7F5"         # email KPI tiles, "Good news" box
  border: "#E6E4E0"         # hairlines, email card border, table rows
  navy: "#1C2430"           # text, big numbers, the "normal week" line     15.4:1
  muted: "#5B6573"          # secondary text, email footer                   5.9:1
  faint: "#6B7480"          # small labels, axis text, table headers         4.8:1
  teal: "#0F5E5A"           # brand: logo, buttons, number circles, this week 7.6:1
  teal-light: "#E3EFEE"     # data bars behind table values
  grey-bar: "#C9CFD6"       # neutral bars in charts and sparklines
  gridline: "#EDEBE8"       # the only chart gridlines
  up: "#1E7B46"             # green: up / opportunity, text and marks        5.4:1
  up-bg: "#E6F3EB"
  down: "#C23B32"           # red: down / problem, text and marks            4.9:1
  down-bg: "#FBE9E7"
  warn: "#D9962B"           # amber: risk, stock-out week (marks only, never text)
  warn-text: "#8A5A0E"      # amber as text                                  5.6:1
  warn-bg: "#FBF1DF"
  categories: ["#009B86", "#257DE0", "#F47230", "#6A4CE2", "#E05A95"]  # fixed order, colour-blind checked
  other: "#D5D9DE"          # the "Other" category slice
typography:
  dashboard: "Inter, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif"   # self-hosted variable, static/fonts/inter-latin.woff2
  email-sans: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
  email-serif: "Georgia, 'Times New Roman', serif"                      # the verdict only
  numerals: "tabular-nums"
  scale:
    email-verdict: "Georgia 24px/32px (phone 20px/27px)"
    email-kpi-value: "22px/28px bold, -0.4px"
    email-section-head: "17px/24px bold"
    email-action-title: "15px/21px bold"
    email-body: "13px/19px"
    email-label: "12px"
    dashboard-kpi-value: "28px/34px 700, -0.02em (phone 22px)"
    dashboard-tile-title: "14px/20px 650"
    dashboard-action-title: "14px/20px 650"
    dashboard-body: "12.5-13px"
    dashboard-label: "12px"
    chart-text: "11-12px (heatmap 'out' label 10px)"
rounded:
  email-card: 12px
  email-tile: 10px
  email-strip-and-button: 8px
  dashboard-tile: 8px
  widgets: 6px            # baseRadius in config.toml
  pills: 999px
  chart-bars: 3px
elevation:
  dashboard-tile: "0 1px 2px rgba(28,36,48,0.06), 0 2px 6px rgba(28,36,48,0.05)"
  email: none             # a 1px border instead of a shadow
layout:
  email-card: "600px max, 32px padding (phone 20px 16px), centred on the grey canvas"
  email-kpi-row: "3 x 168px tiles with 16px gaps; phones: sales full width, the other two side by side"
  dashboard-gap: 16px
  dashboard-tile-padding: "14px 16px"
  dashboard-overview: "fits 1920x1080 without scrolling; Streamlit stacks the columns on phones"
---

# Weeklix — Clean report

## Overview

Weeklix tells a Dubai wholesale owner, in seconds, whether the week was good and what to do about it. The email and the dashboard now look like modern product UI. The email reads like a transactional email from Stripe or Revolut. The dashboard reads like a tidy Power BI report: white tiles on a grey canvas. Both take every colour and number format from `brand.py`, so they look like one product.

Both surfaces keep the same reading order: status and verdict, then the week's numbers against a normal week, then the 3 things to do ranked by what each is worth, then the detail.

## Colors

- **Grey canvas, white surfaces.** The email sits on `#F2F2EF`; the dashboard canvas is `#F3F2F1`. Every visual sits on white `#FFFFFF`. `#F7F7F5` is used only for the email's KPI tiles and "Good news" box.
- **Teal `#0F5E5A` is the brand.** It colours the logo, the button, the numbered circles, single-series bars and sparklines, and the current week in every chart.
- **Green, red and amber always mean something.** Green `#1E7B46` means up or opportunity. Red `#C23B32` means down or problem. Amber means risk and marks the stock-out week. Amber `#D9962B` is only for fills and marks; as text it is `#8A5A0E` (use `text_colour()`). Each has a tinted background for pills and the status strip (`UP_BG`, `DOWN_BG`, `WARN_BG`).
- **Neutral data is grey.** `#C9CFD6` bars carry past weeks. The "normal week" line is navy and dotted.
- **Categories** use five fixed colours in order, biggest category first, checked for colour-blind readers. Everything after the top 5 folds into a grey "Other". A category is never given a generated sixth colour.
- **The heatmap is diverging.** Red means far below the product's usual week (a stock-out is 0%). Grey means within about ±30% of usual. Teal means above usual.
- All text is at least 4.5:1 on white. The ratios are listed beside each token in `brand.py`.

## Typography

- **The dashboard is all Inter**, self-hosted from `static/fonts/inter-latin.woff2` and served by Streamlit static serving. Plotly charts use the same family.
- **The email uses no web fonts.** The verdict is set in Georgia, so it reads like a person wrote it. Everything else uses the platform sans (San Francisco, Segoe UI, Roboto, then Arial).
- Money and counts use tabular figures. Big numbers are bold with slightly tight tracking.
- The verdict is the email's only serif line, in sentence case (for example, "A good week. Sales are 10% above normal…").
- No body text is smaller than 12px. The exceptions are chart tick labels (11px) and the heatmap's "out" label (10px), which are chart marks rather than body text.

## Elevation

The email has no shadows: the card has a 1px `#E6E4E0` border on the grey canvas. Each dashboard tile has one soft two-layer shadow. There are no gradients or blur. The only fill effect is the 10% teal area under the KPI sparklines.

## Components

### Email (`send_email.py`)

- **Card.** 600px max, 12px radius, 32px padding, white with a 1px border, centred on `#F2F2EF`. The footer sits outside the card: 12px muted text, centred.
- **Header.** On the left, a 22px teal rounded square with a white "W", then "Weeklix" in 16px bold. On the right, "Week of 30 Nov – 6 Dec" in 13px muted text.
- **Status strip.** A full-width bar with an 8px radius, tinted by status (good is green, watch is amber, tough is red). On the left, "● Good week" in bold. On the right, the count of things to fix and to grab (hidden on phones).
- **Verdict.** Georgia, 24px/32px, navy.
- **KPI tiles.** Three `#F7F7F5` tiles with a 10px radius and 14px padding:
  - Sales this week, with a 12-week bar sparkline made of table cells. This week is teal and the stock-out week amber; an amber note says "Last week was a stock-out week".
  - vs a normal week, with the AED difference in a pill.
  - Orders, with the average order value.

  Change pills are 12px bold with a 10px radius, green, red or grey on their tinted backgrounds.
- **The 3 things to do.**
  - Each item has a 24px teal number circle, a 15px bold title, one line of detail (13px muted), "What to do:" in navy, and a small uppercase kind label (Risk, Problem or Opportunity) in its meaning colour.
  - "Worth about AED X/week" sits in a 104px right-hand column.
  - Items are separated by hairlines.
- **Good news.** One line in a `#F7F7F5` box, with "Good news:" in green.
- **Button.** Centred; teal, 8px radius, white 15px bold: "Open your dashboard →".
- **Phones** (≤620px, from the one `<style>` block):
  - The card padding shrinks and the verdict drops to 20px.
  - Sales takes the full width and the other two tiles sit side by side.
  - The worth value moves under each title and the kind label hides.
  - The button goes full width.

  Email apps that drop `<style>` still get the correct desktop layout.

### Dashboard (`dashboard.py`)

- **Tiles.** Every visual sits in a white tile: 8px radius, soft shadow, 14px 16px padding, 16px gaps. Each tile has a 14px bold title, with a 12px faint note on the right that says what the numbers are. Tiles in one row stretch to the same height.
- **Top bar.** A tile with a 32px teal "W" logo, the business name, and a status chip (a dot plus "Good week", tinted by status), then "Weeklix weekly report · All sales" or the active filters. On the right are three slicers with no labels, only placeholders: "Week: 30 Nov – 6 Dec 2026", "Category: All" and "Customer: All".
- **Tabs.** Overview, Products, Customers, Data. The active tab has a teal underline.
- **KPI cards.** Five cards: Sales this week, vs normal week, Orders, Average order, Active customers. Each has a 13px label, a 28px bold value, a 96px sparkline on the right, and a footer with a pill ("▲ 58%") plus "vs last week". When last week was unusual, an amber note says so.
- **Overview rows.**
  1. The 5 KPI cards.
  2. Sales trend (2/3 width) next to the 3 things to do (1/3 width).
  3. Top products, Sales by category and Top customers.
  4. Product × week heatmap (3/5 width) and Growing and falling (2/5 width).
- **Action list.** Uses the same order and values as the email: a 22px teal circle, a 14px bold title, the detail and "What to do" each cut to one line (the full text shows on hover), and the worth value on the right.
- **Tables.** 13px text, 12px faint headers and hairline rows. Top customers draws a teal-light data bar behind each sales value. Growing and falling shows a change pill and a 12-week sparkline in the meaning colour.
- **Charts (Plotly template `weeklix`).**
  - White background, Inter, no axis lines and no mode bar. The only gridlines are faint ones on the trend chart.
  - Tooltips are navy with white text and show amounts like "AED 41.5K".
  - Bars have 3px rounded corners.
  - Trend: grey bars, the current week teal and labelled, the stock-out week amber with a callout, and a navy dotted "Normal week" line. The legend sits top right.
  - Top products: teal bars, each labelled with its AED value and a ▲/▼ change.
  - Donut: a 68% hole with the week's total in the centre and a legend showing each category's value and share.
- **Phones.** The columns stack and the KPI cards fall into two columns, with sales spanning both. Tables hide their sparkline and change columns.
- **Hidden Streamlit chrome.** The menu, header, footer, Deploy button and status widget are hidden. On Streamlit Cloud, the "Manage app" button is drawn outside the app and only its owner sees it.

## Do's and Don'ts

- Do lead with the comparison to a normal week. Show the change on last week second, and say why when last week was unusual.
- Do use green, red and amber only for their meaning, and always next to an arrow, a sign or a word.
- Do keep teal for the brand and the current week.
- Do keep the email as tables with inline styles, 600px wide, with no web fonts and no scripts. Use `<style>` only for phone rules.
- Do keep the Overview inside 1920×1080. If you add a tile, take height from somewhere else.
- Don't give a sixth category its own colour (fold it into "Other"), and don't use a dual-axis chart.
- Don't use amber `#D9962B` for text, gradients or decorative colour stripes.
- Don't set body text under 12px or centre body text.
