#!/usr/bin/env python3
"""The Daily Cactus newsroom (v8) — the whole editorial day in ONE GitHub
Actions job, on the owner's Claude subscription, with two model calls.

WHY (Sep 2026)
--------------
The v6/v7 paper ran as two Claude Code *agent* sessions (SELECT, WRITE) on a
laptop's scheduled tasks, glued together by git pushes and clock times:
  * an agent re-sends its whole context on every step (read file, read file,
    write, git add, commit, push …) — the owner measured 30-40% of a weekly
    Pro allowance for one paper a day;
  * the prompts lived in the routine settings, not the repo, and silently went
    stale for a month;
  * it depended on a laptop being awake (10-11 am), and when a run was
    skipped (21 Sep) nothing noticed.

Here the model does only what needs judgment, as two plain calls:
  1. EDITOR  (prompts/editor.md) — scores every shortlisted candidate on the
     news-value rubric and picks lead / front / sections. One call.
  2. WRITER  (prompts/writer.md) — writes the cards from the full text. One call.
Everything else — fetching, ranking, dedup, full-text recovery, budgets,
validation, publishing — is code. `claude -p` runs with its tools switched
off and our own system prompt, so each stage is a single request billed to
the subscription (CLAUDE_CODE_OAUTH_TOKEN from `claude setup-token`), not an
agent loop. Exact token usage per stage is logged to feeds/newsroom_log.jsonl.

MODES
  trial — writes under trial/ (never the live archive); the page shows it at
          ?trial=<date>. Used to compare against the routine's paper.
  live  — writes drafts/<date>.json; the workflow assembles + publishes it.
No backup papers (v9, owner's decision 5 Oct 2026): on 27 Sep a usage limit
made the old fallback publish a no-AI "wire edition", and because editions are
immutable that weak paper stuck for the day. Now a usage-limit error waits for
the limit to reset and retries (until RETRY_DEADLINE_IST); any other failure,
or a limit that will not reset in time, publishes NOTHING for the day and
raises an alert issue. A missing paper is better than a false one.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import editorial as ed
import storylines as sl
import tuning
import storymatch as sm
from storylines import same_pattern

PROMPTS = ROOT / "prompts"
DIGEST_LEAN = ROOT / "feeds" / "digest_lean.json"
TASTE = ROOT / "TASTE.md"
LOG = ROOT / "feeds" / "newsroom_log.jsonl"

# --- usage guard (v8.2) -----------------------------------------------------
# Hard ceilings per call: a runaway input (a bug, a huge page) is refused
# BEFORE it is sent, so one bad day can't eat the weekly allowance.
MAX_INPUT_CHARS = {"editor": 160_000, "writer": 340_000, "recap": 160_000}   # ~40k / ~85k tokens (v10: up to 35 cards)
SPIKE_FACTOR = 2.0          # today vs the median of the last 7 runs
SPIKE_FLOOR_TOKENS = 90_000 # never alarm below this (normal day ~60k)
ALERT_FILE = ROOT / "newsroom_alert.txt"   # the workflow turns this into an issue

# --- usage-limit retry (v9) --------------------------------------------------
# The subscription has a rolling usage window shared with the owner's own
# Claude use; the error says when it resets ("resets 2:30am (UTC)"). Wait for
# that and retry, but never publish later than this (IST, same day).
RETRY_DEADLINE_IST = (10, 30)
# Dec 2026: the weekly cap reads "You've hit your weekly limit · resets 10am (UTC)";
# the old pattern missed it, so 14-16 Dec failed as a generic error.
LIMIT_RE = re.compile(r"session limit|usage limit|weekly limit|hit your \w*\s*limit|rate.?limit|limit reached|"
                      r"overloaded|\b429\b|\b529\b", re.I)


class LimitError(RuntimeError):
    """The subscription's usage window is exhausted (retry after reset)."""


MAX_FULL_CARDS = 35   # v10: hard ceiling
SOFT_FULL_CARDS = 30  # v10: cards past this need composite >= STRONG_COMP
STRONG_COMP = 10      # composite = S+N+C+Fit/2, max 14
MAX_FRONT = 8
MAX_ALSO = 2          # per section (v8.3: 20-30 one-liners pulled the reader into clicking)
MAX_ALSO_TOTAL = 10
MAX_OPPS = 0         # v12 (30 Nov 2026): Opportunities & Events left the paper (owner's call);
                     # events that are NEWS (a tour, a festival, a summit) run as cards in their section.
# v12 breadth: AI + startups + deep tech filled ~40% of cards (9-30 Nov 2026). Code caps
# that family's full cards at TECH_SHARE of the paper; the editor is told the same.
TECH_FAMILY = ed.TECH_FAMILY
TECH_SHARE = 0.33
# v13 (Jan 2027): stories ABOUT AI or chips, in any section, at most this share of cards.
AI_TOPIC_SHARE = tuning.get("ai_share")          # 0.25
MIN_FULL_CARDS = 24   # below this the paper is topped up from the editor's own `reserve`
RAJ_BAR = tuning.get("rajasthan_bar")   # 6.5: local news rarely reaches 8: Scale is low by nature
FLOORS = (({"india"}, 4), ({"world"}, 3), ({"science-mind"}, 1), ({"sport", "other-interests"}, 1), ({"rajasthan"}, 1))


# ---------------------------------------------------------------- model call
def ist_today() -> str:
    now = datetime.datetime.now(datetime.timezone.utc)
    return (now + datetime.timedelta(hours=5, minutes=30)).date().isoformat()


def alert(title: str, body: str) -> None:
    with open(ALERT_FILE, "a", encoding="utf-8") as f:
        f.write(f"## {title}\n{body}\n\n")
    print(f"  !! ALERT: {title}")


