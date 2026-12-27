// 문·창이 붙는 공간 시험 — node tools/test_qty_doors.js  (2026-12-27: 문은 세 곳 이상 벽에서 빠지고, 방과 발코니 사이 창은 한쪽 벽에서만 빠지던 것)
//   ① 손으로 그린 작은 평면으로 규칙 하나씩  ② 공개 평형 전부에서 어긋남이 없는지
const fs = require('fs'), path = require('path'), assert = require('assert'), R = path.join(__dirname, '..'), Q = require(R + '/assets/qty_calc.js'), P = R + '/data/plans/';
const box = (name, kind, x1, y1, x2, y2) => ({ name, kind, pts: [[x1, y1], [x2, y1], [x2, y2], [x1, y2]] });
// 1화소 = 10mm, 벽 두께 200mm(20화소)
const ROOMS = [box('방1', '방', 0, 0, 300, 300), box('욕실1', '욕실', 320, 0, 500, 300), box('거실', '거실', 0, 320, 500, 700), box('현관', '현관', 520, 320, 700, 700)];
const at = (d, extra) => { const r = Q.calc({ mmpp: 10, rooms: ROOMS, 문: [d], ...extra }, 2300); return r.방.filter((x) => x.doors.length).map((x) => x.name).sort().join('·'); };
const T = [
  ['벽 가운데 문은 두 곳', { x1: 100, y1: 310, x2: 190, y2: 310 }, '거실·방1'],
  ['한쪽 방 면에 그려진 문도 두 곳', { x1: 100, y1: 296, x2: 190, y2: 296 }, '거실·방1'],
  ['모서리 옆 문이 옆방에 붙지 않는다', { x1: 205, y1: 304, x2: 295, y2: 304 }, '거실·방1'],
  ['세로 문', { x1: 510, y1: 400, x2: 510, y2: 490 }, '거실·현관'],
  ['바깥으로 난 문은 한 곳', { x1: 706, y1: 400, x2: 706, y2: 500 }, '현관'],
  ['현관문은 마주 본 둘 가운데 현관 한 곳', { x1: 510, y1: 400, x2: 510, y2: 490, 현관: 1 }, '현관'],
  ['방 한가운데 문은 어디에도 안 붙는다', { x1: 200, y1: 510, x2: 290, y2: 510 }, ''],
];
for (const [n, d, want] of T) assert.strictEqual(at(d), want, n);
// 문짝 쪽으로 적힌 선분: 적힌 자리(욕실·거실 벽)는 막혔고 문짝 변(방1·욕실 벽)이 뚫렸다
const W = [['h', -20, 520, 310, 200], ['v', 0, 200, 310, 200], ['v', 290, 310, 310, 200]];
assert.strictEqual(at({ x1: 322, y1: 298, x2: 410, y2: 298, cx: 322, cy: 210 }, { 그림: { 벽선: W } }), '방1·욕실1', '벽선이 뚫린 변을 고른다');
assert.strictEqual(at({ x1: 322, y1: 298, x2: 410, y2: 298, cx: 322, cy: 210 }), '거실·욕실1', '벽선이 없으면 적힌 선분을 믿는다');
{ // 문 자리를 옮겨 찾았더니 같은 구멍이 창으로도 읽혀 있으면 문으로만 뺀다. 떨어진 창은 그대로
  const R3 = [box('발코니1', '발코니', 0, 0, 300, 300), ...ROOMS.slice(1)], d = { x1: 322, y1: 298, x2: 410, y2: 298, cx: 322, cy: 210 }, f = (w) => Q.calc({ mmpp: 10, rooms: R3, 문: [d], 창: [w], 그림: { 벽선: W } }, 2300).합계.창;
  assert.strictEqual(f({ x1: 300, y1: 205, x2: 320, y2: 295 }), 0, '문과 같은 구멍인 창'); assert.strictEqual(f({ x1: 300, y1: 40, x2: 320, y2: 130 }), 1, '떨어진 창'); }
{ const r = Q.calc({ mmpp: 10, rooms: ROOMS, 문: [T[2][1]] }, 2300), b = r.방[1], a = r.방[0];
  assert.ok(Math.abs(b.wallN - b.wallG) < 1e-9, '문 없는 욕실은 벽이 줄지 않는다'); assert.ok(Math.abs(a.wallG - a.wallN - a.doors[0].w * 2.1) < 1e-9, '방 벽은 문 하나만큼만 준다'); }

