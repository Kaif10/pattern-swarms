---
name: verify
description: End-to-end check before committing or publishing results in pattern-swarms. Use after changing harness, pattern, benchmark-runner or docs code, and before any push that touches results.
---

# Verify

Run every step; report each result plainly. Stop and fix anything that fails before pushing.

1. **Tests:** `uv run pytest -q` (all must pass).
2. **Published tables match the raw data:** `uv run swarmbench publish --check`.
3. **Every published score is recomputed from raw outputs:** for each results grid touched, rerun
   `python benchmarks/build_grid.py <config.json> <out.json>` (system Python: the AssistantBench scorer needs
   scipy). Any `BAD` cell blocks publishing. Never hand-type a score.
4. **Statistics regenerate:** `python benchmarks/grid_stats.py <grid.json>`; numbers quoted in README.md and
   docs/RESULTS.md must match its output.
5. **Contamination:** `python benchmarks/contamination_scan.py sessions <cwd substring>` (Claude Code sessions)
   or `... traces <run dir>` (harness runs) on every new cell. Any `answer-file` or dataset-page finding is
   investigated by hand; confirmed leaks go in the grid config's `contaminated` map (scored 0, reason kept).
6. **Served model:** check the model recorded in the outputs is the one claimed in the docs.
7. **Smoke test a new runner or pattern** on one task before any full run, and inspect what it produced
   (patches apply with `git apply --check`, answers are real answers, call counts are plausible).
8. **Privacy:** `git diff --cached` must contain no local user paths, company names or email addresses other
   than the author's public one. No secrets, `.env` or API keys.

See docs/DESIGN.md for the benchmarking rules these checks enforce and docs/SECURITY.md for the threat model.
