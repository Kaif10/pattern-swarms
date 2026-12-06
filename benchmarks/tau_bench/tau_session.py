"""Command-line bridge between Claude Code subagents and tau-bench's retail domain.

Uses tau-bench's own tools, data, hashing and Env.calculate_reward. No LLM is
constructed: litellm is stubbed and the user strategy is "human" (whose
constructor does nothing), only used so that MockRetailDomainEnv can be built.

Usage:
  python tau_session.py init <session_dir> <task_index> [--split test|train|dev]
  python tau_session.py tools
  python tau_session.py wiki
  python tau_session.py call <session_dir> <tool_name> '<json args>'
  python tau_session.py respond <session_dir> '<text>'
  python tau_session.py finish <session_dir> [reason]   (e.g. user sent ###STOP###)
  python tau_session.py status <session_dir>
  python tau_session.py reward <session_dir>

Session folder contents (agent-readable, contains nothing secret):
  meta.json     {"task_index", "split", "done", "done_reason"}
  data.json     current retail database state
  actions.jsonl one {"name", "kwargs"} per line, in tau-bench Action format
"""
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
TAU_ROOT = os.path.join(HERE, "tau-bench-main")


def _bootstrap():
    # pydantic otherwise loads third-party plugins (e.g. logfire), ~1s per CLI call
    os.environ.setdefault("PYDANTIC_DISABLE_PLUGINS", "__all__")
    if "litellm" not in sys.modules:
        stub = types.ModuleType("litellm")

        def completion(*args, **kwargs):  # never called: no LLM user/agent is built
            raise RuntimeError("litellm is stubbed in tau_session")

        stub.completion = completion
        sys.modules["litellm"] = stub
    if TAU_ROOT not in sys.path:
        sys.path.insert(0, TAU_ROOT)


_bootstrap()

from tau_bench.types import Action, RESPOND_ACTION_NAME, RESPOND_ACTION_FIELD_NAME  # noqa: E402
from tau_bench.envs.base import consistent_hash, to_hashable  # noqa: E402
from tau_bench.envs.retail.data import load_data  # noqa: E402
from tau_bench.envs.retail.tools import ALL_TOOLS  # noqa: E402
from tau_bench.envs.retail.wiki import WIKI  # noqa: E402

TOOLS_MAP = {t.get_info()["function"]["name"]: t for t in ALL_TOOLS}
TOOLS_INFO = [t.get_info() for t in ALL_TOOLS]


def make_env(split="test", task_index=0):
    """A real MockRetailDomainEnv without an LLM user simulator."""
    from tau_bench.envs.retail.env import MockRetailDomainEnv

    return MockRetailDomainEnv(user_strategy="human", task_split=split, task_index=task_index)


def load_tasks(split="test"):
    if split == "test":
        from tau_bench.envs.retail.tasks_test import TASKS_TEST as tasks
    elif split == "train":
        from tau_bench.envs.retail.tasks_train import TASKS_TRAIN as tasks
    elif split == "dev":
        from tau_bench.envs.retail.tasks_dev import TASKS_DEV as tasks
    else:
        raise ValueError(f"Unknown task split: {split}")
    return tasks


# terminate tools as set by MockRetailDomainEnv.__init__
TERMINATE_TOOLS = ["transfer_to_human_agents"]


# ---------------------------------------------------------------- session io
def _p(session, name):
    return os.path.join(session, name)


