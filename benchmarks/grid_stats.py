"""95% bootstrap intervals and paired differences for a grid file written by build_grid.py.

Usage: python benchmarks/grid_stats.py docs/results/<grid>.json
Prints a Markdown table. Percentile bootstrap, 10,000 resamples, seed 0.
Paired differences compare each setup with the single agent on the questions both ran.
"""
import json
import random
import sys
from collections import defaultdict

B = 10_000


def boot_ci(vals, rng):
    n = len(vals)
    means = sorted(sum(rng.choice(vals) for _ in range(n)) / n for _ in range(B))
    return means[int(0.025 * B)], means[int(0.975 * B) - 1]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    g = json.load(open(sys.argv[1], encoding="utf-8"))
    rng = random.Random(0)
    by = defaultdict(dict)
    for r in g["results"]:
        by[(r["family"], r["pattern"])][r["instance"]] = r
    print("| Benchmark | Setup | n | Mean | 95% CI | Diff vs single (paired) | 95% CI of diff | Cost | Cost per correct |")
    print("|---|---|---|---|---|---|---|---|---|")
    for s in g["summary"]:
        fam, pat = s["benchmark"], s["pattern"]
        rows = by[(fam, pat)]
        vals = [r["score"] for r in rows.values()]
        lo, hi = boot_ci(vals, rng)
        diff = ci = "—"
        base = by.get((fam, "single_agent"), {})
        if pat != "single_agent" and base:
            common = sorted(set(rows) & set(base))
            d = [rows[i]["score"] - base[i]["score"] for i in common]
            dlo, dhi = boot_ci(d, rng)
            diff = f"{sum(d) / len(d):+.3f} (n={len(common)})"
            ci = f"[{dlo:+.3f}, {dhi:+.3f}]"
        cost = s.get("solver_cost_usd")
        cpc = f"${cost / s['score_sum']:.2f}" if cost and s["score_sum"] else "—"
        print(f"| {fam} | {pat} | {s['n']} | {s['mean']:.3f} | [{lo:.3f}, {hi:.3f}] | {diff} | {ci} | "
              f"{'$%.2f' % cost if cost else '—'} | {cpc} |")
    # Benchmarks where a setup ran only a subset: every setup on that same subset.
    for fam in dict.fromkeys(s["benchmark"] for s in g["summary"]):
        cells = {p: rows for (f, p), rows in by.items() if f == fam}
        common = set.intersection(*(set(r) for r in cells.values()))
        if all(len(r) == len(common) for r in cells.values()):
            continue
        print(f"\nSame {len(common)} questions on {fam}:\n")
        print("| Setup | Correct | Mean | 95% CI | Cost | Cost per correct |")
        print("|---|---|---|---|---|---|")
        for s in g["summary"]:
            if s["benchmark"] != fam:
                continue
            rs = [cells[s["pattern"]][i] for i in sorted(common)]
            vals = [r["score"] for r in rs]
            lo, hi = boot_ci(vals, rng)
            cost = sum(r.get("cost_usd") or 0 for r in rs)
            print(f"| {s['pattern']} | {sum(vals):g}/{len(vals)} | {sum(vals) / len(vals):.3f} | [{lo:.3f}, {hi:.3f}] | "
                  f"${cost:.2f} | {'$%.2f' % (cost / sum(vals)) if sum(vals) else '—'} |")


if __name__ == "__main__":
    main()
