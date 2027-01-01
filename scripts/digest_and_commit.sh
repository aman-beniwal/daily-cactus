#!/usr/bin/env bash
# v13: everything after the feeds are in: digest, markets, commit. Called by both the normal
# fetch job and the rescue job in fetch.yml, so the two can never drift apart.
# Writes broken=1 to GITHUB_OUTPUT when the digest is broken or empty (-> health issue).
set -u
python scripts/build_digest.py 2>&1 | tee digest_output.log
if [ "${PIPESTATUS[0]}" != "0" ] || grep -q -e DIGEST_EMPTY -e DEDUP_BROKEN digest_output.log; then
  echo "broken=1" >> "${GITHUB_OUTPUT:-/dev/null}"
fi
# B5: zero-token; a market-fetch failure just means no markets bar today.
python scripts/fetch_markets.py || echo "markets fetch failed, continuing"
set -e
git config user.name  "Daily Cactus Bot"
git config user.email "bot@dailycactus.local"
git add feeds/latest.json feeds/digest.json feeds/digest_lean.json feeds/refs.json feeds/refs/ feeds/markets.json \
  feeds/feed_stats.jsonl feeds/opportunities.json feeds/shortlist_log.jsonl feeds/source_health.jsonl
git diff --staged --quiet || git commit -m "Fetch feeds $(date -u +%Y-%m-%dT%H:%MZ)"
git push
