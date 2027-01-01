#!/usr/bin/env python3
"""v13: what the private mailbox says about the reader, for two uses:

  hint(inbox, editions)   a few lines for the editor's input (newsroom.py)
  python scripts/reader_signals.py note    writes notes/<month>.md INSIDE the mailbox

PRIVATE: this repo, its logs and its artifacts are public. Nothing here may print, commit or
log anything about the reader. main() prints only "ok" or "skipped". Code never lets a hint
touch floors or caps, and the prompt tells the editor not to mention it.
"""
import collections
import datetime
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import storymatch as sm  # noqa: E402

DAYS = 60
MIN_PAPERS, MIN_VIEWS = 14, 200           # reading habits count only after this much data
PULL = 20                                 # shrink small samples towards zero
LEAN = 0.25
MIN_VOTES = 3
WORDS_PER_SECOND = 4
FLOOR_SECTIONS = {"india", "world", "science-mind", "rajasthan", "sport", "other-interests"}   # never "ease off"


def _json(p):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:                                            # noqa: BLE001
        return None


def slug(i) -> str:
    return re.sub(r"-[0-9a-f]{10}$", "", str(i or ""))


def load(inbox, editions, today: str) -> dict:
    """Everything of the last DAYS days, one row per card of every opened paper."""
    inbox, editions = pathlib.Path(inbox), pathlib.Path(editions)
    first = (datetime.date.fromisoformat(today) - datetime.timedelta(days=DAYS)).isoformat()
    opens = {}
    for f in inbox.glob("opens/*/*.json"):
        m = re.match(r"(\d{4}-\d\d-\d\d)__(\d{4}-\d\d-\d\d)$", f.stem)
        if m and (m[1] not in opens or m[2] < opens[m[1]]):
            opens[m[1]] = m[2]
    votes = {}
    for f in sorted(inbox.glob("votes/*/*.json")):               # file names sort by time: newest wins
        for v in (_json(f) or {}).get("votes") or []:
            if isinstance(v, dict) and v.get("vote") in ("up", "down"):
                votes[v.get("sid") or v.get("id")] = v
    saves = {f.stem.split("__", 1)[1] for f in inbox.glob("saves/*/*__*.md")}
    visits = {}
    for f in inbox.glob("reading/*/*.json"):
        r = _json(f)
        if isinstance(r, dict) and r.get("paper"):
            k = (r["paper"], r.get("device"), r.get("visit"))
            if k not in visits or r.get("n", 0) > visits[k].get("n", 0):
                visits[k] = r
    read = collections.defaultdict(lambda: {"s": 0, "o": 0, "l": 0})
    for r in visits.values():
        for cid, c in (r.get("cards") or {}).items():
            x = read[(r["paper"], cid)]
            x["s"] += c.get("s") or 0
            x["o"] |= bool(c.get("o"))
            x["l"] |= bool(c.get("l"))
    logged = {r["paper"] for r in visits.values()}
    cards = []
    for date in sorted(d for d in logged if d >= first):
        ed = _json(editions / f"{date}.json") or {}
        front = {c.get("id") for c in ed.get("frontpage") or []}
        for c in sm.cards(ed):
            x, cid = read.get((date, c.get("id"))) or {"s": 0, "o": 0, "l": 0}, c.get("id")
            words = len(" ".join([c.get("hook") or c.get("summary") or "", *(c.get("points") or [])]).split())
            v = votes.get(cid) or {}
            score = (3 * (cid in saves) + (2 if v.get("vote") == "up" else -2 if v.get("vote") == "down" and v.get("why") != "before" else 0)
                     + 1.5 * bool(x["l"]) + bool(x["o"]) + 1.5 * min(1, x["s"] / max(words / WORDS_PER_SECOND, 5)))
            cards.append({"date": date, "id": cid, "slug": slug(cid), "score": score, "seen": x["s"] > 0,
                          "place": "lead" if ed.get("lead", {}).get("id") == cid else "front" if cid in front else "section"})
    return {"opens": opens, "votes": [v for v in votes.values() if str(v.get("date") or "") >= first], "cards": cards}


