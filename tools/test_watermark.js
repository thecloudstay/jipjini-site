// 도면 표식(assets/watermark.js) 시험 (2026-12-28) — node tools/test_watermark.js   (그림 시험은 플레이라이트가 있을 때만)
//   글에 이름·전화·동호수가 못 들어가는지, 그림·도형·입체·인쇄·캐드 파일에 글이 실제로 들어 있는지(화소를 세어) 본다. SHOT=폴더 를 주면 그림을 남긴다.
'use strict';
const fs = require('fs'), path = require('path'), http = require('http'), os = require('os'), ROOT = path.join(__dirname, '..'), SHOT = process.env.SHOT || '', rd = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
let fail = 0; const t = (n, c, m) => { if (!c) fail++; console.log((c ? '통과: ' : '실패: ') + n + (m ? ' — ' + m : '')); };
global.window = global; require(ROOT + '/assets/watermark.js'); const M = global.JJMark;
t('번호가 없으면 이름만', M.text() === '집지니 jipjini.com', M.text());
t('번호가 있으면 번호와 날짜', /^집지니 jipjini\.com · Q-20261228-101500 · \d{4}-\d\d-\d\d$/.test(M.text({ id: 'Q-20261228-101500' })));
for (const v of ['홍길동', '010-1234-5678', '01012345678', '101-1001', '101동 1001호', 'a@b.co', '<b>1</b>', 'abc']) t('번호가 아닌 것은 버림: ' + v, M.text({ id: v }) === '집지니 jipjini.com');
const sv = M.addSvg('<svg viewBox="0 0 900 600"><rect width="100%" height="100%" fill="url(#jj12w)" pointer-events="none"/></svg>');
t('도형 그림: 넣고, 옛 무늬를 걷고, 두 번 넣지 않음', /data-jjwm/.test(sv) && !/url\(#jj/.test(sv) && M.addSvg(sv) === sv);
t('주소 값으로 끄는 길이 없음', !/location|URLSearchParams|localStorage/.test(rd('assets/watermark.js')));
// 나가는 자리마다 표식을 부르는지 — 새로 고치다 빠뜨리면 여기서 걸린다
for (const [f, re] of [['assets/cad_editor.js', /JJMark\.canvas\(g, 0, 0, c\.width, c\.height\); var url/], ['assets/plan_style.js', /root\.JJMark\.svg/], ['assets/plan_api.js', /\.then\(marked\)/], ['assets/plan3d.js', /MK\.draw\(\)/], ['assets/sian/view.js', /MK\.draw\(\)/], ['assets/kitchen_plan.js', /JJMark\.pageHtml/], ['assets/cad_io.js', /JJ-MARK/], ['progress/index.html', /JJMark\.addSvg/], ['work/index.html', /JJMark\.img/], ['quote.html', /JJMark\.page/], ['supabase/functions/jj-plan/deps.js', /watermark\.js/]]) t('부르는 자리: ' + f, re.test(rd(f)));
// 누리집에 올려 둔 도면·입체·완성 그림: 구울 때 남긴 꼬리표가 있는지. 새 그림은 python3 tools/render/watermark.py <그림> 으로 굽고 여기 걸리지 않게 한다
const PIC = ['ex-plan.webp', 'ex-site.webp', 'sketchup-iso.webp', 'sketchup-top.webp', 'og-sketchup.png', 'og-data.png'].map(f => 'assets/data/' + f).concat(['shot-plan.jpg', 'shot-sheet.jpg', 'f-takeoff.jpg'].map(f => 'assets/home/' + f), fs.readdirSync(ROOT + '/sian').flatMap(d => fs.readdirSync(ROOT + '/sian/' + d).filter(f => /\.(webp|png|jpg)$/.test(f)).map(f => 'sian/' + d + '/' + f)));
for (const f of PIC) t('올려 둔 그림: ' + f, fs.readFileSync(path.join(ROOT, f)).includes('jjwm'));
// 캐드 파일: 표식 층이 들어가고, 다시 열면 방·벽은 그대로
require(ROOT + '/assets/cad_io.js'); const IO = global.JJCadIO, ST = { H: 800, base: {}, shapes: [{ t: 'scale', x1: 100, y1: 760, x2: 500, y2: 760, mm: 4800 }, { t: 'room', name: '거실', pts: [[100, 100], [620, 100], [620, 480], [100, 480]] }, { t: 'room', name: '안방', pts: [[640, 100], [1100, 100], [1100, 420], [640, 420]] }] };
const dxf = IO.dxf(ST, { title: '시험' }), P = IO.parseDXF(dxf.text), mk = P.ents.filter(e => e.lay === 'JJ-MARK');
t('캐드 교환 파일: 표식 글', mk.length >= 4 && /집지니 jipjini\.com/.test(mk[0].s), mk.length + '줄');
const mx = P.ents.filter(e => e.lay === 'A-AREA').flatMap(e => e.pts.map(p => p[0])); t('캐드 표식은 집 안쪽 자리', mk.every(e => e.p[0] >= Math.min(...mx) && e.p[0] <= Math.max(...mx)));

(async () => {
  let pw; try { pw = require('playwright'); } catch (_e) { try { pw = require('/opt/npm-tools/node_modules/playwright'); } catch (_f) { console.log('플레이라이트가 없어 그림 시험은 건너뜁니다.'); return; } }
  const CT = { html: 'text/html; charset=utf-8', js: 'application/javascript; charset=utf-8', css: 'text/css', json: 'application/json', svg: 'image/svg+xml', webp: 'image/webp', glb: 'model/gltf-binary' };
  const srv = http.createServer((q, r) => { const p = decodeURIComponent(q.url.split('?')[0]), f = path.join(ROOT, p.endsWith('/') ? p + 'index.html' : p); if (p === '/__t.html') { r.writeHead(200, { 'Content-Type': CT.html }); r.end('<!doctype html><meta charset="utf-8"><body style="margin:0">'); return; } if (!f.startsWith(ROOT) || !fs.existsSync(f)) { r.writeHead(404); r.end(); return; } r.writeHead(200, { 'Content-Type': CT[f.split('.').pop()] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
  await new Promise(ok => srv.listen(0, '127.0.0.1', ok)); const B = 'http://127.0.0.1:' + srv.address().port, br = await pw.chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), ctx = await br.newContext({ viewport: { width: 900, height: 1200 } });
  const Q = { ok: true, name: '시험', quoteId: 'Q-20261228-101500', date: '2026-12-28', site: '시험 현장', spec: '시험', total: 1000000, codiRate: 0.05, codi: 50000, pm: 0, sections: Array.from({ length: 9 }, (_, i) => ({ trade: '공종 ' + (i + 1), subtotal: 111111, lines: Array.from({ length: 9 }, (_, k) => ({ item: '시험 품목 ' + (k + 1), spec: '규격', qty: 3, unit: '㎡', price: 12345, amount: 37035 })) })) };
  await ctx.route('**/*', r => { const u = r.request().url(); if (/\/quotes\/TESTQUOTE1/.test(u)) return r.fulfill({ contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*' }, body: JSON.stringify(Object.assign({ requestId: 'R-20261228-000001' }, Q)) }); if (/\/jj-portal$/.test(u)) return r.fulfill({ contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*' }, body: '{"맞음":true}' });      /* 저장본은 서버가 맞다고 한 뒤에만 그려진다(1030번) */ return u.startsWith(B) || u.startsWith('data:') || u.startsWith('blob:') ? r.continue() : r.abort(); });
  const save = (n, b) => { if (SHOT) { fs.mkdirSync(SHOT, { recursive: true }); fs.writeFileSync(path.join(SHOT, n), b); } };
  const pg = await ctx.newPage(); await pg.goto(B + '/__t.html'); await pg.addScriptTag({ url: B + '/assets/watermark.js' });
  // 흰 그림을 아홉 칸으로 잘라 칸마다 글 화소가 있는지: 일부만 잘라 내도 남는다
  const c = await pg.evaluate(() => { const c = document.createElement('canvas'); c.width = 1800; c.height = 1200; const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 1800, 1200); JJMark.canvas(g, 0, 0, 1800, 1200, { id: 'Q-20261228-101500' }); const o = []; let lo = 255; for (let j = 0; j < 3; j++) for (let i = 0; i < 3; i++) { const d = g.getImageData(i * 600, j * 400, 600, 400).data; let n = 0; for (let k = 0; k < d.length; k += 4) { if (d[k] < 245) n++; lo = Math.min(lo, d[k]); } o.push(n); } return { o, lo, u: c.toDataURL() }; });
  t('그림에 구운 글: 아홉 칸 모두에 화소', c.o.every(n => n > 400), c.o.join(' ')); t('글이 옅음(흰 바탕에서 가장 짙은 화소 8~12%)', c.lo > 255 * 0.87 && c.lo < 255 * 0.94, String(c.lo)); save('canvas.png', Buffer.from(c.u.split(',')[1], 'base64'));
  // 다시 그린 평면도 파일
  await pg.addScriptTag({ url: B + '/assets/plan_style.js' }); const d = JSON.parse(rd('assets/home/demo_plan.json')).평형[0].plan;
  const ps = await pg.evaluate(async p => { JJMark.set({ id: 'PL-TEST01' }); const s = JJPlanStyle.svg(p, { title: '시험 평면', cadBg: 'light' }); return { n: (s.match(/PL-TEST01/g) || []).length, u: await JJPlanStyle.png(p, { title: '시험 평면', cadBg: 'light' }, 1800) }; }, d); t('다시 그린 평면도에 번호가 든 글', ps.n > 6, ps.n + '줄'); save('plan_style.png', Buffer.from(ps.u.split(',')[1], 'base64'));
  // 견적서: 인쇄 파일의 쪽마다 글이 있는지
  const q = await ctx.newPage(); await q.goto(B + '/quote.html?id=TESTQUOTE1&pv=1'); await q.waitForSelector('.tbl', { timeout: 20000 }); await q.waitForTimeout(500); save('quote_screen.png', await q.screenshot());
  const cp = require('child_process'), dark = async n => { const b = await q.pdf({ format: 'A4', preferCSSPageSize: true, printBackground: true }), f = path.join(os.tmpdir(), 'jjwm_' + n); fs.writeFileSync(f + '.pdf', b); save('quote_' + n + '.pdf', b); if (cp.spawnSync('pdftoppm', ['-r', '60', '-gray', f + '.pdf', f]).status !== 0) return null; return fs.readdirSync(os.tmpdir()).filter(x => x.startsWith('jjwm_' + n + '-') && x.endsWith('.pgm')).sort().map(x => { const p = path.join(os.tmpdir(), x), d = fs.readFileSync(p); fs.unlinkSync(p); let k = 0; for (let i = 20; i < d.length; i++) if (d[i] < 250) k++; return k; }); };
  const a1 = await dark('mark'); await q.evaluate(() => document.getElementById('jjwmPage').remove()); const a0 = a1 && await dark('plain');
  if (a1) t('견적서 인쇄 파일: 쪽마다 글', a1.length > 1 && a1.length === a0.length && a1.every((n, i) => n - a0[i] > 5000), a1.map((n, i) => n - a0[i]).join(' ')); else console.log('피디에프를 그림으로 바꾸는 도구가 없어 쪽마다 시험은 건너뜁니다.');
  // 입체: 표식을 구운 화면과 뺀 화면의 차이
  await pg.addScriptTag({ url: B + '/assets/vendor/three-r128.min.js' }); const g3 = await pg.evaluate(() => { const T = THREE, r = new T.WebGLRenderer({ preserveDrawingBuffer: true }); r.outputEncoding = T.sRGBEncoding; r.setSize(900, 600); const s = new T.Scene(); s.background = new T.Color(0xffffff); const cam = new T.PerspectiveCamera(), m = JJMark.gl(T, r); m.size(900, 600); r.render(s, cam); m.draw(); const c = document.createElement('canvas'); c.width = 900; c.height = 600; const g = c.getContext('2d'); g.drawImage(r.domElement, 0, 0); const d = g.getImageData(0, 0, 900, 600).data; let n = 0; for (let k = 0; k < d.length; k += 4) if (d[k] < 248) n++; return n; }); t('입체 화면에 구운 글', g3 > 3000, g3 + '화소');
  await br.close(); srv.close();
})().catch(e => { fail++; console.log('실패: ' + e.message); }).then(() => { console.log(fail ? '실패 ' + fail + '개' : '모두 통과'); process.exit(fail ? 1 : 0); });
