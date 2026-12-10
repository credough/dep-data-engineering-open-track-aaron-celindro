# Dashboard Plan

The plan the dashboard was built from: which KPIs, which charts, in what order, and which inputs each section needs. The live page is generated from this plan by [`scripts/build_dashboard.py`](../scripts/build_dashboard.py).

**The story in one line:** fuel prices were flat for eight months, then jumped in March 2026; diesel was hit hardest, and who you buy from matters more than where.

**Audience:** consumers and journalists first (plain language, no jargon), technical reviewers second (method notes and links one click away).

## Wireframe

```
+--------------------------------------------------------------------------+
| PHILIPPINE FUEL PRICES                                                   |
| One-sentence question  |  chips: latest bulletin / 48 bulletins / NCR    |
| [Overview] [Trends] [Segments] [Takeaways]                               |
+--------------------------------------------------------------------------+
| 1. OVERVIEW                                                              |
| Fuel: [Diesel][Diesel Plus][Kerosene][RON 91][RON 95][RON 97][RON 100]   |
| +----------------+ +-----------------+ +------------------+              |
| | Latest price   | | % above         | | Change vs        |              |
| | PHP 90.85      | | baseline +60.4% | | previous week    |              |
| | (KPI 1)        | | (KPI 2)         | | (KPI 3)          |              |
| +----------------+ +-----------------+ +------------------+              |
| Table: all 7 fuels, baseline / latest / peak (click a row to select)     |
+--------------------------------------------------------------------------+
| 2. TRENDS                                                                |
| Line chart: price over time        [Price | % above baseline]           |
|   all fuels, selected fuel thicker, shock period shaded                  |
| Bar chart: % change vs previous bulletin (selected fuel)                 |
|   blue = exactly 7 days apart, orange = spans missing bulletins          |
+--------------------------------------------------------------------------+
| 3. SEGMENTS                                                              |
| Brand bars, calm vs shock          [Percent | Pesos per liter]          |
| City bars vs NCR average           [All 12 cities | 9 long-running]     |
| Heatmap: fuel x month, % above baseline                                  |
+--------------------------------------------------------------------------+
| 4. TAKEAWAYS                                                             |
| 4 plain-language findings (computed from the data)                       |
| What this does not tell you  |  Links: brief, notebooks, KPI docs, repo  |
+--------------------------------------------------------------------------+
```

## KPIs on the page

Three KPI cards sit at the top, because the Week 21 guidance is "3 to 5 KPIs, clarity over decoration". The two city and brand KPIs appear as charts instead of cards, since a premium only makes sense next to its peers.

| Where | KPI | Definition |
|---|---|---|
| Card 1 and trend chart | 1. NCR average price | ₱ per liter, by fuel |
| Card 2, trend chart (toggle), heatmap | 2. % above baseline | Price vs the average of the 8 bulletins before the shock |
| Card 3 and change chart | 3. Week-over-week % change | Exact 7-day gaps only; other gaps are flagged |
| City chart | 4. City premium | City vs same-week, same-fuel NCR average |
| Brand chart | 5. Brand premium | Brand vs same-city, same-week, same-fuel average |

Full definitions: [`KPI_DEFINITIONS.md`](KPI_DEFINITIONS.md).

## Chart-to-question map

| Chart | Question it answers | Data input | Interactive? |
|---|---|---|---|
| KPI cards + scorecard table | What is the price now, and how far from normal? | `kpi_weekly_by_fuel.csv`, `kpi_scorecard.csv` | Yes: fuel selector, clickable rows |
| Price over time | How have prices moved? | `kpi_weekly_by_fuel.csv` | Yes: price / % toggle, legend, hover |
| % change vs previous bulletin | How fast are prices changing? | `kpi_weekly_by_fuel.csv` | Follows the fuel selector |
| Brand premium, calm vs shock | Who prices above or below the market, and do gaps scale with price? | `segment_brand_by_period.csv` | Yes: percent / pesos toggle |
| City premium | Does the city matter? | `kpi_city_premium.csv` | Yes: 12-city / 9-city window |
| Fuel x month heatmap | Which fuels were hit hardest, and when? | `segment_fuel_by_month.csv` | Hover only |

## What is interactive and what is static

- **Interactive** where a choice changes the answer: which fuel, price vs %, percent vs pesos, which city window. Each control has two to seven options, so nothing is hidden behind a filter box.
- **Static** (hover only) where the picture is the point: the heatmap.
- **Computed text.** The takeaway sentences are generated from the same tables as the charts, so the words and the numbers cannot disagree.

## Left out on purpose

- The brand x fuel heatmap and the city calm-vs-shock scatter from the notebook: they need explanation that suits a notebook better than a landing page.
- A date-range slider: with 48 bulletins and one story, a slider adds clutter without adding answers.
- A forecast: the question is descriptive and the data has a structural break in March 2026.

## Build decisions

- **One generated page.** The data is embedded as JSON in `dashboard/index.html`, so the page works on GitHub Pages, offline, and straight from disk. `pages.yml` publishes only `dashboard/`, so the page could not read `output/*.csv` after deployment anyway.
- **Charting library vendored, not linked.** Plotly is committed in `dashboard/vendor/`, so the deployed site makes no third-party requests and a CDN outage cannot break it.
- **Light and dark themes**, a mobile layout, keyboard-reachable controls, and a table of all fuels as a text alternative to the charts.
- **Checked automatically.** `python scripts/check_repo.py` confirms the dashboard is up to date with the KPI tables.
