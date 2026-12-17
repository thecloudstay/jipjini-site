// 2026-12-14 공정별 문의 — 대표 「이런게 차라리 낫지, UX 재검토」: 첫 판 뼈대(요약 3칸 · 공정별 접기 · 남긴 것 카드와 코디 답 · 큰 단추)로 돌아가고,
//   공정을 펼치면 그 공정의 견적 항목이 짧은 줄로 보인다. 항목 옆 체크로 고른 뒤(여러 개 가능) 단추를 누르면 그 항목들에 붙어 저장된다.
//   아무것도 안 고르면 그 공정 전체에 대한 것. 금액·수량은 고객이 못 바꾸고 「변경 요청」으로만. 화면 말은 부드럽게(「문의」).
//   직원(콘솔 로그인한 기기에서 연 미리보기): 고객 글 대신 공정·항목마다 「코디 답」을 바로 남기고 확인·처리 — 옛 「상담 메모」 기능을 합침.
//   견적서(quote.html)는 줄 옆 작은 표시만 두고, 누르면 고객 페이지 그 공정이 그 항목을 고른 채 열린다(JJAsk.markQuote).
//   서버: 슈퍼베이스 함수 jj-portal(고객, 토큰 k) · jj-api(직원, 콘솔 로그인). 파일은 비공개 창고 portal-files(20MB, jpg·png·heic·webp·pdf).
(function () {
  if (window.JJAsk) return;
  var BASE = 'https://pnqyysuyrovgnmrchrrg.supabase.co', FN = BASE + '/functions/v1/jj-portal';
  var qs = new URLSearchParams(location.search);
  var k = (qs.get('k') || qs.get('pk') || '').trim();
  if (!/^[A-Za-z0-9_-]{12,64}$/.test(k)) { try { k = localStorage.getItem('jj_pk') || ''; } catch (_e) { k = ''; } }
  var DEMO = qs.get('demo') === '1';
  var STAFF = (function () { try { return !!localStorage.getItem('jj_staff'); } catch (_e) { return false; } })();
  var RO = /[?&]pv=1/.test(location.search) || STAFF || DEMO;   // 고객 글 저장 막음
  var MAX = 20 * 1024 * 1024, EXT = /\.(jpe?g|png|heic|heif|webp|pdf)$/i;
  var ST = { '새것': '코디 확인 전', '읽음': '코디가 봤어요', '처리': '답변 완료', '승인': '반영하기로 함', '반려': '이번엔 반영 안 함' };
  var KN = { inquiry: '문의', model: '원하는 제품', change: '변경 요청', file: '사진', memo: '문의' };
  var QUICK = ['이대로 좋아요', '더 저렴한 것도 있나요?', '지금 것을 그대로 쓸게요', '샘플실에서 보고 정할게요', '이 항목은 빼고 싶어요'];   // 자주 남기는 말 — 누르면 칸에 들어감(고객이 적을 글을 줄임)
  var D = null, Q = '', S = {}, busy = false, views = [], timer = 0, jumped = false;
  if (/^[A-Za-z0-9_-]{12,64}$/.test(k) && qs.get('k')) { try { localStorage.setItem('jj_pk', k); } catch (_s) {} }
  // 견적서에서 「이 항목 문의」로 넘어오면: ?t=공종&ln=줄
  var GO_T = qs.get('t') || '', GO_LN = Number(qs.get('ln') || 0);

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function won(n) { return (Number(n) || 0).toLocaleString('ko-KR') + '원'; }
  function num(n) { return (Math.round((Number(n) || 0) * 100) / 100).toLocaleString('ko-KR'); }
  function when(t) { var d = new Date(t); if (isNaN(d)) return ''; return (d.getMonth() + 1) + '/' + d.getDate() + ' ' + String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); }
  function st(t) { return S[t] || (S[t] = { open: false, sel: {}, form: '', v: {} }); }
  var I = {
    model: '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/></svg>',
    cam: '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>',
    file: '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21.4 11.1 12.2 20.3a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/></svg>',
    ask: '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9 9 0 0 1-3.9-.9L3 20.5l1.4-4.2A8 8 0 0 1 3 11.5 8.4 8.4 0 0 1 12 3a8.4 8.4 0 0 1 9 8.5z"/></svg>'
  };
  var STYLE = '.ak{font-family:var(--jjf,"IBM Plex Sans KR",sans-serif);color:#1C1F1B}' +
    '.ak .ak-lead{font-size:15px;color:#5F645B;line-height:1.75;margin:0 0 14px}' +
    '.ak .ak-sum{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid #1C1F1B;border-bottom:1px solid #DCDFD8;margin:0 0 18px}.ak .ak-sum div{padding:10px 4px;text-align:center}.ak .ak-sum div+div{border-left:1px solid #DCDFD8}.ak .ak-sum b{display:block;font-size:22px;line-height:1.3}.ak .ak-sum small{font-size:12.5px;color:#5F645B}' +
    '.ak details.ak-t{border-top:1px solid #DCDFD8}.ak details.ak-t:last-of-type{border-bottom:1px solid #DCDFD8}.ak details.ak-t>summary{list-style:none;display:flex;align-items:baseline;gap:10px;padding:15px 2px;cursor:pointer}.ak details.ak-t>summary::-webkit-details-marker{display:none}' +
    '.ak .ak-tn{font-size:16.5px;font-weight:700;flex:1}.ak .ak-tc{font-size:13px;color:#5F645B}.ak .ak-tc.on{color:#1F5E2E;font-weight:700}.ak .ak-ar{font-size:13px;color:#5F645B}' +
    '.ak .ak-b{padding:0 2px 18px}' +
    '.ak .ak-i{padding:12px 0;border-bottom:1px dashed #DCDFD8;font-size:15px;line-height:1.7}.ak .ak-i:first-child{padding-top:2px}.ak .ak-k{font-size:12.5px;color:#5F645B;display:flex;gap:8px;flex-wrap:wrap;margin-bottom:2px}.ak .ak-k .s{color:#1F5E2E}.ak .ak-sub{font-size:13.5px;color:#5F645B}' +
    '.ak .ak-on{display:inline-block;font-size:12.5px;color:#1C1F1B;border:1px solid #DCDFD8;border-radius:4px;padding:0 6px;margin:0 4px 2px 0;line-height:1.7}' +
    '.ak .ak-re{margin:8px 0 0;padding:8px 12px;border-left:3px solid #1F5E2E;background:#F3F6F1;font-size:14.5px;line-height:1.7}' +
    '.ak .ak-th{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}.ak .ak-th a{display:block}.ak .ak-th img{display:block;width:84px;height:84px;object-fit:cover;border:1px solid #DCDFD8;border-radius:4px}.ak .ak-th .pdf{display:flex;align-items:center;justify-content:center;width:84px;height:84px;border:1px solid #DCDFD8;border-radius:4px;font-size:13px;color:#1F5E2E;text-decoration:none}' +
    '.ak .ak-ed{background:none;border:0;padding:0;font:inherit;font-size:13px;color:#5F645B;text-decoration:underline;cursor:pointer;margin-right:12px;min-height:32px}' +
    '.ak .ak-lh{display:flex;justify-content:space-between;align-items:baseline;margin:16px 0 4px;font-size:13.5px;color:#5F645B}.ak .ak-lh button{background:none;border:0;font:inherit;font-size:13px;color:#1F5E2E;text-decoration:underline;cursor:pointer;padding:6px 0}' +
    '.ak .ak-ln{display:grid;grid-template-columns:28px 1fr auto;gap:0 10px;align-items:start;width:100%;text-align:left;background:none;border:0;border-top:1px solid #EDEFEA;padding:10px 2px;font:inherit;color:inherit;cursor:pointer}.ak .ak-ln:disabled{cursor:default}' +
    '.ak .ak-cb{width:22px;height:22px;border:1.5px solid #9AA095;border-radius:4px;margin-top:2px;display:flex;align-items:center;justify-content:center;color:#fff}.ak .ak-ln.on .ak-cb{background:#1F5E2E;border-color:#1F5E2E}.ak .ak-ln.on{background:#F3F6F1}' +
    '.ak .ak-ln b{display:block;font-size:14.5px;font-weight:600;line-height:1.5}.ak .ak-ln small{display:block;font-size:12.5px;color:#5F645B;line-height:1.5}.ak .ak-ln .r{font-size:13.5px;white-space:nowrap;text-align:right}.ak .ak-ln .m{font-size:12px;color:#1F5E2E;font-weight:700}' +
    '.ak .ak-hint{font-size:13.5px;margin:12px 0 8px;color:#1C1F1B}.ak .ak-hint b{color:#1F5E2E}' +
    '.ak .ak-acts{display:grid;grid-template-columns:1fr 1fr;gap:8px}.ak .ak-vh{position:absolute;width:1px;height:1px;opacity:0;overflow:hidden;pointer-events:none}.ak .ak-acts .ak-ab{position:relative;box-sizing:border-box;height:50px;border:1px solid #DCDFD8;background:#fff;border-radius:4px;font:inherit;font-size:15px;font-weight:600;color:#1C1F1B;display:flex;align-items:center;justify-content:center;gap:7px;cursor:pointer}.ak .ak-acts .ak-ab svg{width:19px;height:19px;stroke:#1F5E2E}.ak .ak-acts button.on{border-color:#1F5E2E;color:#1F5E2E;background:#F3F6F1}' +
    '.ak .ak-chg{display:block;margin:12px 0 0;background:none;border:0;padding:6px 0;font:inherit;font-size:14px;color:#1F5E2E;text-decoration:underline;text-underline-offset:3px;cursor:pointer}' +
    '.ak .ak-f{margin:12px 0 0;padding:14px;border:1px solid #1F5E2E;border-radius:4px;background:#fff}.ak .ak-f label{display:block;font-size:13px;color:#5F645B;margin:0 0 4px}' +
    '.ak .ak-f input:not([type=file]),.ak .ak-f select,.ak .ak-f textarea{display:block;width:100%;min-width:0;height:48px;border:1px solid #DCDFD8;border-radius:4px;padding:0 12px;font:inherit;font-size:16px;background:#fff;color:#1C1F1B;margin-bottom:10px;box-sizing:border-box}.ak .ak-f textarea{height:88px;padding:10px 12px;line-height:1.6;resize:vertical}' +
    '.ak .ak-q{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}.ak .ak-q button{min-height:38px;padding:0 12px;border:1px solid #DCDFD8;border-radius:4px;background:#fff;font:inherit;font-size:14px;color:#1C1F1B;cursor:pointer}' +
    '.ak .ak-fb{display:grid;grid-template-columns:1fr 2fr;gap:8px}.ak .ak-fb label{position:relative;margin:0;display:flex;align-items:center;justify-content:center;box-sizing:border-box}.ak .ak-fb button,.ak .ak-fb label{height:50px;border-radius:4px;font:inherit;font-size:15px;font-weight:700;cursor:pointer;border:1px solid #DCDFD8;background:#fff;color:#1C1F1B}.ak .ak-fb .pri{background:#1F5E2E;border-color:#1F5E2E;color:#fff}.ak .ak-fb button:disabled{opacity:.5}' +
    '.ak .ak-note{font-size:13px;color:#5F645B;line-height:1.65;margin:4px 0 10px}.ak .ak-msg{font-size:14.5px;margin-top:8px;color:#1F5E2E;min-height:1px}.ak .ak-msg.err{color:#B3261E}.ak .ak-up div{font-size:13.5px;padding:3px 0}' +
    '.ak .ak-mode{display:flex;align-items:center;gap:6px;border:1px solid #1C1F1B;border-radius:4px;padding:6px 8px;margin:0 0 10px;font-size:13.5px}.ak .ak-mode span{flex:1;font-weight:700}.ak .ak-mode button{min-height:36px;padding:0 10px;border:1px solid #DCDFD8;border-radius:4px;background:#fff;font:inherit;font-size:13.5px;cursor:pointer;color:#1C1F1B}.ak .ak-mode button.on{background:#1C1F1B;border-color:#1C1F1B;color:#fff}' +
    '.ak .ak-sf{border-color:#1C1F1B;margin-top:14px}' +
    '#akBar{position:fixed;left:0;right:0;bottom:0;z-index:40;background:#fff;border-top:1px solid #1C1F1B;padding:8px 12px calc(8px + env(safe-area-inset-bottom));box-sizing:border-box}#akBar .ak-bt{display:flex;justify-content:space-between;align-items:center;font-size:13.5px;margin-bottom:6px}#akBar .ak-bt button{background:none;border:0;font:inherit;font-size:13px;color:#5F645B;text-decoration:underline;padding:4px 0;cursor:pointer}#akBar .ak-bb{display:flex;gap:6px}#akBar .ak-bb label{position:relative;margin:0;display:flex;align-items:center;justify-content:center;box-sizing:border-box}#akBar .ak-bb button,#akBar .ak-bb label{flex:1;min-width:0;height:46px;border:1px solid #DCDFD8;border-radius:4px;background:#fff;font:inherit;font-size:14px;font-weight:600;color:#1C1F1B;cursor:pointer;padding:0 2px;white-space:nowrap}#akBar .ak-bb .pri{background:#1F5E2E;border-color:#1F5E2E;color:#fff}#akBar .ak-bb button:disabled{opacity:.45}' +
    '.ak .ak-ro{font-size:13.5px;background:#F7F7F5;padding:9px 12px;border-radius:4px;margin-bottom:12px;line-height:1.6}' +
    '.ak details.ak-x{margin-top:20px}.ak details.ak-x>summary{font-size:15px;font-weight:700;cursor:pointer;padding:8px 0}.ak .ak-ct{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 10px}.ak .ak-ct button{min-height:40px;padding:0 12px;border:1px solid #DCDFD8;border-radius:4px;background:#fff;font:inherit;font-size:14px;cursor:pointer}.ak .ak-ct button.on{border-color:#1F5E2E;color:#1F5E2E;font-weight:700}.ak .ak-log{font-size:13px;color:#5F645B;line-height:1.8}' +
    '.ak-qm{display:inline-block;margin-top:6px;font-size:12px;line-height:1.7;padding:0 7px;border:1px solid #DCDFD8;border-radius:4px;color:#1F5E2E;text-decoration:none;white-space:nowrap}.ak-qm.on{border-color:#1F5E2E;font-weight:700}' +
    // 2026-12-17 개편: 포스트잇 메모 대화 · 요청 변경 표 · 견적 수정일 — 새 클래스는 모두 jpt- 접두어(고객 페이지 .sum·.pts 등과 겹치지 않게)
    '.ak .jpt-hd{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;margin:0 0 18px;font-size:14px;color:#6B7067}.ak .jpt-hd b{color:#1C1F1B;font-size:15px}' +
    '.ak .jpt-n{display:grid;grid-template-columns:repeat(3,1fr);margin:0 0 28px;border-top:1px solid #1C1F1B;border-bottom:1px solid #DCDFD8}.ak .jpt-n>div{padding:14px 6px 12px;text-align:center}.ak .jpt-n>div+div{border-left:1px solid #DCDFD8}.ak .jpt-n b{display:block;font-size:24px;line-height:1.25;font-weight:600;font-variant-numeric:tabular-nums}.ak .jpt-n b.g{color:#1F5E2E}.ak .jpt-n small{font-size:12.5px;color:#6B7067}' +
    '.ak .jpt-h3{font-size:16px;font-weight:700;margin:0 0 10px;display:flex;justify-content:space-between;align-items:baseline}.ak .jpt-h3 span{font-size:13px;font-weight:400;color:#6B7067}' +
    '.ak .jpt-sec{margin:0 0 34px}' +
    '.ak .jpt-m{position:relative;background:#FFFDF6;border:1px solid #DCDFD8;border-left:3px solid #1C1F1B;border-radius:4px;padding:14px 16px 14px;margin:0 0 12px}.ak .jpt-m.done{border-left-color:#DCDFD8;background:#fff}' +
    '.ak .jpt-mk{font-size:12.5px;color:#6B7067;margin:0 0 6px;display:flex;gap:10px;flex-wrap:wrap}.ak .jpt-mk a,.ak .jpt-mk button{color:#6B7067;background:none;border:0;padding:0;font:inherit;text-decoration:underline;text-underline-offset:3px;cursor:pointer}' +
    '.ak .jpt-mt{font-size:15.5px;line-height:1.8;white-space:pre-wrap;word-break:keep-all;overflow-wrap:anywhere}' +
    '.ak .jpt-a{margin:12px 0 0;padding:10px 0 0;border-top:1px dashed #DCDFD8;font-size:14.5px;line-height:1.75}.ak .jpt-a .jpt-mk{margin-bottom:2px}' +
    '.ak .jpt-q{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 8px}.ak .jpt-q button{min-height:40px;padding:0 12px;border:1px solid #DCDFD8;border-radius:4px;background:#fff;font:inherit;font-size:14px;color:#1C1F1B;cursor:pointer}.ak .jpt-q button.on{border-color:#1C1F1B;font-weight:600}' +
    '.ak .jpt-f textarea{display:block;width:100%;box-sizing:border-box;min-height:64px;border:1px solid #DCDFD8;border-radius:4px;padding:10px 12px;font:inherit;font-size:16px;line-height:1.6;resize:vertical;color:#1C1F1B;background:#fff}' +
    '.ak .jpt-f .jpt-go{display:block;width:100%;height:48px;margin-top:8px;border:1px solid #1C1F1B;border-radius:4px;background:#1C1F1B;color:#fff;font:inherit;font-size:15px;font-weight:600;cursor:pointer}.ak .jpt-f .jpt-go:disabled{opacity:.5}' +
    '.ak .jpt-f .jpt-go.sub{background:#fff;color:#1C1F1B;border-color:#DCDFD8}.ak .jpt-f .jpt-row{display:grid;grid-template-columns:1fr 1fr;gap:8px}' +
    '.ak .jpt-msg{font-size:13.5px;color:#1F5E2E;margin-top:6px;min-height:1px}.ak .jpt-msg.err{color:#B3261E}' +
    '.ak table.jpt-t{width:100%;border-collapse:collapse;font-size:14px;line-height:1.6;table-layout:fixed}.ak .jpt-t th{font-size:12.5px;font-weight:400;color:#6B7067;text-align:left;padding:0 6px 8px 0;border-bottom:1px solid #1C1F1B}.ak .jpt-t td{padding:11px 6px 11px 0;border-bottom:1px solid #DCDFD8;vertical-align:top}' +
    '.ak .jpt-t .r{text-align:right;padding-right:0;white-space:nowrap;font-variant-numeric:tabular-nums}.ak .jpt-t .c2{width:74px}.ak .jpt-t .c3{width:96px}.ak .jpt-t small{display:block;font-size:12.5px;color:#6B7067}.ak .jpt-t td b{font-weight:600}' +
    '.ak .jpt-t .o{font-size:13.5px}.ak .jpt-t .o.y{color:#1C1F1B;font-weight:600}.ak .jpt-t .o.w{color:#6B7067}.ak .jpt-t tfoot td{border-bottom:0;border-top:1px solid #1C1F1B;padding-top:12px;font-weight:700}.ak .jpt-t tfoot .r{color:#1F5E2E;font-size:16px}' +
    '.ak .jpt-t select,.ak .jpt-t input{width:100%;box-sizing:border-box;height:36px;border:1px solid #DCDFD8;border-radius:4px;font:inherit;font-size:13.5px;padding:0 6px;margin-top:6px;background:#fff;color:#1C1F1B}.ak .jpt-t .jpt-sv{margin-top:6px;height:34px;width:100%;border:1px solid #1C1F1B;border-radius:4px;background:#fff;font:inherit;font-size:13px;cursor:pointer}' +
    '.ak .jpt-t tr.jpt-st td{border-bottom:0;padding-bottom:4px}.ak .jpt-t tr.jpt-ed td{padding-top:0}.ak .jpt-t tr.jpt-ed div{display:grid;grid-template-columns:1fr 1fr 64px;gap:6px}.ak .jpt-t tr.jpt-ed select,.ak .jpt-t tr.jpt-ed input,.ak .jpt-t tr.jpt-ed .jpt-sv{margin-top:0;height:36px}' +
    '.ak .jpt-e{font-size:14px;color:#6B7067;line-height:1.7;padding:4px 0 2px}' +
    '.ak .jpt-ln{display:inline-block;margin-left:6px;font-size:12px;color:#1C1F1B;border-bottom:1px solid #1C1F1B;line-height:1.3}' +
    '.jpt-qd{font-family:var(--jjf,"IBM Plex Sans KR",sans-serif);font-size:13.5px;color:#6B7067;margin:0 0 10px}.jpt-qd b{color:#1C1F1B}' +
    '@media(max-width:420px){.ak .jpt-t .c2{width:62px}.ak .jpt-t .c3{width:84px}.ak .jpt-n b{font-size:21px}}' +
    '@media print{.ak-qm,.ak,#akBar,.jpt-qd{display:none!important}}';
  function css() { if (document.getElementById('akCss')) return; var s = document.createElement('style'); s.id = 'akCss'; s.textContent = STYLE; document.head.appendChild(s); }

  // ── 서버 ──
  function post(body) {
    if (DEMO) return Promise.resolve({ ok: false, err: '예시 화면에서는 저장되지 않습니다.' });
    body.k = k; if (Q) body.q = Q; if (RO) body.pv = 1;
    return fetch(FN, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(function (r) { return r.json(); });
  }
  function staffAuth() { try { var c = JSON.parse(localStorage.getItem('jjf_conf') || 'null'); if (!c || !c.url || !c.anon) return null; var key = 'sb-' + c.url.replace(/^https:\/\//, '').split('.')[0] + '-auth-token', s = JSON.parse(localStorage.getItem(key) || 'null'); return s && s.refresh_token ? { c: c, key: key, s: s } : null; } catch (_e) { return null; } }
  var CAN_STAFF = STAFF && !!staffAuth();
  // 2026-12-14 대표 「왜이래」: 콘솔에 로그인한 휴대폰으로 열면 고객 단추가 통째로 코디 답 칸으로 바뀌던 것 → 기본은 항상 고객 화면.
  //   콘솔 로그인 기기에서만 맨 위 띠로 「고객 화면 ↔ 코디 답하기」를 바꾼다. 코디 모드도 화면은 같고 답 칸만 더 붙는다.
  var MODE = 'cust', LAST_T = null;
  function staffOn() { return CAN_STAFF && MODE === 'staff'; }
  function staffTok() {
    var A = staffAuth(); if (!A) return Promise.reject(new Error('콘솔에 로그인한 기기에서 남길 수 있습니다'));
    if ((A.s.expires_at || 0) * 1000 > Date.now() + 90000) return Promise.resolve({ t: A.s.access_token, a: A.c.anon });
    return fetch(A.c.url + '/auth/v1/token?grant_type=refresh_token', { method: 'POST', headers: { apikey: A.c.anon, 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token: A.s.refresh_token }) }).then(function (r) { return r.json(); }).then(function (n) {
      if (!n || !n.access_token) throw new Error('콘솔 로그인이 끝났습니다 — 콘솔에서 다시 로그인해 주세요'); var keep = Object.assign({}, A.s, n); if (!keep.expires_at && n.expires_in) keep.expires_at = Math.floor(Date.now() / 1000) + n.expires_in; localStorage.setItem(A.key, JSON.stringify(keep)); return { t: n.access_token, a: A.c.anon }; });
  }
  function staffCall(fn, args) {
    return staffTok().then(function (x) { return fetch(BASE + '/functions/v1/jj-api', { method: 'POST', headers: { 'Content-Type': 'application/json', apikey: x.a, Authorization: 'Bearer ' + x.t }, body: JSON.stringify({ fn: fn, args: args }) }); })
      .then(function (r) { return r.json(); }).then(function (j) { if (!j || !j.ok) throw new Error((j && j.e) || '처리하지 못했습니다'); return j.v; });
  }

  // ── 자료 ──
  // ── 2026-12-17 포스트잇 메모 · 요청 변경 표 ──
  function memos() { return ((D && D.요청) || []).filter(function (x) { return x.종류 === 'postit' && x.누가 === '코디'; }); }
  function answersOf(id) { return ((D && D.요청) || []).filter(function (x) { return x.위 === id && x.누가 === '고객'; }); }
  function isMemoAnswer(x) { if (!x.위 || x.누가 !== '고객') return false; return memos().some(function (m) { return m.id === x.위; }); }
  function memoOnLine(ln) { return memos().filter(function (m) { return m.줄 === ln; }).length; }
  function signed(n) { n = Math.round(Number(n) || 0); return n === 0 ? '0원' : (n > 0 ? '+' : '−') + Math.abs(n).toLocaleString('ko-KR') + '원'; }
  var MEMO = {};   // 메모 id → { pick: 빠른 답, v: 적던 글, again: 다시 답하기 }
  function memoHtml(m) {
    var A = answersOf(m.id), last = A[A.length - 1], st = MEMO[m.id] || (MEMO[m.id] = {}), open = !last || st.again;
    var where = m.줄 != null ? esc(m.공종) + ' · ' + esc(m.항목) : m.공종 ? esc(m.공종) + ' 전체' : '견적 전체';
    var h = '<div class="jpt-m' + (last && !st.again ? ' done' : '') + '" data-memo="' + m.id + '"><div class="jpt-mk"><span>코디 메모 · ' + when(m.시각) + '</span><span>' + where + '</span>' +
      (m.공종 ? '<button type="button" data-memo-go="' + esc(m.공종) + '"' + (m.줄 != null ? ' data-memo-ln="' + m.줄 + '"' : '') + '>견적에서 보기</button>' : '') +
      (staffOn() ? '<button type="button" data-memo-del="' + m.id + '">떼기</button>' : '') + '</div><div class="jpt-mt">' + esc((m.자료 || {}).글 || '') + '</div>';
    A.forEach(function (a) { h += '<div class="jpt-a"><div class="jpt-mk"><span>' + (staffOn() ? '고객 답' : '내 답') + ' · ' + when(a.시각) + '</span>' + (a.고칠수있음 && !RO ? '<button type="button" data-del="' + a.id + '">지우기</button>' : '') + '</div>' + esc((a.자료 || {}).글 || '') + '</div>'; });
    if (open && !staffOn()) {
      var Q = (D && D.빠른답) || [];
      h += '<div class="jpt-f"><div class="jpt-q">' + Q.map(function (q) { return '<button type="button" data-memo-q="' + esc(q) + '"' + (st.pick === q ? ' class="on"' : '') + '>' + esc(q) + '</button>'; }).join('') + '</div>' +
        '<textarea data-memo-x="' + m.id + '" maxlength="800" rows="2" placeholder="답을 적어 주세요 (위 단추만 눌러도 됩니다)">' + esc(st.v || '') + '</textarea><button type="button" class="jpt-go" data-memo-send="' + m.id + '"' + (RO ? ' disabled' : '') + '>' + (RO ? '미리보기 — 저장 안 됨' : '답하기') + '</button><div class="jpt-msg"></div></div>';
    } else if (last && !staffOn()) h += '<div class="jpt-mk" style="margin:8px 0 0"><button type="button" data-memo-again="' + m.id + '">다시 답하기</button></div>';
    return h + '</div>';
  }
  function memoSecHtml() {
    var L = memos().slice().sort(function (a, b) { var x = answersOf(a.id).length ? 1 : 0, y = answersOf(b.id).length ? 1 : 0; return x - y || String(b.시각).localeCompare(String(a.시각)); });
    var wait = L.filter(function (m) { return !answersOf(m.id).length; }).length;
    if (!L.length && !staffOn()) return '';
    return '<div class="jpt-sec" id="jptMemo"><div class="jpt-h3">코디 메모<span>' + (L.length ? (wait ? '답 기다림 ' + wait + ' · ' : '') + '모두 ' + L.length : '아직 없음') + '</span></div>' + L.map(memoHtml).join('') +
      (staffOn() ? '<div class="jpt-f" data-memo-new="1"><textarea data-memo-nx="1" maxlength="800" rows="2" placeholder="견적 전체에 붙일 메모 — 고객이 이 자리에서 답합니다(문자는 안 나감)">' + esc(MEMO.__new || '') + '</textarea><button type="button" class="jpt-go" data-memo-add="page">메모 붙이기</button><div class="jpt-msg"></div></div>' : '') + '</div>';
  }
  var OUTS = ['반영', '답만', '고객 뜻 따름'];
  function chgHtml() {
    var V = (D && D.변경) || { 줄: [], 합계: 0 }, L = V.줄 || [];
    if (!L.length) return '';
    var h = '<div class="jpt-sec" id="jptChg"><div class="jpt-h3">요청 · 바뀐 것<span>' + L.length + '건</span></div><table class="jpt-t"><thead><tr><th>요청</th><th class="c2">결과</th><th class="c3 r">금액</th></tr></thead><tbody>';
    L.forEach(function (x) {
      var where = x.항목 ? esc(x.공종) + ' · ' + esc(x.항목) : x.공종 ? esc(x.공종) : '견적 전체';
      h += '<tr' + (staffOn() ? ' class="jpt-st"' : '') + '><td><b>' + esc(x.요청 || '-') + '</b><small>' + where + ' · ' + when(x.시각).split(' ')[0] + '</small></td><td class="o' + (x.결과 === '반영' ? ' y' : x.결과 === '확인 중' ? ' w' : '') + '">' + esc(x.결과) + '</td>' +
        '<td class="r">' + (x.금액차 ? signed(x.금액차) : '<span style="color:#6B7067">0원</span>') + '</td></tr>' +
        (staffOn() ? '<tr class="jpt-ed"><td colspan="3"><div><select data-out="' + x.id + '"><option value="">결과 자동</option>' + OUTS.map(function (o) { return '<option' + (x.정함 && x.결과 === o ? ' selected' : '') + '>' + o + '</option>'; }).join('') + '</select>' +
          '<input data-amt="' + x.id + '" inputmode="numeric" placeholder="' + (x.자동금액 != null ? '금액 자동 ' + x.자동금액 : '금액 (예: -50000)') + '" value="' + (x.정함 && x.금액차 ? x.금액차 : '') + '"><button type="button" class="jpt-sv" data-out-save="' + x.id + '">저장</button></div></td></tr>' : '');
    });
    return h + '</tbody><tfoot><tr><td>합계</td><td></td><td class="r">' + signed(V.합계) + '</td></tr></tfoot></table>' + '</div>';
  }
  function headHtml() {
    var Q = (D && D.견적) || null, V = (D && D.변경) || { 줄: [], 합계: 0, 셈: {} }, n = (V.셈 || {});
    return (Q ? '<div class="jpt-hd"><span>견적 ' + esc(Q.번호) + '</span>' + (Q.수정 ? '<b>' + esc(Q.수정) + ' 수정</b>' : '') + '</div>' : '') +
      '<div class="jpt-n"><div><b>' + (V.줄 || []).length + '</b><small>요청</small></div><div><b>' + (n.반영 || 0) + '</b><small>반영</small></div><div><b class="' + (V.합계 ? 'g' : '') + '">' + signed(V.합계) + '</b><small>금액 변화</small></div></div>';
  }
  function trade(t) { return ((D && D.공종) || []).filter(function (x) { return x.이름 === t; })[0] || { 이름: t, 항목: [] }; }
  function itemsOfTrade(t) { return ((D && D.요청) || []).filter(function (x) { return t === '' ? !x.공종 && x.줄 == null : x.공종 === t; }); }
  function linesOfItem(x) { var d = x.자료 || {}; if ((d._줄들 || []).length) return d._줄들.map(function (z) { return z.이름; }); return x.항목 ? [x.항목] : []; }
  function mineOnLine(ln) {   // 사진 여러 장은 한 건으로 센다
    var L = ((D && D.요청) || []).filter(function (x) { return x.누가 === '고객' && !isMemoAnswer(x) && (x.줄 === ln || ((x.자료 || {})._줄들 || []).some(function (z) { return z.줄 === ln; })); });
    return L.filter(function (x) { return x.종류 !== 'file'; }).length + (L.some(function (x) { return x.종류 === 'file'; }) ? 1 : 0);
  }
  function body(x) {
    var d = x.자료 || {};
    if (x.종류 === 'model') return '<b>' + esc(d.모델 || d.제품명 || '제품') + '</b>' + (d.링크 ? ' · <a href="' + esc(d.링크) + '" target="_blank" rel="noopener nofollow">제품 링크</a>' : '') + (d.메모 ? '<div class="ak-sub">' + esc(d.메모) + '</div>' : '');
    if (x.종류 === 'change') return '<b>' + esc(d.요청 || '') + '</b>' + (d.값 ? ' → ' + esc(d.값) : '') + (d.메모 ? '<div class="ak-sub">' + esc(d.메모) + '</div>' : '');
    return esc(d.글 || '');
  }
  function thumbs(list) {
    return '<div class="ak-th">' + list.map(function (x) { var d = x.자료 || {}; return /pdf/.test(d.형식 || '') ? '<a class="pdf" href="' + esc(x.주소) + '" target="_blank" rel="noopener">PDF</a>' : '<a href="' + esc(x.주소) + '" target="_blank" rel="noopener"><img src="' + esc(x.주소) + '" alt="" loading="lazy" onerror="this.parentNode.className=\'pdf\';this.parentNode.textContent=\'사진 보기\'"></a>'; }).join('') + '</div>';
  }
  // 남긴 것 카드: 고객 글 · 어느 항목 · 상태 · 코디 답(인용). 사진은 같은 항목끼리 한 줄 썸네일로 모음
  function cards(t) {
    var all = itemsOfTrade(t).filter(function (x) { return x.종류 !== 'postit' && !isMemoAnswer(x); }), h = '';   // 2026-12-17 메모·메모 답은 위 「코디 메모」에서
    var kidsOf = function (id) { return all.filter(function (y) { return y.누가 === '코디' && y.위 === id; }); };
    var tops = all.filter(function (x) { return !(x.누가 === '코디' && x.위 && all.some(function (y) { return y.id === x.위; })); });
    var files = {}, order = [];
    tops.forEach(function (x) { if (x.종류 === 'file' && x.누가 === '고객') { var key = linesOfItem(x).join('|') || '_'; if (!files[key]) { files[key] = []; order.push({ f: key }); } files[key].push(x); } else order.push({ x: x }); });
    order.forEach(function (o) {
      if (o.f) {
        var fs = files[o.f], on = linesOfItem(fs[0]), del = fs.filter(function (x) { return x.고칠수있음 && !RO; });
        h += '<div class="ak-i"><div class="ak-k"><span>사진 ' + fs.length + '장</span><span>' + when(fs[fs.length - 1].시각) + '</span><span class="s">' + (ST[fs[0].상태] || '') + '</span></div>' + (on.length ? '<div>' + on.map(function (n) { return '<span class="ak-on">' + esc(n) + '</span>'; }).join('') + '</div>' : '') + thumbs(fs) +
          (del.length ? '<div>' + del.map(function (x, i) { return '<button type="button" class="ak-ed" data-del="' + x.id + '">' + (fs.length > 1 ? (i + 1) + '번 ' : '') + '사진 지우기</button>'; }).join('') + '</div>' : '') +
          fs.map(function (x) { return kidsOf(x.id).map(function (y) { return '<div class="ak-re"><div class="ak-k">코디 답 · ' + when(y.시각) + '</div>' + body(y) + '</div>'; }).join(''); }).join('') + '</div>';
        return;
      }
      var x = o.x, on2 = linesOfItem(x);
      if (x.누가 === '코디') { h += '<div class="ak-i"><div class="ak-re"><div class="ak-k">코디 안내 · ' + when(x.시각) + '</div>' + (on2.length ? '<div>' + on2.map(function (n) { return '<span class="ak-on">' + esc(n) + '</span>'; }).join('') + '</div>' : '') + body(x) + '</div></div>'; return; }
      h += '<div class="ak-i"><div class="ak-k"><span>' + KN[x.종류] + '</span><span>' + when(x.시각) + (x.고친시각 ? ' 고침' : '') + '</span><span class="s">' + (ST[x.상태] || x.상태) + '</span></div>' +
        (on2.length ? '<div>' + on2.map(function (n) { return '<span class="ak-on">' + esc(n) + '</span>'; }).join('') + '</div>' : '') + body(x) +
        (x.고칠수있음 && !RO ? '<div><button type="button" class="ak-ed" data-del="' + x.id + '">지우기</button></div>' : '') +
        (staffOn() && /새것|읽음/.test(x.상태) ? '<div>' + (x.상태 === '새것' ? '<button type="button" class="ak-ed" data-mark="읽음" data-id="' + x.id + '">확인</button>' : '') + (x.종류 !== 'change' ? '<button type="button" class="ak-ed" data-mark="처리" data-id="' + x.id + '">처리</button>' : '') + '</div>' : '') +
        kidsOf(x.id).map(function (y) { return '<div class="ak-re"><div class="ak-k">코디 답 · ' + when(y.시각) + '</div>' + body(y) + '</div>'; }).join('') + '</div>';
    });
    return h;
  }
  function selNos(t) { var s = st(t).sel; return Object.keys(s).filter(function (n) { return s[n]; }).map(Number); }
  function lineList(t) {
    var T = trade(t), s = st(t), ch = selNos(t).length;
    if (!(T.항목 || []).length) return '';
    return '<div class="ak-lh"><span>견적 항목 ' + T.항목.length + '개 · 문의할 항목을 고르세요</span>' + (ch ? '<button type="button" data-clear="1">고른 것 풀기</button>' : '') + '</div>' +
      T.항목.map(function (x) { var n = mineOnLine(x.줄); return '<button type="button" class="ak-ln' + (s.sel[x.줄] ? ' on' : '') + '" data-ln="' + x.줄 + '"><span class="ak-cb">' + (s.sel[x.줄] ? '&#10003;' : '') + '</span><span><b>' + esc(x.이름) + '</b><small>' + num(x.수량) + ' ' + esc(x.단위) + (n ? ' · <span class="m">문의함' + (n > 1 ? ' ' + n : '') + '</span>' : '') + (memoOnLine(x.줄) ? '<span class="jpt-ln">코디 메모</span>' : '') + '</small></span><span class="r">' + won(x.금액) + '</span></button>'; }).join('');
  }
  function formHtml(t) {
    var s = st(t), v = s.v || {}, f = s.form, h = '<div class="ak-f" data-kind="' + f + '">';
    if (f === 'inquiry') h += '<div class="ak-q">' + QUICK.map(function (q) { return '<button type="button" data-quick="' + esc(q) + '">' + esc(q) + '</button>'; }).join('') + '</div><textarea data-n="글" maxlength="800" placeholder="궁금한 점이나 바라는 점을 적어 주세요">' + esc(v.글) + '</textarea>';
    if (f === 'model') h += '<label>원하는 제품</label><input data-n="모델" maxlength="120" placeholder="제품명이나 모델명 (예: 대림 CC-711)" value="' + esc(v.모델) + '"><input data-n="링크" type="url" inputmode="url" maxlength="500" placeholder="제품 링크 (있으면)" value="' + esc(v.링크) + '">';
    if (f === 'change') h += '<select data-n="요청">' + ((D && D.선택지 && D.선택지.변경) || ['수량 변경', '빼 주세요', '사양 변경', '기타']).map(function (o) { return '<option' + (v.요청 === o ? ' selected' : '') + '>' + esc(o) + '</option>'; }).join('') + '</select><input data-n="값" maxlength="60" placeholder="어떻게 바꿀까요 (예: 2개로, 작은방만)" value="' + esc(v.값) + '"><input data-n="메모" maxlength="800" placeholder="이유 (선택)" value="' + esc(v.메모) + '"><p class="ak-note">금액·수량은 코디가 확인한 뒤 수정 견적으로 다시 보내 드립니다.</p>';
    return h + '<div class="ak-fb"><button type="button" data-cancel="1">취소</button><button type="button" class="pri" data-save="1"' + (RO ? ' disabled' : '') + '>' + (RO ? '미리보기 — 저장 안 됨' : '남기기') + '</button></div><div class="ak-msg"></div></div>';
  }
  function staffForm(t, label) {   // 2026-12-17 「메모 붙이기」(고객이 답하는 포스트잇) · 「안내로 남기기」(읽기만)
    return '<div class="ak-f ak-sf" data-kind="staff"><label>코디 · ' + label + '</label><textarea data-n="답" maxlength="1500" placeholder="고객 화면에 바로 보입니다 (문자는 안 나감)">' + esc(st(t).rv || '') + '</textarea><div class="ak-fb" style="grid-template-columns:1fr 1fr"><button type="button" class="pri" data-save="postit">메모 붙이기</button><button type="button" data-save="staff">안내로 남기기</button></div><div class="ak-msg"></div></div>';
  }
  function tradeHtml(T) {
    var t = T.이름, s = st(t), all = itemsOfTrade(t).filter(function (x) { return x.종류 !== 'postit' && !isMemoAnswer(x); }), mine = all.filter(function (x) { return x.누가 === '고객'; }).length, re = all.filter(function (x) { return x.누가 === '코디'; }).length, nSel = selNos(t).length;
    var nm = memos().filter(function (m) { return m.공종 === t; }).length;
    var h = '<details class="ak-t" data-t="' + esc(t) + '"' + (s.open ? ' open' : '') + '><summary><span class="ak-tn">' + esc(t) + (nm ? '<span class="jpt-ln">메모 ' + nm + '</span>' : '') + '</span><span class="ak-tc' + (re ? ' on' : '') + '">' + (mine || re ? (mine ? mine + '건' : '') + (re ? (mine ? ' · ' : '') + '코디 답 ' + re : '') : won(T.금액)) + '</span><span class="ak-ar">' + (s.open ? '접기' : '열기') + '</span></summary><div class="ak-b">';
    h += cards(t) + lineList(t);
    var target = nSel ? '<b>고른 항목 ' + nSel + '개</b>에 남깁니다' : '항목을 안 고르면 <b>' + esc(t) + ' 전체</b>에 남깁니다';
    h += '<p class="ak-hint">' + target + '</p>';
    // 2026-12-14 대표 「사진 찍기, 올리기 미작동」「단추가 두 번」: ① 미리보기(pv=1·콘솔 로그인 기기)에서 사진 단추를 꺼 두고 아무 안내도 없던 것이 원인 → 항상 열리고, 미리보기면 「저장되지 않습니다」를 바로 보여 준다
    //   ② 숨긴 입력칸을 코드로 누르던 방식 → 입력칸을 label 로 감싸 직접 누르게(안드로이드 크롬·삼성 인터넷·아이폰 사파리·카카오톡 안 브라우저 공통으로 가장 잘 열림) ③ 항목을 고르면 아래 막대만, 안 고르면 본문 단추만
    if (s.form) h += formHtml(t);
    else if (nSel) h += '<p class="ak-note">화면 아래 단추로 남겨 주세요.</p>';
    else h += '<div class="ak-acts"><button type="button" class="ak-ab" data-f="model">' + I.model + '원하는 제품</button>' + '<label class="ak-ab">' + I.cam + '사진 찍기<input type="file" class="ak-cam ak-vh" accept="image/*" capture="environment"></label>' + '<label class="ak-ab">' + I.file + '사진·PDF 올리기<input type="file" class="ak-file ak-vh" accept="image/*,application/pdf,.heic,.heif" multiple></label>' + '<button type="button" class="ak-ab" data-f="inquiry">' + I.ask + '문의 남기기</button></div>' +
      '<button type="button" class="ak-chg" data-f="change">금액·수량 변경 요청</button>';
    h += '<div class="ak-up"></div>' + (s.form ? '' : '<div class="ak-msg"></div>');
    if (staffOn()) h += staffForm(t, nSel ? '고른 항목 ' + nSel + '개에 답합니다' : esc(t) + ' 전체에 답합니다');
    return h + '</div></details>';
  }
  function outsideHtml() {
    var s = st(''), all = itemsOfTrade('').filter(function (x) { return x.종류 !== 'postit' && !isMemoAnswer(x); });
    return '<details class="ak-x" data-t=""' + (s.open ? ' open' : '') + '><summary>견적에 없는 것 문의하기' + (all.length ? ' (' + all.length + ')' : '') + '</summary><div class="ak-b">' + cards('') +
      ('<div class="ak-f"><textarea data-n="글" maxlength="1500" placeholder="궁금한 점이나 바라는 점을 적어 주세요">' + esc((s.v || {}).글 || '') + '</textarea><div class="ak-fb"><label class="ak-ab">사진 붙이기<input type="file" class="ak-file ak-vh" accept="image/*,application/pdf,.heic,.heif" multiple></label><button type="button" class="pri" data-save="memo"' + (RO ? ' disabled' : '') + '>' + (RO ? '미리보기 — 저장 안 됨' : '남기기') + '</button></div><div class="ak-msg"></div></div><div class="ak-up"></div>') + (staffOn() ? staffForm('', '견적에 없는 문의에 답합니다') : '') + '</div></details>';
  }
  function infoHtml() {
    var v = (D && D.정보) || {}, ct = (D && D.선택지 && D.선택지.연락) || [];
    return '<details class="ak-x" data-info="1"' + (st('__info').open ? ' open' : '') + '><summary>연락 가능 시간 · 요청사항' + (v.연락가능시간 ? ' — ' + esc(v.연락가능시간) : '') + '</summary><div class="ak-f" style="border-color:#DCDFD8"><div class="ak-ct">' + ct.map(function (s) { return '<button type="button" data-ct="' + esc(s) + '"' + (v.연락가능시간 === s ? ' class="on"' : '') + (RO ? ' disabled' : '') + '>' + esc(s) + '</button>'; }).join('') + '</div>' +
      '<input class="akCm" maxlength="120" placeholder="예: 평일 7시 이후 전화" value="' + esc(v.연락메모) + '"' + (RO ? ' disabled' : '') + '><textarea class="akRq" maxlength="1500" placeholder="예: 반려견이 있어요, 주차는 지하 2층"' + (RO ? ' disabled' : '') + '>' + esc(v.요청사항) + '</textarea>' +
      (RO ? '' : '<div class="ak-fb" style="grid-template-columns:1fr"><button type="button" class="pri" data-info-save="1">저장</button></div>') + '<div class="ak-msg"></div></div></details>';
  }
  function logHtml() { var L = (D && D.이력) || []; return L.length ? '<details class="ak-x"><summary>남기고 고친 기록 ' + L.length + '건</summary><div class="ak-log">' + L.map(function (l) { return when(l.시각) + ' · ' + esc(l.누가) + ' ' + esc(l.한일) + (l.무엇 ? ' · ' + esc(l.무엇) : ''); }).join('<br>') + '</div></details>' : ''; }
  function progressHtml() {
    var h = (CAN_STAFF ? '<div class="ak-mode" data-mode-now="' + MODE + '"><span>' + (MODE === 'staff' ? '코디로 답하는 중' : '고객 화면으로 보는 중') + '</span><button type="button" data-mode="cust"' + (MODE === 'cust' ? ' class="on"' : '') + '>고객 화면</button><button type="button" data-mode="staff"' + (MODE === 'staff' ? ' class="on"' : '') + '>코디 답하기</button></div>' : '') +
      (RO ? '<div class="ak-ro">' + (DEMO ? '예시 화면입니다. 저장되지 않습니다.' : staffOn() ? '코디 칸이 붙은 화면입니다. 고객 단추는 저장되지 않습니다.' : '미리보기 화면입니다. 저장되지 않습니다.') + '</div>' : '') +
      headHtml() + memoSecHtml() + chgHtml();
    var TT = (D && D.공종) || [];
    h += '<div class="jpt-h3">공정별 견적<span>' + (TT.length ? '항목을 골라 문의' : '') + '</span></div>';
    if (!TT.length) h += '<p class="jpt-e">견적이 나가면 공정과 항목이 여기에 보입니다.</p>';
    return h + TT.map(tradeHtml).join('') + outsideHtml() + infoHtml() + logHtml();
  }

  // 견적서: 줄 옆 작은 표시(문의함·코디 답)와 「이 항목 문의」 — 누르면 고객 페이지 그 공정이 그 항목을 고른 채 열린다
  function qdLine(root) {   // 2026-12-17 견적서 화면 맨 위 「12월 17일 수정」
    var Q = D && D.견적; if (!Q || !Q.수정 || !root) return; var el = root.querySelector('.jpt-qd');
    if (!el) { el = document.createElement('div'); el.className = 'jpt-qd'; root.insertBefore(el, root.firstChild); }
    el.innerHTML = '견적 ' + esc(Q.번호) + ' · <b>' + esc(Q.수정) + ' 수정</b>';
  }
  function markQuote(v) {
    qdLine(v.el);
    var seen = {}, byKey = {};
    ((D && D.공종) || []).forEach(function (T) { (T.항목 || []).forEach(function (x) { var key = T.이름 + '|' + String(x.이름).trim(); (byKey[key] = byKey[key] || []).push(x); }); });
    [].forEach.call(v.el.querySelectorAll('tr[data-tr]'), function (tr) {
      var t = tr.getAttribute('data-tr'), key = t + '|' + String(tr.getAttribute('data-it') || '').trim(), c = seen[key] = (seen[key] || 0) + 1, x = (byKey[key] || [])[c - 1];
      var old = tr.querySelector('.ak-qm'); if (old) old.remove(); if (!x) return;   // (수정일 한 줄은 아래 qdLine)
      var n = mineOnLine(x.줄), a = document.createElement('a'); a.className = 'ak-qm' + (n ? ' on' : '');
      a.href = '/progress/?k=' + encodeURIComponent(k) + '&t=' + encodeURIComponent(t) + '&ln=' + x.줄 + (RO ? '&pv=1' : '') + '#ask';
      a.textContent = n ? '문의함' + (n > 1 ? ' ' + n : '') : '이 항목 문의';
      var w = document.createElement('div'); w.appendChild(a); tr.querySelector('td').appendChild(w);
    });
  }

  function keep() {
    [].forEach.call(document.querySelectorAll('.ak [data-memo-x]'), function (ta) { (MEMO[ta.getAttribute('data-memo-x')] = MEMO[ta.getAttribute('data-memo-x')] || {}).v = ta.value; });
    var nx = document.querySelector('.ak [data-memo-nx]'); if (nx) MEMO.__new = nx.value;
    [].forEach.call(document.querySelectorAll('.ak [data-t]'), function (det) {
      var t = det.getAttribute('data-t'), f = det.querySelector('.ak-f:not(.ak-sf)'), sf = det.querySelector('.ak-sf textarea');
      if (f) { var v = {}; [].forEach.call(f.querySelectorAll('[data-n]'), function (el) { v[el.getAttribute('data-n')] = el.value; }); st(t).v = v; }
      if (sf) st(t).rv = sf.value;
    });
  }
  // 고른 뒤 누를 단추를 화면 아래에 붙여 둔다 — 항목이 많은 공정에서 맨 아래까지 내려가지 않게
  var bar = null, BARMSG = '';
  function barDraw() {
    var t = LAST_T, n = t != null && S[t] ? selNos(t).length : 0, show = n > 0 && !S[t].form && views.some(function (v) { return v.kind === 'progress'; });
    if (!bar) { bar = document.createElement('div'); bar.id = 'akBar'; bar.className = 'ak'; document.body.appendChild(bar); bar.addEventListener('change', function (e) { var el = e.target; if (el.type === 'file') { upload(LAST_T, el.files); el.value = ''; } }); bar.addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; var f = b.getAttribute('data-f'); if (f === 'clear') { st(LAST_T).sel = {}; keep(); draw(); return; } act(LAST_T, f); }); }
    bar.style.display = show ? '' : 'none'; if (!show) return;
    bar.innerHTML = (BARMSG ? '<div class="ak-msg err" style="margin:0 0 6px">' + esc(BARMSG) + '</div>' : '') + '<div class="ak-bt"><b>' + esc(t) + ' · 고른 항목 ' + n + '개</b><button type="button" data-f="clear">풀기</button></div><div class="ak-bb">' +
      (staffOn() ? '<button type="button" class="pri" data-f="staff">메모·안내 쓰기</button>' : '<button type="button" class="pri" data-f="inquiry">문의</button><button type="button" data-f="model">원하는 제품</button><label>사진<input type="file" class="ak-file ak-vh" accept="image/*,application/pdf,.heic,.heif" multiple></label><button type="button" data-f="change">변경 요청</button>') + '</div>';
  }
  function act(t, f) {
    var det = detOf(t), s = st(t); if (!det) return;
    if (f === 'staff') { var ta = det.querySelector('.ak-sf textarea'); if (ta) { ta.scrollIntoView({ block: 'center' }); ta.focus(); } return; }
    if (f === 'change' && !selNos(t).length) { msg(det, '바꿀 항목을 위에서 먼저 골라 주세요.', true); return; }
    keep(); s.form = f; s.v = {}; draw();
    var fm = detOf(t).querySelector('.ak-f:not(.ak-sf)'); if (fm) { fm.scrollIntoView({ block: 'center' }); var f0 = fm.querySelector('textarea, input, select'); if (f0 && f !== 'inquiry') f0.focus(); }
  }
  function shareDate() {
    var Q = D && D.견적; if (!Q || !Q.수정) return; window.JJ_QDATE = Q.수정;
    [].forEach.call(document.querySelectorAll('[data-doc="quote"] .tt small'), function (el) { el.textContent = Q.수정 + ' 수정 견적'; });
    try { document.dispatchEvent(new CustomEvent('jj:quotedate', { detail: Q })); } catch (_e) {}
  }
  function draw() { shareDate(); keep(); views.forEach(function (v) { if (v.kind === 'progress') v.body.innerHTML = progressHtml(); else if (v.el.isConnected) markQuote(v); }); Object.keys(PEND).forEach(function (t) { var d = detOf(t); if (d) { msg(d, PEND[t]); d.setAttribute('data-done', String(Date.now())); } delete PEND[t]; }); barDraw(); }
  function typing() { var a = document.activeElement; return busy || !!(a && a.closest && a.closest('.ak') && /INPUT|TEXTAREA|SELECT/.test(a.tagName)); }
  function load(force) {
    if (DEMO) { D = demo(); goto(); draw(); return Promise.resolve(); }
    if (!/^[A-Za-z0-9_-]{12,64}$/.test(k)) return Promise.resolve();
    return post({ op: 'get' }).then(function (j) { if (j && j.ok) { D = j; goto(); if (force || !typing()) draw(); } else if (!D) views.forEach(function (v) { if (v.body) v.body.innerHTML = '<p class="ak-lead">' + esc((j && j.err) || '지금 불러올 수 없습니다. 잠시 뒤 다시 열어 주세요.') + '</p>'; }); })
      .catch(function () { if (!D) views.forEach(function (v) { if (v.body) v.body.innerHTML = '<p class="ak-lead">인터넷 연결이 느리거나 끊겼습니다. 잠시 뒤 다시 열어 주세요.</p>'; }); });
  }
  function goto() { if (jumped || !GO_T || !D) return; jumped = true; var s = st(GO_T); s.open = true; if (GO_LN) s.sel[GO_LN] = true; setTimeout(function () { var el = document.querySelector('.ak details.ak-t[data-t="' + CSS.escape(GO_T) + '"]'); if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' }); }, 500); }
  function msg(scope, t, err) { var m = scope && (scope.matches && scope.matches('.ak-f') ? scope.querySelector('.ak-msg') : (scope.querySelector('.ak-f:not(.ak-sf) .ak-msg') || scope.querySelector('.ak-msg'))); if (m) { m.textContent = t; m.className = 'ak-msg' + (err ? ' err' : ''); } }
  function detOf(t) { return document.querySelector('.ak [data-t="' + CSS.escape(t) + '"]'); }
  var PEND = {};
  function after(t, text) { PEND[t] = text; busy = false; load(true); }

  function upload(t, files) {
    var det = detOf(t), box = det.querySelector('.ak-up'), list = Array.prototype.slice.call(files || []), chain = Promise.resolve(), ok = 0, nos = selNos(t);
    if (!list.length) return;
    if (RO) { var tx = (DEMO ? '예시 화면' : '미리보기') + '에서는 저장되지 않습니다. 고른 사진 ' + list.length + '장은 올라가지 않았습니다.'; BARMSG = tx; msg(det, tx, true); barDraw(); setTimeout(function () { BARMSG = ''; barDraw(); }, 6000); return; }
    busy = true; box.innerHTML = '';
    list.forEach(function (file, i) {
      var row = document.createElement('div'); box.appendChild(row);
      var name = file.name || ('photo' + (i + 1) + '.jpg');
      if (!EXT.test(name)) { row.textContent = name + ' — 사진(jpg·png·heic·webp)이나 PDF만 올릴 수 있습니다.'; return; }
      if (file.size > MAX) { row.textContent = name + ' — 20MB가 넘어 올릴 수 없습니다.'; return; }
      row.textContent = name + ' — 올리는 중';
      chain = chain.then(function () {
        return post({ op: 'upload', 공종: t, 줄들: nos, 줄: nos[0], 이름: name, 크기: file.size }).then(function (j) {
          if (!j || !j.ok) throw new Error((j && j.err) || '올리지 못했습니다');
          return fetch(j.주소, { method: 'PUT', headers: { 'Content-Type': j.형식, 'x-upsert': 'false' }, body: file }).then(function (r) { if (!r.ok) throw new Error('올리지 못했습니다 (' + r.status + ')'); return post({ op: 'upload_done', id: j.id }); });
        }).then(function (j) { if (!j || !j.ok) throw new Error((j && j.err) || '올리지 못했습니다'); ok++; row.textContent = name + ' — 올렸습니다'; })
          .catch(function (e) { row.textContent = name + ' — ' + (/Failed to fetch|NetworkError/.test(e.message) ? '인터넷 연결이 끊겼습니다. 다시 해 주세요.' : e.message); });
      });
    });
    chain.then(function () { if (ok) { nos.forEach(function (n) { delete st(t).sel[n]; }); after(t, '사진 ' + ok + '장을 올렸습니다.'); } else busy = false; });
  }

  function onClick(e) {
    var b = e.target.closest ? e.target.closest('button') : null; if (!b || b.disabled) return;
    var det = b.closest('[data-t]'), t = det ? det.getAttribute('data-t') : null, s = t != null ? st(t) : null;
    // 2026-12-17 포스트잇 메모 대화
    if (b.hasAttribute('data-memo-q')) { var mb = b.closest('[data-memo]'), mid = mb.getAttribute('data-memo'), ms = MEMO[mid] || (MEMO[mid] = {}), q0 = b.getAttribute('data-memo-q'), ta0 = mb.querySelector('[data-memo-x]'); ms.pick = ms.pick === q0 ? '' : q0; [].forEach.call(mb.querySelectorAll('[data-memo-q]'), function (x) { x.classList.toggle('on', x.getAttribute('data-memo-q') === ms.pick); }); if (ta0 && ms.pick && !ta0.value.trim()) { ta0.value = ms.pick; ms.v = ms.pick; } return; }
    if (b.hasAttribute('data-memo-again')) { keep(); (MEMO[b.getAttribute('data-memo-again')] = MEMO[b.getAttribute('data-memo-again')] || {}).again = true; draw(); return; }
    if (b.hasAttribute('data-memo-go')) { var gt = b.getAttribute('data-memo-go'), gs = st(gt); gs.open = true; if (b.hasAttribute('data-memo-ln')) gs.sel[Number(b.getAttribute('data-memo-ln'))] = true; LAST_T = gt; keep(); draw(); var gd = detOf(gt); if (gd) gd.scrollIntoView({ behavior: 'smooth', block: 'start' }); return; }
    if (b.hasAttribute('data-memo-send')) {
      var sid = b.getAttribute('data-memo-send'), sb2 = b.closest('[data-memo]'), tx = (sb2.querySelector('[data-memo-x]') || {}).value || '', box2 = b.closest('.jpt-f');
      tx = tx.trim() || ((MEMO[sid] || {}).pick || ''); var mm = function (t, e) { var m = box2.querySelector('.jpt-msg'); if (m) { m.textContent = t; m.className = 'jpt-msg' + (e ? ' err' : ''); } };
      if (!tx) { mm('단추를 누르거나 한 줄 적어 주세요.', true); return; }
      if (RO) { mm((DEMO ? '예시' : '미리보기') + ' 화면에서는 저장되지 않습니다.', true); return; }
      b.disabled = true; busy = true; mm('남기는 중');
      post({ op: 'answer', id: Number(sid), 글: tx }).then(function (j) { if (j && j.ok) { MEMO[sid] = {}; busy = false; load(true); } else { b.disabled = false; busy = false; mm((j && j.err) || '남기지 못했습니다', true); } }, function () { b.disabled = false; busy = false; mm('인터넷 연결이 끊겼습니다. 적은 글은 그대로 있으니 다시 눌러 주세요.', true); });
      return;
    }
    if (b.hasAttribute('data-memo-add')) {
      var nb = b.closest('.jpt-f'), nt = (nb.querySelector('[data-memo-nx]') || {}).value || '', nm2 = nb.querySelector('.jpt-msg');
      if (!nt.trim()) { nm2.textContent = '메모를 적어 주세요.'; nm2.className = 'jpt-msg err'; return; }
      b.disabled = true; nm2.textContent = '붙이는 중'; nm2.className = 'jpt-msg';
      staffCall('api_portalPostit', [D.의뢰ID, nt.trim(), null, '']).then(function () { MEMO.__new = ''; load(true); }, function (er) { b.disabled = false; nm2.textContent = er.message; nm2.className = 'jpt-msg err'; });
      return;
    }
    if (b.hasAttribute('data-memo-del')) { if (!confirm('이 메모를 뗄까요? 고객 답과 기록은 남습니다.')) return; b.disabled = true; staffCall('api_portalPostitDel', [Number(b.getAttribute('data-memo-del'))]).then(function () { load(true); }, function (er) { b.disabled = false; alert(er.message); }); return; }
    if (b.hasAttribute('data-out-save')) {
      var oid = b.getAttribute('data-out-save'), tr0 = b.closest('td'), sel0 = tr0.querySelector('[data-out]'), amt0 = tr0.querySelector('[data-amt]');
      b.disabled = true; b.textContent = '저장 중';
      staffCall('api_portalOutcome', [Number(oid), sel0 ? sel0.value : '', amt0 ? amt0.value.trim() : '', null]).then(function () { load(true); }, function (er) { b.disabled = false; b.textContent = '저장'; alert(er.message); });
      return;
    }
    if (b.hasAttribute('data-mode')) { keep(); MODE = b.getAttribute('data-mode'); draw(); return; }
    if (b.hasAttribute('data-ct')) { [].forEach.call(b.parentNode.querySelectorAll('[data-ct]'), function (x) { x.classList.toggle('on', x === b); }); return; }
    if (b.hasAttribute('data-info-save')) {
      var box = b.closest('.ak-f'), on = box.querySelector('[data-ct].on'); b.disabled = true; msg(box, '저장하는 중');
      post({ op: 'info', 자료: { 연락가능시간: on ? on.getAttribute('data-ct') : '', 연락메모: box.querySelector('.akCm').value, 요청사항: box.querySelector('.akRq').value } }).then(function (j) { b.disabled = false; if (j && j.ok) { st('__info').open = true; load(true).then(function () { msg(document.querySelector('.ak [data-info]'), j.안내); }); } else msg(box, (j && j.err) || '저장하지 못했습니다', true); }, function () { b.disabled = false; msg(box, '인터넷 연결이 끊겼습니다. 다시 눌러 주세요.', true); });
      return;
    }
    if (!s && b.hasAttribute('data-del')) { if (!confirm('지울까요? 지운 기록은 남습니다.')) return; b.disabled = true; post({ op: 'del', id: Number(b.getAttribute('data-del')) }).then(function (j) { if (j && j.ok) load(true); else { b.disabled = false; alert((j && j.err) || '지우지 못했습니다'); } }); return; }
    if (!s) return;
    if (b.classList.contains('ak-ln')) { var n = Number(b.getAttribute('data-ln')); s.sel[n] = !s.sel[n]; LAST_T = t; keep(); draw(); return; }
    if (b.hasAttribute('data-clear')) { s.sel = {}; keep(); draw(); return; }
    if (b.hasAttribute('data-quick')) { var ta = det.querySelector('textarea[data-n="글"]'); var q = b.getAttribute('data-quick'); ta.value = ta.value ? ta.value.replace(/\s+$/, '') + ' ' + q : q; ta.focus(); return; }
    var f = b.getAttribute('data-f');
    if (f) { LAST_T = t; act(t, f); return; }
    if (b.hasAttribute('data-cancel')) { s.form = ''; s.v = {}; draw(); return; }
    if (b.hasAttribute('data-del')) { if (!confirm('지울까요? 지운 기록은 남습니다.')) return; b.disabled = true; post({ op: 'del', id: Number(b.getAttribute('data-del')) }).then(function (j) { if (j && j.ok) after(t, '지웠습니다.'); else { b.disabled = false; msg(det, (j && j.err) || '지우지 못했습니다', true); } }); return; }
    if (b.hasAttribute('data-mark')) { b.disabled = true; staffCall('api_portalMark', [[Number(b.getAttribute('data-id'))], b.getAttribute('data-mark')]).then(function () { load(true); }, function (er) { b.disabled = false; msg(det, er.message, true); }); return; }
    if (b.hasAttribute('data-save')) {
      var fm = b.closest('.ak-f'), v = {}; [].forEach.call(fm.querySelectorAll('[data-n]'), function (el) { v[el.getAttribute('data-n')] = el.value.trim(); }); if (!fm.classList.contains('ak-sf')) s.v = v;
      var sv0 = b.getAttribute('data-save'), kind = sv0 === 'memo' ? 'memo' : sv0 === 'staff' ? 'staff' : sv0 === 'postit' ? 'postit' : s.form, nos = selNos(t);
      if (kind === 'staff' || kind === 'postit') v.글 = v.답 || '';
      if ((kind === 'inquiry' || kind === 'memo' || kind === 'staff' || kind === 'postit') && !v.글) { msg(fm, '한 줄만 적어 주셔도 됩니다.', true); return; }
      if (kind === 'model' && !v.모델 && !v.링크) { msg(fm, '제품명이나 링크 하나만 적어 주세요.', true); return; }
      b.disabled = true; busy = true; msg(fm, '남기는 중');
      var ok = function (text) { if (kind === 'staff' || kind === 'postit') s.rv = ''; else { s.form = ''; s.v = {}; } nos.forEach(function (n) { delete s.sel[n]; }); s.open = true; after(t, text); };   // 저장하는 사이 새로 고른 항목은 지우지 않는다
      var fail = function (text) { b.disabled = false; busy = false; msg(fm, text, true); };
      var net = function () { fail('인터넷 연결이 끊겼습니다. 적은 글은 그대로 있으니 다시 눌러 주세요.'); };
      if (kind === 'postit') { staffCall('api_portalPostit', [D.의뢰ID, v.글, nos.length ? { 견적: (D.견적 || {}).번호, 줄: nos[0] } : null, t]).then(function () { ok('메모를 붙였습니다.'); }, function (er) { fail(er.message); }); return; }
      if (kind === 'staff') { staffCall('api_portalReply', [D.의뢰ID, t, v.글, 0, nos.length ? { 견적: (D.견적 || {}).번호, 줄: nos[0] } : null]).then(function () { ok('남겼습니다.'); }, function (er) { fail(er.message); }); return; }
      post({ op: 'add', kind: kind, 공종: t, 줄들: nos, 줄: nos[0], 자료: v }).then(function (j) { if (j && j.ok) ok(j.안내 || '남겼습니다.'); else fail((j && j.err) || '남기지 못했습니다'); }, net);
    }
  }
  function onChange(e) { var el = e.target; if (el.classList && (el.classList.contains('ak-file') || el.classList.contains('ak-cam'))) { var det = el.closest('[data-t]'); upload(det.getAttribute('data-t'), el.files); el.value = ''; } }
  function onToggle(e) { var d = e.target; if (!d.matches) return; if (d.matches('[data-t]')) { var s = st(d.getAttribute('data-t')); s.open = d.open; var a = d.querySelector('.ak-ar'); if (a) a.textContent = d.open ? '접기' : '열기'; } if (d.matches('[data-info]')) st('__info').open = d.open; }
  function bind(el) { if (el.__akb) return; el.__akb = 1; el.addEventListener('click', onClick); el.addEventListener('change', onChange); el.addEventListener('toggle', onToggle, true); }
  function tick() { if (!timer && !DEMO) timer = setInterval(function () { if (!document.hidden && !typing()) load(); }, 20000); }   // 상담하면서 코디 답이 바로 보이게 20초마다

  function demo() {
    var now = Date.now(), t = function (h) { return new Date(now - h * 3600e3).toISOString(); };
    return { 고객: '홍*동', 의뢰ID: '', 견적: { 번호: 'DEMO' }, 공종: [{ 이름: '철거', 금액: 1200000, 항목: [{ 줄: 1, 이름: '욕실 철거', 수량: 2, 단위: '곳', 금액: 1200000 }] }, { 이름: '욕실', 금액: 960000, 항목: [{ 줄: 2, 이름: '양변기 교체', 수량: 2, 단위: '개', 금액: 620000 }, { 줄: 3, 이름: '수전 교체', 수량: 2, 단위: '개', 금액: 340000 }] }, { 이름: '도배', 금액: 2100000, 항목: [{ 줄: 4, 이름: '실크 벽지', 수량: 210, 단위: '㎡', 금액: 2100000 }] }],
      요청: [{ id: 1, 줄: 2, 항목: '양변기 교체', 공종: '욕실', 종류: 'model', 누가: '고객', 상태: '처리', 자료: { 모델: '원피스 양변기 CL-23200' }, 시각: t(20) }, { id: 2, 줄: 2, 공종: '욕실', 위: 1, 종류: 'reply', 누가: '코디', 상태: '처리', 자료: { 글: '같은 급 제품으로 견적에 넣었습니다. 샘플실에서 실물도 보실 수 있어요.' }, 시각: t(18) },
        { id: 3, 줄: 4, 항목: '실크 벽지', 공종: '도배', 종류: 'change', 누가: '고객', 상태: '새것', 자료: { 요청: '사양 변경', 값: '작은방 2곳만 합지로' }, 시각: t(2) }],
      정보: { 연락가능시간: '평일 저녁' }, 이력: [], 선택지: { 변경: ['수량 변경', '빼 주세요', '사양 변경', '기타'], 연락: ['아무 때나', '평일 오전', '평일 오후', '평일 저녁', '주말만', '문자로만'] } };
  }

  window.JJAsk = {
    mountProgress: function (slot) {
      css(); var v = views.filter(function (x) { return x.kind === 'progress'; })[0];
      if (!v) { var sec = document.createElement('section'); sec.className = 'card ak'; sec.id = 'ask'; sec.innerHTML = '<h2>견적 · 메모 · 바뀐 것</h2><div class="akb"><p class="ak-lead">불러오는 중입니다.</p></div>'; v = { kind: 'progress', el: sec, body: sec.querySelector('.akb') }; views.push(v); bind(sec); }
      if (slot && v.el.parentNode !== slot) slot.appendChild(v.el);
      if (!D) load(true); else if (!typing()) draw();
      tick();
      if (location.hash === '#ask' && !GO_T && !window.__akJump) { window.__akJump = 1; setTimeout(function () { v.el.scrollIntoView({ behavior: 'smooth' }); }, 400); }
    },
    // 견적서: 줄 옆 작은 표시만. 고객 페이지 열쇠가 없으면 아무것도 안 붙임
    markQuote: function (root, quoteId) {
      if (!/^[A-Za-z0-9_-]{12,64}$/.test(k) && !DEMO) return false;
      css(); Q = quoteId || Q; views = views.filter(function (x) { return x.kind !== 'quote'; }); var v = { kind: 'quote', el: root }; views.push(v);
      if (D) markQuote(v); load(true); return true;
    }
  };
  window.jjAskMount = function () { window.JJAsk.mountProgress(document.getElementById('askSlot')); };
  if (document.getElementById('askSlot')) window.jjAskMount();
})();
