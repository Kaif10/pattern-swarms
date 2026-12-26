"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz single_writer_reviewer`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'One writer, a clean-context reviewer (Cognition)',
 'nodes': {'writer': {'label': 'Writer\nthe only agent that writes', 'pos': (50, 50), 'kind': 'agent', 'w': 28},
           'helper': {'label': 'Helper\nread-only', 'pos': (14, 30), 'kind': 'agent', 'w': 20},
           'ws': {'label': 'Code', 'pos': (50, 30), 'kind': 'store', 'w': 18},
           'diff': {'label': 'Diff', 'pos': (86, 30), 'kind': 'store', 'w': 16},
           'reviewer': {'label': 'Reviewer\nnever sees the task', 'pos': (80, 8), 'kind': 'agent', 'w': 26},
           'answer': {'label': 'Finished work', 'pos': (14, 8), 'kind': 'output', 'w': 18}},
 'groups': [{'label': 'Only the writer writes here', 'nodes': ['writer', 'ws']}],
 'frames': [{'caption': 'One agent does all the writing, in one continuous context. Other agents add intelligence, '
                        'not changes.',
             'active': ['writer', 'ws'],
             'edges': [('writer', 'ws', 'write, run')]},
            {'caption': 'It can ask a read-only helper a well-defined question. It waits for the answer: nothing '
                        'runs in parallel.',
             'active': ['writer', 'helper'],
             'edges': [('writer', 'helper', 'question'), ('helper', 'writer', 'answer')],
             'note': "Helpers come from Cognition's first post, which describes Claude Code's subagents this way."},
            {'caption': 'When the work is ready, a reviewer with a completely clean context gets the diff. It never '
                        "sees the task or the writer's reasoning.",
             'active': ['diff', 'reviewer'],
             'edges': [('ws', 'diff', 'diff'), ('diff', 'reviewer', 'review')],
             'note': "Our build also shows it the writer's final answer, because some benchmark tasks change no "
                     'files.'},
            {'caption': 'It rediscovers what it needs by reading the code from scratch, so it can question choices '
                        'the writer took for granted.',
             'active': ['reviewer', 'ws'],
             'edges': [('ws', 'reviewer', 'read')]},
            {'caption': 'It reports what it found, such as logic errors and missing edge cases.',
             'active': ['reviewer', 'writer'],
             'edges': [('reviewer', 'writer', 'findings')]},
            {'caption': 'The writer filters the findings using its wider context, such as what the user asked for, '
                        'and fixes the ones it keeps.',
             'active': ['writer', 'ws'],
             'edges': [('writer', 'ws', 'fix')]},
            {'caption': 'The two go around again until most bugs are resolved.',
             'active': ['reviewer', 'writer', 'answer'],
             'edges': [('writer', 'answer', 'done')],
             'note': 'Cognition gives no limit. Our build stops when nothing is found or kept, or after 3 rounds, '
                     'with a fresh reviewer each time.'}]}