def _write_json_atomic(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    os.replace(tmp, path)


def read_meta(session):
    with open(_p(session, "meta.json"), encoding="utf-8") as f:
        return json.load(f)


def read_data(session):
    with open(_p(session, "data.json"), encoding="utf-8") as f:
        return json.load(f)


def read_actions(session):
    out = []
    with open(_p(session, "actions.jsonl"), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                out.append(json.loads(line))
    return out


def append_action(session, name, kwargs):
    with open(_p(session, "actions.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"name": name, "kwargs": kwargs}) + "\n")


# ---------------------------------------------------------------- commands
def cmd_init(session, task_index, split="test"):
    tasks = load_tasks(split)
    task_index = int(task_index)
    if not 0 <= task_index < len(tasks):
        raise SystemExit(f"task_index out of range (0..{len(tasks) - 1})")
    os.makedirs(session, exist_ok=True)
    _write_json_atomic(_p(session, "data.json"), load_data())
    with open(_p(session, "actions.jsonl"), "w", encoding="utf-8"):
        pass
    _write_json_atomic(
        _p(session, "meta.json"),
        {"task_index": task_index, "split": split, "done": False, "done_reason": None},
    )
    return f"Initialized session at {session} (task {task_index}, split {split})"


def cmd_tools():
    return json.dumps(TOOLS_INFO, indent=2)


def cmd_wiki():
    return WIKI


def run_tool(data, name, kwargs):
    """Identical to the non-respond branches of tau_bench Env.step."""
    if name in TOOLS_MAP:
        try:
            observation = TOOLS_MAP[name].invoke(data=data, **kwargs)
        except Exception as e:
            observation = f"Error: {e}"
        done = name in TERMINATE_TOOLS
    else:
        observation = f"Unknown action {name}"
        done = False
    return observation, done


def cmd_call(session, name, args_json):
    meta = read_meta(session)
    if meta.get("done"):
        return f"Error: episode already ended ({meta.get('done_reason')}); no further actions are accepted"
    if name == RESPOND_ACTION_NAME:
        return "Error: use the 'respond' subcommand to message the user"
    try:
        kwargs = json.loads(args_json) if args_json.strip() else {}
    except json.JSONDecodeError as e:
        # tau-bench's agent would crash in json.loads; nothing is logged here
        return f"Error: invalid JSON arguments: {e}"
    if not isinstance(kwargs, dict):
        return "Error: JSON arguments must be an object"
    data = read_data(session)
    observation, done = run_tool(data, name, kwargs)
    # Env.step appends every action (even unknown/failed) before executing it
    append_action(session, name, kwargs)
    _write_json_atomic(_p(session, "data.json"), data)
    if done:
        meta["done"] = True
        meta["done_reason"] = name
        _write_json_atomic(_p(session, "meta.json"), meta)
    return observation


def cmd_respond(session, text):
    meta = read_meta(session)
    if meta.get("done"):
        return f"Error: episode already ended ({meta.get('done_reason')}); no further actions are accepted"
    append_action(session, RESPOND_ACTION_NAME, {RESPOND_ACTION_FIELD_NAME: text})
    return "OK"


def cmd_finish(session, reason="user_stop"):
    """Mark the episode as ended (e.g. simulated user said ###STOP###)."""
    meta = read_meta(session)
    if not meta.get("done"):
        meta["done"] = True
        meta["done_reason"] = reason
        _write_json_atomic(_p(session, "meta.json"), meta)
    return "OK"


def cmd_status(session):
    meta = read_meta(session)
    acts = read_actions(session)
    return json.dumps({"done": meta.get("done"), "done_reason": meta.get("done_reason"),
                       "num_actions": len(acts)})


def compute_reward(session):
    meta = read_meta(session)
    env = make_env(meta["split"], meta["task_index"])
    env.data = read_data(session)
    env.actions = [Action(**a) for a in read_actions(session)]
    data_hash = env.get_data_hash()
    res = env.calculate_reward()  # tau-bench's own scoring, unmodified
    # calculate_reward leaves env.data at the ground-truth state
    gt_hash = env.get_data_hash()
    info = res.info.model_dump()
    return {
        "reward": int(res.reward),
        "r_actions": data_hash == gt_hash,
        "outputs": info.get("outputs", {}),
        "num_actions": len(read_actions(session)),
        "done": meta.get("done"),
        "done_reason": meta.get("done_reason"),
    }


def cmd_reward(session):
    return json.dumps(compute_reward(session))


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd, rest = argv[0], argv[1:]
    try:
        if cmd == "init":
            split = "test"
            if "--split" in rest:
                i = rest.index("--split")
                split = rest[i + 1]
                rest = rest[:i] + rest[i + 2:]
            out = cmd_init(rest[0], rest[1], split)
        elif cmd == "tools":
            out = cmd_tools()
        elif cmd == "wiki":
            out = cmd_wiki()
        elif cmd == "call":
            out = cmd_call(rest[0], rest[1], rest[2] if len(rest) > 2 else "{}")
        elif cmd == "log":
            out = chr(10).join(json.dumps(x) for x in read_actions(rest[0]) if x["name"] != "respond") or "(no tool calls yet)"
        elif cmd == "respond":
            out = cmd_respond(rest[0], rest[1])
        elif cmd == "finish":
            out = cmd_finish(rest[0], rest[1] if len(rest) > 1 else "user_stop")
        elif cmd == "status":
            out = cmd_status(rest[0])
        elif cmd == "reward":
            out = cmd_reward(rest[0])
        else:
            print(__doc__)
            return 2
    except IndexError:
        print(__doc__)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
