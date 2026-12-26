"""Builds docs/explorer/index.html, the interactive companion to the pattern READMEs.

    uv run python docs/explorer/build.py

Reads, for every folder in patterns/:
  - storyboard.py   the STORYBOARD dict (the same one src/swarmbench/viz.py renders into the README GIFs)
  - README.md       title, one-line summary (the blockquote under the title), facts table,
                    "What makes it different" and "When it should help" sections
  - SOURCE.md       only checked for existence, to link to it
and docs/ARCHITECTURES.md for the pattern order, short builder names (table fallback) and the overview text.
Colours and box geometry are read from src/swarmbench/viz.py (THEMES, BOX_W, BOX_H, W, H), so the page and
the GIFs stay one system.

Writes one self-contained HTML file (inline CSS, inline JS, data embedded as JSON, no network requests),
using docs/explorer/template.html as the shell. Standard library only. The output is deterministic.
"""
from __future__ import annotations

import ast
import html
import importlib.util
import json
import posixpath
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PATTERNS = ROOT / "patterns"
VIZ = ROOT / "src" / "swarmbench" / "viz.py"
ARCH = ROOT / "docs" / "ARCHITECTURES.md"
TEMPLATE = HERE / "template.html"
OUT = HERE / "index.html"
BASELINE = "single_agent"
# Where links in the generated page are resolved from: docs/explorer/ -> repo root.
TO_ROOT = "../../"


# ---------------------------------------------------------------- viz.py constants (parsed, not imported)

def _eval_node(node):
    """literal_eval that also understands dict(k=v, ...) calls, as used in viz.THEMES."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "dict" and not node.args:
        return {kw.arg: _eval_node(kw.value) for kw in node.keywords}
    if isinstance(node, ast.Dict):
        return {_eval_node(k): _eval_node(v) for k, v in zip(node.keys, node.values)}
    return ast.literal_eval(node)


def read_viz_constants() -> dict:
    tree = ast.parse(VIZ.read_text(encoding="utf-8"))
    found = {}
    for stmt in tree.body:
        if not isinstance(stmt, ast.Assign):
            continue
        for target in stmt.targets:
            if isinstance(target, ast.Name):
                found[target.id] = _eval_node(stmt.value)
            elif isinstance(target, ast.Tuple) and isinstance(stmt.value, ast.Tuple):
                for t, v in zip(target.elts, stmt.value.elts):
                    if isinstance(t, ast.Name):
                        found[t.id] = _eval_node(v)
    missing = [k for k in ("THEMES", "BOX_W", "BOX_H", "W", "H") if k not in found]
    if missing:
        sys.exit(f"build.py: could not read {missing} from {VIZ}")
    return {k: found[k] for k in ("THEMES", "BOX_W", "BOX_H", "W", "H")}


# ---------------------------------------------------------------- minimal Markdown -> HTML (escaped)

def resolve_link(url: str, base: str) -> tuple[str, str | None]:
    """Rewrite a link found in a file under `base` (repo-relative dir) so it works from docs/explorer/.
    Returns (href, pattern name if it points at a pattern's README.md without a fragment)."""
    if re.match(r"^[a-z][a-z0-9+.-]*:", url, re.I):
        return url, None
    path, _, frag = url.partition("#")
    if not path:  # same-file anchor
        path = "README.md" if base.startswith("patterns/") else ""
    target = posixpath.normpath(posixpath.join(base, path)) if path else base
    m = re.fullmatch(r"patterns/([A-Za-z0-9_]+)/README\.md", target)
    href = TO_ROOT + target + ("#" + frag if frag else "")
    return href, (m.group(1) if m and not frag else None)


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def inline(s: str, base: str, tokens: list[str] | None = None) -> str:
    top = tokens is None
    if top:
        tokens = []

    def stash(h: str) -> str:
        tokens.append(h)
        return f"\x00{len(tokens) - 1}\x00"

    def link(m):
        href, pat = resolve_link(m.group(2), base)
        extra = f' data-pattern="{esc(pat)}"' if pat else ""
        ext = ' rel="noopener"' if href.startswith("http") else ""
        return stash(f'<a href="{esc(href)}"{extra}{ext}>{inline(m.group(1), base, tokens)}</a>')

    if top:
        s = re.sub(r"`([^`]+)`", lambda m: stash(f"<code>{esc(m.group(1))}</code>"), s)
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, s)
        s = re.sub(r"<(https?://[^>\s]+)>", lambda m: stash(f'<a href="{esc(m.group(1))}" rel="noopener">{esc(m.group(1))}</a>'), s)
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\s][^*]*?)\*(?![\w*])", r"<em>\1</em>", s)
    while top and "\x00" in s:
        s = re.sub(r"\x00(\d+)\x00", lambda m: tokens[int(m.group(1))], s)
    return s


