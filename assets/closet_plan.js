/* 붙박이장·드레스룸 설계 — 셈과 그림 (2027-01-02 대표 「평면도에 들어갈 가구, 싱크, 붙박이장, 드레스룸을 쓰기 쉽게」)
   벽 길이를 받아 칸을 나누고, 칸마다 속(긴옷·두단·선반·서랍·이불)을 채워 그림·부품 목록·재단표·철물 수를 낸다. 화면은 closet_ui.js, 금액은 std_quote.js(closet).
   길이는 모두 mm. 아래 C 의 값은 국내 관행과 공개 자료로 잡은 것 — 협력 공장 값이 오면 이 표만 바꾼다.
   D = { 종류: '붙박이장'|'드레스룸', 천장, 서랍단, 벽: [{ len, 왼: '벽'|'열림', 오른, 칸수: 0(자동), 칸: [종류…], 이어짐: 앞 벽과 모서리로 이어짐 }] } */
(function (root) {
  'use strict';
  var C = { 깊이: { 붙박이장: 600, 드레스룸: 550 }, 몸통: { 붙박이장: 580, 드레스룸: 550 }, 윗마감: 50, 걸레받이: 60, 판: 18, 뒤판: 4.5, 벽마감: 30, 열림마감: 18, 칸: 900, 칸최대: 1200, 칸최소: 400, 옆판최대: 2400, 봉: { 긴옷: [1650], 두단: [940, 1900] }, 선반간격: 350, 서랍높이: 200, 서랍폭: 1000, 무게: 12.2, 자투리: 1.15, 원장: 2.9768, 코너: 400, 코너틈: 30 };
  var KINDS = ['긴옷', '두단', '선반', '서랍', '이불'], KTEXT = { 긴옷: ['긴 옷', '코트와 원피스'], 두단: ['두 단 옷봉', '셔츠와 바지'], 선반: ['선반', '개는 옷과 가방'], 서랍: ['서랍', '속옷과 양말'], 이불: ['이불 칸', '큰 칸 셋'] }, SEQ = ['긴옷', '두단', '이불', '두단', '선반', '긴옷', '두단', '선반'];
  function num(v) { return Number(v).toLocaleString('ko-KR'); }
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }

  function hinges(w, h) { var n = h <= 900 ? 2 : h <= 1600 ? 3 : h <= 2200 ? 4 : 5, kg = w * h / 1e6 * C.무게, k = kg <= 6 ? 2 : kg <= 12 ? 3 : 3 + Math.ceil((kg - 12) / 6); return Math.max(n, k) + (w > 600 ? 1 : 0); }
  // 칸 속: 밑판 위 높이로 선반·옷봉
  function inside(kind, H, b, k) {
    var r = { 선반: [], 봉: [], 서랍: 0, 세로: false };
    if (kind === '긴옷') { r.선반 = [1750]; r.봉 = [1650]; } else if (kind === '두단') { r.선반 = [1000, 1960]; r.봉 = [940, 1900]; }
    else if (kind === '선반') { var n = Math.max(1, Math.round(H / C.선반간격)); for (var i = 1; i < n; i++) r.선반.push(Math.round(H * i / n)); }
    else if (kind === '서랍') { r.서랍 = k; r.선반 = [k * C.서랍높이 + 30, 1750]; r.봉 = [1650]; }
    else if (kind === '이불') r.선반 = [Math.round(H / 3), Math.round(H * 2 / 3)];
    r.선반 = r.선반.filter(function (v) { return v < H - 60; }); r.봉 = r.봉.filter(function (v) { return v <= H - 60; }); if ((kind === '선반' || kind === '이불') && b > 900) r.세로 = true; return r;
  }
  function layout(D) {
    var dress = D.종류 === '드레스룸', dep = C.깊이[dress ? '드레스룸' : '붙박이장'], body = C.몸통[dress ? '드레스룸' : '붙박이장'], ceil = Number(D.천장) || 2300, Hs = Math.min(ceil - C.윗마감 - C.걸레받이, C.옆판최대), H = Hs - 2 * C.판, dh = Hs - 4, top = ceil - C.걸레받이 - Hs, warn = [], k = Math.max(2, Math.min(4, Number(D.서랍단) || 3)), runs = [], si = 0, no = 0, B = D.벽 || [], off = {}, say = function (i) { return B.length > 1 ? i + 1 + '번 벽은 ' : '이 벽은 '; };
    var tie = function (i) { return dress && i > 0 && B[i] && B[i].이어짐 && !off[i] && !off[i - 1]; }, room = function (i) { return B[i].len - (tie(i) ? dep + C.코너틈 : 0); };
    // 놓을 수 없는 벽을 먼저 뺀다 — 빠진 벽과 이어지던 칸은 보통 칸으로 돌아온다
    for (var t = 0, again = true; again && t < 9; t++) { again = false; for (var q = 0; q < B.length && !again; q++) { if (off[q]) continue; var need = C.칸최소 + (tie(q) ? dep + C.코너틈 : B[q].왼 === '열림' ? C.열림마감 : C.벽마감) + (tie(q + 1) ? C.벽마감 : B[q].오른 === '열림' ? C.열림마감 : C.벽마감), gap = q > 1 && dress && B[q].이어짐 && B[q - 1].이어짐 && !off[q - 2] ? B[q - 1].len - 2 * dep : 1e9;
      if (gap < 400) off[q] = say(q) + '마주 보는 장과 너무 가까워 놓을 수 없습니다. 둘 사이가 ' + Math.max(0, Math.floor(gap / 10)) + 'cm입니다.';
      else if (B[q].len < need) off[q] = say(q) + '장을 놓기에 짧습니다. ' + Math.ceil(need / 10) + 'cm부터 됩니다.';
      else if (tie(q + 1) && room(q) - dep - C.벽마감 < 300) off[q] = say(q) + '옆 벽 장에 가려 쓸 수 없습니다.';
      if (off[q]) again = true; else if (gap < 600 && !off['통로' + q]) { off['통로' + q] = 1; warn.push('마주 보는 장 사이가 ' + Math.floor(gap / 10) + 'cm로 좁습니다. 60cm는 되어야 지나다닐 수 있습니다.'); } } }
    B.forEach(function (w, i) {
      var nx = tie(i + 1), pv = tie(i), ox = pv ? dep + C.코너틈 : 0, len = Math.round(w.len), av = len - ox, lf = pv ? 0 : w.왼 === '열림' ? C.열림마감 : C.벽마감, rf = nx ? C.벽마감 : w.오른 === '열림' ? C.열림마감 : C.벽마감, win = av - lf - rf, R = { i: i, len: len, off: ox, av: av, lf: lf, rf: rf, lw: !pv && w.왼 !== '열림', rw: nx || w.오른 !== '열림', win: win, bays: [], joined: !!pv, next: !!nx };
      si = 0; runs.push(R); if (off[i]) { R.bad = true; warn.push(off[i]); return; }
      var corner = nx ? Math.min(win, dep + C.코너) : 0, rest = win - corner; if (nx && rest < C.칸최소) { corner = win; rest = 0; }
      var lo = Math.max(1, Math.ceil(rest / C.칸최대)), hi = Math.max(1, Math.floor(rest / C.칸최소)), auto = Math.max(lo, Math.min(hi, Math.round(rest / C.칸))), n = rest ? (Number(w.칸수) >= lo && Number(w.칸수) <= hi ? Number(w.칸수) : auto) : 0, b = n ? Math.floor(rest / n) : 0, x = ox + lf;
      R.n = n; R.lo = lo; R.hi = hi; R.auto = auto; R.rfx = rf + (rest - n * b);
      for (var j = 0; j < n + (corner ? 1 : 0); j++) {
        var cn = j === n, bw = cn ? corner : b, pick = (w.칸 || [])[j], kind = KINDS.indexOf(pick) >= 0 ? pick : cn ? '긴옷' : SEQ[si % SEQ.length]; if (!cn) si++;
        if (cn && kind === '서랍') kind = '긴옷';
        if (kind === '서랍' && bw > C.서랍폭) { kind = '긴옷'; warn.push('칸이 1m보다 넓어 서랍을 넣을 수 없습니다. 칸 수를 하나 늘려 주세요.'); }
        if (kind === '이불' && bw < 800 && pick === '이불') warn.push(no + 1 + '번 칸은 폭이 80cm보다 좁아 큰 이불은 접어 넣어야 합니다.');
        var I = inside(kind, H, bw, k), leaf = dress ? 0 : bw > 600 ? 2 : 1, dw = leaf ? Math.floor(bw / leaf) - 3 : 0;
        R.bays.push({ no: ++no, run: i, j: j, x: x, b: bw, in: bw - 2 * C.판, kind: kind, corner: cn, I: I, leaf: leaf, dw: dw, hinge: leaf ? hinges(dw, dh) : 0 }); x += bw;
      }
      if (w.앞 && w.앞 < dep + 600) warn.push('장 앞이 ' + Math.max(0, Math.round((w.앞 - dep) / 10)) + 'cm로 좁습니다.' + (dress ? ' 지나다니기 불편할 수 있습니다.' : ' 문을 다 열기 어려우니 문 없는 드레스룸도 생각해 보세요.'));
    });
    if (top > 150) warn.push('천장이 높아 위쪽 마감이 ' + top + 'mm입니다. 위에 장을 더 올리는 값은 견적서에서 알려 드립니다.');
    if (runs.some(function (r) { return r.bays.some(function (b) { return b.kind === '두단' && b.I.봉.length < 2; }); })) warn.push('천장이 낮아 두 단 옷봉의 윗봉을 뺐습니다.');
    var L = { D: D, dress: dress, dep: dep, body: body, ceil: ceil, Hs: Hs, H: H, dh: dh, top: top, k: k, runs: runs, bays: [].concat.apply([], runs.map(function (r) { return r.bays; })), warn: warn }; L.ok = L.bays.length > 0; L.bom = bom(L); return L;
  }
  // 부품 목록 → 재단표(같은 두께·크기끼리) · 철물 수
  function bom(L) {
    var P = {}, hw = { 경첩: 0, 손잡이: 0, '옷봉 받이': 0, '선반 받침(다보)': 0, '칸 잇는 볼트': 0, '벽 고정': 0, '서랍 레일(벌)': 0 }, rods = {}, body = L.body, t = C.판;
    var add = function (n, th, a, b, q) { a = Math.round(a * 10) / 10; b = Math.round(b * 10) / 10; if (!(q > 0) || a <= 0 || b <= 0) return; var k = n + th + '|' + a + '|' + b; P[k] = P[k] || { n: n, t: th, a: a, b: b, q: 0 }; P[k].q += q; };
    // 원장(1,220 × 2,440)보다 큰 판은 나눠 적는다
    var tall = Math.ceil((L.Hs + C.걸레받이) / 2440), big = function (n, a, b) { var i = Math.ceil(a / 2440), j = Math.ceil(b / 1220); add(n, t, a / i, b / j, i * j); };
    L.runs.forEach(function (R) { if (!R.bays.length) return;
      R.bays.forEach(function (B) { var w = B.in, I = B.I; add('옆판', t, body, L.Hs, 2); add('위판·밑판', t, w, body, 2); add('뒤판', C.뒤판, B.b - 4, L.Hs - 4, 1);
        if (I.세로) { add('선반', t, (w - t) / 2 - 2, body - 20, I.선반.length * 2); add('세로 칸막이', t, body - 20, L.H, 1); } else add('선반', t, w - 2, body - 20, I.선반.length);
        if (B.leaf) { add('문', t, B.dw, L.dh, B.leaf); hw.경첩 += B.hinge * B.leaf; hw.손잡이 += B.leaf; }
        if (I.서랍) { add('서랍 앞판', t, L.dress ? w - 4 : w - 50, 196, I.서랍); hw['서랍 레일(벌)'] += I.서랍; if (L.dress) hw.손잡이 += I.서랍; }
        I.봉.forEach(function () { rods[w - 2] = (rods[w - 2] || 0) + 1; }); hw['옷봉 받이'] += I.봉.length * (w - 2 > 1200 ? 3 : 2); hw['선반 받침(다보)'] += I.선반.length * (I.세로 ? 8 : 4); hw['벽 고정'] += 2; });
      hw['칸 잇는 볼트'] += (R.bays.length - 1) * 4; big('걸레받이', R.win, C.걸레받이); big('윗 마감', R.av, L.top);
      if (!R.joined) add(R.lw ? '벽 쪽 마감' : '마감 옆판', t, R.lw ? C.벽마감 : L.dep, (L.Hs + C.걸레받이) / tall, tall); add(R.rw ? '벽 쪽 마감' : '마감 옆판', t, R.rw ? R.rfx : L.dep, (L.Hs + C.걸레받이) / tall, tall); });
    var cut = Object.keys(P).map(function (k) { return P[k]; }).sort(function (a, b) { return b.t - a.t || b.a * b.b - a.a * a.b; }), m2 = cut.filter(function (c) { return c.t === t; }).reduce(function (s, c) { return s + c.a * c.b * c.q; }, 0) / 1e6;
    return { cut: cut, hw: hw, rods: rods, m2: Math.round(m2 * 100) / 100, sheets: Math.ceil(m2 * C.자투리 / C.원장) };
  }
  // 견적 셈(std_quote.js closet)과 의뢰서에 싣는 값
  function pack(L, room) { if (!L.ok) return []; return [{ k: L.dress ? '드레스룸' : '붙박이장', m: Math.round(L.runs.filter(function (r) { return !r.bad; }).reduce(function (a, r) { return a + r.av; }, 0)) / 1000, 칸: L.bays.map(function (b) { return b.kind; }), 서랍: L.bays.reduce(function (a, b) { return a + b.I.서랍; }, 0), 방: room || '' }]; }
  function summary(L) { if (!L.ok) return ''; var g = {}; L.bays.forEach(function (b) { g[b.b] = (g[b.b] || 0) + 1; }); var d = {}; L.bays.forEach(function (b) { if (b.leaf) d[b.dw] = (d[b.dw] || 0) + b.leaf; }); return L.runs.filter(function (r) { return !r.bad; }).map(function (r) { return num(r.av); }).join(' + ') + ' × 깊이 ' + L.dep + ' × 높이 ' + num(L.ceil) + ' · 칸 ' + Object.keys(g).map(function (k) { return num(k) + '(' + g[k] + ')'; }).join(', ') + (L.dress ? '' : ' · 문 ' + Object.keys(d).map(function (k) { return num(k) + '×' + num(L.dh) + '(' + d[k] + '짝)'; }).join(', ')); }
  function memo(L, room) { return (L.dress ? '드레스룸' : '붙박이장') + (room ? ' ' + room : '') + ' ' + summary(L) + ' · 속: ' + L.bays.map(function (b) { return b.no + ' ' + KTEXT[b.kind][0] + (b.I.서랍 ? ' ' + b.I.서랍 + '칸' : ''); }).join(', '); }

  // ── 그림
  var INK = '#1C1F1B', PEN = '#6B7067', RULE = '#DCDFD8', GRN = '#1F5E2E';
  function gate(s) { return root.JJGate ? root.JJGate(s) : root.JJMark ? root.JJMark.addSvg(s) : ''; }   // 표식을 못 넣으면 그림도 없다
  function T(x, y, s, z, o) { o = o || {}; return '<text x="' + x + '" y="' + y + '" font-size="' + z + '" fill="' + (o.c || PEN) + '" text-anchor="' + (o.a || 'middle') + '"' + (o.w ? ' font-weight="' + o.w + '"' : '') + ' dominant-baseline="middle">' + s + '</text>'; }
  function RC(x, y, w, h, f, c, k) { return '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="' + h + '" fill="' + (f || 'none') + '"' + (c ? ' stroke="' + c + '" stroke-width="' + (k || 8) + '"' : '') + '/>'; }
  // mode: front(문 닫음) · inner(속). sel: 고른 칸 번호. press: 누를 수 있게
  function elev(L, ri, mode, sel, press) {
    var R = L.runs[ri], top = L.ceil, z = Math.max(70, Math.min(120, R.len / 24)), y0 = top - C.걸레받이, s = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + [-z * 5.2, -z, R.len + z * 6.2, top + z * 6.3].map(Math.round).join(' ') + '" style="width:100%;max-height:430px;font-family:inherit" role="img" aria-label="' + (mode === 'inner' ? '속 모습' : '앞모습') + '">';
    s += RC(0, 0, R.len, top, '#FBFBF9', RULE, 6); if (R.off) s += RC(0, top - L.Hs - C.걸레받이, L.dep, L.Hs + C.걸레받이, '#EDEDE8', PEN, 5) + T(L.dep / 2, top * .5, '옆 벽 장', z * .8);
    if (!R.bays.length) return gate(s + '</svg>');
    var x0 = R.off, x1 = R.off + R.av, yT = y0 - L.Hs; s += RC(x0, 0, R.av, L.top, '#EDEDE8', PEN, 4) + RC(x0, y0, R.av, C.걸레받이, '#D9DBD5', PEN, 4) + (R.lf ? RC(x0, yT, R.lf, L.Hs, '#EDEDE8', PEN, 4) : '') + RC(x1 - R.rfx, yT, R.rfx, L.Hs, '#EDEDE8', PEN, 4);
    R.bays.forEach(function (B) { var x = B.x, w = B.b, on = sel === B.no, Y = function (v) { return y0 - C.판 - v; }, xi = x + C.판, wi = B.in;
      if (mode === 'inner' || L.dress) { s += RC(x, yT, w, L.Hs, '#fff', INK, 8) + RC(xi, yT + C.판, wi, L.H, '#F7F6F2', INK, 4);
        if (B.I.세로) s += RC(xi + wi / 2 - 9, yT + C.판, 18, L.H, INK);
        B.I.선반.forEach(function (v) { s += RC(xi, Y(v) - 18, wi, 18, INK); });
        B.I.봉.forEach(function (v) { var low = B.I.봉.length > 1 ? 820 : B.I.서랍 ? 820 : 1180, n = Math.max(2, Math.floor(wi / 190)), a; for (a = 0; a < n; a++) { var cx = xi + wi * (a + .5) / n, hw = Math.min(150, wi / n * .8), cy = Y(v); s += '<path d="M' + cx + ' ' + cy + ' l0 50 M' + (cx - hw / 2) + ' ' + (cy + 120) + ' L' + cx + ' ' + (cy + 50) + ' L' + (cx + hw / 2) + ' ' + (cy + 120) + ' V' + (cy + low * (a % 3 === 1 ? .82 : .95)) + ' H' + (cx - hw / 2) + ' Z" fill="' + (a % 2 ? '#E9EBE5' : '#fff') + '" stroke="' + PEN + '" stroke-width="5" stroke-linejoin="round"/>'; } s += '<line x1="' + xi + '" x2="' + (xi + wi) + '" y1="' + Y(v) + '" y2="' + Y(v) + '" stroke="' + PEN + '" stroke-width="22"/>'; });
        for (var q = 0; q < B.I.서랍; q++) { var gy = Y((q + 1) * C.서랍높이); s += RC(xi + 14, gy + 4, wi - 28, C.서랍높이 - 8, '#fff', INK, 6) + '<line x1="' + (xi + wi / 2 - 60) + '" x2="' + (xi + wi / 2 + 60) + '" y1="' + (gy + 60) + '" y2="' + (gy + 60) + '" stroke="' + INK + '" stroke-width="12"/>'; }
        if (B.kind === '이불') [0].concat(B.I.선반).forEach(function (v) { s += '<path d="M' + (xi + wi * .1) + ' ' + Y(v + (v ? 18 : 0)) + ' h' + wi * .8 + ' v-150 q0 -60 -60 -60 h' + (120 - wi * .8) + ' q-60 0 -60 60 Z M' + (xi + wi * .1) + ' ' + (Y(v) - 130) + ' h' + wi * .8 + '" fill="#E9EBE5" stroke="' + PEN + '" stroke-width="5"/>'; });
        if (B.corner) s += RC(x + w - L.dep, yT, L.dep, L.Hs, 'rgba(107,112,103,.12)') + T(x + w - L.dep / 2, y0 - L.Hs * .1, '옆 벽 장에 가림', z * .62);
      } else for (var d = 0; d < B.leaf; d++) { var dx = x + w * d / B.leaf + 2, lw = w / B.leaf - 4, left = B.leaf === 2 ? d === 1 : false; s += RC(dx, yT + 2, lw, L.dh, '#fff', INK, 8) + RC(left ? dx + 26 : dx + lw - 42, y0 - L.Hs * .55, 16, 260, INK); }
      if (on) s += RC(x + 8, yT + 8, w - 16, L.Hs - 16, 'rgba(31,94,46,.07)', GRN, 20);
      s += '<circle cx="' + (x + w / 2) + '" cy="' + (top + z * 1.05) + '" r="' + z * .72 + '" fill="' + (on ? GRN : '#fff') + '" stroke="' + (on ? GRN : INK) + '" stroke-width="6"/>' + T(x + w / 2, top + z * 1.1, B.no, z * .9, { c: on ? '#fff' : INK, w: 600 }) + T(x + w / 2, top + z * 2.5, num(w), z * .9, { c: INK });
      if (press) s += '<rect data-c="bay" data-v="' + B.no + '" x="' + x + '" y="0" width="' + w + '" height="' + (top + z * 3) + '" fill="#fff" fill-opacity="0" style="cursor:pointer"/>'; });
    var yd = top + z * 3.5; s += '<path d="M' + x0 + ' ' + yd + ' H' + x1 + ' M' + x0 + ' ' + (yd - z * .3) + ' v' + z * .6 + ' M' + x1 + ' ' + (yd - z * .3) + ' v' + z * .6 + '" stroke="' + PEN + '" stroke-width="5" fill="none"/>' + T((x0 + x1) / 2, yd + z * .85, '장 길이 ' + num(R.av) + (L.runs.length > 1 ? ' · ' + (ri + 1) + '번 벽' : ''), z * .9);
    s += '<path d="M' + -z * .8 + ' 0 V' + top + ' M' + -z * 1.1 + ' 0 h' + z * .6 + ' M' + -z * 1.1 + ' ' + top + ' h' + z * .6 + '" stroke="' + PEN + '" stroke-width="5" fill="none"/>' + T(-z * 1.4, top / 2, num(top), z * .9, { a: 'end' }) + '</svg>'; return gate(s);
  }
  function geo(L) {   // 벽을 시계 방향으로 이어 놓는다(싱크대 그림과 같은 꼴)
    var R = L.runs, a = R[0].len; if (R.length === 1 || !R[1].joined) { var y = 0; return R.map(function (r) { var g = { x: 0, y: y, ux: 1, uy: 0, nx: 0, ny: 1 }; y += 1900; return g; }); }
    if (R.length === 2) return [{ x: 0, y: 0, ux: 1, uy: 0, nx: 0, ny: 1 }, { x: a, y: 0, ux: 0, uy: 1, nx: -1, ny: 0 }];
    return [{ x: 0, y: a, ux: 0, uy: -1, nx: 1, ny: 0 }, { x: 0, y: 0, ux: 1, uy: 0, nx: 0, ny: 1 }, { x: R[1].len, y: 0, ux: 0, uy: 1, nx: -1, ny: 0 }];
  }
  function top(L) {
    var G = geo(L), P = [], s = '', out = ''; L.runs.forEach(function (r, i) { var g = G[i]; P.push([g.x, g.y], [g.x + g.ux * r.len, g.y + g.uy * r.len], [g.x + g.ux * r.len + g.nx * 1150, g.y + g.uy * r.len + g.ny * 1150], [g.x + g.nx * 1150, g.y + g.ny * 1150]); });
    var X = P.map(function (p) { return p[0]; }), Y = P.map(function (p) { return p[1]; }), x0 = Math.min.apply(null, X), y0 = Math.min.apply(null, Y), w = Math.max.apply(null, X) - x0, h = Math.max.apply(null, Y) - y0, z = Math.max(75, w / 22), side = L.runs.length > 1 ? z * 8.5 : z;
    L.runs.forEach(function (r, i) { var g = G[i], p = function (a, b) { return [Math.round(g.x + g.ux * a + g.nx * b), Math.round(g.y + g.uy * a + g.ny * b)]; }, poly = function (a, b, c, d, f) { return '<polygon points="' + [p(a, c), p(b, c), p(b, d), p(a, d)].join(' ') + '" fill="' + f + '" stroke="' + INK + '" stroke-width="8"/>'; };
      s += '<line x1="' + p(0, 0)[0] + '" y1="' + p(0, 0)[1] + '" x2="' + p(r.len, 0)[0] + '" y2="' + p(r.len, 0)[1] + '" stroke="' + INK + '" stroke-width="' + z * .7 + '" stroke-linecap="square"/>';
      r.bays.forEach(function (B) { s += poly(B.x, B.x + B.b, 0, L.dep, '#fff'); if (B.corner) s += poly(B.x + B.b - L.dep, B.x + B.b, 0, L.dep, '#EDEDE8'); for (var d = 0; d < B.leaf; d++) { var l = B.b / B.leaf, hx = B.leaf === 1 || d === 0 ? B.x : B.x + B.b, tx = hx + (hx === B.x ? l : -l), q = p(hx, L.dep + l), e = p(tx, L.dep), o = p(hx, L.dep); s += '<path d="M' + o + ' L' + q + ' A' + l + ' ' + l + ' 0 0 ' + (hx === B.x ? 0 : 1) + ' ' + e + '" fill="none" stroke="' + PEN + '" stroke-width="5" stroke-dasharray="40 26"/>'; } var c = p(B.corner ? B.x + (B.b - L.dep) / 2 : B.x + B.b / 2, L.dep / 2); s += T(c[0], c[1], B.no, z, { c: INK, w: 600 }); });
      var m = p(r.len / 2, -z * 1.5), an = g.nx > .5 ? 'end' : g.nx < -.5 ? 'start' : 'middle'; out += T(m[0], m[1], (L.runs.length > 1 ? i + 1 + '번 벽 ' : '벽 ') + num(r.len), z * .9, { a: an }); });
    return gate('<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + [x0 - side, y0 - z * 2.6, w + 2 * side, h + z * 3.6].map(Math.round).join(' ') + '" style="width:100%;max-height:400px;font-family:inherit" role="img" aria-label="위에서 본 그림">' + s + out + '</svg>');
  }
  function sheet(L, M) {
    M = M || {}; var css = '@page{size:A4;margin:14mm}body{font-family:"IBM Plex Sans KR","Malgun Gothic",sans-serif;color:' + INK + ';background:#fff;margin:0;padding:28px;font-size:14px;line-height:1.7}h1{font-size:22px;margin:0 0 4px;font-weight:600}h2{font-size:16px;margin:30px 0 8px;padding-bottom:6px;border-bottom:1px solid ' + RULE + ';font-weight:600}.m{color:' + PEN + ';font-size:13px}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid ' + RULE + ';padding:9px 8px;text-align:left}th{color:' + PEN + ';font-weight:500}.r{text-align:right}.fig{border:1px solid ' + RULE + ';border-radius:4px;padding:10px}@media(max-width:700px){body{padding:16px}}@media print{.np{display:none}h2{break-after:avoid}.fig,tr{break-inside:avoid}}', tr = function (a) { return '<tr>' + a.map(function (x, i) { return '<td' + (i ? ' class="r"' : '') + '>' + x + '</td>'; }).join('') + '</tr>'; }, nm = (L.dress ? '드레스룸' : '붙박이장') + ' 설계';
    var h = '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + nm + ' · ' + esc(M.name || '우리 집') + '</title><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@400;500;600&display=swap"><style>' + css + '</style></head><body><h1>' + nm + ' · ' + esc(M.name || '우리 집') + '</h1><div class="m">' + summary(L) + (M.date ? '<br>' + esc(M.date) : '') + '</div><p class="np"><button onclick="print()" style="font:inherit;padding:9px 18px;border:1px solid ' + INK + ';background:#fff;border-radius:4px;cursor:pointer">인쇄 · PDF 저장</button></p>';
    if (M.price) h += '<h2>금액 · 부가세 10% 별도</h2><p style="font-size:18px;margin:0">' + M.price + '</p>'; if (L.warn.length) h += '<h2>먼저 볼 것</h2>' + L.warn.map(function (w) { return '<div>' + esc(w) + '</div>'; }).join('');
    h += '<h2>위에서 본 그림</h2><div class="fig">' + top(L) + '</div>'; L.runs.forEach(function (r, i) { if (r.bad) return; var n = L.runs.length > 1 ? i + 1 + '번 벽 ' : ''; if (!L.dress) h += '<h2>' + n + '앞모습</h2><div class="fig">' + elev(L, i, 'front') + '</div>'; h += '<h2>' + n + '속 모습</h2><div class="fig">' + elev(L, i, 'inner') + '</div>'; });
    h += '<h2>칸 목록</h2><table><tr><th>칸</th><th class="r">폭</th><th class="r">안쪽 폭</th><th class="r">속</th><th class="r">선반 높이</th><th class="r">옷봉 높이</th></tr>' + L.bays.map(function (b) { return tr([b.no + (b.corner ? ' (코너)' : ''), num(b.b), num(b.in), KTEXT[b.kind][0] + (b.I.서랍 ? ' ' + b.I.서랍 + '칸' : ''), b.I.선반.map(num).join(', '), b.I.봉.map(num).join(', ')]); }).join('') + '</table><div class="m">높이는 밑판 위에서 잰 값(mm)입니다.</div>';
    h += '<h2>재단표</h2><table><tr><th>부품</th><th class="r">두께</th><th class="r">가로 × 세로</th><th class="r">장</th></tr>' + L.bom.cut.map(function (c) { return tr([c.n, c.t, num(c.a) + ' × ' + num(c.b), c.q]); }).join('') + Object.keys(L.bom.rods).map(function (k) { return tr(['옷봉', '', '길이 ' + num(k), L.bom.rods[k]]); }).join('') + '</table><div class="m">18T 판 ' + L.bom.m2 + '㎡, 1,220 × 2,440 원장 약 ' + L.bom.sheets + '장(자투리 15%). 서랍 통은 들어 있지 않습니다.</div>';
    h += '<h2>철물</h2><table>' + Object.keys(L.bom.hw).filter(function (k) { return L.bom.hw[k]; }).map(function (k) { return tr([k, L.bom.hw[k]]); }).join('') + '</table><p class="m" style="margin-top:22px">어림 설계입니다. 만들기 전에 가구 업체가 벽·바닥·천장을 다시 재고, 경첩 수와 판 두께를 확정합니다.</p>' + (root.JJMark ? root.JJMark.pageHtml({ behind: true }) : '') + '</body></html>'; return h;
  }

  // ── 평면도에서 벽 뽑기: 방의 변마다 길이와 쓸 수 있는 자리(문·창·문 열리는 자리를 뺀 가장 긴 곳)
  function inPoly(P, x, y) { var c = false; for (var i = 0, j = P.length - 1; i < P.length; j = i++) if ((P[i][1] > y) !== (P[j][1] > y) && x < (P[j][0] - P[i][0]) * (y - P[i][1]) / (P[j][1] - P[i][1]) + P[i][0]) c = !c; return c; }
  function edges(pts, mm) {   // 120mm 안쪽의 턱은 펴고 한 줄로 잇는다
    var A = 0, i, E = [], n = pts.length, p = pts.slice(); for (i = 0; i < n; i++) { var q = p[(i + 1) % n]; A += p[i][0] * q[1] - q[0] * p[i][1]; } if (A < 0) p.reverse();   // 화면에서 시계 방향 — 벽을 보고 서면 왼쪽에서 오른쪽
    for (i = 0; i < n; i++) { var a = p[i], b = p[(i + 1) % n], dx = b[0] - a[0], dy = b[1] - a[1], l = Math.hypot(dx, dy) * mm; if (l < 120) continue; var h = Math.abs(dx) >= Math.abs(dy); if (Math.min(Math.abs(dx), Math.abs(dy)) > .2 * Math.max(Math.abs(dx), Math.abs(dy))) { E.push({ o: 1 }); continue; } E.push({ h: h, s: h ? (dx > 0 ? 1 : -1) : (dy > 0 ? 1 : -1), c: h ? (a[1] + b[1]) / 2 : (a[0] + b[0]) / 2, a: h ? a[0] : a[1], b: h ? b[0] : b[1] }); }
    var M = []; E.forEach(function (e) { var l = M[M.length - 1]; if (l && !e.o && !l.o && l.h === e.h && l.s === e.s && Math.abs(l.c - e.c) * mm < 120) { l.b = e.b; } else M.push(e.o ? e : Object.assign({}, e)); });
    if (M.length > 2) { var f = M[0], z = M[M.length - 1]; if (!f.o && !z.o && f.h === z.h && f.s === z.s && Math.abs(f.c - z.c) * mm < 120) { f.a = z.a; M.pop(); } } return M;
  }
  // opt: { 주방: true } 면 주방을 본다 — 창 아래에도 하부장이 들어가니 창은 막지 않고 적어만 두고, 거실로 트인 자리(벽 없이 다른 방과 붙은 곳)는 뺀다
  function walls(plan, mm, opt) {
    if (!(mm > 0)) return []; var out = [], kit = !!(opt && opt.주방), MIN = kit ? 1200 : 460, LN = kit && plan.그림 && plan.그림.벽선, RC = LN && LN.length ? [] : null;
    // 벽인지 트인 곳인지는 도면의 벽선·창·문 자리로 가린다(이웃 방이 맞닿은 벽과 벽 두께만큼 떨어진 트인 곳을 헷갈리지 않게)
    if (RC) { LN.forEach(function (s) { var t = (s[4] || 200) / mm / 2 + 30 / mm; RC.push(s[0] === 'h' ? [s[1], s[3] - t, s[2], s[3] + t] : [s[3] - t, s[1], s[3] + t, s[2]]); }); (plan.창 || []).concat(plan.문 || []).forEach(function (q) { var t = 150 / mm; RC.push([Math.min(q.x1, q.x2) - t, Math.min(q.y1, q.y2) - t, Math.max(q.x1, q.x2) + t, Math.max(q.y1, q.y2) + t]); }); }
    (plan.rooms || []).forEach(function (r, ri) { if (kit ? !/주방|부엌/.test((r.name || '') + (r.kind || '')) : !/^(방|안방|드레스룸)$/.test(r.kind) && !/드레스|안방|침실|^방\d*$/.test(r.name || '')) return; if (!r.pts || r.pts.length < 3) return;
      var E = edges(r.pts, mm), W = []; E.forEach(function (e, k) { if (e.o) { W.push(null); return; } var len = Math.round(Math.abs(e.b - e.a) * mm / 10) * 10; if (len < 600) { W.push(null); return; }
        var u = e.h ? [e.s, 0] : [0, e.s], n = [-u[1], u[0]], o = e.h ? [e.a, e.c] : [e.c, e.a], at = function (x, y) { return [o[0] + (u[0] * x + n[0] * y) / mm, o[1] + (u[1] * x + n[1] * y) / mm]; }, loc = function (x, y) { var dx = (x - o[0]) * mm, dy = (y - o[1]) * mm; return [dx * u[0] + dy * u[1], dx * n[0] + dy * n[1]]; }, bl = [], win = [];
        (plan.문 || []).forEach(function (d) { var a = loc(d.x1, d.y1), b = loc(d.x2, d.y2), w = Math.hypot(b[0] - a[0], b[1] - a[1]); if (!(w > 300)) return;
          if (Math.abs(a[1] - b[1]) < 150 && Math.abs((a[1] + b[1]) / 2) < 260) { var lo = Math.min(a[0], b[0]) - 50, hi = Math.max(a[0], b[0]) + 50; if (hi > 0 && lo < len) bl.push([lo, hi, '문']); }
          if (d.cx == null) return; var t = loc(d.cx, d.cy), R2 = w + 50, vt = [t[0] - a[0], t[1] - a[1]], vb = [b[0] - a[0], b[1] - a[1]], x, y, m0 = 1e9, m1 = -1e9, mid = at((t[0] + b[0]) / 2, (t[1] + b[1]) / 2); if (!inPoly(r.pts, mid[0], mid[1])) return;   // 밖으로 열리는 문
          for (x = 25; x < len; x += 50) for (y = 25; y < 600; y += 50) { var v = [x - a[0], y - a[1]]; if (v[0] * vt[0] + v[1] * vt[1] >= 0 && v[0] * vb[0] + v[1] * vb[1] >= 0 && Math.hypot(v[0], v[1]) < R2) { m0 = Math.min(m0, x - 25); m1 = Math.max(m1, x + 25); } }
          if (m1 > m0) bl.push([m0, m1, '문 여는 자리']); });
        (plan.창 || []).forEach(function (w) { var a = loc(w.x1, w.y1), b = loc(w.x2, w.y2), lx = Math.abs(a[0] - b[0]), ly = Math.abs(a[1] - b[1]), my = (a[1] + b[1]) / 2; if (lx < 250 || lx < ly || my > 120 || my < -450) return; var lo = Math.min(a[0], b[0]) - 50, hi = Math.max(a[0], b[0]) + 50; if (hi > 0 && lo < len) (kit ? win : bl).push([lo, hi, '창']); });
        if (kit) { var ga = -1, x2; for (x2 = 25; x2 < len + 50; x2 += 50) { var q2 = at(x2, -80), op = x2 < len && (RC ? ![0, -60, -120, -180].some(function (d) { var g = at(x2, d); return RC.some(function (c) { return g[0] >= c[0] && g[0] <= c[2] && g[1] >= c[1] && g[1] <= c[3]; }); }) : plan.rooms.some(function (z) { return z !== r && z.pts && z.pts.length > 2 && inPoly(z.pts, q2[0], q2[1]); })); if (op && ga < 0) ga = x2 - 25; if (!op && ga >= 0) { if (x2 - 25 - ga >= 200) bl.push([ga, Math.min(len, x2 - 25), '트임']); ga = -1; } } }
        bl = bl.map(function (b) { return [Math.max(0, Math.round(b[0] / 10) * 10), Math.min(len, Math.round(b[1] / 10) * 10), b[2]]; }).sort(function (a, b) { return a[0] - b[0]; }); var best = [0, 0], p = 0; bl.concat([[len, len]]).forEach(function (b) { if (b[0] - p > best[1] - best[0]) best = [p, b[0]]; p = Math.max(p, b[1]); });
        var fr = 0, cx = (best[0] + best[1]) / 2, q; for (fr = 100; fr < 9000; fr += 50) { q = at(cx, fr); if (!inPoly(r.pts, q[0], q[1])) break; }
        if (fr < 700) best = [0, 0]; if (kit && best[1] - best[0] < MIN) best = [0, 0];   // 앞이 70cm 안 되는 자리에는 장을 놓지 않는다
        W.push({ k: k, len: len, s: best[0], e: best[1], use: best[1] - best[0], 왼: best[0] < 60 ? '벽' : '열림', 오른: best[1] > len - 60 ? '벽' : '열림', 앞: fr, 막힘: bl, 창: win, p: [at(0, 0), at(len, 0)], up: [at(best[0], 0), at(best[1], 0)], n: n }); });
      var ok = W.filter(function (w) { return w && w.use >= MIN; }); if (ok.length) out.push({ i: ri, name: r.name || r.kind, kind: r.kind, pts: r.pts, walls: W, n: W.length }); });
    return out;
  }
  root.JJCloset = { C: C, KINDS: KINDS, KTEXT: KTEXT, layout: layout, walls: walls, edges: edges, pack: pack, summary: summary, memo: memo, elev: elev, top: top, sheet: sheet };
  if (typeof module !== 'undefined' && module.exports) module.exports = root.JJCloset;
})(typeof window !== 'undefined' ? window : globalThis);
