#!/usr/bin/env python3
"""Visitor seed runs: parse the issue, rate-limit, and write the reply.

  seed.py parse            reads TITLE, BODY, AUTHOR from the environment, prints GITHUB_OUTPUT lines
  seed.py reply RUN ISSUE  prints the markdown comment for a finished run
  seed.py index RUN ISSUE  appends the run to seeds/index.json (in the current directory)

Issue text is untrusted. It only ever reaches this script through environment variables and is
reduced to one integer; nothing from it is echoed back except that integer.
"""
import datetime
import json
import os
import re
import sys
import urllib.request

MAX_SEED = 2**32 - 1
PER_DAY = 3
RAW = "https://raw.githubusercontent.com/inventixcity/inventixcity/seeds/seeds"


def parse_seed(title, body):
    """Return the seed as an int, or None. Accepts the issue form body or a 'seed: N' title."""
    candidates = []
    m = re.search(r"###\s*Seed\s*\n+\s*([^\n]+)", body or "")
    if m:
        candidates.append(m.group(1))
    m = re.fullmatch(r"\s*seed\s*:?\s*(\S+)\s*", title or "", re.IGNORECASE)
    if m:
        candidates.append(m.group(1))
    for raw in candidates:
        raw = raw.strip().replace(",", "").replace("_", "")
        if re.fullmatch(r"[0-9]{1,10}", raw):
            value = int(raw)
            if 1 <= value <= MAX_SEED:
                return value
    return None


def runs_today(author, repo, token):
    """How many seed runs this person has had in the last 24 hours."""
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    url = (f"https://api.github.com/repos/{repo}/issues?labels=seed-run&state=all"
           f"&creator={author}&since={since}&per_page=20")
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}",
                                               "Accept": "application/vnd.github+json", "User-Agent": "seed"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return sum(1 for i in json.load(r) if i["created_at"] >= since)


def cmd_parse():
    seed = parse_seed(os.environ.get("TITLE", ""), os.environ.get("BODY", ""))
    author = os.environ.get("AUTHOR", "")
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", author):
        print("ok=false\nreason=author")
        return
    if seed is None:
        print("ok=false\nreason=seed")
        return
    try:
        if runs_today(author, os.environ["REPO"], os.environ["GH_TOKEN"]) >= PER_DAY:
            print("ok=false\nreason=limit")
            return
    except Exception as e:  # if the check itself fails, still serve the visitor
        print(f"rate check failed: {e}", file=sys.stderr)
    print(f"ok=true\nseed={seed}")


def load_run(path):
    with open(os.path.join(path, "run.json"), encoding="utf-8") as f:
        return json.load(f)


def cmd_reply(run_dir, issue):
    run = load_run(run_dir)
    m = run["metrics"]
    flips = m["grid_flips"]
    changed = {0: "INT8 agreed with FP32 on every one of the 4,096 cells",
               1: "INT8 changed **1** of 4,096 cells"}.get(flips, f"INT8 changed **{flips}** of 4,096 cells")
    print(f"""Trained with seed **{run['seed']}**. {changed}.

<picture><source media="(prefers-color-scheme: dark)" srcset="{RAW}/{issue}-dark.svg"><img alt="Decision map for seed {run['seed']}" src="{RAW}/{issue}-light.svg" width="100%"></picture>

| | FP32 | INT8 |
| --- | --- | --- |
| test accuracy | {m['fp32_test_acc'] * 100:.1f}% | {m['int8_test_acc'] * 100:.1f}% |
| weights | {m['weights_bytes_fp32']:,} B | {m['weights_bytes_int8']:,} B |

ML-Framework trained {m['params']} parameters for {m['epochs']} epochs in {m['train_ms']:.0f} ms, and inventixVM drew {run['vm']['frames']} frames in {run['vm']['instructions']:,} guest instructions. Thanks for trying it.""")


def cmd_index(run_dir, issue, author):
    run = load_run(run_dir)
    path = os.path.join("seeds", "index.json")
    entries = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            entries = json.load(f)
    entries.append({"issue": int(issue), "user": author, "seed": run["seed"],
                    "flips": run["metrics"]["grid_flips"], "date": run["date"]})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries[-200:], f, indent=1)


REASONS = {
    "seed": "I couldn't find a seed in this issue. Use a whole number from 1 to 4294967295, like `seed: 42`.",
    "limit": "That's three seeds in the last 24 hours, which is the daily limit. Try again tomorrow.",
    "author": "This account can't start a run.",
}


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "parse":
        cmd_parse()
    elif cmd == "reply":
        cmd_reply(sys.argv[2], sys.argv[3])
    elif cmd == "index":
        cmd_index(sys.argv[2], sys.argv[3], os.environ["AUTHOR"])
    elif cmd == "reason":
        print(REASONS.get(sys.argv[2], REASONS["seed"]))
