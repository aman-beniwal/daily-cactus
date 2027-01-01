# V13 plan: fewer repeats, sources that repair themselves, a paper that learns

1 January 2027. **Built the same day** (all phases except 6.4, which is off by decision). How it runs now: HANDBOOK section 17. Differences from this plan are listed there.
Sections 1-3 and 7 are for Aman. The rest is for the agent that builds it.

## 1. What changes for the reader

| You asked for | What you will see | Phase |
|---|---|---|
| Correct the footer line | "104 sources read · picked and written by AI, checked by code" | 0 |
| Likes that reach the paper | The send button works for any number of votes; later they send themselves | 0, 5 |
| Less of the same news | One card a day per running story. Other steps in it become one line in a "Still running" strip. A "Read this before" tap tells the paper when it slipped | 1, 2, 3, 5 |
| Failed sources fixed without you | The system retries, changes machine, or uses another route before the paper is made. You hear from it only when coverage really suffers | 4 |
| Days opened and missed | "January so far: 18 read on the day · 2 later · 3 missed", with links to the missed papers | 5 |
| Save to my notes | A **Save** button beside ChatGPT and Claude | 5 |
| The paper notices what I read | Reading time per card nudges the mix, inside fixed limits | 5, 6 |
| A system that improves itself | A daily self-check, small automatic adjustments, and a monthly proposal you approve | 6 |

```mermaid
flowchart LR
  A[Fetch sources] -->|some refused| R[Repair: retry, fresh machine, Bing, yesterday's leftovers]
  A --> B[Shortlist]
  R --> B
  M[(Story memory: 14 days of printed cards)] --> C
  B --> C[AI editor picks and tags each story]
  C --> D[Code rules: one card per running story, AI limit, floors]
  D --> E[AI writer]
  E --> F[Publish]
  F --> G[Daily self-check]
  F --> P[Page: save, votes, days read]
  P --> Q[(Your private mailbox)]
  Q -.private hints.-> C
  G -.small adjustments.-> D
  F --> M
```

**Why these phases.** Numbers are from December 2026 (30 papers, 789 cards) unless a row says otherwise.

| Problem | December | Target |
|---|---|---|
| Cards on eight running stories | 7.0 a paper, up to 11 | 4 or fewer |
| Papers with two or more cards on one running story | 26 of 30 | 0 (two cards only on a huge day) |
| Same news printed again on another day | at least 23 | 3 or fewer |
| Real news deleted as a "repeat" after it was written | 14 of 29 deletions | 0 |
| Look-alikes dropped before the editor sees them | about 18 a day. Reading 107 of them, about 1 in 9 was real news, mostly small | 0 dropped unseen |
| One-liners written but never printed | 59 of 262 | 0 |
| AI and chip stories | 31% of cards, from 12% of headlines | 25% |
| India cards | 2.3 a day (floor is 4) | 4 |
| Papers with a Rajasthan story | 14 of 30 | 22 or more |
| Sources lost on 1 January | 29 of 104, all 25 Google searches among them | 5 or fewer after repair |
| Votes received from two sends on 1 January | 0 of 37 | all |

## 2. Decisions for Aman

The builder uses the default if you say nothing.

| # | Decision | Default | Why |
|---|---|---|---|
| 1 | How much AI and chip news | 25% of cards | Now 31%. Lower is possible; 20% left three December days short of good replacements |
| 2 | Where reading history, missed days, votes and saves live | A new **private** GitHub repo | This repo, its logs and the website are public |
| 3 | How far the system may change itself | Five settings, fixed limits, one change a month, undone if it makes things worse | One reader gives too little data for a system that rewrites its own rules. It would drift |
| 4 | A monthly Claude review that drafts improvements for your yes | Off until you say yes | It uses your Claude allowance |
| 5 | Closing about 20 old alert issues and deleting the merged branch `v12-wider-paper` | Left alone until you say yes | Housekeeping only |

Running cost: about 12% more Claude usage a day (up to 12,000 tokens read and about 1,500 written, on a median of 114,500). Repairs and checks are plain code.

## 3. One-time set-up (Aman, before Phase 5)

1. Create a private GitHub repo. The builder can offer you the form.
2. On GitHub: Settings, Developer settings, Personal access tokens, Fine-grained tokens. Create **two** tokens, each limited to "Only select repositories" (the new repo) with "Contents: Read and write" and no expiry. Call them *cactus page* and *cactus actions*. Two, so that if you lose a phone you can cancel its token without breaking the morning run.
3. Put *cactus actions* in this repo under Settings, Secrets and variables, Actions, as `INBOX_TOKEN`. Add the private repo's name (`owner/name`) as the secret `INBOX_REPO`.
4. On each device, open the paper with `?connect` at the end of the address, paste the repo name and the *cactus page* token, and let the browser save them as a password.

Never paste a token into a chat. Tracking starts the day a device is connected; earlier days cannot be recovered, because nothing recorded them.

---

## 4. How to build this (for the agent)

- **One phase per session.** Order: 0, 1, 2, 3, then step 6.1, which shows whether they worked. Phases 4 and 5 can run any time after 0. Steps 6.2 to 6.4 need phases 2 and 5 live for three weeks.
- Read `CLAUDE.md`, section 5 below, then your phase. Name things by function; line numbers move.
- Branch per phase: `claude/v13-phase-N`. Merge latest `main` before asking to merge: bots commit to `main` every morning.
- **Ask Aman before merging to `main`.** Code and prompts are live in the next morning's paper, and `site/` changes go live within minutes.
- If the code disagrees with this plan, trust the code and correct the plan.
- Finish with: all tests pass, the phase's checks pass, page checked if `site/` changed, docs in section 9 updated, boxes ticked here.
- Phase 2 is the hardest. Give it a higher effort level, or a review before merging.

