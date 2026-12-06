// ---------------- tournament_evolution (patterns/tournament_evolution/pattern.py + SOURCE.md) ----------------
// Google's AI co-scientist: a Supervisor runs Generation, Reflection, Ranking (Elo tournament), Proximity,
// Evolution and Meta-review agents over a population of candidate answers; the highest-Elo candidate wins.
// Closed-book question answering (GPQA Diamond, OpenAI simple-evals format ending in "Answer: $LETTER").
// Paste into a workflow script that defines agent, parallel, log and MODEL.
// Call: await tournamentEvolution({ id, prompt }, phaseTitle)
//
// Deviations from pattern.py (and why):
// 1. Closed book: there is no working directory and no web. Every agent is told (TE_RULE) not to use any
//    tools, files or the web and to answer from its own knowledge and reasoning only. pattern.py gives the
//    candidate-producing and full-review agents workspace tools.
// 2. Candidates are whole answers (reasoning plus the final "Answer: X" line), not answer + forked workspace.
//    Dropped workspace-specific parts: workspace forking (_fork) and the fork lock, adopting a parent's
//    workspace in evolution/full review (ws.adopt), adopting the winner's workspace into the graded
//    workspace, the base snapshot, and "Files changed" diffs in _show (SHOW_LIMIT now only truncates reviews,
//    as in pattern.py's r1/r2/"Its reviews" slices). _show becomes "Final answer:\n<candidate text>".
// 3. Workspace-grounding texts are mapped to closed-book reasoning, keeping each strategy's purpose:
//    - Generation "explore" (source: literature exploration, pattern.py: read the working directory) becomes
//      "recall the relevant established knowledge, summarise what it establishes, then build on it".
//    - Full review "use the tools to gather evidence (read files, run code)" becomes "gather evidence for and
//      against by recalling relevant facts and independently re-deriving key steps and calculations".
//    - Evolution "grounding" "gathering evidence (read the files, run code)" becomes "gathering evidence (recall
//      relevant facts, re-derive the calculations)".
//    - "writing any files it needs", "The files of the first are in your working directory", "Your working
//      directory holds the task's original files", "Your working directory is your own copy" and the debate's
//      "You may use the tools to inspect files ..." sentence are removed (no files exist).
//    - The SOLVER system prompt (Python helpers) is replaced by TE_SOLVER, the same text minus the tool
//      sentence: "Check your work before finishing. Your final message must give the final answer in exactly
//      the format the task asks for."
// 4. Multi-turn agents are emulated. Claude Code subagents are stateless per agent() call, so pattern.py's
//    multi-send conversations (the Generation debate, up to TE_MAX_DEBATE_TURNS turns; the Reflection agent's
//    full -> deep verification -> simulation reviews) are one agent() call per send, each carrying the earlier
//    messages and replies of that conversation as a transcript. Same number of model turns as Python.
// 5. System prompt + user message are sent as one prompt (Claude Code subagents take a single prompt).
// 6. Caps scaled for the ~60 agent-calls-per-question budget: MAX_IDEAS 9 -> 7. With pattern.py's other caps
//    unchanged the worst case is then exactly 60 calls (1 supervisor + 7 initial generation (debate <= 5 turns)
//    + 12 reviews; it1: 1 proximity + 3 matches + 1 meta-review + 3 evolutions + 12 reviews; it2: 1 + 6 + 1 +
//    1 evolution (room = 7 - 6) + 4 reviews; it3: 1 + 6). With MAX_IDEAS = 9 it would be 70. Every other cap
//    (K = 32, initial Elo 1200, MAX_MATCHES_PER_IDEA 6, MAX_ITERATIONS 3, MAX_MATCHES_PER_BATCH 6, debate turns
//    5, EVOLUTIONS_PER_STEP 3, EVOLUTION_TOP 5) is pattern.py's value.
// 7. Final answer format: the winner's text is returned; if its last non-empty line is not an "Answer: X" line,
//    the letter it chose (last match of (?i)Answer[ \t]*:[ \t]*\$?([A-D])\$?) is appended as "Answer: X".
//    pattern.py returns the answer text unchanged (its harness grades the format).
// 8. Agents returning nothing (null) are treated as Python treats empty/missing JSON fields: initial review
//    without passes -> fails; match without better_idea -> "1" (pattern.py's r.get("better_idea", "1"));
//    supervisor without criteria -> pattern.py's default criteria text; empty text answers stay "".
// 9. ctx.log("tournament", ranking=...) becomes log(); parallel() is used wherever pattern.py uses
//    ctx.parallel. Elo arithmetic, pairing, caps, the stop rule and the evolve-vs-generate rule run in the
//    script exactly as pattern.py computes them (deterministic, ties broken by id; no randomness).
// 10. Model: every agent uses MODEL (one model, as in pattern.py).

