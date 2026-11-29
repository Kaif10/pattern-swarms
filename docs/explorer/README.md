# Architecture explorer

An interactive companion to the pattern READMEs. GitHub READMEs cannot run JavaScript, so they show each architecture as a Mermaid diagram and an animated GIF. This page plays the same step-by-step runs in the browser, where you can pause, step, jump and compare.

What it does:

- Lists the baseline and the nine architectures, with who built each and its one-line summary.
- Draws the selected pattern's storyboard as SVG, step by step: the boxes, the messages between them and the caption. Play, pause, previous and next, a step slider, numbered step dots and a speed control. On the keyboard, left and right arrows step and space plays or pauses.
- Click a box to see which steps it is active in, then jump to any of them.
- Under the stage: the summary, the facts table, "What makes it different" and "When it should help" from the pattern's README, and links to its `README.md`, `SOURCE.md` and `pattern.py`.
- **Compare** plays two patterns side by side.
- Light and dark themes follow your system setting, and a button switches between them. If your system asks for reduced motion, the page does not autoplay and switches steps without animation.

## Open it

Double-click `index.html`. It is one self-contained file with no network requests (no CDN, no web fonts), so it works offline and in a private repo.

Or serve the folder:

```
uv run python -m http.server -d docs/explorer
```

and open <http://localhost:8000>. The links to each pattern's files are relative (`../../patterns/<name>/...`), so they work when the page is opened from a checkout of the repo. A pattern can be linked directly: `index.html#claim_board`, or `index.html#compare=claim_board,planner_worker_judge` for the compare view.

## Regenerate it

`index.html` is generated. Do not edit it by hand. After changing a storyboard, a pattern README or the page itself, run:

```
uv run python docs/explorer/build.py
```

The build uses only the standard library and is deterministic: running it twice gives the same file.

| File | Role |
|---|---|
| `build.py` | Collects the data and writes `index.html` |
| `template.html` | The page shell: CSS, JavaScript and the placeholders that `build.py` fills in |
| `index.html` | The generated page |

## Where the content comes from

The page shows no text of its own about the architectures. Everything comes from files in the repo:

- **Steps, boxes, arrows and captions:** `patterns/<name>/storyboard.py`, the same `STORYBOARD` dicts that `src/swarmbench/viz.py` renders into the README GIFs. The page and the GIFs show the same runs.
- **Colours and box sizes:** `THEMES`, `BOX_W` and `BOX_H` read from `src/swarmbench/viz.py`, so the page matches the GIFs.
- **Title, summary, facts, "What makes it different" and "When it should help":** `patterns/<name>/README.md`. The summary is the blockquote under the title; the facts are the table under it.
- **Pattern order, short builder names and the "About the selection" text:** `docs/ARCHITECTURES.md`.

A pattern without a `storyboard.py` is still listed, with its README details and a note in place of the stage. A storyboard that fails to load (for example, one that is half-edited) is skipped with a warning instead of breaking the build.
