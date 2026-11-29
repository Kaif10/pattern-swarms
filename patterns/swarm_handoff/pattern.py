"""Swarm / Agents SDK handoffs: the active agent transfers the same conversation to a specialist; whoever replies without a handoff answers.

    task -> [Research agent] --transfer_to_planning_agent--> [Planning agent] --transfer_to_...--> ... -> answer
            \\___________ one message history: every assistant turn, tool call and result ___________/

No supervisor. Each agent is instructions plus tools plus one transfer_to_<agent_name> function per other
agent. A transfer function's result ({"assistant": name}, as in Swarm and the Agents SDK) is appended to the
history, the outgoing agent's loop stops there (Agent.end_turn), and the next completion comes from the new
agent on the unchanged history: "the system prompt will change, but the chat history will not". Nothing is
summarised or added on the way. Roles follow the Agents SDK orchestration page's example of a research agent
that uses tools to acquire data and hands off to "specialized agents that are great at planning, report
writing and more". Sources and every deviation: SOURCE.md in this folder.
"""
CATEGORY = "swarm"
import json

from swarmbench import Tool, obj

# name -> (instructions, handoff_description). Specialists differ only by instructions: the benchmark gives
# every agent the same workspace tools, whereas in the sources specialists also differ by their tools.
AGENTS = {
    "Research agent": (
        "You are the research agent. Plan how to tackle the task and use your tools to take actions and acquire "
        "data: search and read the files in the working directory, and run code to do data analysis.",
        "Uses tools to take actions and acquire data: file search and retrieval, and code execution to do data analysis.",
    ),
    "Planning agent": (
        "You are the planning agent, a specialist that is great at planning. Excel at that one task rather than "
        "trying to be good at everything.",
        "A specialist that is great at planning.",
    ),
    "Report writing agent": (
        "You are the report writing agent, a specialist that is great at report writing. Excel at that one task "
        "rather than trying to be good at everything.",
        "A specialist that is great at report writing.",
    ),
}
# Paraphrase of the Agents SDK's RECOMMENDED_PROMPT_PREFIX, the handoff docs' description of what the receiving
# agent sees, and the rule that a reply without a handoff goes to the user (plus the benchmark's answer format).
SYSTEM = (
    "You are part of a multi-agent system. An agent has instructions and tools and can hand off the conversation "
    "to another agent when appropriate. Handoffs are made by calling a handoff function named "
    "transfer_to_<agent_name>; the receiving agent takes over the conversation and sees the entire conversation "
    "so far. Transfers are handled in the background; do not mention or draw attention to them in your reply. "
    "If you reply without calling a handoff function, your reply goes directly to the user and ends the work, so "
    "it must give the final answer in exactly the format the task asks for.\n\n{role}"
)
MAX_HANDOFFS = 8  # hard cap (our choice; Swarm's run() has a max_turns limit, default unlimited)


def tool_name(agent_name):
    return "transfer_to_" + agent_name.lower().replace(" ", "_")  # SDK default: transfer_to_<agent_name>


def run(task, ctx):
    messages, active, answer = [], next(iter(AGENTS)), ""
    user_turn = task  # the only message the pattern ever writes: the task as the first user message
    for hop in range(MAX_HANDOFFS + 1):
        holder = {}

        enabled = hop < MAX_HANDOFFS

        def transfer(target, enabled=enabled, active=active):
            def fn(args):
                if target == active:
                    return f"You are already the {target} agent."
                if not enabled:  # at the cap, handoffs are disabled (SDK is_enabled=False)
                    return "Handoffs are no longer available. Answer the request yourself."
                holder["agent"].end_turn()  # stop right after this result is recorded; control switches
                return json.dumps({"assistant": target})  # Swarm / SDK transfer message
            return fn

        # API-compatibility measure (not from the sources): every agent is offered every transfer tool, so the
        # shared history never contains a call to a tool missing from the current request. In the sources an
        # agent lists only its own handoffs; here the inapplicable ones (to itself, or after the cap) refuse.
        handoffs = [
            Tool(tool_name(n), f"Handoff to the {n} agent to handle the request. {AGENTS[n][1]}", obj(), transfer(n))
            for n in AGENTS
        ]
        agent = ctx.agent(f"{tool_name(active)[12:]}-{hop}", SYSTEM.format(role=AGENTS[active][0]),
                          tools=ctx.tools() + handoffs)
        holder["agent"] = agent
        agent.messages = messages  # the same history object: every raw assistant turn is replayed unchanged
        answer = agent.send(user_turn)
        target = _last_transfer(messages, {tool_name(n): n for n in AGENTS if n != active} if enabled else {})
        if target is None:
            return answer  # replied (or stopped) without a handoff: that reply is the answer
        # The history ends on the tool results of the transfer call. send() appends a user message, so pop
        # that message and pass its own content back: the new agent continues from the identical history.
        user_turn = messages.pop()["content"]
        active = target
    return answer


def _last_transfer(messages, targets):
    """Swarm: "If an Agent calls multiple functions to hand-off to an Agent, only the last handoff function will be used." """
    if not targets or len(messages) < 2 or messages[-1]["role"] != "user" or messages[-2]["role"] != "assistant":
        return None
    found = None
    for block in messages[-2]["content"] or []:
        get = block.get if isinstance(block, dict) else lambda k, b=block: getattr(b, k, None)
        if get("type") == "tool_use" and get("name") in targets:
            found = targets[get("name")]
    return found
