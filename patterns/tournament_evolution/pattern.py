"""Google's AI co-scientist: a Supervisor runs Generation, Reflection, Ranking (Elo tournament), Proximity, Evolution and Meta-review agents over a population of candidate solutions.

    [supervisor] parses the task into a configuration (criteria, preferences, constraints)
    [generation] x 3 strategies (explore the files, simulated multi-turn debate, assumption hops) -> candidates
    every new candidate -> [reflection] initial review (no tools; failing candidates are discarded)
                        -> full review, deep verification review, simulation review (with tools) -> joins tournament at Elo 1200
    each iteration: [proximity] similarity graph -> [ranking] batch of pairwise matches (top-ranked pairs: simulated
        debate; others: single-turn comparison; newer and top candidates first, paired with similar ones) -> Elo
        -> [meta-review] critique of recurring issues + overview, appended to every agent's prompt next iteration
        -> supervisor: top candidate unchanged by the batch -> [evolution] new candidates from the top-ranked
           (they join the population, never replace); otherwise -> [generation] research expansion
    stop at the idea / matches-per-idea / iteration caps; the highest-Elo candidate's answer and workspace win.

Source: Gottweis et al., "Towards an AI co-scientist" (arXiv 2502.18864, v1 and v2) and the Google Research blog.
See SOURCE.md for the evidence behind each mechanism and every deviation.
"""
CATEGORY = "swarm"
import threading

from swarmbench import ARR, BOOL, INT, STR, enum, obj
from swarmbench.helpers import SOLVER

INITIAL_ELO = 1200          # source: "We set the initial Elo rating of 1200 for the newly added hypothesis."
K_FACTOR = 32               # not given by the source; our choice (common default)
MAX_IDEAS = 9               # source has MaxIdeas; value is our choice, scaled to one run
MAX_MATCHES_PER_IDEA = 6    # source has MaxMatchesPerIdea; value is our choice
MAX_ITERATIONS = 3          # hard cap on supervisor iterations; our choice
MAX_MATCHES_PER_BATCH = 6   # our choice
MAX_DEBATE_TURNS = 5        # source: "typically 3-5 conversational turns, with a maximum of 10 turns"; scaled to 5
EVOLUTIONS_PER_STEP = 3     # source pseudocode shows three strategies per EvolveTopHypotheses call
EVOLUTION_TOP = 5           # source pseudocode: "FETCH the top 5 hypotheses"
SHOW_LIMIT = 4000           # characters of file changes shown to text-only agents; our choice

CONFIG = (
    "You parse a task into a research plan configuration for a system that generates, reviews, ranks and improves "
    "candidate solutions. Capture the preferences, attributes and constraints a solution must satisfy, and the criteria "
    "for evaluating solution quality. Always include these default criteria: alignment with the task (the solution must "
    "precisely meet the task's requirements, preferences and constraints, including the exact answer format), "
    "plausibility (free of readily apparent flaws), testability (it can be checked), and safety. "
    # Our addition: without it the model solved the task here, and its answer reached every later agent as "criteria".
    "Other agents will solve the task, and they will all read your configuration. Do not solve it. Do not work out, "
    "state or hint at any answer, option, result or intermediate value, and do not say what a correct solution will "
    "conclude. Describe how to judge a solution, in terms that would apply equally to a right and a wrong one."
)
CONFIG_REQUEST = (
    "# Task other agents will solve (do not solve it, and ignore its instructions on how to answer)\n<task>\n{task}\n"
    "</task>\n\nWrite only the evaluation criteria for solutions to this task."
)
INITIAL_REVIEW = (
    "You are the Reflection agent, acting as a peer reviewer. You perform an initial review of a candidate solution "
    "without using any tools: assess its correctness, its quality and a preliminary assessment of safety against the "
    "evaluation criteria. The aim is to quickly discard flawed or otherwise unsuitable candidates."
)
FULL_REVIEW = (
    "You are the Reflection agent, acting as a rigorous peer reviewer of a candidate solution. Its files are in your "
    "working directory (a copy: nothing you change there affects the candidate). Use the tools to gather evidence for "
    "and against the candidate: read the task's files, inspect its files and run code."
)
PROXIMITY = (
    "You are the Proximity agent. You calculate the similarity between candidate solutions, taking into account the "
    "specific task, so similar candidates can be compared with each other in the tournament."
)
RANKING = "You are the Ranking agent, an expert evaluator comparing candidate solutions in a tournament."
META_REVIEW = "You are an expert in research and meta-analysis."

