"""Every pattern has a valid storyboard, its rendered GIFs, and a README that embeds them."""
from pathlib import Path

import pytest

from swarmbench import registry
from swarmbench.viz import load_storyboard, steps_text, validate

ROOT = registry.root()
PATTERNS = sorted(registry.patterns())


@pytest.mark.parametrize("name", PATTERNS)
def test_storyboard_is_valid(name):
    sb = load_storyboard(ROOT / "patterns" / name)
    assert sb is not None, f"{name} has no storyboard.py"
    assert validate(sb) == []


@pytest.mark.parametrize("name", PATTERNS)
def test_readme_embeds_both_gifs(name):
    d = ROOT / "patterns" / name
    readme = (d / "README.md").read_text(encoding="utf-8")
    for theme in ("light", "dark"):
        assert (d / "assets" / f"run-{theme}.gif").exists(), f"render it: uv run python -m swarmbench.viz {name}"
        assert f"assets/run-{theme}.gif" in readme


@pytest.mark.parametrize("name", PATTERNS)
def test_readme_steps_match_the_animation(name):
    d = ROOT / "patterns" / name
    assert steps_text(load_storyboard(d)) in (d / "README.md").read_text(encoding="utf-8")


def test_validate_catches_mistakes():
    bad = {"title": "t", "nodes": {"a": {"label": "A", "pos": (10, 10)}, "b": {"label": "B", "pos": (12, 10)}},
           "frames": [{"caption": "", "active": ["zz"], "edges": [("a", "nope", "")]}]}
    problems = " ".join(validate(bad))
    assert "overlap" in problems and "no caption" in problems and "zz" in problems and "nope" in problems


def test_render_writes_gifs(tmp_path):
    from swarmbench.viz import render
    written = render(ROOT / "patterns" / "single_agent", tmp_path)
    assert [p.name for p in written] == ["run-light.gif", "run-dark.gif"] and all(p.stat().st_size > 0 for p in written)
