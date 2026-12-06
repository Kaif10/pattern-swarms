"""Tests for tau_session.py. Run: python -m pytest test_tau_session.py  (or python test_tau_session.py)"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tau_session as ts  # noqa: E402
from tau_bench.types import Action  # noqa: E402

TASKS = ts.load_tasks("test")
# 0,1,5: write tasks without outputs; 2,3,4: tasks with required outputs; 10,12: transfer tasks
CLI_TASKS = [0, 1, 2, 3, 4, 5, 10, 12]
INITIAL_HASH = ts.consistent_hash(ts.to_hashable(ts.load_data()))


def cli(*args):
    r = subprocess.run([sys.executable, os.path.join(HERE, "tau_session.py"), *args],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return r.stdout[:-1] if r.stdout.endswith("\n") else r.stdout


def gt_hash(i):
    env = ts.make_env("test", i)
    env.data = ts.load_data()
    for a in TASKS[i].actions:
        if a.name not in env.terminate_tools:
            env.step(a)
    return env.get_data_hash()


def replay(session, i, with_outputs=True, skip=None):
    task = TASKS[i]
    for k, a in enumerate(task.actions):
        if k == skip:
            continue
        cli("call", session, a.name, json.dumps(a.kwargs))
    if with_outputs and task.outputs:
        cli("respond", session, "Here you go: " + ", ".join(task.outputs))


def new_session(i):
    d = os.path.join(tempfile.mkdtemp(prefix="tau_test_"), "s")
    out = cli("init", d, str(i))
    return d, out


def test_1_ground_truth_replay_scores_1():
    for i in CLI_TASKS:
        s, _ = new_session(i)
        replay(s, i)
        r = json.loads(cli("reward", s))
        assert r["reward"] == 1 and r["r_actions"] is True, (i, r)
        if TASKS[i].outputs:
            assert all(r["outputs"].values()), (i, r)
        if any(a.name == "transfer_to_human_agents" for a in TASKS[i].actions):
            assert r["done"] and r["done_reason"] == "transfer_to_human_agents", (i, r)


def test_2_empty_or_wrong_scores_0():
    for i in CLI_TASKS:
        changes_db = gt_hash(i) != INITIAL_HASH
        s, _ = new_session(i)
        r = json.loads(cli("reward", s))
        if changes_db or TASKS[i].outputs:
            assert r["reward"] == 0, (i, r)
        if changes_db:
            assert r["r_actions"] is False, (i, r)
            # ground truth minus its last write action -> 0
            writes = [k for k, a in enumerate(TASKS[i].actions)
                      if not a.name.startswith(("get_", "find_", "list_", "calculate", "think", "transfer"))]
            s2, _ = new_session(i)
            replay(s2, i, skip=writes[-1])
            r2 = json.loads(cli("reward", s2))
            assert r2["reward"] == 0 and r2["r_actions"] is False, (i, r2)
        if TASKS[i].outputs:
            # correct actions but no outputs told to the user -> 0
            s3, _ = new_session(i)
            replay(s3, i, with_outputs=False)
            r3 = json.loads(cli("reward", s3))
            assert r3["reward"] == 0 and r3["r_actions"] is True, (i, r3)


def test_3_no_secrets_in_init():
    for i in CLI_TASKS:
        s, out = new_session(i)
        task = TASKS[i]
        blobs = [out]
        for name in os.listdir(s):
            with open(os.path.join(s, name), encoding="utf-8") as f:
                blobs.append(f.read())
        assert sorted(os.listdir(s)) == ["actions.jsonl", "data.json", "meta.json"]
        assert set(ts.read_meta(s)) == {"task_index", "split", "done", "done_reason"}
        for b in blobs:
            assert task.instruction not in b
            assert task.instruction[:60] not in b
            for a in task.actions:
                assert json.dumps(a.kwargs) not in b, (i, a)
                assert json.dumps({"name": a.name, "kwargs": a.kwargs}) not in b
            for o in task.outputs:
                assert json.dumps(task.outputs) not in b
        # data.json is byte-for-byte the pristine database
        assert ts.consistent_hash(ts.to_hashable(ts.read_data(s))) == INITIAL_HASH
        assert ts.read_actions(s) == []


BAD_CALLS = [
    ("cancel_pending_order", {"order_id": "#W2378156"}),                       # missing arg
    ("cancel_pending_order", {"order_id": "#W2378156", "reason": "bored"}),    # tool error string
    ("cancel_pending_order", {"order_id": "#W0000000", "reason": "no longer needed"}),
    ("get_order_details", {"order_id": "#W2378156", "extra": 1}),              # unexpected kwarg
    ("get_user_details", {"user_id": "nobody"}),                               # KeyError
    ("exchange_delivered_order_items", {"order_id": "#W2378156", "item_ids": ["1"],
                                        "new_item_ids": ["2"], "payment_method_id": "x"}),
    ("no_such_tool", {"a": 1}),                                                 # unknown action
]


def test_4_bad_call_matches_env_step():
    s, _ = new_session(0)
    env = ts.make_env("test", 0)
    env.reset  # not called: it would invoke the user simulator
    env.data = ts.load_data()
    for name, kwargs in BAD_CALLS:
        expected = env.step(Action(name=name, kwargs=kwargs)).observation
        got = cli("call", s, name, json.dumps(kwargs))
        assert got == expected, (name, got, expected)
    assert len(ts.read_actions(s)) == len(BAD_CALLS)
    assert ts.consistent_hash(ts.to_hashable(ts.read_data(s))) == env.get_data_hash()


def test_5_all_tasks_in_process():
    """Every test task: in-process replay via the same session functions scores 1, matches Env."""
    for i in range(len(TASKS)):
        s = os.path.join(tempfile.mkdtemp(prefix="tau_all_"), "s")
        ts.cmd_init(s, i)
        for a in TASKS[i].actions:
            ts.cmd_call(s, a.name, json.dumps(a.kwargs))
        if TASKS[i].outputs:
            ts.cmd_respond(s, " ".join(TASKS[i].outputs))
        r = ts.compute_reward(s)
        assert r["reward"] == 1 and r["r_actions"], (i, r)


def test_6_done_blocks_further_actions_and_user_prompt():
    s, _ = new_session(10)
    replay(s, 10)
    out = cli("call", s, "get_user_details", '{"user_id": "x"}')
    assert out.startswith("Error: episode already ended")
    import tau_user
    from tau_bench.envs.user import LLMUserSimulationEnv
    p = tau_user.user_prompt(0)
    assert p == LLMUserSimulationEnv.build_system_prompt(None, TASKS[0].instruction)
    assert TASKS[0].instruction in p and "###STOP###" in p


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS", name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print("FAIL", name, repr(e)[:500])
    sys.exit(1 if fails else 0)
