# AI co-scientist

> Many candidate answers are reviewed, compete in a tournament, and evolve. The top-rated one wins.

| | |
|---|---|
| **Built by** | Google Research and Google DeepMind |
| **Source** | [Towards an AI co-scientist](https://arxiv.org/abs/2502.18864), February 2025 |
| **Published evidence** | 78.4% on GPQA Diamond |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.gif">
  <img alt="Animated walkthrough of AI co-scientist, step by step. The same steps are listed in text below." src="assets/run-light.gif" width="100%">
</picture>

<details>
<summary>The same steps as text</summary>

1. The Supervisor turns the scientist's goal into a research plan, then assigns work to six specialised agents. *(Original: agents run continuously from a task queue. Ours: fixed rounds, up to 3, with parallel work inside each.)*
2. Generation proposes hypotheses: from the literature, from simulated debates between experts, and by chaining assumptions. *(Original: searches the web. Our GPQA runs: no web access. A hypothesis is a candidate answer.)*
3. Reflection reviews each one. Flawed ones are discarded early; the rest get deeper reviews and join the tournament at Elo 1200.
4. Proximity measures how similar hypotheses are, so that similar ones are more likely to face each other.
5. Ranking runs the matches: multi-turn debates for the top-ranked, single-turn comparisons for the rest. Elo ratings update.
6. Evolution creates new hypotheses from the top-ranked ones: combining, simplifying, thinking differently. It never replaces the originals.
7. Meta-review finds recurring problems across reviews and debates. Its feedback is added to every agent's prompt.
8. Every new hypothesis is reviewed and must compete too. The cycle repeats, and the ideas improve.
9. The scientist gets ranked hypotheses and a research overview. For GPQA, the highest-rated answer is used. *(Our build returns only the highest-rated answer. Google scored GPQA the same way.)*

</details>

## What makes it different

- Agents produce whole competing answers instead of splitting one job.
- Elo ratings from head-to-head matches decide which ideas survive.
- Feedback on recurring mistakes goes into every agent's next prompt.

## When it should help

- **Good for:** hard questions where a better answer is worth a lot of computing.
- **Poor fit when:** cost or speed matters. It cost about 60 times as much as one agent here.

## What we changed

- **Rounds.** Up to 3 fixed rounds and 9 candidates. Google's agents run continuously from a queue.
- **No web search,** so "exploring the literature" becomes reading files and running code.
- **No scientist in the loop,** and the output is one answer instead of a research overview.

Every mechanism, with its source quote, and the full list of changes: [SOURCE.md](SOURCE.md). Code: [pattern.py](pattern.py).

## Results

<!-- publish:pattern -->
- **SWE-bench Verified on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **AssistantBench on Haiku 4.5, 2026-12-29** (Haiku 4.5 for every agent): not run.
- **SWE-bench Verified on Haiku 4.5, 2026-12-26** (Haiku 4.5 for every agent): not run.
- **GPQA Diamond on Haiku 4.5, 2026-12-23** (Haiku 4.5 for every agent): gpqa_diamond 0.90. Covers the first 20 of the 40 questions; on those 20 the single agent scored 0.70 (14/20).
- **Published benchmarks on Haiku 4.5, 2026-12-16** (Haiku 4.5 for every agent; Sonnet 5.5 as the τ-bench customer; Sonnet 4.6 as the BrowseComp judge): not run.

One run per question. Confidence intervals, paired differences and analysis: [docs/RESULTS.md](../../docs/RESULTS.md).
<!-- /publish -->

## Try it

```
uv run swarmbench run --llm fake --patterns tournament_evolution --tasks logic_grid   # free, no model calls
```
