"""module_build: every component is actually tested, the spec names what the checks import, and d3 is large."""
import importlib
import re

import pytest

from swarmbench import registry
from swarmbench.task import run_checks

registry.tasks()
mb = importlib.import_module("swarmbench_tasks.module_build")


def _write(ws, files):
    for rel, content in files.items():
        (ws / rel).parent.mkdir(parents=True, exist_ok=True)
        (ws / rel).write_text(content, encoding="utf-8")


def test_reference_passes_every_check(tmp_path):
    names = list(mb.C.COMPONENTS)
    _write(tmp_path, mb.reference_files(names))
    g = run_checks(tmp_path, mb.checks_for(names))
    assert g.score == 1.0, g.detail


@pytest.mark.parametrize("name", list(mb.importlib.import_module("swarmbench_tasks.module_build").C.COMPONENTS))
def test_each_component_is_tested(name, tmp_path):
    names = list(mb.C.COMPONENTS)
    files = mb.reference_files(names)
    files[f"shop/{name}.py"] = "from shop.errors import ShopError\n"  # component missing
    _write(tmp_path, files)
    assert run_checks(tmp_path, mb.checks_for(names)).score < 1.0


def test_spec_names_everything_the_checks_import():
    names = list(mb.C.COMPONENTS)
    spec, checks = mb.spec_for(names), mb.checks_for(names)
    for module, symbols in re.findall(r"from shop\.(\w+) import ([\w, ]+)", checks):
        assert f"shop.{module}" in spec or module == "errors"
        for sym in symbols.split(","):
            assert sym.strip() in spec, sym


@pytest.mark.parametrize("seed", range(3))
def test_difficulty_scaling(seed):
    assert len(mb.choose(seed, 1)) == 3 and len(mb.choose(seed, 2)) == 5 and len(mb.choose(seed, 3)) >= 8
    assert mb.generate(seed, 3).files["SPEC.md"].count("### shop.") >= 8
