"""Build a multi-module package from a written spec; graded by hidden tests per component plus integration checks.

Aimed at Cursor's claim for planners and workers: a large build that splits into many parts (with a little shared
infrastructure) gets done by planners dividing it among parallel workers. The prompt does not mention splitting work.
Each instance is a seed-chosen subset of the component catalogue in components.py, in a seed-chosen order.
"""
import importlib.util
import random
from pathlib import Path

from swarmbench.task import TaskInstance, run_checks

_spec = importlib.util.spec_from_file_location("module_build_components", Path(__file__).parent / "components.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

COMPONENTS_BY_DIFFICULTY = {1: 3, 2: 5, 3: 9}

PROMPT = """Implement the Python package `shop` specified in `SPEC.md` in the working directory: a `shop/` folder with an
`__init__.py`, the shared `shop/errors.py`, and one module per section of the specification. Use only the standard
library. Hidden tests will import the modules exactly as specified and check every behaviour the specification
describes. Your final message can be a one-line summary."""

SPEC_HEAD = """# shop: specification

A small toolkit for a shop. Every module is in the `shop` package and uses only the Python standard library.

## Shared
- `shop/errors.py` defines `class ShopError(Exception)`. Every module raises `ShopError` (never another exception
  type) for invalid input or a forbidden operation, as described below.

## Modules
"""


def choose(seed: int, difficulty: int) -> list[str]:
    rng = random.Random(f"module_build-{seed}-{difficulty}")
    names = list(C.COMPONENTS)
    k = min(COMPONENTS_BY_DIFFICULTY.get(difficulty, len(names)), len(names))
    return rng.sample(names, k)


def spec_for(names) -> str:
    return SPEC_HEAD + "\n\n".join(C.COMPONENTS[n]["spec"] for n in names) + "\n"


def checks_for(names) -> str:
    parts = ["from shop.errors import ShopError\n"] + [C.COMPONENTS[n]["checks"] for n in names]
    parts += [code for needs, code in C.INTEGRATION if all(n in names for n in needs)]
    return "\n".join(parts)


def reference_files(names) -> dict[str, str]:
    files = {"shop/__init__.py": "", "shop/errors.py": C.ERRORS}
    files.update({f"shop/{n}.py": C.COMPONENTS[n]["code"] for n in names})
    return files


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    names = choose(seed, difficulty)
    checks = checks_for(names)

    def reference(ws):
        for rel, content in reference_files(names).items():
            (ws / rel).parent.mkdir(parents=True, exist_ok=True)
            (ws / rel).write_text(content, encoding="utf-8")
        return "built"

    return TaskInstance(
        id=f"module_build-s{seed}-d{difficulty}", family="module_build", prompt=PROMPT,
        files={"SPEC.md": spec_for(names)}, grade=lambda answer, ws: run_checks(ws, checks), reference=reference,
    )
