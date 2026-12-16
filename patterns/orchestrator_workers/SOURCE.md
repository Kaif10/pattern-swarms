# orchestrator_workers: source notes

## 1. Summary

Anthropic's Research feature in Claude (post "How we built our multi-agent research system", Jun 13 2025, by Jeremy Hadfield, Barry Zhang, Kenneth Lien, Florian Scholz, Jeremy Fox and Daniel Ford) uses "an orchestrator-worker pattern, where a lead agent coordinates the process while delegating to specialized subagents that operate in parallel". A LeadResearcher thinks through the approach and saves its plan to Memory, creates any number of subagents with specific tasks, each of which searches independently in its own context and returns condensed findings. The lead synthesises them and decides whether more research is needed; if so it creates more subagents or refines its strategy. When it has enough it exits the loop, a separate CitationAgent adds citations, and the report is returned. Subagents run synchronously: the lead waits for each set to finish. The general pattern is defined in "Building effective agents" (Anthropic, Dec 2024): "a central LLM dynamically breaks down tasks, delegates them to worker LLMs, and synthesizes their results."

Sources:
- A = https://www.anthropic.com/engineering/multi-agent-research-system (raw HTML, read in full)
- B = https://www.anthropic.com/engineering/building-effective-agents (raw HTML, orchestrator-workers section read)
- C = the example prompts A links to ("open-source prompts in our Cookbook"): `research_lead_agent.md`, `research_subagent.md`, `citations_agent.md` from github.com/anthropics/anthropic-cookbook `patterns/agents/prompts` (raw files, read in full). A's link now goes to platform.claude.com/cookbook/patterns-agents-basic-workflows. I took the files from the GitHub repo path, not from that page.

## 2. Mechanisms

| mechanism | source evidence | how pattern.py implements it |
|---|---|---|
| Lead agent plans, then delegates | A: "the lead agent analyzes it, develops a strategy, and spawns subagents"; "The lead agent uses thinking to plan its approach, assessing which tools fit the task, determining query complexity and subagent count, and defining each subagent's role." | `LEAD` prompt: think through the approach, its complexity, the subagent count and each subagent's role before starting subagents. |
| Plan saved to Memory | A: "saving its plan to Memory to persist the context, since if the context window exceeds 200,000 tokens it will be truncated and it is important to retain the plan" | `save_to_memory` / `read_memory` tools (lead only), stored in `.swarm/memory.md`, behind a lock. The prompt says to save the plan before starting subagents. |
| Phase summaries in memory | A (Appendix): "agents summarize completed work phases and store essential information in external memory before proceeding to new tasks" | The prompt says to save a short summary of each completed phase to the same memory. |
| Effort-scaling rules in the lead prompt | A: "Simple fact-finding requires just 1 agent with 3-10 tool calls, direct comparisons might need 2-4 subagents with 10-15 calls each, and complex research might use more than 10 subagents with clearly divided responsibilities." | These numbers are in `LEAD`, reworded for general tasks ("simple task", "a few distinct parts, such as a direct comparison", "broad task with many separable parts"). |
| Fewer, more capable subagents; at least one; trivial work done by the lead | C (lead): "Prefer fewer, more capable subagents over many overly narrow ones"; "always deploy at least 1 subagent, even for simple tasks"; "Avoid deploying subagents for trivial tasks that you can complete yourself" | In `LEAD`. |
| Contents of a subagent brief | A: "Each subagent needs an objective, an output format, guidance on the tools and sources to use, and clear task boundaries." C adds "Relevant background context". | `run_subagent` takes a structured brief: `objective`, `background`, `output_format`, `tools_and_sources`, `boundaries`. The prompt explains why (A: "agents duplicate work, leave gaps, or fail to find necessary information"). |
| Subagents in parallel, synchronous | A: "the lead agent spins up 3-5 subagents in parallel rather than serially"; "our lead agents execute subagents synchronously, waiting for each set of subagents to complete before proceeding" | Several `run_subagent` calls in one lead turn run concurrently (harness `ctx.parallel`), and the lead's next turn starts only after all of them return. The prompt says "typically 3 to 5 at once". |
| Dependent work first | C (lead): "when other tasks will depend on results from one specific task, always create a subagent to address that blocking task first" | In `LEAD`. |
| Subagent: own context, plans, evaluates results, starts broad | A: "operating in parallel with their own context windows"; "Subagents also plan, then use interleaved thinking after tool results to evaluate quality, identify gaps, and refine their next query"; "Start wide, then narrow down"; "the subagents use 3+ tools in parallel" | Each subagent is a fresh `ctx.agent` that receives only the brief. The `SUBAGENT` prompt says to plan, start broad then narrow, run tool calls in parallel, and evaluate each result. |
| Subagent tool-call budget | C (subagent): "simpler tasks ... under 5 tool calls, medium tasks ... 5 tool calls, hard tasks ... about 10 tool calls, and very difficult or multi-part tasks ... up to 15 tool calls" | In `SUBAGENT`, as a prompt instruction only (see section 4). |
| Subagents return condensed findings | A: "before condensing the most important tokens for the lead research agent"; C (subagent): "provide your detailed, condensed, complete, accurate report"; "include the conflicting information in your final task report" | `SUBAGENT` asks for a condensed, information-dense report in the brief's output format, with uncertain or conflicting points flagged. |
| Outputs to a filesystem, lightweight references back | A (Appendix): "Subagents call tools to store their work in external systems, then pass lightweight references back to the coordinator ... works particularly well for structured outputs like code" | Subagents write files to the shared working directory and report file names (both prompts). |
| Lead synthesises, may spawn more rounds or refine | A: "The LeadResearcher synthesizes these results and decides whether more research is needed—if so, it can create additional subagents or refine its strategy." | The lead is a normal tool loop, so it can call `run_subagent` again in later turns. |
| Stopping | A: "Once sufficient information is gathered, the system exits the research loop"; C (lead): "when you have reached the point where further research has diminishing returns ... STOP FURTHER RESEARCH" | The lead stops calling tools and writes its final message. Hard caps: `MAX_SUBAGENTS` and the harness's per-agent turn limit. |
| Lead writes the final output itself | C (lead): "NEVER create a subagent to generate the final report - YOU write and craft this final research report yourself" | In `LEAD`. The lead's final message is returned as the answer. |
| CitationAgent | A: "passes all findings to a CitationAgent, which processes the documents and research report to identify specific locations for citations. This ensures all claims are properly attributed to their sources." | Omitted (see section 4). |
| Orchestrator-workers definition | B: "subtasks aren't pre-defined, but determined by the orchestrator based on the specific input." | Nothing in the code decomposes the task. The lead decides every subtask. |

