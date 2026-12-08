---
version: 1
slug: "send-email-py"
primary_target: "send_email.py"
related_targets: ["dashboard.py"]
---

# Weekly briefing: email and dashboard

Scope: the weekly email (send_email.py -> weekly_report.html) and the Streamlit dashboard (dashboard.py). Visitor mode: Read (email), Operate (dashboard). Audience and job: a Dubai wholesale owner checking, on a phone, whether the week was good and what to do. Constraints: see PRODUCT.md (email-safe HTML; data logic and numbers unchanged).

## Direction contract

THESIS: The Monday Briefing. Weeklix reads like the front page of a financial newspaper written for one business, not a SaaS dashboard: a masthead, a headline verdict, ruled columns and a ledger. It refuses the category default of rounded KPI cards, pills, coloured side stripes and a teal-accented card stack.

OWN-WORLD: Salmon newsprint ground (#FBEEE2), near-black ink (#1F1A17), hairline tan rules (#DCC8B6) and heavy ink rules. Libre Caslon Text (dashboard) / Georgia (email) for headlines and prose; Libre Franklin (dashboard) / Arial (email) bold for every money figure, label and table. Colour only for meaning: green, claret, ochre text; teal only for the current-week bar. Square edges, no shadows, no cards.

STORY: The owner sees the verdict and its status, the week's sales against a normal week, then three ranked actions with their AED value as a ledger, and acts on the first one.

FIRST VIEWPORT: Centered WEEKLIX masthead over a double rule and a folio line (date, prepared for). Left-aligned serif headline verdict (32-44px), a boxed status label and the week beside it, then a ruled hero row: sales figure in bold sans at left, 12-week column chart with caption at right, and a ruled stats line leading with "+10% on a normal week". The primary action is the first ledger item directly below.

FORM: pinned by the user's brief; seed: none (pinned) "A) The Monday Briefing: editorial newspaper style. Warm paper background, serif headlines, thin rules between sections, like the front page of the Financial Times." Signature element: the ledger, a dotted leader from each action's label to its AED value.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
