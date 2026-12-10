"""
Phase 6 — Repository QA

Checks that a stranger could clone this repo and find everything the README promises:
required files exist, README and notebook links resolve, notebooks have no error
outputs, the dashboard is built from the current KPI tables, and credentials are
not committed. With --online it also opens the live dashboard.

Usage
  python scripts/check_repo.py                 # offline checks
  python scripts/check_repo.py --online        # also test the live dashboard URL and external links
  python scripts/check_repo.py --url https://example.github.io/my-repo/   # override the URL to test

Exit code is 1 if any check fails (WARN lines do not fail the run).
"""

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

REQUIRED_FILES = [
    "README.md", "requirements.txt", ".env.example", ".gitignore",
    "data/processed/ncr_fuel_prices.csv",
    "scripts/ingest.py", "scripts/transform.py", "scripts/kpis.py", "scripts/segments.py",
    "scripts/build_dashboard.py", "scripts/run_pipeline.py", "scripts/check_repo.py",
    "scripts/load_to_supabase.py", "scripts/run_sql_questions.py", "scripts/templates/dashboard.html",
    "sql/business_questions.sql",
    "notebooks/insights.ipynb", "notebooks/segmentation_and_kpis.ipynb",
    "docs/KPI_DEFINITIONS.md", "docs/DASHBOARD_PLAN.md", "docs/DEMO_SCRIPT.md", "docs/stakeholder_brief.pdf",
    "dashboard/index.html", "dashboard/vendor/plotly-cartesian.min.js", ".github/workflows/pages.yml",
]
KPI_FILES = ["kpi_weekly_by_fuel", "kpi_scorecard", "kpi_city_premium", "kpi_brand_premium"]
SEGMENT_FILES = ["segment_fuel_by_month", "segment_brand_by_fuel", "segment_brand_by_period", "segment_city_by_period"]
URL_RE = re.compile(r"https://[A-Za-z0-9-]+\.github\.io/[A-Za-z0-9._-]+/?")

results = []  # (status, name, detail) where status is PASS / FAIL / WARN


def record(status, name, detail=""):
    results.append((status, name, detail))


def check(name, ok, detail=""):
    record("PASS" if ok else "FAIL", name, "" if ok else detail)


# --------------------------------------------------------------------------- markdown helpers
FENCE = re.compile(r"```.*?```", re.S)
INLINE = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
IMG_TAG = re.compile(r'<img[^>]+src="([^"]+)"')


def strip_code(text):
    return INLINE.sub("", FENCE.sub("", text))


def links_in(text):
    text = strip_code(text)
    return LINK.findall(text) + IMG_TAG.findall(text)


def slug(heading):
    """GitHub-style anchor for a heading."""
    h = re.sub(r"[`*_]", "", heading.strip().lower())
    return re.sub(r"[^\w\- ]", "", h).replace(" ", "-")


def anchors_in(text):
    return {slug(m.group(2)) for m in re.finditer(r"^(#{1,6})\s+(.+?)\s*$", FENCE.sub("", text), re.M)}


def check_links(label, text, base_dir, own_anchors):
    """Check every relative link/image in `text`. Returns the external URLs found."""
    broken, external = [], []
    for target in links_in(text):
        if target.startswith(("http://", "https://")):
            external.append(target)
            continue
        if target.startswith(("mailto:", "data:")):
            continue
        path_part, _, anchor = target.partition("#")
        if not path_part:                       # same-file anchor
            if anchor and anchor not in own_anchors:
                broken.append(target)
            continue
        dest = (base_dir / path_part).resolve()
        if not dest.exists():
            broken.append(target)
        elif anchor and dest.suffix == ".md" and anchor not in anchors_in(dest.read_text(encoding="utf-8")):
            broken.append(target)
    check(f"{label}: all relative links and images resolve", not broken, "broken: " + ", ".join(broken))
    return external


# --------------------------------------------------------------------------- offline checks
def check_files():
    missing = [f for f in REQUIRED_FILES if not (ROOT / f).exists()]
    check(f"required files present ({len(REQUIRED_FILES)})", not missing, "missing: " + ", ".join(missing))
    check("data/raw contains PDF bulletins", any((ROOT / "data" / "raw").glob("*.pdf")), "data/raw has no PDFs")
    miss_k = [n for n in KPI_FILES if not (ROOT / "output" / "kpis" / f"{n}.csv").exists()]
    miss_s = [n for n in SEGMENT_FILES if not (ROOT / "output" / "segments" / f"{n}.csv").exists()]
    check("KPI and segment tables present (8)", not (miss_k or miss_s), "missing: " + ", ".join(miss_k + miss_s))
    figs = sorted((ROOT / "output" / "figures").glob("*.png"))
    check("figures present (10)", len(figs) >= 10, f"found {len(figs)}")


def check_markdown():
    external = []
    docs = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md")), ROOT / "dashboard" / "vendor" / "README.md"]
    for md in docs:
        if not md.exists():
            continue
        text = md.read_text(encoding="utf-8")
        external += check_links(str(md.relative_to(ROOT)), text, md.parent, anchors_in(text))
    return external


def check_notebooks():
    external = []
    for nb_path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        cells = nb.get("cells", [])
        code = [c for c in cells if c["cell_type"] == "code" and "".join(c["source"]).strip()]
        errors = [i for i, c in enumerate(cells) if c["cell_type"] == "code"
                  and any(o.get("output_type") == "error" for o in c.get("outputs", []))]
        unexecuted = [i for i, c in enumerate(cells) if c in code and c.get("execution_count") is None]
        name = nb_path.name
        check(f"{name}: no error outputs", not errors, f"error output in cells {errors}")
        check(f"{name}: every code cell executed", not unexecuted, f"unexecuted cells {unexecuted}")
        check(f"{name}: has rendered outputs", any(c.get("outputs") for c in code), "no cell has any output")
        md_text = "\n".join("".join(c["source"]) for c in cells if c["cell_type"] == "markdown")
        external += check_links(name, md_text, nb_path.parent, anchors_in(md_text))
    return external


