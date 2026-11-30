# Monthly review: how it works

Two parts. The first is free and automatic; the second uses Claude and is done by hand.

| Part | When | Who | Claude usage |
|---|---|---|---|
| 1. Scorecard | 1st of each month, ~09:00 IST (GitHub may run it a few hours late) | `monthly.yml` runs `scripts/monthly_check.py`, commits `reports/monthly/<YYYY-MM>.md`, opens an issue (GitHub emails you) | none |
| 2. Deep review | within 1-2 days, when you have spare weekly usage | you open Claude Code in this folder and say **"run the monthly review for YYYY-MM"** | one long session (roughly what a feedback round like 30 Nov 2026 uses) |

Run the scorecard yourself any time: `python3 scripts/monthly_check.py 2026-11`
(or Actions -> "Monthly self-check" -> Run workflow).

## What the scorecard checks (targets live in `TARGETS` in the script)
1. **Papers:** days with no paper.
2. **Mix:** cards per paper (24-30); AI + startups + deep tech share (cap a third); India (>= 4/day),
   world (>= 3), science (>= 1), sport + culture (>= 1), Rajasthan; top outlets (none above 12%).
3. **Repeats:** the same story within 7 days reaching you without an "update" mark (target 0);
   follow-ups per paper.
4. **Undercurrents:** items per paper (2-5), share about AI/chips, the force mix, the longest run of one
   trend on consecutive days (target 1, since a shown trend rests 2 days); takeaways (0-3).
5. **Sources:** feeds that were silent on most days (broken or blocked), feeds that never make the shortlist.
6. **Usage:** tokens a day for the paper's own calls; failed calls.
7. **Your feedback:** votes received.

## The deep review (for Claude: follow these steps)
Goal: find what made the paper worse for Aman this month and fix it, the way the 30 Nov 2026 round did.
1. Read the month's `reports/monthly/<YYYY-MM>.md`, `CLAUDE.md`, `docs/V12_PLAN.md` (or the latest plan),
   `TASTE.md` and any open GitHub issues (feedback batches, health alerts).
2. For every ⚠️, find the cause in data, not guesses: the drafts (`drafts/`), the editor's selections and
   scores (`selections/`), the digest logs, and the published editions. Name the mechanism (prompt rule,
   code cap, feed, filter) that produced it.
3. Read three papers from the month end to end as Aman would (one early, one middle, one late): note
   anything confusing, repeated, missing context, or off-balance. Look beyond the targets.
4. Check the feeds the scorecard flags as silent: test the url; fix it or replace it, and record it in
   `sources.yaml`.
5. Write a short report for Aman: the 3-5 biggest problems with evidence, the fixes, and at most three new
   ideas. Big or hard-to-undo changes wait for his OK; small ones are made on a branch, tested
   (`python3 -m pytest -q tests`), and listed.
6. Update `HANDBOOK.md`, `CLAUDE.md` and the plan file, and tick the month off in the table below.

## Log
| Month | Scorecard flags | Deep review done | Notes |
|---|---|---|---|
| 2026-11 | 9 (baseline before v12) | 30 Nov 2026 (the v12 round) | tech 43%, India 2/day, 6 repeats, 83% AI Undercurrents |
