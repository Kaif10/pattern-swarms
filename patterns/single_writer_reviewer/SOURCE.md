# single_writer_reviewer: sources

Sources (both by Walden Yan, Cognition):
- A: "Don't Build Multi-Agents", 2025.06.12, https://cognition.com/blog/dont-build-multi-agents
- B: "Multi-Agents: What's Actually Working", 2026.04.22, https://cognition.com/blog/multi-agents-working

Both pages were downloaded raw with `curl -sL` (server-rendered HTML, full article text present). Tags were stripped
locally with Python's html.parser. All quotes below are exact text from those local copies; diagrams in the posts
are images and were not read.

## 1. Summary

Cognition (makers of Devin) argue in A that agents which act in parallel make conflicting implicit decisions
("Share context, and share full agent traces, not just individual messages" and "Actions carry implicit decisions, and conflicting decisions carry bad results"). A recommends a single-threaded
linear agent. It holds up Claude Code's subagents, which answer well-defined questions one at a time and don't write
code, as an example consistent with that. In B they report "a narrower class of patterns" that work: "setups where
multiple agents contribute intelligence to a task while writes stay single-threaded". The worked example is the
code-review loop:
- Devin writes and Devin Review reviews.
- The reviewer has a completely clean context and looks only at the diff, without the spec.
- Devin uses its broader context to filter the bugs that come back.
- The two "natively iterate against one another".

B also describes a "Smart Friend" tool, where a primary model consults a stronger or different model. It also
describes a manager/child delegation setup as a look ahead.

## 2. Mechanisms

| mechanism | source evidence (exact) | how pattern.py implements it |
|---|---|---|
| One agent owns all writes; others contribute intelligence | B: "setups where multiple agents contribute intelligence to a task while writes stay single-threaded"; "multi-agent systems work best today when writes stay single-threaded and the additional agents contribute intelligence rather than actions." | Only `writer` gets `ctx.tools()` (write_file, run_python on the real workspace). Helpers and reviewers get list_files and read_file only, so the invariant is enforced in code. |
| Writer is one continuous agent | A: "The simplest way to follow the principles is to just use a single-threaded linear agent:" / "Here, the context is continuous." | One `writer` conversation throughout. Filtering and fixing are `send`s to it. |
| Read-only helper subagents | B: "most multi-agent setups in the world are limited to “readonly” subagents, like web search subagents and code search subagents." A: "the subtask agent is usually only tasked with answering a question, not writing any code." | `investigate(question)` tool. A fresh agent with only list_files and read_file answers it and returns only its final message. |
| Helper lacks the main agent's context; its benefit is offloading investigation | A: "The subtask agent lacks context from the main agent that would otherwise be needed to do anything beyond answering a well-defined question." / "The benefit of having a subagent in this case is that all the subagent’s investigative work does not need to remain in the history of the main agent, allowing for longer traces before running out of context." | The helper starts with nothing but the writer's question. The writer prompt tells it to ask well-defined questions and states the benefit. |
| No parallel work with or between subagents | A: "it never does work in parallel with the subtask agent" / "And if they were to run multiple parallel subagents, they might give conflicting responses, resulting in the reliability issues we saw with our earlier examples of agents." | `investigate` blocks the writer, and a lock makes helpers run one at a time even when called together in one turn. |
| Reviewer shares no context with the coder | B: "we found this technique to work best when the coding and review agents do not share any context beforehand." / "The review agent having a completely clean context also helps it go deeper into areas the original coding agent may not." | A new `reviewer-N` agent per round. It receives none of the writer's messages. |
| Reviewer sees the diff, not the spec, and rediscovers context from the code | B: "it is forced to reason backward from the implementation without the spec, and can openly question things which the original agent might have overlooked due to errors in user instruction (ex. a user telling the agent to implement an insecure pattern)." / "The dedicated review agent gets to skip this extraneous context, only look at the diff, and re-discover any context it needs as it reads the code from scratch." | The reviewer gets a unified diff against the snapshot taken before the writer started, plus the final answer (adapter, section 4). It does not get the task. It can read files. Its prompt invites questioning choices the original agent may have been told to make. |
| What the reviewer looks for | B: "roughly 58% are severe (logic errors, missing edge cases, security vulnerabilities)" | The prompt names "logic errors and missing edge cases". Security vulnerabilities was dropped as code-specific. |
| Coder filters findings with its broader context and dedicated prompting | B: "does Devin properly use its broader context of user instructions, decisions, etc. to filter the bugs that come back from Devin Review? This is key to preventing looping, disobeying the user, doing work that is out of scope, and so on. We found that with some dedicated prompting, models today can make reasonable judgment calls here" | `FILTER` prompt to the writer, paraphrasing these purposes, with a keep/reject decision per finding. A `FIX` message follows. |
| Iterate review cycles | B: "Often the system will loop through multiple code-review cycles, finding new bugs each time (which isn't always great since it can take a while). Today, we make Devin and Devin Review natively iterate against one another, so that most bugs are already resolved by the time a human opens the PR." | Review, filter and fix repeat until the reviewer finds nothing or the writer keeps nothing. Safety cap MAX_ROUNDS. |

## 3. Parameters

