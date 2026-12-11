#!/usr/bin/env bash
# Dungeon Escape: get the latest version, start the local server and open the game.
# Run with:  bash playLinux.sh
# It works inside a clone of the repository, or on its own (it then clones into
# ~/DungeonEscape).
# Optional: set DE_DIR (game folder), DE_PORT (default 8080), DE_NOOPEN=1 (no browser).

REPO_URL="https://github.com/gyarab/DungeonEscape.git"

fail() {
  printf '%s\n' "$@" >&2
  exit 1
}

# Succeeds if the game already answers on the given URL.
serving() {
  node -e 'fetch(process.argv[1], { signal: AbortSignal.timeout(2000) })
    .then(r => r.text())
    .then(t => process.exit(t.includes("Dungeon Escape") ? 0 : 1), () => process.exit(1))' "$1"
}

open_browser() {
  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$1" >/dev/null 2>&1 &
  else
    echo "Open $1 in your browser."
  fi
}

main() {
  command -v git >/dev/null 2>&1 ||
    fail "Git is not installed. Install it first, e.g.:  sudo apt install git"
  command -v node >/dev/null 2>&1 ||
    fail "Node.js 18 or newer is not installed. See https://nodejs.org/en/download"
  node -e 'process.exit(parseInt(process.versions.node, 10) >= 18 ? 0 : 1)' ||
    fail "Node.js $(node --version) is too old, 18 or newer is needed. See https://nodejs.org/en/download"

  local here repo port url
  here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  repo="$HOME/DungeonEscape"
  if [ -d "$here/.git" ] && [ -f "$here/tools/serve.mjs" ]; then repo="$here"; fi
  repo="${DE_DIR:-$repo}"
  port="${DE_PORT:-8080}"
  url="http://127.0.0.1:$port/"

  if [ -d "$repo/.git" ]; then
    echo "Checking for updates in $repo ..."
    git -C "$repo" pull --ff-only --no-stat ||
      echo "Could not update. Starting the version you already have."
  else
    echo "Downloading the game to $repo ..."
    git clone --filter=blob:none --no-checkout "$REPO_URL" "$repo" ||
      fail "Download failed. The repository is private: sign in with an account that has access" \
           "(for example with 'gh auth login')."
    # Skip the large source art and audio, which the game never loads.
    git -C "$repo" sparse-checkout set --no-cone '/*' '!/ClaudeTextures/' '!/ClaudeSounds/' || exit 1
    git -C "$repo" checkout main || exit 1
  fi

  [ -f "$repo/tools/serve.mjs" ] ||
    fail "$repo does not contain the game. Rename or delete that folder and try again."

  if serving "$url"; then
    echo "The game is already running at $url"
    [ -n "$DE_NOOPEN" ] || open_browser "$url"
    return 0
  fi

  # Open the browser as soon as the server answers.
  if [ -z "$DE_NOOPEN" ]; then
    (
      for _ in $(seq 30); do
        if serving "$url"; then open_browser "$url"; break; fi
        sleep 0.5
      done
    ) &
  fi

  echo "Press Ctrl+C to stop the game server."
  exec node "$repo/tools/serve.mjs" --port="$port"
}

# One line, so that "git pull" replacing this file cannot disturb the running script.
main "$@"; exit
