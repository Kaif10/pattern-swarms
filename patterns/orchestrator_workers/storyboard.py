"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz orchestrator_workers`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'Orchestrator-workers (Anthropic research system)',
 'nodes': {'task': {'label': 'Task', 'pos': (10, 50), 'kind': 'output', 'w': 12},
           'lead': {'label': 'Lead agent', 'pos': (40, 50), 'kind': 'agent', 'w': 17},
           'memory': {'label': 'Memory\nplan, phase summaries', 'pos': (76, 50), 'kind': 'store', 'w': 22},
           's1': {'label': 'Subagent 1', 'pos': (14, 28), 'kind': 'agent', 'w': 17},
           's2': {'label': 'Subagent 2', 'pos': (40, 28), 'kind': 'agent', 'w': 17},
           's3': {'label': 'Subagent 3', 'pos': (66, 28), 'kind': 'agent', 'w': 17},
           'cite': {'label': 'CitationAgent', 'pos': (90, 28), 'kind': 'agent', 'w': 16, 'tag': 'original only'},
           'ws': {'label': 'Shared files', 'pos': (40, 7), 'kind': 'store', 'w': 40},
           'answer': {'label': 'Final report', 'pos': (88, 7), 'kind': 'output', 'w': 16}},
 'frames': [{'caption': 'The lead agent receives the task and thinks through its approach.',
             'active': ['task', 'lead'],
             'edges': [('task', 'lead', 'task')]},
            {'caption': 'It judges how complex the task is and how many subagents that needs: 1 for a simple fact, '
                        'more than 10 for complex research.',
             'active': ['lead'],
             'edges': []},
            {'caption': 'It saves its plan to memory before starting any subagents.',
             'active': ['lead', 'memory'],
             'edges': [('lead', 'memory', 'save plan')]},
            {'caption': 'It starts several subagents in parallel, each with a brief: objective, output format, tools '
                        'and sources, boundaries.',
             'active': ['lead', 's1', 's2', 's3'],
             'edges': [('lead', 's1', 'brief'), ('lead', 's2', 'brief'), ('lead', 's3', 'brief')]},
            {'caption': 'Each subagent searches on its own, in its own context window, and judges each result before '
                        'its next step. It can save work to files.',
             'active': ['s1', 's2', 's3', 'ws'],
             'edges': [('s1', 'ws', ''), ('s2', 'ws', ''), ('s3', 'ws', '')],
             'note': 'Original: web search and company tools. Our web benchmarks: web search and fetch. Our offline '
                     'harness: files and Python.'},
            {'caption': 'Each returns condensed findings, not its whole transcript. The lead waits for the whole set '
                        'to finish.',
             'active': ['s1', 's2', 's3', 'lead'],
             'edges': [('s1', 'lead', 'findings'), ('s2', 'lead', 'findings'), ('s3', 'lead', 'findings')]},
            {'caption': 'The lead synthesises the findings and decides whether more research is needed. If so, it '
                        'starts more subagents.',
             'active': ['lead', 's1', 's2'],
             'edges': [('lead', 's1', 'follow-up'), ('lead', 's2', 'follow-up')]},
            {'caption': 'When it has enough, the lead writes the report itself, never through a subagent.',
             'active': ['lead'],
             'edges': []},
            {'caption': 'A CitationAgent then attaches a source to each claim, and the report is returned.',
             'active': ['cite', 'answer'],
             'edges': [('lead', 'cite', 'report'), ('cite', 'answer', 'cited')],
             'note': 'Our build skips the CitationAgent, because it adds citations without changing the answer. The '
                     "lead's report is the answer."}]}
