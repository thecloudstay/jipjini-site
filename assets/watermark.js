/* 집지니 도면 표식 (2026-12-28 대표 「워터마크 항상 박도록 할 것, 특히 고객 송부할 때, 데이터 유출 관점」)
   밖으로 나가는 도면·그림에 비스듬히 되풀이되는 옅은 글을 넣는다. 자리마다 따로 짜지 말고 이 파일만 쓴다.
   값(이름·번호 규칙·각도·간격·짙기)은 아래 SPEC 한 줄에만 있다. 파이썬(tools/render/watermark.py)은 이 파일에서 SPEC 을 읽어 쓴다 — 두 벌이 갈라지지 않게.
   글: 한 줄은 번호만 촘촘히, 다음 줄은 「집지니 jipjini.com · 날짜」. 번호가 없으면 이름 줄만. 번호는 콘솔이 매긴 것(Q-·R-·PL-·WO-·DO- 와 정해진 자릿수)만 받고 나머지는 버린다(clean).
   밝은 바탕에는 어둡게, 어두운 벽에는 밝게 얹는다. 빈자리에는 작고 짙은 번호를 드문드문 더 넣어 밝기를 올려도 남게 한다(번호가 있는 그림에 구울 때).
     JJMark.set({ id })              이 화면의 번호(뒤로는 따로 안 줘도 됨)
     JJMark.canvas(g, x, y, w, h)    그림에 굽기        JJMark.addSvg(글)   도형 그림 글에 넣기      JJMark.svg(x, y, w, h)  도형 조각
     JJMark.img(그림칸)              사진 칸: 구울 수 있으면 굽고, 다른 곳 그림이라 못 구우면 위에 덮는다
     JJMark.pageHtml({ behind })     종이 쪽마다(인쇄·피디에프)   JJMark.page({ screen })  쪽 전체에 바로 붙이기
     JJMark.gl(THREE, renderer)      입체 화면에 굽기: { size(가로, 세로), draw() }
   끄는 선택지는 두지 않는다. 직원이 고치는 편집 화면은 이 파일을 부르지 않을 뿐이고, 내보낼 때는 늘 들어간다. 이 파일을 못 불러오면 화면은 원본을 보이지 않는다. */
