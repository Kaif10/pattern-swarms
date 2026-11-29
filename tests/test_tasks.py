"""Graders must give the oracle 1.0 and an empty attempt less, for every generated instance."""
import importlib
import pytest

from swarmbench import registry
from swarmbench.task import run_checks

FAMILIES = registry.tasks()
CASES = [(f, s, d) for f in FAMILIES for s in range(3) for d in (1, 2, 3)]


def _setup(inst, tmp_path):
    for rel, content in inst.files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


@pytest.mark.parametrize("family,seed,difficulty", CASES)
def test_oracle_scores_one(family, seed, difficulty, tmp_path):
    inst = FAMILIES[family](seed, difficulty)
    _setup(inst, tmp_path)
    grade = inst.grade(inst.reference(tmp_path), tmp_path)
    assert grade.score == 1.0, grade.detail


@pytest.mark.parametrize("family,seed,difficulty", CASES)
def test_no_attempt_scores_below_one(family, seed, difficulty, tmp_path):
    inst = FAMILIES[family](seed, difficulty)
    _setup(inst, tmp_path)
    assert inst.grade("I could not solve it.", tmp_path).score < 1.0


def test_generation_is_deterministic():
    for family, gen in FAMILIES.items():
        a, b = gen(7, 2), gen(7, 2)
        assert (a.prompt, a.files) == (b.prompt, b.files), family
        assert gen(8, 2).id != a.id


def test_every_injected_bug_is_caught(tmp_path):
    bug_hunt = importlib.import_module("swarmbench_tasks.bug_hunt")
    for i in range(len(bug_hunt.MUTATIONS)):
        d = tmp_path / str(i)
        for rel, content in bug_hunt.mutated_files([i]).items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            (d / rel).write_text(content, encoding="utf-8")
        assert run_checks(d, bug_hunt.TESTS).score < 1.0, f"mutation {i} not detected"
