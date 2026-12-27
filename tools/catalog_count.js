// 공개 평형 전부에 사이트 물량 계산(assets/qty_calc.js)을 돌려 「정말 그 항목이 나오는 평형 수」를 센다 (2026-12-26 데이터 카탈로그)
//   node tools/catalog_count.js                         → 개수(JSON)
//   node tools/catalog_count.js <단지코드> <평형>       → 견본 한 평형의 방별 물량(JSON)
const fs = require('fs'), path = require('path'), R = path.join(__dirname, '..'), Q = require(R + '/assets/qty_calc.js');
const P = R + '/data/plans/', CEIL = 2300, r1 = (v) => Math.round(v * 10) / 10;
const line = (r, k, n) => { const p = r.공정.find((x) => x.k === k), l = p && p.줄.find((x) => x.n === n); return l ? l.q : 0; };
if (process.argv[2]) {
  const t = JSON.parse(fs.readFileSync(P + process.argv[2] + '.json', 'utf8')).평형.find((x) => x.이름 === process.argv[3]), r = Q.calc(t.plan, CEIL);
  const dry = { 거실: 1, 방: 1, 주방: 1, 드레스룸: 1, 복도: 1, 알파룸: 1 };
  console.log(JSON.stringify({
    방: r.방.map((x) => ({ 이름: x.name, 종류: x.kind, 바닥: r1(x.A), 둘레: r1(x.P), 벽_전체: r1(x.wallG), 벽_순: r1(x.wallN), 걸레받이: dry[x.kind] ? r1(Math.max(0, x.P - x.doorW)) : null, 창: x.wins.length, 문: x.doors.length })),
    창: r.합계.창, 문: r.합계.문, 걸레받이: line(r, '바닥', '걸레받이'), 도배벽: line(r, '도배', '벽'), 욕실벽타일: line(r, '타일', '욕실 벽 타일'), 욕실바닥타일: line(r, '타일', '욕실 바닥 타일'), 공정: r.공정.map((p) => p.이름) }));
} else {
  const c = { 평형: 0, 바닥: 0, 벽: 0, 걸레받이: 0, 창: 0, 문: 0, 욕실타일: 0, 공정: 0 };
  for (const f of fs.readdirSync(P).filter((x) => /^A.*\.json$/.test(x))) for (const t of JSON.parse(fs.readFileSync(P + f, 'utf8')).평형 || []) {
    c.평형++; const r = Q.calc(t.plan, CEIL);
    c.바닥 += r.합계.바닥 > 0; c.벽 += line(r, '도배', '벽') > 0; c.걸레받이 += line(r, '바닥', '걸레받이') > 0; c.창 += r.합계.창 > 0; c.문 += r.합계.문 > 0;
    c.욕실타일 += line(r, '타일', '욕실 벽 타일') > 0; c.공정 = Math.max(c.공정, r.공정.length);
  }
  console.log(JSON.stringify(c));
}
