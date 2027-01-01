// 경매 수리비 계산 화면의 금액이 견적서와 같은 셈(data/std)보다 작지 않은지 (2027-01-01)   node tools/test_auction_std.js   — 도면 서버는 흉내, 바깥으로는 아무것도 나가지 않는다
'use strict';
const fs = require('fs'), path = require('path'), http = require('http');
let chromium; try { chromium = require('playwright').chromium; } catch (_e) { try { chromium = require('/opt/npm-tools/node_modules/playwright').chromium; } catch (_e2) { console.log('플레이라이트가 없어 건너뜁니다.'); process.exit(0); } }
const ROOT = path.join(__dirname, '..'), J = f => JSON.parse(fs.readFileSync(path.join(ROOT, f), 'utf8'));
global.window = undefined; require('../assets/plan_shape.js'); const S = globalThis.JJPlanShape, CT = { html: 'text/html; charset=utf-8', js: 'application/javascript; charset=utf-8', css: 'text/css', json: 'application/json', svg: 'image/svg+xml' };
const CODE = process.argv[2] || 'A10019996'; if (!fs.existsSync(path.join(ROOT, 'data/plans', CODE + '.json'))) { console.log('도면 자료가 없어 건너뜁니다.'); process.exit(0); }
let bad = 0; const ok = (c, t, x) => { if (!c) bad++; console.log((c ? '맞음 ' : '틀림 ') + t + (c ? '' : ' → ' + JSON.stringify(x))); };
(async () => {
  const srv = http.createServer((q, r) => { let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html'; const f = path.join(ROOT, p); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': CT[f.split('.').pop()] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
  await new Promise(k => srv.listen(0, '127.0.0.1', k)); const B = 'http://127.0.0.1:' + srv.address().port, b = await chromium.launch({ args: ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'] });
  const d = J('data/plans/' + CODE + '.json'), std = J('data/std/' + CODE.slice(-2) + '.json')[CODE], P = J('data/repair-prices.json').trades, c = await b.newContext({ locale: 'ko-KR' }), errs = [];
  await c.route('**/*', t => { const u = new URL(t.request().url()), H = { 'access-control-allow-origin': '*' };
    if (u.host.endsWith('supabase.co')) return u.searchParams.get('m') === 'rooms' ? t.fulfill({ status: 200, contentType: 'application/json', headers: H, body: JSON.stringify({ 단지: d.단지, 평형: d.평형.map(x => Object.assign(S.head(x), { plan: { rooms: S.rooms(x.plan) } })) }) }) : t.fulfill({ status: 404, headers: H, body: '{}' });
    return u.host === new URL(B).host ? t.continue() : t.abort(); });
  const p = await c.newPage(); p.on('pageerror', e => errs.push(e.message));
  for (let i = 0; i < Math.min(4, d.평형.length); i++) {
    await p.goto(B + '/auction/?apt=' + CODE, { waitUntil: 'load' }); await p.waitForFunction(() => !document.getElementById('typeRow').hidden); await p.evaluate(i => { const s = document.getElementById('type'); s.selectedIndex = i; s.onchange(); }, i);
    await p.click('#go'); await p.waitForFunction(() => !document.getElementById('res').hidden);
    const v = await p.evaluate(() => ({ 표: document.getElementById('tiers').textContent, 근거: document.getElementById('basis').textContent })), m = v.표.match(/올수리[^0-9]*[\d~주]+([\d,]+)만[^~]*~\s*([\d,]+)만/) || [], r = std[i], want = r[3] + r[4] * (P.샷시.p75 + P.필름.p75 + P.베란다.p75);
    ok(/이 집 도면의 물량/.test(v.근거), d.평형[i].이름 + ' 이 집 도면으로 셈했다고 적힘', v.근거); ok(Number((m[2] || '0').replace(/,/g, '')) * 1e4 >= want - 1e4, d.평형[i].이름 + ' 올수리 높은 값 ≥ 견적 셈 + 샷시·필름·베란다', [v.표.slice(0, 300), Math.round(want / 1e4)]);
  }
  await p.fill('#area', '50'); await p.click('#go'); await p.waitForTimeout(200); ok(/가운데값/.test(await p.textContent('#basis')) && !/이 집 도면/.test(await p.textContent('#basis')), '면적을 바꾸면 평당 셈으로 돌아간다');
  ok(!errs.length, '화면 오류 없음', errs); await b.close(); srv.close(); console.log(bad ? '틀린 것 ' + bad : '모두 맞음'); process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
