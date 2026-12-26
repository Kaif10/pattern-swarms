"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz agent_teams`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'Agent teams (Claude Code)',
 'nodes': {'lead': {'label': 'Team lead', 'pos': (50, 52), 'kind': 'agent', 'w': 16},
           'tl': {'label': 'Shared task list\n1   2   3 (blocked by 1)', 'pos': (50, 34), 'kind': 'store', 'w': 28},
           'a': {'label': 'Teammate A', 'pos': (13, 28), 'kind': 'agent', 'w': 16},
           'b': {'label': 'Teammate B', 'pos': (87, 28), 'kind': 'agent', 'w': 16},
           'mail': {'label': 'Mailbox\none inbox per agent', 'pos': (50, 20), 'kind': 'store', 'w': 24},
           'ws': {'label': 'Shared working directory', 'pos': (50, 6), 'kind': 'store', 'w': 34},
           'answer': {'label': 'Synthesis', 'pos': (87, 52), 'kind': 'output', 'w': 14}},
 'frames': [{'caption': 'The lead creates tasks in a shared list. Task 3 depends on task 1, so it shows as blocked.',
             'active': ['lead', 'tl'],
             'edges': [('lead', 'tl', 'create tasks')]},
            {'caption': "The lead spawns teammates. Each gets its own context window and the lead's spawn prompt, "
                        "not the lead's conversation.",
             'active': ['lead', 'a', 'b'],
             'edges': [('lead', 'a', 'spawn'), ('lead', 'b', 'spawn')]},
            {'caption': 'Teammates pick up unassigned, unblocked tasks themselves: A takes task 1 and B takes task '
                        '2. The lead can also assign tasks.',
             'active': ['a', 'b', 'tl'],
             'edges': [('a', 'tl', 'claim 1'), ('b', 'tl', 'claim 2')]},
            {'caption': 'They work at the same time, each in its own session, in the same project.',
             'active': ['a', 'b', 'ws'],
             'edges': [('a', 'ws', ''), ('b', 'ws', '')]},
            {'caption': "B finishes and goes idle. The lead is notified automatically, with B's final answer.",
             'active': ['b', 'lead'],
             'edges': [('b', 'lead', 'idle notice + answer')]},
            {'caption': 'A completes task 1, which unblocks task 3 automatically.',
             'active': ['a', 'tl'],
             'edges': [('a', 'tl', 'complete 1')]},
            {'caption': 'A messages B directly, without going through the lead. The message wakes B in the same '
                        'conversation.',
             'active': ['a', 'mail', 'b'],
             'edges': [('a', 'mail', 'message'), ('mail', 'b', 'wakes B')]},
            {'caption': 'B claims task 3, now unblocked, and finishes it.',
             'active': ['b', 'tl'],
             'edges': [('b', 'tl', 'claim 3')]},
            {'caption': "The lead synthesises the team's findings.",
             'active': ['lead', 'answer'],
             'edges': [('lead', 'answer', '')],
             'note': 'Our build ends the run once everyone is idle, with one last lead turn for the answer. In '
                     'Claude Code, the user ends the session.'}]}
