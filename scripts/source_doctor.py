#!/usr/bin/env python3
"""v13 source doctor (Saturdays, code only). For a feed that gave nothing on BAD_DAYS of the
last LOOKBACK days, find another route to the SAME outlet and write it to
feeds/source_overrides.json, which fetch_feeds.py reads. It never adds a new outlet.

Routes, first that works on two tries wins: a normal browser user agent, a Google `site:`
search, a Bing `site:` search. A fixed feed is retested weekly and goes back to its own
address when it recovers. A feed silent for PAUSE_DAYS with no route is paused, and still
retested every week.
"""
import datetime
import json
import time
import urllib.parse

import yaml

import fetch_feeds as ff
import source_health as sh

LOOKBACK, BAD_DAYS, PAUSE_DAYS, FRESH = 10, 7, 30, 3
BAD = ("refused", "timeout", "error", "bad_xml", "empty")


def outlet(url: str) -> str:
    host = urllib.parse.urlsplit(url).netloc.lower()
    for p in ("www.", "feeds.", "rss.", "feed."):
        host = host.removeprefix(p)
    return host


def routes(url: str) -> list:
    site = outlet(url)
    days = 7
    return [{"browser": True},
            {"use": "https://news.google.com/rss/search?" + urllib.parse.urlencode(
                {"q": f"site:{site} when:{days}d", "hl": "en-IN", "gl": "IN", "ceid": "IN:en"})},
            {"use": f"bing:site:{site}"}]


def works(job: dict, fix: dict, pause: float = 3.0) -> bool:
    """FRESH or more recent items, twice."""
    for n in range(2):
        if n:
            time.sleep(pause)
        j = {**job, "entries": [], "status": ""}
        ff.read_feed(j, {job["url"]: fix}, ff.Google())
        if len(j["entries"]) < FRESH:
            return False
    return True


def examine(jobs: list, rows: list, overrides: dict, date: str, check=works) -> list:
    """Updates `overrides` in place; returns plain-language lines about what changed."""
    notes, first = [], min((r["date"] for r in rows), default=date)
    bad = sh.bad_days(rows, date, LOOKBACK, BAD + tuple({r["status"] for r in rows if str(r.get("status")).startswith("http_")}))
    silent = sh.bad_days(rows, date, PAUSE_DAYS, BAD + tuple({r["status"] for r in rows if str(r.get("status")).startswith("http_")}))
    enough = (datetime.date.fromisoformat(date) - datetime.date.fromisoformat(first)).days >= PAUSE_DAYS
    for job in jobs:
        url = job["url"]
        if url in overrides:
            if check(job, {}):
                del overrides[url]
                notes.append(f"{url}: works again at its own address")
                continue
            if not overrides[url].get("paused"):
                if check(job, overrides[url]):
                    continue
                del overrides[url]
            # a broken fix, or a paused feed: look for a route again below
        elif bad.get(url, 0) < BAD_DAYS or ff.is_google(url):
            continue
        fix = next((r for r in routes(url) if check(job, r)), None)
        if fix:
            overrides[url] = {**fix, "since": date}
            notes.append(f"{url}: new route, " + ("browser identity" if fix.get("browser") else fix["use"][:60]))
        elif enough and silent.get(url, 0) >= PAUSE_DAYS:
            overrides[url] = {"paused": True, "since": date}
            notes.append(f"{url}: paused, nothing for {PAUSE_DAYS} days by any route")
        else:
            notes.append(f"{url}: no other route found yet")
    return notes


def main():
    now = datetime.datetime.now(datetime.timezone.utc)
    date = (now + datetime.timedelta(hours=5, minutes=30)).date().isoformat()
    rows = [json.loads(x) for x in ff.HEALTH_LOG.read_text().splitlines() if x.strip()] if ff.HEALTH_LOG.exists() else []
    overrides = ff.load_overrides()
    # the doctor looks over a week, so weekly writers are not called silent
    jobs = ff.jobs_from(yaml.safe_load(ff.SOURCES.read_text()), now, {})
    for j in jobs:
        j["cutoff"] = min(j["cutoff"], now - datetime.timedelta(days=7))
    notes = examine(jobs, rows, overrides, date)
    ff.OVERRIDES.write_text(json.dumps(overrides, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    print("\n".join(notes) or "every source is healthy")


if __name__ == "__main__":
    main()
