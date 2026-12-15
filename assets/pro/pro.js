/* 집지니 현장 도구 공통 — 복사·그림 저장·기기 안 보관·사용 기록(합계만). 사진과 입력한 글은 기기 밖으로 나가지 않는다. */
(function () {
  var G = '#1F5E2E', INK = '#1C1F1B', PEN = '#6B7067', RULE = '#DCDFD8', FONT = '"IBM Plex Sans KR","Apple SD Gothic Neo","Malgun Gothic",sans-serif';
  var P = window.JJPro = {
    $: function (id) { return document.getElementById(id); },
    ev: function (name, p) { try { if (window.gtag) gtag('event', name, p || {}); } catch (e) {} },
    get: function (k, d) { try { var v = localStorage.getItem('jjpro_' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
    set: function (k, v) { try { localStorage.setItem('jjpro_' + k, JSON.stringify(v)); } catch (e) {} },
    today: function () { var d = new Date(); return P.iso(d); },
    iso: function (d) { return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2); },
    day: function (s) { var p = String(s).split('-'); return new Date(+p[0], +p[1] - 1, +p[2]); },
    md: function (s) { var d = typeof s === 'string' ? P.day(s) : s; return (d.getMonth() + 1) + '/' + d.getDate() + '(' + '일월화수목금토'.charAt(d.getDay()) + ')'; },
    say: function (el, t) { el = typeof el === 'string' ? P.$(el) : el; if (!el) return; el.textContent = t; clearTimeout(el._t); el._t = setTimeout(function () { el.textContent = ''; }, 4000); },
    copy: function (text, sayEl, tool) {
      var ok = function () { P.say(sayEl, '복사했습니다. 문자나 카톡에 붙여 넣으세요.'); P.ev('pro_copy', { tool: tool }); };
      var old = function () { var t = document.createElement('textarea'); t.value = text; t.style.position = 'fixed'; t.style.opacity = '0'; document.body.appendChild(t); t.select(); try { document.execCommand('copy'); ok(); } catch (e) { P.say(sayEl, '복사가 막혀 있습니다. 글을 길게 눌러 복사해 주세요.'); } t.remove(); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(ok, old); else old();
    },
    fonts: function () { try { return Promise.all([document.fonts.load('600 30px "IBM Plex Sans KR"', '집지니'), document.fonts.load('400 30px "IBM Plex Sans KR"', '집지니')]).catch(function () {}); } catch (e) { return Promise.resolve(); } },
    save: function (canvas, name, sayEl, tool) {
      canvas.toBlob(function (b) {
        if (!b) { P.say(sayEl, '그림을 만들지 못했습니다.'); return; }
        var a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = name; document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
        P.say(sayEl, '그림으로 저장했습니다.'); P.ev('pro_save', { tool: tool });
      }, 'image/png');
    },
    /* 그림 그리기 — 문서 머리(로고·제목·문서 정보)와 꼬리 */
    font: function (c, w, px) { c.font = w + ' ' + px + 'px ' + FONT; },
    wrap: function (c, text, x, y, maxW, lh, maxLines) {
      var n = 0; String(text || '').split('\n').forEach(function (line) {
        var cur = ''; Array.prototype.forEach.call(line, function (ch) { if (c.measureText(cur + ch).width > maxW && cur) { if (!maxLines || n < maxLines) c.fillText(cur, x, y + n * lh); n++; cur = ch; } else cur += ch; });
        if (!maxLines || n < maxLines) c.fillText(cur, x, y + n * lh); n++;
      }); return n;
    },
    lines: function (c, text, maxW) { var n = 0; String(text || '').split('\n').forEach(function (line) { var cur = ''; Array.prototype.forEach.call(line, function (ch) { if (c.measureText(cur + ch).width > maxW && cur) { n++; cur = ch; } else cur += ch; }); n++; }); return n; },
    head: function (c, W, title, right) {
      c.fillStyle = '#fff'; c.fillRect(0, 0, W, c.canvas.height);
      c.textBaseline = 'alphabetic'; c.fillStyle = G; P.font(c, 700, 40); c.fillText('집지니', 70, 110);
      c.fillStyle = INK; P.font(c, 600, 44); c.fillText(title, 70, 190);
      c.fillStyle = PEN; P.font(c, 400, 24); c.textAlign = 'right'; (right || []).forEach(function (t, i) { c.fillText(t, W - 70, 96 + i * 34); }); c.textAlign = 'left';
      c.fillStyle = INK; c.fillRect(70, 216, W - 140, 2); return 216;
    },
    foot: function (c, W, H) { c.fillStyle = RULE; c.fillRect(70, H - 92, W - 140, 1); c.fillStyle = PEN; P.font(c, 400, 22); c.fillText('집지니 현장 도구 · jipjini.com', 70, H - 54); c.textAlign = 'right'; c.fillText('기기 안에서 만든 문서입니다', W - 70, H - 54); c.textAlign = 'left'; },
    C: { G: G, INK: INK, PEN: PEN, RULE: RULE }
  };
  document.addEventListener('DOMContentLoaded', function () { var t = document.body.getAttribute('data-tool'); if (t) P.ev('pro_open', { tool: t }); });
})();
