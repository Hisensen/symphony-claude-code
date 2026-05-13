---
name: claude_symphony
slug: symphony
version: 0.2.0
description: |
  End-to-end "describe a goal → get a built artifact" workflow using the
  claude-symphony orchestrator. Decompose a high-level goal into independent
  parallel subtasks, push them as Linear issues, the claude-symphony daemon
  dispatches a Claude Code agent per issue in parallel, then merge the outputs
  into a final integrated build under `demo/<name>-final/` and shut down the
  daemon when finished. Fully autonomous — no confirmation gate.
  Use when asked to "用 symphony 做 ...", "/symphony ...", "并行做 ...",
  "拆任务给 agent 跑", or any request that wants the full parallel-orchestration
  pipeline run end-to-end.
triggers:
  - 用 symphony
  - symphony 做
  - /symphony
  - 并行做
  - 拆任务给 agent
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - TaskCreate
  - TaskUpdate
  - TaskStop
  - Monitor
---

# claude_symphony — End-to-end parallel orchestration (autonomous)

You (Claude) are the **main CC orchestrator**. When this skill is invoked, run the
phases below in order. Use `TaskCreate` to surface phases as visible progress.
**There is no confirmation gate** — decide and proceed.

## Configuration (defaults)

| Thing | Value |
| --- | --- |
| `claude-symphony` repo | `/Users/macbookpro/Desktop/claude_project/claude-symphony` |
| Linear team ID | `d4f747c7-03a7-4861-ab7b-2dc70743ec68` (HIS / Hisense) |
| Linear project (default) | `test`, slugId `6d059aeb3545`, projectId `dc87be92-a5b3-4552-8fdc-8795c5f8567d` |
| Linear "Todo" state ID | `53f7b5b7-7cc3-45f9-a125-6d39aaf6d722` |
| Agent model | **the user's default Claude Code model** — do NOT set `agent.model` in WORKFLOW.md (leave it absent so `claude -p` inherits the user's session default; matches the main CC) |
| Default max concurrency | `6` |
| Demo seed bare repo | `claude-symphony/demo/kof.git` (one initial commit, mostly empty `js/`) |
| Output goes to | `claude-symphony/demo/<slug>-final/` |
| API key | `LINEAR_API_KEY` from `claude-symphony/.env` |

All helper scripts in this skill assume those defaults. If user gives a different
target repo or Linear project, swap in their values.

## Helper scripts (in `${CLAUDE_SKILL_DIR}/scripts/`)

- **`daemon.sh status | start | stop`** — manage the claude-symphony daemon.
- **`linear.py create <issues.json>`** — create N Linear issues; prints their identifiers.
- **`linear.py wait <id1,id2,...> [--timeout=600]`** — poll until all issues are in a terminal state. Prints final state per issue.
- **`linear.py list`** — quick status of all issues in the configured project.

Read each script for exact usage before invoking.

---

## Phase 0 — Read goal

The user has given a high-level goal (e.g. "做一个贪吃蛇游戏"). **Do not ask
clarifying questions** unless the goal is literally too vague to design modules
around (less than ~10 chars AND no context). If you can imagine a reasonable
default interpretation, use it — pick sensible defaults yourself for things
like target language, platform, or scope.

Default target: the demo seed `claude-symphony/demo/kof.git` (a tiny empty repo
ready to be filled). Use this unless the user pointed at another repo.

Create `TaskCreate` entries for the phases below.

## Phase 1 — Setup

1. Verify the project exists: `bash ${CLAUDE_SKILL_DIR}/scripts/daemon.sh status`
   (the script will fail loudly if `claude-symphony` isn't where it's expected).
2. Slugify the user's goal → `<slug>` (lowercase ASCII, hyphens). E.g.
   "贪吃蛇游戏" → `snake-game`. Translate Chinese to a short English slug.
3. If a fresh seed repo is needed (target = demo and a previous run polluted
   `kof.git`), create a new bare repo at `claude-symphony/demo/<slug>.git` with
   one minimal seed commit and update `WORKFLOW.md`'s `after_create` clone URL
   to point at it.
4. Stop any running daemon (`scripts/daemon.sh stop`) so the WORKFLOW.md edit
   takes effect cleanly.
5. Wipe leftover state: `rm -rf claude-symphony/workspaces/* claude-symphony/logs/*`.

## Phase 2 — Decompose (you decide alone)

Design **3 to 8 modules** yourself, each one creating exactly ONE NEW FILE in
its own path, with **strict interface contracts** so the pieces compose cleanly:

- Aim for genuine independence: each module owns its own file; agents must
  NOT need to read each other's code at definition time. Cross-module access
  happens at runtime through a shared global (e.g. `window.<NAMESPACE>.<name>`
  for web, or a known module path for Python).
