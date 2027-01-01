#!/usr/bin/env python3
"""Fetch every RSS/Atom feed in sources.yaml -> feeds/latest.json

WHY THIS EXISTS
---------------
Claude Code routines run in a sandboxed cloud VM whose outbound network is
filtered to a small allowlist (package registries etc.). Fetching news feeds
from inside that sandbox returns 403 for every publisher domain. This script
runs on GitHub Actions instead, which has full internet, fetches the feeds,
and commits the results into the repo. The routine then simply READS this
file -- it never needs network access at all.

GitHub does the dumb, reliable plumbing. Claude does only the editing.

Single source of truth: this reads the SAME sources.yaml the routine uses,
so you only ever edit your feed list in one place.
"""
import json
import os
import subprocess
import sys
import time
import re
import html
import ssl
import datetime
import pathlib
import urllib.error
import urllib.parse
import urllib.request
import feedparser
import yaml

# B7 audit (Jul 2026) fix: some feed parse failures logged as "invalid XML"
# turned out to be a TLS handshake/cert issue in disguise — feedparser's bozo
# exception doesn't distinguish "the runner's default trust store rejected
# this cert chain" from "the XML itself is malformed," and a handshake that
# dies mid-response can leave feedparser holding a truncated, unparseable
# document. Force a current, complete CA bundle (certifi's) as the process
# default rather than trusting whatever the runner ships, so a feed's real
# health isn't confounded by the environment's trust store.
try:
    import certifi
    _SSL_CTX = ssl.create_default_context(cafile=certifi.where())
    ssl._create_default_https_context = lambda: _SSL_CTX
except ImportError:
    _SSL_CTX = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
SOURCES = ROOT / "sources.yaml"
OUT = ROOT / "feeds" / "latest.json"
# v13: sources that repair themselves (docs/V13_PLAN.md, Phase 4)
HEALTH_LOG = ROOT / "feeds" / "source_health.jsonl"        # one row per day + one per feed that needed help
OVERRIDES = ROOT / "feeds" / "source_overrides.json"       # written by source_doctor.py on Saturdays
HEALTH_DAYS = 60
RESCUE_GOOGLE, RESCUE_SHARE = 5, 0.15      # this many refused searches / failed feeds: use a fresh machine
GOOGLE_BREAKER = 3                         # stop asking Google after this many refusals in a row

# A realistic UA — many publishers 403 a blank/python UA but allow a browser-like one.
UA = "Mozilla/5.0 (compatible; DailyCactusBot/1.0)"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36")

MAX_PER_FEED = 25      # generous cap; Claude does the real editorial selection.
                       # 8 -> 12 (owner, Jul 2026): sections looked starved
                       # (2-story agritech days) — candidate breadth protects
                       # against missing a good story buried lower in a feed.
                       # 12 -> 25 (29 Jul 2026): at 12, THIRTY-FIVE of 51 feeds
                       # (69%) were hitting the cap — Guardian Tech serves 29
                       # items and contributed 12. The narrowest point in the
                       # whole pipeline was its very first step, and stories
                       # were being discarded before anything had looked at
                       # them. This costs NO model tokens: what the routine
                       # actually reads is bounded separately by
                       # SECTION_HARD_CAP and TOKEN_BUDGET_CHARS in
                       # build_digest.py. It buys more choice at the same spend.
SUMMARY_CHARS = 200    # lighter candidates -> fewer input tokens, no stories lost
                       # (the editor only needs the gist to rank; it rewrites anyway)
HOURS_WINDOW = 36      # keep recent-ish items; routine applies a stricter 24h filter

_IMG_IN_HTML = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
_TAG = re.compile(r"<[^>]+>")


