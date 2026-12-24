export const meta = {
  name: 'swarm-bench-web',
  description: 'Run architectures on benchmark tasks (web research or workspace) with Claude subagents',
  phases: [{ title: 'Solve', detail: 'every architecture on every task' }],
}

const OPUS = args.strong || 'opus', SONNET = args.weak || 'sonnet'
const BASE = args.base
const ws = (pat, tid) => `${BASE}/${pat}/${tid}/ws`
const WEB = args.web ? `

You may also browse the web: use the WebSearch and WebFetch tools (if they are not loaded yet, load them first with ToolSearch, query "select:WebSearch,WebFetch").` : ''
const RULE = (dir) => WEB + `\n\nYour working directory is ${dir}. "The working directory" in the task means this folder. Do all work inside it: use absolute paths under it and cd into it in every shell command. Do not read, list or search anything outside it on this machine. Run Python with the \`python\` command.`

// ---------------- single_agent (patterns/single_agent, helpers.SOLVER) ----------------
const SOLVER = 'You are solving a task autonomously. Use the tools to inspect files, write files and run Python in the working directory when that helps. Check your work before finishing. Your final message must give the final answer in exactly the format the task asks for.'

async function singleAgent(t, ph) {
  return agent(`${SOLVER}${RULE(ws('single_agent', t.id))}\n\n# Task\n${t.prompt}`, { model: OPUS, label: `single_agent ${t.id}`, phase: ph })
}

// ---------------- planner_worker_judge (superseded/planner_worker_judge/pattern.py) ----------------
const PLANNER = 'You are a planner in a system where planners create tasks and separate worker agents carry them out. Explore the working directory and the goal, then create tasks. You never implement anything yourself: only list and read files, and do not create, modify or run anything. Workers each get only the text of one task: they do not see the goal, do not talk to each other and do not think about the big picture, so each task must be complete on its own. All workers run at the same time in the same directory, so divide the scope so that tasks overlap as little as possible. If a specific area is large enough to need its own planning, hand it to a sub-planner instead of planning it yourself; sub-planners you name are started in parallel after you finish. Return the tasks you create in `tasks`, the areas for sub-planners in `subplanner_areas`, and a short summary of what you planned.'
const WORKER = 'You are a worker. You have picked up one task; focus entirely on completing it and keep going until it is done. You do not coordinate with other workers and need not think about the larger project. Other workers are changing the same working directory at the same time; if your work collides with a change someone else made, resolve it yourself. Put your result into the working directory: it is the only thing that is kept after you finish. End with a short note of what you changed.'
const JUDGE = 'You are the judge at the end of a work cycle. Planners created tasks for the goal below and workers carried them out in the working directory. Look at the working directory and decide whether work should continue with another cycle, or whether the goal has been met. That decision is your only job: do not change any files. If work continues, the next cycle starts fresh with new planners who see only the goal and the working directory.'
const ANSWER = 'The work on the task below has finished; its results are in the working directory. Read what you need and give the final answer in exactly the format the task asks for. Do not change any files.'
const PLAN_SCHEMA = { type: 'object', properties: { tasks: { type: 'array', items: { type: 'string' } }, subplanner_areas: { type: 'array', items: { type: 'string' } }, summary: { type: 'string' } }, required: ['tasks', 'subplanner_areas', 'summary'] }
const JUDGE_SCHEMA = { type: 'object', properties: { reason: { type: 'string' }, continue_work: { type: 'boolean' } }, required: ['reason', 'continue_work'] }
const MAX_CYCLES = 3, MAX_TASKS = 8, MAX_SUBPLANNERS = 4, SUBPLANNER_DEPTH = 2