def usage_check(date: str) -> None:
    """Compare today's newsroom tokens with the recent median; alarm on a spike.
    Only OUR runs are visible here — for the account as a whole, compare with
    claude.ai → Settings → Usage (HANDBOOK.md §4)."""
    rows = []
    try:
        rows = [json.loads(l) for l in open(LOG, encoding="utf-8") if l.strip()]
    except FileNotFoundError:
        return
    def tot(r):
        return sum((r.get(k) or 0) for k in ("input_tokens", "cache_write_tokens", "output_tokens"))
    # Per RUN, not per day: a manual re-run on the same date is not a spike
    # (24 Sep: the overnight trial + a re-run summed to 2x and false-alarmed).
    by_run, order = {}, []
    for r in rows:
        # Dec 2026: runs made by hand in a Claude Duet thread log char-based
        # estimates, not real usage; keep them out of the baseline.
        if r.get("run") == "duet-thread" or r.get("model") == "duet-thread":
            continue
        k = (r.get("date"), r.get("run") or f"{r.get('date')}-legacy")
        if k not in by_run:
            order.append(k)
        by_run[k] = by_run.get(k, 0) + tot(r)
    if len(order) < 2:
        return
    this = order[-1]
    today = by_run[this]
    # Dec 2026: runs refused by a usage limit log 0 tokens. Three such days made
    # the median 0 and the first normal paper after them (17 Dec) "spiked".
    past = [by_run[k] for k in order[:-1] if by_run[k] > 0][-7:]
    if not today or not past:
        return
    median = sorted(past)[len(past) // 2]
    print(f"  usage: this run {today:,} tokens vs recent median {median:,}")
    if today > SPIKE_FLOOR_TOKENS and today > SPIKE_FACTOR * median:
        alert("Newsroom token use spiked",
              f"{date}: this run used {today:,} tokens vs a recent median of {median:,}. Check the run "
              "log; if your claude.ai usage page also shows use you don't recognise, rotate the token.")


def _parse_json(text: str):
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j < 0:
        raise ValueError("no JSON object in model output")
    return json.loads(t[i:j + 1])


def call_claude(stage: str, system_prompt: str, user_text: str, model: str,
                effort: str | None, date: str, attempts: int = 2):
    """One non-agentic request via the Claude Code CLI. Returns parsed JSON."""
    if len(user_text) > MAX_INPUT_CHARS.get(stage, 200_000):
        raise RuntimeError(f"{stage} input {len(user_text)} chars exceeds the usage guard "
                           f"({MAX_INPUT_CHARS.get(stage)}); refusing to send")
    last_err = None
    for attempt in range(1, attempts + 1):
        # Attempt 1 replaces Claude Code's system prompt (leanest). If that is
        # refused for any reason, attempt 2 appends ours to the default instead.
        sp_flag = "--system-prompt" if attempt == 1 else "--append-system-prompt"
        cmd = ["claude", "-p", "--model", model, sp_flag, system_prompt,
               "--tools", "", "--output-format", "json", "--no-session-persistence",
               "--max-turns", "2"]
        if effort:
            cmd += ["--effort", effort]
        t0 = time.time()
        with tempfile.TemporaryDirectory() as tmp:   # no repo CLAUDE.md in scope
            proc = subprocess.run(cmd, input=user_text, capture_output=True,
                                  text=True, cwd=tmp, timeout=1500)
        dur = round(time.time() - t0, 1)
        try:
            meta = json.loads(proc.stdout)
        except Exception:                                        # noqa: BLE001
            last_err = f"CLI exit {proc.returncode}: {proc.stderr[-400:] or proc.stdout[-400:]}"
            print(f"  {stage} attempt {attempt}: {last_err}")
            if LIMIT_RE.search(last_err):
                raise LimitError(last_err)
            continue
        usage = meta.get("usage") or {}
        row = {"date": date, "run": os.environ.get("GITHUB_RUN_ID", "local"),
               "stage": stage, "model": model, "effort": effort,
               "attempt": attempt, "seconds": dur, "turns": meta.get("num_turns"),
               "input_tokens": usage.get("input_tokens"),
               "cache_read_tokens": usage.get("cache_read_input_tokens"),
               "cache_write_tokens": usage.get("cache_creation_input_tokens"),
               "output_tokens": usage.get("output_tokens"),
               "api_equivalent_usd": meta.get("total_cost_usd"),
               "input_chars": len(user_text), "is_error": meta.get("is_error")}
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        tin = sum((row.get(k) or 0) for k in ("input_tokens", "cache_write_tokens", "cache_read_tokens"))
        print(f"  {stage}: {tin:,} tokens in / {row['output_tokens']:,} out, {dur}s, turns={row['turns']}")
        if meta.get("is_error"):
            last_err = str(meta.get("result"))[:400]
            if LIMIT_RE.search(last_err):
                raise LimitError(last_err)   # a second attempt would hit the same wall
            if re.search(r"auth|token|401|403|expired|invalid.*key|login", last_err, re.I):
                alert("Claude token rejected", f"The {stage} call was refused: {last_err}\n"
                      "The subscription token is expired, revoked or wrong — rotate it (HANDBOOK.md §4).")
            continue
        try:
            return _parse_json(meta.get("result", ""))
        except Exception as ex:                                  # noqa: BLE001
            last_err = f"unparseable output: {ex}"
            print(f"  {stage} attempt {attempt}: {last_err}")
    raise RuntimeError(f"{stage} failed: {last_err}")


def reset_wait_seconds(err: str, now: datetime.datetime | None = None) -> float:
    """Seconds until the usage window resets, from the CLI's error text
    ("resets 2:30am (UTC)", "resets at 14:05 UTC"). Unknown -> 30 minutes."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    m = re.search(r"resets?\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", err, re.I)
    if not m:
        return 30 * 60
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    t = now.replace(hour=h % 24, minute=mi, second=0, microsecond=0)
    if t <= now:
        t += datetime.timedelta(days=1)
    return (t - now).total_seconds() + 120          # two minutes' grace


def deadline_utc(date: str) -> datetime.datetime:
    h, mi = RETRY_DEADLINE_IST
    d = datetime.date.fromisoformat(date)
    ist = datetime.datetime(d.year, d.month, d.day, h, mi, tzinfo=datetime.timezone.utc)
    return ist - datetime.timedelta(hours=5, minutes=30)


def call_with_retry(stage: str, *args, date: str, **kw):
    """call_claude, but a usage-limit error waits for the reset and tries again
    while the reset still lands before the publishing deadline."""
    while True:
        try:
            return call_claude(stage, *args, date=date, **kw)
        except LimitError as ex:
            wait = reset_wait_seconds(str(ex))
            now = datetime.datetime.now(datetime.timezone.utc)
            if now + datetime.timedelta(seconds=wait) > deadline_utc(date):
                raise RuntimeError(f"{stage}: usage limit, and it resets after the "
                                   f"{RETRY_DEADLINE_IST[0]}:{RETRY_DEADLINE_IST[1]:02d} IST deadline ({ex})")
            print(f"  {stage}: usage limit hit — waiting {wait / 60:.0f} min for the reset, then retrying")
            time.sleep(wait)


# ---------------------------------------------------------------- editor
def recent_leads(days: int = 7):
    d = pathlib.Path(os.environ.get("EDITIONS_DIR", ""))
    out = []
    if d.is_dir():
        for f in sorted(d.glob("20*.json"))[-days:]:
            try:
                ed = json.loads(f.read_text())
                out.append(f"{f.stem}: {(ed.get('lead') or {}).get('headline', '').replace('==', '')}")
            except Exception:                                    # noqa: BLE001
                pass
    return out


def recent_front(date: str, days: int = 3) -> list:
    """v12: every lead + front-page headline of the last `days` papers (drafts,
    so a paper not yet on gh-pages counts), so the editor can see a storyline
    it ran yesterday even when the new article is worded differently."""
    try:
        today = datetime.date.fromisoformat(date)
    except (TypeError, ValueError):
        return []
    out = []
    for back in range(days, 0, -1):
        day = (today - datetime.timedelta(days=back)).isoformat()
        f = ROOT / "drafts" / f"{day}.json"
        try:
            dr = json.loads(f.read_text())
        except Exception:                                        # noqa: BLE001
            continue
        cards = ([dr["lead"]] if isinstance(dr.get("lead"), dict) else []) + \
            [c for c in dr.get("frontpage") or [] if isinstance(c, dict)]
        out += [f"{day}: {str(c.get('headline', '')).replace('==', '')}" for c in cards if c.get("headline")]
    return out


def editor_input(digest: dict, memory: dict | None = None, reader: str = "") -> str:
    """memory (v13): the story memory; None = STORYLINES off, the old two blocks."""
    parts = [f"DATE: {digest.get('date')}"]
    block = sl.memory_block(memory) if memory else ""
    if block:
        parts.append(block)
    if reader:
        parts.append(reader)             # v13, private: never printed or saved
    leads = [] if block else recent_leads()
    if leads:
        parts.append("LEADS OF THE LAST 7 DAYS (do not repeat without a new fact):\n" + "\n".join(leads))
    front = [] if block else recent_front(digest.get("date"))
    if front:
        parts.append("FRONT PAGES OF THE LAST 3 DAYS (storylines the reader already has; "
                     "a continuation needs a material new event):\n" + "\n".join(front))
    parts.append("CANDIDATES (ranked best-first within each section by code):")
    for sec in digest.get("sections", []):
        if sec.get("slug") == "opportunities" and not MAX_OPPS:
            continue
        parts.append(f"\n## {sec.get('name')} [slug: {sec.get('slug')}]")
        for s in sec.get("stories", []):
            if s.get("seen") and not block:
                continue                         # without the memory the editor cannot judge these
            bits = [s["id"], s.get("title", ""), s.get("source", "")]
            if s.get("buzz"):
                bits.append(f"buzz {s['buzz']}")
            if s.get("when"):
                bits.append(s["when"])
            if s.get("seen"):
                bits.append(f"SEEN {s['seen']}")
            if s.get("flags"):
                bits.append("FLAGS: " + "; ".join(s["flags"]))
            line = " | ".join(bits)
            teaser = (s.get("teaser") or "").strip()
            parts.append(line + (f"\n   {teaser}" if teaser else ""))
    try:
        parts.append("\nTASTE (the reader's standing notes):\n" + TASTE.read_text())
    except FileNotFoundError:
        pass
    return "\n".join(parts)


PRIORITY = ["ai", "indian-startups", "india-deep-tech", "deep-tech", "global-economics",
            "india", "world", "rajasthan", "sport", "climate-energy", "work-careers", "health-tech", "agritech",
            "science-mind", "other-interests", "beyond-your-beat"]


def code_ranked_selection(digest: dict) -> dict:
    """Editor fallback: the digest is already ranked best-first per section by
    build_digest. Lead = top AI story; front = the top story of the next
    priority sections; two more per section as cards; skip anything flagged
    or already seen. Plain, but never a blank morning."""
    secs = {s["slug"]: [x for x in s.get("stories", []) if not x.get("seen") and not x.get("flags")]
            for s in digest.get("sections", [])}
    order = [p for p in PRIORITY if secs.get(p)]
    lead = secs[order[0]][0]["id"] if order else None
    front = [secs[p][0]["id"] for p in order[1:9]]
    sections = [{"slug": p, "stories": [x["id"] for x in secs[p][1:3]], "also": [x["id"] for x in secs[p][3:5]]}
                for p in order]
    return validate_selection({"lead": lead, "frontpage": front, "sections": sections, "opportunities": [],
            "lead_reason": "editor unavailable — ranking-script order"}, digest)


def validate_selection(sel: dict, digest: dict, memory: dict | None = None, mode: str = "off") -> dict:
    """Enforce the rules in code, whatever the model returned: known ids only,
    one lead, front <= 8, no front/section repeats, <= 35 full cards, rails and
    opportunities capped. Trims the lowest-scored picks first."""
    known = {s["id"]: sec["slug"] for sec in digest.get("sections", []) for s in sec.get("stories", [])}
    whens = {s["id"]: s["when"] for sec in digest.get("sections", []) for s in sec.get("stories", [])
             if s.get("when")}
    scores = sel.get("scores") or {}

    def comp(i):
        v = scores.get(i)
        # v10: Fit counts half (Scale + Novelty + Consequence + Fit/2), so a big
        # off-beat story can beat a small on-beat one (prompts/editor.md).
        if not isinstance(v, list):
            return 0
        n = [x if isinstance(x, (int, float)) else 0 for x in v[:4]] + [0, 0, 0, 0]
        return n[0] + n[1] + n[2] + n[3] / 2

    def ok(i):
        return isinstance(i, str) and i in known

    lead = sel.get("lead") if ok(sel.get("lead")) else None
    if not lead:
        pool = [i for i in known if known[i] != "opportunities"]
        lead = max(pool, key=comp) if pool else None
    front = [i for i in dict.fromkeys(sel.get("frontpage") or []) if ok(i) and i != lead][:MAX_FRONT]
    placed = {lead, *front}
    sections = []
    for s in sel.get("sections") or []:
        stories = [i for i in dict.fromkeys(s.get("stories") or []) if ok(i) and i not in placed]
        placed.update(stories)
        also = [i for i in dict.fromkeys(s.get("also") or []) if ok(i) and i not in placed][:MAX_ALSO]
        placed.update(also)
        if stories or also:
            sections.append({"slug": s.get("slug"), "stories": stories, "also": also})
    # v13 running stories: tags, then the one-card-a-day rule
    picks = [lead] + front + [i for s in sections for i in s["stories"]]
    reserve = [i for i in dict.fromkeys(sel.get("reserve") or []) if ok(i) and i not in placed]
    tags, tag_warn = sl.resolve_tags(sel.get("story"), memory, picks + reserve) if mode != "off" else ({}, [])
    tag_share = round(sum(i in tags for i in picks) / max(len(picks), 1), 2)
    running, held_log, seen_ids = [], [], {s["id"] for sec in digest.get("sections", []) for s in sec.get("stories", []) if s.get("seen")}
    if mode != "off":
        for w in tag_warn[:12]:
            print(f"  story tags: {w}")

        def stale(i):
            tg = (tags.get(i) or {}).get("tag")
            return (i in seen_ids and tg != "next") or (mode == "on" and tg == "same")
        if stale(lead):
            new = next((i for i in sel.get("lead_contenders") or [] if ok(i) and i != lead and not stale(i)
                        and i not in seen_ids), None)
            if new:
                held_log.append({"id": lead, "why": "already told; lead replaced"})
                lead = new
        gone = {i for i in front + [x for s in sections for x in s["stories"]] if stale(i)}
        held_log += [{"id": i, "why": "already told"} for i in sorted(gone)]
        front = [i for i in front if i not in gone and i != lead]
        for s in sections:
            s["stories"] = [i for i in s["stories"] if i not in gone and i != lead]
            s["also"] = [i for i in s["also"] if i not in seen_ids and i != lead]
        in_secs = sorted((i for s in sections for i in s["stories"]), key=comp, reverse=True)
        cards = [{"id": i, "place": pl, "lines": {tags[i]["id"]} if (tags.get(i) or {}).get("id") else set(),
                  "score": scores.get(i) or []}
                 for pl, ids in (("lead", [lead]), ("front", front), ("section", in_secs)) for i in ids]
        held = sl.hold_back(cards, sl.shown_map(memory), len((memory or {}).get("papers") or []),
                            rest=(2, tuning.get("rest_papers")), rest_novelty=tuning.get("rest_novelty"))
        if len(held) > sl.MAX_HELD:
            print(f"  WARNING: {len(held)} cards on running stories; holding only the {sl.MAX_HELD} weakest")
            held = {i: held[i] for i in sorted(held, key=comp)[:sl.MAX_HELD]}
        held_log += [{"id": i, "why": why, "story": tags[i]["id"]} for i, why in held.items()]
        if mode == "on" and held:
            front = [i for i in front if i not in held]
            for s in sections:
                s["stories"] = [i for i in s["stories"] if i not in held]
            for i in sorted(held, key=comp, reverse=True):       # one line per running story, best step first
                if tags[i]["id"] not in {tags[j]["id"] for j in running} and len(running) < sl.MAX_RUNNING:
                    running.append(i)
        if held:
            print(f"  running stories ({mode}): {len(held)} card(s) {'became lines' if mode == 'on' else 'would be held'}: "
                  + ", ".join(f"{i} ({why})" for i, why in held.items()))
    titles = {s["id"]: s.get("title", "") for sec in digest.get("sections", []) for s in sec.get("stories", [])}
    about_ai = {i for i in known if ed.AI_TOPIC_RX.search(titles[i] or "")}
    # v12 breadth: cap the AI/startup/deep-tech family. Lead and front stay; the
    # family's weakest SECTION cards go first.
    full = [lead] + front + [i for s in sections for i in s["stories"]]
    cap = max(4, round(TECH_SHARE * len(full)))
    tech = [i for i in full if known.get(i) in TECH_FAMILY]
    if len(tech) > cap:
        fixed = {lead, *front}
        movable = sorted((i for i in tech if i not in fixed), key=comp)
        cut = set(movable[:len(tech) - cap])
        for s in sections:
            s["stories"] = [i for i in s["stories"] if i not in cut]
        if cut:
            print(f"  breadth cap: {len(cut)} tech-family card(s) dropped ({len(tech)} > {cap})")
    # v13: the same by topic. Section cards go first, then front page, never the lead.
    full = [lead] + front + [i for s in sections for i in s["stories"]]
    cap = max(4, round(AI_TOPIC_SHARE * len(full)))
    ai = [i for i in full if i in about_ai]
    if len(ai) > cap:
        order = sorted((i for i in ai if i not in front and i != lead), key=comp) + sorted((i for i in ai if i in front), key=comp)
        cut = set(order[:len(ai) - cap])
        front = [i for i in front if i not in cut]
        for s in sections:
            s["stories"] = [i for i in s["stories"] if i not in cut]
        print(f"  AI topic cap: {len(cut)} card(s) dropped ({len(ai)} > {cap})")
    # reading budget: drop the lowest-scored section stories first.
    # v10: past SOFT_FULL_CARDS, a section card must score >= STRONG_COMP
    # (the editor went straight to 35 on the first trial, 9 Nov 2026).
    full = [lead] + front + [i for s in sections for i in s["stories"]]
    if len(full) > SOFT_FULL_CARDS:
        ranked = sorted((i for s in sections for i in s["stories"]), key=comp, reverse=True)
        room = SOFT_FULL_CARDS - 1 - len(front)
        weak = {i for i in ranked[max(room, 0):] if comp(i) < STRONG_COMP}
        for s in sections:
            s["stories"] = [i for i in s["stories"] if i not in weak]
        full = [lead] + front + [i for s in sections for i in s["stories"]]
    over = len(full) - MAX_FULL_CARDS
    if over > 0:
        cut = set(sorted((i for s in sections for i in s["stories"]), key=comp)[:over])
        for s in sections:
            s["stories"] = [i for i in s["stories"] if i not in cut]
    total_also = 0
    for s in sections:                      # keep the best-scored one-liners overall
        s["also"] = sorted(s["also"], key=comp, reverse=True)
    for s in sorted(sections, key=lambda x: -max([comp(i) for i in x["also"]] or [0])):
        keep = max(0, min(len(s["also"]), MAX_ALSO_TOTAL - total_also))
        s["also"] = s["also"][:keep]
        total_also += keep
    sections = [s for s in sections if s["stories"] or s["also"]]
    opps = [i for i in dict.fromkeys(sel.get("opportunities") or [])
            if ok(i) and known[i] == "opportunities"][:MAX_OPPS]
    longform = [i for i in (sel.get("longform") or []) if ok(i)][:2]
    out = sm.unique_selection({"date": digest.get("date"), "lead": lead, "frontpage": front, "sections": sections,
            "opportunities": opps, "longform": longform,
            "seen": {s["id"]: s["seen"] for sec in digest.get("sections", []) for s in sec.get("stories", [])
                     if s.get("seen")},
            "opp_when": {i: whens[i] for i in opps if i in whens},
            "lead_reason": sel.get("lead_reason", ""), "lead_contenders": sel.get("lead_contenders", []),
            "story": {i: tags[i] for i in picks + reserve if i in tags}, "tag_share": tag_share,
            "reserve": reserve, "running": running, "held_log": held_log, "storylines_mode": mode,
            "_scores": {i: comp(i) for i in known}, "_section_of": known, "_about_ai": sorted(about_ai),
            "_cands": {s["id"]: {k: s.get(k) for k in ("title", "teaser", "summary")}
                       for sec in digest.get("sections", []) for s in sec.get("stories", [])},
            "_busy": [k for k in ((memory or {}).get("stories") or {}) if sl.is_resting(memory, k, (2, tuning.get("rest_papers")))]}, digest)
    # Rajasthan floor: the best-scored local story, if the editor picked none
    if "rajasthan" not in {known[i] for i in placed_cards(out)}:
        local = [i for i in known if known[i] == "rajasthan" and comp(i) >= RAJ_BAR and i not in seen_ids
                 and (tags.get(i) or {}).get("tag") != "same" and i not in out["running"]]
        for i in sorted(local, key=comp, reverse=True):
            if add_card(out, i):
                print(f"  rajasthan floor: added {i} ({comp(i)})")
                break
    refill(out, MIN_FULL_CARDS)
    return out


def placed_cards(sel: dict) -> list:
    return [i for i in [sel.get("lead"), *sel["frontpage"], *(i for s in sel["sections"] for i in s["stories"])] if i]


def add_card(sel: dict, sid: str, fetch=None) -> bool:
    """Place one story as a card in its OWN section, unless the paper already tells it."""
    cands, now = sel.get("_cands") or {}, placed_cards(sel)
    fps = {i: sm.candidate_fp(cands[i]) for i in {sid, *now, *(sel.get("running") or [])} if i in cands}
    if sid in now or sid not in fps or any(sm.same_story(fps[sid], fps[j]) >= sm.MATCH
                                           for j in now + list(sel.get("running") or []) if j in fps):
        return False
    if fetch and not fetch(sid):
        return False
    for s in sel["sections"]:
        s["also"] = [i for i in s["also"] if i != sid]
    place_in_section(sel, sid)
    return True


def refill(sel: dict, target: int, fetch=None) -> None:
    """v13: top the paper up from the editor's reserve, thin sections first. Never a story
    on a running story that already has a card or is resting, never past the AI cap."""
    scores, section_of, tags = sel.get("_scores") or {}, sel.get("_section_of") or {}, sel.get("story") or {}
    left = list(sel.get("reserve") or [])
    while left and len(placed_cards(sel)) < target:
        now = placed_cards(sel)
        count = lambda slugs: sum(section_of.get(i) in slugs for i in now)          # noqa: E731
        thin = {s for slugs, n in FLOORS if count(slugs) < n for s in slugs}
        left.sort(key=lambda i: section_of.get(i) not in thin)                       # stable: best first within each
        sid = left.pop(0)
        sel["reserve"] = [i for i in sel["reserve"] if i != sid]
        bar = RAJ_BAR if section_of.get(sid) == "rajasthan" else 8
        story, tag = (tags.get(sid) or {}).get("id"), (tags.get(sid) or {}).get("tag")
        ai = sel.get("_about_ai") or set()
        if scores.get(sid, 0) < bar or tag == "same" or sid in (sel.get("seen") or {}) \
                or (story and (story in (sel.get("_busy") or ()) or story in {(tags.get(i) or {}).get("id") for i in now})) \
                or (sid in ai and sum(i in ai for i in now) + 1 > max(4, round(AI_TOPIC_SHARE * (len(now) + 1)))):
            continue
        if add_card(sel, sid, fetch):
            print(f"  refill from reserve: {sid}")


def readable(st: dict) -> bool:
    return (st or {}).get("text_source") == "full" or \
        ((st or {}).get("text_source") == "digest-extract" and len((st or {}).get("fulltext") or "") >= 400)


def place_in_section(sel: dict, sid: str, key: str = "stories", first: bool = False) -> None:
    """Put a story in its OWN section (creating the entry if needed)."""
    slug = (sel.get("_section_of") or {}).get(sid) or re.sub(r"-[0-9a-f]{10}$", "", sid)
    sec = next((s for s in sel["sections"] if s["slug"] == slug), None)
    if sec is None:
        sec = {"slug": slug, "stories": [], "also": []}
        sel["sections"].append(sec)
    sec[key] = [sid] + sec[key] if first else sec[key] + [sid]


def n_full(sel: dict) -> int:
    return (1 if sel.get("lead") else 0) + len(sel["frontpage"]) + sum(len(s["stories"]) for s in sel["sections"])


def replace_unreadable_cards(sel: dict, selected: dict, fs, max_fetches: int = 8) -> None:
    """A card with no readable text becomes a one-liner in its own section (front-page
    stories too: they used to vanish). v13: the gap is filled only from the editor's
    own `reserve`, never from unpicked leftovers, up to the number of cards lost and
    at least MIN_FULL_CARDS."""
    stories = selected.setdefault("stories", {})
    lost = [f for f in sel["frontpage"] if not readable(stories.get(f))]
    sel["frontpage"] = [f for f in sel["frontpage"] if f not in lost]
    for s in sel["sections"]:
        bad = [i for i in s["stories"] if not readable(stories.get(i))]
        s["stories"] = [i for i in s["stories"] if i not in bad]
        lost += bad
    for sid in lost:
        place_in_section(sel, sid, "also", first=True)
        print(f"  {sid} unreadable, demoted to a one-liner")
    if not sel.get("reserve") or not lost:
        return
    refs, fallbacks = fs.load_refs_for_date(sel["date"]), fs.load_digest_fallback()
    start, budget = time.time(), [max_fetches]

    def fetch(cand):
        if budget[0] <= 0:
            return False
        budget[0] -= 1
        st = fs.fetch_one(cand, refs, fallbacks, start)
        st["dupes"] = (sel.get("dupes") or {}).get(cand, refs.get(cand, {}).get("dupes", []))
        for sibling in st["dupes"]:
            if sibling not in stories:
                stories[sibling] = fs.fetch_one(sibling, refs, fallbacks, start)
        stories[cand] = st
        return readable(st)

    refill(sel, n_full(sel) + len(lost), fetch)


LEAD_MIN_CHARS = 1500


def strengthen_lead(sel: dict, selected: dict, fs) -> None:
    """v13: a lead with thin text gets another outlet's report of the same story added (as a
    `dupes` entry, so the writer and the fact check both read it). Never raises."""
    stories = selected.get("stories") or {}
    st = stories.get(sel["lead"])
    if not st or f"{sel['lead']}-alt" in stories or \
            (st.get("text_source") == "full" and len(st.get("fulltext") or "") >= LEAD_MIN_CHARS):
        return
    try:
        text, via = fs._via_sibling(st.get("headline", ""), st.get("url", ""))
        if not text:
            text, via, kind = fs._via_bing(st.get("headline", ""), st.get("url", ""))
            text = text if kind == "full" else ""
    except Exception as ex:                                      # noqa: BLE001
        print(f"  lead top-up skipped ({ex})")
        return
    if text:
        alt = f"{sel['lead']}-alt"
        stories[alt] = {"headline": st.get("headline", ""), "source": via, "fulltext": text, "text_source": "full"}
        st["dupes"] = [*st.get("dupes", []), alt]
        st["text_source"] = "full"
        print(f"  lead text was thin: added {via}'s report ({len(text)} chars)")


def promote_readable_lead(sel: dict, selected: dict) -> None:
    """Never lead with a story we could not actually read. If the lead's text
    fetch failed (paywall/bot-block), the best-ranked lead contender that DID
    come back in full takes the lead; the original moves to the front page.
    (Trial of 23 Sep 2026: the chosen lead yielded only its lede, and the
    lead card came out one thin bullet long.)"""
    st = selected.get("stories") or {}
    if readable(st.get(sel["lead"])):
        return
    for cand in sel.get("lead_contenders") or []:
        if cand != sel["lead"] and readable(st.get(cand)):
            old = sel["lead"]
            sel["frontpage"] = [old] + [i for i in sel["frontpage"] if i not in (old, cand)]
            for s in sel["sections"]:
                s["stories"] = [i for i in s["stories"] if i != cand]
            sel["lead"] = cand
            sel["lead_reason"] = (f"(promoted: original lead {old} could not be read in full) "
                                  + sel.get("lead_reason", ""))
            print(f"  lead swapped to {cand}: original lead's text was unavailable")
            return



# ---------------------------------------------------------------- v10 patterns (L2/L3)
FORCES = ("technology", "capital", "geopolitics", "regulation", "demographics", "climate", "discovery")
PATTERN_DAYS = 14


def recent_patterns(drafts_dir, date: str, days: int = PATTERN_DAYS) -> list:
    """Pattern memory, derived from the committed drafts (no extra state file, so
    no workflow change). Returns [{name, force, days: [dates], line}], newest first."""
    try:
        today = datetime.date.fromisoformat(date)
    except ValueError:
        return []
    out = []
    dirs = drafts_dir if isinstance(drafts_dir, (list, tuple)) else [drafts_dir]
    files = sorted((f for d in dirs for f in pathlib.Path(d).glob("20*.json")),
                   key=lambda f: f.stem, reverse=True)
    for f in files:
        try:
            d = datetime.date.fromisoformat(f.stem)
        except ValueError:
            continue
        if not (today - datetime.timedelta(days=days) <= d < today):
            continue
        try:
            pats = json.loads(f.read_text()).get("patterns") or []
        except Exception:                                        # noqa: BLE001
            continue
        for pt in pats:
            name = (pt or {}).get("name") if isinstance(pt, dict) else None
            if not name:
                continue
            hit = next((o for o in out if same_pattern(o["name"], name)), None)
            if hit:
                if f.stem not in hit["days"]:
                    hit["days"].append(f.stem)
            else:
                out.append({"name": name, "force": pt.get("force", ""), "days": [f.stem],
                            "line": pt.get("line", "")})
    return out


def patterns_input(recent: list) -> str:
    if not recent:
        return ""
    rows = [f"- {r['name']} [{r['force']}] (last {r['days'][0]}; already told: {r.get('line', '')})"
            for r in sorted(recent, key=lambda r: r["days"][0], reverse=True)[:20]]
    return ("RECENT PATTERNS (the reader has already been told these; include one today only "
            "with a real new development, as an update, name word for word):\n" + "\n".join(rows))

# ---------------------------------------------------------------- v11 threads (20 Nov 2026)
# A thread is a long-running storyline with a STABLE id, so a renamed pattern
# can't fake being new. The ledger is derived from committed drafts (no state
# file, no workflow change); old patterns without ids are clustered by name.
THREAD_DAYS = 60
MAX_THREAD_ROWS = 25


def mint_thread_id(name: str, date: str) -> str:
    words = re.findall(r"[a-z0-9]+", (name or "").lower())[:6]
    return ("t" + date.replace("-", "") + "-" + "-".join(words))[:64]


def _pat_thread_id(pt: dict):
    t = pt.get("thread")
    if isinstance(t, dict):
        t = t.get("id")
    return str(t).strip() if t else None


def thread_ledger(drafts_dir, date: str, days: int = THREAD_DAYS) -> list:
    """[{id, name, force, days: [dates asc], line, last}] from drafts strictly before `date`."""
    try:
        today = datetime.date.fromisoformat(date)
    except ValueError:
        return []
    dirs = drafts_dir if isinstance(drafts_dir, (list, tuple)) else [drafts_dir]
    by_date = {}
    for d in dirs:
        for f in pathlib.Path(d).glob("20*.json"):
            try:
                fd = datetime.date.fromisoformat(f.stem)
            except ValueError:
                continue
            if today - datetime.timedelta(days=days) <= fd < today:
                by_date.setdefault(f.stem, []).append(f)
    out, idx = [], {}

    def hit(th, day, line=None, name=None, force=None):
        if day not in th["days"]:
            th["days"].append(day)
        if line:
            th["line"], th["last"] = line, day
        if name:
            th["name"] = name
        if force:
            th["force"] = force

    for day in sorted(by_date):
        for f in by_date[day]:
            try:
                dr = json.loads(f.read_text())
            except Exception:                                    # noqa: BLE001
                continue
            for pt in dr.get("patterns") or []:
                if not isinstance(pt, dict) or not pt.get("name"):
                    continue
                tid = _pat_thread_id(pt)
                th = idx.get(tid) if tid else None
                if th is None and not tid:
                    th = next((o for o in out if any(same_pattern(n, pt["name"]) for n in o["names"])), None)
                if th is None:
                    th = {"id": tid or mint_thread_id(pt["name"], day), "name": pt["name"], "names": [],
                          "force": pt.get("force", ""), "days": [], "shown": [], "line": "", "last": day}
                    out.append(th)
                    idx[th["id"]] = th
                if pt["name"] not in th["names"]:
                    th["names"].append(pt["name"])
                hit(th, day, pt.get("line", ""), pt["name"], pt.get("force"))
                if day not in th["shown"]:
                    th["shown"].append(day)
            for tt in dr.get("threads_touched") or []:
                th = idx.get((tt or {}).get("thread")) if isinstance(tt, dict) else None
                if th:
                    hit(th, day)
    for th in out:
        th["days"].sort()
    return out


BACK_GAP_DAYS = 5   # quiet this many days or more, then seen again = "back"


def thread_status(days: list, date: str) -> dict:
    """Status as of `date`, counting `date` itself as a day seen. Four plain
    statuses (docs/UNDERCURRENTS.md), checked in this order:
      new     - first time ever
      back    - seen before, but quiet for BACK_GAP_DAYS+ days until now
      ongoing - seen in 3 or more of the last 4 weeks
      growing - anything else (seen recently, not yet 3 weeks)"""
    today = datetime.date.fromisoformat(date)
    seen = sorted({datetime.date.fromisoformat(d) for d in days} | {today})
    d14 = sum(1 for d in seen if (today - d).days < 14)
    weeks = len({d.isocalendar()[:2] for d in seen if (today - d).days < 28})
    prev = seen[-2] if len(seen) > 1 else None
    if prev is None:
        status = "new"
    elif (today - prev).days >= BACK_GAP_DAYS:
        status = "back"
    elif weeks >= 3:
        status = "ongoing"
    else:
        status = "growing"
    out = {"status": status, "days": len(seen), "days14": d14, "weeks": weeks,
           "first": seen[0].isoformat(), "span_days": (today - seen[0]).days}
    if prev:
        out["prev"] = prev.isoformat()
    return out


def threads_input(ledger: list, date: str) -> str:
    if not ledger:
        return ""
    today = datetime.date.fromisoformat(date)
    rows = []
    for th in sorted(ledger, key=lambda t: t["days"][-1], reverse=True)[:MAX_THREAD_ROWS]:
        n, last = len(th["days"]), th["days"][-1]
        quiet = (today - datetime.date.fromisoformat(last)).days >= BACK_GAP_DAYS
        rows.append(f"- {th['id']} | {th['name']} | seen on {n} day{'s' if n > 1 else ''} since "
                    f"{th['days'][0]}{' | QUIET since ' + last if quiet else ''}"
                    f"{' | RESTING: do not show today' if resting(th, date) else ''} | "
                    f"last said ({last}): {_clean_line(th.get('line', ''))}")
    return ("THREADS (trends the reader already knows; ids are stable):\n" + "\n".join(rows))


def annotate_threads(draft: dict, ledger: list, date: str) -> None:
    """Give every Big Picture item a stable thread id + status; on Sundays add
    the week's threads review (code only, no model call)."""
    idx = {t["id"]: t for t in ledger}
    for pt in draft.get("patterns") or []:
        tid = pt.pop("thread_id", None) or mint_thread_id(pt["name"], date)
        th = idx.get(tid)
        pt["thread"] = {"id": tid, **thread_status(th["days"] if th else [], date)}
        if th:
            pt["update"] = True
        pt.pop("streak", None)
    if datetime.date.fromisoformat(date).weekday() == 6:
        draft["week_threads"] = week_threads(ledger, draft, date)


