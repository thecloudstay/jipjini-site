// 우리 집 주방에 싱크대 설계(sink_ui.js) 시험. data/plans 가 있으면 도면마다 모든 벽에 놓아 본다
const fs = require('fs'), vm = require('vm'), path = require('path'), assert = require('assert'), A = path.join(__dirname, '../assets/'), D = path.join(__dirname, '../data/plans/');
const w = { addEventListener() {}, document: { addEventListener() {}, currentScript: null }, setTimeout, clearTimeout, console }; w.window = w; vm.createContext(w);
for (const f of ['watermark', 'std_quote', 'qty_calc', 'kitchen_plan', 'closet_plan', 'closet_ui', 'sink_ui']) vm.runInContext(fs.readFileSync(A + f + '.js', 'utf8'), w);
const S = w.JJSinkUI, btn = (k, v) => ({ getAttribute: a => a === 'data-c' ? k : String(v) }), inp = (k, i, v) => ({ value: v, getAttribute: a => a === 'data-ci' ? k : String(i) }); let n = 0; const ok = (c, m) => { n++; assert.ok(c, m); };
// 손으로 넣기
let U = S.start({ plan: null, mm: 0 }); ok(U.man && U.L, '도면이 없으면 길이 넣기'); ok(S.len(U) > 1.5 && S.len(U) < 3, '300cm 벽에서 냉장고를 뺀 길이');
const a = S.len(U); S.press(U, btn('frW', 0)); ok(S.len(U) > a, '냉장고를 따로 두면 길어짐'); S.press(U, btn('shape', 2)); ok(U.L.runs.length === 2, 'ㄱ자'); S.press(U, btn('shape', 3)); ok(U.L.runs.length === 3, 'ㄷ자');
S.press(U, btn('shape', 1)); S.input(U, inp('cm', 0, '')); ok(!U.L && U.short && S.len(U) === 0, '빈칸은 금액에 안 들어감'); ok(/120cm는 넘어야/.test(S.html(U)), '빈칸 안내');
S.press(U, btn('frW', 900)); S.input(U, inp('cm', 0, 180)); ok(!U.L && U.tight && /냉장고 자리를 빼면/.test(S.html(U)) && /data-c="frW"/.test(S.html(U)), '냉장고 때문에 좁으면 그 까닭과 단추'); S.press(U, btn('frW', 0)); ok(U.L && Math.abs(S.len(U) - 1.8) < .02, '따로 두면 들어감');
S.input(U, inp('cm', 0, 5000)); ok(U.cm[0] === 800 && /800cm/.test(U.msg), '너무 긴 값'); S.input(U, inp('cm', 0, '<b>')); ok(!/NaN|<b>/.test(S.html(U)), '글자');
const k = JSON.parse(JSON.stringify(S.keep(S.start({ plan: null, mm: 0 })))); ok(S.len(S.start({ plan: null, mm: 0, keep: k })) > 0, '남겨 둔 값으로 다시'); ok(S.start({ plan: null, mm: 0, keep: { r: 9, w: ['x'], cm: 'a', frW: 'z', shape: 99 } }).shape === 3, '망가진 값');
{ const Q = v => w.JJStd.quote({ 전용: 84.9, 바닥: 68 }, ['kitchen'], { sinkLen: v }).공사비, b = Q(0); let m = 0; for (let v = 0; v <= 24; v += .05) { const q = Q(v); ok(q >= b && q >= m, '금액이 어림보다 낮거나 길수록 내려감 ' + v); m = q; } ok(Q(6) > b, '길면 늘어남'); const R = S.start({ plan: null, mm: 0, keep: { w: ['1', 1, 1, 2] } }); ok(R.w.length === 2, '겹친 벽'); }
// 도면마다
const c = { 장: 0, 벽: 0, 그려짐: 0, 저절로: 0, 못놓음: 0, 안내: 0 }; if (fs.existsSync(D)) for (const f of fs.readdirSync(D)) { if (!/^A\d+\.json$/.test(f)) continue; JSON.parse(fs.readFileSync(D + f)).평형.forEach(t => { const p = t.plan; if (!p || !p.mmpp) return; c.장++; const mm = w.JJQty.calc(p, 2300).mm || p.mmpp, U = S.start({ plan: p, mm, ceil: 2300 }); if (U.man) return; if ((p.기구 || []).some(x => x.k === '싱크대')) c.그려짐++; if (U.auto) { c.저절로++; assert.ok(U.L, f + ' 저절로 고른 벽에 못 놓음'); }
  U.rooms.forEach((R, ri) => R.walls.forEach((x, i) => { if (!x || x.use < 1200) return; c.벽++; U.r = ri; U.w = [i]; U.fix = {}; U.frW = 900; S.make(U); let h = S.html(U); assert.ok(!/NaN|undefined/.test(h), f + ' 깨진 글자'); if (U.L) assert.ok(Math.abs(U.L.base.reduce((s, m) => s + m.w, 0) - x.use) <= 1, f + ' 장 너비의 합'); else { c.못놓음++; assert.ok(/냉장고 자리를 빼면/.test(h), f + ' 안내'); c.안내++; S.press(U, btn('frW', 0)); assert.ok(U.L, f + ' 냉장고를 빼도 못 놓음 ' + x.use); } })); }); }
console.log('싱크대 설계 시험 통과', n, '가지', c);
