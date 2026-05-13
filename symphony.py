#!/usr/bin/env python3
"""
claude-symphony — a minimal Symphony-style orchestrator that uses Claude Code
(`claude -p`) as the coding agent instead of Codex.

Modeled on the OpenAI Symphony SPEC (https://github.com/openai/symphony/blob/main/SPEC.md):
  - Polls a Linear project for issues in configured "active" states.
  - Creates an isolated git workspace per issue (reused across runs).
  - Runs lifecycle hooks (after_create / before_run / after_run / before_remove).
  - Launches a coding agent in the workspace with a rendered prompt.
  - Tracks issue state; when an issue moves to a terminal state, stops the agent
    and cleans up its workspace.

This is prototype/demo software. Not hardened. Run it against throwaway repos.

Usage:
    LINEAR_API_KEY=lin_api_xxx python3 symphony.py ./WORKFLOW.md
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

# --------------------------------------------------------------------------- #
# tiny YAML-subset parser (no third-party deps)
#   supports: nested mappings (indentation), block sequences ("- item"),
#   scalars (str/int/bool/null, quoted strings, $VARs), literal block scalars
#   ("key: |"), and full-line "#" comments. That's all WORKFLOW.md needs.
# --------------------------------------------------------------------------- #
def _scalar(s):
    s = s.strip()
    if s == "" or s in ("null", "~", "Null", "NULL"):
        return None
    if s in ("true", "True", "TRUE"):
        return True
    if s in ("false", "False", "FALSE"):
        return False
    if (len(s) >= 2) and ((s[0] == s[-1] == '"') or (s[0] == s[-1] == "'")):
        return s[1:-1]
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    return s


def _strip_inline_comment(s):
    s = s.strip()
    if s[:1] in ('"', "'"):
        q = s[0]
        end = s.find(q, 1)
        return s[: end + 1] if end != -1 else s
    return s.split("#", 1)[0].rstrip() if "#" in s else s


def parse_yaml_subset(text):
    lines = text.split("\n")
    pos = [0]

    def at_end():
        return pos[0] >= len(lines)

    def skip_noise():
        while not at_end():
            raw = lines[pos[0]]
            if raw.strip() == "" or raw.lstrip().startswith("#"):
                pos[0] += 1
            else:
                return

    def parse_block(min_indent):
        result = None
        while True:
            skip_noise()
            if at_end():
                break
            raw = lines[pos[0]]
            indent = len(raw) - len(raw.lstrip(" "))
            if indent < min_indent:
                break
            line = raw.strip()
            if line.startswith("- "):
                if result is None:
                    result = []
                if not isinstance(result, list):
                    break
                pos[0] += 1
                result.append(_scalar(_strip_inline_comment(line[2:])))
                continue
            if ":" not in line:
                pos[0] += 1
                continue
            key, _, val = line.partition(":")
            key, val = key.strip(), val.strip()
            pos[0] += 1
            if result is None:
                result = {}
            if val in ("|", "|-", ">", ">-", "|+"):
                block, base = [], None
                while not at_end():
                    bl = lines[pos[0]]
                    if bl.strip() == "":
                        block.append("")
                        pos[0] += 1
                        continue
                    bi = len(bl) - len(bl.lstrip(" "))
                    if bi <= indent:
                        break
                    if base is None:
                        base = bi
                    block.append(bl[base:] if len(bl) >= base else bl.lstrip(" "))
                    pos[0] += 1
                while block and block[-1] == "":
                    block.pop()
                joined = "\n".join(block)
                result[key] = joined + ("\n" if val.startswith("|") and not val.endswith("-") else "")
            elif val == "":
                result[key] = parse_block(indent + 1)
            else:
                result[key] = _scalar(_strip_inline_comment(val))
        return result if result is not None else {}

    return parse_block(0)


# --------------------------------------------------------------------------- #
# logging
# --------------------------------------------------------------------------- #
_log_lock = threading.Lock()


def log(msg, level="INFO"):
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    with _log_lock:
        print(f"{ts} [{level}] {msg}", flush=True)


# --------------------------------------------------------------------------- #
# config (WORKFLOW.md = YAML front matter + Markdown prompt body)
# --------------------------------------------------------------------------- #
class Config:
    def __init__(self, workflow_path: Path):
        text = workflow_path.read_text()
        m = re.match(r"\s*---\s*\n(.*?)\n---\s*\n(.*)", text, re.S)
        if not m:
            raise ValueError("WORKFLOW.md must start with a YAML front-matter block delimited by '---'")
        front = parse_yaml_subset(m.group(1)) or {}
        self.prompt_template = m.group(2).strip()
        self.workflow_dir = workflow_path.resolve().parent

        tracker = front.get("tracker", {}) or {}
        self.tracker_kind = tracker.get("kind", "linear")
        self.endpoint = tracker.get("endpoint", "https://api.linear.app/graphql")
        self.api_key = self._resolve_env(tracker.get("api_key", "$LINEAR_API_KEY"))
        self.project_slug = tracker.get("project_slug")
        self.active_states = tracker.get("active_states", ["Todo", "In Progress"])
        self.terminal_states = tracker.get(
            "terminal_states", ["Closed", "Cancelled", "Canceled", "Duplicate", "Done"]
        )

        polling = front.get("polling", {}) or {}
        self.interval_ms = int(polling.get("interval_ms", 30000))

        workspace = front.get("workspace", {}) or {}
        root = self._resolve_env(workspace.get("root", str(Path("/tmp") / "symphony_workspaces")))
        root_path = Path(os.path.expanduser(root))
        if not root_path.is_absolute():
            root_path = (self.workflow_dir / root_path).resolve()
        self.workspace_root = root_path

        hooks = front.get("hooks", {}) or {}
        self.hook_after_create = hooks.get("after_create")
        self.hook_before_run = hooks.get("before_run")
        self.hook_after_run = hooks.get("after_run")
        self.hook_before_remove = hooks.get("before_remove")
        self.hook_timeout_ms = int(hooks.get("timeout_ms", 60000))

        agent = front.get("agent", {}) or {}
        self.max_concurrent = int(agent.get("max_concurrent_agents", 10))
        self.max_attempts = int(agent.get("max_turns", 8))  # reused as "max attempts per issue"
        self.agent_command = agent.get("command", "claude -p")
        self.agent_model = agent.get("model")  # optional
        self.agent_skip_perms = bool(agent.get("dangerously_skip_permissions", True))
        self.agent_timeout_ms = int(agent.get("timeout_ms", 900000))  # 15 min
        # if true, after a successful agent run that produced a new commit, the
        # daemon itself moves the issue to `auto_done_state` (belt-and-braces so
        # the demo terminates even if the agent forgets).
        self.auto_done = bool(agent.get("auto_done", True))
        self.auto_done_state = agent.get("auto_done_state", "Done")

        # validation
        if self.tracker_kind != "linear":
            raise ValueError(f"unsupported tracker kind: {self.tracker_kind!r} (only 'linear')")
        if not self.api_key:
            raise ValueError("Linear API key missing (set LINEAR_API_KEY or tracker.api_key)")
        if not self.project_slug:
            raise ValueError("tracker.project_slug is required for tracker.kind=linear")

    @staticmethod
    def _resolve_env(val):
        if isinstance(val, str) and val.startswith("$"):
            return os.environ.get(val[1:], "")
        return val


# --------------------------------------------------------------------------- #
# Linear GraphQL client (stdlib only)
# --------------------------------------------------------------------------- #
class Linear:
    def __init__(self, endpoint, api_key):
        self.endpoint = endpoint
        self.api_key = api_key

    def _gql(self, query, variables=None):
        body = json.dumps({"query": query, "variables": variables or {}}).encode()
        req = urllib.request.Request(
            self.endpoint,
            data=body,
            headers={"Content-Type": "application/json", "Authorization": self.api_key},
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                payload = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Linear HTTP {e.code}: {e.read().decode(errors='replace')[:300]}")
        if payload.get("errors"):
            raise RuntimeError(f"Linear GraphQL errors: {payload['errors']}")
        return payload["data"]

    def fetch_candidates(self, project_slug, active_states):
        """Issues in `active_states` within the project. Includes blockers."""
        query = """
        query($slug:String!, $after:String) {
          issues(
            first: 50, after: $after,
            filter: { project: { slugId: { eq: $slug } } }
          ) {
            pageInfo { hasNextPage endCursor }
            nodes {
              id identifier title description url priority createdAt
              state { name type }
              labels { nodes { name } }
              inverseRelations {
                nodes { type issue { id identifier state { name type } } }
              }
            }
          }
        }"""
        out = []
        after = None
        while True:
            data = self._gql(query, {"slug": project_slug, "after": after})
            conn = data["issues"]
            for n in conn["nodes"]:
                if n["state"]["name"] not in active_states:
                    continue
                blockers = [
                    {
                        "id": r["issue"]["id"],
                        "identifier": r["issue"]["identifier"],
                        "state": r["issue"]["state"]["name"],
                        "state_type": r["issue"]["state"]["type"],
                    }
                    for r in n.get("inverseRelations", {}).get("nodes", [])
                    if r.get("type") == "blocks"
                ]
                out.append(
                    {
                        "id": n["id"],
                        "identifier": n["identifier"],
                        "title": n["title"],
                        "description": n.get("description") or "",
                        "url": n["url"],
                        "priority": n.get("priority") or 0,
                        "created_at": n["createdAt"],
                        "state": n["state"]["name"],
                        "labels": [l["name"] for l in n.get("labels", {}).get("nodes", [])],
                        "blockers": blockers,
                    }
                )
            if conn["pageInfo"]["hasNextPage"]:
                after = conn["pageInfo"]["endCursor"]
            else:
                break
        return out

    def refresh_states(self, issue_ids):
        if not issue_ids:
            return {}
        query = """
        query($ids:[ID!]!) {
          issues(filter: { id: { in: $ids } }) {
            nodes { id state { name type } }
          }
        }"""
        data = self._gql(query, {"ids": issue_ids})
        return {n["id"]: n["state"]["name"] for n in data["issues"]["nodes"]}

    def _team_state_id(self, issue_id, state_name):
        data = self._gql(
            """query($id:String!){ issue(id:$id){ team { states { nodes { id name } } } } }""",
            {"id": issue_id},
        )
        for s in data["issue"]["team"]["states"]["nodes"]:
            if s["name"] == state_name:
                return s["id"]
        return None

    def move_to_state(self, issue_id, state_name):
        sid = self._team_state_id(issue_id, state_name)
        if not sid:
            raise RuntimeError(f"no workflow state named {state_name!r} on issue's team")
        self._gql(
            """mutation($id:String!,$sid:String!){ issueUpdate(id:$id, input:{ stateId:$sid }){ success } }""",
            {"id": issue_id, "sid": sid},
        )

    def add_comment(self, issue_id, body):
        self._gql(
            """mutation($id:String!,$b:String!){ commentCreate(input:{ issueId:$id, body:$b }){ success } }""",
            {"id": issue_id, "b": body},
        )


# --------------------------------------------------------------------------- #
# hooks
# --------------------------------------------------------------------------- #
def run_hook(name, script, cwd: Path, env, timeout_ms, fatal=False):
    """Run a workspace lifecycle hook. Returns True on success, False on failure.
    `fatal` is informational only (the caller decides what to do on failure)."""
    if not script:
        return True
    log(f"[{cwd.name}] running hook {name}")
    try:
        r = subprocess.run(
            ["/bin/bash", "-lc", script],
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_ms / 1000.0,
        )
        if r.returncode != 0:
            tail = (r.stdout + r.stderr).strip()[-500:]
            log(f"[{cwd.name}] hook {name} exited {r.returncode}: {tail}", "WARN")
            return False
        return True
    except subprocess.TimeoutExpired:
        log(f"[{cwd.name}] hook {name} timed out", "WARN")
        return False
    except Exception as e:
        log(f"[{cwd.name}] hook {name} error: {e}", "WARN")
        return False


# --------------------------------------------------------------------------- #
# workspace
# --------------------------------------------------------------------------- #
def sanitize(identifier):
    return re.sub(r"[^A-Za-z0-9]+", "_", identifier).strip("_") or "issue"


class Workspaces:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.root = cfg.workspace_root
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, issue):
        return self.root / sanitize(issue["identifier"])

    def ensure(self, issue, env):
        path = self.path_for(issue)
        is_new = not path.exists()
        if is_new:
            path.mkdir(parents=True)
            ok = run_hook("after_create", self.cfg.hook_after_create, path, env,
                          self.cfg.hook_timeout_ms, fatal=True)
            if not ok:
                # failure aborts workspace creation
                shutil.rmtree(path, ignore_errors=True)
                raise RuntimeError("after_create hook failed; workspace creation aborted")
        return path, is_new

    def remove(self, issue, env):
        path = self.path_for(issue)
        if path.exists():
            run_hook("before_remove", self.cfg.hook_before_remove, path, env,
                     self.cfg.hook_timeout_ms, fatal=False)
            shutil.rmtree(path, ignore_errors=True)


# --------------------------------------------------------------------------- #
# git helpers
# --------------------------------------------------------------------------- #
def git_head(path: Path):
    try:
        r = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def git_log_since(path: Path, base):
    if not base:
        return ""
    try:
        r = subprocess.run(["git", "-C", str(path), "log", "--oneline", f"{base}..HEAD"],
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip()
    except Exception:
        return ""


# --------------------------------------------------------------------------- #
# agent (Claude Code in print mode)
# --------------------------------------------------------------------------- #
def render_prompt(template, issue, attempt):
    ctx = {
        "issue.identifier": issue["identifier"],
        "issue.title": issue["title"],
        "issue.description": issue["description"],
        "issue.url": issue["url"],
        "issue.state": issue["state"],
        "issue.labels": ", ".join(issue["labels"]),
        "attempt": str(attempt) if attempt else "",
    }
    out = template
    # very small {% if issue.description %}...{% else %}...{% endif %} support
    def if_block(m):
        cond_var, if_body, else_body = m.group(1), m.group(2), m.group(3) or ""
        val = ctx.get(cond_var.strip(), "")
        return if_body if val else else_body
    out = re.sub(r"{%\s*if\s+([\w.]+)\s*%}(.*?)(?:{%\s*else\s*%}(.*?))?{%\s*endif\s*%}",
                 if_block, out, flags=re.S)
    for k, v in ctx.items():
        out = out.replace("{{ " + k + " }}", v).replace("{{" + k + "}}", v)
    return out.strip()


def run_agent(cfg: Config, issue, ws_path: Path, attempt, env, logs_dir: Path):
    prompt = render_prompt(cfg.prompt_template, issue, attempt)
    cmd = cfg.agent_command.split() + [prompt, "--output-format", "json"]
    if cfg.agent_skip_perms:
        cmd.append("--dangerously-skip-permissions")
    if cfg.agent_model:
        cmd += ["--model", cfg.agent_model]
    log_path = logs_dir / f"{sanitize(issue['identifier'])}.attempt{attempt or 1}.log"
    log(f"[{issue['identifier']}] launching agent (attempt {attempt or 1}) -> {log_path.name}")
    with open(log_path, "w") as lf:
        lf.write(f"# cmd: {' '.join(cmd[:-3] + ['<prompt>'] + cmd[-2:])}\n# cwd: {ws_path}\n\n--- PROMPT ---\n{prompt}\n\n--- OUTPUT ---\n")
        lf.flush()
        try:
            r = subprocess.run(cmd, cwd=str(ws_path), env=env,
                               capture_output=True, text=True,
                               timeout=cfg.agent_timeout_ms / 1000.0)
        except subprocess.TimeoutExpired:
            lf.write("\n[TIMEOUT]\n")
            log(f"[{issue['identifier']}] agent timed out", "WARN")
            return False, "timed out", log_path
        lf.write(r.stdout)
        if r.stderr:
            lf.write("\n--- STDERR ---\n" + r.stderr)
    # parse the JSON result from `claude -p --output-format json`
    result_text, is_error = "", r.returncode != 0
    try:
        obj = json.loads(r.stdout)
        result_text = obj.get("result", "") or ""
        if obj.get("is_error"):
            is_error = True
        if obj.get("total_cost_usd") is not None:
            log(f"[{issue['identifier']}] agent cost ${obj['total_cost_usd']:.4f}, "
                f"turns={obj.get('num_turns')}")
    except Exception:
        result_text = (r.stdout or "").strip()[-400:]
    ok = not is_error
    log(f"[{issue['identifier']}] agent finished (exit={r.returncode}, ok={ok})")
    return ok, result_text, log_path


# --------------------------------------------------------------------------- #
# orchestrator
# --------------------------------------------------------------------------- #
class Run:
    __slots__ = ("issue", "status", "attempts", "future", "ws_path", "base_commit")

    def __init__(self, issue):
        self.issue = issue
        self.status = "Claimed"      # Claimed -> Running -> RetryQueued -> (released/dropped)
        self.attempts = 0
        self.future = None
        self.ws_path = None
        self.base_commit = None


class Orchestrator:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.linear = Linear(cfg.endpoint, cfg.api_key)
        self.ws = Workspaces(cfg)
        self.logs_dir = cfg.workflow_dir / "logs"
        self.logs_dir.mkdir(exist_ok=True)
        self.executor = ThreadPoolExecutor(max_workers=max(1, cfg.max_concurrent))
        self.runs = {}   # issue_id -> Run
        self.env = dict(os.environ)
        self.env["LINEAR_API_KEY"] = cfg.api_key  # so the agent can talk to Linear too
        self._stop = False

    # ----- agent worker (runs in a thread) -----
    def _work(self, issue_id):
        run = self.runs[issue_id]
        issue = run.issue
        try:
            ws_path, is_new = self.ws.ensure(issue, self.env)
            run.ws_path = ws_path
            if run.base_commit is None:
                run.base_commit = git_head(ws_path)
            if not run_hook("before_run", self.cfg.hook_before_run, ws_path, self.env,
                            self.cfg.hook_timeout_ms, fatal=True):
                return ("abort", "before_run hook failed", None)
            run.attempts += 1
            ok, result, log_path = run_agent(self.cfg, issue, ws_path, run.attempts, self.env, self.logs_dir)
            run_hook("after_run", self.cfg.hook_after_run, ws_path, self.env,
                     self.cfg.hook_timeout_ms, fatal=False)
            new_commits = git_log_since(ws_path, run.base_commit)
            return ("done" if ok else "failed", result, {"log": str(log_path), "commits": new_commits})
        except Exception as e:
            return ("failed", f"worker exception: {e}", None)

    # ----- one tick of the main loop -----
    def tick(self):
        # 1. reconcile: refresh states of tracked issues; terminal -> stop & clean up
        if self.runs:
            try:
                states = self.linear.refresh_states(list(self.runs.keys()))
            except Exception as e:
                log(f"reconcile: refresh_states failed: {e}", "WARN")
                states = {}
            for iid, st in list(states.items()):
                if iid in self.runs and st in self.cfg.terminal_states:
                    run = self.runs.pop(iid)
                    log(f"[{run.issue['identifier']}] moved to terminal state {st!r}; cleaning up workspace")
                    # (we don't forcibly kill an in-flight agent thread; it'll finish & be ignored)
                    self.ws.remove(run.issue, self.env)

        # 2. drain finished agent futures
        for iid in list(self.runs.keys()):
            run = self.runs.get(iid)
            if not run or run.future is None or not run.future.done():
                continue
            kind, msg, extra = run.future.result()
            run.future = None
            ident = run.issue["identifier"]
            commits = (extra or {}).get("commits", "")
            if kind == "abort":
                log(f"[{ident}] aborted: {msg}", "WARN")
                self.runs.pop(iid, None)
                continue
            if kind == "done":
                if commits:
                    log(f"[{ident}] agent produced commit(s):\n{commits}")
                else:
                    log(f"[{ident}] agent finished but produced no new commit", "WARN")
                # belt & braces: move the issue to a terminal state ourselves
                if self.cfg.auto_done and commits:
                    try:
                        self.linear.move_to_state(iid, self.cfg.auto_done_state)
                        self.linear.add_comment(iid, f"✅ Handled by claude-symphony.\n\nNew commit(s):\n```\n{commits}\n```")
                        log(f"[{ident}] moved issue to {self.cfg.auto_done_state!r}")
                    except Exception as e:
                        log(f"[{ident}] could not move issue to {self.cfg.auto_done_state}: {e}", "WARN")
                # released either way; next reconcile drops it if terminal,
                # otherwise it will be re-picked as a candidate.
                self.runs.pop(iid, None)
                continue
            # failed
            if run.attempts >= self.cfg.max_attempts:
                log(f"[{ident}] giving up after {run.attempts} attempt(s): {msg}", "WARN")
                self.runs.pop(iid, None)
            else:
                log(f"[{ident}] attempt {run.attempts} failed ({msg}); will retry", "WARN")
                run.status = "RetryQueued"

        # 3. fetch candidates and dispatch
        try:
            candidates = self.linear.fetch_candidates(self.cfg.project_slug, self.cfg.active_states)
        except Exception as e:
            log(f"fetch_candidates failed: {e}", "WARN")
            return

        def eligible(issue):
            if issue["state"] in self.cfg.terminal_states:
                return False
            if issue["state"] == "Todo":
                for b in issue["blockers"]:
                    if b.get("state_type") not in ("completed", "canceled"):
                        return False
            return True

        def sort_key(issue):
            pr = issue["priority"] or 999  # Linear 0 == "no priority" -> sort last
            return (pr, issue["created_at"], issue["identifier"])

        candidates = sorted([c for c in candidates if eligible(c)], key=sort_key)

        active_count = sum(1 for r in self.runs.values() if r.future is not None)
        for issue in candidates:
            iid = issue["id"]
            run = self.runs.get(iid)
            if run is None:
                if active_count >= self.cfg.max_concurrent:
                    continue
                run = Run(issue)
                self.runs[iid] = run
                log(f"[{issue['identifier']}] claimed: {issue['title']!r}")
            else:
                # update the issue snapshot; only (re)dispatch if idle and queued
                run.issue = issue
                if run.future is not None or run.status not in ("Claimed", "RetryQueued"):
                    continue
                if active_count >= self.cfg.max_concurrent:
                    continue
            run.status = "Running"
            run.future = self.executor.submit(self._work, iid)
            active_count += 1

    def run_forever(self):
        log(f"claude-symphony starting | project_slug={self.cfg.project_slug} "
            f"active_states={self.cfg.active_states} interval={self.cfg.interval_ms}ms "
            f"max_concurrent={self.cfg.max_concurrent} agent={self.cfg.agent_command!r}")
        log(f"workspace root: {self.cfg.workspace_root}")
        # startup sanity ping
        try:
            n = len(self.linear.fetch_candidates(self.cfg.project_slug, self.cfg.active_states))
            log(f"connected to Linear; {n} candidate issue(s) in active states right now")
        except Exception as e:
            log(f"FATAL: cannot reach Linear: {e}", "ERROR")
            sys.exit(1)

        def _sig(*_):
            self._stop = True
        signal.signal(signal.SIGINT, _sig)
        signal.signal(signal.SIGTERM, _sig)

        while not self._stop:
            try:
                self.tick()
            except Exception as e:
                log(f"tick error: {e}", "ERROR")
            slept = 0.0
            while slept < self.cfg.interval_ms / 1000.0 and not self._stop:
                time.sleep(0.25)
                slept += 0.25
        log("shutting down (waiting for in-flight agents)…")
        self.executor.shutdown(wait=True)
        log("bye.")


def main():
    if len(sys.argv) < 2:
        print("usage: python3 symphony.py <path-to-WORKFLOW.md>", file=sys.stderr)
        sys.exit(2)
    cfg = Config(Path(sys.argv[1]))
    Orchestrator(cfg).run_forever()


if __name__ == "__main__":
    main()
