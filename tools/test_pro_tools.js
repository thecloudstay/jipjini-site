// 현장 도구(/pro/) 화면 시험 — 휴대폰(390)·컴퓨터(1280)에서 다섯 도구를 실제로 눌러 본다. 서버 호출(등록 확인)은 흉내.
//   node tools/test_pro_tools.js     SHOT=폴더 를 주면 화면 그림을 남긴다.
'use strict';
const fs = require('fs'), path = require('path'), http = require('http');
let chromium; try { chromium = require('playwright').chromium; } catch (_e) { try { chromium = require('/opt/npm-tools/node_modules/playwright').chromium; } catch (_e2) { console.log('플레이라이트가 없어 건너뜁니다'); process.exit(0); } }
const ROOT = path.join(__dirname, '..'), SHOT = process.env.SHOT || '';
const CT = { html: 'text/html; charset=utf-8', js: 'application/javascript; charset=utf-8', css: 'text/css; charset=utf-8', json: 'application/json; charset=utf-8', png: 'image/png', ico: 'image/x-icon' };
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAgAAAAGCAIAAABxZ0isAAAAFUlEQVR4nGNkYPjPgA0wYRUdtBIAWvIBC+1DBGAAAAAASUVORK5CYII=', 'base64');
const fails = []; let checks = 0;
function ok(cond, name) { checks++; if (!cond) { fails.push(name); console.log('  실패: ' + name); } }

