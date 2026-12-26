"""The SWE-bench runner must hand agents LF files, or git-based designs get whole-file merge conflicts."""
import importlib.util
import types
from pathlib import Path

from swarmbench.gitrepo import SharedRepo
from swarmbench.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("swe_run", ROOT / "benchmarks" / "swebench" / "swe_run.py")
swe_run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(swe_run)

LINES = [f"line {i}" for i in range(60)]


def _seeded(tmp_path):
    src = tmp_path / "src"
    (src / "pkg").mkdir(parents=True)
    (src / "pkg" / "a.py").write_bytes("\r\n".join(LINES + [""]).encode())
    (src / "pkg" / "logo.bin").write_bytes(b"\x00\r\n\x01")
    ws = tmp_path / "run" / "ws"
    ws.mkdir(parents=True)
    swe_run.seed_workspace(src, "pkg", ws)
    return src, ws


def test_seeded_text_is_lf_and_binary_is_untouched(tmp_path):
    src, ws = _seeded(tmp_path)
    assert b"\r" not in (ws / "pkg" / "a.py").read_bytes()
    assert (ws / "pkg" / "logo.bin").read_bytes() == b"\x00\r\n\x01"
    assert swe_run.make_patch(src, ws, "pkg") == ("", [])


def test_edits_to_different_parts_of_a_file_merge_cleanly(tmp_path):
    _, ws = _seeded(tmp_path)
    repo = SharedRepo(types.SimpleNamespace(workspace=Workspace(ws)), "git")
    one, two = repo.clone("one"), repo.clone("two")
    for clone, old, new in ((one, "line 3\n", "line three\n"), (two, "line 50\n", "line fifty\n")):
        clone.ws.write("pkg/a.py", clone.ws.read("pkg/a.py").replace(old, new))
    assert one.push("one") == "Pushed to upstream."
    assert "rejected" in two.push("two")
    assert "CONFLICTS" not in two.pull()
    assert two.push("two") == "Pushed to upstream."
    text = two.ws.read("pkg/a.py")
    assert "line three\n" in text and "line fifty\n" in text