def plain(s: str) -> str:
    """Markdown inline -> plain text."""
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = s.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


def _cells(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


ITEM = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")


def blocks(text: str, base: str) -> str:
    lines = text.splitlines()
    out: list[str] = []
    i, n = 0, len(lines)

    def starts_block(ln: str) -> bool:
        return bool(ITEM.match(ln)) or ln.startswith(("```", "|", ">", "#"))

    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            j = i + 1
            while j < n and not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + esc("\n".join(lines[i + 1:j])) + "</code></pre>")
            i = j + 1
        elif line.lstrip().startswith("|"):
            rows = []
            while i < n and lines[i].lstrip().startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            rows = [r for r in rows if not all(re.fullmatch(r":?-+:?", c or "-") for c in r)]
            if rows:
                head, body = rows[0], rows[1:]
                t = ["<div class=\"table-wrap\"><table><thead><tr>"]
                t += [f"<th>{inline(c, base)}</th>" for c in head]
                t.append("</tr></thead><tbody>")
                for r in body:
                    t.append("<tr>" + "".join(f"<td>{inline(c, base)}</td>" for c in r) + "</tr>")
                t.append("</tbody></table></div>")
                out.append("".join(t))
        elif ITEM.match(line):
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items: list[str] = []
            while i < n:
                ln = lines[i]
                if ITEM.match(ln):
                    items.append(ITEM.sub("", ln, count=1))
                elif ln.strip() and items and not starts_block(ln):
                    items[-1] += " " + ln.strip()
                elif not ln.strip() and i + 1 < n and ITEM.match(lines[i + 1]):
                    pass
                else:
                    break
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x, base)}</li>" for x in items) + f"</{tag}>")
        elif line.startswith(">"):
            q = []
            while i < n and lines[i].startswith(">"):
                q.append(lines[i][1:].strip())
                i += 1
            out.append("<blockquote>" + blocks("\n".join(q), base) + "</blockquote>")
        elif line.startswith("#"):
            level = min(len(line) - len(line.lstrip("#")) + 2, 6)
            out.append(f"<h{level}>{inline(line.lstrip('#').strip(), base)}</h{level}>")
            i += 1
        else:
            para = []
            while i < n and lines[i].strip() and not (para and starts_block(lines[i])):
                para.append(lines[i].strip())
                i += 1
            out.append("<p>" + inline(" ".join(para), base) + "</p>")
    return "".join(out)


def section(md: str, heading_prefix: str) -> tuple[str, str] | None:
    """(heading text, body) of the first '## <heading_prefix>...' section."""
    m = re.search(rf"^## ({re.escape(heading_prefix)}[^\n]*)\n(.*?)(?=^## |\Z)", md, re.M | re.S)
    return (m.group(1).strip(), m.group(2).strip()) if m else None


# ---------------------------------------------------------------- docs/ARCHITECTURES.md