## 3. Parameters

| parameter | value used | origin |
|---|---|---|
| Max subagents per run | 20 | C (lead): "Never create more than 20 subagents unless strictly necessary". Enforced in code as a hard cap, which is our choice; C states it only as a prompt rule. |
| Subagents per parallel batch | prompt says "typically 3 to 5" | A ("3-5 subagents in parallel"). Concurrency is limited by the harness's `max_parallel` = 6. |
| Effort-scaling numbers (1 agent / 3-10 calls; 2-4 / 10-15; >10) | as in the source | A |
| Subagent tool-call budget (<5 / 5 / ~10 / up to 15) | prompt only | C |
| Number of research rounds | no fixed number; the lead decides | A gives no number. Bounded by the harness turn limit (40 turns per agent) and the subagent cap. |
| Memory location | `.swarm/memory.md` | Our choice. The source does not say how Memory is stored. |
| Brief field `background` | included | C ("Relevant background context"). A's list has four elements. |

## 4. Deviations and omissions

- **CitationAgent left out.** It is research-specific. In C it may not change the report ("keep all content 100% identical, only add citations"), so its only effect is to attach source citations. The benchmark tasks need an answer in a fixed format, and citations would add nothing a grader uses and could break that format. Because the step changes no content, no task-general equivalent carries over its purpose.
- **Web search and internal tools (Slack, Drive, and so on) replaced** by the harness tools (list/read/write files, run Python). Prompt guidance about search queries and source quality is reworded as general advice: start broad then narrow, evaluate each result, and flag anything uncertain.
- **Context truncation at 200,000 tokens is not reproduced.** The harness does not truncate. Memory is kept because the source describes it, but in this harness the lead seldom needs to read it back.
- **Spawning fresh subagents when context limits approach (A Appendix) is not implemented.** The harness gives no signal that the context is filling.
- **Subagent tool-call limit (C: "limit of 20 tool calls ... the subagent will be terminated") is not enforced.** The harness's 40-turn limit per agent applies instead, and the budget appears only in the prompt.
- **Shared working directory.** Subagents work in one directory with no forks, matching A's "filesystem" artifacts. To avoid clashes, the prompt asks the lead to say in each brief which files a subagent may change. This is our wording; the source's own term is "clear task boundaries".
- **Benchmark adapter.** The lead's final message is the answer in the task's format, not a Markdown research report submitted through `complete_task`.
- **One model for every agent.** A used Claude Opus 4 as lead with Claude Sonnet 4 subagents. Benchmark rules require one model and effort for all agents.
- Prompts are paraphrased from A and C and shortened. Harmful-research guardrails, date injection and internal-tool instructions from C are left out because they are domain-specific.

## 5. Results and limits the source reports (A)

- "a multi-agent system with Claude Opus 4 as the lead agent and Claude Sonnet 4 subagents outperformed single-agent Claude Opus 4 by 90.2% on our internal research eval."
- "three factors explained 95% of the performance variance in the BrowseComp evaluation ... token usage by itself explains 80% of the variance, with the number of tool calls and the model choice as the two other explanatory factors."
- "agents typically use about 4× more tokens than chat interactions, and multi-agent systems use about 15× more tokens than chats."
- "These changes cut research time by up to 90% for complex queries"
- "This process for improving tool ergonomics resulted in a 40% decrease in task completion time for future agents using the new description"
- Limits: "some domains that require all agents to share the same context or involve many dependencies between agents are not a good fit for multi-agent systems today. For instance, most coding tasks involve fewer truly parallelizable tasks than research"; "Early agents made errors like spawning 50 subagents for simple queries"; synchronous execution means "the lead agent can't steer subagents, subagents can't coordinate, and the entire system can be blocked while waiting for a single subagent to finish searching."

All quotes are from https://www.anthropic.com/engineering/multi-agent-research-system.

## 6. What I could not verify

- Whether the GitHub cookbook prompts (C) are exactly the prompts the production system used. A calls them "example prompts from our system".
- How Memory is implemented in production (tool interface, storage) and whether subagents can read it. A says only that the lead saves its plan there.
- The exact production values for subagent caps and tool-call limits. The only numbers are the prompt numbers quoted above.

## Published-benchmark runs (2026-12-16)

The benchmark runs in [docs/RESULTS.md](../../docs/RESULTS.md) use the cookbook prompts (C) verbatim: `research_lead_agent.md` for the lead and `research_subagent.md` for the subagents. Every agent runs on the same model, and the lead and its subagents use web search and fetch. The tool names in the prompts are mapped to Claude Code's in one appended note. The CitationAgent pass isn't run, because it adds citations without changing the answer. See `benchmarks/browsecomp/bc_run.py`.
