#!/usr/bin/env python3
"""B4 — fold a week of 👍/👎 GitHub-issue feedback into TASTE.md.

Zero model calls (plain heuristic), per the owner's choice. Reads a JSON list
of feedback events from stdin (produced by the taste.yml workflow's
github-script step, one entry per 'feedback' labeled issue):

    [{"story_id": "2026-07-14/ai/2", "vote": "up"}, ...]

The story id tells us the section. The renderer (site/app.js) emits feedback
ids as `<date>/<section-slug>/<tag>` (front-page/lead stories carry their
resolved home-section slug; only an unmatched lead falls back to `front`), so
the MIDDLE segment is the section. A legacy `<slug>-<hash>` id is also still
understood. Non-topic scopes (`front`, `opportunities`, `unknown`) are ignored.
Tallies votes per section over the batch, then REPLACES (never accumulates)
a single auto-generated line per section in TASTE.md's "More of"/"Less of"
sections, marked with an HTML comment so re-runs prune the old line instead
of piling up. Sections with a mixed/neutral signal get no line at all — this
is a nudge, not a rewrite of the owner's hand-written preferences (which stay
untouched above/below the auto block).

v9 (Oct 2026): the page now sends votes as ONE "feedback batch" issue (JSON
in the body) rather than one issue per vote, so the week's handful of votes
could never clear MIN_VOTES. Every vote is therefore appended to a ledger
(feeds/votes.jsonl, deduplicated) and the tally runs over the last
WINDOW_DAYS of votes. Front-page votes whose id still says `front`
(`<date>/front/lead`, `<date>/front/fp2`) are resolved to their section via
that day's editor selection (selections/<date>.json: lead / frontpage[n-1]).

Keeps TASTE.md's line budget: only sections with a CLEAR lean (>=70% one way,
>=3 votes) get a line, and at most 5 lines total, so the file cannot grow
without bound.
"""
import json
import os
import re
import sys
import pathlib
from collections import defaultdict

ROOT = pathlib.Path(__file__).resolve().parent.parent
TASTE = ROOT / "TASTE.md"

AUTO_START = "<!-- AUTO-FEEDBACK:START -->"
AUTO_END = "<!-- AUTO-FEEDBACK:END -->"
MIN_VOTES = 3
LEAN_THRESHOLD = 0.7
MAX_LINES = 5
MAX_EXAMPLES = 5   # v12: headlines per liked/disliked line
WINDOW_DAYS = 90
LEDGER = ROOT / "feeds" / "votes.jsonl"
SELECTIONS = ROOT / "selections"
EDITIONS = pathlib.Path(os.environ.get("EDITIONS_DIR") or ROOT / "existing_editions" / "editions")


NON_TOPIC = {"front", "opportunities", "unknown", ""}


def section_of(story_id: str) -> str:
    """Section slug from a feedback id. New format `<date>/<slug>/<tag>` -> the
    middle segment; legacy `<slug>-<hash>` -> strip the hash. Non-topic scopes
    (front page with no resolved home section, opportunities) -> 'unknown'."""
    if not story_id:
        return "unknown"
    if "/" in story_id:
        parts = story_id.split("/")
        scope = parts[1] if len(parts) >= 3 else ""
        return scope if scope not in NON_TOPIC else "unknown"
    return re.sub(r"-[0-9a-f]{10}$", "", story_id)


def resolve_front(story_id: str) -> str:
    """`<date>/front/lead|fpN` -> `<date>/<section>/<tag>` using the editor's
    selection for that date (ids look like `ai-f13e6555ac`). Unresolvable ids
    are returned unchanged (and then count as 'unknown')."""
    parts = story_id.split("/")
    if len(parts) != 3 or parts[1] != "front":
        return story_id
    date, _, tag = parts
    try:
        sel = json.loads((SELECTIONS / f"{date}.json").read_text())
        if tag == "lead":
            pick = sel["lead"]
        elif tag.startswith("fp"):
            pick = sel["frontpage"][int(tag[2:]) - 1]
        else:
            return story_id
    except Exception:                                   # noqa: BLE001
        return story_id
    return f"{date}/{re.sub(r'-[0-9a-f]{10}$', '', pick)}/{tag}"


ID_RX = re.compile(r"^\d{4}-\d{2}-\d{2}/[a-z-]+/(?:lead|fp\d{1,2}|\d{1,3})$")


def printed_headline(story_id: str) -> str:
    """The headline as PRINTED (never text from the issue). Front page counts from 1
    (`fp1`), section stories from 0. '' when the paper or card can't be found."""
    try:
        date, slug, tag = story_id.split("/")
        ed = json.loads((EDITIONS / f"{date}.json").read_text())
        if tag == "lead":
            card = ed["lead"]
        elif tag.startswith("fp"):
            card = ed["frontpage"][int(tag[2:]) - 1]
        else:
            card = next(s for s in ed["sections"] if s["slug"] == slug)["stories"][int(tag)]
        return re.sub(r"={2,}|_{2,}", "", card["headline"]).strip()[:80]
    except Exception:                                   # noqa: BLE001
        return ""


