# claim_board: source notes

Primary source: Nicholas Carlini (Anthropic Safeguards team), "Building a C compiler with a team of parallel Claudes", Anthropic Engineering, published Feb 5, 2026. https://www.anthropic.com/engineering/building-c-compiler
Loaded as the raw page (HTML downloaded with curl, tags stripped locally, full text read). All quotes below are exact from that text.

## 1. Summary

Carlini ran 16 Claude instances ("agent teams") on one shared codebase with no human in the loop and no orchestrator. Each agent is a bash `while true` loop that restarts Claude Code with the same agent prompt every time a session ends. A bare git repo is the upstream; each agent runs in its own Docker container, clones the repo, and pushes back to it. Agents avoid duplicate work by committing lock files to `current_tasks/`; git's push/merge rules settle races. Each agent decides for itself what to do next (usually "the next most obvious" problem), steered by the test suite and by READMEs and progress files that agents keep up to date. Some agents were given specialised roles. When all agents got stuck on the same bug while compiling the Linux kernel, Carlini changed the test harness (GCC as an oracle) so they could work on different files. The loop never ends on its own.

## 2. Mechanisms

| mechanism | source evidence | how pattern.py implements it |
|---|---|---|
| Outer restart loop, same prompt every time | "I built a harness that sticks Claude in a simple loop ... When it finishes one task, it immediately picks up the next." Script: `while true; do ... claude --dangerously-skip-permissions -p "$(cat AGENT_PROMPT.md)" ... done` | `agent_loop`: each agent runs sessions back to back. Every session is a new `ctx.agent` (fresh context) given the same `AGENT_PROMPT`. Capped at `MAX_SESSIONS`. |
| Agent prompt content | "I tell Claude what problem to solve and ask it to approach the problem by breaking it into small pieces, tracking what it's working on, figuring out what to work on next, and to effectively keep going until it's perfect." | Paraphrased in `AGENT_PROMPT` ("# How to work"). The full prompt text is not published. |
| Bare upstream repo, one container + clone per agent | "A new bare git repo is created, and for each agent, a Docker container is spun up with the repo mounted to /upstream. Each agent clones a local copy to /workspace, and when it's done, pushes from its own local container to upstream." | `Repo`: a bare `upstream.git` per run, seeded with the task files. Each session gets a fresh clone (git dir kept outside the worktree) and a `Workspace` bound to that clone, so the file tools only touch that agent's copy. |
| Fresh container per session | "The infinite agent-generation-loop spawns a new Claude Code session in a fresh container, and the cycle repeats." "each agent is dropped into a fresh container with no context" | Every session clones upstream again into a new directory. Anything not pushed is lost, as it would be with a new container. |
| Lock by writing a file to current_tasks/ | "Claude takes a "lock" on a task by writing a text file to current_tasks/ (e.g., ... current_tasks/parse_if_statement.txt ...)" | The agent writes `.swarm/current_tasks/<task>.txt` with `write_file`, then calls `git_push`. |
| Races settled by git | "If two agents try to claim the same task, git's synchronization forces the second agent to pick a different one." | Real git: the second push is rejected (not a fast-forward). `git_pull` then shows the other lock, or an add/add conflict on the same lock file. The prompt says to keep their version and pick another task. |
| Work, pull, merge, push, release | "Claude works on the task, then pulls from upstream, merges changes from other agents, pushes its changes, and removes the lock. Merge conflicts are frequent, but Claude is smart enough to figure that out." | Tools `git_pull` (commit local work, fetch, merge, report conflicts), `git_push` (commit and push; rejected if behind; refused while conflict markers remain), `remove_lock` (delete the lock file, then push). The agent resolves conflicts itself by editing files. |
| No orchestrator, no other communication | "I haven't yet implemented any other method for communication between agents, nor do I enforce any process for managing high-level goals. I don't use an orchestration agent." | No leader and no messaging. The only shared channel is the git repo (code, locks, notes). |
| Agents choose their own work | "I leave it up to each Claude agent to decide how to act. In most cases, Claude picks up the "next most obvious" problem." | Stated in the prompt. Nothing assigns work. |
| Notes and progress files | "I included instructions to maintain extensive READMEs and progress files that should be updated frequently with the current status." "When stuck on a bug, Claude will often maintain a running doc of failed approaches and remaining tasks." | Prompt asks for notes and progress files under `.swarm/` (for example `.swarm/PROGRESS.md`), updated often, plus a running record of failed approaches and remaining work. |
| Tests as the guide; split across failures | "it's important that the task verifier is nearly perfect, otherwise Claude will solve the wrong problem." "When there are many distinct failing tests, parallelization is trivial: each agent picks a different failing test to work on." | Prompt: if the repo has a way to check the work, such as tests, use it to find what is still wrong; different agents can take different failures. The pattern does not supply tests (see deviations). |
| Run never ends on its own | "The loop runs forever" (it ended once only because Claude ran `pkill -9 bash`). | Not reproducible. Stopping is our choice: `MAX_SESSIONS` per agent, plus an operator stop at `STOP_FRACTION` of the token budget. |
| Final answer | none | Benchmark adapter: agents keep any answer in `.swarm/ANSWER.md`. Upstream's final tree replaces the graded workspace. A read-only `reporter` agent states the final answer in the task's format. |

