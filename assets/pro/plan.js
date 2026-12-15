/* 공정표 작성기 — 집지니 세부공정 표준(data/pro-phases.json)으로 순서·기간·양생·주문 마감일을 계산한다. 계산은 전부 기기 안에서. */
(function () {
  var P = JJPro, $ = P.$, D = null, S = { size: 1, rest: 1, off: {}, adj: {} }, R = null;
  var HOL = '2026-12-25 2027-01-01 2027-02-06 2027-02-07 2027-02-08 2027-02-09 2027-03-01 2027-05-05 2027-05-13 2027-06-06 2027-08-15 2027-08-16 2027-09-14 2027-09-15 2027-09-16 2027-10-03 2027-10-04 2027-10-09 2027-10-11 2027-12-25 2027-12-27 2028-01-01'.split(' ').reduce(function (o, d) { o[d] = 1; return o; }, {});
  var DAY = 864e5;
  function add(d, n) { var x = new Date(d.getTime()); x.setDate(x.getDate() + n); return x; }
  function ok(d, noise) { var w = d.getDay(); if (w === 0 || HOL[P.iso(d)]) return false; if (w === 6 && (noise || S.rest === 2)) return false; return true; }
  function nextOk(d, noise) { var n = 0; while (!ok(d, noise) && n++ < 30) d = add(d, 1); return d; }

  /* 계산: 고른 묶음을 순서대로. with = 같은 날 같이 들어감, after = 앞 공정이 끝난 뒤 비워야 하는 달력일 */
  function calc(startIso) {
    var cur = P.day(startIso), out = [], by = {}, work = 0;
    D.blocks.forEach(function (b) {
      if (S.off[b.id]) return;
      var a = S.adj[b.id] || { s: 0, d: 0 }, days = Math.max(1, b.days[S.size] + a.d), st = cur, wait = null;
      if (b.with && by[b.with]) st = by[b.with].start;
      if (b.after && by[b.after[0]]) { var min = add(by[b.after[0]].end, b.after[1] + 1); if (min > st) { st = min; } wait = { from: add(by[b.after[0]].end, 1), to: add(by[b.after[0]].end, b.after[1]), why: b.after[2] }; }
      if (a.s) st = add(st, a.s);
      st = nextOk(st, b.noise);
      var d = st, left = days - 1; while (left > 0) { d = add(d, 1); if (ok(d, b.noise)) left--; }
      var r = { b: b, start: st, end: d, days: days, wait: wait }; by[b.id] = r; out.push(r);
      if (!(b.with && by[b.with])) work += days;
      var nx = add(d, 1); if (nx > cur) cur = nx;
    });
    if (!out.length) return null;
    var first = out[0].start, last = out.reduce(function (m, r) { return r.end > m ? r.end : m; }, out[0].end), total = Math.round((last - first) / DAY) + 1;
    var today = P.day(P.today()), leads = D.leads.filter(function (l) { return by[l.block]; }).map(function (l) { var due = add(by[l.block].start, -l.days); return { item: l.item, note: l.note, due: due, left: Math.round((due - today) / DAY), block: by[l.block].b.label }; }).sort(function (x, y) { return x.due - y.due; });
    return { rows: out, by: by, first: first, last: last, total: total, work: work, leads: leads, late: leads.filter(function (l) { return l.left < 0; }) };
  }

  function chips(id, key) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; S[key] = Number(b.getAttribute('data-v')); [].forEach.call($(id).children, function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); draw(); }); }
  chips('size', 'size'); chips('rest', 'rest');
  $('pick').addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; var id = b.getAttribute('data-b'); if (S.off[id]) delete S.off[id]; else S.off[id] = 1; b.setAttribute('aria-pressed', S.off[id] ? 'false' : 'true'); draw(); });
  $('start').addEventListener('change', draw);
  $('gantt').addEventListener('click', function (e) {
    var b = e.target.closest('button[data-a]'); if (!b) return; var id = b.getAttribute('data-b'), a = S.adj[id] = S.adj[id] || { s: 0, d: 0 }, k = b.getAttribute('data-a');
    if (k === 's+') a.s++; if (k === 's-') a.s = Math.max(0, a.s - 1); if (k === 'd+') a.d++; if (k === 'd-') a.d--;
    S.open = id; draw(); P.ev('pro_adjust', { tool: 'plan' });
  });
  $('reset').onclick = function () { S.adj = {}; draw(); };

  function draw() {
    if (!D) return; var iso = $('start').value; if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return;
    R = calc(iso); if (!R) { $('big').textContent = '공사를 하나 이상 골라 주세요'; $('gantt').innerHTML = ''; return; }
    var weeks = Math.round(R.total / 7 * 10) / 10;
    $('big').textContent = '총 ' + R.total + '일 · 약 ' + weeks + '주';
    $('span').textContent = P.md(R.first) + ' 착공 → ' + P.md(R.last) + ' 준공';
    $('k1').textContent = R.work + '일'; $('k2').textContent = (R.total - R.work) + '일'; $('k3').textContent = R.late.length + '개'; $('k3').className = R.late.length ? 'late' : '';
    var w = $('warn');
    if (R.late.length) { var need = -Math.min.apply(null, R.late.map(function (l) { return l.left; })); w.hidden = false; w.innerHTML = '<span class="late">' + R.late.map(function (l) { return l.item.split('(')[0]; }).join(', ') + '</span> 주문 마감이 이미 지났습니다. 오늘 바로 주문하거나 착공을 <b>' + need + '일</b> 늦춰야 자재를 기다리며 사람이 노는 날이 생기지 않습니다.'; }
    else w.hidden = true;
    var n = R.total, pct = function (d) { return Math.round((d - R.first) / DAY) / n * 100; };
    var mid = add(R.first, Math.floor(n / 2));
    $('axis').innerHTML = '<span>' + P.md(R.first) + '</span><span>' + P.md(mid) + '</span><span>' + P.md(R.last) + '</span>';
    $('gantt').innerHTML = R.rows.map(function (r) {
      var b = r.b, l = pct(r.start), wd = (Math.round((r.end - r.start) / DAY) + 1) / n * 100, wait = '';
      if (r.wait && r.wait.to >= r.wait.from) wait = '<s style="left:' + pct(r.wait.from) + '%;width:' + ((Math.round((r.wait.to - r.wait.from) / DAY) + 1) / n * 100) + '%" title="' + r.wait.why + '"></s>';
      return '<div class="gr"><div class="nm">' + b.label + '<small>' + P.md(r.start) + (r.end > r.start ? '~' + P.md(r.end) : '') + ' · ' + r.days + '일</small></div><div class="tr" style="--n:' + n + '">' + wait + '<i style="left:' + l + '%;width:' + wd + '%"></i></div>' +
        '<details' + (S.open === b.id ? ' open' : '') + '><summary>세부 ' + b.items.length + '단계 · 검수 포인트' + (r.wait ? ' · ' + r.wait.why : '') + '</summary><div class="adj"><button type="button" data-a="s+" data-b="' + b.id + '">하루 늦추기</button><button type="button" data-a="s-" data-b="' + b.id + '">하루 당기기</button><button type="button" data-a="d+" data-b="' + b.id + '">기간 +1</button><button type="button" data-a="d-" data-b="' + b.id + '">기간 −1</button><span>뒤 공정이 같이 밀립니다</span></div><ul>' +
        b.items.map(function (it) { return '<li>' + it.name + '<small>' + [it.who, it.dur, it.pre && ('먼저: ' + it.pre), it.cure, it.check && ('검수: ' + it.check)].filter(Boolean).join(' · ') + '</small></li>'; }).join('') + '</ul></details></div>';
    }).join('');
    $('lead').querySelector('tbody').innerHTML = R.leads.map(function (l) { return '<tr><td>' + l.item + (l.note ? '<small>' + l.note + '</small>' : '') + '</td><td class="d">' + P.md(l.due) + '</td><td class="d' + (l.left < 0 ? ' late' : '') + '">' + (l.left < 0 ? (-l.left) + '일 지남' : l.left === 0 ? '오늘' : l.left + '일') + '</td></tr>'; }).join('');
    P.set('plan', { start: iso, size: S.size, rest: S.rest, off: S.off, site: $('site').value });
    window.JJPlan = { total: R.total, work: R.work, late: R.late.length, rows: R.rows.length };
  }
  function text() {
    var L = ['[공정표] ' + ($('site').value.trim() || '') + ' ' + P.md(R.first) + ' 착공 → ' + P.md(R.last) + ' 준공 (총 ' + R.total + '일)'];
    R.rows.forEach(function (r) { L.push(P.md(r.start) + (r.end > r.start ? '~' + P.md(r.end) : '') + ' ' + r.b.label + (r.wait ? ' (' + r.wait.why + ' 뒤)' : '')); });
    L.push('', '자재 주문 마감'); R.leads.forEach(function (l) { L.push(P.md(l.due) + ' ' + l.item); });
    L.push('', '집지니 공정표 작성기 jipjini.com'); return L.join('\n').replace(/ +/g, ' ');
  }
  $('copy').onclick = function () { if (R) P.copy(text(), 'said', 'plan'); };
  $('print').onclick = function () { P.ev('pro_print', { tool: 'plan' }); window.print(); };
  $('ics').onclick = function () {
    if (!R) return; var z = function (d) { return P.iso(d).replace(/-/g, ''); }, site = $('site').value.trim(), ev = [];
    R.rows.forEach(function (r, i) { ev.push('BEGIN:VEVENT', 'UID:jjplan-' + i + '-' + z(r.start) + '@jipjini.com', 'DTSTAMP:' + z(new Date()) + 'T000000Z', 'DTSTART;VALUE=DATE:' + z(r.start), 'DTEND;VALUE=DATE:' + z(add(r.end, 1)), 'SUMMARY:' + (site ? site + ' ' : '') + r.b.label, 'END:VEVENT'); });
    R.leads.forEach(function (l, i) { ev.push('BEGIN:VEVENT', 'UID:jjlead-' + i + '-' + z(l.due) + '@jipjini.com', 'DTSTAMP:' + z(new Date()) + 'T000000Z', 'DTSTART;VALUE=DATE:' + z(l.due), 'DTEND;VALUE=DATE:' + z(add(l.due, 1)), 'SUMMARY:주문 마감 — ' + l.item.replace(/,/g, '·'), 'END:VEVENT'); });
    var blob = new Blob([['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//jipjini//pro plan//KO', 'CALSCALE:GREGORIAN'].concat(ev, ['END:VCALENDAR']).join('\r\n')], { type: 'text/calendar;charset=utf-8' });
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'gongjeongpyo.ics'; document.body.appendChild(a); a.click(); a.remove();
    P.say('said', '달력 파일을 받았습니다. 열면 공정 ' + R.rows.length + '개와 주문 마감 ' + R.leads.length + '개가 달력에 들어갑니다.'); P.ev('pro_ics', { tool: 'plan' });
  };

  var saved = P.get('plan', null), q = (location.search.match(/[?&]start=(\d{4}-\d{2}-\d{2})/) || [])[1];
  $('start').value = q || (saved && saved.start >= P.today() ? saved.start : P.iso(nextOk(add(new Date(), 28), true)));
  if (saved && saved.site) $('site').value = saved.site;
  fetch('/data/pro-phases.json').then(function (r) { return r.json(); }).then(function (j) {
    D = j; $('pick').innerHTML = j.blocks.filter(function (b) { return !b.must; }).map(function (b) { return '<button type="button" class="chip" aria-pressed="true" data-b="' + b.id + '">' + b.label + '</button>'; }).join(''); draw();
  }).catch(function () { $('big').textContent = '공정 자료를 불러오지 못했습니다. 새로 고쳐 주세요.'; });
})();
