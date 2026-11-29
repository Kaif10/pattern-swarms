"""Discovers patterns (patterns/<name>/pattern.py) and task families (tasks/<name>/task.py)."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from typing import Callable

from .task import TaskInstance


def root() -> Path:
    if os.environ.get("SWARMBENCH_ROOT"):
        return Path(os.environ["SWARMBENCH_ROOT"])
    cwd = Path.cwd()
    return cwd if (cwd / "patterns").is_dir() else Path(__file__).resolve().parents[2]


def _load(kind: str, filename: str) -> dict:
    out = {}
    for path in sorted((root() / kind).glob(f"*/{filename}")):
        name = path.parent.name
        mod_name = f"swarmbench_{kind}.{name}"
        spec = importlib.util.spec_from_file_location(mod_name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        out[name] = mod
    return out


def patterns() -> dict[str, Callable]:
    """name -> run(task_prompt: str, ctx: Context) -> str"""
    return {name: mod.run for name, mod in _load("patterns", "pattern.py").items()}


def pattern_info() -> dict[str, tuple[str, str]]:
    """name -> (category, one-line description).

    Categories: "baseline" (one agent), "control" (test-time compute scaling with no team structure:
    sampling, retrying, searching), "swarm" (agents that divide, coordinate or contest the work).
    Controls show how much of a swarm's gain is just extra compute.
    """
    return {
        name: (getattr(mod, "CATEGORY", "swarm"), (mod.__doc__ or "").strip().splitlines()[0])
        for name, mod in _load("patterns", "pattern.py").items()
    }


def tasks() -> dict[str, Callable[[int, int], TaskInstance]]:
    """family -> generate(seed, difficulty) -> TaskInstance"""
    return {name: mod.generate for name, mod in _load("tasks", "task.py").items()}
