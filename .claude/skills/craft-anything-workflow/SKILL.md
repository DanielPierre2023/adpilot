---
name: "craft-anything-workflow"
description: "Recreate a website, web app, desktop/phone app or game the user owns or may examine, or build an original one, without Craft Anything installed: study, build, check, refine."
---

# Craft Anything workflow, without the tool

This reproduces Craft Anything's loop (github.com/storytold/craft-anything) using only Claude's own
tools: **Study → Build → Check → Ready**. Use it for:
- **Recreate:** a website, web app, desktop or phone app, or game the user owns or has permission to examine.
- **Original:** something new built from a description and/or pictures (target = none).
- **Edit:** changes to an existing codebase the user provides.

If Craft Anything itself is installed (`rebuild_start` in the tool list, or `craft-anything-cli` works),
use the `craft-anything-builder` skill instead.

## What this matches, and what it doesn't

| Craft Anything | Here |
|---|---|
| Clean room capture: screenshots, visible text, measured layout, colours, fonts, spacing, menus opened | Same, through Claude in Chrome (capture script below) |
| Check at three screen widths with a similarity score | Same: identical capture script on the original (Chrome) and the build (headless Chrome), scored by `compare.py` |
| Refinement rounds | Same, capped (default 2 after the first build) |
| Questions and approvals cards | Ask in chat (AskUserQuestion), approval before building |
| Deep mode: read a site's JavaScript, watch its start page | Partly: read page source and network requests in Chrome, own sites only |
| Deep mode: decompile native/.NET/APK/game files, Ghidra | **No.** Apps and games are studied from the outside only: screenshots (computer use), running them, the user's description |
| Unity/Unreal engine builds packaged automatically | No. Write the project, and the user opens it in the engine |

Say this plainly when the target needs what's missing.

## Rules

- **Only software the user owns or may examine.** No DRM, login or anti-cheat bypass. Don't copy
  logos, photos or text unless the user owns them or has permission. Otherwise use placeholders
  and say so.
- **Clean room by default:** work only from what a visitor sees. Use Deep (page source, JS bundles,
  network) only when the user says it's their own site and asks for it.
- **Plan first, then get an explicit yes before building.** Challenge weak choices with reasons.
- Run everything yourself. Hand off only what only the user can do: signing in, git push,
  deploying, secrets.
- Deliver **complete files**, as **one zip that keeps the repo folder paths**. No diffs, no file-by-file
  hand-offs.
- Never call the build done on an impression. Report the check's numbers.

## Project layout (in the working directory, mirrors Craft Anything)

```
<project>/
  craft.md          request, target, mode, stack, plan, decisions, round history
  capture/          original: <width>.json + <width>.png, states/*.png, notes.md
  reference/        pictures the user gave
  app/              the generated project = the deliverable
  checks/round-N/   build captures + compare output
  open-questions.md
```

## 1. Brief and plan (get approval)

Settle and show these, then wait for a yes:
- **Target:** URL, app or game, or none.
- **Request:** what "done" means, as a checklist.
- **Mode:** Clean room or Deep.
- **Stack:** the default is React + TypeScript (Vite) for websites and web apps, unless the user's
  platform dictates otherwise. Others: Next.js, plain HTML/CSS, Electron, Python, Go, C#, Rust,
  Godot, Phaser and so on.
- **Pages and states in scope.**
- **Widths:** 390 / 768 / 1440.
- **Rounds:** default 2.
- **Assets policy:** user's own or placeholders.

If the user's message names a page or app but not which one, ask. Never guess with an example.

## 2. Study

**Websites and web apps (Claude in Chrome):**
1. Open the target in the user's current tab, or a new tab if leaving would lose unsaved work. Note
   the window size so it can be restored.
2. For each width (390, 768, 1440): `resize_window`, reload, scroll to the bottom and back so
   lazy content loads, run the **capture script**, take a screenshot (`save_to_disk`), then read
   `JSON.stringify(window.__cap)`. If it's truncated, read it key by key:
   `JSON.stringify(window.__cap.headings)`. Write the result to `capture/<width>.json`. The script
   returns the size of each key so you know what to page.
