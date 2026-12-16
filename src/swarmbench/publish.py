"""Regenerate every results table in the docs from the raw data in docs/results/.

    uv run swarmbench publish            # rewrite tables in place
    uv run swarmbench publish --check    # exit 1 if any table is out of date (for CI)

docs/results/runs.json lists the runs, newest first:

    [{"id": "claude-2026-12-01", "title": "Claude run, 2026-12-01", "models": "Opus 5.5 + Sonnet 5.5",
      "files": ["claude-2026-12-01.json"]}, ...]

Each file holds result rows: a .jsonl of rows (the runner's results.jsonl format), or a .json whose
"results" key is a list of rows. A row needs pattern, score and either family+instance or task; tokens,
cost_usd, llm_calls, agents and status are used when present. Within a run, rows marked "superseded" or
stopped by the spending cap ("session_cap_reached") are dropped, and the last remaining row for each
(pattern, instance) wins, so a completion or re-run replaces the attempt it repeats.

Tables are written between markers, so the prose around them is never touched:

    <!-- publish:table RUN_ID -->            full table (docs/RESULTS.md)
    <!-- publish:table RUN_ID compact -->    short table (README.md)
    ... generated ...
    <!-- /publish -->
    <!-- publish:pattern -->                 a pattern's own scores (patterns/*/README.md)
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

BASELINE = "single_agent"
DROP_STATUS = {"session_cap_reached"}
BLOCK = re.compile(r"(<!-- publish:(table [^ ]+(?: compact)?|pattern) -->\n)(.*?)(<!-- /publish -->)", re.S)


def load_runs(results_dir: Path) -> list[dict]:
    runs = json.loads((results_dir / "runs.json").read_text(encoding="utf-8"))
    for run in runs:
        raw = []
        for name in run["files"]:
            text = (results_dir / name).read_text(encoding="utf-8")
            if name.endswith(".jsonl"):
                raw += [json.loads(line) for line in text.splitlines() if line.strip()]
            else:
                raw += json.loads(text)["results"]
        latest = {}
        for r in raw:
            if r.get("superseded") or r.get("status") in DROP_STATUS:
                continue
            instance = r.get("instance") or r["task"]
            r = {**r, "instance": instance, "family": r.get("family") or instance.split("-")[0]}
            latest[(r["pattern"], instance)] = r
        run["rows"] = list(latest.values())
    return runs


def summarise(rows: list[dict]) -> tuple[list[str], list[dict]]:
    families = sorted({r["family"] for r in rows})
    by_pattern = defaultdict(list)
    for r in rows:
        by_pattern[r["pattern"]].append(r)
    base = {r["instance"]: r for r in by_pattern.get(BASELINE, [])}
    out = []
    for p, rs in by_pattern.items():
        fam = {f: mean(r["score"] for r in rs if r["family"] == f) for f in families if any(r["family"] == f for r in rs)}
        avg = lambda key: mean(r[key] for r in rs) if all(isinstance(r.get(key), (int, float)) for r in rs) else None
        shared = [r for r in rs if r["instance"] in base and r.get("tokens") and base[r["instance"]].get("tokens")]
        ratio = (sum(r["tokens"] for r in shared) / sum(base[r["instance"]]["tokens"] for r in shared)) if shared else None
        out.append({"pattern": p, "mean": mean(fam.values()), "families": fam, "tokens": avg("tokens"),
                    "ratio": ratio, "cost": avg("cost_usd"), "calls": avg("llm_calls"), "agents": avg("agents")})
    out.sort(key=lambda t: (-t["mean"], t["pattern"]))
    return families, out


def _num(v, fmt):
    return "-" if v is None else format(v, fmt)


def table(run: dict, link_prefix: str, compact: bool) -> str:
    families, rows = summarise(run["rows"])
    if run.get("per_benchmark"):  # setups ran different benchmark sets, so a cross-benchmark mean would mislead
        order = run.get("order", [])
        rows.sort(key=lambda t: order.index(t["pattern"]) if t["pattern"] in order else len(order))
        head = "| Architecture | " + " | ".join(families) + " |\n|" + "---|" * (len(families) + 1) + "\n"
        return head + "".join(
            f"| [{t['pattern']}]({link_prefix}{t['pattern']}/README.md){' (baseline)' if t['pattern'] == BASELINE else ''} | "
            + " | ".join(f"{t['families'][f]:.2f}" if f in t["families"] else "not run" for f in families) + " |\n"
            for t in rows)
    cols = ["Architecture", "Mean", *families, "Tokens vs single agent"]
    if not compact:
        cols += ["Tokens per run", "Agents", "Model calls", "$ per run"]
    keep = [c for c in cols]
    lines = []
    for t in rows:
        name = f"[{t['pattern']}]({link_prefix}{t['pattern']}/README.md)" + (" (baseline)" if t["pattern"] == BASELINE else "")
        cells = [name, f"{t['mean']:.2f}", *[f"{t['families'][f]:.2f}" if f in t["families"] else "-" for f in families],
                 "-" if t["ratio"] is None else f"{t['ratio']:.1f}×"]
        if not compact:
            cells += [_num(t["tokens"], ",.0f"), _num(t["agents"], ".0f"), _num(t["calls"], ".0f"), _num(t["cost"], ".4f")]
        lines.append(cells)
    if not compact:  # drop columns no row has data for
        empty = [i for i in range(len(cols)) if all(c[i] == "-" for c in lines) and cols[i] in ("Model calls", "$ per run", "Agents")]
        keep = [c for i, c in enumerate(cols) if i not in empty]
        lines = [[c for i, c in enumerate(row) if i not in empty] for row in lines]
    head = "| " + " | ".join(keep) + " |\n|" + "---|" * len(keep) + "\n"
    return head + "".join("| " + " | ".join(row) + " |\n" for row in lines)


def pattern_block(pattern: str, runs: list[dict]) -> str:
    out = []
    for run in runs:
        families, rows = summarise(run["rows"])
        mine = next((t for t in rows if t["pattern"] == pattern), None)
        if mine is None:
            out.append(f"- **{run['title']}** ({run['models']}): not run.\n")
            continue
        scores = "; ".join(f"{f} {mine['families'][f]:.2f}" for f in families if f in mine["families"])
        cost = "" if mine["ratio"] is None or pattern == BASELINE else f", {mine['ratio']:.1f}× the single agent's tokens"
        note = run.get("pattern_notes", {}).get(pattern, "")
        out.append(f"- **{run['title']}** ({run['models']}): {scores}{cost}.{' ' + note if note else ''}\n")
    return "".join(out) + "\nOne run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).\n"


def render(path: Path, runs: list[dict], root: Path) -> str:
    text = path.read_text(encoding="utf-8")
    by_id = {r["id"]: r for r in runs}
    prefix = Path(*[".."] * len(path.parent.relative_to(root).parts), "patterns").as_posix() + "/" if path.parent != root else "patterns/"

    def sub(m):
        kind = m.group(2)
        if kind == "pattern":
            body = pattern_block(path.parent.name, runs)
        else:
            parts = kind.split()
            body = table(by_id[parts[1]], prefix, compact=len(parts) > 2)
        return m.group(1) + body + m.group(4)

    return BLOCK.sub(sub, text)


def targets(root: Path) -> list[Path]:
    return [root / "README.md", root / "docs" / "RESULTS.md", *sorted((root / "patterns").glob("*/README.md"))]


def publish(root: Path, check: bool = False) -> list[Path]:
    runs = load_runs(root / "docs" / "results")
    stale = []
    for path in targets(root):
        if not path.exists():
            continue
        new = render(path, runs, root)
        if new != path.read_text(encoding="utf-8"):
            stale.append(path)
            if not check:
                path.write_text(new, encoding="utf-8", newline="\n")
    return stale
