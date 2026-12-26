"""Renders each architecture's storyboard into animated GIFs (light and dark) for its README.

A storyboard (patterns/<name>/storyboard.py, a module-level STORYBOARD dict) is a list of frames over a
fixed set of boxes. Each frame highlights the agents that act in that step, draws the messages they send,
and carries a one-line caption. Storyboards are reviewed against SOURCE.md and
against the code like any other documentation. Captions show the design as published. An optional "note" says
where our build differs, and a node "tag" marks a box that exists only in the original or only in our benchmark.
Rendering also rewrites the "same steps as text" list in the pattern's README, so the two cannot drift apart.

    uv run python -m swarmbench.viz            # render every pattern that has a storyboard
    uv run python -m swarmbench.viz claim_board

STORYBOARD = {
    "title": "Readable name",
    "nodes": {"lead": {"label": "Lead agent", "pos": (50, 48), "kind": "agent"}, ...},
        # pos: centre in a 100 x 60 grid (y up). kind: agent | store | output. optional "w" (box width).
    "groups": [{"label": "Shared workspace", "nodes": ["a", "b"]}],     # optional dashed frames
    "frames": [{"caption": "...", "active": ["lead"], "edges": [("lead", "w1", "brief")], "hold": 3.0}, ...],
}
"""
from __future__ import annotations

import importlib.util
import io
import re
import sys
import textwrap
from pathlib import Path

W, H = 100, 60  # storyboard grid
BOX_W, BOX_H = 17, 7
THEMES = {
    "light": dict(bg="#ffffff", fg="#1f2328", muted="#8c959f", box="#f6f8fa", edge_idle="#d0d7de",
                  agent="#0969da", store="#8250df", output="#1a7f37", active_fg="#ffffff", group="#afb8c1",
                  label_bg="#ffffff", caption_bg="#f6f8fa"),
    "dark": dict(bg="#0d1117", fg="#e6edf3", muted="#7d8590", box="#161b22", edge_idle="#30363d",
                 agent="#2f81f7", store="#a371f7", output="#3fb950", active_fg="#ffffff", group="#484f58",
                 label_bg="#0d1117", caption_bg="#161b22"),
}


def load_storyboard(pattern_dir: Path) -> dict | None:
    path = pattern_dir / "storyboard.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location(f"storyboard_{pattern_dir.name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.STORYBOARD


def validate(sb: dict) -> list[str]:
    """Problems with a storyboard (unknown node ids, missing fields). Empty list means valid."""
    problems = []
    nodes = sb.get("nodes", {})
    for key in ("title", "nodes", "frames"):
        if key not in sb:
            problems.append(f"missing {key}")
    for nid, n in nodes.items():
        if "label" not in n or "pos" not in n:
            problems.append(f"node {nid}: needs label and pos")
        elif not (0 <= n["pos"][0] <= W and 0 <= n["pos"][1] <= H):
            problems.append(f"node {nid}: pos outside the {W}x{H} grid")
    placed = [(nid, n) for nid, n in nodes.items() if "pos" in n]
    for i, (a, na) in enumerate(placed):  # boxes must not overlap (1 unit of clearance)
        for b, nb in placed[i + 1:]:
            if (abs(na["pos"][0] - nb["pos"][0]) < (na.get("w", BOX_W) + nb.get("w", BOX_W)) / 2 + 1
                    and abs(na["pos"][1] - nb["pos"][1]) < BOX_H + 1):
                problems.append(f"nodes {a} and {b} overlap")
    for g in sb.get("groups", []):
        problems += [f"group {g.get('label')}: unknown node {x}" for x in g.get("nodes", []) if x not in nodes]
    for i, f in enumerate(sb.get("frames", []), 1):
        if not f.get("caption"):
            problems.append(f"frame {i}: no caption")
        problems += [f"frame {i}: unknown active node {x}" for x in f.get("active", []) if x not in nodes]
        for e in f.get("edges", []):
            problems += [f"frame {i}: unknown edge node {x}" for x in e[:2] if x not in nodes]
    return problems


def _box_edge_point(c, target, w, h):
    """Point where the line from box centre c towards target leaves the box."""
    dx, dy = target[0] - c[0], target[1] - c[1]
    if dx == 0 and dy == 0:
        return c
    sx = (w / 2) / abs(dx) if dx else float("inf")
    sy = (h / 2) / abs(dy) if dy else float("inf")
    s = min(sx, sy)
    return c[0] + dx * s, c[1] + dy * s


def render_frame(sb: dict, frame: dict, index: int, total: int, theme: str):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

    t = THEMES[theme]
    fig = plt.figure(figsize=(11, 6.6), dpi=100)
    fig.patch.set_facecolor(t["bg"])
    ax = fig.add_axes([0, 0.17, 1, 0.76])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    nodes = sb["nodes"]
    active = set(frame.get("active", []))

    for g in sb.get("groups", []):
        xs = [nodes[n]["pos"][0] for n in g["nodes"]]
        ys = [nodes[n]["pos"][1] for n in g["nodes"]]
        ws = [nodes[n].get("w", BOX_W) for n in g["nodes"]]
        x0 = min(x - w / 2 for x, w in zip(xs, ws)) - 2.5
        x1 = max(x + w / 2 for x, w in zip(xs, ws)) + 2.5
        y0, y1 = min(ys) - BOX_H / 2 - 2.5, max(ys) + BOX_H / 2 + 4.5
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fill=False, ls=(0, (4, 3)), lw=1.2, ec=t["group"]))
        ax.text(x0 + 1, y1 - 1.6, g["label"], fontsize=9, color=t["muted"], va="center", ha="left")

    pairs = {(e[0], e[1]) for e in frame.get("edges", [])}
    for src, dst, *rest in frame.get("edges", []):
        a, b = nodes[src], nodes[dst]
        p0 = _box_edge_point(a["pos"], b["pos"], a.get("w", BOX_W) + 1, BOX_H + 1)
        p1 = _box_edge_point(b["pos"], a["pos"], b.get("w", BOX_W) + 1, BOX_H + 1)
        color = t[a.get("kind", "agent")]
        rad = 0.3 if (dst, src) in pairs else 0.08  # a two-way exchange: bow the arrows apart
        ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=16, lw=2.2, color=color,
                                     connectionstyle=f"arc3,rad={rad}", zorder=3))
        if rest and rest[0]:
            # midpoint of matplotlib's arc3 curve: control point is mid + rad * (dy, -dx)
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            mx, my = (p0[0] + p1[0]) / 2 + rad * dy / 2, (p0[1] + p1[1]) / 2 - rad * dx / 2
            ax.text(mx, my, rest[0], fontsize=9, color=t["fg"], ha="center", va="center", zorder=5,
                    bbox=dict(boxstyle="round,pad=0.25", fc=t["label_bg"], ec=color, lw=0.8))

    for nid, n in nodes.items():
        x, y = n["pos"]
        w = n.get("w", BOX_W)
        kind = n.get("kind", "agent")
        on = nid in active
        fill = t[kind] if on else t["box"]
        edge = t[kind] if on else t["edge_idle"]
        style = "round,pad=0.4,rounding_size=1.6" if kind != "store" else "square,pad=0.4"
        ax.add_patch(FancyBboxPatch((x - w / 2, y - BOX_H / 2), w, BOX_H, boxstyle=style, fc=fill, ec=edge,
                                    lw=2.0 if on else 1.2, ls=(0, (4, 3)) if n.get("tag") else "-", zorder=4))
        if n.get("tag"):
            ax.text(x, y - BOX_H / 2 - 1.9, n["tag"], fontsize=8.5, style="italic", color=t["muted"], ha="center",
                    va="center", zorder=6)
        ax.text(x, y, n["label"], fontsize=10, ha="center", va="center", zorder=6, wrap=True,
                color=t["active_fg"] if on else (t["fg"] if kind != "store" else t["muted"]),
                fontweight="bold" if on else "normal")

    fig.text(0.02, 0.955, sb["title"], fontsize=15, fontweight="bold", color=t["fg"], va="center")
    fig.text(0.98, 0.955, f"step {index} of {total}", fontsize=10, color=t["muted"], va="center", ha="right")
    fig.patches.append(Rectangle((0, 0), 1, 0.16, transform=fig.transFigure, fc=t["caption_bg"], ec="none"))
    note = frame.get("note")
    fig.text(0.5, 0.105 if note else 0.08, textwrap.fill(frame["caption"], 112), fontsize=12, color=t["fg"], ha="center",
             va="center")
    if note:
        fig.text(0.5, 0.034, textwrap.fill(note, 135), fontsize=10, style="italic", color=t["muted"], ha="center",
                 va="center")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=t["bg"])
    plt.close(fig)
    buf.seek(0)
    from PIL import Image

    return Image.open(buf).convert("RGB")


