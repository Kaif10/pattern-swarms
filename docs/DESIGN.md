# Design principles

The rules every experiment in this repo follows. They exist so a reader can trust a number without rerunning it.

## Faithfulness

- **Each architecture is built from its source.** Every pattern has a SOURCE.md that maps each mechanism to a
  quote from the lab's blog post, paper or code, and marks every deviation. Nothing is invented to make a
  design work better or worse.
- **Per-agent roles, prompts and tools are part of the architecture.** They are copied from the source, not
  equalised across designs.
- **Benchmarks match the source's claim.** Where a lab reported a benchmark, that benchmark is used (GPQA
  Diamond for Google's co-scientist). Where none was reported, the closest public benchmark for the design's
  stated use is chosen and labelled as our choice.

## Fair comparison

- **Same model and harness for every setup in a comparison.** Where a lab published a model mix (a stronger
  lead with weaker subagents), it is run as a separate experiment against a single agent on the lead's model,
  as the lab did.
- **The baseline is a single agent with the same tools.** Differences that remain (system prompts, answer
  framing) are disclosed, and controls are run when they could explain a result.
- **Official data and scorers,** unchanged. Sampling uses fixed seeds (`random.Random(0)`) so every setup sees
  the same questions.

## Honest reporting

- **Primary scoring is fixed before looking at results.** Sensitivity checks that change a conclusion are
  reported next to it, never in place of it.
- **Paired statistics with multiple-comparison correction** (bootstrap CIs, sign-flip permutation test, Holm).
  "Not significant" is reported as such, with the smallest detectable difference.
- **Every score is recomputed from raw outputs** by benchmarks/build_grid.py; nothing is hand-typed. Raw runs
  are backed up outside the repo.
- **Failed runs are never scored.** A run interrupted by a usage limit, crash, timeout or network loss is set
  aside and rerun from scratch; a run with any failed model call is not recorded.
- **Contamination is checked on every cell,** and a confirmed leak is scored as wrong with its reason kept.
- **Cost is reported with accuracy.** A small gain at many times the cost is a finding, not a footnote.
