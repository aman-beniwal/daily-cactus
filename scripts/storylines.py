"""v13 story memory: what the reader already had, and the one-card-a-day rule.

No network, no model, standard library only. Memory = the full cards of the last 14
printed papers, each joined to the running story the editor tagged it with
(`selections/<date>.json` -> `story`), or to the hand-sorted seed for older papers.
"""
from __future__ import annotations

import collections
import json
import pathlib
import re

MEMORY_PAPERS = 14
STORY_BIG = 12            # a second card on one running story needs this composite (max 14)
STORY_REST = (2, 3)       # cards in 2 of the last 3 papers: the story is resting ...
STORY_REST_NOVELTY = 3    # ... unless the new step scores this on Novelty (0-4)
MAX_HELD = 8              # fuse: never turn more cards than this into lines
MAX_RUNNING = 5
BEATS = {"ai", "india", "world", "economy", "climate", "energy", "science", "health", "startups", "sport", "politics",
         "rajasthan", "jaipur", "chips", "markets", "technology", "tech", "war", "trade", "global economy",
         "artificial intelligence", "indian politics", "indian economy", "ai news", "world news"}


def _pat_key(name: str) -> frozenset:
    return frozenset(w for w in re.findall(r"[a-z0-9]+", (name or "").lower()) if len(w) > 2)


def same_pattern(a: str, b: str) -> bool:
    ka, kb = _pat_key(a), _pat_key(b)
    if not ka or not kb:
        return False
    return ka == kb or len(ka & kb) / len(ka | kb) >= 0.6


def composite(v):
    n = [x if isinstance(x, (int, float)) else 0 for x in (v if isinstance(v, list) else [])[:4]] + [0] * 4
    return n[0] + n[1] + n[2] + n[3] / 2


def _json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except Exception:                                            # noqa: BLE001
        return None


def _cards(ed):
    if isinstance(ed.get("lead"), dict):
        yield ed["lead"], True
    for c in ed.get("frontpage") or []:
        yield c, False
    for s in ed.get("sections") or []:
        for c in s.get("stories") or []:
            yield c, False


def load_memory(date, editions_dir, drafts_dir, selections_dir, seed_path, papers=MEMORY_PAPERS) -> dict:
    """{papers: [dates], cards: [{date,id,headline,lead,story}], stories: {id: {...}}}"""
    files = {}
    for d in (drafts_dir, editions_dir):                         # printed paper wins over its draft
        d = pathlib.Path(d) if d else None
        if d and d.is_dir():
            files.update({f.stem: f for f in d.glob("20*.json") if f.stem < date})
    days = sorted(files)[-papers:]
    seed = _json(seed_path) or {}
    stories, tag_of = {}, {}
    for st in seed.get("storylines") or []:
        stories[st["id"]] = {k: st.get(k, "") for k in ("id", "name", "covers", "not")} | {"cards": []}
        for day, ids in (st.get("cards") or {}).items():
            for i in ids:
                tag_of.setdefault((day, i), st["id"])
    cards = []
    for day in days:
        ed = _json(files[day]) or {}
        tags = (_json(pathlib.Path(selections_dir) / f"{day}.json") or {}).get("story") or {}
        for c, is_lead in _cards(ed):
            if not isinstance(c, dict) or not c.get("headline"):
                continue
            t = tags.get(c.get("id")) if isinstance(tags, dict) else None
            sid = t.get("id") if isinstance(t, dict) else None
            if sid:
                stories.setdefault(sid, {"id": sid, "name": t.get("name") or sid, "covers": "", "not": "", "cards": []})
            sid = sid or tag_of.get((day, c.get("id")))
            row = {"date": day, "id": c.get("id"), "lead": is_lead, "story": sid,
                   "headline": re.sub(r"={2,}|_{2,}", "", str(c["headline"]))}
            cards.append(row)
            if sid:
                stories[sid]["cards"].append(row)
    return {"papers": days, "cards": cards, "stories": {k: v for k, v in stories.items() if v["cards"]}}


def memory_block(mem: dict) -> str:
    if not mem or not mem["cards"]:
        return ""
    def line(c):
        return f"{c['date'][5:]}{' LEAD' if c['lead'] else ''}: {c['headline']}"
    out = [f"STORY MEMORY: every card printed in the last {len(mem['papers'])} papers.", "RUNNING STORIES (id | name | scope):"]
    for st in sorted(mem["stories"].values(), key=lambda s: s["cards"][-1]["date"], reverse=True):
        scope = (f" | covers: {st['covers']}" if st["covers"] else "") + (f" | not: {st['not']}" if st["not"] else "")
        out.append(f"[{st['id']}] {st['name']}{scope} | {len(st['cards'])} cards, last {st['cards'][-1]['date']}")
        out += ["   " + line(c) for c in reversed(st["cards"])]
    out.append("ONE-OFF CARDS:")
    out += [line(c) for c in reversed(mem["cards"]) if not c["story"]]
    return "\n".join(out)


