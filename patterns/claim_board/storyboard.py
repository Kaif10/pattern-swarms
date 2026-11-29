"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz claim_board`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "Leaderless agents claiming work through git (Carlini)",
    "nodes": {
        "up": {"label": "upstream.git\nshared bare repo", "pos": (50, 50), "kind": "store", "w": 22},
        "c1": {"label": "Clone 1", "pos": (16, 30), "kind": "store", "w": 13},
        "c2": {"label": "Clone 2", "pos": (84, 30), "kind": "store", "w": 13},
        "a1": {"label": "Agent 1", "pos": (16, 14), "w": 13},
        "a2": {"label": "Agent 2", "pos": (84, 14), "w": 13},
        "locks": {"label": "Lock files\n.swarm/current_tasks/", "pos": (50, 30), "kind": "store", "w": 24},
        "rep": {"label": "Reporter\nread-only", "pos": (50, 8), "kind": "output", "w": 16},
    },
    "groups": [],
    "frames": [
        {"caption": "The run creates a bare git repo holding the task files. There is no orchestrator. Four identical agents start; two are shown.",
         "active": ["up"]},
        {"caption": "Each agent session gets a fresh clone and the same prompt. It reads the notes and lock files left by others.",
         "active": ["up", "c1", "c2", "a1", "a2"], "edges": [("up", "c1", "clone"), ("up", "c2", "clone")]},
        {"caption": "Both pick the same task and write the same lock file in their own clone.",
         "active": ["a1", "a2", "c1", "c2"], "edges": [("a1", "c1", "write lock"), ("a2", "c2", "write lock")]},
        {"caption": "Agent 1 pushes first and holds the lock.",
         "active": ["a1", "up", "locks"], "edges": [("c1", "up", "push: accepted")]},
        {"caption": "Agent 2's push is rejected. Git, not a coordinator, is the mutual exclusion.",
         "active": ["a2", "up"], "edges": [("c2", "up", "push: rejected")]},
        {"caption": "Agent 2 pulls, sees a conflict on the lock, keeps Agent 1's version and claims a different task.",
         "active": ["a2", "c2", "locks"], "edges": [("up", "c2", "pull: conflict")]},
        {"caption": "Each agent works in its own clone, then pulls, merges, pushes its work and removes its lock.",
         "active": ["a1", "a2", "up"], "edges": [("c1", "up", "push work"), ("c2", "up", "push work")]},
        {"caption": "A finished session ends; a new one starts with a fresh clone and context. Anything not pushed is lost. At most 3 sessions per agent.",
         "active": ["a1", "c1", "up"], "edges": [("up", "c1", "fresh clone")]},
        {"caption": "When the loops stop, upstream's files become the graded workspace and a read-only reporter states the answer (benchmark adapter).",
         "active": ["up", "rep"], "edges": [("up", "rep", "final tree")], "hold": 4.5},
    ],
}
