// 단지·평형마다 집 전체 공사비를 견적서와 같은 셈(assets/std_quote.js)으로 구해 둔다 (2027-01-01 대표 「화면은 견적과 같거나 조금 크게, 작으면 문제」)
//   node tools/std_apt.js [전체 표를 적을 길]
//   data/std/NN.json        첫 화면용. NN = 단지 번호 끝 두 자리. { 단지번호: [[평형 이름, 올수리, 낮게, 높게, 공급 평, [공종별 천 원 — 아래 CATS 순서]], …] } 순서는 data/plans 의 평형 순서
//   data/std-trades.json    공종별 공급 평당 가운데값 — 도면이 없는 계산(경매 수리비 등)이 쓴다. tools/repair_prices.py 가 읽는다
//   [전체 표]               apt_pages.py 용. 공종별 금액까지
//   낮게 = 합지·장판 2.2T, 높게 = LX 디아망·타일 모양 강마루·욕실 타일 모두 뜯어내기·인덕션
const fs = require('fs'), path = require('path'), vm = require('vm'), ROOT = path.join(__dirname, '..'), rd = f => JSON.parse(fs.readFileSync(path.join(ROOT, f), 'utf8'));
const Std = require('../assets/std_quote.js'), box = { window: {}, document: { currentScript: null }, console }; box.window.window = box.window; vm.createContext(box); vm.runInContext(fs.readFileSync(path.join(ROOT, 'assets/qty_calc.js'), 'utf8'), box); const Qty = box.window.JJQty;
const r1 = v => Math.round(v * 10) / 10, CATS = ['철거·준비', '설비', '전기·조명', '목공', '욕실·타일', '도장', '도배', '바닥', '주방', '문·현관'];
function cat(x) { const n = x.품목, g = x.공종; if (/현관문|신발장|방문·욕실문|기술자 — 문/.test(n)) return '문·현관'; if (/걸레받이|기존 바닥 철거|난방 배관/.test(n) && !/일반 철거/.test(n)) return '바닥'; if (/벽지 제거/.test(n)) return '도배'; if (/주방|인덕션|싱크|쿡탑/.test(n) && !/일반 철거/.test(n)) return '주방'; if (/욕실/.test(n + g) || g === '타일') return '욕실·타일'; return { '철거·폐기': '철거·준비', 사전준비: '철거·준비', 마감: '철거·준비', '전기·조명': '전기·조명', 목공: '목공', 도장: '도장', 도배: '도배', 바닥: '바닥', 가구: '주방', 설비: '설비' }[g] || '철거·준비'; }
// 화면(assets/cad_easy.js amounts)과 같은 물량. 척도를 모르는 도면은 전용면적으로 넉넉히 어림한다
function amounts(t) {
  let q = null; try { q = Qty.calc(t.plan, 2300); } catch (e) {} const e = Number(t.전용) || 0;
  if (q && q.합계 && q.합계.척도) { const L = (k, re) => ((q.공정.find(x => x.k === k) || { 줄: [] }).줄.find(x => re.test(x.n)) || { q: 0 }).q, bal = L('타일', /^발코니/); const A = { 전용: e, 바닥: L('바닥', /^바닥재/), 현관: L('타일', /^현관 바닥/), 도배: L('도배', /넓이 합계/), 롤: L('도배', /롤/), 걸레받이: L('바닥', /^걸레받이/), 욕실: q.합계.욕실, 욕실바닥: L('타일', /욕실 바닥/), 욕실벽: L('타일', /욕실 벽/), 방문: Math.min(q.합계.문 || 99, L('가구', /^붙박이장/) + q.합계.욕실), 발코니: bal, 발코니벽: Math.max(0, r1(L('도장', /^발코니/) - bal)) }; A.도배바닥 = r1(A.바닥 + A.현관); if (A.바닥 > 5) return [A, 1]; }
  if (!e) return [null, 0]; const b = ((t.plan || {}).sum || {}).욕실 || (e >= 60 ? 2 : 1), rm = ((t.plan || {}).sum || {}).방 || Math.min(4, Math.round(e / 25));
  return [{ 전용: e, 바닥: r1(e * .78), 현관: 2, 도배바닥: r1(e * .78 + 2), 도배: r1(e * 2.9), 롤: Math.ceil(e * .21), 걸레받이: r1(e), 욕실: b, 욕실바닥: b * 2.8, 욕실벽: b * 16, 방문: rm + b, 발코니: 6, 발코니벽: 24 }, 2];
}
// 도면에서 욕실이나 문을 못 찾은 집은 전용면적으로 채운다 — 빠뜨리면 견적보다 작게 보인다
function fill(A, t) { const e = A.전용 || A.바닥 * 1.25, rm = ((t.plan || {}).sum || {}).방 || Math.max(1, Math.min(4, Math.round(e / 25))); if (!A.욕실) { A.욕실 = e >= 60 ? 2 : 1; A.욕실바닥 = A.욕실 * 2.8; A.욕실벽 = A.욕실 * 16; A.방문 = (A.방문 || rm) + A.욕실; } else if (!A.방문) A.방문 = rm + A.욕실; if (e > 100 && A.욕실 === 1) { A.욕실 = 2; A.욕실바닥 += 2.8; A.욕실벽 += 16; A.방문 += 1; A.욕실채움 = 1; } return A; }   // 전용 100㎡가 넘으면 욕실이 대개 2곳 — 도면에서 1곳만 찾은 36평형
const LOW = { paper: 'hapji', floor: 'jang22' }, HIGH = { paper: 'diamant', floor: 'tilemaru', tear: true, induc: true };
function type(t) { const [A, how] = amounts(t); if (!A) return null; fill(A, t); const z = Std.quote(A, ['whole'], {}), c = {}; z.줄.forEach(x => { const k = cat(x); c[k] = (c[k] || 0) + x.금액; }); return { 총: z.공사비, 낮게: Std.quote(A, ['whole'], LOW).공사비, 높게: Std.quote(A, ['whole'], HIGH).공사비, 공종: CATS.map(k => c[k] || 0), 어림: how === 2 ? 1 : 0, 욕실채움: A.욕실채움 || 0 }; }
function supply(t) { const n = parseFloat((String(t.이름).match(/^[0-9.]+/) || [0])[0]) || 0, e = Number(t.전용) || 0; return ((n && e && n > e && n < e * 1.7) ? n : e ? e * 1.32 : n) / 3.3058; }
if (require.main === module) {
  const op = rd('data/plans/open.json'), all = {}, part = {}, per = CATS.map(() => []), lo = [], hi = []; let n = 0, guess = 0, none = 0;
  op.목록.forEach(row => { const f = path.join(ROOT, 'data/plans', row[0] + '.json'); if (!fs.existsSync(f)) return; const d = JSON.parse(fs.readFileSync(f, 'utf8')), T = (d.평형 || []).map(t => { const r = type(t); if (!r) { none++; return null; } n++; guess += r.어림; const py = supply(t); if (!r.어림 && py > 8) { r.공종.forEach((v, k) => per[k].push(v / py)); lo.push(r.낮게 / r.총); hi.push(r.높게 / r.총); } return Object.assign({ 이름: String(t.이름) }, r); }); all[row[0]] = T; const nn = row[0].slice(-2); (part[nn] = part[nn] || {})[row[0]] = T.map((r, i) => r && [r.이름, r.총, r.낮게, r.높게, r1(supply(d.평형[i])), r.공종.map(v => Math.round(v / 1000))]); });
  if (n < 20 && !process.env.SOME) { console.error('평형이 너무 적습니다: ' + n); process.exit(1); }
  const med = v => { v.sort((a, b) => a - b); return v[Math.floor(v.length / 2)]; }, L = med(lo), H = med(hi), tr = {}; CATS.forEach((k, i) => { const m = med(per[i]); tr[k] = { p25: Math.round(m * L / 1000) * 1000, p50: Math.round(m / 1000) * 1000, p75: Math.round(m * H / 1000) * 1000, n: per[i].length }; });
  const dir = path.join(ROOT, 'data/std'); fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true }); Object.keys(part).sort().forEach(k => fs.writeFileSync(path.join(dir, k + '.json'), JSON.stringify(part[k])));
  fs.writeFileSync(path.join(ROOT, 'data/std-trades.json'), JSON.stringify({ 판: Std.ver, 평형: n, 공종: tr }, null, 1) + '\n'); if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify({ CATS, 단지: all }));
  console.log('평형 ' + n + ' · 어림 ' + guess + ' · 못 구함 ' + none + ' · ' + CATS.map(k => k + ' ' + tr[k].p50).join(' '));
}
module.exports = { type, amounts, cat, CATS };