def strip_html(text: str) -> str:
    if not text:
        return ""
    text = _TAG.sub(" ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def first_img_in_html(*blobs) -> str | None:
    for blob in blobs:
        if not blob:
            continue
        m = _IMG_IN_HTML.search(blob)
        if m:
            return m.group(1)
    return None


def extract_image(entry) -> str | None:
    """Best-effort thumbnail URL, trying the common feed image conventions in
    priority order. Returns None if the entry carries no usable image."""
    # 1. <media:thumbnail> — usually small, ideal for a sidebar thumb
    for thumb in entry.get("media_thumbnail", []) or []:
        if thumb.get("url"):
            return thumb["url"]
    # 2. <media:content> — images only (can also carry video/audio)
    for c in entry.get("media_content", []) or []:
        medium = (c.get("medium") or "").lower()
        ctype = (c.get("type") or "").lower()
        if c.get("url") and (medium == "image" or ctype.startswith("image")):
            return c["url"]
    # 3. <enclosure> with an image MIME type
    for link in entry.get("links", []) or []:
        if link.get("rel") == "enclosure" and link.get("type", "").startswith("image"):
            if link.get("href"):
                return link["href"]
    # 4. first <img> inside content:encoded / description HTML
    content_html = ""
    if entry.get("content"):
        content_html = entry["content"][0].get("value", "")
    return first_img_in_html(content_html, entry.get("summary", ""))


def entry_time(entry):
    for key in ("published_parsed", "updated_parsed"):
        t = entry.get(key)
        if t:
            return datetime.datetime(*t[:6], tzinfo=datetime.timezone.utc)
    return None


def outlet_name(parsed, fallback: str) -> str:
    return parsed.get("feed", {}).get("title") or fallback


def gnews_fields(entry, title: str):
    """Google News titles look like 'Headline - Publisher' and carry the real
    publisher in a <source> tag. Pull the outlet out and clean the headline so
    the paper attributes the original source, not 'Google News'."""
    outlet = None
    src = entry.get("source")
    if isinstance(src, dict):
        outlet = src.get("title")
    # Always strip a trailing ' - Publisher' from the headline when present.
    if " - " in title:
        head, tail = title.rsplit(" - ", 1)
        if 0 < len(tail) <= 45:
            if not outlet:
                outlet = tail.strip()
            title = head.strip()
    return title, (outlet or "Google News")


def is_google(url: str) -> bool:
    return "news.google.com" in url


def _fetch_feed(url: str, ua: str = UA):
    """(parsed feed or None, status). We fetch the bytes ourselves: feedparser's own
    gzip-aware fetcher corrupted some feeds (nature.com, Jul 2026).
    v13 status: ok | empty | refused (403/429/503, or Google's "Sorry" page) | timeout |
    http_<code> | bad_xml | error. The old code hid the reason and asked a second time
    straight after a refusal, which only makes a refusal last longer."""
    if os.environ.get("DC_FORCE_REFUSAL") and is_google(url):        # test switch
        return None, "refused"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": ua})
        with urllib.request.urlopen(req, timeout=20, context=_SSL_CTX) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as ex:
        return None, "refused" if ex.code in (403, 429, 503) else f"http_{ex.code}"
    except Exception as ex:                               # noqa: BLE001
        return None, "timeout" if "timed out" in str(ex).lower() else "error"
    return parse_feed(raw, url)


def parse_feed(raw: bytes, url: str = ""):
    parsed = feedparser.parse(raw)
    if parsed.get("entries"):
        return parsed, "ok"            # bozo WITH entries is a sloppy but usable feed
    if re.search(rb"<title>\s*Sorry|unusual traffic|/sorry/", raw[:20000], re.I):
        return None, "refused"
    return (None, "bad_xml") if parsed.get("bozo") else (parsed, "empty")


def best_summary(entry) -> str:
    """Prefer the entry summary; fall back to content body (some feeds, e.g.
    Indian Express, ship empty summaries with the text in content)."""
    raw = entry.get("summary", "")
    if not raw and entry.get("content"):
        raw = entry["content"][0].get("value", "")
    return strip_html(raw)[:SUMMARY_CHARS]


def entries_from(parsed, url: str, cutoff, section_name: str) -> list:
    """The usable, recent entries of one parsed feed."""
    src, gnews, out = outlet_name(parsed, section_name), is_google(url), []
    for e in parsed.entries:
        if len(out) >= MAX_PER_FEED:
            break
        et = entry_time(e)
        if et and et < cutoff:                            # drop clearly-old items
            continue
        link = e.get("link")
        if not link:
            continue
        title = strip_html(e.get("title", "")) or "(untitled)"
        entry_src = src
        if gnews:
            if not et:
                # A5: undated Google News items bypass the recency cutoff above
                # entirely: drop them. Undated items of trusted publisher feeds
                # are only penalised downstream.
                continue
            title, entry_src = gnews_fields(e, title)
            summary = ""                                  # gnews summaries are noisy link-lists
        else:
            summary = best_summary(e)
        out.append({
            "title": title,
            "link": link,
            "source": entry_src,
            "published": et.isoformat() if et else None,
            "summary": summary,
            "image_url": extract_image(e),
            "feed_url": url,                              # B8: source audit: which feed this came from
        })
    return out


# ---- v13: second routes -----------------------------------------------------
def bing_queries(url: str) -> list:
    """The same words as a Google News search, as Bing searches. Long OR lists are cut
    into pieces of 4 alternatives, because Bing returns little for very long queries."""
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).get("q", [""])[0]
    q = re.sub(r"\s*when:\d+[dh]", "", q).strip()
    if not q:
        return ["India news", "world news"] if is_google(url) else []
    m = re.match(r"\(([^()]*)\)(.*)$", q)
    alts = m.group(1).split(" OR ") if m else []
    if len(alts) <= 6:
        return [q]
    return [f"({' OR '.join(alts[i:i + 4])}){m.group(2)}" for i in range(0, len(alts), 4)]


