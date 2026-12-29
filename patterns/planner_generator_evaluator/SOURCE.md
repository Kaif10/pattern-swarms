# planner_generator_evaluator: source notes

Primary source: Prithvi Rajasekaran (Anthropic Labs team), "Harness design for long-running application development", Anthropic Engineering, published Mar 24, 2026. https://www.anthropic.com/engineering/harness-design-long-running-apps
The full page HTML was downloaded with curl and converted to text; every quote below is from that text.

## 1. Summary

Rajasekaran describes a GAN-inspired "three-agent architecture—planner, generator, and evaluator" for multi-hour autonomous app building. A planner expands a short prompt into an ambitious, high-level spec. A generator builds it. A separate evaluator, tuned to be sceptical, exercises the running app and grades it on criteria that each have a hard threshold. If any criterion falls below its threshold, the generator gets detailed feedback and builds again. The first version (Opus 4.5) split the build into sprints. Before each sprint the generator and evaluator negotiated a "sprint contract" through files, and the evaluator graded every sprint. The later version (Opus 4.6) removed sprints and moved the evaluator to a single pass at the end of each build. Its reported run went through three build/QA rounds. **pattern.py implements the later version.** It has no sprints and therefore no sprint contracts.

### Which version, and why

The article presents the later harness as an improvement on the first: same structure, less cost, no loss of quality.
- "The first set of harness results was encouraging, but it was also bulky, slow, and expensive. The logical next step was to find ways to simplify the harness without degrading its performance."
- "I started by removing the sprint construct entirely. ... Given the improvements in Opus 4.6, there was good reason to believe that the model could natively handle the job without this sort of decomposition."
- "With the sprint construct removed, I moved the evaluator to a single pass at the end of the run rather than grading per sprint."
- Its results appear under "Results from the updated harness" and in a table labelled "Total V2 Harness". The closing advice is to re-examine a harness whenever a new model lands, "stripping away pieces that are no longer load-bearing".

The sprint contract was defined per sprint ("Before each sprint, the generator and evaluator negotiated a sprint contract"). The article never says that a contract survived once sprints were removed, so none is implemented.

## 2. Mechanisms

| mechanism | source evidence | how pattern.py implements it |
|---|---|---|
| Three agents: planner, generator, evaluator | "a three-agent architecture—planner, generator, and evaluator"; V2: "I kept both the planner and evaluator" | `planner`, `generator` and `evaluator` agents, all from `ctx.agent` |
| Planner expands the prompt into a full spec | "took a simple 1-4 sentence prompt and expanded it into a full product spec" | The planner's final message is the spec. It is written with the task to `.swarm/spec.md` |
| Planner: ambitious scope, high level, no granular details | "prompted it to be ambitious about scope and to stay focused on product context and high level technical design rather than detailed technical implementation ... errors in the spec would cascade"; "constrain the agents on the deliverables to be produced and let them figure out the path" | Paraphrased in the PLANNER prompt |
| No sprints; the generator builds the whole spec in one go | "removing the sprint construct entirely"; "ran coherently for over two hours without the sprint decomposition" | One `generator.send` per build round, covering the whole spec |
| One continuous session per agent, with no context resets | "The agents were run as one continuous session across the whole build" | The generator and the evaluator each keep one Agent object (one conversation) for the whole run |
| Generator checks its own work before QA | "instructed to self-evaluate its work at the end of each sprint before handing off to QA" (V1). The article does not say whether V2 kept this instruction. Its V2 logs mention the generator "testing it before handing off to QA", but "it" there refers to the in-app agent | GENERATOR prompt: evaluate your own work before handing off to QA |
| Evaluator makes a single pass at the end of each build | "moved the evaluator to a single pass at the end of the run rather than grading per sprint" | One evaluator grading call after each build round |
| Evaluator exercises the deliverable as a user would | "used the Playwright MCP to click through the running application the way a user would, testing UI features, API endpoints, and database states" | Mapped to the task-general tools: the evaluator gets list_files, read_file and run_python (no write_file) and is told to run, inspect, recompute and probe edge cases |
| Graded on bugs found plus criteria with hard thresholds; one failure fails the round | "graded each sprint against both the bugs it had found and a set of criteria ... Each criterion had a hard threshold, and if any one fell below it, the sprint failed and the generator got detailed feedback" | GRADE schema: `bugs`, a 1-10 score per criterion, `feedback`. The round fails if any criterion scores below THRESHOLD or is not graded |
| Criteria | "product depth, functionality, visual design, and code quality" | `product depth` and `functionality` kept. The other two are dropped (see section 4) |
| Generator knows the criteria | Frontend experiment: "four grading criteria that I gave to both the generator and evaluator agents in their prompts". The full-stack criteria were "modeled on the frontend experiment" | The criteria and thresholds appear in the GENERATOR prompt. This carries over an inference from the frontend experiment |
| Sceptical evaluator, tuned against known failure modes | "tuning a standalone evaluator to be skeptical"; "identify legitimate issues, then talk itself into deciding they weren't a big deal and approve the work anyway. It also tended to test superficially, rather than probing edge cases" | Both failure modes are named in the EVALUATOR prompt, with an instruction to avoid them |
| Actionable findings | "the evaluator's findings were specific enough to act on without extra investigation" | EVALUATOR prompt: say what fails, how it was observed and where |
| Communication through files | "Communication was handled via files: one agent would write a file, another agent would read it and respond" (stated for V1) | Spec, build handoffs and QA reports are files under `.swarm/`. Each agent is given only the file path and reads the file with read_file |
| Repeated build/QA rounds | V2 table: "Build (Round 1) ... QA (Round 1) ... Build (Round 3) ... QA (Round 3)" | A loop of up to MAX_ROUNDS = 3 build + QA rounds. It stops early when every criterion passes |
| Final answer | Not in the source | **Benchmark adapter**: after the loop, the generator is asked for the final answer in the task's format |

