// Smoke test for the orchestrator_workers and swarm_handoff ports, with deterministic stub agents.
// Run: node D:\Pattern_swarms\workflows\ports\smoke.js
const fs = require('fs'), path = require('path'), vm = require('vm'), assert = require('assert')

function load(file, stubAgent) {
  const calls = [], logs = []
  const ctx = {
    OPUS: 'opus', SONNET: 'sonnet', args: {},
    log: (m) => logs.push(m),
    parallel: (thunks) => Promise.all(thunks.map(f => f())),
    agent: async (prompt, opts) => { calls.push({ prompt, opts: opts || {} }); return stubAgent(prompt, opts || {}, calls.length) },
  }
  vm.createContext(ctx)
  vm.runInContext(fs.readFileSync(path.join(__dirname, file), 'utf8'), ctx, { filename: file })
  return { ctx, calls, logs }
}
const brief = (k) => ({ objective: `obj ${k}`, background: 'bg', output_format: 'fmt', tools_and_sources: 'tools', boundaries: 'bounds' })
const T = { id: 't1', prompt: 'What is 6*7? Answer as a number.' }

async function owCapAndAnswer() {
  let turn = 0
  const { ctx, calls, logs } = load('orchestrator_workers.js', (p, o) => {
    if (o.model === 'sonnet') return `report for ${/# Objective\n(.*)/.exec(p)[1]}`
    turn++
    if (turn === 1) return { action: 'run_subagents', plan_or_notes: 'PLAN: split in 3', briefs: [1, 2, 3].map(brief), answer: '' }
    if (turn === 2) return { action: 'run_subagents', plan_or_notes: 'phase 1 done', briefs: Array.from({ length: 25 }, (_, i) => brief(10 + i)), answer: '' }
    return { action: 'answer', plan_or_notes: '', briefs: [], answer: '42' }
  })
  const out = await ctx.orchestratorWorkers(T, 'ph', 'D:/ws')
  assert.strictEqual(out, '42')
  const subs = calls.filter(c => c.opts.model === 'sonnet')
  assert.strictEqual(subs.length, 20, 'subagent cap 20')
  assert.ok(subs.every(c => c.prompt.includes('Your working directory is D:/ws') && !c.opts.schema))
  const lead3 = calls.filter(c => c.opts.model === 'opus')[2].prompt
  assert.strictEqual((lead3.match(/Subagent limit of 20 reached/g) || []).length, 8, '8 refused briefs')
  assert.ok(lead3.includes('PLAN: split in 3\n\nphase 1 done'), 'memory appended in order')
  assert.ok(lead3.includes('report for obj 1') && lead3.includes('(subagent-20)'))
  const lead1 = calls[0].prompt
  assert.ok(lead1.includes('(memory is empty)') && lead1.includes('[Task]\nWhat is 6*7?'))
  // plan saved before subagents start: lead 2 prompt already shows memory containing the plan
  console.log('ow cap+answer ok:', logs.join(' | '))
}

async function owTurnCapWeb() {
  const { ctx, calls, logs } = load('orchestrator_workers.js', (p, o) => {
    if (o.model === 'sonnet') return 'r'
    if (!o.schema) return 'forced final 42'
    return { action: 'run_subagents', plan_or_notes: '', briefs: [brief(1)], answer: '' }
  })
  const out = await ctx.orchestratorWorkers(T, 'ph', null)
  assert.strictEqual(out, 'forced final 42')
  const leads = calls.filter(c => c.opts.model === 'opus')
  assert.strictEqual(leads.length, 9, '8 lead turns + 1 forced final')
  assert.ok(leads[7].prompt.includes('This is your last turn') && !leads[6].prompt.includes('This is your last turn'))
  assert.strictEqual(calls.filter(c => c.opts.model === 'sonnet').length, 7, 'no subagents on the last turn')
  assert.ok(calls.every(c => c.prompt.includes('select:WebSearch,WebFetch') && !c.prompt.includes('Your working directory')))
  assert.ok(leads[0].prompt.includes('the same tools as you (web search and fetch)'))
  console.log('ow turn cap+web ok:', logs.slice(-2).join(' | '))
}

