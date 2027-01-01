#!/usr/bin/env python3
"""v13 self-check after every paper (code only, no model). One line a day in
feeds/checks.jsonl, and paper_health_state.json for rolling_issue.py: the "Paper health"
issue opens when the SAME check is red in 2 of the last 3 papers and closes itself after
three good ones. Numbers about the paper only, never about the reader (public repo).
"""
import collections
import datetime
import json
import math
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import editorial as ed  # noqa: E402
import storylines as sl  # noqa: E402
import storymatch as sm  # noqa: E402

CHECKS = ROOT / "feeds" / "checks.jsonl"
STATE = ROOT / "paper_health_state.json"
LATE_IST = "07:30"
LOOKALIKE = 0.45          # plan, Appendix B: a second method, used only to measure
LABEL = {"late": "out after 07:30", "sources": "under 90% of sources read", "cards": "under 24 or over 30 cards",
         "deleted": "a written card was not printed", "lines_lost": "one-liners were lost",
         "running": "running stories take too much space", "ai": "AI and chips over 27%",
         "india": "under 4 India cards", "world": "under 3 World cards", "science": "no science card",
         "sport_culture": "no sport or culture card", "rajasthan": "no Rajasthan card in 3 papers",
         "lookalikes": "2 or more look-alikes of earlier cards", "lead_text": "thin lead text",
         "tags": "editor tagged under 90% of cards"}
STOP = set("the a an of to in on for and or as at by is are was were be been with from that this its it his her their has "
           "have had will would could may says said say after over more than into up out new not no but who which what how why "
           "when while about against under between amid also one two first".split())


def _json(p):
    try:
        return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
    except Exception:                                            # noqa: BLE001
        return {}


def rows_of(path) -> list:
    try:
        return [json.loads(x) for x in pathlib.Path(path).read_text().splitlines() if x.strip()]
    except FileNotFoundError:
        return []


# ---- second look-alike method: TF-IDF cosine on headline (twice) + hook ----
def _tokens(c):
    def stem(w):
        for s in ("ing", "ies", "ed", "es", "s"):
            if w.endswith(s) and len(w) - len(s) >= 4:
                return w[:-len(s)]
        return w
    t = f"{c.get('headline', '')} {c.get('headline', '')} {c.get('hook') or c.get('summary') or ''}".lower().replace("’", "'")
    return [stem(w) for w in re.findall(r"[a-z0-9$₹.%]+", t) if w not in STOP and len(w) > 1]


def lookalikes(today: list, earlier: list, bar=LOOKALIKE) -> list:
    docs = [collections.Counter(_tokens(c)) for c in earlier + today]
    df = collections.Counter(w for d in docs for w in d)

    def vec(d):
        v = {w: (1 + math.log(n)) * math.log(len(docs) / df[w]) for w, n in d.items()}
        z = math.sqrt(sum(x * x for x in v.values())) or 1
        return {w: x / z for w, x in v.items()}
    vs, out = [vec(d) for d in docs], []
    for j, c in enumerate(today, len(earlier)):
        best = max(((sum(x * vs[i].get(w, 0) for w, x in vs[j].items()), i) for i in range(len(earlier))), default=(0, 0))
        if best[0] >= bar:
            out.append((c.get("headline", ""), earlier[best[1]].get("headline", "")))
    return out