const TE_INITIAL_ELO = 1200          // source: "We set the initial Elo rating of 1200 for the newly added hypothesis."
const TE_K_FACTOR = 32               // pattern.py's choice (source gives no value)
const TE_MAX_IDEAS = 7               // pattern.py: 9; scaled to 7 for the call budget (deviation 6)
const TE_MAX_MATCHES_PER_IDEA = 6    // pattern.py
const TE_MAX_ITERATIONS = 3          // pattern.py
const TE_MAX_MATCHES_PER_BATCH = 6   // pattern.py
const TE_MAX_DEBATE_TURNS = 5        // pattern.py (source: typically 3-5, max 10)
const TE_EVOLUTIONS_PER_STEP = 3     // pattern.py (source pseudocode: three strategies per call)
const TE_EVOLUTION_TOP = 5           // pattern.py (source: "FETCH the top 5 hypotheses")
const TE_SHOW_LIMIT = 4000           // pattern.py; here only truncates reviews (deviation 2)

const TE_RULE = '\n\nThis is a closed-book task. Do not use any tools, files or the web: do not read, list or search anything on this machine and do not search or fetch anything online. Answer from your own knowledge and reasoning only.'

const TE_SOLVER = 'You are solving a task autonomously. Check your work before finishing. Your final message must give the final answer in exactly the format the task asks for.'

const TE_CONFIG =
  'You parse a task into a research plan configuration for a system that generates, reviews, ranks and improves ' +
  'candidate solutions. Capture the preferences, attributes and constraints a solution must satisfy, and the criteria ' +
  'for evaluating solution quality. Always include these default criteria: alignment with the task (the solution must ' +
  'precisely meet the task\'s requirements, preferences and constraints, including the exact answer format), ' +
  'plausibility (free of readily apparent flaws), testability (it can be checked), and safety.'
const TE_INITIAL_REVIEW =
  'You are the Reflection agent, acting as a peer reviewer. You perform an initial review of a candidate solution ' +
  'without using any tools: assess its correctness, its quality and a preliminary assessment of safety against the ' +
  'evaluation criteria. The aim is to quickly discard flawed or otherwise unsuitable candidates.'
const TE_FULL_REVIEW =
  'You are the Reflection agent, acting as a rigorous peer reviewer of a candidate solution. Gather evidence for ' +
  'and against the candidate by recalling the relevant established facts and independently re-deriving its key ' +
  'steps and calculations.'
const TE_PROXIMITY =
  'You are the Proximity agent. You calculate the similarity between candidate solutions, taking into account the ' +
  'specific task, so similar candidates can be compared with each other in the tournament.'
const TE_RANKING = 'You are the Ranking agent, an expert evaluator comparing candidate solutions in a tournament.'
const TE_META_REVIEW = 'You are an expert in research and meta-analysis.'

