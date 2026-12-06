// Smoke test for tournament_evolution.js with deterministic stub agents (no model calls).
// Run: node smoke_te.js
const fs = require('fs')
const path = require('path')
const vm = require('vm')
const assert = require('assert')

const SRC = fs.readFileSync(path.join(__dirname, 'tournament_evolution.js'), 'utf8')
const QUESTION = 'Answer the following multiple choice question. The last line of your response should be of the following format: \'Answer: $LETTER\' (without quotes) where LETTER is one of ABCD. Think step by step before answering.\n\nWhat is 2+2?\n\nA) 3\nB) 4\nC) 5\nD) 22'

function makeStub(opts) {
  const calls = []
  const logs = []
  async function agent(prompt, o) {
    calls.push({ prompt, o })
    assert.strictEqual(o.model, 'STUB-MODEL', 'every agent uses MODEL')
    assert.ok(prompt.includes('This is a closed-book task. Do not use any tools, files or the web'), 'closed-book rule in every prompt')
    if (o.schema) assert.strictEqual(o.schema.type, 'object', 'schema root is object')
    const L = o.label
    let m
    if (L.startsWith('te supervisor')) return { criteria: 'Correct letter; sound physics; ends with Answer line.' }
    if ((m = L.match(/^te generation-debate-(\d+) turn (\d+)/))) {
      const turn = +m[2]
      return turn >= opts.debateTurns ? `Expert C: refined.\nSOLUTION: 2+2=4.\nAnswer: B` : `Expert ${turn}: three approaches ... still discussing.`
    }
    if ((m = L.match(/^te generation-(\w+)-(\d+)/))) {
      if (m[1] === 'explore') return 'Recall: integers add. I think the answer is B. Answer: B\nThat concludes my reasoning.'
      return `Strategy ${m[1]}: 2+2=4.\nAnswer: B`
    }
    if ((m = L.match(/^te evolution-(\w+)-(\d+)/))) return `Evolved (${m[1]}): 4.\nAnswer: B`
    if ((m = L.match(/^te reflection-initial-(\d+)/))) return { review: `initial review of ${m[1]}`, passes: !opts.failIds.includes(+m[1]) }
    if ((m = L.match(/^te reflection-full-(\d+) (\w+)/))) return `${m[2]} review of ${m[1]}`
    if (L.startsWith('te proximity')) {
      const pairs = [...prompt.matchAll(/\((\d+), (\d+)\)/g)].map(x => ({ a: +x[1], b: +x[2], similarity: (+x[1] + +x[2]) % 5 + 1 }))
      return { pairs }
    }
    if ((m = L.match(/^te ranking-(\d+)-(\d+)v(\d+) (debate|single)/))) {
      const a = +m[2], b = +m[3]
      const winner = opts.lowerWins ? Math.min(a, b) : Math.max(a, b)
      const better_idea = winner === a ? '1' : '2'
      return m[4] === 'debate' ? { debate: `panel debate ${a} vs ${b}`, better_idea } : { rationale: `compare ${a} vs ${b}`, better_idea }
    }
    if ((m = L.match(/^te meta-review-(\d+)/))) return { meta_review: `META-FEEDBACK-${m[1]}`, overview: `OVERVIEW-${m[1]}` }
    throw new Error('unexpected label ' + L)
  }
  const parallel = (thunks) => Promise.all(thunks.map(f => f()))
  const log = (msg) => logs.push(msg)
  return { agent, parallel, log, calls, logs }
}

async function runScenario(name, opts) {
  const s = makeStub(opts)
  const ctx = vm.createContext({ agent: s.agent, parallel: s.parallel, log: s.log, MODEL: 'STUB-MODEL', console })
  vm.runInContext(SRC + '\n;globalThis.__te = tournamentEvolution;', ctx)
  const out = await ctx.__te({ id: 't1', prompt: QUESTION }, 'phase')
  const labels = s.calls.map(c => c.o.label)
  console.log(`\n=== ${name}: ${s.calls.length} agent calls ===`)
  s.logs.forEach(l => console.log('  log: ' + l))
  return { out, labels, calls: s.calls, logs: s.logs }
}

