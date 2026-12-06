# Tournament evolution (Google's AI co-scientist)

> A supervisor runs Generation, Reflection, Proximity, Ranking, Evolution and Meta-review agents over a population of whole candidate solutions. The candidates are ranked against each other in an Elo tournament, the best are evolved into new candidates that must also compete, and the candidate with the highest Elo is the answer.

| | |
|---|---|
| Built by | Gottweis, Natarajan et al., Google Research and Google DeepMind (built on Gemini 2.0) |
| Primary source | [Towards an AI co-scientist, arXiv 2502.18864](https://arxiv.org/abs/2502.18864) (v1 and v2) and the [Google Research blog](https://research.google/blog/accelerating-scientific-breakthroughs-with-an-ai-co-scientist/) |
| Published evidence | Benchmark (GPQA diamond), compute-scaling analysis, ablations and expert evaluations |
| Implementation | [`pattern.py`](pattern.py) |
| Provenance | [`SOURCE.md`](SOURCE.md) |
| Agents in a run | Up to 48 agent instances with the default caps: 1 supervisor, up to 9 generation or evolution agents, up to 18 reflection agents, up to 3 proximity, up to 15 ranking and up to 2 meta-review |
| Runs agents in parallel? | Yes. Initial generation, reviews, the matches of a tournament batch and the evolution strategies each run through `ctx.parallel`. Iterations run one after another. |

## Watch a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of one run of AI co-scientist: tournament and evolution (Google), step by step. The steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The supervisor turns the task into criteria, preferences and constraints that shape every later prompt.
2. Generation creates candidates in parallel, each in its own workspace: by exploring files, by a simulated debate, by assumption hops.
3. Reflection reviews each new candidate. Those that pass the initial review enter the tournament at Elo 1200.
4. Proximity scores how similar pairs of candidates are, so similar ones can be matched against each other.
5. Ranking runs matches: a debate if both candidates are in the top half, otherwise a single-turn comparison. Elo updates.
6. Meta-review reads all reviews and match transcripts and writes a critique that is fed into every agent's next prompts.
7. If the top candidate did not change, Evolution makes new candidates from the top 5. They join the population; parents stay.
8. If it did change, Generation explores a new direction instead. New candidates are reviewed and join the next tournament.
9. After the last iteration, the highest-Elo candidate wins: its workspace is graded and its answer returned.

</details>

Each frame is one step of [pattern.py](pattern.py). The animation is generated from [storyboard.py](storyboard.py) by `uv run python -m swarmbench.viz tournament_evolution`; it shows one typical run, and the sequence diagram below gives the full control flow.

## The idea

The original system takes a research goal from a scientist and returns ranked research hypotheses. Its authors frame it as a way to spend more compute at test time: instead of one model call producing one answer, many agents generate hypotheses, review them, compare them in pairwise tournament matches, and create improved versions of the best ones. The paper reports "no evidence of performance saturation as measured by Elo", "suggesting that further scaling of test-time compute in this paradigm could yield continued improvements" ([v1 §4.2](https://arxiv.org/html/2502.18864v1)).

The core design decision is to treat ideas as a population that competes, rather than as a draft that one agent keeps revising. New ideas from the Evolution agent never replace their parents: "The Evolution agent generates new hypotheses; it doesn't modify or replace existing ones ... each new hypothesis must also compete in the tournament" ([v1 §3.3.5](https://arxiv.org/html/2502.18864v1)). A Meta-review agent summarises recurring issues from reviews and debates into feedback that is "simply appended to their prompts in the next iteration" ([v1 §3.3](https://arxiv.org/html/2502.18864v1)).

In this implementation, a candidate is a whole solution to a benchmark task: a final answer plus the files in its own forked workspace.

## Architecture

```mermaid
flowchart TD
    T["Task"] --> SUP["Supervisor<br/>parses the task into criteria"]
    SUP -->|"3 strategies in parallel"| GEN["Generation<br/>explore, debate, assumptions<br/>later rounds: research expansion"]
    GEN --> REF["Reflection<br/>initial review without tools<br/>then full, deep verification, simulation"]
    REF -->|"fails initial review"| DISC["Never ranked"]
    REF -->|"passes, joins at Elo 1200"| PROX["Proximity<br/>scores unscored pairs 1 to 5"]
    PROX --> RANK["Ranking<br/>batch of pairwise matches"]
    RANK --> CAPS{"Iteration 3, 9 candidates,<br/>or 6 matches on average?"}
    CAPS -->|"yes"| OUT["Highest-Elo candidate<br/>answer and workspace win"]
    CAPS -->|"no"| META["Meta-review<br/>critique and overview"]
    META --> DEC{"Top candidate<br/>unchanged by the batch?"}
    DEC -->|"yes"| EVO["Evolution<br/>3 strategies from the top 5"]
    DEC -->|"no"| GEN
    EVO --> REF
    subgraph STATE["Shared state, held in memory by the supervisor"]
        POP["Population<br/>answer plus forked workspace"]
        ELO["Elo ratings"]
        GRAPH["Proximity graph"]
        FB["Meta-review feedback<br/>and overview"]
    end
    GEN -.-> POP
    EVO -.-> POP
    GRAPH -.-> RANK
    RANK -.-> ELO
    FB -.->|"appended to every agent's prompt"| GEN
```

Discarded candidates stay in the population list and count towards the 9-candidate cap, but they never get an Elo rating, so they are never matched, evolved or chosen (unless no candidate passes at all, see step 9).

## How a run works

All names refer to [`pattern.py`](pattern.py).

1. **Configuration.** [`CoScientist.run`](pattern.py#L204) asks a `supervisor` agent with no tools to turn the task into `criteria` text, using the `CONFIG` prompt (default criteria: alignment with the task, plausibility, testability, safety). This text fills the criteria slot of every later prompt. The supervisor agent does nothing else: all scheduling below is Python code in `run`.
2. **Initial generation.** Three [`_generate`](pattern.py#L228) calls run in parallel, one per strategy: `explore` (read the files and summarise them, then build on the summary), `debate` (one agent plays a panel of experts, one `send` per turn, until its reply contains `SOLUTION` or `MAX_DEBATE_TURNS` = 5 turns) and `assumptions` (conditional reasoning hops). Each gets its own fork of the workspace and the four workspace tools.
3. **Review.** [`_review_all`](pattern.py#L249) reviews every new candidate in parallel. [`_review`](pattern.py#L252) first runs an initial review with no tools that returns `review` and `passes`. Only if it passes, a second agent gets a copy of the candidate's workspace and is sent three messages in turn: full review, deep verification review, simulation review. A passing candidate gets Elo `INITIAL_ELO` = 1200. A failing one is kept in the population but never ranked.
4. **Iteration loop.** Up to `MAX_ITERATIONS` = 3 iterations. Each starts by recording which candidate is ranked first.
5. **Proximity.** [`_update_proximity`](pattern.py#L279) asks a `proximity` agent (no tools) to score, from 1 to 5, every pair of rated candidates that has no score yet. Scores are stored and reused.
6. **Tournament batch.** [`_tournament_batch`](pattern.py#L299) picks up to `min(MAX_MATCHES_PER_BATCH, N)` pairs (N = rated candidates), runs the matches in parallel through [`_match`](pattern.py#L331) and updates Elo. Details in [The tournament](#the-tournament).
7. **Stopping check.** The loop ends if this was iteration 3, or the population holds `MAX_IDEAS` = 9 candidates, or rated candidates have played `MAX_MATCHES_PER_IDEA` = 6 matches on average.
8. **Meta-review, then evolve or expand.** Otherwise [`_meta_review`](pattern.py#L340) reads all reviews, all match transcripts and the top 5 candidates and returns a `meta_review` critique and an `overview`. Then the supervisor code checks whether the top candidate is the same as before the batch ("quality stopped improving"):
   - same top candidate: [`_evolve`](pattern.py#L358) runs `EVOLUTIONS_PER_STEP` = 3 strategies in parallel from the top `EVOLUTION_TOP` = 5, limited to the room left under the 9-candidate cap;
   - different top candidate (or none rated): one `_generate("expansion")` call, which sees the top 5 candidates, the overview and the feedback.

   The new candidates are reviewed as in step 3 and the next iteration begins.
9. **Result.** The highest-Elo candidate wins: its workspace is adopted as the graded workspace and its answer is returned. If no candidate ever passed the initial review, the first generated candidate is used (benchmark adapter).

The latest meta-review is appended, through [`_notes`](pattern.py#L177), to the prompts of Generation (with "Use it selectively: avoid over-fitting to these critiques"), Reflection, Proximity and Evolution, and fills the `{notes}` slot of the Ranking prompts.

## A run in sequence

```mermaid
sequenceDiagram
    participant S as Supervisor
    participant G as Generation
    participant F as Reflection
    participant P as Proximity
    participant R as Ranking
    participant M as Meta-review
    participant E as Evolution
    Note over S: before the loop
    S->>S: supervisor agent parses task into criteria
    par explore
        S->>G: explore the files, then solve
    and debate
        S->>G: simulated expert debate, up to 5 turns
    and assumptions
        S->>G: assumption hops
    end
    G-->>S: 3 candidates, each in its own workspace
    par every new candidate
        S->>F: initial review, no tools
        alt passes
            S->>F: full, deep verification, simulation review
            F-->>S: joins the tournament at Elo 1200
        else fails
            F-->>S: kept but never ranked
        end
    end
    loop iterations 1 to 3
        S->>P: score unscored pairs from 1 to 5
        P-->>S: proximity graph updated
        par up to min of 6 and N matches
            S->>R: debate if both in top half, else single-turn comparison
            R-->>S: better idea 1 or 2
        end
        S->>S: Elo update with K 32
        alt iteration 3 or 9 candidates or 6 matches on average
            S->>S: leave the loop
        else continue
            S->>M: all reviews and match transcripts, top 5
            M-->>S: meta-review critique and overview
            alt top candidate unchanged by the batch
                par up to 3 evolution strategies
                    S->>E: new candidate from the top 5
                end
                E-->>S: new candidates join, parents stay
            else top candidate changed
                S->>G: research expansion
                G-->>S: 1 new candidate
            end
            S->>F: review the new candidates in parallel
        end
    end
    S->>S: adopt the highest-Elo workspace, return its answer
```

## Roles

| Role | Sees | Can do (tools) | Cannot do |
|---|---|---|---|
| Supervisor (agent `supervisor`) | The task | Return the criteria text. No tools. | Schedule anything. Scheduling, caps and the stall check are fixed code in `run`. |
| Generation (`generation-<strategy>-<it>`) | Task, criteria, latest meta-review. Expansion also sees the top 5 candidates and the overview. | List, read and write files and run Python in its own fork of the original workspace | See reviews, Elo ratings or (except expansion) other candidates |
| Reflection, initial (`reflection-initial-<id>`) | Task, criteria, latest meta-review, the candidate's answer and up to 4000 characters of its file changes | Return a review and pass or fail. No tools. | Run code or open files |
| Reflection, full (`reflection-full-<id>`) | The same, plus the candidate's files | Workspace tools on a copy of the candidate's workspace, over three messages | Change the candidate: the copy is discarded |
| Proximity (`proximity`) | Task, latest meta-review, every rated candidate (answer plus up to 1500 characters of changes) | Return similarity scores 1 to 5. No tools. | See Elo ratings or reviews |
| Ranking (`ranking-<it>-<a>v<b>`) | Task, criteria, latest meta-review, both candidates (answer plus up to 4000 characters of changes) and both reviews (first 4000 characters) | Return a rationale or debate transcript and `better_idea` 1 or 2. No tools. | Run code, see Elo ratings, call a draw |
| Meta-review (`meta-review-<it>`) | Task, criteria, every review, every match transcript, the top 5 candidates with their Elo | Return `meta_review` and `overview`. No tools. | Change ratings or candidates |
| Evolution (`evolution-<strategy>-<it>`) | Task, criteria, latest meta-review, the top candidate with its reviews, the second candidate, or the top 5 (depending on strategy) | Workspace tools in a fork of the top candidate's workspace, or of the original workspace for `out_of_box` and `inspiration` | Modify or replace an existing candidate |

## The tournament

| Rule | In this implementation | Source or our choice |
|---|---|---|
| Entry | A candidate enters at Elo 1200 once it passes the initial review | Source: "We set the initial Elo rating of 1200 for the newly added hypothesis." |
| Rating update | Standard Elo: expected score `1 / (1 + 10^((Rb - Ra) / 400))`, K = 32, winner gains what the loser loses | Elo from the source. K = 32 is our choice; the source gives no value. |
| Match type | If both candidates are in the top half of the ranking at the start of the batch (top `ceil(N/2)`), the match uses the simulated-debate prompt (adapted Fig. A.5) in one call, with the model playing the whole panel. Every other match uses the single-turn comparison prompt (adapted Fig. A.4). | Debate for top-ranked, single-turn for lower-ranked is from the source. "Top half" is our choice; the source does not define "top-ranked". |
| Who plays first | Rated candidates are taken in order of fewest matches, then highest Elo, then lowest id | Source: "newer and top-ranking hypotheses are prioritized" |
| Opponent | The opponent with the highest proximity score among those the candidate has not played yet (falling back to any opponent if it has played them all). Ties go to the closest Elo, then the lowest id. An unscored pair counts as 0. | Source: "hypotheses are more likely to be compared with similar ones". Picking the most similar deterministically, rather than sampling, is our choice. |
| Batch size | At most `min(6, N)` matches. The order is walked twice, so a candidate can play more than one match per batch, but the same pair never meets twice in one batch. | Our choice; the source gives no batch size |
| Positions | The candidate being placed is always solution 1. No position swapping. If `better_idea` is missing from the reply, solution 1 is scored as the winner. | No swapping: the source credits the debate prompt with reducing position bias and does not describe swapping. |
| Draws | Not possible: the reply schema allows only "1" or "2" | Follows the published prompts, which end by naming the better idea |

All transcripts and rationales are kept and passed to the meta-review.

<details>
<summary>Which prompts come from the paper and which are ours</summary>

According to [SOURCE.md](SOURCE.md), the published prompts (v1 Appendix A.2, the same text as v2 Supplementary Note 9) were adapted for:

- Generation `explore` (Fig. A.1) and `debate` (Fig. A.2: "Propose three distinct ... hypotheses", "typically 3-5 conversational turns, with a maximum of 10 turns", ending with `HYPOTHESIS`, here `SOLUTION`);
- Ranking single-turn comparison (Fig. A.4) and debate match (Fig. A.5);
- Evolution `feasibility` and `out_of_box` (Figs. A.6 and A.7);
- Meta-review (Fig. A.8).

The source publishes no prompt for the initial, full, deep verification and simulation reviews, for the combination, simplification, grounding and inspiration strategies, for research expansion, for the research overview, or for goal parsing. Those prompts in `pattern.py` were written from the paper's prose descriptions.

</details>

## What makes it different

- **Versus the [single-agent baseline](../single_agent/pattern.py).** The baseline runs one agent once and returns its answer. Here up to 9 independent whole solutions are produced in separate workspaces, filtered by review, and one is selected by pairwise judgement. Nothing is merged into a shared workspace until the winner is adopted at the end.
- **Versus [orchestrator_workers](../orchestrator_workers/README.md).** There a lead splits the work, parallel subagents each handle a part, and the lead synthesises their reports. Here every parallel agent attempts the whole task, and the output is chosen, not synthesised. The only merging is the `combination` evolution strategy, which produces one more candidate that must compete.
- **Versus [planner_generator_evaluator](../planner_generator_evaluator/README.md).** That design has one generator and a sceptical evaluator that scores each criterion against a hard threshold and sends failures back. Here evaluation is mostly relative: the initial review is a pass or fail filter, but ranking comes from head-to-head matches, and weak candidates are outranked rather than revised.
- **Versus [single_writer_reviewer](../single_writer_reviewer/README.md).** There one writer owns every change and a clean-context reviewer sees only the diff. Here many writers produce competing solutions, and reviewers and judges see the task, the criteria, the answer and the file changes.
- **Versus [planner_worker_judge](../planner_worker_judge/README.md).** Both have a step that decides what happens next. There a judge decides whether to start a new cycle from the codebase. Here fixed code chooses between evolution and expansion based on whether the top-ranked candidate changed.

## When it should help, and when it should not

What the source reports:

- On GPQA diamond, "By selecting the top-rated co-scientist result for each question, the co-scientist achieves a top-1 accuracy of 78.4%." ([v1 §4.1](https://arxiv.org/html/2502.18864v1))
- On compute: "we observed no evidence of performance saturation as measured by Elo, suggesting that further scaling of test-time compute in this paradigm could yield continued improvements" ([v1 §4.2](https://arxiv.org/html/2502.18864v1)).
- Blog: "higher Elo ratings positively correlate with a higher probability of correct answers." ([blog](https://research.google/blog/accelerating-scientific-breakthroughs-with-an-ai-co-scientist/))
- Ablations ([v2, Methods](https://arxiv.org/pdf/2502.18864v2)):
  - Evolution: "boosting precision on GPQA from 70.9% to 75.4%, and increasing the average research hypothesis quality score (auto-evaluation) on the constructed dataset from 4.7 to 5.6." The supplement gives the GPQA gain as "an absolute increase of 4.5% [95% CI: -2%, 11%]".
  - Meta-review: "increasing AUC for predicting a correct solution from 0.521 to 0.597 in our constructed dataset, and 0.629 to 0.634 in the GPQA diamond dataset."
  - Ranking: "using the scientific debate prompt rather than simple comparison prompt for the Ranking agent can significantly enhance ranking accuracy for high-quality hypotheses and, critically, reduces the positional bias."
- Limits: "the Elo rating implemented to help the system self-improve for hypothesis generation is a limited auto-evaluation metric" ([v1 §5](https://arxiv.org/html/2502.18864v1)), and "Note that the Elo metric is auto-evaluated and not based on independent ground truth" (v1, Fig. 3 caption).

**Analysis (ours, not tested yet).**

- The reported Evolution gain on GPQA has a 95% confidence interval that includes zero, and the Meta-review gain on GPQA AUC is 0.005. The source's evidence for these two parts is stronger on its constructed dataset than on GPQA.
- The source's results come from a system that runs for hours. This version stops after at most 3 iterations and at most 15 matches. Each match moves both ratings by less than K = 32 points, so final rankings rest on few comparisons, and the scaling result above may not show at this size.
- Cost: with the default caps a run can create up to 48 agent instances, against 1 for the baseline. Generation, full-review and evolution agents each run a full tool loop, and the meta-review prompt grows with every review and match transcript.
- Selection only helps if the judges can tell better candidates from worse ones. On tasks where one strong attempt usually succeeds, or where the same model judges as well as it generates, the tournament may add cost without changing the answer.

## How faithful this implementation is

The main deviations, all listed with reasons in [SOURCE.md section 4](SOURCE.md#4-deviations-and-omissions):

- **Synchronous iterations instead of an asynchronous worker queue.** The source runs continuously for hours; here the supervisor runs at most 3 fixed iterations and runs the work inside each step in parallel.
- **Simpler supervisor.** The source weights and samples agents using statistics; this follows the simpler rules in the v2 pseudocode (Supplementary Note 8).
- **Domain parts removed.** No novelty criterion, no observation review, no expert in the loop, no research contacts, no specialised tools such as AlphaFold. Web search and literature are mapped to reading the task's files and running code.
- **Not implemented:** de-duplication through the proximity graph, filtering by deep verification, position swapping, random (rather than deterministic) pairing, tools for Ranking and Proximity, a context-memory file on disk.
- **One model, scaled down.** Every agent uses the same model; caps such as `MAX_IDEAS` and `MAX_DEBATE_TURNS` are scaled to one run of a few minutes.
- **Benchmark adapter.** Candidates are whole solutions (answer plus forked workspace), the answer must use the task's format, the winner's workspace is graded, and if nothing passes review the first candidate is returned.

## Settings

| Name | Value | From the source or our choice |
|---|---|---|
| `INITIAL_ELO` | 1200 | Source (v1 §3.3.3, v2 Note 8) |
| `K_FACTOR` | 32 | Our choice; the source gives no value |
| `MAX_IDEAS` | 9 | The source names the cap (MaxIdeas) but gives no value; our choice |
| `MAX_MATCHES_PER_IDEA` | 6 (average per rated candidate) | The source names the cap (MaxMatchesPerIdea) but gives no value; our choice |
| `MAX_ITERATIONS` | 3 | Our choice; hard cap for termination and budget |
| `MAX_MATCHES_PER_BATCH` | 6 | Our choice; the source gives no batch size |
| `MAX_DEBATE_TURNS` | 5 | Source says "typically 3-5 conversational turns, with a maximum of 10 turns"; scaled down to 5 |
| `EVOLUTIONS_PER_STEP` | 3 | Source pseudocode shows three strategies per call; rotating through all six is our choice |
| `EVOLUTION_TOP` | 5 | Source (Note 8: "FETCH the top 5 hypotheses") |
| `SHOW_LIMIT` | 4000 characters (1500 in listings) | Our choice; context size |
| `STRATEGY_CYCLE` | combination, simplification, out_of_box, feasibility, grounding, inspiration | Strategies from the source (v1 §3.3.5); order starts with the pseudocode's three, the rotation is our choice |

## Results in this benchmark

<!-- publish:pattern -->
- **τ-bench retail on Haiku 4.5, 2026-12-06** (Haiku 4.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **τ-bench retail on Haiku 5.5, 2026-12-06** (Haiku 5.5 (agents), Sonnet 5.5 (simulated customer)): not run.
- **Claude run on claim tests, 2026-12-03** (Opus 5.5 + Sonnet 5.5): not run.
- **Claude run, 2026-12-01** (Opus 5.5 + Sonnet 5.5): not run.
- **Pilot, 2026-11-29** (gpt-5-nano, low effort): code_impl 0.00; crafting 0.00; multi_doc 1.00; scheduling 0.00, 8.9× the single agent's tokens.

One run per task in each, so differences between single runs are within the noise. Full tables and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Run it

From the repo root.

Offline plumbing check (no API calls, free):

```
uv run swarmbench run --llm fake --patterns tournament_evolution --tasks logic_grid
```

With a real model:

```
uv run swarmbench run --llm openai --patterns tournament_evolution --tasks logic_grid --max-cost 0.03
```

## Further reading

- [Paper v1, HTML](https://arxiv.org/html/2502.18864v1): §3 for the six agents and the supervisor, §4.1 for GPQA, §4.2 for compute scaling, §5 for limitations.
- [Paper v1, PDF](https://arxiv.org/pdf/2502.18864v1): Appendix A.2 for the published prompts (omitted from the HTML).
- [Paper v2, PDF](https://arxiv.org/pdf/2502.18864v2): Supplementary Note 8 for pseudocode of every agent, the Methods ablation analysis, Supplementary Note 9 for the prompts.
- [Google Research blog](https://research.google/blog/accelerating-scientific-breakthroughs-with-an-ai-co-scientist/): a short overview of the system and the Elo-versus-accuracy finding.
- [SOURCE.md](SOURCE.md): every mechanism matched to a quote, every parameter, every deviation, and what could not be verified.