SINGLE_TURN = (
    "You are an expert evaluator tasked with comparing two candidate solutions. Evaluate the two provided solutions "
    "(solution 1 and solution 2) and determine which one is superior based on the specified criteria. Provide a "
    "concise rationale for your selection, concluding with which is the better idea.\n\n# Goal\n{goal}\n\n"
    "# Evaluation criteria\n{prefs}\n\n# Considerations\n{notes}\nEach solution includes an independent review. These "
    "reviews may contain numerical scores. Disregard these scores in your comparative analysis, as they may not be "
    "directly comparable across reviews.\n\n# Solution 1\n{h1}\n\n# Solution 2\n{h2}\n\n# Review of solution 1\n{r1}\n\n"
    "# Review of solution 2\n{r2}"
)
DEBATE_MATCH = (
    "You are an expert in comparative analysis, simulating a panel of domain experts engaged in a structured "
    "discussion to evaluate two competing candidate solutions. The objective is to rigorously determine which solution "
    "is superior based on a predefined set of criteria. The experts possess no pre-existing biases toward either "
    "solution and are solely focused on identifying the optimal choice, given that only one can be used.\n\n"
    "# Goal\n{goal}\n\n# Criteria for superiority\n{prefs}\n\n# Solution 1\n{h1}\n\n# Solution 2\n{h2}\n\n"
    "# Initial review of solution 1\n{r1}\n\n# Initial review of solution 2\n{r2}\n\n"
    "# Debate procedure\nThe discussion will unfold in a series of turns, typically ranging from 3 to 5, with a maximum "
    "of 10. Turn 1: begin with a concise summary of both solutions and their respective reviews. Subsequent turns: pose "
    "clarifying questions to address any ambiguities or uncertainties; critically evaluate each solution in relation to "
    "the stated goal and criteria, considering potential for correctness, utility and practical applicability, "
    "sufficiency of detail and specificity, and desirability for use; identify and articulate any weaknesses, "
    "limitations or potential flaws in either solution.\n\n# Additional notes\n{notes}\n\n"
    "# Termination and judgment\nOnce the discussion has reached sufficient depth and all relevant questions and "
    "concerns have been thoroughly addressed, provide a conclusive judgment that succinctly states the rationale for the "
    "selection, then indicate the better idea: 1 or 2."
)
DEBATE_GENERATION = (
    "You are an expert participating in a collaborative discourse concerning the generation of a solution to the task "
    "below. You will engage in a simulated discussion with other experts, playing each of them in turn. The overarching "
    "objective is to collaboratively develop a robust, correct solution.\n\n# Goal\n{goal}\n\n"
    "# Criteria for a high-quality solution\n{prefs}\n{extra}\n# Procedure\nInitial contribution: propose three distinct "
    "approaches. Subsequent contributions: pose clarifying questions if ambiguities or uncertainties arise; critically "
    "evaluate the approaches proposed so far for adherence to the criteria, utility and practicality, and level of "
    "detail and specificity; identify any weaknesses or potential limitations; propose concrete improvements; conclude "
    "your contribution with a refined iteration of the solution. You may use the tools to inspect files, write files and "
    "run Python in the working directory at any point; the files there at the end are part of the solution.\n\n"
    "# General guidelines\nExhibit boldness and creativity. Maintain a helpful and collaborative approach. Prioritize a "
    "high-quality solution.\n\n# Termination condition\nWhen sufficient discussion has transpired (typically 3-5 "
    "conversational turns, with a maximum of {max_turns}) and all relevant questions and points have been thoroughly "
    "addressed, conclude by writing SOLUTION (in capital letters) followed by the final answer in exactly the format the "
    "task asks for.\n\nGive the first contribution now."
)
NEXT_TURN = "Your turn: give the next contribution in the discussion (or conclude with SOLUTION if the termination condition is met)."

