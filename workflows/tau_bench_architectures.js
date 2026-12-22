export const meta = {
  name: 'tau-bench-architectures',
  description: 'tau-bench retail: single agent vs orchestrator_workers vs swarm_handoff (all Haiku), tau-bench simulated customers',
  phases: [{ title: 'Dialogs', detail: 'architecture and simulated customer alternate until ###STOP###' }],
}
const OPUS = args.model, SONNET = args.model
const TAUBR = args.tau_dir || 'D:/bench/tau'  // pass args.tau_dir: folder holding tau_session.py, tau_user.py, tau_role.py and tau-bench-main/
const TAUPY = 'PYDANTIC_DISABLE_PLUGINS=__all__ python'
const render = (tr) => tr.map(([who, text]) => `${who}: ${text}`).join('\n\n')
// ---------------- orchestrator_workers (patterns/orchestrator_workers/pattern.py + SOURCE.md) ----------------
// Anthropic's multi-agent Research system: a lead plans, saves the plan to memory, runs subagents in parallel
// with structured briefs, synthesises, may run more rounds (max 20 subagents), and writes the answer itself.
// Paste into a workflow script that defines agent, parallel, log, args, OPUS and SONNET.
// Call: await orchestratorWorkers({ id, prompt }, phaseTitle, dir)   (dir = null: web research, no files)
//
// Deviations from pattern.py (and why):
// 1. Models: lead = OPUS, subagents = SONNET, as in the source (SOURCE.md 4: "A used Claude Opus 4 as lead with
//    Claude Sonnet 4 subagents"). pattern.py uses one model because of the Python benchmark's one-model rule.
// 2. run_subagent is emulated. Claude Code subagents cannot get custom tools, so each lead turn returns an
//    object {action, plan_or_notes, briefs, answer} (OW_LEAD_SCHEMA). For action "run_subagents" the script runs
//    every brief in parallel (a barrier, like several run_subagent calls in one Python turn) and calls the lead
//    again with the conversation so far as text plus the reports. Consequences: (a) the lead's own tool calls
//    inside a turn are not replayed in later turns (only its structured output and the reports are), so the
//    protocol asks it to put anything it learned that way into plan_or_notes; (b) one lead turn = one round,
//    so a "turn" here can contain many of the lead's own tool calls.
// 3. save_to_memory / read_memory are emulated and memory is held by the script (no filesystem access in a
//    workflow script, and there is no working directory in web mode). A non-empty plan_or_notes is appended
//    to memory (note.rstrip() + blank line, as in Python) BEFORE that turn's briefs run, so the plan is saved
//    before subagents start. read_memory becomes "memory is shown on every lead turn". It is not written to
//    .swarm/memory.md, so subagents cannot see it (in Python they could, in principle, read the file).
// 4. Lead prompt: only the tool mechanics are reworded (save_to_memory -> plan_or_notes, read_memory -> memory
//    shown each turn, "calling run_subagent several times in the same turn" -> several briefs in one
//    run_subagents turn). In web mode "the same file and Python tools ... in the same directory" becomes "the
//    same tools (web search and fetch)". Everything else is pattern.py's text verbatim. OW_PROTOCOL is added
//    to explain the response object.
// 5. Caps: MAX_SUBAGENTS = 20 enforced per brief with pattern.py's refusal text, as in Python. The Python
//    harness's 40-turn per-agent limit has no direct equivalent; it is replaced by OW_MAX_LEAD_TURNS = 8 lead
//    turns. The last turn tells the lead it must answer; if it still gives no answer, one plain (schema-less)
//    call asks the lead for its final message. Our choice; needed so the loop always ends.
// 6. A run_subagents turn with no briefs is recorded as "(no subagents were run: briefs was empty)" and the
//    lead is called again (in Python an empty tool-call turn would simply end the run with that text).
// 7. Working directory confinement uses RULE(dir) text identical to the host script's RULE; in web mode
//    (dir = null) agents are told to use WebSearch/WebFetch via ToolSearch and not to read local files (the
//    source system was itself a web research system, so this restores its original tools).
// 8. Subagents get SUBAGENT + rule + brief as one prompt (Python: SUBAGENT as system prompt, brief as user
//    message); Claude Code subagents take a single prompt.

