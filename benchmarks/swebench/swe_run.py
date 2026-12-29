"""SWE-bench Verified with the single agent or one of the coding architectures, each run unchanged on the repo's
harness, with every model call a headless Claude Code session on one model (ClaudeCodeLLM).

  uv run python benchmarks/swebench/swe_run.py <pattern> <verified.jsonl> <src_dir> <out_dir> <model> [n] [max_parallel] [first_k]

Tasks: n instances sampled from the 500 with random.Random(0). <src_dir>/<instance_id>/ holds the repository at
the instance's base_commit (from fetch step, `git archive`). The agents' workspace is the repository's main
package directory (e.g. django/, sympy/, lib/matplotlib/) at its path in the repo, without the package's test
directories: every gold patch in the sample touches only package files, the project's dependencies aren't
installed so tests can't run here anyway, and a smaller tree keeps the harness's workspace snapshots in memory.
The issue text is given as in SWE-bench (problem_statement; no hints).

Output: <out_dir>/<instance_id>.json (cost, calls, seconds, files changed) and <out_dir>/predictions.jsonl in
SWE-bench's format ({"instance_id", "model_name_or_path", "model_patch"}), scored afterwards with the official
harness in Docker (score_lf.py on Windows). Several runner processes can share one out_dir: a lock file per instance. A run with any failed
model call is saved to <out_dir>_failed and the runner stops. With SWE_ONE_TASK set, a runner exits after one task;
with SWE_ONLY=<instance_id> it runs just that one.
"""
import difflib
import importlib.util
import json
import os
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from swarmbench.claude_code_llm import ClaudeCodeLLM  # noqa: E402
from swarmbench.core import Config  # noqa: E402
from swarmbench.runner import run_one  # noqa: E402
from swarmbench.task import Grade, TaskInstance  # noqa: E402

PACKAGE = {"django/django": "django", "sympy/sympy": "sympy", "sphinx-doc/sphinx": "sphinx",
           "astropy/astropy": "astropy", "matplotlib/matplotlib": "lib/matplotlib", "pydata/xarray": "xarray",
           "scikit-learn/scikit-learn": "sklearn", "pytest-dev/pytest": "src", "pylint-dev/pylint": "pylint",
           "psf/requests": "requests", "mwaskom/seaborn": "seaborn", "pallets/flask": "src/flask"}
SKIP = {"__pycache__", ".pytest_cache", "tests", "testing"}

PROMPT = """<issue>
{issue}
</issue>

The working directory holds the `{pkg}` package of the {repo} repository at the commit where this issue was \
reported, at its path in the repository. The package's test directories are not included. Edit the code so the \
issue is resolved. Change source files only. The project's own tests will be run on your change afterwards; its \
dependencies are not installed here, so they can't be run in this environment. When you are done, reply with a \
short summary of the change."""


def load(path, n):
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]  # SWE-bench_Verified test split, as JSON lines
    return random.Random(0).sample(rows, n) if n else rows


def _files(root: Path):
    out = {}
    for p in root.rglob("*"):
        rel = p.relative_to(root)
        if p.is_file() and not (set(rel.parts) & SKIP) and p.suffix != ".pyc":
            out[rel.as_posix()] = p
    return out


def seed_workspace(src: Path, pkg: str, ws: Path):
    """Copy the package, with LF line endings whatever the checkout used.

    The harness writes LF. If the copy has CRLF (git on Windows converts by default), the first edit to a file
    changes every line, and designs that merge through git get whole-file conflicts instead of small ones."""
    shutil.copytree(src / pkg, ws / pkg, ignore=shutil.ignore_patterns(*SKIP))
    for p in (ws / pkg).rglob("*"):
        if p.is_file():
            data = p.read_bytes()
            if b"\r\n" in data and b"\0" not in data:
                p.write_bytes(data.replace(b"\r\n", b"\n"))


def make_patch(src: Path, ws: Path, pkg: str) -> tuple[str, list[str]]:
    """Unified diff (git format) of the package between the base commit and the final workspace.

    New files count only if they are inside the package; files written elsewhere (agents' notes, plans, task
    lists) are coordination artifacts, not part of the fix. CRLF introduced by editing on Windows is normalised
    back to LF where the original file used LF."""
    before = {f"{pkg}/{k}": v for k, v in _files(src / pkg).items()}
    after = {k: v for k, v in _files(ws).items() if k.startswith(pkg + "/")}
    parts, changed = [], []
    for f in sorted(set(before) | set(after)):
        a = before[f].read_text(encoding="utf-8", errors="surrogateescape") if f in before else None
        b = after[f].read_text(encoding="utf-8", errors="surrogateescape") if f in after else None
        if b is not None and a is not None and "\r\n" not in a:
            b = b.replace("\r\n", "\n")
        if a == b:
            continue
        changed.append(f)
        head = f"diff --git a/{f} b/{f}\n"
        if a is None:
            head += "new file mode 100644\n"
        elif b is None:
            head += "deleted file mode 100644\n"
        body = "".join(difflib.unified_diff((a or "").splitlines(keepends=True), (b or "").splitlines(keepends=True),
                                            fromfile=f"a/{f}" if a is not None else "/dev/null",
                                            tofile=f"b/{f}" if b is not None else "/dev/null"))
        if body and not body.endswith("\n"):
            body += "\n\\ No newline at end of file\n"
        parts.append(head + body)
    return "".join(parts), changed


