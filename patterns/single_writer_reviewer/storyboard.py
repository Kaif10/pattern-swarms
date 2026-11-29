"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz single_writer_reviewer`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "One writer, a clean-context reviewer (Cognition)",
    "nodes": {
        "writer": {"label": "Writer\nonly agent that can change files", "pos": (50, 50), "w": 30},
        "helper": {"label": "Helper\nread-only, one at a time", "pos": (14, 30), "w": 24},
        "ws": {"label": "Workspace", "pos": (50, 30), "kind": "store", "w": 18},
        "diff": {"label": "Diff since start\n+ final answer", "pos": (86, 30), "kind": "store", "w": 22},
        "reviewer": {"label": "Reviewer\nfresh, never sees the task", "pos": (86, 8), "w": 26},
        "answer": {"label": "Final answer", "pos": (14, 8), "kind": "output", "w": 14},
    },
    "groups": [{"label": "Only the writer can write here", "nodes": ["writer", "ws"]}],
    "frames": [
        {"caption": "A snapshot of the workspace is taken. The writer gets the task and is the only agent with tools that can change files.",
         "active": ["writer", "ws"]},
        {"caption": "It can ask read-only helpers well-defined questions. They answer one at a time and the writer waits for each.",
         "active": ["writer", "helper"], "edges": [("writer", "helper", "question"), ("helper", "writer", "answer")]},
        {"caption": "The writer does all the work itself and gives its final answer.",
         "active": ["writer", "ws"], "edges": [("writer", "ws", "write, run")]},
        {"caption": "A reviewer with a clean context gets only the diff and the final answer. It never sees the task or the writer's reasoning.",
         "active": ["diff", "reviewer"], "edges": [("ws", "diff", "diff"), ("diff", "reviewer", "review")]},
        {"caption": "It reports findings: logic errors, missing edge cases, and things the instructions themselves may have got wrong.",
         "active": ["reviewer", "writer"], "edges": [("reviewer", "writer", "findings")]},
        {"caption": "The writer filters each finding against its own context, keeping or rejecting it, then fixes what it kept.",
         "active": ["writer", "ws"], "edges": [("writer", "ws", "fix")]},
        {"caption": "Review repeats with a fresh reviewer until there are no findings, nothing is kept, or 3 rounds have run.",
         "active": ["reviewer", "writer", "answer"], "edges": [("writer", "answer", "answer")], "hold": 4.5},
    ],
}
