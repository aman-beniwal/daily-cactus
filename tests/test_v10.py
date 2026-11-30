"""v10 (9 Nov 2026): wider picks + the L1/L2/L3 layer."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import editorial as ed  # noqa: E402
import newsroom as nr  # noqa: E402


def test_funding_words_earn_no_interest_bonus():
    assert ed.interest_score("Acme raises $40M Series B funding at a higher valuation") == 0


def test_routine_round_flagged_but_rate_moves_are_not():
    flagged = lambda t: any(f.startswith("routine funding") for f in ed.format_flags({"title": t}))
    assert flagged("Zepto raises $450M in Series G")
    assert flagged("GalaxEye gets Rs 64 crore funding")
    assert not flagged("RBI raises repo rate by 25 bps")
    assert not flagged("Razorpay IPO gets SEBI nod")
    assert ed.format_penalty(["routine funding round (one company's raise: L1 data point)"]) == -2.0


def test_fit_counts_half():
    digest = {"date": "2026-11-09", "sections": [{"slug": "world", "stories": [
        {"id": "w1", "title": "big"}, {"id": "w2", "title": "small"}]}]}
    raw = {"lead": None, "frontpage": [], "sections": [],
           "scores": {"w1": [4, 3, 4, 0, ""], "w2": [2, 2, 2, 4, ""]}}
    sel = nr.validate_selection(raw, digest)
    assert sel["lead"] == "w1"          # 11 vs 8: the big off-beat story wins
    assert sel["_scores"]["w2"] == 8


def test_recent_patterns_and_streak(tmp_path):
    for d, name in [("2026-11-05", "Capital is moving into hard tech"),
                    ("2026-11-07", "capital moving into hard tech"),
                    ("2026-10-01", "Capital is moving into hard tech")]:   # outside 14 days
        (tmp_path / f"{d}.json").write_text(json.dumps({"patterns": [{"name": name, "force": "capital"}]}))
    recent = nr.recent_patterns(tmp_path, "2026-11-09")
    assert len(recent) == 1 and sorted(recent[0]["days"]) == ["2026-11-05", "2026-11-07"]
    draft = {"patterns": [{"name": "Capital is moving into hard tech", "line": "x", "evidence": ["a"]}]}
    nr.annotate_streaks(draft, recent)
    assert draft["patterns"][0]["streak"] == 3
    assert "RECENT PATTERNS" in nr.patterns_input(recent)


def test_validate_draft_money_patterns_forces():
    sel = {"date": "2026-11-09", "lead": "L", "frontpage": [], "opportunities": [], "longform": [],
           "sections": [{"slug": "indian-startups", "stories": ["C"], "also": ["R1", "R2"]}]}
    draft = {"lead": {"id": "L", "headline": "h", "force": "vibes", "evidence_of": "  "},
             "sections": [{"slug": "indian-startups",
                           "stories": [{"id": "C", "headline": "c", "force": "capital", "evidence_of": "Money into chips"}],
                           "also": [{"id": "R1", "line": "x"}, {"id": "R2", "line": "y"}]}],
             "money": [{"id": "R1", "company": "Acme", "amount": "$5M", "sector": "chips", "line": "z"},
                       {"id": "C", "company": "Dup", "amount": "$1M"},          # already a card
                       {"id": "NOPE", "company": "X", "amount": "$1"}],
             "patterns": [{"name": "Money into chips", "force": "capital", "line": "l", "evidence": ["C", "R1", "BAD"]},
                          {"name": "No evidence", "line": "l", "evidence": ["BAD"]}]}
    out = nr.validate_draft(draft, sel)
    assert [m["id"] for m in out["money"]] == ["R1"]
    assert [a["id"] for a in out["sections"][0]["also"]] == ["R2"]     # R1 moved to money
    assert "force" not in out["lead"] and "evidence_of" not in out["lead"]
    assert out["sections"][0]["stories"][0]["force"] == "capital"
    assert len(out["patterns"]) == 1 and out["patterns"][0]["evidence"] == ["C", "R1"]


def test_soft_budget_needs_strong_cards_past_30():
    ids = [f"s{i}" for i in range(40)]
    digest = {"date": "2026-11-09", "sections": [{"slug": "world", "stories": [{"id": i, "title": i} for i in ids]}]}
    scores = {i: ([4, 4, 4, 2, ""] if n < 32 else [2, 2, 2, 2, ""]) for n, i in enumerate(ids)}
    raw = {"lead": "s0", "frontpage": [], "sections": [{"slug": "world", "stories": ids}], "scores": scores}
    sel = nr.validate_selection(raw, digest)
    full = 1 + sum(len(x["stories"]) for x in sel["sections"])
    assert full == 32           # 32 strong cards kept, the 8 weak ones past 30 dropped


def test_v101_facts_only_cards_derived_tags_caps_and_dedupe():
    sel = {"date": "2026-11-21", "lead": "L", "frontpage": ["F1", "F2"], "opportunities": [], "longform": ["LF"],
           "sections": [{"slug": "climate-energy", "stories": ["S1", "S2"], "also": []},
                        {"slug": "longform", "stories": ["LF"], "also": []}]}
    draft = {
        "lead": {"id": "L", "headline": "Court rules ==genocide==", "hook": "x ==y==", "signal": ["s"],
                 "editors_read": "er", "evidence_of": "Guessed tag", "force": "geopolitics"},
        "frontpage": [{"id": "F1", "headline": "Amazon to invest $7 billion in Indian renewables by 2030", "signal": ["s"]},
                      {"id": "F2", "headline": "Japan to test missiles in India"}],
        "sections": [{"slug": "climate-energy", "stories": [
                         {"id": "S1", "headline": "Amazon to invest $7 billion in Indian renewable energy"},
                         {"id": "S2", "headline": "Wheat area set for steepest fall"}], "also": []},
                     {"slug": "longform", "stories": [{"id": "LF", "headline": "Long read", "signal": ["why read"]}]}],
        "patterns": [{"name": "AI chips are a security fight", "force": "geopolitics", "line": "a", "why": "w", "evidence": ["F2"]},
                     {"name": "AI trade loses support", "force": "capital", "line": "b", "evidence": ["F1"], "update": True},
                     {"name": "AI power limits", "force": "technology", "line": "c", "evidence": ["S2"]},
                     {"name": "Weak monsoon hits crops", "force": "climate", "line": "d", "watch": "rabi data", "evidence": ["S2"]}],
        "takeaways": [{"id": "L", "line": "Enforcement is the test."}, {"id": "F1", "line": "in a pattern"},
                      {"id": "NOPE", "line": "x"}]}
    out = nr.validate_draft(draft, sel)
    lead = out["lead"]
    assert "==" not in lead["headline"] + lead["hook"]
    assert not {"signal", "editors_read", "evidence_of", "force"} & set(lead)       # facts only, no guessed tag
    assert "signal" not in out["frontpage"][0]
    lf = out["sections"][-1]["stories"][0]
    assert lf["signal"] == ["why read"]                                             # longform keeps its why-read
    assert [c["id"] for c in out["sections"][0]["stories"]] == ["S2"]               # S1 duplicate of F1 dropped
    assert [p["name"] for p in out["patterns"]] == ["AI chips are a security fight", "AI trade loses support",
                                                    "Weak monsoon hits crops"]       # 3rd AI pattern capped
    assert out["patterns"][1]["update"] is True and out["patterns"][2]["watch"] == "rabi data"
    assert out["frontpage"][1]["evidence_of"] == "AI chips are a security fight"     # derived from evidence
    assert out["sections"][0]["stories"][0]["evidence_of"] == "Weak monsoon hits crops"
    assert out["takeaways"] == [{"id": "L", "line": "Enforcement is the test."}]   # v12.1: back, 0-3


def test_v101_memory_says_what_was_already_told(tmp_path):
    (tmp_path / "2026-11-20.json").write_text(json.dumps(
        {"patterns": [{"name": "Weak monsoon hits crops", "force": "climate", "line": "Wheat area falls 6%."}]}))
    txt = nr.patterns_input(nr.recent_patterns(tmp_path, "2026-11-21"))
    assert "already told: Wheat area falls 6%." in txt and "real new development" in txt


# ---- v11 threads (20 Nov 2026) ----
def _draft(tmp, date, pats, touched=None):
    (tmp / f"{date}.json").write_text(json.dumps({"patterns": pats, "threads_touched": touched or []}))


def test_thread_ids_survive_renames_and_status_builds(tmp_path):
    _draft(tmp_path, "2026-11-02", [{"name": "AI chips are a security fight", "line": "a"}])
    _draft(tmp_path, "2026-11-03", [{"name": "AI chips are a security fight", "line": "b"}])
    led = nr.thread_ledger(tmp_path, "2026-11-04")
    tid = led[0]["id"]
    # a renamed item that carries the id stays the same thread
    _draft(tmp_path, "2026-11-04", [{"name": "US closes chip export loopholes", "line": "c", "thread": {"id": tid}}])
    _draft(tmp_path, "2026-11-10", [], touched=[{"thread": tid, "evidence": ["x"]}])
    led = nr.thread_ledger(tmp_path, "2026-11-17")
    assert len(led) == 1 and led[0]["days"] == ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-10"]
    st = nr.thread_status(led[0]["days"], "2026-11-17")      # quiet since 10 Nov (7 days)
    assert st["status"] == "back" and st["prev"] == "2026-11-10" and st["days"] == 5 and st["span_days"] == 15
    assert nr.thread_status(["2026-11-03", "2026-11-10", "2026-11-14"], "2026-11-17")["status"] == "ongoing"
    assert nr.thread_status(["2026-11-15", "2026-11-16"], "2026-11-17")["status"] == "growing"
    assert nr.thread_status(["2026-11-13"], "2026-11-17")["status"] == "growing"   # 4-day gap: not back
    assert nr.thread_status(["2026-11-01"], "2026-11-17")["status"] == "back"
    assert nr.thread_status([], "2026-11-17")["status"] == "new"
    ti = nr.threads_input(led, "2026-11-17")
    assert tid in ti and "QUIET since 2026-11-10" in ti


def test_validate_draft_threads_rules():
    sel = {"date": "2026-11-22", "lead": "L", "frontpage": ["F1", "F2"], "opportunities": [], "longform": [],
           "sections": []}
    led = [{"id": "t1", "name": "AI chips are a security fight", "names": ["AI chips are a security fight"],
            "days": ["2026-11-20"], "line": "x"}]
    draft = {"lead": {"id": "L", "headline": "h"}, "frontpage": [{"id": "F1", "headline": "a"}, {"id": "F2", "headline": "b"}],
             "sections": [], "patterns": [
                 {"name": "Renamed chips item", "line": "a", "thread": "t1", "evidence": ["F1"], "connects": "Energy: x"},
                 {"name": "Brand new single-story idea", "line": "b", "evidence": ["F2"]},
                 {"name": "Brand new two-story idea", "line": "c", "evidence": ["F1", "F2"], "thread": "bogus"}],
             "threads_touched": [{"thread": "t1", "evidence": ["L"]}, {"thread": "nope", "evidence": ["L"]}]}
    out = nr.validate_draft(draft, sel, led)
    assert [p["name"] for p in out["patterns"]] == ["Renamed chips item", "Brand new two-story idea"]
    assert out["patterns"][0]["thread_id"] == "t1" and out["patterns"][0]["connects"] == "Energy: x"
    assert "threads_touched" not in out          # t1 is already featured; 'nope' unknown
    nr.annotate_threads(out, led, "2026-11-22")  # a Sunday
    assert out["patterns"][0]["thread"]["id"] == "t1" and out["patterns"][0]["update"] is True
    assert out["patterns"][1]["thread"]["status"] == "new"
    assert out["week_threads"]["active"]


def test_v12_breadth_cap_and_thread_rest():
    """v12 (30 Nov 2026): AI + startups + deep tech take at most a third of the cards;
    a thread shown as an Undercurrent rests 2 days (the chip-export thread ran on 9 of 11 days)."""
    secs = {"ai": 8, "indian-startups": 4, "india": 6, "world": 6}
    digest = {"date": "2026-12-01", "sections": [
        {"slug": slug, "stories": [{"id": f"{slug}-{i:010x}", "title": f"{slug} story {i}"} for i in range(n)]}
        for slug, n in secs.items()]}
    ids = {slug: [f"{slug}-{i:010x}" for i in range(n)] for slug, n in secs.items()}
    raw = {"lead": ids["india"][0], "frontpage": [ids["world"][0], ids["ai"][0]],
           "sections": [{"slug": s, "stories": [i for i in ids[s] if i not in (ids["india"][0], ids["world"][0], ids["ai"][0])]}
                        for s in secs],
           "scores": {i: [2, 2, 2, 2, ""] for v in ids.values() for i in v}}
    sel = nr.validate_selection(raw, digest)
    full = [sel["lead"], *sel["frontpage"], *[i for s in sel["sections"] for i in s["stories"]]]
    tech = [i for i in full if i.split("-")[0] in ("ai", "indian")]
    assert ids["ai"][0] in full                                   # front page is never cut
    assert len(tech) <= max(4, round(nr.TECH_SHARE * len(full))) + 1
    # thread rest
    ledger = [{"id": "t-chips", "name": "US closes chip export loopholes", "names": ["US closes chip export loopholes"],
               "days": ["2026-11-30"], "shown": ["2026-11-30"], "line": "x", "last": "2026-11-30"}]
    sel2 = {"date": "2026-12-01", "lead": "L", "frontpage": [], "sections": [], "opportunities": [], "longform": []}
    draft = {"lead": {"id": "L", "headline": "h", "hook": "k", "points": ["p"]},
             "patterns": [{"name": "US closes chip export loopholes", "thread": "t-chips", "line": "l", "evidence": ["L"]}]}
    out = nr.validate_draft(draft, sel2, ledger)
    assert out["patterns"] == [] and out["threads_touched"] == [{"thread": "t-chips", "evidence": ["L"]}]
    assert not nr.resting({"shown": ["2026-11-28"]}, "2026-12-01")
