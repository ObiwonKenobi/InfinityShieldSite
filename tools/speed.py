#!/usr/bin/env python3
"""
Exploitation speed metrics for the rolling brief.

Two sources feed the "Exploitation speed" section:

1. Computed (refresh() and summarize()): every CISA KEV entry, joined to the date NVD
   published the CVE. The NVD API returns all KEV CVEs in one query (hasKev), so a refresh
   is one or two requests. The join is reduced to one row per KEV entry
   (cve, published, added, ransomware) and written to brief/data/speed.json. If NVD or
   the KEV feed is unreachable the old snapshot is kept, as kev.py does.

   KEV lag = days from NVD publication to the KEV dateAdded. Negative lags (CISA added the
   CVE before NVD published it) count as 0 for the median and as "on or before
   publication" for the share. The headline figures use the new-CVE cohort only: CVEs
   published no more than 365 days before they were added. Older CVEs added to the
   catalog (the backlog CISA loaded in 2021 and 2022, and old bugs found in use later)
   would otherwise swamp the median with lags measured in years. Never change these
   definitions quietly; a trend line is only useful if the definition holds still.

2. Curated (load_indicators()): brief/data/indicators.json, figures copied from vendor
   and government reports (breakout time, dwell time, time to exploit, and so on) plus
   AI-attributed activity reported by the AI provider or a government agency. The weekly
   run edits that file by hand when a new edition is published; validate_indicators()
   checks it.
"""
import datetime as dt
import json
import statistics
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT = ROOT / "brief" / "data" / "speed.json"
INDICATORS = ROOT / "brief" / "data" / "indicators.json"
KEV_FEED = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
NVD_API = "https://services.nvd.nist.gov/rest/json/cves/2.0?hasKev&resultsPerPage=2000&startIndex={}"
NEW_CVE_DAYS = 365
UA = {"User-Agent": "infinityshield-brief-build/1.0"}


def _get(url, timeout):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.load(r)


def refresh(timeout=90):
    try:
        feed = _get(KEV_FEED, timeout)
        published, start = {}, 0
        while True:
            page = _get(NVD_API.format(start), timeout)
            for v in page.get("vulnerabilities", []):
                c = v.get("cve", {})
                if c.get("id") and c.get("published"):
                    published[c["id"]] = c["published"][:10]
            start += page.get("resultsPerPage", 0)
            if not page.get("resultsPerPage") or start >= page.get("totalResults", 0):
                break
    except Exception as e:  # network policy, timeout, rate limit, bad JSON: keep the old snapshot
        print(f"speed: not refreshed ({e.__class__.__name__}: {e}); using snapshot if present", file=sys.stderr)
        return False
    rows, missing = [], 0
    for v in feed.get("vulnerabilities", []):
        cve = v.get("cveID")
        if cve not in published:
            missing += 1
            continue
        rows.append([cve, published[cve], v.get("dateAdded"), 1 if str(v.get("knownRansomwareCampaignUse", "")).lower() == "known" else 0])
    snap = {
        "fetched": dt.date.today().isoformat(),
        "catalogVersion": feed.get("catalogVersion"),
        "kevCount": feed.get("count"),
        "unmatched": missing,
        "fields": ["cve", "nvdPublished", "kevAdded", "ransomware"],
        "rows": sorted(rows, key=lambda r: (r[2], r[0])),
    }
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(snap, separators=(",", ":")).replace("],[", "],\n[") + "\n", encoding="utf-8")
    print(f"speed: snapshot written, {len(rows)} KEV entries joined to NVD dates, {missing} without an NVD date")
    return True


def load():
    if not SNAPSHOT.exists():
        return None
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def _d(s):
    return dt.date.fromisoformat(s)


