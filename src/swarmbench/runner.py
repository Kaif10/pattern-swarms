"""Runs the pattern x task matrix and records one result row per run."""
from __future__ import annotations

import json
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from .core import BudgetExceeded, Config, Context
from .llm import LLM
from .task import Grade, TaskInstance
from .workspace import Workspace


def run_one(pattern: str, fn: Callable, inst: TaskInstance, llm: LLM, config: Config, run_dir: Path, repeat: int = 0) -> dict:
    d = run_dir / pattern / f"{inst.id}_r{repeat}"
    ws = Workspace(d / "ws")
    ws.root.mkdir(parents=True, exist_ok=True)
    for rel, content in inst.files.items():
        ws.write(rel, content)
    ctx = Context(llm, config, ws, d / "trace.jsonl")
    status, answer, t0 = "ok", "", time.time()
    try:
        answer = fn(inst.prompt, ctx) or ""
    except BudgetExceeded as e:
        status = "session_cap_reached" if str(e).startswith("session") else "budget_exceeded"
    except Exception as e:
        status = f"error: {type(e).__name__}: {e}"[:300]
        (d / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
    seconds = time.time() - t0
    try:
        grade = inst.grade(answer, ws.root)
    except Exception as e:
        grade = Grade(0.0, f"grader error: {type(e).__name__}: {e}")
    (d / "answer.txt").write_text(answer, encoding="utf-8")
    return {
        "pattern": pattern, "family": inst.family, "instance": inst.id, "repeat": repeat,
        "score": round(grade.score, 4), "detail": grade.detail, "status": status,
        "tokens": ctx.usage.total, "input_tokens": ctx.usage.input_tokens, "output_tokens": ctx.usage.output_tokens,
        "cache_read_tokens": ctx.usage.cache_read_tokens, "cache_write_tokens": ctx.usage.cache_write_tokens,
        "cost_usd": round(ctx.cost, 4), "llm_calls": ctx.calls, "agents": ctx.agents,
        "seconds": round(seconds, 1), "model": config.model,
        "effort": config.effort,
    }


def run_matrix(patterns: dict[str, Callable], instances: list[TaskInstance], llm: LLM, config: Config,
               run_dir: Path, repeats: int = 1, jobs: int = 4, on_result: Callable[[dict], None] | None = None,
               categories: dict[str, str] | None = None, should_stop: Callable[[], bool] | None = None) -> list[dict]:
    run_dir.mkdir(parents=True, exist_ok=True)
    results_file = run_dir / "results.jsonl"
    lock = threading.Lock()
    rows: list[dict] = []

    def job(args):
        name, inst, rep = args
        if should_stop and should_stop():  # session spending cap reached: start nothing new
            return
        row = run_one(name, patterns[name], inst, llm, config, run_dir, rep)
        row["category"] = (categories or {}).get(name, "")
        with lock:
            rows.append(row)
            with open(results_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            if on_result:
                on_result(row)

    todo = [(name, inst, rep) for inst in instances for name in patterns for rep in range(repeats)]
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
        list(ex.map(job, todo))
    return rows
