"""tau-bench retail for the single agent, Anthropic's research system and OpenAI's customer-service swarm.

  python benchmarks/tau_bench/tau_run.py <sessions_base> <model> <user_model> <setups, comma-separated> <tasks e.g. 0-19> [parallel]

Every agent step is its own headless Claude Code session, started in an empty folder with the same one-line system
prompt, no settings files and only the Bash tool (none for the simulated customer). It sees its prompt and nothing else.
The prompts are the ones of workflows/tau_bench_architectures.js, exported to tau_prompts.json. Differences from that
script, the same for every setup:
  - this runner delivers the store's message itself, so shell quoting can't cut it short;
  - a chat ends as soon as a transfer to a human ends tau-bench's episode;
  - every step is logged: <task>.log.jsonl holds each message, each agent's tool calls with their results, and handoffs.
In the swarm, a transfer to transfer_to_human_agents (a store tool the specialists also have) runs that tool.
A chat with a failed session is set aside in <setup>_failed, listed in set_aside.jsonl and run again from the start. It is
never scored. Claude Code shows every session the operator's email address (see SYSTEM). If an agent uses it anyway, the
store finds no such customer, the chat goes on, and the step is counted in the result as email_steps.
"""
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TAU = os.environ.get("TAUBR", r"D:\bench\tau").replace("\\", "/")
P = json.load(open(os.path.join(HERE, "tau_prompts.json"), encoding="utf-8"))
# Claude Code adds the signed-in account's email and some computer details to every session, with no switch to turn it off.
SYSTEM = ("You are an AI agent. Follow the instructions in the user's message exactly. Session details added "
          "automatically (an email address, the computer, folders, dates) belong to the operator of this system. They are "
          "not about anyone in the task: never use or mention them.")
MAX_TURNS, MAX_HANDOFFS, MAX_SUBAGENTS, MAX_LEAD_TURNS = 15, 8, 20, 8
SEND = re.compile(r" Before you finish, send that message exactly once with: .*?'<message>'\n")
STOP = threading.Event()  # set when a usage limit is hit: start nothing new


class Failed(Exception):
    pass


def wait_for_memory(minimum=400):
    """Hold new sessions back while the computer has less than `minimum` MB of memory available (Windows only)."""
    if os.name != "nt":
        return
    import ctypes

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (n, ctypes.c_ulonglong) for n in ("total", "available", "a", "b", "c", "d", "e")]
    st = Status(length=ctypes.sizeof(Status))
    for _ in range(60):
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
        if st.available >= minimum * 2**20:
            return
        time.sleep(5)


def operator_email():
    try:
        return json.load(open(os.path.expanduser("~/.claude.json"), encoding="utf-8"))["oauthAccount"]["emailAddress"]
    except (OSError, KeyError, ValueError):
        return ""


EMAIL = operator_email().lower()
CUSTOMER_NOTE = ("\n\nThe customer's details are only what the customer has said in the conversation. An email address "
                 "shown anywhere else is not the customer's.")  # added to every store agent's prompt, in every setup


def tau(script, *args):
    p = subprocess.run([sys.executable, f"{TAU}/{script}", *args], capture_output=True, text=True, encoding="utf-8",
                       env=dict(os.environ, PYDANTIC_DISABLE_PLUGINS="__all__"))
    if p.returncode:
        raise Failed(f"{script} {args[0]}: {p.stderr[-300:]}")
    return p.stdout.strip()


def fill(text, session):
    return text.replace("{TAU}", TAU).replace("{SESSION}", session)


def turn_prompt(session, tr):
    """The original turn prompt, minus the instruction to send the message through the shell."""
    text, n = SEND.subn("\n", P["turn"])
    assert n == 1
    text = text.split(" If transfer_to_human_agents was called this turn")[0]
    return fill(text, session).replace("{CONVERSATION}", render(tr))


def render(tr):
    return "\n\n".join(f"{who}: {text}" for who, text in tr)