3. **States:** open menus, the phone menu, dropdowns, tabs, accordions and dialogs. Hover main
   buttons. Screenshot each one into `capture/states/` and describe it in `capture/notes.md`. Don't
   submit forms or sign in unless the user asks.
4. **Behaviour:** in `notes.md`, write down what each control does, the routes and pages, forms and
   validation, and empty or error states. Use `read_network_requests` only in Deep mode.
5. Restore the window size.

**Desktop or phone apps:** use computer use (load the `computer-use` skill first) to screenshot each
screen and state, and walk through each flow. Record screens, navigation, controls, data shown and
behaviour in `notes.md`. Nothing is decompiled.

**Games:** play or watch them, or use the user's description and video. Write a gameplay spec:
rules, controls, entities, scoring, win and lose conditions, levels, feel (speeds, timings). That
spec is what the check runs against.

**None (original):** turn the request and `reference/` pictures into a spec with acceptance
criteria.

Capture script (save as `capture.js`, paste its text into Chrome's javascript tool):

```js
(() => {
  const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0; };
  const box = el => { const r = el.getBoundingClientRect();
    return [Math.round(r.left + scrollX), Math.round(r.top + scrollY), Math.round(r.width), Math.round(r.height)]; };
  const txt = (el, n = 80) => (el.innerText || el.getAttribute('aria-label') || el.alt || '').replace(/\s+/g, ' ').trim().slice(0, n);
  const tally = {}; const bump = (k, v) => { if (!v) return; (tally[k] ||= {})[v] = (tally[k][v] || 0) + 1; };
  const all = [...document.body.querySelectorAll('*')].filter(vis);
  for (const el of all) { const s = getComputedStyle(el);
    bump('color', s.color); if (s.backgroundColor !== 'rgba(0, 0, 0, 0)') bump('background', s.backgroundColor);
    if (el.childNodes.length && [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) {
      bump('font', s.fontFamily.split(',')[0].replace(/["']/g, '').trim()); bump('size', s.fontSize); bump('weight', s.fontWeight); }
    if (s.borderRadius !== '0px') bump('radius', s.borderRadius); }
  const top = o => Object.entries(o || {}).sort((a, b) => b[1] - a[1]).slice(0, 12).map(([v, n]) => `${v} ×${n}`);
  const pick = (sel, n, f) => [...document.querySelectorAll(sel)].filter(vis).slice(0, n).map(f);
  const styleOf = el => { const s = getComputedStyle(el);
    return { font: `${s.fontWeight} ${s.fontSize}/${s.lineHeight} ${s.fontFamily.split(',')[0]}`, color: s.color, bg: s.backgroundColor, radius: s.borderRadius, padding: s.padding }; };
  window.__cap = ({
    url: location.href, title: document.title, viewport: [innerWidth, innerHeight],
    page: [document.documentElement.scrollWidth, document.documentElement.scrollHeight],
    meta: { description: document.querySelector('meta[name=description]')?.content || null, lang: document.documentElement.lang },
    palette: { text: top(tally.color), background: top(tally.background) },
    type: { fonts: top(tally.font), sizes: top(tally.size), weights: top(tally.weight) }, radii: top(tally.radius),
    landmarks: pick('header,nav,main,aside,footer,[role=banner],[role=navigation],[role=contentinfo]', 12, el => ({ tag: el.tagName.toLowerCase(), box: box(el), bg: getComputedStyle(el).backgroundColor })),
    headings: pick('h1,h2,h3', 40, el => ({ h: el.tagName.toLowerCase(), text: txt(el), box: box(el), ...styleOf(el) })),
    nav: pick('nav a, header a', 30, el => ({ text: txt(el, 40), href: el.getAttribute('href') })),
    buttons: pick('button,[role=button],a[class*=btn],a[class*=button],input[type=submit]', 20, el => ({ text: txt(el, 40), box: box(el), ...styleOf(el) })),
    inputs: pick('input:not([type=hidden]),select,textarea', 20, el => ({ type: el.type || el.tagName.toLowerCase(), name: el.name || null, placeholder: el.placeholder || null, box: box(el) })),
    images: pick('img,svg,picture,video', 30, el => ({ tag: el.tagName.toLowerCase(), alt: el.alt || null, box: box(el) })),
    sections: [...document.body.querySelectorAll('body > *, main > *, main > * > section')].filter(vis).filter(el => el.getBoundingClientRect().height > 40).slice(0, 30)
      .map(el => ({ tag: el.tagName.toLowerCase(), box: box(el), bg: getComputedStyle(el).backgroundColor, display: getComputedStyle(el).display, text: txt(el, 60) }))
  });
  return JSON.stringify(Object.fromEntries(Object.entries(window.__cap).map(([k, v]) => [k, JSON.stringify(v).length])));
})()
```

## 3. Build

- Load the frontend-design skill for visual work. Use the stack's normal scaffold. Build into `app/`.
- Take colours, fonts, sizes, radii and spacing from `capture/*.json`, not from guesses. Use CSS
  variables for the palette. Make the layout responsive at the three widths.
- Rebuild behaviour from `notes.md`. Games and apps get a **self-test**: automated tests for the
  spec's rules (Vitest, pytest, cargo test…), run in the workspace.
- Installing packages runs their install scripts. Prefer well-known packages. Use
  `npm install --ignore-scripts` where the stack allows it.
- Keep `craft.md` updated: decisions and their reasons.

## 4. Check

1. Build and serve `app/` locally, for example `npm run build && npx vite preview --port 4173`
   in the background, or `python3 -m http.server`.
2. Capture the build with the same script, using headless Chrome in the workspace (save as
   `capture_build.py`):

```python
"""Run capture.js on a local build at several widths. Usage: python3 -I capture_build.py <url> <capture.js> <out_prefix> [widths...]"""
import os, sys
from playwright.sync_api import sync_playwright
url, js, out = sys.argv[1:4]; widths = [int(w) for w in sys.argv[4:]] or [390, 768, 1440]
script = open(js).read()
with sync_playwright() as p:
    exe = next((c for c in ['/usr/bin/google-chrome', '/usr/bin/chromium'] if os.path.exists(c)), None)  # else Playwright's own
    br = p.chromium.launch(executable_path=exe, args=['--no-sandbox'])
    for w in widths:
        pg = br.new_page(viewport={'width': w, 'height': 900}); pg.goto(url, wait_until='networkidle')
        pg.evaluate(script); open(f'{out}-{w}.json', 'w').write(pg.evaluate('JSON.stringify(window.__cap)'))
        pg.screenshot(path=f'{out}-{w}.png', full_page=True); pg.close(); print('captured', w)
    br.close()
```

   Example: `python3 -I capture_build.py http://localhost:4173/ capture.js checks/round-1/build 390 768 1440`.
3. Score each width with `compare.py`. The original's viewport comes from Chrome, so compare
   each original capture with the build capture at the nearest width:

```python
"""Compare two capture.js results (original vs build) at the same width. Usage: python3 -I compare.py orig.json build.json"""
import json, re, sys
o, b = (json.load(open(p)) for p in sys.argv[1:3])
def vals(lst): return [re.sub(r' ×\d+$', '', x) for x in lst]
def jac(a, c): a, c = set(a), set(c); return 1.0 if not a and not c else len(a & c) / len(a | c)
def rgb(s): n = [float(x) for x in re.findall(r'[\d.]+', s)[:3]]; return n if len(n) == 3 else None
def near(a, c, tol=24):  # share of a's colours with a close match in c
    A, C = [x for x in map(rgb, a) if x], [x for x in map(rgb, c) if x]
    if not A: return 1.0
    return sum(any(max(abs(p - q) for p, q in zip(x, y)) <= tol for y in C) for x in A) / len(A)
def norm(t): return re.sub(r'\W+', ' ', t.lower()).strip()
def seq(a, c):  # order-aware overlap of text lists (LCS / longest)
    a, c = [norm(x) for x in a if norm(x)], [norm(x) for x in c if norm(x)]
    if not a and not c: return 1.0
    m = [[0] * (len(c) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a)):
        for j in range(len(c)): m[i+1][j+1] = m[i][j] + 1 if a[i] == c[j] else max(m[i][j+1], m[i+1][j])
    return m[-1][-1] / max(len(a), len(c))
def ratio(x, y): return 1.0 if max(x, y) == 0 else min(x, y) / max(x, y)
scores = {
  'text colours': near(vals(o['palette']['text'][:6]), vals(b['palette']['text'])),
  'backgrounds': near(vals(o['palette']['background'][:6]), vals(b['palette']['background'])),
  'fonts': jac([v.lower() for v in vals(o['type']['fonts'][:3])], [v.lower() for v in vals(b['type']['fonts'][:3])]),
  'font sizes': jac(vals(o['type']['sizes'][:6]), vals(b['type']['sizes'][:6])),
  'headings (text+order)': seq([h['text'] for h in o['headings']], [h['text'] for h in b['headings']]),
  'navigation': seq([n['text'] for n in o['nav']], [n['text'] for n in b['nav']]),
  'buttons': seq([x['text'] for x in o['buttons']], [x['text'] for x in b['buttons']]),
  'form fields': ratio(len(o['inputs']), len(b['inputs'])),
  'images': ratio(len(o['images']), len(b['images'])),
  'sections': ratio(len(o['sections']), len(b['sections'])),
  'page height': ratio(o['page'][1], b['page'][1]),
  'no sideways scroll': 1.0 if b['page'][0] <= b['viewport'][0] + 1 else 0.0,
}
print(f"Width {o['viewport'][0]}px vs {b['viewport'][0]}px")
for k, v in scores.items(): print(f"  {k:24s} {v*100:5.0f}%" + ("   <- fix" if v < .8 else ""))
print(f"  {'OVERALL':24s} {sum(scores.values())/len(scores)*100:5.0f}%")
oh = {norm(h['text']) for h in o['headings']}; bh = {norm(h['text']) for h in b['headings']}
if oh - bh: print('  Missing headings:', sorted(oh - bh)[:10])
on = {norm(n['text']) for n in o['nav']}; bn = {norm(n['text']) for n in b['nav']}
if on - bn: print('  Missing nav items:', sorted(on - bn)[:10])
for h in o['headings'][:8]:
    m = next((x for x in b['headings'] if norm(x['text']) == norm(h['text'])), None)
    if m and m['font'] != h['font']: print(f"  Heading '{h['text'][:30]}': font {m['font']} should be {h['font']}")
```

4. Look at the screenshots side by side, because the score doesn't see everything: imagery,
   alignment, spacing rhythm. Also check every state in `capture/states/`, and run the self-test.
5. Write `checks/round-N/report.md` with the scores per width, the "fix" items, missing
   headings and nav items, visual differences, and failing tests.

**Ready when:** OVERALL ≥ 85% at every width, no "<- fix" item left that matters, every state and
behaviour from `notes.md` present, self-tests pass, and the request checklist is complete. For an
original build with no target, only the checklist and the tests apply.

## 5. Refine

Fix the report's items, most visible first, then check again. Stop when the build is ready or the
rounds run out. Then tell the user what's still off, and ask whether to do another round.

## 6. Ready (hand over)

- One zip of `app/` with its folder paths, plus `craft.md` and the last check report, sent with
  SendUserFile.
- A static web build can also be published as an artifact, so the user gets a preview link.
- Tell the user: the stack, how it runs, the last scores per width, what doesn't match yet, and what
  used placeholders instead of the original's assets.
- For changes later, start from `craft.md` and the last report, not from scratch.