## 3. Parameters

| parameter | value used | from source, or "our choice" and why |
|---|---|---|
| agents | 4 | Source: "I tasked 16 agents". Scaled down so 4 parallel loops fit one run's 2M-token budget (harness `max_parallel` is 6). In the published SWE-bench runs at most 2 ran at the same moment (`max_parallel` 2, to fit one laptop). |
| sessions per agent | 3 | Our choice. The source loop "runs forever" (nearly 2,000 sessions in total). Three sessions show the restart-with-fresh-context mechanism and keep the run bounded. |
| operator stop | at 70% of the run's token budget: no new sessions start, and running sessions end after their current tool call | Our choice. It stands in for the human who stops the loop, and leaves budget for the final adapter step. |
| turns per session | harness default (`max_turns` 40) | Not specified by the source; harness setting. |
| lock directory | `.swarm/current_tasks/` | Source uses `current_tasks/`; moved under `.swarm/` by benchmark rule. |
| lock file contents | who holds it and what they are doing (agent and session name) | Source says only "a text file". Our choice. Different contents also make two same-named locks conflict in git instead of merging silently. |
| notes/progress file names | `.swarm/PROGRESS.md` suggested, the rest left to the agents | Source names no file. Our choice. |
| agent identity | each session is told "agent-i, session s" | Not specified by the source; our choice, so lock files can say who holds them. |
| merge strategy | plain `git merge` of `origin/main`, the agent resolves conflicts | Source: "pulls from upstream, merges"; strategy not specified. |

## 4. Deviations and omissions