// 창: 벽 두께를 덮는 상자로 적힌다
{ const RM = [box('안방', '방', 0, 0, 300, 300), box('발코니1', '발코니', 0, 320, 300, 420), box('방2', '방', 320, 0, 600, 300)];
  const win = (w) => { const r = Q.calc({ mmpp: 10, rooms: RM, 창: [w] }, 2300); return [r.방.filter((x) => x.wins.length).map((x) => x.name).sort().join('·'), r]; };
  const [a, r] = win({ x1: 60, y1: 300, x2: 240, y2: 320 }); assert.strictEqual(a, '발코니1·안방', '방과 발코니 사이 창은 두 벽에서 빠진다');
  const o = r.방[0].wins[0]; assert.strictEqual(o, r.방[1].wins[0], '두 벽에서 같은 창'); assert.ok(Math.abs(r.방[0].wallG - r.방[0].wallN - o.w * o.h) < 1e-9 && Math.abs(r.방[1].wallG - r.방[1].wallN - o.w * o.h) < 1e-9);
  assert.strictEqual(r.합계.창, 1, '창 수는 그대로 하나'); assert.strictEqual(r.공정.find((g) => g.k === '창호').줄.find((l) => l.n === '창 넓이').q, Math.round(o.w * o.h * 10) / 10, '창 넓이는 두 번 세지 않는다');
  assert.strictEqual(win({ x1: 400, y1: -20, x2: 520, y2: 0 })[0], '방2', '바깥 창은 한 곳'); assert.strictEqual(win({ x1: -20, y1: 60, x2: 0, y2: 200 })[0], '안방', '세로 바깥 창도 한 곳'); }

// 창 높이: 어느 쪽이 가까운가가 아니라 창의 종류로 정한다(값은 Q.WIN_H 한 곳)
{ const K = Q.WIN_H, h = (a, b, wide, w) => { const RM = [box(a[0], a[1], 0, 0, 500, 300)]; if (b) RM.push(box(b[0], b[1], 0, 320, 500, 420)); const x = Math.round(wide * 100), one = (dy) => { const r = Q.calc({ mmpp: 10, rooms: RM, 창: [{ x1: 50, y1: 300 + dy, x2: 50 + x, y2: 320 + dy, ...w }] }, 2300), L = r.방.map((q) => q.wins[0]).filter(Boolean); assert.strictEqual(L.length, b ? 2 : 1); assert.ok(L.every((q) => q.h === L[0].h), '두 공간에서 같은 높이'); return L[0].h; }; const v = one(0); assert.strictEqual(one(-6), v); assert.strictEqual(one(6), v, '몇 화소 옮겨도 높이는 같다'); return v; };
  const B = ['발코니1', '발코니'], L = ['거실', '거실'], R = ['방2', '방'], T = ['욕실1', '욕실'], U = ['다용도실', '발코니'], C = ['주방', '주방'];
  for (const [a, b, wide, want, w] of [[L, B, 1.0, K.분합창], [L, null, 2.4, K.분합창], [L, null, 1.1, K.허리창], [L, null, 1.2, K.분합창], [R, B, 1.8, K.허리창], [R, B, 1.95, 1.65], [R, B, 2.1, K.분합창], [R, B, 2.6, K.분합창], [C, B, 1.2, K.허리창], [R, null, 2.4, K.허리창], [C, null, 2.4, K.허리창], [T, null, 1.0, K.작은창], [T, null, 1.1, K.허리창], [U, null, 0.8, K.작은창], [B, null, 3.0, K.발코니바깥], [R, B, 2.4, 1.5, { h_mm: 1500 }], [L, null, 2.4, 1.8, { h_mm: 1800 }]]) assert.ok(Math.abs(h(a, b, wide, w) - want) < 1e-9, a[0] + (b ? '·' + b[0] : '·바깥') + ' 폭 ' + wide);
  assert.ok(h(R, B, 1.92) - h(R, B, 1.90) < 0.07, '폭이 조금 흔들려도 높이가 튀지 않는다'); }