def read_architectures() -> dict:
    md = ARCH.read_text(encoding="utf-8") if ARCH.exists() else ""
    order, table = [], {}
    for line in md.splitlines():
        m = re.match(r"^\|\s*(\d+)\s*\|\s*`([A-Za-z0-9_]+)`\s*\|(.*)\|\s*$", line)
        if m:
            cells = _cells(m.group(3))
            order.append(m.group(2))
            if len(cells) >= 3:
                table[m.group(2)] = {"number": int(m.group(1)), "builder": cells[0], "source": cells[1],
                                     "evidence": cells[2]}
    baseline = re.search(r"^\*\*`single_agent`\*\*:\s*(.+)$", md, re.M)
    intro = re.search(r"^# [^\n]*\n+(.*?)\n\n", md, re.S)
    limits = section(md, "Limits that apply across the board")
    intro_md = ""
    if intro:  # drop sentences that point at the doc's own table ("the column below"), which the page does not show
        intro_md = " ".join(s for s in re.split(r"(?<=\.)\s+", intro.group(1).strip()) if "below" not in s)
    return {
        "order": order,
        "table": table,
        "baseline_line": baseline.group(1).strip() if baseline else "",
        "intro_html": blocks(intro_md, "docs") if intro_md else "",
        "limits": {"heading": limits[0], "html": blocks(limits[1], "docs")} if limits else None,
    }


# ---------------------------------------------------------------- per pattern

