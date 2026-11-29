"""Generated ordering puzzle with a unique solution and a minimal clue set; graded by exact match."""
import itertools
import json
import random

from swarmbench.task import Grade, TaskInstance, extract_json

NAMES = ["Asha", "Bram", "Cleo", "Dov", "Elin", "Faro", "Gwen", "Hugo"]


def holds(clue, pos) -> bool:
    kind, a, b, k = clue
    if kind == "left":
        return pos[a] < pos[b]
    if kind == "imm_left":
        return pos[a] + 1 == pos[b]
    if kind == "adjacent":
        return abs(pos[a] - pos[b]) == 1
    if kind == "not_adjacent":
        return abs(pos[a] - pos[b]) != 1
    if kind == "dist":
        return abs(pos[a] - pos[b]) == k
    if kind == "end":
        return pos[a] in (1, len(pos))
    if kind == "not_at":
        return pos[a] != k
    raise ValueError(kind)


def text(clue) -> str:
    kind, a, b, k = clue
    return {
        "left": f"{a} stands somewhere to the left of {b}.",
        "imm_left": f"{a} stands immediately to the left of {b}.",
        "adjacent": f"{a} and {b} stand next to each other.",
        "not_adjacent": f"{a} and {b} do not stand next to each other.",
        "dist": f"There are exactly {k - 1} people between {a} and {b}.",
        "end": f"{a} stands at one of the two ends of the row.",
        "not_at": f"{a} is not in position {k}.",
    }[kind]


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    rng = random.Random(f"logic_grid-{seed}-{difficulty}")
    n = min(4 + difficulty, len(NAMES))
    names = NAMES[:n]
    order = names[:]
    rng.shuffle(order)
    truth = {p: i + 1 for i, p in enumerate(order)}

    pool = []
    for a, b in itertools.permutations(names, 2):
        if truth[a] < truth[b]:
            pool.append(("left", a, b, 0))
        if truth[a] + 1 == truth[b]:
            pool.append(("imm_left", a, b, 0))
        if a < b:
            d = abs(truth[a] - truth[b])
            pool.append(("adjacent" if d == 1 else "not_adjacent", a, b, 0))
            if d >= 2:
                pool.append(("dist", a, b, d))
    for a in names:
        if truth[a] in (1, n):
            pool.append(("end", a, "", 0))
        pool.append(("not_at", a, "", rng.choice([i for i in range(1, n + 1) if i != truth[a]])))
    rng.shuffle(pool)

    worlds = [dict(zip(p, range(1, n + 1))) for p in itertools.permutations(names)]

    def survivors(clues):
        return [w for w in worlds if all(holds(c, w) for c in clues)]

    clues, alive = [], worlds
    for c in pool:
        if len(alive) == 1:
            break
        narrowed = [w for w in alive if holds(c, w)]
        if len(narrowed) < len(alive):
            clues.append(c)
            alive = narrowed
    for c in list(clues):  # drop redundant clues so every remaining one is needed
        rest = [x for x in clues if x != c]
        if len(survivors(rest)) == 1:
            clues = rest
    assert survivors(clues) == [truth]

    prompt = (
        f"{n} people ({', '.join(names)}) stand in a single row facing you, in positions 1 (far left) to {n} (far right).\n\n"
        + "\n".join(f"{i}. {text(c)}" for i, c in enumerate(clues, 1))
        + "\n\nExactly one arrangement satisfies every clue. Find it. End your final message with a JSON object of "
        'the form {"order": ["name in position 1", "name in position 2", ...]}.'
    )

    def grade(answer, ws):
        got = (extract_json(answer) or {}).get("order")
        return Grade(1.0 if got == order else 0.0, "exact match" if got == order else f"expected {order}, got {got}")

    return TaskInstance(
        id=f"logic_grid-s{seed}-d{difficulty}", family="logic_grid", prompt=prompt, files={},
        grade=grade, reference=lambda ws: json.dumps({"order": order}),
    )
