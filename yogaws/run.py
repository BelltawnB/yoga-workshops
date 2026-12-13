"""Monthly pipeline: studios → pages → AI extraction (+ Instagram + web sweep) → page + email.

Usage:
  python -m yogaws.run                 # all enabled regions
  python -m yogaws.run --region triangle-nc --limit 3   # quick test on 3 studios
  python -m yogaws.run --no-sweep --no-email
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
from datetime import date, timedelta
from pathlib import Path

import yaml

from . import instagram, notify, render
from .fetch import pick_event_links

ROOT = Path(__file__).resolve().parent.parent
DATA, DOCS = ROOT / "data", ROOT / "docs"


def miles(a_lat, a_lon, b_lat, b_lon):
    r = 3958.8
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def load_json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def save_json(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=True))


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def event_id(e: dict) -> str:
    key = f"{norm(e.get('venue'))}|{norm(e['title'])[:60]}|{e['start_date']}"
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def valid_date(s: str) -> bool:
    return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", s or ""))


def load_studios(region: dict) -> list[dict]:
    with open(ROOT / region["studios_csv"], newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("name") or "").strip()]
    c = region["center"]
    keep = []
    for r in rows:
        try:
            d = miles(c["lat"], c["lon"], float(r["lat"]), float(r["lon"]))
        except (TypeError, ValueError):
            d = 0.0  # no coordinates: keep it, trust the list
        if d <= region["radius_miles"]:
            r["distance"] = round(d, 1)
            keep.append(r)
    return keep


def resolve_links(studios, region, ai, cache):
    """Fill in missing websites/handles once via web search; cached in data/resolved.json."""
    for s in studios:
        key = f"{region['slug']}|{s['name']}"
        if key in cache:
            r = cache[key]
        elif not s.get("website") and not s.get("events_url"):
            print(f"Looking up website for {s['name']}…")
            try:
                r = ai.resolve_studio(s["name"], s["town"], region["country"])
            except Exception as e:
                print(f"  lookup failed: {e}")
                continue
            cache[key] = r
        else:
            continue
        for f in ("website", "events_url", "instagram"):
            if not s.get(f) and r.get(f):
                s[f] = r[f]
        if r.get("still_open") is False:
            s["closed"] = "1"


def scrape_studio(s, browser, cfg) -> tuple[str, str | None]:
    """Return (text, error)."""
    start_url = s.get("events_url") or s.get("website")
    if not start_url:
        return "", "no website found"
    chunks, err = [], None
    try:
        text, links = browser.get(start_url)
        chunks.append(f"[{start_url}]\n{text}")
        if s.get("kind") != "aggregator":
            for url in pick_event_links(start_url, links, cfg["max_pages_per_studio"] - 1):
                try:
                    t, _ = browser.get(url)
                    chunks.append(f"[{url}]\n{t}")
                except Exception as e:
                    print(f"  sub-page failed {url}: {e.__class__.__name__}")
    except Exception as e:
        err = f"could not load {start_url} ({e.__class__.__name__})"
    return "\n\n".join(chunks)[: cfg["max_chars_per_studio"]], err


def clean(events, s_name, s_town, source, start, end):
    out = []
    for e in events:
        sd, ed = e.get("start_date", ""), e.get("end_date") or e.get("start_date", "")
        if not valid_date(sd):
            continue
        if not valid_date(ed) or ed < sd:
            ed = sd
        if ed < start or sd > end:
            continue
        e = {k: (v.strip() if isinstance(v, str) else v) for k, v in e.items()}
        e.update(start_date=sd, end_date=ed, source=source)
        e["venue"] = e.get("venue") or s_name
        e["town"] = e.get("town") or s_town
        e["category"] = e.get("category") or "other special event"
        for f in ("url", "time", "teacher", "price", "summary"):
            e[f] = e.get(f) or ""
        if not e["url"].startswith(("http://", "https://")):
            e["url"] = ""
        e["id"] = event_id(e)
        out.append(e)
    return out


def dedupe(events):
    seen, out = {}, []
    for e in sorted(events, key=lambda e: (e["source"] == "web search", e["start_date"])):
        k = (norm(e["title"])[:40], e["start_date"])
        if k in seen:
            continue  # studio-site version wins over web-search duplicate
        seen[k] = True
        out.append(e)
    return sorted(out, key=lambda e: (e["start_date"], e["title"]))


def run_region(region, cfg, args, ai, browser):
    today = date.today()
    start, end = today.isoformat(), (today + timedelta(days=cfg["lookahead_days"])).isoformat()
    studios = load_studios(region)
    if args.limit:
        studios = studios[: args.limit]
    print(f"\n=== {region['name']}: {len(studios)} sources ===")

    cache_path = DATA / "resolved.json"
    cache = load_json(cache_path, {})
    resolve_links(studios, region, ai, cache)
    save_json(cache_path, cache)

    events, problems = [], []
    for s in studios:
        if s.get("closed"):
            problems.append(f"{s['name']}: appears closed (remove from list?)")
            continue
        print(f"- {s['name']} ({s['town']})")
        text, err = scrape_studio(s, browser, cfg)
        ig = instagram.recent_captions(s.get("instagram", "")) if instagram.enabled() else ""
        if err:
            problems.append(f"{s['name']}: {err}")
        if len(text.strip()) < 200 and not ig:
            if not err:
                problems.append(f"{s['name']}: page had almost no text")
            continue
        try:
            found = ai.extract_events(s["name"], s["town"], text + ("\n\n" + ig if ig else ""),
                                      start, start, end)
        except Exception as e:
            problems.append(f"{s['name']}: AI extraction failed ({e.__class__.__name__})")
            continue
        kind = "aggregator" if s.get("kind") == "aggregator" else "studio site"
        got = clean(found, "" if kind == "aggregator" else s["name"], s["town"], kind, start, end)
        print(f"  {len(got)} events")
        events += got

    if not args.no_sweep and region.get("web_sweep_queries"):
        mr = f"{today.strftime('%B')} {today.year} - " \
             f"{(today + timedelta(days=cfg['lookahead_days'])).strftime('%B %Y')}"
        qs = [q.format(month_range=mr) for q in region["web_sweep_queries"]]
        print("Web sweep…")
        try:
            got = clean(ai.web_sweep(region, start, start, end, qs), "", "", "web search", start, end)
            print(f"  {len(got)} events")
            events += got
        except Exception as e:
            problems.append(f"Web sweep failed ({e.__class__.__name__}: {e})")

    events = dedupe(events)

    seen_path = DATA / f"seen-{region['slug']}.json"
    seen = load_json(seen_path, {})
    first_run = not seen
    for e in events:
        e["is_new"] = (not first_run) and e["id"] not in seen
        seen.setdefault(e["id"], start)
    cutoff = (today - timedelta(days=400)).isoformat()
    save_json(seen_path, {k: v for k, v in seen.items() if v >= cutoff})

    render.write_region(DOCS / region["slug"], region["name"], events, problems, region.get("subtitle", ""))
    print(f"Wrote {len(events)} events, {len(problems)} problems")

    if not args.no_email:
        base = os.getenv("PAGES_URL", "").rstrip("/")
        try:
            notify.send_summary(region["name"], events, f"{base}/{region['slug']}/", len(problems))
        except Exception as e:  # never lose a run's results over email
            print(f"Email failed: {e.__class__.__name__}: {e}")
    return events


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--region")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--no-sweep", action="store_true")
    p.add_argument("--no-email", action="store_true")
    args = p.parse_args(argv)

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    regions = [r for r in cfg["regions"] if r.get("enabled") and (not args.region or r["slug"] == args.region)]

    from .ai import AI
    from .fetch import Browser
    ai, browser = AI(cfg), Browser()
    try:
        for r in regions:
            run_region(r, cfg, args, ai, browser)
    finally:
        browser.close()
    render.write_home(DOCS, [r for r in cfg["regions"] if r.get("enabled")])
    print(f"\nAPI usage: {ai.usage}")


if __name__ == "__main__":
    main()