```mermaid
flowchart LR
  P0[0 Safety, footer, votes] --> P1[1 Stop deleting real news] --> P2[2 Story memory] --> P3[3 Mix and accuracy] --> P61[6.1 Daily self-check]
  P0 --> P4[4 Self-repairing sources]
  P0 --> P5[5 Private mailbox: save, days, votes]
  P61 --> P6[6.2 to 6.4 Learning]
  P5 --> P6
```

Starter message for a new session (change the number):

```text
Build Phase 0 of docs/V13_PLAN.md and nothing else. Read CLAUDE.md and sections 4 and 5 of the plan first. Work on a new branch, follow the steps, run every check listed for the phase, tick the boxes, and show me the results. Ask me before merging to main.
```

## 5. Traps

1. **Pushing `site/**` or `drafts/**` to any `claude/**` branch publishes to the live site** (`publish.yml`). Step 0.1 removes this. Push nothing under `site/` before it.
2. **Four of the five test files run nothing under `python tests/x.py`** and still exit 0. Use `python -m pytest -q tests` (68 pass on 1 Jan 2027). Needs `pytest feedparser pyyaml trafilatura readability-lxml certifi`.
3. `prune_branches.yml` deletes `claude/*` branches that had no commit for 7 days, every Sunday.
4. Every push touching `.github/workflows/`, on any branch, opens a GUARD issue and emails Aman. Put a phase's workflow edits in one push and tell him to expect it.
5. The newsroom starts only after a **successful** "Fetch RSS Feeds" run. A repair step that can fail the run means no paper.
6. A brand-new workflow can only be started by hand once it is on `main`. To try something on a GitHub runner from a branch, use a temporary workflow with `on: push` for that branch.
7. `MAX_INPUT_CHARS["editor"]` is 160,000. Above it the call is refused and there is no paper. December's largest input was 66,000; this plan adds at most 48,000.
8. `git add` of a missing path fails the commit step. Do not delete `feeds/opportunities.json` without editing `fetch.yml`'s `git add` line.
9. **Everything in this repo, its Actions logs and the site is public.** Never commit or print reading habits, missed days, saves, tokens or the private repo's name. From Phase 5 that includes votes.
10. `feeds/refs/` keeps 30 days. Older papers cannot be rebuilt, so replays need recent dates.
11. Renderer changes: bump `?v=` on both `style.css` and `app.js` in `site/index.html`; check 2026-06-18, 2026-06-24, 2026-12-30 and the newest paper at 360, 390 and 1280 px; no console errors, no sideways scroll. Do not touch `site/intro/`. Published editions never change.
12. `publish.yml` installs no Python packages, and `newsroom.yml` only `trafilatura`, `readability-lxml` and `certifi`. Anything imported by `assemble_edition.py`, `storymatch.py`, `editorial.py` or `newsroom.py` must use the standard library only: no `yaml`, no `feedparser`.
13. `build_digest.trim_digest_to_budget` keeps `digest.json` under 100,000 characters by shortening every article extract. It already sits at 83,000 to 99,600, so extra candidates quietly shorten every teaser the editor reads. Step 2.4 raises the limit.
14. A new key in `sources.yaml` reaches `build_digest.py` only if `fetch_feeds.main` copies it into `out_sections`, as it does for `window_hours`.

---

## 6. Phases

### Phase 0: safety, footer, votes (small)

- [x] **0.1** `publish.yml`: remove `'claude/**'` and `'gemini/**'` from `on.push.branches`. The newsroom already publishes by dispatching on `main`, so nothing depends on them.
- [x] **0.2** `tests.yml`: run on pushes to `main` and `claude/**`, install `pytest`, run `python -m pytest -q tests`. Today CI runs one file of five.
- [x] **0.3** `publish.yml`, step "Assemble edition(s)": add `DC_QUALITY_DIR: site/quality` to its `env`. Until now the daily quality file was written and then lost with the machine; this keeps it on `gh-pages`.
- [x] **0.4** `fetch.yml`: delete the "Fetch opportunities" step. Nothing has used its output since v12. Keep the script and the JSON file.
- [x] **0.5** Footer.
  - `build_digest.build_colophon`: `"{ok} sources read"`; when `ok / total < 0.9`, `"{ok} of {total} sources read, the rest could not be reached"`.
  - `site/app.js`, `#colophon`: drop "assembled by hand every morning", add "picked and written by AI, checked by code". Old papers store the old wording, so translate it on the way out and join only the non-empty parts:

    ```js
    function colophonText(c) {
      const m = /^(\d+) sources scanned · (\d+) ok · \d+ failed$/.exec(c || "");
      return m ? `${m[2]} sources read` : (c || "");
    }
    ```
