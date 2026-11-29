"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz single_agent`.
Each frame follows pattern.py's control flow (one agent in the harness's tool loop, core.Agent.send)."""

STORYBOARD = {
    "title": "Baseline: one agent in a tool loop",
    "nodes": {
        "task": {"label": "Task", "pos": (12, 48), "kind": "output", "w": 12},
        "agent": {"label": "Solver agent", "pos": (50, 48), "w": 20},
        "model": {"label": "Model", "pos": (88, 48), "w": 14},
        "tools": {"label": "Tools\nlist, read, write, run Python", "pos": (50, 24), "w": 30},
        "ws": {"label": "Working directory", "pos": (50, 6), "kind": "store", "w": 30},
        "answer": {"label": "Final answer", "pos": (88, 24), "kind": "output", "w": 14},
    },
    "frames": [
        {"caption": "One agent receives the task. It has the same four tools and the same model as every agent in every architecture.",
         "active": ["task", "agent"], "edges": [("task", "agent", "task")]},
        {"caption": "Each turn, the whole conversation so far goes to the model, which replies with text and tool calls.",
         "active": ["agent", "model"], "edges": [("agent", "model", "conversation"), ("model", "agent", "tool calls")]},
        {"caption": "The harness runs the tool calls in the working directory and adds the results to the conversation.",
         "active": ["agent", "tools", "ws"], "edges": [("agent", "tools", "run"), ("tools", "ws", "")]},
        {"caption": "This repeats until the model replies without a tool call, or after 40 turns or the run's token budget.",
         "active": ["agent", "model", "tools"], "edges": [("tools", "agent", "results")]},
        {"caption": "Its last message is the answer. Every architecture is compared against this, on the same instances.",
         "active": ["agent", "answer"], "edges": [("agent", "answer", "answer")], "hold": 4.5},
    ],
}
