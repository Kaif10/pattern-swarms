"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz claim_board`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'Leaderless agents claiming work through git (Carlini, Anthropic)',
 'nodes': {'up': {'label': 'Shared bare\ngit repo', 'pos': (50, 50), 'kind': 'store', 'w': 22},
           'c1': {'label': 'Clone 1', 'pos': (16, 32), 'kind': 'store', 'w': 14},
           'c2': {'label': 'Clone 2', 'pos': (84, 32), 'kind': 'store', 'w': 14},
           'a1': {'label': 'Agent 1', 'pos': (16, 15), 'kind': 'agent', 'w': 14},
           'a2': {'label': 'Agent 2', 'pos': (84, 15), 'kind': 'agent', 'w': 14},
           'locks': {'label': 'Lock files\ncurrent_tasks/', 'pos': (50, 30), 'kind': 'store', 'w': 22},
           'rep': {'label': 'Reporter\nread-only',
                   'pos': (86, 50),
                   'kind': 'output',
                   'w': 17,
                   'tag': 'our benchmark step'}},
 'frames': [{'caption': 'There is no orchestrator. Identical agents share one bare git repo, and it is their only '
                        'way to communicate. Two are shown.',
             'active': ['up', 'a1', 'a2'],
             'edges': [],
             'note': 'Carlini ran 16 agents, a few with special roles. Our build runs 4 identical ones.'},
            {'caption': 'Each agent starts in a fresh container with its own clone and no memory. It reads the notes '
                        'and lock files others left.',
             'active': ['up', 'c1', 'c2', 'a1', 'a2'],
             'edges': [('up', 'c1', 'clone'), ('up', 'c2', 'clone')],
             'note': 'Our build uses a separate folder per session instead of a Docker container.'},
            {'caption': 'Each decides for itself what to do next. Here both pick the same task and write a lock file '
                        'for it.',
             'active': ['a1', 'a2', 'c1', 'c2'],
             'edges': [('a1', 'c1', 'write lock'), ('a2', 'c2', 'write lock')]},
            {'caption': 'Agent 1 pushes first, so it holds the lock.',
             'active': ['a1', 'c1', 'up', 'locks'],
             'edges': [('c1', 'up', 'push: accepted')]},
            {'caption': "Agent 2's push is rejected. Git settles the race, not a coordinator.",
             'active': ['a2', 'c2', 'up'],
             'edges': [('c2', 'up', 'push: rejected')]},
            {'caption': 'Agent 2 pulls, sees the task is taken, and picks a different one.',
             'active': ['a2', 'c2', 'locks'],
             'edges': [('up', 'c2', 'pull')]},
            {'caption': "Each agent does its task, pulls, merges the others' changes itself, pushes, and removes its "
                        'lock.',
             'active': ['a1', 'a2', 'c1', 'c2', 'up'],
             'edges': [('c1', 'up', 'push work'), ('c2', 'up', 'push work')]},
            {'caption': 'When a session ends, the loop starts a new one with a fresh clone and an empty context. The '
                        'original loop runs forever.',
             'active': ['a1', 'c1', 'up'],
             'edges': [('up', 'c1', 'fresh clone')],
             'note': 'Our build stops after 3 sessions per agent, or at 70% of the token budget.'},
            {'caption': 'The result is whatever is in the shared repo.',
             'active': ['up', 'rep'],
             'edges': [('up', 'rep', 'final files')],
             'note': 'The original has no reporter. Ours reads the final repo and states the answer in the '
                     "benchmark's format."}]}
