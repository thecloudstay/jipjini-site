/* 집지니 도면 표식 (2026-12-28 대표 「워터마크 항상 박도록 할 것, 특히 고객 송부할 때, 데이터 유출 관점」)
   밖으로 나가는 도면·그림에 비스듬히 되풀이되는 옅은 글을 넣는다. 자리마다 따로 짜지 말고 이 파일만 쓴다(파이썬은 tools/render/watermark.py — 모양 값을 같이 고친다).
   글: 「집지니 jipjini.com · 번호 · 날짜」. 번호가 없으면 「집지니 jipjini.com」만. 번호는 견적·의뢰·도면 번호만 — 이름·전화·메일·동호수는 clean() 이 걸러 낸다.
     JJMark.set({ id })              이 화면의 번호(뒤로는 따로 안 줘도 됨)
     JJMark.canvas(g, x, y, w, h)    그림에 굽기        JJMark.addSvg(글)   도형 그림 글에 넣기      JJMark.svg(x, y, w, h)  도형 조각
     JJMark.img(그림칸)              사진 칸: 구울 수 있으면 굽고, 다른 곳 그림이라 못 구우면 위에 덮는다
     JJMark.pageHtml({ behind })     종이 쪽마다(인쇄·피디에프)   JJMark.page({ screen })  쪽 전체에 바로 붙이기
     JJMark.gl(THREE, renderer)      입체 화면에 굽기: { size(가로, 세로), draw() }
   끄는 선택지는 두지 않는다. 직원이 고치는 편집 화면은 이 파일을 부르지 않을 뿐이고, 내보낼 때는 늘 들어간다. */
