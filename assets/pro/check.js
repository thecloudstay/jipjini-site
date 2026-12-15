(function () {
  var P = JJPro, $ = P.$, SB = 'https://pnqyysuyrovgnmrchrrg.supabase.co/rest/v1/rpc/pro_badge_check', K = 'sb_publishable_bABuZLQjcFFFGKIxZQ9o1g_nyvRIJmK';
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function show(h) { $('out').innerHTML = h; $('out').hidden = false; }
  function run(code) {
    code = String(code || '').trim().toUpperCase(); if (!/^JJ-\d{2}-\d{3,4}$/.test(code)) { show('<div class="st no">번호 모양이 다릅니다</div><p class="note">JJ-26-001 처럼 넣어 주세요.</p>'); return; }
    $('go').disabled = true; show('<p class="note" style="margin:0">집지니가 등록 번호를 확인하고 있습니다.</p>');
    fetch(SB, { method: 'POST', headers: { apikey: K, Authorization: 'Bearer ' + K, 'Content-Type': 'application/json' }, body: JSON.stringify({ p_code: code }) })
      .then(function (r) { if (!r.ok) throw 0; return r.json(); })
      .then(function (j) {
        P.ev('pro_check', { tool: 'check', found: j && j.found ? 1 : 0 });
        if (!j || !j.found) { show('<div class="st no">등록되지 않은 번호입니다</div><p class="note">' + esc(code) + ' — 번호를 다시 확인해 주세요.</p>'); return; }
        var on = j.status === '등록';
        show('<div class="st ' + (on ? 'ok' : 'no') + '">' + (on ? '집지니에 등록된 ' + esc(j.role) + '입니다' : '등록이 ' + esc(j.status) + '된 번호입니다') + '</div><dl><div><dt>등록 번호</dt><dd>' + esc(j.code) + '</dd></div><div><dt>이름</dt><dd>' + esc(j.name) + '</dd></div><div><dt>맡는 일</dt><dd>' + esc(j.trade || j.role) + '</dd></div><div><dt>지역</dt><dd>' + esc(j.region || '-') + '</dd></div><div><dt>등록</dt><dd>' + esc(j.since || '-') + '</dd></div></dl>');
      })
      .catch(function () { show('<div class="st no">지금은 확인하지 못했습니다</div><p class="note">잠시 뒤 다시 눌러 주세요.</p>'); })
      .then(function () { $('go').disabled = false; });
  }
  document.getElementById('f').addEventListener('submit', function (e) { e.preventDefault(); run($('code').value); });
  var m = location.search.match(/[?&]c=([A-Za-z0-9-]{6,16})/); if (m) { $('code').value = m[1].toUpperCase(); run(m[1]); }
})();
