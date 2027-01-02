/* 우리 집 주방에 싱크대 설계 (2027-01-02). 도면에서 벽을 고르거나 벽 길이만 넣으면 배치가 나온다. 배치와 그림은 kitchen_plan.js, 벽은 closet_plan.js(walls 의 주방), 모양은 closet.css.
   쉬운 도면 화면(cad_easy.js)의 「주방」과 「집 전체」가 쓴다. U.L = 지금 배치(없으면 null), len(U) = 견적에 넣는 하부장 길이(m) */
(function (root) {
  'use strict';
  var K = root.JJKitchen, UI = root.JJClosetUI, NM = ['가', '나', '다', '라', '마', '바', '사', '아', '자', '차', '카', '타'], MIN = 1200, SH = { 1: '일자', 2: 'ㄱ자', 3: 'ㄷ자' }, D = { 1: 'M8 14H56', 2: 'M8 10H54V46', 3: 'M10 46V10H54V46' };
  function num(v) { return Number(v).toLocaleString('ko-KR'); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function B(k, v, on, t, cls) { return '<button type="button" data-c="' + k + '" data-v="' + v + '" aria-pressed="' + !!on + '"' + (cls ? ' class="' + cls + '"' : '') + '>' + t + '</button>'; }
  function cut(v, a, b) { v = Number(v); return v >= a ? Math.min(b, v) : a; }

  // 도면에 그려진 싱크대가 등을 댄 벽
  function found(plan, mm, R) {
    var hit = null, best = 0; (plan && plan.기구 || []).forEach(function (f) { if (f.k !== '싱크대') return; R.forEach(function (r, ri) { r.walls.forEach(function (w, i) { if (!w || w.use < MIN) return; var a = w.p[0], u = [(w.p[1][0] - a[0]) / w.len, (w.p[1][1] - a[1]) / w.len], t = [], d = []; [[f.x0, f.y0], [f.x1, f.y0], [f.x0, f.y1], [f.x1, f.y1]].forEach(function (p) { var x = p[0] - a[0], y = p[1] - a[1]; t.push((x * u[0] + y * u[1]) * mm * mm); d.push((x * w.n[0] + y * w.n[1]) * mm); });
      var lo = Math.max(w.s, Math.min.apply(null, t)), hi = Math.min(w.e, Math.max.apply(null, t)), near = Math.min.apply(null, d), deep = Math.max.apply(null, d); if (hi - lo > best && hi - lo >= 1000 && near < 250 && near > -300 && deep > 200) { best = hi - lo; hit = [ri, i]; } }); }); }); return hit;
  }
  function start(o) {
    var R = o.plan && o.mm > 0 ? root.JJCloset.walls(o.plan, o.mm, { 주방: true }) : [], U = { kind: '싱크대', rooms: R.length ? R : null, man: !R.length, r: R.length === 1 ? 0 : -1, w: [], fix: {}, shape: 1, cm: [300, 210, 210], frW: 900, dw: 1, up: -1, ceil: o.ceil || 2300 }, k = o.keep;
    if (k && typeof k === 'object') ['man', 'r', 'w', 'fix', 'shape', 'cm', 'frW', 'dw', 'up'].forEach(function (x) { if (k[x] != null) U[x] = k[x]; }); else if (R.length) { var f = found(o.plan, o.mm, R); if (f) { U.r = f[0]; U.w = [f[1]]; U.auto = true; } }
    make(U); if (U.auto && U.short && U.frW) { U.frW = 0; make(U); if (U.L) U.msg = '냉장고까지 놓기에는 벽이 짧아 냉장고는 따로 두는 것으로 해 두었습니다.'; else U.frW = 900, make(U); } return U;   // 도면의 싱크대 벽이 짧으면 냉장고는 다른 벽에 있다
  }
  function keep(U) { var k = {}; ['man', 'r', 'w', 'fix', 'shape', 'cm', 'frW', 'dw', 'up'].forEach(function (x) { k[x] = U[x]; }); return k; }
  function tidy(U) {
    U.shape = Math.round(cut(U.shape, 1, 3)); U.cm = [0, 1, 2].map(function (i) { return cut((U.cm || [])[i], 0, 800); }); U.frW = [0, 700, 900, 1200].indexOf(Number(U.frW)) >= 0 ? Number(U.frW) : 900; U.dw = Number(U.dw) ? 1 : 0; U.up = [0, 1].indexOf(Number(U.up)) >= 0 ? Number(U.up) : -1; U.fix = U.fix && typeof U.fix === 'object' ? U.fix : {}; U.w = (Array.isArray(U.w) ? U.w : []).map(Number).filter(function (v, i, a) { return v >= 0 && a.indexOf(v) === i; }); if (!U.rooms) U.man = true;
    if (!U.man) { var R = U.rooms[U.r]; if (!R) { U.r = -1; U.w = []; U.fix = {}; } else { U.w = U.w.filter(function (i) { return R.walls[i] && R.walls[i].use >= MIN; }).slice(0, 3); Object.keys(U.fix).forEach(function (i) { var w = R.walls[i], v = Number(U.fix[i]); if (!w || !(v > 0)) delete U.fix[i]; else U.fix[i] = Math.min(v, w.len + 200); }); } }
  }
  function sel(U) { return U.w.length ? UI.chain(U) : []; }
  function win(U) { return !U.man && U.r >= 0 && U.w.some(function (i) { var w = U.rooms[U.r].walls[i]; return w.창.some(function (b) { return Math.min(b[1], w.e) - Math.max(b[0], w.s) > 300; }); }); }
  function geo(n, w) {
    if (n === 1) return [{ x: 0, y: 0, ux: 1, uy: 0, nx: 0, ny: 1, len: w[0] }];
    if (n === 2) return [{ x: 0, y: 0, ux: 1, uy: 0, nx: 0, ny: 1, len: w[0] }, { x: w[0], y: 0, ux: 0, uy: 1, nx: -1, ny: 0, len: w[1] }];
    return [{ x: 0, y: w[0], ux: 0, uy: -1, nx: 1, ny: 0, len: w[0] }, { x: 0, y: 0, ux: 1, uy: 0, nx: 0, ny: 1, len: w[1] }, { x: w[1], y: 0, ux: 0, uy: 1, nx: -1, ny: 0, len: w[2] }];
  }
  function make(U) {
    tidy(U); var L = []; U.short = false; U.tight = false; U.L = null; U.g = null;
    if (U.man) L = U.cm.slice(0, U.shape).map(function (c) { return Math.round(c * 10); }); else if (U.r >= 0) L = sel(U).map(function (c) { return U.fix[c.w] || U.rooms[U.r].walls[c.w].use; });
    if (!L.length) return U; if (L.some(function (v) { return v < MIN; })) { U.short = true; return U; }
    U.g = geo(L.length, L); U.L = K.layout(U.g, { fr: U.frW ? 'auto' : 'none', frW: U.frW || 900, dw: U.dw, upSink: U.up >= 0 ? U.up : win(U) ? 0 : 1, tall: 0, ceil: U.ceil }); if (U.L && !(U.L.bom.하부장_m >= 1.2)) { U.L = null; U.short = true; U.tight = !!U.frW; } return U;
  }
  function len(U) { return U.L ? U.L.bom.하부장_m : 0; }
  function memo(U) { var L = U.L; return SH[L.runs.length] + ', 벽 ' + L.runs.map(function (r) { return num(r.len); }).join(' + ') + 'mm, 하부장 ' + len(U) + 'm, 냉장고 자리 ' + (U.frW ? num(U.frW) + 'mm' : '따로') + ', 식기세척기 자리 ' + (L.base.some(function (m) { return m.t === 'dw'; }) ? '있음' : '없음'); }

  // 벽 이름: 도면에서 골랐으면 그림의 글자, 길이를 넣었으면 몇 번째
  function nm(U, i) { var c = U.man ? null : sel(U)[i]; return c ? NM[c.w % 12] : i + 1 + '번'; }
  function html(U) {
    var h = '<div class="cz">', R = U.rooms && U.r >= 0 ? U.rooms[U.r] : null, L = U.L;
    if (!U.man) {
      if (U.rooms.length > 1) h += '<h3>어느 주방인가요</h3><div class="row">' + U.rooms.map(function (r, i) { return B('room', i, U.r === i, esc(r.name)); }).join('') + '</div>';
      if (R) { h += '<h3>싱크대를 놓을 벽</h3><p class="s">' + (U.auto ? '도면에 그려진 싱크대 자리를 골라 두었습니다. 다르면 바꿔 주세요.' : '벽을 누르세요. 꺾인 싱크대면 이어진 벽을 하나 더 누르세요.') + '</p><div class="fig">' + UI.roomSvg(U) + '</div><div class="row">' + R.walls.map(function (w, i) { return w && w.use >= MIN ? B('wall', i, U.w.indexOf(i) >= 0, NM[i % 12] + '<small>' + num(w.use / 10) + 'cm</small>') : ''; }).join('') + '</div>' + (U.msg ? '<p class="s" role="status" style="margin-top:8px;color:#8a4b0f">' + esc(U.msg) + '</p>' : '');
        h += U.w.map(function (i) { var w = R.walls[i]; return '<label class="f" for="skL' + i + '">' + NM[i % 12] + ' 벽에서 쓸 길이 (도면에서 잰 값 ' + num(w.use / 10) + 'cm)</label><div class="cm"><input id="skL' + i + '" data-ci="fix" data-v="' + i + '" type="number" inputmode="numeric" min="120" max="900" value="' + (U.fix[i] || w.use) / 10 + '"><span>cm</span></div>'; }).join(''); if (U.w.length) h += '<p class="s" style="margin-top:8px">줄자로 잰 길이가 다르면 고쳐 주세요. 냉장고 자리까지 넣은 길이입니다.</p>'; }
      h += '<p style="margin-top:14px">' + B('man', 1, false, '벽 길이를 직접 넣기') + '</p>';
    } else {
      h += '<h3>싱크대 모양</h3>' + (U.rooms ? '' : '<p class="s">이 도면에서는 싱크대를 놓을 벽을 찾지 못했습니다. 모양과 길이를 넣어 주세요.</p>') + '<div class="three">' + [1, 2, 3].map(function (k) { return B('shape', k, U.shape === k, '<svg viewBox="0 0 64 56" fill="none" stroke="#1C1F1B" stroke-width="5" stroke-linecap="square"><path d="' + D[k] + '"/></svg>' + SH[k], 'pic'); }).join('') + '</div>' + U.cm.slice(0, U.shape).map(function (c, i) { return '<label class="f" for="skW' + i + '">' + (U.shape > 1 ? i + 1 + '번 벽' : '벽') + ' 길이</label><div class="cm"><input id="skW' + i + '" data-ci="cm" data-v="' + i + '" type="number" inputmode="numeric" min="120" max="800" value="' + c + '"><span>cm</span></div>'; }).join('') + '<p class="s" style="margin-top:8px">냉장고 자리까지 넣은 길이입니다.</p>' + (U.msg ? '<p class="s" role="status" style="color:#8a4b0f">' + esc(U.msg) + '</p>' : '') + (U.rooms ? '<p style="margin-top:14px">' + B('man', 0, false, '우리 집 도면에서 고르기') + '</p>' : '');
    }
    var g = function (n, k, o) { return '<p class="f" aria-hidden="true">' + n + '</p><div class="row" role="group" aria-label="' + n + '">' + o.map(function (x) { return B(k, x[0], x[2], x[1]); }).join('') + '</div>'; }, FR = function () { return g('냉장고 자리', 'frW', [[900, '양문'], [700, '보통'], [1200, '김치냉장고와 같이'], [0, '따로 둠']].map(function (x) { return [x[0], x[1], U.frW === x[0]]; })); };
    if (U.short) return h + '<ul class="w"><li>' + (U.tight ? '냉장고 자리를 빼면 싱크대가 120cm보다 짧아집니다. 아래에서 냉장고 자리를 줄이거나 「따로 둠」을 눌러 주세요.' : '한 벽이 120cm는 넘어야 싱크대가 들어갑니다.') + ' 지금은 평형으로 어림한 금액입니다.</li></ul>' + (U.tight ? FR() : '') + '</div>'; if (!L) return h + '</div>';
    var up = U.L.o.upSink;
    h += '<h3>배치</h3>' + FR() + g('식기세척기 자리', 'dw', [[1, '넣음', U.dw === 1], [0, '안 넣음', !U.dw]]) + g('개수대 위', 'up', [[1, '상부장', !!up], [0, '창문이 있음', !up]]);
    h += '<div class="fig" role="img" aria-label="위에서 본 배치 그림. 싱크대 ' + len(U) + 'm" style="margin-top:16px">' + K.planSvg(L, U.g) + '</div><p class="s">위에서 본 그림입니다. 초록 테두리가 개수대, 동그라미 넷이 쿡탑입니다.</p>' + L.runs.map(function (_r, i) { return '<div class="fig" role="img" aria-label="' + nm(U, i) + ' 벽을 앞에서 본 그림">' + K.elevSvg(L, i) + '</div>'; }).join('') + '<p class="s">앞에서 본 그림입니다. 싱크대 ' + len(U) + 'm(냉장고 자리 빼고), 문 ' + L.bom.문짝 + '짝, 서랍 ' + L.bom.서랍 + '칸.</p>' + (U.est > len(U) ? '<p class="s">이 평형에서 보통 드는 길이는 ' + U.est + 'm입니다. 그보다 짧게 그려져 금액은 줄이지 않고 ' + U.est + 'm로 셈했습니다. 실측한 뒤 줄 수 있습니다.</p>' : '');
    var W = L.warn.concat(L.info || []); if (W.length) h += '<ul class="w">' + W.map(function (w) { return '<li>' + esc(w.replace(/(\d)번 벽/g, function (_m, n) { return nm(U, n - 1) + ' 벽'; })) + '</li>'; }).join('') + '</ul>';
    return h + '<p style="margin-top:16px">' + B('print', 1, false, '설계도 인쇄 · PDF 저장') + '</p></div>';
  }
  // 이어진 벽만 함께 고른다: 이어지지 않은 벽을 누르면 그 벽으로 바꾼다
  function linked(U) { var c = sel(U); return c.every(function (x, i) { return !i || x.join; }); }
  function press(U, t) {
    var k = t.getAttribute('data-c'), n = Number(t.getAttribute('data-v')); if (t.disabled) return false; U.msg = '';
    if (k === 'room') { if (U.r === n) return false; U.r = n; U.w = []; U.fix = {}; U.auto = false; }
    else if (k === 'wall') { var i = U.w.indexOf(n), old = U.w.slice(); U.auto = false; if (i >= 0) { U.w.splice(i, 1); if (!linked(U)) { U.w = U.w.slice(0, 1); U.msg = '떨어진 벽은 함께 고를 수 없어 한쪽만 남겼습니다.'; } } else { U.w.push(n); if (old.length && (U.w.length > 3 || !linked(U))) { U.w = [n]; U.msg = '떨어진 벽은 함께 놓을 수 없어 누르신 벽으로 바꿨습니다. 두 벽으로 나눈 주방이나 조리대가 따로 있는 주방은 상담 때 그려 드립니다.'; } } Object.keys(U.fix).forEach(function (x) { if (U.w.indexOf(Number(x)) < 0) delete U.fix[x]; }); U.up = -1; }
    else if (k === 'man') U.man = !!n; else if (k === 'shape') U.shape = n; else if (k === 'frW') U.frW = n; else if (k === 'dw') U.dw = n; else if (k === 'up') U.up = n;
    else if (k === 'print') { if (!U.L) return false; var w = root.open('', '_blank'); if (!w) { alert('새 창이 막혀 있습니다. 팝업을 허용해 주세요.'); return false; } w.document.open(); w.document.write(K.sheet(U.L, U.g, { name: U.name || '우리 집', date: new Date().toLocaleDateString('ko-KR'), noCost: true })); w.document.close(); return false; } else return false;
    make(U); return true;
  }
  function input(U, t) {
    var k = t.getAttribute('data-ci'), i = Number(t.getAttribute('data-v')), v = Number(t.value); if (!(v >= 0)) v = 0; U.msg = '';
    if (k === 'cm') { if (v > 800) U.msg = '한 벽은 800cm까지 넣을 수 있습니다.'; U.cm[i] = Math.min(800, v); }
    else if (k === 'fix') { var w = U.rooms[U.r].walls[i], m = Math.round(v * 10); if (m > w.len + 200) { m = w.len; U.msg = '도면의 벽보다 길어 ' + w.len / 10 + 'cm로 맞췄습니다. 실제로 더 길면 「벽 길이를 직접 넣기」를 눌러 주세요.'; } if (!m || m === w.use) delete U.fix[i]; else U.fix[i] = m; } else return false;
    make(U); return true;
  }
  root.JJSinkUI = { start: start, make: make, html: html, press: press, input: input, len: len, memo: memo, keep: keep };
})(window);
