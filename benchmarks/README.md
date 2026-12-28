# Published benchmarks

Adapters for running the architectures on benchmarks the labs themselves used, with each benchmark's official data, prompt format and scoring. Results are in [docs/RESULTS.md](../docs/RESULTS.md). `build_grid.py` recomputes and audits every published score from the raw outputs; `grid_stats.py` adds confidence intervals and paired differences.

Every agent step runs on Claude Code, in headless `claude -p` sessions driven by the Python runners here. On τ-bench, `tau_bench/tau_role.py` gives each agent of the customer-service swarm only its own tools. The Magentic-One τ-bench attempt (`tau_bench/tau_m1.py`) was dropped. Control flow and prompts come from each architecture's `pattern.py` or its published prompts.

## τ-bench (retail)

- **Source:** [sierra-research/tau-bench](https://github.com/sierra-research/tau-bench). Download it and extract it so that `tau-bench-main/` sits next to these files.
- **`tau_session.py`:** a command-line bridge, so agents call τ-bench's own tools on a per-conversation copy of its database. Scoring uses τ-bench's own `Env.calculate_reward()`, unchanged. Commands: `init`, `tools`, `wiki`, `call`, `respond`, `log`, `finish`, `status`, `reward`. The session folder never contains the task's instruction or ground truth.
- **`tau_run.py`:** runs the chats for all three setups and logs every step. Its prompts, in `tau_prompts.json`, are exported from [`workflows/tau_bench_architectures.js`](../workflows/tau_bench_architectures.js).
- **`tau_cost.py`:** priced the first τ-bench runs, which are [no longer used](../docs/RESULTS.md#replaced-the-first-τ-bench-runs).
- **`tau_user.py`:** prints τ-bench's exact simulated-user system prompt for a task.
- **`test_tau_session.py`:** replaying each task's ground-truth actions scores 1; missing or wrong actions score 0; no answers leak into the session.
- `litellm` is stubbed and τ-bench's own files are not modified. Set `PYDANTIC_DISABLE_PLUGINS=__all__` for speed.

## BrowseComp

- **Source:** OpenAI [simple-evals](https://github.com/openai/simple-evals) `browse_comp_test_set.csv`. Questions and answers are encrypted; decrypt them only in memory, never into files agents can read.
- **`bc_prep.py`:** decrypts the questions of the official sample (`random.Random(0)`).
- **`bc_judge_prep.py`:** pairs responses with the decrypted answers for grading, after solving has finished. Grading uses simple-evals' grader template word for word.
- **`bc_run.py`:** runs one headless Claude Code session per question (single agent, Anthropic's research system, the swarm research configuration or Magentic-One), so each question gets its own web-search allowance (Claude Code allows 200 per session).
- **`bc_grade.py`:** grades with simple-evals' grader template, word for word.

## AssistantBench

- **Source:** the public dev set (33 questions) and the official scorer from the AssistantBench leaderboard Space (`evaluation/`).
- **`ab_run.py`:** the single agent, Anthropic's research system, the swarm research configuration or Magentic-One (with WebSurfer browsing through WebSearch and WebFetch). Gold answers are read only by the scorer, after solving.

## GPQA Diamond

- **Source:** the public copy OpenAI hosts for simple-evals (`gpqa_diamond.csv`), with simple-evals' prompt template and answer shuffling (`random.Random(0)`).
- **`gpqa_grade.py`:** scores with simple-evals' `ANSWER_PATTERN_MULTICHOICE` regex. Deterministic, so no judge is needed.

## SWE-bench Verified

- **Source:** the public [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified) test split; 20 tasks sampled with `random.Random(0)`.
- **`swe_run.py`:** runs the single agent or a coding design's own `pattern.py` on each task and writes patches in SWE-bench's submission format.
- **`score_lf.py`:** runs the official `swebench` harness in Docker, unchanged except that text files are written with LF endings on Windows. The benchmark's own fix is scored first for every task.

## Not run

- **GAIA** (Magentic-One's benchmark): gated behind a Hugging Face login; AssistantBench, Magentic-One's other web benchmark, is used instead.
- **Carlini's compiler and Cursor's browser builds:** weeks of work and tens of thousands of dollars; out of reach here.

## Contamination scan

`contamination_scan.py` checks a run before it is published. For headless `claude -p` runs it reads Claude Code's session transcripts (selected by the run's working folders). For harness runs it reads `trace.jsonl`. It reports, per question: answer-file access, fetches of the benchmark's own pages (dataset, repo, mirrors), such pages appearing in a result the agent received, and networked code in runs whose agents have no web tools. Each finding is then checked by hand. An answer that relied on the benchmark's own page is listed under `"contaminated"` in the grid config, and `build_grid.py` scores it 0. All published cells were scanned; see [RESULTS.md](../docs/RESULTS.md#limitations).