def site_query(url: str) -> str:
    """'site:theprint.in defence' for https://theprint.in/category/defence/feed/: the outlet,
    plus the section word so two feeds of one outlet don't return the same stories."""
    u = urllib.parse.urlsplit(url)
    host = re.sub(r"^(www|feeds|rss|feed)\.", "", u.netloc.lower())
    words = [w for w in re.findall(r"[a-z]{4,}", re.sub(r"\.\w+$", "", u.path.lower()))
             if w not in {"feed", "feeds", "feeder", "default", "category", "section", "index", "atom", "news", "articles"}]
    return f"site:{host}" + (f" {words[-1]}" if words else "")


def bing_entries(queries: list, url: str, cutoff, pause: float = 1.0) -> list:
    """Entries from Bing News RSS. Links are the publisher's own; undated items are dropped."""
    out, seen = [], set()
    for n, q in enumerate(queries):
        if n:
            time.sleep(pause)
        parsed, status = _fetch_feed("https://www.bing.com/news/search?" +
                                     urllib.parse.urlencode({"q": q, "format": "rss", "qft": 'sortbydate="1"'}), BROWSER_UA)
        if status != "ok":
            continue
        for e in parsed.entries:
            link = urllib.parse.parse_qs(urllib.parse.urlsplit(e.get("link", "")).query).get("url", [e.get("link", "")])[0]
            et = entry_time(e)
            if not link.startswith("http") or link in seen or not et or et < cutoff:
                continue
            seen.add(link)
            outlet = e.get("news_source") or urllib.parse.urlsplit(link).netloc.replace("www.", "")
            out.append({"title": strip_html(e.get("title", "")), "link": link,
                        "source": re.sub(r"\s+on MSN(\.com)?$", "", outlet),
                        "published": et.isoformat(), "summary": strip_html(e.get("summary", ""))[:SUMMARY_CHARS],
                        "image_url": e.get("news_image"), "feed_url": url, "route": "bing"})
    return out[:MAX_PER_FEED]


def carried_entries(url: str, slug: str, cutoff, previous: dict) -> list:
    """Last resort: that feed's own entries from yesterday's file, if still in the window.
    Anything already printed is dropped later by its link."""
    out = []
    for sec in (previous or {}).get("sections") or []:
        for e in sec.get("entries") or [] if sec.get("slug") == slug else []:
            try:
                fresh = e.get("published") and datetime.datetime.fromisoformat(e["published"]) >= cutoff
            except ValueError:
                fresh = False
            if e.get("feed_url") == url and fresh:
                out.append({**e, "route": "carried"})
    return out


def previous_latest() -> dict:
    try:
        return json.loads(subprocess.run(["git", "show", "HEAD:feeds/latest.json"], cwd=ROOT, check=True,
                                         capture_output=True, timeout=60).stdout)
    except Exception:                                     # noqa: BLE001
        return {}


def load_overrides() -> dict:
    try:
        return json.loads(OVERRIDES.read_text())
    except Exception:                                     # noqa: BLE001
        return {}


