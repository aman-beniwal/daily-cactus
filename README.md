# The Daily Cactus 🌵

A personal morning newspaper that makes itself. Every night GitHub Actions
collects the news, two Claude calls pick and write the stories, and code checks
and publishes the paper to GitHub Pages. No laptop, no server.

**Read it:** https://aman-beniwal.github.io/daily-cactus/

## How it works

```
Fetch + rank (free code)  ->  Editor (Claude)  ->  Full text (free code)  ->  Writer (Claude)  ->  Checks + publish (free code)
```

| Step | Where |
|---|---|
| Fetch ~90 feeds, remove repeats, rank | `.github/workflows/fetch.yml`, `scripts/build_digest.py` |
| Pick and write the paper | `.github/workflows/newsroom.yml`, `scripts/newsroom.py`, `prompts/` |
| Check and publish | `.github/workflows/publish.yml`, `scripts/assemble_edition.py` |
| The page | `site/` |
| Alarms (missing paper, workflow changes, token expiry) | `watchdog.yml`, `guard.yml` |

## Where to read more

| File | For |
|---|---|
| `HANDBOOK.md` | Setup, daily operation, security, status. Start here. |
| `CLAUDE.md` | Short rules for Claude when working on this repo. |
| `EDITORIAL_STANDARDS.md` | How stories are judged and picked. |
| `docs/` | Plans and design notes; `docs/archive/` is old history. |
