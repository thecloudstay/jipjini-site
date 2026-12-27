// 평형별 표준 물량표 — 공개 평형 전부 또는 한 평형을 CSV 로 낸다. 계산은 사이트와 같은 assets/qty_calc.js (2026-12-26)
//   마지막 칸 「넓이 기준」: 바닥(㎡)은 벽 안쪽을 잰 값이라, 방을 모두 더해도 칸막이벽이 든 전용면적과 같지 않다 (2026-12-27)
//   node tools/takeoff_table.js <낼 파일.csv>                       전체
//   node tools/takeoff_table.js <낼 파일.csv> <단지코드> <평형>      한 평형
const fs = require('fs'), path = require('path'), R = path.join(__dirname, '..'), Q = require(R + '/assets/qty_calc.js'), P = R + '/data/plans/', CEIL = 2300;
const r1 = (v) => Math.round(v * 10) / 10, DRY = { 거실: 1, 방: 1, 주방: 1, 드레스룸: 1, 복도: 1, 알파룸: 1 };
const HEAD = ['단지 번호', '단지', '평형', '전용면적(㎡)', '원본 맞춤 점수', '공간', '종류', '바닥(㎡)', '둘레(m)', '벽 전체(㎡)', '벽 창·문 뺌(㎡)', '걸레받이(m)', '욕실 바닥 타일(㎡)', '욕실 벽 타일(㎡)', '공간에 붙은 창', '공간에 붙은 문', '세대 전체 창', '세대 전체 문', '넓이 기준'];
function rows(code, name, t) {
  const r = Q.calc(t.plan, CEIL);
  return r.방.map((x) => [code, name, t.이름, t.전용, t.점수, x.name, x.kind, r1(x.A), r1(x.P), r1(x.wallG), r1(x.wallN), DRY[x.kind] ? r1(Math.max(0, x.P - x.doorW)) : '', x.kind === '욕실' ? r1(x.A) : '', x.kind === '욕실' ? r1(x.wallN) : '', x.wins.length, x.doors.length, r.합계.창, r.합계.문, '벽 안쪽']);
}
module.exports = { HEAD, rows };
if (require.main === module) {
  const [, , out, code, type] = process.argv, q = (v) => (/[",\n]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : v), L = [HEAD]; let n = 0;
  for (const f of code ? [code + '.json'] : fs.readdirSync(P).filter((x) => /^A.*\.json$/.test(x))) { const d = JSON.parse(fs.readFileSync(P + f, 'utf8')); for (const t of d.평형 || []) if (!type || t.이름 === type) { n++; L.push(...rows(f.slice(0, -5), String(d.단지).trim(), t)); } }
  fs.writeFileSync(out, '\ufeff' + L.map((x) => x.map(q).join(',')).join('\r\n') + '\r\n'); console.log('평형', n, '줄', L.length - 1);
}
