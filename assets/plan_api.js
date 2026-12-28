/* 평형 도면 받기 (2026-12-26) — 서버 함수 먼저. 화면은 이것만 부른다.
   list 평형 이름 · rooms 방 넓이 · view 그림 한 장 · qty 물량 · draw 도면 한 장 · cad 편집기용 · demo 첫 화면 견본 */
(function (root) {
  'use strict';
  var me = document.currentScript && document.currentScript.src || '', BASE = me.replace(/assets\/plan_api\.js.*$/, ''), Q = (me.match(/\?.*$/) || [''])[0];
  var API = root.JJ_PLAN_API || 'https://pnqyysuyrovgnmrchrrg.supabase.co/functions/v1/jj-plan', DEMO = 'A10025531', mem = {}, files = {}, demoText = null, shapeP = null, down = 0;
  function get(u, ms) { var c = root.AbortController ? new AbortController() : null, t = c && setTimeout(function () { c.abort(); }, ms); return fetch(u, c ? { signal: c.signal } : {}).then(function (r) { if (!r.ok) { var e = new Error(r.status); e.st = r.status; throw e; } return r.json(); }).then(function (j) { clearTimeout(t); return j; }, function (e) { clearTimeout(t); throw e; }); }
  function once(k, f) { if (!mem[k]) { mem[k] = f(); mem[k].catch(function () { delete mem[k]; }); } return mem[k]; }
  // 도면 표식: 서버가 그려 준 그림에도 넣는다. 못 불러오면 그림을 주지 않는다
  var mark = function () { return root.JJMark ? Promise.resolve(root.JJMark) : (root.JJMarkP = root.JJMarkP || new Promise(function (ok, no) { var s = document.createElement('script'); s.src = BASE + 'assets/' + 'watermark.js?v=20261228c'; s.onload = function () { root.JJMark ? ok(root.JJMark) : no(new Error('표식')); }; s.onerror = function () { root.JJMarkP = null; no(new Error('표식')); }; document.head.appendChild(s); })); };
  function marked(r) { return mark().then(function (M) { r.svg = M.addSvg(r.svg); return r; }); }
  function shape() { if (root.JJPlanShape) return Promise.resolve(root.JJPlanShape); return shapeP || (shapeP = new Promise(function (ok, no) { var s = document.createElement('script'); s.src = BASE + 'assets/plan_shape.js' + Q; s.onload = function () { ok(root.JJPlanShape); }; s.onerror = function () { shapeP = null; no(new Error('불러오기 실패')); }; document.head.appendChild(s); })); }
  function file(c) { if (!files[c]) { files[c] = get(BASE + 'data/plans/' + c + '.json', 30000); files[c].catch(function () { delete files[c]; }); } return files[c]; }
  // 이 기기에 남겨 둔 마지막 사본(최근 12개, 7일). 편집기용 원값은 남기지 않는다
  var KEEP = 'jj_plan_keep';
  function kept() { try { return JSON.parse(localStorage.getItem(KEEP) || '[]').filter(function (x) { return x[1] > Date.now() - 6048e5; }); } catch (_e) { return []; } }
  function keep(u, j) { try { var L = kept().filter(function (x) { return x[0] !== u; }); L.push([u, Date.now(), j]); localStorage.setItem(KEEP, JSON.stringify(L.slice(-12))); } catch (_e) { try { localStorage.removeItem(KEEP); } catch (_f) {} } }
  function why(e) { return e && e.st === 404 ? '이 단지는 아직 평면이 없습니다.' : e && e.st === 429 ? '짧은 시간에 도면을 많이 열었습니다. 잠시 뒤 다시 열어 주세요.' : '지금 도면을 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.'; }
  // 순서: 서버(끊기면 한 번 더) → 예전 파일(있는 동안만) → 이 기기에 남은 사본 → 까닭을 알림
  // 서버가 한 번 끊기면 1분 동안은 바로 다음 길로 간다(고객이 매번 기다리지 않게)
  var gone = 0;
  function ask(m, c, p, local) {
    var k = m + '&c=' + encodeURIComponent(c); Object.keys(p || {}).forEach(function (x) { if (p[x] != null) k += '&' + x + '=' + encodeURIComponent(p[x]); });
    var u = API + '?m=' + k;
    return once(k, function () {
      return (Date.now() < down ? Promise.reject(new Error('쉬는 중')) : get(u, 6000).catch(function (e) { if (e.st && e.st < 500) throw e; return new Promise(function (r) { setTimeout(r, 700); }).then(function () { return get(u, 6000); }); }).then(function (j) { if (m !== 'cad') keep(k, j); return j; })).catch(function (e) {
        if (!e.st || e.st >= 500) down = Math.max(down, Date.now() + 60000);
        try { if (root.gtag) root.gtag('event', 'plan_fallback', { m: m, st: String(e.st || e.message).slice(0, 20) }); } catch (_g) {}
        return (gone ? Promise.reject(e) : Promise.all([file(c), shape()]).then(function (a) { if (!a[0] || !a[0].평형 || !a[0].평형.length) throw e; return local(a[0], a[1]); })).catch(function (x) {
          if (x && x.st === 404 && e.st !== 404) gone = 1;   // 예전 파일을 옮긴 뒤 — 다음부터는 묻지 않는다
          var L = e.st === 404 ? [] : kept().filter(function (y) { return y[0] === k; }); if (L.length) return L[0][2]; throw e; });
      });
    });
  }
  function heads(j, S) { return { 단지: j.단지, 평형: j.평형.map(S.head) }; }
  function demo() { return (demoText || (demoText = fetch(BASE + 'assets/home/demo_plan.json' + Q).then(function (r) { if (!r.ok) throw 0; return r.text(); }))).then(function (t) { return JSON.parse(t); }); }   // 부를 때마다 새 사본 — 받는 쪽이 좌표를 고쳐 쓴다
  function near(L, m2) { var b = 0; L.forEach(function (t, i) { if (Math.abs((Number(t.전용) || 0) - m2) < Math.abs((Number(L[b].전용) || 0) - m2)) b = i; }); return b; }
  function which(L, o) { return o.i != null ? o.i : o.near != null ? near(L, o.near) : 0; }
  root.JJPlans = {
    why: why,
    demo: demo, DEMO: DEMO,
    list: function (c) { return ask('list', c, {}, heads); },
    rooms: function (c) { return ask('rooms', c, {}, function (j, S) { return { 단지: j.단지, 평형: j.평형.map(function (t) { var h = S.head(t); h.plan = { rooms: S.rooms(t.plan) }; return h; }) }; }); },
    view: function (c, o) { o = o || {};
      if (o.name && o.i == null) return root.JJPlans.list(c).then(function (h) { var i = 0; h.평형.forEach(function (t, k) { if (String(t.이름) === o.name) i = k; }); return root.JJPlans.view(c, { i: i }); });   // 주택형 이름으로 고른 경우
      if (c === DEMO) return demo().then(function (j) { var i = which(j.평형, o); return { 단지: j.단지, 평형: j.평형, i: i, plan: j.평형[i].plan }; });
      return ask('view', c, { i: o.i, near: o.near }, function (j, S) { var i = which(j.평형, o), h = heads(j, S); h.i = i; h.plan = S.view(j.평형[i].plan); return h; }); },
    qty: function (c, i, ceil) { return ask('qty', c, { i: i, h: ceil }, function (j, S) { var r = S.qty(j.평형[i].plan, ceil, root.JJPlanStyle, root.JJQty); r.i = i; return r; }).then(marked); },
    draw: function (c, i, need) { return ask('draw', c, { i: i }, function (j, S) { return Promise.resolve(root.JJPlanStyle || !need ? 0 : need()).then(function () { return { i: i, svg: S.draw(j.평형[i].plan, root.JJPlanStyle) }; }); }).then(marked); },
    cad: function (c, i) { return ask('cad', c, { i: i }, function (j, S) { var h = heads(j, S); h.i = i; h.plan = j.평형[i].plan; return h; }).then(function (r) { return JSON.parse(JSON.stringify(r.plan)); }); }
  };
})(window);
