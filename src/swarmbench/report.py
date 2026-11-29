"""Aggregates results.jsonl into a leaderboard with paired comparisons against the baseline."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, stdev

BASELINE = "single_agent"


def load(run_dir: Path) -> list[dict]:
    with open(Path(run_dir) / "results.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _ci(values: list[float]) -> float | None:
    """Half-width of a normal-approximation 95% interval for the mean."""
    return 1.96 * stdev(values) / len(values) ** 0.5 if len(values) > 1 else None


def summarise(rows: list[dict]) -> list[dict]:
    families = sorted({r["family"] for r in rows})
    # pattern -> instance -> runs. Repeats of one instance are correlated, so the instance is the unit.
    grouped: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        grouped[r["pattern"]][r["instance"]].append(r)
    inst_score = {p: {i: mean(r["score"] for r in rs) for i, rs in d.items()} for p, d in grouped.items()}
    inst_tokens = {p: {i: mean(r["tokens"] for r in rs) for i, rs in d.items()} for p, d in grouped.items()}

    out = []
    for p, d in grouped.items():
        runs = [r for rs in d.values() for r in rs]
        fam = {}
        for f in families:
            vals = [inst_score[p][i] for i, rs in d.items() if rs[0]["family"] == f]
            if vals:
                fam[f] = mean(vals)
        row = {
            "pattern": p, "category": runs[0].get("category", ""), "score": mean(fam.values()), "ci": _ci(list(inst_score[p].values())),
            "worst": min(fam.values()), "families": fam,
            "solved": mean(r["score"] >= 1.0 for r in runs),
            # pass^k: share of instances solved on every one of its k repeats (reliability, not best case)
            "pass_k": mean(all(r["score"] >= 1.0 for r in rs) for rs in d.values()),
            "tokens": mean(r["tokens"] for r in runs), "cost": mean(r["cost_usd"] for r in runs),
            "seconds": mean(r["seconds"] for r in runs), "calls": mean(r["llm_calls"] for r in runs),
            "agents": mean(r["agents"] for r in runs),
            "failed": sum(r["status"] != "ok" for r in runs), "runs": len(runs),
            "delta": None, "delta_ci": None, "token_ratio": None,
        }
        shared = [i for i in d if i in inst_score.get(BASELINE, {})]
        if shared and p != BASELINE:
            diffs = [inst_score[p][i] - inst_score[BASELINE][i] for i in shared]  # paired by instance
            row["delta"], row["delta_ci"] = mean(diffs), _ci(diffs)
        if shared:
            base_tokens = mean(inst_tokens[BASELINE][i] for i in shared)
            row["token_ratio"] = mean(inst_tokens[p][i] for i in shared) / base_tokens if base_tokens else None
        row["per_100k"] = row["score"] / (row["tokens"] / 100_000) if row["tokens"] else 0.0
        out.append(row)
    out.sort(key=lambda t: (-t["score"], t["tokens"]))
    return out


def leaderboard(rows: list[dict]) -> str:
    table = summarise(rows)
    families = sorted({r["family"] for r in rows})
    pm = lambda v, ci, sign="": "-" if v is None else f"{v:{sign}.3f}" + (f" ±{ci:.3f}" if ci is not None else "")
    head = ["#", "pattern", "type", "score", f"Δ vs {BASELINE}", "worst family", "solved", "pass^k", *families,
            "tokens/run", "× baseline tokens", "score per 100k tok", "$/run", "sec/run", "calls", "agents", "failed"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for n, t in enumerate(table, 1):
        lines.append("| " + " | ".join([
            str(n), t["pattern"], t["category"] or "-", pm(t["score"], t["ci"]), pm(t["delta"], t["delta_ci"], "+"), f"{t['worst']:.2f}",
            f"{t['solved']:.0%}", f"{t['pass_k']:.0%}",
            *[f"{t['families'][f]:.2f}" if f in t["families"] else "-" for f in families],
            f"{t['tokens']:,.0f}", "-" if t["token_ratio"] is None else f"{t['token_ratio']:.1f}×",
            f"{t['per_100k']:.3f}", f"{t['cost']:.3f}", f"{t['seconds']:.0f}", f"{t['calls']:.1f}", f"{t['agents']:.1f}",
            f"{t['failed']}/{t['runs']}",
        ]) + " |")
    models = sorted({f"{r['model']} (effort {r['effort']})" for r in rows})
    instances = len({r["instance"] for r in rows})
    return "\n".join(lines) + (
        f"\n\n{len(rows)} runs over {instances} task instances; every agent in every pattern used {', '.join(models)}.\n\n"
        "- `type`: baseline = one agent; control = test-time compute scaling with no team structure; swarm = coordinating agents. "
        "A swarm only earns its place if it beats the controls at similar token cost, not just the baseline.\n"
        "- `score`: mean of per-family mean scores (0-1), ± a 95% interval over task instances.\n"
        f"- `Δ vs {BASELINE}`: mean per-instance score difference against the baseline on the same instances, ± 95% interval. "
        "An interval that includes 0 means this run does not show a difference.\n"
        "- `worst family`: lowest per-family mean. A pattern that generalises keeps it high.\n"
        "- `solved`: share of runs with a perfect score. `pass^k`: share of instances solved on every repeat.\n"
        "- `× baseline tokens`: tokens used relative to the baseline on the same instances (coordination overhead).\n"
        "- Intervals assume roughly normal instance means and are not corrected for comparing many patterns at once."
    )