def check(date: str, editions: pathlib.Path, base: pathlib.Path = ROOT, quality: dict | None = None,
          now_ist: str = "") -> tuple:
    """(row for checks.jsonl, [(new headline, old headline)])"""
    e, draft = _json(editions / f"{date}.json"), _json(base / "drafts" / f"{date}.json")
    sel, scores = _json(base / "selections" / f"{date}.json"), _json(base / "selections" / f"{date}.scores.json")
    cards = list(sm.cards(e))
    n = max(len(cards), 1)
    sec = collections.Counter(re.sub(r"-[0-9a-f]{10}$", "", str(c.get("id", ""))) for c in cards)
    dates = sorted(f.stem for f in editions.glob("20*.json") if f.stem < date)
    earlier = [c for d in dates[-14:] for c in sm.cards(_json(editions / f"{d}.json"))]
    like = lookalikes([c for c in cards if c.get("badge") != "Update"], earlier)
    tags = sel.get("story") or {}
    by = collections.Counter((tags.get(c.get("id")) or {}).get("id") for c in cards)
    by.pop(None, None)
    twice = [s for s, k in by.items() if k > 1 and
             sum(sl.composite(scores.get(c["id"])) < sl.STORY_BIG for c in cards if (tags.get(c.get("id")) or {}).get("id") == s) > 1]
    q = (quality or {}).get("quality") or {}
    dropped = len(q.get("repeat_drops") or []) + len(q.get("duplicate_drops") or [])
    want_lines = sum(len(s.get("also") or []) for s in draft.get("sections") or [])
    got_lines = sum(len(s.get("also") or []) for s in e.get("sections") or [])
    health = next((r for r in reversed(rows_of(base / "feeds" / "source_health.jsonl")) if r.get("date") == date and "total" in r), None)
    lead = ((_json(base / "feeds" / "selected" / f"{date}.json").get("stories") or {}).get((e.get("lead") or {}).get("id")) or {})
    lead_all = len(lead.get("fulltext") or "") + sum(
        len(((_json(base / "feeds" / "selected" / f"{date}.json").get("stories") or {}).get(d) or {}).get("fulltext") or "")
        for d in lead.get("dupes") or [])
    pats = e.get("patterns") or []
    row = {"date": date, "out": now_ist, "cards": len(cards), "sections": dict(sec),
           "sources_ok": round(health["ok"] / max(health["total"], 1), 3) if health else None,
           "running_share": round(sum(by.values()) / n, 3), "mode": sel.get("storylines_mode", ""),
           "ai_share": round(sum(bool(ed.AI_TOPIC_RX.search(c.get("headline", ""))) for c in cards) / n, 3),
           "rajasthan": sec.get("rajasthan", 0), "lookalikes": len(like), "tag_share": sel.get("tag_share"),
           "uc_ai_share": round(sum(bool(ed.AI_TOPIC_RX.search(p.get("name", ""))) for p in pats) / len(pats), 2) if pats else 0}
    red = {"late": bool(now_ist) and now_ist > LATE_IST,
           "sources": row["sources_ok"] is not None and row["sources_ok"] < 0.9,
           "cards": not 24 <= len(cards) <= 30,
           "deleted": len(list(sm.cards(draft))) - dropped > len(cards),
           "lines_lost": want_lines - got_lines > 2,             # a couple can lose their link honestly
           "running": row["running_share"] > 0.18 or bool(twice),
           "ai": row["ai_share"] > 0.27, "india": sec["india"] < 4, "world": sec["world"] < 3,
           "science": sec["science-mind"] < 1, "sport_culture": sec["sport"] + sec["other-interests"] < 1,
           "lookalikes": len(like) >= 2, "lead_text": bool(lead) and lead_all < 1500,
           "tags": sel.get("tag_share") is not None and sel.get("storylines_mode") != "off" and sel["tag_share"] < 0.9}
    row["red"] = [k for k, v in red.items() if v]
    return row, like


def verdict(rows: list) -> tuple:
    """(red, body) over the last three papers."""
    last = rows[-3:]
    if len(last) == 3 and not any(r.get("rajasthan") for r in last) and "rajasthan" not in last[-1]["red"]:
        last[-1]["red"].append("rajasthan")
    count = collections.Counter(k for r in last for k in r["red"])
    bad = [k for k, n in count.items() if n >= 2 or k == "rajasthan"]
    r = last[-1]
    body = [f"**{r['date']}**: {r['cards']} cards, {r['ai_share']:.0%} on AI and chips, {r['running_share']:.0%} on running stories, "
            f"{r['lookalikes']} look-alike(s).", ""]
    body += [f"- {LABEL[k]} ({count[k]} of the last {len(last)} papers)" for k in bad] or \
            ["No check is failing repeatedly. This closes itself after three good papers."]
    return bool(bad), "\n".join(body)


def main():
    editions = pathlib.Path(os.environ.get("EDITIONS_DIR") or ROOT / "existing_editions" / "editions")
    now = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)
    date = sys.argv[1] if len(sys.argv) > 1 else now.date().isoformat()
    rows = rows_of(CHECKS)
    if not (editions / f"{date}.json").exists() or any(r["date"] == date for r in rows):
        print(f"{date}: no paper, or already checked")
        return
    if "storylines_mode" not in _json(ROOT / "selections" / f"{date}.json"):
        print(f"{date}: made before v13, not judged by its rules")
        return
    row, like = check(date, editions, quality=_json(editions.parent / "quality" / f"{date}.json"),
                      now_ist=now.strftime("%H:%M") if date == now.date().isoformat() else "")
    rows.append(row)
    red, body = verdict(rows)
    CHECKS.parent.mkdir(parents=True, exist_ok=True)
    CHECKS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    STATE.write_text(json.dumps({"title": "Paper health", "red": red, "body": body}))
    print(body)
    for new, old in like:
        print(f"  look-alike: {new[:80]} // {old[:80]}")


if __name__ == "__main__":
    main()
