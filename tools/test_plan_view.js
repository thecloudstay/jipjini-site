// 고객 화면 평면(assets/plan_view.js)의 글 겹침 0 시험 (2026-12-28): 견본 평면 9채와 예시 1채를 휴대폰 폭에서 실제로 그려, 글끼리·글과 문·창이 겹치거나 그림 밖으로 나가는지 본다
//   node tools/test_plan_view.js [표시.json …]      SHOT=폴더 를 주면 그림을 남긴다
'use strict';
const fs = require('fs'), path = require('path'), assert = require('assert'), { chromium } = require('playwright'), V = require('../assets/plan_view.js'), D = path.join(__dirname, 'render', 'plans');
// 변환 자료(밀리미터, 위가 +) → 콘솔 도면 표시(화소)
function shapes(P) { const s = [{ t: 'scale', x1: 0, y1: 0, x2: 1000, y2: 0, mm: 10000 }]; P.방.forEach(r => s.push({ t: 'room', name: r.이름, pts: r.다각형[0].map(p => [p[0] / 10, -p[1] / 10]) })); P.개구부.forEach(o => { const b = o.자리.map(v => v / 10), t = o.종류 === '창' ? 'win' : 'door'; s.push(Math.abs(o.안쪽[1]) > 0 ? { t, x1: b[0], x2: b[2], y1: -(b[1] + b[3]) / 2, y2: -(b[1] + b[3]) / 2 } : { t, y1: -b[1], y2: -b[3], x1: (b[0] + b[2]) / 2, x2: (b[0] + b[2]) / 2 }); }); return s; }
const A = { 예시: shapes(JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'demo', 'plan-sample.json')))) }; fs.readdirSync(D).forEach(f => { A[f.replace('.json', '')] = shapes(JSON.parse(fs.readFileSync(path.join(D, f)))); });
// 벽 두께가 없는(방끼리 변을 같이 쓰는) 도면, 척도가 없는 도면, 긴 이름과 아주 작은 방
A.벽없음 = [{ t: 'scale', x1: 0, y1: 0, x2: 100, y2: 0, mm: 1000 }, ...[['거실', 0, 0, 400, 500], ['안방', 400, 0, 750, 330], ['아주 긴 이름의 드레스룸', 400, 330, 520, 500], ['욕실', 520, 330, 750, 500]].map(r => ({ t: 'room', name: r[0], pts: [[r[1], r[2]], [r[3], r[2]], [r[3], r[4]], [r[1], r[4]]] })), { t: 'door', x1: 400, y1: 100, x2: 400, y2: 190 }];
A.척도없음 = A.벽없음.slice(1); process.argv.slice(2).forEach(f => { A[path.basename(f, '.json')] = JSON.parse(fs.readFileSync(f)); });
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 700, height: 900 }, deviceScaleFactor: 2 }); let bad = 0;
  for (const k in A) for (const dims of [false, true]) {
    const r = V.svg(A[k], { dims }); assert.ok(r.svg && r.svg.startsWith('<svg'), k); await p.setContent('<body style="margin:0"><div style="width:' + (dims ? 640 : 316) + 'px">' + r.svg + '</div>');
    const n = await p.evaluate(() => { const S = document.querySelector('svg').getBoundingClientRect(), out = [], T = [...document.querySelectorAll('text')].map(e => { const q = e.getBoundingClientRect(), v = e.hasAttribute('transform'), c = v ? q.width * .14 : 0, d = v ? 0 : q.height * .14; return [e.textContent, { l: q.left + c, r: q.right - c, t: q.top + d, b: q.bottom - d }, parseFloat(getComputedStyle(e).fontSize) * S.width / document.querySelector('svg').viewBox.baseVal.width]; });
      T.forEach(([a, r, z], i) => { if (r.l < S.left || r.r > S.right || r.t < S.top || r.b > S.bottom) out.push('잘림 ' + a); if (z < 8.4) out.push('글이 작음 ' + a + ' ' + z.toFixed(1)); T.slice(i + 1).forEach(([c, q]) => { if (Math.min(r.r, q.r) - Math.max(r.l, q.l) > .5 && Math.min(r.b, q.b) - Math.max(r.t, q.t) > .5) out.push('겹침 ' + a + ' · ' + c); }); }); return out; });
    const want = A[k].filter(q => q.t === 'room' && !/^(피트|설비|덕트)/.test(q.name)).length; if (!dims && (r.못넣음 || r.방수 !== want)) n.push('방 이름 빠짐 ' + r.방수 + '/' + want);
    if (n.length) { bad++; console.log('고장', k, dims ? '치수' : '기본', n.slice(0, 6)); } else console.log('좋음', k, dims ? '치수(뺀 숫자 ' + r.못넣음 + ')' : '방 ' + r.방수); if (process.env.SHOT) await (await p.$('svg')).screenshot({ path: path.join(process.env.SHOT, '평면_' + k + (dims ? '_치수' : '') + '.png') });
  }
  await b.close(); if (bad) process.exit(1); console.log('평면 글 겹침 0');
})().catch(e => { console.error(e); process.exit(1); });
