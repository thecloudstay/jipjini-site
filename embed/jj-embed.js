/* 고객사 홈페이지에 붙이는 설치 조각이 읽는 파일. 쓰는 법과 신호 형식: docs/끼워넣기_설명.md
   var 도면 = JJEmbed({ 자리: '#jj-plan', 열쇠: '…', 단가: {…}, 모양: { 색: '#7a4a1e' }, 고름: function (값) {}, 확정: function (값) {}, 안됨: function (까닭) {} });
   도면.단가({…}) 단가 바꾸기 · 도면.찾기('백봉로 32') 주소 넣어 찾기 · 도면.닫기() */
(function (root) {
  'use strict';
  var src = document.currentScript.src, BASE = src.replace(/embed\/jj-embed\.js.*$/, ''), HOME = new URL(src).origin;
  var API = /^http:\/\/127\.0\.0\.1:/.test(HOME) ? 'http://127.0.0.1:8802/' : 'https://pnqyysuyrovgnmrchrrg.supabase.co/functions/v1/jj-embed';
  root.JJEmbed = function (o) {
    var box = typeof o.자리 === 'string' ? document.querySelector(o.자리) : o.자리, f = document.createElement('iframe'), ready = false, ticket = null, price = o.단가 || null, word = o.찾기 || '', dead = false;
    if (!box) throw new Error('JJEmbed: 자리를 찾지 못했습니다');
    function no(why) { if (o.안됨) o.안됨(why); }
    function send(m) { m.집지니 = 1; f.contentWindow.postMessage(m, HOME); }   // 받을 곳을 집지니 주소로 못 박는다
    function open_() {   // 표는 고객사 쪽에서 직접 받는다. 브라우저가 이 홈페이지 주소를 붙여 보내므로 다른 홈페이지에서는 열쇠를 베껴도 받을 수 없다
      return fetch(API + '?m=open', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ 열쇠: o.열쇠 }), credentials: 'omit' })
        .catch(function () { throw new Error('등록되지 않은 열쇠나 홈페이지이거나 서버에 닿지 못함'); })
        .then(function (r) { if (!r.ok) throw new Error(r.status === 403 ? '등록되지 않은 열쇠나 홈페이지' : '서버 응답 ' + r.status); return r.json(); }).then(function (j) { ticket = j.표; });
    }
    function start() { if (ready && ticket) send({ 신호: '시작', 표: ticket, 단가: price, 모양: o.모양 || null, 단추: o.단추 || '', 찾기: word }); }
    function fail(e) { no(e.message); if (ready) send({ 신호: '안됨' }); else dead = true; }
    function on(e) {
      if (e.source !== f.contentWindow || e.origin !== HOME || !e.data || e.data.집지니 !== 1) return;
      var d = e.data;
      if (d.신호 === '준비') { ready = true; if (dead) send({ 신호: '안됨' }); else start(); }
      else if (d.신호 === '높이') f.style.height = Math.max(200, Math.min(6000, Number(d.값) || 0)) + 'px';
      else if (d.신호 === '표지남') open_().then(function () { send({ 신호: '새표', 표: ticket }); }).catch(fail);
      else if (d.신호 === '고름' && o.고름) o.고름(d.값);
      else if (d.신호 === '확정' && o.확정) o.확정(d.값);
      else if (d.신호 === '안됨') no(d.까닭);
    }
    window.addEventListener('message', on);
    f.src = BASE + 'embed/plan.html'; f.title = '도면에서 넓이 고르기'; f.referrerPolicy = 'origin'; f.setAttribute('sandbox', 'allow-scripts allow-same-origin'); f.style.cssText = 'display:block;width:calc(100% + 8px);max-width:none;margin:0 -4px;height:420px;border:0';
    box.appendChild(f); open_().then(start).catch(fail);
    return { 단가: function (p) { price = p; if (ready && ticket) send({ 신호: '단가', 단가: p }); }, 찾기: function (q) { word = q; if (ready && ticket) send({ 신호: '찾기', 찾기: q }); }, 닫기: function () { window.removeEventListener('message', on); f.remove(); } };
  };
})(window);
