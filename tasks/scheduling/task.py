"""Open-ended optimisation: schedule dependent jobs on workers to minimise makespan.

Invalid schedules score 0. Valid ones score reference_makespan / makespan (capped at 1), where the
reference is the best of many randomised list schedules, so "good enough" and "optimal" are told apart.
"""
import json
import random

from swarmbench.task import Grade, TaskInstance, extract_json


def list_schedule(jobs, deps, dur, workers, priority):
    end, free, sched, remaining = {}, [0] * workers, [], set(jobs)
    while remaining:
        ready = [j for j in remaining if all(d in end for d in deps[j])]
        j = min(ready, key=lambda x: (priority[x], x))
        earliest = max([end[d] for d in deps[j]], default=0)
        w = min(range(workers), key=lambda k: (max(free[k], earliest), k))
        start = max(free[w], earliest)
        free[w] = end[j] = start + dur[j]
        sched.append({"job": j, "worker": w, "start": start})
        remaining.discard(j)
    return max(end.values()), sched


def validate(schedule, jobs, deps, dur, workers):
    """Returns (makespan, None) or (None, reason)."""
    if not isinstance(schedule, list):
        return None, "no schedule list found"
    seen, spans = {}, {w: [] for w in range(workers)}
    for item in schedule:
        try:
            j, w, s = item["job"], item["worker"], item["start"]
        except (TypeError, KeyError):
            return None, f"malformed entry: {item}"
        if j not in dur or j in seen:
            return None, f"unknown or repeated job: {j}"
        if w not in spans or isinstance(s, bool) or not isinstance(s, int) or s < 0:
            return None, f"bad worker or start for {j}"
        seen[j] = (s, s + dur[j])
        spans[w].append(seen[j])
    if len(seen) != len(jobs):
        return None, "not every job is scheduled"
    for w, ss in spans.items():
        ss.sort()
        if any(a[1] > b[0] for a, b in zip(ss, ss[1:])):
            return None, f"worker {w} has overlapping jobs"
    for j in jobs:
        if any(seen[d][1] > seen[j][0] for d in deps[j]):
            return None, f"{j} starts before a dependency finishes"
    return max(e for _, e in seen.values()), None


def generate(seed: int, difficulty: int = 1) -> TaskInstance:
    rng = random.Random(f"scheduling-{seed}-{difficulty}")
    n, workers = 6 + 4 * difficulty, 2 + (difficulty > 1)
    jobs = [f"J{i}" for i in range(1, n + 1)]
    dur = {j: rng.randint(1, 9) for j in jobs}
    deps = {j: sorted(rng.sample(jobs[:i], min(i, rng.choice([0, 0, 1, 1, 2])))) for i, j in enumerate(jobs)}

    best = list_schedule(jobs, deps, dur, workers, {j: -dur[j] for j in jobs})
    for _ in range(400):
        cand = list_schedule(jobs, deps, dur, workers, {j: rng.random() for j in jobs})
        if cand[0] < best[0]:
            best = cand
    ref_makespan, ref_schedule = best

    table = "\n".join(f"- {j}: duration {dur[j]}, depends on {', '.join(deps[j]) or 'nothing'}" for j in jobs)
    prompt = (
        f"Schedule {n} jobs on {workers} identical workers (numbered 0 to {workers - 1}) so that the makespan "
        "(the time the last job finishes) is as small as you can make it.\n\n"
        f"{table}\n\n"
        "Rules: every job runs exactly once, without interruption, on one worker; a worker runs one job at a time; "
        "a job may start only once all of its dependencies have finished; start times are non-negative integers.\n\n"
        "An invalid schedule scores zero, and valid schedules are scored by how short their makespan is, so verify "
        'validity and then optimise. End your final message with a JSON object of the form '
        '{"schedule": [{"job": "J1", "worker": 0, "start": 0}, ...]}.'
    )

    def grade(answer, ws):
        makespan, problem = validate((extract_json(answer) or {}).get("schedule"), jobs, deps, dur, workers)
        if problem:
            return Grade(0.0, f"invalid: {problem}")
        return Grade(min(1.0, ref_makespan / makespan), f"makespan {makespan} vs reference {ref_makespan}")

    return TaskInstance(
        id=f"scheduling-s{seed}-d{difficulty}", family="scheduling", prompt=prompt, files={},
        grade=grade, reference=lambda ws: json.dumps({"schedule": ref_schedule}),
    )
