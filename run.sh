#!/bin/zsh
# Start claude-symphony: polls a Linear project and runs Claude Code (`claude -p`)
# as the coding agent on each issue. See README.md.
set -e
HERE="${0:A:h}"          # directory containing this script
cd "$HERE"
[ -f .env ] && source .env
export LINEAR_API_KEY
export PATH="$HOME/.local/bin:/usr/local/bin:$PATH"   # ensure `claude` and python3 are found
exec python3 -u symphony.py ./WORKFLOW.md