def steps_text(sb: dict) -> str:
    """The storyboard as a numbered list, for the README."""
    return "\n".join(f"{i}. {f['caption']}" + (f" *({f['note']})*" if f.get("note") else "")
                     for i, f in enumerate(sb["frames"], 1))


def sync_readme(pattern_dir: Path) -> None:
    path = pattern_dir / "README.md"
    text = path.read_text(encoding="utf-8")
    block = re.compile(r"(<summary>The same steps as text</summary>\n\n).*?(\n\n</details>)", re.DOTALL)
    new, n = block.subn(lambda m: m[1] + steps_text(load_storyboard(pattern_dir)) + m[2], text)
    if n != 1:
        raise ValueError(f"{pattern_dir.name}: README needs exactly one 'same steps as text' block, found {n}")
    path.write_text(new, encoding="utf-8")


def render(pattern_dir: Path, out_dir: Path | None = None) -> list[Path]:
    sb = load_storyboard(pattern_dir)
    if sb is None:
        return []
    problems = validate(sb)
    if problems:
        raise ValueError(f"{pattern_dir.name}: " + "; ".join(problems))
    out_dir = out_dir or pattern_dir / "assets"
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    frames = sb["frames"]
    for theme in THEMES:
        images = [render_frame(sb, f, i, len(frames), theme) for i, f in enumerate(frames, 1)]
        # long enough to read: about 28 characters a second
        durations = [int(1000 * max(f.get("hold", 3.2), len(f["caption"] + f.get("note", "")) / 28)) for f in frames]
        durations[-1] = max(durations[-1], 5000)
        path = out_dir / f"run-{theme}.gif"
        paletted = [im.quantize(colors=64, method=2) for im in images]
        paletted[0].save(path, save_all=True, append_images=paletted[1:], duration=durations, loop=0, optimize=True,
                         disposal=1)
        written.append(path)
    return written


def main(argv=None) -> None:
    from .registry import root

    names = (argv if argv is not None else sys.argv[1:]) or [p.name for p in sorted((root() / "patterns").iterdir())]
    for name in names:
        sync_readme(root() / "patterns" / name)
        for path in render(root() / "patterns" / name):
            print(f"{path}  {path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
