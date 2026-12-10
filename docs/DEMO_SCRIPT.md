# Demo Script

A walkthrough of about 8 minutes for the Philippine Fuel Price Data Pipeline. Keep it a **project story** (problem, insight, artifact), not a code tour. Numbers below come from the repo's KPI tables as of the August 4, 2026 bulletin.

**Before you present:** open the live dashboard in a fresh browser window (and once in a private window to be sure it loads for a stranger), keep the GitHub repo open in a second tab, and have `dashboard/index.html` ready to open from disk in case the site is slow.

## 30-second version

> Every week the Department of Energy publishes Metro Manila fuel prices, but only as PDFs, so there is no clean history to learn from. I built a pipeline that turns 48 of those bulletins into a validated dataset, computes five KPIs, and publishes an interactive dashboard. The story: prices were flat for eight months, then diesel jumped 162% in the spring of 2026. Where you buy matters little, but who you buy from matters about twice as much.

## Full walkthrough (about 8 minutes)

### 1. Problem and audience (1 min)

- Fuel prices touch every commuter, jeepney and truck operator, and anyone buying food. They changed sharply in 2026.
- DOE publishes the data weekly, but as PDFs. Nobody has a clean, queryable history.
- The question: **how have prices changed, and how do they vary by fuel, city and brand?** The audience is consumers and journalists first, so the outputs are in plain language.

### 2. Data source and pipeline (2 min)

- **Source:** 48 weekly DOE bulletins, July 2025 to August 2026. DOE's listing pages block bots, but the PDF host does not and uses predictable file names, so I build URLs directly. I checked `robots.txt` first and I rate-limit requests.
- **Pipeline, one command:** ingest the PDFs, parse them into one table, compute the KPIs and segment tables, build the dashboard. Each step reads and writes files, so any step can run alone and the whole run is reproducible (running it twice gives identical outputs).
- **The hard part is parsing.** Standard table extraction merged cells, because each row is split across two overlapping text lines. So I read every word's x and y position on the page and rebuild the rows and columns myself. Result: **13,197 clean records**, 12 cities, 10 brands, 7 fuel types.
- **Three real problems along the way** (pick one or two in a short demo):
  1. DOE changed the PDF layout mid-year. The page grew about 2.4 times larger by April 2026, and my first parser silently returned zero rows for dozens of weeks. Fix: measure each file's header row at runtime instead of hard-coding positions.
  2. Every bulletin hides a duplicate "Caloocan City" label under another city's name, which merged into garbage text. Fix: separate the layers, plus a whitelist of real cities as a safety net.
  3. After fixing a bug, a bad row was still in the database, because an upsert never deletes. Fix: a full refresh on every load.
- **Validation:** 60 of 13,257 parsed rows (0.45%) were dropped and logged.

### 3. Key findings (2 min)

- **Flat, then a jump.** Diesel sat around ₱55 to ₱60 per liter for eight months, then went from ₱58 (March 3) to a peak of **₱148 on April 7, which is 162% above its old level**. On August 4 it was ₱91, still **60% above**.
- **Not every fuel moved alike.** At the peak, gasoline grades were 59% to 71% above baseline; diesel-family fuels and kerosene were 97% to 162% above. "Prices doubled" is true for diesel, not for gasoline.
- **City matters little.** Cities differ by about -3% to +2.5% against the NCR average, roughly ₱1 to ₱3 per liter.
- **Brand matters more.** Shell prices about 6% above the market and Flying V about 6% below. Shell averages around ₱7 per liter above independent stations for the same fuel, in the same city, in the same week.
- **A surprise:** brand gaps stay close to the same peso amount even when prices rise by half. In percent they shrink; in pesos they barely move. So quote brand gaps in pesos.

### 4. Dashboard walkthrough (2 min)

1. **Overview.** Diesel is selected: ₱90.85 per liter, 60.4% above baseline. Click **RON 95** and the cards and charts change; the table lets you compare all fuels at a glance.
2. **Trends.** The price chart shows the flat months and the shaded shock period. Switch to **% above baseline** to compare fuels on one scale. In the change chart, the tall **orange bar is not a one-week move**: it spans a missing bulletin, which is why bars are colour-coded by gap length.
3. **Segments.** On the brand chart, toggle **Percent to Pesos per liter** and watch the gaps shrink in percent but hold in pesos. On the city chart, the grey bars are cities with under 20 bulletins of history, so they are flagged as tentative. The heatmap shows diesel falling back in June and then rebounding.
4. **Takeaways.** The four sentences at the bottom are generated from the same tables as the charts, so the words and numbers cannot disagree.

### 5. Limitations and next steps (1 min)

- **Limits, stated up front:** Metro Manila only; 9 weekly bulletins are missing, including March 10, right before the jump; prices are midpoints of DOE ranges, not individual pump prices; the data shows **what** changed, not **why**.
- **Why no forecast:** the question is descriptive, and 48 bulletins with a structural break in March 2026 would give a model almost nothing honest to learn from.
- **Next:** ingest regional bulletins for a nationwide view; run the pipeline weekly on a schedule; add fair, window-function versions of the two SQL questions that compare raw averages.

## Likely questions

**Why not use a PDF table library?** I tried the standard approach first. It merged cells because each row is split across two text lines, so I rebuilt the table from word coordinates.

**How do you know the parser is right?** I checked values against the source PDFs in three layout eras, including the tricky "no report" cells. The KPI script reproduces the notebook's numbers exactly, and re-running the pipeline gives byte-identical files.

**What breaks it next?** If DOE renames or removes a brand column, header detection fails for that file. It logs an error for that file and skips it, so the problem shows up in the run output instead of silently producing wrong columns.

**Why a full refresh instead of an upsert?** The pipeline reprocesses the full history every run. An upsert never removes a row whose key disappeared, so after a parser fix the old bad row stayed in the database.

**Why only week-over-week changes with exactly 7 days between bulletins?** With missing bulletins, a change over 14 days is not a weekly move. The data keeps both numbers and flags which is which.

**Why no predictive model?** I chose the descriptive path deliberately, because forecasting would have been forced here. The time went into data quality and a reproducible pipeline instead.

**What was the most important lesson?** Sources drift. The parser worked on the first two weeks I tested and failed on the full history, so I built it to measure each file and fail loudly instead of assuming one layout.

**How would you schedule it?** A weekly GitHub Actions job that runs ingest and transform and commits any new bulletin. It is a planned next step, not built yet.
