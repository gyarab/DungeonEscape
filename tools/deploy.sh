#!/usr/bin/env bash
# Deploy the game to Cloudflare (balatrobot.com). Copies only the runtime files the browser
# loads (the same set tools/serve.mjs serves) into .deploy/ and runs wrangler deploy.
# The source libraries (ClaudeTextures, ClaudeSounds), tools, tests and bots are never uploaded.
# Needs: Node 18+, and a one-time `npx wrangler login`.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf .deploy && mkdir -p .deploy
cp index.html .deploy/
cp -r css js vendor models sounds .deploy/
# the presentation film at /presentation/ (its export tool stays out)
mkdir -p .deploy/presentation
cp -r presentation/index.html presentation/film.css presentation/js presentation/data presentation/media presentation/fonts presentation/vendor .deploy/presentation/
# the slide deck at /presentation2/
cp -r presentation2 .deploy/presentation2
# keep only browser formats from models/ and sounds/ (as the preview server does)
find .deploy/models -type f ! -name '*.bin' ! -name '*.webp' ! -name 'manifest.json' -delete
find .deploy/sounds -type f ! -name '*.ogg' ! -name 'library.json' -delete
find .deploy/vendor -type f ! -name '*.js' ! -name '*.txt' -delete
cat > .deploy/404.html <<'HTML'
<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Not found · Dungeon Escape</title>
<body style="background:#000;color:#d8c8a8;font:18px Georgia,serif;text-align:center;padding:20vh 1em">
<p>Nothing down this passage.</p><p><a href="/" style="color:#e0b050">Back to Dungeon Escape</a></p></body></html>
HTML
# a day's cache for model and sound files (their URLs carry content versions); the manifests,
# code and pages keep the default revalidation so updates show up at once
cat > .deploy/_headers <<'HDR'
/models/:name/:file
  Cache-Control: public, max-age=86400
/sounds/:id/:file
  Cache-Control: public, max-age=86400
/*
  X-Content-Type-Options: nosniff
HDR
echo "Uploading $(find .deploy -type f | wc -l) files, $(du -sh .deploy | cut -f1)"
npx --yes wrangler deploy