def check_dashboard():
    path = ROOT / "dashboard" / "index.html"
    if not path.exists():
        return check("dashboard/index.html exists", False, "run: python scripts/build_dashboard.py")
    html = path.read_text(encoding="utf-8")
    left = [p for p in ("<!-- Replace", "Replace:", "My DEP Project", "__TITLE__", "__DATA_JSON__", "your-username") if p in html]
    check("dashboard has no starter placeholders", not left, "found: " + ", ".join(left))

    m = re.search(r'<script id="dashboard-data" type="application/json">(.*?)</script>', html, re.S)
    try:
        data = json.loads(m.group(1).replace("<\\/", "</"))
        check("dashboard data parses and is complete", all(k in data for k in ("meta", "weekly", "scorecard", "insights", "limits")),
              "a section of the embedded data is missing")
    except Exception as exc:  # noqa: BLE001
        check("dashboard data parses and is complete", False, str(exc))

    scripts = re.findall(r'<script src="([^"]+)"', html)
    gone = [s for s in scripts if not (path.parent / s).exists()]
    check("dashboard script files exist", bool(scripts) and not gone, "missing: " + ", ".join(gone or ["no script tag found"]))

    try:
        import build_dashboard
        check("dashboard is up to date with the KPI tables", build_dashboard.render() == html,
              "run: python scripts/build_dashboard.py")
    except Exception as exc:  # noqa: BLE001
        check("dashboard is up to date with the KPI tables", False, f"could not rebuild: {exc}")

    wf = ROOT / ".github" / "workflows" / "pages.yml"
    wf_text = wf.read_text(encoding="utf-8") if wf.exists() else ""
    check("pages workflow publishes dashboard/", "path: dashboard/" in wf_text and "deploy-pages" in wf_text,
          "pages.yml should upload dashboard/ and use deploy-pages")


def check_readme():
    text = (ROOT / "README.md").read_text(encoding="utf-8") if (ROOT / "README.md").exists() else ""
    url = URL_RE.search(text)
    check("README contains the live dashboard URL", bool(url), "add the GitHub Pages URL near the top")
    check("README explains how to run the pipeline", "python scripts/run_pipeline.py" in text, "add the run command")
    return url.group(0) if url else None


def git_lines(*args):
    try:
        out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
        return out.stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return None


def check_hygiene():
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8") if (ROOT / ".gitignore").exists() else ""
    check(".gitignore excludes .env", re.search(r"^\.env\s*$", gi, re.M) is not None, "add a line: .env")
    tracked_env = git_lines("ls-files", ".env")
    tracked_zip = git_lines("ls-files", "*.zip")
    if tracked_env is None:
        record("WARN", "git history checks skipped", "not a git repository, or git is not installed")
        return
    check(".env is not tracked by git", not tracked_env, "run: git rm --cached .env")
    check("no .zip files tracked by git", not tracked_zip, "tracked: " + ", ".join(tracked_zip))


# --------------------------------------------------------------------------- online checks
def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (repo-check)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.read(3_000_000)


def check_online(live_url, external):
    if not live_url:
        return record("FAIL", "live dashboard URL available to test", "no URL in the README and none given with --url")
    base = live_url if live_url.endswith("/") else live_url + "/"
    try:
        status, body = fetch(base)
        check(f"live dashboard responds ({base})", status == 200, f"HTTP {status}")
        check("live dashboard shows the project title", b"Philippine Fuel Prices" in body, "page loaded but the title is missing")
        s2, _ = fetch(base + "vendor/plotly-cartesian.min.js")
        check("live dashboard charting library is served", s2 == 200, f"HTTP {s2}")
    except urllib.error.HTTPError as exc:
        check(f"live dashboard responds ({base})", False,
              f"HTTP {exc.code}. Is Pages enabled (Settings > Pages > GitHub Actions) and has the deploy run?")
    except Exception as exc:  # noqa: BLE001
        check(f"live dashboard responds ({base})", False, str(exc))

    for url in sorted(set(external) - {base, live_url}):
        try:
            status, _ = fetch(url)
            check(f"external link OK: {url}", status < 400, f"HTTP {status}")
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403, 429, 999):
                record("WARN", f"external link could not be verified: {url}",
                       f"HTTP {exc.code} (site blocks automated checks; open it by hand)")
            else:
                check(f"external link OK: {url}", False, f"HTTP {exc.code}")
        except Exception as exc:  # noqa: BLE001
            check(f"external link OK: {url}", False, str(exc))


def main():
    parser = argparse.ArgumentParser(description="QA checks for the repository.")
    parser.add_argument("--online", action="store_true", help="also test the live dashboard and external links")
    parser.add_argument("--url", help="live dashboard URL (default: the one in the README)")
    args = parser.parse_args()

    check_files()
    external = check_markdown() + check_notebooks()
    check_dashboard()
    readme_url = check_readme()
    check_hygiene()
    if args.online:
        check_online(args.url or readme_url, external)

    for status, name, detail in results:
        print(f"{status:<5} {name}" + (f"  ->  {detail}" if detail else ""))
    passed = sum(1 for s, *_ in results if s == "PASS")
    failed = sum(1 for s, *_ in results if s == "FAIL")
    warned = sum(1 for s, *_ in results if s == "WARN")
    print(f"\n{passed} passed, {failed} failed, {warned} warnings"
          + ("" if args.online else "  (offline: run with --online after deploying)"))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