const TE_SINGLE_TURN = (f) =>
  'You are an expert evaluator tasked with comparing two candidate solutions. Evaluate the two provided solutions ' +
  '(solution 1 and solution 2) and determine which one is superior based on the specified criteria. Provide a ' +
  `concise rationale for your selection, concluding with which is the better idea.\n\n# Goal\n${f.goal}\n\n` +
  `# Evaluation criteria\n${f.prefs}\n\n# Considerations\n${f.notes}\nEach solution includes an independent review. These ` +
  'reviews may contain numerical scores. Disregard these scores in your comparative analysis, as they may not be ' +
  `directly comparable across reviews.\n\n# Solution 1\n${f.h1}\n\n# Solution 2\n${f.h2}\n\n# Review of solution 1\n${f.r1}\n\n` +
  `# Review of solution 2\n${f.r2}`
const TE_DEBATE_MATCH = (f) =>
  'You are an expert in comparative analysis, simulating a panel of domain experts engaged in a structured ' +
  'discussion to evaluate two competing candidate solutions. The objective is to rigorously determine which solution ' +
  'is superior based on a predefined set of criteria. The experts possess no pre-existing biases toward either ' +
  'solution and are solely focused on identifying the optimal choice, given that only one can be used.\n\n' +
  `# Goal\n${f.goal}\n\n# Criteria for superiority\n${f.prefs}\n\n# Solution 1\n${f.h1}\n\n# Solution 2\n${f.h2}\n\n` +
  `# Initial review of solution 1\n${f.r1}\n\n# Initial review of solution 2\n${f.r2}\n\n` +
  '# Debate procedure\nThe discussion will unfold in a series of turns, typically ranging from 3 to 5, with a maximum ' +
  'of 10. Turn 1: begin with a concise summary of both solutions and their respective reviews. Subsequent turns: pose ' +
  'clarifying questions to address any ambiguities or uncertainties; critically evaluate each solution in relation to ' +
  'the stated goal and criteria, considering potential for correctness, utility and practical applicability, ' +
  'sufficiency of detail and specificity, and desirability for use; identify and articulate any weaknesses, ' +
  `limitations or potential flaws in either solution.\n\n# Additional notes\n${f.notes}\n\n` +
  '# Termination and judgment\nOnce the discussion has reached sufficient depth and all relevant questions and ' +
  'concerns have been thoroughly addressed, provide a conclusive judgment that succinctly states the rationale for the ' +
  'selection, then indicate the better idea: 1 or 2.'
const TE_DEBATE_GENERATION = (goal, prefs, extra) =>
  'You are an expert participating in a collaborative discourse concerning the generation of a solution to the task ' +
  'below. You will engage in a simulated discussion with other experts, playing each of them in turn. The overarching ' +
  `objective is to collaboratively develop a robust, correct solution.\n\n# Goal\n${goal}\n\n` +
  `# Criteria for a high-quality solution\n${prefs}\n${extra}\n# Procedure\nInitial contribution: propose three distinct ` +
  'approaches. Subsequent contributions: pose clarifying questions if ambiguities or uncertainties arise; critically ' +
  'evaluate the approaches proposed so far for adherence to the criteria, utility and practicality, and level of ' +
  'detail and specificity; identify any weaknesses or potential limitations; propose concrete improvements; conclude ' +
  'your contribution with a refined iteration of the solution.\n\n' +
  '# General guidelines\nExhibit boldness and creativity. Maintain a helpful and collaborative approach. Prioritize a ' +
  'high-quality solution.\n\n# Termination condition\nWhen sufficient discussion has transpired (typically 3-5 ' +
  `conversational turns, with a maximum of ${TE_MAX_DEBATE_TURNS}) and all relevant questions and points have been thoroughly ` +
  'addressed, conclude by writing SOLUTION (in capital letters) followed by the final answer in exactly the format the ' +
  'task asks for.\n\nGive the first contribution now.'
const TE_NEXT_TURN = 'Your turn: give the next contribution in the discussion (or conclude with SOLUTION if the termination condition is met).'