(function (root) {
  'use strict';
  var NAME = '집지니 jipjini.com', ANGLE = -30, ALPHA = 0.11, INK = '#1C1F1B', FAMILY = "'IBM Plex Sans KR',Pretendard,'Apple SD Gothic Neo','Malgun Gothic','Noto Sans CJK KR',sans-serif";
  var CTX = { id: '' };
  // 번호 모양(영문자로 시작하고 숫자가 든 것: Q-…, R-…, PL-…)만 받는다. 숫자뿐인 전화번호·동호수, 한글 이름, 메일은 여기서 버려진다
  function clean(v) { v = String(v == null ? '' : v).trim(); return /^[A-Za-z][A-Za-z0-9_-]{2,31}$/.test(v) && /\d/.test(v) ? v : ''; }
  function today() { var d = new Date(Date.now() + 9 * 3600e3); return d.toISOString().slice(0, 10); }
  function text(o) { o = o || {}; var id = clean(o.id != null ? o.id : CTX.id), d = /^\d{4}-\d\d-\d\d$/.test(o.date || '') ? o.date : today(); return id ? NAME + ' · ' + id + ' · ' + d : NAME; }
  function wide(t) { var w = 0; for (var i = 0; i < t.length; i++) w += /[가-힣]/.test(t[i]) ? 0.95 : /[ ·.]/.test(t[i]) ? 0.3 : 0.58; return w; }
  // 글 자리: 가운데를 기준으로 30도 기운 줄, 한 줄 걸러 반 칸씩 어긋나게
  function spots(w, h, t, o) {
    var fs = (o && o.size) || Math.max(w, h) / 54, L = wide(t) * fs + fs * 3.2, dy = fs * 5, a = ANGLE * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), R = Math.hypot(w, h) / 2, out = [], J = Math.ceil(R / dy), I = Math.ceil(R / L) + 1;
    for (var j = -J; j <= J; j++) for (var i = -I; i <= I; i++) { var u = (i + (j % 2 ? 0.5 : 0)) * L, v = j * dy, x = w / 2 + u * c - v * s, y = h / 2 + u * s + v * c, m = L * 0.45; if (x > -m && x < w + m && y > -m && y < h + m) out.push([x, y]); }
    return { fs: fs, at: out };
  }
  function canvas(g, x, y, w, h, o) {
    var t = text(o), S = spots(w, h, t, o); g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); g.globalAlpha = (o && o.alpha) || ALPHA; g.font = '600 ' + S.fs.toFixed(1) + 'px ' + FAMILY; g.textAlign = 'center'; g.textBaseline = 'middle'; g.lineJoin = 'round'; g.lineWidth = S.fs * 0.14;
    S.at.forEach(function (p) { g.save(); g.translate(x + p[0], y + p[1]); g.rotate(ANGLE * Math.PI / 180); g.strokeStyle = '#fff'; g.strokeText(t, 0, 0); g.fillStyle = INK; g.fillText(t, 0, 0); g.restore(); }); g.restore();
  }
  function svg(x, y, w, h, o) {
    var t = text(o), S = spots(w, h, t, o), dark = o && o.dark, f = function (v) { return v.toFixed(1); };
    return '<g data-jjwm="1" aria-hidden="true" pointer-events="none" style="user-select:none;-webkit-user-select:none" opacity="' + ((o && o.alpha) || ALPHA) + '" font-family="' + FAMILY + '" font-size="' + f(S.fs) + '" font-weight="600" text-anchor="middle" fill="' + (dark ? '#fff' : INK) + '" stroke="' + (dark ? INK : '#fff') + '" stroke-width="' + (S.fs * 0.14).toFixed(2) + '" paint-order="stroke">' +
      S.at.map(function (p) { return '<text transform="translate(' + f(x + p[0]) + ' ' + f(y + p[1]) + ') rotate(' + ANGLE + ')" dy=".35em">' + t + '</text>'; }).join('') + '</g>';
  }
  function addSvg(s, o) {
    s = String(s || ''); if (!s || /data-jjwm=/.test(s)) return s; var m = /<svg[^>]*?viewBox="([^"]+)"/.exec(s), v = m && m[1].trim().split(/[\s,]+/).map(Number); if (!v || v.length !== 4 || !(v[2] > 0) || !(v[3] > 0)) return s;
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
  function pageHtml(o) { o = o || {}; return '<style>.jjwm-page{display:' + (o.screen ? 'block' : 'none') + '}@media print{.jjwm-page{display:block!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}' + (o.behind ? '.jjsheet,.jjsheet table,.jjsheet tr,.jjsheet td,.jjsheet .tb,.jjsheet .memo{background:none!important}' : '') + '}</style><div class="jjwm-page" aria-hidden="true" style="position:fixed;left:0;top:0;width:100%;height:100%;overflow:hidden;pointer-events:none;z-index:' + (o.behind ? -1 : 40) + '"><img alt="" style="display:block;width:100%;height:100%;object-fit:cover" src="' + uri(210, 297, { id: o.id, date: o.date, alpha: o.alpha, size: 3.6 }) + '"></div>'; }
  function page(o) { var d = document.getElementById('jjwmPage'); if (!d) { d = document.createElement('div'); d.id = 'jjwmPage'; document.body.appendChild(d); } d.innerHTML = pageHtml(o); }
  function gl(T, r, o) {
    var c = document.createElement('canvas'), tex = null, sc = new T.Scene(), cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), mat = new T.MeshBasicMaterial({ transparent: true, depthTest: false, depthWrite: false, toneMapped: false }); sc.add(new T.Mesh(new T.PlaneGeometry(2, 2), mat));
    return { size: function (w, h) { var k = Math.min(2, 2048 / Math.max(w, h)); c.width = Math.max(2, Math.round(w * k)); c.height = Math.max(2, Math.round(h * k)); canvas(c.getContext('2d'), 0, 0, c.width, c.height, o); if (tex) tex.dispose(); tex = new T.CanvasTexture(c); tex.generateMipmaps = false; tex.minFilter = T.LinearFilter; if ('colorSpace' in tex) tex.colorSpace = 'srgb'; else if (T.sRGBEncoding) tex.encoding = T.sRGBEncoding; mat.map = tex; mat.needsUpdate = true; },
      draw: function () { var a = r.autoClear; r.autoClear = false; r.render(sc, cam); r.autoClear = a; } };
  }
  root.JJMark = { set: function (o) { CTX.id = clean(o && o.id); }, clean: clean, text: text, canvas: canvas, svg: svg, addSvg: addSvg, over: over, img: img, pageHtml: pageHtml, page: page, gl: gl, NAME: NAME, ALPHA: ALPHA };
})(typeof window !== 'undefined' ? window : globalThis);
