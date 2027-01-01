/* 전문가용 편집기 「예상 공사비」를 견적서보다 작지 않게 채우는 셈 (2027-01-01 대표 「모두 같거나 조금 크게, 작으면 문제」)
   편집기는 그린 것만 셈해 초배·퍼티·기술자 품·보양·폐기물이 빠졌다. 도배·바닥·욕실·주방을 그렸으면 견적서와 같은 셈(std_quote.js)으로 한 번 더 구해
   모자라는 만큼을 줄로 보탠다. 편집기 셈이 더 크면 그대로 둔다.
   fit(rows, amt, info) — rows: 편집기 물량 줄, amt(r): 그 줄 금액(원), info: { 넓이: 실내 ㎡, 문, 욕실: {이름: ㎡} } → [{ work, label, amt }] */
var JJCadCost = (function () {
  'use strict';
  var S = typeof JJStd !== 'undefined' ? JJStd : require('./std_quote.js');
  var isPaper = function (r) { return !r.chk && /^wallpaper\.(hapji|silk)/.test(r.key || ''); }, isFloor = function (r) { return !r.chk && /^flooring\.(janpan\d|gangmaru)/.test(r.key || ''); };
  var isBath = function (r) { return !r.chk && r.key === 'tile.tileBathroom'; }, isKit = function (r) { return /^sink\.brand/.test(r.key || ''); };
  // 어느 줄이 어느 묶음 몫인가 — 견적서 셈의 같은 묶음과 견준다
  function part(r) { var k = r.key || '', w = r.work || '';
    if (w === 'preparation' || /^demolition\.(wasteTransport|ladderCar|x_helper|x_wasteExtra)/.test(k) || k === 'etc.x_silicone') return 'common';
    if (w === 'wallpaper') return 'paper'; if (w === 'flooring' && k !== 'flooring.floorTile' || k === 'demolition.x_floorStrip') return 'floor';
    if (isKit(r) || k === 'tile.tileKitchen' || k === 'plumbing.x_sinkPipe') return 'kitchen';
    if (w === 'bathroom' || k === 'tile.tileBathroom' || /^tile\.x_/.test(k) || k === 'demolition.x_bathStrip' || /^carpentry\.x_bath/.test(k)) return 'bath'; return ''; }
  function sum(a, f) { return a.reduce(function (s, x) { return s + (Number(f(x)) || 0); }, 0); }
  function fit(rows, amt, info) {
    if (!rows.length) return []; var P = rows.filter(isPaper), F = rows.filter(isFloor), B = rows.filter(isBath), K = rows.filter(isKit), q = function (r) { return r.qty; }, has = {}, out = [], mine = {};
    rows.forEach(function (r) { var p = part(r); if (p) mine[p] = (mine[p] || 0) + (Number(amt(r)) || 0); });
    var wide = Math.max(Number(info.넓이) || 0, 1), A = { 전용: wide * 1.1, 바닥: 0, 현관: 0, 도배: 0, 도배바닥: 0, 롤: 0, 걸레받이: 0, 욕실: 0, 욕실바닥: 0, 욕실벽: 0, 방문: Number(info.문) || 0, 발코니: 0, 발코니벽: 0 }, o = { strip: true, base: false };
    if (P.length && sum(P, q) > 0) { has.paper = 1; A.도배 = sum(P, q); A.도배바닥 = A.도배 / 3.5; A.롤 = Math.ceil(A.도배 / 14); o.paper = P.some(function (r) { return /LX/.test(r.key); }) ? 'diamant' : P.some(function (r) { return /silk/.test(r.key); }) ? 'silk' : 'hapji'; }
    if (F.length && sum(F, q) > 0) { has.floor = 1; A.바닥 = sum(F, q); o.floor = F.some(function (r) { return /gangmaru/.test(r.key); }) ? (F.some(function (r) { return /헤링본|쉐브론|타일/.test(r.meth || ''); }) ? 'tilemaru' : 'gangmaru') : F.some(function (r) { return /janpan(28|45)/.test(r.key); }) ? 'jang28' : F.some(function (r) { return /janpan22/.test(r.key); }) ? 'jang22' : 'jang18';
      var b = rows.filter(function (r) { return r.key === 'flooring.baseboard' && !r.chk; }); A.걸레받이 = sum(b, q); o.base = A.걸레받이 > 0; A.방문 = Math.ceil(A.방문 * Math.min(1, A.바닥 / wide)); }
    if (B.length && sum(B, q) > 0) { var nm = {}; B.forEach(function (r) { (r.rooms || []).forEach(function (n) { nm[n] = 1; }); }); var ns = Object.keys(nm), all = sum(B, q), fl = sum(ns, function (n) { return (info.욕실 || {})[n]; });
      has.bath = 1; A.욕실 = Math.max(1, ns.length); A.욕실바닥 = Math.min(all, fl || A.욕실 * 2.8); A.욕실벽 = all - A.욕실바닥; o.tear = B.some(function (r) { return !/덧방/.test(r.meth || ''); }) || rows.some(function (r) { return r.key === 'bathroom.waterproof'; }); }
    if (K.length) has.kitchen = 1;
    var works = ['paper', 'floor', 'bath', 'kitchen'].filter(function (w) { return has[w]; }), z = S.quote(A, works, o), by = z.나눔;
    if (has.bath && !rows.some(function (r) { return r.key === 'bathroom.porcelain'; })) by.bath = sum(z.줄.filter(function (x) { return x.w === 'bath' && !/변기|세면|수전|액세서리/.test(x.품목); }), function (x) { return x.금액; });   // 도기를 안 그렸으면 쓰던 것을 그대로 쓴다
    if (has.kitchen) { var sink = z.줄.filter(function (x) { return x.w === 'kitchen' && x.단위 === 'm'; })[0], L = sum(K, function (r) { return r.unit === 'm' ? r.qty : 0; }); if (sink && L > sink.수량) by.kitchen += Math.round((L - sink.수량) * sink.단가); }
    var add = function (w, work, label) { var d = (by[w] || 0) - (mine[w] || 0); if (has[w] && d > 0) out.push({ work: work, label: label, amt: Math.round(d) }); };
    add('paper', 'wallpaper', '초배·퍼티·기존 벽지 제거·도배 품'); add('floor', 'flooring', '기존 바닥 철거·면 고르기·부자재·바닥 품'); add('bath', 'bathroom', '욕실 설비·천장·도기·부자재·타일 품'); add('kitchen', 'sink', '싱크대·상판·후드·벽 타일·설치 품');
    var com = works.length ? z.공통 : S.quote({ 도배바닥: 1, 도배: 1, 롤: 1, 바닥: 0, 걸레받이: 0, 욕실: 0, 방문: 0, 전용: wide * 1.1 }, ['paper'], {}).공통; if (com > (mine.common || 0)) out.push({ work: 'preparation', label: '신고·보양·실측·폐기물·운반·마감', amt: Math.round(com - (mine.common || 0)) });
    return out;
  }
  return { fit: fit, part: part, covers: function (r) { return isPaper(r) || isFloor(r) || isBath(r) || isKit(r); } };
})();
if (typeof window !== 'undefined') window.JJCadCost = JJCadCost;
if (typeof module !== 'undefined' && module.exports) module.exports = JJCadCost;
