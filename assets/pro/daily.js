(function () {
  var P = JJPro, $ = P.$, D = null, S = { blocks: {}, checks: {} };
  var ids = ['site', 'date', 'done', 'next', 'in', 'need', 'issue'];
  var last = P.get('daily_last', null);
  $('date').value = P.today();
  if (last && last.site) $('site').value = last.site;
  if (last && last.next && last.date !== P.today()) { $('yrow').hidden = false; $('ybtn').onclick = function () { $('done').value = last.next; draw(); P.ev('pro_carry', { tool: 'daily' }); }; }

  fetch('/data/pro-phases.json').then(function (r) { return r.json(); }).then(function (j) {
    D = j; $('blocks').innerHTML = j.blocks.map(function (b) { return '<button type="button" class="chip" aria-pressed="false" data-b="' + b.id + '">' + b.label + '</button>'; }).join('');
    draw();
  }).catch(function () { $('chint').textContent = '공종 자료를 불러오지 못했습니다. 새로 고쳐 주세요.'; });

  $('blocks').addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return; var id = b.getAttribute('data-b');
    if (S.blocks[id]) delete S.blocks[id]; else S.blocks[id] = 1;
    b.setAttribute('aria-pressed', S.blocks[id] ? 'true' : 'false'); crew(); checks(); draw();
  });
  function blk(id) { return D.blocks.filter(function (b) { return b.id === id; })[0]; }
  function picked() { return D ? D.blocks.filter(function (b) { return S.blocks[b.id]; }) : []; }
  function crew() {
    $('crew').innerHTML = picked().map(function (b) { return '<div><label>' + b.label + '</label><div class="step"><button type="button" data-d="-1" data-b="' + b.id + '" aria-label="' + b.label + ' 한 명 줄이기">−</button><output>' + S.blocks[b.id] + '</output><button type="button" data-d="1" data-b="' + b.id + '" aria-label="' + b.label + ' 한 명 늘리기">+</button></div></div>'; }).join('');
  }
  $('crew').addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; var id = b.getAttribute('data-b'); S.blocks[id] = Math.max(1, Math.min(20, S.blocks[id] + Number(b.getAttribute('data-d')))); crew(); draw(); });
  function checks() {
    var rows = []; picked().forEach(function (b) { b.items.forEach(function (it, i) { if (!it.check) return; var k = b.id + i; rows.push('<li><label><input type="checkbox" data-k="' + k + '"' + (S.checks[k] ? ' checked' : '') + '><span>' + it.check + '<small>' + b.label + ' · ' + it.name + (it.cure ? ' · ' + it.cure : '') + '</small></span></label></li>'); }); });
    $('checks').innerHTML = rows.join(''); $('chint').hidden = rows.length > 0;
  }
  $('checks').addEventListener('change', function (e) { var k = e.target.getAttribute('data-k'); if (!k) return; if (e.target.checked) S.checks[k] = 1; else delete S.checks[k]; draw(); });
  document.getElementById('f').addEventListener('input', draw);
  ['c1', 'c2', 'c3'].forEach(function (c) { $(c).addEventListener('change', draw); });

  function key() { return 'daily_log_' + ($('site').value.trim() || '이름 없는 현장'); }
  function log() { return P.get(key(), {}); }
  function model() {
    var pk = picked(), total = pk.reduce(function (a, b) { return a + S.blocks[b.id]; }, 0);
    var chk = [], miss = []; pk.forEach(function (b) { b.items.forEach(function (it, i) { if (!it.check) return; (S.checks[b.id + i] ? chk : miss).push(it.check); }); });
    var lg = log(), today = $('date').value.trim(), acc = 0, days = {};
    Object.keys(lg).forEach(function (d) { if (d === today) return; days[d] = 1; acc += lg[d].total || 0; });
    days[today] = 1;
    return { site: $('site').value.trim(), date: today, pk: pk, total: total, crew: pk.map(function (b) { return b.label + ' ' + S.blocks[b.id]; }).join(', '),
      done: $('done').value.trim(), next: $('next').value.trim(), in: $('in').value.trim(), need: $('need').value.trim(), issue: $('issue').value.trim(),
      chk: chk, miss: miss, off: [$('c1').checked, $('c2').checked, $('c3').checked], acc: acc + total, nth: Object.keys(days).length };
  }
  function text(m) {
    var L = ['[작업일보] ' + (/^\d{4}-\d{2}-\d{2}$/.test(m.date) ? P.md(m.date) : m.date)];
    if (m.site) L.push('현장: ' + m.site);
    L.push('출역: ' + m.total + '명' + (m.crew ? ' (' + m.crew + ')' : '') + ' · 누계 ' + m.acc + '품 · ' + m.nth + '일째');
    L.push('한 일: ' + (m.done || '-'));
    if (m.in) L.push('들어온 자재: ' + m.in);
    L.push('내일: ' + (m.next || '-'));
    if (m.need) L.push('필요 자재: ' + m.need);
    L.push('특이사항: ' + (m.issue || '없음'));
    if (m.chk.length + m.miss.length) L.push('검수: ' + m.chk.length + '/' + (m.chk.length + m.miss.length) + (m.miss.length ? ' · 남은 것: ' + m.miss.slice(0, 3).join(' / ') + (m.miss.length > 3 ? ' 외 ' + (m.miss.length - 3) : '') : ' 모두 확인'));
    L.push('퇴근 확인: 전기 ' + (m.off[0] ? '○' : '×') + ' · 수도 ' + (m.off[1] ? '○' : '×') + ' · 문 ' + (m.off[2] ? '○' : '×'));
    return L.join('\n');
  }
  function draw() {
    if (!D) return; var m = model();
    $('big').textContent = m.total + '명'; $('acc').textContent = '누계 ' + m.acc + '품 · ' + m.nth + '일째';
    $('sum').textContent = m.total ? '오늘 ' + m.total + '명' : '공종을 누르면 인원 칸이 생깁니다.';
    $('pv').textContent = text(m); table();
  }
  function table() {
    var lg = log(), ds = Object.keys(lg).sort().reverse().slice(0, 30);
    $('log').querySelector('tbody').innerHTML = ds.length ? ds.map(function (d) { return '<tr><td class="d">' + d + '</td><td>' + (lg[d].crew || '') + '</td><td class="n">' + lg[d].total + '</td></tr>'; }).join('') : '<tr><td colspan="3" style="color:#6B7067">아직 없습니다.</td></tr>';
  }
  function keep(m) { var lg = log(); lg[m.date] = { total: m.total, crew: m.crew }; P.set(key(), lg); P.set('daily_last', { site: m.site, date: m.date, next: m.next }); table(); }
  $('copy').onclick = function () { var m = model(); keep(m); P.copy(text(m), 'said', 'daily'); };
  $('wipe').onclick = function () { try { localStorage.removeItem('jjpro_' + key()); } catch (e) {} draw(); P.say('said', '이 현장 기록을 지웠습니다.'); };
  $('png').onclick = function () {
    var m = model(); keep(m);
    P.fonts().then(function () {
      var cv = $('cv'), c = cv.getContext('2d'), W = 1240, rows = [['현장', m.site || '-'], ['출역', m.total + '명' + (m.crew ? ' — ' + m.crew : '')], ['공수 누계', m.acc + '품 · ' + m.nth + '일째'], ['오늘 끝낸 일', m.done || '-'], ['들어온 자재', m.in || '-'], ['내일 할 일', m.next || '-'], ['필요한 자재', m.need || '-'], ['특이사항', m.issue || '없음'],
        ['검수', (m.chk.length + m.miss.length) ? (m.chk.length + '/' + (m.chk.length + m.miss.length) + ' 확인' + (m.miss.length ? '\n남은 것: ' + m.miss.join(' / ') : '')) : '-'],
        ['퇴근 확인', '전기 ' + (m.off[0] ? '○' : '×') + '   수도 ' + (m.off[1] ? '○' : '×') + '   문 ' + (m.off[2] ? '○' : '×')]];
      P.font(c, 400, 30); var hs = rows.map(function (r) { return Math.max(1, P.lines(c, r[1], W - 140 - 250)) * 46 + 40; });
      cv.height = 216 + hs.reduce(function (a, b) { return a + b; }, 0) + 190;
      P.head(c, W, '작업일보', [m.date, /^\d{4}-\d{2}-\d{2}$/.test(m.date) ? '일월화수목금토'.charAt(P.day(m.date).getDay()) + '요일' : '']);
      var y = 218; rows.forEach(function (r, i) {
        c.fillStyle = P.C.PEN; P.font(c, 400, 26); c.fillText(r[0], 70, y + 52);
        c.fillStyle = i === 1 ? P.C.G : P.C.INK; P.font(c, i === 1 ? 600 : 400, 30); P.wrap(c, r[1], 320, y + 54, W - 140 - 250, 46);
        y += hs[i]; c.fillStyle = P.C.RULE; c.fillRect(70, y, W - 140, 1);
      });
      P.foot(c, W, cv.height); P.save(cv, 'jakeop-ilbo-' + m.date + '.png', 'said', 'daily');
    });
  };
})();
