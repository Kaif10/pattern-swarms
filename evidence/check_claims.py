"""Recount the claims about what the agents did, straight from the logs in this folder. Needs only Python 3.9+.

  python evidence/check_claims.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
failures = []


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def check(claim, found, expected, where):
    ok = found == expected
    failures.extend([] if ok else [claim])
    print(f"{'OK ' if ok else 'BAD'} {claim}: {found}{'' if ok else f' (expected {expected})'}\n      {where}")


def coding_logs(setup):
    return {p.stem: read(p) for p in sorted((HERE / "swebench" / setup / "logs").glob("*.jsonl"))}


def tool_calls(log, name):
    return [t["input"] for e in log for t in e.get("tools") or [] if t["name"] == name]


def web(benchmark, setup):
    return {r["question"]: r for r in read(HERE / "web" / benchmark / f"{setup}.jsonl")}


def coding():
    teams = coding_logs("agent_teams")
    names = {t: {c.get("name") for c in tool_calls(log, "spawn_teammate")} - {None} for t, log in teams.items()}  # a call without a name fails
    check("Anthropic's agent teams: different teammates created over 20 bugs", sum(map(len, names.values())), 50,
          "swebench/agent_teams/logs, tool spawn_teammate")
    check("  bugs where the lead created no teammate", [t for t, n in names.items() if not n], [], "same logs")
    resolved = {s: {t for t in teams if (p := HERE / "swebench" / s / "reports" / f"{t}.json").exists()
                    and json.loads(p.read_text(encoding="utf-8"))[t]["resolved"]}
                for s in ("single_agent_rerun", "agent_teams", "planner_generator_evaluator")}
    check("Corrected SWE-bench runs: bugs fixed (one agent, agent teams, planner-generator-evaluator)",
          [len(r) for r in resolved.values()], [14, 15, 16], "swebench/*/reports")
    one = resolved["single_agent_rerun"]
    check("  fixed by the planner-generator-evaluator and not by one agent",
          sorted(resolved["planner_generator_evaluator"] - one), ["django__django-15268", "sympy__sympy-16766"], "same files")
    check("  fixed by agent teams and not by one agent", sorted(resolved["agent_teams"] - one), ["sympy__sympy-16766"], "same files")
    check("  fixed by one agent and not by both teams",
          sorted(one - (resolved["agent_teams"] & resolved["planner_generator_evaluator"])), [], "same files")
    cost = {s: sum(e.get("cost") or 0 for log in coding_logs(s).values() for e in log if e["kind"] == "llm") for s in resolved}
    check("  cost against one agent's (agent teams, planner-generator-evaluator)",
          [round(cost[s] / cost["single_agent_rerun"], 1) for s in ("agent_teams", "planner_generator_evaluator")], [2.8, 2.9],
          "swebench/*/logs, field cost")
    cursor = coding_logs("recursive_planners")
    check("Cursor's planners: bugs where work was handed to a worker",
          sum(any(e["agent"].startswith("worker") for e in log) for log in cursor.values()), 20,
          "swebench/recursive_planners/logs, field agent")
    django = cursor["django__django-13821"]
    check("  agents used on django-13821", len({e["agent"] for e in django}), 15, "django__django-13821.jsonl")
    orders = [t["input"]["description"] for t in django[20]["tools"] if t["name"] == "create_task"]
    check("  same planner step orders the check updated and checks below 3.9.0 removed",
          [any(o.startswith("Update SQLite minimum version") for o in orders),
           any("remove those version guards" in o for o in orders)], [True, True], "django__django-13821.jsonl, line 21")
    review = coding_logs("single_writer_reviewer")["matplotlib__matplotlib-22865"]
    check("Cognition's reviewer: says the matplotlib-22865 fix is too broad",
          "unconditionally for all extend modes" in review[79]["text"], True,
          "swebench/single_writer_reviewer/logs/matplotlib__matplotlib-22865.jsonl, line 80")


def web_runs():
    swarm = [r for b in ("browsecomp", "assistantbench") for r in web(b, "swarm_handoff").values()]
    check("OpenAI's swarm on the web: questions where only the first agent worked",
          (sum(r["steps"] == ["Research agent replied"] for r in swarm), len(swarm)), (83, 83), "web/*/swarm_handoff.jsonl")
    magentic, one = web("browsecomp", "dual_ledger"), web("browsecomp", "single_agent")
    check("Magentic-One and one agent on the same 20 BrowseComp questions, correct (leaked answers struck)",
          (sum(r["correct"] for r in magentic.values()), sum(one[q]["correct"] for q in magentic)), (10, 6),
          "web/browsecomp/dual_ledger.jsonl and single_agent.jsonl")
    check("  questions only one of them got right (Magentic-One, one agent)",
          (sum(r["correct"] and not one[q]["correct"] for q, r in magentic.items()),
           sum(one[q]["correct"] and not r["correct"] for q, r in magentic.items())), (4, 0), "same files")
    check("  Magentic-One's cost against one agent's",
          round(sum(r["cost_usd"] for r in magentic.values()) / sum(one[q]["cost_usd"] for q in magentic), 1), 9.7,
          "same files")
    lead = {b: [r["subagents"] for r in web(b, "orchestrator_workers").values()] for b in ("browsecomp", "assistantbench")}
    check("Anthropic's research system: subagents started (BrowseComp, AssistantBench)", [sum(n) for n in lead.values()],
          [323, 36], "web/*/orchestrator_workers.jsonl")
    check("  AssistantBench questions with exactly one subagent", (lead["assistantbench"].count(1), len(lead["assistantbench"])),
          (31, 33), "web/assistantbench/orchestrator_workers.jsonl")
    check("  BrowseComp, inconclusive: correct (research system, one agent)",
          [sum(r["correct"] for r in web("browsecomp", s).values()) for s in ("orchestrator_workers", "single_agent_rerun")],
          [14, 21], "web/browsecomp/orchestrator_workers.jsonl and single_agent_rerun.jsonl")


def customer_service():
    chats = {d: {int(p.stem[1:]): read(p) for p in (HERE / "tau_bench" / d).glob("t*.jsonl")}
             for d in ("single_agent", "orchestrator_workers", "swarm_handoff")}
    failed = {d: sorted(t for t, log in c.items() if not log[-1]["score"]) for d, c in chats.items()}
    check("Customer service: chats passed (one agent, Anthropic's system, OpenAI's swarm)",
          [len(chats[d]) - len(failed[d]) for d in chats], [18, 18, 14], "tau_bench/*/t*.jsonl, last line of each")
    check("  tasks the one agent failed", failed["single_agent"], [5, 19], "tau_bench/single_agent")
    check("  tasks Anthropic's system failed", failed["orchestrator_workers"], [5, 19], "tau_bench/orchestrator_workers")
    check("  tasks the swarm failed", failed["swarm_handoff"], [3, 5, 13, 14, 18, 19], "tau_bench/swarm_handoff")
    check("  failed swarm chats that ended with a transfer to a human",
          [t for t in failed["swarm_handoff"] if chats["swarm_handoff"][t][-1]["ended"] == "transfer"],
          [5, 13, 14, 18, 19], "same files")
    check("  tasks 13 and 14 ended with the account agent",
          [[e["target"] for e in chats["swarm_handoff"][t] if e["event"] == "handoff"][-1] for t in (13, 14)],
          ["Account Agent"] * 2, "tau_bench/swarm_handoff/t13.jsonl and t14.jsonl")
    check("  subagents Anthropic's lead started in 20 chats",
          sum(e["event"] == "agent_step" and e["agent"].startswith("Subagent")
              for c in chats["orchestrator_workers"].values() for e in c), 1, "tau_bench/orchestrator_workers")
    said = [e["text"].lower() for d in chats.values() for c in d.values() for e in c
            if e["event"] == "message" and e["sender"] == "store"]
    check("  store messages containing setup text, out of all three setups",
          sum(any(w in t for w in ("git ", "repository", "workflow", "status report", "benchmark")) for t in said), 0,
          "all tau_bench chats")


def main():
    customer_service()
    coding()
    web_runs()
    print("\nEvery claim matches its logs." if not failures else f"\n{len(failures)} claims do not match.")
    return len(failures)


if __name__ == "__main__":
    raise SystemExit(main())
