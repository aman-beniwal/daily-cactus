#!/usr/bin/env python3
"""v13: the few settings the paper may adjust by itself, each inside fixed limits.

The pipeline reads them with get(). Once a month (monthly.yml) main() looks at
feeds/checks.jsonl and makes AT MOST ONE change by the fixed rules below, or undoes last
month's change if its target did not improve. Every change is logged in docs/TUNING_LOG.md.
To undo everything: delete feeds/tuning.json. The AI share never moves by itself.
"""
import datetime
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILE = ROOT / "feeds" / "tuning.json"
CHECKS = ROOT / "feeds" / "checks.jsonl"
LOG = ROOT / "docs" / "TUNING_LOG.md"
#                    start  low   high  step   metric (lower is better)
SETTINGS = {
    "rest_papers":  (3,    2,    5,    1,    "running_share"),
    "rest_novelty": (3,    2,    4,    -1,   "thin_days"),
    "rajasthan_bar": (6.5, 6,    8,    -0.5, "no_rajasthan"),
    "undercurrents_rest": (3, 2, 6,    1,    "uc_ai_share"),
    "ai_share":     (0.25, 0.20, 0.33, 0,    None),          # only by hand
}
MIN_PAPERS = 20


def load() -> dict:
    try:
        d = json.loads(FILE.read_text())
        return d if isinstance(d, dict) else {}
    except Exception:                                            # noqa: BLE001
        return {}


def get(name: str):
    """The current value, always inside its limits; the start value if the file is missing or odd."""
    start, low, high, *_ = SETTINGS[name]
    v = (load().get("values") or {}).get(name)
    return min(max(v, low), high) if isinstance(v, (int, float)) and not isinstance(v, bool) else start


def metrics(rows: list) -> dict:
    n = len(rows)
    share = lambda k: sum(r.get(k) or 0 for r in rows) / n                      # noqa: E731
    return {"running_share": share("running_share"), "uc_ai_share": share("uc_ai_share"),
            "thin_days": sum((r.get("cards") or 0) < 24 for r in rows) / n,
            "no_rajasthan": sum(not r.get("rajasthan") for r in rows) / n}


def decide(rows: list, state: dict) -> tuple:
    """(setting, new value, reason) or (None, None, reason)."""
    if len(rows) < MIN_PAPERS:
        return None, None, f"only {len(rows)} checked papers, {MIN_PAPERS} needed"
    m, values, last = metrics(rows), state.get("values") or {}, state.get("last")
    if last and last.get("metric") in m and not last.get("undone") and m[last["metric"]] >= last["before"]:
        return last["name"], last["old"], f"undo: {last['metric']} went from {last['before']:.2f} to {m[last['metric']]:.2f}"
    wants = [("rest_novelty", m["thin_days"] >= 5 / 30, "under 24 cards on too many days"),
             ("rest_papers", m["running_share"] > 0.18, "running stories take over 18% of cards"),
             ("undercurrents_rest", m["uc_ai_share"] > 0.5, "AI is over half of Undercurrents"),
             ("rajasthan_bar", m["no_rajasthan"] > 1 / 3, "no Rajasthan card in over a third of papers")]
    for name, yes, why in wants:
        start, low, high, step, _ = SETTINGS[name]
        cur = values.get(name, start)
        new = min(max(cur + step, low), high)
        if yes and new != cur and not (last and last.get("undone") and last.get("name") == name):
            return name, new, why
    return None, None, "every target is met, or its setting is at its limit"


def main():
    ist = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)
    month = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] else \
        (ist.date().replace(day=1) - datetime.timedelta(days=1)).strftime("%Y-%m")
    rows = [json.loads(x) for x in CHECKS.read_text().splitlines() if x.strip()] if CHECKS.exists() else []
    rows = [r for r in rows if r["date"].startswith(month)]
    state = load()
    if state.get("month") == month:
        print(f"{month} was already handled")
        return
    name, new, why = decide(rows, state)
    line = f"- {month}: no change ({why})."
    if name:
        start, *_, metric = SETTINGS[name]
        old = (state.get("values") or {}).get(name, start)
        undone = why.startswith("undo")
        state.setdefault("values", {})[name] = new
        state["last"] = {"name": name, "old": old, "new": new, "metric": metric,
                         "before": metrics(rows)[metric], "undone": undone}
        line = f"- {month}: `{name}` {old} -> {new} ({why})."
    elif rows and len(rows) >= MIN_PAPERS:
        state["last"] = None
    state["month"] = month
    FILE.write_text(json.dumps(state, indent=1) + "\n")
    text = LOG.read_text() if LOG.exists() else "# Settings the paper changed by itself\n\nRules and limits: `scripts/tuning.py`.\n\n"
    LOG.write_text(text.rstrip("\n") + "\n" + line + "\n")
    print(line)


if __name__ == "__main__":
    main()
