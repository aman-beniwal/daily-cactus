# The Daily Cactus — Handbook (v12, updated 30 Nov 2026)

The one document to open cold. Evidence and editorial reasoning live in
`EDITORIAL_STANDARDS.md`; the routines' short rules live in `CLAUDE.md`.
The GitHub repo `aman-beniwal/daily-cactus` is the source of truth. Since 30 Nov
2026 the Mac folder (`~/Claude/daily-cactus -claudecode`) is a git clone of it:
`git pull` before working, push from it when done.

---

## 1. How the paper is made

```mermaid
flowchart LR
  A["Fetch · 02:47 IST<br/>104 feeds"] --> B["Rank (code, free)<br/>dedup · repeats · PR flags · section fit<br/>→ ~150 candidates"]
  B --> C["EDITOR · Opus<br/>scores every candidate, picks lead/front/sections"]
  C --> D["Full-text fetch (code)<br/>+ recovery for blocked outlets"]
  D --> E["WRITER · Sonnet<br/>first-principles cards"]
  E --> F["Guardrails + publish (code)"]
```

- Only two steps use a model (editor, writer), each as ONE request on your
  Claude subscription — no agent loop, no laptop. Everything else is free code
  on GitHub Actions.
- ~60k tokens in / ~16k out per paper (first real run, 23 Sep).
- **LIVE since 25 Sep 2026** (`NEWSROOM_MODE=live`): the newsroom publishes the
  real paper every morning. The old laptop routines are retired (no `claude/*`
  branches since; checked 30 Nov 2026).

## 2. One-time setup (you)

1. **GitHub 2FA** — github.com → Settings → Password and authentication →
   enable two-factor authentication. This is the protection that matters most:
   the token can only be stolen by someone who controls your GitHub account.
2. **Secret scanning** — repo → Settings → Advanced Security (or "Code security")
   → make sure **Secret scanning** and **Push protection** are on. They block a
   key from ever being committed by mistake.
3. **Create the token** — in Terminal on your Mac, signed in to YOUR Claude account:
   ```bash
   claude setup-token
   ```
   Approve in the browser; the token prints once. Copy it. Paste it nowhere
   except step 4 (not in chat, not in a file).
4. **Store it** — repo → Settings → Secrets and variables → Actions →
   *New repository secret*: name `CLAUDE_CODE_OAUTH_TOKEN`, value = the token.
5. **Record the date** — same page, *Variables* tab → *New repository variable*:
   `TOKEN_SET_ON` = today's date (`2026-09-24`). Drives the expiry reminder.
6. **First test (optional, instead of waiting for tonight)** — Actions tab →
   "Newsroom — select & write (v8)" → *Run workflow* (leave inputs blank).
   Then open `https://aman-beniwal.github.io/daily-cactus/?trial=<today>`.

## 3. Daily operation

| When (IST) | What | Where to look |
|---|---|---|
| ~02:47, backups 05:17 + 06:47, Mac trigger 06:00 + 08:30 (first to start wins; section 16) | Fetch + rank | Actions → "Fetch RSS Feeds" |
| right after | Newsroom writes and publishes the paper | Actions → "Newsroom"; the site |
| 11:13 (GitHub often starts it hours late) | Watchdog: is today's paper there? | Issues (you get an email) |

Everything that goes wrong opens a GitHub **Issue** labelled `health`, and
GitHub emails you. Issues are the dashboard.

**Testing a change without publishing:** set Variables → `NEWSROOM_MODE` =
`trial`; the paper then goes to `…/daily-cactus/?trial=<date>` only. Set it back
to `live` after. Token numbers per day: `feeds/newsroom_log.jsonl`.

**Switch accounts:** run step 3 on the other account, replace the secret,
update `TOKEN_SET_ON`.

## 4. Security & the token

**What the token can do:** make model requests on your Claude plan. Nothing
else — no chats, history, memory, projects, connectors, files, email, GitHub.
Gbrain is safe: it runs at `127.0.0.1:3131`, an address that only exists
inside your Mac. **Worst case if leaked:** someone uses your allowance, under
your account. **Where it lives:** only in GitHub's encrypted secrets — hidden
in logs, never in a file, not available to outsiders even though the repo is
public.

