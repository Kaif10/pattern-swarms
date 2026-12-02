"""many_bugs: every injected bug is caught, bugs combine freely, and the visible suite behaves like a real one."""
import importlib
import itertools
import subprocess
import sys

import pytest

from swarmbench import registry
from swarmbench.task import run_checks

registry.tasks()
mb = importlib.import_module("swarmbench_tasks.many_bugs")


def _write(tmp_path, files):
    for rel, content in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


def _visible_passes(ws) -> bool:
    r = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ws, capture_output=True, text=True)
    return r.returncode == 0


@pytest.mark.parametrize("i", range(len(mb.MUTATIONS)))
def test_each_bug_is_caught_by_hidden_and_visible_tests(i, tmp_path):
    files = mb.mutated_files([i])
    files["tests/test_toolkit.py"] = mb.VISIBLE_TESTS
    _write(tmp_path, files)
    assert run_checks(tmp_path, mb.HIDDEN).score < 1.0, f"mutation {i} not caught by hidden checks"
    assert not _visible_passes(tmp_path), f"mutation {i} not caught by the visible suite"


def test_every_snippet_occurs_once_and_mutations_combine():
    for path, good, bad in mb.MUTATIONS:
        assert mb.FILES[path].count(good) == 1, good
    same_file = [(a, b) for a, b in itertools.combinations(range(len(mb.MUTATIONS)), 2)
                 if mb.MUTATIONS[a][0] == mb.MUTATIONS[b][0]]
    for a, b in same_file:
        mb.mutated_files([a, b])  # raises if one mutation destroys the other's snippet


def test_reference_passes_visible_suite(tmp_path):
    files = dict(mb.FILES)
    files["tests/test_toolkit.py"] = mb.VISIBLE_TESTS
    _write(tmp_path, files)
    assert _visible_passes(tmp_path)
    assert run_checks(tmp_path, mb.HIDDEN).score == 1.0


@pytest.mark.parametrize("seed", range(3))
def test_generated_workspace_fails_visible_suite_and_spreads_bugs(seed, tmp_path):
    inst = mb.generate(seed, 3)
    _write(tmp_path, inst.files)
    assert not _visible_passes(tmp_path)
    changed = {rel for rel, content in inst.files.items() if rel in mb.FILES and content != mb.FILES[rel]}
    assert len(changed) >= 6, changed
    assert "20 bugs" in inst.prompt
