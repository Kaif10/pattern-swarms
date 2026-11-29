"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz planner_generator_evaluator`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "Planner, generator, evaluator (Anthropic)",
    "nodes": {
        "planner": {"label": "Planner\nread-only", "pos": (14, 50), "w": 16},
        "spec": {"label": ".swarm/spec.md", "pos": (14, 28), "kind": "store", "w": 18},
        "gen": {"label": "Generator\none continuous session", "pos": (50, 50), "w": 24},
        "build": {"label": ".swarm/build_round_N.md", "pos": (50, 28), "kind": "store", "w": 26},
        "eval": {"label": "Evaluator\nsceptical, no write_file", "pos": (86, 50), "w": 24},
        "qa": {"label": ".swarm/qa_round_N.md", "pos": (86, 28), "kind": "store", "w": 24},
        "ws": {"label": "Working directory", "pos": (50, 7), "kind": "store", "w": 30},
    },
    "frames": [
        {"caption": "The planner expands the task into an ambitious, high-level spec, written to a file.",
         "active": ["planner", "spec"], "edges": [("planner", "spec", "spec")]},
        {"caption": "The generator reads the spec and builds the whole thing in one session, checking its own work as it goes.",
         "active": ["gen", "spec", "ws"], "edges": [("spec", "gen", "read"), ("gen", "ws", "build")]},
        {"caption": "It hands off to QA through a file.",
         "active": ["gen", "build"], "edges": [("gen", "build", "handoff")]},
        {"caption": "The evaluator exercises the work itself: runs it, recomputes it, probes edge cases.",
         "active": ["eval", "build", "ws"], "edges": [("build", "eval", "read"), ("eval", "ws", "test")]},
        {"caption": "It lists the bugs it found and scores each criterion from 1 to 10. Every criterion has a hard threshold of 7.",
         "active": ["eval", "qa"], "edges": [("eval", "qa", "scores + bugs")]},
        {"caption": "Any criterion below 7, or ungraded, fails the round. The generator reads the QA file and builds again. At most 3 rounds.",
         "active": ["qa", "gen"], "edges": [("qa", "gen", "failed: fix")]},
        {"caption": "When every criterion passes, or the rounds run out, the generator gives the final answer (benchmark adapter).",
         "active": ["gen"], "hold": 4.5},
    ],
}
