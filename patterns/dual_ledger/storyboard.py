"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz dual_ledger`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "Magentic-One: task and progress ledgers (Microsoft)",
    "nodes": {
        "orch": {"label": "Orchestrator", "pos": (50, 52), "w": 20},
        "tl": {"label": "Task ledger\nfacts, guesses, plan", "pos": (16, 52), "kind": "store", "w": 22},
        "pl": {"label": "Progress ledger\n5 questions", "pos": (84, 52), "kind": "store", "w": 22},
        "thread": {"label": "Shared thread", "pos": (50, 34), "kind": "store", "w": 22},
        "fs": {"label": "FileSurfer\nreads files", "pos": (16, 14), "w": 18},
        "coder": {"label": "Coder\nwrites code, cannot run it", "pos": (50, 14), "w": 24},
        "term": {"label": "ComputerTerminal\nruns code, no LLM", "pos": (84, 14), "w": 22},
    },
    "frames": [
        {"caption": "Outer loop: the Orchestrator surveys the facts (given, to look up, to derive, educated guesses) and writes a plan.",
         "active": ["orch", "tl"], "edges": [("orch", "tl", "write")]},
        {"caption": "The task ledger is broadcast to the shared thread that every agent sees.",
         "active": ["orch", "thread"], "edges": [("orch", "thread", "task ledger")]},
        {"caption": "Inner loop: before every step it answers five questions. Done? Looping? Progressing? Who speaks next? What instruction?",
         "active": ["orch", "pl"], "edges": [("orch", "pl", "each step")]},
        {"caption": "It asks FileSurfer to read a file. The file's contents are FileSurfer's reply.",
         "active": ["orch", "fs", "thread"], "edges": [("orch", "fs", "instruction"), ("fs", "thread", "file text")]},
        {"caption": "The Coder writes a Python code block. It runs nothing itself.",
         "active": ["orch", "coder", "thread"], "edges": [("orch", "coder", "instruction"), ("coder", "thread", "code")]},
        {"caption": "ComputerTerminal, which has no model, runs the latest code block and posts the output.",
         "active": ["term", "thread"], "edges": [("thread", "term", "code"), ("term", "thread", "output")]},
        {"caption": "No progress, or the team is looping: the stall counter goes up.",
         "active": ["orch", "pl"], "edges": [("pl", "orch", "stalled")]},
        {"caption": "Above 2 stalls it re-plans: updates the facts, explains the root cause, writes a new plan. Every agent's context is cleared.",
         "active": ["orch", "tl", "thread"], "edges": [("orch", "tl", "rewrite"), ("orch", "thread", "clear")]},
        {"caption": "When the ledger says the request is satisfied, the Orchestrator reviews the thread and writes the final answer.",
         "active": ["orch"], "hold": 4.5},
    ],
}