async function plannerWorkerJudge(t, ph) {
  const dir = ws('planner_worker_judge', t.id)
  for (let cycle = 1; cycle <= MAX_CYCLES; cycle++) {
    const tasks = []
    let subCount = 0
    const add = (r) => { for (const d of (r && r.tasks) || []) { if (tasks.length < MAX_TASKS) tasks.push(d); else log(`pwj ${t.id} cycle ${cycle}: task limit ${MAX_TASKS} reached, dropped one`) } }
    const top = await agent(`${PLANNER}${RULE(dir)}\n\n# Goal\n${t.prompt}`, { model: OPUS, schema: PLAN_SCHEMA, label: `pwj planner c${cycle} ${t.id}`, phase: ph })
    add(top)
    let level = ((top && top.subplanner_areas) || []).map(a => ({ area: a, depth: 1 }))
    while (level.length) {
      const allowed = level.filter(() => subCount++ < MAX_SUBPLANNERS)
      if (allowed.length < level.length) log(`pwj ${t.id} cycle ${cycle}: sub-planner limit ${MAX_SUBPLANNERS} reached`)
      const subs = await parallel(allowed.map((s, i) => () => agent(
        `${PLANNER}${s.depth >= SUBPLANNER_DEPTH ? ' You are at the maximum planning depth: leave subplanner_areas empty.' : ''}${RULE(dir)}\n\n# Overall goal\n${t.prompt}\n\n# The area you are planning\n${s.area}`,
        { model: OPUS, schema: PLAN_SCHEMA, label: `pwj subplanner c${cycle}.${s.depth}.${i} ${t.id}`, phase: ph })))
      const next = []
      subs.forEach((r, i) => { add(r); if (r && allowed[i].depth < SUBPLANNER_DEPTH) for (const a of r.subplanner_areas || []) next.push({ area: a, depth: allowed[i].depth + 1 }) })
      level = next
    }
    await parallel(tasks.map((task, i) => () => agent(`${WORKER}${RULE(dir)}\n\n${task}`, { model: SONNET, label: `pwj worker c${cycle}.${i + 1} ${t.id}`, phase: ph })))
    const v = await agent(`${JUDGE}${RULE(dir)}\n\n# Goal\n${t.prompt}`, { model: OPUS, schema: JUDGE_SCHEMA, label: `pwj judge c${cycle} ${t.id}`, phase: ph })
    log(`pwj ${t.id} cycle ${cycle}: ${tasks.length} tasks, judge continue=${v && v.continue_work}`)
    if (!v || !v.continue_work) break
  }
  return agent(`${ANSWER}${RULE(dir)}\n\n${t.prompt}`, { model: OPUS, label: `pwj answer ${t.id}`, phase: ph })
}

// ---------------- claim_board (patterns/claim_board/pattern.py, git used directly as in the source) ----------------
const N_AGENTS = 4, MAX_SESSIONS = 3
const LOCKS = '.swarm/current_tasks', ANSWER_FILE = '.swarm/ANSWER.md'
const CB_SYSTEM = 'You are an autonomous agent working without a human operator. You run in your own fresh copy of a shared git repository. Other agents are working on the same repository at the same time, each in their own copy. Their work reaches you only when you pull, and yours reaches them only when you push. When this session ends, a new session will be started with no memory of this one, so anything not pushed is lost.'
const cbPrompt = (me, session, task, upstream, clone) => `${CB_SYSTEM}

You are ${me}, session ${session}. Several agents like you are working on the problem below in parallel, each in its own copy of a shared repository. There is no coordinator: you decide what to work on.

# Your copy
Start by running: git clone "${upstream}" "${clone}"
Then work only inside ${clone}: use absolute paths under it and cd into it in every shell command. Do not read, list or search anything else on this machine. Commit with: git -c user.name=${me} -c user.email=${me}@swarm commit ...  Push with: git push origin HEAD:main. Pull with: git pull --no-rebase origin main. Run Python with the \`python\` command.

# Problem
${task}

# How to work
Break the problem into small pieces, keep track of what you are working on, figure out what to work on next, and keep going until the work is perfect.

You start with no context. Orient yourself from the repository: keep notes and progress files under .swarm/ (for example .swarm/PROGRESS.md) with the current status, and update them often so that you and the other agents can pick up from them. When you are stuck on something, keep a running record there of approaches that failed and of what remains to be done.

Usually the right thing to work on is the next most obvious problem. If the repository has a way to check the work, such as tests, use it to find what is still wrong; when there are several distinct failures, different agents can each take a different one.

# Taking a task
So that two agents do not solve the same problem at once, take a lock on a task before working on it: write a short text file to ${LOCKS}/ named after the task (for example ${LOCKS}/parse_input.txt) saying who you are and what you are doing, then commit and push. Look at ${LOCKS}/ first and do not take a task someone else has locked. If your push is rejected, pull: if another agent has meanwhile pushed a lock on the same task, it will be there or show up as a conflict on that file. Keep their version and pick a different task.

When the work on your task is done: pull to merge the other agents' changes (conflicts are frequent: edit the files to resolve them), push your changes, then delete your lock file, commit and push again. Then take the next task.

If the problem asks for an answer rather than, or as well as, files, keep the current best answer, in exactly the format the problem asks for, in ${ANSWER_FILE} and push it like any other work.

When you believe there is nothing useful left for you to do, reply with a short summary and stop.`
const REPORTER = `Several agents have worked on a task in a shared git repository and have now stopped. Their notes and progress files are under .swarm/, and any answer they reached is in ${ANSWER_FILE}. Read what they left and give the final answer. Your final message must give it in exactly the format the task asks for. Do not change anything.`

