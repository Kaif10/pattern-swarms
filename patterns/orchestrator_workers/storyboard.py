"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz orchestrator_workers`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "Orchestrator-workers (Anthropic research system)",
    "nodes": {
        "task": {"label": "Task", "pos": (10, 48), "kind": "output", "w": 12},
        "lead": {"label": "Lead agent", "pos": (50, 48)},
        "memory": {"label": "Memory\n.swarm/memory.md", "pos": (88, 48), "kind": "store", "w": 18},
        "s1": {"label": "Subagent 1", "pos": (22, 26)},
        "s2": {"label": "Subagent 2", "pos": (50, 26)},
        "s3": {"label": "Subagent 3", "pos": (78, 26)},
        "ws": {"label": "Shared working directory", "pos": (50, 6), "kind": "store", "w": 40},
        "answer": {"label": "Final answer", "pos": (88, 6), "kind": "output", "w": 12},
    },
    "frames": [
        {"caption": "The lead receives the task. It has the same file and Python tools as every agent, plus subagent and memory tools.",
         "active": ["task", "lead"], "edges": [("task", "lead", "task")]},
        {"caption": "It judges how complex the task is and how many subagents it needs, using the article's effort-scaling rules.",
         "active": ["lead"]},
        {"caption": "It saves its plan to memory before starting any subagents.",
         "active": ["lead", "memory"], "edges": [("lead", "memory", "save plan")]},
        {"caption": "In one turn it starts several subagents in parallel, each with a brief: objective, output format, tools and sources, boundaries.",
         "active": ["lead", "s1", "s2", "s3"],
         "edges": [("lead", "s1", "brief"), ("lead", "s2", "brief"), ("lead", "s3", "brief")]},
        {"caption": "Each subagent starts with a fresh context, works with the tools, and can write files in the shared directory.",
         "active": ["s1", "s2", "s3", "ws"], "edges": [("s1", "ws", ""), ("s2", "ws", ""), ("s3", "ws", "")]},
        {"caption": "Each returns a short, dense report, not its whole transcript, and names any files it wrote.",
         "active": ["s1", "s2", "s3", "lead"],
         "edges": [("s1", "lead", "report"), ("s2", "lead", "report"), ("s3", "lead", "report")]},
        {"caption": "The lead synthesises the reports and saves a phase summary to memory.",
         "active": ["lead", "memory"], "edges": [("lead", "memory", "summary")]},
        {"caption": "If more is needed it starts another round of subagents, up to 20 in total for the run.",
         "active": ["lead", "s1", "s2"], "edges": [("lead", "s1", "follow-up"), ("lead", "s2", "follow-up")]},
        {"caption": "When it has enough, the lead writes the final answer itself, never through a subagent.",
         "active": ["lead", "answer"], "edges": [("lead", "answer", "answer")], "hold": 4.0},
    ],
}