**Why the repo is public:** GitHub Pages is free only for public repos (private
+ Pages needs GitHub Pro, ~$4/month). Public code ≠ public secrets. Nothing
secret has ever been committed (full-history scan, 24 Sep 2026).

**Alarms (all arrive as Issues → email):**
| Alarm | Fires when |
|---|---|
| GUARD: workflow files changed | any commit touches `.github/workflows/` — the way a secret gets stolen. If it wasn't you (or Claude with you), act now |
| ALERT: token rejected | the Claude call fails with an auth error (revoked/expired/wrong) |
| ALERT: usage spiked | a day's newsroom tokens > 2x the recent median (and > 90k) |
| Token expires in ~30 days | weekly check against `TOKEN_SET_ON` (token lasts 1 year) |
| Usage guard (no issue) | a runaway input is refused before it is sent (editor > ~40k tokens, writer > ~65k) |

**Only your own runs are visible to GitHub.** For the account as a whole,
glance at claude.ai → Settings → Usage once a week: if usage is much higher
than your own use + one paper a day, treat it as a leak.

**Rotate the token (5 minutes):**
1. claude.ai → Settings → revoke the old Claude Code token (if you can't find
   it, creating a new one and replacing the secret still cuts off the old
   pipeline use; revoking stops any other use).
2. `claude setup-token` → copy the new one.
3. Replace secret `CLAUDE_CODE_OAUTH_TOKEN`; update `TOKEN_SET_ON`.
4. If the GUARD alarm fired: also change your GitHub password and check
   Settings → Sessions for devices you don't recognise.

