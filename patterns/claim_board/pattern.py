"""Carlini's parallel Claudes: identical agents in endless restart loops, each in its own clone of a shared git repo, coordinating only through lock files and git merges. No orchestrator.

    bare upstream repo  <-  seeded with the task's files
    [agent-i] x N in parallel, each an outer loop (the source's `while true`, capped here):
        fresh session = fresh clone of upstream + fresh context + the same agent prompt
            orient (notes/progress files) -> pick the next most obvious task
            -> lock it: write .swarm/current_tasks/<task>.txt, push (if someone pushed the same lock first,
               the pull shows it / conflicts, so pick another)
            -> do the work -> pull + merge others' changes (resolve conflicts) -> push -> remove the lock, push
        session ends -> loop starts a new one
    the loops stop after MAX_SESSIONS each, or when the operator stop (token threshold) is reached
    -> upstream's final tree becomes the graded workspace
    -> [reporter] reads it and states the final answer   (benchmark adapter)

Benchmark adapter (not in the source): agents keep any answer the task asks for in .swarm/ANSWER.md in the repo,
and the read-only reporter turns the combined repo into the final message. Everything else traces to the source.

Source: N. Carlini, "Building a C compiler with a team of parallel Claudes", Anthropic Engineering, Feb 2026.
See SOURCE.md for the mapping, parameters and deviations.
"""
CATEGORY = "swarm"
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

from swarmbench import STR, Tool, obj
from swarmbench.workspace import Workspace

N_AGENTS = 4          # source: 16; scaled down to fit one run's token budget
MAX_SESSIONS = 3      # source: the loop "runs forever"; capped here
STOP_FRACTION = 0.7   # operator stop: no new sessions, running ones end, once this share of the token budget is used
LOCKS = ".swarm/current_tasks"
ANSWER = ".swarm/ANSWER.md"

SYSTEM = (
    "You are an autonomous agent working without a human operator. You run in your own fresh copy of a shared "
    "git repository: the file tools act on your copy only. Other agents are working on the same repository at "
    "the same time, each in their own copy. Their work reaches you only when you pull, and yours reaches them "
    "only when you push. When this session ends, a new session will be started with no memory of this one, so "
    "anything not pushed is lost."
)

AGENT_PROMPT = """You are {me}, session {session}. Several agents like you are working on the problem below in parallel, each in its own copy of a shared repository. There is no coordinator: you decide what to work on.

# Problem
{task}

# How to work
Break the problem into small pieces, keep track of what you are working on, figure out what to work on next, and keep going until the work is perfect.

You start with no context. Orient yourself from the repository: keep notes and progress files under .swarm/ (for example .swarm/PROGRESS.md) with the current status, and update them often so that you and the other agents can pick up from them. When you are stuck on something, keep a running record there of approaches that failed and of what remains to be done.

Usually the right thing to work on is the next most obvious problem. If the repository has a way to check the work, such as tests, use it to find what is still wrong; when there are several distinct failures, different agents can each take a different one.

# Taking a task
So that two agents do not solve the same problem at once, take a lock on a task before working on it: write a short text file to {locks}/ named after the task (for example {locks}/parse_input.txt) saying who you are and what you are doing, then git_push. Look at {locks}/ first and do not take a task someone else has locked. If your push is rejected, git_pull: if another agent has meanwhile pushed a lock on the same task, it will be there or show up as a conflict on that file. Keep their version and pick a different task.

When the work on your task is done: git_pull to merge the other agents' changes (conflicts are frequent: edit the files to resolve them), git_push your changes, then remove_lock and git_push again. Then take the next task.

If the problem asks for an answer rather than, or as well as, files, keep the current best answer, in exactly the format the problem asks for, in {answer} and push it like any other work.

When you believe there is nothing useful left for you to do, reply with a short summary and stop."""

REPORTER = (
    "Several agents have worked on a task in this working directory and have now stopped. Their notes and "
    "progress files are under .swarm/, and any answer they reached is in " + ANSWER + ". Read what they left "
    "and give the final answer. Your final message must give it in exactly the format the task asks for."
)


