/* 모든 쪽 공통 (2026-12-31): ① 지금 보는 메뉴 표시 ② 고객이 고른 단지·평형을 의뢰서 주소까지 잇기 ③ 누름 계측(data-ev)
   고른 집은 이 기기에만 30일 기억한다(열쇠 jj_pick). 서버로는 아무것도 보내지 않는다.
   예시로 보여 준 단지는 기억하지 않는다: 주소에 ex=1 이 붙은 것은 건너뛴다. 꼬리 띠에서 언제든 바꾸거나 지울 수 있다. */
(function () {
  'use strict';
  var KEY = 'jj_pick', DAY = 864e5, OKC = /^[A-Za-z0-9_-]{3,20}$/;
  function path(h) { try { var a = document.createElement('a'); a.href = h; return a.pathname.replace(/index\.html$/, ''); } catch (e) { return ''; } }
  function load() { try { var v = JSON.parse(localStorage.getItem(KEY) || 'null'); return v && OKC.test(v.apt || '') && Date.now() - v.at < 30 * DAY ? v : null; } catch (e) { return null; } }
  function save(q) { var apt = q.get('apt'); if (!apt || !OKC.test(apt) || q.get('ex')) return false; try { localStorage.setItem(KEY, JSON.stringify({ apt: apt, n: (q.get('n') || '').slice(0, 60), t: (q.get('t') || '').slice(0, 20), at: Date.now() })); } catch (e) {} return true; }
  function isReq(a) { var p = path(a.getAttribute('href') || ''); return a.host === location.host && (/\/req\/$/.test(p) || /\/request\.html$/.test(p)); }
  // 의뢰서로 가는 링크에 고른 집을 싣는다. 처음 주소는 data-jj0 에 적어 두었다가, 집을 지우거나 바꾸면 거기서 다시 만든다
  function carry(a) {
    var cur = a.getAttribute('href') || '';
    // 쪽의 다른 스크립트가 주소를 새로 적었으면(시공 사진의 ?ref= 등) 그것을 처음 주소로 다시 삼는다
    if (a.hasAttribute('data-jj0') && a.getAttribute('data-jj1') !== cur) { a.removeAttribute('data-jj0'); a.removeAttribute('data-jj1'); }
    if (!a.hasAttribute('data-jj0')) { if (!isReq(a)) return; try { if (new URL(a.href).searchParams.get('apt')) return; } catch (e) { return; } a.setAttribute('data-jj0', cur); }
    var v = load(), h0 = a.getAttribute('data-jj0'), out = h0;
    if (v) { var u = new URL(h0, location.href); u.searchParams.set('apt', v.apt); if (v.n) u.searchParams.set('n', v.n); if (v.t) u.searchParams.set('t', v.t); out = u.pathname + u.search + u.hash; }
    a.setAttribute('href', out); a.setAttribute('data-jj1', out);
  }
  function band() {
    var v = load(), el = document.querySelector('.jjc-pick'); if (!el) return;
    if (!v || !v.n) { el.hidden = true; el.textContent = ''; return; }
    var go = document.querySelector('.jjc-go'), home = go ? (go.getAttribute('data-jj0') || go.getAttribute('href')).replace(/req\/.*$/, '') : '';
    el.textContent = '고르신 집: ' + v.n + (v.t ? ' ' + v.t : '') + ' · 의뢰서에 그대로 넘어갑니다. ';
    var ch = document.createElement('a'); ch.href = (home || './') + '#f1'; ch.textContent = '다른 집 고르기'; ch.className = 'jjc-ch';
    var x = document.createElement('button'); x.type = 'button'; x.textContent = '지우기'; x.className = 'jjc-x'; x.addEventListener('click', function () { clear(); });
    el.appendChild(ch); el.appendChild(x); el.hidden = false;
  }
  function refresh() { [].forEach.call(document.querySelectorAll('a[href]'), carry); band(); }
  function clear() { try { localStorage.removeItem(KEY); } catch (e) {} try { document.dispatchEvent(new CustomEvent('jj-pick')); } catch (e) { refresh(); } }
  try { save(new URLSearchParams(location.search)); } catch (e) {}

  function ready() {
    var here = location.pathname.replace(/index\.html$/, '');
    [].forEach.call(document.querySelectorAll('.jjh-n a'), function (a) {
      var p = path(a.getAttribute('href')), also = (a.getAttribute('data-also') || '').split(' ');
      var hit = p === here || (p.slice(-1) === '/' && p !== '/' && here.indexOf(p) === 0) || also.some(function (x) { return x && here.indexOf(x) >= 0; });
      if (hit) a.setAttribute('aria-current', 'page');
    });
    refresh();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready); else ready();
  document.addEventListener('jj-pick', refresh);                      // 첫 화면에서 집을 고르거나 지웠을 때
  window.addEventListener('storage', function (e) { if (e.key === KEY) refresh(); });

  // 나중에 그려진 링크도 누르는 순간 잇는다. 단지를 달고 나가는 링크는 그 단지를 기억한다(예시 표시 ex=1 은 빼고).
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null; if (!a) return;
    try { var u = new URL(a.href); if (u.host === location.host && u.searchParams.get('apt') && !a.hasAttribute('data-jj0')) save(u.searchParams); else carry(a); } catch (er) {}
    var ev = a.getAttribute('data-ev'); if (ev && typeof window.gtag === 'function' && !a.hasAttribute('data-ev-own')) { try { window.gtag('event', ev); } catch (er2) {} }
  }, true);
  window.JJPick = { get: load, clear: clear };
})();
