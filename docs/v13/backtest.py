#!/usr/bin/env python3
"""V13 backtest: replay the two repetition rules over December 2026's printed papers.

No model calls, nothing written. Needs the gh-pages branch:
    git fetch origin gh-pages && python3 docs/v13/backtest.py
Reads editions from origin/gh-pages, scores from selections/, and the hand-sorted
running stories from storylines_seed.json. `hold_back` is the reference version of
the rule that Phase 2 puts in scripts/storylines.py; keep the two in step.
"""
import collections
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
DAYS = [f"2026-12-{i:02d}" for i in range(1, 31)]
BIG = 12          # a second card on one storyline needs this composite (max is 14)
REST_CARDS = 2    # cards in this many of ...
REST_PAPERS = 3   # ... the last papers means the storyline is resting ...
REST_NOVELTY = 3  # ... unless the new story scores this on Novelty (0-4)


def composite(v):
    n = [x if isinstance(x, (int, float)) else 0 for x in (v or [])[:4]] + [0] * 4
    return n[0] + n[1] + n[2] + n[3] / 2


def hold_back(cards, shown, paper_no):
    """cards: [{id, place, lines, score}], best first (lead, front, then sections by score).
    shown: {storyline: [paper numbers that printed a card on it]}.
    Returns {card id: reason} for cards that become one-liners, and updates `shown`."""
    held, printed = {}, collections.Counter()
    for c in cards:
        lines = c["lines"]
        if not lines:
            continue
        novelty = c["score"][1] if len(c["score"] or []) > 1 else 0
        taken = max(printed[s] for s in lines)
        recent = max(sum(1 for p in shown[s] if 0 < paper_no - p <= REST_PAPERS) for s in lines)
        if taken >= 2 or (taken == 1 and composite(c["score"]) < BIG):
            held[c["id"]] = "one per paper"
        elif c["place"] != "lead" and recent >= REST_CARDS and novelty < REST_NOVELTY:
            held[c["id"]] = "resting"
        else:
            printed.update(lines)
    for s in printed:
        shown[s].append(paper_no)
    return held


def main():
    seed = json.loads((ROOT / "docs/v13/storylines_seed.json").read_text(encoding="utf-8"))
    lines_of = collections.defaultdict(set)
    for st in seed["storylines"]:
        for day, ids in st["cards"].items():
            for i in ids:
                lines_of[day, i].add(st["id"])
    shown, rows, reasons = collections.defaultdict(list), [], collections.Counter()
    for n, day in enumerate(DAYS):
        ed = json.loads(subprocess.run(["git", "show", f"origin/gh-pages:editions/{day}.json"], cwd=ROOT,
                                       capture_output=True, text=True, check=True).stdout)
        scores = json.loads((ROOT / f"selections/{day}.scores.json").read_text())
        cards = [("lead", ed["lead"])] + [("front", c) for c in ed["frontpage"]] + \
            [("section", c) for s in ed["sections"] for c in s["stories"]]
        rank = {"lead": 0, "front": 1, "section": 2}
        cards = sorted(({"id": c["id"], "place": p, "lines": lines_of[day, c["id"]],
                         "score": scores.get(c["id"]) or []} for p, c in cards),
                       key=lambda c: (rank[c["place"]], -composite(c["score"])))
        held = hold_back(cards, shown, n)
        reasons.update(held.values())
        running = [c for c in cards if c["lines"]]
        top = [c for c in running if c["place"] != "section"]
        rows.append((len(cards), len(running), len(held), len(top), sum(c["id"] in held for c in top)))
    total, running, held, top, top_held = (sum(r[i] for r in rows) for i in range(5))
    print(f"printed cards {total}; on a running story {running} ({running / total:.0%}), "
          f"{running / len(DAYS):.1f} a paper, most in one paper {max(r[1] for r in rows)}")
    print(f"held back {held}: {dict(reasons)}; {held / len(DAYS):.1f} a paper, most in one paper {max(r[2] for r in rows)}")
    print(f"left on a running story {running - held} ({(running - held) / total:.0%} of the old total), "
          f"{(running - held) / len(DAYS):.1f} a paper, most in one paper {max(r[1] - r[2] for r in rows)}")
    print(f"lead and front page: {top} running-story cards before, {top - top_held} after")


if __name__ == "__main__":
    main()
