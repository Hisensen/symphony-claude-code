# claude-symphony

> An [OpenAI Symphony](https://github.com/openai/symphony)-style orchestrator that uses **Claude Code (`claude -p`)** as the coding agent instead of Codex. Polls a Linear project, dispatches a Claude agent per issue inside an isolated git workspace, and watches the issue through to a commit + `Done`.
>
> 仿照 OpenAI Symphony 写的精简编排器,把"派活的 agent"换成了 **Claude Code (`claude -p`)**。它一直盯着你的 Linear 项目,每来一个 issue 就开一个隔离的 git 工作区,丢一个 Claude agent 进去干活,改代码、提交、把 issue 移到 `Done`。

<p align="center">
  <img src="docs/kof-demo.png" alt="KOF-style fighter built by 6 parallel Claude agents in ~60s" width="780" />
  <br/>
  <em>Built by 6 parallel Claude agents in ~60s · 6 个 Claude agent 并行 60 秒做出</em>
</p>

---

[English](#english) · [中文](#中文)

---

## English

### What it is

`claude-symphony` is a tiny long-running daemon (≈ 350 lines of zero-dependency Python) that re-implements the orchestration loop described in OpenAI's [Symphony SPEC](https://github.com/openai/symphony/blob/main/SPEC.md), wired to Claude Code instead of Codex. It does the same five things Symphony does:

1. **Poll** a Linear project for issues in active states (`Todo`, `In Progress`).
2. **Isolate** — create a per-issue git workspace (reused across runs, one bare clone of your target repo per issue).
3. **Hook** — run `after_create` / `before_run` / `after_run` / `before_remove` shell hooks at the right moments.
4. **Dispatch** — launch `claude -p "<rendered prompt>"` inside that workspace and wait for it to commit.
5. **Watch** — when the agent produces a commit, move the issue to `Done`; if the issue is moved to a terminal state, stop the agent and clean up its workspace.

### Why bother

OpenAI's official Symphony only talks to Codex (ChatGPT Plus or OpenAI API). If you live in Claude Code, you couldn't use it. This is the smallest possible "use Claude Code instead" rewrite, and ships with a Claude Code skill (`/symphony`) that wraps the full "describe a goal → get a built artifact" workflow end-to-end, including auto-decomposition of the goal into parallel subtasks.

### Demo

The repo includes the actual output of the `/symphony` skill being asked to make a 2D fighter:

```
6 Linear issues created → 6 Claude agents run in parallel → each writes one file →
the orchestrator glues them with index.html + main.js → playable game in ~60s.
```

See `demo/kof-final/` (open `index.html` in a browser). The screenshot above is what you'll see.

### Layout

```
claude-symphony/
├── symphony.py            # the daemon (single file, stdlib only)
├── WORKFLOW.example.md    # template — copy to WORKFLOW.md and fill in YOUR_*
├── run.sh                 # start script (loads .env, sets PATH, runs the daemon)
├── .env.example           # template — copy to .env, paste LINEAR_API_KEY
├── scripts/
│   └── setup-demo.sh      # one-shot: create the local demo bare repo
├── skill/                 # Claude Code skill that drives end-to-end runs
│   ├── SKILL.md
│   └── scripts/
│       ├── daemon.sh      # status | start | stop
│       └── linear.py      # create | wait | list
└── demo/
    └── kof-final/         # frozen showcase of a previous /symphony run
```

### Quick start

#### Prerequisites

- macOS or Linux. Python 3.9+. `git`, `bash` available.
- [Claude Code](https://docs.claude.com/en/docs/claude-code) installed and logged in — `claude --version` should work.
- A Linear account + workspace. Get a personal API key: **Linear → Settings → Security & access → Personal API keys**.

#### 1. Clone and configure

```bash
git clone https://github.com/Hisensen/symphony-claude-code.git claude-symphony
cd claude-symphony

cp .env.example .env
# Open .env and paste your Linear personal API key:
#   LINEAR_API_KEY=lin_api_...

cp WORKFLOW.example.md WORKFLOW.md
# Edit WORKFLOW.md and replace YOUR_PROJECT_SLUG_ID and YOUR_GIT_REPO_URL.
```

How to get those values:
- `project_slug` — right-click your Linear project → Copy link. The URL ends with `…/project/<name>-<slugId>`. Use `<slugId>` (the hex tail).
- `after_create` clone URL — your real repo (`git@github.com:you/your-repo.git`) or a local bare repo for testing.

> **Want to try the demo first?** Run `bash scripts/setup-demo.sh` to create a local empty bare repo at `demo/kof.git`, then set `WORKFLOW.md`'s `after_create` clone URL to `file:///absolute/path/to/claude-symphony/demo/kof.git`.

#### 2. Run

```bash
./run.sh
```

Leave the terminal open — it streams the live event log. Then go create an issue in your Linear project (state = `Todo`). Within `polling.interval_ms` (default 10s) the daemon will:

```
[HIS-N] claimed: '<title>'
[HIS_N] running hook after_create
[HIS-N] launching agent (attempt 1) -> HIS_N.attempt1.log
[HIS-N] agent finished (exit=0, ok=True)
[HIS-N] agent produced commit(s):
  <sha> <message> (HIS-N)
[HIS-N] moved issue to 'Done'
```

The agent's commits live in `workspaces/HIS_N/`. The full Claude transcript for that run lives in `logs/HIS_N.attempt1.log`. The issue in Linear ends up `Done`, with a comment naming the commit.

Stop the daemon with `Ctrl-C`.

### The `/symphony` skill (end-to-end auto)

The `skill/` directory bundles a Claude Code skill that takes a one-line goal and runs everything for you:

1. **Decompose** the goal into 3–8 independent modules with explicit interface contracts.
2. **Push** them as Linear issues.
3. **Start** the daemon and watch it dispatch all agents in parallel.
4. **Merge** the per-workspace outputs into `demo/<slug>-final/` and write glue files (`index.html`, `main.js`, …).
5. **Verify** in a browser if web-based.
6. **Stop** the daemon and report.

Install (one-time):

```bash
mkdir -p ~/.claude/skills/claude_symphony
cp -r skill/* ~/.claude/skills/claude_symphony/
```

Use (from Claude Code):

```
/symphony 做一个贪吃蛇游戏
/symphony build me a 2048 in HTML/JS
```

No confirmation gate. The orchestrator decides the breakdown itself, runs it, and shuts the daemon down when finished.

### `WORKFLOW.md` reference (key fields)

| Field | Meaning |
| --- | --- |
| `tracker.project_slug` | Linear project slugId — the daemon only watches this project |
| `tracker.active_states` | Which issue states make a candidate dispatchable (default `Todo`, `In Progress`) |
| `tracker.terminal_states` | When an issue moves into one of these, the agent is stopped and the workspace cleaned |
| `polling.interval_ms` | Poll cadence (10000 = 10s) |
| `workspace.root` | Where per-issue checkouts live |
| `hooks.after_create` | Shell script that runs **once** when a new workspace is created (typical use: `git clone`) |
| `agent.command` | The coding agent invocation. Stays `claude -p` for this fork |
| `agent.model` | Omit to inherit your Claude Code default. Set `sonnet` to save cost |
| `agent.max_concurrent_agents` | How many agents may run in parallel |
| `agent.dangerously_skip_permissions` | Passes `--dangerously-skip-permissions` to `claude` (safe **because** the workspace is throwaway) |
| `agent.auto_done` | If `true`, daemon itself moves the issue to `auto_done_state` after a commit appears |

The Markdown body below the YAML is the **prompt template** fed to `claude -p`. Supported placeholders: `{{ issue.identifier }}`, `{{ issue.title }}`, `{{ issue.description }}`, `{{ issue.url }}`, `{{ issue.state }}`, `{{ issue.labels }}`, `{{ attempt }}`, and a minimal `{% if X %}…{% else %}…{% endif %}`.

### Caveats

- Prototype quality. Run it against throwaway / test repos until you trust it.
- Agents run with `--dangerously-skip-permissions` **inside** an isolated workspace. They really execute commands and edit files. They do *not* `git push` by default — that's safe.
- Linear is the only tracker supported. Cost per issue depends on model and complexity (a few cents to ~$0.50).
- This is not the official OpenAI Symphony. The SPEC is theirs; the implementation here is independent and unaffiliated.

### License

MIT.

---

## 中文

### 这是什么

`claude-symphony` 是个常驻后台的小 daemon(~350 行无第三方依赖的 Python),把 OpenAI [Symphony SPEC](https://github.com/openai/symphony/blob/main/SPEC.md) 里那套调度环路重新写了一遍,只是把 agent 换成了 **Claude Code**。它做的事跟 Symphony 一样:

1. **轮询** Linear 项目,看有没有处于"活跃"状态(`Todo` / `In Progress`)的 issue。
2. **隔离** — 每个 issue 一个独立的 git 工作区(同一个 issue 的工作区会复用)。
3. **生命周期 hook** — `after_create` / `before_run` / `after_run` / `before_remove` 各自在正确时机跑。
4. **派活** — 在工作区里启动 `claude -p "<拼好的 prompt>"`,等它干完、提交。
5. **盯状态** — agent 产生了新 commit,daemon 自动把 issue 移到 `Done`;如果你手动把 issue 设成终态,daemon 会停掉对应的 agent、清理工作区。

### 为什么要写这个

官方 Symphony 写死了用 Codex(需要 ChatGPT Plus 订阅或 OpenAI API key)。Claude Code 用户用不了。这是一份**能用最少代码**就让 Claude Code 接上 Symphony 玩法的版本,顺手附了一个 Claude Code skill (`/symphony`),把"给我一个目标 → 拿到一个可运行成品"这一整套流程(自动拆任务、并行派活、合并、验证)封进了一个命令。

### 演示

仓库里的 `demo/kof-final/` 是 `/symphony` 被要求"做一个拳皇风格的格斗游戏"以后的真实产物:

```
拆出 6 个 Linear issue → 6 个 Claude agent 并行 → 各自写一个文件 →
主 CC 写 index.html + main.js 粘起来 → 可玩的游戏,大约 60 秒。
```

`demo/kof-final/index.html` 直接拖进浏览器就能玩。文档开头那张截图就是它跑起来长这样。

### 目录结构

```
claude-symphony/
├── symphony.py            # daemon 本体(单文件,只用 Python 标准库)
├── WORKFLOW.example.md    # 配置模板 — 复制成 WORKFLOW.md,把 YOUR_* 填上
├── run.sh                 # 启动脚本(读 .env,设 PATH,启 daemon)
├── .env.example           # 把它复制成 .env,粘进 LINEAR_API_KEY
├── scripts/
│   └── setup-demo.sh      # 一键生成本地演示用裸 git 仓库
├── skill/                 # Claude Code skill,封装"一句话目标 → 端到端跑通"
│   ├── SKILL.md
│   └── scripts/
│       ├── daemon.sh      # status | start | stop
│       └── linear.py      # create | wait | list
└── demo/
    └── kof-final/         # 上次 /symphony 跑出来的成品(留作展示)
```

### 快速上手

#### 准备

- macOS / Linux,Python 3.9+,`git`、`bash`。
- 装好 [Claude Code](https://docs.claude.com/en/docs/claude-code) 并已登录 —— `claude --version` 能跑。
- 一个 Linear 账号。**Linear → Settings → Security & access → Personal API keys** 生成一个 API key。

#### 1. 克隆 + 配置

```bash
git clone https://github.com/Hisensen/symphony-claude-code.git claude-symphony
cd claude-symphony

cp .env.example .env
# 打开 .env,粘进你的 Linear API key:
#   LINEAR_API_KEY=lin_api_...

cp WORKFLOW.example.md WORKFLOW.md
# 编辑 WORKFLOW.md,把 YOUR_PROJECT_SLUG_ID 和 YOUR_GIT_REPO_URL 换掉。
```

这两个值怎么拿:
- `project_slug` —— 在 Linear 里右键你的项目 → Copy link,链接是 `…/project/<名字>-<slugId>`,取最后那串十六进制 `<slugId>`。
- `after_create` 里的 git clone 地址 —— 你自己的代码库地址(`git@github.com:你/你的项目.git`),或者一个本地裸仓库(测试用)。

> **想先用演示跑通?** 跑一下 `bash scripts/setup-demo.sh`,它会在 `demo/kof.git` 建一个空裸仓库,然后把 `WORKFLOW.md` 里 `after_create` 的 clone 地址改成 `file:///绝对路径/到/claude-symphony/demo/kof.git` 就行。

#### 2. 启动

```bash
./run.sh
```

终端别关,它会实时打日志。然后去你的 Linear 项目建一个 issue,状态设成 `Todo`。在 `polling.interval_ms`(默认 10 秒)内,daemon 就会:

```
[HIS-N] claimed: '<标题>'              ← 认领
[HIS_N] running hook after_create     ← 建工作区 + clone 仓库
[HIS-N] launching agent (attempt 1)   ← 启动 claude -p
[HIS-N] agent finished (exit=0, ok=True)
[HIS-N] agent produced commit(s):
  <sha> <commit message> (HIS-N)
[HIS-N] moved issue to 'Done'          ← 把 Linear 上的 issue 移到 Done
```

agent 改的代码 / commit 在 `workspaces/HIS_N/`。它干活的完整过程(prompt + 每一步)在 `logs/HIS_N.attempt1.log`。Linear 上那个 issue 变成 `Done`,带一条评论标明改了哪个 commit。

`Ctrl-C` 关 daemon。

### `/symphony` skill —— 端到端全自动

`skill/` 目录里是个 Claude Code skill,你给它一句话目标,它替你跑完整个流程:

1. **拆分** 目标 → 3-8 个互相独立、有明确接口契约的模块。
2. **推** 成 Linear issue。
3. **启动** daemon,并行派 agent。
4. **合并** 各 workspace 的产物到 `demo/<slug>-final/`,写好胶水文件(`index.html`、`main.js` 等)。
5. **验证** Web 类的会用浏览器打开看一眼。
6. **关掉** daemon 并汇报。

安装(一次性):

```bash
mkdir -p ~/.claude/skills/claude_symphony
cp -r skill/* ~/.claude/skills/claude_symphony/
```

用(在 Claude Code 里直接喊):

```
/symphony 做一个贪吃蛇游戏
/symphony 给我做个井字棋
用 symphony 做一个数独
```

**没有任何确认环节**,主 CC 自己拆、自己派、自己合,完事自动关 daemon。

### `WORKFLOW.md` 字段说明

| 字段 | 含义 |
| --- | --- |
| `tracker.project_slug` | Linear 项目的 slugId,daemon 只盯这一个项目 |
| `tracker.active_states` | issue 处于这些状态才会被认领(默认 `Todo`、`In Progress`) |
| `tracker.terminal_states` | issue 进入这些状态时,daemon 停掉对应 agent 并清工作区 |
| `polling.interval_ms` | 轮询间隔(10000 = 10 秒) |
| `workspace.root` | 工作区放在哪 |
| `hooks.after_create` | 工作区**首次**创建时跑的脚本(通常就是 `git clone`) |
| `agent.command` | 派的 agent。本 fork 固定 `claude -p` |
| `agent.model` | 不写则继承你 Claude Code 当前默认模型;写 `sonnet` 省钱 |
| `agent.max_concurrent_agents` | 同时跑几个 agent |
| `agent.dangerously_skip_permissions` | 给 `claude` 加 `--dangerously-skip-permissions`(因为工作区是一次性隔离的,所以可以) |
| `agent.auto_done` | `true` 的话 daemon 见到新 commit 就自己把 issue 移到 `auto_done_state` |

YAML 下面的 Markdown 正文是 `claude -p` 的 **prompt 模板**,支持占位符 `{{ issue.identifier }}` / `{{ issue.title }}` / `{{ issue.description }}` / `{{ issue.url }}` / `{{ issue.state }}` / `{{ issue.labels }}` / `{{ attempt }}`,以及最简的 `{% if X %}…{% else %}…{% endif %}`。

### 注意

- 原型质量。先对着无关紧要 / 测试用的仓库跑,信任了再上真东西。
- agent 用 `--dangerously-skip-permissions` 跑,**但是**是在一次性隔离的工作区里,而且默认**不**自动 `git push`,所以可控。
- 只支持 Linear 当任务源。每个 issue 花几美分到 0.5 美元(看模型和任务复杂度)。
- 这不是官方 OpenAI Symphony。SPEC 是他们的,这里的代码是独立实现,跟 OpenAI 无关。

### 协议

MIT。
