"""
Phase 6 — Build the dashboard

Reads the saved KPI and segment tables (output/kpis/, output/segments/) and writes
dashboard/index.html: one self-contained page with the data embedded as JSON, so it
works on GitHub Pages, offline, and when opened straight from disk (no server, no
fetch calls, no database).

Why generated, not hand-edited
  Every number on the page comes from the pipeline's CSVs, including the headline
  sentences (computed below), so the dashboard cannot drift from the KPIs. The file is
  deterministic: the same CSVs always give the same bytes, which lets
  `python scripts/build_dashboard.py --check` (and scripts/check_repo.py) detect a stale
  dashboard.

Files
  scripts/templates/dashboard.html   the page layout and JavaScript (edit this to change the design)
  dashboard/index.html               the generated page (do not edit by hand)
  dashboard/vendor/plotly-cartesian.min.js   vendored charting library (see vendor/README.md)

Usage
  python scripts/build_dashboard.py            # write dashboard/index.html
  python scripts/build_dashboard.py --check    # exit 1 if dashboard/index.html is out of date
"""

import argparse
import json
import logging
import math
from pathlib import Path

import pandas as pd

import kpis as K

ROOT = Path(__file__).resolve().parent.parent
KPI_DIR = ROOT / "output" / "kpis"
SEG_DIR = ROOT / "output" / "segments"
TEMPLATE = ROOT / "scripts" / "templates" / "dashboard.html"
OUTPUT = ROOT / "dashboard" / "index.html"