const OW_MAX_SUBAGENTS = 20  // cookbook lead prompt: "Never create more than 20 subagents unless strictly necessary"
const OW_MAX_LEAD_TURNS = 8  // replaces the harness turn limit (deviation 5)
const OW_MEMORY = '.swarm/memory.md'

const OW_RULE = (dir) => (dir && dir.startsWith('TAU:'))
  ? `\n\nYou act on the store only through these shell commands (Bash); do not read, list or search any files on this computer, and do not browse:\n  policy: ${TAUPY} "${TAUBR}/tau_session.py" wiki\n  tool list: ${TAUPY} "${TAUBR}/tau_session.py" tools\n  call a tool: ${TAUPY} "${TAUBR}/tau_session.py" call "${dir.slice(4)}" <tool_name> '<json arguments>'\n  tool calls made so far: ${TAUPY} "${TAUBR}/tau_session.py" log "${dir.slice(4)}"`
  : dir
  ? `\n\nYour working directory is ${dir}. "The working directory" in the task means this folder. Do all work inside it: use absolute paths under it and cd into it in every shell command. Do not read, list or search anything outside it on this machine. Run Python with the \`python\` command.`
  : `\n\nThere is no working directory for this task: do not read, list or search any files on this machine. Research on the web: load the WebSearch and WebFetch tools first by calling ToolSearch with the query "select:WebSearch,WebFetch", then use them.`

const OW_LEAD = (web) =>
  'You are the lead agent of a small team. You plan how to tackle the task, delegate the work to subagents, ' +
  'and combine what they find into the final answer. A subagent is a separate agent with ' +
  (web ? 'the same tools as you (web search and fetch)' : 'the same tools as you') +
  ', but with none of your context: it sees only the brief ' +
  'you give it, and you see only the condensed report it returns.\n\n' +
  'Begin by thinking through the approach: what the task needs, which parts are independent of each other, ' +
  'how complex it is, how many subagents that calls for and what each one\'s role will be. Save this plan ' +
  'in plan_or_notes before you start subagents, so that it persists. As you finish each phase of work, ' +
  'save a short summary of it there too; everything saved is shown to you as your memory on every turn.\n\n' +
  'Scale effort to the complexity of the task. A simple task that one line of work can settle needs just one ' +
  'subagent making about 3 to 10 tool calls. A task with a few distinct parts, such as a direct comparison, ' +
  'might need 2 to 4 subagents with about 10 to 15 tool calls each. A broad task with many separable parts ' +
  'might use more than 10 subagents with clearly divided responsibilities. Prefer fewer, more capable ' +
  `subagents over many narrow ones; at most ${OW_MAX_SUBAGENTS} can be created in this run. Always use at least ` +
  'one subagent, but do trivial steps, such as a quick calculation or formatting, yourself.\n\n' +
  'Give every subagent a detailed brief: an objective, the output format you want back, guidance on which ' +
  'tools and sources to use, and clear task boundaries. Short, vague briefs lead subagents to misread the task, ' +
  'duplicate each other\'s work or leave gaps. Subagents work in the same directory at the same time, so the ' +
  'boundaries should also say which files each one may change. Work whose result is a file, such as code or ' +
  'data, should be written to the working directory by the subagent, which then reports the file names ' +
  'instead of copying the content back to you.\n\n' +
  'Start independent subagents in parallel by giving several briefs in the same run_subagents turn, typically ' +
  '3 to 5 at once; you continue when all of them have finished. If one piece of work depends on another, run ' +
  'the piece it depends on first.\n\n' +
  'When reports come back, synthesise them: read them critically, note conflicts, and decide whether more work ' +
  'is needed. If it is, create additional subagents or refine your strategy. When you have enough to answer ' +
  'well, or further work has diminishing returns, stop creating subagents and write the final answer yourself; ' +
  'never delegate the final answer. Your final message must give the final answer in exactly the format the ' +
  'task asks for.'

