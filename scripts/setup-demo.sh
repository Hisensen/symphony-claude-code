#!/bin/zsh
# setup-demo.sh — create the local demo bare repo that the example WORKFLOW.md
# in this repo expects. Run this once after cloning if you want to try the
# KOF-style demo before pointing the daemon at your real project.
set -e
HERE="${0:A:h:h}"   # parent of scripts/
cd "$HERE"
BARE="demo/kof.git"
if [ -d "$BARE" ]; then
  echo "$BARE already exists — skipping (delete it first to recreate)"
  exit 0
fi
mkdir -p demo
git init --bare -q "$BARE"
git clone -q "$BARE" /tmp/_kof_seed
cd /tmp/_kof_seed
git config user.email "seed@local"; git config user.name "seed"
mkdir -p js
cat > README.md <<'MD'
# Empty seed for claude-symphony parallel agents to fill in.
MD
echo "(placeholder so the dir exists)" > js/.gitkeep
git add -A
git commit -qm "Initial empty seed"
git branch -M main
git push -q origin main
cd - >/dev/null
git -C "$HERE/$BARE" symbolic-ref HEAD refs/heads/main
rm -rf /tmp/_kof_seed
echo "✓ demo bare repo created at $BARE"
echo "  In WORKFLOW.md, set hooks.after_create's clone URL to:"
echo "    file://$(cd "$HERE/$BARE" && pwd)"
