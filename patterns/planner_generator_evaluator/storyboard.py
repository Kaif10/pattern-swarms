"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz planner_generator_evaluator`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'Planner, generator, evaluator (Anthropic, updated version)',
 'nodes': {'planner': {'label': 'Planner', 'pos': (12, 50), 'kind': 'agent', 'w': 16},
           'spec': {'label': 'Spec file', 'pos': (12, 28), 'kind': 'store', 'w': 16},
           'gen': {'label': 'Generator\none long session', 'pos': (38, 50), 'kind': 'agent', 'w': 20},
           'build': {'label': 'Handoff file', 'pos': (62, 50), 'kind': 'store', 'w': 14},
           'eval': {'label': 'Evaluator\ntuned to be sceptical', 'pos': (86, 50), 'kind': 'agent', 'w': 22},
           'qa': {'label': 'QA report file', 'pos': (86, 28), 'kind': 'store', 'w': 18},
           'ws': {'label': 'The work itself', 'pos': (38, 7), 'kind': 'store', 'w': 30}},
 'frames': [{'caption': 'The planner expands a short request into an ambitious, high-level spec. It leaves the '
                        'technical details open.',
             'active': ['planner', 'spec'],
             'edges': [('planner', 'spec', 'spec')]},
            {'caption': 'The generator builds the whole spec in one continuous session.',
             'active': ['gen', 'spec', 'ws'],
             'edges': [('spec', 'gen', 'read'), ('gen', 'ws', 'build')],
             'note': "This is Anthropic's updated harness. Its first version split the build into sprints, each with "
                     'an agreed contract.'},
            {'caption': 'It hands its work to QA. The agents communicate through files.',
             'active': ['gen', 'build'],
             'edges': [('gen', 'build', 'handoff')]},
            {'caption': 'The evaluator uses the work the way a user would, instead of just reading it.',
             'active': ['eval', 'build', 'ws'],
             'edges': [('build', 'eval', 'read'), ('eval', 'ws', 'test')],
             'note': 'Original: clicks through the live app with Playwright. Ours: runs and checks the work with '
                     'Python.'},
            {'caption': 'It lists the bugs it found and scores each criterion. Every criterion has a hard threshold.',
             'active': ['eval', 'qa'],
             'edges': [('eval', 'qa', 'scores, bugs')],
             'note': 'Original: depth, functionality, visual design, code quality. Ours: the first two, with a pass '
                     'mark of 7/10 that we chose.'},
            {'caption': 'If any criterion falls below its threshold, the round fails. The generator gets detailed '
                        'feedback and builds again.',
             'active': ['qa', 'gen'],
             'edges': [('qa', 'gen', 'failed: fix')]},
            {'caption': 'Build and QA repeat. The result is the finished work.',
             'active': ['gen', 'eval', 'ws'],
             'edges': [('gen', 'ws', '')],
             'note': "Anthropic's reported run took 3 rounds. Ours stops when every criterion passes or after 3, "
                     'then asks for the answer.'}]}