;(async () => {
  // Scenario A: worst case. Debate runs all 5 turns, every candidate passes, the lower id always wins
  // (so the top never changes -> evolution every iteration).
  const A = await runScenario('A (worst case, evolution)', { debateTurns: 99, failIds: [], lowerWins: true })
  const count = (re) => A.labels.filter(l => re.test(l)).length
  assert.strictEqual(count(/^te supervisor/), 1)
  assert.strictEqual(count(/^te generation-debate-0 turn/), 5, 'debate capped at 5 turns')
  assert.strictEqual(count(/^te generation-explore-0/), 1)
  assert.strictEqual(count(/^te generation-assumptions-0/), 1)
  assert.strictEqual(count(/^te reflection-initial-/), 7, '7 candidates reviewed (MAX_IDEAS = 7)')
  assert.strictEqual(count(/^te reflection-full-\d+ full/), 7)
  assert.strictEqual(count(/^te reflection-full-\d+ deep/), 7)
  assert.strictEqual(count(/^te reflection-full-\d+ simulation/), 7)
  assert.strictEqual(count(/^te proximity/), 3)
  assert.strictEqual(count(/^te ranking-1-/), 3)
  assert.strictEqual(count(/^te ranking-2-/), 6)
  assert.strictEqual(count(/^te ranking-3-/), 6)
  assert.strictEqual(count(/^te meta-review-/), 2)
  assert.deepStrictEqual(A.labels.filter(l => /^te evolution-/.test(l)).map(l => l.split(' ')[1]).sort(),
    ['evolution-combination-1', 'evolution-feasibility-2', 'evolution-out_of_box-1', 'evolution-simplification-1'].sort(),
    'evolution step 1 = combination/simplification/out_of_box; step 2 = feasibility (room 1)')
  assert.strictEqual(count(/^te generation-expansion/), 0)
  // first batch pairing, computed by hand from pattern.py's rule: 1v3 single, 2v1 debate, 3v2 single
  assert.deepStrictEqual(A.labels.filter(l => /^te ranking-1-/.test(l)).map(l => l.split(' ').slice(1, 3).join(' ')),
    ['ranking-1-1v3 single', 'ranking-1-2v1 debate', 'ranking-1-3v2 single'])
  // Elo after batch 1 (by hand: 1231.26, 1200.71, 1168.03), visible in the meta-review prompt
  const meta1 = A.calls.find(c => c.o.label.startsWith('te meta-review-1')).prompt
  for (const s of ['## Solution 1 (Elo 1231)', '## Solution 2 (Elo 1201)', '## Solution 3 (Elo 1168)']) assert.ok(meta1.includes(s), 'meta-review shows ' + s)
  assert.ok(meta1.includes('Debate, solution 2 vs 1 (winner 1)'), 'debate transcript recorded')
  // meta-review feedback appended to later prompts (selectively for generation/evolution notes)
  const evo = A.calls.find(c => c.o.label.startsWith('te evolution-combination-1')).prompt
  assert.ok(evo.includes('META-FEEDBACK-1'), 'feedback in evolution prompt')
  const laterReview = A.calls.find(c => c.o.label.startsWith('te reflection-initial-4')).prompt
  assert.ok(laterReview.includes('# Meta-review feedback from the previous iteration\nMETA-FEEDBACK-1'), 'feedback in reflection prompt')
  const laterMatch = A.calls.find(c => c.o.label.startsWith('te ranking-2-')).prompt
  assert.ok(laterMatch.includes('META-FEEDBACK-1'), 'feedback in ranking notes')
  const firstMatch = A.calls.find(c => c.o.label.startsWith('te ranking-1-')).prompt
  assert.ok(!firstMatch.includes('META-FEEDBACK'), 'no feedback before the first meta-review')
  // deep-verification call carries the full-review transcript
  const deep = A.calls.find(c => c.o.label.startsWith('te reflection-full-1 deep')).prompt
  assert.ok(deep.includes('[Your reply 1]\nfull review of 1'), 'review conversation transcript emulated')
  // Elo is zero-sum: the final ranking sums to 1200 * candidates (rounding tolerance)
  const rankLog = A.logs.find(l => l.includes('tournament ranking'))
  const elos = [...rankLog.matchAll(/\d+:\w+:(\d+)/g)].map(x => +x[1])
  assert.strictEqual(elos.length, 7)
  assert.ok(Math.abs(elos.reduce((a, b) => a + b, 0) - 7 * 1200) <= 4, 'Elo zero-sum')
  // winner = candidate 1 (explore), whose text does not end with the Answer line -> letter appended
  assert.ok(/^1:explore:/.test(rankLog.split('ranking ')[1]), 'candidate 1 has highest Elo')
  assert.ok(A.out.endsWith('That concludes my reasoning.\n\nAnswer: B'), 'Answer line appended: ' + JSON.stringify(A.out))
  assert.ok(A.calls.length <= 60, 'call budget')
  assert.strictEqual(A.calls.length, 60, 'worst case is exactly 60')

  // Scenario B: the newer (higher id) candidate always wins -> the top changes -> research expansion;
  // candidate 2 fails the initial review; the debate ends with SOLUTION on turn 2.
  const B = await runScenario('B (expansion, review failure)', { debateTurns: 2, failIds: [2], lowerWins: false })
  const cb = (re) => B.labels.filter(l => re.test(l)).length
  assert.strictEqual(cb(/^te generation-debate-0 turn/), 2, 'debate stops at SOLUTION')
  assert.strictEqual(cb(/^te reflection-full-2 /), 0, 'failed candidate gets no full review')
  assert.ok(!B.labels.some(l => /ranking-\d+-(2v|\d+v2 )/.test(l)), 'failed candidate never plays')
  assert.ok(cb(/^te generation-expansion-/) >= 1, 'research expansion ran')
  const exp = B.calls.find(c => c.o.label.startsWith('te generation-expansion-1')).prompt
  assert.ok(exp.includes('OVERVIEW-1') && exp.includes('Use it selectively'), 'expansion gets overview and selective feedback')
  assert.ok(/\nAnswer: B$/.test(B.out), 'winner ends with Answer line')
  assert.ok(B.calls.length <= 60, 'call budget')

  console.log(`\nOK: scenario A ${A.calls.length} calls, scenario B ${B.calls.length} calls; winner A = ${JSON.stringify(A.out.slice(-40))}`)
})().catch(e => { console.error('FAIL:', e && e.stack || e); process.exit(1) })