def mint_id(name: str, taken=()) -> str:
    base = "-".join(re.findall(r"[a-z0-9]+", name.lower())[:5])[:40] or "story"
    sid, n = base, 2
    while sid in taken:
        sid, n = f"{base}-{n}", n + 1
    return sid


def resolve_tags(raw, mem: dict, ids) -> tuple:
    """The editor's `story` object -> {card id: {tag, id?, name?, what}}. Odd or missing
    tags only produce warnings."""
    out, warn = {}, []
    raw = raw if isinstance(raw, dict) else {}
    known = {k: v["name"] for k, v in ((mem or {}).get("stories") or {}).items()}
    for i in ids:
        v = raw.get(i)
        if v is None:
            warn.append(f"no tag: {i}")
            continue
        v = [str(x or "").strip() for x in (v if isinstance(v, list) else [v])] + ["", "", ""]
        ref, tag, what = v[0], v[1].lower(), v[2][:160]
        if re.match(r"(?i)new:", ref):
            name = ref[4:].strip()
            if not name or name.lower() in BEATS:
                warn.append(f"too broad a story name, ignored: {name!r}")
                out[i] = {"tag": "-"}
                continue
            sid = next((k for k, n in known.items() if same_pattern(n, name)), None)
            tag = "next" if sid and tag != "same" else tag if tag in ("new", "next", "same") else "new"
            if not sid:
                sid = mint_id(name, known)
                known[sid] = name
            out[i] = {"tag": tag, "id": sid, "name": known[sid], "what": what}
        elif ref in known:
            out[i] = {"tag": tag if tag in ("next", "same") else "next", "id": ref, "name": known[ref], "what": what}
        else:
            if ref not in ("-", ""):
                warn.append(f"unknown story id {ref!r} on {i}")
            out[i] = {"tag": tag if tag in ("same", "next") else "-", "what": what}
    return out, warn


def hold_back(cards, shown, paper_no, rest=STORY_REST, rest_novelty=STORY_REST_NOVELTY):
    """cards: [{id, place, lines, score}], best first (lead, front, then sections by score).
    shown: {story: [paper numbers that printed a card on it]}. Returns {card id: reason}
    and updates `shown`. Reference version: docs/v13/backtest.py; keep the two in step."""
    held, printed = {}, collections.Counter()
    for c in cards:
        lines = c["lines"]
        if not lines:
            continue
        novelty = c["score"][1] if len(c["score"] or []) > 1 and isinstance(c["score"][1], (int, float)) else 0
        taken = max(printed[s] for s in lines)
        recent = max(sum(1 for p in set(shown[s]) if 0 < paper_no - p <= rest[1]) for s in lines)
        if taken >= 2 or (taken == 1 and composite(c["score"]) < STORY_BIG):
            held[c["id"]] = "one per paper"
        elif c["place"] != "lead" and recent >= rest[0] and novelty < rest_novelty:
            held[c["id"]] = "resting"
        else:
            printed.update(lines)
    for s in printed:
        shown[s].append(paper_no)
    return held


def shown_map(mem: dict):
    shown = collections.defaultdict(list)
    for c in (mem or {}).get("cards") or []:
        if c["story"]:
            n = mem["papers"].index(c["date"])
            if n not in shown[c["story"]]:
                shown[c["story"]].append(n)
    return shown


def is_resting(mem: dict, story_id: str, rest=STORY_REST) -> bool:
    n = len((mem or {}).get("papers") or [])
    return sum(1 for p in shown_map(mem)[story_id] if 0 < n - p <= rest[1]) >= rest[0]


def mode(setting: str, date: str, selections_dir) -> str:
    """off | shadow | on. 'auto' (default) starts in shadow and switches itself on once
    two earlier papers had tags on 90%+ of their cards."""
    setting = (setting or "auto").strip().lower()
    if setting in ("off", "shadow", "on"):
        return setting
    good = 0
    for f in sorted(pathlib.Path(selections_dir).glob("20*-??-??.json"), reverse=True)[:20]:
        if f.stem < date:
            good += ((_json(f) or {}).get("tag_share") or 0) >= 0.9
    return "on" if good >= 2 else "shadow"
