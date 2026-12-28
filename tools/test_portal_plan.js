// 고객 페이지 「우리 집 도면」 단추 줄 시험 (2026-12-28): 입체(스케치업과 같은 자료)·걷기·위에서·돌리기·작업 도면
//   node tools/test_portal_plan.js      서버는 흉내라 실제 자료를 건드리지 않는다. SHOT=폴더 를 주면 화면 그림을 남긴다
'use strict';
const fs = require('fs'), path = require('path'), assert = require('assert'), { chromium } = require('playwright');
const ROOT = path.join(__dirname, '..'), SHOT = process.env.SHOT || '', KEY = 'TESTKEY_abcdefgh1234';
const CT = { html: 'text/html; charset=utf-8', js: 'text/javascript; charset=utf-8', css: 'text/css', svg: 'image/svg+xml', webp: 'image/webp', glb: 'model/gltf-binary', json: 'application/json' };
const room = [{ t: 'scale', x1: 0, y1: 0, x2: 400, y2: 0, mm: 4800 }, { t: 'room', name: '거실', pts: [[100, 100], [620, 100], [620, 480], [100, 480]] }], pic = n => 'https://jipjini.com/demo/' + n;
const plan = (o, list) => ({ ok: true, 고객: '시험', 현장: '시험', 진행률: 0, 공정: [], 포털: { 도면: { 목록: list || [Object.assign({ 도면ID: 'PL-1', 이름: '시험 도면', 측정됨: true, 그림: pic('plan-sample.svg'), 표시: room }, o)], 측정: null, 건물: null }, 서류: [], 계약예시: [], AS목록: [] } });
const BLANK = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAEElEQVR4nGP4DwYMEAoIAE/iC/VdFWHbAAAAAElFTkSuQmCC', 'base64'), drive = id => 'https://drive.google.com/thumbnail?id=' + (id + '_'.repeat(28)).slice(0, 28) + '&sz=w1200';
const W = (n, nm, more) => Object.assign({ 도면ID: 'PL-W' + n, 이름: nm, 그림: pic('work-0' + n + '.webp') }, more);
(async () => {
  let srv = null; const SB = 'https://pnqyysuyrovgnmrchrrg.supabase.co/storage/v1/object/sign/portal-plans/';
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), errs = [];
  async function open(reply, width, q) {
    const p = await b.newPage({ viewport: { width, height: 844 }, deviceScaleFactor: 1 }); p.asked = []; p.on('pageerror', e => errs.push(e.message));
    await p.route('**/*', r => { const u = new URL(r.request().url()), H = { 'access-control-allow-origin': '*' };
      if (u.host === 'script.google.com') { const t = u.searchParams.get('type'); p.asked.push(t + ':' + u.searchParams.get('k')); if (t === 'progress') return r.fulfill({ json: reply, headers: H }); if (t === 'portal_model') return r.fulfill({ json: { ok: true, 자료: fs.readFileSync(ROOT + '/demo/plan-sample.glb').toString('base64') }, headers: H }); return r.fulfill({ json: { ok: false }, headers: H }); }
      if (/^(lh3\.googleusercontent|drive\.google)\.com$/.test(u.host)) { const id = (/([\w-]{20,})/.exec(u.pathname + u.search) || [])[1] || '', cors = u.host[0] === 'l'; p.asked.push(u.host[0] + ':' + id); if (/^BLANK/.test(id)) return r.fulfill({ body: BLANK, contentType: 'image/png', headers: H }); if (/^GONE/.test(id) || (cors && /^NOCORS/.test(id))) return r.fulfill({ status: 403, body: '' }); return r.fulfill({ body: fs.readFileSync(ROOT + '/demo/work-01.webp'), contentType: 'image/webp', headers: cors ? H : {} }); }
      if (/supabase\.co$/.test(u.host) && srv) { H['access-control-allow-headers'] = '*'; if (u.pathname.endsWith('/jj-portal')) { let q = {}; try { q = r.request().postDataJSON() || {}; } catch (_e) {} if (r.request().method() === 'POST' && q.op !== 'plans') return r.fulfill({ json: { ok: false }, headers: H }); if (q.op) p.sent = q; return r.fulfill({ json: srv, headers: H }); } if (u.pathname.includes('/portal-plans/')) { const f = u.pathname.split('/').pop().replace('m.glb', 'plan-sample.glb'); return r.fulfill({ body: fs.readFileSync(ROOT + '/demo/' + f), contentType: CT[f.split('.').pop()], headers: H }); } }
      if (u.host !== 'jipjini.com') return r.abort(); let f = ROOT + decodeURIComponent(u.pathname); if (f.endsWith('/')) f += 'index.html'; if (!fs.existsSync(f)) return r.fulfill({ status: 404, body: '' }); r.fulfill({ body: fs.readFileSync(f), contentType: CT[f.split('.').pop()] || 'application/octet-stream', headers: H }); });
    await p.goto('https://jipjini.com/progress/?' + (q || 'k=' + KEY)); await p.waitForSelector('.plimg,.plsub'); return p;
  }
  const row = p => p.$$eval('.plsub button', L => L.map(x => x.textContent)), D3 = ['입체로 보기', '1인칭 걷기', '위에서', '왼쪽으로', '오른쪽으로'], shot = async (p, n) => { if (SHOT) await p.screenshot({ path: path.join(SHOT, n + '.png') }); };
  for (const w of [360, 1200]) {
    // 예시 화면: 단추 여섯, 입체·걷기·위에서·닫기, 작업 도면 넘기기·크게 보기
    let p = await open(null, w, 'demo=1'); assert.deepEqual(await row(p), D3.concat('작업 도면')); await p.click('[data-pl3d]'); await p.waitForSelector('#pl3dbox canvas', { timeout: 60000 });
    const c = await (await p.$('#pl3dbox canvas')).boundingBox(); await p.mouse.click(c.x + c.width * .32, c.y + c.height * .5); assert.match(await p.$eval('.pl3dcap', e => e.textContent), /㎡.*천장 높이/); await shot(p, w + '_입체');
    await p.click('[data-pltop]'); await p.click('[data-plrot="0.5"]'); await shot(p, w + '_위에서'); await p.click('[data-plmode]'); assert.equal(await p.$$eval('#pl3dbox button', L => L.filter(x => x.offsetParent).length), 4); await p.click('#pl3dbox button'); await shot(p, w + '_걷기'); await p.click('[data-pl3d]'); assert.equal(await p.$$eval('#pl3dbox canvas', L => L.length), 0);
    await p.click('[data-plwork]'); await p.waitForFunction(() => { const i = document.querySelector('#plwbox img'); return i && i.naturalWidth > 1000; }); await shot(p, w + '_작업도면'); await p.click('.plwn button:last-child'); await p.waitForSelector('#plwbox img'); assert.match(await p.$eval('#plwbox img', e => e.alt), /3 전기·조명/); assert.equal(await p.$eval('.plwn span', e => e.textContent), '2 / 2'); await p.click('#plwbox img'); assert.ok(await p.$('#lb.on')); assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), '가로로 넘침'); await p.close();
    // 고객 열쇠 통로로 받는 입체. 시작이 「위에서」여도 열림
    p = await open(plan({ 입체: true }), w); assert.deepEqual(await row(p), D3); await p.click('[data-pltop]'); await p.waitForSelector('#pl3dbox canvas', { timeout: 60000 }); assert.ok(p.asked.includes('portal_model:' + KEY)); await p.close();
    // 2026-12-28 서버(jj-portal op plans)가 준 목록이 화면 자료의 목록을 갈음한다: 1시간 주소의 그림·작업 도면·입체
    srv = { ok: true, 목록: [{ 도면ID: 'PL-1', 이름: '우리 집 도면', 그림: '', 표시: room, 측정됨: true, 입체: SB + 'm.glb?token=t' }, { 도면ID: 'F-1', 이름: '고객님이 보내신 도면', 그림: SB + 'plan-sample.svg?token=t', 표시: [] }, { 도면ID: 'W1', 이름: '작업도면 01 철거 (표식)', 그림: SB + 'work-01.webp?token=t', 표시: [] }] };
    p = await open(plan({}), w, 'k=' + KEY + '&pv=1&pvk=' + 'a'.repeat(24)); await p.waitForFunction(() => /작업 도면/.test((document.querySelector('.plsub') || {}).textContent)); assert.deepEqual(await row(p), D3.concat('작업 도면')); assert.deepEqual(p.sent, { op: 'plans', k: KEY, pv: 1, pvk: 'a'.repeat(24) });
    await p.waitForFunction(() => { const i = document.querySelector('.plimg img'); return i && i.naturalWidth > 100; }); assert.match(await p.$eval('#app', e => e.textContent), /고객님이 보내신 도면/); await shot(p, w + '_서버목록'); await p.click('[data-pl3d]'); await p.waitForSelector('#pl3dbox canvas', { timeout: 60000 }); assert.ok(!p.asked.some(x => /^portal_model|^[ld]:/.test(x))); await p.close(); srv = null;
    // 자료가 없으면 전과 같음(옛 입체 단추만, 새 화면 파일은 부르지 않음)
    p = await open(plan({}), w); assert.deepEqual(await row(p), D3); assert.equal(await p.$('.pl3d.md'), null); await p.close();
    // 표식 없는 그림은 단추도 그림도 나오지 않음. 편집기 공정 시트(방 표시 있음)는 작업 도면에 넣지 않음. 순서는 번호대로
    const base = { 도면ID: 'PL-1', 이름: '시험 도면', 측정됨: true, 그림: pic('plan-sample.svg'), 표시: room };
    p = await open(plan(null, [base, W(1, '작업도면 01 철거')]), w); assert.deepEqual(await row(p), D3); assert.ok(!(await p.$eval('#app', e => e.innerHTML)).includes('work-01.webp')); await p.close();
    p = await open(plan(null, [W(3, '작업도면 03 전기·조명 (표식)'), base, W(1, '작업도면 01 철거 (표식)'), W(2, '작업도면 02 설비', { 표시: room })]), w); assert.ok((await row(p)).includes('작업 도면')); await p.click('[data-plwork]'); assert.deepEqual(await p.$$eval('.plwt button', L => L.map(x => x.textContent)), ['철거', '전기·조명']); await p.close();
    // 도면 그림: 굽기 · 막히면 덮기 · 빈 그림과 못 여는 그림은 까닭 한 줄. 고객이 보낸 그림(방 표시 없음)은 탭 뒤에 숨기지 않고 평면 아래에
    const pics = async (id) => { const q = await open(plan(null, [{ 도면ID: 'PL-9', 이름: '고객님이 보내신 도면', 그림: drive(id) }, base]), w); await q.waitForFunction(() => [...document.querySelectorAll('.plimg')].every(e => e.classList.contains('no') || (e.querySelector('img') || {}).naturalWidth), null, { timeout: 20000 }); return q; }, last = q => q.$$eval('.plimg', L => { const e = L[L.length - 1], i = e.querySelector('img'); return { no: e.classList.contains('no'), t: e.textContent, src: i ? i.src.slice(0, 5) : '', over: !!e.querySelector('.jjwm-over') }; });
    p = await pics('GOOD'); assert.equal(await p.$$eval('.plimg', L => L.length), 2); assert.equal(await p.$('.pltabs'), null); assert.ok(await p.$('.plv svg [data-jjwm]')); let z = await last(p); assert.ok(z.src === 'blob:' && !z.over, JSON.stringify(z)); await shot(p, w + '_고객도면'); await p.click('.plimg:last-of-type .zoom'); assert.match(await p.$eval('#lb img', e => e.src), /^blob:/); assert.equal(await p.$('#lb .jjwm-over'), null); await p.close();
    p = await pics('NOCORS'); z = await last(p); assert.ok(z.src === 'https' && z.over, JSON.stringify(z)); await p.close(); p = await pics('BLANK'); z = await last(p); assert.ok(z.no && /올라오지 않았습니다/.test(z.t) && !/직원/.test(z.t), JSON.stringify(z)); await p.close(); p = await pics('GONE'); z = await last(p); assert.ok(z.no && /열지 못했습니다/.test(z.t), JSON.stringify(z)); await p.close();
    // 치수 보기 · 시공 사진
    p = await open(plan(null, [base]), w); const N = () => p.$$eval('.plv text', L => L.length), n0 = await N(); await p.click('[data-pldim]'); assert.ok(await N() > n0); await p.click('[data-pldim]'); assert.equal(await N(), n0); await p.waitForSelector('.pfg a'); assert.equal(await p.$$eval('.pfg a', L => L.length), 4); assert.match(await p.$eval('.pfm', e => e.textContent), /더 보기 \d+곳 \d+장/); assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth)); await p.close();
    // 작업 도면만 있을 때
    p = await open(plan(null, [W(1, '작업도면 01 철거 (표식)')]), w); assert.deepEqual(await row(p), ['작업 도면']); await p.close();
  }
  assert.deepEqual(errs, []); await b.close(); console.log('고객 페이지 도면 단추 시험 통과');
})().catch(e => { console.error(e); process.exit(1); });