class Google:
    """Paces Google News searches and stops asking after GOOGLE_BREAKER refusals in a row."""
    def __init__(self):
        self.row = 0

    def fetch(self, url, ua=UA):
        if not is_google(url):
            return _fetch_feed(url, ua)
        if self.row >= GOOGLE_BREAKER:
            return None, "refused"
        time.sleep(0 if os.environ.get("DC_FORCE_REFUSAL") else 1.5)   # v8: ~25 searches from one runner IP
        parsed, status = _fetch_feed(url, ua)
        self.row = self.row + 1 if status == "refused" else 0
        return parsed, status


def read_feed(job: dict, overrides: dict, google: Google, ua: str | None = None) -> None:
    """Fetch one feed into job['entries'] / job['status'], using the source doctor's fix if any."""
    fix = overrides.get(job["url"]) or {}
    use = fix.get("use") or job["url"]
    if use.startswith("bing:"):
        job["entries"] = bing_entries([use[5:]], job["url"], job["cutoff"])
        job["status"], job["route"] = ("ok" if job["entries"] else "empty"), "doctor"
        return
    parsed, job["status"] = google.fetch(use, ua or (BROWSER_UA if fix.get("browser") else UA))
    job["entries"] = entries_from(parsed, use, job["cutoff"], job["name"]) if parsed else []
    for e in job["entries"]:
        e["feed_url"] = job["url"]
    if fix and job["status"] == "ok":
        job["route"] = "doctor"


def failed(job) -> bool:
    return job["status"] not in ("ok", "empty")


def needs_rescue(jobs: list) -> bool:
    bad = [j for j in jobs if failed(j)]
    return sum(is_google(j["url"]) and j["status"] == "refused" for j in bad) >= RESCUE_GOOGLE \
        or len(bad) > RESCUE_SHARE * max(len(jobs), 1)


def second_routes(jobs: list, previous: dict) -> None:
    """For every feed still failing: Bing, then yesterday's unprinted headlines."""
    for j in (j for j in jobs if failed(j)):
        j["first_status"] = j.get("first_status") or j["status"]
        queries = bing_queries(j["url"]) if is_google(j["url"]) \
            else [site_query(j["url"])]
        got = bing_entries(queries, j["url"], j["cutoff"])
        if got:
            j.update(entries=got, status="ok", route="bing")
            continue
        got = carried_entries(j["url"], j["slug"], j["cutoff"], previous)
        if got:
            j.update(entries=got, route="carried")        # still counts as not reached


def jobs_from(cfg: dict, now, overrides: dict) -> list:
    return [{"url": url, "slug": s.get("slug"), "name": s["name"], "status": "", "entries": [],
             "cutoff": now - datetime.timedelta(hours=s.get("window_hours", HOURS_WINDOW))}
            for s in cfg.get("sections", []) for url in s.get("feeds", []) or []
            if not (overrides.get(url) or {}).get("paused")]


def build_payload(cfg: dict, jobs: list, now) -> dict:
    out_sections = []
    for section in cfg.get("sections", []):
        mine = [j for j in jobs if j["slug"] == section.get("slug")]
        out_sections.append({
            "name": section["name"],
            "slug": section.get("slug"),
            "angle": section.get("angle", ""),
            "max_stories": section.get("max_stories"),
            "shortlist": section.get("shortlist"),        # v13: longer, headline-only list
            "per_source": section.get("per_source"),
            "beta": section.get("beta", False),
            "weekend_only": section.get("weekend_only", False),  # B6
            "window_hours": section.get("window_hours", HOURS_WINDOW),   # A5: build_digest enforces it again
            "feeds_ok": sum(not failed(j) for j in mine),
            "feeds_failed": sum(failed(j) for j in mine),
            "entries": [e for j in mine for e in j["entries"]],
        })
    bad = [j for j in jobs if failed(j)]
    return {
        "generated_at": now.isoformat(),
        "stats": {
            "feeds_total": len(jobs),
            "feeds_ok": len(jobs) - len(bad),
            "feeds_failed": len(bad),
            "total_entries": sum(len(s["entries"]) for s in out_sections),
        },
        "failed_feeds": [{"url": j["url"], "slug": j["slug"], "error": j["status"], "route": j.get("route", "")}
                         for j in bad],
        "repaired_feeds": [{"url": j["url"], "slug": j["slug"], "error": j.get("first_status", ""), "route": j["route"]}
                           for j in jobs if not failed(j) and j.get("route") in ("bing", "retry", "fresh-machine")],
        "empty_feeds": [j["url"] for j in jobs if not j["entries"] and not failed(j)],
        "sections": out_sections,
    }