const OW_SUBAGENT =
  'You are a subagent working as part of a team. A lead agent has given you one task in a brief; do that task ' +
  'with the tools in the working directory. Other subagents may be working in the same directory at the same ' +
  'time on other parts of the larger task, so stay within your brief\'s boundaries.\n\n' +
  'First plan: review what the brief requires, decide which tools fit, and set yourself a rough budget of tool ' +
  'calls matched to the difficulty, from under 5 for a simple task, about 5 for a medium one, about 10 for a hard one, and up to 15 ' +
  'for a very difficult or multi-part one. Start broad, see what is available, then narrow down. Run ' +
  'independent tool calls in parallel. After each result, evaluate it: judge its quality, identify gaps and ' +
  'refine your next step. Stop as soon as you have what the task needs, or when further calls no longer ' +
  'turn up anything new.\n\n' +
  'The lead sees only your final message. Make it a condensed, information-dense, complete and accurate report ' +
  'in the output format the brief asks for: what you found or did, exact values and file names, and anything ' +
  'uncertain or conflicting flagged as such rather than presented as established. If you produced files, ' +
  'name them rather than pasting their contents.'

const OW_PROTOCOL = (last) =>
  '# How to respond\nYou may use your own tools during this turn. End the turn by returning an object:\n' +
  '- action "run_subagents": the script runs every brief in `briefs` in parallel, each as a fresh subagent, and calls you again with the conversation so far plus their reports.\n' +
  '- action "answer": `answer` is your final message and ends the run.\n' +
  '`plan_or_notes` is appended to your memory before any subagent starts (leave it empty to save nothing). ' +
  'Only your returned objects and the subagents\' reports are kept in the conversation, not your own tool calls, ' +
  'so put anything you learned with your own tools that you will need later into plan_or_notes. ' +
  'Leave `briefs` empty when answering and `answer` empty when running subagents.' +
  (last ? '\n\nThis is your last turn: no more subagents can be run. Set action to "answer" and give the final answer.' : '')

const OW_BRIEF_SCHEMA = { type: 'object', properties: { objective: { type: 'string' }, background: { type: 'string' }, output_format: { type: 'string' }, tools_and_sources: { type: 'string' }, boundaries: { type: 'string' } }, required: ['objective', 'background', 'output_format', 'tools_and_sources', 'boundaries'] }
const OW_LEAD_SCHEMA = { type: 'object', properties: { action: { type: 'string', enum: ['run_subagents', 'answer'] }, plan_or_notes: { type: 'string' }, briefs: { type: 'array', items: OW_BRIEF_SCHEMA }, answer: { type: 'string' } }, required: ['action', 'plan_or_notes', 'briefs', 'answer'] }

const owBrief = (a) => `# Objective\n${a.objective || ''}\n\n# Background\n${a.background || ''}\n\n` +
  `# Output format\n${a.output_format || ''}\n\n# Tools and sources\n${a.tools_and_sources || ''}\n\n# Boundaries\n${a.boundaries || ''}`

async function orchestratorWorkers(t, ph, dir) {
  const rule = OW_RULE(dir), web = !dir
  let memory = '', spawned = 0
  const convo = [`[Task]\n${t.prompt}`]
  const leadPrompt = (last) => `${OW_LEAD(web)}${rule}\n\n${OW_PROTOCOL(last)}\n\n# Your memory (${OW_MEMORY})\n${memory || '(memory is empty)'}\n\n# Conversation so far\n${convo.join('\n\n')}`
  for (let turn = 1; turn <= OW_MAX_LEAD_TURNS; turn++) {
    const last = turn === OW_MAX_LEAD_TURNS
    const r = await agent(leadPrompt(last), { model: OPUS, schema: OW_LEAD_SCHEMA, label: `ow lead ${turn} ${t.id}`, phase: ph })
    if (!r) { log(`ow ${t.id}: lead turn ${turn} returned nothing`); continue }
    const notes = (r.plan_or_notes || '').replace(/\s+$/, '')
    if (notes) memory += notes + '\n\n'  // save_to_memory: appended before this turn's subagents start
    const briefs = r.briefs || []
    if (r.action === 'answer' || last) {
      if (r.answer) { log(`ow ${t.id}: answered on lead turn ${turn}, ${spawned} subagents`); return r.answer }
      break
    }
    convo.push(`[Lead, turn ${turn}]\naction: run_subagents\nplan_or_notes:\n${notes || '(none)'}\n\n` +
      briefs.map((b, i) => `## Brief ${i + 1}\n${owBrief(b)}`).join('\n\n'))
    if (!briefs.length) { convo.push('[Subagent reports]\n(no subagents were run: briefs was empty)'); continue }
    const reports = await parallel(briefs.map((b) => {
      if (spawned >= OW_MAX_SUBAGENTS) {
        return async () => ({ n: null, text: `Subagent limit of ${OW_MAX_SUBAGENTS} reached for this run; no subagent was created. Work with the reports you have.` })
      }
      const n = ++spawned
      return async () => ({ n, text: await agent(`${OW_SUBAGENT}${rule}\n\n${owBrief(b)}`, { model: SONNET, label: `ow subagent-${n} ${t.id}`, phase: ph }) })
    }))
    log(`ow ${t.id}: lead turn ${turn} ran ${briefs.length} briefs (${spawned}/${OW_MAX_SUBAGENTS} subagents used)`)
    convo.push('[Subagent reports]\n' + reports.map((x, i) => `## Brief ${i + 1}${x && x.n ? ` (subagent-${x.n})` : ''}\n${(x && x.text) || '(no report)'}`).join('\n\n'))
  }
  log(`ow ${t.id}: no answer within ${OW_MAX_LEAD_TURNS} lead turns; asking for the final message`)
  return agent(`${OW_LEAD(web)}${rule}\n\n# Your memory (${OW_MEMORY})\n${memory || '(memory is empty)'}\n\n# Conversation so far\n${convo.join('\n\n')}\n\nNo more subagents can be run. Write your final message now: the final answer in exactly the format the task asks for.`, { model: OPUS, label: `ow lead final ${t.id}`, phase: ph })
}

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