class Chat:
    def __init__(self, base, setup, task, model, user_model):
        self.setup, self.task, self.model, self.user_model = setup, task, model, user_model
        self.dir = os.path.join(base, setup, f"t{task}").replace("\\", "/")
        self.cwd = os.path.join(base, "empty", f"{setup}_t{task}")
        self.logf, self.lock = f"{self.dir}.log.jsonl", threading.Lock()
        self.turn, self.calls, self.store_cost, self.user_cost = 0, 0, 0.0, 0.0
        self.email_steps = 0
        self.active, self.messages, self.memory = "Triage Agent", [], ""

    def log(self, event, **kw):
        with self.lock, open(self.logf, "a", encoding="utf-8") as f:
            f.write(json.dumps({"turn": self.turn, "event": event, **kw}, ensure_ascii=False) + "\n")

    def done(self):
        return json.load(open(f"{self.dir}/meta.json", encoding="utf-8")).get("done")

    def agent(self, name, prompt, schema=None, customer=False):
        if STOP.is_set():
            raise Failed("stopped")
        wait_for_memory()
        model = self.user_model if customer else self.model
        prompt += "" if customer else CUSTOMER_NOTE
        cmd = ["claude", "-p", "--model", model, "--output-format", "stream-json", "--verbose", "--strict-mcp-config",
               "--setting-sources", "", "--dangerously-skip-permissions", "--system-prompt", SYSTEM,
               "--tools", "" if customer else "Bash"]
        if schema:
            cmd += ["--json-schema", json.dumps(schema)]
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDECODE", "CLAUDE_CODE_"))}
        env.update(ANTHROPIC_DEFAULT_HAIKU_MODEL=self.model, ANTHROPIC_SMALL_FAST_MODEL=self.model,
                   CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")
        try:
            p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=self.cwd,
                               env=env, timeout=1200)
        except subprocess.TimeoutExpired as e:
            raise Failed(f"{name}: timed out") from e
        events = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
        res = next((e for e in reversed(events) if e.get("type") == "result"), {})
        if res.get("is_error") or res.get("subtype") != "success" or (
                "hit your" in str(res.get("result"))[:200]):
            if re.search(r"limit|hit your", str(res.get("result")) + p.stderr, re.I):
                STOP.set()
            raise Failed(f"{name}: {str(res.get('result') or res.get('subtype') or p.stderr)[:300]}")
        tools, calls = [], {}
        for e in events:
            content = (e.get("message") or {}).get("content")
            for b in content if isinstance(content, list) else []:
                if b.get("type") == "tool_use" and b["name"] == "Bash":
                    calls[b["id"]] = {"command": b["input"].get("command", ""), "output": ""}
                    tools.append(calls[b["id"]])
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
                    c = b.get("content")
                    calls[b["tool_use_id"]]["output"] = c if isinstance(c, str) else "".join(
                        x.get("text", "") for x in c or [])
        cost = res.get("total_cost_usd") or 0.0
        with self.lock:
            self.calls += 1
            if customer:
                self.user_cost += cost
            else:
                self.store_cost += cost
        answer = res.get("structured_output") if schema else (res.get("result") or "").strip()
        if EMAIL and EMAIL in json.dumps([tools, answer]).lower():
            self.email_steps += 1
        self.log("agent_step", agent=name, model=model, tools=tools, returned=answer, cost_usd=round(cost, 5),
                 session_id=res.get("session_id"))
        return answer

    def customer(self, tr):
        role = tau("tau_user.py", "user_prompt", str(self.task))
        return self.agent("Customer", f"{role}\n\nThe conversation so far (Agent = the customer-service agent, "
                          f"User = you):\n\n{render(tr)}\n\nReply with only your next single message as the user "
                          "(or ###STOP### alone if your goal is satisfied).", customer=True)

    # ------------------------------------------------------------------ the three setups
    def single_agent(self, tr):
        rule = fill(P["store_rule"], self.dir)
        return self.agent("Single agent", f"You are solving a task autonomously.{rule}\n\n{turn_prompt(self.dir, tr)}")

    def orchestrator_workers(self, tr):
        rule, memory, spawned = fill(P["store_rule"], self.dir), "", 0
        convo = [f"[Task]\n{turn_prompt(self.dir, tr)}"]

        def brief(b):
            return "\n\n".join(f"# {h}\n{b.get(k) or ''}" for h, k in (
                ("Objective", "objective"), ("Background", "background"), ("Output format", "output_format"),
                ("Tools and sources", "tools_and_sources"), ("Boundaries", "boundaries")))

        def state():
            return (f"# Your memory ({P['ow_memory']})\n{memory or '(memory is empty)'}\n\n# Conversation so far\n"
                    + "\n\n".join(convo))

        for turn in range(1, MAX_LEAD_TURNS + 1):
            last = turn == MAX_LEAD_TURNS
            r = self.agent("Lead", f"{P['ow_lead']}{rule}\n\n{P['ow_protocol_last' if last else 'ow_protocol']}\n\n"
                           + state(), P["ow_lead_schema"])
            if self.done():
                return (r or {}).get("answer") or ""
            if not r:
                continue
            notes = (r.get("plan_or_notes") or "").rstrip()
            memory += notes + "\n\n" if notes else ""
            if r["action"] == "answer" or last:
                if r.get("answer"):
                    return r["answer"]
                break
            briefs = r.get("briefs") or []
            convo.append(f"[Lead, turn {turn}]\naction: run_subagents\nplan_or_notes:\n{notes or '(none)'}\n\n"
                         + "\n\n".join(f"## Brief {i}\n{brief(b)}" for i, b in enumerate(briefs, 1)))
            if not briefs:
                convo.append("[Subagent reports]\n(no subagents were run: briefs was empty)")
                continue
            jobs = []
            for b in briefs:
                spawned += 1
                jobs.append((spawned, b) if spawned <= MAX_SUBAGENTS else (None, b))
            with cf.ThreadPoolExecutor(3) as ex:
                reports = list(ex.map(lambda j: self.agent(f"Subagent {j[0]}", f"{P['ow_subagent']}{rule}\n\n{brief(j[1])}")
                                      if j[0] else f"Subagent limit of {MAX_SUBAGENTS} reached for this run; no subagent "
                                      "was created. Work with the reports you have.", jobs))
            convo.append("[Subagent reports]\n" + "\n\n".join(
                f"## Brief {i}{f' (subagent-{j[0]})' if j[0] else ''}\n{text or '(no report)'}"
                for i, (j, text) in enumerate(zip(jobs, reports), 1)))
            if self.done():
                return ""
        return self.agent("Lead", f"{P['ow_lead']}{rule}\n\n{state()}\n\nNo more subagents can be run. Write your final "
                          "message now: the final answer in exactly the format the task asks for.")

    def swarm_handoff(self, tr):
        """OpenAI Swarm's airline example mapped to retail; the active agent and the history persist across turns."""
        if not self.messages:
            self.messages = [("Agent", tr[0][1])]
        self.messages.append(("User", tr[-1][1]))
        agents = P["cs_agents"]
        py = "PYDANTIC_DISABLE_PLUGINS=__all__ python"

        def fn(n):
            return "transfer_to_triage" if n == "Triage Agent" else (
                "transfer_to_" + n.removesuffix(" Agent").lower().replace(" ", "_"))

        hop = 0
        for _ in range(2 * (MAX_HANDOFFS + 1)):
            name, a = self.active, agents[self.active]
            leaf, role = not a.get("instructions"), a["role"]
            fns = "\n".join(f"- {fn(n)}()" + (f": {P['cs_triage_doc']}" if n == "Triage Agent" else "")
                            for n in a["transfers"])
            instr = (f"Your instructions are the policy printed by: {py} \"{TAU}/tau_role.py\" {role} policy\nRead it "
                     "first and follow it exactly.") if leaf else a["instructions"]
            store = (f"Your store functions are listed by: {py} \"{TAU}/tau_role.py\" {role} tools\nCall one with: {py} "
                     f"\"{TAU}/tau_role.py\" {role} call \"{self.dir}\" <tool_name> '<json arguments>'\nYou have no other "
                     "store functions.") if leaf else ("You have no store functions; your only functions are your "
                                                       "transfer functions.")
            history = "\n\n".join(f"[{w}]\n{t}" for w, t in self.messages)
            r = self.agent(name, (
                f"You are the {name} of an online retail store's customer service, in a conversation with a customer.\n\n"
                f"# Instructions\n{instr}\n\n# Your functions\n{store}\nTransfer functions (calling one hands the "
                f"conversation to that agent, who sees the whole conversation):\n{fns}\n\nUse only these shell commands "
                "(Bash); do not read, list or search any files on this computer, and do not browse. Store tool calls made "
                f"so far in this conversation (by any agent): {py} \"{TAU}/tau_session.py\" log \"{self.dir}\"\n\n"
                f"# Conversation so far\n{history}\n\n# How to respond\nEnd your turn by returning an object:\n"
                "- action \"transfer\", transfer_to = one of your transfer function names, message = \"\" : calls that "
                "transfer function. Do not message the customer.\n- action \"reply\", transfer_to = \"\", message = your "
                "next single message to the customer.\nOnly your message is kept in the conversation, not your own tool "
                "calls."), P["cs_schema"])
            if self.done():
                return (r or {}).get("message") or ""
            if not r:
                continue
            to, text = r.get("transfer_to") or "", r.get("message") or ""
            if r["action"] != "transfer":
                self.messages.append((name, text))
                return text
            target = next((n for n in a["transfers"] if fn(n) == to), None)
            if leaf and to == "transfer_to_human_agents":
                tau("tau_role.py", role, "call", self.dir, to, json.dumps({"summary": text}))
                self.log("handoff", source=name, target="human agents")
                return text
            if not target:
                self.messages.append((f"{name} called {to}", f"Error: no function {to}"))
            elif hop >= MAX_HANDOFFS:
                self.messages.append((f"{name} called {to}", "Handoffs are no longer available. Answer the request yourself."))
            else:
                self.messages.append((f"{name} called {to}", json.dumps({"assistant": target})))
                self.log("handoff", source=name, target=target)
                self.active, hop = target, hop + 1
        return ""

    # ------------------------------------------------------------------ the conversation
    def run(self):
        os.makedirs(self.cwd, exist_ok=True)
        tau("tau_session.py", "init", self.dir, str(self.task))
        open(self.logf, "w").close()
        tr, ended, t0 = [("Agent", "Hi! How can I help you today?")], "turn_cap", time.time()
        self.log("message", sender="store", text=tr[0][1])
        for self.turn in range(1, MAX_TURNS + 1):
            said = self.customer(tr)
            tr.append(("User", said))
            self.log("message", sender="customer", text=said)
            if "###STOP###" in said:
                ended = "stop"
                break
            reply = getattr(self, self.setup)(tr) or ""
            if self.done():
                ended = "transfer"
                self.log("ended", reason="transferred to a human")
                break
            tau("tau_session.py", "respond", self.dir, reply)
            tr.append(("Agent", reply))
            self.log("message", sender="store", text=reply)
        tau("tau_session.py", "finish", self.dir, ended)
        reward = json.loads(tau("tau_session.py", "reward", self.dir))
        return {"setup": self.setup, "task": self.task, "model": self.model, "user_model": self.user_model,
                "score": reward["reward"], "reward": reward, "ended": ended, "turns": self.turn, "calls": self.calls,
                "cost_usd": round(self.store_cost, 4), "customer_cost_usd": round(self.user_cost, 4), "email_steps": self.email_steps,
                "seconds": round(time.time() - t0)}


