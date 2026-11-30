#!/usr/bin/env python3
"""Monthly self-check (v12.1, 30 Nov 2026). Plain code, NO model calls, so it costs
no Claude usage. Reads a month of published editions (+ drafts, logs) and writes a
scorecard to reports/monthly/<YYYY-MM>.md with a flag on every target that was missed.

    python3 scripts/monthly_check.py            # last month (IST)
    python3 scripts/monthly_check.py 2026-11    # a given month

Published editions come from EDITIONS_DIR (a gh-pages checkout of editions/), else
from `git show origin/gh-pages:editions/<date>.json`. The monthly.yml workflow runs this
on the 1st and opens an issue (GitHub emails the owner). The deep review that follows
is done by hand with Claude Code: see docs/MONTHLY_REVIEW.md.
"""
from __future__ import annotations

import calendar
import collections
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import storymatch as sm  # noqa: E402

REPORTS = ROOT / "reports" / "monthly"
TECH = {"ai", "deep-tech", "india-deep-tech", "indian-startups"}
AI_RX = re.compile(r"\bAI\b|artificial intelligence|\bLLMs?\b|chatbot|\bchips?\b|semiconductor|"
                   r"data cent(?:re|er)s?|nvidia|\bGPUs?\b|compute\b", re.I)

# Targets (from CLAUDE.md / prompts / docs/V12_PLAN.md). Change here if the rules change.
TARGETS = {
    "cards_min": 24, "cards_max": 30,       # full cards per paper
    "tech_share_max": 0.36,                 # code cap is 1/3; small slack for rounding
    "india_min": 4, "world_min": 3, "science_min": 1, "sport_culture_min": 1,
    "repeats_max": 0,                       # same story within 7 days reaching readers
    "followups_per_paper_max": 1.5,
    "uc_items_min": 2, "uc_items_max": 5,   # Undercurrents items per paper
    "uc_ai_share_max": 0.45,                # at most 2 of ~4-5 items about AI/chips
    "thread_streak_max": 1,                 # a thread rests 2 days after being shown
    "takeaways_max": 3,
    "outlet_share_max": 0.12,               # no single outlet above this share of cards
}


def slug_of(card_id: str) -> str:
    m = re.match(r"^([a-z-]+)-[0-9a-f]{10}$", card_id or "")
    return m.group(1) if m else "unknown"


