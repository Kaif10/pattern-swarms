# pattern-swarms

Published multi-agent architectures, each built from its source, benchmarked against a single agent on the
same model. Read docs/DESIGN.md (benchmarking rules) and docs/SECURITY.md (threat model) before changing
patterns, runners or results.

- Run the `verify` skill (.claude/skills/verify) before every commit that touches code or results.
- Every published score comes from benchmarks/build_grid.py; tables in README.md and docs/RESULTS.md are
  regenerated with `uv run swarmbench publish`. Never hand-edit a score or a generated table.
- A pattern's SOURCE.md is the spec: quote the source for every mechanism and mark every deviation.
- Report results honestly: primary scoring first, controls and sensitivity checks next to it, cost always.
- Long runs: several runner processes can share one output folder (lock files). Interrupted runs are set
  aside and rerun from scratch, never scored.
