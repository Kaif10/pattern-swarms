"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz recursive_planners`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "Recursive planners and isolated workers (Cursor)",
    "nodes": {
        "root": {"label": "Root planner\nread-only", "pos": (14, 48)},
        "sub": {"label": "Subplanner\nread-only", "pos": (14, 26)},
        "w1": {"label": "Worker 1\nown clone", "pos": (52, 50)},
        "w2": {"label": "Worker 2\nown clone", "pos": (52, 37)},
        "w3": {"label": "Worker 3\nown clone", "pos": (52, 24)},
        "repo": {"label": "Upstream\ngit repo", "pos": (86, 37), "kind": "store"},
        "answer": {"label": "Final answer", "pos": (14, 7), "kind": "output"},
    },
    "frames": [
        {"caption": "The root planner owns the whole goal. It reads the repository but never writes code.",
         "active": ["root", "repo"], "edges": []},
        {"caption": "It creates a targeted task. The call returns at once, and it is not told who picks the task up.",
         "active": ["root", "w1"], "edges": [("root", "w1", "task")]},
        {"caption": "It hands a narrower slice to a subplanner, which fully owns it and can split it again.",
         "active": ["root", "sub"], "edges": [("root", "sub", "slice")]},
        {"caption": "The subplanner creates tasks for its own slice.",
         "active": ["sub", "w2", "w3"], "edges": [("sub", "w2", "task"), ("sub", "w3", "task")]},
        {"caption": "Each worker sees only its task and works in its own clone. It merges conflicts itself and pushes. No integrator.",
         "active": ["w1", "w2", "w3", "repo"], "edges": [("w1", "repo", "push"), ("w2", "repo", "push"), ("w3", "repo", "push")]},
        {"caption": "A finished worker writes one handoff. It goes only to the planner that asked, as a follow-up message.",
         "active": ["w1", "root"], "edges": [("w1", "root", "handoff")]},
        {"caption": "The planner looks at the latest repository and can plan again. It need not wait for the other workers.",
         "active": ["root", "w1"], "edges": [("root", "w1", "new task")]},
        {"caption": "The subplanner gets its own workers' handoffs, then reports on its slice to the root planner.",
         "active": ["w2", "w3", "sub", "root"], "edges": [("w2", "sub", "handoff"), ("w3", "sub", "handoff"), ("sub", "root", "report")]},
        {"caption": "No judge: the run ends when the root planner stops with nothing outstanding. It then states the answer (benchmark adapter).",
         "active": ["root", "answer"], "edges": [("root", "answer", "")], "hold": 4.0},
    ],
}