def load_storyboard(d: Path, viz: dict) -> dict | None:
    path = d / "storyboard.py"
    if not path.exists():
        return None
    try:
        spec = importlib.util.spec_from_file_location(f"explorer_storyboard_{d.name}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sb = mod.STORYBOARD
        nodes = sb["nodes"]
        out = {
            "title": sb["title"],
            "nodes": [{"id": nid, "label": n["label"], "x": n["pos"][0], "y": n["pos"][1],
                       "kind": n.get("kind", "agent"), "w": n.get("w", viz["BOX_W"])} for nid, n in nodes.items()],
            "groups": [{"label": g.get("label", ""), "nodes": list(g["nodes"])} for g in sb.get("groups", [])],
            "frames": [],
        }
        for k, f in enumerate(sb["frames"], 1):
            refs = list(f.get("active", [])) + [x for e in f.get("edges", []) for x in e[:2]]
            bad = [x for x in refs if x not in nodes]
            if bad or not f.get("caption"):
                raise ValueError(f"frame {k}: unknown nodes {bad}" if bad else f"frame {k}: no caption")
            out["frames"].append({
                "caption": f["caption"] + (f" ({f['note']})" if f.get("note") else ""),
                "active": list(f.get("active", [])),
                "edges": [[e[0], e[1], e[2] if len(e) > 2 and e[2] else ""] for e in f.get("edges", [])],
                "hold": float(f.get("hold", 3.2)),
            })
        for g in out["groups"]:
            if any(x not in nodes for x in g["nodes"]):
                raise ValueError(f"group {g['label']}: unknown node")
        if not out["frames"]:
            raise ValueError("no frames")
        return out
    except Exception as exc:  # a half-edited storyboard should not break the whole page
        print(f"warning: {d.name}/storyboard.py skipped: {exc}", file=sys.stderr)
        return None


def read_readme(d: Path) -> dict:
    path = d / "README.md"
    if not path.exists():
        return {}
    md = path.read_text(encoding="utf-8")
    base = f"patterns/{d.name}"
    title = re.search(r"^# (.+)$", md, re.M)
    quote = re.search(r"^# .+\n+((?:>.*\n?)+)", md, re.M)
    facts = []
    head = md.split("\n## ", 1)[0]
    for line in head.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = _cells(line)
        if len(cells) < 2 or not cells[0] or re.fullmatch(r":?-+:?", cells[0]):
            continue
        key = plain(cells[0])
        facts.append((key, cells[1]))
    out = {
        "title": plain(title.group(1)) if title else "",
        "summary_md": " ".join(l[1:].strip() for l in quote.group(1).splitlines()) if quote else "",
        "facts": facts,
        "base": base,
    }
    for key, prefix in (("different", "What makes it different"), ("when", "When it should help")):
        s = section(md, prefix)
        if s:
            out[key] = {"heading": s[0], "html": blocks(s[1], base)}
    return out


def fact(facts, *keys):
    for k, v in facts:
        if k.lower() in keys:
            return v
    return ""


def build_pattern(d: Path, arch: dict, viz: dict) -> dict:
    name = d.name
    sb = load_storyboard(d, viz)
    rd = read_readme(d)
    base = f"patterns/{name}"
    facts = rd.get("facts", [])
    row = arch["table"].get(name, {})

    summary_md = rd.get("summary_md") or (arch["baseline_line"] if name == BASELINE else "")
    builder_md = fact(facts, "built by") or row.get("builder", "") or fact(facts, "role")
    source_md = fact(facts, "source") or row.get("source", "")
    evidence_md = fact(facts, "published evidence") or row.get("evidence", "")
    src_link = re.search(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", source_md)

    shown = [(k, v) for k, v in facts if k.lower() not in ("implementation", "provenance")]
    links = [(label, TO_ROOT + f"{base}/{fname}") for label, fname in
             (("README.md", "README.md"), ("SOURCE.md", "SOURCE.md"), ("pattern.py", "pattern.py"))
             if (d / fname).exists()]
    return {
        "name": name,
        "number": row.get("number"),
        "baseline": name == BASELINE,
        "title": rd.get("title") or (sb["title"] if sb else name),
        "summary_html": inline(summary_md, base),
        "summary_text": plain(summary_md),
        "builder_short": plain(row.get("builder", "")) or plain(builder_md),
        "builder": plain(builder_md),
        "source_label": src_link.group(1) if src_link else "",
        "source_url": src_link.group(2) if src_link else "",
        "evidence": plain(evidence_md),
        "facts": [[k, inline(v, base)] for k, v in shown] or (
            [[k, inline(v, "docs")] for k, v in (("Built by", row.get("builder", "")), ("Source", row.get("source", "")),
                                                 ("Published evidence", row.get("evidence", ""))) if v]),
        "different": rd.get("different"),
        "when": rd.get("when"),
        "links": [{"label": a, "href": b} for a, b in links],
        "storyboard": sb,
    }


def main() -> None:
    viz = read_viz_constants()
    arch = read_architectures()
    dirs = sorted(p for p in PATTERNS.iterdir() if p.is_dir() and (p / "pattern.py").exists())
    names = [p.name for p in dirs]
    rank = {BASELINE: -1, **{n: i for i, n in enumerate(arch["order"])}}
    dirs.sort(key=lambda p: (rank.get(p.name, len(names)), p.name))
    data = {
        "geometry": {"W": viz["W"], "H": viz["H"], "BOX_W": viz["BOX_W"], "BOX_H": viz["BOX_H"]},
        "intro_html": arch["intro_html"],
        "limits": arch["limits"],
        "patterns": [build_pattern(d, arch, viz) for d in dirs],
    }
    def var_block(colours):
        return "".join(f"--{k.replace('_', '-')}:{v};" for k, v in colours.items())

    themes = viz["THEMES"]
    theme_css = (
        f":root{{color-scheme:light;{var_block(themes['light'])}}}\n"
        f"@media (prefers-color-scheme: dark){{:root:not([data-theme=\"light\"]){{color-scheme:dark;{var_block(themes['dark'])}}}}}\n"
        f":root[data-theme=\"dark\"]{{color-scheme:dark;{var_block(themes['dark'])}}}\n"
    )
    payload = json.dumps(data, ensure_ascii=False, indent=None, separators=(",", ":"))
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    page = TEMPLATE.read_text(encoding="utf-8")
    for marker, value in (("/*THEME_VARS*/", theme_css), ("__DATA_JSON__", payload)):
        if marker not in page:
            sys.exit(f"build.py: marker {marker} missing from {TEMPLATE.name}")
        page = page.replace(marker, value)
    OUT.write_text(page, encoding="utf-8", newline="\n")
    with_sb = sum(1 for p in data["patterns"] if p["storyboard"])
    print(f"wrote {OUT.relative_to(ROOT).as_posix()}  {OUT.stat().st_size / 1024:.0f} KB  "
          f"({len(data['patterns'])} patterns, {with_sb} with storyboards)")


if __name__ == "__main__":
    main()