const teGenHead = (goal, prefs, extra) =>
  `You are an expert tasked with formulating a robust solution to the following task.\n\n# Goal\n${goal}\n\n` +
  `# Criteria for a strong solution\n${prefs}\n${extra}\n`
const TE_GENERATION = {
  explore: (f) => teGenHead(f.goal, f.prefs, f.extra) +
    'First recall the established knowledge relevant to the task and ground your reasoning by summarizing what it ' +
    'establishes. Then build on that summary to produce the solution, in detail.',
  assumptions: (f) => teGenHead(f.goal, f.prefs, f.extra) +
    'Iteratively identify the testable intermediate assumptions which, if true, lead to a solution. Break each into ' +
    'sub-assumptions through conditional reasoning hops (if this holds, then what follows), check them, and aggregate ' +
    'them into a complete solution.',
  expansion: (f) => teGenHead(f.goal, f.prefs, f.extra) +
    'To explore previously unexplored areas of the solution space, review the existing solutions, the overview and the ' +
    'feedback below, and use them to choose an additional direction. Then produce a complete solution along that ' +
    `direction.\n\n# Existing solutions\n${f.existing}\n\n# Overview of the solutions so far\n${f.overview}`,
}

const TE_EVOLUTION = {
  combination: (f) => 'Combine the best aspects of these two top-ranked solutions into a new, stronger solution.' +
    `\n\n# First solution\n${f.h1}\n\n# Second solution\n${f.h2}`,
  simplification: (f) => 'Simplify this top-ranked solution so it is easier to verify and test, keeping it correct and ' +
    `complete.\n\n# Solution\n${f.h1}`,
  out_of_box: (f) => 'You are an expert tasked with generating a single new solution inspired by analogous elements from the ' +
    'solutions below. Identify promising avenues they leave unexplored, then develop a detailed, original and ' +
    'specific solution, leveraging analogous principles from them. This should not be a mere aggregation of the ' +
    'existing solutions; move away from them and think out-of-the-box. Use them for analogy and inspiration, not ' +
    `direct replication.\n\n# Solutions\n${f.tops}`,
  feasibility: (f) => 'You are an expert in feasibility analysis. Refine this top-ranked solution: address its issues and make it more ' +
    'coherent, practical and feasible, rectifying any underlying problems with invalid assumptions, while keeping its ' +
    `logical coherence and specific articulation.\n\n# Solution\n${f.h1}`,
  grounding: (f) => 'Improve this top-ranked solution by identifying its weaknesses, gathering evidence (recall relevant facts, ' +
    're-derive the calculations), suggesting improvements and elaborating on details to fill reasoning gaps.' +
    `\n\n# Solution\n${f.h1}`,
  inspiration: (f) => `Create a new solution inspired by these top-ranked solutions.\n\n# Solutions\n${f.tops}`,
}
const TE_STRATEGY_CYCLE = ['combination', 'simplification', 'out_of_box', 'feasibility', 'grounding', 'inspiration']

const TE_STR = { type: 'string' }
const TE_CONFIG_SCHEMA = { type: 'object', properties: { criteria: TE_STR }, required: ['criteria'] }
const TE_INITIAL_SCHEMA = { type: 'object', properties: { review: TE_STR, passes: { type: 'boolean' } }, required: ['review', 'passes'] }
const TE_PROXIMITY_SCHEMA = { type: 'object', properties: { pairs: { type: 'array', items: { type: 'object', properties: { a: { type: 'integer' }, b: { type: 'integer' }, similarity: { type: 'integer' } }, required: ['a', 'b', 'similarity'] } } }, required: ['pairs'] }
const TE_DEBATE_SCHEMA = { type: 'object', properties: { debate: TE_STR, better_idea: { type: 'string', enum: ['1', '2'] } }, required: ['debate', 'better_idea'] }
const TE_SINGLE_SCHEMA = { type: 'object', properties: { rationale: TE_STR, better_idea: { type: 'string', enum: ['1', '2'] } }, required: ['rationale', 'better_idea'] }
const TE_META_SCHEMA = { type: 'object', properties: { meta_review: TE_STR, overview: TE_STR }, required: ['meta_review', 'overview'] }