(function (root) {
  'use strict';
  var SPEC = /*SPEC*/{"name":"집지니 jipjini.com","rule":"^(Q-20[0-9]{6}-[0-9]{6}(-[A-Z0-9]{1,2})?|Q-20[0-9]{2}-[0-9]{3}|(R|DO)-20[0-9]{6}-[0-9]{6}|(PL|WO)-[0-9]{6}-[0-9]{6}-[A-Z0-9]{1,4})$","angle":-30,"dark":0.12,"light":0.34,"ink":28,"div":84,"edge":70,"gap":2.5,"row":4,"small":0.5,"smallDark":0.5}/*SPEC*/;
  var NAME = SPEC.name, ANGLE = SPEC.angle, ALPHA = SPEC.dark, INK = '#1C1F1B', FAMILY = "'IBM Plex Sans KR',Pretendard,'Apple SD Gothic Neo','Malgun Gothic','Noto Sans CJK KR',sans-serif";
  var CTX = { id: '' }, RULE = new RegExp(SPEC.rule);
  function clean(v) { v = String(v == null ? '' : v); return RULE.test(v) ? v : ''; }
  function today() { var d = new Date(Date.now() + 9 * 3600e3); return d.toISOString().slice(0, 10); }
  function parts(o) { o = o || {}; var id = clean(o.id != null ? o.id : CTX.id), d = /^\d{4}-\d\d-\d\d$/.test(o.date || '') ? o.date : today(); return id ? [id, NAME + ' · ' + d] : [NAME]; }
  function text(o) { var p = parts(o); return p.length > 1 ? NAME + ' · ' + p[0] + p[1].slice(NAME.length) : NAME; }
  function wide(t) { var w = 0; for (var i = 0; i < t.length; i++) w += /[가-힣]/.test(t[i]) ? 0.95 : /[ ·.]/.test(t[i]) ? 0.3 : 0.58; return w; }
  // 글 자리: 가운데를 기준으로 기운 줄. 번호 줄과 이름 줄이 번갈아, 같은 줄끼리는 반 칸씩 어긋나게. [가로, 세로, 몇째 글]
  function spots(w, h, T, o) {
    var fs = (o && o.size) || Math.min(Math.sqrt(w * h) / SPEC.div, Math.min(w, h) / SPEC.edge) * (T.length > 1 ? 1 : 1.25), dy = fs * SPEC.row, a = ANGLE * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), R = Math.hypot(w, h) / 2, out = [], J = Math.ceil(R / dy), n = T.length;
    for (var j = -J; j <= J; j++) { var k = ((j % n) + n) % n, L = wide(T[k]) * fs + fs * SPEC.gap, I = Math.ceil(R / L) + 1, half = Math.abs(Math.floor(j / n) % 2) * 0.5;
      for (var i = -I; i <= I; i++) { var u = (i + half) * L, v = j * dy, x = w / 2 + u * c - v * s, y = h / 2 + u * s + v * c, m = L * 0.5; if (x > -m && x < w + m && y > -m && y < h + m) out.push([x, y, k]); } }
    return { fs: fs, at: out };
  }
  function write(g, x, y, T, S, col, line) {
    g.font = '600 ' + S.fs.toFixed(1) + 'px ' + FAMILY; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round'; g.lineWidth = S.fs * 0.14;
    S.at.forEach(function (p) { g.save(); g.translate(x + p[0], y + p[1]); g.rotate(ANGLE * Math.PI / 180); if (line) { g.strokeStyle = line; g.strokeText(T[p[2]], 0, 0); } g.fillStyle = col; g.fillText(T[p[2]], 0, 0); g.restore(); });
  }
  // 바탕을 모르는 곳(입체 위에 얹는 막): 어두운 글에 흰 테두리
  function film(g, x, y, w, h, o) { var T = parts(o); g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); g.globalAlpha = (o && o.alpha) || ALPHA; write(g, x, y, T, spots(w, h, T, o), INK, '#fff'); g.restore(); }
  // 그림에 굽기: 화소마다 바탕 밝기를 보고 어둡게 또는 밝게. 다른 곳 그림이 섞인 판이면 여기서 막혀 오류가 난다(부른 쪽이 덮거나 가린다). x·y·w·h 는 화소
  function canvas(g, x, y, w, h, o) {
    x = Math.round(x); y = Math.round(y); w = Math.round(w); h = Math.round(h); var T = parts(o), S = spots(w, h, T, o), D = g.getImageData(x, y, w, h), d = D.data, c = document.createElement('canvas'); c.width = w; c.height = h; var q = c.getContext('2d', { willReadFrequently: true });
    write(q, 0, 0, T, S, '#000'); var m = q.getImageData(0, 0, w, h).data, al = (o && o.alpha) || SPEC.dark, i, k, a, l;
    var P, z, bw, bh; if (T.length > 1 && !(o && o.plain)) { var fs = Math.max(9, S.fs * SPEC.small);
      bw = Math.ceil(wide(T[0]) * fs + fs); bh = Math.ceil(fs * 1.5); P = blanks(d, m, w, h, bw, bh); q.clearRect(0, 0, w, h); q.font = '600 ' + fs.toFixed(1) + 'px ' + FAMILY; q.textAlign = 'center'; q.textBaseline = 'middle'; P.forEach(function (p) { q.fillText(T[0], p[0], p[1]); }); z = P.length ? q.getImageData(0, 0, w, h).data : null; }
    for (i = 0; i < d.length; i += 4) { if (m[i + 3]) { a = m[i + 3] / 255; l = d[i] * 0.3 + d[i + 1] * 0.59 + d[i + 2] * 0.11; for (k = 0; k < 3; k++) d[i + k] = l > 110 ? d[i + k] + (SPEC.ink - d[i + k]) * a * al : d[i + k] + (255 - d[i + k]) * a * SPEC.light; }
      if (z && z[i + 3]) { a = z[i + 3] / 255 * SPEC.smallDark; for (k = 0; k < 3; k++) d[i + k] += (SPEC.ink - d[i + k]) * a; } }
    g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.putImageData(D, x, y); g.restore();
    return { 큰글: S.at.length, 작은글: P || [], 작은크기: [bw || 0, bh || 0] };
  }
  // 작은 번호를 놓을 빈자리: 옅은 글도 도면 선·글자도 없는 고른 밝은 칸. 그림을 6×6 으로 나눠 칸마다 하나까지
  function blanks(d, m, w, h, bw, bh) {
    var out = [], N = 6, st = Math.max(1, Math.round(bh / 9)), ok = function (x0, y0) { var r = -1, g = 0, b = 0; for (var y = y0; y < y0 + bh; y += st) for (var x = x0; x < x0 + bw; x += st) { var i = (y * w + x) * 4; if (r < 0) { r = d[i]; g = d[i + 1]; b = d[i + 2]; if (r + g + b < 540) return false; } else if (Math.abs(d[i] - r) > 5 || Math.abs(d[i + 1] - g) > 5 || Math.abs(d[i + 2] - b) > 5) return false; } return true; };
    for (var j = 0; j < N; j++) for (var i = 0; i < N; i++) { var X0 = w * i / N, Y0 = h * j / N, cw = w / N - bw, ch = h / N - bh, hit = null; if (cw < 1 || ch < 1) { cw = Math.max(1, cw); ch = Math.max(1, ch); }
      for (var t = 0; t < 40 && !hit; t++) { var x = Math.round(X0 + cw * ((t * 0.618 + 0.45) % 1)), y = Math.round(Y0 + ch * ((t * 0.383 + 0.5) % 1)); if (x + bw < w && y + bh < h && ok(x, y)) hit = [x + bw / 2, y + bh / 2]; } if (hit) out.push(hit); }
    return out;
  }
  function svg(x, y, w, h, o) {
    var T = parts(o), S = spots(w, h, T, o), dark = o && o.dark, f = function (v) { return v.toFixed(1); };   // 도형은 바탕 화소를 볼 수 없어 흰 테두리로 어두운 벽 위에서도 보이게 한다
    return '<g data-jjwm="1" aria-hidden="true" pointer-events="none" style="user-select:none;-webkit-user-select:none" opacity="' + ((o && o.alpha) || ALPHA) + '" font-family="' + FAMILY + '" font-size="' + f(S.fs) + '" font-weight="600" text-anchor="middle" fill="' + (dark ? '#fff' : INK) + '" stroke="' + (dark ? INK : '#fff') + '" stroke-width="' + (S.fs * 0.14).toFixed(2) + '" paint-order="stroke">' +
      S.at.map(function (p) { return '<text transform="translate(' + f(x + p[0]) + ' ' + f(y + p[1]) + ') rotate(' + ANGLE + ')" dy=".35em">' + T[p[2]] + '</text>'; }).join('') + '</g>';
  }
  function addSvg(s, o) {
    s = String(s || ''); if (/data-jjwm=/.test(s)) { if (!parts(o)[1]) return s; s = s.replace(/<g data-jjwm="1"[\s\S]*?<\/g>/g, ''); } if (!s) return s;   // 번호를 아는 화면이면 번호 없이 온 그림(평면 서버)의 표식을 번호 든 것으로 바꾼다
    var m = /<svg[^>]*?viewBox="([^"]+)"/.exec(s), v = m && m[1].trim().split(/[\s,]+/).map(Number); if (!v || v.length !== 4 || !(v[2] > 0) || !(v[3] > 0)) return s;
    s = s.replace(/<rect[^>]*fill="url\(#jj-?\d+w\)"[^>]*\/>/g, '');   // 옛 비침 무늬가 든 그림은 겹치지 않게 바꿔 넣는다
    var i = s.lastIndexOf('</svg>'); return i < 0 ? s : s.slice(0, i) + svg(v[0], v[1], v[2], v[3], o) + s.slice(i);
  }
  function sheet(w, h, o) { return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + w + ' ' + h + '" width="100%" height="100%" preserveAspectRatio="xMidYMid slice" style="display:block">' + svg(0, 0, w, h, o) + '</svg>'; }
  function uri(w, h, o) { return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(sheet(w, h, o)).replace(/'/g, '%27'); }
  function layer(o) { o = o || {}; var d = document.createElement('span'); d.className = 'jjwm-over'; d.setAttribute('aria-hidden', 'true'); d.style.cssText = 'position:absolute;inset:0;z-index:1;pointer-events:none;background:url("' + uri(1000, 1000, o) + '") center/cover no-repeat;-webkit-print-color-adjust:exact;print-color-adjust:exact'; return d; }
  function over(box, o) { if (!box) return; var old = box.querySelector(':scope>.jjwm-over'); if (old) old.remove(); if (getComputedStyle(box).position === 'static') box.style.position = 'relative'; box.appendChild(layer(o)); }
  function bake(im, o) { var c = document.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight; var g = c.getContext('2d'); g.drawImage(im, 0, 0); canvas(g, 0, 0, c.width, c.height, o); return c.toDataURL('image/png'); }   // 다른 곳 그림이면 여기서 막혀 오류가 난다
  function img(im, o) {
    if (!im || im.getAttribute('data-jjwm')) return; im.setAttribute('data-jjwm', 'over'); over(im.parentNode, o);
    var go = function () { try { if (!im.naturalWidth) return; var u = bake(im, o); im.setAttribute('data-jjwm', 'baked'); im.src = u; var l = im.parentNode && im.parentNode.querySelector(':scope>.jjwm-over'); if (l) l.remove(); } catch (_e) { /* 덮은 것이 남는다 */ } };
    if (im.complete && im.naturalWidth) go(); else im.addEventListener('load', go, { once: true });
  }
  // 종이 쪽마다 한 장씩: 자리를 고정하면 브라우저가 쪽마다 되풀이해 찍는다. 도형을 바로 넣으면 크롬이 첫 쪽에만 찍어(2026-12-28 확인) 그림으로 넣는다. behind 면 글 뒤(그림에 이미 구운 쪽은 겹치지 않는다)
  function pageHtml(o) { o = o || {}; return '<style>.jjwm-page{display:' + (o.screen ? 'block' : 'none') + '}@media print{.jjwm-page{display:block!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}' + (o.behind ? '.jjsheet,.jjsheet table,.jjsheet tr,.jjsheet td,.jjsheet .tb,.jjsheet .memo{background:none!important}' : '') + '}</style><div class="jjwm-page" aria-hidden="true" style="position:fixed;left:0;top:0;width:100%;height:100%;overflow:hidden;pointer-events:none;z-index:' + (o.behind ? -1 : 40) + '"><img alt="" style="display:block;width:100%;height:100%;object-fit:cover" src="' + uri(210, 297, { id: o.id, date: o.date, alpha: o.alpha, size: 3.4 }) + '"></div>'; }
  function page(o) { var d = document.getElementById('jjwmPage'); if (!d) { d = document.createElement('div'); d.id = 'jjwmPage'; document.body.appendChild(d); } d.innerHTML = pageHtml(o); }
  function gl(T, r, o) {
    var c = document.createElement('canvas'), tex = null, sc = new T.Scene(), cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), mat = new T.MeshBasicMaterial({ transparent: true, depthTest: false, depthWrite: false, toneMapped: false }); sc.add(new T.Mesh(new T.PlaneGeometry(2, 2), mat));
    return { size: function (w, h) { var k = Math.min(2, 2048 / Math.max(w, h)); c.width = Math.max(2, Math.round(w * k)); c.height = Math.max(2, Math.round(h * k)); film(c.getContext('2d'), 0, 0, c.width, c.height, o); if (tex) tex.dispose(); tex = new T.CanvasTexture(c); tex.generateMipmaps = false; tex.minFilter = T.LinearFilter; if ('colorSpace' in tex) tex.colorSpace = 'srgb'; else if (T.sRGBEncoding) tex.encoding = T.sRGBEncoding; mat.map = tex; mat.needsUpdate = true; },
      draw: function () { var a = r.autoClear; r.autoClear = false; r.render(sc, cam); r.autoClear = a; } };
  }
  root.JJMark = { SPEC: SPEC, spots: spots, parts: parts, set: function (o) { CTX.id = clean(o && o.id); }, clean: clean, text: text, canvas: canvas, svg: svg, addSvg: addSvg, over: over, img: img, pageHtml: pageHtml, page: page, gl: gl, NAME: NAME, ALPHA: ALPHA };
})(typeof window !== 'undefined' ? window : globalThis);