async function claimBoard(t, ph) {
  const root = `${BASE}/claim_board/${t.id}`, upstream = `${root}/upstream.git`
  await parallel(Array.from({ length: N_AGENTS }, (_, k) => async () => {
    const me = `agent-${k + 1}`
    for (let s = 1; s <= MAX_SESSIONS; s++) {
      await agent(cbPrompt(me, s, t.prompt, upstream, `${root}/clones/${me}-s${s}`), { model: OPUS, label: `cb ${me} s${s} ${t.id}`, phase: ph })
    }
  }))
  return agent(`${REPORTER}\n\nStart by running: git clone "${upstream}" "${root}/report". Read only inside ${root}/report; do not read, list or search anything else on this machine.\n\n# Task\n${t.prompt}`, { model: OPUS, label: `cb reporter ${t.id}`, phase: ph })
}

// ---------------- dual_ledger (patterns/dual_ledger/pattern.py; Magentic-One prompts verbatim) ----------------
const FILE_SURFER = 'FileSurfer', CODER = 'Coder', TERMINAL = 'ComputerTerminal'
const WEB_SURFER = 'WebSurfer'
const WEB_SURFER_DESC = 'A helpful assistant with access to a web browser. Ask them to perform web searches, open pages, and interact with content (e.g., clicking links, scrolling the viewport, etc., filling in form fields, etc.) It can also summarize the entire page, or answer questions based on the content of the page. It can also be asked to sleep and wait for pages to load, in cases where the pages seem to be taking a while to load.'
const NAMES = args.web ? [WEB_SURFER, FILE_SURFER, CODER, TERMINAL] : [FILE_SURFER, CODER, TERMINAL]
const TEAM = (args.web ? `${WEB_SURFER}: ${WEB_SURFER_DESC}
` : '') + `${FILE_SURFER}: An agent that can handle local files.\n${CODER}: A helpful and general-purpose AI assistant that has strong language skills, and Python skills.\n${TERMINAL}: A computer terminal that performs no other action than running Python scripts (provided to it quoted in \`\`\`python code blocks).`
const NO_TOOLS = '\n\n(Reply with text only. Do not use any tools.)'
const ORCH = 'You are the Orchestrator.'
const FILE_SURFER_SYSTEM = 'You are a helpful AI Assistant.\nWhen given a user query, use available functions to help the user with their request.'
const CODER_SYSTEM = `You are a helpful AI assistant.
Solve tasks using your coding and language skills.
In the following cases, suggest python code (in a python coding block) for the user to execute.
    1. When you need to collect info, use the code to output the info you need, for example, read a file, print the content of a file, get the current date/time, check the operating system. After sufficient info is printed and the task is ready to be solved based on your language skill, you can solve the task by yourself.
    2. When you need to perform some task with code, use the code to perform the task and output the result. Finish the task smartly.
Solve the task step by step if you need to. If a plan is not provided, explain your plan first. Be clear which step uses code, and which step uses your language skill.
When using code, you must indicate the script type in the code block. The user cannot provide any other feedback or perform any other action beyond executing the code you suggest. The user can't modify your code. So do not suggest incomplete code which requires users to modify. Don't use a code block if it's not intended to be executed by the user.
Don't include multiple code blocks in one response. Do not ask users to copy and paste the result. Instead, use the 'print' function for the output when relevant. Check the execution result returned by the user.
If the result indicates there is an error, fix the error and output the code again. Suggest the full code instead of partial code or code changes. If the error can't be fixed or if the task is not solved even after the code is executed successfully, analyze the problem, revisit your assumption, collect additional info you need, and think of a different approach to try.
When you find an answer, verify the answer carefully. Include verifiable evidence in your response if possible.`
const SPEAK = (name, thread) => `Below is the team conversation so far. You are ${name}. Respond to the Orchestrator's latest message.\n\n${thread}`
const FACTS_PROMPT = (task) => `Below I will present you a request. Before we begin addressing the request, please answer the following pre-survey to the best of your ability. Keep in mind that you are Ken Jennings-level with trivia, and Mensa-level with puzzles, so there should be a deep well to draw from.

Here is the request:

${task}

Here is the pre-survey:

    1. Please list any specific facts or figures that are GIVEN in the request itself. It is possible that there are none.
    2. Please list any facts that may need to be looked up, and WHERE SPECIFICALLY they might be found. In some cases, authoritative sources are mentioned in the request itself.
    3. Please list any facts that may need to be derived (e.g., via logical deduction, simulation, or computation)
    4. Please list any facts that are recalled from memory, hunches, well-reasoned guesses, etc.

When answering this survey, keep in mind that "facts" will typically be specific names, dates, statistics, etc. Your answer should use headings:

    1. GIVEN OR VERIFIED FACTS
    2. FACTS TO LOOK UP
    3. FACTS TO DERIVE
    4. EDUCATED GUESSES

DO NOT include any other headings or sections in your response. DO NOT list next steps or plans until asked to do so.`
const PLAN_PROMPT = `Fantastic. To address this request we have assembled the following team:

${TEAM}

Based on the team composition, and known and unknown facts, please devise a short bullet-point plan for addressing the original request. Remember, there is no requirement to involve all team members -- a team member's particular expertise may not be needed for this task.`
const TASK_LEDGER = (task, facts, plan) => `We are working to address the following user request:

${task}


To answer this request we have assembled the following team:

${TEAM}


Here is an initial fact sheet to consider:

${facts}


Here is the plan to follow as best as possible:

${plan}`
const PROGRESS_PROMPT = (task) => `Recall we are working on the following request:

${task}

And we have assembled the following team:

${TEAM}

To make progress on the request, please answer the following questions, including necessary reasoning:

    - Is the request fully satisfied? (True if complete, or False if the original request has yet to be SUCCESSFULLY and FULLY addressed)
    - Are we in a loop where we are repeating the same requests and / or getting the same responses as before? Loops can span multiple turns, and can include repeated actions like scrolling up or down more than a handful of times.
    - Are we making forward progress? (True if just starting, or recent messages are adding value. False if recent messages show evidence of being stuck in a loop or if there is evidence of significant barriers to success such as the inability to read from a required file)
    - Who should speak next? (select from: ${NAMES.join(', ')})
    - What instruction or question would you give this team member? (Phrase as if speaking directly to them, and include any specific information they may need)`
