# tournament_evolution: Google's AI co-scientist

Sources used (all loaded as raw text, not model summaries):
- Paper v1 (26 Feb 2025): https://arxiv.org/html/2502.18864v1 (raw HTML, converted to text locally; the HTML omits the appendix, so the appendix prompts were taken from the v1 PDF, https://arxiv.org/pdf/2502.18864v1).
- Paper v2 (revised 29 Jun 2026, 157 pages): https://arxiv.org/pdf/2502.18864v2 (PDF, converted to text locally; arXiv has no HTML for v2). v2 adds Supplementary Note 8 (pseudocode of every agent) and an ablation study. The agent descriptions and the published prompts (v1 Appendix A.2 = v2 Supplementary Note 9) are word-for-word the same in both versions. Where they differ, this file says which one it uses.
- Peer-reviewed version (not used for this build): "Accelerating scientific discovery with Co-Scientist", Nature, 2026, https://www.nature.com/articles/s41586-026-10644-y
- Blog: https://research.google/blog/accelerating-scientific-breakthroughs-with-an-ai-co-scientist/ (raw HTML, converted to text locally).

## 1. Summary

The AI co-scientist (Gottweis, Natarajan et al., Google Research and Google DeepMind, built on Gemini 2.0) is a multi-agent system that takes a research goal and returns ranked research hypotheses. A Supervisor agent parses the goal into a "research plan configuration" (criteria, preferences, constraints). It then schedules six specialised agents from a task queue. Generation proposes hypotheses. Reflection reviews them. Ranking runs an Elo tournament of pairwise comparisons: simulated multi-turn debates for top-ranked hypotheses and single-turn comparisons for lower-ranked ones, with opponents chosen using the Proximity agent's similarity graph. Evolution creates new hypotheses from the top-ranked ones, and these join the population and must compete. Meta-review summarises recurring issues from reviews and debates into feedback "appended to their prompts in the next iteration". The real system runs asynchronously for hours. Here every candidate is a whole task solution: a final answer plus the files in a forked workspace.

## 2. Mechanisms

