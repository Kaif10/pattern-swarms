# Architectures under test

One baseline and five swarm architectures. Selection rule: a leading lab or engineer **built it, ran it on real work, and published what happened**. Designs that exist only as a framework feature, a tutorial or an untested proposal were left out.

Figures below came through a summarising fetch tool in November 2026. **Re-check a number against its source before quoting it elsewhere.**

## The baseline

**`single_agent`**: one agent in a tool loop. Every swarm is measured against it on the same instances.

## The five

### 1. `orchestrator_workers`: Anthropic
A lead agent decides at run time what to hand to fresh-context workers, and keeps its own tools.

- **Source:** [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system); pattern defined in [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents). OpenAI's agents-as-tools and LangGraph's supervisor are the same shape.
- **Reported:** beat a single agent by 90.2% on Anthropic's internal research eval, at roughly 15× the tokens of chat. They call it a poor fit for tightly coupled work, including most coding.

### 2. `planner_worker_judge`: Cursor
Planners explore and emit tasks but never implement; large tasks go to sub-planners. Workers each take one task and do not coordinate. A judge verifies at the end of each cycle, and the next cycle starts with a fresh planner.

- **Source:** [Scaling long-running autonomous coding](https://cursor.com/blog/scaling-agents); Simon Willison's [interview on FastRender](https://simonwillison.net/2026/Jan/23/fastrender/).
- **Reported:** built a browser of over a million lines in about a week with hundreds of concurrent agents. They tried an integrator role and removed it as a bottleneck, and they tried flat peer coordination first and abandoned it (see 3).

### 3. `claim_board`: Nicholas Carlini, Anthropic
Identical agents, no leader. The only coordination is claiming items on a shared board, so two agents never take the same one.

- **Source:** [Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering/building-c-compiler) (the original used lock files committed to a shared git repo).
- **Reported:** 16 agents, about 2,000 sessions and just under $20k produced a 100k-line Rust C compiler passing about 99% of compiler test suites.
- **Counter-evidence:** Cursor reports the same flat shape collapsing: "twenty agents would slow down to the effective throughput of two or three". This pattern is here to see which account holds on which tasks.

### 4. `dual_ledger`: Microsoft Research
An orchestrator keeps a task ledger (facts, guesses, plan) and writes a progress ledger every step (done? progressing? looping? who next?). A stall counter triggers rewriting the facts and the plan.

- **Source:** [Magentic-One](https://arxiv.org/abs/2411.04468).
- **Reported:** 38.0% on GAIA, 27.7% on AssistantBench, 32.8% on WebArena. Replacing the ledgers with a plain group chat cut GAIA validation performance by about 31%.

### 5. `tournament_evolution`: Google DeepMind
A population of candidate solutions is ranked by pairwise matches (Elo); the best are evolved using the judges' critiques, then ranked again.

- **Source:** [AI co-scientist](https://arxiv.org/abs/2502.18864).
- **Reported:** quality kept rising with compute across 203 research goals; top-ranked answers reached 78.4% on GPQA diamond; domain experts preferred its outputs.

## How they differ

| | Who decides the split | When | Do agents share a workspace | What ends the run |
|---|---|---|---|---|
| `orchestrator_workers` | the lead | as it goes | yes | the lead |
| `planner_worker_judge` | planners | fresh each cycle | yes | a judge |
| `claim_board` | each agent for itself | as it goes | yes | nothing left to claim |
| `dual_ledger` | the orchestrator | every step | yes | the orchestrator |
| `tournament_evolution` | no split: whole solutions compete | n/a | no, one copy each | the ranking |

## Considered and left out

Seventeen other patterns were built and then removed to keep the comparison focused. They are in git history (commit `552806b`) if any is wanted back: self-consistency, Reflexion, tree search, mixture-of-agents, planner-executor, plan-execute-replan, hierarchical, evaluator-optimizer, debate, vote-or-revise, blackboard, pipeline, parallel fan-out, peer handoff, session relay, dynamic team, cascade.

Two with real provenance that narrowly missed the five:
- **Peer handoff** ([OpenAI Swarm](https://github.com/openai/swarm)): OpenAI describes Swarm as educational, and it is a routing pattern more than a way to divide work.
- **Advisor / executor** ([Anthropic](https://claude.com/blog/the-advisor-strategy)): a weak model consulting a strong one, so it cannot be tested when every agent runs the same model.

## What the literature says to expect

Claims to test, not conclusions.

- A Google/DeepMind study of 260 configurations ([arXiv 2512.08296](https://arxiv.org/abs/2512.08296)) reports multi-agent systems averaging about the same as a single agent overall: large gains on work that splits into parallel parts, losses of 39-70% on strictly sequential planning.
- Several papers find that much of the reported gain from multi-agent methods is matched by simply sampling the single agent several times ([2311.17371](https://arxiv.org/abs/2311.17371), [2502.08788](https://arxiv.org/abs/2502.08788)). This benchmark no longer includes that comparison; see the note in `PLAN.md`.
- The MAST study ([arXiv 2503.13657](https://arxiv.org/abs/2503.13657)) catalogues how multi-agent systems fail: repeated steps, not knowing when to stop, ignoring another agent's input, and missing or wrong verification are the common ones.
