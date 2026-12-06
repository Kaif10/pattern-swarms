# Published benchmarks

Adapters for running the architectures on benchmarks the labs themselves used, with each benchmark's official data, prompt format and scoring. Results are in [docs/RESULTS.md](../docs/RESULTS.md#published-benchmarks-2026-12-06).

The architectures are run as Claude Code workflows ([`workflows/`](../workflows)): each agent is a Claude Code subagent, and the control flow and prompts come from each architecture's `pattern.py`.

## τ-bench (retail)

- **Source:** [sierra-research/tau-bench](https://github.com/sierra-research/tau-bench). Download it and extract it so that `tau-bench-main/` sits next to these files.
- **`tau_session.py`:** a command-line bridge, so agents call τ-bench's own tools on a per-conversation copy of its database. Scoring uses τ-bench's own `Env.calculate_reward()`, unchanged. Commands: `init`, `tools`, `wiki`, `call`, `respond`, `log`, `finish`, `status`, `reward`. The session folder never contains the task's instruction or ground truth.
- **`tau_user.py`:** prints τ-bench's exact simulated-user system prompt for a task.
- **`test_tau_session.py`:** replaying each task's ground-truth actions scores 1; missing or wrong actions score 0; no answers leak into the session.
- `litellm` is stubbed and τ-bench's own files are not modified. Set `PYDANTIC_DISABLE_PLUGINS=__all__` for speed.

## BrowseComp

- **Source:** OpenAI [simple-evals](https://github.com/openai/simple-evals) `browse_comp_test_set.csv`. Questions and answers are encrypted; decrypt them only in memory, never into files agents can read.
- **`bc_prep.py`:** decrypts the questions of the official sample (`random.Random(0)`).
- **`bc_judge_prep.py`:** pairs responses with the decrypted answers for grading, after solving has finished. Grading uses simple-evals' grader template word for word.
- **Limit:** Claude Code allows 200 web searches per session, shared by every agent, which is far too few for a full multi-architecture run.

## GPQA Diamond

- **Source:** the public copy OpenAI hosts for simple-evals (`gpqa_diamond.csv`), with simple-evals' prompt template and answer shuffling (`random.Random(0)`).
- **`gpqa_grade.py`:** scores with simple-evals' `ANSWER_PATTERN_MULTICHOICE` regex. Deterministic, so no judge is needed.

## Not run

- **GAIA** (Magentic-One's benchmark): gated behind a Hugging Face login.
- **Carlini's compiler and Cursor's browser builds:** weeks of work and tens of thousands of dollars; out of reach here.