const FACTS_UPDATE_PROMPT = (task, facts) => `As a reminder, we are working to solve the following task:

${task}

It's clear we aren't making as much progress as we would like, but we may have learned something new. Please rewrite the following fact sheet, updating it to include anything new we have learned that may be helpful. Example edits can include (but are not limited to) adding new guesses, moving educated guesses to verified facts if appropriate, etc. Updates may be made to any section of the fact sheet, and more than one section of the fact sheet can be edited. This is an especially good time to update educated guesses, so please at least add or update one educated guess or hunch, and explain your reasoning.

Here is the old fact sheet:

${facts}`
const PLAN_UPDATE_PROMPT = `Please briefly explain what went wrong on this last run (the root cause of the failure), and then come up with a new plan that takes steps and/or includes hints to overcome prior challenges and especially avoids repeating the same mistakes. As before, the new plan should be concise, be expressed in bullet-point form, and consider the following team composition (do not involve any other outside people since we cannot contact anyone else):

${TEAM}`
const FINAL_ANSWER_PROMPT = (task) => `We are working on the following task:
${task}

We have completed the task.

The above messages contain the conversation that took place to complete the task.

Based on the information gathered, provide the final answer to the original request.
The answer should be phrased as if you were speaking to the user.
Give the final answer in exactly the format the original request asks for.`
const AB = { type: 'object', properties: { reason: { type: 'string' }, answer: { type: 'boolean' } }, required: ['reason', 'answer'] }
const AS = { type: 'object', properties: { reason: { type: 'string' }, answer: { type: 'string' } }, required: ['reason', 'answer'] }
const LEDGER = { type: 'object', properties: { is_request_satisfied: AB, is_in_loop: AB, is_progress_being_made: AB, next_speaker: { type: 'object', properties: { reason: { type: 'string' }, answer: { type: 'string', enum: NAMES } }, required: ['reason', 'answer'] }, instruction_or_question: AS }, required: ['is_request_satisfied', 'is_in_loop', 'is_progress_being_made', 'next_speaker', 'instruction_or_question'] }
const EXEC_SCHEMA = { type: 'object', properties: { timed_out: { type: 'boolean' }, exit_code: { type: 'integer' }, stdout: { type: 'string' }, stderr: { type: 'string' } }, required: ['timed_out', 'exit_code', 'stdout', 'stderr'] }
const MAX_STALLS = 2, MAX_REPLANS = 3, MAX_ROUNDS = 20, MAX_JSON_RETRIES = 3, TERMINAL_LOOKBACK = 5, LIMIT = 20000
const NO_CODE = 'No code block detected in the messages. Please provide a markdown-encoded code block to execute for the original task.'
const render = (thread) => thread.map(([s, x]) => `[${s}]\n${x}`).join('\n\n')
const cut = (s) => s.length <= LIMIT ? s : s.slice(0, LIMIT) + `\n[truncated ${s.length - LIMIT} chars]`

