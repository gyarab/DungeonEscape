#!/usr/bin/env bash
# Pull the owner's asset libraries from their working copy and mirror them into this repository
# (REPO-002, REPO-005). Usage: tools/refresh-sources.sh [path-to-ABC-checkout]
# Then run: node tools/sync-assets.mjs   (converts finished models and approved sounds)
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
src="${1:-$HOME/ABC}"
if [ -d "$src/.git" ]; then
  git -C "$src" pull --ff-only --quiet || echo "warning: could not pull $src, using what is there"
  if git lfs version >/dev/null 2>&1; then git -C "$src" lfs pull || true; fi
fi
for lib in ClaudeTextures ClaudeSounds; do
  rsync -a --delete \
    --exclude '__pycache__/' --exclude '*.pyc' --exclude '*.blend1' --exclude '*.blend2' \
    --exclude 'preview.png' --exclude 'preview-game.png' --exclude 'preview/shots/' \
    --exclude 'work/' --exclude 'spectro/' --exclude '.playwright-mcp/' \
    "$src/$lib/" "$here/$lib/"
done
# Guard against LFS pointer files sneaking in when the source checkout lacks git-lfs
if grep -rl --include='*.blend' '^version https://git-lfs' "$here/ClaudeTextures" 2>/dev/null | head -1 | grep -q .; then
  echo "warning: some .blend files are LFS pointers; install git-lfs and pull the source again" >&2
fi
node "$here/tools/lfs-track.mjs"
