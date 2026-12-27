// 전용면적이 같은 집끼리 벽 넓이가 얼마나 벌어지는지 센다 (2026-12-27, 「평수가 같아도 물량은 다르다」 의 근거 숫자)
//   node tools/wall_spread.js  → {"84":{"수":…,"낮은":…,"가운데":…,"높은":…},"59":{…}}
//   대상: 전용 84㎡대·59㎡대 정식 주택형 가운데 도면에 적힌 치수로 크기를 잡았고 거실·주방·욕실 2개가 모두 잡히고 방 넓이 합이 전용의 85~100% 인 것.
//   낮은·높은 값은 아래위 10% 자리(끝값 몇 개에 끌려가지 않게), 벽 넓이는 발코니를 빼고 창·문을 뺀 값
const fs = require('fs'), path = require('path'), R = path.join(__dirname, '..'), Q = require(R + '/assets/qty_calc.js'), P = R + '/data/plans/';
const V = { 84: [], 59: [] }, SKIP = ['발코니', '실외기실', '피트', '대피공간', '세대 밖'];
for (const f of fs.readdirSync(P).filter((x) => /^A.*\.json$/.test(x))) for (const t of JSON.parse(fs.readFileSync(P + f, 'utf8')).평형 || []) {
  const e = +t.전용, k = Math.floor(e); if (!V[k] || t.등급 || (t.plan.척도 || {}).방식 !== '치수') continue;
  const IN = Q.calc(t.plan, 2300).방.filter((x) => !SKIP.includes(x.kind)), K = IN.map((x) => x.kind), A = IN.reduce((s, x) => s + x.A, 0);
  if (A / e > .85 && A / e < 1 && K.includes('거실') && K.includes('주방') && K.filter((x) => x === '욕실').length === 2) V[k].push(IN.reduce((s, x) => s + x.wallN, 0));
}
const o = {}; for (const k in V) { const a = V[k].sort((x, y) => x - y), p = (q) => Math.round(a[Math.floor(a.length * q)]); o[k] = { 수: a.length, 낮은: p(.1), 가운데: p(.5), 높은: p(.9) }; }
console.log(JSON.stringify(o));
