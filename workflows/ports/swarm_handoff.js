// ---------------- swarm_handoff (patterns/swarm_handoff/pattern.py + SOURCE.md) ----------------
// OpenAI Swarm / Agents SDK handoffs: Research, Planning and Report writing agents share ONE conversation; the
// active agent may transfer it to another agent; the agent that replies without transferring gives the answer.
// Paste into a workflow script that defines agent, parallel, log, args, OPUS and SONNET.
// Call: await swarmHandoff({ id, prompt }, phaseTitle, dir)   (dir = null: web research, no files)
//
// Deviations from pattern.py (and why):
// 1. Handoff functions are emulated. Claude Code subagents cannot get custom tools, so each active-agent turn
//    returns {action: "transfer"|"reply", transfer_to, message} (SH_SCHEMA). transfer_to is one of the same
//    tool names pattern.py uses (transfer_to_research_agent, ...); the handoff list shown to the agent uses
//    pattern.py's tool descriptions verbatim. On a transfer the script records the call and Swarm's transfer
//    result ({"assistant": name}) in the transcript and the next agent is called with the transcript unchanged;
//    only the system instructions (SYSTEM with the new role) differ. On "reply", message is the answer.
// 2. Shared history is text, not raw messages. pattern.py replays every raw assistant turn, tool call and
//    tool result. Here the transcript holds the task, each turn's message and the transfer calls/results; an
//    agent's own Claude Code tool calls inside its turn are not carried over (the workflow API returns only
//    final text/objects), so the turn instructions ask the agent to put in its message what it found or did
//    that a later agent needs. This is the main loss of fidelity and cannot be avoided with agent().
// 3. One transfer per turn. Swarm runs every function call of a turn and uses the last handoff; the schema
//    allows one transfer, which is the same as "last handoff wins" with no other calls in the turn.
// 4. Refused transfers (to oneself: "You are already the X agent."; at the cap: "Handoffs are no longer
//    available. Answer the request yourself.") are recorded as the tool result and the SAME agent is called
//    again, as the Python tool loop continues after a refused tool. Each refusal costs one agent call; to
//    bound this the script allows at most SH_MAX_CALLS = 2 * (MAX_HANDOFFS + 1) agent calls in total (replaces
//    the Python harness's 40-turn per-agent limit). If that runs out, the last message is returned, as Python
//    returns the last text when the turn limit stops an agent.
// 5. Every agent is offered every transfer function, as in pattern.py (its API-compatibility measure, 4a).
// 6. Model: every agent uses OPUS (one model, as in pattern.py and the sources).
// 7. Working directory confinement uses RULE(dir) text identical to the host script's RULE; in web mode
//    (dir = null) agents are told to use WebSearch/WebFetch via ToolSearch and not to read local files, and
//    the Research agent's instructions say "search and read the web" instead of "the files in the working
//    directory" (and its handoff description says "web search and retrieval" instead of "file search and
//    retrieval"). In dir mode the texts are pattern.py's verbatim.
// 8. System instructions, transcript and turn instructions are sent as one prompt (Claude Code subagents take
//    a single prompt).

const SH_MAX_HANDOFFS = 8  // hard cap (pattern.py's choice; Swarm's run() has max_turns, default unlimited)
const SH_MAX_CALLS = 2 * (SH_MAX_HANDOFFS + 1)  // deviation 4

const SH_RULE = (dir) => dir
  ? `\n\nYour working directory is ${dir}. "The working directory" in the task means this folder. Do all work inside it: use absolute paths under it and cd into it in every shell command. Do not read, list or search anything outside it on this machine. Run Python with the \`python\` command.`
  : `\n\nThere is no working directory for this task: do not read, list or search any files on this machine. Research on the web: load the WebSearch and WebFetch tools first by calling ToolSearch with the query "select:WebSearch,WebFetch", then use them.`

// name -> [instructions, handoff_description] (pattern.py AGENTS; web variants per deviation 7)
const SH_AGENTS = (web) => ({
  'Research agent': [
    'You are the research agent. Plan how to tackle the task and use your tools to take actions and acquire ' +
    (web ? 'data: search and read the web, and run code to do data analysis.'
      : 'data: search and read the files in the working directory, and run code to do data analysis.'),
    `Uses tools to take actions and acquire data: ${web ? 'web' : 'file'} search and retrieval, and code execution to do data analysis.`,
  ],
  'Planning agent': [
    'You are the planning agent, a specialist that is great at planning. Excel at that one task rather than ' +
    'trying to be good at everything.',
    'A specialist that is great at planning.',
  ],
  'Report writing agent': [
    'You are the report writing agent, a specialist that is great at report writing. Excel at that one task ' +
    'rather than trying to be good at everything.',
    'A specialist that is great at report writing.',
  ],
})