(async () => {
  const srv = http.createServer((q, s) => {
    let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html';
    const f = path.join(ROOT, p); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { s.writeHead(404); return s.end('없음'); }
    s.writeHead(200, { 'Content-Type': CT[path.extname(f).slice(1)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(s);
  }).listen(0);
  const base = 'http://127.0.0.1:' + srv.address().port;
  const browser = await chromium.launch();
  for (const [name, vw, vh] of [['phone', 390, 844], ['desk', 1280, 900]]) {
    const ctx = await browser.newContext({ viewport: { width: vw, height: vh }, deviceScaleFactor: 2, acceptDownloads: true, locale: 'ko-KR', timezoneId: 'Asia/Seoul', permissions: ['clipboard-read', 'clipboard-write'] });
    const page = await ctx.newPage(), errs = [];
    page.on('pageerror', e => errs.push(String(e)));
    page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource|net::ERR/.test(m.text())) errs.push(m.text()); });
    await page.route(/googletagmanager|google-analytics/, r => r.abort());
    await page.route(/supabase\.co\/rest\/v1\/rpc\/pro_badge_check/, r => { const c = JSON.parse(r.request().postData() || '{}').p_code; r.fulfill({ contentType: 'application/json', body: JSON.stringify(c === 'JJ-26-001' ? { found: true, code: c, role: '현장관리자', name: '홍○동', trade: '현장관리', region: '서울·경기', since: '2026년 12월', status: '등록' } : { found: false }) }); });
    const open = async (p) => { await page.goto(base + p, { waitUntil: 'networkidle' }); await page.evaluate(() => document.fonts.ready); };
    const fit = async (label) => ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1), name + ' ' + label + ' 가로 넘침 없음');
    const shot = async (label, full) => { if (SHOT) await page.screenshot({ path: path.join(SHOT, name + '-' + label + '.png'), fullPage: !!full }); };
    const dl = async (sel) => { const [d] = await Promise.all([page.waitForEvent('download', { timeout: 8000 }).catch(() => null), page.click(sel)]); return d ? { name: d.suggestedFilename(), file: await d.path() } : null; };
    console.log('[' + name + ' ' + vw + ']');

    await open('/pro/');
    ok(await page.locator('.list li').count() === 5, name + ' 대문 도구 5개'); ok(/47개/.test(await page.locator('.kpi').innerText()), name + ' 대문 숫자'); await fit('대문'); await shot('hub', true);
    for (const h of await page.locator('.list a, .tabs a, .cta a').evaluateAll(a => a.map(x => x.getAttribute('href')))) { const r = await page.request.get(new URL(h, base + '/pro/').href); ok(r.status() === 200, name + ' 대문 연결 ' + h); }

    await open('/pro/daily/');
    await page.fill('#site', '가양 시험아파트 34평'); await page.click('#blocks [data-b=wood]'); await page.click('#blocks [data-b=elec]');
    await page.click('#crew [data-b=wood][data-d="1"]'); await page.click('#crew [data-b=wood][data-d="1"]');
    await page.fill('#done', '거실 천장 석고보드 2겹'); await page.fill('#next', '문틀 3곳 설치'); await page.fill('#need', '우레탄폼 5개');
    ok(await page.locator('#checks li').count() >= 6, name + ' 일보 검수 포인트'); await page.check('#checks input >> nth=0'); await page.check('#c1');
    const pv = await page.locator('#pv').innerText();
    ok(/출역: 4명 \(전기 배선 1, 목공·문 3\)/.test(pv) && /한 일: 거실 천장/.test(pv) && /검수: 1\//.test(pv) && /전기 ○ · 수도 ×/.test(pv), name + ' 일보 글');
    await page.click('#copy'); ok(/\[작업일보\]/.test(await page.evaluate(() => navigator.clipboard.readText())), name + ' 일보 복사');
    ok(await page.locator('#log tbody tr td.n').first().innerText() === '4', name + ' 일보 공수 누계');
    const d1 = await dl('#png'); ok(d1 && /jakeop-ilbo-.*\.png/.test(d1.name) && fs.statSync(d1.file).size > 20000, name + ' 일보 그림 저장'); if (d1 && SHOT) fs.copyFileSync(d1.file, path.join(SHOT, name + '-daily-out.png'));
    await fit('일보'); await shot('daily', true);

    await open('/pro/photo/');
    for (let i = 0; i < 4; i++) { await page.setInputFiles('#cuts input[data-i="' + i + '"]', { name: 'p' + i + '.png', mimeType: 'image/png', buffer: PNG }); await page.waitForSelector('#p' + i + '.has'); await page.fill('#cuts input[data-c="' + i + '"]', ['욕실 바닥 방수 2회', '벽 아래 300 올림', '배수구 둘레 보강', 'TV 벽 합판 보강'][i]); }
    await page.fill('#what', '욕실 방수'); ok(await page.locator('#big').innerText() === '4 / 4컷', name + ' 사진 4컷');
    const d2 = await dl('#png'); ok(d2 && /sajin-daeji-.*\.png/.test(d2.name) && fs.statSync(d2.file).size > 20000, name + ' 사진대지 저장'); if (d2 && SHOT) fs.copyFileSync(d2.file, path.join(SHOT, name + '-photo-out.png'));
    await page.click('#lay [data-n="6"]'); ok(await page.locator('#cuts .cut').count() === 6, name + ' 사진 6컷 바꾸기'); await fit('사진대지'); await shot('photo', true);

    await open('/pro/plan/?start=2027-01-04');
    await page.waitForFunction(() => window.JJPlan);
    const a = await page.evaluate(() => window.JJPlan); console.log('  공정표 30평대 올수리:', JSON.stringify(a), await page.locator('#big').innerText(), await page.locator('#span').innerText());
    ok(a.rows === 14 && a.total >= 22 && a.total <= 35, name + ' 공정표 기간'); ok(await page.locator('#lead tbody tr').count() === 13, name + ' 주문 마감 13개');
    const dates = await page.evaluate(() => [].map.call(document.querySelectorAll('.gr .nm small'), x => x.textContent)); ok(!dates.some(t => /\(일\)/.test(t)), name + ' 일요일 작업 없음');
    await page.click('#pick [data-b=sash]'); const b = await page.evaluate(() => window.JJPlan); ok(b.rows === 13 && b.total <= a.total, name + ' 창호 빼기');
    await page.click('#size [data-v="2"]'); const c = await page.evaluate(() => window.JJPlan); ok(c.total > b.total, name + ' 40평대 늘어남');
    await page.click('.gr >> nth=2 >> summary'); await page.click('.gr >> nth=2 >> [data-a="s+"]'); const e = await page.evaluate(() => window.JJPlan); ok(e.total >= c.total, name + ' 하루 늦추기');
    await page.click('#copy'); ok(/\[공정표\]/.test(await page.evaluate(() => navigator.clipboard.readText())), name + ' 공정표 복사');
    const d3 = await dl('#ics'); ok(d3 && /BEGIN:VEVENT/.test(fs.readFileSync(d3.file, 'utf8')), name + ' 달력 파일');
    await open('/pro/plan/?start=' + new Date(Date.now() + 5 * 864e5).toISOString().slice(0, 10)); await page.waitForFunction(() => window.JJPlan);
    ok((await page.evaluate(() => window.JJPlan)).late >= 1 && await page.locator('#warn').isVisible(), name + ' 닷새 뒤 착공이면 주문 늦음 경고'); await fit('공정표'); await shot('plan-late');
    await open('/pro/plan/?start=2027-01-04'); await page.waitForFunction(() => window.JJPlan); await shot('plan', true);

    await open('/pro/terms/');
    ok(await page.locator('.terms li').count() === 107, name + ' 용어 107개'); await page.fill('#q', '덧방'); await page.waitForTimeout(400);
    ok(await page.locator('.terms li:visible').count() >= 1 && /덧방/.test(await page.locator('#cnt').innerText()), name + ' 용어 찾기');
    await page.fill('#q', '없는말없는말'); await page.waitForTimeout(400); ok(await page.locator('#none').isVisible(), name + ' 용어 없음 안내'); await page.fill('#q', ''); await page.waitForTimeout(400); await fit('용어'); await shot('terms');

    await open('/pro/check/?c=JJ-26-001'); await page.waitForSelector('.badge .st.ok'); ok(/홍○동/.test(await page.locator('#out').innerText()), name + ' 등록 확인 있음'); await shot('check');
    await page.fill('#code', 'JJ-26-999'); await page.click('#go'); await page.waitForSelector('.badge .st.no'); ok(/등록되지 않은/.test(await page.locator('#out').innerText()), name + ' 등록 확인 없음');
    await page.fill('#code', 'abc'); await page.click('#go'); ok(/번호 모양/.test(await page.locator('#out').innerText()), name + ' 번호 모양 안내'); await fit('등록 확인');

    ok(errs.length === 0, name + ' 화면 오류 없음 ' + errs.slice(0, 3).join(' | '));
    await ctx.close();
  }
  await browser.close(); srv.close();
  console.log('\n확인 ' + checks + '개 · 실패 ' + fails.length + '개'); if (fails.length) { console.log(fails.join('\n')); process.exit(1); }
})().catch(e => { console.error(e); process.exit(1); });
