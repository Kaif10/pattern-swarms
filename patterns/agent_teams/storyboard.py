"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz agent_teams`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text.
Teammates run on separate threads, so this is one possible order of events."""

STORYBOARD = {
    "title": "Agent teams (Claude Code)",
    "nodes": {
        "lead": {"label": "Lead", "pos": (50, 52), "w": 16},
        "tl": {"label": "Task list\n1  2  3 (blocked by 1)", "pos": (50, 30), "kind": "store", "w": 26},
        "a": {"label": "Teammate A", "pos": (14, 30), "w": 16},
        "b": {"label": "Teammate B", "pos": (86, 30), "w": 16},
        "ws": {"label": "Shared working directory", "pos": (50, 7), "kind": "store", "w": 34},
        "answer": {"label": "Final answer", "pos": (88, 52), "kind": "output", "w": 14},
    },
    "frames": [
        {"caption": "The lead creates tasks. Task 3 depends on task 1, so it stays blocked until task 1 is completed.",
         "active": ["lead", "tl"], "edges": [("lead", "tl", "create tasks")]},
        {"caption": "The lead spawns teammates. Each starts with only the lead's spawn prompt, not the lead's conversation.",
         "active": ["lead", "a", "b"], "edges": [("lead", "a", "spawn"), ("lead", "b", "spawn")]},
        {"caption": "Teammates claim tasks themselves, under a lock. A claims task 1.",
         "active": ["a", "tl"], "edges": [("a", "tl", "claim 1: ok")]},
        {"caption": "B tries task 3 and is refused because it is blocked, so B claims task 2 instead.",
         "active": ["b", "tl"], "edges": [("b", "tl", "claim 3: blocked")]},
        {"caption": "Both work in the shared directory at the same time, on their own threads.",
         "active": ["a", "b", "ws"], "edges": [("a", "ws", ""), ("b", "ws", "")]},
        {"caption": "B completes task 2 and goes idle. The lead is notified with B's final message.",
         "active": ["b", "lead"], "edges": [("b", "lead", "idle notice")]},
        {"caption": "A completes task 1, which unblocks task 3, and messages B directly.",
         "active": ["a", "tl", "b"], "edges": [("a", "tl", "complete 1"), ("a", "b", "task 3 is free")]},
        {"caption": "The message wakes the idle B in the same conversation. B claims and finishes task 3.",
         "active": ["b", "tl"], "edges": [("b", "tl", "claim 3: ok")]},
        {"caption": "When everyone is idle and no mail is waiting, the lead gets one last turn to give the final answer.",
         "active": ["lead", "answer"], "edges": [("lead", "answer", "answer")], "hold": 4.5},
    ],
}
