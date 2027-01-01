"""v12.1 (30 Nov 2026): Sunday recap, takeaways with context, monthly self-check."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import newsroom as nr  # noqa: E402


# ---------------------------------------------------------------- recap
def test_recap_kind_week_month_and_weekdays():
    assert nr.recap_kind("2026-11-29") == "month"     # last Sunday of November
    assert nr.recap_kind("2026-12-06") == "week"
    assert nr.recap_kind("2026-12-27") == "month"
    assert nr.recap_kind("2026-11-30") is None        # Monday


def test_validate_recap_cleans_and_caps():
    stories = [{"title": f"T{i}", "line": "what moved", "ids": ["a1", "zz", "a1"]} for i in range(9)]
    raw = {"headline": "A busy week",
           "stories": [{"title": "", "line": "no title"}, {"title": "no line"}] + stories,
           "trends": [{"name": "Chips", "line": "more export rules"}],
           "quiz": [{"q": f"Q{i}", "a": "A"} for i in range(6)] + [{"q": "no answer"}],
           "numbers": [{"figure": "9%", "line": "growth"}, {"figure": "", "line": "x"}]}
    wk = nr.validate_recap(raw, "week", {"a1"})
    assert wk["kind"] == "week" and len(wk["stories"]) == 5
    assert wk["stories"][0]["title"] == "T0" and wk["stories"][0]["ids"] == ["a1"]   # unknown + dup ids gone
    assert "trends" not in wk                                                         # week has no trends
    assert len(wk["quiz"]) == 3 and len(wk["numbers"]) == 1
    mo = nr.validate_recap(raw, "month", {"a1"})
    assert len(mo["stories"]) == 7 and mo["trends"] and len(mo["quiz"]) == 5
    assert nr.validate_recap({"headline": "x", "stories": [{"title": "t"}]}, "week", set()) is None
    assert nr.validate_recap({"stories": stories}, "week", {"a1"}) is None          # no headline


def test_assemble_passes_recap_with_story_urls(tmp_path, monkeypatch):
    import assemble_edition as ae
    refs = {"world-1": {"url": "https://example.test/one", "title": "Israel coalition talks", "source": "Outlet"},
            "world-2": {"url": "https://example.test/two", "title": "Coalition talks resume in Israel", "source": "Outlet"}}
    card = {"id": "world-1", "headline": "Israel coalition talks", "hook": "Talks resumed.",
            "points": ["Talks resumed in Jerusalem."]}
    draft = {"date": "2026-12-06", "lead": card, "frontpage": [], "sections": [],
             "recap": {"kind": "week", "headline": "Week of talks",
                       "stories": [{"title": "Israel talks", "line": "Coalition talks resumed",
                                    "where": "Israel", "ids": ["world-1", "world-2"]},
                                   {"title": "No refs", "line": "still shown", "ids": ["gone"]}],
                       "quiz": [{"q": "Who?", "a": "Them"}]}}
    path = tmp_path / "2026-12-06.json"; path.write_text(json.dumps(draft))
    monkeypatch.setattr(ae, "load_refs_for_date", lambda date: refs)
    monkeypatch.setattr(ae, "OUT_DIR", tmp_path / "editions")
    monkeypatch.setattr(ae, "EXISTING_EDITIONS_DIR", tmp_path / "prior")
    monkeypatch.setattr(ae, "DRAFTS", tmp_path / "no-drafts")
    monkeypatch.setenv("DC_SELECTED_DIR", str(tmp_path / "selected"))
    monkeypatch.delenv("EDITIONS_DIR", raising=False)
    out = json.loads(ae.assemble_one(path, {}, "", None).read_text())
    rc = out["recap"]
    assert rc["kind"] == "week" and rc["headline"] == "Week of talks" and rc["quiz"]
    assert rc["stories"][0]["url"] == "https://example.test/two"        # latest card on the storyline
    assert rc["stories"][0]["where"] == "Israel"
    assert "url" not in rc["stories"][1] and "ids" not in rc["stories"][0]


# ---------------------------------------------------------------- takeaways
def _card(cid, headline, hook):
    return {"id": cid, "headline": headline, "hook": hook, "points": [hook]}


def test_drop_repeat_takeaways(tmp_path, monkeypatch):
    monkeypatch.setattr(nr, "ROOT", tmp_path)
    (tmp_path / "drafts").mkdir()
    cop = _card("world-cop", "COP31 talks stall over climate finance in Belem",
                "COP31 negotiators failed to agree on climate finance in Belem.")
    (tmp_path / "drafts" / "2026-11-29.json").write_text(json.dumps(
        {"lead": cop, "frontpage": [], "sections": [],
         "takeaways": [{"id": "world-cop", "line": "Finance is the sticking point"}]}))
    other = _card("india-rbi", "RBI holds repo rate at 5.5%", "The RBI kept its policy rate unchanged at 5.5%.")
    today = {"lead": dict(cop), "frontpage": [other], "sections": [],
             "takeaways": [{"id": "world-cop", "line": "again"}, {"id": "india-rbi", "line": "rates"}]}
    assert nr.drop_repeat_takeaways(today, "2026-11-30") == ["world-cop"]
    assert [t["id"] for t in today["takeaways"]] == ["india-rbi"]
    only_repeat = {"lead": dict(cop), "frontpage": [], "sections": [],
                   "takeaways": [{"id": "world-cop", "line": "again"}]}
    nr.drop_repeat_takeaways(only_repeat, "2026-11-30")
    assert "takeaways" not in only_repeat                      # zero takeaways is fine
    fresh = {"lead": dict(cop), "frontpage": [], "sections": [],
             "takeaways": [{"id": "world-cop", "line": "x"}]}
    assert nr.drop_repeat_takeaways(fresh, "2026-12-05") == []  # outside the 3-paper window


# ---------------------------------------------------------------- monthly check
def test_monthly_check_smoke(tmp_path, monkeypatch):
    import monthly_check as mc
    eds = tmp_path / "eds"; eds.mkdir()
    for d, cid in (("2026-11-09", "ai-1"), ("2026-11-10", "world-1")):
        (eds / f"{d}.json").write_text(json.dumps({
            "date": d, "lead": {"id": cid, "headline": "Nvidia chips export rule", "url": f"https://a.test/{cid}",
                                "hook": "Rules on chips."},
            "frontpage": [], "sections": [{"slug": "india", "stories": [
                {"id": "india-1", "headline": "Rabi sowing up", "url": "https://b.test/x", "hook": "Sowing rose."}]}],
            "patterns": [{"name": "Chip curbs", "line": "US export rules widen"}]}))
    monkeypatch.setenv("EDITIONS_DIR", str(eds))
    monkeypatch.setattr(mc, "ROOT", tmp_path)
    monkeypatch.setattr(mc, "REPORTS", tmp_path / "reports")
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.setattr(sys, "argv", ["monthly_check.py", "2026-11"])
    mc.main()
    report = (tmp_path / "reports" / "2026-11.md").read_text()
    assert "## Summary" in report and "run the monthly review for 2026-11" in report