def normalise(e: dict) -> dict:
    """Accept {story_id, vote} and {id, vote, date, at}; any headline sent is ignored."""
    sid = str(e.get("story_id") or e.get("id") or "")
    return {"story_id": resolve_front(sid) if ID_RX.match(sid) else "", "vote": e.get("vote"),
            "date": sid[:10], "at": str(e.get("at") or "")[:16]}


def expand(payload) -> list:
    """Events from a batch: the v13 shape {"v":2,"up":[ids],"down":[ids]} or the old array."""
    if isinstance(payload, dict):
        return [{"id": i, "vote": k} for k in ("up", "down") for i in payload.get(k) or []]
    out = []
    for x in payload if isinstance(payload, list) else []:
        out += expand(x) if isinstance(x, dict) and x.get("v") == 2 else [x] if isinstance(x, dict) else []
    return out


def update_ledger(events: list) -> list:
    """Append new votes; return the votes inside the window, ONE per story, newest wins
    (batches are re-sent whole, so a repeat of a known vote is ignored)."""
    import datetime
    latest = {}
    if LEDGER.exists():
        for line in LEDGER.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                latest[r["story_id"]] = r
    new = []
    for e in map(normalise, events):
        if e["story_id"] and e["vote"] in ("up", "down") and (latest.get(e["story_id"]) or {}).get("vote") != e["vote"]:
            latest[e["story_id"]] = e
            new.append(e)
    if new:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with open(LEDGER, "a", encoding="utf-8") as f:
            for e in new:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
    cutoff = (datetime.date.today() - datetime.timedelta(days=WINDOW_DAYS)).isoformat()
    return [{**r, "h": printed_headline(r["story_id"])} for r in latest.values() if (r.get("date") or "") >= cutoff]


def summarize(events):
    tally = defaultdict(lambda: {"up": 0, "down": 0})
    for e in events:
        sid = e.get("story_id", "")
        vote = e.get("vote")
        if vote not in ("up", "down"):
            continue
        tally[section_of(sid)][vote] += 1

    lines = []
    for section, counts in sorted(tally.items()):
        if section == "unknown":
            continue                      # non-topic votes: captured, not folded
        total = counts["up"] + counts["down"]
        if total < MIN_VOTES:
            continue
        up_ratio = counts["up"] / total
        if up_ratio >= LEAN_THRESHOLD:
            lines.append(f"- (feedback signal) more of **{section}** — "
                          f"{counts['up']}↑/{counts['down']}↓ in {WINDOW_DAYS} days")
        elif (1 - up_ratio) >= LEAN_THRESHOLD:
            lines.append(f"- (feedback signal) less of **{section}** — "
                          f"{counts['up']}↑/{counts['down']}↓ in {WINDOW_DAYS} days")
    lines = lines[:MAX_LINES]
    # v12: concrete examples teach the editor topics, not just sections (newest first)
    recent = sorted((e for e in events if e.get("h") and e.get("vote") in ("up", "down")),
                    key=lambda e: e.get("date", ""), reverse=True)
    for vote, word in (("up", "liked"), ("down", "disliked")):
        hs = list(dict.fromkeys(e["h"] for e in recent if e["vote"] == vote))[:MAX_EXAMPLES]
        if hs:
            lines.append(f"- (feedback) recently {word}: " + " · ".join(f"\"{h}\"" for h in hs))
    return lines


def apply(taste_text: str, lines: list) -> str:
    block = "\n".join([AUTO_START, *lines, AUTO_END]) if lines else f"{AUTO_START}\n{AUTO_END}"
    if AUTO_START in taste_text and AUTO_END in taste_text:
        pattern = re.compile(re.escape(AUTO_START) + r".*?" + re.escape(AUTO_END), re.S)
        return pattern.sub(block, taste_text)
    # First run: append the block under "## More of" as a clearly-marked addendum.
    marker = "## More of"
    if marker in taste_text:
        return taste_text.replace(marker, f"{marker}\n{block}", 1)
    return taste_text.rstrip() + f"\n\n{block}\n"


def main():
    raw = sys.stdin.read()
    events = expand(json.loads(raw)) if raw.strip() else []
    window = update_ledger(events)
    lines = summarize(window)
    text = TASTE.read_text() if TASTE.exists() else "# TASTE\n\n## More of\n"
    updated = apply(text, lines)
    TASTE.write_text(updated)
    print(f"Folded {len(events)} new vote(s); {len(window)} in the {WINDOW_DAYS}-day window -> "
          f"{len(lines)} signal line(s) in TASTE.md.")


if __name__ == "__main__":
    main()