- [x] **0.6** Votes that arrive. Issues [#66](https://github.com/aman-beniwal/daily-cactus/issues/66) and [#67](https://github.com/aman-beniwal/daily-cactus/issues/67) hold no votes: 37 votes make a link of about 9,700 characters, the limit in the code is 6,000, so the page sent only "Paste the copied votes here".
  - `exportVotes`: send `{"v":2,"up":[ids],"down":[ids]}`. 37 votes become about 1,500 characters and 150 still fit; above 150 send the newest 150. Wait for the clipboard write before leaving the page on phones.
  - `taste.yml`: accept the new shape and the old array, and only from issues whose `user.login` is the repo owner.
  - `fold_taste.py`: take headlines from the printed paper, never from the issue text. A vote id is `<date>/<section>/<tag>`, where the tag is `lead`, `fpN` (front page, counted from 1) or a number (the section's story, counted from 0). All 17 past votes resolve this way. Check out the `gh-pages` editions in `taste.yml` the way `monthly.yml` does.
  - Count one vote per story id, newest wins. The new shape carries no time, so the ledger's present match on id plus time would count old votes twice. Sort the "recently liked" examples by paper date.
  - An owner's batch with no votes in it gets a comment saying the votes are still on the device and to press send again, then is closed. Today it sits open with no sign that anything is wrong.
- [x] **0.7** Remove advice from the old routine era ("re-paste ROUTINE_PROMPT_B.md") in `assemble_edition.py` and `publish.yml`; say "the writer returned cards without hook/points, see the newsroom log".
- [x] **0.8** Tests in `tests/test_v13.py`: footer text (normal and thin day), 37 and 150 vote batches under 6,000 characters, a batch from someone else ignored, the same vote sent twice counted once, a vote resolved to the right printed headline.

**Checks:** a push that touches `site/` on the branch starts no "Publish Daily Cactus" run · CI shows every test file · footer right on old and new papers · the morning after merging, `quality/<date>.json` is on `gh-pages`.
**Note:** the 37 votes of December were cleared from the device before this was built, so they are lost.
**Undo:** revert the merge.

### Phase 1: stop deleting real news (small)

*Why:* the last step deletes any card that resembles one from the past week. On 11 December the reader had "Gukesh cuts the lead to 6-5" and never got the card saying he lost the title.

- [x] **1.1** `storymatch.filter_repeats`: delete a card only when its **link** was already printed in the last 7 days. Anything else stays, and goes in a `lookalikes` list for the quality file. `RecentMemory.check` already finds same-link matches first: add `'same_url': True` to that result and test for it.
- [x] **1.2** One-liners without a card beside them. In `assemble_one`, `if not stories: continue` throws away the section's one-liners. Keep the section when it has either, and after the duplicate and repeat checks drop sections left with neither. `site/app.js` already leaves sections without cards out of the menu and the page: print their lines together after the last section in one "In brief" block, each line starting with its section name in bold. Do not give the block the class `sec-head`; the menu counts those.
- [x] **1.3** No more blind swaps. Two places fill a gap with the best-scored leftover of the same section. In December that swapped 33 cards, and 9 of the swaps printed one story twice in the same paper.
  - `storymatch.unique_selection` (`take`): drop the duplicate and add nothing. Two tests assert the old behaviour, `test_backfill_and_fallback_remove_reworded_story` and `test_fallback_front_backfill_uses_best_section_score`: update them.
  - `newsroom.replace_unreadable_cards` (`backfill`): draw only from `sel.get("reserve", [])`, which stays empty until Phase 2. Keep its text fetch, readability and same-story checks. Put the replacement in its **own** section, not in the gap it fills.
  - No replacement: the unreadable story becomes a one-liner in its own section. Front-page stories too: today one that cannot be read or swapped disappears without a trace.
- [x] **1.4** Tests: look-alike kept, same link dropped, lead never removed for a look-alike, one-liner-only section survives assembly, no swap without a reserve, an unreadable front-page story becomes a one-liner.

**Check by replay** (about 4 seconds, no model calls; needs `feeds/refs/2026-12-17.json`, so before mid-January):

```bash
mkdir -p /tmp/v13 && git fetch -q origin gh-pages && git archive origin/gh-pages editions | tar -x -C /tmp/v13
DC_OUT_DIR=/tmp/v13/out DC_QUALITY_DIR=/tmp/v13/quality EXISTING_EDITIONS_DIR=/tmp/v13/editions EDITIONS_DIR=/tmp/v13/editions python3 scripts/assemble_edition.py --force $(seq -f '2026-12-%g' 17 30) > /tmp/v13/log.txt
grep -c "storymatch repeat" /tmp/v13/log.txt
```

| 17-30 December | Before | After |
|---|---|---|
| Cards deleted as repeats | 17 | 0 |
| One-liners printed (121 written) | 104 | 121 |

*Side effect:* about five true repeats a month will print until Phase 2 is live.
**Undo:** revert the merge.

### Phase 2: story memory, one card a day per running story (large)

*Why:* the paper already tracks running stories for Undercurrents, but that list goes only to the writer, after the picks are made. The editor sees 7 days of leads and 3 days of front pages, and 21 of December's 23 reruns fell outside that. When a note did say "already ran", it skipped the story 87 times out of 88. The editor's rules already say "never two cards from the same saga"; it was never given the list, so code has to enforce it.

**The rules** (tested on December with `python3 docs/v13/backtest.py`):

| Rule | Setting | December result |
|---|---|---|
| One card per running story per paper; a second only if it scores 12+ of 14 | `STORY_BIG = 12` | 59 cards become lines |
| A story with cards in 2 of the last 3 papers needs Novelty 3+ to get another. The lead is exempt: in December no running story led two papers in a row | `STORY_REST = (2, 3)`, `STORY_REST_NOVELTY = 3` | 40 cards become lines |
| The same news again is never a card | tag `same` | not testable without the model |
| Held-back picks become "Still running" lines: one per running story, 5 at most | `MAX_RUNNING = 5` | 3.3 held a paper, 6 at most |
| Refill from the editor's reserve when the paper falls under 24 cards | `MIN_FULL_CARDS = 24` | average 25 cards, thinnest paper 17 (simulated together with the AI limit in 3.3) |

Together: running-story cards fall from 7.0 to 3.7 a paper, 27% to 14% of all cards.

- [x] **2.1 `scripts/storylines.py`** (new, no network, no model).
  - `memory(date, editions_dir, drafts_dir, selections_dir, seed, days=14)`: every printed full card of the last 14 papers, each joined to its tag in `selections/<date>.json`, else in the seed. Use the draft only for a day that is not on `gh-pages` yet, as `assemble_edition.published_memory` does.
  - `memory_block(mem)`: text for the editor. Running stories first, newest first: `id | name | covers | not | cards in 14 days | last printed`, then its headlines with dates. Then the one-off cards, one line each, `LEAD` marked. A running story with no card in 14 days drops out by itself.
  - `hold_back(...)`: copy it from `docs/v13/backtest.py` and keep the two in step.
  - New names: mint a short id; attach to an existing story when `same_pattern` says the names match, and treat two matching new names in one paper as one story. Move `same_pattern` and `_pat_key` here and import them back into `newsroom.py`, so the two files do not import each other. Refuse names that are only a beat ("AI", "India", "Economy").
  - Fuse: if the rules want to hold more than 8 cards, hold the 8 lowest-scored and log a warning.
- [x] **2.2 Seed.** `docs/v13/storylines_seed.json` has December's eight running stories, sorted by hand (210 card ids). Just before going live, copy it to `feeds/storylines_seed.json` and sort the last 14 printed papers into it yourself, adding new running stories you find. Same format.
- [x] **2.3 Editor input.** In `editor_input`, replace the two blocks "LEADS OF THE LAST 7 DAYS" and "FRONT PAGES OF THE LAST 3 DAYS" with the memory block.
- [x] **2.4 Show look-alikes instead of dropping them.** `build_digest.shortlist_section` drops any candidate that resembles a printed card, and takes 4 points off follow-ups, which buries them: in the December replay 37 were labelled and none reached the editor. Big stories usually get through in another outlet's version. Smaller ones do not: SEBI's decision on small IPOs (24 December) and Canada's new spy service (11 December, matched to a trade-deal card) never reached the editor. New behaviour: same link or same title is still dropped. Look-alikes and follow-ups skip the normal quota and the penalty, and are added after the section's regular candidates with `seen` set: at most 4 a section, best score first, teaser cut to 150 characters. About 18 lines a day. Raise `TOKEN_BUDGET_CHARS` to 130,000 (trap 13; no model reads `digest.json` any more), and skip these entries in `enrich_sections`, which has a fixed time budget.
- [x] **2.5 `prompts/editor.md`.** In the intro, replace the sentence about leads and front pages with "Above the candidates: STORY MEMORY, every card printed in the last 14 papers, grouped into running stories." Replace the bullet "No storyline on autopilot" and the "last 3 front pages" wording under Novelty so they point to STORY MEMORY. In the last line, add: "Among `SEEN` candidates score only those you would consider; always score what you pick." Insert before `## Output`:

  ```text
  ## Step 3 - tag every card you picked, and every reserve
  `story` has one entry per id placed as lead, front page, section story or reserve:
  - ["-"] : no running story, and nothing in STORY MEMORY tells the same news.
  - ["<running story id>", "next", "<what is new since the last card, at most 12 words>"] : a real step. A decision, a vote, a ruling, a signature, a death toll, a new actor, a number that changes the picture.
  - ["<running story id, or ->", "same", ""] : a regular reader would say "I read this". The same event from another outlet, a reaction, an explainer, a recap, a restated figure. Do not pick these as cards.
  - ["NEW: <name, at most 6 words>", "new", "<what happened>"] : this starts a story you expect to run for days, or joins a one-off card in the memory into one.
  Test: would someone who read the last two weeks say "this again"? Then it belongs to that running story, even with a new company, outlet or angle. Names are narrow ("US-China chip curbs"), never a beat ("AI").
  A running story gets ONE card a day. If it had cards in two of the last three papers, it needs Novelty 3 or more. Code enforces both and turns the rest into single lines, so pick the best step and spend your other picks elsewhere.
  A candidate marked SEEN needs a "next" tag that says what is new, or it will not be printed.
  `reserve`: 8 more ids you would print if a place opened, best first, none on a running story, from at least 5 sections, preferring sections with few cards today.
  ```

  Add `"story": {"<id>": [...]}` and `"reserve": ["<id>", ...]` to the output example.
- [x] **2.6 `validate_selection`.** After the sections are built and before the breadth cap: drop `same` picks and `SEEN` picks without a `next` tag (if that is the lead, take the next contender that is clean); run `hold_back`; move held ids to `sel["running"]`. After the caps, refill to `MIN_FULL_CARDS` from `reserve`: composite 8+, not the same story as a placed card (`sm.same_story`), each into its own section. Take used ids out of `reserve`; `replace_unreadable_cards` draws from what is left and then refills once more the same way, with readable stories only. Save `story`, `reserve`, `running` and a short `held_log` in `selections/<date>.json`. Save each tag with its final story id and name, not the raw "NEW: ...": tomorrow's memory reads this file. **A missing or odd tag only logs a warning**; it must never stop the paper. `code_ranked_selection` has no tags and must still work.
- [x] **2.7 "Still running" strip.** `fetch_selected.collect_ids`: treat `running` ids like one-liners (snippet only). `writer_input`: a block `RUNNING (one line only)`. `prompts/writer.md`: "Return these in `running`: [{"id", "line"}]. At most 22 words: only what is new today, who did it, and its number. No background." `validate_draft`: accept those ids only in `running` and as Undercurrents evidence, never as cards; attach the story's name; keep one line per running story (best score first, 5 at most); drop a line that today's Undercurrents already uses as evidence. `assemble_edition`: add `running: [{story, line, source, url}]`, link and source from refs. `site/app.js`: one strip after the front page, styled like `.alsotop`.
- [x] **2.8 "Update" chip and story name.** For a printed card tagged `next`, set `badge` to "Update" if it has none. Give every tagged card `storyline: {id, name}`, set in `validate_draft` and passed through `build_story`: the Save button (5.6) needs it.
- [x] **2.9 Switch.** `STORYLINES`, a repo variable (Settings, Secrets and variables, Actions, Variables) passed in by `newsroom.yml`. Default `shadow`.
  - `off`: the editor gets the two old blocks and no `SEEN` candidates; tags are ignored.
  - `shadow`: the editor gets the memory and tags its picks; code logs what it would hold and writes `shadow_held`, but leaves the picks alone. One exception: a `SEEN` pick without a `next` tag is always dropped, because before this phase such stories never got that far.
  - `on`: all rules apply.
- [x] **2.10 Tests:** each rule in the table; lead exempt; fuse; missing tags; refill puts stories in their own section; `off` gives the old input; same-link still dropped; look-alikes reach the editor; the backtest numbers below (skip when `origin/gh-pages` is missing).

**Backtest must print:** 789 cards, 210 on a running story, 99 held (59 and 40), 111 left, 7 at most in one paper.
**Go live:** merge with `shadow`. After two papers check the logs: tags on 90% or more of picks, held-back list reads sensibly, nothing important held. Then set `STORYLINES` to `on`. This replaces the three-day replay suggested in the audit: same usage, and it tests the real thing.
**Undo:** set `STORYLINES` to `off`. No deploy needed.

### Phase 3: better mix, safer facts (medium)

- [x] **3.1 One meaning of "AI story".** `_AI_RX` (`newsroom.py`) and `AI_RX` (`monthly_check.py`) miss company names. Put one `AI_TOPIC_RX` in `editorial.py`, use it in both, and add `OpenAI|Anthropic|ChatGPT|Claude|Gemini|DeepSeek|TSMC|ASML|chipmak|hyperscal|agentic`. That finds 238 of December's 789 cards by headline; today's finds 211.
- [x] **3.2 No AI bonus outside the tech sections.** The first two `INTEREST_TIERS` (AI 1.6; chips, space and deep tech 1.5) lift AI stories in World, India and Economy. In `shortlist_all` store `e['_slug']`; in `score`, skip those two tiers unless the section is in `TECH_FAMILY` (now in `newsroom.py`; move it to `editorial.py` and import it in both). Replay of six December days: AI falls from 27% to 17% of the shortlist, and the tech sections do not change.
- [x] **3.3 AI limit by topic.** After the Phase 2 rules, cap cards matching `AI_TOPIC_RX` at `AI_TOPIC_SHARE = 0.25`. Cut the lowest-scored section cards first, then front page, never the lead. The old cap by section stays. Add to the prompt's Breadth bullet: "Stories about AI or chips, in any section, take at most a quarter." December would have lost 1.9 cards a day, 6 at most.
- [x] **3.4 Refill where the paper is thin.** When drawing from the reserve, first take stories from sections under their floor: India 4, World 3, Science 1, Sport or Culture 1, Rajasthan 1. Never refill with an AI story while the paper is at its AI limit.
- [x] **3.5 Rajasthan: show the editor the whole local list.** About 45 headlines arrive each day and the editor sees 6, often job adverts. (Raising local stories' scores was tried on December: it swapped the adverts for petty crime.)
  - In `sources.yaml` add `shortlist: 45` and `per_source: 45` to this section, copy both through `fetch_feeds.main` (trap 14), and use them in `shortlist_section` in place of `keep` and `MAX_PER_SOURCE`.
  - Drop the junk first. This filter left 25 to 42 headlines a day in December:

    ```python
    LOCAL_JUNK_TITLE = re.compile(r"\b(recruitment|vacanc(y|ies)|admit card|answer key|apply online|cut-?off|merit list|hiring|jobs? in|gold (rate|price)|horoscope|lottery|ordinary gazette|etstudio|pic\.twitter)\b|#\w+|^(watch|video|story)\s*\|", re.I)
    LOCAL_JUNK_SOURCE = re.compile(r"^(x|instagram|facebook|youtube|linkedin.*|internet archive|apna.*|bookmyshow|magicbricks|jagran josh|local government.*|reserve bank.*|rajasthan high c.*|sahi|whispers in the.*)$", re.I)
    ```
  - Headline and source only: no teaser, and skip these entries in `enrich_sections`.
  - In `prompts/editor.md`: "Rajasthan: the list is long on purpose. Score only what you would consider. Pick 1 or 2 that a Jaipur resident would want to know: government decisions, courts, water, transport, health, education, big projects. Never petty crime or local sports results. Bar 6.5 here."
  - In code: if none was picked and the best-scored one has 6.5 or more, add it.
- [x] **3.6 Undercurrents.** At most 3 items, at most 1 on AI or chips (was 2), a shown trend rests 3 days (was 2), and no takeaway on a lead or front-page card. Mark resting threads `RESTING: do not show` in `threads_input`, so the writer offers something else. December had 68 items, 54% on AI; these limits alone would have left 51 (1.7 a paper), so a one-item day is fine. Update `docs/UNDERCURRENTS.md`.
- [x] **3.7 A lead needs real text.** Eight of 31 leads had under 1,500 characters or only a snippet. For the lead only: below that, add the best other outlet's report through the existing `_via_sibling` and `_via_bing` routes, as an extra `stories` entry listed in the lead's `dupes`, so the writer and the fact check both see it. Swap the lead only if it is still unreadable.
- [x] **3.8 Old studies.** Seven of 27 dated science cards were from 2025 or earlier. For picks in Science and Health: find a DOI in the page, ask Crossref (`https://api.crossref.org/works/<doi>`, free, no key; send no email address) for the publication date, and pass it to the writer. Older than 120 days: the hook must say so ("a study from July 2025"). No date found: change nothing. *Not testable from the cloud session; try it on a runner first.*
- [x] **3.9 Recap links.** `assemble_one` links each weekly story to the last id the model listed. In December 2 of 22 links were wrong: "Israel's Eisenkot ousts Netanyahu" (13 December) opened a story about a damaged tower in Saudi Arabia, and "Hormuz oil shock" (20 December) a science page. Walk the listed ids from last to first and take the first whose source headline shares two significant words (`editorial.sig_tokens`) with the recap's title and line. None: no link. Tested on all 22: both fixed, no link lost.
- [x] **3.10 Tests** for each rule.

**Checks:** replay six December days through the shortlist and compare the AI share with the numbers above · three live papers: AI 25% or less, India 4 or more, a Rajasthan card on two of three.
**Undo:** each limit is one constant.

### Phase 4: sources that repair themselves (medium to large)

*What happened on 1 January:* Google refused all 25 of our news searches on the fetch machine, and 4 other feeds failed. The paper worked from 822 headlines instead of the usual 1,200 to 1,650. It was not the first sign: one search failed on each of five December days, and 4 failed on the 30th. Three minutes later the newsroom, on a **different** machine, used Google News without trouble, and Bing News answered too. So a fresh machine is the real fix, and Bing is a proven second route (it supplied article text on 27 of the last 32 days).

```mermaid
flowchart TD
  F[Feed fails] --> A[Record the real reason; try once more at the end]
  A -->|Google refuses 5+ or 15% of feeds fail| B[Fresh machine refetches only what failed]
  A -->|a few| C
  B --> C[Second route: Bing for Google searches, or the feed's own alternative]
  C -->|still nothing| D[Yesterday's unprinted headlines from that feed]
  D --> E[Log it. Tell Aman only if coverage really suffers]
```

- [x] **4.1 Know why.** `_fetch_feed` hides the HTTP status and asks a second time through feedparser. Return a status: `ok`, `empty`, `refused` (403, 429, 503, or Google's "Sorry" page, which today shows as `not well-formed 2:252`), `timeout`, `http_<code>`, `bad_xml`. No second request after 429 or 503.
- [x] **4.2 Try again once,** after all other feeds. Stop calling Google after 3 refusals in a row with no success; mark the rest `refused`.
- [x] **4.3 Second route.** For a Google search: the same words on Bing (`https://www.bing.com/news/search?q=...&format=rss`, drop `when:Nd`), parsed like `fetch_selected._bing_items`, keeping items inside the section's time window. Bing gives the publisher's real link, so nothing needs decoding. Other feeds may carry an `alt:` address in `sources.yaml`.
- [x] **4.4 Fresh machine.** `fetch_feeds.py` writes `rescue=true` to `$GITHUB_OUTPUT` when 5 or more Google searches or 15% of feeds failed. On a normal day the job runs exactly as now.

  ```yaml
    fetch:
      outputs:
        rescue: ${{ steps.fetch.outputs.rescue }}
      steps:
        # ... checkout, python, install, then "Fetch feeds" (id: fetch) ...
        - name: Hand over to a fresh machine
          if: steps.fetch.outputs.rescue == 'true'
          uses: actions/upload-artifact@v4
          with: { name: latest-feeds, path: feeds/latest.json, retention-days: 3 }
        # every later step in this job also gets: steps.fetch.outputs.rescue != 'true'

    rescue:
      needs: fetch
      if: needs.fetch.outputs.rescue == 'true'
      runs-on: ubuntu-latest
      steps:
        # ... checkout, python, install ...
        - uses: actions/download-artifact@v4
          with: { name: latest-feeds, path: feeds }
        - run: python scripts/fetch_feeds.py --repair || echo "repair failed, using what we have"
        # ... then the same digest, markets, commit and health steps
  ```

  Put digest, markets and commit in one script that both jobs call, and keep the `DIGEST_EMPTY` and `DEDUP_BROKEN` markers the health step looks for. The repair line must not be able to fail the job (trap 5). Use the current version of both artifact actions.
- [x] **4.5 Yesterday's leftovers.** Last resort: that feed's entries from the previous commit's `feeds/latest.json` (`git show HEAD:feeds/latest.json`) still inside the window, marked `carried`. Anything already printed is dropped by its link.
- [x] **4.6 Memory and one alarm.** Append every non-`ok` result and the route used to `feeds/source_health.jsonl` (add it to `git add`). Keep **one** issue, "Source health": open it when, after repair, under 90% of feeds or under 70% of the usual headlines arrived, or when a feed has been dead for 7 days with no working route. Edit its text daily, close it after 3 healthy days. GitHub emails on opening, not on edits.
- [x] **4.7 Weekly source doctor** (`scripts/source_doctor.py`, a new Saturday workflow, code only). For a feed bad on 7 of the last 10 days, try in order: a normal browser user agent, its `alt`, a Google `site:` search, a Bing `site:` search. Keep the first that returns 3 or more fresh items from that outlet on two tries, and write it to `feeds/source_overrides.json`, which `fetch_feeds.py` reads. Test the original weekly and go back when it recovers. Pause a feed after 30 silent days. Suggest new outlets in the issue; never add one without a yes.
  - Failing often in December: Fierce Biotech and Indian Express Explained (24 of 30 days each), ThePrint India (13), ThePrint Defence (10).
  - Silent though "ok": MIT Sloan (30), Livefist (26), Jack Clark (25), SpaceNews and TechCrunch Venture (13), Carbon Brief and Rest of World (11).
- [x] **4.8** The footer uses the numbers after repair. The user agent in `fetch_feeds.py` links to a wrong address; remove the link and recheck the feeds.
- [x] **4.9 Tests** with saved responses: a Google refusal page, a timeout, a good Bing page, repair merging into `latest.json`, leftovers inside and outside the window.

**Try on a runner first** (trap 6): all 25 searches in Bing form. Split the long ones if they return fewer than 3 fresh items.
**Checks:** force a refusal with a test flag and confirm the rescue job makes a full shortlist and the newsroom starts · on a normal day the run is the same steps and length as before · a rescue adds a few minutes; the paper must still be out by 07:00.
**Undo:** revert; `source_overrides.json` can be emptied on its own.

### Phase 5: private mailbox, for saves, days read and votes (large)

*Why a mailbox:* the page is a static public file with no server, so it has nowhere private to write. A private repo costs nothing, and GitHub accepts writes from a web page. Its token can only reach that one repo, never this code.

**First, a ten-minute test.** Steps 5.1 and 5.2, then one real write from Aman's browser. If GitHub refuses it, stop and report. The fallback is a Google Form (`FEEDBACK_FORM` in `app.js` is built and switched off), which can collect but cannot show missed days.

What goes in the mailbox. Files are only ever added, so two devices cannot overwrite each other:

| File | Holds |
|---|---|
| `opens/2027-01/2027-01-05__2027-01-06.json` | the paper of 5 January was opened on 6 January (Indian date) |
| `votes/2027-01/<time>-<random>.json` | a batch of likes, dislikes and "Read this before" taps, by story id |
| `saves/2027-01/2027-01-05__<story id>.md` | one saved card |
| `reading/2027-01/2027-01-05__<device>__<n>.json` | running totals for that visit; highest `n` counts |
| `notes/2027-01.md` | readable monthly note: read, late, missed, and cards read before (written by code) |

- [x] **5.1 `site/inbox.js`** (new; loaded after `app.js`; idle for `?trial` and `?fixture`). A queue in `localStorage`, sent one file at a time; unsent files wait for the next visit. Let `renderEdition` end with `document.dispatchEvent(new CustomEvent("dc:edition", { detail: ed }))`. `init` waits for `DOMContentLoaded`, so a listener in this file is always in time.

  ```js
  const b64 = (s) => { let b = ""; for (const x of new TextEncoder().encode(s)) b += String.fromCharCode(x); return btoa(b); };
  async function put(cfg, path, text) {
    const r = await fetch(`https://api.github.com/repos/${cfg.repo}/contents/${path}`, {
      method: "PUT",
      headers: { Authorization: `Bearer ${cfg.token}`, Accept: "application/vnd.github+json", "Content-Type": "application/json" },
      body: JSON.stringify({ message: "inbox", content: b64(text) }),
    });
    if (r.status === 201 || r.status === 422) return "sent";   // 422: this file is already there
    if (r.status === 401 || r.status === 404) return "reconnect";
    return "retry";                                            // 403, 409, 5xx: wait, then try again
  }
  ```

  Three refusals (403) in a row with no `Retry-After` header also mean "reconnect": the token lacks the permission. Read folder listings with `cache: "no-store"`. Send no other headers: GitHub's list of headers allowed from web pages does not include `X-GitHub-Api-Version`.
- [x] **5.2 Connect panel** at `?connect`: a real form, repo name as `username`, token as `current-password`, so the browser offers to remember them. Buttons: Test, Save, Disconnect. Nothing goes into the address or the code. Safari clears a site's storage after 7 days of use without a visit; the saved password makes reconnecting one tap. A Home Screen icon keeps separate storage, so connect it separately. Other pages published under the same `github.io` address share this storage, so publish nothing untrusted there.
- [x] **5.3 Days read.** A paper counts as opened after 10 visible seconds. Under the date picker, on connected devices only: "January so far: 18 read on the day · 2 later · 3 missed: 3, 11, 19", each a link. Unopened papers get "○" in the picker. A day without a paper is not a miss. One folder listing per month is enough to draw all of it.
- [x] **5.4 Catch-up.** If any of the last 7 papers is unopened, one box at the top: "You missed 2 papers", with each day's lead from `editions/index.json`.
- [x] **5.5 Votes** go to the mailbox at once; the first connection sends everything stored on the device. Hide the "send to GitHub" bar when connected. After a thumbs-down, offer two small choices for a few seconds: "Read this before" and "Not for me". The first is the only direct measure of repetition, so it counts against the story, not its section.
- [x] **5.6 Save button.** In `askAIHTML`, after Claude and before Copy; label "Save", then "Saved". Send after 5 seconds so a second tap can undo. Not connected: open the connect panel. Keep each card's data in a map by anchor id. A fifth button wraps to a second row on 360 and 390 px phones; this fixed it in a browser test:

  ```css
  @media(max-width:429px){.meta.iconbar{gap:2px}.iconbar .ib-left,.iconbar .thumbs{gap:0}
    .iconbar .ib{min-width:40px;padding:4px 2px;font-size:10px}}
  ```

  The file is the card as printed, with no rewriting:

  ```markdown
  ---
  kind: news
  from: daily-cactus
  id: world-4a9ba1c2a8
  edition: 2027-01-05
  saved_at: 2027-01-05T07:42:00+05:30
  headline: "..."
  source: "The Hindu"
  url: "https://..."
  section: World
  where: "..."
  running_story: "..."          # the card's storyline name, if it has one
  key_stat: "..."
  ---
  <hook>

  - <point>
  - <point>
  ```

  Quote every value and strip `==` and `__`. The notes side has its own private brief; keep all of it out of this repo.
- [x] **5.7 Reading log.** Per card: visible seconds while at least 60% of it (or of the screen) shows and there was activity in the last minute; whether it was expanded on a phone; whether a source or AI link was tapped. Use the story's real `id`. Send after 30 seconds, 2 minutes, then every 5 minutes if something changed.
- [x] **5.8 Monthly note.** A small workflow after publishing checks out the mailbox with `INBOX_TOKEN` and writes `notes/<month>.md` there. It prints only "ok" and skips quietly when the secrets are missing. Add `.inbox/` to `.gitignore`.
- [x] **5.9 Tests** in a real browser with `api.github.com` faked: exact headers, queue survives a reload, 401 shows "reconnect", no requests at all when not connected, five buttons in one row at 360 px.

**Checks with Aman:** connect one device, open the paper, vote, save a card; three files appear in the private repo · search the repo and the site for `github_pat`: nothing.
**Undo:** delete the token; the page goes back to how it was.

### Phase 6: self-check and learning (medium; 6.1 right after Phase 3, the rest after three weeks of data)

- [x] **6.1 `scripts/self_check.py`** after every paper, code only. One line a day in `feeds/checks.jsonl`:

  | Check | Red when |
  |---|---|
  | Out on time | after 07:30 IST |
  | Sources after repair | under 90% |
  | Cards | under 24 or over 30 |
  | News deleted other than same-link | any |
  | One-liners lost | any |
  | Running stories | over 18% of cards, or 2+ cards on one without a score of 12 |
  | AI and chips by topic | over 27% |
  | India, World, Science, Sport or Culture | under 4, 3, 1, 1 |
  | Rajasthan | none in 3 papers running |
  | Look-alikes, by a second method (Appendix B) | 2 or more in one paper |
  | Lead text | under 1,500 characters |
  | Editor's tags | on under 90% of cards |

  One rolling "Paper health" issue: opened when a check is red on 2 of 3 papers, closed after 3 green ones. Use the same numbers in `monthly_check.py`, whose repeat count uses the pipeline's own matcher and so reported none.
- [x] **6.2 Reading hints for the editor.** Needs 14 opened papers and 200 card views. Score each card: save 3, like 2, dislike -2, source or AI link 1.5, expanded 1, reading time up to 1.5 (seconds against length at 4 words a second). Compare with cards in the same position, because the lead always gets read, and pull small samples towards zero. The editor gets one line: "READER SIGNALS: leans towards science, world. Ease off agritech. Tie-breaker only." At most one card more or fewer per section, floors stay, and two cards a day come from rarely read sections. Code prints nothing, and the prompt forbids mentioning it, because `selections/` is public. From here the vote lines in `TASTE.md` move to this private hint.
- [x] **6.3 Small automatic adjustments.** `tuning.json`, read by the pipeline, one change a month by fixed rules, logged in `docs/TUNING_LOG.md`, undone if the target does not improve or a floor gets worse:

  | Setting | Start | Limits | Moves when |
  |---|---|---|---|
  | Papers counted for the rest rule | 3 | 2-5 | running stories over 18% |
  | Novelty needed while resting | 3 | 2-4 | under 24 cards on 5+ days: down |
  | AI share | 0.25 | 0.20-0.33 | only if Aman asks, or reading data is clear for two months |
  | Rajasthan bar | 6.5 | 6-8 | under 20 of 30 papers: down |
  | Undercurrents rest, days | 3 | 2-6 | AI over half of items: up |

- [~] **6.4 Monthly proposal (decision 4).** A scheduled Claude session on the 2nd reads the scorecard and three papers, and drafts at most three changes on a branch. It never merges.

**Undo:** delete `tuning.json`; drop the hint line.

---

## 7. Old to-dos and parked ideas

Checked: every plan, backlog and handoff in this repo, plus the full history of the repo and the site.

**Reading analytics was never built.** No version contains it. The nearest was the June 2026 idea "feedback-to-curator loop", which became the thumbs. Phases 5 and 6 build it.

| Item | From | Decision |
|---|---|---|
| Memory across days, "since yesterday" | June and October | In v13 (Phase 2) |
| "Update" mark on follow-up cards | October | In v13 (2.8) |
| Keep quality logs, then decide whether the fact check may block a card | October | Logs in 0.3; decide after a month of them. It waited on logs that were never kept |
| Run all tests automatically, not one file of five | November | In v13 (0.2) |
| Retire the unused opportunities fetch | November | In v13 (0.4) |
| "Read this before" tap | 30 December audit | In v13 (5.5) |
| "Loose ends", or last week's watch list: did what we said to watch happen? | November, and the audit | Good small add-on to the Sunday recap after Phase 2. It would have caught the chess title |
| **Audio version, about 10 minutes** | June 2026 | Best idea still parked. Next after v13 |
| Search across old papers | October | After v13 |
| Start without the Mac (cron-job.org) | 1 December | Optional. Needs a token on an outside service. The Mac's 06:00 start is what makes the paper early today; GitHub's own start came between 06:25 and 09:15 last week |
| Email at 07:00 | October | Only if the missed-days data shows a need |
| "Today in 5 lines" at the top | November | Drop: a similar brief was removed |
| Opportunities as its own product | November | Drop unless wanted |
| Stop saving the full daily headline file | October | Keep it. Step 4.5 needs yesterday's copy, and December could be audited only because the files were saved. The repo is 70 MB |
| Delete `trial/` | November | Not before 20 January 2027: thread history reads it |
| December's monthly scorecard | automatic | Ran on 1 January (`reports/monthly/2026-12.md`). The deep review is done: the 30 December audit |

## 8. How we will know it worked

Measure the first 14 papers after Phase 3 against the table in section 1. If running stories are still above 18% of cards, tighten the rest rule before adding anything else. Phase 4 has worked when a refusal like 1 January's ends in a full paper and no message to Aman.

What the numbers cannot tell you: whether the paper is more interesting. Ask Aman after two weeks which three cards were a waste of time.

## 9. Docs to update with each phase

`HANDBOOK.md` (new section 17, and section 5 for new settings) · `CLAUDE.md` (pipeline and rules: one card per running story, same link is the only reason to delete, private data never here) · `docs/UNDERCURRENTS.md` (3.6) · `docs/MONTHLY_REVIEW.md` (log row for 2026-12: the 30 December audit) · this file's boxes.

## Appendix A: files that come with this plan

- `docs/v13/storylines_seed.json`: December's eight running stories, with what each covers and its printed cards.
- `docs/v13/backtest.py`: replays the Phase 2 rules on December from this repo's own data. No model calls, writes nothing.

## Appendix B: the second repeat checker

Used only to measure, never to delete. Text: headline twice plus the hook; lower case, drop common words, strip simple endings. TF-IDF weights, cosine similarity against cards from the previous 14 days. At 0.45 it flags 22 December cards and catches 15 of 27 known repeats on other days; at 0.35, 48 and 20. It is poor at spotting twins inside one paper.

## Appendix C: what was tested and what was not

| Tested on December | Not tested |
|---|---|
| One card per running story, rest rule, AI limit, both together | Whether the editor tags stories well (shadow run, 2.9) |
| AI bonus removed outside tech sections | Look-alikes shown to the editor (2.4) |
| Rajasthan filter and list size | Bing for whole searches; a rescue on a fresh machine |
| Undercurrents limits | Writing to GitHub from the page; Crossref |
| Save button on phone widths; vote link length; vote ids matched to headlines | Reading hints (needs data) |
| Recap links | |

The running stories were sorted by hand by one reader, so treat shares as good to a few points.