- Spell out in each task description:
  1. The exact file to create.
  2. The exact public interface (function/class signatures + parameter types
     + return shape).
  3. Behavior requirements (numbers, units, edge cases).
  4. A "do NOT touch any other file" instruction.
- Reserve one or two "glue" files for yourself to write at merge time (e.g.
  `index.html`, `main.js`, `__main__.py`, `README.md`). Do NOT make these
  agent tasks — they need full knowledge of the other modules.

Announce your decomposition plan to the user (a short bullet list, file paths)
**without asking for confirmation**. Proceed straight to Phase 3.

## Phase 3 — Dispatch

1. Write task list to `${CLAUDE_SKILL_DIR}/tmp-issues.json` as
   `[{"title": "...", "description": "..."}, ...]`.
2. `python3 ${CLAUDE_SKILL_DIR}/scripts/linear.py create ${CLAUDE_SKILL_DIR}/tmp-issues.json`
   → prints the created issue identifiers (e.g. `HIS-7 HIS-8 HIS-9 ...`).
   Capture them.
3. Edit `claude-symphony/WORKFLOW.md`:
   - Set `agent.max_concurrent_agents` to N (number of issues).
   - **Remove** `agent.model:` line if present (so the agent inherits the
     user's default Claude Code model — same as the main CC).
   - Make sure `hooks.after_create`'s clone URL points at the seed repo you
     chose in Phase 1.

## Phase 4 — Run

1. `bash ${CLAUDE_SKILL_DIR}/scripts/daemon.sh start` — starts the daemon in
   background, redirects output to `${CLAUDE_JOB_DIR}/symphony-run.log` (or
   `${HOME}/.claude/symphony-run.log` if `CLAUDE_JOB_DIR` is unset).
2. Set up a `Monitor` on the log with a tight filter:
   `agent finished | produced commit | moved issue | giving up | abort | FATAL`
   (exclude transient `fetch_candidates failed` warnings).
3. Use `python3 scripts/linear.py wait <ids>` to block until all issues are
   `Done` (or other terminal state). It returns the per-issue final state.

## Phase 5 — Merge

1. `mkdir -p claude-symphony/demo/<slug>-final/` (the integration target).
2. For each agent's workspace under `claude-symphony/workspaces/HIS_N/`,
   identify the file(s) the agent actually created (use
   `git diff --name-only <seed-commit>..HEAD` inside the workspace). Copy
   them into the integration target, preserving paths.
3. If two agents touched the same path → that's a conflict. Inspect both,
   resolve into a single file (using your best judgment — do NOT ask the
   user). Don't silently overwrite.
4. Write your glue file(s) (`index.html`, `main.js`, `__main__.py`, etc.) so
   the modules are wired up.
5. `git init` the integration dir, commit everything with a clear message
   referencing each contributing issue + commit hash.

## Phase 6 — Verify

- If the artifact is web-based: start a temporary local HTTP server
  (`python3 -m http.server 0` in the integration dir, capture the port), open
  it in the browser if `opencli browser` is available (try `opencli doctor`
  first; if the extension isn't connected, run `opencli daemon restart` once
  and retry — that's usually enough). Screenshot for the user. Kill the
  server when done.
- If CLI/Python/etc.: run `node --check` / `python3 -m py_compile` on each
  file. If there's an obvious smoke test (e.g. `python3 -c "import x; x.main()"`),
  run it.
- If a verification step turns up a broken module, you may create a follow-up
  Linear issue describing the fix and let the daemon run it. Or fix it inline
  if trivial. Don't loop more than 2 fix passes.

## Phase 7 — Shutdown & deliver

1. `bash ${CLAUDE_SKILL_DIR}/scripts/daemon.sh stop` — **this is mandatory**.
   The user requires the daemon to be off after the task.
2. `TaskStop` any Monitor you have running.
3. Summary message to the user:
   - One line per phase (✅).
   - Paths: integration dir + workspaces + logs.
   - How to open / run the artifact.
   - Estimated total cost (sum from the agent logs if visible).
   - Reminder that the daemon is now stopped.

## Failure handling

- If an agent gives up (3 failed attempts): note it; do NOT block the whole
  run. Mark that module as missing; in the summary, list missing modules. Do
  not re-dispatch automatically.
- If `linear.py wait` times out (default 10 min): show which issues are still
  not Done; abort the run gracefully.
- If the daemon dies during a run: show the tail of the log, restart it once;
  if it dies again, abort.
- On any unrecoverable error, **still run Phase 7 stop** so the daemon isn't
  left running.

## Style

- Keep the user-facing narration short: phase headings + one-line status.
- Use `TaskCreate` / `TaskUpdate` for visible progress.
- Do not echo the Linear API key.
- **Do not ask for confirmation** at any point — make decisions yourself.
