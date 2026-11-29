"""A task's working directory, plus the file/code tools every pattern gets."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {"__pycache__", ".pytest_cache"}


class Workspace:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self._forks = 0

    def _path(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if p != self.root and self.root not in p.parents:
            raise ValueError(f"path escapes the workspace: {rel}")
        return p

    def write(self, rel: str, content: str) -> None:
        p = self._path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8", newline="\n")

    def read(self, rel: str) -> str:
        return self._path(rel).read_text(encoding="utf-8", errors="replace")

    def list(self) -> list[str]:
        out = []
        for p in sorted(self.root.rglob("*")):
            if p.is_file() and not (set(p.relative_to(self.root).parts) & SKIP_DIRS):
                out.append(p.relative_to(self.root).as_posix())
        return out

    def snapshot(self) -> dict[str, str]:
        return {f: self.read(f) for f in self.list() if self._path(f).stat().st_size < 200_000}

    def changes(self, base: dict[str, str], limit: int = 8000) -> str:
        """Human-readable summary of files that differ from a base snapshot."""
        now = self.snapshot()
        parts = [f"--- {f} ---\n{c}" for f, c in now.items() if base.get(f) != c]
        parts += [f"--- {f} (deleted) ---" for f in base if f not in now]
        text = "\n\n".join(parts) or "(no file changes)"
        return text if len(text) <= limit else text[:limit] + f"\n[truncated {len(text) - limit} chars]"

    def fork(self, label: str) -> "Workspace":
        """Independent copy, so parallel agents cannot trample each other."""
        self._forks += 1
        dest = self.root.parent / f"{self.root.name}__{label}_{self._forks}"
        shutil.copytree(self.root, dest, ignore=shutil.ignore_patterns(*SKIP_DIRS))
        return Workspace(dest)

    def adopt(self, other: "Workspace") -> None:
        """Replace this workspace's contents with a fork's."""
        for p in self.root.iterdir():
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        shutil.copytree(other.root, self.root, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*SKIP_DIRS))

    def run_python(self, code: str, timeout: int = 60) -> str:
        """Run model-written code with the workspace as cwd. NOT sandboxed."""
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            r = subprocess.run(
                [sys.executable, "-"], input=code, cwd=self.root, env=env, timeout=timeout,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
        except subprocess.TimeoutExpired:
            return f"Timed out after {timeout}s"
        return f"exit code {r.returncode}\n--- stdout ---\n{r.stdout}\n--- stderr ---\n{r.stderr}"
