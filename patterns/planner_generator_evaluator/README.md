# Planner, generator, evaluator (Anthropic long-running app harness)

> A planner turns the task into an ambitious high-level spec, a generator builds the whole spec in one continuous session, and a separate, sceptical evaluator tests the result and scores each criterion against a hard threshold; any score below the threshold sends the work back for another build.

| | |
|---|---|
| **Built by** | Prithvi Rajasekaran (Anthropic Labs team) |
| **Primary source** | [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps) (Anthropic Engineering, Mar 24 2026) |
| **Published evidence** | Case studies (app builds judged by the author's own inspection); no quantitative benchmark scores |
| **Implementation** | [`pattern.py`](pattern.py) |
| **Provenance** | [`SOURCE.md`](SOURCE.md) |
| **Agents in a run** | 3: one `planner`, one `generator`, one `evaluator`. Each is created once; the generator and evaluator keep their conversation across all rounds. |
| **Runs agents in parallel?** | No. The agents take turns: planner, then generator and evaluator alternating for up to 3 rounds, then the generator again. (Within one agent's turn the harness runs that turn's tool calls concurrently, as in every pattern.) |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of Planner, generator, evaluator (Anthropic), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The planner expands the task into an ambitious, high-level spec, written to a file.
2. The generator reads the spec and builds the whole thing in one session, checking its own work as it goes.
3. It hands off to QA through a file.
4. The evaluator exercises the work itself: runs it, recomputes it, probes edge cases.
5. It lists the bugs it found and scores each criterion from 1 to 10. Every criterion has a hard threshold of 7.
6. Any criterion below 7, or ungraded, fails the round. The generator reads the QA file and builds again. At most 3 rounds.
7. When every criterion passes, or the rounds run out, the generator gives the final answer (benchmark adapter).

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz planner_generator_evaluator`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

The source describes a GAN-inspired "three-agent architecture—planner, generator, and evaluator" for autonomous app building that runs for hours ([source](https://www.anthropic.com/engineering/harness-design-long-running-apps)). As in a GAN, producing the work and judging it are given to different agents. A planner "took a simple 1-4 sentence prompt and expanded it into a full product spec", a generator builds it, and an evaluator exercises the built app and grades it. "Each criterion had a hard threshold, and if any one fell below it, the sprint failed and the generator got detailed feedback."

Why a separate, sceptical evaluator: the author reports that "Out of the box, Claude is a poor QA agent." The evaluator tended to "identify legitimate issues, then talk itself into deciding they weren't a big deal and approve the work anyway. It also tended to test superficially, rather than probing edge cases." The fix was "tuning a standalone evaluator to be skeptical" and making its findings "specific enough to act on without extra investigation" (all quotes as recorded in [SOURCE.md](SOURCE.md)).

## Two versions in the source

The article describes two harnesses with the same three agents.

| | Earlier version (sprint contract) | Later version (simplified, "V2") |
|---|---|---|
| Model | Opus 4.5 | Opus 4.6 |
| Decomposition | Spec split into sprints ("a 16-feature spec spread across ten sprints") | "removing the sprint construct entirely"; the generator builds the whole spec |
| Contract | "Before each sprint, the generator and evaluator negotiated a sprint contract", through files | None described |
| Evaluator | Graded every sprint ("Sprint 3 alone had 27 criteria covering the level editor") | "a single pass at the end of the run rather than grading per sprint" |
| Reported run | Retro game maker: full harness "6 hr" / "$200" vs. solo "20 min" / "$9" | Digital audio workstation: three build/QA rounds, "Total V2 Harness" "3 hr 50 min" / "$124.70" |

**This folder implements the later version.** The folder used to be called `sprint_contract`, but per-sprint contracts belong only to the earlier harness. The article presents V2 as the simplification of V1: "The first set of harness results was encouraging, but it was also bulky, slow, and expensive. The logical next step was to find ways to simplify the harness without degrading its performance." It removed sprints because "Given the improvements in Opus 4.6, there was good reason to believe that the model could natively handle the job without this sort of decomposition." Since the contract was defined per sprint and the article never says one survived, none is implemented ([SOURCE.md, section 1](SOURCE.md)).

## Architecture

```mermaid
flowchart TD
    T["Task"] --> P["Planner<br/>list_files, read_file"]
    P -- "final message is the spec" --> S[".swarm/spec.md<br/>task plus spec<br/>written by the harness"]
    S --> G["Generator<br/>all four tools<br/>one session for the run"]
    G -- "build, self-check" --> W["Working directory"]
    G -- "handoff to QA" --> B[".swarm/build_round_N.md"]
    B --> E["Evaluator<br/>no write_file<br/>one session for the run"]
    E -- "run, inspect, recompute" --> W
    E -- "GRADE JSON<br/>bugs, scores, feedback" --> H["Harness<br/>_failed_criteria"]
    H --> Q[".swarm/qa_round_N.md<br/>PASS or FAIL"]
    Q --> D{"Any criterion below 7/10<br/>and fewer than 3 rounds?"}
    D -- "yes: read the QA file and fix" --> G
    D -- "no" --> F["Generator gives the final answer<br/>benchmark adapter"]
```

Agents never see each other's conversations. Every handoff is a file under `.swarm/` that the harness writes from an agent's final message; the next agent is told only the path and reads it with `read_file`.

## How a run works

1. **Plan.** [`run`](pattern.py#L88) creates the `planner` with the [`PLANNER`](pattern.py#L30) prompt and only `list_files` and `read_file` ([L89-L90](pattern.py#L89-L90)). It receives the task and is told to be ambitious about scope and to stay at the level of deliverables and high-level approach, because a wrong granular detail "cascades into everything built from the spec". Its final message is the spec.
2. **Write the spec file.** The harness writes the task and the spec to [`SPEC_FILE`](pattern.py#L64) (`.swarm/spec.md`).
3. **Create the other two agents.** The `generator` gets the [`GENERATOR`](pattern.py#L38) prompt and the four standard tools (`list_files`, `read_file`, `write_file`, `run_python`). The `evaluator` gets the [`EVALUATOR`](pattern.py#L46) prompt and every standard tool except `write_file` ([L93-L94](pattern.py#L93-L94)). Both objects live for the whole run, so each keeps one continuous conversation.
4. **Build (round N).** The generator is sent a prompt pointing at a file: in round 1 the spec, in later rounds the previous QA report ([L96-L98](pattern.py#L96-L98), [L112](pattern.py#L112)). Its prompt lists the [`CRITERIA`](pattern.py#L19), the 1-10 scale and the threshold of 7, and asks it to evaluate and fix its own work before handing off. Its final message is the handoff (what it built, where, how to check it); the harness writes it to `.swarm/build_round_N.md`.
5. **QA (round N).** The evaluator is asked, via `ask_json` with the [`GRADE`](pattern.py#L58) schema, to read the handoff (and, in round 1 only, the spec path), test the work in the working directory and grade it. GRADE has `bugs` (list of strings), `scores` (criterion, integer score, reason) and `feedback`. The prompt asks for 1-10 scores, sceptical grading, and findings that say what fails, how it was observed and where.
6. **Check the threshold.** [`_failed_criteria`](pattern.py#L77) matches criterion names case-insensitively and returns every criterion in `CRITERIA` scoring below [`THRESHOLD`](pattern.py#L25) (7). A criterion the evaluator did not grade, or graded with a non-integer, counts as 0 and fails.
7. **Write the QA file.** [`_qa_file_text`](pattern.py#L67) writes `.swarm/qa_round_N.md` with a PASS or FAIL verdict naming the failed criteria, the scores with reasons, the bugs and the feedback.
8. **Loop or stop.** If nothing failed, the loop ends. Otherwise the generator's next prompt is "QA failed build round N. The evaluator's findings are in .swarm/qa_round_N.md. Read them and fix the work." The loop runs at most [`MAX_ROUNDS`](pattern.py#L26) (3) build + QA rounds.
9. **Final answer.** Whether the last round passed or not, the generator is asked for "the final answer to the task now, in exactly the format the task asks for" ([L115](pattern.py#L115)). That reply is the run's answer. This step is a benchmark adapter, not part of the source.

Harness limits apply to every agent conversation: 40 turns per `send` (`max_turns`) and a run-wide token budget (`budget_tokens` = 2,000,000), both in [`core.py`](../../src/swarmbench/core.py).

## A run in sequence

```mermaid
sequenceDiagram
    participant H as Harness
    participant P as Planner
    participant G as Generator
    participant E as Evaluator
    participant F as Swarm files
    participant W as Working directory
    H->>P: task
    P->>W: list_files, read_file
    P-->>H: spec
    H->>F: write spec.md with task and spec
    loop build and QA round N, at most 3
        H->>G: round 1 read spec.md, later rounds read qa_round file
        G->>F: read_file
        G->>W: build the work, check it, fix it
        G-->>H: handoff to QA
        H->>F: write build_round_N.md
        H->>E: grade build round N
        E->>F: read handoff, and spec in round 1
        E->>W: run, inspect, recompute, probe edge cases
        E-->>H: GRADE JSON with bugs, scores, feedback
        H->>F: write qa_round_N.md with verdict
        alt every criterion at or above 7
            H->>H: leave the loop
        else any criterion below 7 or ungraded
            H->>H: point the generator at qa_round_N.md
        end
    end
    H->>G: give the final answer in the task's format
    G-->>H: final answer
```

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Planner | The task and the working directory | `list_files`, `read_file` | Write files or run code; see anything after it hands over the spec |
| Generator | The spec file, QA reports, the working directory, and its own conversation across all rounds | `list_files`, `read_file`, `write_file`, `run_python` | See the evaluator's conversation; decide when the loop ends |
| Evaluator | The spec file, build handoffs, the working directory, and its own conversation across all rounds | `list_files`, `read_file`, `run_python` | Use `write_file`; decide pass or fail itself (the harness applies the threshold to its scores); see the generator's conversation |

Note that `run_python` can itself write files, so "the evaluator does not fix anything" rests on its prompt, not on a hard restriction.

## What makes it different

- **Versus the [single-agent baseline](../single_agent/pattern.py).** The baseline is one agent with the same four tools that checks its own work. Here the checking is done by a separate agent with a sceptical prompt, and a fixed rule in code (every criterion at or above 7/10) decides whether another build happens.
- **Versus [single_writer_reviewer](../single_writer_reviewer/README.md).** Both have one agent that writes and another that checks. There the reviewer sees only the diff in a clean context. Here the evaluator exercises the work in the working directory, scores fixed criteria against a threshold, and keeps one conversation across all QA rounds.
- **Versus [planner_worker_judge](../planner_worker_judge/README.md).** Both separate planning, building and judging. There, isolated workers do the building and a judge decides whether to restart a cycle. Here a single generator builds the whole spec in one continuous session, and the loop decision is a numeric threshold check applied by the harness.
- **Versus [orchestrator_workers](../orchestrator_workers/README.md).** There a lead plans, runs subagents in parallel and writes the answer. Here nothing runs in parallel and the planner stops after writing the spec.

## When it should help, and when it should not

What the source says ([primary source](https://www.anthropic.com/engineering/harness-design-long-running-apps), as recorded in [SOURCE.md, section 5](SOURCE.md)):

- Quality versus cost (V1): "The harness was over 20x more expensive, but the difference in output quality was immediately apparent."
- V2 cost: "The run was still lengthy and expensive, at about 4 hours and $124 in token costs." Most of that was building: build rounds of "$71.08", "$36.89" and "$5.88" against QA rounds of "$3.24", "$3.09" and "$4.06".
- Evaluator limits: "Even then, the harness output showed the limits of the model's QAing capabilities: small layout issues, interactions that felt unintuitive in places, and undiscovered bugs in more deeply nested features that the evaluator hadn't exercised thoroughly."
- When the evaluator pays off: "the evaluator is not a fixed yes-or-no decision. It is worth the cost when the task sits beyond what the current model does reliably solo." And: "for tasks within that boundary, the evaluator became unnecessary overhead."
- What became unnecessary with a newer model: the sprint construct, removed for Opus 4.6. The closing advice is to re-examine a harness whenever a new model lands, "stripping away pieces that are no longer load-bearing".
- No quantitative benchmark scores are reported; quality judgements are the author's own inspection.

**Analysis (ours, not from the source).** Going by the source's own boundary, this harness should help most on tasks the model gets wrong when working alone and where a tester can check the result by running or recomputing it. On tasks the model already solves reliably, the planner, the QA rounds and the final-answer step add tokens without changing the answer. Its benefit also depends on the evaluator finding real problems: the source reports that even a tuned evaluator missed bugs it had not exercised.

## How faithful this implementation is

Main deviations (full list in [SOURCE.md, section 4](SOURCE.md)):

- **Later version only.** No sprints and no sprint contracts.
- **Two of four criteria.** `product depth` and `functionality` are kept; visual design and code quality do not apply to every task family.
- **Threshold and scale are ours.** The source says each criterion had "a hard threshold" but gives no values; 1-10 and 7 are our choice.
- **The harness writes the coordination files** from each agent's final message, so the evaluator's report can be parsed and the files are guaranteed to exist. Agents still receive only paths.
- **Task-general testing.** The source's evaluator "used the Playwright MCP to click through the running application"; here it uses file reads and `run_python`.
- **No few-shot calibration and no log-driven prompt tuning** of the evaluator; prompts are paraphrases, since the article does not publish its prompts.
- **No automatic compaction**; each agent's conversation is bounded by the harness's turn and token limits instead.
- **Benchmark adapter.** The generator gives a final answer in the task's format; the source's harness ends with the built app.

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| `CRITERIA` | `product depth`, `functionality`, each with a one-line definition | Names from the source (two of its four full-stack criteria); definitions paraphrased by us |
| `THRESHOLD` | `7` (out of 10, every criterion) | Our choice; the source gives no number |
| Score scale | 1-10, stated in the evaluator prompt | Our choice; the source gives no scale |
| `MAX_ROUNDS` | `3` build + QA rounds, early stop on pass | From the source's reported V2 run (three rounds); the cap and the early stop are our reading, since the source gives no stopping rule |
| `SPEC_FILE` | `.swarm/spec.md` | Our choice; the source says agents communicated through files |
| Build and QA files | `.swarm/build_round_N.md`, `.swarm/qa_round_N.md` | Our choice; the handoff note is not described in the source |
| `GRADE` | `bugs`, `scores` (criterion, score, reason), `feedback` | Grading on bugs plus criteria is from the source; the schema is ours |
| Planner tools | `list_files`, `read_file` | Our choice |
| Evaluator tools | all standard tools except `write_file` | Our choice, as a stand-in for Playwright |
| `PLANNER`, `GENERATOR`, `EVALUATOR` | System prompts | Paraphrased from what the article describes |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): not run.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): not run.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 1.00; crafting 0.00; multi_doc 0.60; scheduling 0.00, 6.9× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root:

```bash
# offline plumbing check, free
uv run swarmbench run --llm fake --patterns planner_generator_evaluator --tasks logic_grid

# real model
uv run swarmbench run --llm openai --patterns planner_generator_evaluator --tasks logic_grid --max-cost 0.02
```

## Further reading

- [Harness design for long-running application development](https://www.anthropic.com/engineering/harness-design-long-running-apps): read the frontend design experiment (where the grading criteria were given to both the generator and the evaluator, and on which the full-stack criteria were modelled), the first full-stack harness with sprints and sprint contracts, the passages on tuning the evaluator to be sceptical, and "Results from the updated harness" for the V2 run and its cost table.
- [`SOURCE.md`](SOURCE.md): mechanism-by-mechanism mapping, parameters, deviations, and what could not be verified (whether V2 kept any contract, how its loop stopped, the threshold values, and the exact prompts).