def leans(d: dict) -> tuple:
    """([sections he reads more], [sections he reads less]) compared with cards in the same place."""
    toward, less = collections.Counter(), collections.Counter()
    cards = d["cards"]
    if len({c["date"] for c in cards}) >= MIN_PAPERS and sum(c["seen"] for c in cards) >= MIN_VIEWS:
        place = collections.defaultdict(list)
        for c in cards:
            place[c["place"]].append(c["score"])
        mean = {k: sum(v) / len(v) for k, v in place.items()}
        diff = collections.defaultdict(list)
        for c in cards:
            diff[c["slug"]].append(c["score"] - mean[c["place"]])
        for s, v in diff.items():
            x = sum(v) / (len(v) + PULL)
            if x >= LEAN:
                toward[s] = x
            elif x <= -LEAN:
                less[s] = -x
    net = collections.Counter()
    for v in d["votes"]:
        if v.get("why") != "before":
            net[slug(v.get("sid")) or str(v.get("id", "//")).split("/")[1]] += 1 if v["vote"] == "up" else -1
    for s, n in net.items():
        if n >= MIN_VOTES:
            toward[s] += 1
        elif n <= -MIN_VOTES:
            less[s] += 1
    return ([s for s, _ in toward.most_common(3) if s not in less],
            [s for s, _ in less.most_common(4) if s not in FLOOR_SECTIONS and s not in toward][:2])


def hint(inbox, editions, today: str) -> str:
    """Text for the editor, or ''. Never raises, never prints."""
    try:
        if not pathlib.Path(inbox).is_dir():
            return ""
        d = load(inbox, editions, today)
        more, less = leans(d)
        recent = (datetime.date.fromisoformat(today) - datetime.timedelta(days=14)).isoformat()
        before = [str(v.get("h") or "")[:80] for v in d["votes"] if v.get("why") == "before" and v.get("date", "") >= recent and v.get("h")]
        out = []
        if more or less:
            out.append("READER SIGNALS (private; a tie-breaker only, at most one card more or fewer per section, floors stay, "
                       "two cards a day still come from rarely picked sections; never mention this in any output): "
                       + "; ".join(x for x in (more and "leans towards " + ", ".join(more), less and "ease off " + ", ".join(less)) if x) + ".")
        if before:
            out.append("HE SAID \"READ THIS BEFORE\" about these cards; treat the same news as tag `same` (private, never mention it):\n"
                       + "\n".join(f"- {h}" for h in before[-10:]))
        return "\n".join(out)
    except Exception:                                            # noqa: BLE001
        return ""


def month_note(d: dict, editions, month: str, today: str) -> str:
    opens = d["opens"]
    start = min(opens, default=today)
    papers = sorted(f.stem for f in pathlib.Path(editions).glob(f"{month}-*.json") if start <= f.stem)
    on = [p for p in papers if opens.get(p) == p]
    late = [p for p in papers if p in opens and opens[p] != p]
    missed = [p for p in papers if p not in opens and p < today]
    day = lambda xs: ", ".join(str(int(x[8:])) for x in xs) or "none"            # noqa: E731
    before = [v for v in d["votes"] if v.get("why") == "before" and str(v.get("date", "")).startswith(month)]
    lines = [f"# {month}", "", f"- Read on the day: {len(on)}", f"- Read later: {len(late)} ({day(late)})",
             f"- Missed: {len(missed)} ({day(missed)})", f"- Cards marked \"Read this before\": {len(before)}"]
    lines += [f"  - {v.get('date', '')}: {v.get('h', '')}" for v in before]
    more, less = leans(d)
    if more or less:
        lines += ["", f"Reads more than average: {', '.join(more) or 'nothing clear'}. Less: {', '.join(less) or 'nothing clear'}."]
    return "\n".join(lines) + "\n"


def main():
    inbox = pathlib.Path(os.environ.get("INBOX_DIR") or ROOT / ".inbox")
    editions = pathlib.Path(os.environ.get("EDITIONS_DIR") or ROOT / "existing_editions" / "editions")
    try:
        today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).date()
        d = load(inbox, editions, today.isoformat())
        if not d["opens"]:
            print("skipped")
            return
        (inbox / "notes").mkdir(exist_ok=True)
        for m in {today.strftime("%Y-%m"), (today - datetime.timedelta(days=3)).strftime("%Y-%m")}:
            (inbox / "notes" / f"{m}.md").write_text(month_note(d, editions, m, today.isoformat()))
        print("ok")
    except Exception:                                            # noqa: BLE001  (no details: public log)
        print("skipped")


if __name__ == "__main__":
    main()