| parameter | value | source or our choice |
|---|---|---|
| MAX_ROUNDS | 3 | Safety cap, our choice. The source loops with no stated limit and notes "it can take a while". |
| Stop when reviewer finds nothing | yes | Our choice (no remaining bugs). |
| Stop when writer keeps nothing | yes | Our choice. B says filtering is "key to preventing looping". Re-reviewing an unchanged result would repeat rejected findings. |
| Fresh reviewer each round | yes | Our choice. The raw text says nothing about whether the reviewer persists across cycles. Only "do not share any context beforehand" is stated. |
| MAX_HELPERS | 8 | Safety cap, our choice. Not specified. |
| Helpers sequential | yes | From A (see the table above). |
| Helper tools | list_files, read_file | From B's "“readonly” subagents" and A's "not writing any code". Whether helpers run code is not stated, so no run_python. |
| Reviewer tools | list_files, read_file | Our choice. B has the reviewer "only look at the diff" and read "the code from scratch". The full text never says it runs code or tests, so no fork-bound run_python. ("running commands" appears only as part of the coding agent's accumulated context.) |
| Diff size limit | 20,000 chars | Our choice. Matches the harness tool-output limit. |
| Findings schema | {problem, evidence} | Our choice. Not specified. |

## 4. Deviations and omissions

- **Final answer passed to the reviewer (benchmark adapter).** B's reviewer looks "only" at the diff. Answer-only
  task families produce no diff, so the reviewer also gets the writer's final answer as part of "the
  implementation". The task (the spec) is still withheld.
- **Writer restates the final answer after fixing (benchmark adapter).** This ensures the run ends in the format the
  task asks for.
- **Filtering is two prompts (decide, then fix).** B says only "some dedicated prompting". The split lets the loop
  know whether anything was kept.
- **Domain mappings.**
  - The PR diff maps to a unified diff of the workspace.
  - B's "code search subagents" map to read-only file-reading helpers.
  - Web search and Deepwiki subagents are omitted: there is no such capability in the harness.
  - Human involvement is omitted: "interesting interactions between the two agents and humans", "by the time a human
    opens the PR".
  - The "communication bridge" infrastructure is omitted. Its stated purpose, filtering by the coder, is
    implemented.
- **The current product's reviewer has memory; ours does not (checked 2026-12-23).** Devin's docs now say that on a new
  push the reviewer "carries earlier findings forward and checks whether the new commits fixed them"
  (https://docs.devin.ai/work-with-devin/devin-review). Ours is a fresh reviewer every round, following the
  clean-context design in B.
- **Smart Friend: omitted (one-model rule).** B: "The two patterns above share a structure: one writer, augmented by
  other agents contributing intelligence around it." So it belongs to the same family, but it is a separate
  experiment from the review loop. Its mechanism depends on different models. It was built as "offering the
  smarter/expansive model as a “smart friend” tool that the primary/smaller model could make a call out to". Where it
  worked ("Claude and GPT together"), "The delegation logic becomes a capability router rather than a difficulty
  escalator." With one model and one effort level, neither purpose carries over. The review loop doesn't depend on
  it, but a full benchmark of B's "one writer, augmented" family would need a multi-model allowance.
- **Manager/child: omitted (separate pattern).** It sits under "Looking Ahead: Higher-Level Delegation" and asks
  "whether this extends to agents owning larger scope". "A manager Devin can break a larger task into pieces, spawn
  child Devins to work on them". B also says: "The practical shape is map-reduce-and-manage: a manager splits work,
  children execute, the manager synthesizes and reports back." Children that execute are writers, which is a
  different architecture from one writer.
- **Context compression: omitted.** A presents it as optional: "the simple architecture will get you very far, but
  for those who have truly long-duration tasks, and are willing to put in the effort, you can do even better ...
  This is hard to get right." Benchmark agents are capped at 40 turns, and the harness has no hook inside an agent's
  loop to compress history.

## 5. Results and limits the sources report

From B, https://cognition.com/blog/multi-agents-working:
- "even on PRs written by Devin, Devin Review catches an average of 2 bugs per PR, of which roughly 58% are severe
  (logic errors, missing edge cases, security vulnerabilities)."
- "Often the system will loop through multiple code-review cycles, finding new bugs each time (which isn't always
  great since it can take a while)."
- "Takeaways: clean context leads to a notable improvement in capabilities when using a generator-verifier loop. But
  clear communication and synthesis with the overall context is important for a cohesive experience."
- "We should be upfront: SWE 1.5 was not good enough at being the primary model for this setup to really work."
- "Takeaways: smart-friend works today when both models are strong."
- "The open problems are all communication problems."

From A, https://cognition.com/blog/dont-build-multi-agents:
- "it is evident that in 2025, running multiple agents in collaboration only results in fragile systems."

## 6. Could not verify

- Whether Devin Review or Claude Code subagents execute code or tests. Neither post says.
- Whether the review agent persists across cycles. Neither post says.
- Cognition's actual filtering prompt, or any cap on cycles. Neither post gives them.
- Whether the coder fixes kept findings before the next review. This is implied by "natively iterate against one
  another" and "finding new bugs each time" but not stated.
- The diagrams in A (images) were not inspected.