## 4b. How cards are guaranteed readable (v8.3)
1. Direct fetch → 2. reader proxy → 3. same story from an allow-listed outlet via
Google News → 4. same story via **Bing News** (full text, else a summary of
several outlets' opening lines) → 5. still unreadable: the card is swapped for
the best-scored readable story in its section, else shown as a one-liner. The
lead must always be readable. Photos: the article's own preview image when the
feed has none.

## 4c. Opportunities (RETIRED from the paper 30 Nov 2026, v12; kept for history)
Up to 6, each with a real date >= 2 days away. Priority: (1) AI builder meetups,
hackathons, demo days in Jaipur / Delhi-NCR or online; (2) fellowships in tech
policy, AI governance, climate, public policy; (3) founder / VC / startup
events; (4) climate & sustainability community events in Jaipur; (5) top-MBA
admissions events; (6) NGO volunteering that uses data/strategy skills.
Filtered out: student college fests, grant calls for organisations, local
events abroad, anything already past. Sources: Unstop, Luma (Delhi/Mumbai/
Bengaluru), Devpost, plus 3 Google News searches (festivals, fellowships, AI).

## 5. Settings you can change (repo Variables — no code)

| Variable | Default | Use |
|---|---|---|
| `NEWSROOM_MODE` | `live` (set 24 Sep) | `trial` to test changes without publishing |
| `EDITOR_MODEL` | `claude-opus-5-5` | `claude-sonnet-5` to save allowance |
| `WRITER_MODEL` | `claude-sonnet-5` | |
| `EDITOR_EFFORT` / `WRITER_EFFORT` | `low` | `medium` for more reasoning (more tokens) |
| `TOKEN_SET_ON` | — | date the token was created |

## 6. Where things live

| Path | What |
|---|---|
| `sources.yaml` | the 104 feeds, per section; every cut documented inline |
| `scripts/build_digest.py`, `scripts/editorial.py` | ranking, repeats, PR/format/section-fit flags, opportunity scoring |
| `prompts/editor.md`, `prompts/writer.md` | the two model instructions (edit here — they're live) |
| `scripts/newsroom.py` | the editor → fetch → writer run, fallbacks, usage guard |
| `scripts/fetch_selected.py` | full text + recovery for blocked outlets |
| `scripts/assemble_edition.py` | guardrails + edition JSON (never rewrites a published date) |
| `site/` | the page (`?date=`, `?trial=`); `site/intro/` = the opening animation |
| `trial/` | trial papers; its drafts feed thread memory, keep until at least 20 Jan 2027 |
| `.github/workflows/` | fetch · newsroom · publish · watchdog · guard · tests · taste · audit · prune_branches |
| `feeds/newsroom_log.jsonl` | tokens per stage per day |

## 7. Standing decisions (don't relitigate)

- **Subscription only**, never an API key.
- **Never cap article text** to save tokens (tried; summaries got worse).
- **Fix extraction for hard sources**, don't drop them (Reuters/Bloomberg).
- **Published editions are immutable**; deploys only add files. Verify on a
  recent and the oldest (2026-06-18) edition before any renderer change.
- **24 full stories max**, breadth via at most ~10 self-contained one-liners (2 per
  section); cards are crisp but complete (Pareto: the reader never needs to open
  the article; soft 90-130 words).
- **Writing standard:** first-principles clarity — fact → mechanism →
  consequence, a yardstick from the text for every number, jargon glossed once.
- **Selection:** code measures prominence; the editor scores Scale · Novelty ·
  Consequence · Fit; lead by head-to-head; code enforces the rules.
- **Sources:** ~3-5x each section's shortlist; no paywalled headline-only feeds.
- **Gemini free tier: no** (inputs used for training + human review; adds a
  failure point; saves little).

## 8. Status (24 Sep 2026; history — current state is in sections 10-12)

**Done and live:** repeat filter restored; ranking v7 (section fit, PR flags,
event-date opportunities, learned source weights); text recovery for blocked
outlets; writing guardrails; watchdog; new sections (Economy & Markets, World &
Geopolitics, Work & Careers, Startups & Venture); 89 vetted feeds; v8 newsroom
in trial; first-principles writing; security hardening (validated inputs,
pinned CLI + deploy action); misuse alarms. 0 of 60 published editions changed.

**Your to-do (done by 25 Sep):** section 2 steps 1-6; compare trial vs live; switch.
Optional: remove your name/Jaipur/career targets from the public prompts;
delete the old expired `GITHUB_TOKEN.local.md` in the local Mac folder.

**Verified 23 Sep 2026 (23:50 IST):** token added; first real trial run
succeeded on the subscription — editor (Opus) ~24k in / ~7k out in 56 s,
writer (Sonnet) ~36k in / ~10k out in 92 s, 21 stories published to
`?trial=2026-09-23`. (The first attempt failed because the pasted token had a
line break from terminal wrapping; the workflow now strips it, and the
fallbacks — wire edition + token alert — worked as designed.)
**Still to verify:** the first overnight run (fetch with 89 feeds → newsroom),
24 Sep ~03:00 IST.

**Known limits:** Reuters paywalled exclusives often stay headline-only (the
paper never leads with them); GitHub's scheduler can start jobs up to ~2 h late.


## 9. v9 changes (5 Oct 2026) — audit + plan in `docs/V9_PLAN.md`

- **No backup papers.** Usage limit hit -> the newsroom waits for the reset and
  retries until 10:30 IST; still failing -> no paper, an ALERT issue. The 27 Sep
  backup paper was removed from the site (draft kept in `drafts_rejected/`).
- **Models:** writer `claude-sonnet-5-5` at medium (bake-off on 5 Oct inputs beat
  Sonnet 5; medium uses ~2.7x the writer's output tokens), editor stays
  `claude-opus-5-5` low. CLI pinned 2.1.289.
- **Same story once:** `scripts/storymatch.py` (names + numbers + product names)
  merges same-story candidates, rejects duplicate editor picks, drops duplicate
  cards after writing, and drops 7-day repeats. Replay of 25 Sep-5 Oct: 14
  same-day duplicate pairs and 10 repeats -> 0.
- **Grounding check** (warn-only for now): numbers/names not in a card's own
  article are logged to `feeds/quality/<date>.json`. `scripts/quality_report.py
  <from>..<to>` prints the daily scorecard.
- **Markets** fixed (wrong previous close); "as of" time and "closed" shown.
- **Opportunities:** college events and in-person outside Jaipur/Delhi-NCR
  filtered; new sources Opportunity Desk (fellowships), Meetup Jaipur, Chicago
  Booth (full-time MBA, max 2); one date format; `kind` tags.
- **Page:** lead Signal/Editor's Read single column (the wrapping bug), long
  underline markers fixed, phone layout (one-line menu and markets, no desktop
  toast, key sentence visible), clean outlet names, logo images skipped,
  unsent-votes nudge.
- **Votes:** the weekly fold now reads "feedback batch" issues and keeps a 90-day
  ledger (`feeds/votes.jsonl`). Keep pressing "send to GitHub".
- **Watchdog** at 11:13 IST; tests run on every push; routine-era docs and
  `select.yml` moved to `docs/archive/`.
- **Not done yet:** grounding check is warn-only (enforce after a week of logs);
  `followup` cards are flagged but not specially shown; a few opportunity sources
  failed (10times 403, ProFellow, iVolunteer).

## 10. v10 is live (20 Nov 2026) — plan + history in `docs/V10_PLAN.md`
- **What changed for the reader:** a wider paper (Science & Mind, India national affairs, fewer
  funding cards; rounds go to "Where the money went"). Cards are **information only** (no yellow
  highlight, no Signal, no Editor's Read). All **learning sits at the top**: "What's changing"
  (numbered patterns: what is changing, why it matters, what to watch, its stories) and
  "Other takeaways". A card in a pattern shows a small line after its bullets: `² pattern name ↑`.
  Card footer is an icon bar (Source · ChatGPT · Claude · Copy · 👍 👎).
- **Repeats:** pattern memory (last 14 days, from `drafts/` and `trial/drafts/`) is used to avoid
  repeating: an old pattern returns only with a real new development, marked "Update". Code caps
  updates and AI patterns at 2 each and drops a story written twice in one paper.
- **Card links to patterns are derived** from each pattern's evidence list (code), never guessed.
- The side-by-side trial workflow was removed. Old trial papers stay readable at
  `…/daily-cactus/v10/?trial=YYYY-MM-DD`. Today's (20 Nov) live paper was replaced by the v10 one.
- **Watch for a week:** the writer renaming an old pattern to dodge the "update" rule; vague
  catch-all patterns (one slipped through on 20 Nov: "Courts and states press on platform content control").
- **20 Nov 2026, later (renderer only, commit d12a9bb):** the top section is now titled
  **"The Big Picture"** (subline "What today's news adds up to"); "Other takeaways" kept. The
  markets strip no longer shows an "as of …" time. The section menu underlines the section on
  screen. On phones the menu wraps onto several lines (no sideways scroll) and still hides on
  scroll-down / returns on scroll-up. Open question: a masthead tagline (Aman to choose), and an
  own three-layer design with cross-day "threads" (proposed, not built).

## 11. v11 threads + tagline (20 Nov 2026) — plan in `docs/V11_THREADS_PLAN.md`
- **Three layers (our own, not the reel's):** news cards → **The Big Picture** (what today
  adds up to; a new item needs ≥2 stories; optional "Connects to → Field: …" line) → **threads**
  (storylines with a stable id). Each Big Picture item shows a chip: New / Returning /
  Building (≥3 days in 14) / Established (seen in ≥3 of the last 4 weeks).
- **Memory:** derived from `drafts/` + `trial/drafts/` (60 days); no state file, no workflow
  change. The writer sees THREADS (id, name, status, last line) and must reuse an id rather than
  rename; code also attaches a "new" item whose name matches a known thread. Stories that add to
  a thread without an item go in `threads_touched` (counted, not shown).
- **Sundays:** "The week's threads" (active this week + gone quiet), built by code, no model call.
- **Masthead tagline:** "The headlines are just the prickles." Part of the nameplate: American
  Typewriter (brand chrome font) in riso green, starting just right of the "C" of Cactus (62%), just under its
  baseline (one line on desktop, two short lines on phones). CSS: `.wordmark-wrap` / `.tagline`.
- **The Big Picture is its own section** (20 Nov 2026): a real section heading in brand green
  (like the menu bar), first in the paper and first in the menu; a plain "Front Page" heading
  (no colour, brand rule) then marks where the news starts. Papers without a Big Picture
  (before 9 Nov) keep the old menu. Menu jumps land the heading just below the sticky menu.
  The tagline is recorded in `BRAND_KIT.html` (Logo section).
- Watch the first week: do chips look right; does the writer use `thread` ids instead of renaming.

## 12. Masthead + "Undercurrents" (23 Nov 2026, renderer only)
- **"The Big Picture" is now "Undercurrents"** (heading + menu), subline *"The bigger trends and
  patterns behind the news."* (`UC_SUB` in app.js). Anchor id stays `sec-bigpicture`.
- **Dateline removed** (day/date/edition/Jaipur). The edition dropdown now reads
  "23 November 2026 · Monday · Edition 161" (no headline); "Edition:" label kept on phones.
- **Markets bar never scrolls sideways**: quotes wrap onto extra lines on every screen.
- **Masthead:** cactus moved to the RIGHT of the wordmark and ~40% bigger. Desktop: wordmark exactly
  centred (invisible left spacer, `.masthead-lockup::before`). Phones: wordmark + cactus centred as
  a group. Tagline right-aligned to end under the "s" of Cactus on phones (<700px) and tablets
  (700-1199px); desktop keeps the 62% tagline. Sun: bigger on desktop, sized per breakpoint so it
  never touches "The". Tested 320/360/390/430/768/1024/1440px.
- **Undercurrents rules live in one place: `docs/UNDERCURRENTS.md`** (23 Nov 2026). Statuses are now
  New / Back again (quiet 5+ days, then seen again; the line opens "4th time in 3 weeks (last seen …)")
  / Growing / Ongoing, set by `thread_status` in `newsroom.py`. Writer rules rewritten as six numbered
  rules in `prompts/writer.md`. Old papers' building/established/returning map to Growing/Ongoing/"Seen before".
- **Installs use `pip install --prefer-binary`** (30 Nov 2026) in `tests.yml`, `fetch.yml`, `newsroom.yml`.
  On 29 Nov, Tests failed because lxml 6.2.1 was on PyPI as source only for a few seconds and the runner
  tried to build it. Prefer-binary takes the newest version that has a ready-built package instead.
  If a run ever fails at the install step anyway, just re-run it.

## 13. Housekeeping (30 Nov 2026)
- Mac folder is now a git clone (old July copy kept beside it as
  `daily-cactus (old July copy - backup)` until Aman deletes it).
- Old routine-era README moved to `docs/archive/README_v4_routine_era.md`; new short README.
- Removed `scripts/recover_editions.py` (July one-off, done) and a stray
  `scripts/.github/` copy of an old workflow (GitHub never ran it).
- Reviewed and deliberately NOT simplified: the pipeline, alarms and scripts (each
  piece fixes a real past failure). Later options: delete `trial/` after 20 Jan 2027;
  delete branch `v10-editor-patterns` (already merged).

## 14. v12: a wider paper (30 Nov 2026) — plan + evidence in `docs/V12_PLAN.md`
Owner feedback after 10 days of Undercurrents: too narrow, repeats, "Other takeaways" unclear,
opportunities not useful. What changed:
- **Breadth.** AI + startups + deep tech filled ~40% of cards (9-30 Nov). Section caps cut (AI 10->6,
  Startups 9->6, Deep Tech and India Deep Tech 6->4), India 6->8, World 5->7, and code caps that family
  at a third of the full cards (`TECH_SHARE` in `newsroom.py`). New sections **Rajasthan & Jaipur** and
  **Sport**; more India feeds (ThePrint, NDTV, IE Explained, The Hindu education); Indian film/art and
  events-in-the-news queries in Other Interests. The editor has floors (4 India, 3 world, 1-2 science,
  1 sport or culture) when candidates allow.
- **Repeats, three holes closed:** (1) the same article url is always a repeat, never a "follow-up"
  (the rabi piece ran 29 and 30 Nov); (2) the final repeat check also reads earlier drafts not yet on
  gh-pages (25 Nov repeated five 24 Nov stories when both were assembled in one run); (3) follow-ups now
  reach the editor labelled `SEEN date: headline` (the label was never set) and the writer is told to lead
  with what is new. The editor also sees the last 3 days' front pages and must not run a saga on autopilot.
- **Undercurrents:** a thread shown as an item rests 2 days (`THREAD_COOLDOWN_DAYS`; the US chip-export
  thread ran on 9 of 11 days). Chips, data centres and Nvidia count toward the 2-item AI cap. Writer must
  name countries and actors and gloss jargon.
- **"Other takeaways" retired** (lines lacked context, repeated across days, least grounded part).
  *Restored in v12.1 (same day) at the owner's request: 0-3, each with a context line. See section 15.*
- **Opportunities & Events left the paper** (owner's call). `fetch_opportunities.py` still runs in
  `fetch.yml` (unused) so it can seed a separate product; remove it from the workflow when that is decided.
- **Cards:** every lead/front card shows its section tag and a place chip (`where`, written by the writer);
  headlines must name the country. "Where the money went" shows where each company is based (`hq`).
- **Ask ChatGPT / Claude / Copy** now send only the headline, link and summary; the reader types the question.
- **Feedback button** no longer uses a label that does not exist, always copies the votes to the clipboard,
  opens in the same tab on phones, and votes now carry a short headline that the weekly fold turns into
  "recently liked / disliked" lines in TASTE.md.
- **Intro skater** keeps one size (1.35x logo) from entry to landing.
- **Feeds:** Indian Express India (failed on 26 of 30 days on GitHub: bot page) now comes via Google News.

## 15. v12.1: takeaways with context, Sunday recap, monthly self-check (30 Nov 2026)
Owner's second round of feedback on v12. What changed:
- **Rounded figures are not updates.** Editor prompt: "8.6% then nearly 9%" is the same fact.
- **"Other takeaways" are back, stricter:** 0-3 a day (zero is normal), only big stories outside
  Undercurrents, never on a `SEEN` follow-up. Each has a `context` line (<=25 words: what, where, who)
  shown in bold, then "So what:". Code caps them (`MAX_TAKEAWAYS = 3`) and `drop_repeat_takeaways()`
  drops one on a story that already had a takeaway in the last 3 papers.
- **"The Week" / "The Month" (Sunday recap).** On Sundays one extra small call (`add_recap()`, Sonnet, low
  effort, `prompts/recap.md`) writes a short recap shown first in the paper: headline, 5 storylines (7 for
  the month) with place and "so what", numbers to remember, trends (month only), a "Test yourself" quiz
  (tap to reveal) and what is coming up. The last Sunday of the month is the monthly one (built from the
  month's lead + front page and the earlier weekly recaps). Optional: if it fails, the paper publishes
  without it. About 15-18k input tokens per Sunday. First weekly: 6 Dec 2026; first monthly: 27 Dec 2026.
- **Monthly self-check.** `scripts/monthly_check.py` (plain code, no Claude usage) writes a scorecard to
  `reports/monthly/<YYYY-MM>.md`. `.github/workflows/monthly.yml` runs it on the 1st at 09:00 IST, commits
  the report and opens an issue (GitHub emails the owner). The deep review is done by hand when the owner
  has spare usage: say "run the monthly review for YYYY-MM" (guide: `docs/MONTHLY_REVIEW.md`).
- **Back-to-top skater:** carries a visible "back to top" label; the ride climbs, rolls off the right edge,
  then comes back after the next scroll (checked on desktop and phone width).
- **Tests:** `tests/test_v12.py` (recap, takeaway repeats, monthly check).

## 16. Backup start times (1 Dec 2026, v12.2)

**Why:** on 1 Dec GitHub never started the 02:47 fetch (nor any other scheduled
job that day; no GitHub incident). Lags of 5-9 h had become normal. The paper was
started by hand at 12:16 IST.

**What runs now:** "Fetch RSS Feeds" can be started four ways: 02:47, 05:17 and
06:47 IST (GitHub schedule) and 06:00 + 08:30 IST by the Mac trigger below.
The first start makes the paper.
Every later start is a no-op:
- fetch's `gate` job skips when `drafts/<today>.json` is on main, today's edition
  is on gh-pages, or a newsroom run is still going. `force: true` overrides it.
- the newsroom skips automatic starts when today's draft/edition exists
  ("Today's paper already made?" step). Runs started by hand always run.

**Mac trigger (live since 1 Dec 2026):** launchd agent
`~/Library/LaunchAgents/com.dailycactus.kick.plist` runs
`~/Library/Scripts/daily-cactus-kick.sh` (`gh workflow run fetch.yml`, using the
Mac's existing `gh` login; no new token). If the Mac is asleep at 06:00, macOS runs
it on wake. Log: `~/Library/Logs/daily-cactus-kick.log`. Only a backup: the paper
still never needs the laptop. Remove: `launchctl bootout gui/$(id -u)/com.dailycactus.kick`
and delete the two files.

**Optional, not set up: outside alarm clock (cron-job.org)** for mornings the Mac
stays shut. One job, daily 06:00 Asia/Kolkata,
`POST https://api.github.com/repos/aman-beniwal/daily-cactus/actions/workflows/fetch.yml/dispatches`,
body `{"ref":"main"}`, headers `Accept: application/vnd.github+json`,
`Authorization: Bearer <token>`, `X-GitHub-Api-Version: 2022-11-28`.
Token: fine-grained GitHub token, this repo only, permission **Actions: read and
write**, nothing else; expires after a year at most, so renew it then
(a failing job emails you from cron-job.org). A successful call returns 204.

**Check, 17 Dec 2026:** the Mac trigger made every morning paper 2-17 Dec. GitHub's
own schedule now starts 4-15 h late: its first start each day landed between 07:18
and 20:58 IST (10 Dec-17 Dec). So with the Mac off, a paper still appears, but
usually in the afternoon. For a laptop-free morning paper, set up the cron-job.org
job above. 14-16 Dec had no automatic paper because the subscription's **weekly**
limit was used up (shared with your own Claude use); those three were made by hand
in Claude Duet. Fixed the same day: the weekly-limit message is now recognised,
the token-spike alarm ignores 0-token failed runs and Duet runs, and the watchdog
no longer checks tomorrow's paper after midnight.


## 17. v13: fewer repeats, sources that repair themselves, a paper that learns (1 Jan 2027)

Plan and evidence: `docs/V13_PLAN.md`. Tests: `tests/test_v13.py`; page: `tests/browser/inbox.test.js` (by hand).

- **Repeats.** Only a card with the *same link* is deleted now; look-alikes are kept and logged. The editor gets
  **story memory** (`scripts/storylines.py`): every card of the last 14 papers, grouped into running stories, and
  tags each pick `new` / `next` / `same`. Code allows one card a day per running story, rests a story after cards in
  2 of 3 papers, and prints the rest as "Still running" lines. Switch: repo variable `STORYLINES` = `auto` (default:
  only logs until two papers are tagged well, then turns itself on) | `off` | `shadow` | `on`.
- **Mix.** Stories about AI or chips, in any section: a quarter of cards at most. Gaps are filled from the editor's own
  `reserve`, thin sections first. The editor sees the whole Rajasthan list. Undercurrents: 3 items, 1 on AI, 3-day rest.
- **Facts.** A thin lead gets a second outlet's report. Studies over 120 days old say so (Crossref date).
- **Sources.** Retry, then Bing, then yesterday's unprinted headlines. If Google refuses a machine or 15% of feeds fail,
  the `rescue` job refetches them on a fresh one. Log: `feeds/source_health.jsonl`. Saturdays: `source-doctor.yml`
  looks for lasting routes (`feeds/source_overrides.json`). Test it: run "Fetch RSS Feeds" with `test_refusal`.
- **Alarms.** Two issues that open, edit and close themselves: "Source health" and "Paper health"
  (`scripts/self_check.py`, numbers in `feeds/checks.jsonl`). One email per problem.
- **Save button** (`site/inbox.js`): opens Obsidian with the story as a new file in the Inbox of the `KMS Library` vault, on the
  phone and on the Mac. No mailbox or token; the library sorts it into a topic the next day at 13:10.
- **Private mailbox** (`site/inbox.js`, optional): days read and missed, votes, reading time. Connect a device at
  `?connect` with a private repo's name and a token that reaches only that repo. Without it everything, reading time included, waits on the device. Votes are never deleted from a device; "done" only hides them.
  For the pipeline: secrets `INBOX_TOKEN` and `INBOX_REPO`. **Never print, commit or name anything from it: this repo is public.**
- **Learning.** `scripts/reader_signals.py` gives the editor a private tie-breaker hint after 14 opened papers
  (votes count from 3). `scripts/tuning.py` may change one of four settings a month inside fixed limits and undoes it
  if it did not help (`docs/TUNING_LOG.md`). The AI share never moves by itself.
- **Different from the plan:** look-alike alarms use the same-link rule only; suggestions of new outlets and the plan's
  per-feed `alt:` address were not built (the doctor's routes cover the second).
- **Undo:** `STORYLINES=off`; empty `source_overrides.json`; delete `feeds/tuning.json`; delete the mailbox token.