| mechanism | source evidence | how pattern.py implements it |
|---|---|---|
| Supervisor parses goal into a configuration | "The co-scientist system then parses the goal to derive a research plan configuration ... captures the desired proposal preferences, attributes, and constraints ... criteria for evaluating hypothesis quality" (v1 §3.2) | `supervisor` agent (no tools) turns the task into `criteria` text. That text fills the `{preferences}` slot of every later prompt. It always includes the source's default criteria except novelty (see §4). |
| Supervisor schedules follow-up tasks | v2 Suppl. Note 8: new hypothesis -> "Reflection, Action: ReviewHypothesis"; "ReviewCompleted" -> "Ranking, Action: AddToTournament" | `CoScientist.run`: every new candidate goes through `_review`, and a passing candidate is added to the tournament. |
| Supervisor's next steps and stopping rule | Note 8: "WHILE NumberOfIdeas < MaxIdeas AND NumberOfMatchesPerIdea < MaxMatchesPerIdea"; "Keep the tournament running"; "IF hypothesis quality has stopped improving THEN ... EvolveTopHypotheses"; "Periodically ... GenerateSystemFeedback" | Each iteration runs the proximity update, then a tournament batch, then the caps check. If the run goes on, meta-review runs next. If the top-ranked candidate is the same as before the batch ("stopped improving"), Evolution runs. Otherwise Generation runs a research expansion. The run stops when there are MAX_IDEAS candidates, the average number of matches per candidate reaches MAX_MATCHES_PER_IDEA, or MAX_ITERATIONS is reached. |
| Context memory | "persistent context memory to store and retrieve states of the agents and the system" (v1 §3.1) | Held in memory in `CoScientist`: the population, reviews, debate transcripts, the proximity graph, the latest meta-review and the latest overview. No file is written (see §4). |
| Generation: literature exploration | "iteratively searches the web, retrieves and reads relevant research articles, and grounds its reasoning by summarizing prior work. It then builds on this summary" (v1 §3.3.1); prompt Fig. A.1 | Strategy `explore`: read the files in the working directory, summarise what they establish, then build the solution on that summary. Web search is mapped to the workspace (see §4). |
| Generation: simulated scientific debate | "simulates scientific debates among experts by employing self-critique and self-play ... multiple turns of conversations leading to a refined hypothesis" (v1 §3.3.1); prompt Fig. A.2 ("Propose three distinct ... hypotheses", "typically 3-5 conversational turns, with a maximum of 10 turns", ends with "HYPOTHESIS") | Strategy `debate`: one agent plays each expert in turn, prompted by an adaptation of Fig. A.2. Each turn is a `send`. The debate ends when the reply contains `SOLUTION` (the source's `HYPOTHESIS`) or after MAX_DEBATE_TURNS turns. |
| Generation: iterative assumptions identification | "identifies testable intermediate assumptions ... through conditional reasoning hops and subsequently aggregated into complete hypotheses" (v1 §3.3.1) | Strategy `assumptions`. |
| Generation: research expansion | "reviews existing hypotheses and the research overview and feedback provided by the Meta-review agent in the previous iteration ... to inform additional exploration directions" (v1 §3.3.1) | Strategy `expansion` in later iterations. Its input is the top candidates, the latest overview and the latest meta-review. |
| Reflection: initial review, no tools, discards | "initial review ... correctness, quality, novelty, and a preliminary assessment of safety ... doesn't use external tools ... aims to quickly discard flawed ... hypotheses" (v1 §3.3.2) | `reflection-initial-*`, `tools=[]`, returns `review` and `passes`. A candidate that fails never enters the tournament. |
| Reflection: full review (only if the initial review passes) | "If a hypothesis passes the initial review, the Reflection agent performs a full review, leveraging external tools ... For correctness and quality, the agent scrutinizes underlying assumptions and reasoning." | `reflection-full-*` gets workspace tools on a copy of the candidate's workspace. External search is mapped to reading files and running code. |
| Reflection: deep verification review | "decomposing the hypothesis into constituent assumptions. Each assumption is further broken down into fundamental sub-assumptions ... independently evaluated ... assesses whether the incorrect assumption is fundamental" | Second `send` to the same Reflection agent. |
| Reflection: simulation review | "reviews hypotheses by simulating them in a step-wise fashion ... identify and summarize potential failure scenarios" | Third `send` to the same Reflection agent. |
| Reflection: recurrent/tournament review | "adapts its full reviews ... By analyzing reviewed hypotheses and results of the tournament ... identifies recurring issues" | Reflection prompts created after a meta-review carry that meta-review (`_notes()`). |
| Ranking: Elo, initial 1200 | "We set the initial Elo rating of 1200 for the newly added hypothesis." Note 8: "SET HypothesisToAdd.EloRating TO 1200" | `INITIAL_ELO = 1200`, with the standard Elo update. |
| Ranking: debate for top-ranked, single-turn for lower-ranked | "Top-ranked hypotheses are compared pairwise in tournament matches through multi-turn scientific debates ... Lower-ranked hypotheses undergo single-turn comparisons" (v1 §3.3.3); prompts Fig. A.4 and Fig. A.5 | A match where both candidates are in the top half of the ranking before the batch uses the adapted Fig. A.5 debate prompt (one call; the model simulates the whole panel, as the prompt asks). Every other match uses the adapted Fig. A.4. Both prompts include each candidate's review and the "Disregard these scores" instruction, and both end with "better idea: 1 or 2". |
| Ranking: match priority and pairing | "(1) hypotheses are more likely to be compared with similar ones (based on the Proximity agent's graph); (2) newer and top-ranking hypotheses are prioritized" (v1 §3.3.3). Note 8: "Prioritize new hypotheses or those with similar Elo ratings" | Candidates are taken in order: fewest matches first, then highest Elo. Each one's opponent is the candidate it has not yet played with the highest proximity score, ties broken by the closest Elo. |
| Proximity agent | "calculates the similarity between research hypotheses ... builds a proximity graph, taking into account the specific research goal ... assists the Ranking agent in organizing tournament matches" (v1 §3.3.4); v2: "clusters hypotheses based on semantic similarity (scored 1-5)" | `proximity` agent (no tools) scores every unscored pair of candidates in the tournament from 1 to 5. It runs before each batch. |
| Evolution: strategies | v1 §3.3.5: enhancement through grounding; coherence, practicality and feasibility; inspiration; combination; simplification; out-of-box thinking. Prompts Fig. A.6 and Fig. A.7. Note 8: "FETCH the top 5 hypotheses", then combine H1 and H2, "Refine [Hypothesis3] to make it simpler", "'out-of-the-box' alternative" | All six strategies are implemented. Each evolution step runs three of them, starting with the pseudocode's three (combination, simplification, out-of-box) and cycling through the rest. They draw on the top 5 by Elo. Refinement strategies start from the parent's files. Out-of-box and inspiration start from the task's original files. |
| Evolution: new candidates join, never replace | "The Evolution agent generates new hypotheses; it doesn't modify or replace existing ones ... each new hypothesis must also compete in the tournament." Note 8: "Treat it like a brand new idea" | Evolved candidates are new population members. Each is reviewed and then enters the tournament at Elo 1200. |
| Meta-review: critique of recurring patterns | "summarizes common patterns identified in reviews and scientific debates in the tournament matches into a meta-review critique" (v1 §3.3.6); prompt Fig. A.8 | `meta-review-*` gets all reviews and all match transcripts and returns `meta_review`, prompted by an adaptation of Fig. A.8. |
| Meta-review feedback fed back | "generates feedback applicable to all agents, which is simply appended to their prompts in the next iteration" (v1 §3.3); "the Generation agent uses this feedback selectively to avoid over fitting" | `_notes()` appends the latest meta-review to the prompts of the Generation, Reflection, Proximity, Ranking (the `{notes}` slot) and Evolution agents. Generation prompts add "Use it selectively". |
| Research overview, used as input to Generation | v1: "periodically synthesizes top-ranked hypotheses into a research overview ... also serves as an additional input to the Generation agent in subsequent iterations" | The same meta-review call returns `overview`, which feeds the `expansion` strategy. |
| Final output | "the co-scientist accuracy on the GPQA diamond set by using the result with the highest Elo rating for each question" (v1 §4.1) | The highest-Elo candidate wins. Its answer is returned and its workspace is adopted. |

## 3. Parameters

| parameter | value used | from source, or "our choice" and why |
|---|---|---|
| Initial Elo | 1200 | source (v1 §3.3.3, v2 Note 8) |
| Elo K-factor | 32 | our choice; the source gives no value; common default |
| Initial generation strategies | 3 (explore, debate, assumptions), one candidate each | our choice of how many; the strategies are from the source |
| MaxIdeas | 9 | the source names the cap but gives no value; scaled to fit one run of a few minutes |
| MaxMatchesPerIdea | 6 (average per tournament candidate) | the source names the cap but gives no value; our choice |
| Supervisor iterations | at most 3 | our choice; hard cap for termination and budget (the real system runs for hours) |
| Matches per tournament batch | min(6, candidates in tournament) | our choice; the source gives no batch size |
| "Top-ranked", for debate matches | top half of the ranking before the batch | our choice; the source does not define "top-ranked" |
| Generation debate turns | at most 5 | source: "typically 3-5 ... maximum of 10"; scaled down to 5 for budget |
| Top hypotheses used by Evolution | 5 | source (Note 8: "top 5") |
| Evolution strategies per step | 3 | source pseudocode shows three per call; the rotation through all six is our choice |
| Proximity scale | 1-5 | source (v2 Suppl. Note 3: "scored 1-5") |
| "Quality stopped improving" | the top-ranked candidate is the same after the batch as before it | our choice of how to measure the source's condition |
| Characters of file changes and reviews shown to text-only agents | 4000 (1500 in listings) | our choice; context size. In the published GPQA runs this cut the simulation review off in 78 of 113 cases |

## 4. Deviations and omissions

- **Synchronous iterations instead of an asynchronous worker queue.** The source runs a continuous asynchronous queue with worker processes. Here the supervisor runs fixed iterations, and the work inside each step runs in parallel with `ctx.parallel`. Reason: harness and budget.
- **Supervisor weighting by statistics is not implemented.** The source's Supervisor weights and samples agents using statistics such as how well Generation and Evolution are working. We follow the pseudocode's simpler rules (DecideNextSteps) instead. Reason: the source gives no formula.
- **The supervisor is told not to solve the task.** This instruction is our addition. The source's Supervisor only derives a configuration from the goal, but on short questions our model also wrote its own answer into the criteria, which every later agent reads. The published GPQA result predates this fix; see [docs/RESULTS.md](../../docs/RESULTS.md).
- **Novelty is left out of the default criteria and of the reviews.** The source's novelty criterion is judged against the scientific literature, so it is domain-specific. A task can still add novelty through the parsed configuration.
- **Web search and literature mapped to the workspace.** The source's literature exploration (Generation), its full review with search (Reflection) and its enhancement through grounding (Evolution) all ground reasoning in external evidence. Here that becomes reading the task's files and running code, the only evidence available. The source's stated purpose, grounding, carries over.
- **Observation review omitted.** It checks whether a hypothesis explains long-tail observations in scientific articles. That is domain-specific, and its purpose does not clearly carry over to task solutions.
- **Omitted parts of the source:**
  - Expert-in-the-loop (scientist reviews, seed ideas, chat) is omitted because no human is in the loop.
  - Research contacts identification and the NIH-format overview are omitted because they are domain-specific.
  - The final research overview for the scientist is omitted because the benchmark needs the task's answer instead (benchmark adapter).
  - Specialised tools such as AlphaFold and databases are omitted.
  - Generation's summarising and categorising of each hypothesis is omitted because it is scientist-facing.
- **De-duplication via the proximity graph is not implemented.** The source mentions that the graph enables de-duplication but does not say how it is done. The graph is used only for match pairing.
- **Deep verification does not filter candidates.** Its findings go into the review text, which the tournament judges see. Only the initial review discards candidates, which is the one filtering step the source states explicitly.
- **No position swapping in matches.** The source credits the debate prompt with reducing position bias and does not describe swapping.
- **Deterministic pairing.** The source says similar hypotheses are "more likely" to be compared, which suggests random sampling. We pick the most similar opponent deterministically instead. Reason: simplest option.
- **Ranking and Proximity agents get no tools.** The source's prompts for them are text comparisons. Candidates are shown as their answer plus a diff of changed files, alongside their reviews.
- **Context memory is not written to disk.** It stays in process memory. Forks are taken from the main workspace, so a state file there would leak Elo scores into candidate workspaces.
- **Benchmark adapter (not in the source).**
  - Candidates are whole solutions: an answer plus a forked workspace.
  - The final answer must be in the task's format.
  - The winner's workspace is adopted as the graded workspace.
  - If no candidate passes the initial review, the first generated candidate is returned.
  - The shared SOLVER system prompt is used for the agents that produce candidates.

## 5. Results and limits reported by the source

- "By selecting the top-rated co-scientist result for each question, the co-scientist achieves a top-1 accuracy of 78.4%." (GPQA diamond; https://arxiv.org/html/2502.18864v1 §4.1)
- "we observed no evidence of performance saturation as measured by Elo, suggesting that further scaling of test-time compute in this paradigm could yield continued improvements" (v1 §4.2)
- "Our analysis of the Evolution agent confirms that its iterative refinement process is crucial, boosting precision on GPQA from 70.9% to 75.4%, and increasing the average research hypothesis quality score (auto-evaluation) on the constructed dataset from 4.7 to 5.6." (https://arxiv.org/pdf/2502.18864v2, Methods, Ablation analysis). The supplement gives this as "an absolute increase of 4.5% [95% CI: -2%, 11%]".
- "we found that Meta-review agent measurably improves the quality of correctness reviews, increasing AUC for predicting a correct solution from 0.521 to 0.597 in our constructed dataset, and 0.629 to 0.634 in the GPQA diamond dataset." (v2, Methods)
- "using the scientific debate prompt rather than simple comparison prompt for the Ranking agent can significantly enhance ranking accuracy for high-quality hypotheses and, critically, reduces the positional bias." (v2, Methods)
- "the Elo rating implemented to help the system self-improve for hypothesis generation is a limited auto-evaluation metric." (v1 §5 Limitations)
- "Note that the Elo metric is auto-evaluated and not based on independent ground truth." (v1, Fig. 3 caption)
- Blog: "higher Elo ratings positively correlate with a higher probability of correct answers." (https://research.google/blog/accelerating-scientific-breakthroughs-with-an-ai-co-scientist/)

## 6. What could not be verified

- The K-factor, batch sizes, how "top-ranked" is defined, the values of MaxIdeas and MaxMatchesPerIdea, and how sampling is weighted. The source does not state any of them.
- How the proximity graph is used for clustering and de-duplication, beyond match pairing.
- The exact prompts for the initial, full, deep verification and simulation reviews, for the combination, simplification, grounding and inspiration strategies, for research expansion, for the research overview, and for goal parsing. The source publishes no prompt for these, so ours are written from the prose descriptions.
- Whether the Generation debate makes one model call per turn. The published prompt has a `{transcript}` slot and a "Your Turn" cue, which suggests it does. We continue a single conversation instead, which keeps the same transcript.
- Not read in full: v1 §4.3-4.7 and §6-9 (expert evaluations, wet-lab work, safety), and the v2 case studies and examples (Suppl. Notes 1, 4-7 and 10).
