---
name: Weeklix — The Monday Briefing
source: brand.py, send_email.py, dashboard.py, .streamlit/config.toml, static/fonts
colors:
  paper: "#FBEEE2"        # salmon newsprint, the only ground
  paper-deep: "#F4E2D2"   # table headers, inputs, hover
  ink: "#1F1A17"          # text, main figures, heavy rules, button   15.1:1
  muted: "#5E544C"        # secondary text                            6.5:1
  faint: "#6E645B"        # small labels, axis text                   5.1:1
  hairline: "#DCC8B6"     # 1px rules between items
  gridline: "#E6D2C0"     # chart horizontal gridlines only
  tan: "#D8C3AE"          # neutral bars, dotted ledger leader
  up: "#1A6B40"           # green: up / opportunity (text and marks)  5.7:1
  down: "#9A2A2A"         # claret: down / problem (text and marks)   6.7:1
  warn: "#C08A3E"         # ochre: risk, marks and bars only          2.7:1, never text
  warn-text: "#8A5A12"    # ochre as text                             5.2:1
  current: "#0F5E5A"      # teal: the current week in charts only     6.7:1
typography:
  serif-dashboard: "'Libre Caslon Text', Georgia, 'Times New Roman', serif"   # self-hosted 400, 400 italic, 700
  sans-dashboard: "'Libre Franklin', 'Helvetica Neue', Arial, sans-serif"      # self-hosted variable
  serif-email: "Georgia, 'Times New Roman', serif"
  sans-email: "Arial, Helvetica, sans-serif"
  numerals: "tabular-nums lining-nums"
  scale:                      # dashboard / email (phone <=640px in brackets)
    masthead: "54px serif 400, letter-spacing 0.14em, centered (38px) / email 42px, 6px"
    headline: "46px/1.14 serif 400, max 22ch, balanced (32px) / email 32px/39px"
    hero-figure: "64px/1 sans 700, -0.03em (48px) / email 46px/54px, -1.5px"
    section-head: "26px/1.25 serif 700 / email 22px/28px"
    entry-title: "23px/1.3 serif 700 (20px) / email 20px/26px"
    entry-number: "34px serif 400 (28px) / email 28px"
    ledger-value: "24px sans 700 (20px) / email 20px"
    prose: "18px/1.6 serif, max 68ch (17px) / email 16px/24px"
    body-sans: "14-15px sans"
    label: "12-13px sans, muted"
  minimum: 12px
rounded: 0
elevation: none
rules:
  heavy-section: "3px solid ink"
  double-masthead: "3px ink over 1px ink, 2-3px gap"
  ink-rule: "1px solid ink (folio, hero top, first ledger entry, table header, In brief)"
  hairline: "1px solid hairline"
  leader: "2px dotted tan"
layout:
  dashboard-max-width: 1100px
  email-width: 600px (tables, inline CSS, 18px side padding)
  measure: 68ch prose, 72ch brief
  section-gap: "40px above each heavy rule (dashboard), 30-34px (email)"
---

# Weeklix — The Monday Briefing

## Overview

Weeklix reads like the front page of a financial newspaper written for one business. A Dubai wholesale owner opens it on a phone and needs to know in seconds whether the week was good and what to do. Everything sits on one salmon newsprint ground and is set in ink. Structure comes from rules, never from boxes. The email and the Streamlit dashboard share every colour through `brand.py`, so they read as one product.

Reading order, which both surfaces keep: masthead, then verdict, then the week's sales against a normal week, then the ledger of ranked actions, then supporting sections.

## Colors

- **Paper and ink.** `#FBEEE2` is the only background. `#F4E2D2` is used only for table headers, inputs and hover. `#1F1A17` carries text, the main figures, the heavy rules and the single solid button.
- **Colour means something, every time.** Green `#1A6B40` means up or opportunity. Claret `#9A2A2A` means down or problem. Ochre means risk. It appears as `#C08A3E` on bars and marks and as `#8A5A12` on text, because the lighter ochre fails contrast as text (use `text_colour()`). If an element carries no meaning, it stays ink, muted or tan.
- **Teal `#0F5E5A` marks the current week in charts and nothing else.** That covers the last mini-chart bar and the end point of the 12-week line.
- **Neutral data is tan.** `#D8C3AE` bars come from the paper itself. Bars for products that appear in this week's to-do list are set in ink.
- All text is at least 4.5:1 on the paper. The ratios are listed beside each token in `brand.py`.

