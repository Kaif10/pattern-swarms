"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz planner_worker_judge`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "Planners, workers and a judge (Cursor)",
    "nodes": {
        "planner": {"label": "Planner\nread-only", "pos": (14, 50)},
        "sub": {"label": "Sub-planner\nread-only", "pos": (14, 30)},
        "tasks": {"label": "Task list\nthis cycle only", "pos": (42, 50), "kind": "store", "w": 18},
        "w1": {"label": "Worker 1", "pos": (66, 50), "w": 14},
        "w2": {"label": "Worker 2", "pos": (66, 38), "w": 14},
        "w3": {"label": "Worker 3", "pos": (66, 26), "w": 14},
        "ws": {"label": "Shared working directory", "pos": (66, 7), "kind": "store", "w": 34},
        "judge": {"label": "Judge", "pos": (90, 38), "w": 14},
        "answer": {"label": "Answer agent\nread-only", "pos": (24, 7), "kind": "output", "w": 18},
    },
    "frames": [
        {"caption": "A cycle starts with a fresh planner that sees only the goal. It explores the directory but can never implement.",
         "active": ["planner", "ws"], "edges": [("planner", "ws", "read")]},
        {"caption": "For a large area it spawns a sub-planner, which can spawn its own (up to depth 2). Planning is parallel and recursive.",
         "active": ["planner", "sub"], "edges": [("planner", "sub", "area")]},
        {"caption": "Planners and sub-planners create tasks, dividing the scope so tasks overlap as little as possible. At most 8 per cycle.",
         "active": ["planner", "sub", "tasks"], "edges": [("planner", "tasks", "create_task"), ("sub", "tasks", "create_task")]},
        {"caption": "Each task goes to its own worker. A worker sees only its task text, not the goal or the other workers.",
         "active": ["tasks", "w1", "w2", "w3"], "edges": [("tasks", "w1", ""), ("tasks", "w2", ""), ("tasks", "w3", "")]},
        {"caption": "Workers run in parallel and write straight into the shared directory. There is no integrator: workers resolve collisions themselves.",
         "active": ["w1", "w2", "w3", "ws"], "edges": [("w1", "ws", ""), ("w2", "ws", ""), ("w3", "ws", "")]},
        {"caption": "A judge inspects the directory and decides only one thing: whether to run another cycle.",
         "active": ["judge", "ws"], "edges": [("judge", "ws", "inspect")]},
        {"caption": "To continue, the task list and every agent are discarded. The next cycle starts fresh; only the directory carries over. At most 3 cycles.",
         "active": ["judge", "planner"], "edges": [("judge", "planner", "continue")]},
        {"caption": "When the judge stops the loop, a read-only answer agent reads the directory and states the final answer (benchmark adapter).",
         "active": ["answer", "ws"], "edges": [("ws", "answer", "read")], "hold": 4.0},
    ],
}
