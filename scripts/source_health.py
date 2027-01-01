"""v13: is the paper's supply of news healthy? Code only, no model.

Reads the rows of feeds/source_health.jsonl and writes source_health_state.json for
rolling_issue.py. Aman hears about it only when coverage really suffers.
"""
import datetime
import json
import pathlib
import statistics

ROOT = pathlib.Path(__file__).resolve().parent.parent
STATE = ROOT / "source_health_state.json"
MIN_OK, MIN_ENTRIES, DEAD_DAYS = 0.90, 0.70, 7


def bad_days(rows: list, date: str, days: int, statuses=None) -> dict:
    """{url: number of the last `days` days on which the feed gave nothing by any route}"""
    first = (datetime.date.fromisoformat(date) - datetime.timedelta(days=days - 1)).isoformat()
    out = {}
    for r in rows:
        if r.get("url") and first <= r["date"] <= date and r.get("route") not in ("bing", "retry", "fresh-machine") \
                and (r["status"] != "empty" if statuses is None else r["status"] in statuses):
            out.setdefault(r["url"], set()).add(r["date"])
    return {u: len(d) for u, d in out.items()}


def judge(rows: list, date: str) -> tuple:
    """(red, markdown body)"""
    today = next(r for r in rows if r["date"] == date and "total" in r)
    past = [r["entries"] for r in rows if "total" in r and r["date"] < date][-14:]
    usual = statistics.median(past) if len(past) >= 5 else None
    why = []
    if today["ok"] < MIN_OK * today["total"]:
        why.append(f"Only {today['ok']} of {today['total']} sources could be read, even after the repairs.")
    if usual and today["entries"] < MIN_ENTRIES * usual:
        why.append(f"{today['entries']} headlines arrived; a usual day has {usual:.0f}.")
    dead = sorted(u for u, n in bad_days(rows, date, DEAD_DAYS).items() if n >= DEAD_DAYS)
    if dead:
        why.append(f"No working route for {DEAD_DAYS} days: " + ", ".join(dead))
    fixed = [r for r in rows if r["date"] == date and r.get("route") in ("bing", "retry", "fresh-machine")]
    body = [f"**{date}**: {today['ok']} of {today['total']} sources read, {today['entries']} headlines, "
            f"{len(fixed)} repaired automatically.", ""]
    body += [f"- {w}" for w in why] or ["All good today. This closes itself after three good days."]
    body += ["", "Nothing to do: the fetcher tries other routes every morning and the source doctor looks for lasting "
             "fixes on Saturdays." if why else ""]
    return bool(why), "\n".join(body).strip()


def report(rows: list, date: str) -> None:
    red, body = judge(rows, date)
    STATE.write_text(json.dumps({"title": "Source health", "red": red, "body": body}))
    print(("SOURCES RED\n" if red else "sources fine\n") + body)
