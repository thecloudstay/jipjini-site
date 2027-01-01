/* 전문가용 편집기 「예상 공사비」를 견적서보다 작지 않게 채우는 셈 (2027-01-02 대표 「모두 같거나 조금 크게, 작으면 문제」)
   편집기는 그린 것만 셈해 초배·철거·기술자 품·보양·폐기물이 빠졌다. 도배·바닥·욕실·주방을 그렸으면 견적서와 같은 셈(std_quote.js)으로 줄을 뽑아,
   줄마다 편집기의 짝(PAIR)과 견주고 모자라는 만큼만 보탠다. 짝이 없는 줄(품·배관·감지기 등)은 그대로 더한다. 견적서 줄에 없는 것(욕조·젠다이·수납장 등)은 깎지 않는다.
   fit(rows, amt, info) — rows: 편집기 물량 줄, amt(r): 그 줄 금액(원)
     info: { 넓이: 실내 ㎡, 문: 방문 수, 도배바닥: 도배한 방의 바닥 ㎡, 욕실수: 타일을 놓은 욕실 수, 욕실바닥: 그 바닥 ㎡ } → [{ work, label, amt }] */
var JJCadCost = (function () {
  'use strict';
  var S = typeof JJStd !== 'undefined' ? JJStd : require('./std_quote.js');
  // [묶음, 견적서 줄, 편집기 줄]. 위에서부터 먼저 맞는 짝을 쓴다
  var PAIR = [
    ['paper', /^도배 — /, /^wallpaper\.(hapji|silk|x_lining|x_cornerBead)/], ['paper', /기존 벽지 제거/, /^wallpaper\.x_stripOld/],
    ['floor', /^바닥재/, /^flooring\.(janpan\d|gangmaru)/], ['floor', /기존 바닥 철거/, /^demolition\.x_floorStrip/], ['floor', /걸레받이/, /^flooring\.baseboard/],
    ['bath', /철거|떼어 내기/, /^demolition\.x_bathStrip/], ['bath', /방수/, /^bathroom\.waterproof/], ['bath', /타일/, /^tile\.(tileBathroom|x_tile)/], ['bath', /양변기|세면|샤워 수전|도기/, /^bathroom\.(porcelain|x_basinFaucet)/], ['bath', /평천장/, /^carpentry\.x_bathCeil/], ['bath', /환풍기/, /^bathroom\.ventilator/], ['bath', /액세서리/, /^bathroom\.accessoryWork/],
    ['kitchen', /타일/, /^tile\.tileKitchen/], ['kitchen', /상·하부장|상판|싱크볼|후드|쿡탑/, /^sink\.brand/],
    ['common', /보양/, /^preparation\.(consent|notice|ev|corridor|commonEntry)/], ['common', /실측/, /^preparation\.survey/], ['common', /폐기물 운반/, /^demolition\.(wasteTransport|x_wasteExtra)/], ['common', /양중 보조/, /^(demolition\.x_helper|preparation\.x_hoist)/], ['common', /사다리차/, /^demolition\.ladderCar/], ['common', /운임/, /^wallpaper\.x_delivery/], ['common', /실리콘/, /^etc\.x_silicone/]
  ];
  var NAME = { paper: ['wallpaper', '초배·퍼티·기존 벽지 제거·감지기'], floor: ['flooring', '기존 바닥 철거·면 고르기·부자재 (그대로 덮으면 빠집니다)'], bath: ['bathroom', '욕실 철거·배관·천장·부자재·인건비'], kitchen: ['sink', '상판·후드·수전·벽 타일·설치'], common: ['preparation', '신고·보양·실측·폐기물·운반·마감'] };
  var isPaper = function (r) { return !r.chk && /^wallpaper\.(hapji|silk)/.test(r.key || ''); }, isFloor = function (r) { return !r.chk && /^flooring\.(janpan\d|gangmaru)/.test(r.key || ''); }, isBath = function (r) { return !r.chk && r.key === 'tile.tileBathroom'; }, isKit = function (r) { return /^sink\.brand/.test(r.key || ''); };
  function num(v) { v = Number(v); return v > 0 && isFinite(v) ? v : 0; }
  function sum(a, f) { return a.reduce(function (s, x) { return s + num(f(x)); }, 0); }
  function fit(rows, amt, info) {
    var q = function (r) { return r.qty; }, P = rows.filter(isPaper), F = rows.filter(isFloor), B = rows.filter(isBath), K = rows.filter(isKit), wide = Math.max(num(info.넓이), 1), works = [], o = { base: false },
      A = { 전용: wide * 1.1, 바닥: 0, 현관: 0, 도배: 0, 도배바닥: 0, 롤: 0, 걸레받이: 0, 욕실: 0, 욕실바닥: 0, 욕실벽: 0, 방문: num(info.문), 발코니: 0, 발코니벽: 0 }, dogi = rows.some(function (r) { return r.key === 'bathroom.porcelain'; });
    if (sum(P, q)) { works.push('paper'); A.도배 = sum(P, q); A.도배바닥 = Math.max(num(info.도배바닥), A.도배 / 3.5); A.롤 = Math.ceil(A.도배 / 14); o.strip = !P.every(function (r) { return /덧방/.test(r.meth || ''); });
      o.paper = P.some(function (r) { return /LX/.test(r.key); }) ? 'diamant' : P.some(function (r) { return /silk/.test(r.key); }) ? 'silk' : 'hapji'; }
    if (sum(F, q)) { works.push('floor'); A.바닥 = sum(F, q); var fk = F.map(function (r) { return r.key + (r.meth || ''); }).join(' '); o.floor = /gangmaru/.test(fk) ? (/헤링본|쉐브론/.test(fk) ? 'tilemaru' : 'gangmaru') : /janpan(28|45)/.test(fk) ? 'jang28' : /janpan22/.test(fk) ? 'jang22' : 'jang18';
      A.걸레받이 = sum(rows.filter(function (r) { return r.key === 'flooring.baseboard' && !r.chk; }), q); o.base = A.걸레받이 > 0; A.방문 = Math.ceil(A.방문 * Math.min(1, A.바닥 / wide)); }
    if (sum(B, q)) { works.push('bath'); var all = sum(B, q); A.욕실 = Math.max(1, num(info.욕실수), dogi ? sum(rows.filter(function (r) { return r.key === 'bathroom.porcelain' && !r.chk; }), q) : 0); A.욕실바닥 = Math.min(all, num(info.욕실바닥) || A.욕실 * 2.8); A.욕실벽 = all - A.욕실바닥;
      o.tear = B.some(function (r) { return !/덧방/.test(r.meth || ''); }) || rows.some(function (r) { return r.key === 'bathroom.waterproof'; }); }
    if (K.length) works.push('kitchen');
    var L; if (works.length) L = S.quote(A, works, o).줄; else if (rows.some(function (r) { return !r.chk; })) L = S.quote({ 도배바닥: 1, 도배: 1, 롤: 1, 전용: wide * 1.1 }, ['paper'], {}).줄.filter(function (x) { return x.w === 'common' && !/폐기물/.test(x.품목); }); else return [];   // 조명 하나라도 신고·실측은 든다
    if (!dogi) L = L.filter(function (x) { return x.w !== 'bath' || !/양변기|세면|샤워 수전|도기 설치|도기·수전|액세서리/.test(x.품목); });   // 도기를 안 그렸으면 쓰던 것을 그대로 쓴다
    var sink = L.filter(function (x) { return x.w === 'kitchen' && x.단위 === 'm'; })[0], len = sum(K, function (r) { return r.unit === 'm' ? r.qty : 0; }), k = sink && len ? Math.max(1.8, len) / sink.수량 : 1;   // 그린 싱크대 길이로
    var std = {}, mine = {}, tot = {}; L.forEach(function (x) { var i = -1; PAIR.some(function (p, n) { if (p[0] === x.w && p[1].test(x.품목)) { i = n; return true; } return false; }); var v = x.금액 * (x.w === 'kitchen' && (x.단위 === 'm' || x.단위 === '㎡') ? k : 1); if (i < 0) tot[x.w] = (tot[x.w] || 0) + v; else std[i] = (std[i] || 0) + v; });
    rows.forEach(function (r) { PAIR.some(function (p, n) { if (p[2].test(r.key || '')) { mine[n] = (mine[n] || 0) + num(amt(r)); return true; } return false; }); });
    Object.keys(std).forEach(function (n) { var w = PAIR[n][0]; tot[w] = (tot[w] || 0) + Math.max(0, std[n] - (mine[n] || 0)); });
    var out = ['paper', 'floor', 'bath', 'kitchen', 'common'].filter(function (w) { return tot[w] >= 1; }).map(function (w) { var n = NAME[w][1]; if (w === 'paper' && o.strip === false) n = n.replace('·기존 벽지 제거', ''); if (w === 'common' && !works.length) n = n.replace('·폐기물', ''); return { work: NAME[w][0], label: n, amt: Math.round(tot[w]) }; });
    out.works = works; return out;
  }
  // 위 셈이 이미 값을 넣은 줄인가 — 「빠진 항목」 안내에서 뺀다
  function covers(key, works) { return PAIR.some(function (p) { return p[2].test(key || '') && (!works || p[0] === 'common' || works.indexOf(p[0]) >= 0); }); }
  return { fit: fit, covers: covers };
})();
if (typeof window !== 'undefined') window.JJCadCost = JJCadCost;
if (typeof module !== 'undefined' && module.exports) module.exports = JJCadCost;
