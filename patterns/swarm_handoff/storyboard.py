"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz swarm_handoff`.
Each frame follows pattern.py's control flow; see the README's sequence diagram for the same run in text."""

STORYBOARD = {
    "title": "Handoffs: agents pass one conversation (OpenAI Swarm)",
    "nodes": {
        "hist": {"label": "One shared conversation\nreplayed unchanged", "pos": (50, 30), "kind": "store", "w": 30},
        "res": {"label": "Research agent\nstarts the run", "pos": (14, 52), "w": 20},
        "plan": {"label": "Planning agent", "pos": (86, 52), "w": 20},
        "rep": {"label": "Report writing agent", "pos": (86, 8), "w": 24},
        "task": {"label": "Task", "pos": (14, 30), "kind": "output", "w": 12},
        "answer": {"label": "Final answer", "pos": (14, 8), "kind": "output", "w": 14},
    },
    "frames": [
        {"caption": "There is no supervisor. The task becomes the first message of one conversation that every agent will share.",
         "active": ["task", "hist"], "edges": [("task", "hist", "task")]},
        {"caption": "The Research agent is active first. It works with the tools, adding its turns and tool results to the conversation.",
         "active": ["res", "hist"], "edges": [("res", "hist", "turns")]},
        {"caption": "It calls transfer_to_planning_agent. Control switches the moment the tool result is recorded.",
         "active": ["res", "plan"], "edges": [("res", "plan", "transfer")]},
        {"caption": "The Planning agent continues the identical conversation. Only the instructions change; nothing is summarised or added.",
         "active": ["plan", "hist"], "edges": [("hist", "plan", "same history")]},
        {"caption": "It hands off to the Report writing agent the same way.",
         "active": ["plan", "rep"], "edges": [("plan", "rep", "transfer")]},
        {"caption": "Whichever agent replies without handing off gives the final answer. After 8 transfers, transfers refuse.",
         "active": ["rep", "answer"], "edges": [("rep", "answer", "reply")], "hold": 4.5},
    ],
}
