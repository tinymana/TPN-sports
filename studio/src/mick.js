// Mick Calder: joints, his corrected eyelids, and arms that reach for real places.
import * as THREE from 'three'
import { loader, cloth, V } from './stage.js'
const Q = () => new THREE.Quaternion(), clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
const CLOTH = { Honey_fleece: { scale: 115, bump: .85, mottle: .42, fuzz: .05 }, Warm_fleece: { scale: 120, bump: .8, mottle: .38, fuzz: .05 }, Worsted: { scale: 125, bump: .6, mottle: .34, fuzz: .07 }, Satin: { scale: 150, bump: .3, mottle: .2, fuzz: .05 }, Silk: { scale: 150, bump: .35, mottle: .2, fuzz: .04 }, Charcoal: { scale: 110, bump: .9, mottle: .5, fuzz: .12 }, Pewter: { scale: 110, bump: .9, mottle: .45, fuzz: .10 }, Silver: { scale: 110, bump: .9, mottle: .4, fuzz: .08 }, Tongue: { scale: 120, bump: .5, mottle: .3, fuzz: .05 } }
const RX = .209, RY = .214, RZ = .173, KEYS = 10
export async function loadMick(base) {
  const g = await loader().loadAsync(base + 'assets/mick.glb'), J = {}, lids = {}, root = g.scene; root.traverse(o => { const m = /^J_(\w+)$/.exec(o.name.trim()); if (m) J[m[1]] = o })
  root.traverse(o => { if (!o.isMesh) return; const nm = o.name.includes('~') ? o.name : o.parent.name, [kind, mat] = nm.split('~'), src = o.material, m = new THREE.MeshStandardMaterial({ color: src.color, roughness: src.roughness ?? .7, metalness: src.metalness ?? 0, side: kind === 'nap' || kind === 'whisker' || mat === 'Inside' ? 2 : 0 }); if (kind === 'lid') lids[nm.slice(-1)] = o
    if (mat === 'Catchlight') { o.material = new THREE.MeshBasicMaterial({ color: new THREE.Color(1.6, 1.6, 1.6) }); return }
    if (mat === 'Porcelain') m.roughness = .34; if (mat === 'Inside') { o.material = new THREE.MeshBasicMaterial({ color: new THREE.Color(.010, .0016, .004), side: 2 }); o.frustumCulled = false; return } if (mat === 'Pupil') { m.roughness = .14; m.metalness = 0 }
    if (CLOTH[mat]) { m.roughness = 1; m.envMapIntensity = .45; cloth(m, o, CLOTH[mat]) } o.material = m; o.castShadow = kind === 'body'; o.receiveShadow = true; o.frustumCulled = false })
  root.updateMatrixWorld(true)
  const pos = o => o.getWorldPosition(V()), keep = n => ({ o: J[n], p: J[n].position.clone(), q: J[n].quaternion.clone() }), B = keep('Body'), H = keep('Head'), Jw = keep('Jaw'), arm = {}, S = {}, sp0 = pos(J.Body)
  for (const s of ['L', 'R']) { S[s] = { lid: keep('Lid_' + s), pup: keep('Pupil_' + s), ball: keep('Ball_' + s), brow: keep('Brow_' + s) }; const A = J['Shoulder_' + s], E = J['Elbow_' + s], W = J['Wrist_' + s]; arm[s] = { S: A, E, W, s0: pos(A), e0: pos(E), w0: pos(W), l1: pos(A).distanceTo(pos(E)), l2: pos(E).distanceTo(pos(W)) } }
  const bq = Q(), T = V(), Sh = V(), d = V(), n = V(), E0 = V(), u = V(), v = V(), q1 = Q(), q2 = Q(), q3 = Q(), t1 = Q(), eu = new THREE.Euler(), N = V(0, 0, 1), pc = V(0, 0, RZ), rot = (k, x, y, z) => k.o.quaternion.copy(k.q).multiply(t1.setFromEuler(eu.set(x, y, z, 'YXZ')))
  function reach(s, h) { // hands stay on the table while the body leans; with weight they go to a real point
    const a = arm[s], sg = s === 'L' ? -1 : 1, w = h.w || 0; T.copy(a.w0); if (h.t) T.lerp(h.t, w); Sh.copy(a.s0).sub(sp0).applyQuaternion(bq).add(sp0); Sh.y += J.Body.position.y - B.p.y
    d.subVectors(T, Sh); let L = d.length(); const mx = (a.l1 + a.l2) * .985; if (L > mx) { T.copy(Sh).addScaledVector(d, mx / L); L = mx } d.normalize(); const c = clamp((a.l1 * a.l1 + L * L - a.l2 * a.l2) / (2 * a.l1 * L), -1, 1), sn = Math.sqrt(1 - c * c)
    n.subVectors(a.e0, a.s0).applyQuaternion(bq); n.x += sg * (h.out || 0) * w; n.addScaledVector(d, -n.dot(d)).normalize(); E0.copy(Sh).addScaledVector(d, a.l1 * c).addScaledVector(n, a.l1 * sn)
    q1.setFromUnitVectors(u.subVectors(a.e0, a.s0).normalize(), v.subVectors(E0, Sh).normalize()); q2.setFromUnitVectors(u.subVectors(a.w0, a.e0).normalize(), v.subVectors(T, E0).normalize()); q3.identity(); if (h.q) q3.slerp(h.q, w)
    a.S.quaternion.copy(t1.copy(bq).invert().multiply(q1)); a.E.quaternion.copy(t1.copy(q1).invert().multiply(q2)); a.W.quaternion.copy(t1.copy(q2).invert().multiply(q3)) }
  function pose(p, t = 0) {
    bq.setFromEuler(eu.set(p.lean, p.twist, p.sway, 'YXZ')); B.o.quaternion.copy(bq); B.o.position.copy(B.p); B.o.position.y += p.breathe || 0
    rot(H, p.nod, p.yaw, p.roll); H.o.position.copy(H.p); H.o.position.y += p.bob || 0; H.o.position.z += p.crane || 0; rot(Jw, .63 * p.jaw, 0, 0); Jw.o.position.copy(Jw.p); Jw.o.position.z += .135 * p.jaw        // the same travel as the Talk control in Blender
    for (const s of ['L', 'R']) { const k = S[s], gx = clamp(p.gx, -1, 1) * .108, gy = clamp(p.gy, -1, 1) * .105, dz = RZ * Math.sqrt(Math.max(.1, 1 - (gx / RX) ** 2 - (gy / RY) ** 2)), sg = s === 'L' ? 1 : -1; u.set(gx / RX ** 2, gy / RY ** 2, dz / RZ ** 2).normalize(); q1.setFromUnitVectors(N, u); k.pup.o.quaternion.copy(k.pup.q).multiply(q1); v.copy(pc).applyQuaternion(q1); u.set(gx, gy, dz).sub(v).applyQuaternion(k.pup.q); k.pup.o.position.copy(k.pup.p).add(u)
      // the V2 eyelids: ten blink shapes, each one up as the next goes down, exactly as the Blender file's drivers do it. Below zero opens them a little wider than rest
      const bk = clamp(Math.max(p.lid, 0) + (1 - clamp(p.lid)) * (p.squint * .30 - p.wide * .12 + (s === 'L' ? p.lidL || 0 : p.lidR || 0)), -.14, 1), I = lids[s].morphTargetInfluences; for (let i = 1; i <= KEYS; i++) I[i - 1] = Math.max(0, 1 - Math.abs(10 * bk - i)); if (bk < 0) I[0] = bk * 4; k.pup.o.visible = bk < .93
      const bw = s === 'L' ? p.browL : p.browR; k.brow.o.position.copy(k.brow.p); k.brow.o.position.y += bw * .05 - Math.max(0, bk) * .03; k.brow.o.position.z += Math.max(0, bw) * .012; rot(k.brow, 0, 0, sg * p.tilt * .30) }
    root.updateMatrixWorld(true); for (const s of ['L', 'R']) reach(s, p.hands[s]) ; root.updateMatrixWorld(true) }
  return { root, J, arm, pose }
}
