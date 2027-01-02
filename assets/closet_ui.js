/* 붙박이장·드레스룸 설계 화면 (2027-01-02). 우리 집 도면에서 벽을 고르거나 벽 길이만 넣으면 칸이 저절로 나뉜다. 셈과 그림은 closet_plan.js.
   쉬운 도면 화면(cad_easy.js)과 홀로 화면(closet/index.html)이 같이 쓴다. 글을 만들어 주고(html) 누름을 받는다(press·input) — 다시 그리는 일은 부른 쪽이 한다.
   var U = JJClosetUI.start({ rooms: JJCloset.walls(평면, 척도) 또는 null, kind, ceil }); el.innerHTML = JJClosetUI.html(U); JJClosetUI.press(U, 누른 것) → true 면 다시 그림; U.L = 지금 설계 */
(function (root) {
  'use strict';
  var C = root.JJCloset, NM = ['가', '나', '다', '라', '마', '바', '사', '아', '자', '차', '카', '타'], INK = '#1C1F1B', PEN = '#6B7067', GRN = '#1F5E2E';
  var ICON = { 붙박이장: '<svg viewBox="0 0 64 56" fill="none" stroke="#1C1F1B" stroke-width="2.5"><path d="M8 4h48v48H8zM24 4v48M40 4v48M20 26v6M28 26v6M44 26v6"/></svg>', 드레스룸: '<svg viewBox="0 0 64 56" fill="none" stroke="#1C1F1B" stroke-width="2.5"><path d="M8 4h48v48H8zM36 4v48M8 12h28M36 20h20M36 36h20M16 12v4M28 12v4M11 22l5-6 5 6v18H11zM23 22l5-6 5 6v18H23z"/></svg>' };
  var SHAPE = { 1: ['일자', 'M8 14H56'], 2: ['ㄱ자', 'M8 10H54V46'], 3: ['ㄷ자', 'M10 46V10H54V46'] };
  function num(v) { return Number(v).toLocaleString('ko-KR'); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function B(k, v, on, t, cls) { return '<button type="button" data-c="' + k + '" data-v="' + v + '" aria-pressed="' + !!on + '"' + (cls ? ' class="' + cls + '"' : '') + '>' + t + '</button>'; }

  function start(o) { var R = o.rooms && o.rooms.length ? o.rooms : null; return make({ kind: o.kind === '드레스룸' ? '드레스룸' : '붙박이장', ceil: o.ceil || 2300, rooms: R, man: !R, r: -1, w: [], shape: 1, cm: [240, 180, 180], ends: ['벽', '벽'], fix: {}, n: {}, kinds: {}, k3: 3, sel: 0, mode: 'inner', ri: 0 }); }
  function clear(U) { U.n = {}; U.kinds = {}; U.sel = 0; U.ri = 0; U.fix = {}; }
  // 고른 벽을 이어진 차례로 늘어놓는다. 앞 벽의 끝 모서리와 다음 벽의 시작 모서리가 비어 있고 안쪽으로 꺾일 때만 ㄱ자로 잇는다
  function chain(U) {
    var R = U.rooms[U.r], n = R.n, L = U.w.slice().sort(function (a, b) { return a - b; }), j = function (a, b) { var p = R.walls[a], q = R.walls[b]; return (a + 1) % n === b && p.오른 === '벽' && q.왼 === '벽' && Math.abs(p.n[0] * (q.p[1][0] - q.p[0][0]) + p.n[1] * (q.p[1][1] - q.p[0][1])) > 1 && p.n[0] * (q.p[1][0] - q.p[0][0]) + p.n[1] * (q.p[1][1] - q.p[0][1]) > 0; };
    if (L.length > 1) for (var t = 0; t < L.length; t++) { if (!j(L[L.length - 1], L[0])) break; L.push(L.shift()); }   // 끝 벽과 첫 벽이 이어지면 돌려 놓는다
    return L.map(function (w, i) { return { w: w, join: i > 0 && j(L[i - 1], w) }; });
  }
  // 기기에 남은 값이 망가졌어도 열리게 범위 안으로 자른다
  function tidy(U) { var ob = function (v) { return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; }, cut = function (v, a, b) { v = Number(v); return v >= a ? Math.min(b, v) : a; };
    U.kind = U.kind === '드레스룸' ? '드레스룸' : '붙박이장'; U.cm = [0, 1, 2].map(function (i) { return cut((U.cm || [])[i], 0, 900); }); U.ceil = Math.round(cut(U.ceil || 2300, 1900, 4000)); U.shape = Math.round(cut(U.shape, 1, 3)); U.k3 = Math.round(cut(U.k3, 2, 4)); U.ends = [0, 1].map(function (i) { return (U.ends || [])[i] === '열림' ? '열림' : '벽'; }); U.n = ob(U.n); U.kinds = ob(U.kinds); U.fix = ob(U.fix); U.w = Array.isArray(U.w) ? U.w : []; if (!U.rooms) U.man = true;
    Object.keys(U.kinds).forEach(function (k) { if (!Array.isArray(U.kinds[k])) delete U.kinds[k]; }); if (!U.man) { var R = U.rooms[U.r]; if (!R) { U.r = -1; U.w = []; } else { U.w = U.w.filter(function (i) { return R.walls[i] && R.walls[i].use >= 460; }); Object.keys(U.fix).forEach(function (i) { var w = R.walls[i], v = Number(U.fix[i]); if (!w || !(v > 0)) delete U.fix[i]; else U.fix[i] = Math.min(v, w.len + 200); }); } } }
  function make(U) {
    tidy(U);
    var W = []; if (U.man) { var m = U.kind === '드레스룸' ? U.shape : 1; for (var i = 0; i < m; i++) W.push({ len: Math.round((Number(U.cm[i]) || 0) * 10), 왼: i ? '벽' : U.ends[0], 오른: i < m - 1 ? '벽' : U.ends[1], 이어짐: i > 0 }); }
    else if (U.r >= 0 && U.w.length) W = chain(U).map(function (c) { var w = U.rooms[U.r].walls[c.w]; return { len: U.fix[c.w] || w.use, 왼: w.왼, 오른: w.오른, 앞: w.앞 - (U.kind === '드레스룸' && U.w.some(function (x) { var v = U.rooms[U.r].walls[x]; return v.n[0] * w.n[0] + v.n[1] * w.n[1] < -.9; }) ? C.C.깊이.드레스룸 : 0), 이어짐: c.join }; });
    W.forEach(function (w, i) { w.칸수 = U.n[i] || 0; w.칸 = U.kinds[i] || []; }); U.L = W.length ? C.layout({ 종류: U.kind, 천장: U.ceil, 서랍단: U.k3, 벽: W }) : null; if (U.L && U.ri >= U.L.runs.length) U.ri = 0; if (U.L && !U.L.bays.some(function (b) { return b.no === U.sel; })) U.sel = 0; return U;
  }
  function room(U) { return U.man || U.r < 0 ? '' : U.rooms[U.r].name; }

  function roomSvg(U) {
    var R = U.rooms[U.r], X = R.pts.map(function (p) { return p[0]; }), Y = R.pts.map(function (p) { return p[1]; }), x0 = Math.min.apply(null, X), y0 = Math.min.apply(null, Y), w = Math.max.apply(null, X) - x0, h = Math.max.apply(null, Y) - y0, z = Math.max(w, h) / 16, pad = z * 3.4, s = '<polygon points="' + R.pts.map(function (p) { return p.join(','); }).join(' ') + '" fill="#F7F6F2" stroke="' + PEN + '" stroke-width="' + z * .1 + '"/>', hit = '';
    R.walls.forEach(function (W, i) { if (!W) return; var on = U.w.indexOf(i) >= 0, ok = W.use >= 460, a = W.p[0], b = W.p[1], L = Math.hypot(b[0] - a[0], b[1] - a[1]), at = function (v) { return [a[0] + (b[0] - a[0]) * v / W.len, a[1] + (b[1] - a[1]) * v / W.len]; }, ln = function (p, q, c, k) { return '<line x1="' + p[0] + '" y1="' + p[1] + '" x2="' + q[0] + '" y2="' + q[1] + '" stroke="' + c + '" stroke-width="' + k + '"/>'; };
      s += ln(a, b, '#C9CDC4', z * .55); if (ok) s += ln(W.up[0], W.up[1], on ? GRN : INK, z * .55);
      if (on) { var d = 600 * L / W.len, q = function (p) { return [p[0] + W.n[0] * d, p[1] + W.n[1] * d]; }; s += '<polygon points="' + [W.up[0], W.up[1], q(W.up[1]), q(W.up[0])].join(' ') + '" fill="#1F5E2E" fill-opacity=".14" stroke="' + GRN + '" stroke-width="' + z * .1 + '"/>'; }
      if (ok) { var c = at((W.s + W.e) / 2), tx = c[0] + W.n[0] * z * 2.3, ty = c[1] + W.n[1] * z * 2.3; s += '<circle cx="' + tx + '" cy="' + ty + '" r="' + z * .95 + '" fill="' + (on ? GRN : '#fff') + '" stroke="' + (on ? GRN : INK) + '" stroke-width="' + z * .1 + '"/><text x="' + tx + '" y="' + (ty + z * .05) + '" font-size="' + z * 1.05 + '" font-weight="600" fill="' + (on ? '#fff' : INK) + '" text-anchor="middle" dominant-baseline="middle">' + NM[i % 12] + '</text>'; hit += '<line data-c="wall" data-v="' + i + '" x1="' + (a[0] + W.n[0] * z) + '" y1="' + (a[1] + W.n[1] * z) + '" x2="' + (b[0] + W.n[0] * z) + '" y2="' + (b[1] + W.n[1] * z) + '" stroke="#fff" stroke-opacity="0" stroke-width="' + z * 3.4 + '" style="cursor:pointer"/>'; }
      W.막힘.concat(U.kind === '싱크대' ? W.창 : []).forEach(function (m) { if (m[2] === '문 여는 자리' || m[1] - m[0] < 200) return; var c = at((m[0] + m[1]) / 2); s += '<text x="' + (c[0] - W.n[0] * z * 1.2) + '" y="' + (c[1] - W.n[1] * z * 1.2) + '" font-size="' + z * .85 + '" fill="' + PEN + '" text-anchor="middle" dominant-baseline="middle">' + m[2] + '</text>'; }); });
    s = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' + [x0 - pad, y0 - pad, w + 2 * pad, h + 2 * pad].map(function (v) { return Math.round(v * 10) / 10; }).join(' ') + '" style="width:100%;max-height:360px;font-family:inherit" role="img" aria-label="' + esc(R.name) + ' 벽 그림. 아래 단추로도 고를 수 있습니다">' + s + hit + '</svg>'; return root.JJGate ? root.JJGate(s) : root.JJMark ? root.JJMark.addSvg(s) : '';
  }
  function html(U) {
    var h = '<div class="cz"><h3>무엇을 만드시나요</h3><div class="two">' + B('kind', '붙박이장', U.kind === '붙박이장', ICON.붙박이장 + '붙박이장<small>문이 달린 옷장</small>', 'pic') + B('kind', '드레스룸', U.kind === '드레스룸', ICON.드레스룸 + '드레스룸<small>문 없이 열린 옷장</small>', 'pic') + '</div>', L = U.L, d = U.kind === '드레스룸', H = '<label class="f" for="czH">천장 높이</label><div class="cm"><input id="czH" data-ci="ceil" type="number" inputmode="numeric" min="190" max="400" value="' + U.ceil / 10 + '"><span>cm</span></div>' + (U.msg ? '<p class="s" role="status" style="margin-top:8px;color:#8a4b0f">' + esc(U.msg) + '</p>' : '');
    if (!U.man) {
      h += '<h3>어느 방에 놓을까요</h3><div class="row">' + U.rooms.map(function (r, i) { return B('room', i, U.r === i, esc(r.name)); }).join('') + '</div>';
      if (U.r >= 0) { var R = U.rooms[U.r]; h += '<h3>어느 벽에 놓을까요</h3><p class="s">' + (d ? '벽을 누르세요. 셋까지 고를 수 있습니다.' : '장을 놓을 벽을 누르세요.') + (R.walls.some(function (w) { return w && w.막힘.some(function (b) { return b[2] !== '창'; }); }) ? ' 문과 창, 문이 열리는 자리는 비웠습니다.' : ' 이 방은 도면에서 문 자리를 찾지 못했습니다. 문이 있는 벽이면 아래에서 길이를 줄여 주세요.') + '</p><div class="fig">' + roomSvg(U) + '</div><div class="row">' + R.walls.map(function (w, i) { return w && w.use >= 460 ? B('wall', i, U.w.indexOf(i) >= 0, NM[i % 12] + '<small>' + num(w.use / 10) + 'cm</small>') : ''; }).join('') + '</div>';
        if (U.w.length) h += U.w.map(function (i) { var w = R.walls[i]; return '<label class="f" for="czL' + i + '">' + NM[i % 12] + ' 벽에서 쓸 길이 (도면에서 잰 값 ' + num(w.use / 10) + 'cm)</label><div class="cm"><input id="czL' + i + '" data-ci="fix" data-v="' + i + '" type="number" inputmode="numeric" min="40" max="900" value="' + (U.fix[i] || w.use) / 10 + '"><span>cm</span></div>'; }).join('') + '<p class="s" style="margin-top:8px">줄자로 잰 길이가 다르면 고쳐 주세요.</p>'; }
      if (U.w.length) h += H;
      h += '<p style="margin-top:14px">' + B('man', 1, false, '벽 길이를 직접 넣기') + '</p>';
    } else {
      if (d) h += '<h3>모양</h3><div class="three">' + [1, 2, 3].map(function (k) { return B('shape', k, U.shape === k, '<svg viewBox="0 0 64 56" fill="none" stroke="#1C1F1B" stroke-width="5" stroke-linecap="square"><path d="' + SHAPE[k][1] + '"/></svg>' + SHAPE[k][0], 'pic'); }).join('') + '</div>';
      h += '<h3>벽 길이</h3>' + Array.apply(null, { length: d ? U.shape : 1 }).map(function (_x, i) { return '<label class="f" for="czW' + i + '">' + (d && U.shape > 1 ? i + 1 + '번 벽' : '장을 놓을 벽') + '</label><div class="cm"><input id="czW' + i + '" data-ci="cm" data-v="' + i + '" type="number" inputmode="numeric" min="40" max="900" value="' + U.cm[i] + '"><span>cm</span></div>'; }).join('') + '' + H;
      h += ['왼쪽 끝', '오른쪽 끝'].map(function (n, i) { return '<label class="f">' + n + '</label><div class="row" role="group" aria-label="' + n + '">' + B('end' + i, '벽', U.ends[i] === '벽', '벽에 닿음') + B('end' + i, '열림', U.ends[i] === '열림', '열려 있음') + '</div>'; }).join('') + (U.rooms ? '<p style="margin-top:14px">' + B('man', 0, false, '우리 집 도면에서 고르기') + '</p>' : '');
    }
    if (!L) return h + '</div>';
    var warn = L.warn.filter(function (w, i) { return L.warn.indexOf(w) === i; }), W = '<ul class="w">' + warn.map(function (w) { return '<li>' + esc(w) + '</li>'; }).join('') + '</ul>'; if (!L.ok) return h + W + '</div>';
    var mode = L.dress && U.mode === 'front' ? 'inner' : U.mode, r = L.runs[U.ri]; if (r.bad) { U.ri = L.runs.indexOf(L.runs.filter(function (x) { return !x.bad; })[0]); r = L.runs[U.ri]; }
    h += '<h3>칸 나누기</h3><p class="s">칸을 누르면 속을 바꿀 수 있습니다.</p>' + (L.runs.length > 1 ? '<div class="row">' + L.runs.map(function (x, i) { return x.bad ? '' : B('run', i, U.ri === i, i + 1 + '번 벽'); }).join('') + '</div>' : '');
    h += '<div class="seg">' + [['inner', '속 모습'], ['front', '앞모습'], ['top', '위에서']].filter(function (x) { return !(L.dress && x[0] === 'front'); }).map(function (x) { return B('mode', x[0], mode === x[0], x[1]); }).join('') + '</div><div class="fig">' + (mode === 'top' ? C.top(L) : C.elev(L, U.ri, mode, U.sel, true)) + '</div><p class="s">' + esc(C.summary(L)) + '</p>' + (warn.length ? W : '');
    if (r.n) h += '<div class="cnt"><button type="button" data-c="n" data-v="-1" aria-label="칸 줄이기"' + (r.n <= r.lo ? ' disabled' : '') + '>−</button><b aria-live="polite">' + r.n + '칸</b><button type="button" data-c="n" data-v="1" aria-label="칸 늘리기"' + (r.n >= r.hi ? ' disabled' : '') + '>+</button>' + (U.n[U.ri] ? '<button type="button" class="t" data-c="auto" data-v="0">알아서 나누기</button>' : '') + '</div>';
    var b = L.bays.filter(function (x) { return x.no === U.sel; })[0]; h += '<h3 id="czK">' + (b ? b.no + '번 칸에 무엇을 넣을까요' : '칸마다 속 고르기') + '</h3><div class="row">' + L.bays.filter(function (x) { return x.run === U.ri; }).map(function (x) { return B('bay', x.no, U.sel === x.no, x.no + '번<small>' + C.KTEXT[x.kind][0] + '</small>'); }).join('') + '</div>';
    if (b) { h += '<div class="three kinds" style="margin-top:12px">' + C.KINDS.map(function (k) { var no = k === '서랍' && (b.corner || b.b > C.C.서랍폭); return '<button type="button" data-c="set" data-v="' + k + '" aria-pressed="' + (b.kind === k) + '"' + (no ? ' disabled' : '') + '>' + C.KTEXT[k][0] + '<small>' + (no ? (b.corner ? '모서리 칸은 안 됩니다' : '폭 1m 넘는 칸은 안 됩니다') : C.KTEXT[k][1]) + '</small></button>'; }).join('') + '</div>'; if (b.kind === '서랍') h += '<label class="f">서랍 몇 칸</label><div class="row">' + [2, 3, 4].map(function (k) { return B('k3', k, L.k === k, k + '칸'); }).join('') + '</div>'; }
    h += '<details' + (U.more ? ' open' : '') + ' data-cd="1"><summary>재단표와 철물 보기 (만드는 분께)</summary><table><tr><th>부품</th><th>가로 × 세로 (mm)</th><th>장</th></tr>' + L.bom.cut.map(function (c) { return '<tr><td>' + c.n + ' ' + c.t + 'T</td><td>' + num(c.a) + ' × ' + num(c.b) + '</td><td>' + c.q + '</td></tr>'; }).join('') + '</table><table style="margin:12px 0 16px">' + Object.keys(L.bom.hw).filter(function (k) { return L.bom.hw[k]; }).map(function (k) { return '<tr><td>' + k + '</td><td>' + L.bom.hw[k] + '</td></tr>'; }).join('') + '<tr><td>18T 원장(1,220 × 2,440)</td><td>약 ' + L.bom.sheets + '장</td></tr></table></details>';
    return h + '<p style="margin-top:16px">' + B('print', 1, false, '설계도 인쇄 · PDF 저장') + '</p></div>';
  }
  function press(U, t) {
    var k = t.getAttribute('data-c'), v = t.getAttribute('data-v'), n = Number(v); if (t.disabled) return false; U.msg = '';
    if (k === 'kind') { if (U.kind === v) return false; U.kind = v; clear(U); if (v === '붙박이장') U.w = U.w.slice(0, 1); }
    else if (k === 'room') { if (U.r === n) return false; U.r = n; U.w = []; clear(U); }
    else if (k === 'wall') { var i = U.w.indexOf(n); if (U.kind === '붙박이장') U.w = i >= 0 ? [] : [n]; else if (i >= 0) U.w.splice(i, 1); else if (U.w.length < 3) U.w.push(n); else return false; var f = U.fix; clear(U); U.w.forEach(function (x) { if (f[x]) U.fix[x] = f[x]; }); }
    else if (k === 'man') { U.man = !!n; clear(U); } else if (k === 'shape') { U.shape = n; clear(U); } else if (k === 'end0' || k === 'end1') U.ends[k === 'end0' ? 0 : 1] = v;
    else if (k === 'mode') U.mode = v; else if (k === 'run') { U.ri = n; U.sel = 0; } else if (k === 'bay') U.sel = U.sel === n ? 0 : n;
    else if (k === 'n') { U.n[U.ri] = U.L.runs[U.ri].n + n; U.sel = 0; if (U.L.runs[U.ri].next) U.kinds[U.ri] = []; } else if (k === 'auto') { delete U.n[U.ri]; U.sel = 0; } else if (k === 'k3') U.k3 = n;
    else if (k === 'set') { var b = U.L.bays.filter(function (x) { return x.no === U.sel; })[0]; if (!b) return false; var a = U.L.runs[b.run].bays.map(function (x) { return x.kind; }); a[b.j] = v; U.kinds[b.run] = a; U.mode = 'inner'; }
    else if (k === 'print') { print(U); return false; } else return false;
    make(U); return true;
  }
  // 숫자를 쓰는 동안: 글자판이 닫히지 않게 다 쓴 뒤(change)에 부른다
  function input(U, t) { var k = t.getAttribute('data-ci'), v = Number(t.value); if (!k) return false; if (!(v >= 0)) v = 0; U.msg = k === 'ceil' ? (v && (v < 190 || v > 400) ? '천장 높이는 190cm에서 400cm까지 넣을 수 있습니다.' : '') : v > 900 ? '한 벽은 900cm까지 넣을 수 있습니다.' : ''; if (k === 'cm') U.cm[Number(t.getAttribute('data-v'))] = Math.min(900, v); else if (k === 'ceil') U.ceil = Math.round(Math.max(190, Math.min(400, v || 230)) * 10); else if (k === 'fix') { var w = U.rooms[U.r].walls[Number(t.getAttribute('data-v'))], m = Math.round(Math.min(900, v) * 10); if (m > w.len + 200) { m = w.len; U.msg = '도면의 벽보다 길어 벽 길이 ' + w.len / 10 + 'cm로 맞췄습니다. 실제로 더 길면 「벽 길이를 직접 넣기」를 눌러 주세요.'; } if (!m || m === w.use) delete U.fix[w.k]; else U.fix[Number(t.getAttribute('data-v'))] = m; } U.sel = 0; make(U); return true; }
  function print(U) { if (!U.L || !U.L.ok) return; var w = root.open('', '_blank'); if (!w) { alert('새 창이 막혀 있습니다. 팝업을 허용해 주세요.'); return; } w.document.open(); w.document.write(C.sheet(U.L, { name: (U.name ? U.name + ' ' : '') + room(U), date: new Date().toLocaleDateString('ko-KR'), price: U.price || '' })); w.document.close(); }
  // 숫자를 쓰다가 곧바로 단추를 누르면, 다시 그리느라 그 누름이 사라지지 않게 누름이 끝난 뒤에 그린다
  var tm, down = false; root.document.addEventListener('mousedown', function () { down = true; }, true); ['mouseup', 'dragend', 'blur'].forEach(function (n) { root.addEventListener(n, function () { down = false; }, n !== 'blur'); });
  function later(f) { clearTimeout(tm); tm = setTimeout(function () { if (down) later(f); else f(); }, 60); }
  root.JJClosetUI = { chain: chain, roomSvg: roomSvg, later: later, start: start, make: make, html: html, press: press, input: input, room: room, print: print };
})(window);
