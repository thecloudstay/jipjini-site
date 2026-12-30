// 집지니 CAD 첫 화면 시험 (2026-12-30) — 찾기 → 평형 → 편집기와 막힌 길마다 다음 길
//   node tools/test_cad_find.js   (플레이라이트 필요 — 없으면 건너뜀)   ONLY=휴대전화 · SHOT=폴더
//   도면 서버는 흉내다: data/plans 자료를 assets/plan_shape.js 로 줄여 준다. 바깥으로는 아무것도 나가지 않고, 나가려 한 주소는 모아서 검색어가 섞였는지 본다.
'use strict';
const fs = require('fs'), path = require('path'), http = require('http');
let chromium; try { chromium = require('playwright').chromium; } catch (_e) { try { chromium = require('/opt/npm-tools/node_modules/playwright').chromium; } catch (_e2) { console.log('플레이라이트가 없어 건너뜁니다.'); process.exit(0); } }
const ROOT = path.join(__dirname, '..'), J = f => JSON.parse(fs.readFileSync(path.join(ROOT, f), 'utf8'));
global.window = undefined; require('../assets/plan_shape.js'); const Shape = globalThis.JJPlanShape;
const OPEN = J('data/plans/open.json'), TYPES = J('data/plans/types.json'), FIND = J('data/apt/find.json');
const only = n => OPEN.목록.filter(x => OPEN.목록.filter(y => y[1] === x[1]).length === 1 && !/\d/.test(x[1])).find(n);
const BIG = OPEN.목록.find(x => x[1] === '헬리오시티아파트') || only(x => x[6] > 8), ONE = only(x => x[6] === 1 && x[1].length > 6), have = new Set(OPEN.목록.map(x => x[0]));
const LACK = FIND.find(x => !have.has(x[0]) && x[1].length > 8 && !/\d/.test(x[1]) && FIND.filter(y => y[1] === x[1]).length === 1 && !OPEN.목록.some(y => y[1].includes(x[1].slice(0, 5))));
const CT = { html: 'text/html; charset=utf-8', js: 'application/javascript; charset=utf-8', css: 'text/css; charset=utf-8', json: 'application/json; charset=utf-8', svg: 'image/svg+xml', png: 'image/png', jpg: 'image/jpeg' };
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');
let bad = 0, n = 0; const ok = (c, t, x) => { n++; if (!c) bad++; console.log((c ? '맞음 ' : '틀림 ') + t + (c || x == null ? '' : ' → ' + JSON.stringify(x))); };

