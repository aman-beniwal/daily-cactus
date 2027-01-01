# The Daily Cactus 🌵 — operational guide (v13, Jan 2027)

A self-updating personal morning newspaper for one reader (Aman, Jaipur).
GitHub Actions fetch and rank the news; two plain Claude calls on the owner's
subscription (editor, writer) pick and write it; code checks and publishes it
to GitHub Pages. No laptop, no agent loop.

> Humans: start with `HANDBOOK.md` (setup, operations, security, status).
> Editorial evidence: `EDITORIAL_STANDARDS.md`. Undercurrents rules: `docs/UNDERCURRENTS.md`.
> Plans: `docs/V9_PLAN.md`, `docs/V10_PLAN.md`, `docs/V11_THREADS_PLAN.md`, `docs/V12_PLAN.md`, `docs/V13_PLAN.md`.
> History (routine era, v1-v7): `docs/archive/` — not how the system runs now.
> The GitHub repo is the source of truth. The Mac folder is a git clone of it:
> `git pull` before working, push from it when done. Never copy files in by hand.

## Pipeline
```
fetch.yml (cron 02:47, backups 05:17/06:47 IST + Mac launchd trigger 06:00/08:30; first wins,
  `gate` job + newsroom guard make later starts no-ops; HANDBOOK 16)
  fetch_feeds.py -> build_digest.py (+ editorial.py, storymatch.py: dedup, repeats,
  section fit, PR flags, opportunity filters) -> feeds/digest_lean.json + refs/<date>.json
  fetch_markets.py -> feeds/markets.json · fetch_opportunities.py -> feeds/opportunities.json (unused since v12)
        |
newsroom.yml -> scripts/newsroom.py
  EDITOR  prompts/editor.md   (one call: scores + picks; storymatch rejects duplicate picks)
  fetch_selected.py           (full text + recovery chain for blocked outlets)
  WRITER  prompts/writer.md   (one call: cards as hook/points + Undercurrents patterns/threads JSON)
  usage limit -> wait for reset, retry until 10:30 IST; still failing -> NO paper + alert issue
        |
publish.yml -> assemble_edition.py (guardrails, duplicate guard, grounding check,
  url/image/source injection) -> gh-pages editions/<date>.json -> renderer (site/)
```

## Rules that must hold
1. **No backup papers.** A day the models can't run gets no paper and an alert
   issue, never a no-AI substitute (owner's decision, 5 Oct 2026).
2. **Editions are immutable once published.** Deploys only add files
   (`keep_files: true`). Removing or replacing a paper is a manual, owner-approved act.
3. **Models never emit urls/images** — injected from the refs snapshot, so links
   can't be fabricated. Card facts must come from the card's own article
   (grounding check in code).
4. **Renderer changes must render both** the legacy edition `2026-06-18`
   (takeaway/why fields) and a recent one. Multi-column/flex packing; no JS masonry.
5. **Never cap article text** to save tokens; **fix extraction** for hard sources
   (Reuters/Bloomberg) instead of dropping them.
6. **Subscription only**, never an API key. Prompts live in `prompts/` and are live
   on the next run.
7. `assemble_edition.py` never silently deletes a correct story; guards WARN and log
   unless a rule above says otherwise (duplicates are dropped, logged).
8. Changing `.github/workflows/` raises the GUARD alarm issue by design.
9. **Don't touch the page animation** (`site/intro/`: paper-cactus intro, living sun,
   logo replay, back-to-top skater, sparrows; Nov 2026, `RENDERER_NOTES.md`) unless asked.
10. CI installs use `pip install --prefer-binary` (a brand-new source-only release
   broke Tests on 29 Nov 2026). A failed install step: just re-run it.

## Settings (repo variables)
`NEWSROOM_MODE` (live|trial) · `EDITOR_MODEL` / `WRITER_MODEL` · `EDITOR_EFFORT` /
`WRITER_EFFORT` · `TOKEN_SET_ON` · `STORYLINES` (auto|off|shadow|on). Defaults live in `scripts/newsroom.py`.

## Feedback loop
Page 👍/👎 -> "send to GitHub" -> a "feedback batch" issue -> weekly `taste.yml`
-> `feeds/votes.jsonl` ledger (90-day window) -> auto lines in `TASTE.md` -> editor input.

## Editorial intent
Signal over noise; numbers-first; why it matters > what happened; India lens only
where real; no hype; thin days stay thin (never pad, never a past-dated event,
never a repeat of the last 7 days, never the same story twice in one paper).
**v10 (Nov 2026, `docs/V10_PLAN.md`):** wide, not narrow: Fit counts half
(composite S+N+C+Fit/2), 4-5 citizen picks a day regardless of beat, 24-30 cards
(35 max). Funding rounds are L1 data points: no interest bonus, flagged
`routine funding round`, rolled up in "Where the money went". Every paper shows
three layers: L1 facts (hook/points), L2 pattern (`evidence_of`, "What's changing"
block) and L3 force (`force`); pattern memory comes from the last 14 days of `drafts/`.
**v11 threads:** Undercurrents statuses (New / Back again / Growing / Ongoing) come from
60 days of `drafts/` AND `trial/drafts/` (`thread_ledger` in `newsroom.py`). Keep
`trial/` until at least 20 Jan 2027, or thread history changes.
**v12 (30 Nov 2026, `docs/V12_PLAN.md`):** breadth first. AI/startups/deep tech capped at a third of
cards (code), new Rajasthan & Jaipur and Sport sections, no Opportunities section.
Same url = always a repeat; unpublished drafts count for repeats; follow-ups labelled `SEEN`. An
Undercurrents thread rests 2 days after it is shown. Cards carry `where`; money rows carry `hq`.
**v12.1 (same day):** "Other takeaways" kept but strict: 0-3, each with a `context` line, none on `SEEN`
stories, none repeated within 3 papers (`drop_repeat_takeaways`). Sundays get "The Week" (last Sunday:
"The Month") from one optional extra call (`add_recap`, `prompts/recap.md`); it must never block the
paper. Monthly scorecard: `scripts/monthly_check.py` via `monthly.yml` on the 1st (no model calls);
deep review by hand per `docs/MONTHLY_REVIEW.md`. HANDBOOK section 15.
**v13 (1 Jan 2027, `docs/V13_PLAN.md`, HANDBOOK section 17):** story memory (`storylines.py`, variable `STORYLINES`):
one card a day per running story, the rest as "Still running" lines; only same-link cards are ever deleted; AI/chips by
topic at most 25% of cards (code); empty places filled only from the editor's `reserve`. Sources repair themselves
(`fetch_feeds.py`, rescue job, `source_doctor.py`); "Source health" and "Paper health" issues open and close themselves.
Reader data (saves, votes, days read, reading time) lives in a PRIVATE mailbox repo: never print, commit or name it here.
**v13.1 Podcast button:** `scripts/listen_pages.py` (run by `assemble_edition.py` at publish, no model call) makes a plain
`listen/<date>.html` per paper; the button copies that link and opens NotebookLM (now Gemini Notebook). NotebookLM cannot
read the normal page, because that one is drawn by JavaScript. The pages are rebuilt on every publish; they are not editions.
