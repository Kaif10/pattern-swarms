# Pattern Swarms

**Nine published multi-agent designs, rebuilt from their sources and tested against one agent on the same model.**

The short version: no team clearly beat one good agent. Several scored a little higher, but at 20 to 50 tasks each, only a large gap would show up as statistically reliable, and none did. Most cost more.

## Results

Each row compares a design with a single agent on the same tasks, using the benchmark's official scoring. Every agent is Claude Haiku 4.5.

<!-- publish:summary -->
| Task | Design | Team | One agent | Team's cost |
|---|---|---|---|---|
| Fix GitHub bugs (SWE-bench Verified) | [planner_generator_evaluator](patterns/planner_generator_evaluator/README.md) | 16 of 20 | 14 of 20 | 2.9× |
| Fix GitHub bugs (SWE-bench Verified) | [agent_teams](patterns/agent_teams/README.md) | 15 of 20 | 14 of 20 | 2.8× |
| Fix GitHub bugs (SWE-bench Verified) | [single_writer_reviewer](patterns/single_writer_reviewer/README.md) | 16 of 20 | 14 of 20 | 1.0× |
| Fix GitHub bugs (SWE-bench Verified) | [recursive_planners](patterns/recursive_planners/README.md) | 16 of 20 | 14 of 20 | 1.8× |
| Fix GitHub bugs (SWE-bench Verified) | [claim_board](patterns/claim_board/README.md) | 16 of 20 | 14 of 20 | 7.5× |
| Science questions (GPQA Diamond) | [tournament_evolution](patterns/tournament_evolution/README.md) | 18 of 20 | 14 of 20 | 62× |
| Hard web search (BrowseComp) | [dual_ledger](patterns/dual_ledger/README.md) | 10 of 20 | 6 of 20 | 9.7× |
| Hard web search (BrowseComp) | [swarm_handoff](patterns/swarm_handoff/README.md) | 18 of 50 | 14 of 50 | 1.4× |
| Web research (AssistantBench) | [orchestrator_workers](patterns/orchestrator_workers/README.md) | 0.40 | 0.38 | 2.0× |
| Web research (AssistantBench) | [dual_ledger](patterns/dual_ledger/README.md) | 0.37 | 0.32 | 4.5× |
| Web research (AssistantBench) | [swarm_handoff](patterns/swarm_handoff/README.md) | 0.33 | 0.32 | 1.8× |
| Customer service (τ-bench retail) | [orchestrator_workers](patterns/orchestrator_workers/README.md) | 18 of 20 | 18 of 20 | 1.3× |
| Customer service (τ-bench retail) | [swarm_handoff](patterns/swarm_handoff/README.md) | 14 of 20 | 18 of 20 | 1.2× |
<!-- /publish -->