// 사람이 원본 도면과 견줘 답을 적은 견본(열 집). 자료가 바뀌어 같은 문·창을 못 찾으면 건너뛰고 그 수를 적는다
//   틀림·애매로 적은 것은 지금 답을 「지금」에 둔다. 맞는 답(답)으로 바뀌면 좋아진 것이고, 둘 다 아닌 답으로 바뀌면 실패다
{ const A = JSON.parse(fs.readFileSync(path.join(__dirname, 'test_qty_answers.json'), 'utf8')), c = { 맞음: 0, 아직틀림: 0, 좋아짐: 0, 애매: 0, 건너뜀: 0 };
  for (const g of A) { const f = P + g.단지 + '.json', t = fs.existsSync(f) && JSON.parse(fs.readFileSync(f, 'utf8')).평형.find((x) => x.이름 === g.주택형), same = t && t.plan.rooms.map((x) => x.name).join() === g.공간;
    for (const q of g.목록) { const list = same ? t.plan[q.종류] || [] : [], w = list.find((d) => ['x1', 'y1', 'x2', 'y2'].every((k, i) => d[k] === q.자리[i])); if (!w) { c.건너뜀++; continue; }
      const r = Q.calc({ ...t.plan, [q.종류]: [w] }, 2300).방, now = r.filter((x) => (q.종류 === '문' ? x.doors : x.wins).length).map((x) => x.name).sort().join('·'), who = g.단지 + ' ' + g.주택형 + ' ' + q.종류 + ' ' + q.자리;
      if (q.판정 === '맞음') { assert.strictEqual(now, q.답, who); c.맞음++; } else if (q.판정 === '애매') { assert.strictEqual(now, q.지금, who); c.애매++; } else if (now === q.답) c.좋아짐++; else { assert.strictEqual(now, q.지금, who); c.아직틀림++; } } }
  console.log('원본과 견준 답', JSON.stringify(c)); }

// 고치기 전 규칙(문 가운데점에서 450mm 안의 모든 공간)과 견줘, 벽 넓이 차이가 문 넓이로 다 설명되는지
const sd = (x, y, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / L)) : 0; return Math.hypot(x - a[0] - dx * t, y - a[1] - dy * t); };
let wins = 0, n = 0, doors = 0, over = 0, many = 0, lost = 0;
for (const f of fs.readdirSync(P).filter((x) => /^A.*\.json$/.test(x))) for (const t of JSON.parse(fs.readFileSync(P + f, 'utf8')).평형) {
  const p = t.plan, r = Q.calc(p, 2300), who = f + ' ' + t.이름, cnt = new Map(), H = 2.3; n++; doors += r.합계.문;
  r.방.forEach((x) => { assert.strictEqual(new Set(x.doors).size, x.doors.length, who + ' 한 공간에 같은 문이 두 번'); x.doors.forEach((o) => cnt.set(o, (cnt.get(o) || 0) + 1)); });
  let s = 0; for (const v of cnt.values()) { s += v; if (v > 2) many++; } if (s > r.합계.문 * 2) over++; lost += r.합계.문 - cnt.size;
  { const c = new Map(); r.방.forEach((x) => { assert.strictEqual(new Set(x.wins).size, x.wins.length, who + ' 한 공간에 같은 창이 두 번'); x.wins.forEach((o) => c.set(o, (c.get(o) || 0) + 1)); }); wins += r.합계.창; for (const v of c.values()) assert.ok(v <= 2, who + ' 창이 세 곳 이상'); }
  const near = Math.max(14, p.mmpp ? 450 / p.mmpp : 14), list = p.문 || [], ds = n % 40 !== 1 ? null : list.map((d) => Q.calc({ ...p, 문: [d] }, 2300).방.map((x) => x.doorA));
  if (n % 40 === 1) r.방.forEach((x, i) => { let now = 0, old = 0; list.forEach((d, k) => { now += ds[k][i]; const mx = (d.x1 + d.x2) / 2, my = (d.y1 + d.y2) / 2, w = Math.max(...ds[k]) / 2.1; let m = 1e12; x.pts.forEach((a, j) => { m = Math.min(m, sd(mx, my, a, x.pts[(j + 1) % x.pts.length])); }); if (m <= near && w > 0) old += w * 2.1; });
    const wOld = Math.max(0, x.wallG - x.winA - old), wNew = Math.max(0, x.wallG - x.winA - now); assert.ok(Math.abs(x.wallN - wNew) < 1e-6, who + ' ' + x.name + ' 벽 = 둘레×높이 − 창 − 문'); if (wOld > 0 && wNew > 0) assert.ok(Math.abs((x.wallN - wOld) - (old - now)) < 1e-6, who + ' ' + x.name + ' 앞뒤 차이가 문 넓이와 다르다'); });
}
assert.strictEqual(many, 0, '세 곳 이상에 붙은 문'); assert.strictEqual(over, 0, '공간별 문 합 > 문 수 × 2');
if (n > 1000) assert.ok(lost / doors < 0.01, '벽을 못 찾은 문이 1%를 넘는다: ' + lost + '/' + doors);
console.log('통과 — 평형', n, '· 문', doors, '· 창', wins, '· 세 곳 이상 0 · 벽을 못 찾은 문', lost);
