/* 집지니 상담 메모 (2026-12-14) — 고객 페이지·견적서 화면에서 상담하며 바로 주고받는 메모
   JJMemo.mount(el, { k: 고객 페이지 열쇠, exec: 콘솔 주소, staff: 직원 화면이면 true })
   고객: ?type=portal_memo_post 로 남김. 직원: 콘솔 로그인(이 기기)으로 rpc api_memoPost / api_memoSet. 12초마다 새로 읽음. */
(function () {
  var PROC = ['철거', '설비', '전기·조명', '목공', '도장·필름', '도배', '바닥', '타일·욕실', '주방', '창호', '가구·수납', '청소·기타'];
  var KIND = ['메모', '공정 세부 체크', '모델 적용 요청', '메모 삭제 요청'];
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function sb() { try { var c = JSON.parse(localStorage.getItem('jjf_conf') || 'null'); if (!c || !c.url || !c.anon) return null; var key = 'sb-' + c.url.replace(/^https:\/\//, '').split('.')[0] + '-auth-token', s = JSON.parse(localStorage.getItem(key) || 'null'); return s && s.refresh_token ? { c: c, key: key, s: s } : null; } catch (_e) { return null; } }
  function tok() {
    var A = sb(); if (!A) return Promise.reject(new Error('콘솔에 로그인한 기기에서 남길 수 있습니다'));
    if ((A.s.expires_at || 0) * 1000 > Date.now() + 90000) return Promise.resolve(A.s.access_token);
    return fetch(A.c.url + '/auth/v1/token?grant_type=refresh_token', { method: 'POST', headers: { apikey: A.c.anon, 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token: A.s.refresh_token }) }).then(function (r) { return r.json(); }).then(function (n) {
      if (!n || !n.access_token) throw new Error('콘솔 로그인이 끝났습니다 — 콘솔에서 다시 로그인해 주세요'); var keep = Object.assign({}, A.s, n); if (!keep.expires_at && n.expires_in) keep.expires_at = Math.floor(Date.now() / 1000) + n.expires_in; localStorage.setItem(A.key, JSON.stringify(keep)); return n.access_token; });
  }
  var CSS = '.jjm{font-family:"IBM Plex Sans KR",system-ui,sans-serif;color:#1C1F1B}.jjm *{box-sizing:border-box}' +
    '.jjm-l{display:flex;flex-direction:column;gap:8px;max-height:52vh;overflow:auto;margin:0 0 12px}' +
    '.jjm-i{border:1px solid #DCDFD8;border-radius:4px;padding:10px 12px;background:#fff}.jjm-i.c{background:#F6F7F4}' +
    '.jjm-h{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:12px;color:#6B7067;margin-bottom:4px}' +
    '.jjm-w{font-weight:600;color:#1C1F1B}.jjm-t{border:1px solid #DCDFD8;border-radius:4px;padding:1px 6px}.jjm-s{margin-left:auto}.jjm-s.ok{color:#1F5E2E;font-weight:600}' +
    '.jjm-b{font-size:15px;line-height:1.55;white-space:pre-wrap;word-break:break-all}.jjm-x{display:flex;gap:6px;margin-top:8px}' +
    '.jjm-x button,.jjm-k button{min-height:36px;padding:0 12px;border:1px solid #DCDFD8;border-radius:4px;background:#fff;font:inherit;font-size:13px;color:#1C1F1B;cursor:pointer}' +
    '.jjm-k{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px}.jjm-k button.on{border-color:#1C1F1B;background:#1C1F1B;color:#fff}' +
    '.jjm select,.jjm textarea,.jjm input{width:100%;border:1px solid #DCDFD8;border-radius:4px;padding:10px;font:inherit;font-size:15px;color:#1C1F1B;background:#fff;margin-bottom:8px}' +
    '.jjm textarea{min-height:72px;resize:vertical}.jjm-r{display:flex;gap:8px}.jjm-r>*{flex:1}' +
    '.jjm-go{width:100%;min-height:46px;border:0;border-radius:4px;background:#1F5E2E;color:#fff;font:inherit;font-size:15px;font-weight:600;cursor:pointer}.jjm-go:disabled{opacity:.5}' +
    '.jjm-m{font-size:13px;color:#6B7067;min-height:18px;margin-top:6px}.jjm-e{font-size:14px;color:#6B7067;padding:6px 0}';
  function mount(el, o) {
    if (!document.getElementById('jjmCss')) { var st = document.createElement('style'); st.id = 'jjmCss'; st.textContent = CSS; document.head.appendChild(st); }
    var S = { list: [], kind: '메모', sig: '', t: 0, busy: false };
    var staffOk = !!(o.staff && sb()), canWrite = !o.staff || staffOk;
    el.classList.add('jjm');
    el.innerHTML = '<div class="jjm-l" aria-live="polite"><div class="jjm-e">불러오는 중</div></div>' +
      (canWrite ? '<div class="jjm-k">' + KIND.map(function (x) { return '<button type="button" data-k="' + esc(x) + '"' + (x === '메모' ? ' class="on"' : '') + '>' + esc(x) + '</button>'; }).join('') + '</div>' +
        '<div class="jjm-f"></div><button type="button" class="jjm-go">' + (o.staff ? '코디로 남기기' : '남기기') + '</button><div class="jjm-m"></div>'
        : '<div class="jjm-m">직원 화면입니다. 콘솔에 로그인한 기기에서 열면 여기서 바로 남길 수 있습니다.</div>');
    var L = el.querySelector('.jjm-l'), F = el.querySelector('.jjm-f'), M = el.querySelector('.jjm-m');
    function msg(t) { if (M) M.textContent = t || ''; }
    function form() {
      if (!F) return; var k = S.kind, h = '';
      if (k === '메모 삭제 요청') { var mine = S.list.filter(function (m) { return m.종류 !== '메모 삭제 요청'; }); h = '<select data-f="대상"><option value="">지울 메모 고르기</option>' + mine.map(function (m) { return '<option value="' + esc(m.메모ID) + '">' + esc((m.공정 ? m.공정 + ' · ' : '') + m.내용.slice(0, 40)) + '</option>'; }).join('') + '</select><textarea data-f="내용" placeholder="지우려는 이유 (선택)"></textarea>'; }
      else {
        h = '<select data-f="공정"><option value="">공정 (선택)</option>' + PROC.map(function (p) { return '<option>' + p + '</option>'; }).join('') + '</select>';
        if (k === '모델 적용 요청') h += '<div class="jjm-r"><input data-f="위치" placeholder="위치 (예: 안방 욕실)"><input data-f="모델" placeholder="모델명 (예: 대림 CC-711)"></div><textarea data-f="내용" placeholder="더 적을 말 (선택)"></textarea>';
        else h += '<textarea data-f="내용" placeholder="' + (k === '공정 세부 체크' ? '예) 주방 상부장 높이 천장까지, 걸레받이는 기존 유지' : '예) 거실 조명은 레일등으로 바꿔 주세요') + '"></textarea>';
      }
      F.innerHTML = h;
    }
    function render() {
      var sig = JSON.stringify(S.list); if (sig === S.sig) return; S.sig = sig;
      var byId = {}; S.list.forEach(function (m) { byId[m.메모ID] = m; });
      L.innerHTML = S.list.length ? S.list.map(function (m) {
        var body = m.종류 === '메모 삭제 요청' ? '이 메모를 지워 달라는 요청: ' + (byId[m.대상] ? '「' + byId[m.대상].내용.slice(0, 60) + '」' : '이미 지운 메모') + (m.내용 ? '\n' + m.내용 : '') : m.내용;
        var stx = m.상태 === '반영' ? '반영됨' : m.상태 === '확인' ? '확인함' : '확인 전';
        return '<div class="jjm-i' + (m.쓴이 === '코디' ? ' c' : '') + '"><div class="jjm-h"><span class="jjm-w">' + esc(m.쓴이 === '코디' ? '집지니 코디' : '고객님') + '</span>' + (m.종류 !== '메모' ? '<span class="jjm-t">' + esc(m.종류) + '</span>' : '') + (m.공정 ? '<span class="jjm-t">' + esc(m.공정) + '</span>' : '') + '<span>' + esc(m.시각) + '</span>' + (m.쓴이 === '고객' ? '<span class="jjm-s' + (m.상태 === '요청' ? '' : ' ok') + '">' + stx + '</span>' : '') + '</div>' +
          '<div class="jjm-b">' + esc(body) + '</div>' +
          (staffOk ? '<div class="jjm-x">' + (m.쓴이 === '고객' && m.상태 === '요청' ? '<button type="button" data-set="확인" data-id="' + esc(m.메모ID) + '">확인</button>' : '') + (m.쓴이 === '고객' && m.상태 !== '반영' ? '<button type="button" data-set="반영" data-id="' + esc(m.메모ID) + '">' + (m.종류 === '메모 삭제 요청' ? '지우고 반영' : '반영함') + '</button>' : '') + '<button type="button" data-set="지움" data-id="' + esc(m.메모ID) + '">지우기</button></div>' : '') + '</div>';
      }).join('') : '<div class="jjm-e">' + (o.staff ? '아직 메모가 없습니다.' : '상담하면서 궁금한 점, 바꾸고 싶은 공정, 원하는 모델을 남겨 주세요. 코디가 바로 봅니다.') + '</div>';
      L.scrollTop = L.scrollHeight; if (S.kind === '메모 삭제 요청') form();
    }
    function rpc(fn, args) { return tok().then(function (t) { return fetch(o.exec + '?type=rpc', { method: 'POST', redirect: 'follow', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify({ fn: fn, args: [args], tok: t, ck: '' }) }); }).then(function (r) { return r.json(); }).then(function (j) { if (!j || !j.ok) throw new Error((j && (j.e || j.err)) || '서버 응답 없음'); return j.v; }); }
    function pull() {
      if (document.hidden || !el.isConnected) return;
      fetch(o.exec + '?type=portal_memo&k=' + encodeURIComponent(o.k), { redirect: 'follow', cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (j) { if (j && j.ok) { S.list = j.목록 || []; render(); } else if (!S.list.length) L.innerHTML = '<div class="jjm-e">' + esc((j && j.err) || '메모를 불러오지 못했습니다') + '</div>'; }).catch(function () {});
    }
    el.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('button') : null; if (!b) return;
      if (b.hasAttribute('data-k')) { S.kind = b.getAttribute('data-k'); el.querySelectorAll('.jjm-k button').forEach(function (x) { x.classList.toggle('on', x === b); }); form(); return; }
      if (b.hasAttribute('data-set')) { b.disabled = true; rpc('api_memoSet', { k: o.k, 메모ID: b.getAttribute('data-id'), 상태: b.getAttribute('data-set') }).then(function (v) { S.list = v.목록 || []; render(); }, function (er) { b.disabled = false; msg(er.message); }); return; }
      if (b.classList.contains('jjm-go')) {
        if (S.busy) return; var g = function (n) { var x = F.querySelector('[data-f="' + n + '"]'); return x ? x.value.trim() : ''; };
        var body = { k: o.k, 종류: S.kind, 공정: g('공정'), 대상: g('대상'), 내용: g('내용') };
        if (S.kind === '모델 적용 요청') { if (!g('모델')) { msg('모델명을 적어 주세요.'); return; } body.내용 = (g('위치') ? g('위치') + ' — ' : '') + g('모델') + ' 적용' + (g('내용') ? '\n' + g('내용') : ''); }
        if (S.kind === '메모 삭제 요청' && !body.대상) { msg('지울 메모를 골라 주세요.'); return; }
        if (S.kind !== '메모 삭제 요청' && !body.내용) { msg('내용을 적어 주세요.'); return; }
        S.busy = true; b.disabled = true; msg('남기는 중');
        var done = function (v) { S.busy = false; b.disabled = false; S.list = v.목록 || S.list; S.sig = ''; render(); form(); msg(o.staff ? '남겼습니다' : '남겼습니다. 코디가 확인하면 여기 표시됩니다.'); };
        var fail = function (er) { S.busy = false; b.disabled = false; msg(er.message || String(er)); };
        if (o.staff) rpc('api_memoPost', body).then(done, fail);
        else fetch(o.exec + '?type=portal_memo_post', { method: 'POST', redirect: 'follow', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify(body) }).then(function (r) { return r.json(); }).then(function (j) { if (j && j.ok) done(j); else fail(new Error((j && j.err) || '남기지 못했습니다. 코디에게 연락해 주세요.')); }, function () { fail(new Error('남기지 못했습니다. 잠시 뒤 다시 눌러 주세요.')); });
      }
    });
    form(); pull(); clearInterval(window.__jjmT); window.__jjmT = setInterval(pull, 12000);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) pull(); });
    return { pull: pull };
  }
  window.JJMemo = { mount: mount };
})();
