# Threat model

What can go wrong when agents run benchmarks on a real machine, and what guards against it.

## Assets

- **Answer keys.** Benchmark gold answers (GPQA correct options, AssistantBench and BrowseComp answers,
  SWE-bench gold patches and tests).
- **The machine.** Agents run code with a shell, often with permission prompts skipped so runs can go
  unattended.
- **Credentials and personal data.** The model login, API keys, the author's identity.

## Threats and mitigations

| Threat | Mitigation |
|---|---|
| An agent reads an answer key from disk | Each agent runs in an empty working folder. GPQA answers are never written where agents can read them; BrowseComp answers are decrypted in memory only, after solving has finished; SWE-bench workspaces contain only the repository's package at the base commit, no tests or gold patch. contamination_scan.py checks every published cell for answer-file access. |
| An agent finds the answer on the web (the benchmark's own dataset page, a solution write-up) | contamination_scan.py flags fetched or quoted dataset pages; confirmed cases are scored as wrong for every setup that saw them (listed in RESULTS.md). Benchmarks without web tools (GPQA, SWE-bench) are scanned for network code. |
| An agent damages the machine or leaks data through its shell | Runs use throwaway working folders; agents get only the tools their architecture specifies. Treat benchmark runs as untrusted code: run them on a machine with nothing you would mind an agent reading. |
| Code an agent runs downloads a solution, installs packages that change later runs, or reads benchmark data | Since 2026-12-29, src/swarmbench/guard/ blocks the network, download tools, writes outside the workspace and reads of the benchmark folders in every Python process agents start, and swe_run.py rejects a run if the installed packages changed. It stops accidents and shortcuts, not code written to escape it. It was built and used on Windows; on Linux and macOS it is weaker, because system programs such as pip and git stay reachable and absolute paths inside shell commands are not checked. Earlier SWE-bench runs did not have it. |
| A failed or rate-limited model call is silently scored | Usage-limit, login and harness errors stop the run; the partial run is set aside and rerun from scratch. Only complete runs are scored. |
| Secrets or personal data end up in the public repo | API keys come from the environment and are never written to files; `.env` is ignored. Before every push, the staged diff is checked for local paths, company names and email addresses (see .claude/skills/verify). |

## Out of scope

The harness is research code for running published designs, not a sandbox. It does not isolate agents from
the host beyond working folders and tool lists.
