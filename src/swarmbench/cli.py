from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import registry
from .core import Config
from .report import leaderboard, load
from .runner import run_matrix


def _select(arg: str, available: dict, what: str, groups: dict | None = None) -> dict:
    if arg == "all":
        return available
    names = []
    for n in (x.strip() for x in arg.split(",") if x.strip()):
        names += [k for k, g in (groups or {}).items() if g == n] or [n]  # a category name expands to its members
    missing = [n for n in names if n not in available]
    if missing:
        sys.exit(f"unknown {what}: {', '.join(missing)} (available: {', '.join(available)})")
    return {n: available[n] for n in names}


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="swarmbench", description="Benchmark agent swarm architectures.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="show available patterns and task families")

    r = sub.add_parser("run", help="run patterns against tasks")
    r.add_argument("--patterns", default="all", help="comma-separated pattern names and/or categories (baseline, control, swarm), or 'all'")
    r.add_argument("--tasks", default="all", help="comma-separated task families, or 'all'")
    r.add_argument("--seeds", default="0", help="comma-separated seeds; each seed is a different instance")
    r.add_argument("--difficulty", default="1", help="comma-separated difficulty levels (1-3)")
    r.add_argument("--repeats", type=int, default=1, help="repeat each run to measure variance")
    r.add_argument("--llm", choices=["anthropic", "fake"], default="anthropic")
    r.add_argument("--model", default=Config.model)
    r.add_argument("--effort", default=Config.effort, choices=["low", "medium", "high", "xhigh", "max"])
    r.add_argument("--budget", type=int, default=Config.budget_tokens, help="token cap per run")
    r.add_argument("--jobs", type=int, default=4, help="runs executed concurrently")
    r.add_argument("--fallbacks", action="store_true", help="let the API reroute refused requests to a fallback model (off by default: it would mix models within a comparison)")
    r.add_argument("--out", default="runs")
    r.add_argument("--yes", action="store_true", help="skip the confirmation prompt")

    rep = sub.add_parser("report", help="print the leaderboard for a run directory")
    rep.add_argument("run_dir")

    args = p.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # the leaderboard uses non-ASCII symbols; Windows consoles default to cp1252
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    if args.cmd == "list":
        print("Patterns:")
        for name, (category, doc) in sorted(registry.pattern_info().items(), key=lambda kv: (kv[1][0], kv[0])):
            print(f"  {name:22} {category:9} {doc}")
        print("\nTask families:")
        for name in registry.tasks():
            print(f"  {name}")
        return

    if args.cmd == "report":
        print(leaderboard(load(Path(args.run_dir))))
        return

    categories = {k: v[0] for k, v in registry.pattern_info().items()}
    patterns = _select(args.patterns, registry.patterns(), "pattern", categories)
    families = _select(args.tasks, registry.tasks(), "task family")
    seeds = [int(s) for s in args.seeds.split(",")]
    levels = [int(d) for d in args.difficulty.split(",")]
    instances = [gen(seed, d) for gen in families.values() for seed in seeds for d in levels]
    total = len(patterns) * len(instances) * args.repeats

    if args.llm == "fake":
        from .llm import FakeLLM
        llm = FakeLLM()
    else:
        print(f"About to start {total} runs on {args.model} (effort {args.effort}), each capped at {args.budget:,} tokens.")
        if not args.yes and input("This spends API credits. Proceed? [y/N] ").strip().lower() != "y":
            return
        from .llm import AnthropicLLM
        llm = AnthropicLLM(fallbacks=args.fallbacks)

    config = Config(model=args.model, effort=args.effort, budget_tokens=args.budget)
    run_dir = Path(args.out) / time.strftime("%Y%m%d-%H%M%S")
    done = 0

    def on_result(row: dict) -> None:
        nonlocal done
        done += 1
        print(f"[{done}/{total}] {row['pattern']:22} {row['instance']:28} score={row['score']:.2f} "
              f"tokens={row['tokens']:>9,} {row['seconds']:>6.0f}s {row['status']}", flush=True)

    rows = run_matrix(patterns, instances, llm, config, run_dir, args.repeats, args.jobs, on_result, categories)
    board = leaderboard(rows)
    (run_dir / "leaderboard.md").write_text(board, encoding="utf-8")
    print("\n" + board + f"\n\nResults, traces and workspaces: {run_dir}")


if __name__ == "__main__":
    main()