_ID_IN_PROSE = re.compile(r"\s*\((?:[a-z][a-z-]*-[0-9a-f]{8,}(?:,\s*)?)+\)|\b[a-z][a-z-]*-[0-9a-f]{10}\b")


def _clean_line(t: str) -> str:
    """Older pattern lines sometimes carried story ids in prose; never show them."""
    return re.sub(r"\s{2,}", " ", _ID_IN_PROSE.sub("", t or "")).strip()


def week_threads(ledger: list, draft: dict, date: str) -> dict:
    today = datetime.date.fromisoformat(date)
    seen = {t["id"]: {"name": t["name"], "line": t.get("line", ""), "days": set(t["days"])} for t in ledger}
    for pt in draft.get("patterns") or []:
        tid = pt["thread"]["id"]
        row = seen.setdefault(tid, {"name": pt["name"], "line": "", "days": set()})
        row["days"].add(date)
        row["name"], row["line"] = pt["name"], pt.get("line", "")
    for tt in draft.get("threads_touched") or []:
        if tt.get("thread") in seen:
            seen[tt["thread"]]["days"].add(date)
    age = lambda d: (today - datetime.date.fromisoformat(d)).days
    active, faded = [], []
    for tid, r in seen.items():
        n7 = sum(1 for d in r["days"] if age(d) < 7)
        prev = sum(1 for d in r["days"] if 7 <= age(d) < 21)
        if n7:
            st = thread_status([d for d in r["days"] if d != date], date) if date in r["days"] \
                else thread_status(sorted(r["days"])[:-1], max(r["days"]))
            active.append({"name": r["name"], "status": st["status"], "days7": n7, "line": _clean_line(r["line"])})
        elif prev >= 3:
            faded.append({"name": r["name"], "last": max(r["days"])})
    active.sort(key=lambda r: (-r["days7"], r["name"]))
    return {"active": active[:8], "faded": faded[:5]}


