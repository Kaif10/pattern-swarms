# Claim board: leaderless parallel agents coordinating through git

> Identical agents, each restarted in a loop with the same prompt and a fresh clone of a shared git repo, claim work by pushing lock files and merge each other's changes, with no orchestrator.

| | |
|---|---|
| **Built by** | Nicholas Carlini (Anthropic Safeguards team) |
| **Primary source** | [Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler), Anthropic Engineering, Feb 5, 2026 |
| **Published evidence** | Case study: a 100,000-line Rust C compiler that builds Linux 6.9 |
| **Implementation** | [`pattern.py`](pattern.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 4 agent loops ([`N_AGENTS`](pattern.py#L32)) x up to 3 sessions each ([`MAX_SESSIONS`](pattern.py#L33)), so up to 12 agent sessions, plus 1 read-only reporter |
| **Runs agents in parallel?** | Yes: the 4 loops run at the same time ([`ctx.parallel`](pattern.py#L241)). Sessions inside one loop run one after another. The reporter runs after all loops end. |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of Leaderless agents claiming work through git (Carlini), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The run creates a bare git repo holding the task files. There is no orchestrator. Four identical agents start; two are shown.
2. Each agent session gets a fresh clone and the same prompt. It reads the notes and lock files left by others.
3. Both pick the same task and write the same lock file in their own clone.
4. Agent 1 pushes first and holds the lock.
5. Agent 2's push is rejected. Git, not a coordinator, is the mutual exclusion.
6. Agent 2 pulls, sees a conflict on the lock, keeps Agent 1's version and claims a different task.
7. Each agent works in its own clone, then pulls, merges, pushes its work and removes its lock.
8. A finished session ends; a new one starts with a fresh clone and context. Anything not pushed is lost. At most 3 sessions per agent.
9. When the loops stop, upstream's files become the graded workspace and a read-only reporter states the answer (benchmark adapter).

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz claim_board`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

Carlini wanted Claude to keep working on a large project with no human in the loop. He "built a harness that sticks Claude in a simple loop ... When it finishes one task, it immediately picks up the next." He then ran 16 such loops on one shared codebase, the task being "a Rust-based C compiler, from scratch, capable of compiling the Linux kernel." ([source](https://www.anthropic.com/engineering/building-c-compiler))

The core design decision is to have no coordinator at all. In his words: "I haven't yet implemented any other method for communication between agents, nor do I enforce any process for managing high-level goals. I don't use an orchestration agent." Each agent runs in its own container with its own clone of a bare upstream repo. Agents avoid duplicate work by committing a lock file to `current_tasks/`, and "If two agents try to claim the same task, git's synchronization forces the second agent to pick a different one." Each agent picks its own work, "In most cases, Claude picks up the "next most obvious" problem", guided by the test suite and by READMEs and progress files that the agents keep up to date. Every new session starts "in a fresh container with no context", so the repo is the only memory. ([source](https://www.anthropic.com/engineering/building-c-compiler), summarised in [SOURCE.md](SOURCE.md) sections 1 and 2)

## Architecture

```mermaid
flowchart TD
    Task["Task files"] -->|"seed commit"| Up
    subgraph Shared["Shared state: bare upstream repo"]
        Up["upstream.git<br/>branch main"]
        Locks[".swarm/current_tasks/*.txt<br/>lock files"]
        Notes[".swarm/PROGRESS.md and other notes"]
        Ans[".swarm/ANSWER.md<br/>benchmark adapter"]
    end
    Up --- Locks
    Up --- Notes
    Up --- Ans
    subgraph Loop1["agent-1 loop, up to MAX_SESSIONS"]
        C1["Fresh clone<br/>agent-1-sN"] --> S1["Session N<br/>fresh context, same prompt"]
        S1 -->|"session ends"| C1
    end
    Up -->|"clone at session start"| C1
    S1 -->|"git_push"| Up
    Up -->|"git_pull"| S1
    Others["agent-2, agent-3, agent-4<br/>identical loops, own clones"] <-->|"git_pull and git_push"| Up
    Stop["Operator stop<br/>70 percent of token budget"] -.->|"ends sessions, no new ones"| S1
    Up -->|"final tree after all loops end"| WS["Graded workspace"]
    WS --> Rep["Reporter<br/>read-only"]
    Rep --> Out["Final answer"]
```

There is no edge between agents: everything they share goes through `upstream.git`. Fetches and pushes to upstream are serialised by one Python lock ([`Repo.push_lock`](pattern.py#L105)), but git still rejects any push that is not a fast-forward.

## How a run works

1. **Create the upstream.** [`run`](pattern.py#L239) builds a [`Repo`](pattern.py#L98). Its constructor creates a bare `upstream.git` with branch `main` next to the workspace (in `claim_board_git/`), commits the task's files from the workspace into it as `initial task files`, and pushes. All git calls go through [`_git`](pattern.py#L74), which ignores the machine's global and system git config and turns off CRLF conversion.
2. **Start the agent loops.** `run` calls `ctx.parallel` with [`N_AGENTS`](pattern.py#L32) = 4 copies of [`agent_loop`](pattern.py#L226), named `agent-1` to `agent-4`.
3. **Each loop runs sessions back to back**, for `session` in 1..[`MAX_SESSIONS`](pattern.py#L33) (the source's `while true`, capped at 3). Before each session it checks [`Repo.stopping`](pattern.py#L127) and returns if the operator stop has been reached.
4. **Fresh clone per session.** [`Repo.clone`](pattern.py#L132) creates `clones/agent-i-sN/` and checks out `origin/main` into it (the git dir is kept outside the worktree, so agents never see `.git`). A `Workspace` bound to that directory means the file tools touch only this clone. Anything a previous session did not push is not there.
5. **Fresh agent, same prompt.** A new `ctx.agent` named `agent-i-sN` gets the [`SYSTEM`](pattern.py#L38) prompt and [`AGENT_PROMPT`](pattern.py#L46) filled with its name, session number, the task, the lock directory [`LOCKS`](pattern.py#L35) and the answer file [`ANSWER`](pattern.py#L36). Its tools are the four harness file tools on its clone plus the three git tools from [`Repo.git_tools`](pattern.py#L138), each wrapped by [`_stoppable`](pattern.py#L216).
6. **What the prompt asks the agent to do** (nothing in the code enforces it):
   - orient from `.swarm/` notes and progress files, and keep them updated, including failed approaches;
   - pick the next most obvious problem, using tests or other checks if the repo has them;
   - look in `.swarm/current_tasks/`, skip locked tasks, write `.swarm/current_tasks/<task>.txt` saying who it is and what it is doing, then `git_push`;
   - if the push is rejected, `git_pull`; if another agent locked the same task, keep their version and pick another;
   - when done: `git_pull`, resolve conflicts by editing files, `git_push`, `remove_lock`, `git_push` again, then take the next task;
   - keep any answer the task asks for in `.swarm/ANSWER.md`;
   - when nothing useful is left, reply with a short summary and stop.
7. **The git tools** ([`git_tools`](pattern.py#L138)):
   - [`git_pull`](pattern.py#L153): refuses if an unfinished merge is in progress; otherwise commits all local changes, fetches, and merges `origin/main`. It reports new commits and changed files, or lists conflicting files, which now contain conflict markers.
   - [`git_push`](pattern.py#L175): refuses while unmerged files still contain `<<<<<<<` or `>>>>>>>` markers; otherwise commits everything with the given message and pushes. A non-fast-forward push returns "Push rejected: upstream has commits you do not have. git_pull, then push again."
   - [`remove_lock`](pattern.py#L190): deletes `.swarm/current_tasks/<task>.txt` from the agent's clone only. The lock is released for others after the next `git_push`.
8. **A session ends** when the agent gives a final message, hits the harness turn limit (`max_turns` 40), or the operator stop fires. Then the loop starts the next session with a new clone.
9. **Operator stop.** After every tool call, `_stoppable` calls `Repo.stopping`. Once total tokens reach [`STOP_FRACTION`](pattern.py#L34) = 0.7 of the run's token budget, the stop flag is set: the current session ends after its current tool results (`end_turn`), and no loop starts a new session.
10. **Adopt upstream.** When all loops have returned, [`Repo.adopt_upstream`](pattern.py#L208) empties the graded workspace and checks out upstream's final `main` into it.
11. **Report (benchmark adapter).** A fresh `reporter` agent with only `list_files` and `read_file` on that workspace gets the [`REPORTER`](pattern.py#L67) prompt and the task, reads `.swarm/` and `.swarm/ANSWER.md`, and gives the final answer. Its message is the pattern's output.

Note that the loop does not stop when the task is solved: each agent gets up to 3 sessions unless the operator stop fires, as in the source, where "The loop runs forever".

## A run in sequence

One typical run, shown for two of the four agents, including a race on the same lock.

```mermaid
sequenceDiagram
    participant H as run
    participant A1 as agent-1 session 1
    participant A2 as agent-2 session 1
    participant U as upstream.git
    participant R as reporter
    H->>U: create bare repo, push task files
    par agent loops run in parallel
        A1->>U: fresh clone of main
    and
        A2->>U: fresh clone of main
    end
    A1->>A1: read .swarm notes and current_tasks
    A2->>A2: read .swarm notes and current_tasks
    A1->>A1: write_file current_tasks/parse_input.txt
    A2->>A2: write_file current_tasks/parse_input.txt
    A1->>U: git_push lock
    U-->>A1: Pushed to upstream
    A2->>U: git_push lock
    U-->>A2: Push rejected, not a fast-forward
    A2->>U: git_pull
    alt same lock file pushed first by agent-1
        U-->>A2: CONFLICTS in .swarm/current_tasks/parse_input.txt
        A2->>A2: keep agent-1 version, choose another task
        A2->>A2: write_file current_tasks/check_rows.txt
        A2->>U: git_push merge and new lock
    else a different lock or other work
        U-->>A2: merged cleanly
        A2->>U: git_push lock
    end
    loop until the task is done
        A1->>A1: work in own clone with file tools
        A1->>U: git_pull and resolve conflicts
        A1->>U: git_push work
        A1->>A1: remove_lock parse_input
        A1->>U: git_push lock removal
    end
    A1-->>H: final summary, session ends
    alt under MAX_SESSIONS and no operator stop
        H->>A1: new session, fresh clone and context, same prompt
    else operator stop or cap reached
        H->>H: loop returns
    end
    Note over H,U: after all four loops return
    H->>H: adopt upstream final tree as graded workspace
    H->>R: task text
    R->>R: list_files and read_file .swarm/ANSWER.md
    R-->>H: final answer in the task's format
```

Any concurrent push is rejected if another agent pushed first, even for unrelated work. The lock race resolves as a conflict only because the two lock files have the same path and different contents (each says who holds it). [SOURCE.md](SOURCE.md) section 6 records that the source does not say exactly how a collision showed up in git.

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Agent session `agent-i-sN` (4 loops, up to 3 sessions each) | The task, its own fresh clone of upstream (code, `.swarm/` notes, lock files, `.swarm/ANSWER.md`). Other agents' work only after `git_pull`. | `list_files`, `read_file`, `write_file`, `run_python` on its clone. `git_pull`, `git_push`, `remove_lock`. | Message other agents. Remember earlier sessions except through the repo. Run git commands directly. Push while behind upstream, or while conflict markers remain in unmerged files. Isolation from other clones is by convention: `run_python` is not sandboxed. |
| Reporter (benchmark adapter, 1) | The task and upstream's final tree in the graded workspace. | `list_files`, `read_file`. | Write files, run code, use git. |

There is no leader, planner or judge. Locks are a convention stated in the prompt: no code checks them.

## What makes it different

- **Versus [single_agent](../single_agent/README.md):** four agents work at once on separate clones, and each restarts with an empty context several times. Their only shared state, and their only memory across sessions, is the git repo and the notes they write into it. They must merge each other's changes.
- **Versus [agent_teams](../agent_teams/README.md):** both let agents claim tasks under a lock. Agent teams has a lead that spawns teammates, a shared task list with dependencies and a mailbox for direct messages. Claim board has none of these: tasks exist only as lock-file names agents invent, and the only channel is the repo.
- **Versus [planner_worker_judge](../planner_worker_judge/README.md):** Cursor's hierarchy separates planners, workers and a judge. Cursor's post reports that its own first attempt was a flat, lock-based design similar in shape to this one, and moved away from it (see below).
- **Versus [orchestrator_workers](../orchestrator_workers/README.md):** there, a lead decides the split, briefs subagents and synthesises their results. Here no agent decides for the others, and nothing synthesises: the deliverable is the merged repo (the reporter is only a benchmark adapter).

## When it should help, and when it should not

**What Carlini reports** ([source](https://www.anthropic.com/engineering/building-c-compiler)):

- Where parallelism works: "When there are many distinct failing tests, parallelization is trivial: each agent picks a different failing test to work on."
- What it depends on: "it's important that the task verifier is nearly perfect, otherwise Claude will solve the wrong problem."
- Where it failed: when compiling the Linux kernel, "Every agent would hit the same bug, fix that bug, and then overwrite each other's changes. Having 16 agents running didn't help because each was stuck solving the same task." The fix was a human change to the test harness (GCC as an oracle) so agents could work on different files.
- Regressions: "near the end of the project, Claude started to frequently break existing functionality each time it implemented a new feature." and "New features and bugfixes frequently broke existing functionality."
- He calls the result "a very early research prototype."

**A separate source: Cursor's counter-report on a flat, lock-based shape.** Wilson Lin, [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents), Cursor, Jan 14, 2026. This describes Cursor's own first attempt, not Carlini's system:

- "Our initial approach gave agents equal status and let them self-coordinate through a shared file. Each agent would check what others were doing, claim a task, and update its status. To prevent two agents from grabbing the same task, we used a locking mechanism."
- "Agents would hold locks for too long, or forget to release them entirely. Even when locking worked correctly, it became a bottleneck. Twenty agents would slow down to the effective throughput of two or three, with most time spent waiting."
- "With no hierarchy, agents became risk-averse. They avoided difficult tasks and made small, safe changes instead."

**Analysis (ours, not from the sources).** Both sources point to the same condition: the shape helps when the work splits into many independent pieces that a reliable check can tell apart, and it does not help when every agent sees the same next problem. This implementation supplies no verifier and no task-specific harness ([SOURCE.md](SOURCE.md) section 4), so on benchmark tasks without tests, the agents have to find their own split. On a single-answer task such as a logic puzzle there may be few independent pieces, so we would expect agents to converge on the same work or to spend sessions merging and re-checking. The benchmark results, once run, are the test of this.

## How faithful this implementation is

The mechanism (bare upstream, fresh clone and context per session, same prompt each time, lock files pushed to `current_tasks/`, pull, merge, push, release, notes in the repo, no orchestrator) follows the source. The main deviations, all listed in [SOURCE.md](SOURCE.md) section 4:

- **Scaled down:** 4 agents instead of 16, and 3 sessions per agent plus an operator stop at 70% of the token budget, instead of a loop that "runs forever".
- **Harness limits:** separate directories and clones on one machine instead of Docker containers. `run_python` is not sandboxed. Agents have no shell, so git is exposed through three tools that also commit local changes automatically. Upstream fetches and pushes are serialised by a Python lock. Git config is isolated for reproducibility on Windows.
- **One model, same tools:** every agent uses the harness's single model and effort. The source used Opus 4.6 with `--dangerously-skip-permissions`.
- **Left out:** specialised roles, the human-built test harness and CI, the GCC-oracle intervention, per-commit agent logs, and any handling of stale locks (the source does not describe one).
- **Prompt:** the source's `AGENT_PROMPT.md` is not published. `AGENT_PROMPT` paraphrases the described content and states the lock protocol.
- **Benchmark adapter:** `.swarm/` replaces `current_tasks/` at the repo root, agents keep any answer in `.swarm/ANSWER.md`, and a read-only reporter states the final answer. The source's deliverable is the repo itself.

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| [`N_AGENTS`](pattern.py#L32) | `4` | Source: 16 agents. Scaled down to fit one run's token budget. |
| [`MAX_SESSIONS`](pattern.py#L33) | `3` | Our choice. The source loop "runs forever" (nearly 2,000 sessions in total). |
| [`STOP_FRACTION`](pattern.py#L34) | `0.7` | Our choice. Stands in for the human who stops the loop, and leaves budget for the reporter. |
| [`LOCKS`](pattern.py#L35) | `.swarm/current_tasks` | Source: `current_tasks/`. Moved under `.swarm/` by benchmark rule. |
| [`ANSWER`](pattern.py#L36) | `.swarm/ANSWER.md` | Our choice (benchmark adapter). The source has no answer file. |
| Turns per session (harness `max_turns`) | `40` | Harness default. Not specified by the source. |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): dead_end 1.00; many_bugs 1.00; module_build 1.00, 13.0× the single agent's tokens.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): code_impl 1.00; crafting 1.00, 15.7× the single agent's tokens.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 1.00; crafting 0.00; multi_doc 0.80; scheduling 0.96, 10.8× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

All commands from the repo root. Git must be installed and on the `PATH`.

Offline plumbing check (fake model, free):

```
uv run swarmbench run --llm fake --patterns claim_board --tasks logic_grid
```

With a real model:

```
uv run swarmbench run --llm openai --patterns claim_board --tasks logic_grid --max-cost 0.02
```

## Further reading

- Nicholas Carlini, [Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler), Anthropic Engineering, Feb 5, 2026: the loop script, the git and lock-file setup, how the test harness was designed for agents, the Linux-kernel convergence problem and the GCC oracle, costs and limits of the resulting compiler.
- Wilson Lin, [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents), Cursor, Jan 14, 2026: Cursor's report on why its flat, lock-based first attempt did not scale, and the planner/worker/judge hierarchy it moved to (implemented here as [planner_worker_judge](../planner_worker_judge/README.md)).
