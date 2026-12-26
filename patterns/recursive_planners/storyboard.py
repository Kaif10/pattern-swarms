"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz recursive_planners`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'Recursive planners and isolated workers (Cursor, February 2026)',
 'nodes': {'root': {'label': 'Root planner\nnever codes', 'pos': (14, 48), 'kind': 'agent', 'w': 17},
           'sub': {'label': 'Subplanner\nnever codes', 'pos': (14, 26), 'kind': 'agent', 'w': 17},
           'w1': {'label': 'Worker 1\nown repo copy', 'pos': (52, 51), 'kind': 'agent', 'w': 17},
           'w2': {'label': 'Worker 2\nown repo copy', 'pos': (52, 37), 'kind': 'agent', 'w': 17},
           'w3': {'label': 'Worker 3\nown repo copy', 'pos': (52, 23), 'kind': 'agent', 'w': 17},
           'repo': {'label': 'Shared\ngit repo', 'pos': (86, 37), 'kind': 'store', 'w': 17},
           'answer': {'label': 'Final answer',
                      'pos': (52, 7),
                      'kind': 'output',
                      'w': 17,
                      'tag': 'our benchmark step'}},
 'frames': [{'caption': 'The root planner owns the whole goal. It studies the current state of the repo but never '
                        'writes code.',
             'active': ['root', 'repo'],
             'edges': [('repo', 'root', 'current state')]},
            {'caption': "It hands out a specific, targeted task. It isn't told who picks the task up, or when.",
             'active': ['root', 'w1'],
             'edges': [('root', 'w1', 'task')]},
            {'caption': 'When its scope can be split, it spawns a subplanner that fully owns a narrower slice. '
                        'Subplanners can do the same.',
             'active': ['root', 'sub'],
             'edges': [('root', 'sub', 'slice')],
             'note': "Cursor's runs peaked at several hundred agents. Our build caps a run at 16 tasks and 4 "
                     'subplanners.'},
            {'caption': 'The subplanner hands out tasks for its own slice.',
             'active': ['sub', 'w2', 'w3'],
             'edges': [('sub', 'w2', 'task'), ('sub', 'w3', 'task')]},
            {'caption': 'Each worker knows only its own task and works in its own copy. Workers push their own '
                        'changes: there is no integrator.',
             'active': ['w1', 'w2', 'w3', 'repo'],
             'edges': [('w1', 'repo', 'push'), ('w2', 'repo', 'push'), ('w3', 'repo', 'push')]},
            {'caption': 'A finished worker writes one handoff: what it did, plus concerns, deviations and findings. '
                        'It goes only to the planner that asked.',
             'active': ['w1', 'root'],
             'edges': [('w1', 'root', 'handoff')]},
            {'caption': 'The handoff arrives as a follow-up message. The planner pulls in the latest repo and can '
                        'keep planning.',
             'active': ['root', 'w1'],
             'edges': [('root', 'w1', 'new task')]},
            {'caption': "The subplanner gets its own workers' handoffs, then passes what matters up to the planner "
                        'above it.',
             'active': ['w2', 'w3', 'sub', 'root'],
             'edges': [('w2', 'sub', 'handoff'), ('w3', 'sub', 'handoff'), ('sub', 'root', 'handoff')]},
            {'caption': 'There is no judge. The result is the codebase itself.',
             'active': ['root', 'repo', 'answer'],
             'edges': [('root', 'answer', '')],
             'note': 'Cursor gives no stopping rule. Ours: stop when the root planner has nothing outstanding, then '
                     'ask it for the answer.'}]}