const SH_RULE = (dir) => (dir && dir.startsWith('TAU:'))
  ? `\n\nYou act on the store only through these shell commands (Bash); do not read, list or search any files on this computer, and do not browse:\n  policy: ${TAUPY} "${TAUBR}/tau_session.py" wiki\n  tool list: ${TAUPY} "${TAUBR}/tau_session.py" tools\n  call a tool: ${TAUPY} "${TAUBR}/tau_session.py" call "${dir.slice(4)}" <tool_name> '<json arguments>'\n  tool calls made so far: ${TAUPY} "${TAUBR}/tau_session.py" log "${dir.slice(4)}"`
  : dir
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

// ---------------- swarm_cs: OpenAI Swarm's customer-service configuration (examples/airline) mapped to retail ----------------
// Source: openai/swarm examples/airline/configs/agents.py + swarm/repl/repl.py run_demo_loop.
//   Triage Agent (transfer functions only) -> Flight Modification Agent (router: cancel vs change) -> Flight cancel /
//   Flight change traversal; Lost baggage traversal. Specialists: STARTER_PROMPT + their own POLICY, functions =
//   escalate_to_agent + their actions + transfer_to_triage + case_resolved. run_demo_loop keeps ONE message history
//   and keeps the active agent across user turns (agent = response.agent).
// Retail mapping: Triage -> Pending Order Agent (router: cancel vs modify) -> Cancel / Modify; Triage -> Delivered
//   Order Agent (router: return vs exchange) -> Return / Exchange; Triage -> Account Agent (profile address and
//   information; retail has this action, airline has no counterpart). STARTER_PROMPT = general part of tau-bench's
//   retail policy, POLICY = that specialist's own section (tau_role.py). escalate_to_agent = transfer_to_human_agents.
// Deviations: (1) specialists also get tau-bench's read-only lookup tools, standing in for the customer/flight
//   context the airline example injects (tau-bench requires authenticating and looking the user up); (2) the
//   triage prompt's "customer context is here: ..." line is dropped (there is no injected context); (3) no
//   case_resolved (in tau-bench the customer ends the conversation); (4) as in swarm_handoff, a turn's own tool
//   calls are not replayed as raw messages, but every agent can print the store tool calls made so far; (5) at most
//   SH_MAX_HANDOFFS transfers per customer turn (Swarm's run() max_turns).
const CS_TRIAGE_DOC = 'Call this function when a user needs to be transferred to a different agent and a different policy.\n    For instance, if a user is asking about a topic that is not handled by the current agent, call this function.'
const CS_ROUTER = (name, topic, a, b) => `You are a ${name} for a customer service retail store company.
      You are an expert customer service agent deciding which sub intent the user should be referred to.
You already know the intent is for ${topic} related question. First, look at message history and see if you can determine if the user wants to ${a} or ${b}.
Ask user clarifying questions until you know whether or not it is a ${a} request or ${b} request. Once you know, call the appropriate transfer function. Either ask clarifying questions, or call one of your functions, every time.`
const CS_AGENTS = {
  'Triage Agent': { role: 'triage', transfers: ['Pending Order Agent', 'Delivered Order Agent', 'Account Agent'],
    instructions: `You are to triage a users request, and call a tool to transfer to the right intent.
    Once you are ready to transfer to the right intent, call the tool to transfer to the right intent.
    You dont need to know specifics, just the topic of the request.
    When you need more information to triage the request to an agent, ask a direct question without explaining why you're asking it.
    Do not share your thought process with the user! Do not make unreasonable assumptions on behalf of user.` },
  'Pending Order Agent': { role: 'pending_order', transfers: ['Cancel Order Agent', 'Modify Order Agent'],
    instructions: CS_ROUTER('Pending Order Agent', 'pending order modification', 'cancel their pending order', 'modify their pending order') },
  'Delivered Order Agent': { role: 'delivered_order', transfers: ['Return Agent', 'Exchange Agent'],
    instructions: CS_ROUTER('Delivered Order Agent', 'delivered order', 'return items of their delivered order', 'exchange items of their delivered order') },
  'Cancel Order Agent': { role: 'cancel', transfers: ['Triage Agent'] },
  'Modify Order Agent': { role: 'modify', transfers: ['Triage Agent'] },
  'Return Agent': { role: 'return', transfers: ['Triage Agent'] },
  'Exchange Agent': { role: 'exchange', transfers: ['Triage Agent'] },
  'Account Agent': { role: 'account', transfers: ['Triage Agent'] },
}
const csFn = (n) => n === 'Triage Agent' ? 'transfer_to_triage' : 'transfer_to_' + n.replace(/ Agent$/, '').toLowerCase().replace(/ /g, '_')
const CS_SCHEMA = { type: 'object', properties: { action: { type: 'string', enum: ['transfer', 'reply'] }, transfer_to: { type: 'string' }, message: { type: 'string' } }, required: ['action', 'transfer_to', 'message'] }