const convOf = (p) => p.slice(p.indexOf('# Conversation so far\n'), p.indexOf('\n\n# Your handoff functions'))
const roleOf = (p) => /You are the (research|planning|report writing) agent/.exec(p)[1]

async function shTransfers() {
  const script = [
    { action: 'transfer', transfer_to: 'transfer_to_planning_agent', message: 'found: 6 and 7' },
    { action: 'transfer', transfer_to: 'transfer_to_planning_agent', message: '' },  // to itself: refused
    { action: 'transfer', transfer_to: 'transfer_to_report_writing_agent', message: 'plan: multiply' },
    { action: 'reply', transfer_to: '', message: '42' },
  ]
  const { ctx, calls, logs } = load('swarm_handoff.js', (p, o, n) => script[n - 1])
  const out = await ctx.swarmHandoff(T, 'ph', 'D:/ws')
  assert.strictEqual(out, '42')
  assert.deepStrictEqual(calls.map(c => roleOf(c.prompt)), ['research', 'planning', 'planning', 'report writing'])
  for (let i = 1; i < calls.length; i++) assert.ok(convOf(calls[i].prompt).startsWith(convOf(calls[i - 1].prompt)), 'history only grows')
  const last = calls[3].prompt
  assert.ok(last.includes('[Research agent called transfer_to_planning_agent]\n{"assistant":"Planning agent"}'))
  assert.ok(last.includes('You are already the Planning agent agent.'))
  // the text after the conversation is identical for every agent; only the system role differs
  const tail = (p) => p.slice(p.indexOf('\n\n# Your handoff functions'))
  assert.ok(calls.every(c => tail(c.prompt) === tail(calls[0].prompt)))
  assert.ok(calls.every(c => c.opts.model === 'opus' && c.opts.schema))
  console.log('sh transfers ok:', logs.join(' | '))
}

async function shCaps() {
  const order = ['transfer_to_planning_agent', 'transfer_to_report_writing_agent', 'transfer_to_research_agent']
  const { ctx, calls, logs } = load('swarm_handoff.js', (p, o, n) => ({ action: 'transfer', transfer_to: order[(n - 1) % 3], message: `m${n}` }))
  const out = await ctx.swarmHandoff(T, 'ph', null)
  assert.strictEqual(calls.length, 18, 'call limit 2*(8+1)')
  assert.strictEqual(logs.filter(l => l.includes('handoff ')).length, 8, 'exactly 8 handoffs')
  assert.strictEqual(out, 'm18')
  assert.ok(calls[17].prompt.includes('Handoffs are no longer available. Answer the request yourself.'))
  assert.ok(calls[0].prompt.includes('search and read the web') && calls[0].prompt.includes('select:WebSearch,WebFetch'))
  // after the cap the agent answers on its next turn
  let k = 0
  const b = load('swarm_handoff.js', () => (++k <= 9 ? { action: 'transfer', transfer_to: order[(k - 1) % 3], message: '' } : { action: 'reply', transfer_to: '', message: 'final' }))
  assert.strictEqual(await b.ctx.swarmHandoff(T, 'ph', 'D:/ws'), 'final')
  assert.strictEqual(b.calls.length, 10)
  assert.ok(b.calls[9].prompt.includes('Handoffs are no longer available'))
  console.log('sh caps ok:', logs.slice(-2).join(' | '))
}

;(async () => {
  for (const f of [owCapAndAnswer, owTurnCapWeb, shTransfers, shCaps]) await f()
  console.log('ALL SMOKE TESTS PASSED')
})().catch(e => { console.error('SMOKE FAILED:', e); process.exit(1) })
