/* 평형 자료 → 화면에 필요한 값만 (2026-12-26). 서버 함수(supabase/functions/jj-plan)와 브라우저 대체 길(assets/plan_api.js)이 같이 쓴다 — 두 길의 결과가 늘 같게.
   입력은 원본 모양 { 단지, 평형:[{ 이름, 전용, 점수, plan }] } 또는 서버가 고른 한 평형 plan. */
(function (root) {
  'use strict';
  function r1(n) { return Math.round(n * 10) / 10; }
  // 벽 그림 좌표를 화면 한 점 단위로 굵게(원본은 0.1점)
  function rough(d) { return String(d).replace(/-?\d+\.\d+/g, function (v) { return String(Math.round(Number(v))); }); }
  // 공급면적 평수 어림: 이름의 숫자가 전용보다 크고 1.7배 안이면 그 숫자, 아니면 전용의 1.32배(assets/home/first.js 와 같은 규칙)
  function py(t) { var n = parseFloat(t.이름) || 0, e = Number(t.전용) || 0; return Math.round((n > e && n < e * 1.7 ? n : e * 1.32) / 3.3058); }
  function head(t) {
    if (!t.plan || t.방 != null) return t;
    var rs = t.plan.rooms || [], c = function (k) { return rs.filter(function (q) { return q.kind === k; }).length; };
    var o = { 이름: t.이름, 전용: t.전용, 평: py(t), 표기: '전용 ' + (Number(t.전용) || 0).toFixed(2) + '㎡', 점수: t.점수 == null ? null : Math.round(t.점수), sum: t.plan.sum || {}, 방: c('방') + c('안방'), 욕실: c('욕실') };
    if (t.등급) { o.등급 = t.등급; o.등급사유 = t.등급사유; } return o;
  }
  // 벽 없이 이어진 곳을 어림으로 가른 방 종류(room_apply.py 의 경계 「임의」). 예: ['거실', '주방']
  function loose(p) { var o = []; (p.rooms || []).forEach(function (r) { if (r.경계 === '임의' && o.indexOf(r.kind) < 0) o.push(r.kind); }); return o.sort(); }
  // 화면 그림용: 척도·벽선·칸·창·문·기구·출처는 주지 않는다
  function view(p) {
    var G = p.그림 || {};
    return { W: p.W, H: p.H, sum: p.sum || {}, 어림: loose(p), rooms: (p.rooms || []).map(function (r) { return { name: r.name, kind: r.kind, area: r.area, pts: r.pts.map(function (q) { return [Math.round(q[0]), Math.round(q[1])]; }) }; }),
      그림: { 틀: G.틀, 벽: G.벽 ? rough(G.벽) : '', 벽채움: G.벽채움, 샷시: (G.샷시 || []).map(function (a) { return a.map(function (v) { return typeof v === 'number' ? Math.round(v) : v; }); }), 창선: (G.창선 || []).map(function (a) { return a.map(function (v) { return typeof v === 'number' ? Math.round(v) : v; }); }) } };
  }
  // 넓이 계산용: 좌표 없이 방마다 넓이·둘레·가로·세로(m)만
  function rooms(p) {
    var mm = Number(p.mmpp) || 0;
    return (p.rooms || []).map(function (r) {
      var o = { name: r.name, kind: r.kind, area: r.area }, P = r.pts || [], pe = 0; if (!mm || P.length < 3) return o;
      P.forEach(function (a, i) { var b = P[(i + 1) % P.length]; pe += Math.hypot(b[0] - a[0], b[1] - a[1]); });
      var xs = P.map(function (q) { return q[0]; }), ys = P.map(function (q) { return q[1]; }), bw = (Math.max.apply(null, xs) - Math.min.apply(null, xs)) * mm / 1000, bd = (Math.max.apply(null, ys) - Math.min.apply(null, ys)) * mm / 1000;
      o.peri = r1(pe * mm / 1000); o.w = r1(Math.max(bw, bd)); o.d = r1(Math.min(bw, bd)); return o;
    });
  }
  // 물량 화면용: 그림은 서버가 그려서, 물량은 서버가 계산해서 준다. 방 좌표는 색칠에 쓰는 것만
  function qty(p, ceil, Style, Qty) {
    var r = Qty.calc(p, ceil);
    return { svg: Style.svg(p, { bare: p.W && p.H ? { W: p.W, H: p.H } : null, cadStyle: false, noDims: true }) || '',
      res: { 방: r.방.map(function (q) { return { pts: q.pts }; }), 공정: r.공정, 합계: r.합계 } };
  }
  // 도면 한 장(제목·날짜는 화면이 채운다)
  function draw(p, Style) { return Style.svg(p, { title: '@@제목@@', date: '@@날짜@@' }) || ''; }
  root.JJPlanShape = { head: head, view: view, rooms: rooms, qty: qty, draw: draw, rough: rough };
})(typeof window !== 'undefined' ? window : globalThis);
