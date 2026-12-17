// The vision mixer. Reads the script and cuts the show. Same segment, same cuts, every time.
//   news breaks: straight to Mick.  a number: the number, full screen.  a foolish remark: a slow push in, and nobody cuts until he's done.
const hash = s => { let h = 2166136261; for (const c of String(s)) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967296 }
/** The producer's ten buttons. FULL is whatever graphic is up, or the world map when none is. */
export const CUTS = { 1: 'main', 2: 'mick', 3: 'over', 4: 'FULL', 5: 'MAP', 6: 'screen', 7: 'news', 8: 'wide', 9: 'FULL', 10: 'opinion' }
/** Which graphic is up at a moment: {name, p, at, mode} or null. */
export const panelAt = (seg, t) => { let r = null; for (const c of seg.cues) { if (c.s > t) break; if (c.do === 'show') { const [n, m] = c.arg.split(' '); r = { name: n, p: seg.panels[n], at: c.s, mode: m || 'wall' } } if (c.do === 'hide') r = null } return r }
const DENSE = { board: 1, table: 1, fixtures: 1, leaders: 1, compare: 1, bracket: 1, chart: 1 }
export function direct(seg) {
  const out = [], L = seg.lines.filter(l => l.who !== 'do'); let rank = -1
  const cut = (s, cam, o = {}) => { s = Math.max(0, +s.toFixed(2)); const p = out.at(-1), pri = o.pri || 0; if (p && s - p.s < (pri > 1 ? .6 : 1.5)) { if (pri >= rank) out.pop(); else return } else if (p && p.cam === cam && !!p.full === !!o.full && pri < 1) return; out.push({ s, cam, ...o }); rank = pri }
  if (seg.kind === 'opening') return [{ s: 0, e: seg.drop, cam: 'wide', full: 'opening' }, { s: seg.drop, e: seg.drop + 3.4, cam: 'wide', full: 'logo' }, { s: seg.drop + 3.4, e: seg.dur, cam: 'push', full: 'ending' }]
  const op = /take|backinmyday|knee|nineteenth/.test(seg.kind), hot = /breaking|correction/.test(seg.kind); if (seg.lead > 1) cut(0, 'wide', { full: 'card' }); cut(Math.max(0, seg.lead - .25), hot || seg.grave ? 'news' : seg.kind === 'welcome' ? 'push' : op ? 'opinion' : 'main', { pri: 1 })
  const E = [...L.map((l, i) => ({ at: l.s, l, i })), ...seg.cues.map(c => ({ at: c.s, c }))].sort((a, b) => a.at - b.at); let prev = '', P = null, seen = 0
  const solo = r => op ? (r < .4 ? 'opinion' : r < .62 ? 'mick' : r < .82 ? 'opinion2' : 'main') : r < .40 ? 'mick' : r < .58 ? 'main' : r < .74 ? 'mick_l' : r < .86 ? 'analysis' : 'mick_r'
  for (const e of E) {
    if (e.c) { const c = e.c, r = hash(seg.id + c.s.toFixed(1))
      if (c.do === 'show') { P = panelAt(seg, c.s + .01); seen = c.s; if (P.mode === 'full') { const n = L.find(l => l.s >= c.s - .05); cut(c.s, 'screen', { full: 'panel', pri: 2 }); const q = n ? Math.min(Math.max(n.e - c.s, 3.2), 6.5) : 3.6; if (!DENSE[P.p.type]) cut(c.s + q, P.p.type === 'number' ? 'analysis' : 'mick', { pri: 1 }) } else cut(c.s, P.p.type === 'map' || P.p.type === 'tactics' ? 'screen' : 'over', { pri: 2 }) }
      else if (c.do === 'hide') { P = null; if (out.at(-1).full === 'panel' || /screen|over/.test(out.at(-1).cam)) cut(c.s + .05, r < .6 ? 'mick' : 'main', { pri: 1 }) }
      else if (c.do === 'beat' && +c.arg >= .9 && !P?.mode?.includes('full')) cut(Math.max(out.at(-1).s + 1.5, c.s + .04), +c.arg >= 1.1 ? 'close' : 'mick', { pri: 1 })
      prev = c.do; continue }
    const l = e.l, r = hash(seg.id + e.i), d = l.e - l.s, at = l.s - .12, last = out.at(-1); if (l.who !== 'mick') continue
    if (hot || seg.grave) { if (!P) cut(at, r < .5 ? 'news' : 'mick', {}); prev = 'line'; continue }
    if (P && l.look !== 'cam' && P.mode !== 'full') { const held = l.s - seen; if (DENSE[P.p.type] && held > 1.2) { cut(at, 'screen', { full: 'panel', pri: last.full === 'panel' ? 0 : 1 }) } else if (P.p.type === 'tactics') cut(at, 'screen', { full: held > 2 ? 'panel' : undefined, pri: 1 }); else if (held > 3.5 && !last.full) cut(at, r < .5 ? 'analysis' : 'over'); prev = 'line'; continue }
    if (last.full === 'panel' && P?.mode === 'full' && at < last.s + 3) { prev = 'line'; continue }
    if (l.mood === 'whisper') cut(at, 'close', { pri: 1 }); else if (l.act === 'mug') cut(at, 'mick_r', { pri: 1 }); else if (P && DENSE[P.p.type]) cut(at, 'analysis', { pri: 1 }); else if (last.full || /screen|over/.test(last.cam)) cut(at, P ? 'analysis' : 'mick', { pri: 1 }); else if (last.cam === 'close' && d < 4 && prev === 'beat' && l.mood !== 'excited') { prev = 'line'; continue } else if (prev !== 'line' || hash(e.i + seg.id) < .42) cut(at, l.mood === 'disbelief' && r < .4 ? 'slow' : solo(r))
    if (d > 6.5 && out.at(-1).s < l.s + d * .5 - 1.5) cut(l.s + d * .55, out.at(-1).cam === 'mick' ? (op ? 'opinion' : 'main') : 'mick'); prev = 'line' }
  return out.map((s, i) => ({ ...s, e: out[i + 1]?.s ?? seg.dur }))
}
export const shotAt = (S, t) => { let a = S[0]; for (const s of S) if (s.s <= t) a = s; return a }