## 3. Parameters

| parameter | value used | from source, or "our choice" and why |
|---|---|---|
| Build/QA rounds | at most 3 | From source: the reported V2 run used 3 builds and 3 QAs. The source gives no stopping rule. The cap is also our safety cap |
| Early stop | when every criterion is at or above the threshold | Our reading of "if any one fell below it, the sprint failed and the generator got detailed feedback": a round that passes needs no more feedback |
| Score scale | 1-10 per criterion | Our choice. The source mentions scores and "detailed score breakdowns" but gives no scale |
| Threshold | 7/10 for every criterion | Our choice. The source says "Each criterion had a hard threshold" but gives no values |
| Criteria | product depth, functionality | (In the published SWE-bench runs, a grade spelled `product_depth` was wrongly read as missing; see docs/RESULTS.md. Fixed on 2026-12-29.) From source (two of the four). Our one-line definitions paraphrase the source's purpose for them: catching stubbed or "display-only" features, and bugs found by actually using the work |
| Planner tools | list_files, read_file | Our choice, so the planner can see the task's input files. The source gave its planner a frontend design skill |
| Evaluator tools | list_files, read_file, run_python | Our choice, as the closest task-general stand-in for Playwright. write_file is withheld because the evaluator only reports |
| Generator tools | all four standard tools | Harness standard |
| Who writes the coordination files | the harness writes each agent's final message to `.swarm/...` | Our choice (see section 4) |

## 4. Deviations and omissions