# ---------------------------------------------------------------- writer
_NAV = re.compile(r"^(?:advertisement|read more|also read|subscribe|sign up|share this|"
                  r"follow us|related:?|recommended|image:|photo:|watch:|listen:)\b", re.I)


def clean_text(t: str) -> str:
    """Remove page furniture the extractor lets through (nav lines, repeated
    lines, 'Also read' links). Cleaning, NOT shortening: article sentences are
    never cut (see memory: no text caps)."""
    out, seen = [], set()
    for line in (t or "").splitlines():
        s = line.strip()
        if not s or s in seen or _NAV.match(s):
            continue
        if len(s) < 40 and not re.search(r"[.!?:”\"]$", s) and not re.search(r"\d", s):
            continue                                   # stray menu/caption fragment
        seen.add(s)
        out.append(s)
    return "\n".join(out)


def writer_input(sel: dict, selected: dict, recent: list | None = None,
                 threads: list | None = None) -> str:
    stories = selected.get("stories") or {}
    parts = [f"DATE: {sel['date']}", "Write every story below in the place given.",
             "Output JSON only."]
    if threads:
        parts.append(threads_input(threads, sel["date"]))
    elif recent:
        parts.append(patterns_input(recent))

    seen = sel.get("seen") or {}

    def block(role, sid, section=None, extra=""):
        s = stories.get(sid) or {}
        if sid in seen:
            extra += (f" | FOLLOW-UP of a story the reader already had ({seen[sid]}): "
                      "lead with what is NEW since then")
        tg = (sel.get("story") or {}).get(sid) or {}
        if tg.get("tag") == "next" and tg.get("what"):
            extra += f" | step in a running story ({tg.get('name', '')}); new today: {tg['what']}"
        if s.get("study_date"):
            extra += f" | STUDY PUBLISHED {s['study_date']}: not new, say so in the hook"
        head = (f"\n=== {role}{' | section: ' + section if section else ''} | id: {sid}\n"
                f"headline: {s.get('headline', '')}\nsource: {s.get('source', '')} | "
                f"published: {s.get('published', '')} | text_source: {s.get('text_source', 'none')}{extra}")
        return head + "\n" + clean_text(sm.source_text(sid, stories, sel.get("dupes")))

    parts.append(block("LEAD", sel["lead"]))
    for i in sel["frontpage"]:
        parts.append(block("FRONT", i))
    for sec in sel["sections"]:
        for i in sec["stories"]:
            parts.append(block("CARD", i, sec["slug"]))
        for i in sec["also"]:
            parts.append(block("ALSO (one line only)", i, sec["slug"]))
    for i in sel.get("running") or []:
        parts.append(block("RUNNING (one line only)", i))
    for i in sel["opportunities"]:
        when = (sel.get("opp_when") or {}).get(i)
        # the listing site's structured date is authoritative; page text often omits it
        parts.append(block("OPPORTUNITY", i, extra=f" | date (from the listing, reliable): {when}" if when else ""))
    for i in sel["longform"]:
        parts.append(block("LONGFORM (write as a card in section 'longform', add why it is worth 20 minutes)", i))
    return "\n".join(parts)


