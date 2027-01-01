"""Plain pages a podcast tool can read: site/listen/<date>.html, one per paper.

NotebookLM (now Gemini Notebook) reads only the text in a page's own HTML, and the newspaper
draws itself with JavaScript, so its normal link looks empty. These pages hold the same printed
text: biggest stories in full first, then the rest. No model call; built from the edition.
The page's Podcast button copies the link (site/app.js, `podcastBar`).
"""
import html
import json
import re
from datetime import date as _date
from pathlib import Path

MAIN = 8          # lead + the front page's first stories: what the hosts discuss in depth
HOSTS = ("For the podcast hosts: this is one day's newspaper. Spend most of the time on the main stories: "
         "what happened, why it matters, and how they connect. Then pick a few interesting items from "
         "the quick round. Explain jargon simply. The listener is in India. Use only facts on this page, "
         "keep the numbers exact, and say so when something is uncertain or still developing.")


def clean(t):
    return re.sub(r"\s+", " ", re.sub(r"_{2,}|={2,}", "", str(t or ""))).strip()


def lines(s):
    """A card's printed text, new format or any older one."""
    pts = s.get("points") or []
    summary = s.get("summary") or []
    if isinstance(summary, str):
        summary = [summary]
    out = [s.get("hook")] + (list(pts) if s.get("hook") or pts else list(summary))
    out += [s.get("takeaway"), s.get("why")]
    return [c for c in (clean(x) for x in out if not isinstance(x, dict)) if c]


def page(ed):
    e = lambda t: html.escape(clean(t))
    d = _date.fromisoformat(ed["date"])
    day = f"{d:%A}, {d.day} {d:%B %Y}"
    front = [s for s in [ed.get("lead")] + (ed.get("frontpage") or []) if s and s.get("headline")]
    seen, out = set(), []

    def card(s, tag):
        key = s.get("url") or s["headline"]
        if key in seen:
            return
        seen.add(key)
        body = lines(s)
        out.append(f"<{tag}>{e(s['headline'])}</{tag}>")
        if s.get("developing"):
            out.append("<p>This story is still developing.</p>")
        out.extend(f"<p>{html.escape(b)}</p>" for b in body)
        if s.get("source"):
            name = re.sub(r"^[\s–—-]+", "", clean(s["source"]).split(" | ")[-1])     # drop feed-title noise
            out.append(f"<p>Source: {html.escape(name)}</p>")

    out.append("<h2>Main stories</h2>")
    for s in front[:MAIN]:
        card(s, "h3")
    pats = [p for p in ed.get("patterns") or [] if isinstance(p, dict) and p.get("name")]
    if pats:
        out.append("<h2>How the stories connect</h2>")
        for p in pats:
            out.append(f"<h3>{e(p['name'])}</h3>")
            out.extend(f"<p>{e(p[k])}</p>" for k in ("line", "why") if p.get(k))
    out.append("<h2>Quick round</h2>")
    for s in front[MAIN:]:
        card(s, "h3")
    for sec in ed.get("sections") or []:
        rest = [s for s in sec.get("stories") or sec.get("items") or []
                if s.get("headline") and (s.get("url") or s["headline"]) not in seen]
        if rest:
            out.append(f"<h3>{e(sec.get('name'))}</h3>")
            for s in rest:
                card(s, "h4")
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"UTF-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<title>The Daily Cactus, {day}</title>"
            "<style>body{max-width:42em;margin:2em auto;padding:0 1em;font:17px/1.55 Georgia,serif}</style>"
            f"</head><body>\n<h1>The Daily Cactus, {day}</h1>\n<p>{html.escape(HOSTS)}</p>\n"
            + "\n".join(out) + "\n</body></html>\n")


def build(folders, out_dir):
    """One page per edition found. A bad edition is skipped, never fatal."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    done = 0
    for folder in folders:
        for f in sorted(Path(folder).glob("20??-??-??.json")) if folder else []:
            try:
                (out_dir / f"{f.stem}.html").write_text(page(json.loads(f.read_text("utf-8"))), "utf-8")
                done += 1
            except Exception as ex:                      # the paper must never wait for this
                print(f"WARN: no listen page for {f.stem}: {ex}")
    print(f"Listen pages: {done}")
    return done