- **Sprints and sprint contracts are not implemented.** They belong to the V1 harness, which the article replaced (section 1). A V1 implementation would need per-sprint contracts negotiated "until they agreed" through files, plus per-sprint grading.
- **The harness, not the agent, writes the coordination files.** The planner's spec, the generator's handoff and the evaluator's graded report are written to `.swarm/` by the pattern code. The evaluator's report has to be structured for the code to check thresholds, and writing the files this way guarantees they exist. The receiving agent still gets only the file path and has to read the file. Reason: reliability and parsing, not a hard harness limit.
- **The generator's handoff note** (`.swarm/build_round_N.md`) is our choice. The source does not describe what the generator writes when it hands off to QA. A note is needed because, on non-code tasks, the deliverable may exist only as text.
- **Playwright testing of a live app** is mapped to run_python plus file reads (domain-specific).
- **Visual design and code quality criteria are dropped.** They do not apply to every task family (puzzles, document QA, data analysis). The frontend criteria (design quality, originality, craft) are dropped for the same reason.
- **The evaluator was not calibrated with few-shot examples** ("calibrated the evaluator using few-shot examples with detailed score breakdowns", described for the frontend experiment). Task-general examples would have to be invented.
- **The evaluator prompt was not tuned through repeated rounds of reading logs** ("several rounds of this development loop"). We can only state the failure modes the source names. Reason: budget and scope.
- **Omitted as domain-specific:** the planner weaving AI features into specs, the frontend design skill, the React/Vite/FastAPI/SQLite stack, git, and the generator building in-app agents.
- **The generator's "refine or pivot" decision after each evaluation** comes from the frontend experiment only. It is omitted.
- **Automatic compaction (Claude Agent SDK)** is not available. Each agent keeps its full conversation, bounded by the harness's max_turns and token budget.
- **Scale:** the source's runs took hours (V2: "3 hr 50 min"). Here there are up to 3 rounds, each bounded by the harness's per-agent turn limit.
- **Benchmark adapter:** the final-answer step.

### Changes from the earlier draft of pattern.py

- Switched from the V1 sprint harness to V2. This removes the sprint list, per-sprint contracts, negotiation and per-sprint fresh evaluators.
- Boolean per-criterion pass/fail is replaced with a score per criterion against a hard threshold.
- Source criteria are restored where they carry over (product depth, functionality).
- Coordination now goes through files under `.swarm/` (the draft wrote to `sprint_contract/` and relayed text in prompts).
- Build/QA rounds are capped at 3 (source's reported number) instead of 3 sprints x 3 builds.
- The final step no longer asks the generator to "resolve what you can". It only asks for the answer (benchmark adapter).
- One evaluator session for the whole run ("agents were run as one continuous session").
- Unsourced planner instructions are removed ("exact form the final answer must take", "most tasks are a single sprint").

## 5. Results and limits reported by the source

All from https://www.anthropic.com/engineering/harness-design-long-running-apps
- V1, Opus 4.5, retro game maker. Solo: "20 min" / "$9"; Full harness: "6 hr" / "$200". "The harness was over 20x more expensive, but the difference in output quality was immediately apparent."
- "the planner step expanded that prompt into a 16-feature spec spread across ten sprints."
- "Sprint 3 alone had 27 criteria covering the level editor"
- V2, DAW: "The run was still lengthy and expensive, at about 4 hours and $124 in token costs." Table: Planner "4.7 min" "$0.46"; Build (Round 1) "2 hr 7 min" "$71.08"; QA (Round 1) "8.8 min" "$3.24"; Build (Round 2) "1 hr 2 min" "$36.89"; QA (Round 2) "6.8 min" "$3.09"; Build (Round 3) "10.9 min" "$5.88"; QA (Round 3) "9.6 min" "$4.06"; "Total V2 Harness" "3 hr 50 min" "$124.70".
- Limits: "Out of the box, Claude is a poor QA agent." "Even then, the harness output showed the limits of the model's QAing capabilities: small layout issues, interactions that felt unintuitive in places, and undiscovered bugs in more deeply nested features that the evaluator hadn't exercised thoroughly."
- "the evaluator is not a fixed yes-or-no decision. It is worth the cost when the task sits beyond what the current model does reliably solo."
- "for tasks within that boundary, the evaluator became unnecessary overhead."
- Frontend: "I ran 5 to 15 iterations per generation"; "Full runs stretched up to four hours."
- No quantitative benchmark scores are reported. Quality judgements are the author's own inspection.

## 6. What could not be verified

- Whether V2 kept any form of contract or negotiation. The article does not say.
- Whether V2 ended its build/QA loop when QA passed, or after a fixed number of rounds. The single reported run shows 3 rounds without saying why it stopped.
- The threshold values, the score scale, and the exact V2 criteria. V2 feedback mentions "Feature Completeness" and "design fidelity". V1 lists four criteria.
- Whether the generator saw the full-stack criteria in its prompt (stated only for the frontend experiment).
- The exact planner, generator and evaluator prompts. The article does not publish them, so ours are paraphrases of what it describes.
- Whether the evaluator kept one session across QA rounds or started fresh each round. We went with the article's general statement that agents ran as one continuous session.
