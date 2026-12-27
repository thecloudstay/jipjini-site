/* 집지니 초간단 물량산출 — 계산 (2026-12-21)
   입력: 집지니가 다시 그린 평면 { mmpp, rooms:[{name,kind,pts,area}], 창:[{x1,y1,x2,y2,w_m,h_mm}], 문:[{x1,y1,x2,y2}] }, 천장 높이(mm)
   출력: JJQty.calc(plan, ceilMm) → { 방:[공간별 값], 공정:[{ k, 이름, 색, 줄:[{ n, q, u, f, rs }] }], 합계 }
   줄 하나 = 품목 · 수량 · 단위 · 계산식 · 칠할 공간 번호들.  도면에서 직접 잴 수 있는 것은 실제 치수로,
   도면에 안 찍히는 것(매입등·콘센트 따위)은 쓴 기준을 식에 그대로 적는다. */
(function (root) {
  'use strict';
  function R1(v) { return Math.round(v * 10) / 10; }
  function R2(v) { return Math.round(v * 100) / 100; }
  function area(p) { var s = 0, n = p.length; for (var i = 0; i < n; i++) { var a = p[i], b = p[(i + 1) % n]; s += a[0] * b[1] - b[0] * a[1]; } return Math.abs(s) / 2; }
  function perim(p) { var s = 0, n = p.length; for (var i = 0; i < n; i++) { var a = p[i], b = p[(i + 1) % n]; s += Math.hypot(b[0] - a[0], b[1] - a[1]); } return s; }
  function segDist(x, y, a, b) { var dx = b[0] - a[0], dy = b[1] - a[1], L = dx * dx + dy * dy, t = L ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / L)) : 0; return Math.hypot(x - (a[0] + dx * t), y - (a[1] + dy * t)); }
  function polyDist(x, y, p) { var d = 1e12, n = p.length; for (var i = 0; i < n; i++) d = Math.min(d, segDist(x, y, p[i], p[(i + 1) % n])); return d; }
  var DRY = { '거실': 1, '방': 1, '주방': 1, '드레스룸': 1, '복도': 1, '알파룸': 1 };           // 벽지·마루·천장 마감을 하는 공간(종류표 tools/harness/room_kinds.json 의 「마루」와 같다)
  var SAME = { '다용도실': '실외기실', '대피공간': '실외기실', '수납': '수납' };           // 2026-12-27 늘린 종류 → 물량 계산이 쓰는 종류. 「세대 밖」(계단실·승강기 앞)은 아예 세지 않는다
  var KIND = function (m) { var k = m.kind || ''; if (SAME[k]) return SAME[k]; if (DRY[k] || k === '욕실' || k === '발코니' || k === '현관' || k === '실외기실') return k; var n = m.name || ''; if (/욕실|화장실/.test(n)) return '욕실'; if (/발코니|베란다/.test(n)) return '발코니'; if (/현관/.test(n)) return '현관'; if (/주방|부엌|식당/.test(n)) return '주방'; if (/거실/.test(n)) return '거실'; if (/드레스/.test(n)) return '드레스룸'; if (/실외기|다용도/.test(n)) return '실외기실'; if (/방/.test(n)) return '방'; return k || '기타'; };
  var COL = { 철거: '#b4232a', 창호: '#1f6f8b', 설비: '#0e7490', 전기: '#b45309', 목공: '#7c4a1e', 타일: '#4d7c0f', 도장: '#6d28d9', 도배: '#9d3f7a', 바닥: '#8a6a12', 가구: '#334155' };
  var ORDER = ['철거', '창호', '설비', '전기', '목공', '타일', '도장', '도배', '바닥', '가구'];   // 공사 순서

  // 문 폭은 그림에서 재지 않는다(2026-12-26): 원본 평면은 문을 축척과 상관없이 같은 화소 크기(23~30화소)로 그려, 재면 가운데값 513mm 가 나와 실제보다 좁았다(tools/naver_rules.md).
  //   캐드 파일(assets/cad_io.js · tools/plan_cad.py)과 같은 표준 폭을 쓴다. 사람이 적은 폭(wmm)이 있으면 그것이 먼저.
  var STD_DOOR = { 욕실: 0.75, 현관: 1.0, 드레스룸: 0.8, 피트: 0.6, 다용도: 0.8 };
  function inside(x, y, p) { var c = false, n = p.length; for (var i = 0; i < n; i++) { var a = p[i], b = p[(i + 1) % n]; if ((a[1] > y) !== (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]) c = !c; } return c; }
  function doorWidth(d, rs) {
    if (Number(d.wmm) > 0) return Number(d.wmm) / 1000;
    if (d.현관) return STD_DOOR.현관;
    var lx = d.cx == null ? 0 : d.cx - d.x1, ly = d.cx == null ? 0 : d.cy - d.y1, x = d.x1 + (d.x2 - d.x1 + lx) * 0.35, y = d.y1 + (d.y2 - d.y1 + ly) * 0.35;   // 문이 열려 들어가는 공간
    var r = rs.filter(function (q) { return inside(x, y, q.pts); })[0];
    return (r && STD_DOOR[r.kind]) || 0.9;
  }

  function calc(plan, ceilMm) {
    var mm = Number(plan && plan.mmpp) || 0, H = (Number(ceilMm) || 2300) / 1000, rs = [], i, j;
    ((plan && plan.rooms) || []).forEach(function (m) { if (!m.pts || m.pts.length < 3 || m.kind === '세대 밖') return; rs.push({ i: rs.length, name: m.name || '공간', kind: KIND(m), pts: m.pts, a0: Number(m.area) || 0 }); });
    rs.forEach(function (r) { r.A = mm ? area(r.pts) * mm * mm / 1e6 : r.a0; r.P = mm ? perim(r.pts) * mm / 1000 : 0; r.wins = []; r.doors = []; });
    var near = Math.max(14, mm ? 450 / mm : 14);
    // 창은 가장 가까운 공간 하나에, 문은 가까운 공간 모두에 붙인다(문은 두 공간 사이에 있다)
    var seenW = [], winSrc = ((plan && plan.창) || []).filter(function (w) { var mx = (w.x1 + w.x2) / 2, my = (w.y1 + w.y2) / 2, wp = Math.max(Math.abs(w.x2 - w.x1), Math.abs(w.y2 - w.y1)); for (var q = 0; q < seenW.length; q++) if (Math.hypot(seenW[q][0] - mx, seenW[q][1] - my) < Math.max(12, wp * 0.35)) return false; seenW.push([mx, my]); return true; });   // 같은 창이 겹쳐 두 번 읽힌 것은 하나로
    // 문틀 띠가 창으로도 읽힌 것과 방과 방 사이 틈은 창에서 뺀다(2026-12-26, 캐드 파일 tools/plan_cad.py outer_sash 와 같은 기준: 한쪽이 바깥이거나 발코니·실외기실). 사람이 폭을 적은 창은 그대로
    var dMid = ((plan && plan.문) || []).map(function (d) { return [(d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2]; }), off = mm ? 600 / mm : 0;
    var sideK = function (x, y) { for (var q = 0; q < rs.length; q++) if (inside(x, y, rs[q].pts)) return rs[q].kind || '?'; return ''; };
    winSrc = winSrc.filter(function (w) { if (Number(w.w_m) > 0) return true; var mx = (w.x1 + w.x2) / 2, my = (w.y1 + w.y2) / 2, hz = Math.abs(w.x2 - w.x1) >= Math.abs(w.y2 - w.y1);
      if (dMid.some(function (m) { return Math.hypot(m[0] - mx, m[1] - my) < 16; })) return false;
      if (!off) return true; var a = hz ? sideK(mx, my - off) : sideK(mx - off, my), b = hz ? sideK(mx, my + off) : sideK(mx + off, my);
      return !a || !b || /발코니|실외기실/.test(a + b); });
    var wins = winSrc.map(function (w, wi) { var mx = (w.x1 + w.x2) / 2, my = (w.y1 + w.y2) / 2, wpx = Math.max(Math.abs(w.x2 - w.x1), Math.abs(w.y2 - w.y1)), wm = Number(w.w_m) > 0 ? Number(w.w_m) : (mm ? wpx * mm / 1000 : 1.5), best = -1, bd = 1e12;
      rs.forEach(function (r) { var d = polyDist(mx, my, r.pts); if (d < bd) { bd = d; best = r.i; } }); if (best < 0 || bd > near * 2.5) best = -1;
      var out = best >= 0 && rs[best].kind === '발코니', h = Number(w.h_mm) > 300 ? Number(w.h_mm) / 1000 : (out ? 2.1 : 1.2), o = { w: Math.max(0.3, Math.min(6, wm)), h: h, r: best }; if (best >= 0) rs[best].wins.push(o); return o; });
    var doors = ((plan && plan.문) || []).map(function (d) { var mx = (d.x1 + d.x2) / 2, my = (d.y1 + d.y2) / 2;
      var o = { w: doorWidth(d, rs), h: 2.1, rr: [] }; rs.forEach(function (r) { if (polyDist(mx, my, r.pts) <= near) { r.doors.push(o); o.rr.push(r.i); } }); return o; });
    rs.forEach(function (r) { r.winW = 0; r.winA = 0; r.wins.forEach(function (o) { r.winW += o.w; r.winA += o.w * o.h; }); r.doorW = 0; r.doorA = 0; r.doors.forEach(function (o) { r.doorW += o.w; r.doorA += o.w * o.h; });
      r.wallG = r.P * H; r.wallN = Math.max(0, r.wallG - r.winA - r.doorA); });
    var sel = function (f) { return rs.filter(f); }, sum = function (L, k) { return L.reduce(function (s, r) { return s + r[k]; }, 0); }, ids = function (L) { return L.map(function (r) { return r.i; }); };
    var dry = sel(function (r) { return DRY[r.kind]; }), wet = sel(function (r) { return r.kind === '욕실'; }), ent = sel(function (r) { return r.kind === '현관'; }), bal = sel(function (r) { return r.kind === '발코니' || r.kind === '실외기실'; }),
      kit = sel(function (r) { return r.kind === '주방'; }), bed = sel(function (r) { return r.kind === '방' || r.kind === '드레스룸'; }), liv = sel(function (r) { return r.kind === '거실'; });
    var nm = function (L) { return L.length ? L.map(function (r) { return r.name; }).join('·') : ''; };
    var L = function (n, q, u, f, rr) { return { n: n, q: q, u: u, f: f, rs: rr || [] }; };
    var Hs = R2(H) + 'm', P = {};
    var allDoorN = doors.length, winN = wins.length;
    var dryWall = sum(dry, 'wallN'), dryA = sum(dry, 'A'), wetA = sum(wet, 'A'), wetWall = sum(wet, 'wallN'), balA = sum(bal, 'A'), balWall = sum(bal, 'wallN'), entA = sum(ent, 'A');
    var flr = dry.filter(function (r) { return r.kind !== '주방' || true; }), flrA = sum(flr, 'A');
    // ── 철거
    P.철거 = [
      L('바닥재(장판·마루) 철거', R1(flrA), '㎡', nm(dry) + ' 바닥 넓이 합', ids(dry)),
      L('벽지·천장지 철거', R1(dryWall + dryA), '㎡', '벽 ' + R1(dryWall) + '㎡ + 천장 ' + R1(dryA) + '㎡ (둘레 × 천장 ' + Hs + ' − 문·창)', ids(dry)),
      L('욕실 철거 (타일·기구·천장)', wet.length, '곳', nm(wet) || '욕실 없음', ids(wet)),
      L('욕실 타일 철거', R1(wetA + wetWall), '㎡', '바닥 ' + R1(wetA) + '㎡ + 벽 ' + R1(wetWall) + '㎡', ids(wet)),
      L('문·문틀 철거', allDoorN, '개', '도면에서 센 문', []),
      L('샷시 철거 (교체할 때만)', winN, '개', '도면에서 센 창', [])];
    // ── 창호
    var ww = wins.reduce(function (s, o) { return s + o.w; }, 0), wa = wins.reduce(function (s, o) { return s + o.w * o.h; }, 0);
    P.창호 = [
      L('창(샷시)', winN, '개', '도면에서 센 창', []),
      L('창 폭 합계', R1(ww), 'm', '창마다 잰 폭의 합', []),
      L('창 넓이', R1(wa), '㎡', '폭 × 높이(도면에 높이가 없으면 실내 1.2m · 발코니 2.1m)', []),
      L('방충망', winN, '개', '창 한 개에 한 벌', [])];
    // ── 설비
    P.설비 = [
      L('양변기', wet.length, '개', '욕실 한 곳에 하나', ids(wet)),
      L('세면대·세면 수전', wet.length, '세트', '욕실 한 곳에 하나', ids(wet)),
      L('샤워 수전·샤워기', wet.length, '세트', '욕실 한 곳에 하나', ids(wet)),
      L('욕실 바닥 배수구', wet.length, '개', '욕실 한 곳에 하나', ids(wet)),
      L('주방 싱크 수전·배수', kit.length || (liv.length ? 1 : 0), '곳', kit.length ? nm(kit) : '주방 이름이 없어 거실 쪽에 하나로 셈', ids(kit.length ? kit : liv)),
      L('세탁기 수전·배수', bal.length ? 1 : 0, '곳', bal.length ? '발코니·실외기실 쪽에 한 곳' : '발코니가 없음', ids(bal.slice(0, 1))),
      L('보일러 연결', 1, '식', '한 세대에 하나', [])];
    // ── 전기
    var lamp = 0, outl = 0, lampRs = [], outRs = [];
    dry.concat(ent, wet).forEach(function (r) { var a = r.kind === '욕실' || r.kind === '현관' ? 1 : Math.max(1, Math.ceil(r.A / 3)); lamp += a; lampRs.push(r.i); });
    dry.concat(ent, wet, bal).forEach(function (r) { var c = r.kind === '욕실' || r.kind === '현관' || r.kind === '발코니' || r.kind === '실외기실' ? 1 : Math.max(2, Math.round(r.P / 3)); outl += c; outRs.push(r.i); });
    P.전기 = [
      L('매입등', lamp, '개', '거실·방·주방은 3㎡마다 1개(올림), 욕실·현관은 1개', lampRs),
      L('스위치', allDoorN, '개', '도면에서 센 문 하나에 하나(어림)', []),
      L('콘센트', outl, '개', '벽 둘레 3m마다 1개(공간마다 최소 2개), 욕실·현관·발코니는 1개', outRs),
      L('분전반', 1, '식', '한 세대에 하나', []),
      L('통신·방송 단자', liv.length + bed.length, '개', '거실과 방 하나에 하나씩', ids(liv.concat(bed)))];
    // ── 목공
    P.목공 = [
      L('천장 면적', R1(dryA), '㎡', nm(dry) + ' 바닥 넓이와 같다', ids(dry)),
      L('천장 몰딩', R1(sum(dry, 'P')), 'm', '거실·방·주방 둘레의 합', ids(dry)),
      L('문·문틀(신규)', allDoorN, '개', '도면에서 센 문', []),
      L('붙박이장·수납장(방·드레스룸)', bed.length, '곳', nm(bed) + ' — 치수는 현장에서 잼', ids(bed))];
    // ── 타일
    var wetUp = wet.reduce(function (s, r) { return s + r.P * 1.2; }, 0);
    P.타일 = [
      L('욕실 바닥 타일', R1(wetA), '㎡', nm(wet) || '욕실 없음', ids(wet)),
      L('욕실 벽 타일', R1(wetWall), '㎡', '둘레 × 천장 ' + Hs + ' − 문·창', ids(wet)),
      L('욕실 방수', R1(wetA + wetUp), '㎡', '바닥 ' + R1(wetA) + '㎡ + 벽 1.2m 높이 ' + R1(wetUp) + '㎡', ids(wet)),
      L('현관 바닥 타일', R1(entA), '㎡', nm(ent) || '현관 없음', ids(ent)),
      L('발코니·실외기실 바닥 타일', R1(balA), '㎡', nm(bal) || '없음', ids(bal))];
    // ── 도장
    P.도장 = [
      L('거실·방·주방 벽+천장 도장', R1(dryWall + dryA), '㎡', '벽 ' + R1(dryWall) + '㎡ + 천장 ' + R1(dryA) + '㎡ (벽지 대신 페인트로 할 때)', ids(dry)),
      L('발코니·실외기실 벽+천장 도장', R1(balWall + balA), '㎡', '벽 ' + R1(balWall) + '㎡ + 천장 ' + R1(balA) + '㎡', ids(bal)),
      L('현관 벽+천장 도장', R1(sum(ent, 'wallN') + entA), '㎡', '벽 ' + R1(sum(ent, 'wallN')) + '㎡ + 천장 ' + R1(entA) + '㎡', ids(ent)),
      L('문틀·몰딩 도장', R1(sum(dry, 'P')), 'm', '몰딩 길이와 같다(어림)', ids(dry))];
    // ── 도배
    var paperA = dryWall + dryA, roll = 1.06 * 15.6, rolls = Math.ceil(paperA * 1.1 / roll);
    P.도배 = [
      L('벽', R1(dryWall), '㎡', '둘레 × 천장 ' + Hs + ' − 문·창 (거실·방·주방)', ids(dry)),
      L('천장', R1(dryA), '㎡', '바닥 넓이와 같다', ids(dry)),
      L('도배 넓이 합계', R1(paperA), '㎡', '벽 + 천장 · ' + R1(paperA / 3.3058) + '평', ids(dry)),
      L('실크 벽지 필요한 롤 수', rolls, '롤', '합계 × 1.1(자투리) ÷ 롤 1개 ' + R1(roll) + '㎡(폭 1.06m × 길이 15.6m), 올림', [])];
    // ── 바닥
    var base = dry.reduce(function (s, r) { return s + Math.max(0, r.P - r.doorW); }, 0);
    P.바닥 = [
      L('바닥재(마루·장판) 면적', R1(flrA), '㎡', nm(dry) + ' · ' + R1(flrA / 3.3058) + '평', ids(dry)),
      L('걸레받이', R1(base), 'm', '둘레 − 문 폭 (거실·방·주방, 문 폭은 표준값: 방 900 · 욕실 750 · 현관 1,000mm)', ids(dry)),
      L('문턱 정리', allDoorN, '곳', '문마다 한 곳', [])];
    // ── 가구
    P.가구 = [
      L('싱크대', kit.length || (liv.length ? 1 : 0), '곳', (kit.length ? nm(kit) : '주방 이름이 없어 거실 쪽에 하나로 셈') + ' — 길이는 현장에서 잼', ids(kit.length ? kit : liv)),
      L('신발장', ent.length ? 1 : 0, '곳', ent.length ? nm(ent) : '현관 없음', ids(ent)),
      L('욕실장·수건장', wet.length, '곳', nm(wet) || '없음', ids(wet)),
      L('붙박이장', bed.length, '곳', nm(bed), ids(bed))];
    return { 방: rs, mm: mm, H: H, 공정: ORDER.map(function (k) { return { k: k, 이름: k, 색: COL[k], 줄: P[k].filter(function (x) { return x.q > 0 || x.rs.length; }) }; }),
      합계: { 공간: rs.length, 바닥: R1(sum(rs, 'A')), 창: winN, 문: allDoorN, 욕실: wet.length, 척도: !!mm } };
  }
  var api = { calc: calc, ORDER: ORDER, COL: COL };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.JJQty = api;
})(typeof window !== 'undefined' ? window : this);