async function terminal(thread, dir, n, tid, ph) {
  let checked = 0
  for (let i = thread.length - 1; i >= 0; i--) {
    const [src, text] = thread[i]
    if (src === TERMINAL) continue
    const m = /```(\w+)\n([\s\S]*?)\n```/.exec(text)
    if (m) {
      const lang = m[1].toLowerCase(), code = m[2]
      if (lang !== 'python' && lang !== 'py') return `Only Python code blocks can be run here; the latest code block is marked '${lang}'.`
      const r = await agent(`You are a mechanical code executor with no judgement of your own. Write the Python code below, byte for byte, to the file ${dir}/../terminal_${n}.py (outside the working directory), then run it once with the working directory set to ${dir}: cd "${dir}" && python "${dir}/../terminal_${n}.py", with a 60 second timeout. Do not change, fix or add to the code, do not run anything else, and do not read or modify any other file. Report the exit code, stdout and stderr exactly as produced.\n\n<code>\n${code}\n</code>`, { model: SONNET, effort: 'low', schema: EXEC_SCHEMA, label: `dl terminal ${n} ${tid}`, phase: ph })
      if (!r) return 'The terminal failed to run the code.'
      if (r.timed_out) return 'Timed out after 60s'
      const out = ((r.stdout || '') + (r.stderr || '')).trim()
      if (!out) return `The script ran but produced no output to console. The Unix exit code was: ${r.exit_code}. If you were expecting output, consider revising the script to ensure content is printed to stdout.`
      return `The script ran, then exited with Unix exit code: ${r.exit_code}\nIts output was:\n${cut(out)}`
    }
    checked++
    if (checked >= TERMINAL_LOOKBACK) break
  }
  return NO_CODE
}