- **Containers**: replaced by a separate directory and clone per session, on one machine. `run_python` is not sandboxed (harness limit). Isolation is by convention.
- **Agents do not run git themselves**: Claude Code had a shell. Here agents only have the harness file and Python tools, so git is exposed through three coordination tools (`git_pull`, `git_push`, `remove_lock`). The tools commit local changes automatically before pulling or pushing. Conflicts are left for the agent to resolve.
- **Upstream serialisation**: fetches and pushes to the bare repo go through one Python lock, so concurrent pushes on Windows cannot fail with ref-lock errors. Git still rejects stale pushes as usual.
- **Git config isolated**: the user's global and system git config are ignored, and CRLF conversion is off, so runs are reproducible on Windows.
- **Endless loop**: capped (see parameters). The source does not stop on "task done". Our pattern does not either: sessions continue up to the cap or the operator stop.
- **Specialised roles left out** (duplicate-code coalescing, compiler performance, efficient generated code, Rust-design critique, documentation): all are tied to a large codebase. Most benchmark tasks have no codebase or only produce an answer, so the purpose does not clearly carry over. With 4 agents, all are general agents ("a few agents are tasked to solve the actual problem at hand").
- **Test harness design left out**: high-quality task-specific verifiers, the CI pipeline that stopped new commits breaking old code, terse test output with ERROR lines, pre-computed summaries, and the deterministic-per-agent `--fast` random sample. All were built per project by the human. The pattern runs across task families and cannot supply them. Agents are only told to use whatever checks the repo has.
- **GCC-oracle intervention left out**: the fix for all agents converging on one bug was a human redesigning the kernel test harness with a domain oracle. There is no task-general equivalent, so convergence on one failure is not prevented.
- **Logs per commit** (`agent_logs/agent_${COMMIT}.log`): replaced by the harness trace.
- **Stale locks**: the source does not say how locks left by a killed session are handled. The pattern adds nothing for this: agents see the file and decide for themselves.
- **Benchmark adapter**: `.swarm/ANSWER.md` and the read-only reporter. The source's deliverable is the repo itself.
- **Model and permissions**: the source used Opus 4.6 with `--dangerously-skip-permissions`. Here every agent uses the harness's single model and effort.

## 5. Results and limits the source reports

From https://www.anthropic.com/engineering/building-c-compiler:

- "I tasked 16 agents with writing a Rust-based C compiler, from scratch, capable of compiling the Linux kernel. Over nearly 2,000 Claude Code sessions and $20,000 in API costs, the agent team produced a 100,000-line compiler that can build Linux 6.9 on x86, ARM, and RISC-V."
- "Over nearly 2,000 Claude Code sessions across two weeks, Opus 4.6 consumed 2 billion input tokens and generated 140 million output tokens, a total cost just under $20,000."
- "The 100,000-line compiler can build a bootable Linux 6.9 on x86, ARM, and RISC-V. It can also compile QEMU, FFmpeg, SQlite, postgres, redis, and has a 99% pass rate on most compiler test suites including the GCC torture test suite."
- "Every agent would hit the same bug, fix that bug, and then overwrite each other's changes. Having 16 agents running didn't help because each was stuck solving the same task."
- "near the end of the project, Claude started to frequently break existing functionality each time it implemented a new feature."
- "It lacks the 16-bit x86 compiler that is necessary to boot Linux out of real mode. For this, it calls out to GCC"
- "It does not have its own assembler and linker; these are the very last bits that Claude started automating and are still somewhat buggy."
- "Even with all optimizations enabled, it outputs less efficient code than GCC with all optimizations disabled."
- "The resulting compiler has nearly reached the limits of Opus's abilities. ... New features and bugfixes frequently broke existing functionality."
- "This is a very early research prototype."

**Different source**: Cursor, Wilson Lin, "Scaling long-running autonomous coding", Jan 14, 2026, https://cursor.com/blog/scaling-agents (loaded as the raw page). It describes Cursor's own flat, lock-based first attempt, not Carlini's system:
- "Our initial approach gave agents equal status and let them self-coordinate through a shared file. Each agent would check what others were doing, claim a task, and update its status. To prevent two agents from grabbing the same task, we used a locking mechanism."
- "Agents would hold locks for too long, or forget to release them entirely. Even when locking worked correctly, it became a bottleneck. Twenty agents would slow down to the effective throughput of two or three, with most time spent waiting."
- "With no hierarchy, agents became risk-averse. They avoided difficult tasks and made small, safe changes instead."

## 6. Could not verify

- The full text of `AGENT_PROMPT.md`, and whether the lock protocol and notes instructions were in it or somewhere else (the source says only "I included instructions"). Our prompt paraphrases the described content and states the lock protocol.
- What the lock files contained, and how stale locks were handled.
- Exactly how a lock collision shows up in git: the source says only "git's synchronization forces the second agent to pick a different one".
- Whether all 16 agents ran at once throughout, and how many of them had specialised roles.
- Whether agents had names or identities.
