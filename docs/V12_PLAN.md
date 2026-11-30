# v12: a wider, fresher paper (30 Nov 2026)

**Goal:** a paper that reads like a real newspaper (India, world, Rajasthan, science, sport,
culture, economy) rather than an AI/startup newsletter, never repeats a story, and explains
itself without needing outside context.

## Evidence (drafts and published editions, 9-30 Nov 2026)
| Finding | Number |
|---|---|
| Cards from AI + startups + deep tech + India deep tech | ~40% of 556 cards (AI alone 103) |
| India cards / world cards | 44 / 53 in 20 papers (~2 a day each) |
| Same story within 7 days written again by the writer | 39 (most caught at assembly, slot wasted) |
| Repeats that reached readers | 25 Nov: 5 (24 Nov paper not yet on gh-pages); ~1/day "follow-ups" (rabi sowing 29+30 Nov was the same url) |
| US chip-export thread shown as an Undercurrent | 9 of 11 days (20-30 Nov) |
| Undercurrents items about AI/chips/US tech markets | ~20 of ~31 |
| "Other takeaways" repeated across days | COP31 (23, 24, 25 Nov), Delimitation (29, 30), Flipkart (26, 30) |
| `seen` label promised to the editor | never set by code |
| Indian Express India feed | failed on 26 of 30 days on GitHub (bot page) |
| Sport, Rajasthan/Jaipur sections | none |

## Checklist
- [x] Repeats: same url = repeat; unpublished drafts count; follow-ups labelled `SEEN` for the editor and
      `FOLLOW-UP` for the writer; editor sees last 3 days' front pages; rounding tolerance 2% -> 6%.
- [x] Breadth: section caps rebalanced; code cap TECH_SHARE = 1/3; editor floors; new Rajasthan & Sport
      sections; more India feeds; culture + events-in-news feeds.
- [x] Undercurrents: 2-day rest per thread; AI cap covers chips/data centres/Nvidia; plain words + named actors.
- [x] "Other takeaways" retired (writer, code, docs). Old papers still render theirs.
- [x] Opportunities & Events removed from the paper (sources, editor, writer, code). Fetcher left running.
- [x] Cards: section tag on lead/front, `where` chip, country in headline, one line of background for sagas.
- [x] Money: `hq` (company location) when the article says it.
- [x] Ask ChatGPT/Claude/Copy: headline + link + summary only.
- [x] Feedback button: no bad label, clipboard backup, same-tab on phones; votes carry headlines; fold writes
      "recently liked/disliked" lines.
- [x] Intro skater: one size.
- [x] Tests (63 pass), dry run of fetch + ranking with the new sources, page checked on new and old papers.
- [x] v12.1: rounded figures are not updates (editor prompt).
- [x] v12.1: "Other takeaways" restored, 0-3 with a `context` line; none on SEEN stories; no repeat within 3 papers.
- [x] v12.1: Sunday recap "The Week" / last Sunday "The Month" (`add_recap`, optional call). Layout checked
      with sample data; real model output not yet seen (first run Sun 6 Dec 2026).
- [x] v12.1: monthly scorecard script + `monthly.yml` (1st of month, opens an issue) + `docs/MONTHLY_REVIEW.md`.
- [x] v12.1: back-to-top skater label + roll-off exit (checked in browser, desktop and 375px).
- [x] v12.1 tests: `tests/test_v12.py` (68 pass in total).
- [ ] After merge: watch 3 papers (breadth mix, Rajasthan quality, Sport quality, thread rests, no repeats).
- [ ] Check the first weekly recap (6 Dec): storylines not merging unrelated cards, quiz answers correct.

## Watch list (first week)
- Rajasthan query noise (legal-news sites, retail openings). Tighten the query if >1 weak pick a day.
- Sport is cricket-heavy by source; fine if the editor picks only what matters.
- The tech cap trims section cards only; if the editor still fills the front page with AI, tighten the prompt.
- Editor input was ~16k tokens in the dry run (limit ~40k).

## Ideas not built (owner to decide)
1. A separate "Opportunities" product (weekly digest from Unstop/Luma/Opportunity Desk, its own page).
2. A 2-minute "Today in 5 lines" at the very top for busy mornings.
3. ~~A monthly self-audit script~~ (built in v12.1: `scripts/monthly_check.py`).

## Recap research pass (30 Nov 2026, before go-live)
Checked against Economist "The world this week", Finshots Weekly, Axios Sunday, Guardian/NYT/HT news quizzes,
and retrieval-practice studies (Roediger & Butler 2011; Adesope 2017 meta-analysis; Smith & Karpicke 2014;
Cognitive Research 2023 news-quiz study; Reuters Institute DNR 2025 on news fatigue). The design held
(lead first, fixed order, ~5 min, quiz with tap-to-reveal, 3/5 questions). Prompt refined: storylines state
the net change (not the headline again); numbers prefer a before/after pair; quiz asks for recall
(figure, name, cause) and the answer carries one clause on why it matters.
Idea not built (owner to decide): "Last week's watch list": check last Sunday's "Coming up" items against
what happened (a small scorecard).
