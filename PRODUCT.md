# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Owners of small wholesale and trading businesses in Dubai (money in AED). They read the weekly email on their phone, often between supplier and customer calls, and want to know within seconds whether the week was good and what to do. The Streamlit dashboard is the deeper view for the same owner. (Persona used in reviews, inferred from the brief: "Rashid", owner of a Deira trading company.)

## Product Purpose

Weeklix turns a messy weekly sales sheet into a short, trustworthy briefing: a verdict on the week, one big number, and the three most valuable things to do, each with an estimated AED value. Success: the owner acts on the briefing, and Weeklix is seen as a premium service worth about AED 1,000 a month.

## Positioning

A personal analyst's weekly briefing rather than a dashboard: it compares the week with a normal week (not just last week), explains unusual weeks (e.g. a stock-out), and ranks actions by AED impact with named customers and products.

## Operating Context

Input: a CSV, Excel file or Google Sheet of sales lines. Output: an HTML email (Gmail and Outlook, desktop and phone) and a Streamlit dashboard (deployed on Streamlit Community Cloud). Weeks run Monday to Sunday.

## Capabilities and Constraints

- Data cleaning (clean_data.py), analysis (analyze.py) and briefing rules (briefing.py) are fixed: design work must not change the data logic or the numbers.
- Email: table layout, inline CSS only, no JavaScript, no web fonts (Georgia/Arial), max width 600px.
- Optional AI wording (Gemini) uses only analyze.py's numbers; a template is the fallback.
- Not decided: a named human analyst in the sign-off (the user chose to keep "Weeklix" for now).

## Brand Commitments

- Name: Weeklix. The sign-off stays "Prepared by Weeklix for <business>" (user decision, 8 Dec 2026).
- No emojis, gradients, glassmorphism, neon, purple/blue "tech startup" palettes; no generic headings like "Your weekly sales report" or "Overview"; no text under 12px; no centered body text (user brief).

## Evidence on Hand

Two sample data files (Weeklix sample sales.csv, Weeklix sample sales 2.csv). No real client names, testimonials or reviews exist; do not invent them.

## Product Principles

1. Lead with the fair comparison (vs a normal week), never with a flattering or misleading one.
2. Every recommendation carries a number from the data and a specific next step.
3. Short enough to read on a phone in under a minute.
4. Trust over decoration: the numbers must always agree with each other.

## Accessibility & Inclusion

Text contrast at least WCAG AA (4.5:1 body, 3:1 large); minimum text size 12px.