const SH_SYSTEM = (role) =>
  'You are part of a multi-agent system. An agent has instructions and tools and can hand off the conversation ' +
  'to another agent when appropriate. Handoffs are made by calling a handoff function named ' +
  'transfer_to_<agent_name>; the receiving agent takes over the conversation and sees the entire conversation ' +
  'so far. Transfers are handled in the background; do not mention or draw attention to them in your reply. ' +
  'If you reply without calling a handoff function, your reply goes directly to the user and ends the work, so ' +
  `it must give the final answer in exactly the format the task asks for.\n\n${role}`

const shTool = (name) => 'transfer_to_' + name.toLowerCase().replace(/ /g, '_')  // SDK default: transfer_to_<agent_name>

const SH_SCHEMA = (agents) => ({ type: 'object', properties: { action: { type: 'string', enum: ['transfer', 'reply'] }, transfer_to: { type: 'string', enum: ['', ...Object.keys(agents).map(shTool)] }, message: { type: 'string' } }, required: ['action', 'transfer_to', 'message'] })

// Identical for every agent (only SH_SYSTEM's role changes between agents).
const SH_TURN = (agents) =>
  '# Your handoff functions\n' + Object.keys(agents).map(n => `- ${shTool(n)}: Handoff to the ${n} agent to handle the request. ${agents[n][1]}`).join('\n') +
  '\n\n# How to respond\nYou may use your own tools during this turn. End the turn by returning an object:\n' +
  '- action "transfer" with transfer_to set to one handoff function name: calls that handoff function. `message` is your message in the conversation before the call (may be empty).\n' +
  '- action "reply" with transfer_to "": `message` is your reply.\n' +
  'Your own tool calls and their results are not kept in the conversation, only your message, so include in your message what you found or did that the conversation needs.'

const shRender = (msgs) => msgs.map(([who, text]) => `[${who}]\n${text}`).join('\n\n')

async function swarmHandoff(t, ph, dir) {
  const rule = SH_RULE(dir), agents = SH_AGENTS(!dir), names = Object.keys(agents)
  const toolToName = Object.fromEntries(names.map(n => [shTool(n), n]))
  const schema = SH_SCHEMA(agents), turnText = SH_TURN(agents)
  const messages = [['user', t.prompt]]  // the only message the pattern ever writes: the task
  let active = names[0], hop = 0, answer = ''
  for (let call = 1; call <= SH_MAX_CALLS; call++) {
    const r = await agent(`${SH_SYSTEM(agents[active][0])}${rule}\n\n# Conversation so far\n${shRender(messages)}\n\n${turnText}`,
      { model: OPUS, schema, label: `sh ${shTool(active).slice(12)}-${hop} ${t.id}`, phase: ph })
    if (!r) { log(`sh ${t.id}: ${active} returned nothing`); continue }
    const msg = r.message || ''
    if (r.action !== 'transfer' || !toolToName[r.transfer_to]) {
      if (msg) messages.push([active, msg])  // keeps the history consistent (not needed for the return value)
      log(`sh ${t.id}: ${active} replied after ${hop} handoffs`)
      return msg
    }
    answer = msg || answer
    const target = toolToName[r.transfer_to]
    if (msg) messages.push([active, msg])
    let result
    if (target === active) result = `You are already the ${target} agent.`
    else if (hop >= SH_MAX_HANDOFFS) result = 'Handoffs are no longer available. Answer the request yourself.'  // SDK is_enabled=False
    else result = JSON.stringify({ assistant: target })  // Swarm / SDK transfer message
    messages.push([`${active} called ${r.transfer_to}`, result])
    if (target !== active && hop < SH_MAX_HANDOFFS) {
      log(`sh ${t.id}: handoff ${hop + 1}: ${active} -> ${target}`)
      active = target
      hop++
    }
  }
  log(`sh ${t.id}: call limit ${SH_MAX_CALLS} reached; returning the last message`)
  return answer
}
