"""Storyboard for the animated walkthrough in README.md. Rendered by `uv run python -m swarmbench.viz tournament_evolution`.
Captions show the published design (evidence in SOURCE.md). A "note" says where pattern.py or our benchmark runs differ."""

STORYBOARD = {'title': 'AI co-scientist: tournament and evolution (Google)',
 'nodes': {'sup': {'label': 'Supervisor', 'pos': (50, 53), 'kind': 'agent', 'w': 18},
           'gen': {'label': 'Generation', 'pos': (12, 40), 'kind': 'agent', 'w': 16},
           'refl': {'label': 'Reflection\nreviews', 'pos': (12, 21), 'kind': 'agent', 'w': 16},
           'pop': {'label': 'Hypotheses\nwith Elo ratings', 'pos': (50, 30), 'kind': 'store', 'w': 22},
           'prox': {'label': 'Proximity\nsimilarity', 'pos': (88, 40), 'kind': 'agent', 'w': 16},
           'rank': {'label': 'Ranking\ntournament', 'pos': (88, 21), 'kind': 'agent', 'w': 16},
           'meta': {'label': 'Meta-review', 'pos': (30, 6), 'kind': 'agent', 'w': 16},
           'evo': {'label': 'Evolution', 'pos': (70, 6), 'kind': 'agent', 'w': 16}},
 'frames': [{'caption': "The Supervisor turns the scientist's goal into a research plan, then assigns work to six "
                        'specialised agents.',
             'active': ['sup', 'gen', 'refl', 'prox', 'rank', 'meta', 'evo'],
             'edges': [],
             'note': 'Original: agents run continuously from a task queue. Ours: fixed rounds, up to 3, with '
                     'parallel work inside each.'},
            {'caption': 'Generation proposes hypotheses: from the literature, from simulated debates between '
                        'experts, and by chaining assumptions.',
             'active': ['gen', 'pop'],
             'edges': [('gen', 'pop', 'new hypotheses')],
             'note': 'Original: searches the web. Our GPQA runs: no web access. A hypothesis is a candidate answer.'},
            {'caption': 'Reflection reviews each one. Flawed ones are discarded early; the rest get deeper reviews '
                        'and join the tournament at Elo 1200.',
             'active': ['refl', 'pop'],
             'edges': [('pop', 'refl', 'review'), ('refl', 'pop', 'pass or discard')]},
            {'caption': 'Proximity measures how similar hypotheses are, so that similar ones are more likely to face '
                        'each other.',
             'active': ['prox', 'pop'],
             'edges': [('pop', 'prox', 'compare'), ('prox', 'pop', 'similarity')]},
            {'caption': 'Ranking runs the matches: multi-turn debates for the top-ranked, single-turn comparisons '
                        'for the rest. Elo ratings update.',
             'active': ['rank', 'pop'],
             'edges': [('pop', 'rank', 'pairs'), ('rank', 'pop', 'winners')]},
            {'caption': 'Evolution creates new hypotheses from the top-ranked ones: combining, simplifying, thinking '
                        'differently. It never replaces the originals.',
             'active': ['evo', 'pop'],
             'edges': [('pop', 'evo', 'top ranked'), ('evo', 'pop', 'new hypotheses')]},
            {'caption': 'Meta-review finds recurring problems across reviews and debates. Its feedback is added to '
                        "every agent's prompt.",
             'active': ['meta', 'gen', 'refl', 'prox', 'rank', 'evo'],
             'edges': [('meta', 'gen', ''),
                       ('meta', 'refl', ''),
                       ('meta', 'prox', ''),
                       ('meta', 'rank', ''),
                       ('meta', 'evo', 'feedback')]},
            {'caption': 'Every new hypothesis is reviewed and must compete too. The cycle repeats, and the ideas '
                        'improve.',
             'active': ['gen', 'evo', 'refl', 'rank', 'pop'],
             'edges': [('gen', 'pop', ''), ('evo', 'pop', ''), ('pop', 'refl', ''), ('pop', 'rank', '')]},
            {'caption': 'The scientist gets ranked hypotheses and a research overview. For GPQA, the highest-rated '
                        'answer is used.',
             'active': ['pop', 'sup'],
             'edges': [('pop', 'sup', 'top rated')],
             'note': 'Our build returns only the highest-rated answer. Google scored GPQA the same way.'}]}
