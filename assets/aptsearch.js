/* 단지 찾기 — 사이트의 모든 단지 검색이 같이 쓰는 한 벌 (2026-11-22)
   대표 「송파동 한양아파트가 안 나온다」: 예전에는 검색어 전체가 「단지명+구」에 한 덩어리로 들어 있어야만 찾았다.
   동 이름을 붙이거나(송파동 한양), 「아파트」를 붙이거나, 순서를 바꾸면(한양 송파) 못 찾던 것을 고친다.
   JJSearch.find(…) 은 「헬리오시티 84」 「34평」 처럼 주택형까지 찾는다(2026-12-27).
   JJSearch.rank(검색어, 목록, 꺼내기, 개수) — 꺼내기(행) 은 { n: 단지명, g: 시도·구, d: 동, h: 세대수(find 만) } 을 돌려준다. */
(function (root) {
  function norm(s) { return String(s || '').toLowerCase().replace(/\(.*?\)/g, '').replace(/[\s·,.\-]/g, '').replace(/아파트|apt/g, ''); }
  function locTok(t) { return /(특별시|광역시|시|군|구|동|읍|면|리|가)$/.test(t) && t.length >= 2; }
  function score(q, f) {
    var n = norm(f.n), g = norm(f.g), d = norm(f.d), all = g + d + n, raw = String(q || '').trim();
    var whole = norm(raw); if (whole.length < 1) return 0;
    var s = 0;
    // 한 덩어리로 맞는 경우(가장 믿을 만함)
    if (n === whole) s = 100; else if (n.indexOf(whole) === 0) s = 85; else if (n.indexOf(whole) > 0) s = 70;
    else if ((d + n).indexOf(whole) > -1 || (g + n).indexOf(whole) > -1 || (g + d + n).indexOf(whole) > -1 || (n + d).indexOf(whole) > -1 || (n + g).indexOf(whole) > -1) s = 65;
    if (!s) {
      // 낱말로 나눠서: 모든 낱말이 단지명·구·동 어딘가에 있어야 한다
      var toks = raw.split(/\s+/).map(norm).filter(function (t) { return t; });
      if (toks.length < 2) {
        // 띄어쓰기 없이 「송파동한양」: 앞쪽이 구·동, 뒤쪽이 단지명인지 잘라 본다
        for (var i = 2; i < whole.length - 1 && !s; i++) { var a = whole.slice(0, i), b = whole.slice(i); if ((g.indexOf(a) > -1 || d.indexOf(a) > -1 || (a.length > 2 && (g.indexOf(a.slice(0, -1)) > -1 || d.indexOf(a.slice(0, -1)) > -1) && locTok(a))) && n.indexOf(b) > -1) s = n === b ? 62 : 55; }
        return s ? s - Math.min(8, n.length / 4) : 0;
      }
      var nameHit = 0, ok = true;
      toks.forEach(function (t) {
        if (n.indexOf(t) > -1) { nameHit += t.length; return; }
        if (g.indexOf(t) > -1 || d.indexOf(t) > -1) return;
        if (locTok(t) && t.length > 2 && (g.indexOf(t.slice(0, -1)) > -1 || d.indexOf(t.slice(0, -1)) > -1)) return;   // 「송파동」으로 쳤는데 자료는 「송파구」뿐일 때
        ok = false;
      });
      if (!ok || !nameHit) return 0;
      s = 40 + Math.min(20, nameHit * 3) + (nameHit >= n.length ? 12 : 0);
    }
    return s - Math.min(8, n.length / 4);   // 같은 점수면 이름이 짧은(더 꼭 맞는) 단지가 위
  }
  function rank(q, rows, pick, limit) {
    var out = [];
    for (var i = 0; i < rows.length; i++) { var sc = score(q, pick(rows[i])); if (sc > 0) out.push([sc, i]); }
    out.sort(function (a, b) { return b[0] - a[0] || a[1] - b[1]; });
    return out.slice(0, limit || 20).map(function (x) { return rows[x[1]]; });
  }
  /* 주택형 이름 표기 (2026-12-27) — 이름 숫자는 공급면적(㎡)이라 고객이 아는 「84㎡」 「34평」 과 달랐다. 모든 쪽이 이 한 벌만 쓴다(쪽을 만드는 도구는 tools/unit_name.py 가 같은 규칙).
     규칙: 「이름 · 전용 ○㎡ · 공급 약 ○평」. 평은 언제나 공급면적 기준(이름 숫자 ÷ 3.3058)이고 앞에 「공급」을 붙인다. 전용은 ㎡ 로만 적는다.
     이름 숫자가 전용의 1.1~1.7배가 아니면(이름이 전용 기준이거나 오피스텔 계약면적) 공급면적으로 볼 수 없으므로 평을 적지 않는다. */
  function supplyPy(t) { var n = parseFloat(t['이름']) || 0, e = Number(t['전용']) || 0; return e && n >= e * 1.1 && n < e * 1.7 ? Math.round(n / 3.3058) : 0; }
  function area(t) { return String(Math.round((Number(t['전용']) || 0) * 100) / 100); }
  function sub(t) { var p = supplyPy(t); return (Number(t['전용']) ? '전용\u00a0' + area(t) + '㎡' : '') + (p ? ' · 공급\u00a0약\u00a0' + p + '평' : ''); }
  function label(t) { var s = sub(t); return t['이름'] + (s ? ' · ' + s : ''); }
  // 좁은 칸에서는 두 줄로 나뉘는 꼴(가운뎃점은 넓을 때만)
  function html(t) { var p = supplyPy(t); return Number(t['전용']) ? '<small class="ua"><span>전용 ' + area(t) + '㎡</span>' + (p ? '<i> · </i><span>공급 약 ' + p + '평</span>' : '') + '</small>' : ''; }
  /* 검색어 끝이나 앞의 「84」 「전용 84」 「84㎡」 「34평」 「114A」 를 떼어 낸다 → { rest: 나머지 글자, test(주택형) } / 없으면 null */
  function parse(q) {
    var s = String(q || '').trim(), U = '(전용|공급)?\\s*(\\d{2,3}(?:\\.\\d+)?)\\s*(㎡|m2|제곱미터|평형대|평형|평대|평|타입|형)?([a-z]\\d?)?(?:타입|형)?';
    var m = new RegExp('^(.*?)' + U + '$', 'i').exec(s), rest, k;
    if (m && !/\d$/.test(m[1])) { rest = m[1]; k = m.slice(2); } else { m = new RegExp('^' + U + '\\s+(.*\\D)$', 'i').exec(s); if (!m) return null; k = m.slice(1, 5); rest = m[5]; }
    var v = Number(k[1]), py = /평/.test(k[2] || ''), tail = String(k[3] || '').toUpperCase(); if (v < 10 || (py ? v > 120 : v > 400)) return null;
    var far = function (t) { var e = Number(t['전용']) || 0; return v % 1 ? Math.abs(e - v) < 0.06 : Math.floor(e) === v || Math.round(e) === v; };
    return { rest: rest.trim(), first: !py && !tail && k[0] !== '공급' ? far : null, bare: !k[0] && !k[2] && !tail, test: function (t) {
      var e = Number(t['전용']) || 0, nm = String(t['이름']).toUpperCase(), n = parseFloat(nm) || 0, p = supplyPy(t);
      if (py) return k[0] === '전용' ? Math.abs(e / 3.3058 - v) < 1 : !!p && Math.abs(n / 3.3058 - v) < 1;
      if (tail) return nm.indexOf(k[1] + tail) === 0;
      if (k[0] === '공급') return !!p && Math.floor(n) === Math.floor(v);
      return far(t) || (!k[0] && !/㎡|m2|제곱/i.test(k[2] || '') && Math.floor(n) === v);
    } };
  }
  /* 단지 이름과 주택형을 함께 찾기. types = data/plans/types.json {단지번호: [[이름, 전용], …]} → [{ r: 줄, t: 주택형 또는 null, n: 그 단지에서 맞는 수 }]
     단지 이름이 있으면 주택형마다 한 줄, 숫자만 치면 단지마다 한 줄(세대수 많은 단지부터) */
  function find(q, rows, pick, code, types, limit) {
    limit = limit || 12; var u = parse(q), out = [], seen = {}, plain = rank(q, rows, pick, limit);
    if (u && types) {
      var pool = u.rest ? rank(u.rest, rows, pick, 40) : rows, one = !u.rest;
      if (one) pool = rows.slice().sort(function (a, b) { return (Number(pick(b).h) || 0) - (Number(pick(a).h) || 0); });
      // 「84」 는 대개 전용면적을 뜻한다 → 전용이 맞는 주택형을 먼저 담고, 이름 숫자만 맞는 것(84A · 전용 59㎡)은 그 뒤에
      (u.first ? [u.first, function (t) { return !u.first(t) && u.test(t); }] : [u.test]).forEach(function (ok) {
        for (var i = 0; i < pool.length && out.length < limit; i++) {
          var c = code(pool[i]); if (one && seen[c]) continue;
          var h = (types[c] || []).map(function (x) { return { '이름': x[0], '전용': x[1] }; }).filter(ok);
          if (!h.length) continue; seen[c] = 1;
          h.slice(0, one ? 1 : limit - out.length).forEach(function (t) { out.push({ r: pool[i], t: t, n: h.length }); });
        }
      });
      if (u.rest && !out.length && !plain.length) plain = pool.slice(0, limit);   // 그 단지에 그 넓이가 없으면 단지만이라도 보여 준다
    }
    plain = plain.filter(function (r) { return !seen[code(r)]; }).map(function (r) { return { r: r, t: null, n: 0 }; });
    return (u && u.bare && u.rest && plain.length && score(q, pick(plain[0].r)) >= 65 ? plain.concat(out) : out.concat(plain)).slice(0, limit);   // 「현대10차 85」 처럼 이름에 그 숫자가 든 단지가 먼저
  }
  var TY = null;
  function loadTypes(base) { if (!TY) { TY = fetch((base == null ? '/' : base) + 'data/plans/types.json').then(function (r) { if (!r.ok) throw 0; return r.json(); }); TY.catch(function () { TY = null; }); } return TY; }
  // 숫자가 든 검색어일 때만 주택형 목록을 받는다(처음 여는 쪽이 무거워지지 않게)
  function needTypes(q, base) { return parse(q) ? loadTypes(base).catch(function () { return null; }) : Promise.resolve(null); }
  var unit = { py: supplyPy, area: area, sub: sub, label: label, html: html, parse: parse };
  var api = { norm: norm, score: score, rank: rank, find: find, needTypes: needTypes, unit: unit };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else { root.JJSearch = api; root.JJUnit = unit; }
})(typeof window !== 'undefined' ? window : this);