(async () => {
  const srv = http.createServer((q, r) => { let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html'; const f = path.join(ROOT, p); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': CT[f.split('.').pop()] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
  await new Promise(k => srv.listen(0, '127.0.0.1', k)); const B = 'http://127.0.0.1:' + srv.address().port, b = await chromium.launch();
  for (const [이름, w, h] of [['넓은화면', 1440, 900], ['태블릿', 820, 1180], ['휴대전화', 390, 844]]) {
    if (process.env.ONLY && process.env.ONLY !== 이름) continue; console.log('\n── ' + 이름 + ' ' + w);
    const errs = [];
    // 화면 하나 새로 열기. o.api = 서버 답 바꾸기(함수), o.block = 막을 사이트 안 주소
    const start = async (url, o) => { o = o || {}; const c = await b.newContext({ viewport: { width: w, height: h }, isMobile: w < 900, hasTouch: w < 900, locale: 'ko-KR' }), p = await c.newPage(); p.out = []; p.calls = [];
      p.on('pageerror', e => errs.push(e.message)); p.on('dialog', d => d.accept());
      await c.route('**/*', async t => { const u = new URL(t.request().url());
        if (u.host.endsWith('supabase.co')) { const m = u.searchParams.get('m'), code = u.searchParams.get('c'), i = Number(u.searchParams.get('i') || 0); p.calls.push(m); const st = o.api && o.api(m); if (st) return t.fulfill({ status: st, headers: { 'access-control-allow-origin': '*' }, body: '{}' });
          const f = 'data/plans/' + code + '.json'; if (!fs.existsSync(path.join(ROOT, f))) return t.fulfill({ status: 404, headers: { 'access-control-allow-origin': '*' }, body: '{}' });
          const d = J(f), H = { 단지: d.단지, 평형: d.평형.map(Shape.head) }; if (m !== 'list') { H.i = i; H.plan = m === 'view' ? Shape.view(d.평형[i].plan) : d.평형[i].plan; } return t.fulfill({ status: 200, contentType: 'application/json', headers: { 'access-control-allow-origin': '*' }, body: JSON.stringify(H) }); }
        if (u.host !== new URL(B).host) { p.out.push(decodeURIComponent(t.request().url()) + ' ' + (t.request().postData() || '')); return t.abort(); }
        if (o.block && o.block.test(u.pathname)) return t.fulfill({ status: 503, body: '' }); return t.continue(); });
      if (o.init) await p.addInitScript(o.init, o.arg); await p.goto(B + '/cad.html' + (url || ''), { waitUntil: 'load' }); return p; };
    const type = async (p, t) => { await p.fill('#cfQ', ''); await p.click('#cfQ'); await p.keyboard.type(t, { delay: 15 }); }, press = (p, s) => w < 900 ? p.tap(s) : p.click(s);
    const inEd = async p => { await p.waitForSelector('#pane3.on #jjeRoot', { timeout: 20000 }); await p.waitForTimeout(500); return p.evaluate(() => ({ 방: JJCadEditor.getState().shapes.filter(q => q.t === 'room').length, 이름: JJCadEditor.getState().name })); };
    const vis = (p, s) => p.locator(s).first().isVisible(), shot = async (p, k) => { if (process.env.SHOT) await p.screenshot({ path: path.join(process.env.SHOT, 이름 + '_' + k + '.png') }); };

    // 1 찾기 → 평형 → 편집기 → 뒤로 → 뒤로 → 이어 하기
    let p = await start(); await p.waitForFunction(() => /\d/.test(document.getElementById('cfCount').textContent));
    ok((await p.textContent('#cfCount')).includes(OPEN.단지.toLocaleString('ko-KR') + '단지'), '단지 수는 자료에서 온다'); ok(!(await vis(p, '#cadM2')), '전용면적 칸은 처음에 안 보인다'); ok(!(await vis(p, '#cadResume')), '처음 온 손님에게 이어 하기가 없다');
    await type(p, BIG[1].slice(0, 4)); await p.waitForSelector('#cfList li'); await press(p, '#cfList li >> nth=0'); await p.waitForSelector('.cf-types .ty');
    ok(await p.locator('.cf-types .ty').count() === TYPES[BIG[0]].length, '평형이 모두 나온다'); await p.waitForTimeout(1500);
    ok(p.calls.filter(m => m === 'view').length <= 6, '그림은 저절로 여섯 장까지만 받는다', p.calls); ok(await p.locator('.cf-types svg').count() > 0, '평형 그림이 보인다'); ok(await p.evaluate(() => [...document.querySelectorAll('.cf-types svg')].every(s => s.querySelector('[data-jjwm]'))), '그림마다 표식이 있다'); ok(!p.calls.includes('cad'), '누르기 전에는 편집용 자료를 받지 않는다');
    const g = J('data/plans/' + BIG[0] + '.json').평형.map(t => t.등급 || ''); ok(await p.locator('.cf-types .gr').count() === g.filter(Boolean).length, '검수 전 표시가 자료와 같은 수'); await shot(p, '평형');
    if (await vis(p, '.cf-m2')) { const v = p.locator('.cf-m2 button').nth(1), m = Number(await v.getAttribute('data-m2')); await v.click(); ok(await p.locator('.cf-types .ty').count() === TYPES[BIG[0]].filter(t => Math.floor(t[1]) === m).length, '전용면적으로 좁혀진다'); await v.click(); }
    const gi = Math.max(0, g.findIndex(Boolean)); await press(p, '.ty[data-i="' + gi + '"]'); let e = await inEd(p); ok(e.방 > 2 && e.이름.startsWith(BIG[1].slice(0, 4)), '누르면 확인 걸음 없이 편집기', e); ok(!g[gi] || (await p.textContent('#jjeNote')).includes(g[gi]), '편집기에도 검수 전 표시'); await shot(p, '편집기');
    ok(await p.evaluate(() => { const r = document.querySelector('[data-a="saveMenu"]').getBoundingClientRect(); return r.right <= innerWidth && r.height >= 44; }), '저장 단추가 화면 안에 있다'); await press(p, '[data-a="saveMenu"]'); await p.waitForTimeout(200);
    ok(await p.evaluate(() => { const b = document.querySelector('#jjeSaveMenu button'), r = b.getBoundingClientRect(), t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!t && b.contains(t); }), '저장 차림이 가려지지 않는다'); await press(p, '[data-a="saveMenu"]');
    await press(p, '#jjeTabs [data-v="pick"]'); await p.waitForTimeout(300); await press(p, '#jjePanePick .jje-pk[data-v="dmB"]'); await p.waitForTimeout(700); ok(await p.evaluate(() => JJCadEditor.getState().shapes.some(q => q.t === 'wk')), '공사 고르기를 켜면 도면에 놓인다');
    await press(p, '[data-a="undo"]'); await p.waitForTimeout(200); const u0 = await p.evaluate(() => JJCadEditor.getState().shapes.filter(q => q.t === 'wk').length); await press(p, '[data-a="redo"]'); await p.waitForTimeout(200); ok(u0 === 0 && await p.evaluate(() => JJCadEditor.getState().shapes.some(q => q.t === 'wk')), '되돌리기·다시');
    await p.goBack(); await p.waitForSelector('#pane1.on .cf-types .ty'); ok(true, '뒤로 = 평형 고르기'); await p.goBack(); await p.waitForTimeout(300); ok(await vis(p, '#cfList li') && !(await vis(p, '.cf-types')), '한 번 더 뒤로 = 찾던 목록'); ok(await vis(p, '#cadResume') && (await p.textContent('#cadResume')).includes('작업 표시'), '하던 작업이 곧바로 보인다');
    ok(new URL(p.url()).search === '', '주소에 찾은 단지가 남지 않는다', p.url()); ok(!p.out.some(t => t.includes(BIG[1].slice(0, 4))), '검색어가 바깥으로 나가지 않는다', p.out.filter(t => t.includes(BIG[1].slice(0, 4))));
    await p.reload(); await p.waitForSelector('#cadResume [data-go]'); await press(p, '#cadResume [data-go]'); e = await inEd(p); ok(e.방 > 2 && await p.evaluate(() => JJCadEditor.getState().shapes.some(q => q.t === 'wk')) && (!g[gi] || await vis(p, '#jjeNote')), '이어서 하기 한 번에 이어진다');
    // 다른 집을 열어도 하던 작업이 남는다
    await press(p, '[data-bar="find"]'); await p.waitForSelector('#pane1.on'); await type(p, ONE[1]); await p.waitForTimeout(500); await press(p, '#cfList li >> nth=0'); e = await inEd(p); ok(e.이름.startsWith(ONE[1].slice(0, 5)), '평형이 하나면 바로 열린다', e);
    await p.goBack(); await p.waitForSelector('#cadResume .cr >> nth=1'); ok((await p.textContent('#cadResume .cr >> nth=1')).includes(BIG[1].slice(0, 4)), '앞서 하던 작업도 되살릴 수 있다'); await press(p, '#cadResume .cr >> nth=1 >> [data-go]'); e = await inEd(p); ok(e.이름.startsWith(BIG[1].slice(0, 4)), '되살리면 그 도면이 열린다', e);
    // 견적 의뢰로 넘기기
    const [pop] = await Promise.all([p.context().waitForEvent('page'), press(p, '[data-bar="quote"]')]); await p.waitForTimeout(300); ok(/type=request_form&cad=/.test(await p.getAttribute('#cadQuote', 'href')), '견적 의뢰에 도면 내용이 실린다', await p.getAttribute('#cadQuote', 'href')); await pop.close(); await p.context().close();

    // 2 자판만으로 · 평형까지 친 때 · 주소를 통째로 붙인 때
    p = await start(); await p.waitForFunction(() => /\d/.test(document.getElementById('cfCount').textContent)); await p.focus('#cfQ'); await p.keyboard.type(BIG[1].slice(0, 4)); await p.waitForSelector('#cfList li'); await p.keyboard.press('ArrowDown'); ok(await p.getAttribute('#cfQ', 'aria-activedescendant') === 'cf0', '화살표로 고른 줄을 읽기 도구가 안다'); await p.keyboard.press('Enter'); await p.waitForSelector('.cf-types .ty');
    for (let i = 0; i < 40 && !(await p.evaluate(() => document.activeElement.classList.contains('ty'))); i++) await p.keyboard.press('Tab'); await p.keyboard.press('Enter'); await inEd(p); ok(true, '자판만으로 편집기까지'); await p.context().close();
    p = await start(); await p.waitForFunction(() => /\d/.test(document.getElementById('cfCount').textContent)); await type(p, BIG[1].slice(0, 5) + ' 84'); await p.waitForSelector('#cfList li b'); await press(p, '#cfList li >> nth=0'); e = await inEd(p); ok(!!e.방, '「단지 84」 는 한 번 눌러 편집기'); await p.context().close();
    p = await start(); await p.waitForFunction(() => /\d/.test(document.getElementById('cfCount').textContent)); await type(p, '서울특별시 송파구 송파대로 345 (가락동, 헬리오시티) 101동 1203호'); await p.waitForTimeout(600); ok((await p.textContent('#cfList li >> nth=0')).includes('헬리오시티'), '주소를 통째로 붙여도 찾는다');
    await type(p, '가락동'); await p.waitForTimeout(500); ok((await p.textContent('#cfList li >> nth=0')).includes('헬리오시티'), '동 이름만 치면 큰 단지부터', await p.textContent('#cfList')); await type(p, '용인시 수지구'); await p.waitForTimeout(500); ok((await p.textContent('#cfList li >> nth=0')).includes('용인수지구'), '시·구 이름으로도 나온다'); await p.context().close();

    // 3 도면 없는 단지 · 못 찾은 이름 · 지방 · 주택
    p = await start(); await p.waitForFunction(() => /\d/.test(document.getElementById('cfCount').textContent)); await type(p, LACK[1]); await p.waitForFunction(t => [...document.querySelectorAll('#cfList li')].some(l => l.textContent.includes('도면 없음') && l.textContent.includes(t)), LACK[1]); await press(p, '#cfList li:has-text("' + LACK[1] + '")'); ok((await p.textContent('#cadApt')).includes('아직 없습니다') && await p.locator('#cadApt [data-way]').count() === 2, '도면 없는 단지 → 올리기·그리기'); await shot(p, '도면없음');
    await press(p, '#cadApt [data-way="draw"]'); await p.waitForSelector('#cdwW'); await p.fill('#cdwW', '9.6'); await p.fill('#cdwH', '8.4'); await p.click('#cdwStart'); await p.click('#cdwDone'); e = await inEd(p); ok(e.방 === 1 && e.이름 === LACK[1].slice(0, 30), '직접 그리기 → 편집기, 단지 이름이 따라온다', e); await p.context().close();
    p = await start(); await p.waitForFunction(() => /\d/.test(document.getElementById('cfCount').textContent));
    for (const [q, t] of [['해운대 자이', '서울·경기·인천 아파트만'], ['가나다라마바', '찾지 못했습니다'], ['우리 동네 빌라 이층', '주택·빌라·상가']]) { await type(p, q); await p.waitForFunction(t => !document.getElementById('cfNone').hidden && document.getElementById('cfNone').textContent.includes(t), t, { timeout: 8000 }).then(() => ok(true, '「' + q + '」 → 다음 길'), async () => ok(false, '「' + q + '」', await p.textContent('#cfNone'))); } ok(await p.locator('#cfNone [data-way]').count() === 2, '못 찾은 자리에 두 길'); await shot(p, '못찾음'); await p.context().close();

    // 4 자료 불러오기 실패 · 도면 실패 · 횟수 제한
    let o = { block: /open\.json/ }; p = await start('', o); await p.waitForSelector('#cfErr:not([hidden])'); o.block = null; await press(p, '#cfReload'); await p.waitForFunction(() => /\d/.test(document.getElementById('cfCount').textContent)); ok(!(await vis(p, '#cfErr')), '단지 목록 실패 → 다시 불러오기'); await p.context().close();
    o = { block: /data\/plans\/A/, api: m => m === 'cad' ? 429 : 0 }; p = await start('?apt=' + BIG[0], o); await p.waitForSelector('.cf-types .ty'); await press(p, '.ty >> nth=0'); await p.waitForSelector('#cfAgain'); ok((await p.textContent('#cadApt')).includes('도면을 많이 열었습니다') && await p.locator('#cadApt [data-way]').count() === 2, '횟수 제한 → 까닭과 다음 길'); await shot(p, '횟수제한'); o.api = null; await press(p, '#cfAgain'); await inEd(p); ok(true, '다시 열기로 이어진다'); await p.context().close();
    o = { block: /data\/plans\/A/, api: () => 500 }; p = await start('?apt=' + BIG[0] + '&n=' + encodeURIComponent(BIG[1]), o); await p.waitForSelector('#cfAgain', { timeout: 20000 }); ok((await p.textContent('#cadApt')).includes('불러오지 못했습니다'), '도면 서버 실패 → 까닭과 다시 열기'); await p.context().close();
    o = { block: /data\/plans\/A/, api: m => m === 'view' ? 429 : 0 }; p = await start('?apt=' + BIG[0], o); await p.waitForTimeout(2500); ok(p.calls.filter(m => m === 'view').length === 1, '그림이 막히면 더 부르지 않는다', p.calls); await press(p, '.ty >> nth=0'); await inEd(p); ok(true, '그림이 막혀도 도면은 열린다'); await p.context().close();
    p = await start('', { block: /watermark\.js/ }); await p.waitForFunction(() => /\d/.test(document.getElementById('cfCount').textContent)); await type(p, BIG[1].slice(0, 4)); await p.waitForSelector('#cfList li'); await press(p, '#cfList li >> nth=0'); await p.waitForSelector('.cf-types .ty'); await p.waitForTimeout(1200); ok(await p.locator('.cf-types svg').count() === 0, '표식 도구가 없으면 그림을 보이지 않는다'); await p.context().close();

    // 5 들어오는 주소
    p = await start('?apt=' + BIG[0] + '&n=' + encodeURIComponent(BIG[1])); await p.waitForSelector('.cf-types .ty'); ok(await p.inputValue('#cfQ') === BIG[1], '?apt= 로 오면 평형부터'); await press(p, '.ty >> nth=1'); await inEd(p); await press(p, '[data-bar="find"]'); await p.waitForSelector('#pane1.on .cf-types .ty'); ok(true, '「도면 찾기」 = 고르던 자리'); await p.context().close();
    p = await start('?apt=' + BIG[0] + '&t=' + encodeURIComponent(TYPES[BIG[0]][0][0])); await inEd(p); ok(true, '?apt=&t= 는 바로 편집기'); await p.context().close();
    p = await start('?from=apt&apt=' + LACK[0] + '&n=' + encodeURIComponent(LACK[1])); await p.waitForFunction(() => document.getElementById('cadApt').textContent.includes('아직 없습니다')); ok(true, '지도에서 도면 없는 단지로 온 길'); await p.context().close();

    // 6 올리기: 그림(읽기 도구는 흉내) · 캐드 파일
    const fx = J('data/plans/' + ONE[0] + '.json').평형[0].plan;
    p = await start('', { init: pl => { window.JJPlanAuto = {}; window.JJPlanTools = { analyze: (f, q) => { window.__m2 = q.areaM2; return new Promise(r => setTimeout(() => r(Object.assign({ ok: true, engine: '학습', 글자: { 방이름: 1 } }, pl)), 500)); } }; }, arg: fx });
    await p.setInputFiles('#cadFile', { name: '우리집.png', mimeType: 'image/png', buffer: PNG }); ok(await vis(p, '#cadM2') && (await p.textContent('#cadFileName')) === '우리집.png', '그림을 올리면 전용면적을 묻는다'); await p.fill('#cadM2', '84.9'); await p.click('#cadAsk [type=submit]'); await p.waitForSelector('#cadRes:not([hidden])'); ok(await p.evaluate(() => window.__m2) === 84.9, '전용면적이 읽기에 쓰인다'); await press(p, '#cadStart'); await inEd(p); ok(true, '그림 올리기 → 확인 → 편집기'); await p.goBack(); await p.waitForTimeout(300); ok(await vis(p, '#cadRes'), '뒤로 = 읽은 도면 확인'); await p.goBack(); await p.waitForTimeout(300); ok(await vis(p, '#cfQ'), '뒤로 = 첫 화면');
    await p.setInputFiles('#cadFile', { name: 'a.png', mimeType: 'image/png', buffer: PNG }); await p.click('#cadAsk [type=submit]'); await p.waitForTimeout(100); await p.goBack(); await p.waitForTimeout(900); ok(await vis(p, '#cfQ') && !(await vis(p, '#cadRes')), '읽는 사이 뒤로 가도 화면이 튀지 않는다'); ok(!p.out.some(t => /우리집\.png|base64/.test(t)), '올린 그림이 바깥으로 나가지 않는다'); await p.context().close();
    const cads = fs.readdirSync(path.join(ROOT, 'data/cad')); for (const k of ['dxf', 'dwg']) { const f = cads.find(x => x.endsWith('.' + k)); if (!f) continue; p = await start(); await p.setInputFiles('#cadFile', path.join(ROOT, 'data/cad', f)); e = await inEd(p).catch(async x => ({ 오류: await p.textContent('#cadToast') })); ok(e.방 > 1, '캐드 파일(.' + k + ') → 편집기', e); await p.context().close(); }

    // 7 화면 모양
    p = await start(); await p.waitForTimeout(400); ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), '옆으로 넘치지 않는다');
    const small = await p.evaluate(() => [...document.querySelectorAll('#pane1 button,#pane1 summary,#pane1 a,#pane1 input')].filter(x => x.checkVisibility() && x.getBoundingClientRect().height < 44).map(x => x.textContent.trim())); ok(!small.length, '누르는 자리가 44픽셀 이상', small); await p.context().close();
    ok(!errs.length, '화면 오류 없음', errs);
  }
  await b.close(); srv.close(); console.log('\n' + (bad ? '실패 ' + bad : '통과') + ' / ' + n); process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
