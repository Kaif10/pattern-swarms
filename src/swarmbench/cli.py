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


def _load_dotenv(path: Path = Path(".env")) -> None:
    """KEY=value lines from a git-ignored .env file, without overriding variables already set."""
    import os
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


DEFAULT_MODEL = {"anthropic": Config.model, "openai": "gpt-5-nano", "claude-code": "claude-haiku-4-5", "fake": Config.model}


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="swarmbench", description="Benchmark agent swarm architectures.")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="show available patterns and task families")

    r = sub.add_parser("run", help="run patterns against tasks")
    r.add_argument("--patterns", default="all", help="comma-separated pattern names and/or categories (baseline, swarm), or 'all'")
    r.add_argument("--tasks", default="all", help="comma-separated task families, or 'all'")
    r.add_argument("--seeds", default="0", help="comma-separated seeds; each seed is a different instance")
    r.add_argument("--difficulty", default="1", help="comma-separated difficulty levels (1-3)")
    r.add_argument("--repeats", type=int, default=1, help="repeat each run to measure variance")
    r.add_argument("--llm", choices=["anthropic", "openai", "claude-code", "fake"], default="anthropic",
                   help="claude-code: each model call is one headless `claude -p` session on your Claude Code login")
    r.add_argument("--model", default=None, help="default: claude-opus-5-5 for anthropic, gpt-5-nano for openai")
    r.add_argument("--effort", default=Config.effort, choices=["low", "medium", "high", "xhigh", "max"])
    r.add_argument("--budget", type=int, default=Config.budget_tokens, help="token cap per run")
    r.add_argument("--jobs", type=int, default=4, help="runs executed concurrently")
    r.add_argument("--fallbacks", action="store_true", help="let the API reroute refused requests to a fallback model (off by default: it would mix models within a comparison)")
    r.add_argument("--max-cost", type=float, default=None, help="hard USD cap for the whole session, across all runs; no call is made that could exceed it")
    r.add_argument("--service-tier", default="default", choices=["default", "flex"], help="openai only: flex is half price but slower and may be briefly unavailable")
    r.add_argument("--out", default="runs")
    r.add_argument("--yes", action="store_true", help="skip the confirmation prompt")

    rep = sub.add_parser("report", help="print the leaderboard for a run directory")
    rep.add_argument("run_dir")

    pub = sub.add_parser("publish", help="regenerate the results tables in the docs from docs/results/")
    pub.add_argument("--check", action="store_true", help="exit 1 if any table is out of date, without writing")

    args = p.parse_args(argv)
    _load_dotenv()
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

    if args.cmd == "publish":
        from .publish import publish
        stale = publish(registry.root(), check=args.check)
        for path in stale:
            print(("out of date: " if args.check else "updated: ") + path.relative_to(registry.root()).as_posix())
        if not stale:
            print("all results tables are up to date")
        if args.check and stale:
            sys.exit(1)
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

    args.model = args.model or DEFAULT_MODEL[args.llm]
    if args.llm == "fake":
        from .llm import FakeLLM
        llm = FakeLLM()
    else:
        cap = f", session hard cap ${args.max_cost:.4f}" if args.max_cost is not None else ", NO session spending cap"
        print(f"About to start {total} runs on {args.model} (effort {args.effort}), each capped at {args.budget:,} tokens{cap}.")
        if not args.yes and input("This spends API credits (or Claude Code usage). Proceed? [y/N] ").strip().lower() != "y":
            return
        if args.llm == "claude-code":
            from .claude_code_llm import ClaudeCodeLLM
            llm = ClaudeCodeLLM()
        elif args.llm == "openai":
            from .openai_llm import OpenAILLM
            llm = OpenAILLM(service_tier=args.service_tier)
        else:
            from .llm import AnthropicLLM
            llm = AnthropicLLM(fallbacks=args.fallbacks)
    spend = None
    if args.max_cost is not None:
        from .openai_llm import SpendCap
        if not hasattr(llm, "worst_case_cost"):
            sys.exit("--max-cost is only supported with --llm openai")
        llm = spend = SpendCap(llm, args.max_cost)

    config = Config(model=args.model, effort=args.effort, budget_tokens=args.budget)
    run_dir = Path(args.out) / time.strftime("%Y%m%d-%H%M%S")
    done = 0

    def on_result(row: dict) -> None:
        nonlocal done
        done += 1
        spent = f" session ${spend.spent:.4f}" if spend else ""
        print(f"[{done}/{total}] {row['pattern']:22} {row['instance']:28} score={row['score']:.2f} "
              f"tokens={row['tokens']:>9,} ${row['cost_usd']:.4f} {row['seconds']:>6.0f}s {row['status']}{spent}", flush=True)

    stop = (lambda: spend.exhausted) if spend else None
    rows = run_matrix(patterns, instances, llm, config, run_dir, args.repeats, args.jobs, on_result, categories, stop)
    if not rows:
        print("No runs completed.")
        return
    board = leaderboard(rows)
    (run_dir / "leaderboard.md").write_text(board, encoding="utf-8")
    print("\n" + board + f"\n\nResults, traces and workspaces: {run_dir}")
    if spend:
        print(f"Session spend: ${spend.spent:.4f} of ${spend.max_cost:.4f} cap, {spend.calls} model calls.")


if __name__ == "__main__":
    main()
