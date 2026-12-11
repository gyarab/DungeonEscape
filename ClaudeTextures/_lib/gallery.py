#!/usr/bin/env python3
"""Writes preview/gallery.html: every model folder with its triangle count and its screenshots.
Run from anywhere: python3 _lib/gallery.py   (no Blender needed)"""
import os, re, html
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shots = os.path.join(root, 'preview', 'shots')
models = sorted(d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, d + '.obj')))
files = sorted(os.listdir(shots))
order = {v: i for i, v in enumerate(['a', 'b', 'c', 'd', 'mixa', 'mixb', 'mixc', 's', 'k', 'f', 'n', 'n1', 'n3', 'h', 'w'])}
cards = []
for m in models:
    mine = [f for f in files if re.fullmatch(re.escape(m) + r'-[a-z0-9]+\.png', f)]
    mine.sort(key=lambda f: order.get(f[len(m) + 1:-4], 99))
    tris = sum(1 for line in open(os.path.join(root, m, m + '.obj'), errors='ignore') if line.startswith('f '))
    parts = sorted(f[len(m) + 1:-4] for f in os.listdir(os.path.join(root, m)) if f.startswith(m + '-') and f.endswith('.obj'))
    imgs = ''.join(f'<a href="shots/{f}"><img loading="lazy" src="shots/{f}" alt="{html.escape(m)} view {f[len(m)+1:-4]}"></a>' for f in mine) or '<p class="none">no screenshots</p>'
    meta = f'{tris} triangles' + (', parts: ' + ', '.join(parts) if parts else '')
    cards.append(f'<section id="{m}"><h2><a href="index.html?m={m}">{html.escape(m)}</a> <small>{meta}</small></h2><div class="row">{imgs}</div></section>')
page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ClaudeTextures gallery</title>
<style>
body{{margin:0;padding:16px 20px;background:#12110f;color:#d8d2c6;font:15px/1.4 system-ui,sans-serif}}
h1{{font-size:20px;margin:0 0 4px}} p.lead{{margin:0 0 14px;color:#a39c8f}}
input{{width:min(420px,100%);padding:8px 10px;margin-bottom:16px;background:#1d1b18;color:inherit;border:1px solid #3a362f;border-radius:6px;font:inherit}}
section{{margin:0 0 22px}} h2{{font-size:16px;margin:0 0 6px}} h2 a{{color:#e7c98f;text-decoration:none}} h2 a:hover{{text-decoration:underline}}
small{{color:#8f887b;font-weight:400;margin-left:8px}}
.row{{display:flex;gap:6px;overflow-x:auto;padding-bottom:4px}} .row img{{height:190px;width:auto;display:block;border-radius:4px;background:#000}}
.none{{color:#8f887b;margin:0}}
</style>
<h1>ClaudeTextures gallery</h1>
<p class="lead">{len(models)} models. Click a name to open it in the live preview (drag to orbit, wheel to zoom); click a picture to see it full size.</p>
<input id="q" type="search" placeholder="Filter by name, for example service or wall" aria-label="Filter models by name">
{''.join(cards)}
<script>
const q=document.getElementById('q');
q.addEventListener('input',()=>{{const t=q.value.trim().toLowerCase();for(const s of document.querySelectorAll('section'))s.hidden=t&&!s.id.includes(t);}});
</script></html>"""
open(os.path.join(root, 'preview', 'gallery.html'), 'w').write(page)
print(len(models), 'models,', sum(c.count('<img') for c in cards), 'pictures')
