# Architecture catalogue

What was surveyed, what each named architecture reduces to, and what is implemented.

Sources were read through a summarising fetch tool in November 2026. Mechanisms are reliable; **re-check any number against the source before quoting it elsewhere.** Items marked (unverified) could not be confirmed on the page.

## Categories

| Category | Meaning | Why it is in the benchmark |
|---|---|---|
| `baseline` | One agent in a tool loop | Everything is measured against it |
| `control` | Test-time compute scaling with no team structure: sample, retry, search | Shows how much of a swarm's gain is just extra compute |
| `swarm` | Agents that divide, coordinate or contest the work | The thing being studied |

## Implemented (22)

| Pattern | Category | Topology | Main source |
|---|---|---|---|
| `single_agent` | baseline | one agent + tools | n/a |
| `self_consistency` | control | N independent solvers, judge picks | [More agents is all you need](https://arxiv.org/abs/2402.05120) |
| `reflexion` | control | fresh retries, only a written lesson carries over | [Reflexion](https://arxiv.org/abs/2303.11366) |
| `tree_search` | control | UCT search over forked attempts, value agent scores | [LATS](https://arxiv.org/abs/2310.04406), [Tree of Thoughts](https://arxiv.org/abs/2305.10601) |
| `mixture_of_agents` | control | layers of proposers, aggregator synthesises | [MoA](https://arxiv.org/abs/2406.04692), [Self-MoA](https://arxiv.org/abs/2502.00674) |
| `planner_executor` | swarm | plan once, execute steps in fresh contexts | [Plan-and-Solve](https://arxiv.org/abs/2305.04091) lineage |
| `plan_execute_replan` | swarm | as above, re-plan after every step | LangGraph plan-and-execute |
| `orchestrator_workers` | swarm | lead delegates dynamically to fresh-context workers | [Anthropic: Building effective agents](https://www.anthropic.com/engineering/building-effective-agents), [multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) |
| `hierarchical` | swarm | manager (no tools) → leads → workers | LangGraph hierarchical teams, Google ADK |
| `evaluator_optimizer` | swarm | generator ↔ fresh-context critic | Anthropic: Building effective agents |
| `debate` | swarm | independent answers, cross-reading, revision, judge | [Du et al.](https://arxiv.org/abs/2305.14325) |
| `vote_or_revise` | swarm | each round: new answer or vote; ends on unanimous voting | [MassGen](https://github.com/Leezekun/MassGen), [decision protocols](https://arxiv.org/abs/2502.19130) |
| `blackboard` | swarm | controller picks the next specialist; shared board | AutoGen selector group chat |
| `dual_ledger` | swarm | task ledger + progress ledger + stall counter | [Magentic-One](https://arxiv.org/abs/2411.04468) |
| `pipeline` | swarm | fixed analyst → implementer → reviewer → reporter | [MetaGPT](https://arxiv.org/abs/2308.00352), [ChatDev](https://arxiv.org/abs/2307.07924) |
| `parallel_fanout` | swarm | static split, parallel workers, reducer | Anthropic "sectioning", Manus Wide Research |
| `swarm_handoff` | swarm | peers pass control; nobody in charge | [OpenAI Swarm](https://github.com/openai/swarm), LangGraph swarm |
| `claim_board` | swarm | identical agents, shared claimable board, no leader | [Carlini's C compiler](https://www.anthropic.com/engineering/building-c-compiler); [Cursor](https://cursor.com/blog/scaling-agents) reports it failing at scale |
| `session_relay` | swarm | initializer + fresh sessions, memory only in files | [Anthropic long-running harness](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents), [Ralph loop](https://ghuntley.com/ralph/) |
| `tournament_evolution` | swarm | population, pairwise Elo, evolve the top | [AI co-scientist](https://arxiv.org/abs/2502.18864) |
| `dynamic_team` | swarm | recruiter invents roles per task, re-staffs on failure | [AgentVerse](https://arxiv.org/abs/2308.10848) |
| `cascade` | swarm | single agent first, escalate to a team if verification fails | [Rethinking the value of multi-agent workflow](https://arxiv.org/abs/2505.18286) |

## Renames: named frameworks that are already covered

| Their name | Here |
|---|---|
| Anthropic prompt chaining / sectioning / voting | `pipeline` / `parallel_fanout` / `self_consistency` |
| OpenAI agents-as-tools, LangGraph supervisor, Google ADK coordinator | `orchestrator_workers` |
| OpenAI Swarm and Agents SDK handoffs | `swarm_handoff` |
| Google ADK sequential / parallel / loop / generator-critic | `pipeline` / `parallel_fanout` / `evaluator_optimizer` |
| AutoGen group chat | `blackboard` |
| CAMEL two-role dialogue | `pipeline` with two roles |
| Google scaling study: independent / centralised / decentralised | `self_consistency` / `orchestrator_workers` / `debate` |

## Backlog (not built yet), in priority order

1. **Planner tree + isolated workers + cycle judge** ([Cursor](https://cursor.com/blog/scaling-agents)). Planners never implement; a judge decides after each cycle whether to restart from a fresh plan. Cursor removed its integrator role as a bottleneck.
2. **Single writer + diff-only reviewer + read-only helpers** ([Cognition](https://cognition.com/blog/dont-build-multi-agents)). One agent owns all writes; the reviewer deliberately sees only the diff.
3. **DAG topology sweep** ([MacNet](https://arxiv.org/abs/2406.07155), [Exchange-of-Thought](https://arxiv.org/abs/2312.01823)). One module parameterised by an edge list gives chain, ring, star, tree, mesh and random graphs.
4. **Pruned debate** ([DyLAN](https://arxiv.org/abs/2310.02170)). A ranker keeps the top agents each round and stops at two-thirds agreement.
5. **Lead + dependency task list + peer mailbox** ([Claude Code agent teams](https://code.claude.com/docs/en/agent-teams)). Hybrid of orchestrator and peer messaging.
6. **Sprint contracts** ([Anthropic harness design](https://www.anthropic.com/engineering/harness-design-long-running-apps)). Generator and evaluator agree testable criteria before each build.
7. **Merge queue + watchdog roles** ([Gas Town](https://github.com/steveyegge/gastown), from the README only).
8. **Workflow search** ([ADAS](https://arxiv.org/abs/2408.08435), [AFlow](https://arxiv.org/abs/2410.10762), [GPTSwarm](https://arxiv.org/abs/2402.16823), [MASS](https://arxiv.org/abs/2502.02533)). A meta-agent writes new patterns against this harness. Separate track: needs a training split and its search cost reported apart from inference cost.

**Excluded by the one-model rule:** the advisor/executor pairing ([Anthropic](https://claude.com/blog/the-advisor-strategy)) is a weak model consulting a strong one, so it cannot be tested fairly when every agent runs the same model.

## What the literature says to expect

These are claims to test, not conclusions.

- **Multi-agent often loses at equal budget.** A Google/DeepMind study of 260 configurations ([arXiv 2512.08296](https://arxiv.org/abs/2512.08296)) reports a mean change of about -0.3% against a single agent: large gains on decomposable work (about +81% on a finance task with central coordination), losses of 39-70% on strictly sequential planning, and little gain once the single agent already scores above about 45%.
- **Debate's gain is mostly voting.** Several papers ([2311.17371](https://arxiv.org/abs/2311.17371), [2502.08788](https://arxiv.org/abs/2502.08788), [2508.17536](https://arxiv.org/abs/2508.17536)) find debate does not reliably beat self-consistency. Hence the `control` category.
- **Errors amplify without a coordinator.** The same Google study reports independent agents amplifying errors 17.2× against 4.4× with central coordination (it also notes this effect was not statistically significant).
- **Token cost is large.** Anthropic reports multi-agent research using about 15× the tokens of chat, and 3-10× is a common range.
- **Where failures come from.** The MAST taxonomy ([arXiv 2503.13657](https://arxiv.org/abs/2503.13657)) tags 14 failure modes in three groups: system design (e.g. step repetition, unaware of termination), inter-agent misalignment (e.g. ignored input, task derailment) and verification (premature termination, missing or wrong verification).
- **The two production accounts disagree about flat swarms.** Carlini's 16 leaderless agents built a C compiler; Cursor found the same shape collapsing to the throughput of two or three agents. `claim_board` exists to probe that.