def load_edition(date: str):
    d = os.environ.get("EDITIONS_DIR")
    if d:
        f = pathlib.Path(d) / f"{date}.json"
        return json.loads(f.read_text()) if f.exists() else None
    try:
        out = subprocess.run(["git", "show", f"origin/gh-pages:editions/{date}.json"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
        return json.loads(out)
    except Exception:                                            # noqa: BLE001
        return None


def load_draft(date: str):
    f = ROOT / "drafts" / f"{date}.json"
    try:
        return json.loads(f.read_text())
    except Exception:                                            # noqa: BLE001
        return None


def jsonl(path):
    p = ROOT / path
    if not p.exists():
        return []
    rows = []
    for line in p.read_text().splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass
    return rows


def flag(ok: bool) -> str:
    return "✅" if ok else "⚠️"


def outlet(card) -> str:
    u = card.get("url") or ""
    m = re.match(r"https?://(?:www\.)?([^/]+)", u)
    return m.group(1) if m else (card.get("source") or "unknown")


def main():
    if len(sys.argv) > 1:
        y, m = map(int, sys.argv[1].split("-"))
    else:
        ist = datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)
        first = ist.date().replace(day=1) - datetime.timedelta(days=1)
        y, m = first.year, first.month
    days = [datetime.date(y, m, d) for d in range(1, calendar.monthrange(y, m)[1] + 1)]
    month = f"{y}-{m:02d}"

    eds = {}
    for d in days:
        e = load_edition(d.isoformat())
        if isinstance(e, dict):
            eds[d.isoformat()] = e
    # 7 days before the month, for repeat checks across the month boundary
    prior = {}
    for back in range(1, 8):
        d = (days[0] - datetime.timedelta(days=back)).isoformat()
        e = load_edition(d)
        if isinstance(e, dict):
            prior[d] = e

    L, flags = [], []
    L.append(f"# Daily Cactus monthly self-check: {calendar.month_name[m]} {y}\n")
    L.append("Made by `scripts/monthly_check.py` (code only, no Claude usage). "
             "⚠️ = a target was missed. Deep review guide: `docs/MONTHLY_REVIEW.md`.\n")

    # 1. papers
    missing = [d.isoformat() for d in days if d.isoformat() not in eds and d <= datetime.date.today()]
    L.append("## 1. Papers")
    L.append(f"- Published: **{len(eds)}** of {len(days)} days. Missing: {', '.join(missing) or 'none'} "
             f"{flag(not missing)}")
    if missing:
        flags.append(f"{len(missing)} day(s) with no paper")
    if not eds:
        L.append("\nNo published editions found for this month.")
        return write(month, L, flags)

    # 2. cards and section mix
    per_paper, sec_count, sec_days, outlets = [], collections.Counter(), collections.defaultdict(list), collections.Counter()
    for date, e in sorted(eds.items()):
        cards = list(sm.cards(e))
        per_paper.append(len(cards))
        c = collections.Counter(slug_of(x.get("id", "")) for x in cards)
        for s in ("india", "world", "science-mind", "sport", "other-interests", "rajasthan"):
            sec_days[s].append(c.get(s, 0))
        sec_count.update(c)
        outlets.update(outlet(x) for x in cards)
    total = sum(per_paper)
    avg = total / len(per_paper)
    tech = sum(v for k, v in sec_count.items() if k in TECH) / max(1, total)
    L.append("\n## 2. Cards and section mix")
    ok = TARGETS["cards_min"] <= avg <= TARGETS["cards_max"]
    L.append(f"- Cards per paper: avg **{avg:.1f}** (min {min(per_paper)}, max {max(per_paper)}), "
             f"target {TARGETS['cards_min']}-{TARGETS['cards_max']} {flag(ok)}")
    if not ok:
        flags.append(f"cards per paper {avg:.1f} outside {TARGETS['cards_min']}-{TARGETS['cards_max']}")
    ok = tech <= TARGETS["tech_share_max"]
    L.append(f"- AI + startups + deep tech share: **{tech:.0%}** (cap 33%) {flag(ok)}")
    if not ok:
        flags.append(f"tech share {tech:.0%} above the one-third cap")
    avgday = lambda s: sum(sec_days[s]) / max(1, len(sec_days[s]))
    for name, keys, tgt in (("India", ["india"], "india_min"), ("World", ["world"], "world_min"),
                            ("Science", ["science-mind"], "science_min"),
                            ("Sport + culture", ["sport", "other-interests"], "sport_culture_min")):
        v = sum(avgday(k) for k in keys)
        ok = v >= TARGETS[tgt]
        L.append(f"- {name} cards a day: **{v:.1f}** (floor {TARGETS[tgt]}) {flag(ok)}")
        if not ok:
            flags.append(f"{name} below its floor ({v:.1f}/day)")
    L.append(f"- Rajasthan & Jaipur cards a day: {avgday('rajasthan'):.1f}")
    L.append("\n| Section | Cards | Share |\n|---|---|---|")
    for k, v in sec_count.most_common():
        L.append(f"| {k} | {v} | {v / total:.0%} |")
    top = outlets.most_common(5)
    L.append("\nTop outlets: " + ", ".join(f"{o} {n / total:.0%}" for o, n in top))
    if top and top[0][1] / total > TARGETS["outlet_share_max"]:
        flags.append(f"one outlet ({top[0][0]}) has {top[0][1] / total:.0%} of cards")

    # 3. repeats
    L.append("\n## 3. Repeats")
    hist = []   # (date, url, fp, headline)
    for date, e in sorted(prior.items()):
        hist += [(date, c.get("url"), sm.card_fp(c), c.get("headline", "")) for c in sm.cards(e)]
    repeats, followups = [], 0
    for date, e in sorted(eds.items()):
        dd = datetime.date.fromisoformat(date)
        for c in sm.cards(e):
            followups += bool(c.get("followup"))
            fp = sm.card_fp(c)
            for hd, hu, hf, hh in hist:
                age = (dd - datetime.date.fromisoformat(hd)).days
                if 0 < age <= 7 and ((c.get("url") and c.get("url") == hu) or sm.same_story(fp, hf) >= sm.MATCH):
                    if not c.get("followup") or (c.get("url") and c.get("url") == hu):
                        repeats.append((date, c.get("headline", ""), hd, hh))
                    break
        hist += [(date, c.get("url"), sm.card_fp(c), c.get("headline", "")) for c in sm.cards(e)]
    ok = len(repeats) <= TARGETS["repeats_max"]
    L.append(f"- Same story within 7 days, not marked as a follow-up: **{len(repeats)}** {flag(ok)}")
    for r in repeats[:10]:
        L.append(f"  - {r[0]}: {sm.clean(r[1])[:80]}  (ran {r[2]})")
    if not ok:
        flags.append(f"{len(repeats)} repeat(s) reached the reader")
    fpp = followups / len(eds)
    ok = fpp <= TARGETS["followups_per_paper_max"]
    L.append(f"- Follow-ups (marked updates): {followups} ({fpp:.1f} a paper) {flag(ok)}")
    if not ok:
        flags.append(f"{fpp:.1f} follow-ups a paper")

    # 4. Undercurrents
    L.append("\n## 4. Undercurrents and takeaways")
    items, ai_items, forces = [], 0, collections.Counter()
    shown = collections.defaultdict(list)
    started = min((d for d, e in eds.items() if e.get("patterns")), default=None)
    for date, e in sorted(eds.items()):
        if not started or date < started:
            continue                       # papers before Undercurrents existed don't count
        pats = e.get("patterns") or []
        items.append(len(pats))
        for p in pats:
            ai_items += bool(AI_RX.search(p.get("name", "")))
            forces[p.get("force", "?")] += 1
            tid = (p.get("thread") or {}).get("id") if isinstance(p.get("thread"), dict) else None
            shown[tid or p.get("name", "")].append(datetime.date.fromisoformat(date))
    n_items = sum(items)
    if n_items:
        avg_items = n_items / len(items)
        ok = TARGETS["uc_items_min"] <= avg_items <= TARGETS["uc_items_max"]
        L.append(f"- Items per paper: {avg_items:.1f} (papers since {started}) {flag(ok)}")
        share = ai_items / n_items
        ok = share <= TARGETS["uc_ai_share_max"]
        L.append(f"- About AI or chips: **{share:.0%}** {flag(ok)}")
        if not ok:
            flags.append(f"{share:.0%} of Undercurrents about AI/chips")
        L.append("- Forces: " + ", ".join(f"{k} {v}" for k, v in forces.most_common()))

        def streak(ds):
            ds, best, run = sorted(set(ds)), 1, 1
            for a, b in zip(ds, ds[1:]):
                run = run + 1 if (b - a).days == 1 else 1
                best = max(best, run)
            return best
        worst = sorted(((streak(v), len(v), k) for k, v in shown.items()), reverse=True)[:5]
        ok = worst[0][0] <= TARGETS["thread_streak_max"] if worst else True
        L.append(f"- Longest run of one trend on consecutive days: **{worst[0][0] if worst else 0}** "
                 f"(target {TARGETS['thread_streak_max']}: a shown trend rests 2 days) {flag(ok)}")
        for s, n, k in worst:
            L.append(f"  - {k[:60]}: shown {n} times, longest run {s}")
        if not ok:
            flags.append("a trend appeared on consecutive days")
    else:
        L.append("- No Undercurrents this month.")
    tks = [len(e.get("takeaways") or []) for e in eds.values()]
    ok = max(tks) <= TARGETS["takeaways_max"]
    L.append(f"- Takeaways per paper: avg {sum(tks) / len(tks):.1f}, zero on {tks.count(0)} days "
             f"(0-3 allowed) {flag(ok)}")
    money = [len(e.get("money") or []) for e in eds.values()]
    L.append(f"- Funding rounds rolled up: {sum(money)} ({sum(money) / len(money):.1f} a paper)")

    # 5. sources
    L.append("\n## 5. Sources")
    stats = [r for r in jsonl("feeds/feed_stats.jsonl") if str(r.get("date", "")).startswith(month)]
    run_days = sorted({r["date"] for r in stats})
    by_feed = collections.defaultdict(lambda: [0, 0, set()])
    for r in stats:
        f = by_feed[r["feed_url"]]
        f[0] += r.get("fetched", 0)
        f[1] += r.get("shortlisted", 0)
        f[2].add(r["date"])
    try:
        import yaml
        feeds = [f for s in yaml.safe_load((ROOT / "sources.yaml").read_text())["sections"]
                 for f in s.get("feeds") or [] if not s.get("weekend_only")]
    except Exception:                                            # noqa: BLE001
        feeds = []
    silent = [f for f in feeds if len(by_feed.get(f, [0, 0, set()])[2]) < max(1, len(run_days) // 4)]
    never = [f for f in feeds if f in by_feed and by_feed[f][1] == 0]
    L.append(f"- Feeds in sources.yaml: {len(feeds)}; fetch days logged: {len(run_days)}")
    L.append(f"- Feeds with items on fewer than a quarter of the days (broken, blocked, or added this month?): **{len(silent)}** "
             f"{flag(not silent)}")
    for f in silent[:10]:
        L.append(f"  - {f[:110]}")
    if silent:
        flags.append(f"{len(silent)} feed(s) silent on most days")
    L.append(f"- Feeds that fetched items but never reached the shortlist: {len(never)}")
    for f in never[:8]:
        L.append(f"  - {f[:110]}")

    # 6. usage
    L.append("\n## 6. Claude usage (the paper's own calls)")
    log = [r for r in jsonl("feeds/newsroom_log.jsonl") if str(r.get("date", "")).startswith(month)]
    tok = collections.defaultdict(int)
    for r in log:
        tok[r["date"]] += sum(int(r.get(k) or 0) for k in
                              ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens"))
    if tok:
        v = sorted(tok.values())
        L.append(f"- Tokens a day: median {v[len(v) // 2]:,}, max {v[-1]:,} "
                 f"({max(tok, key=tok.get)}); days logged {len(tok)}")
    errors = sum(1 for r in log if r.get("is_error"))
    L.append(f"- Failed model calls: {errors} {flag(errors == 0)}")

    # 7. feedback
    L.append("\n## 7. Your feedback")
    votes = [r for r in jsonl("feeds/votes.jsonl") if str(r.get("date", "")).startswith(month)]
    up = sum(r.get("vote") == "up" for r in votes)
    L.append(f"- Votes received: {len(votes)} ({up} up, {len(votes) - up} down)"
             + ("  (tip: press \"send to GitHub\" on the page so the paper can learn)" if len(votes) < 10 else ""))
    return write(month, L, flags)


def write(month, L, flags):
    head = ["\n## Summary"]
    head.append(f"**{len(flags)} target(s) missed.**" if flags else "**All targets met.**")
    head += [f"- ⚠️ {f}" for f in flags]
    head.append("\nWhen you have spare weekly usage, open Claude Code in the project folder and say "
                "**\"run the monthly review for " + month + "\"** (guide: `docs/MONTHLY_REVIEW.md`).")
    text = "\n".join(L[:2] + head + [""] + L[2:]) + "\n"
    REPORTS.mkdir(parents=True, exist_ok=True)
    out = REPORTS / f"{month}.md"
    out.write_text(text)
    print(text)
    print(f"wrote {out.relative_to(ROOT)}")
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write(f"month={month}\nflags={len(flags)}\nreport={out.relative_to(ROOT)}\n")


if __name__ == "__main__":
    main()