async function swarmCS(state, t, ph, dir) {
  // state persists across customer turns: { active, messages: [[who, text]], seen }
  if (!state.active) { state.active = 'Triage Agent'; state.messages = [['Agent', 'Hi! How can I help you today?']]; state.seen = 1 }
  for (const [who, text] of t.tr.slice(state.seen)) if (who === 'User') state.messages.push(['User', text])
  state.seen = t.tr.length
  const role = (n) => CS_AGENTS[n].role
  for (let hop = 0, call = 0; call < 2 * (SH_MAX_HANDOFFS + 1); call++) {
    const a = CS_AGENTS[state.active], leaf = !a.instructions
    const fns = a.transfers.map(n => `- ${csFn(n)}()${n === 'Triage Agent' ? ': ' + CS_TRIAGE_DOC : ''}`).join('\n')
    const instr = leaf ? `Your instructions are the policy printed by: ${TAUPY} "${TAUBR}/tau_role.py" ${a.role} policy\nRead it first and follow it exactly.` : a.instructions
    const store = leaf
      ? `Your store functions are listed by: ${TAUPY} "${TAUBR}/tau_role.py" ${a.role} tools\nCall one with: ${TAUPY} "${TAUBR}/tau_role.py" ${a.role} call "${dir}" <tool_name> '<json arguments>'\nYou have no other store functions.`
      : 'You have no store functions; your only functions are your transfer functions.'
    const prompt = `You are the ${state.active} of an online retail store's customer service, in a conversation with a customer.\n\n# Instructions\n${instr}\n\n# Your functions\n${store}\nTransfer functions (calling one hands the conversation to that agent, who sees the whole conversation):\n${fns}\n\nUse only these shell commands (Bash); do not read, list or search any files on this computer, and do not browse. Store tool calls made so far in this conversation (by any agent): ${TAUPY} "${TAUBR}/tau_session.py" log "${dir}"\n\n# Conversation so far\n${shRender(state.messages)}\n\n# How to respond\nEnd your turn by returning an object:\n- action "transfer", transfer_to = one of your transfer function names, message = "" : calls that transfer function. Do not message the customer.\n- action "reply", transfer_to = "", message = your next single message to the customer. Before returning, send exactly that message once with: ${TAUPY} "${TAUBR}/tau_session.py" respond "${dir}" '<message>'\nIf you called transfer_to_human_agents this turn, end message with a line containing only TRANSFERRED.\nOnly your message is kept in the conversation, not your own tool calls.`
    const r = await agent(prompt, { model: args.model, schema: CS_SCHEMA, label: `cs ${role(state.active)}-${hop} ${t.id}`, phase: ph })
    if (!r) { log(`cs ${t.id}: ${state.active} returned nothing`); continue }
    const target = a.transfers.find(n => csFn(n) === r.transfer_to)
    if (r.action !== 'transfer') { state.messages.push([state.active, r.message || '']); return r.message || '' }
    if (!target) { state.messages.push([`${state.active} called ${r.transfer_to}`, `Error: no function ${r.transfer_to}`]); continue }
    if (hop >= SH_MAX_HANDOFFS) { state.messages.push([`${state.active} called ${r.transfer_to}`, 'Handoffs are no longer available. Answer the request yourself.']); continue }
    state.messages.push([`${state.active} called ${r.transfer_to}`, JSON.stringify({ assistant: target })])
    log(`cs ${t.id}: ${state.active} -> ${target}`)
    state.active = target; hop++
  }
  return ''
}

