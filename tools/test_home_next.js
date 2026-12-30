// 첫 화면 「단지 고르기 → 도면 → 금액 → 견적」 시험 (2026-12-30)   node tools/test_home_next.js   (SHOT=폴더)
//   도면 서버는 흉내, 바깥으로는 아무것도 나가지 않는다
'use strict';
const fs = require('fs'), path = require('path'), http = require('http');
let chromium; try { chromium = require('playwright').chromium; } catch (_e) { try { chromium = require('/opt/npm-tools/node_modules/playwright').chromium; } catch (_e2) { console.log('플레이라이트가 없어 건너뜁니다.'); process.exit(0); } }
const ROOT = path.join(__dirname, '..'), J = f => JSON.parse(fs.readFileSync(path.join(ROOT, f), 'utf8'));
global.window = undefined; require('../assets/plan_shape.js'); const S = globalThis.JJPlanShape;
const FIND = J('data/apt/find.json'), CT = { html: 'text/html; charset=utf-8', js: 'application/javascript; charset=utf-8', css: 'text/css; charset=utf-8', json: 'application/json; charset=utf-8', svg: 'image/svg+xml' };
const LACK = FIND.find(x => !x[6] && x[1].length > 8 && !/\d/.test(x[1]) && FIND.filter(y => y[1].startsWith(x[1].slice(0, 5))).length === 1);
let bad = 0; const ok = (c, t, x) => { if (!c) bad++; console.log((c ? '맞음 ' : '틀림 ') + t + (c || x == null ? '' : ' → ' + JSON.stringify(x))); };
(async () => {
  const srv = http.createServer((q, r) => { let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html'; const f = path.join(ROOT, p); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': CT[f.split('.').pop()] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
  await new Promise(k => srv.listen(0, '127.0.0.1', k)); const B = 'http://127.0.0.1:' + srv.address().port, b = await chromium.launch({ args: ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'] });
  for (const [nm, w, h] of [['넓은화면', 1280, 900], ['휴대전화', 390, 844]]) {
    console.log('── ' + nm); const errs = [], calls = []; let dead = false;
    const c = await b.newContext({ viewport: { width: w, height: h }, locale: 'ko-KR' });
    await c.route('**/*', async t => { const u = new URL(t.request().url()), H = { 'access-control-allow-origin': '*' };
      if (u.host.endsWith('supabase.co')) { const m = u.searchParams.get('m'), code = u.searchParams.get('c'), f = 'data/plans/' + code + '.json'; calls.push(code); if (dead) return t.fulfill({ status: 429, headers: H, body: '{}' }); if (!code || !fs.existsSync(path.join(ROOT, f))) return t.fulfill({ status: 404, headers: H, body: '{}' });
        const d = J(f); let i = Number(u.searchParams.get('i') || 0); const near = u.searchParams.get('near'), n2 = u.searchParams.get('name'); if (near) i = d.평형.reduce((a, x, k) => Math.abs((x.전용 || 0) - near) < Math.abs((d.평형[a].전용 || 0) - near) ? k : a, 0); if (n2) i = Math.max(0, d.평형.findIndex(x => x.이름 === n2));
        return t.fulfill({ status: 200, contentType: 'application/json', headers: H, body: JSON.stringify({ 단지: d.단지, 평형: d.평형.map(S.head), i, plan: S.view(d.평형[i].plan) }) }); }
      if (u.host !== new URL(B).host) return t.abort(); return t.continue(); });
    const p = await c.newPage(); p.on('pageerror', e => errs.push(e.message));
    const go = async t => { await p.fill('#goq', ''); await p.type('#goq', t, { delay: 10 }); await p.waitForSelector('#gol button[data-c]'); await p.click('#gol button[data-c] >> nth=0'); };
    await p.goto(B + '/', { waitUntil: 'load' }); ok(await p.locator('#gon').isHidden(), '고르기 전에는 안 보인다');
    await go('검단에코비스타'); await p.waitForSelector('#gon .gnv svg'); await p.waitForFunction(() => /만 원/.test((document.querySelector('.gnm b') || {}).textContent || ''));
    const L = await p.evaluate(() => ({ cad: document.querySelector('.gna .pri').getAttribute('href'), req: document.querySelector('.gna a[data-k=req]').getAttribute('href'), 값: document.querySelector('.gnm b').textContent, 표식: !!document.querySelector('.gnv [data-jjwm]'), 넘침: document.documentElement.scrollWidth - innerWidth, 평형: document.querySelectorAll('.gnt option').length }));
    ok(/^cad\.html\?apt=A10019996&n=.+&t=.+/.test(L.cad), '도면 주소에 단지·평형', L); ok(/^req\/\?apt=A10019996&n=.+&t=.+/.test(L.req), '의뢰서 주소에 단지·평형', L); ok(L.표식, '그림에 표식'); ok(L.넘침 <= 0, '옆으로 안 넘침', L.넘침); console.log('  ' + L.값 + ' · 평형 ' + L.평형);
    if (process.env.SHOT) await p.locator('#go').screenshot({ path: path.join(process.env.SHOT, nm + '_고른뒤.png') });
    if (L.평형 > 1) { const last = await p.evaluate(() => { const s = document.querySelector('.gnt select'); return String((s.selectedIndex + 1) % s.options.length); }); await p.selectOption('.gnt select', last); await p.waitForFunction(o => document.querySelector('.gna .pri') && document.querySelector('.gna .pri').getAttribute('href') !== o, L.cad); ok(true, '평형을 바꾸면 주소도 바뀐다'); }
    await p.reload({ waitUntil: 'load' }); await p.locator('#gon').scrollIntoViewIfNeeded(); await p.waitForSelector('#gon .gnv svg'); ok(true, '다시 와도 고른 단지가 이어진다');
    await p.click('#gox'); ok(await p.locator('#gon').isHidden(), '「다른 집」을 누르면 접힌다');
    if (LACK) { await go(LACK[1]); await p.waitForSelector('#gon .one'); ok(/^req\/\?apt=/.test(await p.getAttribute('#gon a.pri', 'href')), '도면 없는 단지는 견적으로 간다'); }
    dead = true; await go('헬리오시티'); await p.waitForSelector('#gon .one, #gon .gnv'); ok(await p.locator('#gon a[data-k=req]').count() === 1, '도면이 막혀도 견적 길은 남는다');
    ok(!errs.length, '화면 오류 없음', errs);
    await p.goto(B + '/ir/#num', { waitUntil: 'load' }); ok(!/계약 · 보낸|계약률|4건<|계약은 아직/.test(await p.content()), '투자 안내에 계약 건수가 없다'); if (process.env.SHOT) { await p.locator('#num').screenshot({ path: path.join(process.env.SHOT, nm + '_숫자.png') }); await p.locator('.irh').screenshot({ path: path.join(process.env.SHOT, nm + '_투자첫화면.png') }); }
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), '투자 안내 옆으로 안 넘침'); await c.close();
  }
  await b.close(); srv.close(); console.log(bad ? '\n틀림 ' + bad : '\n모두 맞음'); process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