def _stats(rows):
    """rows: list of (lag_days, ransomware). Returns the cohort figures, or None when empty."""
    if not rows:
        return None
    lags = [max(lag, 0) for lag, _ in rows]
    n = len(rows)
    return {
        "n": n,
        "median": statistics.median(lags),
        "within7": sum(1 for lag in lags if lag <= 7) / n,
        "within7_n": sum(1 for lag in lags if lag <= 7),
        "sameday": sum(1 for lag, _ in rows if lag <= 0) / n,
        "ransomware": sum(r for _, r in rows) / n,
    }


def _cohort(snap, start, end):
    new, old = [], 0
    for cve, pub, added, ransom in snap["rows"]:
        a = _d(added)
        if not (start <= a <= end):
            continue
        lag = (a - _d(pub)).days
        if lag <= NEW_CVE_DAYS:
            new.append((lag, ransom))
        else:
            old += 1
    return new, old


def _month_end(y, m):
    return (dt.date(y + (m == 12), m % 12 + 1, 1)) - dt.timedelta(days=1)


def summarize(snap, window_start, window_end, months=24):
    new, old = _cohort(snap, window_start, window_end)
    ly_new, _ = _cohort(snap, window_start.replace(year=window_start.year - 1), window_end.replace(year=window_end.year - 1))
    monthly = []
    # the series ends with the last full month on or before the window end
    y, m = window_end.year, window_end.month
    if window_end == _month_end(y, m):
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    for _ in range(months):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        s, e = dt.date(y, m, 1), _month_end(y, m)
        c, o = _cohort(snap, s, e)
        monthly.append({"start": s, "end": e, "stats": _stats(c), "old": o})
    monthly.reverse()
    first = min(_d(r[2]) for r in snap["rows"]) if snap["rows"] else window_end
    yearly = []
    for yr in range(max(first.year, 2022), window_end.year + 1):
        s, e = dt.date(yr, 1, 1), min(dt.date(yr, 12, 31), window_end)
        c, o = _cohort(snap, s, e)
        yearly.append({"year": yr, "partial": e < dt.date(yr, 12, 31), "end": e, "stats": _stats(c), "old": o})
    return {
        "window": _stats(new),
        "window_old": old,
        "last_year": _stats(ly_new),
        "monthly": monthly,
        "yearly": yearly,
        "snapshot_date": snap.get("fetched"),
        "catalog_version": snap.get("catalogVersion"),
        "rows": len(snap["rows"]),
        "unmatched": snap.get("unmatched", 0),
    }


def load_indicators():
    if not INDICATORS.exists():
        return None
    return json.loads(INDICATORS.read_text(encoding="utf-8"))


def validate_indicators(ind, today):
    """Problems that should stop a build, plus warnings that should only be printed."""
    problems, warnings = [], []
    if ind is None:
        return problems, warnings
    for i, r in enumerate(ind.get("indicators", [])):
        for k in ("metric", "value", "definition", "publisher", "report", "published", "url"):
            if not r.get(k):
                problems.append(f"indicators[{i}] missing {k}")
        if r.get("url") and not str(r["url"]).startswith("https://"):
            problems.append(f"indicators[{i}] url must be https")
        try:
            pub = dt.date.fromisoformat(r["published"] + {4: "-01-01", 7: "-01"}.get(len(r.get("published", "")), ""))
            if (today - pub).days > 730:
                warnings.append(f'indicators[{i}] {r.get("metric")}: {r.get("report")} is over two years old; look for a newer edition')
        except (ValueError, TypeError, KeyError):
            problems.append(f"indicators[{i}] published must be YYYY-MM-DD, YYYY-MM, or YYYY when the day is not published")
    for i, r in enumerate(ind.get("ai_reports", [])):
        for k in ("date", "publisher", "title", "summary", "url"):
            if not r.get(k):
                problems.append(f"ai_reports[{i}] missing {k}")
        if r.get("url") and not str(r["url"]).startswith("https://"):
            problems.append(f"ai_reports[{i}] url must be https")
    return problems, warnings


if __name__ == "__main__":
    ok = refresh()
    sys.exit(0 if ok or SNAPSHOT.exists() else 1)
