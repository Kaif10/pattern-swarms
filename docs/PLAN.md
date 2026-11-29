# Plan

## Question

Of nine multi-agent architectures that leading labs and companies have built and published, which hold up across many kinds of task, and is the gain over a single agent worth the tokens, when every agent uses the same model and the same harness?

## Fairness rules (enforced in code)

1. **One model, one effort level** for every agent in every pattern. `Context.complete` is the only path to the model; a test asserts no pattern can vary it.
2. **Same tools.** Every agent gets the same four workspace tools (`list_files`, `read_file`, `write_file`, `run_python`). Patterns may add coordination tools only (delegate, handoff, task list, mailbox, git sync).
3. **Same token cap per run**, counted from actual usage, not requested limits. A run that exceeds it is stopped and graded on what is in the workspace.
4. **No model fallback.** A refused request is recorded, not silently served by another model.
5. **Deterministic grading.** Hidden tests, exact answers or a simulator. No LLM decides a score.
6. **Patterns see only the task prompt**, never the grader or the reference solution.
7. **Prompts are plain and comparable.** Shared role prompts live in `helpers.py`; no pattern gets task-specific hints.

Known gap: prompts were written once by hand and not tuned per pattern. One paper (MASS) finds prompt quality can matter more than topology, so a prompt-sensitivity check is in phase 3.

Known gap: there is no "same tokens, no teamwork" comparison (for example, sampling the single agent several times and picking one). It was removed to keep the set to architectures with real-world provenance. Without it, a swarm that beats the baseline may be winning only because it spent more tokens; the `× baseline tokens` and `score per 100k tokens` columns are the partial check on that.

## Task suite

Seven generated families. Each takes a seed (a different instance) and a difficulty of 1-3, so the suite cannot be memorised and can be made harder. The families are chosen to vary the properties the literature says predict whether a swarm helps.

| Family | What it tests | Splits into parallel parts? | Strictly sequential? | Can the agent verify itself? | Grading |
|---|---|---|---|---|---|
| `code_impl` | write a module from a spec | no | partly | yes, by running code | hidden tests, fraction passed |
| `bug_hunt` | find several bugs across files | yes (per bug) | no | yes | hidden tests, fraction passed |
| `multi_doc` | multi-hop questions over many memos with distractors | yes (per question, per document) | no | weakly | fraction of answers correct |
| `data_analysis` | join, filter and aggregate messy CSVs | yes (per question) | no | yes | fraction of answers correct |
| `logic_grid` | constraint puzzle, unique solution | no | no | yes | exact match |
| `scheduling` | minimise makespan under dependencies | no | no | validity yes, optimality no | reference makespan ÷ achieved, 0 if invalid |
| `crafting` | long plan where each step depends on the last, tight resources | no | yes | yes | simulated, pass or fail |

Every grader is tested: the reference solution must score 1.0 and an empty attempt must score below 1.0 on every instance, and each injected bug in `bug_hunt` must be caught by at least one hidden test.

Still to add: a tool-heavy family (many tools, to test the reported tool-count effect), a corrupted-context family (wrong or conflicting facts planted), and a larger build task that takes hours rather than minutes, which is the regime the Cursor and Anthropic reports are about.

## Metrics

Reported per pattern by `swarmbench report`:

| Metric | Meaning |
|---|---|
| score ± interval | mean of per-family means, with a 95% interval over task instances |
| Δ vs single_agent | paired difference on the same instances; the headline number |
| worst family | lowest per-family mean; the generalisation check |
| solved, pass^k | share of perfect runs; share of instances solved on every repeat (reliability) |
| tokens/run, × baseline tokens | absolute cost and coordination overhead |
| score per 100k tokens | cost-normalised quality |
| $/run, sec/run, calls, agents | cost, latency, size of the team actually used |
| failed | runs that errored or hit the token cap |

Every run also writes a full trace (each model call and tool call, per agent) for later failure analysis.

## Protocol

1. **Pilot** (cheap): all patterns, 1 seed, difficulty 1, 1 repeat. Purpose: find broken prompts and calibrate difficulty, not rank anything. If `single_agent` scores near 1.0 on a family, raise that family's difficulty until it does not, because nothing can be learned from a saturated task.
2. **Main run**: 10 patterns × 7 families × 5 seeds × 3 repeats = 1,050 runs. Analyse paired differences against `single_agent`.
3. **Budget sweep**: rerun the top patterns at 2-3 token caps, since published single-agent advantages depend on the budget.
4. **Claim only large effects.** With 35 instances the interval on a score is roughly ±0.1-0.15, and nine patterns are compared against the baseline at once, so small differences are noise until the suite is larger.

## Phases

- [x] **1. Harness**: context, agent loop, workspace forking, budget, tracing, offline stub model, runner, leaderboard.
- [x] **1. Patterns**: the baseline and nine architectures, each rebuilt against its primary source by a dedicated agent, with provenance in its folder's `SOURCE.md`. See `ARCHITECTURES.md`.
- [x] **1. Tasks**: 7 generated families with tested graders.
- [x] **2. Pilot run** on a real model (`gpt-5-nano`, $0.224): calibration showed three families saturated at difficulty 3; every architecture ran once on the other four. See [RESULTS.md](RESULTS.md).
- [ ] **2. Main run** and first leaderboard.
- [ ] **3. Failure tagging**: an LLM labels each failed trace with a MAST failure mode, validated against a hand-labelled sample. Diagnostic only; never part of the score.
- [ ] **3. Coordination diagnostics**: redundancy (duplicated tool calls and edits between agents), error amplification (wrong intermediate claims that survive to the final answer).
- [ ] **3. Prompt-sensitivity check**: rerun the top patterns with a second prompt wording.
- [ ] **4. The three extra task families.**
- [ ] **4. Second model**: repeat on another model to see whether rankings transfer.

## Status

301 offline tests pass, using a stub model that runs every pattern on every task family, including the branch where every reviewer rejects. One real-model pilot has run (`gpt-5-nano`, $0.224, one run per task): every architecture works end to end, but the sample is far too small to rank them. See [RESULTS.md](RESULTS.md). The main run in the protocol above has not been done.