**Read these with care:**
- **Short tasks.** Several of these designs were built for projects that take days. We tested them on single bugs and questions. [How our setup differs from the labs'](docs/HARNESSES.md).
- **tournament_evolution** has a [fault in our build](docs/RESULTS.md#gpqa-diamond-googles-ai-co-scientist-2026-12-23), and it's 18 against 15 once correct answers in the wrong format count.
- **orchestrator_workers on BrowseComp** is left out: our setup gave the two sides [unequal search instructions](docs/RESULTS.md#browsecomp-anthropics-research-system-inconclusive).
- **Some runs were redone** after we found faults in our own setup. [What and why](docs/RESULTS.md#what-was-rerun-and-why-28-29-december-2026).

AssistantBench is scored from 0 to 1, with every answer put in the same format first. Small samples, one run per task. [Check the claims against the agents' logs](evidence/README.md) · [Why the results came out this way](docs/RESULTS.md#why-the-results-came-out-this-way) · [Full results, statistics and limitations](docs/RESULTS.md).

## The nine designs

| Design | From | In one line |
|---|---|---|
| [orchestrator_workers](patterns/orchestrator_workers/README.md) | Anthropic | A lead sends out research subagents in parallel |
| [agent_teams](patterns/agent_teams/README.md) | Anthropic | A lead and teammates share a task list and messages |
| [recursive_planners](patterns/recursive_planners/README.md) | Cursor | Planners never code; isolated workers do the tasks |
| [dual_ledger](patterns/dual_ledger/README.md) | Microsoft (Magentic-One) | A manager picks one specialist per step |
| [claim_board](patterns/claim_board/README.md) | Nicholas Carlini, Anthropic | Equal agents claim tasks and merge through git |
| [swarm_handoff](patterns/swarm_handoff/README.md) | OpenAI (Swarm) | Specialists hand the conversation to each other |
| [single_writer_reviewer](patterns/single_writer_reviewer/README.md) | Cognition | One agent writes, a fresh one reviews |
| [planner_generator_evaluator](patterns/planner_generator_evaluator/README.md) | Anthropic | One plans, one builds, one judges |
| [tournament_evolution](patterns/tournament_evolution/README.md) | Google (AI co-scientist) | Answers compete in a tournament and evolve |

Each folder has the code, a short guide, and a `SOURCE.md` that ties every mechanism to a quote from the source and lists every deviation.

<details>
<summary><b>Watch them work</b> (animated walkthroughs)</summary>

<table>
<tr>
<td align="center"><a href="patterns/orchestrator_workers/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/orchestrator_workers/assets/run-dark.gif"><img alt="Animated walkthrough of orchestrator_workers" src="patterns/orchestrator_workers/assets/run-light.gif" width="280"></picture></a><br/><b>orchestrator_workers</b><br/>Anthropic</td>
<td align="center"><a href="patterns/recursive_planners/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/recursive_planners/assets/run-dark.gif"><img alt="Animated walkthrough of recursive_planners" src="patterns/recursive_planners/assets/run-light.gif" width="280"></picture></a><br/><b>recursive_planners</b><br/>Cursor</td>
<td align="center"><a href="patterns/claim_board/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/claim_board/assets/run-dark.gif"><img alt="Animated walkthrough of claim_board" src="patterns/claim_board/assets/run-light.gif" width="280"></picture></a><br/><b>claim_board</b><br/>Carlini, Anthropic</td>
</tr>
<tr>
<td align="center"><a href="patterns/dual_ledger/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/dual_ledger/assets/run-dark.gif"><img alt="Animated walkthrough of dual_ledger" src="patterns/dual_ledger/assets/run-light.gif" width="280"></picture></a><br/><b>dual_ledger</b><br/>Microsoft Research</td>
<td align="center"><a href="patterns/tournament_evolution/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/tournament_evolution/assets/run-dark.gif"><img alt="Animated walkthrough of tournament_evolution" src="patterns/tournament_evolution/assets/run-light.gif" width="280"></picture></a><br/><b>tournament_evolution</b><br/>Google</td>
<td align="center"><a href="patterns/agent_teams/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/agent_teams/assets/run-dark.gif"><img alt="Animated walkthrough of agent_teams" src="patterns/agent_teams/assets/run-light.gif" width="280"></picture></a><br/><b>agent_teams</b><br/>Anthropic, Claude Code</td>
</tr>
<tr>
<td align="center"><a href="patterns/planner_generator_evaluator/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/planner_generator_evaluator/assets/run-dark.gif"><img alt="Animated walkthrough of planner_generator_evaluator" src="patterns/planner_generator_evaluator/assets/run-light.gif" width="280"></picture></a><br/><b>planner_generator_evaluator</b><br/>Anthropic</td>
<td align="center"><a href="patterns/single_writer_reviewer/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/single_writer_reviewer/assets/run-dark.gif"><img alt="Animated walkthrough of single_writer_reviewer" src="patterns/single_writer_reviewer/assets/run-light.gif" width="280"></picture></a><br/><b>single_writer_reviewer</b><br/>Cognition</td>
<td align="center"><a href="patterns/swarm_handoff/README.md"><picture><source media="(prefers-color-scheme: dark)" srcset="patterns/swarm_handoff/assets/run-dark.gif"><img alt="Animated walkthrough of swarm_handoff" src="patterns/swarm_handoff/assets/run-light.gif" width="280"></picture></a><br/><b>swarm_handoff</b><br/>OpenAI</td>
</tr>
</table>

</details>

## Try it

Needs Python 3.11+, [uv](https://docs.astral.sh/uv/) and git.

```bash
uv sync
uv run pytest                                                      # offline, no API calls
uv run swarmbench run --llm fake --patterns all --tasks all        # free dry run with a stub model
uv run swarmbench run --llm claude-code --patterns agent_teams --tasks bug_hunt
```

> [!WARNING]
> Agents run model-written code on your machine without a sandbox. Use a container or VM if that matters to you.

## Read more

- [Results](docs/RESULTS.md): setup, statistics, costs, limitations
- [Labs' setups against ours](docs/HARNESSES.md): what differs for each design, and commands to run it yourself
- [Guide](docs/GUIDE.md): how the designs relate, how the harness works, all run options, adding your own
- [Architectures](docs/ARCHITECTURES.md): how the nine were chosen, and what was left out
- [Design rules](docs/DESIGN.md) and [threat model](docs/SECURITY.md): how the comparisons are kept fair
- [Check the scores](evidence/swebench/README.md): every SWE-bench patch and its official test report
- [Benchmark runners](benchmarks/README.md): how to reproduce the numbers

[MIT license](LICENSE)
