"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz tournament_evolution`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "AI co-scientist: tournament and evolution (Google)",
    "nodes": {
        "sup": {"label": "Supervisor", "pos": (50, 53), "w": 18},
        "gen": {"label": "Generation", "pos": (12, 38), "w": 16},
        "refl": {"label": "Reflection\nreviews", "pos": (12, 20), "w": 16},
        "pop": {"label": "Population\nsolutions + Elo", "pos": (50, 30), "kind": "store", "w": 22},
        "prox": {"label": "Proximity\nsimilarity", "pos": (88, 38), "w": 16},
        "rank": {"label": "Ranking\nmatches", "pos": (88, 20), "w": 16},
        "meta": {"label": "Meta-review", "pos": (30, 6), "w": 16},
        "evo": {"label": "Evolution", "pos": (70, 6), "w": 16},
    },
    "frames": [
        {"caption": "The supervisor turns the task into criteria, preferences and constraints that shape every later prompt.",
         "active": ["sup"]},
        {"caption": "Generation creates candidates in parallel, each in its own workspace: by exploring files, by a simulated debate, by assumption hops.",
         "active": ["sup", "gen", "pop"], "edges": [("sup", "gen", "generate"), ("gen", "pop", "3 candidates")]},
        {"caption": "Reflection reviews each new candidate. Those that pass the initial review enter the tournament at Elo 1200.",
         "active": ["refl", "pop"], "edges": [("pop", "refl", "review"), ("refl", "pop", "pass / fail")]},
        {"caption": "Proximity scores how similar pairs of candidates are, so similar ones can be matched against each other.",
         "active": ["prox", "pop"], "edges": [("pop", "prox", "pairs"), ("prox", "pop", "similarity")]},
        {"caption": "Ranking runs matches: a debate if both candidates are in the top half, otherwise a single-turn comparison. Elo updates.",
         "active": ["rank", "pop"], "edges": [("pop", "rank", "pairs"), ("rank", "pop", "winners")]},
        {"caption": "Meta-review reads all reviews and match transcripts and writes a critique that is fed into every agent's next prompts.",
         "active": ["meta", "pop", "sup"], "edges": [("pop", "meta", "reviews"), ("meta", "sup", "feedback")]},
        {"caption": "If the top candidate did not change, Evolution makes new candidates from the top 5. They join the population; parents stay.",
         "active": ["evo", "pop"], "edges": [("pop", "evo", "top 5"), ("evo", "pop", "new candidates")]},
        {"caption": "If it did change, Generation explores a new direction instead. New candidates are reviewed and join the next tournament.",
         "active": ["gen", "pop", "refl"], "edges": [("gen", "pop", "1 candidate")]},
        {"caption": "After the last iteration, the highest-Elo candidate wins: its workspace is graded and its answer returned.",
         "active": ["pop", "sup"], "edges": [("pop", "sup", "top Elo")], "hold": 4.5},
    ],
}
