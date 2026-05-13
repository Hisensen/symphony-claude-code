#!/usr/bin/env python3
"""linear.py — small Linear GraphQL helper for the symphony skill.

Usage:
    linear.py create <path-to-issues.json>
        # JSON: [{"title": "...", "description": "..."}, ...]
        # Prints created identifiers (one per line).

    linear.py wait <id1>,<id2>,...  [--timeout=600] [--interval=5]
        # Blocks until every identifier is in a terminal state. Prints final state.
        # Exits 0 on all-done, non-zero on timeout.

    linear.py list  [--state=Todo,In\\ Progress,Done]
        # Lists all issues in the configured project (filtered by states if given).

Reads LINEAR_API_KEY from the env, falling back to
${SYMPHONY_DIR}/.env (default /Users/macbookpro/Desktop/claude_project/claude-symphony/.env).
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

# ---- defaults (override via env if needed) ----
SYM_DIR  = os.environ.get("SYMPHONY_DIR",
                          "/Users/macbookpro/Desktop/claude_project/claude-symphony")
TEAM_ID  = os.environ.get("SYMPHONY_TEAM_ID",    "d4f747c7-03a7-4861-ab7b-2dc70743ec68")
PROJ_ID  = os.environ.get("SYMPHONY_PROJ_ID",    "dc87be92-a5b3-4552-8fdc-8795c5f8567d")
PROJ_SLUG= os.environ.get("SYMPHONY_PROJ_SLUG",  "6d059aeb3545")
TODO_SID = os.environ.get("SYMPHONY_TODO_SID",   "53f7b5b7-7cc3-45f9-a125-6d39aaf6d722")
TERMINAL = set(os.environ.get("SYMPHONY_TERMINAL",
                              "Done,Canceled,Cancelled,Duplicate,Closed").split(","))
ENDPOINT = "https://api.linear.app/graphql"


def load_api_key():
    k = os.environ.get("LINEAR_API_KEY", "").strip()
    if k:
        return k
    env_path = os.path.join(SYM_DIR, ".env")
    if os.path.exists(env_path):
        for line in open(env_path):
            m = re.match(r"\s*LINEAR_API_KEY\s*=\s*(.+?)\s*$", line)
            if m:
                return m.group(1).strip().strip('"').strip("'")
    sys.exit("FATAL: LINEAR_API_KEY not set and not found in %s/.env" % SYM_DIR)


def gql(query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(
        ENDPOINT, data=body,
        headers={"Content-Type": "application/json", "Authorization": load_api_key()},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            payload = json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit("Linear HTTP %d: %s" % (e.code, e.read().decode(errors='replace')[:300]))
    if payload.get("errors"):
        sys.exit("Linear GraphQL errors: %s" % payload["errors"])
    return payload["data"]


# ---------- subcommands ----------
def cmd_create(args):
    if not args:
        sys.exit("usage: linear.py create <issues.json>")
    spec_path = args[0]
    issues = json.load(open(spec_path))
    if not isinstance(issues, list):
        sys.exit("issues.json must be a top-level JSON array")
    M = """mutation($t:String!,$d:String!,$team:String!,$proj:String!,$state:String!){
      issueCreate(input:{ teamId:$team, projectId:$proj, stateId:$state, title:$t, description:$d }){
        success issue { id identifier title } } }"""
    created_ids = []
    for spec in issues:
        title = spec["title"]
        desc  = spec.get("description", "")
        d = gql(M, {"t": title, "d": desc, "team": TEAM_ID, "proj": PROJ_ID, "state": TODO_SID})
        issue = d["issueCreate"]["issue"]
        created_ids.append(issue["identifier"])
        print("%s\t%s" % (issue["identifier"], title), file=sys.stderr)
    # stdout: just identifiers, space-separated and newline-separated (easy to capture)
    print(" ".join(created_ids))


def cmd_wait(args):
    if not args:
        sys.exit("usage: linear.py wait <id1>,<id2>,... [--timeout=600] [--interval=5]")
    idents = [s.strip() for s in args[0].split(",") if s.strip()]
    timeout  = float(_kw(args[1:], "--timeout",  "600"))
    interval = float(_kw(args[1:], "--interval", "5"))
    start = time.time()
    Q = """query($idents:[String!]){ issues(filter:{ identifier:{in:$idents} }){
            nodes { identifier state{name} } } }"""
    last_print = {}
    while True:
        d = gql(Q, {"idents": idents})
        states = {n["identifier"]: n["state"]["name"] for n in d["issues"]["nodes"]}
        # Print transitions to stderr so the caller sees progress
        for k, v in states.items():
            if last_print.get(k) != v:
                print("[%5.1fs] %s -> %s" % (time.time()-start, k, v), file=sys.stderr)
                last_print[k] = v
        if all(states.get(i) in TERMINAL for i in idents):
            for i in idents:
                print("%s\t%s" % (i, states.get(i, "MISSING")))
            return
        if time.time() - start > timeout:
            for i in idents:
                print("%s\t%s" % (i, states.get(i, "MISSING")))
            sys.exit("TIMEOUT after %.0fs" % timeout)
        time.sleep(interval)


def cmd_list(args):
    states_filter = _kw(args, "--state", None)
    Q = """query($slug:String!){ issues(filter:{ project:{ slugId:{eq:$slug} } }, orderBy:createdAt){
            nodes { identifier title state{name} } } }"""
    d = gql(Q, {"slug": PROJ_SLUG})
    for n in d["issues"]["nodes"]:
        s = n["state"]["name"]
        if states_filter and s not in states_filter.split(","):
            continue
        print("%s\t%s\t%s" % (n["identifier"], s, n["title"]))


def _kw(args, key, default):
    for a in args:
        if a.startswith(key + "="):
            return a[len(key)+1:]
    return default


CMDS = {"create": cmd_create, "wait": cmd_wait, "list": cmd_list}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in CMDS:
        sys.exit("usage: linear.py {create|wait|list} ...")
    CMDS[sys.argv[1]](sys.argv[2:])