def _git(gitdir: Path | None, worktree: Path | None, *args: str) -> subprocess.CompletedProcess:
    """git with no user/system config (no hooks, signing or CRLF conversion from this machine's settings)."""
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
    cmd = ["git", "-c", "core.autocrlf=false", "-c", "core.longpaths=true", "-c", "gc.auto=0",
           "-c", "user.name=swarm", "-c", "user.email=swarm@localhost"]
    if gitdir is not None:
        cmd.append(f"--git-dir={gitdir}")
    if worktree is not None:
        cmd.append(f"--work-tree={worktree}")
    return subprocess.run(cmd + list(args), env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)


def _init_bare(gitdir: Path) -> None:
    gitdir.mkdir(parents=True, exist_ok=True)
    _ok(_git(None, None, "init", "--bare", "-b", "main", str(gitdir)))


def _ok(r: subprocess.CompletedProcess) -> subprocess.CompletedProcess:
    if r.returncode != 0:
        raise RuntimeError(f"git failed: {' '.join(r.args[-3:])}\n{r.stdout}\n{r.stderr}")
    return r


class Repo:
    """One bare upstream repo per run, plus a fresh clone per session (the source's container + /workspace)."""

    def __init__(self, ctx):
        self.ctx = ctx
        self.base = ctx.workspace.root.parent / "claim_board_git"
        self.upstream = self.base / "upstream.git"
        self.push_lock = threading.Lock()  # the upstream accepts one fetch/push at a time
        self.stop = threading.Event()
        _init_bare(self.upstream)
        seed = self.base / "seed.git"
        self._init(seed, ctx.workspace.root)
        _ok(_git(seed, ctx.workspace.root, "add", "-A"))
        _ok(_git(seed, ctx.workspace.root, "commit", "--allow-empty", "-m", "initial task files"))
        _ok(_git(seed, ctx.workspace.root, "push", "origin", "HEAD:refs/heads/main"))

    def _init(self, gitdir: Path, worktree: Path) -> None:
        _init_bare(gitdir)  # the git dir lives outside the worktree, so agents never see a .git entry
        _ok(_git(gitdir, None, "config", "core.bare", "false"))
        (gitdir / "info").mkdir(parents=True, exist_ok=True)
        (gitdir / "info" / "exclude").write_text("__pycache__/\n.pytest_cache/\n", encoding="utf-8")
        _ok(_git(gitdir, worktree, "remote", "add", "origin", self.upstream.as_posix()))

    def checkout(self, gitdir: Path, worktree: Path) -> None:
        self._init(gitdir, worktree)
        with self.push_lock:
            _ok(_git(gitdir, worktree, "fetch", "origin"))
        _ok(_git(gitdir, worktree, "checkout", "-f", "-B", "main", "origin/main"))

    def stopping(self) -> bool:
        if self.ctx.usage.total >= STOP_FRACTION * self.ctx.config.budget_tokens:
            self.stop.set()
        return self.stop.is_set()

    def clone(self, label: str) -> tuple[Path, Workspace]:
        gitdir, worktree = self.base / "clones" / f"{label}.git", self.base / "clones" / label
        worktree.mkdir(parents=True)
        self.checkout(gitdir, worktree)
        return gitdir, Workspace(worktree)

    def git_tools(self, gitdir: Path, ws: Workspace, me: str) -> list[Tool]:
        wt, lock = ws.root, threading.Lock()

        def g(*args):
            return _git(gitdir, wt, *args)

        def unmerged():
            return [f for f in g("diff", "--name-only", "--diff-filter=U").stdout.split("\n") if f.strip()]

        def commit_all(message):
            g("add", "-A")
            merging = g("rev-parse", "-q", "--verify", "MERGE_HEAD").returncode == 0
            if merging or g("diff", "--cached", "--quiet").returncode != 0:
                _ok(g("commit", "-m", message or f"work by {me}"))

        def pull(a):
            with lock:
                if unmerged():
                    return "You have an unfinished merge. Resolve the conflicts in: " + ", ".join(unmerged()) + ", then git_push."
                commit_all(f"work in progress by {me}")
                before = g("rev-parse", "HEAD").stdout.strip()
                with self.push_lock:
                    _ok(g("fetch", "origin"))
                incoming = g("log", "--oneline", f"HEAD..origin/main").stdout.strip()
                if not incoming:
                    return "Already up to date with upstream."
                r = g("merge", "--no-edit", "origin/main")
                files = g("diff", "--name-only", before, "HEAD").stdout.strip() if r.returncode == 0 else ""
                if r.returncode == 0:
                    return f"Merged new commits from upstream:\n{incoming}\nFiles changed by the merge:\n{files or '(none)'}"
                conflicts = unmerged()
                if not conflicts:
                    return f"Merge failed:\n{r.stdout}\n{r.stderr}"
                return (f"Merged new commits from upstream:\n{incoming}\nCONFLICTS in: {', '.join(conflicts)}. "
                        "These files now contain conflict markers (<<<<<<<, =======, >>>>>>>). Edit each one to the "
                        "correct combined content without markers, then git_push.")

        def push(a):
            with lock:
                marked = [f for f in unmerged()
                          if (wt / f).is_file() and re.search(r"^(<<<<<<<|>>>>>>>)( |$)", ws.read(f), re.M)]
                if marked:
                    return "Not pushed: conflict markers remain in " + ", ".join(marked) + ". Resolve them first."
                commit_all(a["message"])
                with self.push_lock:
                    r = g("push", "origin", "HEAD:refs/heads/main")
                if r.returncode == 0:
                    return "Pushed to upstream."
                if "rejected" in r.stderr or "fetch first" in r.stderr or "non-fast-forward" in r.stderr:
                    return "Push rejected: upstream has commits you do not have. git_pull, then push again."
                return f"Push failed:\n{r.stderr}"

        def remove_lock(a):
            name = Path(a["task"].replace("\\", "/")).name
            name = name if name.endswith(".txt") else name + ".txt"
            p = wt / LOCKS / name
            if not p.is_file():
                return f"No lock {LOCKS}/{name} in your copy."
            p.unlink()
            return f"Removed {LOCKS}/{name} from your copy; git_push to release it for the others."

        return [
            Tool("git_pull", "Commit your local changes, fetch the shared upstream repository and merge the other "
                 "agents' changes into your copy. Reports new commits and any merge conflicts.", obj(), pull),
            Tool("git_push", "Commit all your local changes with this message and push them to the shared upstream "
                 "repository. Rejected if upstream has commits you have not pulled yet.", obj(message=STR), push),
            Tool("remove_lock", f"Delete your lock file {LOCKS}/<task>.txt from your copy (push afterwards to release it).",
                 obj(task=STR), remove_lock),
        ]

    def adopt_upstream(self) -> None:
        """Make the graded workspace equal to upstream's final tree."""
        root = self.ctx.workspace.root
        for p in root.iterdir():
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        self.checkout(self.base / "final.git", root)