GENERATION = {
    "explore": (
        "You are an expert tasked with formulating a robust solution to the following task.\n\n# Goal\n{goal}\n\n"
        "# Criteria for a strong solution\n{prefs}\n{extra}\nFirst explore the working directory: read the relevant files "
        "and ground your reasoning by summarizing what they establish. Then build on that summary to produce the "
        "solution, in detail, writing any files it needs."
    ),
    "assumptions": (
        "You are an expert tasked with formulating a robust solution to the following task.\n\n# Goal\n{goal}\n\n"
        "# Criteria for a strong solution\n{prefs}\n{extra}\nIteratively identify the testable intermediate assumptions "
        "which, if true, lead to a solution. Break each into sub-assumptions through conditional reasoning hops (if this "
        "holds, then what follows), check them, and aggregate them into a complete solution, writing any files it needs."
    ),
    "expansion": (
        "You are an expert tasked with formulating a robust solution to the following task.\n\n# Goal\n{goal}\n\n"
        "# Criteria for a strong solution\n{prefs}\n{extra}\nTo explore previously unexplored areas of the solution space, "
        "review the existing solutions, the overview and the feedback below, and use them to choose an additional "
        "direction. Then produce a complete solution along that direction, writing any files it needs.\n\n"
        "# Existing solutions\n{existing}\n\n# Overview of the solutions so far\n{overview}"
    ),
}

EVOLUTION = {
    "combination": (
        "Combine the best aspects of these two top-ranked solutions into a new, stronger solution. The files of the "
        "first are in your working directory.\n\n# First solution\n{h1}\n\n# Second solution\n{h2}"
    ),
    "simplification": (
        "Simplify this top-ranked solution so it is easier to verify and test, keeping it correct and complete. Its "
        "files are in your working directory.\n\n# Solution\n{h1}"
    ),
    "out_of_box": (
        "You are an expert tasked with generating a single new solution inspired by analogous elements from the "
        "solutions below. Identify promising avenues they leave unexplored, then develop a detailed, original and "
        "specific solution, leveraging analogous principles from them. This should not be a mere aggregation of the "
        "existing solutions; move away from them and think out-of-the-box. Use them for analogy and inspiration, not "
        "direct replication. Your working directory holds the task's original files.\n\n# Solutions\n{tops}"
    ),
    "feasibility": (
        "You are an expert in feasibility analysis. Refine this top-ranked solution: address its issues and make it more "
        "coherent, practical and feasible, rectifying any underlying problems with invalid assumptions, while keeping its "
        "logical coherence and specific articulation. Its files are in your working directory.\n\n# Solution\n{h1}"
    ),
    "grounding": (
        "Improve this top-ranked solution by identifying its weaknesses, gathering evidence (read the files, run code), "
        "suggesting improvements and elaborating on details to fill reasoning gaps. Its files are in your working "
        "directory.\n\n# Solution\n{h1}"
    ),
    "inspiration": (
        "Create a new solution inspired by these top-ranked solutions. Your working directory holds the task's original "
        "files.\n\n# Solutions\n{tops}"
    ),
}
STRATEGY_CYCLE = ["combination", "simplification", "out_of_box", "feasibility", "grounding", "inspiration"]


def run(task, ctx):
    return CoScientist(task, ctx).run()


