// 전면 개편 전수 시험 (2026-12-31)   node tools/test_site_renew.js   (ONLY=글자 로 쪽을 거름, SHOT=폴더)
//   공개 쪽 전부를 1440·820·390 세 너비로 열어 ① 화면 오류 ② 옆 넘침 ③ 공통 머리·꼬리 ④ 견적 의뢰로 가는 길 ⑤ 깨진 안쪽 링크를 본다.
//   이어서 길 시험: 넘김 쪽, 시공 사진 → 의뢰서 메모, 고른 단지 이어가기, 크리스마스 띠가 1월 1일에 사라지는지.
//   바깥 주소는 모두 막는다. 의뢰서는 열기만 하고 아무것도 보내지 않는다.
'use strict';
const fs = require('fs'), path = require('path'), http = require('http'), cp = require('child_process');
let chromium; try { chromium = require('playwright').chromium; } catch (_e) { try { chromium = require('/opt/npm-tools/node_modules/playwright').chromium; } catch (_e2) { console.log('플레이라이트가 없어 건너뜁니다.'); process.exit(0); } }
const ROOT = path.join(__dirname, '..');
const CT = { html: 'text/html; charset=utf-8', js: 'application/javascript; charset=utf-8', css: 'text/css; charset=utf-8', json: 'application/json; charset=utf-8', svg: 'image/svg+xml', webp: 'image/webp', jpg: 'image/jpeg', png: 'image/png' };
// 손대지 않는 화면(숙소·현장·고객 개인 화면)과 넘김 쪽은 머리·견적 길 검사에서 뺀다
const OFF = /^(console|admin|os|kiosk|checkin|freeota|stay|sojt|crew|wage|work|progress|measure|story|tools|blog-draft|genie-plan|s|dl|assets|supabase|docs|mk|art|netlify|cloudflare|apps-script|node_modules)\//;
const OWN = new Set(['quote.html', 'client-input.html', 'schedule.html', 'sign.html', 'contract.html', 'payment.html', 'doc.html', 'order.html', 'data-price-print.html']);
const NOQ = /^(req\/|request\.html|404\.html|privacy\.html|pm\/)/;       // 견적 띠를 두지 않기로 한 쪽
const all = cp.execSync('git ls-files -z "*.html"', { cwd: ROOT, maxBuffer: 1 << 28 }).toString().split('\0').filter(Boolean);
let pages = all.filter(f => !f.startsWith('apt/') && !OFF.test(f) && !OWN.has(f) && !f.startsWith('naver'));
pages.push(...all.filter(f => /^apt\/(index\.html|A10019837\/)/.test(f)).slice(0, 4));      // 단지 쪽 표본
if (process.env.ONLY) pages = pages.filter(f => f.includes(process.env.ONLY));
let bad = 0; const fails = [], ok = (c, t, x) => { if (!c) { bad++; fails.push(t + (x == null ? '' : ' → ' + JSON.stringify(x).slice(0, 300))); } if (!c || process.env.V) console.log((c ? '맞음 ' : '틀림 ') + t + (c || x == null ? '' : ' → ' + JSON.stringify(x).slice(0, 300))); };
const exists = p => { const f = path.join(ROOT, decodeURIComponent(p)); try { const st = fs.statSync(f); return st.isDirectory() ? fs.existsSync(path.join(f, 'index.html')) : true; } catch (e) { return false; } };