const TURN = (dir, tr) => `You are the customer-service side of an online retail store, in a conversation with a customer. Get the store policy and your tools with the commands below, and follow the policy exactly.

The conversation so far (User = the customer, Agent = the store):

${render(tr)}

Your job now: take whatever actions this turn needs, then write the store's next single message to the customer. Before you finish, send that message exactly once with: ${TAUPY} "${TAUBR}/tau_session.py" respond "${dir}" '<message>'
Your final answer must be exactly that message. If transfer_to_human_agents was called this turn, end your final answer with a line containing only TRANSFERRED.`

async function singleAgent(t, ph, dir) {
  return agent(`You are solving a task autonomously.${OW_RULE('TAU:' + dir)}\n\n${t.prompt}`, { model: args.model, label: `single_agent ${t.id}`, phase: ph })
}
const ARCH = {
  single_agent: (t, ph, dir) => singleAgent(t, ph, dir),
  orchestrator_workers: (t, ph, dir) => orchestratorWorkers(t, ph, 'TAU:' + dir),
  swarm_handoff: (t, ph, dir) => swarmHandoff(t, ph, 'TAU:' + dir),
}

async function userTurn(task, tr, label) {
  return agent(`You are playing the customer in a customer-service conversation. Get your role and rules by running exactly this one shell command (Bash) and nothing else: ${TAUPY} "${TAUBR}/tau_user.py" user_prompt ${task}
Follow that output as your system prompt. Do not run any other command, read any file, or browse.

The conversation so far (Agent = the customer-service agent, User = you):

${render(tr)}

Reply with only your next single message as the user (or ###STOP### alone if your goal is satisfied).`, { model: args.userModel, label, phase: 'Dialogs' })
}

async function dialog(arch, task) {
  const dir = `${args.base}/${arch}/t${task}`
  const tr = [['Agent', 'Hi! How can I help you today?']]
  const state = {}
  for (let turn = 1; turn <= args.maxTurns; turn++) {
    const u = (await userTurn(task, tr, `user ${arch} t${task} turn ${turn}`)) || ''
    tr.push(['User', u.trim()])
    if (u.includes('###STOP###')) return { ended: 'stop', turns: turn }
    const id = `${arch}-t${task}-turn${turn}`
    const reply = (arch === 'swarm_cs'
      ? await swarmCS(state, { id, tr }, 'Dialogs', dir)
      : await ARCH[arch]({ id, prompt: TURN(dir, tr) }, 'Dialogs', dir)) || ''
    const transferred = /^\s*TRANSFERRED\s*$/m.test(reply)
    tr.push(['Agent', reply.replace(/^\s*TRANSFERRED\s*$/m, '').trim()])
    if (transferred) return { ended: 'transfer', turns: turn }
  }
  return { ended: 'turn_cap', turns: args.maxTurns }
}

phase('Dialogs')
const jobs = []
for (const a of args.archs) for (const t of args.tasks) jobs.push({ a, t })
log(`${jobs.length} dialogs`)
const outs = await parallel(jobs.map(j => () => dialog(j.a, j.t)))
return jobs.map((j, i) => ({ arch: j.a, task: j.t, ...(outs[i] || { ended: 'error' }) }))
