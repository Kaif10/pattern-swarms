"""Run the official SWE-bench harness (swebench 5.x, Docker) unchanged on Windows.

On Windows, Python writes text files with CRLF line endings, and the harness's eval.sh then breaks inside the
Linux container (even the benchmark's own fix fails). This wrapper only makes text files use LF; all arguments
go to swebench.harness.run_evaluation:

  python benchmarks/swebench/score_lf.py -d <tasks.jsonl> -p <out_dir>/predictions.jsonl -i <instance_id> \
      --max_workers 1 -id ps_<pattern>

Score the benchmark's own fixes first (-p gold -id ps_gold): if one fails, the environment is not valid for that
task. build_grid.py refuses to publish a task whose own fix did not pass.
"""
import builtins
import pathlib
import runpy

_write_text = pathlib.Path.write_text
_open = builtins.open


def write_text(self, data, encoding=None, errors=None, newline=None):
    return _write_text(self, data, encoding=encoding or "utf-8", errors=errors, newline=newline or "\n")


def open_lf(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, *a, **k):
    if "b" not in mode and newline is None and any(c in mode for c in "wax"):
        newline = "\n"
    return _open(file, mode, buffering, encoding, errors, newline, *a, **k)


if __name__ == "__main__":
    pathlib.Path.write_text = write_text
    builtins.open = open_lf
    runpy.run_module("swebench.harness.run_evaluation", run_name="__main__", alter_sys=True)
