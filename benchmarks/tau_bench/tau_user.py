"""System prompt for the simulated customer, exactly as tau-bench builds it.

Usage:
  python tau_user.py user_prompt <task_index> [--split test|train|dev]
  python tau_user.py first_message      # the agent greeting tau-bench sends to the user model

The simulated user ends the conversation by producing '###STOP###'
(tau-bench checks `"###STOP###" in observation`).
"""
import sys

import tau_session  # stubs litellm and puts tau-bench on sys.path

from tau_bench.envs.user import LLMUserSimulationEnv

# The first "user"-role message tau-bench sends to the user model (LLMUserSimulationEnv.reset)
FIRST_AGENT_MESSAGE = "Hi! How can I help you today?"
STOP_TOKEN = "###STOP###"


def user_prompt(task_index, split="test"):
    task = tau_session.load_tasks(split)[int(task_index)]
    # build_system_prompt only uses its argument; call it unbound to avoid
    # constructing the simulator (whose __init__ calls the LLM).
    return LLMUserSimulationEnv.build_system_prompt(None, instruction=task.instruction)


def main(argv):
    if argv and argv[0] == "user_prompt" and len(argv) >= 2:
        split = argv[argv.index("--split") + 1] if "--split" in argv else "test"
        out = user_prompt(argv[1], split)
    elif argv and argv[0] == "first_message":
        out = FIRST_AGENT_MESSAGE
    else:
        print(__doc__)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