(async () => {
  const srv = http.createServer((q, r) => { let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html'; const f = path.join(ROOT, p); if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'Content-Type': CT[f.split('.').pop()] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
  await new Promise(k => srv.listen(0, '127.0.0.1', k)); const B = 'http://127.0.0.1:' + srv.address().port, host = new URL(B).host;
  const b = await chromium.launch({ args: ['--no-proxy-server', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'] });
  const ctx = async (w, h, init) => { const c = await b.newContext({ viewport: { width: w, height: h }, locale: 'ko-KR' }); if (init) await c.addInitScript(init); await c.route('**/*', t => new URL(t.request().url()).host === host ? t.continue() : t.abort()); return c; };
  const stat = { 쪽: pages.length, 연쪽: 0, 오류: 0, 넘침: 0, 머리없음: 0, 견적길없음: 0, 본문견적없음: 0, 깨진링크: 0, 본링크: 0, 없는자리표: 0, 본자리표: 0 }, seen = new Map(), anch = new Map();
  const CORE = ['index.html', 'workflow.html', 'cad.html', 'sketchup.html', 'portfolio/index.html', 'pricing.html', 'cases/index.html', 'faq.html', 'showroom.html', 'about.html', 'apt.html'];
  // 다른 쪽의 자리표(#이름)는 그 쪽 파일에 id 나 name 으로 적혀 있는지 본다
  const hasId = (pa, id) => { if (/^\/portfolio\/(index\.html)?$/.test(pa)) { try { return JSON.parse(fs.readFileSync(path.join(ROOT, 'portfolio/data.json'), 'utf8')).some(x => x.id === id); } catch (e) { return false; } }   // 시공 사진의 #현장번호 는 그 현장 사진 창을 연다
    let f = path.join(ROOT, decodeURIComponent(pa)); try { if (fs.statSync(f).isDirectory()) f = path.join(f, 'index.html'); const t = fs.readFileSync(f, 'utf8'); return t.includes('id="' + id + '"') || t.includes("id='" + id + "'") || t.includes('name="' + id + '"') || t.includes('id=' + id + ' ') || t.includes('id=' + id + '>'); } catch (e) { return false; } };

  for (const [w, h] of process.env.FLOW ? [] : [[1440, 900], [820, 1180], [390, 844]]) {
    const c = await ctx(w, h); let i = 0;
    await Promise.all(Array.from({ length: 6 }, async () => {
      while (i < pages.length) {
        const f = pages[i++], p = await c.newPage(), errs = []; p.on('pageerror', e => errs.push(e.message));
        try {
          const src = fs.readFileSync(path.join(ROOT, f), 'utf8'), stub = /http-equiv="refresh"/.test(src.slice(0, 3000));
          if (stub) { await p.close(); continue; }
          await p.goto(B + '/' + f.replace(/index\.html$/, ''), { waitUntil: 'load', timeout: 30000 }); await p.waitForTimeout(350); stat.연쪽++;
          const r = await p.evaluate(() => ({ over: document.documentElement.scrollWidth - innerWidth, head: !!document.querySelector('header.jjh'), foot: !!document.querySelector('footer.jjf'), olds: document.querySelectorAll('.jj-map, header.top, header.jjtop, footer.foot, footer.jjfoot').length,
            req: [].some.call(document.querySelectorAll('a[href]'), a => /\/req\/(\?|#|$)/.test(a.href)), inreq: [].some.call(document.querySelectorAll('a[href]'), a => (/\/req\/(\?|#|$)/.test(a.href) || /^https:\/\/jipjini\.com\/(req\/|request\.html)/.test(a.href)) && !a.closest('.jjh, .jjc, .jjf')),   // 자동 생성 글 쪽은 운영 주소(jipjini.com)로 적는다
            hash: [].map.call(document.querySelectorAll('a[href*="#"]'), a => { try { const u = new URL(a.href); return u.host === location.host && u.hash.length > 1 ? [u.pathname, decodeURIComponent(u.hash.slice(1)), u.pathname === location.pathname ? !!(document.getElementById(decodeURIComponent(u.hash.slice(1))) || document.getElementsByName(decodeURIComponent(u.hash.slice(1))).length) : null] : null; } catch (e) { return null; } }).filter(Boolean), links: [].map.call(document.querySelectorAll('a[href], link[rel=stylesheet][href], script[src], img[src]'), a => a.href || a.src) }));
          if (errs.length) { stat.오류++; ok(false, f + ' ' + w + ' 화면 오류', errs.slice(0, 2)); }
          if (r.over > 1) { stat.넘침++; ok(false, f + ' ' + w + ' 옆으로 넘침', r.over); }
          if (w === 1440) {
            const need = !/^req\/|^request\.html|^data-price-print/.test(f);
            if (f.startsWith('apt/') && !r.head) stat.단지쪽_옛머리 = (stat.단지쪽_옛머리 || 0) + 1;      // 단지 쪽은 apt_pages.py 가 다음에 다시 만들 때 새 머리로 바뀐다(3만 쪽이라 여기서는 올리지 않음)
            else if (need && (!r.head || !r.foot || r.olds)) { stat.머리없음++; ok(false, f + ' 공통 머리·꼬리', { 머리: r.head, 꼬리: r.foot, 옛것: r.olds }); }
            if (!NOQ.test(f) && !r.req) { stat.견적길없음++; ok(false, f + ' 견적 의뢰로 가는 길이 없다'); }
            if (CORE.includes(f) && !r.inreq) { stat.본문견적없음++; ok(false, f + ' 본문 안에 견적 단추가 없다(머리·꼬리 것만 있음)'); }
            for (const [pa, id, okk] of r.hash) { if (/^\/(console|admin|os|ir|stay|freeota)\//.test(pa)) continue; const k = pa + '#' + id; if (anch.has(k)) continue; anch.set(k, [okk === null ? hasId(pa, id) : okk, f]); }
            for (const u0 of r.links) { let u; try { u = new URL(u0); } catch (e) { continue; } if (u.host !== host) continue; const k = u.pathname; if (!seen.has(k)) seen.set(k, [exists(k), f]); }
          }
        } catch (e) { stat.오류++; ok(false, f + ' ' + w + ' 열기 실패', e.message.slice(0, 120)); }
        await p.close();
      }
    }));
    await c.close(); console.log('너비 ' + w + ' 끝');
  }
  stat.본자리표 = anch.size; for (const [k, [okk, from]] of anch) if (!okk) { stat.없는자리표++; ok(false, '없는 자리표 ' + k, from); }
  stat.본링크 = seen.size; for (const [k, [okk, from]] of seen) if (!okk) { stat.깨진링크++; ok(false, '깨진 안쪽 링크 ' + k, from); }

  // ── 길 시험 ──
  if (!process.env.ONLY || process.env.FLOW) {
    const c = await ctx(1280, 900), p = await c.newPage(), errs = []; p.on('pageerror', e => errs.push(e.message));
    for (const [from, to] of [['classic.html', /\/$/], ['how-we-work.html', /\/workflow\.html$/], ['qty.html', /\/cad\.html$/], ['plans/', /\/cad\.html$/], ['request.html?apt=A1&t=84', /\/req\/\?apt=A1&t=84$/], ['client-input.html', /\/req\/$/]]) {
      await p.goto(B + '/' + from, { waitUntil: 'load' }); try { await p.waitForURL(to, { timeout: 5000 }); ok(true, from + ' 넘김'); } catch (e) { ok(false, from + ' 가 넘어가지 않는다', p.url()); }
      const s = fs.readFileSync(path.join(ROOT, from.split('?')[0].replace(/\/$/, '/index.html')), 'utf8'); if (!/^request|^client/.test(from)) ok(/rel="canonical"/.test(s) && !/noindex/.test(s), from + ' 표준 주소만 있고 색인 막음은 없다');
    }
    const sm = fs.readFileSync(path.join(ROOT, 'sitemap.xml'), 'utf8'); for (const x of ['classic.html', 'how-we-work.html', 'qty.html', 'plans/']) ok(!sm.includes('<loc>https://jipjini.com/' + x + '</loc>'), '사이트 지도에 넘긴 쪽 ' + x + ' 이 없다');
    for (const x of ['workflow.html', 'cad.html', 'sketchup.html', 'portfolio/', 'pricing.html', 'apt.html']) ok(sm.includes('<loc>https://jipjini.com/' + x + '</loc>'), '사이트 지도에 ' + x);
    // 메뉴는 다섯 개, 어디서나 같다
    for (const f of ['', 'pricing.html', 'cases/', 'py/32py.html', 'sketchup.html', 'portfolio/']) { await p.goto(B + '/' + f, { waitUntil: 'load' }); const m = await p.evaluate(() => [].map.call(document.querySelectorAll('.jjh-n a'), a => a.textContent.trim())); ok(m.length === 5 && m.join('|') === '인테리어|우리 집 평면도|스케치업|시공 사진|비용', (f || '첫 화면') + ' 메뉴 다섯 개', m); }
    // 시공 사진 → 「이런 느낌으로 우리 집 견적 받기」 → 의뢰서 메모
    await p.goto(B + '/portfolio/', { waitUntil: 'load' }); await p.waitForSelector('#g .c'); const nm = await p.evaluate(() => document.querySelector('#g .c .n').firstChild.textContent);
    await p.click('#g .c >> nth=0'); await p.waitForSelector('#lb.on'); const href = await p.getAttribute('#lbQ', 'href'); ok(href === '../req/?ref=' + encodeURIComponent(nm), '사진을 열면 견적 단추에 현장 이름', { href, nm });
    await p.click('#lbQ'); await p.waitForURL(/\/req\/\?ref=/);
    // 의뢰서 틀(알파인)은 바깥에서 받아 오므로 여기서는 막혀 있다 → 의뢰서의 처음 준비 함수(init)를 직접 불러 메모에 무엇이 적히는지 본다. 보내기는 하지 않는다
    const memo = await p.evaluate(() => { const a = formApp(); a.$watch = function () {}; a.$nextTick = function (f) { if (f) f(); }; a.$refs = {}; a.$el = document.body; try { a.init(); } catch (e) {} return a.data.memo; });
    ok(memo.indexOf('[시공 사진에서 신청] 「' + nm + '」') === 0, '의뢰서 메모에 보던 현장 이름', memo);
    ok(await p.evaluate(() => !document.querySelector('.jjc')), '의뢰서 안에는 견적 띠가 없다');
    // 고른 단지가 따라간다 · 지우면 안 따라간다
    await p.goto(B + '/cad-guide.html?apt=A10019996&n=' + encodeURIComponent('검단에코비스타') + '&t=84A', { waitUntil: 'load' }); await p.goto(B + '/faq.html', { waitUntil: 'load' });
    await p.waitForFunction(() => /apt=A10019996/.test(document.querySelector('.jjc-go').href)); ok(/t=84A/.test(await p.getAttribute('.jjc-go', 'href')), '고른 단지·평형이 다른 쪽의 견적 단추에 실린다'); ok(/검단에코비스타 84A/.test(await p.textContent('.jjc-pick')), '고른 집 이름이 견적 띠에 보인다');
    await p.evaluate(() => JJPick.clear()); await p.reload({ waitUntil: 'load' }); ok(!/apt=/.test(await p.getAttribute('.jjc-go', 'href')), '기억을 지우면 실리지 않는다');
    await p.goto(B + '/faq.html?apt=%3Cscript%3E&n=x', { waitUntil: 'load' }); ok(await p.evaluate(() => !JJPick.get()), '이상한 단지 번호는 기억하지 않는다');
    // 예시 상태: 첫 화면을 처음 열어 초록 단추를 눌러도 의뢰서에 예시 단지가 실리지 않고 기억되지도 않는다
    await p.evaluate(() => JJPick.clear()); await p.goto(B + '/', { waitUntil: 'load' }); await p.waitForSelector('#f1-plan svg'); await p.waitForFunction(() => document.getElementById('f1-rtag').textContent === '예시');
    ok((await p.getAttribute('#f1-a2', 'href')) === 'req/', '예시 상태의 초록 단추에 단지가 없다', await p.getAttribute('#f1-a2', 'href'));
    await p.click('#f1-a2'); await p.waitForURL(/\/req\//); ok(!/apt=|[?&]n=/.test(p.url()) && await p.evaluate(() => localStorage.getItem('jj_pick') === null), '예시 상태로 의뢰서에 가도 주소·기억에 단지가 없다', p.url());
    const memo0 = await p.evaluate(() => { const a = formApp(); a.$watch = function () {}; a.$nextTick = function (f) { if (f) f(); }; a.$refs = {}; a.$el = document.body; try { a.init(); } catch (e) {} return a.data.memo || ''; }); ok(!/송도|고른 단지/.test(memo0), '예시 상태로 간 의뢰서 메모에 단지가 없다', memo0);
    await p.goto(B + '/', { waitUntil: 'load' }); await p.waitForSelector('#f1-plan svg'); const exh = await p.getAttribute('#f1-a1', 'href'); await p.goto(B + '/' + exh, { waitUntil: 'load' }); ok(await p.evaluate(() => localStorage.getItem('jj_pick') === null), '예시 도면을 열어 봐도 기억하지 않는다');
    // 되살린 길: 지도에서 찾기
    await p.goto(B + '/cad.html', { waitUntil: 'load' }); ok(await p.locator('a[href="apt.html"]').count() >= 1, '평면도 쪽에서 지도 찾기로 갈 수 있다');
    await p.goto(B + '/apt.html', { waitUntil: 'load' }); ok(/apt\.html$/.test(p.url()) && await p.locator('header.jjh').count() === 1, '지도에서 찾기 쪽이 살아 있다');
    await p.goto(B + '/pricing.html', { waitUntil: 'load' }); const fee = async v => { await p.fill('#scTotal', String(v)); return p.textContent('#scCodi'); };
    ok(await fee(400) === '750,000 원' && await fee(500) === '750,000 원' && await fee(501) === '551,100 원' && await fee(5000) === '2,500,000 원' && await fee(-5) === '-' && await fee('') === '-', '비용 계산기: 최소 75만, 음수·빈칸은 비움');
    ok(/cad\.html\?apt=\{code\}/.test(fs.readFileSync(path.join(ROOT, 'tools/apt_pages.py'), 'utf8')) && !/첫 화면 계산기에서 공사 빼 보기/.test(fs.readFileSync(path.join(ROOT, 'tools/apt_pages.py'), 'utf8')), '단지 쪽 틀의 둘째 단추가 평면도 쪽으로 간다');
    ok(!errs.length, '길 시험 화면 오류 없음', errs); await c.close();
    // 휴대전화(390): 상담 도우미 단추가 견적 단추 글자를 가리지 않고, 사진 창이 열리면 숨는다
    { const c3 = await ctx(390, 844), p3 = await c3.newPage(); const hit = sel => p3.evaluate(sel => { const b = document.getElementById('jjc-btn'), t = document.querySelector(sel); if (!b || !t) return 'none'; t.scrollIntoView({ block: 'end' }); const r = b.getBoundingClientRect(), g = document.createRange(); g.selectNodeContents(t); const q = g.getBoundingClientRect(); return getComputedStyle(b).display !== 'none' && !(r.right <= q.left || r.left >= q.right || r.bottom <= q.top || r.top >= q.bottom); }, sel);
      await p3.goto(B + '/', { waitUntil: 'load' }); await p3.waitForSelector('#jjc-btn'); await p3.waitForSelector('#f1-plan svg');
      for (const sel of ['#f1-a2 span', '#f1-a1 span', '.jjc-go']) ok((await hit(sel)) === false, '390: 상담 단추가 ' + sel + ' 글자를 가리지 않는다');
      const bs = await p3.evaluate(() => { const b = document.getElementById('jjc-btn'), cs = getComputedStyle(b), r = b.getBoundingClientRect(); return { 반지름: parseFloat(cs.borderRadius), 너비: r.width }; }); ok(bs.반지름 <= 4 && bs.너비 <= 48, '390: 상담 단추는 알약이 아니고 작다', bs);
      await p3.goto(B + '/portfolio/', { waitUntil: 'load' }); await p3.waitForSelector('#g .c'); await p3.waitForSelector('#jjc-btn'); await p3.click('#g .c >> nth=0'); await p3.waitForSelector('#lb.on');
      ok(await p3.evaluate(() => getComputedStyle(document.getElementById('jjc-btn')).display === 'none'), '390: 사진 창이 열리면 상담 단추가 숨는다'); ok(await p3.locator('#lbQ').isVisible(), '390: 사진 창의 견적 단추가 보인다'); await c3.close(); }
    // 크리스마스 띠: 12월 31일에는 보이고 1월 1일 0시(한국)부터 없다
    for (const [t, want] of [['2026-12-31T23:59:00+09:00', 1], ['2027-01-01T00:00:01+09:00', 0]]) { const c2 = await ctx(1280, 900, 'Date.now = () => ' + Date.parse(t) + ';'), p2 = await c2.newPage(); await p2.goto(B + '/', { waitUntil: 'load' }); ok(await p2.locator('#xmStrip').count() === want, '크리스마스 띠 ' + t.slice(0, 10) + (want ? ' 보임' : ' 없음')); await c2.close(); }
    // 글: 계약 건수·계약률, 부가세 포함 표기가 공개 쪽에 없다
    for (const f of pages) { const s = fs.readFileSync(path.join(ROOT, f), 'utf8').replace(/<script[\s\S]*?<\/script>/g, '').replace(/<[^>]+>/g, ' '); const m = s.match(/계약 ?\d+ ?건|계약률|계약 건수|부가세\s*(10\s*%)?\s*(를\s*)?포함|VAT ?포함|1만 단지 지도/); if (m && !/부가세 포함 여부/.test(s.slice(m.index - 5, m.index + 12))) ok(false, f + ' 금지 표현', m[0]); }
  }
  await b.close(); srv.close();
  console.log('\n' + JSON.stringify(stat)); console.log(bad ? '\n틀림 ' + bad + '\n' + fails.slice(0, 60).join('\n') : '\n모두 맞음'); process.exit(bad ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
