/* ReVSI route-planning, PIR-2026-000132. Node 22+ and hyparquet 1.35.3.
   Input is a local, pinned public Parquet. Output contains aggregates only.
   No video model or model predictions are used. */
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
import { parquetReadObjects } from 'hyparquet'

const data = await readFile(process.argv[2])
const sha = createHash('sha256').update(data).digest('hex')
assert.equal(sha, 'd7b1daf6b4ab3cbb6191b775ee0d300745fa270439417c21dec034e27658b9e4')
const file = data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength)
const raw = (await parquetReadObjects({file, columns:
    ['id','dataset','scene_id','question_type','question','options','ground_truth']}))
    .filter(r => r.question_type === 'route_planning')
assert.equal(raw.length, 311)
assert.equal(new Set(raw.map(r => r.id)).size, raw.length)

const back = s => [...s].filter(v => v === 'B').length
function routes(n) {
  if (!n) return ['']
  return routes(n - 1).flatMap(prefix => ['L', 'R', 'B'].map(t => prefix + t))
}
function parse(r) {
  const stem = r.question.split('1. ')
  assert.equal(stem.length, 2)
  const turnFirst = /^\[please fill in\]/i.test(stem[1])
  if (!turnFirst) assert(/^Go (forward|into|straight|through)\b/i.test(stem[1]))
  const n = (stem[1].match(/\[please fill in\]/gi) ?? []).length
  assert(n >= 1 && n <= 4)
  const steps = stem[1].split(/\d+\. /)
  steps.forEach((step,i) => {
    if ((i % 2 === 0) === turnFirst) assert(/^\[please fill in\]/i.test(step))
    else assert(/^Go (forward|into|straight|through)\b/i.test(step))
  })
  const opts = r.options.map((s,i) => {
    assert(s.startsWith('ABCD'[i]+'. '))
    const seq = s.slice(3).split(/,\s*/).map(t => {
      const m = /^Turn (Left|Right|Back)$/.exec(t)
      assert(m)
      return m[1][0]
    })
    assert.equal(seq.length,n)
    return seq.join('')
  })
  assert.equal(new Set(opts).size,opts.length)
  assert([3,4].includes(opts.length))
  const gold = 'ABCD'.indexOf(r.ground_truth)
  assert(gold >= 0 && gold < opts.length)
  return {opts, gold, n, turnFirst, scene: r.dataset+'|'+r.scene_id}
}
// Expected probability of guessing the correct letter, in twelfths.
// Reject a turn back only after motion. Fall back to the whole list if empty.
function score({turnFirst, gold}, opts) {
  const keep = opts.map(s => back(s.slice(+turnFirst)) === 0)
  const count = keep.filter(Boolean).length
  return count === 0 ? 12/opts.length : (keep[gold] ? 12/count : 0)
}
assert.equal(score({turnFirst:true,gold:0}, ['BL','BR','LB','RB']),6)
assert.equal(score({turnFirst:true,gold:0}, ['LB','RB','BB']),4)
assert.equal(score({turnFirst:true,gold:0}, ['LB','BL','BR','RB']),0)
assert.equal(score({turnFirst:false,gold:0}, ['LL','LR','RL','RR']),3)

// Retain all original options with the same key as the correct route.
// Fill the other slots from distinct new sequences. Permutations of fillers
// have equal scores since the rule is symmetric with respect to distractors.
function balance(q, kind) {
  const {opts, n, gold, turnFirst} = q
  const key = s => kind === 'total' ? back(s) : back(s.slice(+turnFirst))
  const accepted = s => key(s) === key(opts[gold])
  const all = routes(n).filter(accepted)
  if (all.length < opts.length) return null
  const positions = opts.flatMap((s,i) => accepted(s) ? [] : [i])
  const pool = all.filter(s => !opts.includes(s))
  const current = opts.slice()
  let total=0, cases=0, low=12, high=0
  function visit(depth, start) {
    if (depth === positions.length) {
      assert.equal(current[gold],opts[gold])
      assert.equal(new Set(current).size,opts.length)
      assert(current.every(accepted))
      const hit = score(q,current)
      total+=hit; cases++; low=Math.min(low,hit); high=Math.max(high,hit)
      return
    }
    for (let j=start;j<=pool.length-(positions.length-depth);j++) {
      current[positions[depth]]=pool[j]
      visit(depth+1,j+1)
    }
  }
  visit(0,0)
  assert(cases>0)
  return {low,high,mean:total/cases,changed:positions.length,cases}
}
const qs = raw.map(parse)
for (const q of qs) {
  q.chance = 12/q.opts.length
  q.base = score(q,q.opts)
  q.total = balance(q,'total')
  q.after = balance(q,'after')
  if (q.after) assert(q.after.low===q.chance && q.after.high===q.chance)
}
const sum = (rows,fn) => rows.reduce((s,r) => s+fn(r),0)
const pct = v => +(100*v/12).toFixed(6)
const mean = (rows,fn) => pct(sum(rows,fn)/rows.length)
const scenes = Map.groupBy(qs,q=>q.scene)
function summarize(rows, key) {
  const valid = rows.filter(q=>q[key])
  const get = (q,k) => q[key] ? q[key][k] : q.base
  const chance = mean(rows,q=>q.chance)
  const balanced = mean(rows,q=>get(q,'mean'))
  return {
    questions:rows.length, feasible:valid.length,
    edited:valid.filter(q=>q[key].changed>0).length,
    changed_distractors:sum(valid,q=>q[key].changed),
    variants_enumerated:sum(valid,q=>q[key].cases),
    chance_pct:chance, original_filter_pct:mean(rows,q=>q.base),
    balanced_filter_pct:balanced,
    gap_pp:+(balanced-chance).toFixed(6),
    min_pct:mean(rows,q=>get(q,'low')),max_pct:mean(rows,q=>get(q,'high')),
    better_equal_worse:[1,0,-1].map(z=>rows.filter(q=>Math.sign(get(q,'mean')-q.chance)===z).length)
  }
}
const common=qs.filter(q=>q.total && q.after)
const out = {case:'PIR-2026-000132',input_sha256:sha,turn_first:qs.filter(q=>q.turnFirst).length,
  scene_count:scenes.size,questions:qs.length,choice_counts:[3,4].map(k=>qs.filter(q=>q.opts.length===k).length),
  excluded_options:sum(qs,q=>q.opts.filter(s=>back(s.slice(+q.turnFirst))).length),
  excluded_correct:qs.filter(q=>back(q.opts[q.gold].slice(+q.turnFirst))).length,
  original_scores_twelfths:sum(qs,q=>q.base), chance_twelfths:sum(qs,q=>q.chance)}
for (const k of ['total','after']) {
  const sceneMean = fn => pct(sum([...scenes.values()],g=>sum(g,fn)/g.length)/scenes.size)
  const v = qs.filter(q=>q[k])
  out[k]={eligible_only:summarize(v,k),common_only:summarize(common,k),
          all_leave_infeasible_unchanged:summarize(qs,k),
          infeasible_by_turns:[1,2,3,4].map(n=>qs.filter(q=>!q[k] && q.n===n).length),
          infeasible_unchanged:summarize(qs.filter(q=>!q[k]),k),
          all_by_scene_pct:{chance:sceneMean(q=>q.chance),original:sceneMean(q=>q.base),
            balanced:sceneMean(q=>q[k]?.mean ?? q.base)}}
}
console.log(JSON.stringify(out,null,2))
