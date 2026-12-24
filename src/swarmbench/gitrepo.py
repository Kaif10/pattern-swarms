"""A shared upstream git repository for one run, with an isolated clone per agent.

Git directories live outside the working trees, so agents never see a .git entry, and no user or system git
configuration (hooks, signing, CRLF conversion) applies. Agents work with git_pull and git_push.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

from .core import STR, Tool, obj
from .workspace import Workspace


def _run(*args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
    cmd = ["git", "-c", "core.autocrlf=false", "-c", "core.longpaths=true", "-c", "gc.auto=0",
           "-c", "user.name=swarm", "-c", "user.email=swarm@localhost", *args]
    return subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


def _ok(r: subprocess.CompletedProcess) -> subprocess.CompletedProcess:
    if r.returncode != 0:
        raise RuntimeError(f"git failed: {' '.join(r.args[-3:])}\n{r.stdout}\n{r.stderr}")
    return r


class SharedRepo:
    """The upstream repository, seeded with the run's working directory."""

    def __init__(self, ctx, name: str):
        self.root = ctx.workspace.root
        self.base = self.root.parent / name
        self.upstream = self.base / "upstream.git"
        self.lock = threading.Lock()  # upstream serves one fetch or push at a time
        _ok(_run("init", "--bare", "-b", "main", str(self.upstream)))
        seed = Clone(self, "seed", self.root)
        _ok(seed.git("add", "-A", "-f"))
        _ok(seed.git("commit", "--allow-empty", "-m", "initial task files"))
        _ok(seed.git("push", "origin", "HEAD:refs/heads/main"))

    def clone(self, label: str) -> "Clone":
        tree = self.base / "clones" / label
        tree.mkdir(parents=True)
        c = Clone(self, label, tree)
        c.refresh()
        return c

    def adopt(self) -> None:
        """Make the run's working directory equal to upstream's latest tree."""
        for p in self.root.iterdir():
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        Clone(self, "final", self.root).refresh()


class Clone:
    def __init__(self, repo: SharedRepo, label: str, tree: Path):
        self.repo, self.tree, self.label = repo, Path(tree), label
        self.ws = Workspace(self.tree)
        self.gitdir = repo.base / "gitdirs" / f"{label}.git"
        self.lock = threading.Lock()
        _ok(_run("init", "--bare", "-b", "main", str(self.gitdir)))
        _ok(_run(f"--git-dir={self.gitdir}", "config", "core.bare", "false"))
        (self.gitdir / "info").mkdir(parents=True, exist_ok=True)
        (self.gitdir / "info" / "exclude").write_text("__pycache__/\n.pytest_cache/\n", encoding="utf-8")
        _ok(self.git("remote", "add", "origin", repo.upstream.as_posix()))

    def git(self, *args: str) -> subprocess.CompletedProcess:
        return _run(f"--git-dir={self.gitdir}", f"--work-tree={self.tree}", *args)

    def _fetch(self) -> None:
        with self.repo.lock:
            _ok(self.git("fetch", "origin"))

    def refresh(self) -> None:
        """Discard anything local and check out upstream's latest state."""
        self._fetch()
        _ok(self.git("checkout", "-f", "-B", "main", "origin/main"))

    def _conflicts(self) -> list[str]:
        return [f for f in self.git("diff", "--name-only", "--diff-filter=U").stdout.split("\n") if f.strip()]

    def _marked(self) -> list[str]:
        return [f for f in self._conflicts()
                if (self.tree / f).is_file() and re.search(r"^(<<<<<<<|>>>>>>>)( |$)", self.ws.read(f), re.M)]

    def _commit(self, message: str) -> None:
        self.git("add", "-A")
        merging = self.git("rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0
        if merging or self.git("diff", "--cached", "--quiet").returncode != 0:
            _ok(self.git("commit", "-m", message or f"work by {self.label}"))

    def unpushed(self) -> bool:
        """True if this clone holds work that is not in upstream."""
        if self.git("status", "--porcelain").stdout.strip():
            return True
        self._fetch()
        return self.git("rev-list", "--count", "origin/main..HEAD").stdout.strip() != "0"

    def pull(self) -> str:
        with self.lock:
            if self._conflicts():
                return "You have an unfinished merge. Resolve the conflicts in: " + ", ".join(self._conflicts()) + ", then git_push."
            self._commit(f"work in progress by {self.label}")
            self._fetch()
            incoming = self.git("log", "--oneline", "HEAD..origin/main").stdout.strip()
            if not incoming:
                return "Already up to date with upstream."
            r = self.git("merge", "--no-edit", "origin/main")
            if r.returncode == 0:
                return f"Merged new commits from upstream:\n{incoming}"
            if not self._conflicts():
                return f"Merge failed:\n{r.stdout}\n{r.stderr}"
            return (f"Merged new commits from upstream:\n{incoming}\nCONFLICTS in: {', '.join(self._conflicts())}. Files "
                    "changed on both sides contain conflict markers (<<<<<<<, =======, >>>>>>>). Edit each one to the "
                    "correct combined content without markers, then git_push.")

    def push(self, message: str) -> str:
        with self.lock:
            if self._marked():
                return "Not pushed: conflict markers remain in " + ", ".join(self._marked()) + ". Resolve them first."
            self._commit(message)
            with self.repo.lock:
                r = self.git("push", "origin", "HEAD:refs/heads/main")
            if r.returncode == 0:
                return "Pushed to upstream."
            if "rejected" in r.stderr or "fetch first" in r.stderr or "non-fast-forward" in r.stderr:
                return "Push rejected: upstream has commits you do not have. git_pull, then push again."
            return f"Push failed:\n{r.stderr}"

    def tools(self) -> list[Tool]:
        return [
            Tool("git_pull", "Commit your local changes, fetch the shared upstream repository and merge what others have "
                 "pushed into your copy. Reports new commits and any merge conflicts.", obj(), lambda a: self.pull()),
            Tool("git_push", "Commit all your local changes with this message and push them to the shared upstream "
                 "repository. Rejected if upstream has commits you have not pulled yet.", obj(message=STR),
                 lambda a: self.push(a["message"])),
        ]
