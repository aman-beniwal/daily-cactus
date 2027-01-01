"""Checks that only mean something on a GitHub machine (full internet). Run by tests.yml on
claude/* branches; prints, commits nothing, never fails the build.
  1. Google refused on purpose -> hand-over -> repair, as in the rescue job
  2. every Google search in Bing form   3. Crossref dates   4. source doctor routes"""
import datetime
import json
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import yaml  # noqa: E402

import fetch_feeds as ff  # noqa: E402
import fetch_selected as fs  # noqa: E402
import source_doctor as sd  # noqa: E402


def stats():
    d = json.loads(ff.OUT.read_text())
    return d["stats"], [(f["url"][:70], f["error"], f["route"]) for f in d["failed_feeds"]], len(d["repaired_feeds"])


out = tempfile.mktemp()
t = datetime.datetime.now()
subprocess.run([sys.executable, "scripts/fetch_feeds.py"], cwd=ROOT, env={**os.environ, "DC_FORCE_REFUSAL": "1", "GITHUB_OUTPUT": out},
               stdout=subprocess.DEVNULL)
print("1a forced refusal:", open(out).read().strip() if os.path.exists(out) else "NO rescue flag", stats()[0], datetime.datetime.now() - t)
t = datetime.datetime.now()
subprocess.run([sys.executable, "scripts/fetch_feeds.py", "--repair"], cwd=ROOT, env={**os.environ, "GITHUB_OUTPUT": out}, stdout=subprocess.DEVNULL)
print("1b after repair:", *stats(), datetime.datetime.now() - t)

now = datetime.datetime.now(datetime.timezone.utc)
jobs = ff.jobs_from(yaml.safe_load(ff.SOURCES.read_text()), now, {})
for j in jobs:
    if ff.is_google(j["url"]):
        q = ff.bing_queries(j["url"])
        got = ff.bing_entries(q, j["url"], j["cutoff"], pause=0.5)
        print(f"2 {j['slug']:16} {len(got):3} from {len(q)} queries | {q[0][:60]} | {got[0]['title'][:60] if got else '-'}")

for doi in ("10.1152/japplphysiol.00276.2025", "10.1038/s41586-020-2649-2"):
    print("3", doi, fs.crossref_date(doi), "old:", fs.old_study_date(f"see {doi} ", now.date().isoformat()))

for j in jobs:
    if any(k in j["url"] for k in ("fiercebiotech", "explained", "theprint")):
        for r in sd.routes(j["url"]):
            x = {**j, "cutoff": now - datetime.timedelta(days=7)}
            ff.read_feed(x, {j["url"]: r}, ff.Google())
            print("4", j["url"][:60], str(r)[:70], x["status"], len(x["entries"]))