REPO_URL = "https://github.com/credough/dep-data-engineering-open-track-aaron-celindro"
TITLE = "Philippine Fuel Prices: Metro Manila Dashboard"
FUEL_ORDER = ["Diesel", "Diesel Plus", "Kerosene", "RON 91", "RON 95", "RON 97", "RON 100"]
DIESEL_FAMILY = ["Diesel", "Diesel Plus", "Kerosene"]
GASOLINE = ["RON 91", "RON 95", "RON 97", "RON 100"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- helpers
def nice_date(iso):
    d = pd.Timestamp(iso)
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def sgn(x, d=1):
    """Signed number with a real minus sign, e.g. +6.1 or −3.2."""
    return f"{x:+.{d}f}".replace("-", "\u2212")


def clean(v):
    """JSON-safe scalar: NaN -> None, numpy -> python, floats rounded."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if pd.isna(v):
        return None
    if hasattr(v, "item"):
        v = v.item()
    return round(v, 3) if isinstance(v, float) else v


def records(df, columns):
    """List of dicts with short, readable keys. `columns` maps csv column -> json key."""
    out = []
    for row in df.itertuples(index=False):
        rec = {}
        for src, key in columns.items():
            val = getattr(row, src)
            rec[key] = val.strftime("%Y-%m-%d") if isinstance(val, pd.Timestamp) else clean(val)
        out.append(rec)
    return out


def load_tables():
    needed = {
        "weekly": KPI_DIR / "kpi_weekly_by_fuel.csv",
        "scorecard": KPI_DIR / "kpi_scorecard.csv",
        "city": KPI_DIR / "kpi_city_premium.csv",
        "brand": KPI_DIR / "kpi_brand_premium.csv",
        "month": SEG_DIR / "segment_fuel_by_month.csv",
        "brand_period": SEG_DIR / "segment_brand_by_period.csv",
    }
    missing = [p.name for p in needed.values() if not p.exists()]
    if missing:
        raise SystemExit(f"Missing {missing}. Run `python scripts/run_pipeline.py --skip-ingest` first.")
    tables = {name: pd.read_csv(path) for name, path in needed.items()}
    tables["weekly"]["week_start"] = pd.to_datetime(tables["weekly"]["week_start"])
    return tables


# --------------------------------------------------------------------------- insights
def build_insights(t):
    """Headline sentences, computed from the tables so the numbers can never go stale."""
    sc = t["scorecard"].set_index("product")
    d = sc.loc["Diesel"]
    first = (f"Diesel went from a pre-shock baseline of ₱{d['baseline_price']:.1f} per liter to a peak of "
             f"₱{d['peak_price']:.1f} on {nice_date(d['peak_week'])} ({sgn(d['peak_pct_vs_baseline'], 0)}% vs baseline) "
             f"and was ₱{d['latest_price']:.1f} ({sgn(d['latest_pct_vs_baseline'], 0)}%) on {nice_date(d['latest_week'])}.")

    diesel_peaks = sc.loc[DIESEL_FAMILY, "peak_pct_vs_baseline"]
    gas_peaks = sc.loc[GASOLINE, "peak_pct_vs_baseline"]
    gas_latest = sc.loc[GASOLINE, "latest_pct_vs_baseline"]
    second = (f"Diesel-family fuels and kerosene peaked {diesel_peaks.min():.0f}% to {diesel_peaks.max():.0f}% above baseline; "
              f"gasoline grades peaked {gas_peaks.min():.0f}% to {gas_peaks.max():.0f}% above. On the latest bulletin, "
              f"gasoline was {gas_latest.min():.0f}% to {gas_latest.max():.0f}% above baseline and diesel {d['latest_pct_vs_baseline']:.0f}%.")

    wide = t["city"][t["city"]["window"].str.startswith("all_cities")].sort_values("mean_premium_pct")
    lo, hi = wide.iloc[0], wide.iloc[-1]
    third = (f"Where you buy matters little: cities range from {sgn(lo['mean_premium_pct'])}% ({lo['city']}) to "
             f"{sgn(hi['mean_premium_pct'])}% ({hi['city']}) against the same-week NCR average, roughly ₱1 to ₱3 per liter.")

    bp = t["brand_period"]
    bpp = bp.pivot(index="brand", columns="period", values="premium_php")
    gap_calm = bpp.loc["Shell", "calm"] - bpp.loc["Independent", "calm"]
    gap_shock = bpp.loc["Shell", "shock"] - bpp.loc["Independent", "shock"]
    if not (5.5 <= gap_calm <= 9 and 5.5 <= gap_shock <= 9):
        raise ValueError(f"Shell vs Independent gap moved ({gap_calm:.1f}, {gap_shock:.1f}); revisit the insight wording.")
    top, bottom = t["brand"].iloc[-1], t["brand"].iloc[0]
    mkt = bp.groupby("period")["avg_market_price"].first()
    fourth = (f"Who you buy from matters more: {top['brand']} prices {sgn(top['mean_premium_pct'])}% against the market and "
              f"{bottom['brand']} {sgn(bottom['mean_premium_pct'])}%. Brand gaps behave like fixed peso amounts, not percentages: "
              f"Shell sits about ₱{(gap_calm + gap_shock) / 2:.0f} per liter above independent stations in both calm and shock weeks, "
              f"even though the average market price rose from ₱{mkt['calm']:.0f} to ₱{mkt['shock']:.0f}.")
    return [first, second, third, fourth]


def build_limits(n_missing, missing, shock_first):
    """Honest limitations, with the missing-bulletin facts computed from the data."""
    before = [d for d in missing if 0 < (shock_first - d).days <= 7]
    extra = (f", including the one right before the price jump ({nice_date(before[0])}), so the first step of the jump is not visible"
             if before else "")
    return [
        "Metro Manila (NCR) only, so &ldquo;region&rdquo; here means NCR city. Regional bulletins are not ingested yet.",
        f"{n_missing} weekly bulletins are missing{extra}. Some week-over-week changes therefore span 2 to 3 weeks (the orange bars).",
        "Prices are midpoints of DOE-reported ranges, not individual pump prices, and &ldquo;Independent&rdquo; is a mixed group of unbranded stations.",
        "The data shows what changed, not why. News coverage linked the March 2026 surge to the Middle East conflict, but nothing here tests causes.",
    ]


# --------------------------------------------------------------------------- payload
def build_payload(t):
    w = t["weekly"]
    dates = sorted(w["week_start"].unique())
    first, latest = pd.Timestamp(dates[0]), pd.Timestamp(dates[-1])
    pre = sorted(w.loc[w["period"] == "pre-shock", "week_start"].unique())
    baseline_dates = pre[-K.BASELINE_BULLETINS:]
    shock_first = pd.Timestamp(w.loc[w["period"] == "shock", "week_start"].min())
    expected = pd.date_range(first, latest, freq="7D")
    missing = sorted(set(expected) - set(pd.to_datetime(dates)))
    n_missing = len(missing)

    city = t["city"]
    wide_id = city.loc[city["window"].str.startswith("all_cities"), "window"].iloc[0]
    core_id = "core_cities_full_history"
    core_cities = set(city.loc[city["window"] == core_id, "city"])
    wide_cities = set(city.loc[city["window"] == wide_id, "city"])
    wide_start = wide_id.replace("all_cities_from_", "")

    sc = t["scorecard"].copy()
    sc["fuel_rank"] = sc["product"].map({f: i for i, f in enumerate(FUEL_ORDER)})
    sc = sc.sort_values("fuel_rank")

    bp = t["brand_period"]
    mkt = bp.groupby("period")["avg_market_price"].first()

    return {
        "meta": {
            "title": TITLE,
            "first_bulletin": first.strftime("%Y-%m-%d"),
            "latest_bulletin": latest.strftime("%Y-%m-%d"),
            "n_bulletins": len(dates),
            "n_missing": n_missing,
            "shock_first_bulletin": shock_first.strftime("%Y-%m-%d"),
            "baseline_from": pd.Timestamp(baseline_dates[0]).strftime("%Y-%m-%d"),
            "baseline_to": pd.Timestamp(baseline_dates[-1]).strftime("%Y-%m-%d"),
            "baseline_bulletins": K.BASELINE_BULLETINS,
            "repo_url": REPO_URL,
            "market_price_calm": clean(float(mkt["calm"])),
            "market_price_shock": clean(float(mkt["shock"])),
        },
        "fuels": FUEL_ORDER,
        "weekly": records(w.sort_values(["product", "week_start"]), {
            "week_start": "date", "product": "fuel", "avg_price_php_per_liter": "price",
            "pct_vs_baseline": "vs_baseline", "pct_change_vs_prev_bulletin": "change",
            "days_since_prev_bulletin": "gap", "period": "period"}),
        "scorecard": records(sc, {
            "product": "fuel", "baseline_price": "baseline", "latest_week": "latest_date",
            "latest_price": "latest", "latest_pct_vs_baseline": "latest_pct", "peak_week": "peak_date",
            "peak_price": "peak", "peak_pct_vs_baseline": "peak_pct"}),
        "city_windows": [
            {"id": wide_id, "label": f"All 12 cities, since {nice_date(wide_start)}"},
            {"id": core_id, "label": f"{len(core_cities)} long-running cities, full history"},
        ],
        "city": records(city, {"window": "window", "city": "city", "mean_premium_pct": "premium", "n_weeks": "n_weeks"}),
        "new_cities": sorted(wide_cities - core_cities),
        "brand_period": records(bp, {"brand": "brand", "period": "period", "premium_pct": "pct",
                                     "premium_php": "php", "n_weeks": "n_weeks"}),
        "month": records(t["month"], {"product": "fuel", "month": "month",
                                      "mean_pct_vs_baseline": "pct", "bulletins": "bulletins"}),
        "insights": build_insights(t),
        "limits": build_limits(n_missing, missing, shock_first),
        "links": {
            "brief": f"{REPO_URL}/blob/main/docs/stakeholder_brief.pdf",
            "insights_nb": f"{REPO_URL}/blob/main/notebooks/insights.ipynb",
            "segments_nb": f"{REPO_URL}/blob/main/notebooks/segmentation_and_kpis.ipynb",
            "kpis": f"{REPO_URL}/blob/main/docs/KPI_DEFINITIONS.md",
            "repo": REPO_URL,
        },
    }


# --------------------------------------------------------------------------- render
def render(tables=None):
    """Return the dashboard HTML as a string (deterministic for a given set of CSVs)."""
    tables = tables or load_tables()
    payload = build_payload(tables)
    # "</" would end the <script> block early, so escape it inside the JSON
    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8")
    for marker in ("__TITLE__", "__DATA_JSON__"):
        if marker not in html:
            raise ValueError(f"template is missing the {marker} marker")
    return html.replace("__TITLE__", TITLE).replace("__DATA_JSON__", blob)


def main():
    parser = argparse.ArgumentParser(description="Build dashboard/index.html from the KPI and segment tables.")
    parser.add_argument("--check", action="store_true", help="exit 1 if dashboard/index.html is out of date")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    try:
        html = render()
    except ValueError as exc:
        raise SystemExit(f"ERROR: {exc}")

    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != html:
            raise SystemExit("dashboard/index.html is out of date. Run: python scripts/build_dashboard.py")
        print("dashboard/index.html is up to date.")
        return

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(html, encoding="utf-8")
    logger.info("Saved %s (%.0f KB)", OUTPUT, OUTPUT.stat().st_size / 1024)
    print("Dashboard complete. Open dashboard/index.html in a browser.")


if __name__ == "__main__":
    main()