async function dualLedger(t, ph) {
  const dir = ws('dual_ledger', t.id), task = t.prompt
  const plan0 = async (tag, factsPrompt) => {
    const facts = await agent(`${ORCH}\n\n${factsPrompt}${NO_TOOLS}`, { model: OPUS, label: `dl facts ${tag} ${t.id}`, phase: ph })
    const plan = await agent(`${ORCH}\n\n${factsPrompt}\n\n[Your answer]\n${facts}\n\n${tag === '0' ? PLAN_PROMPT : PLAN_UPDATE_PROMPT}${NO_TOOLS}`, { model: OPUS, label: `dl plan ${tag} ${t.id}`, phase: ph })
    return [facts, plan]
  }
  let [facts, plan] = await plan0('0', FACTS_PROMPT(task))
  let thread = [['Orchestrator', TASK_LEDGER(task, facts, plan)]]
  let stalls = 0, replans = 0, rounds = 0
  for (let step = 0; step < MAX_ROUNDS + MAX_REPLANS + 2; step++) {
    if (rounds >= MAX_ROUNDS) break
    let p = null
    for (let k = 0; k < MAX_JSON_RETRIES && !p; k++) {
      p = await agent(`${ORCH}\n\n${render(thread)}\n\n${PROGRESS_PROMPT(task)}${NO_TOOLS}`, { model: SONNET, schema: LEDGER, label: `dl ledger ${step} ${t.id}`, phase: ph })
    }
    if (!p) break
    if (p.is_request_satisfied.answer === true) break
    if (p.is_in_loop.answer === true || p.is_progress_being_made.answer !== true) {
      stalls++
      if (stalls > MAX_STALLS) {
        stalls = 0; replans++
        if (replans > MAX_REPLANS) break
        log(`dl ${t.id}: re-plan ${replans}`)
        ;[facts, plan] = await plan0(String(replans), `${render(thread)}\n\n${FACTS_UPDATE_PROMPT(task, facts)}`)
        thread = [['Orchestrator', TASK_LEDGER(task, facts, plan)]]
        continue
      }
    }
    const speaker = p.next_speaker.answer
    thread.push(['Orchestrator', p.instruction_or_question.answer])
    rounds++
    let reply
    if (speaker === WEB_SURFER) {
      reply = await agent(`You are the WebSurfer: you control a web browser through the WebSearch and WebFetch tools (if they are not loaded yet, load them first with ToolSearch, query "select:WebSearch,WebFetch"). Carry out the Orchestrator's latest request on the web (search, open pages, read them) and report what you found, quoting the relevant page text and URLs. Do not read local files.

${SPEAK(WEB_SURFER, render(thread))}`, { model: SONNET, label: `dl WebSurfer ${rounds} ${t.id}`, phase: ph })
      reply = cut(reply || '')
    } else if (speaker === FILE_SURFER) {
      reply = await agent(`${FILE_SURFER_SYSTEM}\n\nYour functions: list the files in a folder, or read one file, inside ${dir} only (read-only; do not create, modify or run anything, and do not look outside that folder). Perform exactly one action and reply with its exact output and nothing else.\n\n${SPEAK(FILE_SURFER, render(thread))}`, { model: SONNET, label: `dl FileSurfer ${rounds} ${t.id}`, phase: ph })
      reply = cut(reply || '')
    } else if (speaker === CODER) {
      reply = await agent(`${CODER_SYSTEM}\n\nThe ComputerTerminal runs your code with its working directory set to ${dir}; that folder is "the working directory" in the request, so refer to files in it by relative paths.\n\n${SPEAK(CODER, render(thread))}${NO_TOOLS}`, { model: OPUS, label: `dl Coder ${rounds} ${t.id}`, phase: ph })
    } else {
      reply = await terminal(thread, dir, rounds, t.id, ph)
    }
    thread.push([speaker, reply || '(no reply)'])
  }
  log(`dl ${t.id}: ${rounds} rounds, ${replans} re-plans`)
  return agent(`${ORCH}\n\n${render(thread)}\n\n${FINAL_ANSWER_PROMPT(task)}${NO_TOOLS}`, { model: SONNET, label: `dl final ${t.id}`, phase: ph })
}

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

// ---------------- run: one task at a time, the four architectures in parallel ----------------
const run = { single_agent: singleAgent, claim_board: claimBoard, dual_ledger: dualLedger, planner_worker_judge: plannerWorkerJudge,
  orchestrator_workers: (t, ph) => orchestratorWorkers(t, ph, args.web ? null : ws('orchestrator_workers', t.id)),
  swarm_handoff: (t, ph) => swarmHandoff(t, ph, args.web ? null : ws('swarm_handoff', t.id)) }
const names = args.only || Object.keys(run)
phase('Solve')
const jobs = []
for (const t of args.tasks) for (const n of names) jobs.push({ t, n })
log(`${jobs.length} runs: ${args.tasks.length} tasks x ${names.length} architectures, all in parallel`)
const outs = await parallel(jobs.map(j => () => run[j.n](j.t, 'Solve')))
const results = {}
jobs.forEach((j, i) => { (results[j.n] = results[j.n] || {})[j.t.id] = outs[i] })
return results