def python_packages() -> list[str]:
    """What is installed in this Python, which the agents' code shares. It must be the same before and after a run."""
    return sorted(f"{p} {p.stat().st_size}" for d in map(Path, sys.path) if d.name == "site-packages" and d.is_dir()
                  for p in d.rglob("*") if p.is_file() and "__pycache__" not in p.parts)


def load_pattern(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "patterns" / name / "pattern.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.run


def main():
    pattern, data, src_dir, out_dir, model = sys.argv[1:6]
    n = int(sys.argv[6]) if len(sys.argv) > 6 else 20
    par = int(sys.argv[7]) if len(sys.argv) > 7 else 2
    first = int(sys.argv[8]) if len(sys.argv) > 8 else None  # only the first K of the same n-task sample
    fn = load_pattern(pattern)
    llm = ClaudeCodeLLM()
    config = Config(model=model, effort="medium", budget_tokens=50_000_000, max_parallel=par, large_files=True)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for r in load(data, n)[:first]:
        iid, pkg = r["instance_id"], PACKAGE[r["repo"]]
        if os.environ.get("SWE_ONLY", iid) != iid:
            continue
        f = out / f"{iid}.json"
        if f.exists():
            print(pattern, iid, "cached", flush=True)
            continue
        lock = out / f"{iid}.lock"
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            print(pattern, iid, "taken by another runner", flush=True)
            continue
        src = Path(src_dir) / iid
        ws = out / "runs" / pattern / f"{iid}_r0" / "ws"
        if ws.exists():
            raise SystemExit(f"{ws} exists from an earlier attempt; move it aside first")
        seed_workspace(src, pkg, ws)
        patch_holder = {}

        def grade(_answer, root, src=src, pkg=pkg):
            if not (Path(root) / pkg).is_dir():
                raise RuntimeError(f"{pkg} is missing from the workspace")
            patch_holder["patch"], patch_holder["files"] = make_patch(src, Path(root), pkg)
            return Grade(0.0, f"pending official scoring; {len(patch_holder['files'])} files changed")

        inst = TaskInstance(iid, "swebench_verified", PROMPT.format(issue=r["problem_statement"], pkg=pkg, repo=r["repo"]),
                            {}, grade, lambda _d: "")
        installed = python_packages()
        row = run_one(pattern, fn, inst, llm, config, out / "runs")
        if python_packages() != installed:
            row["status"] = "error: the shared Python environment changed during the run"
        if row["status"] != "ok":
            bad = Path(str(out) + "_failed")
            bad.mkdir(exist_ok=True)
            (bad / f"{iid}.json").write_text(json.dumps(row, indent=1), encoding="utf-8")
            raise SystemExit(f"{iid}: {row['status']}; stopping so nothing invalid is recorded")
        keep = {k: row[k] for k in ("pattern", "family", "instance", "cost_usd", "llm_calls", "agents", "seconds",
                                    "model", "tokens")}
        keep["files_changed"] = patch_holder.get("files", [])
        pred = {"instance_id": iid, "model_name_or_path": f"{pattern}-{model}", "model_patch": patch_holder.get("patch", "")}
        (out / f"{iid}.patch").write_text(pred["model_patch"], encoding="utf-8", newline="\n")
        with open(out / "predictions.jsonl", "a", encoding="utf-8", newline="\n") as p:
            p.write(json.dumps(pred) + "\n")
        tmp = f.with_suffix(".tmp")  # written last and in one step: a result file means the run is complete
        tmp.write_text(json.dumps(keep, indent=1), encoding="utf-8")
        os.replace(tmp, f)
        lock.unlink()
        print(pattern, iid, f"{len(keep['files_changed'])} files", f"{row['llm_calls']} calls", f"${row['cost_usd']}",
              f"{row['seconds']}s", flush=True)
        if os.environ.get("SWE_ONE_TASK"):
            return


if __name__ == "__main__":
    main()
