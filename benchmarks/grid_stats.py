"""95% bootstrap intervals, paired differences and corrected p-values for a grid file written by build_grid.py.

Usage: python benchmarks/grid_stats.py docs/results/<grid>.json
Prints Markdown tables.
- Intervals: percentile bootstrap, 10,000 resamples, seed 0.
- Paired differences compare each setup with the single agent on the questions both ran.
- p-values: two-sided paired sign-flip permutation test (100,000 random sign flips, seed 0), then
  Holm's correction across every comparison against the single agent in the file.
"""
import json
import random
import sys
from collections import defaultdict

B = 10_000
PERM = 100_000


def boot_ci(vals, rng):
    n = len(vals)
    means = sorted(sum(rng.choice(vals) for _ in range(n)) / n for _ in range(B))
    return means[int(0.025 * B)], means[int(0.975 * B) - 1]


def perm_p(d, rng):
    """Two-sided paired sign-flip test of mean difference = 0."""
    obs = abs(sum(d))
    nz = [x for x in d if x]
    if not nz:
        return 1.0
    hits = sum(abs(sum(x if rng.random() < 0.5 else -x for x in nz)) >= obs - 1e-12 for _ in range(PERM))
    return (hits + 1) / (PERM + 1)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, running = [0.0] * len(ps), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = running
    return adj


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    g = json.load(open(sys.argv[1], encoding="utf-8"))
    rng = random.Random(0)
    by = defaultdict(dict)
    for r in g["results"]:
        by[(r["family"], r["pattern"])][r["instance"]] = r
    rows_out, ps = [], []
    for s in g["summary"]:
        fam, pat = s["benchmark"], s["pattern"]
        rows = by[(fam, pat)]
        vals = [r["score"] for r in rows.values()]
        lo, hi = boot_ci(vals, rng)
        cmp = None
        base = by.get((fam, "single_agent"), {})
        if pat != "single_agent" and base:
            common = sorted(set(rows) & set(base))
            d = [rows[i]["score"] - base[i]["score"] for i in common]
            dlo, dhi = boot_ci(d, rng)
            cmp = (sum(d) / len(d), len(common), dlo, dhi, len(ps))
            ps.append(perm_p(d, rng))
        rows_out.append((s, lo, hi, cmp))
    adj = holm(ps)

    print("| Benchmark | Setup | n | Mean | 95% CI | Diff vs single (paired) | 95% CI of diff | p | Holm p | Cost | Cost per correct |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for s, lo, hi, cmp in rows_out:
        if cmp:
            m, n, dlo, dhi, k = cmp
            diff, ci, p, hp = f"{m:+.3f} (n={n})", f"[{dlo:+.3f}, {dhi:+.3f}]", f"{ps[k]:.3f}", f"{adj[k]:.3f}"
        else:
            diff = ci = p = hp = "—"
        cost = s.get("solver_cost_usd")
        cpc = f"${cost / s['score_sum']:.2f}" if cost and s["score_sum"] else "—"
        print(f"| {s['benchmark']} | {s['pattern']} | {s['n']} | {s['mean']:.3f} | [{lo:.3f}, {hi:.3f}] | {diff} | {ci} | "
              f"{p} | {hp} | {'$%.2f' % cost if cost else '—'} | {cpc} |")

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
