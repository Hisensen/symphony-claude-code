# ---------------------------------------------------------------------------
# This is the template. Copy it to WORKFLOW.md and fill in the YOUR_* placeholders.
# (WORKFLOW.md itself is gitignored — it's your local, machine-specific config.)
# ---------------------------------------------------------------------------
---
tracker:
  kind: linear
  api_key: $LINEAR_API_KEY                # read from .env
  project_slug: "YOUR_PROJECT_SLUG_ID"    # Linear project slugId (the hex tail of a project URL)
  active_states:
    - Todo
    - In Progress
  terminal_states:
    - Done
    - Canceled
    - Cancelled
    - Duplicate
    - Closed
polling:
  interval_ms: 10000
workspace:
  root: ./workspaces                       # ~ expands; relative paths resolve next to WORKFLOW.md
hooks:
  after_create: |
    set -e
    # Replace this with your real repo. Examples:
    #   git clone git@github.com:your/your-repo.git .
    #   git clone https://github.com/your/your-repo.git .
    #   git clone file:///absolute/path/to/local/bare-repo.git .
    git clone YOUR_GIT_REPO_URL .
    git config user.email "claude-symphony@example.com"
    git config user.name "Claude Symphony"
  timeout_ms: 60000
agent:
  command: claude -p                       # `claude -p "<prompt>"` is invoked with extra flags below
  # model: sonnet                          # uncomment to pin a model; otherwise inherits your Claude Code default
  max_concurrent_agents: 1
  max_turns: 3                             # max attempts per issue before giving up
  dangerously_skip_permissions: true       # agent runs in a throwaway isolated workspace
  auto_done: true                          # after a successful run that produced a commit, move the issue to auto_done_state
  auto_done_state: Done
  timeout_ms: 600000                       # 10 min cap per attempt
---

You are an autonomous coding agent. You have been assigned Linear issue `{{ issue.identifier }}`.

Issue:
- Identifier: {{ issue.identifier }}
- Title: {{ issue.title }}
- URL: {{ issue.url }}

Task description:
{% if issue.description %}
{{ issue.description }}
{% else %}
No description was provided — infer a reasonable, minimal solution from the title.
{% endif %}

You are running inside an isolated git checkout of the target repository (your current working directory).

Rules:
1. Work ONLY in this directory. Create or modify exactly the files the task description tells you to.
2. After finishing, stage and commit:  `git add -A && git commit -m "<short message> ({{ issue.identifier }})"`
3. This is an unattended session. Do not ask for confirmation. Do the work, commit, finish.
4. Your final message must be brief — what you implemented and the commit message. No "next steps".
