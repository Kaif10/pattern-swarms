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

const OW_RULE = (dir) => dir
  ? `\n\nYour working directory is ${dir}. "The working directory" in the task means this folder. Do all work inside it: use absolute paths under it and cd into it in every shell command. Do not read, list or search anything outside it on this machine. Run Python with the \`python\` command.`
  : `\n\nThere is no working directory for this task: do not read, list or search any files on this machine. Research on the web: load the WebSearch and WebFetch tools first by calling ToolSearch with the query "select:WebSearch,WebFetch", then use them.`

const OW_LEAD = (web) =>
  'You are the lead agent of a small team. You plan how to tackle the task, delegate the work to subagents, ' +
  'and combine what they find into the final answer. A subagent is a separate agent with ' +
  (web ? 'the same tools as you (web search and fetch)' : 'the same file and Python tools as you, working in the same directory') +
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