def _stoppable(tool: Tool, repo: Repo, holder: dict) -> Tool:
    """Operator stop: once the threshold is reached, the session ends right after its current tool call."""
    def fn(a):
        out = tool.fn(a)
        if repo.stopping():
            holder["agent"].end_turn()
        return out
    return Tool(tool.name, tool.description, tool.input_schema, fn)


def agent_loop(ctx, repo: Repo, task: str, i: int) -> None:
    me = f"agent-{i}"
    for session in range(1, MAX_SESSIONS + 1):  # the source's `while true` loop, capped
        if repo.stopping():
            return
        gitdir, ws = repo.clone(f"{me}-s{session}")
        holder = {}
        tools = [_stoppable(t, repo, holder) for t in ctx.tools(ws) + repo.git_tools(gitdir, ws, me)]
        agent = ctx.agent(f"{me}-s{session}", SYSTEM, tools=tools, tier="worker", workspace=ws)
        holder["agent"] = agent
        agent.run(AGENT_PROMPT.format(me=me, session=session, task=task, locks=LOCKS, answer=ANSWER))


def run(task, ctx):
    repo = Repo(ctx)
    ctx.parallel([lambda i=i: agent_loop(ctx, repo, task, i) for i in range(1, N_AGENTS + 1)])
    repo.adopt_upstream()
    # Benchmark adapter: the source has no final-answer step; one fresh agent reads the combined repo and answers.
    read_only = [t for t in ctx.tools() if t.name in ("list_files", "read_file")]
    return ctx.agent("reporter", REPORTER, tools=read_only).run(f"# Task\n{task}")
