"""Strictly sequential planning: craft a target item from raw materials through a recipe chain.

Every step depends on the state left by the previous ones and resources are tight, so the work
cannot be split into independent parts. Published scaling studies report multi-agent systems doing
worst on this kind of task; it is here to test that. Graded by simulating the plan (1 or 0).
"""
import json
import random
from collections import Counter

from swarmbench.task import Grade, TaskInstance, extract_json

SYL = ["or", "bak", "ith", "ulm", "zen", "tar", "quo", "vex", "nim", "dra", "sol", "fen", "gry", "wom"]


def simulate(steps, recipes, inventory, target):
    """Returns (ok, reason)."""
    if not isinstance(steps, list) or not steps:
        return False, "no steps given"
    inv = Counter(inventory)
    for n, item in enumerate(steps, 1):
        if item not in recipes:
            return False, f"step {n}: {item!r} has no recipe"
        for ing, qty in recipes[item].items():
            if inv[ing] < qty:
                return False, f"step {n}: not enough {ing} to craft {item}"
            inv[ing] -= qty
        inv[item] += 1
    return (True, "target crafted") if inv[target] >= 1 else (False, "plan is valid but never crafts the target")


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    for attempt in range(200):
        rng = random.Random(f"crafting-{seed}-{difficulty}-{attempt}")
        used = set()

        def name():
            while True:
                w = "".join(rng.choice(SYL) for _ in range(2))
                if w not in used:
                    used.add(w)
                    return w

        depth = 2 + difficulty
        levels = [[name() for _ in range(5)]]  # raw materials
        recipes = {}
        for lvl in range(1, depth + 1):
            items = [name() for _ in range(1 if lvl == depth else 3)]
            for it in items:
                pool = levels[-1] + (levels[-2] if lvl > 1 else [])
                recipes[it] = {ing: rng.choice([1, 1, 2]) for ing in rng.sample(pool, 2)}
            levels.append(items)
        target = levels[-1][0]

        plan, need = [], Counter()

        def craft(item):
            if item not in recipes:
                need[item] += 1
                return
            for ing, qty in recipes[item].items():
                for _ in range(qty):
                    craft(ing)
            plan.append(item)

        craft(target)
        if 8 * difficulty <= len(plan) <= 30 * difficulty:
            break
    raw = levels[0]
    inventory = {r: need[r] + (1 if rng.random() < 0.3 else 0) for r in raw}  # tight: little or no slack
    order = list(recipes)
    rng.shuffle(order)
    prompt = (
        f"You must craft one `{target}`. Each crafting step makes exactly one unit of an item and consumes its ingredients.\n\n"
        "Starting inventory: " + ", ".join(f"{inventory[r]} {r}" for r in raw) + ".\n\nRecipes (one unit each):\n"
        + "\n".join(f"- {it}: " + " + ".join(f"{q} {ing}" for ing, q in recipes[it].items()) for it in order)
        + "\n\nRaw materials cannot be crafted and are limited, so crafting items the target does not need can make it "
        "unreachable. Give the full sequence of crafting steps, in order, each step naming the item crafted. A step is "
        "invalid if its ingredients are not in the inventory at that moment, and any invalid step fails the whole plan.\n\n"
        'End your final message with a JSON object of the form {"steps": ["item", "item", ...]}.'
    )

    def grade(answer, ws):
        ok, reason = simulate((extract_json(answer) or {}).get("steps"), recipes, inventory, target)
        return Grade(1.0 if ok else 0.0, reason)

    return TaskInstance(
        id=f"crafting-s{seed}-d{difficulty}", family="crafting", prompt=prompt, files={},
        grade=grade, reference=lambda ws: json.dumps({"steps": plan}),
    )