def log_health(payload: dict, date: str) -> list:
    """Append today's rows to source_health.jsonl (kept HEALTH_DAYS) and return all rows."""
    rows = []
    if HEALTH_LOG.exists():
        for line in HEALTH_LOG.read_text().splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
    keep = (datetime.date.fromisoformat(date) - datetime.timedelta(days=HEALTH_DAYS)).isoformat()
    rows = [r for r in rows if keep <= r.get("date", "") and r["date"] != date]
    st = payload["stats"]
    rows.append({"date": date, "total": st["feeds_total"], "ok": st["feeds_ok"], "entries": st["total_entries"]})
    rows += [{"date": date, "url": f["url"], "section": f["slug"], "status": f["error"], "route": f["route"]}
             for f in payload["failed_feeds"] + payload["repaired_feeds"]]
    rows += [{"date": date, "url": u, "status": "empty", "route": ""} for u in payload["empty_feeds"]]
    HEALTH_LOG.parent.mkdir(parents=True, exist_ok=True)
    HEALTH_LOG.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    return rows


def set_output(name: str, value: str) -> None:
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"{name}={value}\n")


def write(payload: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False))
    st = payload["stats"]
    print(f"Wrote {OUT.relative_to(ROOT) if OUT.is_relative_to(ROOT) else OUT}")
    print(f"Feeds OK: {st['feeds_ok']}/{st['feeds_total']} | entries: {st['total_entries']}")
    for name, label in (("repaired_feeds", "Repaired"), ("failed_feeds", "Failed")):
        for f in payload[name]:
            print(f"  {label}: {f['url']}  ->  {f['error']} {f['route'] and 'via ' + f['route']}")


def restore_jobs(jobs: list, latest: dict) -> None:
    """--repair: put the first machine's results back on the job list; only the failures are refetched."""
    bad = {f["url"]: f["error"] for f in latest.get("failed_feeds") or []}
    fixed = {f["url"]: f for f in latest.get("repaired_feeds") or []}
    by = {}
    for sec in latest.get("sections") or []:
        for e in sec.get("entries") or []:
            by.setdefault((sec.get("slug"), e.get("feed_url")), []).append(e)
    for j in jobs:
        j["entries"] = by.get((j["slug"], j["url"]), [])
        j["status"] = bad.get(j["url"]) or ("ok" if j["entries"] else "empty")
        if j["url"] in fixed:
            j.update(first_status=fixed[j["url"]]["error"], route=fixed[j["url"]]["route"])


def main() -> None:
    repair = "--repair" in sys.argv
    cfg = yaml.safe_load(SOURCES.read_text())
    now = datetime.datetime.now(datetime.timezone.utc)
    overrides, google = load_overrides(), Google()
    jobs = jobs_from(cfg, now, overrides)

    if repair:
        restore_jobs(jobs, json.loads(OUT.read_text()))
        for j in [j for j in jobs if failed(j)]:
            j["first_status"] = j["status"]
            read_feed(j, overrides, google)
            if not failed(j):
                j["route"] = "fresh-machine"
    else:
        for j in jobs:
            read_feed(j, overrides, google)
        for j in [j for j in jobs if failed(j)]:          # once more, after all the others
            if is_google(j["url"]) and j["status"] == "refused":
                continue
            j["first_status"] = j["status"]
            read_feed(j, overrides, google, BROWSER_UA)
            if not failed(j):
                j["route"] = "retry"
        if needs_rescue(jobs) and os.environ.get("GITHUB_OUTPUT"):
            write(build_payload(cfg, jobs, now))          # a fresh machine takes over from here
            set_output("rescue", "true")
            print("RESCUE: too many refusals on this machine; handing over to a fresh one")
            return
    second_routes(jobs, previous_latest())
    payload = build_payload(cfg, jobs, now)
    write(payload)
    try:
        import source_health
        ist = now + datetime.timedelta(hours=5, minutes=30)
        source_health.report(log_health(payload, ist.date().isoformat()), ist.date().isoformat())
    except Exception as ex:                               # noqa: BLE001  (never costs the paper)
        print(f"health log skipped ({ex})")


if __name__ == "__main__":
    main()
