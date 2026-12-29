"""Two edits to one file in the same reply must both survive."""
from concurrent.futures import ThreadPoolExecutor

from swarmbench.core import _write_or_edit
from swarmbench.workspace import Workspace


def test_simultaneous_edits_to_one_file_are_both_kept(tmp_path):
    ws = Workspace(tmp_path)
    for _ in range(100):
        ws.write("a.py", "first\nsecond\n")
        with ThreadPoolExecutor(2) as ex:
            out = list(ex.map(lambda w: _write_or_edit(ws, {"path": "a.py", "old": w, "content": w.upper()}), ("first", "second")))
        assert out == ["edited a.py"] * 2 and ws.read("a.py") == "FIRST\nSECOND\n"
