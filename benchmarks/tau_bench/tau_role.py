"""Per-agent tool access for the OpenAI customer-service swarm on tau-bench retail.

Mirrors OpenAI Swarm's airline example (examples/airline/configs/agents.py): each
specialist agent has only its own functions and its own policy section
(STARTER_PROMPT + <ITS>_POLICY). Here the starter prompt is the general part of
tau-bench's retail policy and each specialist adds its own section of that policy.
Tool access is enforced: a call to a tool outside the role's list is refused and
NOT executed or logged (the agent simply does not have that function).

Usage:
  python tau_role.py <role> policy
  python tau_role.py <role> tools
  python tau_role.py <role> call <session_dir> <tool_name> '<json args>'
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tau_session as ts  # noqa: E402

READ = ["find_user_id_by_email", "find_user_id_by_name_zip", "get_user_details", "get_order_details",
        "get_product_details", "list_all_product_types", "calculate", "think"]
ESCALATE = ["transfer_to_human_agents"]  # = escalate_to_agent in the airline example

ROLES = {
    # routers: transfer functions only, no store tools (as Triage Agent / Flight Modification Agent)
    "triage": {"tools": [], "sections": []},
    "pending_order": {"tools": [], "sections": []},
    "delivered_order": {"tools": [], "sections": []},
    # specialists ("traversal" agents): escalate + their actions; READ tools stand in for the customer
    # context the airline example injects, since tau-bench requires looking the user up
    "cancel": {"tools": READ + ESCALATE + ["cancel_pending_order"], "sections": ["## Cancel pending order"]},
    "modify": {"tools": READ + ESCALATE + ["modify_pending_order_address", "modify_pending_order_items",
                                           "modify_pending_order_payment"], "sections": ["## Modify pending order"]},
    "return": {"tools": READ + ESCALATE + ["return_delivered_order_items"], "sections": ["## Return delivered order"]},
    "exchange": {"tools": READ + ESCALATE + ["exchange_delivered_order_items"], "sections": ["## Exchange delivered order"]},
    "account": {"tools": READ + ESCALATE + ["modify_user_address"], "sections": []},
}


def split_wiki():
    """-> (starter, {section heading: text}) from tau-bench's WIKI, unmodified text."""
    wiki = ts.WIKI
    first = wiki.index("## Cancel pending order")
    starter, rest = wiki[:first].rstrip() + "\n", wiki[first:]
    sections, cur = {}, None
    for line in rest.splitlines(keepends=True):
        if line.startswith("## "):
            cur = line.strip()
            sections[cur] = ""
        sections[cur] += line
    return starter, sections


def policy(role):
    starter, sections = split_wiki()
    return starter + "".join("\n" + sections[s] for s in ROLES[role]["sections"])


def tools(role):
    allowed = ROLES[role]["tools"]
    return json.dumps([t for t in ts.TOOLS_INFO if t["function"]["name"] in allowed], indent=2)


def call(role, session, name, args_json):
    if name not in ROLES[role]["tools"]:
        return f"Error: you do not have the function {name}. Your functions: {', '.join(ROLES[role]['tools']) or '(none)'}"
    return ts.cmd_call(session, name, args_json)


def main(argv):
    if len(argv) < 2 or argv[0] not in ROLES:
        print(__doc__)
        return 2
    role, cmd, rest = argv[0], argv[1], argv[2:]
    if cmd == "policy":
        out = policy(role)
    elif cmd == "tools":
        out = tools(role)
    elif cmd == "call" and len(rest) >= 2:
        out = call(role, rest[0], rest[1], rest[2] if len(rest) > 2 else "{}")
    else:
        print(__doc__)
        return 2
    sys.stdout.reconfigure(encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
