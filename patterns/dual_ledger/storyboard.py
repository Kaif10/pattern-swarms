"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz dual_ledger`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'Magentic-One: task and progress ledgers (Microsoft)',
 'nodes': {'orch': {'label': 'Orchestrator', 'pos': (50, 52), 'kind': 'agent', 'w': 20},
           'tl': {'label': 'Task ledger\nfacts, guesses, plan', 'pos': (14, 52), 'kind': 'store', 'w': 22},
           'pl': {'label': 'Progress ledger\n5 questions', 'pos': (86, 52), 'kind': 'store', 'w': 22},
           'thread': {'label': 'Shared conversation\nevery agent sees it', 'pos': (50, 33), 'kind': 'store', 'w': 28},
           'web': {'label': 'WebSurfer\nbrowses the web', 'pos': (12.5, 11), 'kind': 'agent', 'w': 20},
           'fs': {'label': 'FileSurfer\nreads files', 'pos': (37, 11), 'kind': 'agent', 'w': 20},
           'coder': {'label': 'Coder\nwrites code', 'pos': (62, 11), 'kind': 'agent', 'w': 20},
           'term': {'label': 'ComputerTerminal\nruns code, no LLM', 'pos': (87, 11), 'kind': 'agent', 'w': 21}},
 'frames': [{'caption': 'Outer loop: the Orchestrator lists the facts (given, to look up, to derive, educated '
                        'guesses), then writes a plan.',
             'active': ['orch', 'tl'],
             'edges': [('orch', 'tl', 'write')]},
            {'caption': 'It broadcasts the task ledger to the conversation that every agent sees.',
             'active': ['orch', 'thread'],
             'edges': [('orch', 'thread', 'task ledger')]},
            {'caption': 'Inner loop: before every step it answers five questions. Done? Looping? Progressing? Who '
                        'speaks next? With what instruction?',
             'active': ['orch', 'pl'],
             'edges': [('orch', 'pl', 'each step')]},
            {'caption': 'It picks one agent per step. Here the WebSurfer looks something up and reports back.',
             'active': ['orch', 'thread', 'web'],
             'edges': [('orch', 'thread', 'instruction'), ('thread', 'web', 'asks'), ('web', 'thread', 'reports')],
             'note': 'Original: a real Chromium browser. Our web benchmarks: web search and page fetch. Our offline '
                     'harness has no WebSurfer.'},
            {'caption': 'Next, the FileSurfer opens a file. It can only read, not edit.',
             'active': ['orch', 'thread', 'fs'],
             'edges': [('orch', 'thread', 'instruction'), ('thread', 'fs', 'asks'), ('fs', 'thread', 'contents')]},
            {'caption': "The Coder writes a program but can't run it. ComputerTerminal, which has no model, runs it "
                        'and posts the output.',
             'active': ['coder', 'term', 'thread'],
             'edges': [('coder', 'thread', 'code'), ('thread', 'term', 'run'), ('term', 'thread', 'output')]},
            {'caption': 'If the team is looping or not making progress, a stall counter goes up.',
             'active': ['orch', 'pl'],
             'edges': [('pl', 'orch', 'stalled')]},
            {'caption': 'When it passes 2, the Orchestrator works out what went wrong, rewrites the facts and plan, '
                        "and clears every agent's context.",
             'active': ['orch', 'tl', 'thread', 'web', 'fs', 'coder', 'term'],
             'edges': [('orch', 'tl', 'rewrite'), ('orch', 'thread', 'clear, new plan')]},
            {'caption': 'When the request is satisfied, or a limit is reached, it reviews the conversation and gives '
                        'a final answer or its best guess.',
             'active': ['orch', 'thread'],
             'edges': [('thread', 'orch', 'review')]}]}