_AI_RX = ed.AI_TOPIC_RX   # v13: shared with the topic cap and the monthly check
MAX_PATTERNS, MAX_AI_PATTERNS, MAX_UPDATES, MAX_TAKEAWAYS = 3, 1, 2, 3   # v12.1: takeaways back, 0-3, only important ones
THREAD_COOLDOWN_DAYS = tuning.get("undercurrents_rest")   # v13 (was 2): a thread shown as an item rests this many days before it can return


def _headline_key(h: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", (h or "").replace("==", "").lower())


def drop_repeat_takeaways(draft: dict, date: str, days: int = 3) -> list:
    """v12.1: a takeaway on a story the paper already gave a takeaway in the last
    `days` papers is dropped (COP31 got one on 23, 24 and 25 Nov 2026)."""
    try:
        today = datetime.date.fromisoformat(date)
    except (TypeError, ValueError):
        return []
    old = []
    for back in range(1, days + 1):
        f = ROOT / "drafts" / f"{(today - datetime.timedelta(days=back)).isoformat()}.json"
        try:
            dr = json.loads(f.read_text())
        except Exception:                                        # noqa: BLE001
            continue
        cards = {c.get("id"): c for c in sm.cards(dr)}
        for tk in dr.get("takeaways") or []:
            c = cards.get((tk or {}).get("id"))
            if c:
                old.append((c.get("id"), sm.card_fp(c)))
    if not old:
        return []
    today_cards = {c.get("id"): c for c in sm.cards(draft)}
    keep, dropped = [], []
    for tk in draft.get("takeaways") or []:
        c = today_cards.get(tk.get("id"))
        fp = sm.card_fp(c) if c else None
        if c and any(tk["id"] == oid or sm.same_story(fp, ofp) >= sm.MATCH for oid, ofp in old):
            dropped.append(tk["id"])
        else:
            keep.append(tk)
    if keep:
        draft["takeaways"] = keep
    else:
        draft.pop("takeaways", None)
    return dropped


# ---------------------------------------------------------------- v12.1 Sunday recap
RECAP_STORIES = {"week": 5, "month": 7}
RECAP_QUIZ = {"week": 3, "month": 5}


def recap_kind(date: str):
    """'month' on the last Sunday of a month, 'week' on other Sundays, else None."""
    d = datetime.date.fromisoformat(date)
    if d.weekday() != 6:
        return None
    return "month" if (d + datetime.timedelta(days=7)).month != d.month else "week"


def recap_input(date: str, kind: str, today_draft: dict | None = None):
    """Compact text of the period's papers (drafts, so it includes today's)."""
    d = datetime.date.fromisoformat(date)
    if kind == "month":
        days = [d.replace(day=i) for i in range(1, d.day + 1)]
    else:
        days = [d - datetime.timedelta(days=i) for i in range(6, -1, -1)]
    parts = [f"PERIOD: {kind.upper()} ending {date} ({days[0].isoformat()} to {date})"]
    ids, weekly = set(), []
    for day in days:
        ds = day.isoformat()
        if ds == date and today_draft is not None:
            dr = today_draft
        else:
            try:
                dr = json.loads((ROOT / "drafts" / f"{ds}.json").read_text())
            except Exception:                                    # noqa: BLE001
                continue
        cards = list(sm.cards(dr))
        if kind == "month":            # a month is long: lead and front page carry it
            cards = cards[:1 + len(dr.get("frontpage") or [])]
        rows = []
        for c in cards:
            ids.add(c.get("id"))
            rows.append(f"{c.get('id')} | {str(c.get('headline', '')).replace('==', '')} | "
                        f"{c.get('where', '')} | {str(c.get('hook', '') or c.get('summary', '')).replace('==', '')}")
        pats = [f"- {p.get('name')}: {p.get('line', '')}" + (f" | watch: {p['watch']}" if p.get("watch") else "")
                for p in dr.get("patterns") or [] if isinstance(p, dict)]
        parts.append(f"\n=== {ds} ({day.strftime('%A')})\n" + "\n".join(rows) +
                     ("\nUndercurrents:\n" + "\n".join(pats) if pats else ""))
        if kind == "month" and isinstance(dr.get("recap"), dict) and dr["recap"].get("kind") == "week":
            weekly.append(f"Week to {ds}: {dr['recap'].get('headline', '')}\n" + "\n".join(
                f"- {x.get('title')}: {x.get('line')}" for x in dr["recap"].get("stories") or []))
    if weekly:
        parts.append("\n=== EARLIER WEEKLY RECAPS THIS MONTH\n" + "\n\n".join(weekly))
    return "\n".join(parts), ids


def validate_recap(raw: dict, kind: str, known_ids: set) -> dict | None:
    if not isinstance(raw, dict) or not str(raw.get("headline") or "").strip():
        return None
    txt = lambda x: str(x or "").strip()
    out = {"kind": kind, "headline": txt(raw["headline"])}
    stories = []
    for st in raw.get("stories") or []:
        if isinstance(st, dict) and txt(st.get("title")) and txt(st.get("line")):
            row = {k: txt(st.get(k)) for k in ("title", "where", "line", "so_what") if txt(st.get(k))}
            row["ids"] = [i for i in dict.fromkeys(st.get("ids") or []) if i in known_ids][:4]
            stories.append(row)
    out["stories"] = stories[:RECAP_STORIES[kind]]
    if not out["stories"]:
        return None
    for key, fields, cap in (("numbers", ("figure", "line"), 5), ("trends", ("name", "line"), 5),
                             ("quiz", ("q", "a"), RECAP_QUIZ[kind]), ("ahead", ("when", "what"), 4)):
        rows = [{f: txt(x.get(f)) for f in fields} for x in raw.get(key) or []
                if isinstance(x, dict) and all(txt(x.get(f)) for f in fields)]
        if key == "trends" and kind == "week":
            rows = []
        if rows:
            out[key] = rows[:cap]
    return out


def add_recap(draft: dict, date: str, model: str) -> None:
    """v12.1: on Sundays, one small extra call writes 'The Week' (or 'The Month' on the
    last Sunday). Optional: if it fails, the paper publishes without it."""
    kind = recap_kind(date)
    if not kind:
        return
    try:
        text, ids = recap_input(date, kind, draft)
        raw = call_claude("recap", (PROMPTS / "recap.md").read_text(), text, model, "low", date=date)
        rc = validate_recap(raw, kind, ids)
        if rc:
            draft["recap"] = rc
            print(f"  recap ({kind}): {len(rc['stories'])} storylines, {len(rc.get('quiz', []))} quiz questions")
        else:
            print("  recap: model output unusable, skipped")
    except Exception as ex:                                      # noqa: BLE001
        print(f"  recap skipped ({ex}); the paper publishes without it")


def resting(th: dict, date: str) -> bool:
    """True when the thread was SHOWN as an Undercurrent in the last THREAD_COOLDOWN_DAYS."""
    try:
        today = datetime.date.fromisoformat(date)
    except (TypeError, ValueError):
        return False
    return any(0 < (today - datetime.date.fromisoformat(d)).days <= THREAD_COOLDOWN_DAYS
               for d in th.get("shown", []))


def drop_duplicate_cards(draft: dict) -> list:
    """Two cards on the same event in one paper (e.g. a front-page story written
    again in its section): keep the first, drop the later one."""
    import difflib
    seen, dropped = [], []

    def keep(c):
        k = _headline_key(c.get("headline"))
        if not k:
            return True
        if any(c.get("id") == i or difflib.SequenceMatcher(None, k, o).ratio() >= 0.6 for i, o in seen):
            dropped.append(c.get("headline", ""))
            return False
        seen.append((c.get("id"), k))
        return True
    keep(draft["lead"])
    draft["frontpage"] = [c for c in draft["frontpage"] if keep(c)]
    for s in draft["sections"]:
        s["stories"] = [c for c in s["stories"] if keep(c)]
    return dropped


def validate_draft(draft: dict, sel: dict, ledger: list | None = None) -> dict:
    allowed = {sel["lead"], *sel["frontpage"], *sel["opportunities"], *sel["longform"]}
    for s in sel["sections"]:
        allowed.update(s["stories"]); allowed.update(s["also"])
    running, tags = list(sel.get("running") or []), sel.get("story") or {}
    for card in sm.cards(draft):
        if card.get("id") in sel.get("followups", []):
            card["followup"] = True
    draft["date"] = sel["date"]
    draft.pop("brief", None)
    if not isinstance(draft.get("lead"), dict) or draft["lead"].get("id") not in allowed:
        raise ValueError("draft has no valid lead")
    draft["frontpage"] = [x for x in draft.get("frontpage") or [] if x.get("id") in allowed]
    secs = []
    for s in draft.get("sections") or []:
        s["stories"] = [x for x in s.get("stories") or [] if x.get("id") in allowed]
        s["also"] = [x for x in s.get("also") or [] if x.get("id") in allowed and x.get("line")]
        if s["stories"] or s["also"]:
            secs.append(s)
    draft["sections"] = secs
    draft["opportunities"] = [x for x in draft.get("opportunities") or [] if x.get("id") in allowed]
    # v10: L2/L3 layer. Keep only known ids and the fixed force list; a funding
    # round written into `money` must not also appear as a card or one-liner.
    money = [m for m in draft.get("money") or [] if isinstance(m, dict) and m.get("id") in allowed
             and m.get("company") and m.get("amount")]
    money_ids = {m["id"] for m in money}
    used = {c.get("id") for c in sm.cards(draft)}
    money = [m for m in money if m["id"] not in used]
    money_ids = {m["id"] for m in money}
    for s in draft["sections"]:
        s["also"] = [x for x in s["also"] if x.get("id") not in money_ids]
    draft["sections"] = [s for s in draft["sections"] if s["stories"] or s["also"]]
    draft["money"] = money
    # v10.1: cards carry information only. Learning (patterns, takeaways) sits
    # at the top; a longform card keeps one "why read" signal line.
    for s in draft["sections"]:
        for card in s["stories"]:
            card["_longform"] = s.get("slug") == "longform"
    for card in sm.cards(draft):
        for k in ("headline", "hook"):
            if isinstance(card.get(k), str):
                card[k] = card[k].replace("==", "")
        if isinstance(card.get("points"), list):
            card["points"] = [str(x).replace("==", "") for x in card["points"]]
        card.pop("editors_read", None)
        card.pop("evidence_of", None)
        card.pop("force", None)
        if not card.pop("_longform", False):
            card.pop("signal", None)
    dropped = drop_duplicate_cards(draft)
    draft["sections"] = [s for s in draft["sections"] if s["stories"] or s["also"]]
    if dropped:
        print(f"  dropped {len(dropped)} duplicate card(s): {dropped}")
    pats, n_ai, n_upd = [], 0, 0
    for pt in draft.get("patterns") or []:
        if not isinstance(pt, dict) or not pt.get("name") or not pt.get("line"):
            continue
        ev = [i for i in dict.fromkeys(pt.get("evidence") or []) if i in allowed | set(running)]
        if not ev:
            continue
        tid = None
        if ledger is not None:
            # v11: a stable thread id decides "continuing"; an unknown id is new, and
            # a "new" item whose name matches a known thread is attached to it
            tid = _pat_thread_id(pt)
            if tid not in {t["id"] for t in ledger}:
                tid = next((t["id"] for t in ledger
                            if any(same_pattern(n, pt["name"]) for n in t["names"])), None)
            if not tid and len(ev) < 2:
                print(f"  dropped new Big Picture item with one story: {pt['name']}")
                continue
            th = next((t for t in ledger if t["id"] == tid), None) if tid else None
            if th and resting(th, draft.get("date") or sel["date"]):
                # still counted (threads_touched), just not shown again so soon
                print(f"  thread resting (shown in the last {THREAD_COOLDOWN_DAYS} days): {pt['name']}")
                draft.setdefault("threads_touched", []).append({"thread": tid, "evidence": ev})
                continue
            pt["update"] = bool(tid)
        is_ai = bool(_AI_RX.search(pt["name"]))
        upd = bool(pt.get("update"))
        if (is_ai and n_ai >= MAX_AI_PATTERNS) or (upd and n_upd >= MAX_UPDATES):
            print(f"  dropped pattern over cap: {pt['name']}")
            continue
        n_ai += is_ai
        n_upd += upd
        row = {"name": str(pt["name"]).strip(), "line": str(pt["line"]).strip(), "evidence": ev}
        if pt.get("force") in FORCES:
            row["force"] = pt["force"]
        for k in ("why", "watch", "connects"):
            if str(pt.get(k) or "").strip():
                row[k] = str(pt[k]).strip()
        if upd:
            row["update"] = True
        if tid:
            row["thread_id"] = tid
        pats.append(row)
    draft["patterns"] = pats[:MAX_PATTERNS]
    # Tags are derived, never guessed: a card is tagged only when a pattern
    # lists it as evidence (first, i.e. strongest, pattern wins).
    in_pattern = set()
    for card in sm.cards(draft):
        pt = next((x for x in draft["patterns"] if card.get("id") in x["evidence"]), None)
        if pt:
            card["evidence_of"] = pt["name"]
            if pt.get("force"):
                card["force"] = pt["force"]
            in_pattern.add(card.get("id"))
    for pt in draft["patterns"]:
        in_pattern.update(pt["evidence"])
    tks = []
    for tk in draft.get("takeaways") or []:
        if isinstance(tk, dict) and tk.get("id") in allowed and tk.get("id") not in in_pattern \
                and tk.get("id") not in (sel.get("seen") or {}) \
                and tk.get("id") not in {sel["lead"], *sel["frontpage"]} \
                and str(tk.get("line") or "").strip() and tk["id"] not in {x["id"] for x in tks}:
            row = {"id": tk["id"], "line": str(tk["line"]).strip()}
            if str(tk.get("context") or "").strip():
                row["context"] = str(tk["context"]).strip()
            tks.append(row)
    draft["takeaways"] = tks[:MAX_TAKEAWAYS]
    if not draft["takeaways"]:
        draft.pop("takeaways")
    # v13: "Still running" lines, unless Undercurrents already tells that step today
    lines = {x.get("id"): str(x.get("line") or "").strip() for x in draft.get("running") or [] if isinstance(x, dict)}
    draft["running"] = [{"id": i, "line": lines[i], "story": (tags.get(i) or {}).get("name", "")}
                        for i in running if lines.get(i) and i not in in_pattern]
    if not draft["running"]:
        draft.pop("running")
    for card in sm.cards(draft):
        tg = tags.get(card.get("id")) or {}
        if tg.get("id"):
            card["storyline"] = {"id": tg["id"], "name": tg["name"]}
            if tg["tag"] == "next" and not str(card.get("badge") or "").strip():
                card["badge"] = "Update"
    # v11: stories that add to a known thread without a Big Picture item (feeds
    # the thread's day count, not shown on the page)
    known = {t["id"] for t in ledger or []}
    featured = {p.get("thread_id") for p in draft["patterns"]}
    touched = []
    for tt in draft.get("threads_touched") or []:
        if isinstance(tt, dict) and tt.get("thread") in known and tt["thread"] not in featured:
            ev = [i for i in dict.fromkeys(tt.get("evidence") or []) if i in allowed]
            if ev and tt["thread"] not in {x["thread"] for x in touched}:
                touched.append({"thread": tt["thread"], "evidence": ev})
    if touched:
        draft["threads_touched"] = touched
    else:
        draft.pop("threads_touched", None)
    return draft


def annotate_streaks(draft: dict, recent: list) -> None:
    """'Seen on N of the last 14 days' (today included) for each pattern."""
    for pt in draft.get("patterns") or []:
        hit = next((r for r in recent if same_pattern(r["name"], pt["name"])), None)
        pt["streak"] = 1 + (len(hit["days"]) if hit else 0)


def no_paper(date: str, stage: str, ex: Exception) -> None:
    """v9: no backup paper. Log, raise an alert issue, exit non-zero (the
    workflow then skips publishing and opens its own failure issue)."""
    print(f"  !! {stage} failed ({ex}) — NO paper for {date} (no backup editions since v9)")
    if LIMIT_RE.search(str(ex)):
        title = "No paper today: Claude usage limit reached"
        hint = ("\n\nThe subscription's limit is shared with your own Claude use (chat, Code, "
                "Duet). Run the newsroom by hand after the reset time above.")
    else:
        title, hint = f"No paper today: the {stage} failed", ""
    alert(title, f"{date}: {ex}{hint}\n\nNothing was published. To publish later today, run Actions -> "
          "\"Newsroom — select & write\" -> Run workflow (date blank).")
    usage_check(date)
    sys.exit(2)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["trial", "live"], default=os.environ.get("NEWSROOM_MODE", "trial"))
    ap.add_argument("--date", default=None)
    ap.add_argument("--editor-model", default=os.environ.get("EDITOR_MODEL") or "claude-opus-5-5")
    # v9 bake-off (5 Oct, same inputs): Sonnet 5.5 beat Sonnet 5 (24 vs 20 cards,
    # valid JSON first time); medium beat low on reasoning and grounding at
    # ~2.7x the output tokens. Opus 5.5 low stays editor: Sonnet 5.5 medium put
    # a near-duplicate of the lead on the front page and missed stronger picks.
    ap.add_argument("--writer-model", default=os.environ.get("WRITER_MODEL") or "claude-sonnet-5-5")
    ap.add_argument("--editor-effort", default=os.environ.get("EDITOR_EFFORT") or "low")
    ap.add_argument("--writer-effort", default=os.environ.get("WRITER_EFFORT") or "medium")
    ap.add_argument("--stop-after", choices=["editor", "fetch", "writer"], default="writer")
    a = ap.parse_args()

    digest = json.loads(DIGEST_LEAN.read_text())
    date = a.date or ist_today()
    if digest.get("date") != date:
        print(f"note: digest is dated {digest.get('date')}, paper date {date}")
    digest["date"] = date
    base = ROOT / ("trial" if a.mode == "trial" else "")
    sel_dir = base / "selections"
    sel_dir.mkdir(parents=True, exist_ok=True)

    print(f"[newsroom] {date} mode={a.mode} editor={a.editor_model}/{a.editor_effort} "
          f"writer={a.writer_model}/{a.writer_effort}")

    # v13 story memory: STORYLINES = off | shadow | on | auto (shadow until two papers are well tagged)
    mode = sl.mode(os.environ.get("STORYLINES", ""), date, sel_dir)
    memory = None
    if mode != "off":
        try:
            memory = sl.load_memory(date, os.environ.get("EDITIONS_DIR") or None, base / "drafts", sel_dir,
                                    ROOT / "feeds" / "storylines_seed.json")
        except Exception as ex:                                  # noqa: BLE001  (never costs the paper)
            print(f"  story memory failed, going on without it ({ex})")
            mode = "off"
    print(f"  story memory: {mode}" + (f", {len(memory['cards'])} cards, {len(memory['stories'])} running stories" if memory else ""))

    # v13 reading signals from the private mailbox. Say nothing about them: this log is public.
    import reader_signals
    reader = reader_signals.hint(os.environ.get("INBOX_DIR") or ROOT / ".inbox",
                                 os.environ.get("EDITIONS_DIR") or ROOT / "existing_editions" / "editions", date)

    # 1 — page-one meeting
    try:
        raw = call_with_retry("editor", (PROMPTS / "editor.md").read_text(), editor_input(digest, memory, reader),
                              a.editor_model, a.editor_effort, date=date)
    except Exception as ex:                                      # noqa: BLE001
        no_paper(date, "editor", ex)
    sel = validate_selection(raw, digest, memory, mode)
    (sel_dir / f"{date}.json").write_text(json.dumps(
        {k: v for k, v in sel.items() if not k.startswith("_")}, indent=2, ensure_ascii=False))
    (sel_dir / f"{date}.scores.json").write_text(json.dumps(raw.get("scores") or {}, ensure_ascii=False))
    n_full = 1 + len(sel["frontpage"]) + sum(len(s["stories"]) for s in sel["sections"])
    print(f"  editor picked lead + {len(sel['frontpage'])} front, {n_full} full cards, "
          f"{sum(len(s['also']) for s in sel['sections'])} one-liners, {len(sel['opportunities'])} opps")
    print(f"  lead: {sel['lead']} — {sel.get('lead_reason', '')}")
    if a.stop_after == "editor":
        return

    # 2 — full text for the picks (same recovery chain as select.yml)
    import fetch_selected as fs
    fs.SELECTIONS_DIR = sel_dir
    fs.SELECTED_DIR = base / "feeds" / "selected" if a.mode == "trial" else fs.SELECTED_DIR
    sys.argv = ["fetch_selected.py", date]
    fs.main()
    selected = json.loads((fs.SELECTED_DIR / f"{date}.json").read_text())
    for _ in range(2):                       # v13: a swapped-in lead gets the same help
        strengthen_lead(sel, selected, fs)
        promote_readable_lead(sel, selected)
    replace_unreadable_cards(sel, selected, fs)
    (fs.SELECTED_DIR / f"{date}.json").write_text(json.dumps(selected, indent=2, ensure_ascii=False))
    (sel_dir / f"{date}.json").write_text(json.dumps(
        {k: v for k, v in sel.items() if not k.startswith("_")}, indent=2, ensure_ascii=False))
    if a.stop_after == "fetch":
        return

    # 3 — writing
    drafts = base / "drafts"
    drafts.mkdir(parents=True, exist_ok=True)
    # pattern memory: this mode's drafts, the live ones, and the v10 trial's (carried over at go-live)
    ledger = thread_ledger(list(dict.fromkeys([drafts, ROOT / "drafts", ROOT / "trial" / "drafts"])), date)
    print(f"  thread memory: {len(ledger)} threads over {THREAD_DAYS} days")
    try:
        draft = call_with_retry("writer", (PROMPTS / "writer.md").read_text(),
                                writer_input(sel, selected, threads=ledger), a.writer_model, a.writer_effort, date=date)
        draft = validate_draft(draft, sel, ledger)
        gone = drop_repeat_takeaways(draft, date)
        if gone:
            print(f"  dropped {len(gone)} takeaway(s) already given in the last 3 papers: {gone}")
        annotate_threads(draft, ledger, date)
    except Exception as ex:                                      # noqa: BLE001
        no_paper(date, "writer", ex)
    add_recap(draft, date, a.writer_model)
    (drafts / f"{date}.json").write_text(json.dumps(draft, indent=2, ensure_ascii=False))
    usage_check(date)
    print(f"  wrote {(drafts / f'{date}.json').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
