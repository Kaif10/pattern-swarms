"""Scoring and grading rules that once went wrong or depend on an edge case."""
import json
import sys
from pathlib import Path

import pytest

from swarmbench import registry

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))
import build_grid  # noqa: E402
import contamination_scan  # noqa: E402


@pytest.mark.parametrize("name", ["product depth", "product_depth", "Product-Depth", " PRODUCT  DEPTH "])
def test_a_criterion_passes_however_its_name_is_spelled(name):
    failed = registry._load("patterns", "pattern.py")["planner_generator_evaluator"]._failed_criteria
    good = {"criterion": "functionality", "score": 9}
    assert failed({"scores": [{"criterion": name, "score": 9}, good]}) == []
    assert failed({"scores": [{"criterion": name, "score": 6}, good]}) == ["product depth"]
    assert failed({"scores": [good]}) == ["product depth"]


def _swe(tmp_path, patch, report):
    base, reps = tmp_path / "out", tmp_path / "reports"
    base.mkdir()
    (base / "predictions.jsonl").write_text(json.dumps({"instance_id": "a__a-1", "model_patch": patch}) + "\n", encoding="utf-8")
    (base / "a__a-1.json").write_text(json.dumps({"model": "claude-haiku-4-5", "cost_usd": 1, "llm_calls": 2}), encoding="utf-8")
    for run, resolved in (("gold", True), ("x", report)):
        if resolved is None:
            continue
        d = reps / f"ps_{run}" / "m" / "a__a-1"
        d.mkdir(parents=True)
        (d / "report.json").write_text(json.dumps({"a__a-1": {"resolved": resolved}}), encoding="utf-8")
        (d / "patch.diff").write_text(patch, encoding="utf-8")
    problems = []
    rows = build_grid.swe_cell({"swe_reports": str(reps)}, {"pattern": "x", "dirs": {"base": str(base)}}, problems)
    return rows, problems


def test_an_empty_patch_counts_as_not_fixed(tmp_path):
    rows, problems = _swe(tmp_path, "", None)
    assert [r["score"] for r in rows] == [0.0] and not problems


def test_a_real_patch_without_a_report_blocks_publishing(tmp_path):
    rows, problems = _swe(tmp_path, "diff --git a b\n", None)
    assert not rows and problems


@pytest.mark.parametrize("url", ["https://arxiv.org/html/2510.18939v1",
                                 "https://huggingface.co/datasets/Kevin355/Who_and_When/blob/main/x/113.json",
                                 "https://huggingface.co/datasets/a/b/blob/main/judgments/assistantbench/x"])
def test_pages_that_reprint_benchmark_answers_are_flagged(url):
    assert contamination_scan.BENCH_PAGES.search(url)
