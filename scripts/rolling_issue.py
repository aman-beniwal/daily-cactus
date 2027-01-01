"""One GitHub issue per topic that opens when something is wrong, is edited while it stays
wrong, and closes itself after GREEN_TO_CLOSE good days (v13). GitHub emails the owner when
an issue is opened, not when it is edited, so this is one email per problem.

    python scripts/rolling_issue.py state.json     # {"title","red","body"}
Only the repository's own token is used. Never raises: an alarm must not stop the paper.
"""
import json
import os
import re
import sys
import urllib.request

GREEN_TO_CLOSE = 3
MARK = re.compile(r"<!-- green:(\d+) -->")


def api(method, path, data=None):
    req = urllib.request.Request(
        f"{os.environ.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{os.environ['GITHUB_REPOSITORY']}{path}",
        method=method, data=json.dumps(data).encode() if data is not None else None,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def update(title: str, red: bool, body: str, call=api) -> str:
    mine = next((i for i in call("GET", "/issues?state=open&creator=github-actions%5Bbot%5D&per_page=100") or []
                 if i["title"] == title and "pull_request" not in i), None)
    if red:
        text = body + "\n\n<!-- green:0 -->"
        if mine:
            call("PATCH", f"/issues/{mine['number']}", {"body": text})
            return "updated"
        call("POST", "/issues", {"title": title, "body": text, "labels": ["health"]})
        return "opened"
    if not mine:
        return "fine"
    m = MARK.search(mine.get("body") or "")
    green = int(m.group(1)) + 1 if m else 1
    text = f"{body}\n\n<!-- green:{green} -->"
    call("PATCH", f"/issues/{mine['number']}", {"body": text, **({"state": "closed"} if green >= GREEN_TO_CLOSE else {})})
    return "closed" if green >= GREEN_TO_CLOSE else "recovering"


if __name__ == "__main__":
    try:
        s = json.load(open(sys.argv[1], encoding="utf-8"))
        print(f"{s['title']}: {update(s['title'], s['red'], s['body'])}")
    except Exception as ex:                                      # noqa: BLE001
        print(f"issue step skipped ({ex})")
