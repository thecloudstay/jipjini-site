/* 모든 쪽 공통 (2026-12-31): ① 지금 보는 메뉴 표시 ② 고른 단지·평형을 의뢰서 주소까지 잇기 ③ 누름 계측(data-ev)
   고른 단지는 이 기기에만 30일 기억한다. 서버로는 아무것도 보내지 않는다. */
(function () {
  'use strict';
  var KEY = 'jj_pick', DAY = 864e5;
  function path(h) { try { var a = document.createElement('a'); a.href = h; return a.pathname.replace(/index\.html$/, ''); } catch (e) { return ''; } }
  function load() { try { var v = JSON.parse(localStorage.getItem(KEY) || 'null'); return v && v.apt && Date.now() - v.at < 30 * DAY ? v : null; } catch (e) { return null; } }
  function save(q) { var apt = q.get('apt'); if (!apt || !/^[A-Za-z0-9_-]{3,20}$/.test(apt)) return; try { localStorage.setItem(KEY, JSON.stringify({ apt: apt, n: (q.get('n') || '').slice(0, 60), t: (q.get('t') || '').slice(0, 20), at: Date.now() })); } catch (e) {} }
  function isReq(a) { var p = path(a.getAttribute('href') || ''); return a.host === location.host && (/\/req\/$/.test(p) || /\/request\.html$/.test(p)); }
  function carry(a) {
    var v = load(); if (!v || !isReq(a)) return;
    var u = new URL(a.href); if (u.searchParams.get('apt')) return;
    u.searchParams.set('apt', v.apt); if (v.n) u.searchParams.set('n', v.n); if (v.t) u.searchParams.set('t', v.t);
    a.href = u.pathname + u.search + u.hash;
  }
  try { save(new URLSearchParams(location.search)); } catch (e) {}

  function ready() {
    var here = location.pathname.replace(/index\.html$/, '');
    [].forEach.call(document.querySelectorAll('.jjh-n a'), function (a) {
      var p = path(a.getAttribute('href')), also = (a.getAttribute('data-also') || '').split(' ');
      var hit = p === here || (p.slice(-1) === '/' && p !== '/' && here.indexOf(p) === 0) || also.some(function (x) { return x && here.indexOf(x) >= 0; });
      if (hit) a.setAttribute('aria-current', 'page');
    });
    [].forEach.call(document.querySelectorAll('a[href]'), carry);
    var v = load(), el = document.querySelector('.jjc-pick');
    if (v && v.n && el) { el.textContent = '고르신 집: ' + v.n + (v.t ? ' ' + v.t : '') + ' · 의뢰서에 그대로 넘어갑니다.'; el.hidden = false; }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready); else ready();

  // 나중에 그려진 링크도 누르는 순간 잇는다. 단지를 달고 나가는 링크는 그 단지를 기억한다.
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null; if (!a) return;
    try { var u = new URL(a.href); if (u.host === location.host && u.searchParams.get('apt')) save(u.searchParams); else carry(a); } catch (er) {}
    var ev = a.getAttribute('data-ev'); if (ev && typeof window.gtag === 'function' && !a.hasAttribute('data-ev-own')) { try { window.gtag('event', ev); } catch (er2) {} }
  }, true);
  window.JJPick = { get: load, clear: function () { try { localStorage.removeItem(KEY); } catch (e) {} } };
})();