const TE_ANSWER_RE = /Answer[ \t]*:[ \t]*\$?([A-D])\$?/gi

// Ensures the returned text ends with an "Answer: X" line (deviation 7).
function teFinalize(text) {
  text = text || ''
  const lines = text.split('\n').map(s => s.trim()).filter(Boolean)
  const lastLine = lines.length ? lines[lines.length - 1] : ''
  if (/^\**Answer[ \t]*:[ \t]*\$?[A-D]\$?\**$/i.test(lastLine)) return text
  const all = [...text.matchAll(TE_ANSWER_RE)]
  if (!all.length) return text
  return text.replace(/\s+$/, '') + `\n\nAnswer: ${all[all.length - 1][1].toUpperCase()}`
}

async function tournamentEvolution(t, ph) {
  const task = t.prompt
  const cands = []      // the population: every candidate ever generated (context memory)
  const reviews = []    // all reviews, for the meta-review
  const debates = []    // all match transcripts / rationales, for the meta-review
  const proximity = {}  // "a,b" (a < b) -> similarity 1-5
  let feedback = '', overview = '', prefs = '', evolutionStep = 0, calls = 0

  const call = (prompt, label, schema) => {
    calls++
    const opts = { model: MODEL, label: `te ${label} ${t.id}`, phase: ph }
    if (schema) opts.schema = schema
    return agent(prompt + TE_RULE, opts)
  }
  const notes = (generation) => {
    if (!feedback) return ''
    const how = generation ? ' Use it selectively: avoid over-fitting to these critiques.' : ''
    return `\n# Meta-review feedback from the previous iteration${how}\n${feedback}\n`
  }
  const show = (c) => `Final answer:\n${c.answer}`
  const newCand = (origin, answer) => {
    const c = { id: cands.length + 1, origin, answer: answer || '', review: '', passed: false, elo: null, matches: 0, played: new Set() }
    cands.push(c)
    return c
  }
  const ranked = () => cands.filter(c => c.elo !== null).sort((a, b) => (b.elo - a.elo) || (a.id - b.id))
  const pkey = (a, b) => a < b ? `${a},${b}` : `${b},${a}`
  const listing = (cs, withElo) => cs.map(c => `## Solution ${c.id}${withElo ? ` (Elo ${Math.round(c.elo)})` : ''}\n${show(c)}`).join('\n\n')

  // -- generation agent --
  async function generate(strategy, it) {
    const name = `generation-${strategy}-${it}`
    if (strategy === 'debate') {
      const first = `${TE_SOLVER}\n\n${TE_DEBATE_GENERATION(task, prefs, notes(true))}`
      const convo = []  // emulated conversation (deviation 4)
      const turnPrompt = (msg) => first + (convo.length ? '\n\n# Discussion so far\n' + convo.map(([who, x]) => `[${who}]\n${x}`).join('\n\n') + `\n\n${msg}` : '')
      let reply = (await call(turnPrompt(''), `${name} turn 1`)) || ''
      convo.push(['Your contribution 1', reply])
      for (let k = 2; k <= TE_MAX_DEBATE_TURNS; k++) {
        if (reply.includes('SOLUTION')) break
        reply = (await call(turnPrompt(TE_NEXT_TURN), `${name} turn ${k}`)) || ''
        convo.push([`Your contribution ${k}`, reply])
      }
      const i = reply.indexOf('SOLUTION')
      const answer = i >= 0 ? reply.slice(i + 'SOLUTION'.length).replace(/^[ :\n]+/, '') : reply
      return newCand(strategy, answer)
    }
    const top = ranked().slice(0, TE_EVOLUTION_TOP)
    const prompt = TE_GENERATION[strategy]({ goal: task, prefs, extra: notes(true), existing: listing(top) || '(none yet)', overview: overview || '(none yet)' })
    const answer = await call(`${TE_SOLVER}\n\n${prompt}\n\nYour final message must give the final answer in exactly the format the task asks for.`, name)
    return newCand(strategy, answer)
  }

  // -- reflection agent --
  async function review(c) {
    const head = `# Task\n${task}\n\n# Evaluation criteria\n${prefs}\n${notes(false)}\n# Candidate solution\n`
    const init = (await call(`${TE_INITIAL_REVIEW}\n\n${head}${show(c)}`, `reflection-initial-${c.id}`, TE_INITIAL_SCHEMA)) || {}
    let text = `Initial review: ${init.review || ''}`
    if (init.passes) {
      const name = `reflection-full-${c.id}`
      const msgs = [
        head + show(c) + '\n\nFull review: evaluate the candidate\'s correctness and quality against the ' +
        'criteria, scrutinizing its underlying assumptions and reasoning, grounded in the evidence you gather.',
        'Deep verification review: decompose the candidate into its constituent assumptions, break each into ' +
        'fundamental sub-assumptions, and evaluate each independently for correctness. Summarize which ' +
        'incorrect assumptions could invalidate the candidate, and for each say whether it is fundamental to ' +
        'the candidate or a non-fundamental error that later refinement could fix.',
        'Simulation review: simulate the candidate step by step (for example, carry out its procedure or ' +
        'execute its logic on the task) and identify and summarize potential failure scenarios.',
      ]
      const replies = []
      const kinds = ['full', 'deep', 'simulation']
      for (let k = 0; k < msgs.length; k++) {  // one conversation, emulated as a transcript (deviation 4)
        let p = `${TE_FULL_REVIEW}\n\n`
        for (let j = 0; j < k; j++) p += `[Message ${j + 1}]\n${msgs[j]}\n\n[Your reply ${j + 1}]\n${replies[j]}\n\n`
        p += k ? `[Message ${k + 1}]\n${msgs[k]}` : msgs[k]
        replies.push((await call(p, `${name} ${kinds[k]}`)) || '')
      }
      text += `\n\nFull review: ${replies[0]}\n\nDeep verification review: ${replies[1]}\n\nSimulation review: ${replies[2]}`
    }
    c.review = text
    c.passed = !!init.passes
    reviews.push(`Review of solution ${c.id}:\n${text}`)
    if (c.passed && c.elo === null) c.elo = TE_INITIAL_ELO  // AddToTournament
  }
  const reviewAll = (cs) => parallel((cs || []).filter(Boolean).map(c => () => review(c)))

  // -- proximity agent --
  async function updateProximity() {
    const r = ranked()
    const missing = []
    for (let i = 0; i < r.length; i++) for (let j = i + 1; j < r.length; j++) {
      if (!(pkey(r[i].id, r[j].id) in proximity)) missing.push([r[i].id, r[j].id])
    }
    if (!missing.length) return
    const out = (await call(`${TE_PROXIMITY}\n\n# Task\n${task}\n${notes(false)}\n# Candidate solutions\n${listing(r)}\n\nScore the similarity of each of ` +
      'these pairs from 1 (unrelated approaches) to 5 (essentially the same solution): ' +
      missing.map(([a, b]) => `(${a}, ${b})`).join(', '), 'proximity', TE_PROXIMITY_SCHEMA)) || {}
    for (const p of out.pairs || []) {
      const a = parseInt(p && p.a, 10), b = parseInt(p && p.b, 10), s = parseInt(p && p.similarity, 10)
      if (!Number.isFinite(a) || !Number.isFinite(b) || !Number.isFinite(s)) continue
      proximity[pkey(a, b)] = Math.max(1, Math.min(5, s))
    }
  }

  // -- ranking agent --
  function match(a, b, debate, it) {
    const f = { goal: task, prefs, notes: feedback || '(none)', h1: show(a), h2: show(b), r1: a.review.slice(0, TE_SHOW_LIMIT), r2: b.review.slice(0, TE_SHOW_LIMIT) }
    const label = `ranking-${it}-${a.id}v${b.id} ${debate ? 'debate' : 'single'}`
    if (debate) return call(`${TE_RANKING}\n\n${TE_DEBATE_MATCH(f)}`, label, TE_DEBATE_SCHEMA)
    return call(`${TE_RANKING}\n\n${TE_SINGLE_TURN(f)}`, label, TE_SINGLE_SCHEMA)
  }
  async function tournamentBatch(it) {
    const r = ranked()
    if (r.length < 2) return
    const top = new Set(r.slice(0, Math.floor((r.length + 1) / 2)).map(c => c.id))
    // newer (fewest matches) and top-ranked candidates first; each is paired with the most similar opponent
    const order = [...r].sort((x, y) => (x.matches - y.matches) || (y.elo - x.elo) || (x.id - y.id))
    const pairs = [], used = new Set()
    const limit = Math.min(TE_MAX_MATCHES_PER_BATCH, r.length)
    for (const c of [...order, ...order]) {
      if (pairs.length >= limit) break
      const options = r.filter(o => o !== c && !used.has(pkey(c.id, o.id)))
      if (!options.length) continue
      const fresh = options.filter(o => !c.played.has(o.id))
      const pool = fresh.length ? fresh : options
      const keyOf = (o) => [proximity[pkey(c.id, o.id)] || 0, -Math.abs(o.elo - c.elo), -o.id]
      let best = pool[0], bk = keyOf(best)
      for (const o of pool.slice(1)) {  // max by tuple; the first maximum wins, as in Python's max()
        const k = keyOf(o)
        if (k[0] > bk[0] || (k[0] === bk[0] && (k[1] > bk[1] || (k[1] === bk[1] && k[2] > bk[2])))) { best = o; bk = k }
      }
      used.add(pkey(c.id, best.id))
      pairs.push([c, best, top.has(c.id) && top.has(best.id)])
    }
    const results = await parallel(pairs.map(([a, b, d]) => () => match(a, b, d, it)))
    pairs.forEach(([a, b, debate], i) => {
      const res = (results && results[i]) || {}
      const scoreA = String(res.better_idea === undefined || res.better_idea === null ? '1' : res.better_idea) === '1' ? 1 : 0
      const expectedA = 1 / (1 + Math.pow(10, (b.elo - a.elo) / 400))
      a.elo += TE_K_FACTOR * (scoreA - expectedA)
      b.elo -= TE_K_FACTOR * (scoreA - expectedA)
      for (const [x, y] of [[a, b], [b, a]]) { x.matches += 1; x.played.add(y.id) }
      debates.push(`${debate ? 'Debate' : 'Comparison'}, solution ${a.id} vs ${b.id} ` +
        `(winner ${scoreA ? a.id : b.id}):\n${res.debate || res.rationale || ''}`)
    })
    log(`te ${t.id}: iteration ${it} batch: ${pairs.map(([a, b, d]) => `${a.id}v${b.id}${d ? '(debate)' : ''}`).join(' ')}`)
  }

  // -- meta-review agent --
  async function metaReview(it) {
    const top = listing(ranked().slice(0, TE_EVOLUTION_TOP), true)
    const out = (await call(`${TE_META_REVIEW}\n\nSynthesize a comprehensive meta-review of the provided reviews and tournament debates pertaining to the ` +
      `following goal.\n\n# Goal\n${task}\n\n# Preferences\n${prefs}\n\n# Reviews\n` +
      reviews.join('\n\n') + '\n\n# Tournament debates and comparisons\n' + (debates.join('\n\n') || '(none)') +
      `\n\n# Top-ranked solutions\n${top || '(none)'}\n\n# Instructions\nmeta_review: a structured meta-analysis ` +
      'of the reviews and debates. Focus on identifying recurring critique points and common issues. It should ' +
      'provide actionable insights for whoever develops or reviews future solutions. Refrain from evaluating ' +
      'individual solutions or reviews; produce a synthesized meta-analysis.\noverview: synthesize the top-ranked ' +
      'solutions into an overview of the directions relevant to the goal, justifying their importance, suggesting ' +
      'specific checks within each, and highlighting areas not yet explored.', `meta-review-${it}`, TE_META_SCHEMA)) || {}
    feedback = out.meta_review || feedback
    overview = out.overview || overview
  }

  // -- evolution agent --
  async function evolve(it) {
    const tops = ranked().slice(0, TE_EVOLUTION_TOP)
    const n = TE_STRATEGY_CYCLE.length
    const chosen = []
    for (let k = 0; k < n; k++) {
      const s = TE_STRATEGY_CYCLE[(evolutionStep * TE_EVOLUTIONS_PER_STEP + k) % n]
      if (chosen.length < TE_EVOLUTIONS_PER_STEP && !(s === 'combination' && tops.length < 2)) chosen.push(s)
    }
    evolutionStep++
    const room = Math.max(0, TE_MAX_IDEAS - cands.length)
    return parallel(chosen.slice(0, Math.max(1, room)).map(s => () => evolveOne(s, tops, it)))
  }
  async function evolveOne(strategy, tops, it) {
    const prompt = TE_EVOLUTION[strategy]({
      h1: `${show(tops[0])}\n\nIts reviews:\n${tops[0].review.slice(0, TE_SHOW_LIMIT)}`,
      h2: tops.length > 1 ? show(tops[1]) : '',
      tops: listing(tops),
    })
    const answer = await call(`${TE_SOLVER}\n\n# Task\n${task}\n\n# Criteria\n${prefs}\n${notes(false)}\n${prompt}\n\n` +
      'Your final message must give the final answer in exactly the format the task asks for.', `evolution-${strategy}-${it}`)
    return newCand(strategy, answer)
  }

  // -- supervisor --
  const cfg = (await call(`${TE_CONFIG}\n\n# Task\n${task}`, 'supervisor', TE_CONFIG_SCHEMA)) || {}
  prefs = cfg.criteria || 'Alignment with the task, plausibility, testability, safety.'
  await reviewAll(await parallel(['explore', 'debate', 'assumptions'].map(s => () => generate(s, 0))))
  for (let it = 1; it <= TE_MAX_ITERATIONS; it++) {
    let r = ranked()
    const topBefore = r.length ? r[0].id : null
    await updateProximity()
    await tournamentBatch(it)
    r = ranked()
    const avgMatches = r.reduce((s, c) => s + c.matches, 0) / Math.max(1, r.length)
    if (it === TE_MAX_ITERATIONS || cands.length >= TE_MAX_IDEAS || (r.length && avgMatches >= TE_MAX_MATCHES_PER_IDEA)) break
    await metaReview(it)
    const stalled = r.length > 0 && r[0].id === topBefore  // quality stopped improving
    const fresh = stalled ? await evolve(it) : [await generate('expansion', it)]
    log(`te ${t.id}: iteration ${it}: ${stalled ? 'top unchanged -> evolution' : 'top changed -> research expansion'} (+${(fresh || []).filter(Boolean).length} candidates, ${cands.length} total)`)
    await reviewAll(fresh)
  }
  const r = ranked()
  const best = r.length ? r[0] : cands[0]  // adapter: if nothing passed review, fall back to the first candidate
  log(`te ${t.id}: tournament ranking ${r.map(c => `${c.id}:${c.origin}:${Math.round(c.elo)}`).join(' ') || '(empty)'}; ${calls} agent calls`)
  return teFinalize(best ? best.answer : '')
}
