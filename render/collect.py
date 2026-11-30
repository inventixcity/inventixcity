#!/usr/bin/env python3
"""Gather the live numbers the panels show and write them to data.json.

Public data only: CI status and stars of public repos, this week's milestone progress, the state
of tracked issues, and a health ping of the exam-system API. Any request that fails is recorded
as unknown instead of failing the render.
"""
import datetime
import json
import os
import sys
import time
import urllib.request

OWNER = "inventixcity"
PUBLIC = ["inventixVM", "ML-Framework", "inventixdb", "exam-system", "404-debug", "toralizer"]
HEALTH_URL = "https://invigil-api.onrender.com/healthz"

# Two repositories per week; the next week keeps one and swaps the other.
WEEKS = [
    ("2026-11-30", "Week 1", ["ML-Framework", "inventixVM"]),
    ("2026-12-07", "Week 2", ["inventixVM", "inventixdb"]),
    ("2026-12-14", "Week 3", ["inventixdb", "404-debug"]),
    ("2026-12-21", "Week 4", ["404-debug", "exam-system"]),
    ("2026-12-28", "Week 5", ["exam-system", "hidayah"]),
    ("2027-01-04", "Week 6", ["hidayah", "blushene"]),
    ("2027-01-11", "Week 7", ["blushene", "inventix-heart-disease-analytics"]),
    ("2027-01-18", "Week 8", ["inventix-heart-disease-analytics", "ML-Framework"]),
]


def api(path):
    req = urllib.request.Request(f"https://api.github.com/{path}", headers={
        "Accept": "application/vnd.github+json", "User-Agent": "profile-render"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def safe(fn, default=None):
    try:
        return fn()
    except Exception as e:  # network, rate limit, missing repo: show unknown, keep rendering
        print(f"warning: {e}", file=sys.stderr)
        return default



# Notebooks store outputs (images, tables) as text, so their byte counts swamp real source.
NOT_SOURCE = {"Jupyter Notebook", "HTML", "CSS", "EJS"}

STATS_QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests(states: MERGED) { totalCount }
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100) {
      totalCount
      nodes { stargazerCount languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
  }
}"""


def graphql(query, variables):
    req = urllib.request.Request("https://api.github.com/graphql", method="POST",
                                 data=json.dumps({"query": query, "variables": variables}).encode(),
                                 headers={"User-Agent": "profile-render", "Content-Type": "application/json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if out.get("errors"):
        raise RuntimeError(out["errors"][0].get("message"))
    return out["data"]


def stats():
    u = graphql(STATS_QUERY, {"login": OWNER})["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]][-26:]
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    current = 0
    for d in reversed(days):
        if d["contributionCount"]:
            current += 1
        elif current or d is not days[-1]:  # today may still be empty
            break
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name in NOT_SOURCE:
                continue
            langs.setdefault(name, {"bytes": 0, "color": e["node"]["color"]})["bytes"] += e["size"]
    total = sum(v["bytes"] for v in langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1]["bytes"])
    return {
        "contributions": cal["totalContributions"],
        "weekly": weekly,
        "weeks_end": cal["weeks"][-1]["contributionDays"][-1]["date"],
        "longest_streak": longest,
        "current_streak": current,
        "prs_merged": u["pullRequests"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in u["repositories"]["nodes"]),
        "public_repos": u["repositories"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "languages": [{"name": k, "share": v["bytes"] / total, "color": v["color"]} for k, v in top[:6]],
    }


def seeds():
    url = f"https://raw.githubusercontent.com/{OWNER}/{OWNER}/seeds/seeds/index.json"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "profile-render"}), timeout=20) as r:
        entries = json.load(r)
    visitors = [e for e in entries if e["user"].lower() != OWNER]  # my own test runs are not visitors
    return {"total": len(visitors), "recent": visitors[-4:][::-1]}

def ci_status(repo):
    runs = api(f"repos/{OWNER}/{repo}/actions/runs?branch=main&status=completed&per_page=1")["workflow_runs"]
    return runs[0]["conclusion"] if runs else "none"


def week_for(day):
    current = None
    for start, label, repos in WEEKS:
        if datetime.date.fromisoformat(start) <= day:
            current = (datetime.date.fromisoformat(start), label, repos)
    return current


def milestone(repo, label):
    for m in api(f"repos/{OWNER}/{repo}/milestones?state=all&per_page=50"):
        if m["title"] == label:
            issues = api(f"repos/{OWNER}/{repo}/issues?milestone={m['number']}&state=all&per_page=50")
            issues = [i for i in issues if "pull_request" not in i]
            # Milestone counters include pull requests; count issues only.
            return {
                "closed": sum(i["state"] == "closed" for i in issues), "total": len(issues),
                "issues": [{"number": i["number"], "title": i["title"], "state": i["state"]}
                           for i in sorted(issues, key=lambda i: i["number"])],
            }
    return None


def health():
    start = time.monotonic()
    req = urllib.request.Request(HEALTH_URL, headers={"User-Agent": "profile-render"})
    # Free hosting sleeps; the first request may wake it, so measure a second one.
    for attempt in range(2):
        start = time.monotonic()
        with urllib.request.urlopen(req, timeout=60) as r:
            status = r.status
    return {"status": status, "ms": round((time.monotonic() - start) * 1000)}


def main(out, day=None):
    day = datetime.date.fromisoformat(day) if day else datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=5))).date()
    data = {"day": day.isoformat(), "repos": {}, "week": None}
    for repo in PUBLIC:
        info = safe(lambda: api(f"repos/{OWNER}/{repo}"), {})
        data["repos"][repo] = {
            "stars": info.get("stargazers_count"),
            "ci": safe(lambda: ci_status(repo)),
        }
    current = week_for(day)
    if current:
        start, label, repos = current
        data["week"] = {
            "label": label, "start": start.isoformat(), "end": (start + datetime.timedelta(days=6)).isoformat(),
            # Private repos are named but their milestones are not readable with this token.
            "repos": [{"name": r, "public": r in PUBLIC, "milestone": safe(lambda: milestone(r, label)) if r in PUBLIC else None}
                      for r in repos],
        }
    data["db_split"] = safe(lambda: api(f"repos/{OWNER}/inventixdb/issues/1")["state"])
    data["exam_health"] = safe(health)
    data["stats"] = safe(stats)
    data["seeds"] = safe(seeds, {"total": 0, "recent": []})
    with open(out, "w") as f:
        json.dump(data, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
