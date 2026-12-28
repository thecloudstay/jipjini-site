// 2026-12-15 집지니 크리스마스 쿠폰 — 고객 페이지 맨 위 쿠폰 두 장(코디 운영비 10% · 현장관리비 10%)과 견적서 합계 아래 「쿠폰 적용」 줄.
//   받기를 누르면 받음 표시 + 견적 합계가 전→후로 줄어드는 숫자 움직임. 12월 31일 계약분까지, 2027-01-01 0시 소멸.
//   서버: 슈퍼베이스 함수 jj-coupon(토큰 k) — 열람·받기·적용 요청을 단계 기록(현황판). 미리보기(pv·직원 기기)는 기록하지 않음.
(function () {
  if (window.JJCoupon) return;
  var FN = 'https://pnqyysuyrovgnmrchrrg.supabase.co/functions/v1/jj-coupon';
  var qs = new URLSearchParams(location.search);
  var k = (qs.get('k') || qs.get('pk') || '').trim();
  if (!/^[A-Za-z0-9_-]{12,64}$/.test(k)) { try { k = localStorage.getItem('jj_pk') || ''; } catch (_e) { k = ''; } }
  var STAFF = (function () { try { return !!localStorage.getItem('jj_staff'); } catch (_e) { return false; } })();
  var PV = /[?&]pv=1/.test(location.search) || STAFF;
  var D = null, shownTotal = 0, busy = false;

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function won(n) { return Math.round(Number(n) || 0).toLocaleString('ko-KR'); }
  function call(op, extra) {
    var b = { k: k, op: op, pv: PV ? 1 : 0 }; for (var x in (extra || {})) b[x] = extra[x];
    if (PV) b.pvk = qs.get('pvk') || '';   // 2026-12-28 직원 미리보기 확인(콘솔 로그인 또는 열쇠) — ask.js JJStaffHead
    return (PV && window.JJStaffHead ? window.JJStaffHead() : Promise.resolve({})).then(function (H) { return fetch(FN, { method: 'POST', headers: Object.assign({ 'Content-Type': 'application/json' }, H), body: JSON.stringify(b) }); }).then(function (r) { return r.json(); }).then(function (j) { if (!j || !j.ok) throw new Error((j && j.err) || '연결이 원활하지 않습니다.'); return j; });
  }
  var CSS = '#cpSlot:not(:empty)+section.top{margin-top:14px}' +
    '.cpx{font-family:"IBM Plex Sans KR",Pretendard,sans-serif;color:#1C1F1B;background:#fff;border:1px solid #DCDFD8;border-radius:4px;margin-top:18px;padding:0 0 18px;overflow:hidden;box-shadow:0 1px 0 rgba(28,31,27,.04)}' +
    '.cpx .rib{height:4px;background:linear-gradient(#1F5E2E 0 2px,#fff 2px 3px,#9E2A2B 3px 4px)}' +
    '.cpx .hd{padding:18px 16px 4px}.cpx .hd small{display:block;font-size:12.5px;color:#5F645B;letter-spacing:.2px}.cpx .hd h2{font-size:19px;line-height:1.45;font-weight:700;color:#1C1F1B;margin:4px 0 0}' +
    '.cpx .dl{display:flex;gap:14px;padding:8px 16px 2px;font-size:13px;color:#5F645B}.cpx .dl b{color:#9E2A2B;font-weight:700}' +
    '.cpx .tk{--bg:#1F5E2E;--sx:92px;display:grid;grid-template-columns:1fr var(--sx);margin:14px 16px 0;border-radius:10px;position:relative;color:#fff;background:var(--bg);filter:drop-shadow(0 2px 3px rgba(31,94,46,.22));-webkit-mask:radial-gradient(circle 9px at 0 50%,#0000 96%,#000),radial-gradient(circle 9px at 100% 50%,#0000 96%,#000),radial-gradient(circle 8px at calc(100% - var(--sx)) 0,#0000 96%,#000),radial-gradient(circle 8px at calc(100% - var(--sx)) 100%,#0000 96%,#000);-webkit-mask-composite:source-in;mask:radial-gradient(circle 9px at 0 50%,#0000 96%,#000),radial-gradient(circle 9px at 100% 50%,#0000 96%,#000),radial-gradient(circle 8px at calc(100% - var(--sx)) 0,#0000 96%,#000),radial-gradient(circle 8px at calc(100% - var(--sx)) 100%,#0000 96%,#000);mask-composite:intersect;overflow:hidden;transition:transform .25s}' +
    '.cpx .tk.k2{--bg:#9E2A2B}.cpx .tk.k2{filter:drop-shadow(0 2px 3px rgba(158,42,43,.22))}' +
    '.cpx .tk:after{content:"";position:absolute;inset:0;background:linear-gradient(105deg,transparent 35%,rgba(255,255,255,.22) 50%,transparent 65%);transform:translateX(-120%);pointer-events:none}' +
    '.cpx .tk.pop{animation:cpPop .5s cubic-bezier(.2,1.4,.4,1)}.cpx .tk.pop:after{animation:cpShine .9s .15s ease-out}' +
    '@keyframes cpPop{0%{transform:scale(.96)}60%{transform:scale(1.025)}100%{transform:scale(1)}}@keyframes cpShine{to{transform:translateX(120%)}}' +
    '.cpx .tk .l{padding:15px 14px 15px 20px}.cpx .tk .cptg{display:inline-block;color:#fff!important;font-size:11.5px;font-weight:600;letter-spacing:.2px;padding:2px 8px;border-radius:10px;background:rgba(255,255,255,.18)}' +
    '.cpx .tk .nm{font-size:13.5px;margin-top:8px;opacity:.92}.cpx .tk .am{font-size:29px;font-weight:700;line-height:1.3;margin-top:1px;letter-spacing:-.6px}.cpx .tk .am span{font-size:15px;font-weight:500;margin-left:2px}.cpx .tk .bs{font-size:12px;margin-top:4px;opacity:.78;line-height:1.5}' +
    '.cpx .tk .r{border-left:2px dashed rgba(255,255,255,.55);display:flex;align-items:center;justify-content:center;padding:0 8px}' +
    '.cpx .tk button{appearance:none;border:0;background:#fff;color:var(--bg);font:inherit;font-weight:700;font-size:15px;padding:11px 0;width:100%;border-radius:20px;cursor:pointer;box-shadow:0 1px 0 rgba(0,0,0,.12)}.cpx .tk button:active{transform:scale(.96)}' +
    '.cpx .tk .ok{display:flex;flex-direction:column;align-items:center;gap:3px;color:#fff;font-size:13px;font-weight:700}.cpx .tk .ok svg{width:28px;height:28px;stroke:#fff}' +
    '.cpx .tk.dead{--bg:#9AA096;filter:none}.cpx .tk.dead .r{font-size:12.5px;text-align:center;line-height:1.4}' +
    '.cpx .all{display:block;margin:14px 16px 0;width:calc(100% - 32px);appearance:none;border:0;background:#1F5E2E;color:#fff;font:inherit;font-size:16px;font-weight:700;padding:15px;border-radius:4px;cursor:pointer}' +
    '.cpx .all[disabled]{background:#DCDFD8;color:#5F645B;cursor:default}' +
        // 2026-12-15 대표 「UX 깨진다」: 고객 페이지 자체 .sum(3칸 격자·칸마다 왼쪽 선) 규칙과 이름이 겹쳐 합계 줄이 찌그러졌다 → 쿠폰 전용 이름(cps)으로 분리
    '.cpx .cps{margin:18px 16px 0;display:grid;grid-template-columns:1fr 1fr 1.25fr;align-items:stretch;border:1px solid #DCDFD8;border-radius:4px;overflow:hidden}' +
    '.cpx .cps>div{padding:14px 16px 13px;display:flex;flex-direction:column;justify-content:space-between;gap:6px;min-width:0}.cpx .cps>div+div{border-left:1px solid #DCDFD8}' +
    '.cpx .cps small{font-size:12.5px;color:#5F645B;letter-spacing:.2px}.cpx .cps b{font-size:18px;font-weight:600;color:#1C1F1B;letter-spacing:-.3px;white-space:nowrap}.cpx .cps .op{color:#8E9389;font-weight:400;margin-right:2px}' +
    '.cpx .cps .off b{color:#9E2A2B}.cpx .cps .fin{background:#F3F6F1}.cpx .cps .fin small{color:#1F5E2E;font-weight:700}.cpx .cps .fin b{font-size:26px;font-weight:700;color:#1F5E2E;letter-spacing:-.5px}.cpx .cps .fin b i{font-style:normal;font-size:15px;font-weight:600;margin-left:2px}' +
    '.cpx .cps .was{display:block;font-size:12.5px;color:#8E9389;text-decoration:line-through;font-weight:400;letter-spacing:0}' +
    '.cpx .note{margin:12px 16px 0;font-size:12.5px;line-height:1.75;color:#5F645B}' +
    '@media(max-width:560px){.cpx .cps{grid-template-columns:1fr}.cpx .cps>div{flex-direction:row;align-items:baseline;padding:11px 14px}.cpx .cps>div+div{border-left:0;border-top:1px solid #DCDFD8}.cpx .cps .fin{flex-wrap:wrap}.cpx .cps .fin b{font-size:23px}.cpx .cps .was{display:inline;margin-right:6px}}' +
    '.cpx .nt{margin:12px 16px 0;font-size:12.5px;line-height:1.7;color:#5F645B}.cpx .go{display:block;margin:12px 16px 0;text-align:center;border:1px solid #1C1F1B;color:#1C1F1B;background:#fff;font:inherit;font-weight:700;font-size:15px;padding:13px;border-radius:4px;width:calc(100% - 32px);cursor:pointer}' +
    '.cpx .msg{margin:8px 16px 0;font-size:13px;color:#1F5E2E;min-height:1em}' +
    '.cpq{margin-top:10px;border-top:1px solid #DCDFD8;padding-top:10px;font-family:"IBM Plex Sans KR",Pretendard,sans-serif}.cpq .kv{display:flex;justify-content:space-between;padding:4px 0;font-size:14px}.cpq .kv.off b{color:#9E2A2B}.cpq .kv.fin b{color:#1F5E2E;font-size:20px}.cpq a{color:#1F5E2E;font-weight:700}';
  function css() { if (document.getElementById('cpxcss')) return; var s = document.createElement('style'); s.id = 'cpxcss'; s.textContent = CSS; document.head.appendChild(s); }
  var CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.5"/><path d="m7.5 12.3 3 3 6-6.3"/></svg>';

  function countTo(el, from, to) {
    if (!el) return; var t0 = 0, dur = 900;
    if (from === to || window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) { el.textContent = won(to); return; }
    function step(t) { if (!t0) t0 = t; var p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3); el.textContent = won(from + (to - from) * e); if (p < 1) requestAnimationFrame(step); }
    requestAnimationFrame(step);
  }
  function leftText(v) { return v.소멸 ? '기간 끝남' : v.남은날 > 0 ? 'D-' + v.남은날 : '오늘 마감'; }
  function mmdd(s) { var p = String(s || '').split('-'); return p.length === 3 ? (+p[1]) + '월 ' + (+p[2]) + '일' : s; }

  function html(v) {
    var m = v.견적 || {}, got = v.받은할인 || 0, can = v.쿠폰.filter(function (c) { return !c.받음 && c.상태 !== '만료'; }), canSum = can.reduce(function (a, c) { return a + c.금액; }, 0);
    var h = ['<div class="rib"></div><div class="hd"><small>집지니 크리스마스 쿠폰</small><h2>' + (v.소멸 ? '쿠폰 기간이 끝났어요' : got ? '쿠폰을 받았어요. 견적에서 ' + won(got) + '원이 빠져요' : !m.합계전 && v.쿠폰.some(function (c) { return c.받음; }) ? '쿠폰을 받았어요. 견적이 나오면 10%씩 빠져요' : '쿠폰 ' + v.쿠폰.length + '장이 도착했어요') + '</h2></div>'];
    h.push('<div class="dl"><span>' + mmdd(v.마감일) + ' 계약분까지</span><span>' + (v.소멸 ? '이후 소멸됨' : '남은 날 <b>' + leftText(v) + '</b>') + '</span></div>');
    v.쿠폰.forEach(function (c) {
      var dead = c.상태 === '만료';
      h.push('<div class="tk' + (c.종류 === '코디비' ? '' : ' k2') + (c.받음 && !dead ? ' on' : '') + (dead ? ' dead' : '') + '" data-kind="' + esc(c.종류) + '"><div class="l"><span class="cptg">크리스마스 쿠폰</span><div class="nm">' + esc(c.이름) + ' 할인</div>' + (c.금액 ? '<div class="am">−' + won(c.금액) + '<span>원</span></div><div class="bs">이 견적의 ' + (c.종류 === '코디비' ? '코디 운영비' : '현장관리비') + ' ' + won(c.기준) + '원 기준</div>' : '<div class="am">' + (v.비율 || 10) + '<span>%</span></div><div class="bs">' + (m.합계전 ? '이 견적에는 ' + (c.종류 === '코디비' ? '코디 운영비' : '현장관리비') + '가 없습니다' : '금액은 견적이 나오면 정해집니다') + '</div>') + '</div>' +
        '<div class="r">' + (dead ? '기간<br>끝남' : c.받음 ? '<div class="ok">' + CHECK + '받았어요</div>' : (PV ? '<span style="font-size:12.5px">받기 전</span>' : '<button type="button" data-cp="' + esc(c.종류) + '">받기</button>')) + '</div></div>');
    });
    if (!v.소멸 && can.length > 1 && !PV) h.push('<button type="button" class="all" data-cp="*">두 장 한 번에 받기 · −' + won(canSum) + '원</button>');
    if (m.합계전) {
      h.push('<div class="cps"><div><small>쿠폰 전 합계</small><b>' + won(m.합계전) + '원</b></div>' +
        '<div class="off"><small>받은 쿠폰</small><b>' + (got ? '<span class="op">−</span>' + won(got) + '원' : '0원') + '</b></div>' +
        '<div class="fin"><small>쿠폰 적용 뒤</small><b><span class="was"' + (got ? '' : ' style="display:none"') + '>' + won(m.합계전) + '원</span><span id="cpFin">' + won(shownTotal || m.합계전) + '</span><i>원</i></b></div></div>');
      h.push('<p class="nt">부가세 10% 별도 · 쿠폰은 집지니가 받는 코디 운영비·현장관리비에서만 빠지고, 자재비·인건비는 그대로입니다. ' + mmdd(v.마감일) + '까지 계약하시면 적용되고, 이후에는 소멸합니다.</p>');
    }
    if (got && !v.소멸) h.push(v.요청됨 ? '<p class="msg">할인을 넣은 견적서를 보내 드릴게요. 코디에게 전달했습니다.</p>' : (PV ? '' : '<button type="button" class="go" data-apply="1">할인 넣은 견적서로 받기</button><p class="msg" id="cpMsg"></p>'));
    return h.join('');
  }
  function draw(el, v, animate) {
    var prev = shownTotal || (v.견적 && v.견적.합계전) || 0;
    el.innerHTML = html(v);
    var to = v.합계후 || (v.견적 && v.견적.합계전) || 0;
    if (animate && prev !== to) countTo(document.getElementById('cpFin'), prev, to); else { var f = document.getElementById('cpFin'); if (f) f.textContent = won(to); }
    shownTotal = to;
    if (animate) Array.prototype.forEach.call(el.querySelectorAll('.tk.on'), function (x) { x.classList.add('pop'); });
  }
  function bind(el) {
    el.addEventListener('click', function (e) {
      var b = e.target.closest('[data-cp],[data-apply]'); if (!b || busy || PV) return;
      busy = true; b.disabled = true;
      if (b.hasAttribute('data-apply')) {
        call('apply').then(function (j) { D = j; draw(el, j, false); }).catch(function (er) { var m = document.getElementById('cpMsg'); if (m) m.textContent = er.message; b.disabled = false; }).then(function () { busy = false; });
        return;
      }
      var kind = b.getAttribute('data-cp');
      call('claim', { kinds: kind === '*' ? [] : [kind] }).then(function (j) { D = j; draw(el, j, true); }).catch(function (er) { alert(er.message); b.disabled = false; }).then(function () { busy = false; });
    });
  }

  window.JJCoupon = {
    // 고객 페이지: #cpSlot 에 쿠폰 칸. 쿠폰이 없는 고객은 아무것도 안 보임
    mountProgress: function (slot) {
      if (!slot || !/^[A-Za-z0-9_-]{12,64}$/.test(k)) return;
      css();
      var el = document.getElementById('cpx');
      if (el) { if (el.parentNode !== slot) slot.appendChild(el); return; }
      el = document.createElement('section'); el.className = 'cpx'; el.id = 'cpx'; el.style.display = 'none'; slot.appendChild(el); bind(el);
      var src = qs.get('src') === 'mail' ? '이메일 링크' : qs.get('src') === 'sms' ? '문자 링크' : '고객 페이지';   // 열람 경로(현황판)
      call('get', { where: src }).then(function (j) { if (!j.있음) { el.remove(); return; } D = j; el.style.display = ''; shownTotal = 0; draw(el, j, false); if (location.hash === '#cp') setTimeout(function () { el.scrollIntoView({ behavior: 'smooth', block: 'start' }); }, 300); }).catch(function () { el.remove(); });
    },
    // 견적서: 합계 아래 「쿠폰 적용 −○○원 · 최종 합계」(받은 쿠폰이 있을 때), 아직 안 받았으면 받으러 가는 한 줄
    markQuote: function (root, quoteId) {
      if (!root || !/^[A-Za-z0-9_-]{12,64}$/.test(k)) return;
      css();
      call('get', { q: quoteId || '', where: '견적서' }).then(function (v) {
        if (!v.있음 || !v.견적 || (quoteId && v.견적.견적ID !== quoteId)) return; var m = v.견적, box = document.createElement('div'); box.className = 'cpq';
        var applied = v.쿠폰.some(function (c) { return c.상태 === '적용' || c.상태 === '사용'; });
        if (v.소멸) box.innerHTML = '<div class="kv"><span>크리스마스 쿠폰</span><b>' + mmdd(v.마감일) + '까지 · 기간 끝남</b></div>';
        else if (applied) box.innerHTML = '<div class="kv"><span>쿠폰 전 합계</span><b>' + won(m.합계전) + '원</b></div><div class="kv off"><span>크리스마스 쿠폰 (위 합계에 이미 뺌)</span><b>−' + won(v.받은할인) + '원</b></div>';
        else if (v.받은할인) box.innerHTML = '<div class="kv"><span>견적 합계 (쿠폰 전)</span><b>' + won(m.합계전) + '원</b></div><div class="kv off"><span>크리스마스 쿠폰 적용</span><b>−' + won(v.받은할인) + '원</b></div><div class="kv fin"><span>쿠폰 적용 뒤 합계 (부가세 별도)</span><b>' + won(v.합계후) + '원</b></div><div class="kv"><span>' + mmdd(v.마감일) + ' 계약분까지 · ' + leftText(v) + '</span><b></b></div>';
        else box.innerHTML = '<div class="kv off"><span>받을 수 있는 크리스마스 쿠폰 ' + v.쿠폰.length + '장</span><b>−' + won(v.받을수있는할인) + '원</b></div><div class="kv"><span>' + mmdd(v.마감일) + ' 계약분까지 · ' + leftText(v) + '</span><a href="/progress/?k=' + encodeURIComponent(k) + '">쿠폰 받기</a></div>';
        root.appendChild(box);
      }).catch(function () {});
    }
  };
  window.jjCouponMount = function () { window.JJCoupon.mountProgress(document.getElementById('cpSlot')); };
  if (document.getElementById('cpSlot')) window.jjCouponMount();
})();
