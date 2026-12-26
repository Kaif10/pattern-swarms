"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz swarm_handoff`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'Handoffs: agents pass one conversation (OpenAI Swarm)',
 'nodes': {'hist': {'label': 'One shared conversation\nfull history kept', 'pos': (50, 30), 'kind': 'store', 'w': 30},
           'res': {'label': 'Research agent', 'pos': (14, 52), 'kind': 'agent', 'w': 20},
           'plan': {'label': 'Planning agent', 'pos': (86, 52), 'kind': 'agent', 'w': 20},
           'rep': {'label': 'Report writing agent', 'pos': (86, 8), 'kind': 'agent', 'w': 24},
           'task': {'label': 'Task', 'pos': (14, 30), 'kind': 'output', 'w': 12},
           'answer': {'label': 'Final answer', 'pos': (14, 8), 'kind': 'output', 'w': 16}},
 'frames': [{'caption': 'There is no supervisor. The task starts one conversation that every agent will share.',
             'active': ['task', 'hist'],
             'edges': [('task', 'hist', 'task')],
             'note': "These roles come from OpenAI's Agents SDK docs. Our τ-bench runs use Swarm's better-known "
                     'shape: triage, then specialists.'},
            {'caption': 'One agent is active at a time. It has its own instructions and tools, and adds its turns to '
                        'the conversation.',
             'active': ['res', 'hist'],
             'edges': [('res', 'hist', 'turns')]},
            {'caption': 'To hand off, it calls a function named after the next agent. Control moves as soon as that '
                        'call returns.',
             'active': ['res', 'plan'],
             'edges': [('res', 'plan', 'transfer_to_planning_agent')]},
            {'caption': 'The new agent sees the entire conversation so far. Only the instructions and tools change.',
             'active': ['plan', 'hist'],
             'edges': [('hist', 'plan', 'full history')]},
            {'caption': 'Any agent can hand off to another, as often as needed, including back again.',
             'active': ['plan', 'rep'],
             'edges': [('plan', 'rep', 'transfer')],
             'note': 'Swarm sets no limit by default. Our build stops allowing handoffs after 8.'},
            {'caption': 'When the active agent replies without handing off, the run ends and that reply is the '
                        'answer.',
             'active': ['rep', 'answer'],
             'edges': [('rep', 'answer', 'reply')]}]}