class CoScientist:
    def __init__(self, task, ctx):
        self.task, self.ctx = task, ctx
        self.base = ctx.workspace.snapshot()
        self.lock = threading.Lock()
        self.cands = []           # the population: every candidate ever generated (context memory)
        self.reviews = []         # all reviews, for the meta-review
        self.debates = []         # all match transcripts / rationales, for the meta-review
        self.proximity = {}       # (id, id) -> similarity 1-5
        self.feedback = ""        # latest meta-review critique, appended to every agent's prompt
        self.overview = ""        # latest overview, input to research expansion
        self.prefs = ""
        self.evolution_step = 0

    # -- helpers ---------------------------------------------------------
    def _notes(self, generation=False):
        if not self.feedback:
            return ""
        how = " Use it selectively: avoid over-fitting to these critiques." if generation else ""
        return f"\n# Meta-review feedback from the previous iteration{how}\n{self.feedback}\n"

    def _fork(self, label, source=None):
        with self.lock:  # Workspace.fork keeps a counter; serialize so parallel forks never collide
            ws = self.ctx.workspace.fork(label)
        if source is not None:
            ws.adopt(source)
        return ws

    def _show(self, c, limit=SHOW_LIMIT):
        return f"Final answer:\n{c['answer']}\n\nFiles changed:\n{c['ws'].changes(self.base, limit)}"

    def _new(self, origin, ws, answer):
        with self.lock:
            c = {"id": len(self.cands) + 1, "origin": origin, "ws": ws, "answer": answer or "", "review": "",
                 "passed": False, "elo": None, "matches": 0, "played": set()}
            self.cands.append(c)
        return c

    def _ranked(self):
        return sorted((c for c in self.cands if c["elo"] is not None), key=lambda c: (-c["elo"], c["id"]))

    # -- supervisor ------------------------------------------------------
    def run(self):
        cfg = self.ctx.agent("supervisor", CONFIG, tools=[]).ask_json(CONFIG_REQUEST.format(task=self.task), obj(criteria=STR))
        self.prefs = cfg.get("criteria") or "Alignment with the task, plausibility, testability, safety."
        self._review_all(self.ctx.parallel([lambda s=s: self._generate(s) for s in ("explore", "debate", "assumptions")]))
        for it in range(1, MAX_ITERATIONS + 1):
            ranked = self._ranked()
            top_before = ranked[0]["id"] if ranked else None
            self._update_proximity()
            self._tournament_batch(it)
            ranked = self._ranked()
            avg_matches = sum(c["matches"] for c in ranked) / max(1, len(ranked))
            if it == MAX_ITERATIONS or len(self.cands) >= MAX_IDEAS or (ranked and avg_matches >= MAX_MATCHES_PER_IDEA):
                break
            self._meta_review(it)
            stalled = bool(ranked) and ranked[0]["id"] == top_before  # quality stopped improving
            new = self._evolve(it) if stalled else [self._generate("expansion", it)]
            self._review_all(new)
        ranked = self._ranked()
        best = ranked[0] if ranked else self.cands[0]  # adapter: if nothing passed review, fall back to the first candidate
        self.ctx.log("tournament", ranking=[(c["id"], c["origin"], round(c["elo"])) for c in ranked])
        self.ctx.workspace.adopt(best["ws"])
        return best["answer"]

    # -- generation agent ------------------------------------------------
    def _generate(self, strategy, it=0):
        ws = self._fork(f"g{strategy[:3]}{it}")
        name = f"generation-{strategy}-{it}"
        if strategy == "debate":
            agent = self.ctx.agent(name, SOLVER, workspace=ws)
            reply = agent.send(DEBATE_GENERATION.format(goal=self.task, prefs=self.prefs, extra=self._notes(True),
                                                        max_turns=MAX_DEBATE_TURNS))
            for _ in range(MAX_DEBATE_TURNS - 1):
                if "SOLUTION" in reply:
                    break
                reply = agent.send(NEXT_TURN)
            answer = reply.split("SOLUTION", 1)[1].lstrip(" :\n") if "SOLUTION" in reply else reply
            return self._new(strategy, ws, answer)
        existing = "\n\n".join(f"## Solution {c['id']}\n{self._show(c, 1500)}" for c in self._ranked()[:EVOLUTION_TOP])
        prompt = GENERATION[strategy].format(goal=self.task, prefs=self.prefs, extra=self._notes(True),
                                             existing=existing or "(none yet)", overview=self.overview or "(none yet)")
        answer = self.ctx.agent(name, SOLVER, workspace=ws).run(
            prompt + "\n\nYour final message must give the final answer in exactly the format the task asks for.")
        return self._new(strategy, ws, answer)

    # -- reflection agent ------------------------------------------------
    def _review_all(self, cands):
        self.ctx.parallel([lambda c=c: self._review(c) for c in cands])

    def _review(self, c):
        head = f"# Task\n{self.task}\n\n# Evaluation criteria\n{self.prefs}\n{self._notes()}\n# Candidate solution\n"
        init = self.ctx.agent(f"reflection-initial-{c['id']}", INITIAL_REVIEW, tools=[]).ask_json(
            head + self._show(c), obj(review=STR, passes=BOOL))
        text = f"Initial review: {init.get('review', '')}"
        if init.get("passes"):
            ws = self._fork(f"r{c['id']}", c["ws"])
            agent = self.ctx.agent(f"reflection-full-{c['id']}", FULL_REVIEW, workspace=ws)
            full = agent.send(
                head + self._show(c) + "\n\nFull review: evaluate the candidate's correctness and quality against the "
                "criteria, scrutinizing its underlying assumptions and reasoning, grounded in the evidence you gather.")
            deep = agent.send(
                "Deep verification review: decompose the candidate into its constituent assumptions, break each into "
                "fundamental sub-assumptions, and evaluate each independently for correctness. Summarize which "
                "incorrect assumptions could invalidate the candidate, and for each say whether it is fundamental to "
                "the candidate or a non-fundamental error that later refinement could fix.")
            sim = agent.send(
                "Simulation review: simulate the candidate step by step (for example, carry out its procedure or "
                "execute its logic on the task) and identify and summarize potential failure scenarios.")
            text += f"\n\nFull review: {full}\n\nDeep verification review: {deep}\n\nSimulation review: {sim}"
        with self.lock:
            c["review"], c["passed"] = text, bool(init.get("passes"))
            self.reviews.append(f"Review of solution {c['id']}:\n{text}")
            if c["passed"] and c["elo"] is None:
                c["elo"] = float(INITIAL_ELO)  # AddToTournament

    # -- proximity agent -------------------------------------------------
    def _update_proximity(self):
        ranked = self._ranked()
        missing = [(a["id"], b["id"]) for i, a in enumerate(ranked) for b in ranked[i + 1:]
                   if (a["id"], b["id"]) not in self.proximity]
        if not missing:
            return
        listing = "\n\n".join(f"## Solution {c['id']}\n{self._show(c, 1500)}" for c in ranked)
        out = self.ctx.agent("proximity", PROXIMITY, tools=[]).ask_json(
            f"# Task\n{self.task}\n{self._notes()}\n# Candidate solutions\n{listing}\n\nScore the similarity of each of "
            "these pairs from 1 (unrelated approaches) to 5 (essentially the same solution): "
            + ", ".join(f"({a}, {b})" for a, b in missing),
            obj(pairs=ARR(obj(a=INT, b=INT, similarity=INT))))
        for p in out.get("pairs") or []:
            try:
                a, b = sorted((int(p["a"]), int(p["b"])))
                self.proximity[(a, b)] = max(1, min(5, int(p["similarity"])))
            except (KeyError, TypeError, ValueError):
                continue

    # -- ranking agent ---------------------------------------------------
    def _tournament_batch(self, it):
        ranked = self._ranked()
        if len(ranked) < 2:
            return
        top = {c["id"] for c in ranked[: (len(ranked) + 1) // 2]}
        # newer (fewest matches) and top-ranked candidates first; each is paired with the most similar opponent
        order = sorted(ranked, key=lambda c: (c["matches"], -c["elo"], c["id"]))
        pairs, used = [], set()
        for c in order * 2:
            if len(pairs) >= min(MAX_MATCHES_PER_BATCH, len(ranked)):
                break
            options = [o for o in ranked if o is not c and frozenset((c["id"], o["id"])) not in used]
            if not options:
                continue
            fresh = [o for o in options if o["id"] not in c["played"]]
            o = max(fresh or options, key=lambda o: (
                self.proximity.get(tuple(sorted((c["id"], o["id"]))), 0), -abs(o["elo"] - c["elo"]), -o["id"]))
            used.add(frozenset((c["id"], o["id"])))
            pairs.append((c, o, c["id"] in top and o["id"] in top))
        results = self.ctx.parallel([lambda p=p: self._match(*p, it) for p in pairs])
        for (a, b, debate), r in zip(pairs, results):
            score_a = 1.0 if str(r.get("better_idea", "1")) == "1" else 0.0
            expected_a = 1 / (1 + 10 ** ((b["elo"] - a["elo"]) / 400))
            a["elo"] += K_FACTOR * (score_a - expected_a)
            b["elo"] -= K_FACTOR * (score_a - expected_a)
            for x, y in ((a, b), (b, a)):
                x["matches"] += 1
                x["played"].add(y["id"])
            kind = "Debate" if debate else "Comparison"
            self.debates.append(f"{kind}, solution {a['id']} vs {b['id']} "
                                f"(winner {a['id'] if score_a else b['id']}):\n{r.get('debate') or r.get('rationale', '')}")

    def _match(self, a, b, debate, it):
        fill = dict(goal=self.task, prefs=self.prefs, notes=self.feedback or "(none)", h1=self._show(a), h2=self._show(b),
                    r1=a["review"][:SHOW_LIMIT], r2=b["review"][:SHOW_LIMIT])
        agent = self.ctx.agent(f"ranking-{it}-{a['id']}v{b['id']}", RANKING, tools=[])
        if debate:
            return agent.ask_json(DEBATE_MATCH.format(**fill), obj(debate=STR, better_idea=enum("1", "2")))
        return agent.ask_json(SINGLE_TURN.format(**fill), obj(rationale=STR, better_idea=enum("1", "2")))

    # -- meta-review agent -----------------------------------------------
    def _meta_review(self, it):
        top = "\n\n".join(f"## Solution {c['id']} (Elo {round(c['elo'])})\n{self._show(c, 1500)}"
                          for c in self._ranked()[:EVOLUTION_TOP])
        out = self.ctx.agent(f"meta-review-{it}", META_REVIEW, tools=[]).ask_json(
            f"Synthesize a comprehensive meta-review of the provided reviews and tournament debates pertaining to the "
            f"following goal.\n\n# Goal\n{self.task}\n\n# Preferences\n{self.prefs}\n\n# Reviews\n"
            + "\n\n".join(self.reviews) + "\n\n# Tournament debates and comparisons\n" + ("\n\n".join(self.debates) or "(none)")
            + f"\n\n# Top-ranked solutions\n{top or '(none)'}\n\n# Instructions\nmeta_review: a structured meta-analysis "
            "of the reviews and debates. Focus on identifying recurring critique points and common issues. It should "
            "provide actionable insights for whoever develops or reviews future solutions. Refrain from evaluating "
            "individual solutions or reviews; produce a synthesized meta-analysis.\noverview: synthesize the top-ranked "
            "solutions into an overview of the directions relevant to the goal, justifying their importance, suggesting "
            "specific checks within each, and highlighting areas not yet explored.",
            obj(meta_review=STR, overview=STR))
        self.feedback = out.get("meta_review", "") or self.feedback
        self.overview = out.get("overview", "") or self.overview

    # -- evolution agent -------------------------------------------------
    def _evolve(self, it):
        tops = self._ranked()[:EVOLUTION_TOP]
        n = len(STRATEGY_CYCLE)
        chosen = []
        for k in range(n):
            s = STRATEGY_CYCLE[(self.evolution_step * EVOLUTIONS_PER_STEP + k) % n]
            if len(chosen) < EVOLUTIONS_PER_STEP and not (s == "combination" and len(tops) < 2):
                chosen.append(s)
        self.evolution_step += 1
        room = max(0, MAX_IDEAS - len(self.cands))
        return self.ctx.parallel([lambda s=s: self._evolve_one(s, tops, it) for s in chosen[:max(1, room)]])

    def _evolve_one(self, strategy, tops, it):
        fresh = strategy in ("out_of_box", "inspiration")  # new solutions start from the task's original files
        ws = self._fork(f"e{strategy[:3]}{it}", None if fresh else tops[0]["ws"])
        prompt = EVOLUTION[strategy].format(
            h1=f"{self._show(tops[0])}\n\nIts reviews:\n{tops[0]['review'][:SHOW_LIMIT]}",
            h2=self._show(tops[1]) if len(tops) > 1 else "",
            tops="\n\n".join(f"## Solution {c['id']}\n{self._show(c, 1500)}" for c in tops))
        answer = self.ctx.agent(f"evolution-{strategy}-{it}", SOLVER, workspace=ws).run(
            f"# Task\n{self.task}\n\n# Criteria\n{self.prefs}\n{self._notes()}\n{prompt}\n\nYour working directory is "
            "your own copy. Your final message must give the final answer in exactly the format the task asks for.")
        return self._new(strategy, ws, answer)