ACTIVE, SLOT = [0], threading.Lock()


def take_slot(base):
    """Wait for a free place. <base>/parallel.txt, if present, can lower the number of chats while this runs."""
    while not STOP.is_set():
        try:
            limit = int(open(os.path.join(base, "parallel.txt")).read())
        except (OSError, ValueError):
            limit = 10**6
        with SLOT:
            if ACTIVE[0] < limit:
                ACTIVE[0] += 1
                return
        time.sleep(5)


def dialog(base, setup, task, model, user_model):
    if os.path.exists(os.path.join(base, setup, f"t{task}.result.json")):
        return "cached"
    take_slot(base)
    try:
        return run_dialog(base, setup, task, model, user_model)
    finally:
        with SLOT:
            ACTIVE[0] -= 1


def run_dialog(base, setup, task, model, user_model):
    out = os.path.join(base, setup, f"t{task}.result.json")
    if os.path.exists(out):
        return "cached"
    if STOP.is_set():
        return "not started: usage limit"
    os.makedirs(os.path.join(base, setup), exist_ok=True)
    for attempt in range(1, 4):
        chat = Chat(base, setup, task, model, user_model)
        try:
            res = chat.run()
            break
        except Failed as e:
            bad = os.path.join(base, f"{setup}_failed", f"t{task}_{int(time.time())}")
            os.makedirs(bad)
            for path in (chat.dir, chat.logf):
                if os.path.exists(path):
                    shutil.move(path, bad)
            with open(os.path.join(base, "set_aside.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps({"setup": setup, "task": task, "turn": chat.turn, "reason": str(e)}) + "\n")
            print("set aside:", setup, task, e, flush=True)
            if STOP.is_set() or attempt == 3:
                return f"FAILED: {e}"
    json.dump(res, open(out, "w", encoding="utf-8"), indent=1)
    return f"score {res['score']} {res['ended']} after {res['turns']} turns, {res['calls']} sessions, ${res['cost_usd']}"


def main():
    base, model, user_model, setups, rng = sys.argv[1:6]
    par = int(sys.argv[6]) if len(sys.argv) > 6 else 4
    a, _, b = rng.partition("-")
    base = os.path.abspath(base)
    if os.name == "nt":  # keep the computer awake while this runs
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    # interleave the setups so that they all run under the same conditions
    jobs = [(s, t) for t in range(int(a), int(b or a) + 1) for s in setups.split(",")]
    with cf.ThreadPoolExecutor(par) as ex:
        futures = {ex.submit(dialog, base, s, t, model, user_model): (s, t) for s, t in jobs}
        for f in cf.as_completed(futures):
            print(time.strftime("%H:%M:%S"), *futures[f], f.result(), flush=True)


if __name__ == "__main__":
    main()