## Typography

- **The serif speaks.** Libre Caslon Text on the dashboard and Georgia in the email set the masthead, the verdict headline, section heads, ledger titles and numbers, prose, and "In brief". Each action's instruction is set in serif italic.
- **The sans counts.** Libre Franklin on the dashboard and Arial in the email set every money figure, label, folio, table and chart. **Money is always bold sans with tabular, lining figures**, because Georgia's old-style digits make amounts look uneven.
- The fonts are self-hosted from `static/fonts` and served by Streamlit static serving. The email uses no web fonts.
- The headline is sentence case and left-aligned, and it is the verdict itself (for example, "A good week. Sales are 10% above normal…"). Uppercase appears only in the WEEKLIX masthead and in the boxed status label.
- No text is smaller than 12px (`LABEL_SIZE`). Chart labels are 13px.

## Elevation

None. Square edges everywhere (`baseRadius = "0px"`). No shadows, gradients or blur. Hierarchy comes from rule weight: the 3px ink rule opens a section, a 1px ink rule opens a group, and a 1px hairline separates items.

## Components

- **Masthead.** WEEKLIX is centered in the serif and tracked wide. Below it sit a double rule (3px over 1px ink) and a folio line with the date at left, "Prepared for <business>" at right, 12-13px muted, closed by a 1px ink rule.
- **Verdict and status.** The serif headline is followed by a **boxed status label**: 1px border in `currentColor`, 12px bold uppercase, tracking 0.08em, coloured by meaning (good is green, watch is ochre text, tough is claret). The week range sits beside it in muted text.
- **Hero row.** A 1px ink rule on top. "Sales this week" label, then the big bold sans AED figure. The 12-week mini column chart sits at right in tan, with the current week in teal and a stock-out week in ochre, captioned below. Under it is a stats line between hairlines: the fair comparison ("+10% on a normal week") leads in ink, and the other comparisons follow in muted text.
- **Ledger (signature).** Each action is a numbered entry. The large serif numeral sits in a 44px column (34px on phones), and the bold serif title is set to a 68ch measure. Next comes a leader line: the meaning word (Risk, Problem or Opportunity) in its text colour, then "worth about", then a **2px dotted tan leader that runs to the AED value in bold sans**, with the unit right-aligned beneath ("a week in lost sales"). Detail follows in serif, and the instruction in serif italic. The first entry opens on a 1px ink rule and the rest on hairlines.
- **Section head.** A 3px ink rule, a serif 700 title, and a one-line muted sans standfirst. Titles say what the section shows ("Three things to do this week", "Who bought the most this week"), never "Overview".
- **Tables.** 12px muted header row on a 1px ink rule. Rows are 15px sans with hairline separators and tabular figures. Rank numerals are in muted serif. Change values are coloured by sign, and sparklines take the same colour.
- **Charts (Plotly template `weeklix`).** Ink on paper with no borders, legend or mode bar, faint `#E6D2C0` horizontal gridlines only, and 13px muted tick labels. The line chart has a 2px ink line, a dashed muted "Normal" line, and a teal current-week point with a bold AED annotation. Anomalies get a hollow ochre marker with an ochre-text note. Hover labels use paper fill with an ink border.
- **Button (email).** One square solid ink block with paper text, 15px bold sans: "Read the full briefing →".
- **Expanders and links.** Transparent, with a hairline top rule and square corners. Links are ink and underlined. The focus ring is a 2px ink outline. Selection is ink on paper.

## Do's and Don'ts

- Do lead with the comparison to a normal week. Show a flattering comparison only after it.
- Do use green, claret, ochre and teal only to carry their meaning.
- Do keep money in bold sans with tabular, lining figures, in both the email and the dashboard.
- Do keep the email as tables with inline CSS, 600px wide, set in Georgia and Arial.
- Don't use cards, rounded corners, shadows, gradients, pills, coloured side stripes or emojis.
- Don't use ochre `#C08A3E` for text, and don't use teal for anything other than the current week.
- Don't set text under 12px, centre body text, or use generic headings ("Overview", "Your weekly sales report").
- Don't add kickers or eyebrows above headlines. The status label is the only small uppercase element.
