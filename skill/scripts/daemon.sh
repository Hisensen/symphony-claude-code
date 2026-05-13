#!/bin/zsh
# daemon.sh — manage the claude-symphony daemon.
# Usage:  daemon.sh status | start | stop
#
# The daemon runs `python3 -u symphony.py ./WORKFLOW.md` inside the
# claude-symphony project directory; logs go to $LOG (see below).
set -e

SYM_DIR="${SYMPHONY_DIR:-/Users/macbookpro/Desktop/claude_project/claude-symphony}"
LOG="${SYMPHONY_LOG:-${CLAUDE_JOB_DIR:-$HOME/.claude}/symphony-run.log}"
PATTERN='symphony.py ./WORKFLOW.md'

case "${1:-status}" in
  status)
    pid=$(pgrep -f "$PATTERN" || true)
    if [ -n "$pid" ]; then
      echo "running  pid=$pid"
      echo "log:     $LOG"
      exit 0
    else
      echo "stopped"
      exit 1
    fi
    ;;
  start)
    pid=$(pgrep -f "$PATTERN" || true)
    if [ -n "$pid" ]; then
      echo "already running (pid=$pid). log=$LOG"
      exit 0
    fi
    [ -d "$SYM_DIR" ] || { echo "FATAL: claude-symphony dir not found at $SYM_DIR" >&2; exit 2; }
    [ -x "$SYM_DIR/run.sh" ] || { echo "FATAL: $SYM_DIR/run.sh missing or not executable" >&2; exit 2; }
    mkdir -p "$(dirname "$LOG")"
    : > "$LOG"
    nohup "$SYM_DIR/run.sh" > "$LOG" 2>&1 &
    new_pid=$!
    sleep 2
    if kill -0 "$new_pid" 2>/dev/null; then
      echo "started  pid=$new_pid"
      echo "log:     $LOG"
      exit 0
    else
      echo "FATAL: daemon exited within 2s. Tail of log:" >&2
      tail -20 "$LOG" >&2
      exit 3
    fi
    ;;
  stop)
    pid=$(pgrep -f "$PATTERN" || true)
    if [ -z "$pid" ]; then
      echo "(already stopped)"
      exit 0
    fi
    pkill -f "$PATTERN"
    sleep 1
    if pgrep -f "$PATTERN" >/dev/null 2>&1; then
      echo "still running — sending SIGKILL"
      pkill -9 -f "$PATTERN" || true
    fi
    echo "stopped  (was pid=$pid)"
    ;;
  *)
    echo "usage: $0 {status|start|stop}" >&2
    exit 2
    ;;
esac
