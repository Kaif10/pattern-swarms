"""Work out what each published tau-bench dialog cost, from the saved Claude Code transcripts.

  python benchmarks/tau_bench/tau_cost.py <workflow transcripts dir> <grid config.json> <out.json>

The tau-bench runner didn't save costs, but every agent session kept a transcript with token counts. This prices them
at Haiku 4.5's API rates (USD per million tokens: input 1, output 5, cache write 1.25 for 5 minutes or 2 for an hour,
cache read 0.10). On BrowseComp sessions where Claude Code recorded a cost, the same formula came out 3-5% lower.

Only the store's agents count: the simulated customer (Sonnet) is left out. The runner let some chats continue after a
handover to a human had ended the episode, when no action could count any more. Sessions that started after the end are
reported apart as `after_end_usd` and are not part of `cost_usd`.
"""
import collections
import glob
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

FOLDER = re.compile(r"([\w.-]+)[/\\]+(swarm_cs|single_agent|orchestrator_workers)[/\\]+t(\d+)\b")
ENDED = ("episode already ended", "Episode concluded", "episode has ended")


def session(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    m = FOLDER.search(text[:20000])
    if not m:
        return None
    usage, models, times = {}, set(), []
    for line in text.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("timestamp"):
            times.append(d["timestamp"])
        msg = d.get("message") or {}
        if d.get("type") == "assistant" and msg.get("usage"):
            usage[msg.get("id")] = msg["usage"]
            models.add(str(msg.get("model")))
    if any("sonnet" in x for x in models):  # the simulated customer
        return None
    cost = 0.0
    for u in usage.values():
        hour = (u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens", 0)
        write = (u.get("cache_creation_input_tokens") or 0) - hour
        cost += (u.get("input_tokens", 0) + 1.25 * write + 2 * hour + 0.1 * (u.get("cache_read_input_tokens") or 0)
                 + 5 * u.get("output_tokens", 0)) / 1e6
    return {"key": (m[1], m[2], int(m[3])), "cost": cost, "start": min(times), "ended": any(e in text for e in ENDED)}


def main():
    transcripts, config, out = sys.argv[1:4]
    want = {}  # (run, setup, task) -> (pattern, task), for the dialogs the grid publishes
    for cell in json.load(open(config, encoding="utf-8"))["cells"]:
        if cell["benchmark"] == "tau_retail":
            for t in range(20):
                d = cell["dirs"].get(f"t{t}") or f"{cell['dirs']['base']}/t{t}"
                m = FOLDER.search(d)
                want[(m[1], m[2], int(m[3]))] = (cell["pattern"], t)
    dialogs = collections.defaultdict(list)
    with ThreadPoolExecutor(8) as ex:
        for s in ex.map(session, glob.glob(os.path.join(transcripts, "*", "agent-*.jsonl"))):
            if s and s["key"] in want:
                dialogs[want[s["key"]]].append(s)
    result = collections.defaultdict(dict)
    for (pattern, t), ss in sorted(dialogs.items()):
        ss.sort(key=lambda s: s["start"])
        end = next((i for i, s in enumerate(ss) if s["ended"]), len(ss))
        result[pattern][f"t{t}"] = {"cost_usd": round(sum(s["cost"] for s in ss[:end + 1]), 4),
                                    "after_end_usd": round(sum(s["cost"] for s in ss[end + 1:]), 4), "sessions": len(ss)}
    json.dump(result, open(out, "w", encoding="utf-8"), indent=1)
    for pattern, d in result.items():
        print(pattern, len(d), "dialogs", *(f"{k} {sum(x[k] for x in d.values()):.2f}" for k in ("cost_usd", "after_end_usd", "sessions")))


if __name__ == "__main__":
    main()
