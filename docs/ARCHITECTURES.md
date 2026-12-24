# Architectures under test

One baseline and nine multi-agent architectures. Selection rule: a leading lab, company or engineer **built it, used it on real work, and published how it works**. Some publish measured results and some publish only design guidance; the column below says which, so the benchmark can supply the evidence that is missing.

Each pattern folder has a `SOURCE.md` with the full provenance: every mechanism matched to a quote from the source, every parameter marked as either from the source or our choice, every deviation with its reason, and what could not be verified. Except where `SOURCE.md` says otherwise, quotes there come from the raw source pages, downloaded and read in full.

## The baseline

**`single_agent`**: one agent in a tool loop. Every architecture is measured against it on the same instances.

## The nine

| # | Pattern | Built by | Source | Published evidence |
|---|---|---|---|---|
| 1 | `orchestrator_workers` | Anthropic | [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) and the example prompts it links to | internal eval results |
| 2 | `recursive_planners` | Cursor | [Towards self-driving codebases](https://cursor.com/blog/self-driving-codebases) | case study (a browser) |
| 3 | `claim_board` | Nicholas Carlini, Anthropic | [Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler) | case study (a C compiler) |
| 4 | `dual_ledger` | Microsoft Research | [Magentic-One](https://arxiv.org/abs/2411.04468) and its open-source code | benchmark results and ablations |
| 5 | `tournament_evolution` | Google | [AI co-scientist](https://arxiv.org/abs/2502.18864) (v1 and v2) | benchmark and expert evaluations |
| 6 | `agent_teams` | Anthropic | [Claude Code agent teams docs](https://code.claude.com/docs/en/agent-teams) | none: design guidance only, marked experimental |
| 7 | `planner_generator_evaluator` | Anthropic | [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps) | case studies (two app builds) |
| 8 | `single_writer_reviewer` | Cognition | [Don't build multi-agents](https://cognition.com/blog/dont-build-multi-agents) and [Multi-agents: what's actually working](https://cognition.com/blog/multi-agents-working) | production statistics for the reviewer |
| 9 | `swarm_handoff` | OpenAI | [Swarm](https://github.com/openai/swarm), [Agents SDK handoffs](https://openai.github.io/openai-agents-python/handoffs/), benchmarked by [LangChain](https://www.langchain.com/blog/benchmarking-multi-agent-architectures) | third-party benchmark (charts only) |

## How each works

1. **`orchestrator_workers`**: a lead agent plans, saves the plan to memory, and spawns subagents in parallel with structured briefs (objective, output format, tools and sources, boundaries), scaling the number to the task's complexity. It synthesises their condensed reports, decides whether another round is needed, and writes the answer itself.
2. **`recursive_planners`**: a root planner owns the goal and never codes. It creates tasks and hands slices to subplanners, recursively. Each worker sees only its task, works in its own clone, resolves conflicts and pushes. Its handoff goes back to the planner that asked, which can plan again. There is no judge and no integrator.
3. **`claim_board`**: identical agents with no leader, each in a fresh clone of a shared git repo, restarted in a loop with the same prompt. They claim work by pushing lock files; git rejects a conflicting push. They pull, merge, push and release the lock, and keep notes in progress files.
4. **`dual_ledger`**: an orchestrator writes a task ledger (facts given, to look up, to derive, educated guesses, plan) and answers a five-question progress ledger every step to pick the next specialist: FileSurfer (reads files), Coder (writes code, cannot run it) or ComputerTerminal (runs it). When it stalls more than twice it rewrites facts and plan and every agent's context is cleared. The prompts are Microsoft's own.
5. **`tournament_evolution`**: a supervisor runs Generation, Reflection, Ranking, Proximity, Evolution and Meta-review agents over a population of whole solutions. Candidates are reviewed, then ranked by Elo, with debates for top candidates and similar opponents paired. The best are evolved into new candidates that must compete, and meta-review feedback goes into every agent's next round. The highest Elo wins.
6. **`agent_teams`**: a lead spawns teammates who start with only the lead's prompt. They share a task list with dependencies, claim unblocked tasks under a lock, and message each other directly. Idle teammates are woken by messages, and the lead is notified when they go idle.
7. **`planner_generator_evaluator`**: a planner expands the task into an ambitious spec. A generator builds it in one continuous session. A sceptical evaluator exercises the result and scores each criterion against a hard threshold; any failure sends it back for another build. Handoffs go through files. This is the article's later, simplified version, which removed sprints and sprint contracts.
8. **`single_writer_reviewer`**: one writer owns every change. It may consult read-only helpers, one at a time. A fresh reviewer that has never seen the task or the writer's reasoning reviews only the diff, and the writer filters the findings against its own context before fixing.
9. **`swarm_handoff`**: no supervisor. The active agent calls a `transfer_to_<agent>` tool, and the receiving agent continues the identical conversation history. The agent that replies without handing off gives the answer.

## Limits that apply across the board

- **One model for every agent.** Several sources pair models (Anthropic's research system used Opus as lead and Sonnet as workers; Cursor picks a model per role; Magentic-One used o1 for some agents). The benchmark uses one model everywhere, so these are tested without that advantage.
- **Same four tools for every agent** (list, read, write files; run Python), or a subset. Web browsing, Playwright, containers and domain tools are mapped to these or left out. This matters most for `swarm_handoff`, whose sources define specialists partly by giving them different tools.
- **Scaled down.** Systems that ran for hours or days with tens to thousands of agents run here for minutes with a handful. Every cap is recorded in each `SOURCE.md` as our choice.
- **A final-answer step** is added where the source has none, labelled "benchmark adapter".

## What this selection is, and is not

These are nine prominent published designs, not a ranking of the nine best. No public benchmark compares all of them, so "best" could not be shown either way. Reviewed on 2026-12-23:

- **Sources were checked for newer versions.** Cursor's design was first built from its January 2026 post, then replaced by its February 2026 one, which removed the judge; the old version is in [`superseded/`](../superseded/README.md) and has no published result. A July 2026 Cursor harness exists but leaves out too much to rebuild ([what is missing](../patterns/recursive_planners/SOURCE.md#5-why-the-july-2026-version-is-not-built)). No replacement was found for the other eight.
- **Smaller later changes** are recorded in each `SOURCE.md`: Microsoft's later Magentic code forgives stalls when progress resumes, and Devin's current reviewer remembers earlier findings between rounds, while ours starts fresh.
- **Four of the nine come from Anthropic** or an Anthropic engineer, so the set leans towards one lab.
- **Kimi K2.5 Agent Swarm** (Moonshot AI, [arXiv 2602.02276](https://arxiv.org/abs/2602.02276)) is the most notable omission. It reports 78.4% on BrowseComp with the swarm against 60.6% for the same model alone. Its orchestrator is trained with reinforcement learning to parallelise, so prompting another model would not reproduce it.
- **AlphaEvolve** (Google DeepMind, [arXiv 2506.13131](https://arxiv.org/abs/2506.13131)) is left out because it is an evolutionary search over code that needs an evaluator for each problem, not a team of agents that can be given a benchmark question.

## Considered and left out

- **Advisor / executor** ([Anthropic](https://claude.com/blog/the-advisor-strategy)) and Cognition's **smart friend**: both depend on a weaker model consulting a stronger one, which the one-model rule excludes.
- **Seventeen generic patterns** (debate, self-consistency, Reflexion, tree search, mixture-of-agents, blackboard, pipeline and others) were built first and removed to keep the comparison to architectures with real-world provenance. They are in git history at commit `552806b`.

## What the literature says to expect

Claims to test, not conclusions. Figures came through a summarising tool; check them against the source before quoting.

- A Google/DeepMind study of 260 configurations ([arXiv 2512.08296](https://arxiv.org/abs/2512.08296)) reports multi-agent systems averaging about the same as a single agent overall, with large gains on work that splits into parallel parts and losses on strictly sequential planning.
- Several papers find that much of the reported gain from multi-agent methods is matched by sampling the single agent several times ([2311.17371](https://arxiv.org/abs/2311.17371), [2502.08788](https://arxiv.org/abs/2502.08788)). This benchmark has no such comparison; see `PLAN.md`.
- The MAST study ([arXiv 2503.13657](https://arxiv.org/abs/2503.13657)) catalogues how multi-agent systems fail: repeated steps, not knowing when to stop, ignoring another agent's input, and missing or wrong verification.
- Carlini reports a leaderless swarm succeeding; Cursor reports the same flat shape failing at scale and replaced it with planners and workers. Patterns 2 and 3 test both.
