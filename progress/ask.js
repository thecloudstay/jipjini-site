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
  var SMOOTH = (function () { try { return matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'; } catch (_e) { return 'smooth'; } })();   // 움직임 줄이기 설정을 따른다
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
  // 2026-12-17 대표 「사진이 있다면 사진도 (마루·변기 등 해당 모델 - 품번)」: 제품 사진 목록(assets/products/catalog.json — 제조사 공식 사진만)
  //   견적 줄 이름·규격과 짝짓기: 품번이 들어 있으면 그 제품(가장 긴 품번 우선), 품번이 없는 제품은 「맞춤 낱말」이 모두 들어 있을 때만. 서버는 고치지 않는다.
  var PROD = null, PBASE = window.JJ_PROD_BASE || '/';
  function prodLoad() { if (PROD) return; PROD = []; try { fetch(PBASE + 'assets/products/catalog.json').then(function (r) { return r.ok ? r.json() : []; }).then(function (j) { PROD = Array.isArray(j) ? j : []; if (D) draw(); }, function () {}); } catch (_e) {} }
  function pnorm(x) { return String(x || '').toUpperCase().replace(/[\s\-_·.,()/]/g, ''); }
  function prodOf(text) {
    if (!PROD || !PROD.length || !text) return null; var T = pnorm(text), best = null, sc = 0;
    PROD.forEach(function (p) {
      var v = 0, pn = pnorm(p.품번), ws = p['맞춤 낱말'] || [];
      if (pn.length >= 4 && T.indexOf(pn) >= 0) v = 1000 + pn.length;
      else if (!pn && ws.length && ws.every(function (w) { return T.indexOf(pnorm(w)) >= 0; })) v = 10 + ws.join('').length;
      if (v > sc) { sc = v; best = p; }
    });
    return best && (best.사진 || best['공식 사진 주소']) ? best : null;
  }
  function inName(nm, p) { var N = pnorm(nm); return N.indexOf(pnorm(p.브랜드)) >= 0 && (p.품번 ? N.indexOf(pnorm(p.품번)) >= 0 : (p['맞춤 낱말'] || []).every(function (w) { return N.indexOf(pnorm(w)) >= 0; })); }
  function prodSrc(p) { return p.사진 ? PBASE + p.사진 : p['공식 사진 주소']; }
  function phBtn(p) { var nm = p.브랜드 + ' ' + p.제품명 + (p.품번 ? ' ' + p.품번 : ''); return '<button type="button" class="jpt-ph" data-ph="' + esc(p.키) + '" aria-label="' + esc(nm + ' 사진 크게 보기') + '"><img src="' + esc(prodSrc(p)) + '" alt="' + esc(nm + ' 사진') + '" loading="lazy" decoding="async" referrerpolicy="no-referrer" width="56" height="56"' + (p.사진 && p['공식 사진 주소'] ? ' data-f="' + esc(p['공식 사진 주소']) + '" onerror="if(this.dataset.f){this.src=this.dataset.f;this.removeAttribute(\'data-f\')}"' : '') + '></button>'; }
  function zoom(key) {
    var p = (PROD || []).filter(function (x) { return x.키 === key; })[0]; if (!p) return;
    var back = document.activeElement, box = document.createElement('div'), nm = p.브랜드 + ' ' + p.제품명 + (p.품번 ? ' ' + p.품번 : '');
    box.className = 'jpt-zm'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', nm + ' 사진');
    var host = ''; try { host = new URL(p['출처 주소']).hostname.replace(/^www\./, ''); } catch (_e) {}
    box.innerHTML = '<figure><img src="' + esc(prodSrc(p)) + '" alt="' + esc(nm + ' 사진') + '" referrerpolicy="no-referrer"><figcaption><b>' + esc(nm) + '</b>' + (p.비고 ? esc(p.비고) + '<br>' : '') + '출처 ' + esc(host || p['출처 주소'] || '') + ' (제조사 공식)</figcaption></figure><button type="button">닫기</button>';
    var close = function () { box.remove(); document.removeEventListener('keydown', key2); if (back && back.focus) back.focus(); };
    var key2 = function (e) { if (e.key === 'Escape') close(); };
    box.addEventListener('click', function (e) { if (e.target === box || e.target.tagName === 'BUTTON') close(); });
    document.addEventListener('keydown', key2); document.body.appendChild(box); box.querySelector('button').focus();
  }
  var I = {
    model: '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/></svg>',
    cam: '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>',
    file: '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21.4 11.1 12.2 20.3a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/></svg>',
    ask: '<svg viewBox="0 0 24 24" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9 9 0 0 1-3.9-.9L3 20.5l1.4-4.2A8 8 0 0 1 3 11.5 8.4 8.4 0 0 1 12 3a8.4 8.4 0 0 1 9 8.5z"/></svg>'
  };
  var STYLE = '.ak{font-family:var(--jjf,"IBM Plex Sans KR",sans-serif);color:var(--jj-ink,#1C1F1B)}' +
    '.ak .ak-lead{font-size:var(--jj-fs-sm,15px);color:var(--jj-pencil,#5F645B);line-height:1.75;margin:0 0 14px}' +
    '.ak .ak-sum{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid var(--jj-ink,#1C1F1B);border-bottom:1px solid var(--jj-rule,#DCDFD8);margin:0 0 18px}.ak .ak-sum div{padding:10px 4px;text-align:center}.ak .ak-sum div+div{border-left:1px solid var(--jj-rule,#DCDFD8)}.ak .ak-sum b{display:block;font-size:var(--jj-fs-xl,28px);line-height:1.3}.ak .ak-sum small{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B)}' +
    '.ak details.ak-t{border-top:1px solid var(--jj-rule,#DCDFD8)}.ak details.ak-t:last-of-type{border-bottom:1px solid var(--jj-rule,#DCDFD8)}.ak details.ak-t>summary{list-style:none;display:flex;align-items:baseline;gap:10px;padding:15px 2px;cursor:pointer}.ak details.ak-t>summary::-webkit-details-marker{display:none}' +
    '.ak .ak-tn{font-size:var(--jj-fs-sm,15px);font-weight:700;flex:1}.ak .ak-tc{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B)}.ak .ak-tc.on{color:var(--jj-g,#1F5E2E);font-weight:700}.ak .ak-ar{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B)}' +
    '.ak .ak-b{padding:0 2px 18px}' +
    '.ak .ak-i{padding:12px 0;border-bottom:1px dashed var(--jj-rule,#DCDFD8);font-size:var(--jj-fs-sm,15px);line-height:1.7}.ak .ak-i:first-child{padding-top:2px}.ak .ak-k{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B);display:flex;gap:8px;flex-wrap:wrap;margin-bottom:2px}.ak .ak-k .s{color:var(--jj-ink,#1C1F1B)}.ak .ak-sub{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B)}' +
    '.ak .ak-on{display:inline-block;font-size:var(--jj-fs-xs,13px);color:var(--jj-ink,#1C1F1B);border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px;padding:0 6px;margin:0 4px 2px 0;line-height:1.7}' +
    '.ak .ak-re{margin:8px 0 0;padding:8px 12px;border-left:3px solid var(--jj-ink,#1C1F1B);background:var(--jj-wash,#F6F7F4);font-size:var(--jj-fs-sm,15px);line-height:1.7}' +
    '.ak .ak-th{display:flex;flex-wrap:wrap;gap:6px;margin-top:4px}.ak .ak-th a{display:block}.ak .ak-th img{display:block;width:84px;height:84px;object-fit:cover;border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px}.ak .ak-th .pdf{display:flex;align-items:center;justify-content:center;width:84px;height:84px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px;font-size:var(--jj-fs-xs,13px);color:var(--jj-g,#1F5E2E);text-decoration:none}' +
    '.ak .ak-ed{background:none;border:0;padding:0;font:inherit;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B);text-decoration:underline;cursor:pointer;margin-right:12px;min-height:44px}' +
    '.ak .ak-lh{display:flex;justify-content:space-between;align-items:baseline;margin:16px 0 4px;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B)}.ak .ak-lh button{background:none;border:0;font:inherit;font-size:var(--jj-fs-xs,13px);color:var(--jj-ink,#1C1F1B);text-decoration:underline;cursor:pointer;padding:6px 0;min-height:44px}' +
    '.ak .ak-ln{display:grid;grid-template-columns:28px 1fr auto;gap:0 10px;align-items:start;width:100%;text-align:left;background:none;border:0;border-top:1px solid var(--jj-grid,#EDEFEA);padding:8px 2px;font:inherit;color:inherit;cursor:pointer;min-height:44px;box-sizing:border-box}.ak .ak-ln:disabled{cursor:default}' +
    '.ak .ak-cb{width:22px;height:22px;border:1.5px solid var(--jj-pencil-2,#9AA095);border-radius:4px;margin-top:2px;display:flex;align-items:center;justify-content:center;color:var(--jj-paper,#fff)}.ak .ak-ln.on .ak-cb{background:var(--jj-g,#1F5E2E);border-color:var(--jj-g,#1F5E2E)}.ak .ak-ln.on{background:var(--jj-gl,#F3F6F1)}' +
    '.ak .ak-ln b{display:block;font-size:var(--jj-fs-sm,15px);font-weight:500;line-height:1.45}.ak .ak-ln small{display:block;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B);line-height:1.5}.ak .ak-ln .r{font-size:var(--jj-fs-xs,13px);white-space:nowrap;text-align:right}.ak .ak-ln .m{color:var(--jj-ink,#1C1F1B);font-weight:600}' +
    '.ak .ak-hint{font-size:var(--jj-fs-xs,13px);margin:12px 0 8px;color:var(--jj-ink,#1C1F1B)}.ak .ak-hint b{color:var(--jj-ink,#1C1F1B)}' +
    '.ak .ak-acts{display:grid;grid-template-columns:1fr 1fr;gap:8px}.ak .ak-vh{position:absolute;width:1px;height:1px;opacity:0;overflow:hidden;pointer-events:none}.ak .ak-acts .ak-ab{position:relative;box-sizing:border-box;height:50px;border:1px solid var(--jj-rule,#DCDFD8);background:var(--jj-paper,#fff);border-radius:4px;font:inherit;font-size:var(--jj-fs-sm,15px);font-weight:600;color:var(--jj-ink,#1C1F1B);display:flex;align-items:center;justify-content:center;gap:7px;cursor:pointer}.ak .ak-acts .ak-ab svg{width:19px;height:19px;stroke:var(--jj-ink,#1C1F1B)}.ak .ak-acts button.on{border-color:var(--jj-g,#1F5E2E);color:var(--jj-g,#1F5E2E);background:var(--jj-gl,#F3F6F1)}' +
    '.ak .ak-chg{display:block;margin:12px 0 0;background:none;border:0;padding:6px 0;font:inherit;font-size:var(--jj-fs-sm,15px);color:var(--jj-ink,#1C1F1B);text-decoration:underline;text-underline-offset:3px;cursor:pointer;min-height:44px}' +
    '.ak .ak-f{margin:12px 0 0;padding:14px;border:1px solid var(--jj-g,#1F5E2E);border-radius:4px;background:var(--jj-paper,#fff)}.ak .ak-f label{display:block;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B);margin:0 0 4px}' +
    '.ak .ak-f input:not([type=file]):not([type=checkbox]),.ak .ak-f select,.ak .ak-f textarea{display:block;width:100%;min-width:0;height:48px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px;padding:0 12px;font:inherit;font-size:16px;background:var(--jj-paper,#fff);color:var(--jj-ink,#1C1F1B);margin-bottom:10px;box-sizing:border-box}.ak .ak-f textarea{height:88px;padding:10px 12px;line-height:1.6;resize:vertical}' +
    '.ak .ak-q{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px}.ak .ak-q button{min-height:44px;padding:0 12px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px;background:var(--jj-paper,#fff);font:inherit;font-size:var(--jj-fs-sm,15px);color:var(--jj-ink,#1C1F1B);cursor:pointer}' +
    '.ak .ak-fb{display:grid;grid-template-columns:1fr 2fr;gap:8px}.ak .ak-fb label{position:relative;margin:0;display:flex;align-items:center;justify-content:center;box-sizing:border-box}.ak .ak-fb button,.ak .ak-fb label{height:50px;border-radius:4px;font:inherit;font-size:var(--jj-fs-sm,15px);font-weight:700;cursor:pointer;border:1px solid var(--jj-rule,#DCDFD8);background:var(--jj-paper,#fff);color:var(--jj-ink,#1C1F1B)}.ak .ak-fb .pri{background:var(--jj-g,#1F5E2E);border-color:var(--jj-g,#1F5E2E);color:var(--jj-paper,#fff)}.ak .ak-fb button:disabled{opacity:.5}' +
    '.ak .ak-note{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B);line-height:1.65;margin:4px 0 10px}.ak .ak-msg{font-size:var(--jj-fs-xs,13px);margin-top:8px;color:var(--jj-ink,#1C1F1B);min-height:1px}.ak .ak-msg.err{color:var(--jj-red,#B3261E)}.ak .ak-up div{font-size:var(--jj-fs-xs,13px);padding:3px 0}' +
    '.ak .ak-mode{display:flex;align-items:center;gap:6px;border:1px solid var(--jj-ink,#1C1F1B);border-radius:4px;padding:6px 8px;margin:0 0 10px;font-size:var(--jj-fs-xs,13px)}.ak .ak-mode span{flex:1;font-weight:700}.ak .ak-mode button{min-height:44px;padding:0 10px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px;background:var(--jj-paper,#fff);font:inherit;font-size:var(--jj-fs-xs,13px);cursor:pointer;color:var(--jj-ink,#1C1F1B)}.ak .ak-mode button.on{background:var(--jj-ink,#1C1F1B);border-color:var(--jj-ink,#1C1F1B);color:var(--jj-paper,#fff)}' +
    '.ak .ak-sf{border-color:var(--jj-ink,#1C1F1B);margin-top:14px}' +
    '#akBar{position:fixed;left:0;right:0;bottom:0;z-index:40;background:var(--jj-paper,#fff);border-top:1px solid var(--jj-ink,#1C1F1B);padding:8px 12px calc(8px + env(safe-area-inset-bottom));box-sizing:border-box}#akBar .ak-bt{display:flex;justify-content:space-between;align-items:center;font-size:var(--jj-fs-xs,13px);margin-bottom:6px}#akBar .ak-bt button{background:none;border:0;font:inherit;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B);text-decoration:underline;padding:4px 0;cursor:pointer}#akBar .ak-bb{display:flex;gap:6px}#akBar .ak-bb label{position:relative;margin:0;display:flex;align-items:center;justify-content:center;box-sizing:border-box}#akBar .ak-bb button,#akBar .ak-bb label{flex:1;min-width:0;height:46px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px;background:var(--jj-paper,#fff);font:inherit;font-size:var(--jj-fs-sm,15px);font-weight:600;color:var(--jj-ink,#1C1F1B);cursor:pointer;padding:0 2px;white-space:nowrap}#akBar .ak-bb .pri{background:var(--jj-g,#1F5E2E);border-color:var(--jj-g,#1F5E2E);color:var(--jj-paper,#fff)}#akBar .ak-bb button:disabled{opacity:.45}' +
    '.ak .ak-ro{font-size:var(--jj-fs-xs,13px);background:var(--jj-wash,#F7F7F5);padding:9px 12px;border-radius:4px;margin-bottom:12px;line-height:1.6}' +
    '.ak details.ak-x{margin-top:20px}.ak details.ak-x>summary{font-size:var(--jj-fs-sm,15px);font-weight:600;cursor:pointer;padding:12px 0;min-height:44px;box-sizing:border-box}.ak .ak-ct{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 10px}.ak .ak-ct button{min-height:44px;padding:0 12px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px;background:var(--jj-paper,#fff);font:inherit;font-size:var(--jj-fs-sm,15px);cursor:pointer}.ak .ak-ct button.on{border-color:var(--jj-g,#1F5E2E);color:var(--jj-g,#1F5E2E);font-weight:700}.ak .ak-log{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#5F645B);line-height:1.8}' +
    '.ak-qm{display:inline-block;margin-top:6px;font-size:var(--jj-fs-xs,13px);line-height:1.7;padding:0 7px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:4px;color:var(--jj-g,#1F5E2E);text-decoration:none;white-space:nowrap}.ak-qm.on{border-color:var(--jj-g,#1F5E2E);font-weight:700}' +
    // 2026-12-17 디자인 개편(대표 「디자인 및 시각화 너무 형편없어」): 글을 줄이고 숫자·막대로. 글자 크기 세 단계(13 · 15 · 28px)만, 숫자는 모두 자릿수 맞춤(tabular-nums).
    //   색은 assets/jj-tokens.css 의 토큰만(괄호 안은 토큰을 못 읽을 때 기본값) — 먹·연필·가는 선·옅은 바탕, 초록은 합계·바뀐 금액에만. 새 클래스는 모두 jpt- 접두어(.sum 등과 겹치지 않게).
    '.ak :focus-visible{outline:2px solid var(--jj-g,#1F5E2E);outline-offset:2px}' +
    '.ak .jpt-hd{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;margin:0 0 var(--jj-s3,12px);font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067)}.ak .jpt-hd b{color:var(--jj-ink,#1C1F1B);font-weight:600}' +
    // 맨 위 요약: 왼쪽 = 지금 공정 금액(큰 숫자) + 요청으로 바뀐 금액, 오른쪽 = 요청 처리 막대(반영·고객 뜻 따름·답만·확인 중)
    '.ak .jpt-k{display:grid;gap:var(--jj-s5,24px);padding:var(--jj-s5,24px) 0;margin:0 0 var(--jj-s6,32px);border-top:1px solid var(--jj-ink,#1C1F1B);border-bottom:1px solid var(--jj-rule,#DCDFD8)}' +
    '.ak .jpt-lb{display:block;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);line-height:1.5;margin:0 0 var(--jj-s1,4px)}' +
    '.ak .jpt-big{display:block;font-size:var(--jj-fs-xl,28px);font-weight:600;line-height:1.2;letter-spacing:-.4px;font-variant-numeric:tabular-nums}' +
    '.ak .jpt-dl{display:flex;justify-content:space-between;gap:12px;margin:var(--jj-s3,12px) 0 0;padding:var(--jj-s2,8px) 0 0;border-top:1px dashed var(--jj-rule,#DCDFD8);font-size:var(--jj-fs-sm,15px)}.ak .jpt-dl b{font-weight:600;font-variant-numeric:tabular-nums;color:var(--jj-g,#1F5E2E)}.ak .jpt-dl b.z{color:var(--jj-ink,#1C1F1B)}' +
    '.ak .jpt-seg{display:flex;gap:2px;height:12px;margin:var(--jj-s2,8px) 0 var(--jj-s3,12px)}.ak .jpt-seg i{display:block;min-width:6px;border-radius:2px}' +
    '.ak .jpt-s1{background:var(--jj-ink,#1C1F1B)}.ak .jpt-s2{background:var(--jj-ink-3,#4E534B)}.ak .jpt-s3{background:var(--jj-pencil-2,#8E9389)}.ak .jpt-s4{background:var(--jj-paper,#fff);box-shadow:inset 0 0 0 1px var(--jj-pencil,#6B7067)}' +
    '.ak .jpt-lg{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:var(--jj-s1,4px) var(--jj-s5,24px);font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067)}.ak .jpt-lg li{display:flex;align-items:center;gap:6px}.ak .jpt-lg i{flex:0 0 10px;height:10px;border-radius:2px}.ak .jpt-lg b{margin-left:2px;color:var(--jj-ink,#1C1F1B);font-weight:600;font-size:var(--jj-fs-sm,15px);font-variant-numeric:tabular-nums}' +
    '.ak .jpt-none{font-size:var(--jj-fs-sm,15px);color:var(--jj-pencil,#6B7067);margin:var(--jj-s2,8px) 0 0}' +
    '@media(min-width:640px){.ak .jpt-k{grid-template-columns:1fr 1fr;gap:0}.ak .jpt-k>div+div{border-left:1px solid var(--jj-rule,#DCDFD8);padding-left:var(--jj-s5,24px)}.ak .jpt-k>div:first-child{padding-right:var(--jj-s5,24px)}.ak .jpt-big{font-size:var(--jj-fs-2xl,34px)}}' +
    // 구역 제목 — 15px 굵게 + 오른쪽 숫자
    '.ak .jpt-h3{display:flex;justify-content:space-between;align-items:baseline;gap:12px;font-size:var(--jj-fs-lg,19px);font-weight:600;margin:0 0 var(--jj-s3,12px);padding:0 0 var(--jj-s2,8px);border-bottom:1px solid var(--jj-ink,#1C1F1B)}.ak .jpt-h3 span{font-size:var(--jj-fs-xs,13px);font-weight:400;color:var(--jj-pencil,#6B7067)}.ak .jpt-h3 span b{color:var(--jj-ink,#1C1F1B);font-weight:600;font-variant-numeric:tabular-nums}' +
    '.ak .jpt-sec{margin:0 0 var(--jj-s6,40px)}' +
    // 코디 메모: 답할 것 = 먹색 굵은 왼쪽 선 + 옅은 바탕, 답한 것 = 접힌 한 덩어리(연필색)
    '.ak .jpt-m{padding:var(--jj-s4,16px) var(--jj-s4,16px) var(--jj-s3,12px);margin:0 0 var(--jj-s3,12px);border-left:3px solid var(--jj-ink,#1C1F1B);background:var(--jj-wash,#F6F7F4);border-radius:0 var(--jj-radius,4px) var(--jj-radius,4px) 0}' +
    '.ak .jpt-m.done{background:none;border-left-color:var(--jj-rule,#DCDFD8);padding-top:var(--jj-s2,8px);padding-bottom:var(--jj-s2,8px)}.ak .jpt-m.done .jpt-mt{color:var(--jj-pencil,#6B7067)}' +
    '.ak .jpt-mk{display:flex;justify-content:space-between;align-items:baseline;gap:12px;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);margin:0 0 var(--jj-s1,4px)}.ak .jpt-mk b{color:var(--jj-ink,#1C1F1B);font-weight:600}.ak .jpt-mk i{font-style:normal;margin:0 5px;color:var(--jj-pencil-2,#8E9389)}.ak .jpt-mk time{font-variant-numeric:tabular-nums;white-space:nowrap}' +
    '.ak .jpt-mt{font-size:var(--jj-fs-sm,15px);line-height:1.8;white-space:pre-wrap;word-break:keep-all;overflow-wrap:anywhere;margin:0}' +
    '.ak .jpt-a{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;align-items:baseline;margin:var(--jj-s2,8px) 0 0;padding:var(--jj-s2,8px) 0 0;border-top:1px dashed var(--jj-rule,#DCDFD8);font-size:var(--jj-fs-sm,15px);line-height:1.7}.ak .jpt-a>span{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);white-space:nowrap}.ak .jpt-a b{font-weight:600}' +
    '.ak .jpt-lk{display:flex;flex-wrap:wrap;gap:0 var(--jj-s4,16px);margin:var(--jj-s1,4px) 0 0}.ak .jpt-lk button{min-height:44px;background:none;border:0;padding:0;font:inherit;font-size:var(--jj-fs-xs,13px);color:var(--jj-ink,#1C1F1B);text-decoration:underline;text-underline-offset:3px;cursor:pointer}' +
    '.ak .jpt-q{display:flex;flex-wrap:wrap;gap:var(--jj-s2,8px);margin:var(--jj-s3,12px) 0 0}.ak .jpt-q button{min-height:44px;padding:0 14px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:var(--jj-radius,4px);background:var(--jj-paper,#fff);font:inherit;font-size:var(--jj-fs-sm,15px);color:var(--jj-ink,#1C1F1B);cursor:pointer}.ak .jpt-q button[aria-pressed=true]{border-color:var(--jj-ink,#1C1F1B);box-shadow:inset 0 0 0 1px var(--jj-ink,#1C1F1B);font-weight:600}' +
    '.ak .jpt-f textarea{display:block;width:100%;box-sizing:border-box;min-height:88px;margin:var(--jj-s2,8px) 0 0;border:1px solid var(--jj-rule,#DCDFD8);border-radius:var(--jj-radius,4px);padding:10px 12px;font:inherit;font-size:16px;line-height:1.6;resize:vertical;color:var(--jj-ink,#1C1F1B);background:var(--jj-paper,#fff)}' +
    '.ak .jpt-f .jpt-go{display:block;width:100%;min-height:48px;margin-top:var(--jj-s2,8px);border:1px solid var(--jj-ink,#1C1F1B);border-radius:var(--jj-radius,4px);background:var(--jj-ink,#1C1F1B);color:var(--jj-paper,#fff);font:inherit;font-size:var(--jj-fs-sm,15px);font-weight:600;cursor:pointer}.ak .jpt-f .jpt-go:disabled{opacity:.55;cursor:default}.ak .jpt-f .jpt-go[hidden]{display:none}' +
    '.ak .jpt-msg{font-size:var(--jj-fs-xs,13px);color:var(--jj-g,#1F5E2E);margin-top:6px;min-height:1px}.ak .jpt-msg.err{color:var(--jj-red,#B42318)}' +
    // 요청과 결과: 줄마다 [요청 글 · 금액] / [어디 · 날짜 · 처리 표시 · 금액 막대(가운데 0, 왼쪽 줄어듦 · 오른쪽 늘어남)]
    '.ak ol.jpt-cl{list-style:none;margin:0;padding:0}.ak .jpt-cl>li{padding:var(--jj-s3,12px) 0;border-bottom:1px solid var(--jj-rule,#DCDFD8)}' +
    '.ak .jpt-pp{margin-top:4px;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);font-variant-numeric:tabular-nums}.ak .jpt-pp b{color:var(--jj-ink,#1C1F1B);font-weight:600}'+
    '.ak .jpt-r1,.ak .jpt-r2{display:flex;justify-content:space-between;align-items:center;gap:12px}.ak .jpt-r1 b{font-size:var(--jj-fs-sm,15px);font-weight:600;line-height:1.55;word-break:keep-all;overflow-wrap:anywhere}.ak .jpt-r2{margin-top:2px;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067)}.ak .jpt-r2 time{margin-left:8px;font-variant-numeric:tabular-nums}' +
    '.ak .jpt-amt{flex:0 0 auto;font-size:var(--jj-fs-sm,15px);font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}.ak .jpt-amt.z{font-weight:400;color:var(--jj-pencil,#6B7067)}' +
    '.ak .jpt-st{flex:0 0 auto;display:flex;align-items:center;gap:6px;white-space:nowrap;color:var(--jj-ink,#1C1F1B)}.ak .jpt-st i{width:10px;height:10px;border-radius:2px}' +
    '.ak .jpt-db{position:relative;flex:0 0 64px;height:8px;margin-left:10px}.ak .jpt-db:before{content:"";position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--jj-pencil-2,#8E9389)}.ak .jpt-db.z:before{display:none}.ak .jpt-db i{position:absolute;top:1px;height:6px;background:var(--jj-ink,#1C1F1B);border-radius:2px}.ak .jpt-db i.n{right:50%;margin-right:1px}.ak .jpt-db i.p{left:50%;margin-left:1px}' +
    '.ak .jpt-sum{display:flex;justify-content:space-between;align-items:baseline;padding:var(--jj-s3,12px) 0 0;border-top:1px solid var(--jj-ink,#1C1F1B);margin-top:-1px;font-size:var(--jj-fs-sm,15px);font-weight:600}.ak .jpt-sum b{color:var(--jj-g,#1F5E2E);font-variant-numeric:tabular-nums}' +
    '.ak .jpt-ed{display:grid;grid-template-columns:1fr 1fr 72px;gap:6px;margin-top:var(--jj-s2,8px)}.ak .jpt-ed select,.ak .jpt-ed input,.ak .jpt-ed button{min-width:0;box-sizing:border-box;height:44px;border:1px solid var(--jj-rule,#DCDFD8);border-radius:var(--jj-radius,4px);font:inherit;font-size:var(--jj-fs-xs,13px);padding:0 8px;background:var(--jj-paper,#fff);color:var(--jj-ink,#1C1F1B)}.ak .jpt-ed button{border-color:var(--jj-ink,#1C1F1B);cursor:pointer}' +
    '.ak .jpt-e{font-size:var(--jj-fs-sm,15px);color:var(--jj-pencil,#6B7067);line-height:1.7;padding:4px 0 2px}' +
    // 공정별 금액: 이름 · 금액 · 펼침 / 그 아래 전체 대비 몫 막대와 %
    '.ak .jpt-h3+details.ak-t{border-top:0}.ak .jpt-tr{flex:1;min-width:0;display:grid;grid-template-columns:1fr auto;gap:6px 12px;align-items:baseline}.ak .jpt-tr .ak-tn{flex:none}' +
    '.ak .jpt-tw{font-size:var(--jj-fs-sm,15px);font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}' +
    '.ak .jpt-tb{grid-column:1/-1;display:flex;align-items:center;gap:10px;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);font-variant-numeric:tabular-nums}.ak .jpt-tb s{position:relative;flex:1;height:4px;background:var(--jj-grid,#EEF0EB);border-radius:2px;text-decoration:none;overflow:hidden}.ak .jpt-tb s i{position:absolute;left:0;top:0;bottom:0;background:var(--jj-pencil-2,#8E9389);border-radius:2px}.ak .jpt-tb em{font-style:normal;min-width:34px;text-align:right}' +
    '.ak .jpt-tg{font-size:var(--jj-fs-xs,13px);font-weight:400;color:var(--jj-pencil,#6B7067);margin-left:10px;white-space:nowrap}.ak .jpt-tg b{color:var(--jj-ink,#1C1F1B);font-weight:600}.ak .jpt-tg.on b{color:var(--jj-g,#1F5E2E)}' +
    '.ak .jpt-cv{flex:0 0 20px;width:20px;height:20px;align-self:center;stroke:var(--jj-pencil,#6B7067);transition:transform .15s ease-out}.ak details[open]>summary .jpt-cv{transform:rotate(180deg)}' +
    '.ak .jpt-ln{display:inline-block;margin-left:8px;font-size:var(--jj-fs-xs,13px);font-weight:600;color:var(--jj-ink,#1C1F1B);border-bottom:1px solid var(--jj-ink,#1C1F1B);line-height:1.3}' +
    '.jpt-qd{font-family:var(--jjf,"IBM Plex Sans KR",sans-serif);font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);margin:0 0 10px}.jpt-qd b{color:var(--jj-ink,#1C1F1B)}' +
    // 2026-12-17 감독관 5건 · 대표 「공정별 금액 바둑판으로, 스크롤 최소」: 공정 타일(공사 순서 번호 · 이름 · 만 원 · 몫) — 누르면 그 줄 아래 전체 폭으로 항목이 펼쳐진다(한 번에 하나)
    '.ak .jpt-was{font-size:var(--jj-fs-sm,15px);color:var(--jj-pencil,#6B7067);font-variant-numeric:tabular-nums;margin:0 0 2px}.ak .jpt-was s{text-decoration:line-through}.ak .jpt-sub{display:flex;justify-content:space-between;gap:12px;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);margin-top:var(--jj-s1,4px)}.ak .jpt-sub b{color:var(--jj-ink,#1C1F1B);font-weight:600;font-variant-numeric:tabular-nums}' +
    '.ak .jpt-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-flow:row dense;gap:6px;margin:0 0 var(--jj-s5,24px)}@media(min-width:560px){.ak .jpt-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(min-width:760px){.ak .jpt-grid{grid-template-columns:repeat(4,minmax(0,1fr))}}' +
    '.ak .jpt-tile{position:relative;display:grid;grid-template-columns:auto 1fr;gap:0 6px;align-content:center;min-height:64px;padding:8px 10px 10px;box-sizing:border-box;text-align:left;background:var(--jj-paper,#fff);border:1px solid var(--jj-rule,#DCDFD8);border-radius:var(--jj-radius,4px);font:inherit;color:var(--jj-ink,#1C1F1B);cursor:pointer;overflow:hidden}' +
    '.ak .jpt-tile[aria-expanded=true]{border-color:var(--jj-ink,#1C1F1B);box-shadow:inset 0 0 0 1px var(--jj-ink,#1C1F1B)}' +
    '.ak .jpt-tile .no{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);font-variant-numeric:tabular-nums;line-height:1.6}.ak .jpt-tile .nm{font-size:var(--jj-fs-sm,15px);font-weight:600;line-height:1.45;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding-right:10px}' +
    '.ak .jpt-tile .am{grid-column:1/-1;display:flex;justify-content:space-between;align-items:baseline;gap:6px;font-size:var(--jj-fs-sm,15px);font-variant-numeric:tabular-nums;line-height:1.5}.ak .jpt-tile .am small{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067)}' +
    '.ak .jpt-tile .bar{position:absolute;left:0;bottom:0;height:3px;background:var(--jj-pencil-2,#8E9389)}.ak .jpt-tile .dot{position:absolute;top:9px;right:8px;width:7px;height:7px;border-radius:50%;background:var(--jj-ink,#1C1F1B)}' +
    '.ak .jpt-pn{grid-column:1/-1;border:1px solid var(--jj-ink,#1C1F1B);border-radius:var(--jj-radius,4px);padding:4px 12px 12px;background:var(--jj-paper,#fff);min-width:0}.ak .jpt-pn .ak-b{padding:0}.ak .jpt-pnh{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:var(--jj-fs-sm,15px);font-weight:600}.ak .jpt-pnh button{min-height:44px;min-width:44px;background:none;border:0;font:inherit;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);text-decoration:underline;cursor:pointer}' +
    // 제품 사진(정사각 56px, 모서리 4px, 가는 선) — 누르면 크게
    '.ak .jpt-row{display:flex;align-items:stretch;gap:8px;border-top:1px solid var(--jj-grid,#EEF0EB)}.ak .jpt-row .ak-ln{border-top:0;flex:1;min-width:0}.ak .jpt-ph{flex:0 0 56px;width:56px;height:56px;align-self:center;padding:0;border:1px solid var(--jj-rule,#DCDFD8);border-radius:var(--jj-radius,4px);background:var(--jj-paper,#fff);overflow:hidden;cursor:zoom-in}.ak .jpt-ph img{display:block;width:100%;height:100%;object-fit:contain}' +
    '.ak .jpt-ph0{flex:0 0 56px}.ak .jpt-pm{display:block;font-size:var(--jj-fs-xs,13px);color:var(--jj-ink,#1C1F1B);font-weight:500}' +
    '.jpt-zm{position:fixed;inset:0;z-index:60;background:rgba(28,31,27,.86);display:flex;flex-direction:column;align-items:center;justify-content:center;padding:16px;box-sizing:border-box;font-family:var(--jjf,"IBM Plex Sans KR",sans-serif)}.jpt-zm figure{margin:0;width:100%;max-width:640px;background:var(--jj-paper,#fff);border-radius:var(--jj-radius,4px);padding:12px;box-sizing:border-box}.jpt-zm img{display:block;width:100%;height:auto;max-height:70vh;object-fit:contain}.jpt-zm figcaption{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);line-height:1.6;margin-top:8px;word-break:break-all}.jpt-zm figcaption b{display:block;color:var(--jj-ink,#1C1F1B);font-size:var(--jj-fs-sm,15px);font-weight:600}.jpt-zm button{margin-top:10px;min-height:44px;padding:0 20px;border:1px solid var(--jj-paper,#fff);border-radius:var(--jj-radius,4px);background:none;color:var(--jj-paper,#fff);font:inherit;font-size:var(--jj-fs-sm,15px);cursor:pointer}' +
    // 메모 답: 한 줄 입력칸 + 오른쪽 보내기(메신저처럼) · 코디가 적은 선택지만 단추
    '.ak .jpt-in{display:flex;gap:6px;margin:var(--jj-s2,8px) 0 0}.ak .jpt-in input{flex:1;min-width:0;height:44px;box-sizing:border-box;border:1px solid var(--jj-rule,#DCDFD8);border-radius:var(--jj-radius,4px);padding:0 12px;font:inherit;font-size:16px;color:var(--jj-ink,#1C1F1B);background:var(--jj-paper,#fff)}.ak .jpt-in button{flex:0 0 auto;min-width:64px;height:44px;border:1px solid var(--jj-ink,#1C1F1B);border-radius:var(--jj-radius,4px);background:var(--jj-ink,#1C1F1B);color:var(--jj-paper,#fff);font:inherit;font-size:var(--jj-fs-sm,15px);font-weight:600;cursor:pointer}.ak .jpt-in button:disabled{background:var(--jj-paper,#fff);color:var(--jj-pencil-2,#8E9389);border-color:var(--jj-rule,#DCDFD8);cursor:default}' +
    '.ak .jpt-m.info{border-left-color:var(--jj-pencil-2,#8E9389);background:none}.ak .jpt-fy{font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);margin:var(--jj-s1,4px) 0 0}' +
    '.ak .jpt-more{display:block;width:100%;min-height:44px;margin:0;padding:0;background:none;border:0;border-bottom:1px solid var(--jj-rule,#DCDFD8);text-align:left;font:inherit;font-size:var(--jj-fs-xs,13px);color:var(--jj-pencil,#6B7067);cursor:pointer}.ak .jpt-more b{color:var(--jj-ink,#1C1F1B);font-weight:600;text-decoration:underline;text-underline-offset:3px}' +
    '.ak .jpt-amt.n{color:var(--jj-g,#1F5E2E)}.ak .jpt-amt.u{font-weight:400;color:var(--jj-pencil,#6B7067)}' +
    '.ak .jpt-opt{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:6px 0}.ak .jpt-opt input{height:44px;box-sizing:border-box;border:1px solid var(--jj-rule,#DCDFD8);border-radius:var(--jj-radius,4px);padding:0 10px;font:inherit;font-size:16px;min-width:0}.ak .jpt-chk,.ak .ak-f label.jpt-chk{display:flex;color:var(--jj-ink,#1C1F1B);align-items:center;gap:8px;min-height:44px;font-size:var(--jj-fs-xs,13px)}.ak .jpt-chk input{width:20px;height:20px;margin:0}' +
    '@media(prefers-reduced-motion:reduce){.ak .jpt-cv{transition:none}}' +
    '@media print{.ak-qm,.ak,#akBar,.jpt-qd,.jpt-zm{display:none!important}}';
  function css() { if (document.getElementById('akCss')) return; var s = document.createElement('style'); s.id = 'akCss'; s.textContent = STYLE; document.head.appendChild(s); }

  // ── 서버 ──
  function post(body) {
    if (DEMO) return Promise.resolve({ ok: false, err: '예시 화면에서는 저장되지 않습니다.' });
    body.k = k; if (Q) body.q = Q; if (RO) body.pv = 1;
    return fetch(FN, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(function (r) { return r.json(); });
  }
  // 2026-12-28 직원 미리보기: 승인 전 견적은 서버가 직원임을 확인해야 준다 — 콘솔 로그인(이 기기) 또는 미리보기 주소의 열쇠(pvk). 로그인이 끝났으면 고객 화면 그대로
  function staffHead() { return CAN_STAFF ? staffTok().then(function (x) { return { apikey: x.a, Authorization: 'Bearer ' + x.t }; }).catch(function () { return {}; }) : Promise.resolve({}); }
  window.JJStaffHead = staffHead;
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
  function whereHtml(t, it) { return t ? esc(t) + (it ? '<i aria-hidden="true">›</i>' + esc(it) : ' 전체') : '견적 전체'; }
  // 2026-12-17 대표 「네 좋아요·다른 것으로·빼 주세요·전화로 — 별로 필요 없다, 본질에 집중」: 공통 빠른 답 없음.
  //   메모 아래 한 줄 입력칸(오른쪽 보내기, 글을 적어야 켜짐) 하나. 코디가 선택지를 적은 메모만 그 단추를 입력칸 위에(누르면 바로 답).
  //   「답 필요 없음」으로 붙인 알림 메모는 입력칸 없이 내용만, 답할 것 숫자에서도 빠진다.
  function needsAns(m) { return !((m.자료 || {}).답불요); }
  var MEMO_OK = {}, FOLD = { memo: true, chg: true };   // 답 보낸 뒤 서버 문구 / 끝난 것 접기
  function memoHtml(m) {
    var A = answersOf(m.id), last = A[A.length - 1], ms = MEMO[m.id] || (MEMO[m.id] = {}), d = m.자료 || {}, info = !needsAns(m), open = !info && (!last || ms.again);
    var h = '<article class="jpt-m' + (info ? ' info' : last && !ms.again ? ' done' : '') + '" data-memo="' + m.id + '"><div class="jpt-mk"><b>' + whereHtml(m.공종, m.줄 != null ? m.항목 : '') + '</b><time>' + when(m.시각) + '</time></div><p class="jpt-mt">' + esc(d.글 || '') + '</p>';
    A.forEach(function (a) { h += '<div class="jpt-a"><span>' + (staffOn() ? '고객 답' : '내 답') + '</span><b>' + esc((a.자료 || {}).글 || '') + '</b></div>'; });
    if (info) h += '<p class="jpt-fy">알려 드리는 메모입니다. 답하지 않으셔도 됩니다.</p>';
    var links = [];
    if (open && !staffOn()) {
      var O = (d.선택지 || []).slice(0, 4), txt = ms.v || '';
      h += '<div class="jpt-f">' + (O.length ? '<div class="jpt-q" role="group" aria-label="코디가 드린 선택지">' + O.map(function (q) { return '<button type="button" data-memo-pick="' + esc(q) + '">' + esc(q) + '</button>'; }).join('') + '</div>' : '') +
        '<div class="jpt-in"><input type="text" data-memo-x="' + m.id + '" maxlength="800" enterkeyhint="send" aria-label="코디 메모에 답하기" placeholder="' + (O.length ? '다른 답은 직접 적기' : '답을 적어 주세요') + '" value="' + esc(txt) + '"><button type="button" data-memo-send="' + m.id + '"' + (txt.trim() && !RO ? '' : ' disabled') + '>보내기</button></div>' +
        '<div class="jpt-msg" role="status">' + (RO ? (DEMO ? '예시' : '미리보기') + ' 화면이라 저장되지 않습니다.' : '') + '</div></div>';
    } else if (last && !staffOn() && !info) links.push('<button type="button" data-memo-again="' + m.id + '">다시 답하기</button>');
    A.forEach(function (a) { if (a.고칠수있음 && !RO) links.push('<button type="button" data-del="' + a.id + '">내 답 지우기</button>'); });
    if (m.공종) links.push('<button type="button" data-memo-go="' + esc(m.공종) + '"' + (m.줄 != null ? ' data-memo-ln="' + m.줄 + '"' : '') + '>견적에서 보기</button>');
    if (staffOn()) links.push('<button type="button" data-memo-del="' + m.id + '">떼기</button>');
    return h + (links.length ? '<div class="jpt-lk">' + links.join('') + '</div>' : '') + '</article>';
  }
  function postitOptsHtml(key) {   // 코디가 메모를 붙일 때: 선택지 0~4개 · 답 필요 없음 · 코디가 바꾼 금액
    return '<div class="jpt-opt">' + [1, 2, 3, 4].map(function (i) { return '<input data-po="' + key + '" data-po-i="' + i + '" maxlength="30" aria-label="선택지 ' + i + '" placeholder="선택지 ' + i + '">'; }).join('') + '</div>' +
      '<label class="jpt-chk"><input type="checkbox" data-po-no="' + key + '"> 답 필요 없음 (알림 — 고객 화면에 입력칸 없음)</label>' +
      '<div class="jpt-opt" style="grid-template-columns:1fr"><input data-po-amt="' + key + '" inputmode="numeric" aria-label="코디가 바꾼 금액" placeholder="코디가 바꾼 금액 (있으면, 예: -294000)"></div>';
  }
  function postitOpts(scope) {
    var o = { 선택지: [].map.call(scope.querySelectorAll('[data-po-i]'), function (x) { return x.value.trim(); }).filter(Boolean) };
    var no = scope.querySelector('[data-po-no]'), am = scope.querySelector('[data-po-amt]');
    if (no && no.checked) o.답불요 = true; if (am && am.value.trim()) o.금액차 = am.value.trim();
    return o;
  }
  function foldBtn(key, n) { return n ? '<button type="button" class="jpt-more" data-fold="' + key + '" aria-expanded="' + !FOLD[key] + '">' + (FOLD[key] ? '끝난 것 <b>' + n + '건 보기</b>' : '<b>끝난 것 접기</b>') + '</button>' : ''; }
  function memoSecHtml() {
    var L = memos().slice().sort(function (a, b) { return String(b.시각).localeCompare(String(a.시각)); });
    var todo = L.filter(function (m) { return needsAns(m) && !answersOf(m.id).length; }), done = L.filter(function (m) { return todo.indexOf(m) < 0; });
    if (!L.length && !staffOn()) return '';
    return '<section class="jpt-sec" id="jptMemo" aria-label="코디 메모"><div class="jpt-h3">코디 메모<span>' + (L.length ? (todo.length ? '답할 것 <b>' + todo.length + '</b>' : '모두 답함') + ' / ' + L.length : '아직 없음') + '</span></div>' + (MEMO_OK.last ? '<p class="jpt-msg" role="status">' + esc(MEMO_OK.last) + '</p>' : '') +
      todo.map(memoHtml).join('') + foldBtn('memo', done.length) + (FOLD.memo ? '' : done.map(memoHtml).join('')) +
      (staffOn() ? '<div class="jpt-f" data-memo-new="1"><textarea data-memo-nx="1" maxlength="800" rows="2" aria-label="견적 전체에 붙일 메모" placeholder="견적 전체에 붙일 메모 (고객이 이 자리에서 답합니다. 문자는 안 나감)">' + esc(MEMO.__new || '') + '</textarea>' + postitOptsHtml('page') + '<button type="button" class="jpt-go" data-memo-add="page">메모 붙이기</button><div class="jpt-msg" role="status"></div></div>' : '') + '</section>';
  }
  var OUTS = ['반영', '답만', '고객 뜻 따름'];
  var OUTL = { '답만': '답변 드림' };   // 보이는 말만 바꿈(저장 값은 「답만」)
  var STC = { '반영': 'jpt-s1', '고객 뜻 따름': 'jpt-s2', '답만': 'jpt-s3', '확인 중': 'jpt-s4', '코디 변경': 'jpt-s1' };
  function amtHtml(a) { return a == null ? '<span class="jpt-amt u">확인 중</span>' : '<span class="jpt-amt' + (a < 0 ? ' n' : a ? '' : ' z') + '">' + signed(a) + '</span>'; }
  function won(n) { return Math.round(Number(n) || 0).toLocaleString('ko-KR') + '원'; }
  function ppHtml(x) { return x.전 != null && x.후 != null ? '<div class="jpt-pp">견적 ' + (x.전 === x.후 ? '<b>' + won(x.후) + '</b> 그대로' : won(x.전) + ' → <b>' + won(x.후) + '</b>') + '</div>' : ''; }
  function chgRow(x) {
    var pr = x.종류 === 'model' ? prodOf(x.요청) : null;
    return '<li' + (pr ? ' class="jpt-row" style="border-top:0"' : '') + '>' + (pr ? phBtn(pr) + '<div style="flex:1;min-width:0">' : '') + '<div class="jpt-r1"><b>' + esc(String(x.요청 || '-').replace(/ → (.+) → /, ' $1 → ')) + (pr ? '<span class="jpt-pm">' + esc(pr.브랜드 + (pr.품번 ? ' · ' + pr.품번 : ' · ' + pr.제품명)) + '</span>' : '') + '</b>' + amtHtml(x.금액차) + '</div>' +
      '<div class="jpt-r2"><span>' + whereHtml(x.공종, x.항목).replace('<i aria-hidden="true">›</i>', ' › ') + '<time>' + when(x.시각).split(' ')[0] + '</time></span>' + (x.결과 === '확인 중' ? '' : '<span class="jpt-st"><i class="' + (STC[x.결과] || 'jpt-s4') + '" aria-hidden="true"></i>' + esc(OUTL[x.결과] || x.결과) + '</span>') + '</div>' + ppHtml(x) +
      (staffOn() && x.종류 !== 'postit' ? '<div class="jpt-ed"><select data-out="' + x.id + '" aria-label="결과"><option value="">결과 자동</option>' + OUTS.map(function (o) { return '<option value="' + o + '"' + (x.정함 && x.결과 === o ? ' selected' : '') + '>' + (OUTL[o] || o) + '</option>'; }).join('') + '</select>' +
        '<input data-amt="' + x.id + '" inputmode="numeric" aria-label="금액 변화" placeholder="' + (x.자동금액 != null ? '자동 ' + x.자동금액 : '예: -50000') + '" value="' + (x.정함 && x.금액차 ? x.금액차 : '') + '"><button type="button" data-out-save="' + x.id + '">저장</button></div>' : '') + (pr ? '</div>' : '') + '</li>';
  }
  function chgHtml() {
    var V = (D && D.변경) || { 줄: [], 합계: 0 }, L = V.줄 || [];
    if (!L.length) return '';
    var open = L.filter(function (x) { return x.결과 === '확인 중'; }), done = L.filter(function (x) { return x.결과 !== '확인 중'; });
    return '<section class="jpt-sec" id="jptChg" aria-label="요청과 결과"><div class="jpt-h3">요청과 결과<span>확인 중 <b>' + open.length + '</b> / ' + L.length + '건</span></div><ol class="jpt-cl">' + open.map(chgRow).join('') + '</ol>' +
      foldBtn('chg', done.length) + (FOLD.chg ? '' : '<ol class="jpt-cl">' + done.map(chgRow).join('') + '</ol>') +
      '<div class="jpt-sum"><span>바뀐 금액 합계</span>' + amtHtml(V.합계) + '</div></section>';
  }
  // 맨 위 큰 숫자 = 견적서와 같은 기준: 합계(부가세 별도) = 시공 + 코디 운영비 + 현장관리비. 「바뀌기 전 → 지금」(요청 반영 + 코디가 바꾼 금액)
  function headHtml() {
    if (D && D.견적준비중) return '<div class="jpt-hd"><span>견적 준비 중</span></div><p class="jpt-e">코디가 금액과 수량을 확인하고 있습니다. 확인이 끝나면 이 자리에 견적이 보입니다.</p>' + (RO && !DEMO && !D.직원확인 ? '<p class="jpt-e">직원이시면 이 기기에서 콘솔에 로그인한 뒤 다시 열어 주세요. 보내기 전 견적은 로그인한 기기에서만 보입니다.</p>' : '');   // 2026-12-28 보여 줄 견적이 없으면 0원 대신
    var Q = (D && D.견적) || null, M = (Q && Q.금액) || null, V = (D && D.변경) || { 줄: [], 합계: 0, 셈: {} }, n = (V.셈 || {}), L = (V.줄 || []).filter(function (x) { return x.결과 !== '코디 변경'; });
    var build = ((D && D.공종) || []).reduce(function (a, t) { return a + (Number(t.금액) || 0); }, 0), tot = M && M.합계 ? M.합계 : build, dv = Math.round(V.합계 || 0);
    var parts = [['반영', n.반영 || 0, 'jpt-s1'], ['고객 뜻 따름', n.따름 || 0, 'jpt-s2'], ['답변 드림', n.답만 || 0, 'jpt-s3'], ['확인 중', n.확인중 || 0, 'jpt-s4']];
    var label = '요청 ' + L.length + '건 중 ' + parts.filter(function (p) { return p[1]; }).map(function (p) { return p[0] + ' ' + p[1] + '건'; }).join(', ');
    return (Q ? '<div class="jpt-hd"><span>견적 ' + esc(Q.번호) + '</span>' + (D.승인전 ? '<b>보내기 전 견적 · 고객에게는 「견적 준비 중」으로 보입니다</b>' : Q.수정 ? '<b>' + esc(Q.수정) + ' 수정</b>' : '') + '</div>' : '') +
      '<div class="jpt-k"><div><span class="jpt-lb">' + (M && M.합계 ? (M.쿠폰 ? '쿠폰 전 합계 (부가세 별도)' : '합계 (부가세 별도)') : '공정 금액 합계') + '</span>' + (dv ? '<div class="jpt-was">바뀌기 전 <s>' + won(tot - dv) + '</s></div>' : '') + '<b class="jpt-big">' + won(tot) + '</b>' +
      '<div class="jpt-sub"><span>시공 금액</span><b>' + won(M && M.시공 ? M.시공 : build) + '</b></div>' + (M && (M.코디 || M.현장) ? '<div class="jpt-sub"><span>코디 운영비 · 현장관리비</span><b>' + won((M.코디 || 0) + (M.현장 || 0)) + '</b></div>' : '') +
      '<div class="jpt-dl"><span>바뀐 금액' + (n.코디 ? ' (코디 변경 ' + n.코디 + '건 포함)' : '') + '</span><b class="' + (dv < 0 ? '' : 'z') + '">' + signed(dv) + '</b></div></div>' +
      '<div><span class="jpt-lb">남기신 요청 ' + L.length + '건</span>' + (L.length ?
        '<div class="jpt-seg" role="img" aria-label="' + esc(label) + '">' + parts.filter(function (p) { return p[1]; }).map(function (p) { return '<i class="' + p[2] + '" style="flex:' + p[1] + '"></i>'; }).join('') + '</div>' +
        '<ul class="jpt-lg">' + parts.filter(function (p) { return p[1]; }).map(function (p) { return '<li><i class="' + p[2] + '" aria-hidden="true"></i>' + p[0] + '<b>' + p[1] + '</b></li>'; }).join('') + '</ul>'
        : '<p class="jpt-none">아직 없습니다. 아래 공정에서 항목을 골라 남기면 여기에 결과가 쌓입니다.</p>') + '</div></div>';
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
    var anyPh = T.항목.some(function (x) { return !!prodOf(x.이름 + ' ' + (x.규격 || '')); });   // 사진 있는 줄이 하나라도 있으면 금액 칸을 맞추려고 빈 자리를 둔다
    return '<div class="ak-lh"><span>항목 ' + T.항목.length + '개 — 골라서 문의</span>' + (ch ? '<button type="button" data-clear="1">고른 것 풀기</button>' : '') + '</div>' +
      T.항목.map(function (x) {
        var n = mineOnLine(x.줄), pr = prodOf(x.이름 + ' ' + (x.규격 || ''));
        var btn = '<button type="button" class="ak-ln' + (s.sel[x.줄] ? ' on' : '') + '" data-ln="' + x.줄 + '" aria-pressed="' + !!s.sel[x.줄] + '"><span class="ak-cb">' + (s.sel[x.줄] ? '&#10003;' : '') + '</span><span><b>' + esc(x.이름) + '</b><small>' + num(x.수량) + ' ' + esc(x.단위) + (n ? '<span class="m"> 문의함' + (n > 1 ? ' ' + n : '') + '</span>' : '') + (memoOnLine(x.줄) ? '<span class="jpt-ln">코디 메모</span>' : '') + '</small>' +
          (pr && !inName(x.이름, pr) ? '<span class="jpt-pm">' + esc(pr.브랜드 + (pr.품번 ? ' · ' + pr.품번 : ' · ' + pr.제품명)) + '</span>' : '') + '</span><span class="r">' + won(x.금액) + '</span></button>';
        return pr ? '<div class="jpt-row">' + btn + phBtn(pr) + '</div>' : anyPh ? '<div class="jpt-row">' + btn + '<span class="jpt-ph0" aria-hidden="true"></span></div>' : btn;
      }).join('');
  }
  function formHtml(t) {
    var s = st(t), v = s.v || {}, f = s.form, h = '<div class="ak-f" data-kind="' + f + '">';
    if (f === 'inquiry') h += '<div class="ak-q">' + QUICK.map(function (q) { return '<button type="button" data-quick="' + esc(q) + '">' + esc(q) + '</button>'; }).join('') + '</div><textarea data-n="글" maxlength="800" placeholder="궁금한 점이나 바라는 점을 적어 주세요">' + esc(v.글) + '</textarea>';
    if (f === 'model') h += '<label>원하는 제품</label><input data-n="모델" maxlength="120" placeholder="제품명이나 모델명 (예: 대림 CC-711)" value="' + esc(v.모델) + '"><input data-n="링크" type="url" inputmode="url" maxlength="500" placeholder="제품 링크 (있으면)" value="' + esc(v.링크) + '">';
    if (f === 'change') h += '<select data-n="요청">' + ((D && D.선택지 && D.선택지.변경) || ['수량 변경', '빼 주세요', '사양 변경', '기타']).map(function (o) { return '<option' + (v.요청 === o ? ' selected' : '') + '>' + esc(o) + '</option>'; }).join('') + '</select><input data-n="값" maxlength="60" placeholder="어떻게 바꿀까요 (예: 2개로, 작은방만)" value="' + esc(v.값) + '"><input data-n="메모" maxlength="800" placeholder="이유 (선택)" value="' + esc(v.메모) + '"><p class="ak-note">금액·수량은 코디가 확인한 뒤 수정 견적으로 다시 보내 드립니다.</p>';
    return h + '<div class="ak-fb"><button type="button" data-cancel="1">취소</button><button type="button" class="pri" data-save="1"' + (RO ? ' disabled' : '') + '>' + (RO ? '미리보기 — 저장 안 됨' : '남기기') + '</button></div><div class="ak-msg"></div></div>';
  }
  function staffForm(t, label) {   // 2026-12-17 「메모 붙이기」(고객이 답하는 포스트잇 — 선택지 0~4개 · 답 필요 없음) · 「안내로 남기기」(읽기만)
    return '<div class="ak-f ak-sf" data-kind="staff"><label>코디 · ' + label + '</label><textarea data-n="답" maxlength="1500" placeholder="고객 화면에 바로 보입니다 (문자는 안 나감)">' + esc(st(t).rv || '') + '</textarea>' + postitOptsHtml('t') + '<div class="ak-fb" style="grid-template-columns:1fr 1fr"><button type="button" class="pri" data-save="postit">메모 붙이기</button><button type="button" data-save="staff">안내로 남기기</button></div><div class="ak-msg"></div></div>';
  }
  // 2026-12-17 대표 「공정별 금액 바둑판으로 · 공정 순서대로 · 스크롤 최소」: 실제 공사 순서로 번호를 매긴 타일. 누르면 그 줄 아래 전체 폭으로 항목이 펼쳐진다(한 번에 하나).
  var ORDER = ['사전', '보양', '철거', '설비', '수전', '배관', '전기', '조명', '창호', '샷시', '목공', '문', '중문', '욕실', '타일', '방수', '도장', '필름', '도배', '바닥', '마루', '주방', '싱크', '가구', '마감', '청소'];
  function rank(t) { for (var i = 0; i < ORDER.length; i++) if (String(t).indexOf(ORDER[i]) === 0) return i; for (var j = 0; j < ORDER.length; j++) if (String(t).indexOf(ORDER[j]) >= 0) return j; return ORDER.length; }
  function tradesSorted() { return ((D && D.공종) || []).map(function (T, i) { return { T: T, i: i }; }).sort(function (a, b) { return rank(a.T.이름) - rank(b.T.이름) || a.i - b.i; }).map(function (x) { return x.T; }); }
  function openT() { var TT = (D && D.공종) || []; for (var i = 0; i < TT.length; i++) if (st(TT[i].이름).open) return TT[i].이름; return null; }
  function man(n) { n = Number(n) || 0; return n >= 10000 ? (Math.round(n / 10000)).toLocaleString('ko-KR') + '만' : n.toLocaleString('ko-KR') + '원'; }
  function tileHtml(T, no, tot) {
    var t = T.이름, on = st(t).open, pc = tot ? Math.round((Number(T.금액) || 0) / tot * 100) : 0;
    var all = itemsOfTrade(t).filter(function (x) { return x.종류 !== 'postit' && !isMemoAnswer(x); }), nm = memos().filter(function (m) { return m.공종 === t; }).length;
    var mark = nm || all.length, al = esc(no + '번 ' + t + ' ' + won(T.금액) + ', 전체의 ' + pc + '%' + (nm ? ', 코디 메모 ' + nm + '건' : '') + (all.length ? ', 문의 ' + all.length + '건' : ''));
    return '<button type="button" class="jpt-tile" data-tile="' + esc(t) + '" aria-expanded="' + on + '" aria-label="' + al + '"><span class="no">' + (no < 10 ? '0' : '') + no + '</span><span class="nm">' + esc(t) + '</span>' +
      '<span class="am"><b style="font-weight:600">' + man(T.금액) + '</b><small>' + pc + '%</small></span><i class="bar" style="width:' + pc + '%" aria-hidden="true"></i>' + (mark ? '<i class="dot" aria-hidden="true"></i>' : '') + '</button>';
  }
  function tradeHtml(T) {   // 펼친 공정(한 번에 하나): 타일 그 줄 아래 전체 폭
    var t = T.이름, s = st(t), nSel = selNos(t).length;
    var h = '<div class="ak-t jpt-pn" data-t="' + esc(t) + '" role="region" aria-label="' + esc(t) + ' 항목"><div class="jpt-pnh"><span>' + esc(t) + ' · ' + won(T.금액) + '</span><button type="button" data-tile="' + esc(t) + '">접기</button></div><div class="ak-b">';
    h += cards(t) + lineList(t);
    h += '<p class="ak-hint">' + (nSel ? '<b>고른 항목 ' + nSel + '개</b>에 남깁니다' : '항목을 안 고르면 <b>' + esc(t) + ' 전체</b>에 남깁니다') + '</p>';
    // 2026-12-14 대표 「사진 찍기, 올리기 미작동」: 입력칸을 label 로 감싸 직접 누르게 · 항목을 고르면 아래 막대만, 안 고르면 본문 단추만
    if (s.form) h += formHtml(t);
    else if (nSel) h += '<p class="ak-note">화면 아래 단추로 남겨 주세요.</p>';
    else h += '<div class="ak-acts"><button type="button" class="ak-ab" data-f="model">' + I.model + '원하는 제품</button>' + '<label class="ak-ab">' + I.cam + '사진 찍기<input type="file" class="ak-cam ak-vh" accept="image/*" capture="environment"></label>' + '<label class="ak-ab">' + I.file + '사진·PDF 올리기<input type="file" class="ak-file ak-vh" accept="image/*,application/pdf,.heic,.heif" multiple></label>' + '<button type="button" class="ak-ab" data-f="inquiry">' + I.ask + '문의 남기기</button></div>' +
      '<button type="button" class="ak-chg" data-f="change">금액·수량 변경 요청</button>';
    h += '<div class="ak-up"></div>' + (s.form ? '' : '<div class="ak-msg"></div>');
    if (staffOn()) h += staffForm(t, nSel ? '고른 항목 ' + nSel + '개에 답합니다' : esc(t) + ' 전체에 답합니다');
    return h + '</div></div>';
  }
  function gridHtml() {
    var TT = tradesSorted(), tot = TT.reduce(function (a, x) { return a + (Number(x.금액) || 0); }, 0), o = openT();
    return '<div class="jpt-grid">' + TT.map(function (T, i) { return tileHtml(T, i + 1, tot) + (o === T.이름 ? tradeHtml(T) : ''); }).join('') + '</div>';
  }
  function outsideHtml() {
    var s = st(''), all = itemsOfTrade('').filter(function (x) { return x.종류 !== 'postit' && !isMemoAnswer(x); });
    return '<details class="ak-x" data-t=""' + (s.open ? ' open' : '') + '><summary>견적에 없는 것 문의하기' + (all.length ? ' (' + all.length + ')' : '') + '</summary><div class="ak-b">' + cards('') +
      ('<div class="ak-f"><textarea data-n="글" maxlength="1500" placeholder="궁금한 점이나 바라는 점을 적어 주세요">' + esc((s.v || {}).글 || '') + '</textarea><div class="ak-fb"><label class="ak-ab">사진 붙이기<input type="file" class="ak-file ak-vh" accept="image/*,application/pdf,.heic,.heif" multiple></label><button type="button" class="pri" data-save="memo"' + (RO ? ' disabled' : '') + '>' + (RO ? '미리보기 — 저장 안 됨' : '남기기') + '</button></div><div class="ak-msg"></div></div><div class="ak-up"></div>') + (staffOn() ? staffForm('', '견적에 없는 문의에 답합니다') : '') + '</div></details>';
  }
  function infoHtml() {
    var v = (D && D.정보) || {}, ct = (D && D.선택지 && D.선택지.연락) || [];
    return '<details class="ak-x" data-info="1"' + (st('__info').open ? ' open' : '') + '><summary>연락 가능 시간 · 요청사항' + (v.연락가능시간 ? ' — ' + esc(v.연락가능시간) : '') + '</summary><div class="ak-f" style="border-color:var(--jj-rule,#DCDFD8)"><div class="ak-ct">' + ct.map(function (s) { return '<button type="button" data-ct="' + esc(s) + '"' + (v.연락가능시간 === s ? ' class="on"' : '') + (RO ? ' disabled' : '') + '>' + esc(s) + '</button>'; }).join('') + '</div>' +
      '<input class="akCm" maxlength="120" placeholder="예: 평일 7시 이후 전화" value="' + esc(v.연락메모) + '"' + (RO ? ' disabled' : '') + '><textarea class="akRq" maxlength="1500" placeholder="예: 반려견이 있어요, 주차는 지하 2층"' + (RO ? ' disabled' : '') + '>' + esc(v.요청사항) + '</textarea>' +
      (RO ? '' : '<div class="ak-fb" style="grid-template-columns:1fr"><button type="button" class="pri" data-info-save="1">저장</button></div>') + '<div class="ak-msg"></div></div></details>';
  }
  function logHtml() { var L = (D && D.이력) || []; return L.length ? '<details class="ak-x"><summary>남기고 고친 기록 ' + L.length + '건</summary><div class="ak-log">' + L.map(function (l) { return when(l.시각) + ' · ' + esc(l.누가) + ' ' + esc(l.한일) + (l.무엇 ? ' · ' + esc(l.무엇) : ''); }).join('<br>') + '</div></details>' : ''; }
  function progressHtml() {
    var h = (CAN_STAFF ? '<div class="ak-mode" data-mode-now="' + MODE + '"><span>' + (MODE === 'staff' ? '코디로 답하는 중' : '고객 화면으로 보는 중') + '</span><button type="button" data-mode="cust"' + (MODE === 'cust' ? ' class="on"' : '') + '>고객 화면</button><button type="button" data-mode="staff"' + (MODE === 'staff' ? ' class="on"' : '') + '>코디 답하기</button></div>' : '') +
      (RO ? '<div class="ak-ro">' + (DEMO ? '예시 화면입니다. 저장되지 않습니다.' : staffOn() ? '코디 칸이 붙은 화면입니다. 고객 단추는 저장되지 않습니다.' : '미리보기 화면입니다. 저장되지 않습니다.') + '</div>' : '') +
      headHtml() + memoSecHtml() + chgHtml();
    var TT = (D && D.공종) || [];
    if (D && D.견적준비중) return h + outsideHtml() + infoHtml() + logHtml();
    h += '<div class="jpt-h3">공정별 금액<span>' + (TT.length ? '공사 순서 · 눌러서 항목 보기' : '') + '</span></div>';
    if (!TT.length) h += '<p class="jpt-e">견적이 나가면 공정과 항목이 여기에 보입니다.</p>';
    return h + (TT.length ? gridHtml() : '') + outsideHtml() + infoHtml() + logHtml();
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

  function memoSync(mb) {   // 빠른 답을 고르거나 글을 적으면 「답 보내기」가 나타난다
    var mid = mb.getAttribute('data-memo'), ms = MEMO[mid] || {}, ta = mb.querySelector('[data-memo-x]'), go = mb.querySelector('[data-memo-send]');
    if (ta) ms.v = ta.value; if (go) go.hidden = !(ms.pick || (ms.v || '').trim());
  }
  function onInput(e) { var el = e.target; if (el && el.hasAttribute && el.hasAttribute('data-memo-x')) { (MEMO[el.getAttribute('data-memo-x')] = MEMO[el.getAttribute('data-memo-x')] || {}).v = el.value; var go = el.parentNode.querySelector('[data-memo-send]'); if (go) go.disabled = RO || !el.value.trim(); } }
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
    return (RO ? staffHead().then(function (H) { return fetch(FN, { method: 'POST', headers: Object.assign({ 'Content-Type': 'application/json' }, H), body: JSON.stringify({ op: 'get', k: k, q: Q || undefined, pv: 1, pvk: qs.get('pvk') || '' }) }).then(function (r) { return r.json(); }); }) : post({ op: 'get' })).then(function (j) { if (j && j.ok) { D = j; if (j.직원확인 === true && !window.JJStaffOK) { window.JJStaffOK = true; document.dispatchEvent(new CustomEvent('jj:staff')); } goto(); if (force || !typing()) draw(); } else if (!D) views.forEach(function (v) { if (v.body) v.body.innerHTML = '<p class="ak-lead">' + esc((j && j.err) || '지금 불러올 수 없습니다. 잠시 뒤 다시 열어 주세요.') + '</p>'; }); })
      .catch(function () { if (!D) views.forEach(function (v) { if (v.body) v.body.innerHTML = '<p class="ak-lead">인터넷 연결이 느리거나 끊겼습니다. 잠시 뒤 다시 열어 주세요.</p>'; }); });
  }
  function goto() { if (jumped || !GO_T || !D) return; jumped = true; ((D && D.공종) || []).forEach(function (T) { st(T.이름).open = false; }); var s = st(GO_T); s.open = true; LAST_T = GO_T; if (GO_LN) s.sel[GO_LN] = true; setTimeout(function () { var el = document.querySelector('.ak [data-t="' + CSS.escape(GO_T) + '"]'); if (el) el.scrollIntoView({ behavior: SMOOTH, block: 'start' }); }, 500); }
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

  // 메모 답 보내기(입력칸 글 또는 코디가 적은 선택지) — 보낸 뒤 서버 문구(「답을 남겼습니다…」)를 그 메모 아래에 남긴다
  function sendMemo(sid, tx, b) {
    var box = document.querySelector('.ak [data-memo="' + sid + '"]'), mm = function (t, e) { var m = box && box.querySelector('.jpt-msg'); if (m) { m.textContent = t; m.className = 'jpt-msg' + (e ? ' err' : ''); } };
    tx = String(tx || '').trim(); if (!tx) { mm('답을 적어 주세요.', true); return; }
    if (RO) { mm((DEMO ? '예시' : '미리보기') + ' 화면에서는 저장되지 않습니다.', true); return; }
    if (b) b.disabled = true; busy = true; mm('보내는 중');
    post({ op: 'answer', id: Number(sid), 글: tx }).then(function (j) { if (j && j.ok) { MEMO[sid] = {}; MEMO_OK[sid] = MEMO_OK.last = j.안내 || '답을 남겼습니다.'; busy = false; load(true); } else { if (b) b.disabled = false; busy = false; mm((j && j.err) || '남기지 못했습니다', true); } }, function () { if (b) b.disabled = false; busy = false; mm('인터넷 연결이 끊겼습니다. 적은 글은 그대로 있으니 다시 눌러 주세요.', true); });
  }
  function onKey(e) { var el = e.target; if (e.key === 'Enter' && !e.isComposing && el && el.hasAttribute && el.hasAttribute('data-memo-x')) { e.preventDefault(); var go = el.parentNode.querySelector('[data-memo-send]'); if (go && !go.disabled) go.click(); } }
  function onClick(e) {
    var b = e.target.closest ? e.target.closest('button') : null; if (!b || b.disabled) return;
    var det = b.closest('[data-t]'), t = det ? det.getAttribute('data-t') : null, s = t != null ? st(t) : null;
    // 2026-12-17 공정 타일(한 번에 하나) · 제품 사진 크게 · 끝난 것 접기/펴기
    if (b.hasAttribute('data-tile')) { var tt = b.getAttribute('data-tile'), was = st(tt).open; keep(); ((D && D.공종) || []).forEach(function (T) { st(T.이름).open = false; }); st(tt).open = !was; LAST_T = tt; draw();
      var nb2 = was ? document.querySelector('.ak [data-tile="' + CSS.escape(tt) + '"]') : detOf(tt); if (nb2) { if (!was) nb2.scrollIntoView({ behavior: SMOOTH, block: 'nearest' }); else nb2.focus(); } return; }
    if (b.hasAttribute('data-ph')) { zoom(b.getAttribute('data-ph')); return; }
    if (b.hasAttribute('data-fold')) { var fk = b.getAttribute('data-fold'); keep(); FOLD[fk] = !FOLD[fk]; draw(); var fb = document.querySelector('.ak [data-fold="' + fk + '"]'); if (fb) fb.focus(); return; }
    if (b.hasAttribute('data-memo-pick')) { var pm0 = b.closest('[data-memo]'); sendMemo(pm0.getAttribute('data-memo'), b.getAttribute('data-memo-pick'), b); return; }
    // 2026-12-17 포스트잇 메모 대화
    if (b.hasAttribute('data-memo-q')) { var mb = b.closest('[data-memo]'), mid = mb.getAttribute('data-memo'), ms = MEMO[mid] || (MEMO[mid] = {}), q0 = b.getAttribute('data-memo-q'); ms.pick = ms.pick === q0 ? '' : q0; [].forEach.call(mb.querySelectorAll('[data-memo-q]'), function (x) { x.setAttribute('aria-pressed', String(x.getAttribute('data-memo-q') === ms.pick)); }); memoSync(mb); return; }
    if (b.hasAttribute('data-memo-own')) { keep(); (MEMO[b.getAttribute('data-memo-own')] = MEMO[b.getAttribute('data-memo-own')] || {}).own = true; draw(); var ta1 = document.querySelector('.ak [data-memo-x="' + b.getAttribute('data-memo-own') + '"]'); if (ta1) ta1.focus(); return; }
    if (b.hasAttribute('data-memo-again')) { keep(); (MEMO[b.getAttribute('data-memo-again')] = MEMO[b.getAttribute('data-memo-again')] || {}).again = true; draw(); return; }
    if (b.hasAttribute('data-memo-go')) { var gt = b.getAttribute('data-memo-go'), gs = st(gt); ((D && D.공종) || []).forEach(function (T) { st(T.이름).open = false; }); gs.open = true; if (b.hasAttribute('data-memo-ln')) gs.sel[Number(b.getAttribute('data-memo-ln'))] = true; LAST_T = gt; keep(); draw(); var gd = detOf(gt); if (gd) gd.scrollIntoView({ behavior: SMOOTH, block: 'start' }); return; }
    if (b.hasAttribute('data-memo-send')) { var sid = b.getAttribute('data-memo-send'), inp = b.closest('[data-memo]').querySelector('[data-memo-x]'); sendMemo(sid, inp ? inp.value : '', b); return; }
    if (b.hasAttribute('data-memo-add')) {
      var nb = b.closest('.jpt-f'), nt = (nb.querySelector('[data-memo-nx]') || {}).value || '', nm2 = nb.querySelector('.jpt-msg');
      if (!nt.trim()) { nm2.textContent = '메모를 적어 주세요.'; nm2.className = 'jpt-msg err'; return; }
      b.disabled = true; nm2.textContent = '붙이는 중'; nm2.className = 'jpt-msg';
      staffCall('api_portalPostit', [D.의뢰ID, nt.trim(), null, '', postitOpts(nb)]).then(function () { MEMO.__new = ''; load(true); }, function (er) { b.disabled = false; nm2.textContent = er.message; nm2.className = 'jpt-msg err'; });
      return;
    }
    if (b.hasAttribute('data-memo-del')) { if (!confirm('이 메모를 뗄까요? 고객 답과 기록은 남습니다.')) return; b.disabled = true; staffCall('api_portalPostitDel', [Number(b.getAttribute('data-memo-del'))]).then(function () { load(true); }, function (er) { b.disabled = false; alert(er.message); }); return; }
    if (b.hasAttribute('data-out-save')) {
      var oid = b.getAttribute('data-out-save'), tr0 = b.closest('li'), sel0 = tr0.querySelector('[data-out]'), amt0 = tr0.querySelector('[data-amt]');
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
      var ok = function (text) { if (kind === 'staff' || kind === 'postit') s.rv = ''; else { s.form = ''; s.v = {}; } nos.forEach(function (n) { delete s.sel[n]; }); if (t) ((D && D.공종) || []).forEach(function (T) { st(T.이름).open = false; }); s.open = true; after(t, text); };   // 저장하는 사이 새로 고른 항목은 지우지 않는다
      var fail = function (text) { b.disabled = false; busy = false; msg(fm, text, true); };
      var net = function () { fail('인터넷 연결이 끊겼습니다. 적은 글은 그대로 있으니 다시 눌러 주세요.'); };
      if (kind === 'postit') { staffCall('api_portalPostit', [D.의뢰ID, v.글, nos.length ? { 견적: (D.견적 || {}).번호, 줄: nos[0] } : null, t, postitOpts(fm)]).then(function () { ok('메모를 붙였습니다.'); }, function (er) { fail(er.message); }); return; }
      if (kind === 'staff') { staffCall('api_portalReply', [D.의뢰ID, t, v.글, 0, nos.length ? { 견적: (D.견적 || {}).번호, 줄: nos[0] } : null]).then(function () { ok('남겼습니다.'); }, function (er) { fail(er.message); }); return; }
      post({ op: 'add', kind: kind, 공종: t, 줄들: nos, 줄: nos[0], 자료: v }).then(function (j) { if (j && j.ok) ok(j.안내 || '남겼습니다.'); else fail((j && j.err) || '남기지 못했습니다'); }, net);
    }
  }
  function onChange(e) { var el = e.target; if (el.classList && (el.classList.contains('ak-file') || el.classList.contains('ak-cam'))) { var det = el.closest('[data-t]'); upload(det.getAttribute('data-t'), el.files); el.value = ''; } }
  function onToggle(e) { var d = e.target; if (!d.matches) return; if (d.matches('[data-t]')) { var s = st(d.getAttribute('data-t')); s.open = d.open; var a = d.querySelector('.ak-ar'); if (a) a.textContent = d.open ? '접기' : '열기'; } if (d.matches('[data-info]')) st('__info').open = d.open; }
  function bind(el) { if (el.__akb) return; el.__akb = 1; el.addEventListener('click', onClick); el.addEventListener('change', onChange); el.addEventListener('input', onInput); el.addEventListener('keydown', onKey); el.addEventListener('toggle', onToggle, true); }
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
      if (!v) { var sec = document.createElement('section'); sec.className = 'card ak'; sec.id = 'ask'; sec.innerHTML = '<h2>견적과 요청</h2><div class="akb"><p class="ak-lead">불러오는 중입니다.</p></div>'; v = { kind: 'progress', el: sec, body: sec.querySelector('.akb') }; views.push(v); bind(sec); }
      if (slot && v.el.parentNode !== slot) slot.appendChild(v.el);
      prodLoad(); if (!D) load(true); else if (!typing()) draw();
      tick();
      if (location.hash === '#ask' && !GO_T && !window.__akJump) { window.__akJump = 1; setTimeout(function () { v.el.scrollIntoView({ behavior: SMOOTH }); }, 400); }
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
