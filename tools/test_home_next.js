// 첫 화면 「단지 고르기 → 도면 → 금액 → 견적」 시험 (2026-12-30, 2026-12-31 찾기를 #f1 하나로 합친 뒤 고쳐 씀)   node tools/test_home_next.js   (SHOT=폴더)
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
    // 2026-12-31 전면 개편: 단지 찾기는 첫 화면 맨 위 하나(#f1)뿐이다. 예시는 의뢰서에 싣지 않고, 고객이 고른 집만 싣고 기억한다
    const go = async t => { await p.fill('#f1-q', ''); await p.type('#f1-q', t, { delay: 10 }); await p.waitForSelector('#f1-sug li[data-i]'); await p.locator('#f1-sug li[data-i]').first().dispatchEvent('mousedown'); };
    const pickNow = () => p.evaluate(() => { try { return JSON.parse(localStorage.getItem('jj_pick') || 'null'); } catch (e) { return 'x'; } });
    await p.goto(B + '/', { waitUntil: 'load' }); ok(await p.locator('#goq, #gon, #map, #q').count() === 0, '단지 찾기가 한 군데뿐이다');
    await p.waitForSelector('#f1-plan svg'); ok((await p.textContent('#f1-rtag')).trim() === '예시', '처음에는 예시 단지가 보인다');
    const E0 = await p.evaluate(() => ({ req: document.getElementById('f1-a2').getAttribute('href'), cad: document.getElementById('f1-a1').getAttribute('href'), foot: document.querySelector('.jjc-go').getAttribute('href'), band: document.querySelector('.jjc-pick').hidden }));
    ok(E0.req === 'req/' && /ex=1/.test(E0.cad) && E0.foot === 'req/' && E0.band && (await pickNow()) === null, '예시 상태에서는 의뢰서 주소에 단지가 없고 기억도 하지 않는다', E0);
    await go('검단에코비스타'); await p.waitForFunction(() => /apt=A10019996/.test(document.getElementById('f1-a2').getAttribute('href')));
    await p.waitForFunction(() => /만/.test(document.getElementById('f1-cbig').textContent)); await p.waitForTimeout(1400);   // 숫자가 올라가는 움직임(assets/home/motion.js)이 끝난 뒤에 읽는다
    const L = await p.evaluate(() => ({ cad: document.getElementById('f1-a1').getAttribute('href'), req: document.getElementById('f1-a2').getAttribute('href'), 값: document.getElementById('f1-cbig').textContent, 표식: !!document.querySelector('#f1-plan [data-jjwm]'), 넘침: document.documentElement.scrollWidth - innerWidth, 평형: document.querySelectorAll('#f1-types button').length, 꼬리표: document.getElementById('f1-rtag').textContent, 띠: document.querySelector('.jjc-go').getAttribute('href') }));
    ok(/^cad\.html\?apt=A10019996&n=.+&t=.+/.test(L.cad) && !/ex=1/.test(L.cad), '도면 주소에 단지·평형', L); ok(/^\/?req\/\?apt=A10019996&n=.+&t=.+/.test(L.req), '의뢰서 주소에 단지·평형', L); ok(L.표식, '그림에 표식'); { const t = new URL(L.req, B).searchParams.get('t'), x = (J('data/std/96.json').A10019996 || []).find(r => r[0] === t); ok(!!x && L.값.replace(/\D/g, '') === String(Math.round(x[1] / 1e4)), '첫 화면 금액 = 견적서와 같은 셈', [L.값, x]); } ok(L.넘침 <= 0, '옆으로 안 넘침', L.넘침);
    ok(L.꼬리표 === '고르신 집' && /apt=A10019996/.test(L.띠) && (await pickNow()).apt === 'A10019996', '고르면 바로 기억하고 꼬리 띠 단추도 같은 집', L);
    if (process.env.SHOT) await p.locator('#f1').screenshot({ path: path.join(process.env.SHOT, nm + '_고른뒤.png') });
    if (L.평형 > 1) { const before = L.req; await p.locator('#f1-types button:not(.is-on)').first().click(); await p.waitForFunction(o => document.getElementById('f1-a2').getAttribute('href') !== o, before); const h2 = await p.getAttribute('#f1-a2', 'href'); ok(/&t=/.test(h2) && new URL(h2, B).searchParams.get('t') === (await pickNow()).t && new URL(await p.getAttribute('.jjc-go', 'href'), B).searchParams.get('t') === (await pickNow()).t, '평형을 바꾸면 주소·기억·꼬리 띠가 함께 바뀐다'); }
    const want = await p.getAttribute('#f1-a2', 'href');
    await p.reload({ waitUntil: 'load' }); await p.waitForFunction(() => /apt=A10019996/.test(document.getElementById('f1-a2').getAttribute('href')));
    await p.waitForFunction(() => document.getElementById('f1-rtag').textContent === '고르신 집' && /apt=A10019996/.test(document.querySelector('.jjc-go').getAttribute('href')), null, { timeout: 5000 }).catch(() => {}); ok((await p.textContent('#f1-rtag')) === '고르신 집' && new URL(await p.getAttribute('#f1-a2', 'href'), B).search === new URL(want, B).search && /apt=A10019996/.test(await p.getAttribute('.jjc-go', 'href')), '다시 와도 고른 단지가 이어진다(예시가 아니다)');
    await p.click('#f1-a2'); await p.waitForURL(/\/req\/\?apt=A10019996/); ok(true, '「이 집 견적 받기」가 의뢰서로 간다');
    await p.goto(B + '/pricing.html', { waitUntil: 'load' }); await p.waitForFunction(() => /apt=A10019996/.test((document.querySelector('.jjh-go') || {}).href || ''));
    ok(/apt=A10019996.*&t=/.test(await p.getAttribute('.jjh-go', 'href')), '다른 쪽에서도 고른 단지가 의뢰서 주소에 따라간다 (' + want.slice(0, 30) + '…)');
    ok(await p.locator('.jjc-pick .jjc-x').isVisible() && await p.locator('.jjc-pick .jjc-ch').isVisible(), '꼬리 띠에 「다른 집 고르기」와 「지우기」가 보인다');
    await p.goto(B + '/', { waitUntil: 'load' }); await p.waitForFunction(() => /apt=A10019996/.test(document.getElementById('f1-a2').getAttribute('href')));
    await p.click('#f1-clear'); await p.waitForFunction(() => document.getElementById('f1-rtag').textContent === '예시');
    ok((await p.getAttribute('#f1-a2', 'href')) === 'req/' && (await p.getAttribute('.jjc-go', 'href')) === 'req/' && (await pickNow()) === null, '「지우기」를 누르면 예시로 돌아가고 어디에도 실리지 않는다');
    // 옛 단지 쪽의 /?apt=번호#f1 링크: 그 단지가 뜬다. 목록에 없는 번호·이상한 값은 버리고 예시
    await p.goto(B + '/?apt=A10019996#f1', { waitUntil: 'load' }); await p.waitForFunction(() => /apt=A10019996/.test(document.getElementById('f1-a2').getAttribute('href'))); ok((await p.textContent('#f1-rname')).length > 2, '주소의 단지 번호로 들어오면 그 단지가 뜬다');
    await p.evaluate(() => localStorage.removeItem('jj_pick'));
    for (const badv of ['ZZZ99999', '%3Cscript%3E', 'A1']) { await p.goto(B + '/?apt=' + badv + '#f1', { waitUntil: 'load' }); await p.waitForSelector('#f1-plan svg'); await p.waitForFunction(() => document.getElementById('f1-rtag').textContent.length > 0); ok((await p.textContent('#f1-rtag')) === '예시' && (await p.getAttribute('#f1-a2', 'href')) === 'req/' && (badv !== '%3Cscript%3E' || (await pickNow()) === null), '잘못된 단지 번호(' + badv + ')는 버린다'); await p.evaluate(() => localStorage.removeItem('jj_pick')); }
    await p.goto(B + '/', { waitUntil: 'load' }); await p.waitForSelector('#f1-plan svg');
    if (LACK) { await p.fill('#f1-q', ''); await p.type('#f1-q', LACK[1], { delay: 5 }); await p.waitForSelector('#f1-sug a[href*="apt=' + LACK[0] + '"]'); ok(new URL(await p.getAttribute('#f1-sug a[href*="apt=' + LACK[0] + '"]', 'href'), B).pathname === '/req/', '도면 없는 단지는 그 단지 번호를 달고 견적으로 간다'); }
    else ok(false, '도면 없는 단지 표본을 찾지 못했다');
    const HEL = FIND.find(x => /헬리오시티/.test(x[1]) && x[6]); dead = true; const before429 = calls.length; await go('헬리오시티'); await p.waitForFunction(c => new RegExp('apt=' + c).test(document.getElementById('f1-a2').getAttribute('href')), HEL[0]);
    ok(calls.length > before429 && !(await p.locator('#f1-types button').count() && /헬리오/.test(await p.textContent('#f1-pcap').catch(() => ''))), '도면 서버를 실제로 막았다(429)'); ok(/^\/?req\/\?apt=/.test(await p.getAttribute('#f1-a2', 'href')) && (await pickNow()).apt === HEL[0], '도면이 막혀도 견적 길은 고른 집으로 남는다'); dead = false;
    ok(!errs.length, '화면 오류 없음', errs);
    await p.goto(B + '/ir/#num', { waitUntil: 'load' }); ok(!/계약 · 보낸|계약률|4건<|계약은 아직/.test(await p.content()), '투자 안내에 계약 건수가 없다'); if (process.env.SHOT) { await p.locator('#num').screenshot({ path: path.join(process.env.SHOT, nm + '_숫자.png') }); await p.locator('.irh').screenshot({ path: path.join(process.env.SHOT, nm + '_투자첫화면.png') }); }
    ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), '투자 안내 옆으로 안 넘침'); await c.close();
  }
  await b.close(); srv.close(); console.log(bad ? '\n틀림 ' + bad : '\n모두 맞음'); process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
