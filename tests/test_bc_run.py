"""Runs of Anthropic's research system count only if every subagent was the design's own and finished."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("bc_run", Path(__file__).parents[1] / "benchmarks/browsecomp/bc_run.py")
bc_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bc_run)


def test_cut_off_or_built_in_subagents_make_a_run_invalid():
    ok = {"killed": {"parent": 0, "user": 0, "system": 0}, "failed": 0, "started_in_background": 0, "by_type": {"research_subagent": 3}}
    assert bc_run.subagent_problem({"subagent_stats": ok}) is None and bc_run.subagent_problem({})
    assert bc_run.subagent_problem({"subagent_stats": {**ok, "killed": {"system": 1}}})
    assert bc_run.subagent_problem({"subagent_stats": {**ok, "by_type": {"general-purpose": 1}}})
    assert bc_run.subagent_problem({"subagent_stats": {**ok, "started_in_background": 1}})
    assert bc_run.subagent_problem({"subagent_stats": {**ok, "spawned": 3, "completed": 2}})
