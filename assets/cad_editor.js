/* 집지니 CAD 도면 편집기 (2026-11-11) — 콘솔 도면 편집기(2026-11-10 전면 개편)를 공개 쪽으로 옮긴 것
   화면 구성과 조작은 콘솔과 같다: 왼쪽 도구 띠 · 가운데 도면 · 오른쪽 작업지시/측정/도면. 공종 7개·기호 35가지·구분 4가지, 겹쳐 보기, 수량표, 작업지시서.
   2026-11-11 덧붙임(공개 쪽만): 기준선(t:'guide', o:'v'|'h' — 방 안 벽에서 벽까지, 기호·선이 붙는다) · 타공 기호(k:'core', dia 50~200, at 천장·벽·바닥) · 안내 줄을 도면 위가 아니라 위쪽 한 줄로.
   도형 자료(t·k·st·f·pts·x·y·x1…·note·name·h·mm·by)와 기호 정의는 콘솔과 같다 → 여기서 만든 도면을 콘솔에서 그대로 열 수 있다.
     덧붙인 칸(콘솔은 무시한다): grp = 한 줄로 놓은 기호 묶음, rot = 기호 방향(도), flip = 문 여는 쪽, kind·a0 = 분석이 준 공간 종류·넓이.
   뺀 것(콘솔 전용): 도면 보관함·여러 장 탭, 주소·단지명으로 도면 찾기, 그림 주소로 넣기, 의뢰 연결·실측 반영·고객 공개, 시공팀 링크·문자, 서버 호출 전부.
   바탕은 올린 원본이 아니라 JJPlanStyle 로 다시 그린 집지니 도면이다(원본 그림은 이 편집기에 들어오지 않는다).
   저장은 이 브라우저에만(localStorage). 바깥 꾸러미 없음. */
(function (root) {
  'use strict';
  var doc = document, $ = function (id) { return doc.getElementById(id); };
  var FONT = "'IBM Plex Sans KR',Pretendard,'Apple SD Gothic Neo','Malgun Gothic','Noto Sans KR',sans-serif";
  // 2026-11-14 싱크대 설계(assets/kitchen_plan.js)는 처음 쓸 때 불러온다
  var KBASE = ((doc.currentScript && doc.currentScript.src) || '').replace(/cad_editor\.js.*$/, '') || 'assets/';
  // 2026-12-28 도면 표식(assets/watermark.js): 편집 화면에는 넣지 않고, 그림·인쇄·피디에프·캐드 파일로 나갈 때는 늘 넣는다. 못 불러오면 내보내지 않는다
  var MK = function () { return root.JJMark ? Promise.resolve(root.JJMark) : (root.JJMarkP = root.JJMarkP || new Promise(function (ok, no) { var s = doc.createElement('script'); s.src = KBASE + 'watermark.js?v=20261228c'; s.onload = function () { root.JJMark ? ok(root.JJMark) : no(new Error('표식')); }; s.onerror = function () { root.JJMarkP = null; no(new Error('표식')); }; doc.head.appendChild(s); })); };
  function noMark() { toast('도면 표식을 불러오지 못해 내보내지 않았습니다. 인터넷 연결을 확인한 뒤 다시 눌러 주세요.'); }
  // 2026-12-14 딸린 꾸러미(도면 양식·캐드 입출력)를 편집기가 스스로 부른다 — 고객 페이지 「도면 고치기」처럼 끼워 쓰는 화면이 하나라도 빼먹으면 바탕 도면·배경 반전·피디에프·사진 저장이 통째로 죽었다
  function need(name, file, cb) { if (root[name]) { if (cb) cb(); return; } var id = 'jjeNeed_' + name, old = doc.getElementById(id); if (old) { old.addEventListener('load', function () { if (cb) cb(); }); return; } var sc = doc.createElement('script'); sc.id = id; sc.src = KBASE + file; sc.onload = function () { if (cb) cb(); }; sc.onerror = function () { sc.remove(); toast('도면 도구를 불러오지 못했습니다. 새로 고친 뒤 다시 열어 주세요.'); }; doc.head.appendChild(sc); }
  function kitLoad(cb) { if (!root.JJStd) { var st = doc.createElement('script'); st.src = KBASE + 'std_quote.js?v=20270102f'; st.onload = st.onerror = function () { root.JJStd = root.JJStd || { quote: null }; kitLoad(cb); }; doc.head.appendChild(st); return; } if (root.JJKitchen) return cb && cb(); var sc = doc.createElement('script'); sc.src = KBASE + 'kitchen_plan.js?v=20270102f'; sc.onload = function () { if (cb) cb(); }; doc.head.appendChild(sc); }
  // ── 콘솔과 같은 정의
  var TRADES = [['철거', '#b4232a'], ['창호', '#1f6f8b'], ['설비', '#0e7490'], ['전기', '#b45309'], ['목공', '#7c4a1e'], ['타일', '#4d7c0f'], ['도장', '#6d28d9'], ['도배', '#9d3f7a'], ['바닥', '#8a6a12'], ['가구', '#334155']];   // 공사 순서대로
  // 기호: [공종, 이름, 모양(p 점 · l 선 · a 구역), 줄임 글자]
  var SYMS = {
    dmA: ['철거', '철거 구역', 'a', '철거'], dmL: ['철거', '벽·턱 철거', 'l', '철거'], dmP: ['철거', '철거 품목', 'p', '철'],
    sash: ['창호', '샷시 교체', 'p', '샷'],
    pipe: ['설비', '배관 이설', 'l', '배관'], wt: ['설비', '수전(급수)', 'p', '수'], dr: ['설비', '배수구', 'p', '배'], trn: ['설비', '트렌치 유가', 'l', '트렌치'], gas: ['설비', '가스·보일러', 'p', '가'], core: ['설비', '타공', 'p', '타공'], hood: ['설비', '후드', 'p', '후'], duct: ['설비', '배기 덕트', 'l', '덕트'], wc: ['설비', '양변기', 'p', '변'], bs: ['설비', '세면대', 'p', '세'], tub: ['설비', '욕조·샤워 구역', 'a', '욕조'], glass: ['설비', '샤워부스 유리', 'l', '유리'], bcab: ['설비', '욕실장', 'p', '장'], smc: ['설비', '욕실 천장재', 'a', '천장재'],
    wire: ['전기', '배선', 'l', '배선'], db: ['전기', '분전반', 'p', '분'], sw: ['전기', '스위치', 'p', '스'], ol: ['전기', '콘센트', 'p', '콘'], od: ['전기', '전용 콘센트', 'p', '전'], nt: ['전기', '통신·방송', 'p', '통'], dl: ['전기', '매입등', 'p', '매'], cfan: ['전기', '실링팬', 'p', '팬'], cl: ['전기', '직부등(방등)', 'p', '직'], pd: ['전기', '펜던트', 'p', '펜'], ll: ['전기', '간접·줄조명', 'l', '간접'], fan: ['전기', '환풍기', 'p', '환'],
    ins: ['목공', '단열', 'l', '단열'], wallN: ['목공', '가벽 신설', 'l', '가벽'], ceil: ['목공', '천장 공사', 'a', '천장'], cbox: ['목공', '커튼박스', 'l', '커튼박스'], art: ['목공', '벽 마감·아트월', 'l', '벽 마감'], doorN: ['목공', '문·문틀', 'p', '문'], mold: ['목공', '몰딩', 'l', '몰딩'],
    wp: ['타일', '방수 구역', 'a', '방수'], zen: ['타일', '젠다이', 'l', '젠다이'], tileW: ['타일', '벽 타일', 'l', '벽 타일'], tileF: ['타일', '바닥 타일', 'a', '바닥 타일'], edge: ['타일', '모서리 마감', 'p', '모'], part: ['타일', '조적 파티션', 'l', '파티션'], thr: ['타일', '욕실 문턱', 'l', '문턱'],
    film: ['도장', '필름', 'p', '필'], paint: ['도장', '도장', 'l', '도장'],
    paper: ['도배', '도배 구역', 'a', '도배'],
    floor: ['바닥', '바닥재(장판·마루)', 'a', '바닥재'], base: ['바닥', '걸레받이', 'l', '걸레받이'],
    sink: ['가구', '싱크대·상판', 'l', '싱크대'], fur: ['가구', '붙박이·수납장', 'a', '수납장'], shoe: ['가구', '신발장', 'a', '신발장']
  };
  var ST = [['new', '신설'], ['keep', '유지'], ['move', '이설'], ['remove', '철거']];
  var RAIL = [['select', '선택', 'V', 'M5 3l13 8-6 1.6-2.4 6.4z'], ['hand', '화면 이동', 'H', 'M4 12h16M12 4v16M7.5 8.5L4 12l3.5 3.5M16.5 8.5L20 12l-3.5 3.5M8.5 7.5L12 4l3.5 3.5M8.5 16.5L12 20l3.5-3.5'], '재기',
    ['dim', '길이 재기', 'M', 'M3 12h18M3 7v10M21 7v10'], ['wall', '벽 사이', 'W', 'M4 4v16M20 4v16M7 12h10M9.5 9.5L7 12l2.5 2.5M14.5 9.5L17 12l-2.5 2.5'], ['scale', '척도', 'S', 'M3 16L16 3l5 5L8 21zM7.5 11.5l2 2M10.5 8.5l2 2M13.5 5.5l2 2'], '기준',
    ['guide', '기준선', 'B', 'M2 8h20M9 2v20M6.8 8a2.2 2.2 0 1 0 4.4 0a2.2 2.2 0 1 0-4.4 0'], '공간',
    ['room', '공간 그리기', 'R', 'M4 4h16v16H4zM4 13h9v7'], ['win', '창', 'N', 'M3 9.5h18v5H3zM12 9.5v5'], ['door', '문', 'D', 'M5 20V4h8v16M13 20a8 8 0 0 0 7-8'], '지시',
    ['wk', '작업 기호', 'G', 'M12 4.5a7.5 7.5 0 1 0 0 15a7.5 7.5 0 1 0 0-15zM4.5 12h15M12 4.5v15'], '표시',
    ['arrow', '화살표', 'A', 'M5 19L19 5M10 5h9v9'], ['rect', '사각형', 'Q', 'M4 6h16v12H4z'], ['poly', '다각형', 'Y', 'M12 3l8 6-3 10H7L4 9z'], ['circle', '원', 'C', 'M12 4a8 8 0 1 0 0 16a8 8 0 1 0 0-16z'], ['pen', '펜', 'P', 'M4 20l4-1L19.5 7.5l-3-3L5 16z'], ['text', '글자', 'T', 'M5 6h14M12 6v13'], ['erase', '지우개', 'E', 'M4 15.5L13 6.5l6 6-6.5 6.5H8zM12.5 19H20']];
  // 작업지시서·물량표 묶음 = 공사 순서. 넷째 칸은 정밀 의뢰서 공사 이름(대응표의 work) — 의뢰서와는 번호가 아니라 이 이름으로 맞춘다
  var CATS = [['1', '철거 · 사전준비', ['dmA', 'dmL', 'dmP'], ['preparation', 'demolition']], ['2', '창호', ['sash'], ['window']], ['3', '설비 · 전기', ['pipe', 'wt', 'dr', 'trn', 'gas', 'core', 'hood', 'duct', 'cfan', 'wire', 'db', 'sw', 'ol', 'od', 'nt', 'dl', 'cl', 'pd', 'll', 'fan'], ['plumbing', 'lighting', 'balcony']], ['4', '목공 · 단열', ['ins', 'wallN', 'ceil', 'cbox', 'art', 'doorN', 'mold'], ['carpentry']], ['5', '방수 · 타일', ['wp', 'zen', 'part', 'tileW', 'tileF', 'edge', 'thr'], ['tile']], ['6', '욕실', ['wc', 'bs', 'tub', 'glass', 'bcab', 'smc'], ['bathroom']],
    ['7', '필름', ['film'], ['film']], ['8', '도장', ['paint'], ['painting']], ['9', '도배', ['paper'], ['wallpaper']], ['10', '바닥', ['floor', 'base'], ['flooring']], ['11', '가구 · 현관', ['sink', 'fur', 'shoe'], ['sink', 'entrance']], ['12', '기타', [], ['etc']]];
  var LOOPK = /^(mold|base|paint|tileW|art)$/;
  function catOf(k) { for (var i = 0; i < CATS.length; i++) if (CATS[i][2].indexOf(k) >= 0) return i; return 11; }
  function tradeColor(tr) { var t = TRADES.filter(function (x) { return x[0] === tr; })[0]; return t ? t[1] : '#334155'; }
  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;'); }
  function R2(v) { return Math.round(v * 100) / 100; }
  function kindOf(nm) { nm = String(nm || ''); return /거실|가족실/.test(nm) ? '거실' : /욕실|화장실/.test(nm) ? '욕실' : /발코니|베란다|다용도/.test(nm) ? '발코니' : /실외기/.test(nm) ? '실외기실' : /주방|식당|부엌/.test(nm) ? '주방' : /현관/.test(nm) ? '현관' : /드레스|파우더|옷방/.test(nm) ? '드레스룸' : /방|침실|서재/.test(nm) ? '방' : '기타'; }

  // ── 상태
  var EL = null, OPT = {}, shapes = [], W = 1000, H = 700, PAD = 100, K = 2, D0 = 1000, SX = 0, SY = 0, SW = 1000, SH = 700, BG = null, base = {}, baseOk = true, planName = '우리 집';
  var tool = 'select', color = '#d8322e', draft = null, poly = null, scaleP1 = null, ptr = null, pts = {}, pinch = null, space = false;
  var lenA = null, lenDir = [1, 0], lenHov = null, unitU = 'cm';   // 숫자로 길이 정해 그리기의 첫 점·방향·손끝 자리, 화면 치수 단위(저장은 늘 mm) 2026-12-13
  try { if (localStorage.getItem('jj_cad_unit') === 'mm') unitU = 'mm'; } catch (e) {}
  var LDIR = { Right: [1, 0], Left: [-1, 0], Up: [0, -1], Down: [0, 1] };
  var V = { z: 1, x: 0, y: 0 }, sel = -1, hist = [], redoSt = [], pane = 'work', wk = { trade: '전기', k: 'dl', st: 'new', row: 6, whole: true, dia: 100, at: '천장' }, gd = { o: 'x', div: false, nv: 3, nh: 2, half: true, off: '', c: '#d11a2a' }, GCOL = [['#d11a2a', '빨강'], ['#1d5fd0', '파랑'], ['#15803d', '초록']];
  var MAP = null, mapState = '', ceilH = 2300, chk = {}, rqPick = {}, mdef = {};   // 물량: 의뢰서 대응표(data/takeoff-map.json) · 천장 높이(mm) · 도면에 찍지 않는 항목 표시 · 기호별로 고른 의뢰서 항목
  var allLen = false, focusOn = true, mute = false, hide = {}, nums = true, sheetMode = false, bgOn = false, bgT = 0, saveT = 0, LABELS = [], OBS = [], full = false, grpSeq = 1;
  try { var sv0 = JSON.parse(localStorage.getItem('jj_cad_layers') || 'null'); if (sv0) { hide = sv0.hide || {}; nums = sv0.nums !== false; } } catch (e) {}
  function laySave() { try { localStorage.setItem('jj_cad_layers', JSON.stringify({ hide: hide, nums: nums })); } catch (e) {} }
  function toast(m, type) { if (OPT.toast) OPT.toast(m, type); }
  var hintT = 0;
  function say(t, ms) { var el = $('jjeSay'); if (el) el.textContent = t || '도구를 고른 뒤 도면을 누릅니다. 놓은 것은 「선택」으로 눌러 옮기거나 고칩니다.'; var h = $('jjeHint'); if (h) { clearTimeout(hintT); h.textContent = t || ''; h.className = t ? 'on' : ''; if (t) hintT = setTimeout(function () { h.className = ''; }, ms || 4200); } }   /* 좁은 화면(640 이하)은 안내 줄 대신 도면 아래쪽에 4초 떴다 사라지는 한 줄(#jjeHint) — 기본 안내 글은 「사용법」에 있다 */
  // 2026-12-14 주석 크기: 도면을 작게 볼 때(휴대폰)도 기호·번호가 읽히게, 화면에서 한 칸이 UPX 픽셀보다 작아지지 않도록 키운다(크게 볼 때는 도면 크기 그대로, 내보내는 그림은 늘 도면 크기)
  var UPX = 12, UMAX = 1.5, ANPX = 22, uNow = 0;
  function U0() { return Math.max(8, D0 / 34); }
  function U() { var b = U0(); if (LODOFF || sheetMode || !V || !V.z || !EL) return b; return Math.max(b, Math.min(b * UMAX, UPX / V.z)); }
  // 꼬리표 단계: 화면에서 글자가 읽히지 않을 만큼 작으면(한 칸 < 20픽셀) 글 꼬리표는 접고 번호 동그라미만 — 가까이 가면 글이 나온다. 번호를 누르면 내용이 안내 줄에 뜬다
  var LODOFF = false; function lite() { if (LODOFF || sheetMode || !V || !V.z) return false; return U0() * V.z < 21; }   /* 한 칸이 21픽셀보다 작으면(대개 「맞춤」 화면) 묶음 표시 — 낱개 번호는 한 번 확대하면 나온다 */
  // 주석 축척(오토캐드 주석 축척과 같은 생각): 번호·꼬리표 글자는 화면에서 늘 읽히는 크기(한 칸 ANPX 픽셀)보다 작아지지 않는다. 기호 그림은 도면 크기를 따르되 너무 작아지지만 않게(UPX) — 멀리서 기호까지 키우면 서로 덮는다. 내보내는 그림·작업지시서는 늘 도면 크기 그대로
  function AU(u) { if (LODOFF || sheetMode || !V || !V.z || !EL) return u; return Math.max(u, ANPX / V.z); }
  // 같은 방에 놓인 같은 기호(종류·상태·규격·메모가 같은 것)는 한 묶음 — 멀리서는 묶음마다 꼬리표 하나(「10구 멀티 ×6」), 가까이서는 같은 글 꼬리표를 한 번만 적는다. 번호는 작업지시서와 맞아야 하므로 바꾸지 않는다
  var CLU = null, CLB = [], STRICT = false, GHOST = [], GH = false;
  function wkNote(q) { return q.k === 'core' ? 'Ø' + (q.dia || 100) + ' ' + (q.at || '벽') + (q.note ? ' · ' + q.note : '') : [mTag(q).trim(), String(q.note || '')].filter(Boolean).join(' · '); }
  function clusters(ok) { var M = new WeakMap(), by = {}, L = [], R = rooms(); shapes.forEach(function (q, i) { if (q.t !== 'wk' || q.f !== 'p' || !ok(q)) return; var rm = roomAt(q.x, q.y), nt = wkNote(q), key = (rm ? R.indexOf(rm) : -1) + '|' + q.k + '|' + (q.st || '') + '|' + (q.opt ? 1 : 0) + '|' + nt, C = by[key]; if (!C) { C = by[key] = { k: q.k, nt: nt, room: rm, qs: [], ids: [], rep: q }; L.push(C); } C.qs.push(q); C.ids.push(i); M.set(q, C); }); return { of: M, list: L }; }
  var TIP = null;
  function tipHide() { TIP = null; var t = $('jjeTip'); if (t) t.style.display = 'none'; }
  function tip(tx, x, y) { var w = $('jjeWrap'), t = $('jjeTip'); if (!w || !t) return; TIP = [tx, x, y]; t.textContent = tx; t.style.display = 'block'; var cv = $('jjeCv').getBoundingClientRect(), wr = w.getBoundingClientRect(), px = cv.left + (x - SX) * cv.width / SW - wr.left, py = cv.top + (y - SY) * cv.height / SH - wr.top, tw = t.offsetWidth, th = t.offsetHeight; t.style.left = Math.max(4, Math.min(wr.width - tw - 4, px - tw / 2)) + 'px'; t.style.top = (py - th - 14 < 4 ? Math.min(wr.height - th - 4, py + 16) : py - th - 14) + 'px'; }
  function wkInfo(i, N) { var q = shapes[i], S = SYMS[q.k] || ['', '표시'], rm = roomAt(q.f === 'p' ? q.x : centroid(q.pts)[0], q.f === 'p' ? q.y : centroid(q.pts)[1]), nt = q.f === 'p' ? wkNote(q) : String(q.note || ''); return (N.nos[i] ? N.nos[i] + '번 ' : '') + S[1] + (nt ? ' · ' + nt : '') + (rm && rm.name ? ' — ' + rm.name : ''); }
  // 2026-12-14 레이아웃 잠금(대표: 「지우개가 도면에 닿으니까 도면까지 지워져 버렸어. 도면 레이아웃은 지워지면 절대 안 되는 거 아니냐」)
  //   LOCK: 'off' 단독 편집기 · 'sheet' 공정 시트(벽·방·문·창·척도를 고르지도 옮기지도 지우지도 못함, 풀 수 없음) · 'base' 기본 도면(잠김, 「레이아웃 고치기」로만 풂) · 'edit' 기본 도면에서 레이아웃 고치는 중
  //   잠겨 있지 않아도 방·문·창·척도를 지울 때는 늘 한 번 묻고, 지우개는 방 안쪽을 눌러서는 방을 지우지 못한다(선에 닿아야 함)
  var LOCK = 'off';
  function isStruct(q) { return !!q && /^(room|win|door|scale)$/.test(q.t); }
  function locked() { return LOCK === 'sheet' || LOCK === 'base'; }
  function structName(q) { return q.t === 'room' ? '「' + (q.name || '공간') + '」 방' : q.t === 'win' ? '창' + (q.name ? ' 「' + q.name + '」' : '') : q.t === 'door' ? '문' + (q.name ? ' 「' + q.name + '」' : '') : '척도 막대'; }
  function structOk(q) { if (!isStruct(q)) return true; if (locked()) { toast(LOCK === 'sheet' ? '벽·방·문·창은 공정 시트에서 지울 수 없습니다. 「기본 도면」 탭에서 「레이아웃 고치기」를 켠 뒤에만 고칩니다.' : '벽·방·문·창은 잠겨 있습니다. 탭 줄 「메뉴」에서 「레이아웃 고치기」를 켠 뒤에만 고칩니다.'); return false; } return root.confirm(structName(q) + '을(를) 지울까요?\n도면 레이아웃이 바뀝니다. 「되돌리기」로 되살릴 수 있습니다.'); }
  function setLock(m) { var was = LOCK === 'sheet'; LOCK = /^(sheet|base|edit)$/.test(m) ? m : 'off'; if (was !== (LOCK === 'sheet')) { if (LOCK !== 'sheet') GHOST = []; if (shapes.length && root.JJPlanStyle) bgApply(); } if (locked()) { if (isStruct(shapes[sel])) sel = -1; if (/^(room|win|door|scale)$/.test(tool)) { tool = 'select'; poly = null; draft = null; } } var r = $('jjeRoot'); if (r) { r.classList.toggle('lk', locked()); r.classList.toggle('lk-sheet', LOCK === 'sheet'); r.classList.toggle('lk-edit', LOCK === 'edit'); } railDraw(); sheetsDraw(); propDraw(); redraw(); }

  // ── 자료 바꾸기: 분석 결과(방 다각형 목록) → 편집기 상태
  // 문 안전 시험: 문 가운데에서 벽에 수직으로 양쪽(600mm, 척도 모르면 문 길이의 0.7)을 본다. 한쪽이라도 어느 방에도 안 들면(집 밖) 거짓 —
  //   단 다른 쪽이 현관이면(현관문) 참. 창을 문으로 잘못 읽어 바깥벽에 문이 생기는 일을 막는다(사람이 떨어질 수 있음)
  function doorSafe(x1, y1, x2, y2, mm, sh) { var L = Math.hypot(x2 - x1, y2 - y1) || 1, ux = (x2 - x1) / L, uy = (y2 - y1) / L, mx = (x1 + x2) / 2, my = (y1 + y2) / 2, off = mm > 0 ? 600 / mm : L * 0.7;
    var at = function (x, y) { var k = null; sh.forEach(function (q) { if (q.t === 'room' && q.pts && inPoly([x, y], q.pts)) k = q.kind || kindOf(q.name); }); return k; };
    var a = at(mx - uy * off, my + ux * off), b = at(mx + uy * off, my - ux * off);
    if (a && b) return true; return (a === '현관' && !b) || (b === '현관' && !a); }
  function fromPlan(p) {
    var sh = [], xs = [], ys = [];
    (p.rooms || []).forEach(function (m) { if (!m.pts || m.pts.length < 3 || m.kind === '세대 밖') return; m.pts.forEach(function (q) { xs.push(q[0]); ys.push(q[1]); });
      var o = { t: 'room', c: '#4F6B2C', name: m.name || '공간', pts: m.pts.map(function (q) { return [Math.round(q[0]), Math.round(q[1])]; }), auto: true, kind: m.kind || kindOf(m.name) }; if (m.area) o.a0 = { area: m.area, w: m.w || 0, d: m.d || 0 }; sh.push(o); });
    if (!xs.length) return null;
    var Wd = p.W || Math.max.apply(null, xs) + Math.min.apply(null, xs), Ht = p.H || Math.max.apply(null, ys) + Math.min.apply(null, ys);
    // 2026-11-12 대표 지적 「주방 쪽 발코니에도 창이 분명히 있을 텐데 못 잡았다」: 발코니의 바깥쪽 벽은 거의 전부 샷시다(네이버 평면도 그렇게 그린다).
    //   학습 인식기가 일부만 잡은 경우가 많아, 발코니 바깥벽(바깥에 방이 없는 변, 1m 넘는 것)에 창이 절반도 안 걸려 있으면 양 끝 150mm 를 남기고 샷시를 채운다.
    if (p.mmpp > 0) { var RW = (p.rooms || []).filter(function (m) { return m.pts && m.pts.length >= 3 && m.kind !== '세대 밖'; }), W0 = (p.창 || []).slice(), off = 450 / p.mmpp, mg = 150 / p.mmpp;
      var anyIn = function (x, y) { return RW.some(function (m) { return inPoly([x, y], m.pts); }); };
      RW.forEach(function (m) { var k = m.kind || kindOf(m.name); if (k !== '발코니') return; var ct = centroid(m.pts), longE = 0; m.pts.forEach(function (A, e) { var B = m.pts[(e + 1) % m.pts.length]; longE = Math.max(longE, Math.hypot(B[0] - A[0], B[1] - A[1])); });
        for (var e = 0; e < m.pts.length; e++) { var A = m.pts[e], B = m.pts[(e + 1) % m.pts.length], hz = Math.abs(A[1] - B[1]) < 1, vt = Math.abs(A[0] - B[0]) < 1; if (!hz && !vt) continue; var L = hz ? Math.abs(B[0] - A[0]) : Math.abs(B[1] - A[1]); if (L * p.mmpp < 1000 || L < longE * 0.4) continue;   /* 발코니 옆 짧은 벽은 보통 막힌 벽 */
          var mx = (A[0] + B[0]) / 2, my = (A[1] + B[1]) / 2, sx = hz ? 0 : (mx > ct[0] ? 1 : -1), sy = hz ? (my > ct[1] ? 1 : -1) : 0; if (anyIn(mx + sx * off, my + sy * off)) continue;   // 바깥쪽에 방이 있으면 안쪽 벽
          var lo = hz ? Math.min(A[0], B[0]) : Math.min(A[1], B[1]), hi = lo + L, cov = 0;
          W0.forEach(function (w) { var wh = Math.abs(w.y2 - w.y1) < Math.abs(w.x2 - w.x1); if (wh !== hz) return; var wc = hz ? (w.y1 + w.y2) / 2 : (w.x1 + w.x2) / 2; if (Math.abs(wc - (hz ? A[1] : A[0])) > off) return; var a = Math.max(lo, Math.min(hz ? w.x1 : w.y1, hz ? w.x2 : w.y2)), b = Math.min(hi, Math.max(hz ? w.x1 : w.y1, hz ? w.x2 : w.y2)); if (b > a) cov += b - a; });
          if (cov >= L * 0.5) continue; W0 = W0.filter(function (w) { var wh = Math.abs(w.y2 - w.y1) < Math.abs(w.x2 - w.x1); if (wh !== hz) return true; var wc = hz ? (w.y1 + w.y2) / 2 : (w.x1 + w.x2) / 2; if (Math.abs(wc - (hz ? A[1] : A[0])) > off) return true; var a = Math.min(hz ? w.x1 : w.y1, hz ? w.x2 : w.y2), b = Math.max(hz ? w.x1 : w.y1, hz ? w.x2 : w.y2); return b < lo || a > hi; });   /* 같은 변에 조금만 잡힌 창은 지우고 하나로 */
          W0.push(hz ? { x1: lo + mg, y1: A[1], x2: hi - mg, y2: A[1], 종류: '발코니 샷시', w_m: Math.round((L - 2 * mg) * p.mmpp / 10) / 100, h_mm: 2300, 안: '' } : { x1: A[0], y1: lo + mg, x2: A[0], y2: hi - mg, 종류: '발코니 샷시', w_m: Math.round((L - 2 * mg) * p.mmpp / 10) / 100, h_mm: 2300, 안: '' }); } });
      // 2026-11-12 대표 지시 「발코니와 방이 맞닿는 곳에 샷시나 문이 없다 · 1,000mm 미만 창은 모두 문으로(발코니)」
      var kindAt = function (x, y) { var k = null; RW.forEach(function (m) { if (inPoly([x, y], m.pts)) k = m.kind || kindOf(m.name); }); return k; }, tolS = 320 / p.mmpp, DX = [];
      var sides = function (w) { var L = Math.hypot(w.x2 - w.x1, w.y2 - w.y1) || 1, nx = -(w.y2 - w.y1) / L, ny = (w.x2 - w.x1) / L, mx = (w.x1 + w.x2) / 2, my = (w.y1 + w.y2) / 2; return [kindAt(mx + nx * off, my + ny * off), kindAt(mx - nx * off, my - ny * off)]; };
      var balRoom = function (ks) { return (ks[0] === '발코니' && ks[1] && ks[1] !== '발코니') || (ks[1] === '발코니' && ks[0] && ks[0] !== '발코니'); };
      W0 = W0.filter(function (w) { var ks = sides(w), Lm = Math.hypot(w.x2 - w.x1, w.y2 - w.y1) * p.mmpp; if (balRoom(ks) && Lm < 1000) { var bs = ks[0] === '발코니' ? 1 : -1, L = Math.hypot(w.x2 - w.x1, w.y2 - w.y1) || 1, nx = -(w.y2 - w.y1) / L, ny = (w.x2 - w.x1) / L; DX.push({ x1: w.x1, y1: w.y1, x2: w.x2, y2: w.y2, cx: (w.x1 + w.x2) / 2 + nx * bs * off, cy: (w.y1 + w.y2) / 2 + ny * bs * off }); return false; } if (ks[0] && ks[1]) w.inner = true; return true; });
      // 방·거실·주방과 발코니가 맞닿은 벽에 창도 문도 없으면: 맞닿은 길이가 1m 넘으면 분합창(양 끝 150mm 남김), 그보다 짧으면 문
      RW.forEach(function (m) { var k = m.kind || kindOf(m.name); if (k === '발코니' || k === '욕실' || k === '피트' || k === '현관') return;
        RW.forEach(function (b) { if ((b.kind || kindOf(b.name)) !== '발코니') return;
          for (var e = 0; e < m.pts.length; e++) { var A = m.pts[e], B = m.pts[(e + 1) % m.pts.length], hz = Math.abs(A[1] - B[1]) < 1, vt = Math.abs(A[0] - B[0]) < 1; if (!hz && !vt) continue;
            for (var f = 0; f < b.pts.length; f++) { var C = b.pts[f], E = b.pts[(f + 1) % b.pts.length]; if (hz ? Math.abs(C[1] - E[1]) >= 1 : Math.abs(C[0] - E[0]) >= 1) continue; if (Math.abs(hz ? C[1] - A[1] : C[0] - A[0]) > tolS * 1.6) continue;
              var lo = Math.max(Math.min(hz ? A[0] : A[1], hz ? B[0] : B[1]), Math.min(hz ? C[0] : C[1], hz ? E[0] : E[1])), hi = Math.min(Math.max(hz ? A[0] : A[1], hz ? B[0] : B[1]), Math.max(hz ? C[0] : C[1], hz ? E[0] : E[1])); if ((hi - lo) * p.mmpp < 600) continue;
              var cc = hz ? (A[1] + C[1]) / 2 : (A[0] + C[0]) / 2, cov = 0; W0.concat(DX, p.문 || []).forEach(function (w) { var wh = Math.abs(w.y2 - w.y1) < Math.abs(w.x2 - w.x1); if (wh !== hz) return; if (Math.abs((hz ? (w.y1 + w.y2) / 2 : (w.x1 + w.x2) / 2) - cc) > tolS * 1.6) return; var a = Math.max(lo, Math.min(hz ? w.x1 : w.y1, hz ? w.x2 : w.y2)), bb = Math.min(hi, Math.max(hz ? w.x1 : w.y1, hz ? w.x2 : w.y2)); if (bb > a) cov += bb - a; });
              if (cov >= (hi - lo) * 0.3) continue; var bc = centroid(b.pts);
              if ((hi - lo) * p.mmpp >= 1000) W0.push(hz ? { x1: lo + mg, y1: cc, x2: hi - mg, y2: cc, 종류: '분합창', w_m: Math.round((hi - lo - 2 * mg) * p.mmpp / 10) / 100, h_mm: 2300, 안: '', inner: true } : { x1: cc, y1: lo + mg, x2: cc, y2: hi - mg, 종류: '분합창', w_m: Math.round((hi - lo - 2 * mg) * p.mmpp / 10) / 100, h_mm: 2300, 안: '', inner: true });
              else DX.push(hz ? { x1: lo, y1: cc, x2: hi, y2: cc, cx: bc[0], cy: bc[1] } : { x1: cc, y1: lo, x2: cc, y2: hi, cx: bc[0], cy: bc[1] }); } } }); });
      p = Object.assign({}, p, { 창: W0, 문: (p.문 || []).concat(DX) }); }
    (p.창 || []).forEach(function (w) { sh.push({ t: 'win', c: '#1d5fd0', x1: Math.round(w.x1), y1: Math.round(w.y1), x2: Math.round(w.x2), y2: Math.round(w.y2), h: w.h_mm || 1200, name: (w.종류 || '창') + (w.안 ? ' ' + w.안 : ''), auto: true, inner: !!w.inner }); });
    // 문: 열리는 쪽은 학습 인식기가 본 문 네모의 가운데 쪽. 문짝 끝이 방 안에 들어오는 쪽·경첩 자리를 고른다(집 밖이나 벽 속으로 열리지 않게).
    // 2026-11-12 대표 지적 「안방에도 문이 있을 텐데 안 그렸다」: 학습 인식기가 못 찾은 문은 비워 두지 않는다 — 방·욕실·드레스룸에 문이 하나도 없으면,
    //   거실·주방·복도와 맞닿은 가장 긴 벽(문 폭보다 길 때)의 한쪽 끝에 표준 문을 하나 놓는다(네이버 평면처럼 방마다 문 하나).
    // 2026-11-12 대표 지적 「문 위치를 왜 임의로 그리나」: 원본에서 읽은 문(경첩·여는 쪽 그대로)이 있으면 그것만 쓰고, 지어서 채우지 않는다
    var ORIG = !!(p.그림 && p.그림.문 && p.그림.문.length); if (ORIG) p = Object.assign({}, p, { 문: p.그림.문.map(function (w) { return Object.assign({ 원본: true }, w); }) });
    if (p.mmpp > 0 && !ORIG) { var RM = (p.rooms || []).filter(function (m) { return m.pts && m.pts.length >= 3; }), tolW = 320 / p.mmpp, D0 = (p.문 || []).slice();
      var live = function (w) { var L = Math.hypot(w.x2 - w.x1, w.y2 - w.y1) || 1, nx = -(w.y2 - w.y1) / L, ny = (w.x2 - w.x1) / L, mx = (w.x1 + w.x2) / 2, my = (w.y1 + w.y2) / 2; return [1, -1].some(function (sd) { return RM.some(function (n) { return inPoly([mx + nx * sd * L * 0.5, my + ny * sd * L * 0.5], n.pts); }); }); };   // 어느 쪽으로도 방에 안 열리는 문은 뒤에서 버려지니 없는 셈
      var hasDoor = function (m) { return D0.some(function (w) { if (!live(w)) return false; var mx = (w.x1 + w.x2) / 2, my = (w.y1 + w.y2) / 2; for (var e = 0; e < m.pts.length; e++) { var A = m.pts[e], B = m.pts[(e + 1) % m.pts.length], L2 = Math.pow(B[0] - A[0], 2) + Math.pow(B[1] - A[1], 2) || 1, t = Math.max(0, Math.min(1, ((mx - A[0]) * (B[0] - A[0]) + (my - A[1]) * (B[1] - A[1])) / L2)); if (Math.hypot(mx - A[0] - t * (B[0] - A[0]), my - A[1] - t * (B[1] - A[1])) < tolW) return true; } return false; }); };
      // 현관문: 현관에 문이 없으면 바깥으로 난 벽(바깥에 방이 없는 변) 가운데에 1,000mm 문
      // 2026-11-12 대표 지시(안전) 「외벽에 창호를 문으로 그려 창문에 떨어지는 현상」: 현관 바깥 변에 문을 지어 넣던 것을 끈다 — 그 변이 창일 수 있다
      if (false) RM.forEach(function (m) { var k = m.kind || kindOf(m.name); if (k !== '현관' || hasDoor(m)) return; var ct = centroid(m.pts), off = 450 / p.mmpp, bestE = null;
        for (var e = 0; e < m.pts.length; e++) { var A = m.pts[e], B = m.pts[(e + 1) % m.pts.length], hz = Math.abs(A[1] - B[1]) < 1, vt = Math.abs(A[0] - B[0]) < 1; if (!hz && !vt) continue; var L = Math.hypot(B[0] - A[0], B[1] - A[1]); if (L * p.mmpp < 1100) continue;
          var mx = (A[0] + B[0]) / 2, my = (A[1] + B[1]) / 2, ox2 = hz ? 0 : (mx > ct[0] ? off : -off), oy2 = hz ? (my > ct[1] ? off : -off) : 0; if (RM.some(function (n) { return inPoly([mx + ox2, my + oy2], n.pts); })) continue; if (!bestE || L > bestE.L) bestE = { L: L, mx: mx, my: my, hz: hz }; }
        if (bestE) { var hw = 500 / p.mmpp; D0.push(bestE.hz ? { x1: bestE.mx - hw, y1: bestE.my, x2: bestE.mx + hw, y2: bestE.my, cx: bestE.mx, cy: ct[1] } : { x1: bestE.mx, y1: bestE.my - hw, x2: bestE.mx, y2: bestE.my + hw, cx: ct[0], cy: bestE.my }); } });
      RM.forEach(function (m) { var k = m.kind || kindOf(m.name); if (!/^(방|욕실|드레스룸)$/.test(k) || hasDoor(m)) return; var need = (k === '욕실' ? 750 : 900) / p.mmpp, best = null;
        RM.forEach(function (n) { var kn = n.kind || kindOf(n.name); if (n === m || !/^(거실|주방|복도|기타|현관)$/.test(kn)) return;
          for (var e = 0; e < m.pts.length; e++) { var A = m.pts[e], B = m.pts[(e + 1) % m.pts.length], hz = Math.abs(A[1] - B[1]) < 1, vt = Math.abs(A[0] - B[0]) < 1; if (!hz && !vt) continue;
            for (var f = 0; f < n.pts.length; f++) { var C = n.pts[f], E = n.pts[(f + 1) % n.pts.length]; if (hz ? Math.abs(C[1] - E[1]) >= 1 : Math.abs(C[0] - E[0]) >= 1) continue; var gap = hz ? Math.abs(C[1] - A[1]) : Math.abs(C[0] - A[0]); if (gap > tolW * 1.6) continue;
              var lo = Math.max(Math.min(hz ? A[0] : A[1], hz ? B[0] : B[1]), Math.min(hz ? C[0] : C[1], hz ? E[0] : E[1])), hi = Math.min(Math.max(hz ? A[0] : A[1], hz ? B[0] : B[1]), Math.max(hz ? C[0] : C[1], hz ? E[0] : E[1]));
              if (hi - lo < need * 1.15 || (best && hi - lo <= best.len)) continue; var cc = hz ? (A[1] + C[1]) / 2 : (A[0] + C[0]) / 2, a0 = hi - need * 0.1 - need, ctr = centroid(m.pts);
              best = { len: hi - lo, w: hz ? { x1: a0, y1: cc, x2: a0 + need, y2: cc, cx: a0 + need / 2, cy: ctr[1] } : { x1: cc, y1: a0, x2: cc, y2: a0 + need, cx: ctr[0], cy: a0 + need / 2 } }; } } });
        if (best) { best.w.cx = best.w.cx; D0.push(best.w); } });
      p = Object.assign({}, p, { 문: D0 }); }
    var inRoom = function (x, y) { return sh.some(function (q) { return q.t === 'room' && inPoly([x, y], q.pts); }); };
    (p.문 || []).forEach(function (w) { var x1 = Math.round(w.x1), y1 = Math.round(w.y1), x2 = Math.round(w.x2), y2 = Math.round(w.y2), L = Math.hypot(x2 - x1, y2 - y1); if (L < 4) return;
      // 안전(2026-11-12 대표 지시 「사람이 떨어져 죽을 수도 있으니 잘못 그리면 안 된다」): 문 양쪽 중 한쪽이라도 집 밖(어느 공간에도 안 들면)이면 그리지 않는다. 현관문만 예외
      if (!doorSafe(x1, y1, x2, y2, p.mmpp, sh)) return;
      if (w.원본) { var uX = (x2 - x1) / L, uY = (y2 - y1) / L, sd0 = ((-uY) * (w.cx - x1) + uX * (w.cy - y1)) >= 0 ? 1 : -1; sh.push({ t: 'door', c: '#b06a00', x1: x1, y1: y1, x2: x2, y2: y2, h: 2100, name: '문', auto: true, flip: sd0 < 0 }); return; }   /* 원본 그대로 */
      var ux = (x2 - x1) / L, uy = (y2 - y1) / L, side = (w.cx != null && ((w.cx - (x1 + x2) / 2) * -uy + (w.cy - (y1 + y2) / 2) * ux) < 0) ? -1 : 1, pickd = null;
      // 2026-11-12 대표 지시 「방문은 무조건 들어가는 공간 안으로」: 문 양쪽 공간을 보고, 방·욕실·드레스룸·발코니 쪽으로 연다(거실·주방·복도 쪽이 아니라). 현관문은 집 밖으로 연다.
      var kAt = function (sd) { var mx = (x1 + x2) / 2 + -uy * sd * Math.max(L * 0.5, 6), my = (y1 + y2) / 2 + ux * sd * Math.max(L * 0.5, 6), k = null; sh.forEach(function (q) { if (q.t === 'room' && inPoly([mx, my], q.pts)) k = q.kind || kindOf(q.name); }); return k; };
      var rk = function (k) { return k == null ? 0 : /^(방|욕실|드레스룸|발코니|실외기실|피트|알파룸|수납|다용도실|대피공간)$/.test(k) ? 2 : 1; }, kP = kAt(1), kM = kAt(-1), forced = 0;
      if ((kP == null && kM === '현관') || (kM == null && kP === '현관')) { pickd = [kP == null ? 1 : -1, 0]; forced = 2; }
      else if (rk(kP) !== rk(kM)) { side = rk(kP) > rk(kM) ? 1 : -1; forced = 1; }
      if (!pickd) [side].concat(forced ? [] : [-side]).some(function (sd) { return [0, 1].some(function (sw) { var hx = sw ? x2 : x1, hy = sw ? y2 : y1, tx = hx + -uy * sd * L * 0.9, ty = hy + ux * sd * L * 0.9; if (inRoom(tx, ty)) { pickd = [sd, sw]; return true; } return false; }); }); if (!pickd && forced === 1) pickd = [side, 0];
      if (!pickd) return;   // 어느 쪽으로 열어도 방 안에 안 들어가는 문은 잘못 찾은 것(집 밖·계단실) — 버린다
      // 2026-11-12 대표 지적 「문 크기가 제각각」: 학습 인식기가 본 문 네모는 크기가 들쭉날쭉하다 → 가운데 자리만 쓰고 폭은 표준 문 폭으로(욕실 750 · 현관 1,000 · 그 밖 900mm)
      if (p.mmpp > 0) { var hx2 = pickd[1] ? x2 : x1, hy2 = pickd[1] ? y2 : y1, tx2 = hx2 + -uy * pickd[0] * L * 0.5, ty2 = hy2 + ux * pickd[0] * L * 0.5, rk2 = '';
        sh.forEach(function (q) { if (q.t === 'room' && inPoly([tx2, ty2], q.pts)) rk2 = q.kind || ''; });
        var outerK = ''; sh.forEach(function (q) { if (q.t === 'room' && inPoly([hx2 + uy * pickd[0] * L * 0.5, hy2 - ux * pickd[0] * L * 0.5], q.pts)) outerK = q.kind || ''; });
        var std = (rk2 === '욕실' || outerK === '욕실') ? 750 : (rk2 === '현관' || outerK === '현관') ? 1000 : 900, Ls = std / p.mmpp, mx2 = (x1 + x2) / 2, my2 = (y1 + y2) / 2;
        if (true) {   /* 2026-11-12 대표 지적 「문 크기가 제각각」: 원본 크기와 상관없이 늘 표준 폭으로 */ x1 = Math.round(mx2 - ux * Ls / 2); y1 = Math.round(my2 - uy * Ls / 2); x2 = Math.round(mx2 + ux * Ls / 2); y2 = Math.round(my2 + uy * Ls / 2); L = Ls; } } var o = { t: 'door', c: '#b06a00', x1: pickd[1] ? x2 : x1, y1: pickd[1] ? y2 : y1, x2: pickd[1] ? x1 : x2, y2: pickd[1] ? y1 : y2, h: 2100, name: '문', auto: true };
      if ((pickd[1] ? -pickd[0] : pickd[0]) < 0) o.flip = true; sh.push(o); });
    if (p.mmpp > 0) { var L = Math.round(1000 / p.mmpp), x0 = Math.min.apply(null, xs), y1 = Math.max.apply(null, ys), Dm = Math.max(Math.max.apply(null, xs) - x0, y1 - Math.min.apply(null, ys));
      sh.push({ t: 'scale', c: '#1d5fd0', x1: Math.round(x0 - Dm * 0.07), y1: Math.round(y1 + Dm * 0.135), x2: Math.round(x0 - Dm * 0.07) + L, y2: Math.round(y1 + Dm * 0.135), mm: 1000, by: (p.척도 && p.척도.방식) || '치수' }); }
    return { v: 2, W: Math.round(Wd), H: Math.round(Ht), shapes: sh, base: { 그림: p.그림 || null, 기구: p.기구 || null, 외곽: p.외곽 || null, 치수줄: p.치수줄 || null }, baseOk: true, name: p.name || '우리 집', at: Date.now() };
  }
  // 옛 판(첫 집지니 CAD: 번호 스티커·방 빗금)으로 저장된 작업 → 지금 도형으로
  function fromV1(o) {
    var st = fromPlan(o.plan || {}); if (!st) return null; var rooms = (o.plan.rooms || []);
    (o.marks || []).forEach(function (m) { try {
      if (m.t === '철거' && m.a && m.b) { if (Math.hypot(m.a[0] - m.b[0], m.a[1] - m.b[1]) < 1) st.shapes.push({ t: 'wk', k: 'dmP', st: 'remove', f: 'p', x: m.a[0], y: m.a[1], note: m.text || '' }); else st.shapes.push({ t: 'wk', k: 'dmL', st: 'remove', f: 'l', pts: [m.a, m.b], note: m.text || '' }); }
      else if (m.t === '메모' && m.p) st.shapes.push({ t: 'text', c: '#111827', x: m.p[0], y: m.p[1], s: m.text || '작업 지시' });
      else if (m.t === '공사') { var p = m.box ? [[m.box[0], m.box[1]], [m.box[2], m.box[1]], [m.box[2], m.box[3]], [m.box[0], m.box[3]]] : (rooms[m.room] && rooms[m.room].pts); if (!p) return; var c = centroid(p); st.shapes.push({ t: 'poly', c: '#4F6B2C', pts: p.map(function (q) { return [q[0], q[1]]; }) }); st.shapes.push({ t: 'text', c: '#4F6B2C', x: c[0], y: c[1], s: m.text || '공사' }); }
    } catch (e) {} });
    return st;
  }
  function getState() { return { v: 2, W: W, H: H, pick: pick, shapes: shapes, base: base, baseOk: baseOk, name: planName, ceil: ceilH, chk: chk, meth: mdef, at: Date.now() }; }
  function saveSoon() { clearTimeout(saveT); saveT = setTimeout(function () { if (OPT.onChange) OPT.onChange(getState()); }, 350); }

  // ── 셈
  function mmpp() { var sc = shapes.filter(function (q) { return q.t === 'scale'; })[0]; if (!sc) return 0; var px = Math.hypot(sc.x2 - sc.x1, sc.y2 - sc.y1); return px > 0 ? sc.mm / px : 0; }
  function centroid(p) { var x = 0, y = 0; p.forEach(function (q) { x += q[0]; y += q[1]; }); return [x / p.length, y / p.length]; }
  function sArea(p) { var a = 0; for (var i = 0; i < p.length; i++) { var q = p[i], r = p[(i + 1) % p.length]; a += q[0] * r[1] - r[0] * q[1]; } return a / 2; }
  function pxArea(p) { return Math.abs(sArea(p)); }
  function lineLen(p) { var L = 0; for (var i = 0; i + 1 < p.length; i++) L += Math.hypot(p[i + 1][0] - p[i][0], p[i + 1][1] - p[i][1]); return L; }
  function inPoly(p, P) { var c = false; for (var i = 0, j = P.length - 1; i < P.length; j = i++) { var a = P[i], b = P[j]; if ((a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / ((b[1] - a[1]) || 1e-9) + a[0]) c = !c; } return c; }
  function segD(x, y, a, b) { var dx = b[0] - a[0], dy = b[1] - a[1], t = (dx || dy) ? Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy))) : 0; return Math.hypot(x - a[0] - t * dx, y - a[1] - t * dy); }
  function polyD(x, y, P, closed) { var d = 1e9; for (var i = 0; i + 1 < P.length; i++) d = Math.min(d, segD(x, y, P[i], P[i + 1])); if (closed && P.length > 2) d = Math.min(d, segD(x, y, P[P.length - 1], P[0])); return P.length === 1 ? Math.hypot(P[0][0] - x, P[0][1] - y) : d; }
  function polyMeasure(q, mm) { if (!mm || !q.pts || q.pts.length < 3) return null; var per = 0, n = q.pts.length; for (var i = 0; i < n; i++) { var p = q.pts[i], r = q.pts[(i + 1) % n]; per += Math.hypot(r[0] - p[0], r[1] - p[1]); } return { area: pxArea(q.pts) * mm * mm / 1e6, perim: per * mm / 1000 }; }
  function rooms() { return shapes.filter(function (q) { return q.t === 'room' && q.name && q.pts && q.pts.length >= 3; }); }
  function roomAt(x, y) { var best = null, ba = 1e18; rooms().forEach(function (q) { if (inPoly([x, y], q.pts)) { var a = pxArea(q.pts); if (a < ba) { ba = a; best = q; } } }); return best; }
  function straight(x0, y0, x, y) { var dx = Math.abs(x - x0), dy = Math.abs(y - y0); return dy < dx * 0.12 ? [x, y0] : dx < dy * 0.12 ? [x0, y] : [x, y]; }
  // ── 화면 치수 단위(cm·mm) 2026-12-13: 상담 화면은 cm 가 기본. 작업지시서·그림·파일로 나갈 때(sheetMode)와 저장 값은 늘 mm 그대로다.
  function cmOn() { return unitU === 'cm' && !sheetMode; }
  function fmtL(mmv) { return cmOn() ? Math.round(mmv / 10).toLocaleString('ko-KR') : (Math.round(mmv / 10) * 10).toLocaleString('ko-KR'); }
  // ── 숫자로 길이 정해 그리기 2026-12-13: 첫 점을 찍은 뒤 숫자를 치면 그 길이로, 지금 끄는 쪽(가로·세로 먼저)으로 끝점이 정해진다.
  //   숫자만 치면 화면 단위(기본 cm), 「mm」「cm」「m」를 붙이면 그 단위. 척도(mmpp)가 없으면 안내만 한다.
  function lenParse(t0) { var t = String(t0 == null ? '' : t0).replace(/,/g, '').replace(/\s+/g, '').toLowerCase(), m = /^(\d+(?:\.\d+)?|\.\d+)(mm|cm|m|밀리|센티|미터)?$/.exec(t); if (!m) return 0; var v = Number(m[1]), un = { 밀리: 'mm', 센티: 'cm', 미터: 'm' }[m[2]] || m[2] || unitU; return v > 0 ? (un === 'mm' ? v : un === 'm' ? v * 1000 : v * 10) : 0; }
  function lenAxis(dx, dy) { var L = Math.hypot(dx, dy); if (L < 1e-6) return null; var ax = Math.abs(dx), ay = Math.abs(dy); if (ay <= ax * 0.42) return [dx > 0 ? 1 : -1, 0]; if (ax <= ay * 0.42) return [0, dy > 0 ? 1 : -1]; return [dx / L, dy / L]; }   /* 23도 안쪽이면 가로·세로로(직교 먼저) */
  function lenAnchor() { if (poly && poly.pts.length && (tool === 'room' || tool === 'poly' || tool === 'wk')) { var q = poly.pts[poly.pts.length - 1]; return { x: q[0], y: q[1], kind: 'poly' }; } return lenA; }
  function lenEnd(A, mmv) { var mm = mmpp(); return [R2(A.x + lenDir[0] * mmv / mm), R2(A.y + lenDir[1] * mmv / mm)]; }
  function lenOff() { lenA = null; lenHov = null; var li = $('jjeLenIn'); if (li) li.value = ''; }
  function lenUI() { var bx = $('jjeLen'); if (!bx) return; var A = lenAnchor(), on = !!A && !sheetMode; bx.style.display = on ? 'flex' : 'none'; if (!on) return; var mm = mmpp(), li = $('jjeLenIn'), nu = $('jjeLenU'), tx = $('jjeLenTx'); if (li) li.disabled = !mm; if (nu) nu.textContent = unitU; if (tx) tx.textContent = mm ? '길이' : '척도가 없어 숫자로는 못 그립니다 — 「측정」에서 척도를 잡아 주세요'; if (li) li.style.display = mm ? '' : 'none'; if (nu) nu.style.display = mm ? '' : 'none'; }
  function lenGo(dir) { var A = lenAnchor(); if (!A) return; var mm = mmpp(); if (!mm) { say('척도가 없어 숫자로는 못 그립니다. 오른쪽 「측정」에서 전용면적으로 척도를 잡아 주세요.'); return; } if (dir) lenDir = dir;
    var li = $('jjeLenIn'), v = lenParse(li ? li.value : ''); if (!v) { if (li && String(li.value).trim()) toast('길이를 숫자로 넣어 주세요. 예: 360 (cm) · 3600mm · 3.6m'); return; } var E = lenEnd(A, v), lb = fmtL(v) + unitU;
    if (A.kind === 'poly') { poly.pts.push(E); if (li) li.value = ''; say('모서리 ' + poly.pts.length + '개 — ' + lb + ' 그었습니다. 숫자를 계속 치거나, 첫 점을 누르면 닫힙니다.'); redraw(); return; }
    snap(); if (A.kind === 'dim') shapes.push({ t: 'dim', c: '#111827', x1: A.x, y1: A.y, x2: E[0], y2: E[1] }); else shapes.push(rqStamp({ t: 'wk', k: A.k, st: A.st, f: 'l', pts: [[A.x, A.y], E] }));
    lenOff(); sel = -1; touch(); say((A.kind === 'dim' ? '길이 재기' : (SYMS[A.k] ? SYMS[A.k][1] : '선')) + ' ' + lb + ' 그었습니다. 다음 첫 점을 누르세요.'); }
  function lenHover(ev) { var A = lenAnchor(); if (!A) return; var p = XY(ev), sp = snapPt(p[0], p[1]), d = lenAxis(sp[0] - A.x, sp[1] - A.y); lenHov = sp; if (d) lenDir = d; redraw(); }
  function lenDraw(g, u) { var A = lenAnchor(); if (!A) return; var mm = mmpp(), li = $('jjeLenIn'), v = mm ? lenParse(li ? li.value : '') : 0, E = null;
    if (v) E = lenEnd(A, v); else if (lenHov) { var dl = (lenHov[0] - A.x) * lenDir[0] + (lenHov[1] - A.y) * lenDir[1]; if (dl > 0) E = [A.x + lenDir[0] * dl, A.y + lenDir[1] * dl]; }
    g.save(); g.fillStyle = '#1d5fd0'; g.beginPath(); g.arc(A.x, A.y, u * 0.24, 0, Math.PI * 2); g.fill();
    if (E) { g.strokeStyle = '#1d5fd0'; g.lineWidth = Math.max(1.4, u / 10); g.setLineDash([u * 0.35, u * 0.2]); g.beginPath(); g.moveTo(A.x, A.y); g.lineTo(E[0], E[1]); g.stroke(); g.setLineDash([]); g.beginPath(); g.arc(E[0], E[1], u * 0.16, 0, Math.PI * 2); g.fill();
      if (mm) { var Lm = v || Math.hypot(E[0] - A.x, E[1] - A.y) * mm; g.font = '700 ' + (u * 0.5).toFixed(1) + 'px ' + FONT; g.textAlign = 'center'; g.lineWidth = Math.max(3, u / 4); g.strokeStyle = '#fff'; var tx = fmtL(Lm) + unitU, mx = (A.x + E[0]) / 2 - lenDir[1] * u * 0.6, my = (A.y + E[1]) / 2 + lenDir[0] * u * 0.6 - (lenDir[0] ? u * 0.2 : 0); g.strokeText(tx, mx, my); g.fillText(tx, mx, my); } }
    g.restore(); }
  // ── 물량(적산) 2026-11-11: 도면에 놓은 기호를 「정밀 의뢰서 선택지」 키에 맞춰 물량을 낸다.
  //   키·재는 방법·자재 계수는 콘솔 물량 묶음표에서 내보낸 data/takeoff-map.json 하나만 본다(단가 없음). 표는 콘솔에서만 고친다.
  //   REQ: 기호 → 의뢰서 선택지 후보(첫째가 기본). 함수는 놓인 공간 종류로 고른다. 도형의 rq 칸에 고른 키를 적는다(없으면 기본).
  var REQ = { dl: ['lighting.downlightNew'], cl: ['lighting.lightReplace'], pd: ['lighting.lightReplace'], ll: ['lighting.lineLighting'], sw: ['lighting.fixtureChange'], ol: ['lighting.fixtureChange'], od: ['lighting.fixtureChange'], db: ['lighting.panelNew'],
    fan: function (kd) { return kd === '욕실' ? ['bathroom.ventilator', 'plumbing.ventSystem'] : ['plumbing.ventSystem', 'bathroom.ventilator']; },
    wt: ['plumbing.waterFall', 'plumbing.waterPurifier', 'plumbing.dishDrain'], dr: ['plumbing.washDrain'], wc: ['bathroom.porcelain'], bs: ['bathroom.porcelain'], tub: ['bathroom.tub', 'bathroom.showerBooth'], gas: ['plumbing.gasMove', 'balcony.boilerMove', 'plumbing.boilerDist'], pipe: ['plumbing.acPipe', 'balcony.pipeExtension'],
    dmA: ['demolition.general'], dmL: ['demolition.nonBearing'], wallN: ['carpentry.partitionNew'], mold: ['carpentry.molding', 'carpentry.minusMolding'], base: ['flooring.baseboard'], ceil: ['carpentry.wellCeiling'], art: ['carpentry.artWall', 'carpentry.wallInsulation'], doorN: ['entrance.roomDoor', 'carpentry.hiddenDoor', 'entrance.middleDoor'],
    tileF: function (kd) { return kd === '욕실' ? ['tile.tileBathroom'] : kd === '현관' ? ['tile.tileEntrance'] : kd === '발코니' || kd === '실외기실' ? ['tile.tileBalcony'] : ['flooring.floorTile', 'tile.tileEntrance', 'tile.tileBalcony']; },
    tileW: function (kd) { return kd === '욕실' ? ['tile.tileBathroom', 'tile.tileKitchen'] : ['tile.tileKitchen', 'tile.tileBathroom']; },
    paper: ['wallpaper.hapji.basic', 'wallpaper.silk.brandShinhan', 'wallpaper.silk.brandKenari', 'wallpaper.silk.brandLX'], floor: ['flooring.janpan22', 'flooring.janpan18', 'flooring.janpan28', 'flooring.janpan45', 'flooring.gangmaru'],
    paint: ['painting.interiorPaint', 'painting.antiMold', 'balcony.elasticCoat'], sash: ['window.fullBasic', 'window.fullMid', 'window.fullPremium', 'window.partial'], film: ['film.roomDoor', 'film.entryDoor'], ins: ['carpentry.wallInsulation'], cbox: ['carpentry.curtainBox'], zen: ['bathroom.zendai'], wp: ['bathroom.waterproof'], fur: ['sink.wardrobe'], sink: ['sink.brandNone', 'sink.brandHanssem'], shoe: ['sink.shoeCabinet'] };
  // ── 공법 (2026-11-11): 자재가 아니라 「어떻게 시공하나」를 고른다. 기호마다 시공 순서대로 [칸, 이름, [[값, 이름, 도면에 적는 짧은 글]…], 보이는 조건(의뢰서 키), 기본값 고르기]. 따로 없으면 첫째 값이 기본.
  //   기본 공법은 mdef['기호.칸'], 그 자리만 다른 공법은 도형의 m 칸. 치수는 도형의 hm(높이)·wm(폭)·tk(두께) mm.
  var P12 = [['1', '1겹(1P)', '1P'], ['2', '2겹(2P)', '2P']], PUT = [['line', '줄퍼티', ''], ['all', '올퍼티', '올퍼티'], ['none', '퍼티 없음', '']],
    JNT = ['joint', '줄눈', [['cement', '시멘트 줄눈', ''], ['epoxy', '에폭시 계열 줄눈', ''], ['urea', '폴리우레아 줄눈', '']]], PAT = ['pat', '붙임 무늬', [['grid', '정줄', ''], ['brick', '엇줄', '엇줄'], ['herr', '헤링본', '헤링본']]], OLDT = ['old', '기존 타일', [['strip', '철거 후 시공', ''], ['over', '덧방', '덧방']]], TSZ = ['size', '타일 크기', [['mid', '300×600 · 600각', ''], ['big', '600×1200 이상 큰 타일', '대형'], ['small', '소형 · 모자이크', '소형']]];
  var METH = {
    dmP: [['item', '품목', [['door', '문·문틀', '문·문틀'], ['closet', '붙박이장', '붙박이장'], ['sink', '싱크대', '싱크대'], ['shoe', '신발장', '신발장'], ['tub', '욕조', '욕조'], ['wc', '변기·세면대', '도기'], ['mold', '몰딩·걸레받이', '몰딩'], ['light', '등기구', '등'], ['etc', '그 밖(메모에 적기)', '']]]],
    dmL: [['kind', '벽 종류', [['dry', '가벽(석고·목재)', ''], ['brick', '조적벽', '조적'], ['conc', '콘크리트 비내력벽', '콘크리트']]]],
    sash: [['how', '방식', [['full', '틀째 교체', ''], ['glass', '유리만 교체', '유리만']]], ['seal', '틀 둘레', [['foam', '폼 채움 + 실리콘', ''], ['mortar', '폼 + 몰탈 사춤 + 실리콘', '']]]],
    pipe: [['how', '배관', [['chase', '홈파기 매립', '매립'], ['open', '노출', '노출']]]],
    wire: [['how', '배선', [['ceil', '천장 속', '천장 속'], ['chase', '벽 홈파기 매립', '매립'], ['mold', '노출 몰드', '몰드']]]],
    dl: [['size', '크기', [['2', '2인치 (타공 50mm)', ''], ['3', '3인치 (타공 75mm)', ''], ['4', '4인치 (타공 100mm)', ''], ['5', '5인치 (타공 125mm)', ''], ['6', '6인치 (타공 150mm)', '']], null, function () { return '4'; }], ['kind', '종류', [['fix', '고정형', ''], ['tilt', '각도 조절형', ''], ['wet', '방습형(욕실·발코니)', ''], ['sensor', '센서형(현관)', '']]], ['ct', '빛 색', [['4000', '주백색 4000K', ''], ['3000', '전구색 3000K', ''], ['6500', '주광색 6500K', '']]]],
    cl: [['kind', '종류', [['room', '방등·거실등', ''], ['sensor', '센서등', ''], ['wet', '방습등(욕실·발코니)', '']]], ['shape', '모양', [['round', '원형', ''], ['square', '사각', '']]], ['size', '크기', [['s', '소형 (지름·한 변 200mm 안팎)', ''], ['m', '중형 (400~500mm)', ''], ['l', '대형 (600mm 이상)', '']]], ['ct', '빛 색', [['4000', '주백색 4000K', ''], ['3000', '전구색 3000K', ''], ['6500', '주광색 6500K', '']]]],
    pd: [['at', '자리', [['table', '식탁 위', ''], ['island', '아일랜드 위', ''], ['etc', '그 밖(메모에 적기)', '']]], ['ct', '빛 색', [['4000', '주백색 4000K', ''], ['3000', '전구색 3000K', ''], ['6500', '주광색 6500K', '']]]],
    ll: [['kind', '방식', [['t5', 'T5 간접등', 'T5'], ['strip', 'LED 줄조명', '줄조명'], ['line', '라인 조명(매입 틀)', '라인']]], ['at', '자리', [['cove', '천장 간접 박스', ''], ['sink', '싱크대 상부장 밑', '상부장 밑'], ['shelf', '선반·가구 안', '가구 안'], ['wall', '벽 간접', '벽']]], ['ct', '빛 색', [['4000', '주백색 4000K', ''], ['3000', '전구색 3000K', ''], ['6500', '주광색 6500K', '']]]],
    ins: [['kind', '방식', [['ebo', '이보드 본드 붙임', '이보드'], ['frame', '각재 틀 + 압출법 단열판 + 석고', '압출+석고'], ['foam', '우레탄 뿜칠', '우레탄']]]],
    wallN: [['frame', '틀', [['wood', '각재 틀', ''], ['steel', '경량 철골 틀', '경량']]], ['pitch', '세로 틀 간격', [['450', '간격 450', ''], ['300', '간격 300', ''], ['600', '간격 600', '']]], ['floor', '바닥 고정', [['foam', '본드·폼 고정(바닥 못 금지)', ''], ['anchor', '앙카 고정(난방 없는 바닥)', '']]], ['side', '붙이는 면', [['2', '양면', '양면'], ['1', '한 면', '한면']]], ['ply', '석고보드', P12], ['fill', '속 채움', [['no', '없음', ''], ['yes', '흡음재 채움', '흡음']]], ['back', '보강', [['no', '없음', ''], ['yes', '합판 보강', '합판']]]],
    ceil: [['frame', '틀', [['wood', '각재 틀', ''], ['steel', '경량 철골 틀', '경량'], ['keep', '기존 틀 유지', '기존 틀']]], ['pitch', '반자틀 간격', [['300', '간격 300', ''], ['450', '간격 450', '']]], ['ply', '석고보드', P12], ['board', '보드 종류', [['std', '일반 보드', ''], ['wet', '방수 보드', '방수'], ['fire', '방화 보드', '방화']]], ['edge', '가장자리', [['mold', '몰딩', ''], ['none', '무몰딩', '무몰딩'], ['minus', '마이너스 몰딩', '마이너스']]]],
    doorN: [['frame', '문틀', [['new', '문틀 교체', ''], ['film', '필름 덧씌움', '필름']]], ['trim', '문선', [['std', '일반 문선', ''], ['9', '9mm 문선', '9mm'], ['none', '무문선', '무문선']]]],
    wp: [['kind', '방수', [['liq', '액체방수', '액체'], ['coat1', '도막방수 1회', '도막 1회'], ['coat2', '도막방수 2회', '도막 2회'], ['both', '액체방수 + 도막방수', '액체+도막']]], ['corner', '모서리 보강', [['yes', '모서리 보강', ''], ['no', '안 함', '']]], ['test', '담수 시험', [['yes', '담수 시험 뒤 타일', ''], ['no', '안 함', '']]]],
    zen: [['top', '윗면', [['tile', '윗면 타일 마감', ''], ['stone', '인조대리석 상판', '상판']]]],
    tileW: [OLDT, TSZ, ['set', '붙임', [['press', '압착', '압착'], ['press2', '개량압착', '개량압착'], ['mortar', '떠발이', '떠발이'], ['bond', '본드', '본드'], ['epoxy', '에폭시', '에폭시']]], JNT, PAT],
    tileF: [OLDT, TSZ, ['set', '붙임', [['press', '압착', '압착'], ['press2', '개량압착', '개량압착'], ['sand', '사모래 물매 후 붙임', '사모래'], ['epoxy', '에폭시', '에폭시']]], JNT, PAT],
    edge: [['kind', '마감', [['sus', '코너비드 스테인리스', '비드 스텐'], ['al', '코너비드 알루미늄', '비드 알루'], ['pvc', '코너비드 플라스틱', '비드 플라'], ['jolly', '졸리컷 45도', '졸리컷'], ['butt', '맞댐', '맞댐']]]],
    paint: [['prep', '바탕', PUT], ['how', '칠', [['roll', '롤러·붓', ''], ['spray', '뿜칠', '뿜칠']]], ['coat', '횟수', [['2', '2회 칠', ''], ['3', '3회 칠', '3회']]]],
    paper: [['area', '범위', [['both', '벽 + 천장', ''], ['wall', '벽만', '벽만'], ['ceil', '천장만', '천장만']]], ['old', '기존 벽지', [['strip', '기존 벽지 제거', ''], ['over', '덧방', '덧방']]], ['prep', '바탕', PUT], ['fix', '바탕 보수', [['no', '없음', ''], ['mold', '곰팡이 제거·방지 처리', '곰팡이'], ['joint', '석고 이음 보강(망사테이프)', '']]], ['bead', '모서리', [['no', '각대 없음', ''], ['yes', '코너비드(각대)', '각대']]], ['lining', '초배', [['float', '부직포 띄움', '띄움'], ['tri', '삼중지', '삼중지'], ['neba', '네바리', '네바리'], ['none', '초배 없음(밀착)', '밀착']], null, function (key) { return /hapji/.test(key) ? 'none' : 'float'; }]],
    floor: [['sub', '바탕', [['asis', '그대로', ''], ['strip', '기존 철거·본드 갈아내기', '철거'], ['level', '수평 몰탈', '수평']]], ['lay', '장판 붙임', [['edge', '가장자리 본드', ''], ['full', '온통 접착', '온통']], /janpan/], ['weld', '장판 이음', [['no', '맞댐', ''], ['yes', '이음 용착', '용착']], /janpan/], ['skirt', '장판 가장자리', [['base', '걸레받이로 마감', ''], ['up', '굽도리 꺾어올림', '굽도리']], /janpan/], ['mk', '마루 종류', [['gang', '강마루', ''], ['won', '원목마루', '원목'], ['ganghwa', '강화마루', '강화'], ['spc', '돌마루(SPC)', '돌마루']], /maru/], ['pat', '마루 깔기 무늬', [['line', '일자 깔기', ''], ['herr', '헤링본', '헤링본'], ['chev', '쉐브론', '쉐브론'], ['diag', '사선 깔기', '사선'], ['block', '바둑판(파케이)', '바둑판']], /maru/], ['fix', '마루 시공', [['glue', '접착 시공', '접착'], ['click', '조립 시공(깔개 깔고)', '조립']], /maru/, function (key) { return 'glue'; }]],
    base: [['kind', '방식', [['std', '일반', ''], ['minus', '마이너스 걸레받이', '마이너스'], ['semi', '반매립 걸레받이(벽 하단 석고 따내고 알루미늄 걸레받이 반만 묻음)', '반매립']]], ['when', '시점', [['after', '마루 깐 뒤', ''], ['before', '마루 전(석고 따내기만 목공 때)', '']]]],
    // 2026-11-20 새 기호(대표 「요청한 부분 기호가 없으면 새로 만들어 반영하고 작업 방법도 알아서 더해」) — 공법은 시공 안내 글 조사·현장 관행으로 정리
    mold: [['kind', '방식', [['std', '일반 몰딩', ''], ['none', '무몰딩(몰딩 없이 천장·벽 모서리를 석고·비드로 곧게)', '무몰딩']]]],
    cfan: [['fix', '보강', [['wood', '천장 속 각재 보강(목공 때, 위치 표시)', '각재 보강'], ['anchor', '콘크리트 슬래브 앵커 직결', '앵커']]], ['wire', '전원', [['sep', '기존 등 회로에서 분기 + 벽 스위치', ''], ['remote', '리모컨형(상시 전원)', '리모컨']]]],
    hood: [['kind', '형식', [['island', '아일랜드 천장형', '아일랜드'], ['wall', '벽부형', '벽부'], ['built', '빌트인(상부장 속)', '빌트인']]], ['h', '높이', [['650', '상판에서 650~750mm', ''], ['etc', '제품 설명서 높이', '']]]],
    // 2026-12-13 새 기호(조정아 건 공정별 작업도면 — 샤워부스 유리·욕실장·욕실 천장재·조적 파티션·욕실 문턱): 대표 규칙 「맞는 기호가 없으면 새로 만들어 반영」
    glass: [['kind', '유리', [['fix', '강화유리 8T 고정형(파티션 위·벽 고정 클립)', '8T 고정'], ['door', '강화유리 여닫이 문 달린 부스', '여닫이']]], ['seal', '마감', [['sil', '바닥·벽 접합부 투명 실리콘', ''], ['prof', '알루미늄 하부 프로파일 + 실리콘', '프로파일']]]],
    bcab: [['kind', '형식', [['slide', '슬라이딩 거울장', '슬라이딩'], ['hinge', '여닫이 거울장', '여닫이'], ['open', '오픈 선반장', '오픈']]], ['fix', '고정', [['anchor', '타일 줄눈 피해 앵커 직결(타일 뒤 합판 보강 없음)', ''], ['ply', '타일 전 합판 보강 자리 표시', '합판 보강']]]],
    smc: [['kind', '천장재', [['smc', 'SMC 평천장', 'SMC'], ['abs', 'ABS 리빙우드', 'ABS'], ['bd', '방수 석고 + 도장', '방수 석고']]], ['hole', '타공', [['yes', '매입등·환풍기 자리 타공', ''], ['no', '없음', '']]]],
    part: [['top', '윗면', [['glass', '위에 고정 유리', '유리 받침'], ['tile', '윗면 타일 마감', ''], ['stone', '인조대리석 상판', '상판']]]],
    thr: [['kind', '문턱', [['stone', '인조대리석 문턱', '인조대리석'], ['sus', '스테인리스 문턱', '스텐'], ['none', '문턱 없이 구배로', '무턱']]]],
    duct: [['how', '덕트', [['ceil', '천장 속 알루미늄 주름관 Ø100~125', '천장 속'], ['box', '노출 덕트 박스(목공 마감)', '박스']]], ['damper', '역류방지', [['yes', '역류방지 댐퍼 달기', '댐퍼'], ['no', '없음', '']]]]
  };
  function mOpts(k, key) { return (METH[k] || []).filter(function (o) { return !o[3] || o[3].test(key || ''); }); }
  function mVal(q, o, key) { var v = (q.m && q.m[o[0]]) || mdef[q.k + '.' + o[0]] || (o[4] ? o[4](key || '') : o[2][0][0]); return o[2].some(function (c) { return c[0] === v; }) ? v : o[2][0][0]; }
  function mGet(q, id) { var o = (METH[q.k] || []).filter(function (x) { return x[0] === id; })[0]; return o ? mVal(q, o, reqKey(q)) : ''; }
  function mThick(q) { var kd = mGet(q, 'kind'); return q.tk || (kd === 'frame' ? 50 : kd === 'foam' ? 30 : 23); }
  function mPick(q, i) { var key = reqKey(q); return mOpts(q.k, key).map(function (o) { var v = mVal(q, o, key), c = o[2].filter(function (x) { return x[0] === v; })[0]; return i === 1 && /^(no|asis|std)$/.test(v) ? '' : c[i]; }).filter(Boolean); }
  // 도면에 적는 짧은 글 · 지시서와 물량표에 적는 글
  function mTag(q) { if (iconMode || !METH[q.k]) return ''; var a = mPick(q, 2).slice(0, 3), k = q.k; if (k === 'wallN' || k === 'ceil') a = [a.join(' ')]; if (k === 'zen') a.push('높이 ' + (q.hm || 1000)); else if (k === 'wp') a.push('올림 ' + (q.hm || 1200)); else if (k === 'ins') a = [a[0] + ' ' + mThick(q) + 'T']; return a.length ? ' ' + a.join('·') : ''; }
  function mText(q) { if (!METH[q.k]) return ''; var a = mPick(q, 1), k = q.k; if (k === 'zen') a.unshift('높이 ' + (q.hm || 1000) + ' · 폭 ' + (q.wm || 150)); else if (k === 'wp') a.push('벽 올림 ' + (q.hm || 1200)); else if (k === 'ins') a.push('두께 ' + mThick(q) + 'T'); else if (k === 'edge' && q.hm) a.push('높이 ' + q.hm); return a.join(' · '); }
  function cornersOut(P) { var n = P.length, sg = sArea(P) > 0 ? 1 : -1, c = 0; for (var i = 0; i < n; i++) { var a = P[(i + n - 1) % n], b = P[i], d = P[(i + 1) % n], x1 = b[0] - a[0], y1 = b[1] - a[1], x2 = d[0] - b[0], y2 = d[1] - b[1], cr = (x1 * y2 - y1 * x2) / ((Math.hypot(x1, y1) || 1) * (Math.hypot(x2, y2) || 1)); if (cr * sg < -0.5) c++; } return c; }
  // 공법에 딸린 물량: [이름, 수량, 단위]. 도면에서 바로 나오는 것만 낸다(㎡당 소요량 같은 계수는 넣지 않는다).
  //   석고보드 한 장 900×1800 = 1.62㎡, 시멘트 벽돌 반 장 쌓기(0.5B) ㎡당 75장 · 한 장 쌓기(1.0B) 149장 — 건축 표준 수치
  function mExtra(q, c) { var k = q.k, o = [], g = function (id) { return mGet(q, id); }, n, v;
    if (k === 'paper') { if (g('old') === 'strip') o.push(['기존 벽지 제거', c.qty, '㎡']); if (g('prep') === 'all') o.push(['올퍼티', c.qty, '㎡']); if (g('bead') === 'yes') { n = cornersOut(q.pts); if (n) o.push(['코너비드(각대) · 볼록 모서리', n * c.Hm, 'm']); } v = g('lining'); if (v !== 'none' && c.wall > 0) o.push([(v === 'float' ? '부직포' : v === 'tri' ? '삼중지' : '네바리') + ' 초배 · 벽', c.wall, '㎡']); }
    else if (k === 'paint') { if (g('prep') === 'all') o.push(['올퍼티', c.qty, '㎡']); }
    else if (k === 'tileW' || k === 'tileF') { if (g('old') === 'strip') o.push(['기존 타일 철거', c.qty, '㎡']); if (g('set') === 'sand') o.push(['사모래 물매 바탕', c.qty, '㎡']); }
    else if (k === 'sink' && root.JJKitchen) { var kr = kitLayout(q); if (kr) { var kb = kr.L.bom; o.push(['상판 (깊이 ' + kr.L.o.depth + ')', kb.상판_m, 'm'], ['하부장', kb.하부장_m, 'm'], ['상부장', kb.상부장_m, 'm'], ['문짝', kb.문짝, '짝'], ['서랍', kb.서랍, '개'], ['경첩', kb.경첩, '개']); } }   // 2026-11-14 싱크대 설계 모듈 수량
    else if (k === 'zen') { var w = (q.wm || 150) / 1000, B1 = (q.wm || 150) >= 180; o.push(['조적 ' + (B1 ? '한 장 쌓기' : '반 장 쌓기'), c.L * c.h, '㎡'], ['시멘트 벽돌', Math.ceil(c.L * c.h * (B1 ? 149 : 75)), '장']); if (g('top') === 'tile') o.push(['타일 붙임 · 앞면과 윗면', c.L * c.h + c.L * w, '㎡']); else o.push(['타일 붙임 · 앞면', c.L * c.h, '㎡'], ['상판', c.L, 'm']); }
    else if (k === 'wp') { o.push(['바닥 방수', c.A, '㎡'], ['벽 방수', c.per * c.h, '㎡']); if (g('corner') === 'yes') o.push(['모서리 보강', c.per + q.pts.length * c.h, 'm']); }
    else if (k === 'wallN') { o.push(['석고보드 900×1800 · 손실 전', c.L * c.h * Number(g('side')) * Number(g('ply')) / 1.62, '장']); if (g('fill') === 'yes') o.push(['흡음재', c.L * c.h, '㎡']); if (g('back') === 'yes') o.push(['합판 보강 · 벽 전체일 때', c.L * c.h, '㎡']); }
    else if (k === 'ceil') { o.push(['석고보드 900×1800 · 손실 전', c.A * Number(g('ply')) / 1.62, '장']); if (g('edge') === 'minus') o.push(['마이너스 몰딩', c.per, 'm']); }
    else if (k === 'floor') { v = g('sub'); if (v === 'strip') o.push(['기존 바닥 철거·본드 갈아내기', c.A, '㎡']); else if (v === 'level') o.push(['수평 몰탈', c.A, '㎡']); if (g('weld') === 'yes' && /janpan/.test(reqKey(q))) o.push(['이음 용착', 0, '']); if (/maru/.test(reqKey(q))) { var fp = g('pat'), ls = fp === 'herr' || fp === 'chev' ? 0.15 : fp === 'diag' || fp === 'block' ? 0.1 : 0.05; o.push(['마루 자투리 여유 ' + Math.round(ls * 100) + '%', c.A * ls, '㎡']); } }
    else if ((k === 'wire' || k === 'pipe') && g('how') === 'chase') o.push(['벽 홈파기·미장 보수', c.L, 'm']);
    return o.filter(function (e) { return e[2]; }); }
  // 공법에 따라 기준표 자재에서 빼는 것 (공법 물량으로 따로 내거나, 그 공법에서는 쓰지 않는 자재)
  function mDrop(q) { var k = q.k, a = [], v; if (k === 'wallN' || k === 'ceil') a.push('석고보드'); else if (k === 'zen') { a.push('벽돌'); if (mGet(q, 'top') === 'tile') a.push('상판'); }
    else if (k === 'tileW' || k === 'tileF') { v = mGet(q, 'set'); if (v !== 'bond') a.push('압착본드'); if (v === 'bond' || v === 'epoxy' || v === 'mortar' || v === 'sand') a.push('압착시멘트'); v = mGet(q, 'joint'); a.push(v === 'cement' ? '에폭시 줄눈' : '^줄눈'); if (shapes.some(function (x) { return x.t === 'wk' && x.k === 'edge'; })) a.push('코너비트'); }
    return a.length ? new RegExp(a.join('|')) : null; }
  // 실무에서 말이 안 되거나 빠뜨리기 쉬운 조합 알림 (2026-11-11). 막지는 않고 붉은 글로 알려 준다.
  function mWarn(q) { if (q.t !== 'wk' || !METH[q.k]) return []; var k = q.k, w = [], g = function (id) { return mGet(q, id); }, key = reqKey(q), rm = shapeRoom(q), kd = rm ? (rm.kind || kindOf(rm.name)) : '', has = function (kk) { return shapes.some(function (x) { return x.t === 'wk' && x.k === kk && (!rm || shapeRoom(x) === rm); }); };
    if (k === 'paper') { if (/silk/.test(key) && g('old') === 'over') w.push('실크 벽지는 덧방하지 않습니다. 기존 벽지를 제거해야 합니다.'); if (/hapji/.test(key) && g('lining') === 'float') w.push('합지에 부직포 띄움 초배는 드뭅니다. 맞는지 확인하세요.'); }
    else if (k === 'tileW' || k === 'tileF') { var st = g('set'); if (g('old') === 'over' && (st === 'mortar' || st === 'sand')) w.push('덧방에는 떠발이·사모래 붙임을 쓰지 않습니다. 압착·본드·에폭시 가운데 고르세요.'); if (st === 'bond' && (k === 'tileF' || kd === '욕실')) w.push('본드 붙임은 바닥과 물 닿는 곳에 쓰지 않습니다.'); if (g('size') === 'big' && st !== 'press2' && st !== 'epoxy') w.push('600×1200 이상 큰 타일은 개량압착이나 에폭시로 붙입니다.'); if (kd === '욕실' && g('old') === 'strip' && !has('wp')) w.push('철거 후 시공인데 이 욕실에 방수 구역이 없습니다.'); }
    else if (k === 'zen') { if (!has('wp')) w.push('젠다이를 쌓는 욕실에 방수 구역이 없습니다.'); }
    else if (k === 'dmL') { if (g('kind') === 'conc') w.push('콘크리트 벽 철거는 관리사무소와 구청에 먼저 확인해야 하는 공사입니다.'); }
    else if (k === 'floor') { if (/maru/.test(key) && g('sub') === 'asis') w.push('기존 바닥이 장판이나 마루면 걷어 내고 본드를 갈아내야 강마루를 붙일 수 있습니다. 바탕을 확인하세요.'); if (/maru/.test(key)) { var fpt = g('pat'), fmk = g('mk'), ffx = g('fix'); if ((fpt === 'herr' || fpt === 'chev') && ffx === 'click') w.push('헤링본·쉐브론은 조각이 짧아 접착 시공이 기본입니다. 조립 시공은 전용 제품일 때만 됩니다.'); if ((fpt === 'herr' || fpt === 'chev') && fmk !== 'spc') w.push('헤링본·쉐브론은 전용 규격 마루(짧은 쪽, 좌우 짝)를 따로 주문해야 합니다. 일자용 마루로는 못 깝니다.'); if (fmk === 'ganghwa' && ffx === 'glue') w.push('강화마루는 깔개를 깔고 조립하는 방식입니다. 난방 바닥에는 열이 늦게 올라옵니다.'); if (fmk === 'won') w.push('원목마루는 물과 찍힘에 약하고 난방에 틈이 벌어질 수 있습니다. 난방용 제품인지 확인하세요.'); } }
    return w; }
  function warnAll() { var o = [], seen = {}; shapes.forEach(function (q) { if (q.t !== 'wk') return; var rm = shapeRoom(q); mWarn(q).forEach(function (t) { var id = (rm ? rm.name : '') + t; if (seen[id]) return; seen[id] = 1; o.push((rm ? rm.name + ' ' : '') + SYMS[q.k][1] + ' — ' + t); }); }); return o; }
  function takeEx(r) { return r.exo.map(function (n) { var e = r.ex[n]; return n + ' ' + (e[1] === '장' ? Math.ceil(e[0] - 1e-6) : takeNum(R2(e[0]))) + e[1]; }).join(' · '); }
  function mSel(attr, id, o, v) { return '<div class="jje-row jje-mrow"><label>' + o[1] + '</label><select ' + attr + '="' + id + '">' + o[2].map(function (c) { return '<option value="' + c[0] + '"' + (c[0] === v ? ' selected' : '') + '>' + c[1] + '</option>'; }).join('') + '</select></div>'; }
  function methPane() { var k = wk.k, key = rqPick[k] || (Array.isArray(REQ[k]) ? REQ[k][0] : ''), os = mOpts(k, key), q = { k: k }; if (!os.length) return '';
    return '<div class="jje-h">공법 — 시공 순서대로</div>' + os.map(function (o) { return mSel('data-m', k + '.' + o[0], o, mVal(q, o, key)); }).join('') + '<p class="jje-p" style="margin-top:6px">여기서 고른 공법으로 다음부터 놓입니다. 이미 놓은 자리는 「선택」으로 눌러 바꿉니다.</p>'; }
  // ── 견적서에 따로 넣는 항목 (2026-11-11): 견적에는 들어가는데 도면 기호도 없고 콘솔 물량 묶음표(takeoff-map)에도 아직 없는 줄.
  //   물량 칸에서 체크하면 물량표와 견적 의뢰 묶음(메모)에 「1식」으로 실린다. 콘솔 묶음표에 들어가면 여기서 뺀다.
  var XITEMS = {
    preparation: [['x_highRise', '초고층 반출 인력 (승강기 대기·왕복)'], ['x_hoist', '자재 양중'], ['x_evFee', '승강기 사용료 (관리사무소 실비)'], ['x_coordi', '코디비 · 현장 대리인 비용']],
    demolition: [['x_floorStrip', '기존 마루·장판 철거와 본드 갈아내기'], ['x_bathStrip', '욕실 타일·도기·천장재 철거'], ['x_helper', '잡부'], ['x_wasteExtra', '폐기물 추가분 (붙박이장·가구)']],
    plumbing: [['x_coreDrill', '코어 드릴 (위치·용도·관리사무소 승인)'], ['x_sinkPipe', '싱크대 배관 연장'], ['x_bathDrainMove', '욕실 급배수 위치 변경 (벽 배수·매립 수전)'], ['x_gasCap', '가스 배관 막음']],
    lighting: [['x_elecBase', '전기 기본 품 (기존 조명 철거·결선·배선 점검)'], ['x_lightMove', '등기구 위치 조정·매입 타공 품'], ['x_wireMat', '배선·부자재 (전선·접지선·난연관)'], ['x_dedicated', '전용선 신설 (인덕션·식기세척기·건조기)'], ['x_euroBox', '매립 박스 교체 (유럽형 스위치·콘센트)'], ['x_lightPatch', '기존 등 자리 막음·천장 보수']],
    carpentry: [['x_baseLabor', '기본 목공 품'], ['x_woodMat', '목재·부자재'], ['x_trim9', '9mm 문선 마감 (문틀 둘레 석고·퍼티)'], ['x_bathDoor', '욕실문 (문짝 + 문틀)'], ['x_bathCeil', '욕실 천장 (방수 석고보드·도장·방습등)']],
    tile: [['x_tileSub', '타일 접착·줄눈·부자재'], ['x_tileLabor', '타일공·조공 품'], ['x_cornerFinish', '모서리 마감 (졸리컷·코너비드)']],
    bathroom: [['x_slope', '바닥 구배 재시공'], ['x_showerFaucet', '샤워 수전'], ['x_basinFaucet', '세면 수전'], ['x_bathCabinet', '욕실 맞춤 수납장'], ['x_floorDrain', '바닥 배수구 (일반·트렌치)']],
    painting: [['x_paintLabor', '도장공 품']],
    wallpaper: [['x_lining', '초배 (부직포·삼중지 띄움)'], ['x_stripOld', '기존 벽지 제거'], ['x_cornerBead', '코너 각대·모서리 직각 잡기'], ['x_delivery', '화물 배송비 (도배·바닥 자재)']],
    film: [['x_midDoorFilm', '중문 필름']],
    etc: [['x_cleaning', '입주 청소'], ['x_silicone', '마감 실리콘 (창틀·걸레받이·주방·욕실)']]
  };
  function xMerge() { if (!MAP || MAP._x) return; MAP._x = 1; Object.keys(XITEMS).forEach(function (w) { XITEMS[w].forEach(function (a) { var key = w + '.' + a[0]; if (!MAP.items[key]) MAP.items[key] = { work: w, group: '견적서에 따로 넣는 항목', label: a[1], measure: null, unit: '', mats: [], labor: [], add: true }; }); }); }
  // ── 실시간 예상 공사비 (2026-11-11 박 대표: 「캐드에서 물량을 찍을수록 즉석에서 견적이」 「합계는 실시간, 내역은 단추 뒤」)
  //   단가는 콘솔이 내보내는 공개 값(?type=cad_price: 자재키 → 단가, 기술자 → 하루 단가, 따로 넣는 항목 단가)만 쓴다. 못 받으면 금액 줄을 아예 안 보인다.
  //   금액은 도면에서 바로 셈한 어림이다 — 정밀 견적은 코디가 검토해 따로 보낸다. 공법에 딸린 물량(초배 등)은 아직 금액에 안 들어간다.
  var PRICE = null, priceState = '';
  function priceLoad(cb) {
    if (PRICE || priceState === 'load' || priceState === 'none') return; if (!OPT.priceUrl) { priceState = 'none'; return; } priceState = 'load';
    var use = function (j) { if (j && j.자재 && Object.keys(j.자재).length) { PRICE = j; priceState = 'ok'; if (cb) cb(); return true; } return false; };
    try { var c = JSON.parse(localStorage.getItem('jj_cad_price') || 'null'); if (c && c.t && Date.now() - c.t < 6 * 3600000 && use(c.d)) return; } catch (e) {}
    try { fetch(OPT.priceUrl, { redirect: 'follow' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (use(j)) { try { localStorage.setItem('jj_cad_price', JSON.stringify({ t: Date.now(), d: j })); } catch (e) {} } else priceState = 'none'; }, function () { priceState = 'none'; }); } catch (e) { priceState = 'none'; }
  }
  function costCtx(rows) {
    var sumW = function (w) { return rows.reduce(function (a, r) { return a + (r.work === w && r.unit === '㎡' && !r.chk ? r.qty : 0); }, 0); }, cnt = function (ks) { return shapes.filter(function (q) { return q.t === 'wk' && ks.indexOf(q.k) >= 0 && (q.st || 'new') !== 'keep' && q.st !== 'remove'; }).length; };
    var mm = mmpp(), inner = 0; rooms().forEach(function (q) { if (mm && !/베란다|발코니|다용도|실외기/.test(q.name)) inner += pxArea(q.pts) * mm * mm / 1e6; });
    var baths = rooms().filter(function (q) { return (q.kind || kindOf(q.name)) === '욕실'; }).length, bathUse = baths && rows.some(function (r) { return /^(tile\.tileBathroom|bathroom\.)/.test(r.key || ''); }) ? baths : 0;
    return { '식': 1, '도배㎡': sumW('wallpaper'), '바닥㎡': sumW('flooring'), '타일㎡': sumW('tile'), '욕실': bathUse, '문': cnt(['doorN']), '스위치콘센트': cnt(['sw', 'ol']), '매입등12': Math.ceil(cnt(['dl']) / 12), '평': Math.round(inner * 1.1 / 3.3058 * 10) / 10 };
  }
  function rowCost(r, ctx) {
    var x = PRICE.따로 && PRICE.따로[r.key]; if (x) { var b = ctx[x[1]] || 0; return { amt: Math.round(x[0] * b), how: x[1] === '식' ? '1식' : takeNum(R2(b)) + ' × ' + x[0].toLocaleString('ko-KR') + '원 (' + x[1].replace(/\d+$/, '') + ' 기준)', none: !b }; }
    var dg = PRICE.도급 || {}, dk = r.key && (/원목/.test(r.meth || '') && dg[r.key + '|원목'] ? r.key + '|원목' : /강화/.test(r.meth || '') && dg[r.key + '|강화'] ? r.key + '|강화' : r.key); if (dk && dg[dk] && !r.chk) return { amt: Math.round(dg[dk] * r.qty), how: '㎡당 ' + dg[dk].toLocaleString('ko-KR') + '원 (자재·시공 일체)' };
    var it = r.it; if (!it || (r.chk && r.noBom)) return { amt: 0, none: true };
    var u = 0, miss = 0; (it.mats || []).forEach(function (m) { var p = PRICE.자재[m.k]; if (p) u += p * m.q; else miss++; }); (it.labor || []).forEach(function (l) { var p = PRICE.노무[l.n]; if (p) u += p * l.d; else miss++; });
    return { amt: Math.round(u * r.qty), none: !u, part: !!(u && miss) };
  }
  function costAll() {
    if (!PRICE || !MAP || !mmpp()) return null; var rows = takeRows(), ctx = costCtx(rows), tot = 0, cats = {}, none = [], lines = [];
    rows.forEach(function (r) { var c = rowCost(r, ctx), i = takeCat(r); if (c.none) { none.push(r.label); return; } tot += c.amt; cats[i] = (cats[i] || 0) + c.amt; lines.push({ cat: i, label: r.label, qty: r.qty, unit: r.unit, amt: c.amt, how: c.how || '', part: c.part }); });
    // 견적서에는 들어가는데 그림에는 없는 것(초배·품·보양·폐기물 등)을 견적서와 같은 셈으로 채운다 — 화면이 견적보다 작지 않게 (assets/cad_cost.js, 2027-01-01)
    if (root.JJCadCost && rows.length) { var mm = mmpp(), m2 = function (q) { return pxArea(q.pts) * mm * mm / 1e6; }, info = { 넓이: 0, 문: shapes.filter(function (q) { return q.t === 'door' && !/현관|발코니|베란다/.test(q.name || ''); }).length, 도배바닥: 0, 욕실수: 0, 욕실바닥: 0 }, seen = [], area = [], bR = [], bOut = 0;
      rooms().forEach(function (q) { if (!/발코니|베란다|실외기|피트|대피/.test(q.name + (q.kind || kindOf(q.name)))) info.넓이 += m2(q); });
      shapes.forEach(function (q) { if (q.t !== 'wk' || q.opt || q.st === 'keep' || q.st === 'remove') return; var rm = shapeRoom(q), n;
        if (q.k === 'paper' && q.f === 'a') { n = rm ? seen.indexOf(rm) : -1; if (n < 0) { n = seen.length; seen.push(rm || q); area.push({ both: 0, wall: 0, ceil: 0 }); } area[n][mGet(q, 'area') || 'both'] += m2(q); }   // 벽만·천장만을 따로 그려도 바닥은 한 번, 쪼개 그리면 더함
        else if ((q.k === 'tileF' || q.k === 'tileW') && reqKey(q) === 'tile.tileBathroom') { if (rm) { if (bR.indexOf(rm) < 0) { bR.push(rm); info.욕실바닥 += m2(rm); } } else if (q.f === 'a') { bOut++; info.욕실바닥 += m2(q); } } });
      info.도배바닥 = area.reduce(function (a, b) { return a + b.both + Math.max(b.wall, b.ceil); }, 0); info.욕실수 = bR.length + bOut;
      var more = root.JJCadCost.fit(rows, function (r) { var c = rowCost(r, ctx); return c.none ? 0 : c.amt; }, info); more.forEach(function (x) { var i = takeCat({ work: x.work, chk: true }); tot += x.amt; cats[i] = (cats[i] || 0) + x.amt; lines.push({ cat: i, label: x.label, qty: 1, unit: '식', amt: x.amt, how: '그림에는 없지만 꼭 드는 것' }); });
      none = none.filter(function (n) { return !rows.some(function (r) { return r.label === n && root.JJCadCost.covers(r.key, more.works || []); }); }); }
    return { tot: tot, cats: cats, none: none, lines: lines, n: rows.length };
  }
  function won10(v) { v = Math.round(v / 100000) * 10; return v >= 10000 ? (Math.floor(v / 10000) + '억' + (v % 10000 ? ' ' + (v % 10000).toLocaleString('ko-KR') + '만' : '')) : v.toLocaleString('ko-KR') + '만'; }
  function costRange(t) { t = Math.ceil(t / 100000) * 100000; return '약 ' + won10(t) + '~' + won10(t * 1.15) + ' 원'; }
  function costDraw() {
    var el = $('jjeCost'); if (!el) return; if (!PRICE || !MAP) { el.style.display = 'none'; if (OPT.priceUrl && !MAP) mapLoad(function () { costDraw(); }); return; }
    if (!mmpp() && shapes.some(function (q) { return q.t === 'wk'; })) { el.style.display = ''; el.textContent = '전용면적으로 척도를 맞추면 예상 공사비가 나옵니다.'; return; }
    var c = costAll(); if (!c || !c.n) { el.style.display = 'none'; return; }
    el.style.display = ''; el.innerHTML = '예상 공사비 <b>' + (c.tot > 0 ? costRange(c.tot) : '셈하는 중') + '</b> <span style="color:#6B6B6B">부가세 별도 · 도면 어림</span> <button type="button" class="jje-b" data-a="pane" data-v="take" style="margin-left:6px">내역 보기</button>';
  }
  function mapLoad(cb) { if (MAP) return cb(); if (mapState === 'load') return; mapState = 'load'; var done = function (ok) { mapState = ok ? 'ok' : 'fail'; cb(); };
    try { fetch((OPT.root || '') + 'data/takeoff-map.json?v=20261111').then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (j && j.items) { MAP = j; xMerge(); } done(!!MAP); }, function () { done(false); }); } catch (e) { done(false); } }
  function shapeCenter(q) { if (q.f === 'p') return [q.x, q.y]; if (q.f === 'l') return q.loop ? centroid(q.pts.slice(0, -1)) : [(q.pts[0][0] + q.pts[q.pts.length - 1][0]) / 2, (q.pts[0][1] + q.pts[q.pts.length - 1][1]) / 2]; return centroid(q.pts); }
  // 선은 벽 위에 놓이는 일이 많아, 가운데가 방 밖이면 선의 양옆을 조금 들여다보고 방을 찾는다
  function shapeRoom(q) { var c = shapeCenter(q), r = roomAt(c[0], c[1]); if (r || q.f !== 'l' || q.loop || q.pts.length < 2) return r; var a = q.pts[0], b = q.pts[q.pts.length - 1], L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, nx = -(b[1] - a[1]) / L, ny = (b[0] - a[0]) / L, d = U() * 0.7;
    return roomAt(c[0] + nx * d, c[1] + ny * d) || roomAt(c[0] - nx * d, c[1] - ny * d) || roomAt(c[0] + nx * d * 2.2, c[1] + ny * d * 2.2) || roomAt(c[0] - nx * d * 2.2, c[1] - ny * d * 2.2); }
  function reqCandsOf(q) { var c = REQ[q.k]; if (typeof c === 'function') { var r = shapeRoom(q); return c(r ? (r.kind || kindOf(r.name)) : ''); } return c || []; }
  function reqCands(k, x, y) { var c = REQ[k]; if (typeof c === 'function') { var r = roomAt(x, y); return c(r ? (r.kind || kindOf(r.name)) : ''); } return c || []; }
  function reqKey(q) { if (q.rq) return q.rq; var key = reqCandsOf(q)[0] || ''; if ((q.k === 'sw' || q.k === 'ol' || q.k === 'od') && q.st === 'move') key = 'lighting.outletMove'; return key; }
  function reqLabel(key) { var it = MAP && MAP.items[key]; return it ? it.label.replace(/\s*\(.*\)$/, '') : key; }
  function rqStamp(q) { if (q && q.t === 'wk' && rqPick[q.k] && reqCandsOf(q).indexOf(rqPick[q.k]) >= 0) q.rq = rqPick[q.k];
    // 놓는 순간의 공법을 도형에 적어 둔다 — 나중에 기본 공법을 바꿔도 이미 놓은 자리는 바뀌지 않는다
    if (q && q.t === 'wk' && METH[q.k]) { var mk = reqKey(q); q.m = q.m || {}; METH[q.k].forEach(function (o) { if (!q.m[o[0]]) q.m[o[0]] = mVal({ k: q.k }, o, mk); }); } return q; }
  function takeRows() {
    var mm = mmpp(), Hm = ceilH / 1000, M = measureAll(), by = {}, order = [], bathSeen = {};
    shapes.forEach(function (q, qi) { if (q.t !== 'wk' || q.opt) return; var S = SYMS[q.k]; if (!S) return; var st = q.st || 'new'; if (st === 'keep' || (st === 'remove' && S[0] !== '철거')) return;   /* 2026-11-14 선택 공사(별도 견적)는 기본 물량·공사비에서 뺀다 */
      var key = reqKey(q), c = shapeCenter(q), rm = shapeRoom(q), rname = rm ? rm.name : '', kd = rm ? (rm.kind || kindOf(rm.name)) : '', it = MAP && MAP.items[key], qty = 0, unit = '', how = '', L = 0, A = 0, per = 0, wall = 0, h = Hm;
      if (q.f === 'p') { qty = 1; unit = (it && it.unit) || '개'; if (key === 'bathroom.porcelain') { var bid = rname || ('x' + Math.round(c[0] / 50) + 'y' + Math.round(c[1] / 50)); if (bathSeen[bid]) return; bathSeen[bid] = 1; }
        if (q.k === 'core') { key = ''; }
        if (q.k === 'edge') { h = q.hm ? q.hm / 1000 : Hm; qty = h; unit = 'm'; how = '한 곳에 높이 ' + R2(h) + 'm'; } }
      else if (q.f === 'l') { L = mm ? lineLen(q.pts) * mm / 1000 : 0;
        if (q.k === 'zen') { h = (q.hm || 1000) / 1000; qty = 1; unit = '개소'; how = '길이 ' + R2(L) + 'm × 높이 ' + R2(h) + 'm × 폭 ' + (q.wm || 150) + 'mm'; }
        else if (it && it.measure === '면적') { h = q.hm ? q.hm / 1000 : (q.k === 'tileW' && kd === '주방' ? 0.8 : Hm); qty = L * h; unit = '㎡'; how = '길이 ' + R2(L) + 'm × 높이 ' + R2(h) + 'm'; } else { qty = L; unit = 'm'; } }
      else { A = mm ? pxArea(q.pts) * mm * mm / 1e6 : 0; unit = '㎡'; var pm = polyMeasure(q, mm); per = pm ? pm.perim : 0;
        if (q.k === 'wp') { h = (q.hm || 1200) / 1000; qty = 1; unit = '개소'; how = '바닥 ' + R2(A) + '㎡ + 벽 ' + R2(per * h) + '㎡ (둘레 ' + R2(per) + 'm × 올림 ' + R2(h) + 'm)'; }
        else if (q.k === 'paper' || q.k === 'paint') { var open = 0; if (rm && M && Math.abs(pxArea(rm.pts) - pxArea(q.pts)) < pxArea(rm.pts) * 0.1) { var mr = M.rooms.filter(function (r) { return r.name === rm.name; })[0]; if (mr) open = mr.openM2 || 0; }
          wall = Math.max(0, per * Hm - open); var ar = mGet(q, 'area') || 'both', hw = '벽 ' + R2(wall) + '㎡ (둘레 ' + R2(per) + 'm × ' + Hm + 'm − 창·문 ' + R2(open) + '㎡)', hc = '천장 ' + R2(A) + '㎡'; if (ar === 'wall') { qty = wall; how = hw; } else if (ar === 'ceil') { qty = A; how = hc; wall = 0; } else { qty = wall + A; how = hw + ' + ' + hc; } } else qty = A; }
      var mt = mText(q), id = (key || ('_' + q.k + (q.k === 'core' ? (q.dia || 100) + (q.at || '벽') : ''))) + '|' + mt, b = by[id];
      if (!b) { b = by[id] = { key: key, k: q.k, label: it ? (/^(sink\.brand|window\.full)/.test(key) ? (key.charAt(0) === 's' ? '싱크대 · ' : '샷시 · ') : '') + it.label : key ? key : (q.k === 'core' ? '타공 Ø' + (q.dia || 100) + ' ' + (q.at || '벽') : S[1]), work: it ? it.work : '', qty: 0, unit: unit, rooms: [], how: [], it: it || null, meth: mt, ex: {}, exo: [], drop: mDrop(q), noBom: q.k === 'ins' && mGet(q, 'kind') !== 'frame' }; order.push(id); }
      b.qty += qty; (b.ix = b.ix || []).push(qi); (b.per = b.per || []).push([rname || '공간 밖', qty, how || (q.f === 'a' ? '그린 구역 넓이 ' + R2(A) + '㎡' : q.f === 'l' ? '그린 선 길이 ' + R2(L) + 'm' : '도면 기호 1개 = 1' + unit)]); if (rname && b.rooms.indexOf(rname) < 0) b.rooms.push(rname); if (how) { how = (rname ? rname + ' — ' : '') + how; if (b.how.indexOf(how) < 0) b.how.push(how); }
      mExtra(q, { L: L, A: A, per: per, wall: wall, qty: qty, Hm: Hm, h: h }).forEach(function (e) { if (!b.ex[e[0]]) { b.ex[e[0]] = [0, e[2]]; b.exo.push(e[0]); } b.ex[e[0]][0] += e[1]; }); });
    Object.keys(chk).forEach(function (key) { if (!chk[key] || order.some(function (id) { return by[id].key === key; })) return; var it = MAP && MAP.items[key]; if (!it || areaSym(key)) return; by[key] = { key: key, label: it.label, work: it.work, qty: 1, unit: it.measure === '개수' && it.unit ? it.unit : '식', rooms: [], how: [], it: it, chk: true, meth: '', ex: {}, exo: [], noBom: it.measure === '면적' || it.measure === '길이' }; order.push(key); });
    return order.map(function (id) { by[id].qty = R2(by[id].qty); return by[id]; });
  }
  // ── 2026-11-26 도면 근거 연결·확인 필요·창호 일람표·산출근거 엑셀 (콘파 철골 물량 화면, 스케치업 자동 도면 도구를 참고)
  var hiIx = [], hiT = 0;
  function hiSet(ix, msg) { hiIx = (ix || []).slice(); clearTimeout(hiT); hiT = setTimeout(function () { hiIx = []; redraw(); }, 9000); redraw(); if (msg) toast(msg); }
  function hiDraw(g, u) { if (!hiIx.length) return; g.save(); g.strokeStyle = '#e8590c'; g.fillStyle = 'rgba(232,89,12,0.14)'; g.lineWidth = Math.max(2.5, u / 4); g.setLineDash([]);
    hiIx.forEach(function (i) { var q = shapes[i]; if (!q) return;
      if (q.pts && q.pts.length) { pathOf(g, q.pts, q.t === 'room' || q.f === 'a'); if (q.t === 'room' || q.f === 'a') g.fill(); g.stroke(); }
      else if ('x1' in q) { g.beginPath(); g.moveTo(q.x1, q.y1); g.lineTo(q.x2, q.y2); g.lineWidth = Math.max(5, u / 2); g.stroke(); g.lineWidth = Math.max(2.5, u / 4); }
      else if ('x' in q) { g.beginPath(); g.arc(q.x, q.y, (q.r || u * 0.62) + u * 0.45, 0, Math.PI * 2); g.fill(); g.stroke(); } }); g.restore(); }
  // 확인 필요 — 사람이 봐야 할 곳을 자동으로 골라 목록으로 (누르면 도면에서 그곳을 보여 준다)
  function planCheck() { var o = [], mm = mmpp(), R = [], tol = mm ? Math.max(6, 400 / mm) : 12, add = function (t, ix, lv) { o.push({ t: t, ix: ix || [], lv: lv || 2 }); };
    shapes.forEach(function (q, i) { if (q.t === 'room' && q.pts && q.pts.length >= 3) R.push([q, i]); });
    if (!R.length) return [{ t: '공간이 아직 없습니다. 평면도를 올리거나 「방 면적」으로 공간을 그려 주세요.', ix: [], lv: 1 }];
    if (!mm) add('척도가 없어 길이·면적이 모두 0으로 나옵니다. 「측정」에서 전용면적으로 척도를 맞춰 주세요.', [], 1);
    var names = {}; R.forEach(function (x) { var q = x[0], nm = String(q.name || '').trim();
      if (!nm || nm === '공간') add('이름 없는 공간 — 어떤 공간인지 정해야 바닥·도배 물량이 맞게 나뉩니다.', [x[1]]);
      else (names[nm] = names[nm] || []).push(x[1]);
      if (mm) { var a = pxArea(q.pts) * mm * mm / 1e6;
        if (a < 0.6) add((nm || '공간') + ' 넓이가 ' + R2(a) + '㎡로 너무 작습니다. 잘못 잡힌 조각일 수 있습니다.', [x[1]]);
        else if (a > 70) add((nm || '공간') + ' 넓이가 ' + R2(a) + '㎡로 너무 큽니다. 여러 공간이 한 덩어리로 잡혔을 수 있습니다.', [x[1]]);
        if (q.a0 && q.a0.area > 0 && Math.abs(a - q.a0.area) / q.a0.area > 0.12) add((nm || '공간') + ' — 평면도 표기 ' + R2(q.a0.area) + '㎡, 그린 도면 ' + R2(a) + '㎡ (' + Math.round((a / q.a0.area - 1) * 100) + '%). 경계를 확인해 주세요.', [x[1]]); }
      for (var k = 0; k < q.pts.length; k++) { var A = q.pts[k], B = q.pts[(k + 1) % q.pts.length], C = q.pts[(k + 2) % q.pts.length], cr = (B[0] - A[0]) * (C[1] - B[1]) - (B[1] - A[1]) * (C[0] - B[0]), la = Math.hypot(B[0] - A[0], B[1] - A[1]), lb = Math.hypot(C[0] - B[0], C[1] - B[1]); if (la > 1 && lb > 1 && Math.abs(cr) / (la * lb) > 0.05 && Math.abs(cr) / (la * lb) < 0.97) { add((nm || '공간') + ' 모서리가 비스듬합니다(직각이 아님). 일부러 그런 벽이 아니면 꼭짓점을 맞춰 주세요.', [x[1]], 3); break; } } });
    Object.keys(names).forEach(function (nm) { if (names[nm].length > 1) add('「' + nm + '」이 ' + names[nm].length + '곳입니다. 방1·방2처럼 나눠야 공간별 물량이 섞이지 않습니다.', names[nm], 3); });
    for (var i = 0; i < R.length; i++) for (var j = i + 1; j < R.length; j++) { var P = R[i][0].pts, Q = R[j][0].pts, ci = centroid(P), cj = centroid(Q); if (inPoly(ci, Q) || inPoly(cj, P)) add((R[i][0].name || '공간') + '과 ' + (R[j][0].name || '공간') + '이 겹칩니다. 바닥 면적이 두 번 셈해질 수 있습니다.', [R[i][1], R[j][1]], 1); }
    shapes.forEach(function (q, i) { if (q.t !== 'win' && q.t !== 'door') return; var mx = (q.x1 + q.x2) / 2, my = (q.y1 + q.y2) / 2, d = 1e9; R.forEach(function (x) { d = Math.min(d, polyD(mx, my, x[0].pts, true)); }); var nm = q.name || (q.t === 'win' ? '창' : '문');
      if (d > tol) add(nm + '이 어느 벽에도 붙어 있지 않습니다. 도배 면적에서 빠지지 않습니다.', [i]);
      else if (!q.h) add(nm + ' 높이가 없어 도배 면적에서 빼지 못했습니다. 선택해서 높이를 넣어 주세요.', [i], 3); });
    warnAll().forEach(function (t) { add(t, [], 2); });
    return o.sort(function (a, b) { return a.lv - b.lv; }); }
  function checkBlock() { var L = planCheck(); if (!L.length) return '<p class="jje-p" style="margin:0 0 10px;color:#2f6b3a">도면 점검: 확인할 곳이 없습니다.</p>';
    return '<div class="jje-h" style="color:#b4232a">확인 필요 ' + L.length + '건 <span style="font-weight:400;font-size:14px;color:#6B6B6B">누르면 도면에서 그곳을 보여 줍니다</span></div>' + L.slice(0, 14).map(function (c, i) { return '<p class="jje-p" data-a="ckHi" data-v="' + i + '" style="margin:0 0 4px;cursor:' + (c.ix.length ? 'pointer' : 'default') + ';color:' + (c.lv === 1 ? '#b4232a' : '#7a4b00') + '">' + (c.lv === 1 ? '꼭 ' : '') + esc(c.t) + '</p>'; }).join('') + (L.length > 14 ? '<p class="jje-p" style="color:#6B6B6B">그 밖 ' + (L.length - 14) + '건</p>' : ''); }
  // 창호 일람표 — 같은 폭·높이는 한 부호(창 W1, 문 D1)로 묶는다 (스케치업 도구의 「같은 크기 개구부는 정의 하나」 방식)
  function openSchedule() { var mm = mmpp(), R = rooms(), g = {}, out = []; if (!mm) return [];
    shapes.forEach(function (q, i) { if (q.t !== 'win' && q.t !== 'door') return; var w = Math.round(Math.hypot(q.x2 - q.x1, q.y2 - q.y1) * mm / 50) * 50, h = Math.round((q.h || 0) / 50) * 50, ty = q.t === 'win' ? '창' : '문', kind = String(q.name || ty).replace(/\s*\d+$/, ''), key = ty + '|' + kind + '|' + w + '|' + h, mx = (q.x1 + q.x2) / 2, my = (q.y1 + q.y2) / 2, best = null, bd = 1e9;
      R.forEach(function (r) { var d = polyD(mx, my, r.pts, true); if (d < bd) { bd = d; best = r; } });
      if (!g[key]) { g[key] = { ty: ty, kind: kind, w: w, h: h, n: 0, rooms: [], ix: [] }; out.push(g[key]); } var o = g[key]; o.n++; o.ix.push(i); if (best && o.rooms.indexOf(best.name) < 0) o.rooms.push(best.name); });
    var cW = 0, cD = 0; out.sort(function (a, b) { return a.ty === b.ty ? b.w - a.w : a.ty === '창' ? -1 : 1; }).forEach(function (o) { o.code = o.ty === '창' ? 'W' + (++cW) : 'D' + (++cD); }); return out; }
  function schedBlock() { var S = openSchedule(); if (!S.length) return ''; return '<div class="jje-h">창호 일람표 <span style="font-weight:400;font-size:14px;color:#6B6B6B">같은 크기끼리 한 부호 · 줄을 누르면 도면에 표시</span></div><table class="jje-qty"><tr class="tr"><td>부호 · 종류 · 폭×높이</td><td>개수</td></tr>' + S.map(function (o, i) { return '<tr data-a="schHi" data-v="' + i + '" style="cursor:pointer"><td><b>' + o.code + '</b> ' + esc(o.kind) + ' ' + o.w + '×' + (o.h || '높이 없음') + ' <span style="color:#6B6B6B">' + esc(o.rooms.join('·')) + '</span></td><td>' + o.n + '곳</td></tr>'; }).join('') + '</table>'; }
  // 할증률(자재 손실분) — 집지니 기본값. 공종 이름(work)으로 찾는다. 엑셀 「기준값」 장에 그대로 적는다.
  var LOSS = [['wallpaper', '도배', 0.10], ['tile', '타일', 0.05], ['flooring', '바닥(마루·장판)', 0.05], ['painting', '도장', 0.05], ['carpentry', '목공(석고보드·몰딩)', 0.05], ['demolition', '철거', 0], ['lighting', '전기', 0], ['plumbing', '설비', 0], ['bathroom', '욕실', 0], ['window', '창호', 0], ['sink', '가구', 0]];
  function lossOf(r) { var L = LOSS.filter(function (x) { return x[0] === r.work; })[0]; return L && (r.unit === '㎡' || r.unit === 'm') ? L[2] : 0; }
  function xlsxLib(cb) { if (root.XLSX) return cb(root.XLSX); var sc = doc.createElement('script'); sc.src = 'https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js'; sc.onload = function () { cb(root.XLSX || null); }; sc.onerror = function () { cb(null); }; doc.head.appendChild(sc); }
  function basisBook() { var rows = takeRows(), mm = mmpp(), M = measureAll(), today = new Date(), ds = today.getFullYear() + '-' + ('0' + (today.getMonth() + 1)).slice(-2) + '-' + ('0' + today.getDate()).slice(-2), cost = null; try { cost = costAll(); } catch (e) {}
    var head = [['집지니 물량 산출서', planName], ['만든 날', ds], ['천장 높이', ceilH + ' mm'], ['척도', mm ? '1화소 = ' + R2(mm) + ' mm' : '없음 — 면적·길이 물량 0'], []];
    var s1 = head.concat([['공정', '항목', '수량', '단위', '할증률(%)', '할증 후 수량', '공간']]); CATS.forEach(function (c, i) { rows.filter(function (r) { return takeCat(r) === i; }).forEach(function (r) { var ls = lossOf(r); s1.push([c[1], r.label, r.qty, r.unit, Math.round(ls * 100), R2(r.qty * (1 + ls)), r.rooms.join('·')]); }); });
    if (cost && cost.tot > 0) { s1.push([]); s1.push(['예상 공사비(어림, 부가세 별도)', costRange(cost.tot)]); }
    var s2 = [['공간', '종류', '바닥 면적(㎡)', '둘레(m)', '창·문 면적(㎡)', '항목', '수량', '단위']]; var seenNm = {}; rooms().forEach(function (r) { if (seenNm[r.name]) return; seenNm[r.name] = 1; var same = M ? M.rooms.filter(function (x) { return x.name === r.name; }) : [], mr = same.length ? { area: R2(same.reduce(function (a, x) { return a + x.area; }, 0)), perim: R2(same.reduce(function (a, x) { return a + x.perim; }, 0)), openM2: same.reduce(function (a, x) { return a + x.openM2; }, 0) } : null, first = true; rows.forEach(function (t) { (t.per || []).forEach(function (p) { if (p[0] !== r.name) return; s2.push([first ? r.name : '', first ? (r.kind || kindOf(r.name)) : '', first && mr ? mr.area : '', first && mr ? mr.perim : '', first && mr ? R2(mr.openM2) : '', t.label, R2(p[1]), t.unit]); first = false; }); }); if (first) s2.push([r.name, r.kind || kindOf(r.name), mr ? mr.area : '', mr ? mr.perim : '', mr ? R2(mr.openM2) : '', '(놓은 공사 없음)', '', '']); });
    var s3 = [['번호', '항목', '공간', '산출식', '수량', '단위', '도면 기호 수']], n = 0; rows.forEach(function (r) { (r.per && r.per.length ? r.per : [['', r.qty, r.chk ? '도면 밖 항목(체크)' : '']]).forEach(function (p) { s3.push([++n, r.label, p[0], p[2], R2(p[1]), r.unit, r.ix ? r.ix.length : 0]); }); });
    var s4 = [['기준', '값', '설명'], ['천장 높이', ceilH, 'mm · 벽 면적 = 둘레 × 천장 높이 − 창·문 면적'], ['주방 벽 타일 높이', 800, 'mm · 따로 넣지 않으면 이 높이로 셈'], ['방수 벽 올림', 1200, 'mm · 기본값'], []].concat([['할증률(자재 손실분)', '', '집지니 기본값. 면적(㎡)·길이(m) 항목에만 붙입니다']]).concat(LOSS.map(function (x) { return [x[1], Math.round(x[2] * 100) + '%', '']; }));
    var S = openSchedule(); if (S.length) { s4.push([]); s4.push(['창호 일람표', '', '']); s4.push(['부호', '종류', '폭×높이(mm)', '개수', '공간']); S.forEach(function (o) { s4.push([o.code, o.kind, o.w + '×' + (o.h || '?'), o.n, o.rooms.join('·')]); }); }
    var ck = planCheck(); if (ck.length) { s4.push([]); s4.push(['확인 필요', '', '']); ck.forEach(function (c) { s4.push([c.lv === 1 ? '꼭' : '', c.t]); }); }
    return [['총괄집계표', s1], ['공간별집계표', s2], ['산출근거', s3], ['기준값', s4]]; }
  function basisXlsx() { if (!takeRows().length) { toast('놓은 작업 기호가 없습니다.'); return; } var B = basisBook(), fn = '집지니_물량산출서_' + String(planName || '도면').replace(/[\\/:*?"<>|\s]+/g, '_').slice(0, 30) + '.xlsx';
    xlsxLib(function (X) { if (!X) { var csv = B.map(function (b) { return '[' + b[0] + ']\n' + b[1].map(function (r) { return r.map(function (c) { c = String(c == null ? '' : c); return /[",\n]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c; }).join(','); }).join('\n'); }).join('\n\n'), bl = new Blob(['﻿' + csv], { type: 'text/csv' }), a = doc.createElement('a'); a.href = URL.createObjectURL(bl); a.download = fn.replace(/xlsx$/, 'csv'); a.click(); toast('엑셀 도구를 못 불러와 CSV로 저장했습니다.'); return; }
      var wb = X.utils.book_new(); B.forEach(function (b) { var ws = X.utils.aoa_to_sheet(b[1]); ws['!cols'] = b[1].reduce(function (w, r) { r.forEach(function (c, i) { var L = String(c == null ? '' : c).length * (/[가-힣]/.test(String(c)) ? 2 : 1); w[i] = Math.max(w[i] || 6, Math.min(60, L + 2)); }); return w; }, []).map(function (w) { return { wch: w }; }); X.utils.book_append_sheet(wb, ws, b[0]); }); X.writeFile(wb, fn); toast('물량 산출서(4장)를 저장했습니다.'); }); }
  // 면적으로 세는 의뢰서 항목 → 그 항목을 넣는 구역 기호 (물량 칸에서 공간을 눌러 바로 넣는다)
  var AREA_SYM = null;
  function areaSym(key) { if (!AREA_SYM) { AREA_SYM = {}; ['floor', 'paper', 'paint', 'tileF', 'dmA'].forEach(function (k) { var c = REQ[k], L = typeof c === 'function' ? ['', '욕실', '현관', '발코니'].reduce(function (a, kd) { return a.concat(c(kd)); }, []) : (c || []); L.forEach(function (x) { if (!AREA_SYM[x]) AREA_SYM[x] = k; }); }); } var it = MAP && MAP.items[key]; return it && it.measure === '면적' ? (AREA_SYM[key] || '') : ''; }
  function areaAt(k, r) { for (var i = 0; i < shapes.length; i++) { var q = shapes[i]; if (q.t === 'wk' && q.k === k && q.f === 'a' && q.st !== 'keep' && q.pts.length === r.pts.length && Math.abs(pxArea(q.pts) - pxArea(r.pts)) < 2 && inPoly(centroid(q.pts), r.pts)) return i; } return -1; }
  function areaToggle(key, ri) { var k = areaSym(key), r = rooms()[ri]; if (!k || !r) return; var i = areaAt(k, r); snap(); sel = -1;
    if (i >= 0 && reqKey(shapes[i]) === key) { shapes.splice(i, 1); say(r.name + '에서 뺐습니다: ' + reqLabel(key)); }
    else if (i >= 0) { shapes[i].rq = key; delete shapes[i].m; rqStamp(shapes[i]); say(r.name + '에서 바꿨습니다: ' + reqLabel(key)); }
    else { var q = { t: 'wk', k: k, st: SYMS[k][0] === '철거' ? 'remove' : 'new', f: 'a', pts: r.pts.map(function (p) { return [p[0], p[1]]; }), rq: key }; rqStamp(q); shapes.push(q); var mm = mmpp(); say(r.name + ' 전체에 넣었습니다: ' + reqLabel(key) + (mm ? ' ' + R2(pxArea(r.pts) * mm * mm / 1e6) + '㎡' : '')); }
    if (hide[SYMS[k][0]]) { hide[SYMS[k][0]] = false; laySave(); layDraw(); } touch(); }
  // ───── 공사 고르기 (2026-11-12) — 체크 먼저 → 자동 반영 → 손으로 고치기 ─────
  //   할 공사를 체크하면 방마다 기호·구역을 알아서 놓고 물량을 바로 보여 준다. 올수리는 전부 켜 놓고 안 할 것을 끄는 방식(소거법).
  //   가벽 신설·타공·배관 옮기기·싱크대 자리처럼 집마다 다른 것은 자동으로 놓지 않는다(작업지시에서 직접 놓는다).
  //   자동으로 놓은 기호에는 au: '항목' 꼬리표가 붙고, 체크를 끄면 그 꼬리표의 기호만 지운다. 손으로 옮기거나 고쳐도 된다.
  var pick = {}, solo = '';
  function rk(r) { return r.kind || kindOf(r.name); }
  function isDry(r) { return /^(방|거실|주방|드레스룸|복도|알파룸)$/.test(rk(r)); }
  function isBath(r) { return rk(r) === '욕실'; }
  function isBal(r) { return /^(발코니|실외기실|대피공간|다용도실)$/.test(rk(r)); }
  function rM2(r) { var mm = mmpp(); return mm ? pxArea(r.pts) * mm * mm / 1e6 : 0; }
  function ptsIn(r, n) {   // 방 안에 n 개를 고르게
    var xs = r.pts.map(function (p) { return p[0]; }), ys = r.pts.map(function (p) { return p[1]; }), x0 = Math.min.apply(0, xs), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys), bw = x1 - x0, bh = y1 - y0, out = [];
    if (n <= 1) { var c0 = centroid(r.pts); return [inPoly(c0, r.pts) ? c0 : [(x0 + x1) / 2, (y0 + y1) / 2]]; }
    var cols = Math.max(1, Math.round(Math.sqrt(n * bw / Math.max(1, bh)))), rows = Math.max(1, Math.ceil(n / cols));
    for (var j = 0; j < rows; j++) for (var i = 0; i < cols; i++) { var p = [x0 + bw * (i + 0.5) / cols, y0 + bh * (j + 0.5) / rows]; if (inPoly(p, r.pts) && out.length < n) out.push(p); }
    return out.length ? out : [centroid(r.pts)];
  }
  function ptsWall(r, n) {   // 긴 벽부터 벽 가까이에 n 개
    var c = centroid(r.pts), u = U(), E = r.pts.map(function (a, i) { var b = r.pts[(i + 1) % r.pts.length]; return { a: a, b: b, L: Math.hypot(b[0] - a[0], b[1] - a[1]) }; }).sort(function (p, q) { return q.L - p.L; }), out = [];
    for (var i = 0; i < E.length && out.length < n; i++) { var e = E[i], m = [(e.a[0] + e.b[0]) / 2, (e.a[1] + e.b[1]) / 2], d = Math.hypot(c[0] - m[0], c[1] - m[1]) || 1, p = [m[0] + (c[0] - m[0]) / d * u * 0.7, m[1] + (c[1] - m[1]) / d * u * 0.7]; if (inPoly(p, r.pts)) out.push(p); }
    return out;
  }
  function aArea(k, r, st) { return { t: 'wk', k: k, st: st || 'new', f: 'a', pts: r.pts.map(function (p) { return [p[0], p[1]]; }) }; }
  function aLoop(k, r) { return { t: 'wk', k: k, st: 'new', f: 'l', loop: true, pts: r.pts.concat([r.pts[0]]).map(function (p) { return [p[0], p[1]]; }) }; }
  function aPt(k, p, rot) { var o = { t: 'wk', k: k, st: 'new', f: 'p', x: Math.round(p[0]), y: Math.round(p[1]) }; if (rot) o.rot = autoRot(p[0], p[1]); return o; }
  var LIGHT = {};   // 방 이름 → { 개수, 평균, 최소, 음영(%), 목표 } — 마지막 조명 계산 결과 (물량 표에 함께 보인다)
  function lightRoom(r, k) {
    var mm = mmpp(); if (!mm) return null; var E = { 거실: 200, 주방: 300, 방: 150, 욕실: 200, 드레스룸: 200 }[k] || 150, h = 2.3 - 0.85, I0 = 1200 * 0.8 / Math.PI, st = 100 / mm;
    var xs = r.pts.map(function (p) { return p[0]; }), ys = r.pts.map(function (p) { return p[1]; }), x0 = Math.min.apply(0, xs), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys);
    var C = []; for (var gx = x0 + st / 2; gx < x1; gx += st) for (var gy = y0 + st / 2; gy < y1; gy += st) if (inPoly([gx, gy], r.pts)) C.push([gx, gy]); if (!C.length) return null;
    var w = (x1 - x0) * mm / 1000, d = (y1 - y0) * mm / 1000, a = rM2(r), nx = Math.max(1, Math.round(w / 1.5)), ny = Math.max(1, Math.round(d / 1.5));
    if (w / nx > 1.8) nx++; if (d / ny > 1.8) ny++; if (k === '욕실' || k === '드레스룸') { if (d >= w) { nx = 1; ny = 2; } else { nx = 2; ny = 1; } }
    var mn = k === '방' ? (/안방/.test(r.name) || a >= 12 ? 6 : 4) : 0, grow = function () { if (w / nx >= d / ny) nx++; else ny++; };
    while (nx * ny < mn) grow();
    var P, v, avg, low, lo;
    for (var t = 0; t < 8; t++) {
      P = []; for (var i = 0; i < nx; i++) for (var j = 0; j < ny; j++) { var p = [x0 + (i + 0.5) * (x1 - x0) / nx, y0 + (j + 0.5) * (y1 - y0) / ny]; if (inPoly(p, r.pts)) P.push(p); }
      avg = 0; low = 0; lo = 1e9; C.forEach(function (c) { var e = 0; P.forEach(function (f) { var dd = Math.hypot(c[0] - f[0], c[1] - f[1]) * mm / 1000, q = dd * dd + h * h, cs = h / Math.sqrt(q); e += I0 * cs * cs / q; }); e *= 1.25; avg += e; if (e < 0.5 * E) low++; if (e < lo) lo = e; });
      avg /= C.length; if (avg >= E && low / C.length <= 0.03) break; grow();
    }
    return { pts: P, 개수: P.length, 평균: Math.round(avg), 최소: Math.round(lo), 음영: Math.round(low / C.length * 1000) / 10, 목표: E };
  }
  // [항목, 공종, 이름, 설명, 올수리 기본, 만들기(방 목록) → 기호들]
  var PICKS = [
    ['dm', '철거', '기존 마감 철거', '방·거실·주방의 바닥재와 벽지를 걷어 냅니다', 1, function (R) { return R.filter(isDry).map(function (r) { return aArea('dmA', r, 'remove'); }); }],
    ['dmB', '철거', '욕실 철거', '욕실 타일·도기·천장을 뜯습니다(덧방이면 끄세요)', 1, function (R) { return R.filter(isBath).map(function (r) { return aArea('dmA', r, 'remove'); }); }],
    // 2026-11-13 대표 기준(항상 탑재): 전체 매입등 · 베란다 직부등 · 현관 센서등 · 등 간격 약 1.5m · 작은 방 4개 · 큰 방(안방) 6개 이상.
    //   그 배치로 바닥 위 0.85m 작업면을 10cm 칸으로 나눠 등마다 거리·각도로 밝기를 더해(점광원, 1,200루멘·보수율 0.8·천장 2.3m)
    //   평균이 목표(거실 200 · 주방 300 · 방 150 · 욕실·드레스룸 200럭스) 이상, 음영(목표 절반 미만 칸) 3% 이하가 될 때까지 등을 더한다. 사이트 tools/light_calc.py 와 같은 식.
    ['lt', '전기', '조명 (매입등 · 조도 계산)', '등 간격 약 1.5m · 작은 방 4개 · 안방 6개 이상으로 놓고, 방마다 밝기·음영을 계산해 모자라면 더합니다. 베란다는 직부등, 현관은 센서등', 1, function (R) { var o = []; LIGHT = {}; R.forEach(function (r) { var k = rk(r);
        if (isBal(r)) return ptsIn(r, 1).forEach(function (p) { o.push(aPt('cl', p)); });
        if (k === '현관') return ptsIn(r, 1).forEach(function (p) { var q = aPt('dl', p); q.memo = '센서등'; o.push(q); });
        if (!isDry(r) && k !== '욕실') return;
        var L = lightRoom(r, k); if (!L) return; LIGHT[r.name] = L; L.pts.forEach(function (p) { var q = aPt('dl', p); if (k === '욕실') q.memo = '방습형'; o.push(q); }); }); return o; }],
    ['sw', '전기', '스위치 · 콘센트', '방마다 스위치 1, 콘센트는 방 3·거실 4·주방 4', 1, function (R) { var o = []; R.forEach(function (r) { var k = rk(r); if (!isDry(r) && k !== '욕실' && k !== '현관') return; var nO = k === '방' ? 3 : k === '거실' || k === '주방' ? 4 : k === '드레스룸' ? 1 : k === '욕실' ? 1 : 0, P = ptsWall(r, nO + 1); if (P[0]) o.push(aPt('sw', P[0])); P.slice(1).forEach(function (p) { o.push(aPt('ol', p)); }); }); return o; }],
    ['fan', '전기', '욕실 환풍기', '욕실마다 하나', 1, function (R) { return R.filter(isBath).map(function (r) { var c = centroid(r.pts), u = U(); return aPt('fan', inPoly([c[0] + u, c[1] - u], r.pts) ? [c[0] + u, c[1] - u] : c); }); }],
    ['mold', '목공', '몰딩', '방·거실·주방 천장 둘레', 1, function (R) { return R.filter(isDry).map(function (r) { return aLoop('mold', r); }); }],
    ['door', '목공', '문 · 문틀', '도면에 그려진 문 자리마다', 1, function () { return shapes.filter(function (q) { return q.t === 'door'; }).map(function (d) { return aPt('doorN', [(d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2]); }); }],
    ['wp', '타일', '욕실 방수', '바닥과 벽 아래쪽', 1, function (R) { return R.filter(isBath).map(function (r) { return aArea('wp', r); }); }],
    ['tb', '타일', '욕실 타일 (벽 · 바닥)', '벽은 둘레 전체, 바닥은 욕실 전체', 1, function (R) { var o = []; R.filter(isBath).forEach(function (r) { o.push(aArea('tileF', r)); o.push(aLoop('tileW', r)); }); return o; }],
    ['te', '타일', '현관 바닥 타일', '현관 전체', 1, function (R) { return R.filter(function (r) { return rk(r) === '현관'; }).map(function (r) { return aArea('tileF', r); }); }],
    ['tv', '타일', '베란다 바닥 타일', '발코니·다용도실 전체', 0, function (R) { return R.filter(isBal).map(function (r) { return aArea('tileF', r); }); }],
    ['fx', '설비', '양변기 · 세면대', '욕실마다 한 벌. 놓인 뒤 눌러서 옮기고 「방향 돌리기」로 돌립니다', 1, function (R) { var o = []; R.filter(isBath).forEach(function (r) { var P = ptsWall(r, 2); if (P[0]) o.push(aPt('wc', P[0], 1)); if (P[1]) o.push(aPt('bs', P[1], 1)); }); return o; }],
    ['pv', '도장', '베란다 도장', '발코니·다용도실 벽 둘레', 1, function (R) { return R.filter(isBal).map(function (r) { return aLoop('paint', r); }); }],
    ['paper', '도배', '도배', '방·거실·주방의 벽과 천장', 1, function (R) { return R.filter(isDry).map(function (r) { return aArea('paper', r); }); }],
    ['floor', '바닥', '바닥재 (마루 · 장판)', '방·거실·주방 전체', 1, function (R) { return R.filter(isDry).map(function (r) { return aArea('floor', r); }); }],
    ['base', '바닥', '걸레받이', '방·거실·주방 둘레', 1, function (R) { return R.filter(isDry).map(function (r) { return aLoop('base', r); }); }]
  ];

  // ── 2026-11-14 견적대로 놓기 + 견적·도면 물량 대조 (대표: 「견적서와 작업지시서가 따로 놀지 않게」)
  //   콘솔 견적서 줄(공종·품목·규격·수량·단위)을 붙여 넣으면 품목마다 맞는 작업 기호를 방에 놓고, 면적·길이 항목은 도면 물량과 견적 수량을 맞대 10% 넘게 다르면 표시한다.
  var QT_UNITS = /(개소|개|곳|짝|㎡|m2|m|롤|식|품|박스|세트|칸|EA|ea)/;
  function qtParse(txt) {
    txt = String(txt || '').trim(); if (!txt) return [];
    try { var j = JSON.parse(txt); if (Array.isArray(j)) return j.map(function (x) { return { n: String(x.품목 || ''), t: [x.공종, x.품목, x.규격].filter(Boolean).join(' '), q: Number(x.수량) || 0, u: String(x.단위 || '') }; }); } catch (e) {}
    return txt.split(/\n+/).map(function (ln) { var c = ln.split('\t'), q = 0, u = '', t = ln;
      for (var i = c.length - 1; i > 0; i--) { var n = Number(String(c[i - 1]).replace(/,/g, '')); if (QT_UNITS.test(String(c[i]).trim()) && String(c[i]).trim().length <= 3 && isFinite(n) && n > 0) { q = n; u = String(c[i]).trim(); t = c.slice(0, i - 1).join(' '); break; } }
      if (!q) { var m = ln.match(/([\d.,]+)\s*(개소|개|곳|짝|㎡|m|롤|식|품|박스|세트|칸)(?!\S*[가-힣]{2})/); if (m) { q = Number(m[1].replace(/,/g, '')); u = m[2]; } }
      return { n: (c.length > 2 ? c[1] : t.slice(0, 40)), t: t, q: q, u: u }; }).filter(function (x) { return x.t && x.t.length > 1; });
  }
  function qtSpread(R, n) { var A = R.map(function (r) { return Math.max(0.5, rM2(r) || pxArea(r.pts)); }), S = A.reduce(function (a, b) { return a + b; }, 0) || 1, k = A.map(function (a) { return Math.floor(n * a / S); }), left = n - k.reduce(function (a, b) { return a + b; }, 0);
    var ord = A.map(function (a, i) { return [n * a / S - k[i], i]; }).sort(function (x, y) { return y[0] - x[0]; }); for (var i = 0; i < left && i < ord.length; i++) k[ord[i][1]]++; return k; }
  // 2026-11-20 문 하나에 기호 하나: 문 양쪽 방 가운데 앞에 적은 종류(욕실 > 드레스룸 > 방)를 골라 그 방 쪽으로 조금 넣는다(한 문이 두 번 잡히던 것 — 안방 문·욕실 문이 두 번씩 잡힘)
  // 2026-11-20 방 안에서 가장 큰 네모(ㄱ자 거실의 복도 쪽을 빼고 본 공간 가운데를 잡을 때) — 꼭짓점 좌표 조합으로 찾는다
  function bigRect(r) { var P = r.pts, xs = P.map(function (p) { return p[0]; }).filter(function (v, i, a) { return a.indexOf(v) === i; }).sort(function (a, b) { return a - b; }), ys = P.map(function (p) { return p[1]; }).filter(function (v, i, a) { return a.indexOf(v) === i; }).sort(function (a, b) { return a - b; }), best = null, ba = 0;
    var ok = function (x0, y0, x1, y1) { for (var t = 0; t <= 6; t++) for (var u = 0; u <= 6; u++) { var x = x0 + (x1 - x0) * (0.02 + 0.96 * t / 6), y = y0 + (y1 - y0) * (0.02 + 0.96 * u / 6); if (!inPoly([x, y], P)) return false; } return true; };
    for (var a = 0; a < xs.length; a++) for (var b = a + 1; b < xs.length; b++) for (var c = 0; c < ys.length; c++) for (var d = c + 1; d < ys.length; d++) { var ar = (xs[b] - xs[a]) * (ys[d] - ys[c]); if (ar > ba && ok(xs[a], ys[c], xs[b], ys[d])) { ba = ar; best = [xs[a], ys[c], xs[b], ys[d]]; } }
    return best; }
  function rectPts(b) { return [[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]]; }
  function qtDoorsAll(kinds) { var R = rooms(), out = [];
    shapes.forEach(function (d) { if (d.t !== 'door') return; var mx = (d.x1 + d.x2) / 2, my = (d.y1 + d.y2) / 2, dx = d.x2 - d.x1, dy = d.y2 - d.y1, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, best = null;
      [-U(), U()].forEach(function (o) { R.forEach(function (r) { if (!inPoly([mx + nx * o, my + ny * o], r.pts)) return; var pr = kinds.indexOf(rk(r)); if (pr >= 0 && (!best || pr < best.pr)) best = { pr: pr, o: o }; }); });
      if (best) out.push([mx + nx * best.o * 0.55, my + ny * best.o * 0.55]); }); return out; }
  function qtDoors(kind, n) { var R = rooms(), out = [];
    shapes.forEach(function (d) { if (d.t !== 'door' || out.length >= n) return; var mx = (d.x1 + d.x2) / 2, my = (d.y1 + d.y2) / 2, dx = d.x2 - d.x1, dy = d.y2 - d.y1, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, hit = false;
      var side = 0; [-U(), U()].forEach(function (o) { R.forEach(function (r) { if (inPoly([mx + nx * o, my + ny * o], r.pts) && rk(r) === kind) { hit = true; side = o; } }); });
      if (hit) out.push([mx + nx * side * 0.55, my + ny * side * 0.55]); }); return out; }
  function qtInPts(r, n) { if (n <= 0) return []; var c = Math.max(1, Math.round(Math.sqrt(n))), best = ptsIn(r, n); for (var t = 0; t < 6 && best.length < n; t++) { var xs = r.pts.map(function (p) { return p[0]; }), ys = r.pts.map(function (p) { return p[1]; }), x0 = Math.min.apply(0, xs), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys), cols = c + t + 1, rows = Math.ceil(n / cols) + t + 1, o = []; for (var j = 0; j < rows; j++) for (var i = 0; i < cols; i++) { var p = [x0 + (x1 - x0) * (i + 0.5) / cols, y0 + (y1 - y0) * (j + 0.5) / rows]; if (inPoly(p, r.pts)) o.push(p); } if (o.length >= n) { var st = o.length / n; best = []; for (var k = 0; k < n; k++) best.push(o[Math.floor(k * st)]); } } return best.slice(0, n); }
  function qtWallPts(r, n) { if (n <= 0) return []; var P = r.pts, E = [], tot = 0, C = centroid(P), u = U(); P.forEach(function (a, i) { var b = P[(i + 1) % P.length], L = Math.hypot(b[0] - a[0], b[1] - a[1]); E.push([a, b, L]); tot += L; }); var out = [], step = tot / n;
    for (var k = 0; k < n; k++) { var d = step * (k + 0.5), j = 0; while (j < E.length - 1 && d > E[j][2]) { d -= E[j][2]; j++; } var a = E[j][0], b = E[j][1], f = E[j][2] ? d / E[j][2] : 0, m = [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f], dd = Math.hypot(C[0] - m[0], C[1] - m[1]) || 1, p = [m[0] + (C[0] - m[0]) / dd * u * 0.7, m[1] + (C[1] - m[1]) / dd * u * 0.7]; out.push(inPoly(p, P) ? p : centroid(P)); } return out; }
  function qtBaseLen(R) { var mm = mmpp(); if (!mm) return 0; var L = 0; R.forEach(function (r) { L += lineLen(r.pts.concat([r.pts[0]])) * mm / 1000; });
    shapes.forEach(function (d) { if (d.t !== 'door') return; var w = Math.hypot(d.x2 - d.x1, d.y2 - d.y1) * mm / 1000, mx = (d.x1 + d.x2) / 2, my = (d.y1 + d.y2) / 2, nx = -(d.y2 - d.y1) / (w / mm * 1000 || 1), ny = (d.x2 - d.x1) / (w / mm * 1000 || 1); [-U(), U()].forEach(function (o) { R.forEach(function (r) { if (inPoly([mx + nx * o, my + ny * o], r.pts)) L -= w; }); }); });
    shapes.forEach(function (q) { if (q.au === 'quote' && q.k === 'sink' && q.f === 'l') L -= lineLen(q.pts) * mm / 1000; }); return Math.max(0, L); }
  function qtKind(x) { var u = x.u, nm = x.n || x.t.slice(0, 40), t = nm;   // 2026-11-14 규격 글(「욕실 2곳 타일·…」)에 끌려 철거 줄이 타일로 잡히던 것 — 품목 이름으로만 가린다
    if (/(기술자|조공|잡부|보조|부자재|소모자재|폐기물|사다리|운반|양중|청소|보양|동의서|실측|목수|필름공|도배공)/.test(nm)) return '';
    if (/매입등|다운라이트/.test(t) && /개|곳/.test(u)) return 'dl';
    if (/일괄\s*소등/.test(t)) return 'swAll';
    if (/콘센트/.test(t) && /개|곳/.test(u)) return 'ol';
    if (/스위치/.test(t) && !/실링팬|일괄/.test(t) && /개|곳/.test(u)) return 'sw';
    if (/환풍기/.test(t)) return 'fan';
    if (/(방문|욕실문|도어|문짝)/.test(t) && /짝/.test(u) && !/(가스켓|베란다|중문|현관문)/.test(t)) return /욕실/.test(t) && !/방문/.test(t) ? 'doorB' : 'doorR';
    if (/강마루|마루|장판|바닥재/.test(t) && /㎡|m2/.test(u)) return 'floor';
    if (/걸레받이/.test(t) && /^m$/.test(u)) return 'base';
    if (/몰딩/.test(t) && !/몰딩\s*없/.test(t) && /^m$/.test(u)) return 'mold';
    if (/벽지|도배/.test(t) && /롤|㎡/.test(u)) return 'paper';
    if (/방수/.test(t) && /욕실/.test(t)) return 'wp';
    if (/(타일|포세린)/.test(t) && (/욕실/.test(t) || /덧방/.test(t)) && !/줄눈|아트월/.test(t)) return 'tileB';
    if (/(타일|포세린|디딤석)/.test(t) && /현관/.test(t)) return 'tileE';
    if (/타일/.test(t) && /(발코니|베란다|세탁실|실외기)/.test(t)) return 'tileV';
    if (/양변기/.test(t)) return 'wc';
    if (/세면대/.test(t)) return 'bs';
    if (/탄성코트/.test(t) || (/도장/.test(t) && !/필름/.test(t) && /(발코니|베란다|세탁실|보일러)/.test(t))) return 'paint';
    if (/(하부장|주방 가구|싱크대|싱크장)/.test(t) && !/(걸레받이|수전|볼|후드)/.test(t)) return 'sink';
    if (/신발장/.test(t)) return 'shoe';
    if (/우물\s*천장/.test(t) && /거실/.test(t)) return 'ceil';
    if (/철거/.test(t) && /품|식/.test(u) && /(전체|인력)/.test(t)) return 'dmA';
    if (/실링\s*팬/.test(t) && /대|개/.test(u) && !/결선|설치|보강/.test(nm)) return 'cfan';
    if (/후드/.test(t) && !/덕트|배기/.test(nm) && /개|식|대/.test(u)) return 'hood';
    if (/(덕트|배기관)/.test(t) && /연장|이설|신설/.test(t)) return 'duct';
    if (/인덕션/.test(t) && /(회로|전용)/.test(t)) return 'od';
    if (/아트월/.test(t) && /㎡|m/.test(u)) return 'art';
    return ''; }
  function qtPlace(lines) {
    snap(); shapes = shapes.filter(function (q) { return q.au !== 'quote'; });
    var R = rooms(), dry = R.filter(isDry), bath = R.filter(isBath), bal = R.filter(isBal), by = function (k) { return R.filter(function (r) { return rk(r) === k; }); }, all = lines.map(function (x) { return x.t; }).join(' '), add = [], doorPts = [], usedDoor = [];
    var noMoldLiving = /거실[^\n]{0,14}무몰딩/.test(all), noPaperLivingWall = /거실\s*(벽)?[^\n]{0,10}제외/.test(all);
    var put = function (o, i) { o.au = 'quote'; o.qi = i; rqStamp(o); add.push(o); };
    // 같은 기호를 여러 줄이 가리키면(예: 콘센트 교체 34 + 증설 6 + 홈파기 2) 수량이 가장 큰 줄 하나로 놓고 나머지는 「포함」
    var ceilPoly = null, main = {}; lines.forEach(function (x, i) { x.kind = qtKind(x); x.hit = ''; x.incl = null; if (!x.kind) return; var m = main[x.kind]; if (m == null || (lines[m].q || 0) < (x.q || 0)) main[x.kind] = i; });
    lines.forEach(function (x, i) { if (x.kind && main[x.kind] !== i) { x.hit = 'incl'; x.incl = main[x.kind] + 1; } });
    Object.keys(main).forEach(function (kd) { var i = main[kd], x = lines[i], n = Math.round(x.q || 0), t = x.t; x.hit = kd;
      if (kd === 'dl' && n) { var T = dry.concat(bath), only = T.filter(function (r) { return new RegExp(rk(r)).test(x.n || ''); }); if (only.length) T = only.slice(0, 1); if (ceilPoly && /평탄/.test(x.t) && only.length && rk(only[0]) === '거실') T = [{ pts: ceilPoly, name: only[0].name, kind: '거실' }]; var K = qtSpread(T, n); T.forEach(function (r, j) { qtInPts(r, K[j]).forEach(function (p) { put(aPt('dl', p), i); }); }); }
      else if (kd === 'swAll') by('현관').slice(0, 1).forEach(function (r) { var q = aPt('sw', ptsWall(r, 1)[0] || centroid(r.pts)); q.note = '일괄소등'; put(q, i); });
      else if ((kd === 'ol' || kd === 'sw') && n) { var T2 = dry.concat(bath), K2 = qtSpread(T2, n); T2.forEach(function (r, j) { qtWallPts(r, K2[j]).forEach(function (p) { put(aPt(kd, p), i); }); }); }
      else if (kd === 'fan') bath.forEach(function (r) { put(aPt('fan', centroid(r.pts)), i); });
      else if ((kd === 'doorR' || kd === 'doorB') && n) (kd === 'doorB' ? qtDoorsAll(['욕실']) : qtDoorsAll([].concat(/욕실문/.test(x.t) ? ['욕실'] : [], /드레스룸/.test(x.t) ? ['드레스룸'] : [], ['방']))).filter(function (p) { return !usedDoor.some(function (u) { return Math.hypot(u[0] - p[0], u[1] - p[1]) < 2; }); }).slice(0, n).forEach(function (p) { usedDoor.push(p); doorPts.push(p); var q = aPt('doorN', p); q.note = '견적 ' + (i + 1) + '번 줄'; put(q, i); });
      else if (kd === 'floor') dry.forEach(function (r) { put(aArea('floor', r), i); });
      else if (kd === 'base') dry.forEach(function (r) { put(aLoop('base', r), i); });
      else if (kd === 'mold') dry.forEach(function (r) { if (noMoldLiving && rk(r) === '거실') return; put(aLoop('mold', r), i); });
      else if (kd === 'paper') dry.forEach(function (r) { var q = aArea('paper', r); if (noPaperLivingWall && rk(r) === '거실') q.note = '천장만 (벽 제외)'; put(q, i); });
      else if (kd === 'wp') bath.forEach(function (r) { put(aArea('wp', r), i); });
      else if (kd === 'tileB') bath.forEach(function (r) { put(aArea('tileF', r), i); put(aLoop('tileW', r), i); });
      else if (kd === 'tileE') by('현관').forEach(function (r) { put(aArea('tileF', r), i); });
      else if (kd === 'tileV') bal.forEach(function (r) { put(aArea('tileF', r), i); });
      else if (kd === 'wc') bath.forEach(function (r) { var P = ptsWall(r, 2); if (P[0]) put(aPt('wc', P[0], 1), i); });
      else if (kd === 'bs') bath.forEach(function (r) { var P = ptsWall(r, 2); if (P[1]) put(aPt('bs', P[1], 1), i); });
      else if (kd === 'paint') bal.forEach(function (r) { put(aLoop('paint', r), i); });
      else if (kd === 'sink') by('주방').slice(0, 1).forEach(function (r) { var P = r.pts, b = 0, bl = 0; P.forEach(function (a, j) { var c = P[(j + 1) % P.length], L = Math.hypot(c[0] - a[0], c[1] - a[1]); if (L > bl) { bl = L; b = j; } }); var C = centroid(P), off = function (p) { return [p[0] + (C[0] - p[0]) * 0.12, p[1] + (C[1] - p[1]) * 0.12]; }; put({ t: 'wk', k: 'sink', st: 'new', f: 'l', pts: [off(P[b]), off(P[(b + 1) % P.length]), off(P[(b + 2) % P.length])], note: '견적 ' + (i + 1) + '번 줄' }, i); });
      else if (kd === 'shoe') by('현관').slice(0, 1).forEach(function (r) { var xs = r.pts.map(function (p) { return p[0]; }), ys = r.pts.map(function (p) { return p[1]; }), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys), w = (x1 - Math.min.apply(0, xs)) * 0.3; put({ t: 'wk', k: 'shoe', st: 'new', f: 'a', pts: [[x1 - w, y0], [x1, y0], [x1, y1], [x1 - w, y1]] }, i); });
      else if (kd === 'ceil') by('거실').slice(0, 1).forEach(function (r0) { var br = bigRect(r0), r = br ? { pts: rectPts(br) } : r0, C = centroid(r.pts), mm2 = mmpp(), A = mm2 ? pxArea(r.pts) * mm2 * mm2 / 1e6 : 0, f = (/㎡/.test(x.u) && x.q > 0 && A > x.q) ? 1 - Math.sqrt(x.q / A) : 0.15; var ceilQ = { t: 'wk', k: 'ceil', st: 'new', f: 'a', pts: r.pts.map(function (p) { return [p[0] + (C[0] - p[0]) * f, p[1] + (C[1] - p[1]) * f]; }), note: /평탄/.test(x.t) ? '우물천장 평탄화' : '우물천장' }; put(ceilQ, i); ceilPoly = ceilQ.pts; });
      else if (kd === 'dmA') dry.concat(bath).forEach(function (r) { put(aArea('dmA', r, 'remove'), i); });
      else if (kd === 'cfan' && n) { var T3 = dry.slice().sort(function (a, b) { return pxArea(b.pts) - pxArea(a.pts); }).filter(function (r) { return rk(r) !== '주방' && rk(r) !== '드레스룸'; }).slice(0, n); T3.forEach(function (r) { var br = bigRect(r); put(aPt('cfan', br ? [(br[0] + br[2]) / 2, (br[1] + br[3]) / 2 + (rk(r) === '거실' ? (br[3] - br[1]) * 0.12 : 0)] : centroid(r.pts)), i); }); }
      else if (kd === 'hood') by('주방').slice(0, 1).forEach(function (r) { var C = centroid(r.pts), q = aPt('hood', C); if (/아일랜드/.test(all)) { q.m = { kind: 'island' }; q.note = '아일랜드 위 · 인덕션 가운데'; } put(q, i); });
      else if (kd === 'duct') by('주방').slice(0, 1).forEach(function (r) { var C = centroid(r.pts), ys = r.pts.map(function (p) { return p[1]; }), y0 = Math.min.apply(0, ys) + U(); put({ t: 'wk', k: 'duct', st: 'new', f: 'l', pts: [[C[0], C[1]], [C[0], y0]], note: '후드 ▶ 기존 배기구(현장 확인)' }, i); });
      else if (kd === 'od') by('주방').slice(0, 1).forEach(function (r) { var C = centroid(r.pts), q = aPt('od', [C[0] + U() * 1.5, C[1]]); q.note = '인덕션 전용 회로 · 분전반에서 바닥 홈파기(마루 전)'; put(q, i); });
      else if (kd === 'art') by('거실').slice(0, 1).forEach(function (r) { var P = r.pts, b = 0, bl = 0; P.forEach(function (a, j) { var c2 = P[(j + 1) % P.length], L = Math.hypot(c2[0] - a[0], c2[1] - a[1]), vert = Math.abs(c2[0] - a[0]) < Math.abs(c2[1] - a[1]); if (vert && L > bl) { bl = L; b = j; } }); var a2 = P[b], c3 = P[(b + 1) % P.length], C2 = centroid(P), off = function (p) { var d = Math.hypot(C2[0] - p[0], C2[1] - p[1]) || 1; return [p[0] + (C2[0] - p[0]) / d * U() * 0.4, p[1] + (C2[1] - p[1]) / d * U() * 0.4]; }; put({ t: 'wk', k: 'art', st: 'new', f: 'l', pts: [off([a2[0], a2[1] + (c3[1] - a2[1]) * 0.15]), off([c3[0], a2[1] + (c3[1] - a2[1]) * 0.85])], note: x.t.slice(0, 40) }, i); });
    });
    if (/필름/.test(all) && main.doorR != null) doorPts.forEach(function (p) { var q = aPt('film', [p[0], p[1]]); q.note = /문틀/.test(all) ? '문틀 필름' : '문선 필름'; put(q, -1); });
    if (/샷시[^\n]{0,12}필름|필름[^\n]{0,30}샷시/.test(all)) shapes.filter(function (w) { return w.t === 'win'; }).forEach(function (w) { var mx = (w.x1 + w.x2) / 2, my = (w.y1 + w.y2) / 2, rm = roomAt(mx, my) || R.filter(function (r) { return polyD(mx, my, r.pts, true) < U() * 1.2; })[0]; if (!rm || !isDry(rm)) return; var q = aPt('film', [mx, my]); q.note = '샷시 안쪽 틀 필름'; put(q, -1); });
    if (/철거/.test(all)) { var dmp = function (item, p, note) { var q = aPt('dmP', p); q.st = 'remove'; q.m = { item: item }; if (note) q.note = note; put(q, -1); };
      if (/주방\s*가구|싱크/.test(all)) by('주방').slice(0, 1).forEach(function (r) { var C = centroid(r.pts); dmp('sink', [C[0] - U(), C[1] - U()], '상·하부장·아일랜드·후드'); });
      if (/도기/.test(all)) bath.forEach(function (r) { var C = centroid(r.pts); dmp('wc', [C[0], C[1] + U() * 0.8], /덧방/.test(all) ? '도기·수전·천장재 (타일은 남김)' : ''); });
      if (/행거/.test(all)) by('드레스룸').slice(0, 1).forEach(function (r) { dmp('closet', centroid(r.pts), '행거 떼어 보관(재설치)'); }); }
    var floorStrip = /(강마루|마루)\s*철거/.test(all);
    var noMold = /무몰딩/.test(all), semiBase = /반매립/.test(all), over = /덧방/.test(all), nine = /9\s*mm\s*문선|9mm/.test(all), frameFilm = /문틀[^\n]{0,8}필름|필름[^\n]{0,12}문틀/.test(all);
    add.forEach(function (q) { if (q.k === 'floor' && floorStrip) q.m = Object.assign({}, q.m, { sub: 'strip' }); if (q.k === 'mold' && noMold) { q.m = Object.assign({}, q.m, { kind: 'none' }); } if (q.k === 'base' && semiBase) q.m = Object.assign({}, q.m, { kind: 'semi' }); if ((q.k === 'tileW' || q.k === 'tileF') && over) q.m = Object.assign({}, q.m, { old: 'over' }); if (q.k === 'doorN') q.m = Object.assign({}, q.m, nine ? { trim: '9' } : {}, frameFilm ? { frame: 'film' } : {}); });
    add.forEach(function (q) { shapes.push(q); }); touch(); sideDraw();
    return { n: add.length, hit: lines.filter(function (x) { return x.hit && x.hit !== 'incl'; }).length, incl: lines.filter(function (x) { return x.hit === 'incl'; }).length };
  }
  function qtCompare(lines) {
    var mm = mmpp(); if (!mm) return [];
    var out = [], sumA = function (k) { return shapes.reduce(function (a, q) { return a + (q.au === 'quote' && q.k === k && q.f === 'a' ? pxArea(q.pts) * mm * mm / 1e6 : 0); }, 0); }, sumL = function (k) { return shapes.reduce(function (a, q) { return a + (q.au === 'quote' && q.k === k && q.f === 'l' ? lineLen(q.pts) * mm / 1000 : 0); }, 0); }, cnt = function (i) { return shapes.filter(function (q) { return q.au === 'quote' && q.qi === i && q.f === 'p'; }).length; };
    lines.forEach(function (x, i) { if (!x.hit || x.hit === 'incl') return; var d = null, u = x.u, lab = x.t.slice(0, 40);
      if (x.hit === 'floor' && /㎡|m2/.test(u)) d = sumA('floor'); else if (x.hit === 'base' && /m/.test(u)) d = qtBaseLen(rooms().filter(isDry)); else if (x.hit === 'mold' && /m/.test(u)) d = sumL('mold');
      else if (/^(dl|ol|sw|doorR|doorB|wc|bs|fan)$/.test(x.hit) && /개|곳|짝/.test(u)) d = cnt(i);
      if (d == null) return; var r = x.q ? d / x.q - 1 : 0; out.push({ no: i + 1, lab: lab, q: x.q, u: u, d: Math.round(d * 10) / 10, gap: Math.round(r * 100), bad: Math.abs(r) > 0.1 }); });
    return out;
  }
  function qtDraw() { var el = $('jjeQtOut'); if (!el) return; var L = qtParse(($('jjeQt') || {}).value); if (!L.length) { el.innerHTML = ''; return; } var C = qtCompare(L);
    el.innerHTML = '<p class="jje-p">견적 ' + L.length + '줄 중 ' + L.filter(function (x) { return x.hit; }).length + '줄을 도면에 놓았습니다' + (L.some(function (x) { return x.hit === 'incl'; }) ? '(' + L.filter(function (x) { return x.hit === 'incl'; }).length + '줄은 같은 기호의 큰 줄에 포함)' : '') + '. 면적·길이는 바닥 둘레 기준이며 문 폭·가구 자리는 빼기 전 값입니다.</p>' + (C.length ? '<table class="jje-qty"><tr class="tr"><td>견적 줄</td><td>견적 → 도면</td></tr>' + C.map(function (c) { return '<tr><td>' + c.no + '. ' + esc(c.lab) + '</td><td' + (c.bad ? ' style="color:#b4232a;font-weight:700"' : '') + '>' + c.q + ' → ' + c.d + ' ' + esc(c.u) + (c.gap ? ' (' + (c.gap > 0 ? '+' : '') + c.gap + '%)' : '') + '</td></tr>'; }).join('') + '</table>' : '') + (C.some(function (c) { return c.bad; }) ? '<p class="jje-p" style="color:#b4232a">빨간 줄은 견적과 도면이 10% 넘게 다릅니다. 보내기 전에 수량을 확인하세요.</p>' : ''); }
  var qtText = '';
  function pickSet(id, on) { var P = PICKS.filter(function (x) { return x[0] === id; })[0]; if (!P) return 0; shapes = shapes.filter(function (q) { return q.au !== id; }); var n = 0;
    if (on) { P[5](rooms()).forEach(function (q) { q.au = id; rqStamp(q); shapes.push(q); n++; }); pick[id] = 1; } else delete pick[id]; return n; }
  function pickQty(id) { var mm = mmpp(), n = 0, A = 0, L = 0; shapes.forEach(function (q) { if (q.au !== id || q.t !== 'wk') return; if (q.f === 'p') n++; else if (q.f === 'a') A += mm ? pxArea(q.pts) * mm * mm / 1e6 : 0; else L += mm ? lineLen(q.pts) * mm / 1000 : 0; });
    var o = []; if (n) o.push(n + '개'); if (id === 'lt' && Object.keys(LIGHT).length) { var ks = Object.keys(LIGHT), sh = ks.filter(function (x) { return LIGHT[x].음영 > 3; }); o.push(sh.length ? '음영 남은 방 ' + sh.join('·') : '모든 방 음영 3% 이하'); } if (A) o.push(R2(A) + '㎡'); if (L) o.push(R2(L) + 'm'); if (!o.length) { var c = shapes.filter(function (q) { return q.au === id; }).length; if (c) o.push(c + '곳'); } return o.join(' · '); }
  function pickKinds(id) { var ks = {}; shapes.forEach(function (q) { if (q.au === id) ks[q.k] = 1; }); return ks; }
  // 도배지 롤 수: 광폭(실크) 1롤 = 폭 1.06m × 길이 15.6m ≈ 16.5㎡(5평), 소폭(합지) 1롤 = 폭 0.53m × 길이 12.5m ≈ 6.6㎡(2평). 무늬 맞춤·자투리 여유 10%.
  function paperRolls(a) { return a > 0 ? '광폭(실크·광폭합지) ' + Math.ceil(a * 1.1 / 16.5) + '롤 · 소폭(합지) ' + Math.ceil(a * 1.1 / 6.6) + '롤 <span>(여유 10% 포함)</span>' : ''; }
  function pickDraw() {
    var el = $('jjePanePick'); if (!el) return; var rows = takeRows(), mm = mmpp(), nOn = Object.keys(pick).length, h = '';
    h += '<div class="jje-h">어떤 공사를 하시나요</div><p class="jje-p" style="margin-top:0">체크하면 방마다 알아서 놓고 물량을 바로 보여 드립니다. 올수리는 전부 켠 뒤 안 할 것만 끄세요.</p>';
    h += '<div class="jje-chips" style="margin-top:10px"><button type="button" class="jje-chip' + (nOn ? '' : ' on') + '" data-a="pkAll">올수리로 전부 고르기</button>' + (nOn ? '<button type="button" class="jje-chip" data-a="pkNone">모두 빼기</button>' : '') + '</div>';
    if (!mm) h += '<p class="jje-p" style="color:#b4232a">크기 기준(척도)이 없어 넓이와 길이는 나오지 않습니다. 「측정」에서 전용면적으로 척도를 맞추면 숫자가 나옵니다.</p>';
    var last = '';
    PICKS.forEach(function (P) { if (P[1] !== last) { last = P[1]; h += '<div class="jje-h" style="display:flex;align-items:center;gap:8px"><i style="width:10px;height:10px;background:' + tradeColor(P[1]) + ';display:inline-block"></i>' + P[1] + '</div>'; }
      var on = !!pick[P[0]], q = on ? pickQty(P[0]) : '', extra = '';
      if (on && P[0] === 'paper') rows.forEach(function (r) { if (r.k === 'paper' && !r.chk) extra += '<div class="pk-x"><b>도배 면적 ' + takeNum(r.qty) + '㎡</b> → ' + paperRolls(r.qty) + '</div><div class="pk-x">부자재: 풀·본드, 초배지, 부직포(실크는 띄움 시공), 퍼티, 실리콘, 보양 비닐 <span>— 보통 도배 값의 10% 안팎</span></div>'; });
      h += '<button type="button" class="jje-pk' + (on ? ' on' : '') + '" data-a="pk" data-v="' + P[0] + '"><span class="pk-c">' + (on ? '✓' : '') + '</span><span class="pk-n"><b>' + P[2] + '</b><small>' + P[3] + '</small></span><span class="pk-q">' + esc(q) + '</span></button>' + extra; });
    h += '<p class="jje-p">벽 신설, 타공, 배관 옮기기, 싱크대·붙박이장 자리처럼 집마다 다른 공사는 자동으로 넣지 않습니다. 「작업지시」에서 직접 놓으세요.</p>';
    var live = rows.filter(function (r) { return !r.chk && r.qty; });
    if (live.length) { h += '<div class="jje-h">지금 고른 공사의 물량 · 자재 (어림)</div>';
      live.forEach(function (r) { var m = takeMats(r), ex = takeEx(r); h += '<div class="pk-r"><div class="pk-r1"><b>' + esc(r.label) + '</b><span>' + takeNum(r.qty) + ' ' + esc(r.unit) + '</span></div>' + (r.rooms.length ? '<div class="pk-r2">' + esc(r.rooms.join(' · ')) + '</div>' : '') + (m ? '<div class="pk-r2">자재 · 품: ' + m + '</div>' : '') + (ex ? '<div class="pk-r2">' + ex + '</div>' : '') + '</div>'; }); }
    h += '<div class="jje-h" style="margin-top:18px">견적대로 놓기</div><p class="jje-p" style="margin-top:0">콘솔 견적서 줄(공종·품목·규격·수량·단위)을 그대로 붙여 넣으면 품목마다 맞는 기호를 방에 놓고, 견적 수량과 도면 물량을 맞대 봅니다.</p><textarea id="jjeQt" rows="4" style="width:100%;font:inherit;font-size:13px;border:1px solid #DCDFD8;border-radius:4px;padding:8px" placeholder="예) 바닥공사\t강마루 동화 나투스강\t…\t80\t㎡">' + esc(qtText) + '</textarea><div class="jje-chips" style="margin-top:8px"><button type="button" class="jje-chip on" data-a="qtPlace">견적대로 놓기</button></div><div id="jjeQtOut"></div>';
    h += soloChips();
    h += '<div class="jje-chips" style="margin-top:14px"><button type="button" class="jje-chip on" data-a="pane" data-v="take">물량 · 예상 공사비 보기</button><button type="button" class="jje-chip" data-a="pane" data-v="work">직접 고치기</button></div>';
    el.innerHTML = h; if (qtText) qtDraw();
  }
  // 보기: 한 공종만 — 공정이 겹쳐 도면이 지저분해지지 않게
  function soloChips() { var have = {}; shapes.forEach(function (q) { if (q.t === 'wk' && SYMS[q.k]) have[SYMS[q.k][0]] = 1; }); var T = TRADES.filter(function (t) { return have[t[0]]; }); if (T.length < 2) return '';
    return '<div class="jje-h">도면에 보기</div><div class="jje-chips">' + '<button type="button" class="jje-chip' + (solo ? '' : ' on') + '" data-a="solo" data-v="">전체 겹쳐서</button>' + T.map(function (t) { return '<button type="button" class="jje-chip' + (solo === t[0] ? ' on' : '') + '" data-a="solo" data-v="' + t[0] + '"><i style="background:' + t[1] + '"></i>' + t[0] + '만</button>'; }).join('') + '</div>'; }

  function takeCat(r) { if (r.k && !r.chk) return catOf(r.k); for (var i = 0; i < CATS.length; i++) if (CATS[i][3].indexOf(r.work) >= 0) return i; return 11; }
  function takeNum(v) { return v >= 100 ? Math.round(v).toLocaleString('ko-KR') : v >= 10 ? String(Math.round(v * 10) / 10) : String(Math.round(v * 100) / 100); }
  function takeMats(r) { if (!r.it || r.noBom || !r.qty) return ''; var one = r.it.mats.length === 1 && r.it.mats[0].q === 1 && r.it.mats[0].u === r.unit; if (one) return '';
    return r.it.mats.filter(function (m) { return !(r.drop && r.drop.test(m.n)); }).map(function (m) { return m.n.replace(/\s*[\(\[].*$/, '').replace(/\s+1(개|식|대|개소|짝|회|m|㎡)$/, '') + ' ' + takeNum(m.q * r.qty) + m.u; }).concat(r.it.labor.map(function (l) { return l.n + ' ' + takeNum(l.d * r.qty) + '일'; })).join(' · '); }
  function takeLabor(rows) { var t = {}, o = []; rows.forEach(function (r) { if (!r.it || r.noBom) return; r.it.labor.forEach(function (l) { if (!(l.n in t)) { t[l.n] = 0; o.push(l.n); } t[l.n] += l.d * r.qty; }); }); return o.map(function (n) { return n + ' ' + takeNum(t[n]) + '일'; }).join(' · '); }
  function takeText() { var rows = takeRows(), L = ['[집지니 CAD 물량] ' + planName + ' (천장 높이 ' + ceilH + 'mm 기준)']; CATS.forEach(function (c, i) { var R = rows.filter(function (r) { return takeCat(r) === i; }); if (!R.length) return; L.push(''); L.push('■ ' + c[0] + ' ' + c[1]); R.forEach(function (r) { L.push('- ' + r.label + ' ' + takeNum(r.qty) + r.unit + (r.rooms.length ? ' (' + r.rooms.join('·') + ')' : '')); if (r.meth) L.push('    공법: ' + r.meth); var x = takeEx(r), m = takeMats(r); if (x) L.push('    딸린 물량: ' + x); if (m) L.push('    ' + m); }); });
    var lb = takeLabor(rows); if (lb) { L.push(''); L.push('품 합계: ' + lb); } L.push(''); L.push('※ 도면 기준 어림 물량입니다. 자재 주문 전 실측으로 확정합니다. · 집지니 CAD jipjini.com/cad.html'); return L.join('\n'); }
  // ── 8단계: 자재 바로 사기(2026-11-12 대표 지시 「고객이 산출한 자재 쿠팡 바로 주문하기 — 레퍼럴 수익」)
  //   물량표의 자재(기준표 mats)를 이름별로 모아 쿠팡 찾기 단추를 단다. 쿠팡 파트너스 연결(root.JJ_CP_TAG)이 생기면
  //   대가성 문구를 맨 위에 보이고 그 연결로 바꾼다(공정위 표시광고 지침). 연결 전에는 그냥 쿠팡 찾기.
  function shopList(rows) { var by = {}, order = [];
    rows.forEach(function (r) { if (r.chk || !r.qty || !r.it || r.noBom) return; r.it.mats.forEach(function (m) { if (r.drop && r.drop.test(m.n)) return;
      var nm = m.n.replace(/\s*[\(\[].*$/, '').replace(/\s+1(개|식|대|개소|짝|회|m|㎡)$/, '').trim(); if (!nm || /인건비|품|운반|폐기|보양|공과|타공|공임|(비|료)$/.test(nm)) return;   /* 살 수 있는 물건만 — 품·비용 줄은 뺀다 */
      var k = nm + '|' + m.u; if (!(k in by)) { by[k] = { n: nm, u: m.u, q: 0, w: r.label }; order.push(k); } by[k].q += m.q * r.qty; }); });
    return order.map(function (k) { return by[k]; }); }
  function shopUrl(q) { var u = 'https://www.coupang.com/np/search?q=' + encodeURIComponent(q); return root.JJ_CP_LINK ? root.JJ_CP_LINK(u) : u; }
  function shopBlock(rows) { var L = shopList(rows); if (!L.length) return '';
    var h = '<div class="jje-h">자재 사러 가기 — 쿠팡에서 찾기</div>';
    if (root.JJ_CP_LINK) h += '<p class="jje-p" style="margin:0 0 6px;color:#2A2A2A"><b>이 단추는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 집지니가 받습니다.</b></p>';
    h += '<p class="jje-p" style="margin:0 0 6px">셀프 시공용입니다. 수량은 도면 기준 어림이라 주문 전에 실측으로 확인하세요. 제품마다 포장 단위(롤·박스)가 달라 쿠팡 화면에서 맞춰 고릅니다.</p><table class="jje-qty jje-take">';
    L.forEach(function (m) { h += '<tr><td>' + esc(m.n) + ' <span style="color:#6B6B6B;font-size:13px">' + esc(m.w) + '</span></td><td style="white-space:nowrap">' + takeNum(m.q) + esc(m.u) + ' <a class="jje-chip" style="min-height:30px;padding:2px 10px;margin-left:6px" href="' + shopUrl(m.n) + '" target="_blank" rel="noopener sponsored" data-a="shop">쿠팡</a></td></tr>'; });
    return h + '</table>'; }
  function takeDraw() {
    var el = $('jjePaneTake'); if (!el) return;
    if (!MAP) { el.innerHTML = '<p class="jje-p" style="margin:0">' + (mapState === 'fail' ? '물량 기준표를 불러오지 못했습니다. 인터넷 연결을 확인하고 「물량」을 다시 눌러 주세요.' : '물량 기준표를 불러오고 있습니다…') + '</p>'; if (mapState !== 'fail') mapLoad(function () { if (pane === 'take') takeDraw(); }); else mapState = ''; return; }
    var rows = takeRows(), mm = mmpp(), h = '<div class="jje-row" style="margin-top:0"><label style="width:auto">천장 높이</label><input type="number" id="jjeCeil" min="2000" max="3500" step="10" value="' + ceilH + '" style="width:104px"><span style="font-size:14.5px;color:#6B6B6B">mm · 벽 면적 계산에 씁니다</span></div>';
    if (!mm) h += '<p class="jje-p" style="color:#b4232a">척도가 없어 면적·길이 물량은 0으로 나옵니다. 「측정」에서 척도를 잡아 주세요.</p>';
    h += checkBlock();
    (function () { var c = costAll(); if (!c || !c.n) return;
      h += '<div class="jje-h">예상 공사비</div><p class="jje-p" style="margin:0 0 6px;font-size:17px"><b>' + (c.tot > 0 ? costRange(c.tot) : '—') + '</b> <span style="font-size:14px;color:#6B6B6B">부가세 10% 별도</span></p><table class="jje-qty jje-take">';
      CATS.forEach(function (ct, i) { if (!c.cats[i]) return; h += '<tr class="tr"><td>' + ct[0] + ' ' + esc(ct[1]) + '</td><td>' + Math.round(c.cats[i] / 10000).toLocaleString('ko-KR') + '만 원</td></tr>'; c.lines.filter(function (l) { return l.cat === i; }).forEach(function (l) { h += '<tr><td>' + esc(l.label) + ' <span style="color:#6B6B6B">' + takeNum(l.qty) + l.unit + (l.how ? ' · ' + esc(l.how) : '') + (l.part ? ' · 일부 단가 없음' : '') + '</span></td><td>' + l.amt.toLocaleString('ko-KR') + '</td></tr>'; }); });
      h += '</table>';
      if (c.none.length) h += '<p class="jje-p" style="color:#6B6B6B">단가가 없어 금액에서 빠진 항목 ' + c.none.length + '건: ' + esc(c.none.slice(0, 6).join(', ')) + (c.none.length > 6 ? ' 등' : '') + '</p>';
      var used = {}; takeRows().forEach(function (r) { if (r.work) used[r.work] = 1; }); var left = []; Object.keys(used).forEach(function (w) { (XITEMS[w] || []).forEach(function (a) { if (!chk[w + '.' + a[0]] && PRICE.따로 && PRICE.따로[w + '.' + a[0]] && !(root.JJCadCost && root.JJCadCost.covers(w + '.' + a[0]))) left.push(w + '.' + a[0]); }); });
      if (left.length) h += '<p class="jje-p" style="margin:8px 0 4px">현장에 따라 더 들 수 있는 항목이 ' + left.length + '건 있습니다. 필요하면 넣어 보세요.</p><div class="jje-chips"><button type="button" class="jje-chip" data-a="xAll">' + left.length + '건 모두 넣기</button></div>';
      h += '<p class="jje-p" style="margin:10px 0 4px">이 금액은 도면에서 바로 셈한 어림입니다. 의뢰하시면 코디가 빠진 항목, 공사 순서, 현장 조건, 자재 모델을 검토해 <b>24시간 안에 정밀 견적서</b>를 보내 드립니다. 상담은 무료입니다.</p><div class="jje-chips"><a class="jje-chip on" href="req/" target="_blank" rel="noopener" data-a="tkQuote">이 도면으로 정밀 견적 받기</a></div>'; })();
    h += '<div class="jje-h">물량표 — 공사 순서</div>';
    if (!rows.length) h += '<p class="jje-p" style="margin:0">아직 놓은 기호가 없습니다. 「작업지시」에서 기호를 놓으면 의뢰서 항목별 물량이 여기에 모입니다.</p>';
    else { h += '<table class="jje-qty jje-take">'; CATS.forEach(function (c, i) { var R = rows.filter(function (r) { return takeCat(r) === i; }); if (!R.length) return; h += '<tr class="tr"><td colspan="2">' + c[0] + ' ' + esc(c[1]) + '</td></tr>';
        R.forEach(function (r) { var m = takeMats(r), sub = r.how.length ? r.how.join(' / ') : r.rooms.join('·'); h += '<tr' + (r.ix && r.ix.length ? ' data-a="tkHi" data-v="' + rows.indexOf(r) + '" style="cursor:pointer" title="도면에서 근거 보기"' : '') + '><td>' + esc(r.label) + (r.key ? '' : ' <span style="color:#6B6B6B">의뢰서 항목 밖</span>') + '</td><td>' + takeNum(r.qty) + r.unit + '</td></tr>' + (function () { var x = takeEx(r), a = [sub ? esc(sub) : '', r.meth ? '<b>공법</b> ' + esc(r.meth) : '', x ? '<b>딸린 물량</b> ' + esc(x) : '', m ? '<b>자재·품</b> ' + esc(m) : ''].filter(Boolean); return a.length ? '<tr class="sub"><td colspan="2">' + a.join('<br>') + '</td></tr>' : ''; })(); }); });
      h += '</table>'; var lb = takeLabor(rows); if (lb) h += '<p class="jje-p">품 합계: ' + esc(lb) + '</p>'; }
    h += '<div class="jje-chips" style="margin-top:12px"><a class="jje-chip on" href="req/" target="_blank" rel="noopener" data-a="tkQuote">이 물량으로 견적 받기</a><button type="button" class="jje-chip" data-a="tkXlsx">산출서 엑셀(4장)</button><button type="button" class="jje-chip" data-a="tkCopy">물량표 글로 복사</button></div>';
    h += shopBlock(rows);
    h += '<p class="jje-p">금액은 여기에 나오지 않고 견적에서 나옵니다. 물량은 도면 기준 어림이며, 자재 주문 전에는 실측으로 확정합니다. 자재·품은 집지니 견적과 같은 기준표로 계산합니다.</p>';
    (function () { var rs = rooms(), ks = Object.keys(MAP.items).filter(function (k) { return areaSym(k) && !MAP.items[k].extra; }); if (!rs.length || !ks.length) return;
      h += '<div class="jje-h">면적으로 넣는 항목 — 공간을 누르면 그 공간 면적이 들어갑니다</div><p class="jje-p" style="margin:0 0 6px">마루·장판·도배·도장·바닥 타일은 공간을 눌러 넣습니다. 한 번 더 누르면 빠집니다. 공간의 일부만이면 「작업지시」에서 기호를 골라 직접 그리세요.</p>';
      CATS.forEach(function (c) { var its = ks.filter(function (k) { return c[3].indexOf(MAP.items[k].work) >= 0; }); if (!its.length) return; var nOn = 0, body = its.map(function (k) { var sy = areaSym(k), on = rs.map(function (r) { var i = areaAt(sy, r); return i >= 0 && reqKey(shapes[i]) === k; }), sum = 0; rs.forEach(function (r, i) { if (on[i] && mm) sum += pxArea(r.pts) * mm * mm / 1e6; }); if (on.some(Boolean)) nOn++;
          return '<div style="padding:6px 0 8px;border-top:1px solid #EAE5D8"><div style="font-size:15px;margin-bottom:5px">' + esc(MAP.items[k].label) + (sum ? ' <b style="font-weight:700">' + takeNum(R2(sum)) + '㎡</b>' : '') + '</div><div class="jje-chips"><button type="button" class="jje-chip" data-a="arAll" data-v="' + k + '" style="font-weight:700">집 전체 한 번에</button>' + rs.map(function (r, i) { return '<button type="button" class="jje-chip ' + (on[i] ? 'on' : '') + '" data-a="arRoom" data-v="' + k + '" data-r="' + i + '">' + esc(r.name) + '</button>'; }).join('') + '</div></div>'; }).join('');
        h += '<details class="jje-det"' + (nOn ? ' open' : '') + '><summary>' + c[0] + ' ' + esc(c[1]) + (nOn ? ' <b>' + nOn + '</b>' : '') + '</summary>' + body + '</details>'; }); })();
    h += '<div class="jje-h">도면에 찍지 않는 항목</div><p class="jje-p" style="margin:0 0 6px">보양·사다리차·도어락처럼 도면에 표시하지 않는 공사는 여기서 고르면 물량표에 들어갑니다.</p>';
    var have = {}; rows.forEach(function (r) { if (r.key && !r.chk) have[r.key] = 1; });
    CATS.forEach(function (c) { var its = []; c[3].forEach(function (w) { Object.keys(MAP.items).forEach(function (k) { var it = MAP.items[k]; if (it.work === w && !it.extra && !it.add && !have[k] && !areaSym(k)) its.push(k); }); }); if (!its.length) return; var nOn = its.filter(function (k) { return chk[k]; }).length;
      h += '<details class="jje-det"' + (nOn ? ' open' : '') + '><summary>' + c[0] + ' ' + esc(c[1]) + (nOn ? ' <b>' + nOn + '</b>' : '') + '</summary>' + its.map(function (k) { return '<label class="jje-ck"><input type="checkbox" data-chk="' + k + '"' + (chk[k] ? ' checked' : '') + '><span>' + esc(MAP.items[k].label) + '</span></label>'; }).join('') + '</details>'; });
    h += '<div class="jje-h">견적서에 따로 넣는 항목</div><p class="jje-p" style="margin:0 0 6px">품·부자재·운반처럼 도면 기호가 없는 견적 줄입니다. 공정마다 훑어 체크하면 물량표와 견적 의뢰에 함께 넘어갑니다. 수량은 견적에서 정합니다.</p>';
    CATS.forEach(function (c) { var its = []; c[3].forEach(function (w) { (XITEMS[w] || []).forEach(function (a) { var k = w + '.' + a[0]; if (MAP.items[k] && MAP.items[k].add) its.push(k); }); }); if (!its.length) return; var nOn = its.filter(function (k) { return chk[k]; }).length;
      h += '<details class="jje-det"' + (nOn ? ' open' : '') + '><summary>' + c[0] + ' ' + esc(c[1]) + ' <b>' + nOn + '/' + its.length + '</b></summary>' + its.map(function (k) { return '<label class="jje-ck"><input type="checkbox" data-chk="' + k + '"' + (chk[k] ? ' checked' : '') + '><span>' + esc(MAP.items[k].label) + '</span></label>'; }).join('') + '</details>'; });
    el.innerHTML = h;
  }
  // ── 기준선(레이저 먹줄): 방 안의 벽에서 벽까지 가는 세로·가로 줄. 기호와 선이 이 줄에 붙는다 (2026-11-11)
  function spanAt(x, y) { var r = roomAt(x, y); if (!r) return null; var n = r.pts.length, L = -1e9, Rr = 1e9, T = -1e9, B = 1e9;
    for (var i = 0; i < n; i++) { var a = r.pts[i], b = r.pts[(i + 1) % n];
      if ((a[1] > y) !== (b[1] > y)) { var xx = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); if (xx < x && xx > L) L = xx; if (xx > x && xx < Rr) Rr = xx; }
      if ((a[0] > x) !== (b[0] > x)) { var yy = a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]); if (yy < y && yy > T) T = yy; if (yy > y && yy < B) B = yy; } }
    return { r: r, L: L > -1e8 ? L : null, R: Rr < 1e8 ? Rr : null, T: T > -1e8 ? T : null, B: B < 1e8 ? B : null }; }
  function gExt(q) { var s = spanAt(q.x, q.y), o = U() * 0.3; if (q.o === 'v') return s && s.T != null && s.B != null ? [s.T - o, s.B + o] : [SY, SY + SH]; return s && s.L != null && s.R != null ? [s.L - o, s.R + o] : [SX, SX + SW]; }
  function gsnap(x, y) { var tol = Math.max(U() * 0.4, 9 / V.z), bx = tol, by = tol, nx = x, ny = y; if (hide['기준선']) return [x, y];
    shapes.forEach(function (q) { if (q.t !== 'guide') return; var e = gExt(q), d; if (q.o === 'v') { d = Math.abs(q.x - x); if (d < bx && y > e[0] - tol && y < e[1] + tol) { bx = d; nx = q.x; } } else { d = Math.abs(q.y - y); if (d < by && x > e[0] - tol && x < e[1] + tol) { by = d; ny = q.y; } } }); return [nx, ny]; }
  function gN(v) { return Math.max(1, Math.min(12, Math.round(Number(v) || 1))); }
  function guideAt(x, y) {
    var s = spanAt(x, y), mm = mmpp(), out = [], gV = gd.o !== 'h', gH = gd.o !== 'v', i, n, f = function (i, n) { return gd.half ? (i + 0.5) / n : (i + 1) / (n + 1); };
    if (gd.div) { if (!s || s.L == null || s.R == null || s.T == null || s.B == null) { say('나눌 방 안쪽을 눌러 주세요.'); return null; }
      if (gV) { n = gN(gd.nv); for (i = 0; i < n; i++) out.push({ t: 'guide', o: 'v', c: gd.c, x: R2(s.L + (s.R - s.L) * f(i, n)), y: y }); }
      if (gH) { n = gN(gd.nh); for (i = 0; i < n; i++) out.push({ t: 'guide', o: 'h', c: gd.c, x: x, y: R2(s.T + (s.B - s.T) * f(i, n)) }); }
      say(s.r.name + '에 기준선 ' + out.length + '줄을 넣었습니다.' + (gV && gH ? ' 줄이 만나는 곳마다 기호를 한 번에 놓을 수 있습니다.' : '')); return out; }
    var off = Number(gd.off), px = x, py = y, sp;
    if (off > 0) { if (!mm) { say('척도가 없어 거리를 맞출 수 없습니다. 「측정」에서 척도를 잡아 주세요.'); return null; } if (!s) { say('방 안쪽에서, 기준으로 삼을 벽 가까이를 눌러 주세요.'); return null; }
      var d = off / mm; if (gV && s.L != null && s.R != null) px = R2((x - s.L) <= (s.R - x) ? s.L + d : s.R - d); if (gH && s.T != null && s.B != null) py = R2((y - s.T) <= (s.B - y) ? s.T + d : s.B - d); say('벽에서 ' + off.toLocaleString('ko-KR') + 'mm 띄운 자리에 기준선을 놓았습니다.'); }
    else { sp = snapPt(x, y); px = sp[0]; py = sp[1]; say('기준선을 놓았습니다. 「선택」으로 눌러 벽에서 띄울 거리를 숫자로 맞출 수 있습니다.'); }
    if (gV) out.push({ t: 'guide', o: 'v', c: gd.c, x: px, y: y }); if (gH) out.push({ t: 'guide', o: 'h', c: gd.c, x: x, y: py }); return out;
  }
  // 세로줄과 가로줄이 같은 방 안에서 만나는 점들
  function gCross() { var vs = [], hs = [], out = []; if (hide['기준선']) return out; shapes.forEach(function (q) { if (q.t === 'guide') (q.o === 'v' ? vs : hs).push(q); });
    vs.forEach(function (a) { var ra = roomAt(a.x, a.y); if (!ra) return; hs.forEach(function (b) { if (roomAt(b.x, b.y) === ra && roomAt(a.x, b.y) === ra) out.push([a.x, b.y, ra]); }); }); return out; }
  function gKind() { return SYMS[wk.k] && SYMS[wk.k][2] === 'p' ? wk.k : 'dl'; }
  function gFill() { var k = gKind(), tol = U() * 0.3, P = gCross().filter(function (p) { return !shapes.some(function (q) { return q.t === 'wk' && q.k === k && q.f === 'p' && Math.hypot(q.x - p[0], q.y - p[1]) < tol; }); });
    if (!P.length) { toast('놓을 자리가 없습니다. 세로 기준선과 가로 기준선이 같은 방 안에서 만나야 합니다.'); return; } snap(); var gr = [], gi = [];
    P.forEach(function (p) { var j = gr.indexOf(p[2]); if (j < 0) { gr.push(p[2]); gi.push(grpSeq++); j = gr.length - 1; } var o = { t: 'wk', k: k, st: wk.st === 'remove' ? 'new' : wk.st, f: 'p', x: p[0], y: p[1], grp: gi[j] }; if (k === 'core') { o.dia = wk.dia; o.at = wk.at; } shapes.push(rqStamp(o)); });
    sel = -1; touch(); sideDraw(); say(SYMS[k][1] + ' ' + P.length + '개를 기준선이 만나는 곳에 놓았습니다.'); }
  function gColChips(a, cur) { return GCOL.map(function (c) { return '<button type="button" class="jje-chip ' + (cur === c[0] ? 'on' : '') + '" data-a="' + a + '" data-v="' + c[0] + '"><i style="background:' + c[0] + '"></i>' + c[1] + '</button>'; }).join(''); }
  function chipB(a, v, on, tx) { return '<button type="button" class="jje-chip ' + (on ? 'on' : '') + '" data-a="' + a + '" data-v="' + v + '">' + tx + '</button>'; }
  function guidePane() { var nG = shapes.filter(function (q) { return q.t === 'guide'; }).length, nX = gCross().length, k = gKind(), num = function (id, v) { return '<input type="number" id="' + id + '" min="1" max="12" value="' + v + '" style="width:70px">'; }, sp = function (t) { return '<span style="font-size:14.5px;color:#6B6B6B">' + t + '</span>'; };
    return '<div class="jje-h">기준선 방향</div><div class="jje-chips">' + chipB('gO', 'v', gd.o === 'v', '세로') + chipB('gO', 'h', gd.o === 'h', '가로') + chipB('gO', 'x', gd.o === 'x', '십자') + '</div>' +
      '<div class="jje-h">줄 색</div><div class="jje-chips">' + gColChips('gC', gd.c) + '</div>' +
      '<div class="jje-h">놓는 방법</div><div class="jje-chips">' + chipB('gDiv', '0', !gd.div, '한 줄씩') + chipB('gDiv', '1', gd.div, '방을 고르게 나누기') + '</div>' +
      (gd.div ? '<div class="jje-row">' + (gd.o !== 'h' ? sp('세로') + num('jjeGNv', gd.nv) + sp('줄') : '') + (gd.o !== 'v' ? sp('가로') + num('jjeGNh', gd.nh) + sp('줄') : '') + '</div><div class="jje-chips" style="margin-top:8px">' + chipB('gHalf', '1', gd.half, '벽에서 반 간격') + chipB('gHalf', '0', !gd.half, '모두 같은 간격') + '</div><p class="jje-p">방 안쪽을 한 번 누르면 그 방에 줄이 들어갑니다. 매입등은 보통 「벽에서 반 간격」으로 놓습니다.</p>'
        : '<div class="jje-row">' + sp('벽에서') + '<input type="number" id="jjeGOff" min="0" step="10" value="' + esc(gd.off) + '" placeholder="비우면 누른 자리" style="width:150px">' + sp('mm') + '</div><p class="jje-p">숫자를 넣고 벽 가까이를 누르면, 가까운 쪽 벽에서 그만큼 띄운 자리에 줄이 놓입니다. 가벽 자리를 잡을 때 씁니다.' + (mmpp() ? '' : ' <span style="color:#b4232a">지금은 척도가 없어 숫자로는 못 놓습니다.</span>') + '</p>') +
      (nG ? '<div class="jje-h">놓은 기준선 ' + nG + '줄</div><div class="jje-chips">' + (nX ? '<button type="button" class="jje-chip on" data-a="gFill">만나는 곳마다 「' + SYMS[k][1] + '」 놓기 (' + nX + '곳)</button>' : '') + '<button type="button" class="jje-chip" data-a="gClear">기준선 모두 지우기</button></div>' : '') +
      '<p class="jje-p">기준선 가까이에 기호를 놓거나 선을 그으면 줄에 붙습니다. 숫자는 가까운 벽에서 띄운 거리(mm)이고, 작업지시서 도면에도 같이 찍힙니다. 필요 없으면 「겹쳐 보기」에서 끕니다.</p>'; }
  // 벽·모서리에 붙기: 모서리가 먼저, 다음이 벽선
  function snapPt(x, y) { var tol = Math.max(U() * 0.45, 9 / V.z), best = null, bd = tol; rooms().forEach(function (r) { r.pts.forEach(function (p) { var d = Math.hypot(p[0] - x, p[1] - y); if (d < bd) { bd = d; best = [p[0], p[1]]; } }); }); if (best) return best;
    bd = tol * 0.8; rooms().forEach(function (r) { var n = r.pts.length; for (var i = 0; i < n; i++) { var a = r.pts[i], b = r.pts[(i + 1) % n], dx = b[0] - a[0], dy = b[1] - a[1], L = dx * dx + dy * dy; if (!L) continue; var t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / L)), q = [a[0] + t * dx, a[1] + t * dy], d = Math.hypot(q[0] - x, q[1] - y); if (d < bd) { bd = d; best = [Math.round(q[0]), Math.round(q[1])]; } } });
    return best || [x, y]; }
  // 다각형을 안쪽으로 d 만큼 들인다(직각 위주 방 모양에서 충분)
  function inset(P, d) { var n = P.length, s = sArea(P) > 0 ? 1 : -1, out = []; for (var i = 0; i < n; i++) { var a = P[(i + n - 1) % n], b = P[i], c = P[(i + 1) % n], l1 = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, l2 = Math.hypot(c[0] - b[0], c[1] - b[1]) || 1;
      var n1 = [-(b[1] - a[1]) / l1 * s, (b[0] - a[0]) / l1 * s], n2 = [-(c[1] - b[1]) / l2 * s, (c[0] - b[0]) / l2 * s], bx = n1[0] + n2[0], by = n1[1] + n2[1], bl = bx * bx + by * by; if (bl < 1e-6) { out.push([b[0] + n1[0] * d, b[1] + n1[1] * d]); continue; }
      var k = 2 / bl; out.push([b[0] + bx * d * Math.min(k, 3), b[1] + by * d * Math.min(k, 3)]); } return out; }
  // 벽에 붙는 기구(양변기·세면대)는 가까운 벽을 등지게 돌려 놓는다
  function autoRot(x, y) { var r = roomAt(x, y); if (!r) return 0; var bd = 1e9, bq = null, n = r.pts.length; for (var i = 0; i < n; i++) { var a = r.pts[i], b = r.pts[(i + 1) % n], dx = b[0] - a[0], dy = b[1] - a[1], L = dx * dx + dy * dy; if (!L) continue; var t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / L)), q = [a[0] + t * dx, a[1] + t * dy], d = Math.hypot(q[0] - x, q[1] - y); if (d < bd) { bd = d; bq = q; } }
    if (!bq || bd < 0.5) return 0; var ang = Math.atan2(y - bq[1], x - bq[0]) * 180 / Math.PI - 90; return ((Math.round(ang / 90) * 90) % 360 + 360) % 360; }

  // ── 화면 틀
  function css() {
    if ($('jjeCss')) return; var st = doc.createElement('style'); st.id = 'jjeCss';
    st.textContent = '.jje{--ln:#C8C4BC;--ink:#2A2A2A;--sub:#6B6B6B;--gr:#33491C;--soft:#E8EEDC;position:relative;display:flex;flex-direction:column;height:max(640px,calc(100vh - 96px));border:1px solid var(--ln);background:#fff;color:var(--ink);font-size:15px;line-height:1.5;font-family:' + FONT.replace(/"/g, "'") + '}' +
      '.jje *{box-sizing:border-box}.jje button{font-family:inherit;cursor:pointer;color:inherit}.jje.full{position:fixed;inset:0;z-index:400;height:auto;border:0}' +
      '.jje-top{display:flex;align-items:center;gap:8px;padding:6px 10px;border-bottom:1px solid var(--ln);min-height:54px;background:#FBF8F1}.jje-top h3{font-size:17px;font-weight:700;margin:0;white-space:nowrap}.jje-top .nm{color:var(--sub);font-size:14.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1;min-width:0}' +
      '.jje-sv{position:relative;display:inline-block}.jje-svm{position:absolute;right:0;top:calc(100% + 6px);z-index:40;width:300px;background:#fff;border:1px solid #9A9A9A;box-shadow:0 8px 24px rgba(0,0,0,.12);padding:6px 0}.jje-svm[hidden]{display:none}.jje-svm button{display:block;width:100%;text-align:left;border:0;background:none;padding:11px 16px;font:inherit;cursor:pointer;line-height:1.45}.jje-svm button+button{border-top:1px solid #ECE7DC}.jje-svm button:hover{background:#F5F1E8}.jje-svm b{display:block;font-size:15px;color:#2A2A2A}.jje-svm small{display:block;font-size:13px;color:#6B6B6B;margin-top:2px}' +
      '.jje-sheets{flex:none;display:flex;align-items:stretch;border-bottom:1px solid var(--ln);background:#EFEADD;min-height:46px}.jje-sheets[hidden]{display:none}.jje-shs{flex:1;min-width:0;display:flex;overflow-x:auto;overflow-y:hidden;-webkit-overflow-scrolling:touch;scrollbar-width:thin;overscroll-behavior-x:contain}' +
      '.jje-sh{flex:none;border:0;border-right:1px solid var(--ln);background:transparent;border-radius:0;min-height:46px;padding:0 16px;font-size:15px;color:#4a4a4a;white-space:nowrap;display:inline-flex;align-items:center;gap:7px}.jje-sh:hover{background:#E6E0D0}.jje-sh b{font-weight:600;color:#8a8478;font-variant-numeric:tabular-nums}.jje-sh.on{background:#fff;color:var(--ink);font-weight:700;box-shadow:inset 0 3px 0 var(--ink)}.jje-sh.on b{color:var(--ink)}' +
      '.jje-sh i{width:7px;height:7px;border-radius:50%;flex:none;display:none}.jje-sh.dirty i{display:inline-block;background:#b4232a}.jje-sh.fixed:not(.dirty) i{display:inline-block;background:transparent;box-shadow:inset 0 0 0 1.5px var(--gr)}' +
      '.jje-sheets{position:relative}.jje-shx{flex:none;display:flex;align-items:center;gap:8px;padding:0 8px;border-left:1px solid var(--ln);font-size:13.5px;color:var(--sub);white-space:nowrap}.jje-shx em{font-style:normal;font-weight:700;color:#b4232a}.jje-shx button{position:relative;min-height:38px;padding:0 12px;border:1px solid #9A9A9A;background:#fff;color:#2A2A2A;border-radius:2px;font-size:14.5px;font-weight:600}.jje-shx button i{position:absolute;right:-3px;top:-3px;width:9px;height:9px;border-radius:50%;background:#b4232a}.jje-shx button:disabled{opacity:.5}' +
      '.jje-shm{position:absolute;right:6px;top:calc(100% + 4px);z-index:45;width:min(300px,calc(100vw - 12px));background:#fff;border:1px solid #9A9A9A;box-shadow:0 8px 24px rgba(0,0,0,.14);padding:4px 0}.jje-shm button{display:block;width:100%;text-align:left;border:0;background:none;padding:11px 14px;line-height:1.45;min-height:48px}.jje-shm button+button{border-top:1px solid #ECE7DC}.jje-shm button:hover{background:#F5F1E8}.jje-shm b{display:block;font-size:15px;font-weight:600}.jje-shm small{display:block;font-size:12.5px;color:var(--sub)}.jje-shm .warn b{color:#b4232a}' +
      '.jje.lk .jje-rail button[data-v=room],.jje.lk .jje-rail button[data-v=win],.jje.lk .jje-rail button[data-v=door],.jje.lk .jje-rail button[data-v=scale]{opacity:.32}.jje.lk-sheet #jjeBg{opacity:.62}.jje.lk-edit .jje-view{box-shadow:inset 0 0 0 3px #b4232a}' +
      '@media (max-width:1100px){.jje-sheets{min-height:50px}.jje-sh{min-height:50px;padding:0 18px;font-size:15.5px}}' +
      '.jje-helpm{display:none;align-items:center;text-decoration:none}#jjeTip{display:none;position:absolute;z-index:8;max-width:min(280px,calc(100% - 8px));background:#1C1F1B;color:#fff;font-size:13.5px;line-height:1.45;padding:7px 10px;border-radius:4px;box-shadow:0 4px 14px rgba(0,0,0,.25);pointer-events:none;word-break:keep-all}' +
      '#jjeHint{display:none;position:absolute;left:4px;bottom:46px;z-index:5;max-width:calc(100% - 8px);background:rgba(28,31,27,.88);color:#fff;font-size:12.5px;line-height:1.4;padding:6px 9px;border-radius:4px;pointer-events:none;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
      '.jje-b{min-height:40px;padding:0 13px;border:1px solid #9A9A9A;background:#fff;border-radius:2px;font-size:15px;font-weight:600;white-space:nowrap}.jje-b:hover{background:#F5F1E8}.jje-b{color:#2A2A2A;font-family:inherit;cursor:pointer}.jje-b.dark{background:#2A2A2A;border-color:#2A2A2A;color:#F5F1E8}.jje-b.dark:hover{background:#111}.jje-b:disabled{opacity:.4;cursor:default}' +
      '.jje-main{flex:1;display:flex;min-height:0}' +
      '.jje-rail{width:86px;border-right:1px solid var(--ln);overflow-y:auto;padding:6px 5px;display:flex;flex-direction:column;gap:2px;background:#FBF8F1;flex:none}' +
      '.jje-rail button{border:0;background:transparent;border-radius:2px;padding:7px 2px 6px;display:flex;flex-direction:column;align-items:center;gap:3px;font-size:13px;color:#4a4a4a;line-height:1.2;min-height:52px;flex:none}.jje-rail button:hover{background:#EDE7D8}.jje-rail button.on{background:var(--ink);color:#F5F1E8;font-weight:700}' +
      '.jje-rail svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}.jje-rail .sep{font-size:12px;color:#8a8478;padding:6px 0 1px;text-align:center;border-top:1px solid var(--ln);margin-top:4px;flex:none}.jje-rail .cols{display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:6px 14px;justify-items:center;flex:none}.jje-rail .cols span{width:22px;height:22px;border-radius:50%;cursor:pointer}' +
      '.jje-view{flex:1;position:relative;overflow:hidden;background:#dcd8cd;touch-action:none;min-width:0;min-height:0;-webkit-user-select:none;user-select:none}' +
      '#jjeStage{position:absolute;left:0;top:0;transform-origin:0 0;background:#f7f4ee;box-shadow:0 0 0 1px #c4bfb2}#jjeStage img{position:absolute;left:0;top:0;display:none;max-width:none;user-select:none;-webkit-user-drag:none;pointer-events:none}#jjeCv{position:absolute;left:0;top:0;width:100%;height:100%}' +
      '.jje-float{position:absolute;background:rgba(255,255,255,.96);border:1px solid #9A9A9A;border-radius:2px;font-size:14px;display:flex;align-items:center;gap:2px;padding:2px}.jje-float button{border:0;background:transparent;border-radius:0;min-width:40px;height:40px;padding:0 9px;font-size:15px;font-weight:600}.jje-float button:hover{background:#EDE7D8}' +
      '.jje-say{flex:none;display:flex;gap:14px;align-items:center;padding:6px 12px;border-bottom:1px solid var(--ln);background:#fff;font-size:14.5px;line-height:1.45;min-height:37px}.jje-cost{flex:none;padding:7px 12px;border-bottom:1px solid var(--ln);background:#FBF8F1;font-size:15px;line-height:1.5}.jje-cost b{font-size:17px;font-weight:700}.jje-say span{flex:1;min-width:0}.jje-say a{flex:none;color:var(--ink);font-weight:600;text-decoration:underline;text-underline-offset:3px;white-space:nowrap}' +
      '#jjeTrace{position:absolute;left:10px;top:60px;z-index:7;width:270px;background:#fff;border:1px solid var(--ln);border-radius:6px;box-shadow:0 4px 16px rgba(0,0,0,.16);padding:10px 12px;display:none;font-size:14px}#jjeTrace .row{display:flex;gap:4px;align-items:center;flex-wrap:wrap;margin:7px 0}#jjeTrace button{min-height:34px;padding:0 9px}' +
      '#jjeLayers{position:absolute;left:10px;top:60px;z-index:6;width:262px;max-height:calc(100% - 76px);overflow:auto;background:#fff;border:1px solid var(--ln);border-radius:6px;box-shadow:0 4px 16px rgba(0,0,0,.16);padding:6px 4px;display:none;font-size:15px}' +
      '.jje-lay{display:flex;align-items:center;gap:9px;padding:0 9px;min-height:40px;border-radius:4px;cursor:pointer;user-select:none}.jje-lay:hover{background:#F5F1E8}.jje-lay i{width:10px;height:10px;border-radius:50%;flex:none}.jje-lay .n{flex:1}.jje-lay .ct{color:var(--sub);font-size:13.5px;font-variant-numeric:tabular-nums}' +
      '.jje-sw{width:34px;height:20px;border-radius:10px;background:#bdb8ab;position:relative;flex:none}.jje-sw:after{content:"";position:absolute;left:2px;top:2px;width:16px;height:16px;border-radius:50%;background:#fff;transition:left .12s}.jje-lay.on .jje-sw{background:var(--gr)}.jje-lay.on .jje-sw:after{left:16px}.jje-lay.off .n{color:#9a958a}.jje-layh{font-size:13px;color:#8a8478;padding:8px 9px 2px}' +
      '#jjeAsk{position:absolute;left:50%;top:56px;transform:translateX(-50%);z-index:9;background:#fff;border:1.5px solid var(--ink);border-radius:6px;padding:12px;box-shadow:0 6px 22px rgba(0,0,0,.2);display:none;width:min(360px,calc(100% - 20px))}#jjeAsk input{width:100%;font:inherit;font-size:17px;height:46px;padding:0 10px;border:1.5px solid #6B6B6B;border-radius:6px}' +
      '.jje-side{width:344px;border-left:1px solid var(--ln);display:flex;flex-direction:column;min-height:0;flex:none;background:#fff}' +
      '.jje-tabs{display:flex;border-bottom:1px solid var(--ln);flex:none}.jje-tabs button{flex:1;border:0;background:transparent;min-height:46px;padding:0 4px;font-size:15.5px;color:var(--sub);border-bottom:3px solid transparent}.jje-tabs button.on{color:var(--ink);font-weight:700;border-bottom-color:var(--ink)}.jje-tabs .fold{display:none;flex:none;width:52px;border-left:1px solid var(--ln)}' +
      '.jje-pane{flex:1;overflow-y:auto;padding:12px 12px 20px;display:none}.jje-pane.on{display:block}' +
      '.jje-h{font-size:13.5px;font-weight:700;color:var(--sub);margin:16px 0 7px}.jje-h:first-child{margin-top:0}' +
      '.jje-pk{display:flex;align-items:flex-start;gap:10px;width:100%;text-align:left;background:#fff;border:0;border-top:1px solid #d9d2c0;padding:11px 2px;cursor:pointer;font:inherit;color:inherit}.jje-pk:hover{background:#faf8f2}' +
      '.jje-pk .pk-c{flex:none;width:20px;height:20px;border:1.5px solid #2a2a2a;display:flex;align-items:center;justify-content:center;font-size:14px;line-height:1;margin-top:2px;background:#fff}.jje-pk.on .pk-c{background:#2a2a2a;color:#fff}' +
      '.jje-pk .pk-n{flex:1;min-width:0}.jje-pk .pk-n b{display:block;font-size:15px;font-weight:600}.jje-pk .pk-n small{display:block;font-size:12.5px;color:var(--sub);line-height:1.5;margin-top:2px}' +
      '.jje-pk .pk-q{flex:none;font-size:14px;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap;padding-top:2px}' +
      '.pk-r{border-top:1px solid #d9d2c0;padding:10px 2px}.pk-r1{display:flex;justify-content:space-between;gap:10px;font-size:14.5px}.pk-r1 b{font-weight:600}.pk-r1 span{font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:600}.pk-r2{font-size:12.5px;line-height:1.65;color:var(--sub);margin-top:3px}' +
      '.pk-x{font-size:13px;line-height:1.6;color:#3d3d3d;padding:0 2px 9px 32px}.pk-x span{color:var(--sub)}' +
      '.jje-chips{display:flex;flex-wrap:wrap;gap:6px}.jje-chip{border:1px solid #b9b4a8;background:#fff;border-radius:2px;padding:0 11px;min-height:40px;font-size:15px;display:inline-flex;align-items:center;gap:7px;line-height:1.25;text-align:left}.jje-chip:hover{background:#F5F1E8}.jje-chip.on{border-color:var(--ink);background:var(--ink);color:#F5F1E8;font-weight:700}.jje-chip.on i{box-shadow:0 0 0 1px #F5F1E8}.jje-chip.off{opacity:.45}.jje-chip i{width:4px;height:15px;display:inline-block;flex:none}' +
      '.jje-grid{display:grid;grid-template-columns:1fr 1fr;column-gap:10px;border-top:1px solid var(--ink)}.jje-sym{border:0;border-bottom:1px solid #DDD7C8;background:#fff;border-radius:0;min-height:46px;padding:2px 4px 2px 0;font-size:14.5px;display:flex;align-items:center;gap:4px;line-height:1.25;text-align:left}.jje-sym:hover{background:#F5F1E8}.jje-sym.on{box-shadow:inset 3px 0 0 var(--ink);background:#EFE9DA;font-weight:700}.jje-sym canvas{width:40px;height:40px;flex:none}' +
      '.jje-card{border-left:3px solid var(--ink);padding:2px 0 6px 12px;margin-bottom:16px}.jje-card input,.jje-card select,.jje-pane input[type=text],.jje-pane input[type=number]{font:inherit;font-size:16px;height:42px;padding:0 9px;border:1px solid #8a8478;border-radius:2px;width:100%;background:#fff;color:var(--ink)}' +
      '.jje-row{display:flex;gap:8px;align-items:center;margin-top:8px}.jje-row label{font-size:14.5px;color:var(--sub);flex:none;width:44px}.jje-mrow{margin-top:6px}.jje-mrow label{width:78px}.jje-pane select{font:inherit;font-size:15.5px;height:42px;padding:0 6px;border:1px solid #8a8478;border-radius:2px;flex:1;min-width:0;width:auto;background:#fff;color:var(--ink)}.jje-take tr.sub b{font-weight:700;color:#4a463e;margin-right:2px}' +
      '.jje-qty{width:100%;border-collapse:collapse;font-size:15px}.jje-qty td{padding:6px 2px;border-bottom:1px solid #DDD7C8}.jje-qty td:last-child{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.jje-qty tr.tr td{text-align:left;font-weight:700;border-bottom:1.5px solid var(--ink);padding-top:12px}' +
      '.jje-p{font-size:14.5px;color:var(--sub);line-height:1.6;margin:10px 0 0}a.jje-chip{text-decoration:none}' +
      '.jje-take tr.sub td{font-size:13px;color:var(--sub);padding:0 2px 7px;text-align:left;white-space:normal;line-height:1.5}.jje-take tr:not(.sub):not(.tr) td{border-bottom:0;padding-bottom:2px}.jje-take tr.sub td,.jje-take tr:not(.tr):last-child td{border-bottom:1px solid #DDD7C8}' +
      '.jje-det{border-bottom:1px solid #DDD7C8}.jje-det summary{min-height:40px;display:flex;align-items:center;gap:8px;cursor:pointer;font-size:15px}.jje-det summary b{font-size:13px;background:var(--ink);color:#F5F1E8;padding:0 6px}.jje-ck{display:flex;gap:9px;align-items:flex-start;padding:6px 0 6px 4px;font-size:14.5px;line-height:1.45;cursor:pointer}.jje-ck input{width:18px;height:18px;margin:2px 0 0;flex:none}' +
      '#jjeSheet{position:fixed;inset:0;z-index:2000;background:rgba(26,26,26,.66);overflow:auto;padding:14px}.jjs-bar{max-width:920px;margin:0 auto 10px;display:flex;gap:6px;flex-wrap:wrap;align-items:center}.jjs-bar .sp{flex:1}' +
      '.jjsheet{background:#fff;max-width:920px;margin:0 auto;padding:30px 32px;color:#1C1F1B;font-size:14px;line-height:1.7;word-break:keep-all;font-family:' + FONT.replace(/"/g, "'") + '}.jjsheet *{box-sizing:border-box}' +
      '.jjsheet .tb{display:grid;grid-template-columns:minmax(0,1fr) 250px;border-top:2px solid #1C1F1B;border-bottom:1px solid #DCDFD8}.jjsheet .tb .ti{padding:12px 4px 10px;border-right:1px solid #DCDFD8}.jjsheet .tb h2{font-size:23px;margin:0;font-weight:700;letter-spacing:-1px;text-align:left;display:flex;align-items:center;gap:9px}.jjsheet .tb h2::before{content:"";width:18px;height:18px;border-radius:4px;background:#1F5E2E;flex:none}.jjsheet .tb .s{color:#6B7067;margin-top:2px}.jjsheet .tb dl{margin:0;display:grid;grid-template-columns:62px 1fr}.jjsheet .tb dt,.jjsheet .tb dd{margin:0;padding:5px 8px;border-bottom:1px solid #DCDFD8;font-size:13px}.jjsheet .tb dt{color:#6B7067;font-weight:600}.jjsheet .tb dt:nth-last-of-type(1),.jjsheet .tb dd:last-child{border-bottom:0}' +
      '.jjsheet .dw{border:0;border-bottom:1px solid #DCDFD8;display:block;width:100%}.jjsheet .lg{border:0;border-bottom:1px solid #DCDFD8;color:#1C1F1B;padding:7px 10px;display:flex;flex-wrap:wrap;gap:4px 16px;font-size:12.5px;align-items:center}.jjsheet .lg b{margin-right:2px}.jjsheet .lg span{display:inline-flex;align-items:center;gap:4px;white-space:nowrap}.jjsheet .lg img{width:22px;height:22px}' +
      '.jjsheet h3{font-size:16px;margin:26px 0 0;padding:0 0 6px;border-bottom:1px solid #DCDFD8;color:#1C1F1B;font-weight:600;letter-spacing:-.4px}.jjsheet h4{font-size:14.5px;margin:16px 0 0;padding:4px 0;color:#1F5E2E;font-weight:700}' +
      '.jjsheet table{width:100%;border-collapse:collapse;table-layout:fixed}.jjsheet .grp{break-inside:avoid}.jjsheet h4{break-after:avoid}.jjsheet th,.jjsheet td{border:0;border-bottom:1px solid #DCDFD8;padding:7px 7px;text-align:left;vertical-align:top;font-size:13.5px}.jjsheet th{border-bottom:1px solid #1C1F1B;color:#6B7067;font-weight:600;font-size:12.5px;white-space:nowrap}.jjsheet td.r,.jjsheet th.r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.jjsheet td.c,.jjsheet th.c{text-align:center;white-space:nowrap}.jjsheet tr{break-inside:avoid}' +
      '.jjsheet .no{display:inline-block;min-width:22px;height:22px;line-height:22px;border-radius:11px;color:#fff;font-weight:700;font-size:12.5px;text-align:center;padding:0 5px}.jjsheet .memo{border:1px solid #DCDFD8;border-radius:4px;min-height:74px;padding:6px 8px;margin-top:16px}.jjsheet .memo div{min-height:44px;outline:none;margin-top:4px}.jjsheet .ft{margin-top:12px;color:#6B7067;font-size:12.5px;line-height:1.6}' +
      '#jje3d{position:fixed;inset:0;z-index:2010;background:rgba(26,26,26,.66);display:flex;align-items:center;justify-content:center;padding:14px}#jje3d .bx{background:#fff;width:min(980px,100%);max-height:96vh;overflow:auto;padding:12px;border-radius:6px}' +
      '@media (max-width:480px){#jjeFull{display:none}.jje-lg{display:none}.jje-top .jje-b{padding:0 8px}}@media (max-width:860px){.jje{height:calc(100vh - 20px);height:calc(100dvh - 20px);font-size:15px}.jje-top{padding:5px 8px;min-height:52px;gap:6px}.jje-top .nm{display:none}.jje-top h3{flex:1;font-size:16px}.jje-b{padding:0 10px;min-height:42px}' +
      '.jje-main{flex-direction:column}.jje-rail{width:auto;flex-direction:row;overflow-x:auto;overflow-y:hidden;border-right:0;border-bottom:1px solid var(--ln);padding:4px;gap:2px}.jje-rail button{min-width:62px;min-height:54px;padding:6px 2px 4px}.jje-rail .sep{display:none}.jje-rail .cols{display:flex;padding:0 8px;align-items:center}' +
      '.jje-side{width:auto;border-left:0;border-top:1.5px solid var(--ink);height:48px;transition:height .15s}.jje.side-open .jje-side{height:54%}.jje-tabs .fold{display:block}.jje-pane{display:none!important}.jje.side-open .jje-pane.on{display:block!important}#jjeLayers{top:54px}}' +
      '@media (max-width:640px){#jjeSheet{padding:8px}.jjsheet{padding:14px 12px;font-size:13px}.jjsheet .tb{grid-template-columns:minmax(0,1fr)}.jjsheet .tb .ti{border-right:0;border-bottom:1px solid #DCDFD8}.jjsheet th,.jjsheet td{padding:4px 4px;font-size:12.5px}.jjsheet .wide{overflow-x:auto}.jjsheet .wide table{min-width:560px}}' +
      /* 휴대폰(640 이하) 배치 — 기본 규칙을 이겨야 하므로 맨 끝에 둔다 */
      '@media (max-width:640px){.jje-shx span,.jje-shx em{display:none}.jje-sheets{min-height:46px}.jje-sh{min-height:46px;padding:0 13px;font-size:14.5px}.jje-shx{padding:0 5px}.jje-shx button{padding:0 9px;font-size:13.5px}' +
      '.jje-top{min-height:44px;padding:3px 5px;gap:4px;overflow-x:auto;scrollbar-width:none}.jje-rail{padding:2px 4px}.jje-top h3,.jje-top .nm{display:none}.jje-top .jje-b{flex:none;min-height:38px;padding:0 7px!important;font-size:13.5px}.jje-say{min-height:30px;padding:3px 8px;font-size:13px}.jje-say span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}' +
      '.jje-rail button{min-width:56px;min-height:48px;font-size:12px}.jje-float{font-size:12.5px}.jje-float button{min-width:34px;height:34px;padding:0 7px;font-size:13px}#jjeScaleBox{display:none}.jje-fl-top{left:4px!important;top:4px!important;background:rgba(255,255,255,.9);padding:2px!important}.jje-fl-top button{height:30px;font-size:12.5px;padding:0 8px}.jje-fl-zoom{right:4px!important;bottom:4px!important;padding:2px!important}.jje-fl-zoom #jjeZoom{min-width:40px!important}#jjeUnit{display:none}' +
      '.jje-say{display:none}.jje-helpm{display:inline-flex!important}.jje-view{background:#F7F4EE}.jje.bg-dark .jje-view{background:#212830}#jjeHint.on{display:block}#jjeLayers,#jjeTrace{left:4px!important;top:40px!important;max-width:calc(100% - 8px);max-height:calc(100% - 92px);overflow:auto}}' +
      '.jje.home .jje-note{padding:7px 12px;font-size:14px;line-height:1.5;border-bottom:1px solid var(--ln);background:#fff;color:#1C1F1B}.jje.home .jje-note[hidden]{display:none}.jje.home .jje-b.go{background:#1F5E2E;border-color:#1F5E2E;color:#fff}.jje.home .jje-b,.jje.home .jje-float button{min-height:44px}.jje.home .jje-fl-zoom button{min-width:44px}.jje.home #jjeHint{white-space:normal;bottom:66px;line-height:1.55;height:auto;max-width:none;right:4px}' +
      '@media (max-width:860px){.jje.home .jje-top{min-height:52px;overflow-x:auto;scrollbar-width:none}.jje.home .jje-top>*{flex:none;order:5}.jje.home .jje-top [data-bar="find"]{order:0}.jje.home .jje-top [data-a="undo"]{order:1}.jje.home .jje-top [data-a="redo"]{order:2}.jje.home .jje-top .jje-sv{order:3}.jje.home .jje-top .jje-b.go{order:4}.jje.home .jje-top h3{display:none}.jje.home .jje-svm{position:fixed;left:8px;right:8px;top:56px;width:auto}}' +
      '@media print{#jjeSheet,#jje3d{display:none!important}}';
    doc.head.appendChild(st);
  }
  // 2026-12-30 끼워 쓰는 화면이 위 띠에 제 단추를 넣는 자리: OPT.bar = [{ id, t, first(맨 앞), go(강조) }] → OPT.onBar(id). 공개 쪽 cad.html 만 준다(주지 않으면 콘솔·고객 페이지는 그대로)
  function barHtml(first) { return (OPT.bar || []).filter(function (b) { return !!b.first === first; }).map(function (b) { return '<button type="button" class="jje-b jje-bar' + (b.go ? ' go' : '') + '" data-bar="' + esc(b.id) + '">' + esc(b.t) + '</button>'; }).join(''); }
  // 도면 등급(「자동 변환본 · 검수 전」): 화면 띠와 함께, 밖으로 나가는 파일·견적 자료에도 싣는다. 부르지 않는 화면(콘솔·고객 페이지)은 늘 비어 있다
  var STAMP = '';
  function titled(t) { return STAMP ? t + ' · ' + STAMP : t; }
  function note(t, stamp) { STAMP = String(stamp || '').slice(0, 40); var el = $('jjeNote'); if (!el) return; el.hidden = !t; el.textContent = t || ''; setTimeout(function () { if (active()) fit(); }, 30); }
  function mount(el, opt) {
    EL = el; OPT = opt || {}; css(); MK().catch(function () {}); kitLoad(); need('JJPlanStyle', 'plan_style.js?v=20261228c', function () { if (shapes.length) { BG = null; bgApply(); } }); need('JJCadIO', 'cad_io.js?v=20261230b');
    el.innerHTML = '<div class="jje" id="jjeRoot"><div class="jje-top">' + barHtml(true) + '<h3>집지니 CAD</h3><span class="nm" id="jjeNm"></span>' + barHtml(false) +
      '<button type="button" class="jje-b" data-a="undo" title="되돌리기">되돌리기</button><button type="button" class="jje-b" data-a="redo" title="다시 하기">다시</button><button type="button" class="jje-b dark" data-a="sheet">작업지시서</button><span class="jje-sv"><button type="button" class="jje-b" data-a="saveMenu" aria-haspopup="true" aria-expanded="false">저장</button><span class="jje-svm" id="jjeSaveMenu" hidden><button type="button" data-a="imgfile" data-v="pdf"><b>피디에프</b><small>인쇄·업체에 보내기 (A3 한 장)</small></button><button type="button" data-a="imgfile" data-v="jpg"><b>사진 파일</b><small>문자·메신저로 보내기</small></button><button type="button" data-a="cadfile" data-v="dwg"><b>오토캐드 파일 (.dwg)</b><small>설계사무소·시공사용, 벽·문·창·공사 표시가 층으로 나뉨</small></button><button type="button" data-a="cadfile" data-v="dxf"><b>캐드 교환 파일 (.dxf)</b><small>다른 캐드 프로그램용</small></button></span></span><button type="button" class="jje-b" data-a="cadBg" title="도면 바탕을 짙은 색(캐드 화면) ↔ 흰색(출력)으로 바꿉니다"><span class="jje-lg">배경 </span>반전</button><button type="button" class="jje-b" data-a="full" id="jjeFull">넓게</button><a class="jje-b jje-helpm" href="' + (OPT.root || '') + 'cad-guide.html" target="_blank" rel="noopener">사용법</a></div>' +
      '<div class="jje-sheets" id="jjeSheets" hidden></div>' +
      '<div class="jje-say"><span id="jjeSay"></span><a href="' + (OPT.root || '') + 'cad-guide.html" target="_blank" rel="noopener">사용법</a></div>' +
      (OPT.bar ? '<div class="jje-note" id="jjeNote" hidden></div>' : '') + '<div class="jje-cost" id="jjeCost" style="display:none"></div>' +
      '<div class="jje-main"><div class="jje-rail" id="jjeRail"></div>' +
      '<div class="jje-view" id="jjeWrap"><div id="jjeStage"><img id="jjeBg" alt=""><canvas id="jjeCv"></canvas></div>' +
      '<div class="jje-float jje-fl-top" style="left:10px;top:10px;z-index:4"><button type="button" data-a="layers" title="공종별로 켜고 끄기">겹쳐 보기</button><button type="button" data-a="trace" title="고객이 준 조명·콘센트 계획 그림을 도면 위에 겹쳐 놓고 그대로 따라 찍기" style="margin-left:4px">따라 찍기 그림</button></div><div id="jjeLayers"></div><div id="jjeTrace"></div>' +
      '<div class="jje-float" id="jjeScaleBox" style="left:10px;bottom:10px;padding:6px 10px;max-width:calc(100% - 250px);font-size:13.5px"><span id="jjeScale"></span></div>' +
      '<div class="jje-float jje-fl-zoom" style="right:10px;bottom:10px"><button type="button" data-a="zoomOut" title="작게" aria-label="작게">－</button><span id="jjeZoom" style="min-width:48px;text-align:center">100%</span><button type="button" data-a="zoomIn" title="크게" aria-label="크게">＋</button><button type="button" data-a="fit">맞춤</button><button type="button" data-a="unit" id="jjeUnit" title="화면 치수 단위 바꾸기 (작업지시서·파일은 늘 mm)">' + unitU + '</button></div>' +
      '<div class="jje-float" id="jjeLen" style="left:10px;top:58px;z-index:5;display:none;padding:4px 6px;gap:4px"><span id="jjeLenTx" style="font-size:14px;padding:0 4px">길이</span><input id="jjeLenIn" inputmode="decimal" autocomplete="off" placeholder="예: 360" style="width:92px;height:38px;font-size:17px;padding:0 8px;border:1px solid #9A9A9A;border-radius:2px"><span id="jjeLenU" style="font-size:14px">cm</span>' +
      '<button type="button" data-a="lenDir" data-v="Right" title="오른쪽으로" aria-label="오른쪽으로">→</button><button type="button" data-a="lenDir" data-v="Down" title="아래로" aria-label="아래로">↓</button><button type="button" data-a="lenDir" data-v="Left" title="왼쪽으로" aria-label="왼쪽으로">←</button><button type="button" data-a="lenDir" data-v="Up" title="위로" aria-label="위로">↑</button><button type="button" data-a="lenOk" style="background:#1C1F1B;color:#fff">확정</button><button type="button" data-a="lenNo">취소</button></div>' +
      '<div id="jjeTip" role="status"></div><div id="jjeHint"></div><div id="jjeAsk"></div></div>' +
      '<div class="jje-side"><div class="jje-tabs" id="jjeTabs"></div><div class="jje-pane" id="jjePanePick"></div><div class="jje-pane" id="jjePaneWork"></div><div class="jje-pane" id="jjePaneTake"></div><div class="jje-pane" id="jjePaneMeas"></div><div class="jje-pane" id="jjePaneInfo"></div></div></div></div>';
    if (OPT.bar) { $('jjeRoot').classList.add('home'); $('jjeRoot').addEventListener('click', function (ev) { var b = ev.target.closest('[data-bar]'); if (b && OPT.onBar) OPT.onBar(b.getAttribute('data-bar')); }); }
    var wrap = $('jjeWrap');
    wrap.addEventListener('pointerdown', onDown); wrap.addEventListener('pointermove', onMove); wrap.addEventListener('pointerup', onUp); wrap.addEventListener('pointercancel', onUp);
    wrap.addEventListener('wheel', function (ev) { if (ev.target.closest('#jjeAsk,#jjeLayers')) return; ev.preventDefault(); zoomAt(ev.clientX, ev.clientY, ev.deltaY < 0 ? 1.12 : 1 / 1.12); }, { passive: false });
    wrap.addEventListener('dblclick', onDbl); wrap.addEventListener('contextmenu', function (ev) { ev.preventDefault(); });
    $('jjeRoot').addEventListener('click', onClick); $('jjeRoot').addEventListener('input', onInput); $('jjeRoot').addEventListener('change', onInput); $('jjeRoot').addEventListener('focusin', function (ev) { if (ev.target.getAttribute && ev.target.getAttribute('data-p')) snap(); });
    var lin = $('jjeLenIn'); lin.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); if (!String(lin.value).trim() && poly && poly.pts.length >= 3) { polyClose(); return; } lenGo(); } else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); lenOff(); lin.blur(); if (poly) { poly = null; } redraw(); } else if (/^Arrow(Up|Down|Left|Right)$/.test(e.key)) {   /* 화살표 = 그 쪽으로 확정 */ e.preventDefault(); e.stopPropagation(); lenGo(LDIR[e.key.slice(5)]); } });
    doc.addEventListener('keydown', onKey); doc.addEventListener('keyup', function (ev) { if (ev.code === 'Space') space = false; });
    var rt = 0; root.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { if (active()) fit(); }, 160); });
  }
  function active() { return EL && EL.offsetParent !== null && shapes.length; }
  try { root.JJ_CAD_BG = root.JJ_CAD_BG || localStorage.getItem('jj_cad_bg') || 'dark'; } catch (_b) {}
  // 2026-12-14 배경 반전: 벽선을 따라 그린 도면(캐드식)은 짙은 바탕이 기본(JJ_CAD_BG), 그 밖의 보통 도면은 밝은 바탕이 기본(plainBg) — 전에는 보통 도면에서 「배경 반전」을 눌러도 아무 일도 없었다
  var plainBg = 'light'; try { plainBg = localStorage.getItem('jj_cad_bg_plain') === 'dark' ? 'dark' : 'light'; } catch (_p) {}
  function cadStyleOn() { return !!(baseOk && base && base.그림 && base.그림.벽선 && base.그림.벽선.length && mmpp() > 0); }
  function bgDark() { return cadStyleOn() ? root.JJ_CAD_BG !== 'light' : plainBg === 'dark'; }
  function bgFlip() { if (!root.JJPlanStyle) { toast('도면 그림 도구를 불러오는 중입니다. 잠시 뒤 다시 눌러 주세요.'); return; } if (!rooms().length) { toast('공간이 없어 바탕 도면이 없습니다.'); return; } if (hide['바탕']) { hide['바탕'] = false; laySave(); layDraw(); }
    if (cadStyleOn()) { root.JJ_CAD_BG = root.JJ_CAD_BG === 'light' ? 'dark' : 'light'; try { localStorage.setItem('jj_cad_bg', root.JJ_CAD_BG); } catch (_b) {} } else { plainBg = plainBg === 'dark' ? 'light' : 'dark'; try { localStorage.setItem('jj_cad_bg_plain', plainBg); } catch (_b2) {} }
    BG = null; bgApply(); toast(bgDark() ? '짙은 바탕(캐드 화면)으로 봅니다. 내보내는 파일은 늘 흰 바탕입니다.' : '밝은 바탕으로 봅니다.'); }
  function open(st) {
    if (!st || !st.shapes || !st.W) return false;
    shapes = JSON.parse(JSON.stringify(st.shapes)); W = st.W; H = st.H; base = st.base || {}; baseOk = st.baseOk !== false; planName = st.name || '우리 집'; ceilH = st.ceil > 1800 && st.ceil < 4000 ? st.ceil : 2300; chk = st.chk || {}; mdef = st.meth || {}; allLen = false; pick = st.pick || {}; solo = '';
    // 척도가 없는 도면은 열자마자 전용면적을 물어 벽 길이를 거꾸로 셈한다 (2026-11-11)
    setTimeout(function () { try { if (!mmpp() && rooms().length && $('jjeAsk')) scaleByArea(true); } catch (e) {} }, 800);
    var xs = [], ys = [], ax = [], ay = []; shapes.forEach(function (q) { if (q.t === 'room' && q.pts) q.pts.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); }); if (q.grp >= grpSeq) grpSeq = q.grp + 1; if (q.pts) q.pts.forEach(function (p) { ax.push(p[0]); ay.push(p[1]); }); if ('x1' in q) { ax.push(q.x1, q.x2); ay.push(q.y1, q.y2); } if ('x' in q) { ax.push(q.x); ay.push(q.y); } });
    if (base && base.외곽) base.외곽.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); }); if (!xs.length) { xs = [0, W]; ys = [0, H]; }
    var bx0 = Math.min.apply(null, xs), bx1 = Math.max.apply(null, xs), by0 = Math.min.apply(null, ys), by1 = Math.max.apply(null, ys);
    D0 = Math.max(bx1 - bx0, by1 - by0) || Math.max(W, H); PAD = Math.round(D0 * 0.17);
    // 무대(그리는 판)는 올린 그림 전체가 아니라 집 둘레에 여백을 둔 네모다 — 도면이 화면에 꽉 차고, 둘레에 치수선 자리가 남는다
    SX = Math.min(bx0 - PAD, Math.min.apply(null, ax.concat([bx0])) - PAD * 0.3); SY = Math.min(by0 - PAD, Math.min.apply(null, ay.concat([by0])) - PAD * 0.3); SW = Math.max(bx1 + PAD, Math.max.apply(null, ax.concat([bx1])) + PAD * 0.3) - SX; SH = Math.max(by1 + PAD, Math.max.apply(null, ay.concat([by1])) + PAD * 0.3) - SY; SX = Math.round(SX); SY = Math.round(SY); SW = Math.round(SW); SH = Math.round(SH);
    K = Math.max(1, Math.min(4, 2800 / Math.max(SW, SH)));
    var cv = $('jjeCv'), stg = $('jjeStage'); cv.width = Math.round(SW * K); cv.height = Math.round(SH * K); stg.style.width = SW + 'px'; stg.style.height = SH + 'px';
    tool = 'select'; draft = null; poly = null; sel = -1; hist = []; redoSt = []; bgOn = false; pane = shapes.some(function (q) { return q.t === 'wk' && !q.au; }) ? 'work' : 'pick'; $('jjeNm').textContent = planName; say('');
    full = !OPT.embed && root.innerWidth <= 860; applyFull(); railDraw(); sideDraw(); mapLoad(function () { if (active()) { sideDraw(); propDraw(); costDraw(); } }); priceLoad(function () { costDraw(); }); fit(); redraw(); costDraw(); bgApply();
    if (!shapes.some(function (q) { return q.t === 'door'; })) say('문은 도면에 없습니다. 왼쪽 「문」 도구로 문 자리를 끌어 놓을 수 있습니다.');
    return true;
  }
  // ── 시트 탭(2026-12-14 대표: 「공정에 따른 작업지시서 … 1,2,3,4 쭉쭉 상부탭으로. 엑셀 하부 SHEET1, SHEET2 같이」)
  //   탭 줄은 편집기가 그리고, 어떤 시트가 있는지·저장은 끼워 쓰는 화면이 맡는다: sheets({ list: [{ id, no, name, dirty, fixed }], cur, make, fix(벽이 다른 장 수), note }) · 누르면 OPT.onSheet(id) · 「공정 시트 만들기」는 OPT.onSheetMake()
  //   swap(표시, 이름) = 같은 바탕(방·창·문·척도) 위에서 그 시트의 기호·치수·메모 층만 갈아 끼운다 — 화면 배율·고른 도구·오른쪽 칸은 그대로, 새로 고침 없음
  var SHT = null;
  function sheetsDraw() { var el = $('jjeSheets'); if (!el) return; if (!SHT || !SHT.list || !SHT.list.length) { el.hidden = true; el.innerHTML = ''; return; } var keep = el.firstChild ? el.firstChild.scrollLeft : 0, nd = SHT.list.filter(function (x) { return x.dirty; }).length;
    var items = []; if (LOCK === 'base') items.push({ id: 'lock', label: '레이아웃 고치기 켜기', sub: '벽·방·문·창을 고칠 때만' }); else if (LOCK === 'edit') items.push({ id: 'lock', label: '레이아웃 잠그기', sub: '다 고쳤으면 다시 잠급니다' }); (SHT.menu || []).forEach(function (m) { items.push(m); });
    var warn = items.filter(function (m) { return m.warn; }).length, open = !!SHT._open && items.length;
    el.hidden = false; el.innerHTML = '<div class="jje-shs" role="tablist">' + SHT.list.map(function (x) { return '<button type="button" role="tab" class="jje-sh' + (x.id === SHT.cur ? ' on' : '') + (x.dirty ? ' dirty' : '') + (x.fixed ? ' fixed' : '') + '" data-sheet="' + esc(x.id) + '" aria-selected="' + (x.id === SHT.cur) + '" title="' + esc(x.name + (x.dirty ? ' — 저장 안 된 고침이 있습니다' : x.fixed ? ' — 고쳐서 저장했습니다' : '')) + '">' + (x.no ? '<b>' + x.no + '</b>' : '') + esc(x.name) + '<i></i></button>'; }).join('') + '</div>' +
      '<div class="jje-shx">' + (LOCK === 'edit' ? '<em>레이아웃 고치는 중</em>' : '') + (SHT.note ? '<span>' + esc(SHT.note) + '</span>' : nd ? '<span>저장 안 된 시트 ' + nd + '</span>' : '') + (items.length ? '<button type="button" data-shmopen="1" aria-haspopup="true" aria-expanded="' + open + '"' + (SHT.busy ? ' disabled' : '') + '>' + (SHT.busy ? '처리 중' : '메뉴') + (warn ? '<i></i>' : '') + '</button>' : '') + '</div>' +
      (open ? '<div class="jje-shm" role="menu">' + items.map(function (m) { return '<button type="button" role="menuitem" data-shm="' + esc(m.id) + '"' + (m.warn ? ' class="warn"' : '') + '><b>' + esc(m.label) + '</b>' + (m.sub ? '<small>' + esc(m.sub) + '</small>' : '') + '</button>'; }).join('') + '</div>' : '');
    var box = el.firstChild, on = box.querySelector('.on'); box.scrollLeft = keep; if (on) { var l = on.offsetLeft - box.offsetLeft, r = l + on.offsetWidth; if (l < box.scrollLeft) box.scrollLeft = Math.max(0, l - 24); else if (r > box.scrollLeft + box.clientWidth) box.scrollLeft = r - box.clientWidth + 24; }
    if (active()) setTimeout(function () { var w = $('jjeWrap'); if (w && Math.abs(V.z - (V.fit || V.z)) < 1e-6 && w.clientHeight !== sheetsDraw._h) { sheetsDraw._h = w.clientHeight; fit(); } }, 30); }
  function setSheets(o) { var op = SHT && SHT._open; SHT = o || null; if (SHT && op) SHT._open = true; sheetsDraw(); }
  function structSig(L) { return JSON.stringify((L || []).filter(function (q) { return /^(room|win|door|scale)$/.test(q.t); })); }
  function swap(list, name) {
    if (!EL || !W || !Array.isArray(list)) return false; var ok = true, inb = function (x, y) { if (x < SX - 1 || x > SX + SW + 1 || y < SY - 1 || y > SY + SH + 1) ok = false; };
    list.forEach(function (q) { if (q.pts) q.pts.forEach(function (p) { inb(p[0], p[1]); }); if ('x1' in q) { inb(q.x1, q.y1); inb(q.x2, q.y2); } if ('x' in q) inb(q.x, q.y); });
    if (!ok) return false;   /* 그리는 판 밖으로 나가는 표시가 있으면 끼워 쓰는 화면이 open 으로 다시 연다 */
    var sig0 = structSig(shapes); clearTimeout(saveT); shapes = JSON.parse(JSON.stringify(list)); if (name) { planName = name; $('jjeNm').textContent = planName; }
    shapes.forEach(function (q) { if (q.grp >= grpSeq) grpSeq = q.grp + 1; }); sel = -1; draft = null; poly = null; scaleP1 = null; hist = []; redoSt = []; solo = ''; lenOff();
    if (pane === 'pick' && shapes.some(function (q) { return q.t === 'wk' && !q.au; })) pane = 'work';
    var fw = shapes.filter(function (q) { return q.t === 'wk' && SYMS[q.k]; })[0]; if (fw && tool !== 'wk') { wk.trade = SYMS[fw.k][0]; wk.k = fw.k; if (wk.trade === '철거') wk.st = 'remove'; else if (wk.st === 'remove') wk.st = 'new'; }   /* 그 공정의 공종·기호를 오른쪽 칸에 먼저 띄운다 */
    if (structSig(shapes) !== sig0) { baseOk = false; bgApply(); }
    railDraw(); sideDraw(); propDraw(); redraw(); costDraw(); layDraw(); return true;
  }
  function applyFull() { var r = $('jjeRoot'); if (OPT.embed) { full = false; $('jjeFull').style.display = 'none'; r.classList.remove('full'); setTimeout(fit, 30); return; }   /* 2026-12-14 끼워 쓰는 화면(고객 페이지 「도면 고치기」)은 이미 화면 가득이다 — 좁은 화면에서 저절로 「넓게」가 되면 그 화면의 닫기 단추를 덮었다 */
    r.classList.toggle('full', full); $('jjeFull').textContent = full ? '닫기' : '넓게'; doc.body.style.overflow = full ? 'hidden' : ''; setTimeout(fit, 30); }

  // ── 도구 띠
  function railDraw() {
    var el = $('jjeRail'); if (!el) return;
    el.innerHTML = RAIL.map(function (t) { return typeof t === 'string' ? '<div class="sep">' + t + '</div>' : '<button type="button" class="' + (tool === t[0] ? 'on' : '') + '" data-a="tool" data-v="' + t[0] + '" title="' + t[1] + '"><svg viewBox="0 0 24 24"><path d="' + t[3] + '"/></svg>' + t[1] + '</button>'; }).join('') +
      '<div class="sep">색</div><div class="cols">' + [['#d8322e', '빨강'], ['#1d5fd0', '파랑'], ['#4F6B2C', '초록'], ['#111827', '검정']].map(function (c) { return '<span title="표시 색: ' + c[1] + '" data-a="color" data-v="' + c[0] + '" style="background:' + c[0] + ';box-shadow:0 0 0 2px #FBF8F1,0 0 0 ' + (color === c[0] ? '4px ' + c[0] : '3px transparent') + '"></span>'; }).join('') + '</div>';
    var w = $('jjeWrap'); if (w) w.style.cursor = tool === 'hand' ? 'grab' : tool === 'select' ? 'default' : 'crosshair'; scaleInfo();
  }
  var HINT = { select: '', guide: '기준선: 놓을 자리를 누르세요. 오른쪽에서 방향과 놓는 방법을 고릅니다.', hand: '도면을 끌어 옮깁니다.', scale: '척도: 길이를 아는 두 점을 차례로 누르세요.', room: '공간 그리기: 모서리를 차례로 누르고, 첫 점을 다시 누르면 닫힙니다. 모서리를 누른 뒤 숫자(cm)를 치면 그 길이로 다음 모서리가 찍힙니다.', poly: '다각형: 모서리를 차례로 누르고, 첫 점을 다시 누르면 닫힙니다.', rect: '사각형: 끌어서 그립니다.', win: '창: 벽을 따라 끌어 놓으세요.', door: '문: 문 폭만큼 벽을 따라 끌어 놓으세요.', dim: '길이 재기: 잴 곳의 두 점을 끌어 놓거나, 첫 점을 누른 뒤 길이를 숫자로 치세요.', wall: '벽 사이 재기: 방 안쪽을 누르면 좌우·위아래 벽 사이를 잽니다.', arrow: '화살표: 끌어서 그립니다.', circle: '원: 가운데에서 끌어 그립니다.', pen: '펜: 끌어서 자유롭게 그립니다.', text: '글자: 적을 자리를 누르세요.', erase: '지우개: 지울 것을 누르세요.' };
  function setTool(t) {
    if (locked() && /^(room|win|door|scale)$/.test(t)) { toast(LOCK === 'sheet' ? '벽·방·문·창·척도는 「기본 도면」 탭에서만 고칩니다(공정 시트에서는 잠김).' : '레이아웃이 잠겨 있습니다. 탭 줄 「메뉴」에서 「레이아웃 고치기」를 켜 주세요.'); return; }
    tool = t; draft = null; poly = null; scaleP1 = null; lenOff(); if (t !== 'select') sel = -1; if (t === 'wk' || t === 'guide') pane = 'work';
    railDraw(); sideDraw(); redraw(); if (t === 'wk') wkHint(); else say(HINT[t] || '');
    if ((t === 'dim' || t === 'wall') && !mmpp()) say('척도가 없어 길이가 나오지 않습니다. 오른쪽 「측정」에서 전용면적으로 척도를 잡아 주세요.');
    if ((t === 'wk' || t === 'guide') && root.innerWidth <= 860 && !$('jjeRoot').classList.contains('side-open')) sideOpen(true);
  }
  function wkHint() { var S = SYMS[wk.k]; if (!S) return; say(S[1] + ' — ' + (S[2] === 'p' ? (wk.row > 1 ? '놓을 자리를 누르세요. 끌면 한 줄에 ' + wk.row + '개가 놓입니다.' : '놓을 자리를 누르세요.') : S[2] === 'l' ? (LOOPK.test(wk.k) ? '벽을 따라 끌어 긋거나, 방 안쪽을 눌러 둘레 전체에 넣으세요. 모서리를 누른 뒤 숫자를 치면 그 길이로 긋습니다.' : '끌어서 긋거나, 첫 점을 누른 뒤 길이를 숫자로 치세요.') : (wk.whole ? '공간 안쪽을 누르세요.' : '모서리를 차례로 누르고 첫 점을 다시 누르세요.'))); }
  function sideOpen(on) { var atFit = Math.abs(V.z - (V.fit || V.z)) < 1e-6; $('jjeRoot').classList.toggle('side-open', on); sideDraw(); if (atFit) setTimeout(fit, 180); }   /* 확대해 보던 중이면 화면을 그대로 둔다 */

  // ── 확대·이동
  var zT = 0;
  function applyView() { var st = $('jjeStage'); if (!st) return; if (shapes.length && Math.abs(U() - uNow) > uNow * 0.06) { clearTimeout(zT); zT = setTimeout(function () { if (shapes.length) redraw(); }, 90); } st.style.transform = 'translate(' + V.x.toFixed(1) + 'px,' + V.y.toFixed(1) + 'px) scale(' + V.z.toFixed(4) + ')'; var z = $('jjeZoom'); if (z) z.textContent = Math.round(V.z * 100 / (V.fit || 1)) + '%'; if (TIP) tip(TIP[0], TIP[1], TIP[2]);   /* 말풍선은 화면을 옮겨도 그 기호를 따라간다(다음에 도면을 누르면 닫힘) */ }
  function fit() { var w = $('jjeWrap'); if (!w || !w.clientWidth) return; var ft = w.querySelector('.jje-fl-top'), pt = ft && ft.offsetHeight ? ft.offsetTop + ft.offsetHeight + 6 : 0, fz = w.querySelector('.jje-fl-zoom'), pb = fz && fz.offsetHeight ? fz.offsetHeight + 12 : 0, vw = w.clientWidth, vh = Math.max(80, w.clientHeight - pt - pb), fx = BG ? BG.x : SX, fy = BG ? BG.y : SY, sw = BG ? BG.w : SW, sh = BG ? BG.h : SH; V.z = Math.min(vw / sw, vh / sh) * 0.99; V.fit = V.z; V.x = (vw - sw * V.z) / 2 - (fx - SX) * V.z; V.y = pt + (vh - sh * V.z) / 2 - (fy - SY) * V.z; applyView(); }   /* 2026-12-15 위쪽 떠 있는 단추(겹쳐 보기·따라 찍기) 아래부터 맞춘다 — 도면 모서리가 단추 밑에 깔려 도면을 누르다 단추가 눌리던 것 */   /* 맞춤 = 집과 치수선이 화면에 꽉 차게 */
  function zoomAt(cx, cy, f) { var w = $('jjeWrap'), r = w.getBoundingClientRect(), px = cx - r.left, py = cy - r.top, f0 = V.fit || 1, nz = Math.max(f0 * 0.4, Math.min(f0 * 12, V.z * f)); V.x = px - (px - V.x) * nz / V.z; V.y = py - (py - V.y) * nz / V.z; V.z = nz; applyView(); }
  function zoomBy(f) { var r = $('jjeWrap').getBoundingClientRect(); zoomAt(r.left + r.width / 2, r.top + r.height / 2, f); }

  // ── 되돌리기 (50단계)
  function snap() { hist.push(JSON.stringify(shapes)); if (hist.length > 50) hist.shift(); redoSt = []; }
  function touch(roomChanged) { if (roomChanged) baseOk = false; redraw(); qtyDraw(); if (pane === 'take') takeDraw(); costDraw(); bgSoon(); layDraw(); saveSoon(); }
  function undo() { if (poly) { poly.pts.pop(); if (!poly.pts.length) poly = null; redraw(); return; } if (!hist.length) { toast('되돌릴 것이 없습니다.'); return; } redoSt.push(JSON.stringify(shapes)); shapes = JSON.parse(hist.pop()); sel = -1; touch(); propDraw(); }
  function redo() { if (!redoSt.length) return; hist.push(JSON.stringify(shapes)); shapes = JSON.parse(redoSt.pop()); sel = -1; touch(); propDraw(); }

  // ── 겹쳐 보기(공종별 켜고 끄기)
  // ── 2026-11-14 따라 찍기 그림(대표: 고객이 보낸 조명·콘센트 계획을 그대로 옮기는 기능) — 고객 그림을 반투명으로 도면 위에 겹친다.
  //   그림은 이 화면 메모리에만 있고 저장·작업지시서·내보내기에 들어가지 않는다(원본 그림을 남기지 않는 원칙 그대로).
  var TR = { img: null, x: 0, y: 0, w: 0, h: 0, a: 0.45 };
  function trFit() { if (!TR.img) return; var R = rooms(), xs = [], ys = []; R.forEach(function (r) { r.pts.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); }); }); if (!xs.length) { xs = [0, W]; ys = [0, H]; } var x0 = Math.min.apply(0, xs), x1 = Math.max.apply(0, xs), y0 = Math.min.apply(0, ys), y1 = Math.max.apply(0, ys), k = Math.min((x1 - x0) / TR.img.width, (y1 - y0) / TR.img.height); TR.w = TR.img.width * k; TR.h = TR.img.height * k; TR.x = (x0 + x1 - TR.w) / 2; TR.y = (y0 + y1 - TR.h) / 2; }
  function trDraw() { var el = $('jjeTrace'); if (!el) return; el.innerHTML = '<div style="display:flex;align-items:center"><b style="flex:1">따라 찍기 그림</b><button type="button" class="jje-chip" data-a="trace">닫기</button></div>' +
      '<p class="jje-p" style="margin:6px 0">고객이 보낸 조명·콘센트 계획 그림을 겹쳐 놓고, 「직접 놓기」로 그 자리에 기호를 찍습니다. 그림은 저장되지 않습니다.</p>' +
      '<div class="row"><label class="jje-chip" style="cursor:pointer">그림 고르기<input type="file" accept="image/*" id="jjeTrFile" style="display:none"></label>' + (TR.img ? '<button type="button" class="jje-chip" data-a="trFit">도면에 맞추기</button><button type="button" class="jje-chip" data-a="trOff">지우기</button>' : '') + '</div>' +
      (TR.img ? '<div class="row">진하기 <input type="range" min="10" max="90" value="' + Math.round(TR.a * 100) + '" id="jjeTrA" style="flex:1"></div><div class="row">크기 <button type="button" class="jje-chip" data-a="trS" data-v="0.98">−</button><button type="button" class="jje-chip" data-a="trS" data-v="1.02">＋</button> 옮기기 <button type="button" class="jje-chip" data-a="trM" data-v="-1,0">←</button><button type="button" class="jje-chip" data-a="trM" data-v="0,-1">↑</button><button type="button" class="jje-chip" data-a="trM" data-v="0,1">↓</button><button type="button" class="jje-chip" data-a="trM" data-v="1,0">→</button></div><div class="row">가로·세로 따로 <button type="button" class="jje-chip" data-a="trSx" data-v="0.98">좁게</button><button type="button" class="jje-chip" data-a="trSx" data-v="1.02">넓게</button><button type="button" class="jje-chip" data-a="trSy" data-v="0.98">낮게</button><button type="button" class="jje-chip" data-a="trSy" data-v="1.02">높게</button></div>' : '');
    var f = $('jjeTrFile'); if (f) f.onchange = function () { var file = f.files && f.files[0]; if (!file) return; var rd = new FileReader(); rd.onload = function () { var im = new Image(); im.onload = function () { TR.img = im; trFit(); trDraw(); redraw(); say('그림을 겹쳤습니다. 벽선이 맞게 크기·위치를 맞춘 뒤 기호를 찍으세요.'); }; im.src = rd.result; }; rd.readAsDataURL(file); };
    var a = $('jjeTrA'); if (a) a.oninput = function () { TR.a = Number(a.value) / 100; redraw(); }; }
  function layOpen(force) { var el = $('jjeLayers'); el.style.display = (force || el.style.display !== 'block') ? 'block' : 'none'; layDraw(); }
  function layDraw() {
    var el = $('jjeLayers'); if (!el || el.style.display !== 'block') return;
    var n = function (f) { return shapes.filter(f).length; }, row = function (key, name, col, cnt, on) { return '<div class="jje-lay ' + (on ? 'on' : 'off') + '" data-a="lay" data-v="' + key + '"><i style="background:' + col + '"></i><span class="n">' + name + '</span>' + (cnt === '' ? '' : '<span class="ct">' + cnt + '</span>') + '<span class="jje-sw"></span></div>'; };
    el.innerHTML = '<div style="display:flex;align-items:center;gap:6px;padding:2px 6px 4px 9px"><b style="flex:1">겹쳐 보기</b><button type="button" class="jje-chip" data-a="layAll">모두 켜기</button><button type="button" class="jje-chip" data-a="layers">닫기</button></div>' +
      '<div class="jje-layh">도면</div>' + row('바탕', '집지니 도면 바탕', '#26302c', '', !hide['바탕']) + row('공간', '공간 이름·면적', '#4F6B2C', n(function (q) { return q.t === 'room'; }), !hide['공간']) + row('창·문', '창·문', '#1d5fd0', n(function (q) { return q.t === 'win' || q.t === 'door'; }), !hide['창·문']) + row('치수', '치수·척도', '#111827', n(function (q) { return q.t === 'dim' || q.t === 'scale'; }), !hide['치수']) +
      '<div class="jje-layh">작업지시</div>' + TRADES.map(function (t) { return row(t[0], t[0], t[1], n(function (q) { return q.t === 'wk' && (SYMS[q.k] || [''])[0] === t[0]; }), !hide[t[0]]); }).join('') + row('번호', '기호 번호', '#64748b', '', nums) +
      '<div class="jje-layh">그 밖</div>' + row('기준선', '기준선', '#d11a2a', n(function (q) { return q.t === 'guide'; }), !hide['기준선']) + row('표시', '표시·글자', '#d8322e', n(function (q) { return /^(circle|arrow|pen|text|rect|poly)$/.test(q.t); }), !hide['표시']) + row('무늬', '집지니 비침 무늬', '#4F6B2C', '', hide['무늬'] === false);
  }
  function layToggle(key) { if (key === '번호') nums = !nums; else if (key === '무늬') hide[key] = hide[key] === false; else hide[key] = !hide[key]; sel = -1; laySave(); layDraw(); redraw(); propDraw(); sideDraw(); if (/^(바탕|공간|창·문|무늬|치수)$/.test(key)) bgApply(); }

  // ── 바탕: 지금의 공간·창으로 다시 그린 집지니 도면 (외곽선·원본 치수 줄은 공간을 손대기 전까지 분석 결과 그대로)
  function bgSoon() { clearTimeout(bgT); bgT = setTimeout(bgApply, 180); }
  function bgData() {
    var mm = mmpp(), rs = shapes.filter(function (q) { return q.t === 'room' && q.pts && q.pts.length >= 3; }).map(function (q) { var nm = String(q.name || '공간'), o = { name: nm, kind: kindOf(nm), pts: q.pts }, xs = q.pts.map(function (p) { return p[0]; }), ys = q.pts.map(function (p) { return p[1]; }), bw = Math.max.apply(null, xs) - Math.min.apply(null, xs), bh = Math.max.apply(null, ys) - Math.min.apply(null, ys), m = polyMeasure(q, mm);
      if (q.a0 && q.a0.area) { o.area = q.a0.area; o.w = q.a0.w; o.d = q.a0.d; } else if (m) { o.area = R2(m.area); o.w = Math.round(Math.sqrt(o.area * Math.max(bw, 1) / Math.max(bh, 1)) * 10) / 10; o.d = o.w ? Math.round(o.area / o.w * 10) / 10 : 0; } return o; });
    var cnt = function (k) { return rs.filter(function (r) { return r.kind === k; }).length; }, sum = { 방: cnt('방'), 욕실: cnt('욕실'), 발코니: cnt('발코니') }; if (mm) sum.전용합 = Math.round(rs.filter(function (r) { return !/^(발코니|실외기실|대피공간|세대 밖)$/.test(r.kind); }).reduce(function (s, r) { return s + (r.area || 0); }, 0) * 10) / 10;
    var sc = shapes.filter(function (q) { return q.t === 'scale'; })[0], out = { rooms: rs, mmpp: mm, sum: sum, 척도: { 방식: sc ? (sc.by || '치수') : '없음' } };
    out.창 = hide['창·문'] ? [] : shapes.filter(function (q) { return q.t === 'win'; }).map(function (q) { return { x1: q.x1, y1: q.y1, x2: q.x2, y2: q.y2, 종류: String(q.name || '창').split(' ')[0], w_m: mm ? Math.round(Math.hypot(q.x2 - q.x1, q.y2 - q.y1) * mm / 10) / 100 : 0 }; });
    if (baseOk && base) { if (base.그림) out.그림 = base.그림; if (base.기구) out.기구 = base.기구; if (base.외곽) out.외곽 = base.외곽; if (base.치수줄) out.치수줄 = base.치수줄; }
    return out;
  }
  // 바탕 그림 만들기. 양식 도구의 「편집 바탕용」(bare)은 치수선을 그리지 않으므로, 치수선까지 든 온전한 도면을 받아 머리·발·틀을 잘라 내고 집 둘레만 쓴다.
  //   온전한 도면의 자리 옮김(여백·머리 높이)은 양식 도구와 같은 식으로 셈하고, 그림 크기가 셈과 다르면(양식이 바뀌었으면) 치수 없는 편집 바탕으로 물러난다.
  //   돌려주는 값: { svg, x, y, w, h } — 그림이 놓일 자리(원본 좌표)
  function bgSvg(opt) { if (!root.JJPlanStyle) return null; var d = bgData(), o = { noLabels: !!hide['공간'] || (LOCK === 'sheet' && !LODOFF), noDims: !!hide['치수'], plain: hide['무늬'] !== false, noMark: hide['무늬'] !== false, plainBg: plainBg }; if (opt) Object.keys(opt).forEach(function (k) { o[k] = opt[k]; });
    var xs = [], ys = [], s = ''; d.rooms.forEach(function (r) { r.pts.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); }); }); if (d.외곽 && d.외곽.length >= 4) d.외곽.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); }); if (d.그림 && d.그림.틀) { xs.push(d.그림.틀[0], d.그림.틀[2]); ys.push(d.그림.틀[1], d.그림.틀[3]); }
    var bx0 = Math.min.apply(null, xs), bx1 = Math.max.apply(null, xs), by0 = Math.min.apply(null, ys), by1 = Math.max.apply(null, ys), bw = bx1 - bx0, bh = by1 - by0, D = Math.max(bw, bh), pad = D * 0.11, head = D * 0.15, foot = D * 0.2;
    try { s = root.JJPlanStyle.svg(d, o); } catch (e) { s = ''; }
    var vb = /viewBox="0 0 (\d+) (\d+)"/.exec(s || '');
    if (vb && Math.abs(Number(vb[1]) - (bw + pad * 2)) <= 1.5 && Math.abs(Number(vb[2]) - (bh + pad * 2 + head + foot)) <= 1.5) {
      var s2 = s.replace(/<rect x="[\d.]+" y="[\d.]+" width="[\d.]+" height="[\d.]+" fill="none" stroke="#26302c"[^>]*\/>/, ''), noFrame = s2 !== s; s = s2;   // 도면 틀(바깥 테두리)은 뺀다. 못 빼면 틀 안쪽까지만 쓴다
      var mx = D * (noFrame ? 0.104 : 0.076), mt = D * 0.102, mb = D * 0.104, cw = bw + mx * 2, ch = bh + mt + mb;
      return { svg: s.replace(/viewBox="[^"]*"/, 'viewBox="' + (pad - mx).toFixed(1) + ' ' + (pad + head - mt).toFixed(1) + ' ' + cw.toFixed(1) + ' ' + ch.toFixed(1) + '" width="' + Math.round(cw * 2) + '" height="' + Math.round(ch * 2) + '"'), x: bx0 - mx, y: by0 - mt, w: cw, h: ch }; }
    try { o.bare = { W: W, H: H }; s = root.JJPlanStyle.svg(d, o); } catch (e) { s = ''; } if (!s) return null;
    return { svg: s.replace(/viewBox="[^"]*"/, 'viewBox="0 0 ' + W + ' ' + H + '" width="' + W * 2 + '" height="' + H * 2 + '"'), x: 0, y: 0, w: W, h: H }; }
  function bgApply() {
    var bg = $('jjeBg'); if (!bg) return; var can = rooms().length >= 1, off = function () { bgOn = false; BG = null; bg.style.display = 'none'; LABELS = []; redraw(); };
    if (!can || hide['바탕']) { off(); return; } var B = bgSvg(); if (!B) { off(); return; }
    // 바탕에 적힌 글자(방 이름·넓이·창 이름) 자리를 읽어 둔다 — 번호·꼬리표가 그 글자를 가리지 않게 피하는 데 쓴다
    var L = []; try { var dd = new DOMParser().parseFromString(B.svg, 'image/svg+xml'), vbx = dd.documentElement.getAttribute('viewBox').split(/\s+/).map(Number), ox = B.x - vbx[0], oy = B.y - vbx[1]; Array.prototype.forEach.call(dd.querySelectorAll('text'), function (t) { if (t.getAttribute('transform') || t.closest('pattern')) return; var x = Number(t.getAttribute('x')), y = Number(t.getAttribute('y')), fs = Number(t.getAttribute('font-size')) || 0; if (!isFinite(x) || !isFinite(y) || !fs) return; var wd = 0; String(t.textContent).split('').forEach(function (ch) { wd += (ch.charCodeAt(0) > 0x2e80 ? 1 : 0.58) * fs; }); var an = t.getAttribute('text-anchor'), x0 = (an === 'middle' ? x - wd / 2 : an === 'end' ? x - wd : x) + ox; L.push([x0 - fs * 0.15, y + oy - fs * 0.95, x0 + wd + fs * 0.15, y + oy + fs * 0.3]); }); } catch (e) { L = []; }
    bg.onload = function () { var first = !BG; bgOn = true; BG = B; var stg = $('jjeStage'), dk = bgDark(); if (stg) stg.style.background = dk ? '#212830' : ''; var rt = $('jjeRoot'); if (rt) rt.classList.toggle('bg-dark', dk); if (first) fit(); LABELS = L; bg.style.left = (B.x - SX) + 'px'; bg.style.top = (B.y - SY) + 'px'; bg.style.width = B.w + 'px'; bg.style.height = B.h + 'px'; bg.style.display = 'block'; redraw(); }; bg.onerror = off; bg.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(B.svg);
  }

  // ── 누르기·끌기
  function XY(ev) { var cv = $('jjeCv'), r = cv.getBoundingClientRect(); return [Math.round((ev.clientX - r.left) * SW / r.width + SX), Math.round((ev.clientY - r.top) * SH / r.height + SY)]; }
  function dist(q, x, y) {
    if (q.t === 'guide') { var ge = gExt(q); return q.o === 'v' ? segD(x, y, [q.x, ge[0]], [q.x, ge[1]]) : segD(x, y, [ge[0], q.y], [ge[1], q.y]); }
    if (q.t === 'room' || q.t === 'poly') return polyD(x, y, q.pts, true); if (q.t === 'rect') return polyD(x, y, [[q.x1, q.y1], [q.x2, q.y1], [q.x2, q.y2], [q.x1, q.y2]], true); if (q.t === 'wk') return q.f === 'p' ? Math.hypot(q.x - x, q.y - y) : polyD(x, y, q.pts, q.f === 'a');
    if ('x1' in q) return segD(x, y, [q.x1, q.y1], [q.x2, q.y2]); if (q.t === 'pen') return polyD(x, y, q.pts, false); if (q.t === 'circle') return Math.abs(Math.hypot(q.x - x, q.y - y) - q.r); return Math.hypot(q.x - x, q.y - y);
  }
  function visible(q) { if (q.t === 'room') return !hide['공간']; if (q.t === 'dim' || q.t === 'scale') return !hide['치수']; if (q.t === 'win' || q.t === 'door') return !hide['창·문']; if (q.t === 'wk') return !hide[(SYMS[q.k] || [''])[0]] && (!solo || sheetMode || (SYMS[q.k] || [''])[0] === solo); if (q.t === 'guide') return !hide['기준선']; return !hide['표시']; }
  function hit(x, y, er) {   // 가까운 선·점이 먼저, 없으면 눌린 구역(작업 구역 → 공간). er = 지우개: 닿는 범위를 좁히고(손가락 14 → 9픽셀), 방 안쪽을 눌러서는 방을 잡지 않는다. 잠겨 있으면 벽·방·문·창·척도는 아예 안 잡힌다
    var u = U0(), lk = locked(), bi = -1, bd = er ? Math.max(u * 0.55, 9 / V.z) : Math.max(u * 1.0, 14 / V.z), i, q; shapes.forEach(function (q, i) { if (!visible(q) || (lk && isStruct(q))) return; var d = dist(q, x, y); if (q.t === 'wk' && q.f === 'p') d -= u * 0.5; if (q.t === 'room' || (q.t === 'wk' && (q.f === 'a' || q.loop))) d += u * 0.5; if (q.t === 'guide') d += u * 0.3; if (d < bd) { bd = d; bi = i; } }); if (bi >= 0) return bi;
    for (i = shapes.length - 1; i >= 0; i--) { q = shapes[i]; if (q.t === 'wk' && q.f === 'a' && visible(q) && inPoly([x, y], q.pts)) return i; }
    if (lk || er) return -1;
    for (i = shapes.length - 1; i >= 0; i--) { q = shapes[i]; if (q.t === 'room' && q.name && visible(q) && inPoly([x, y], q.pts)) return i; } return -1;
  }
  function shift(q, dx, dy) { if (!q) return; if (q.t === 'guide') { if (q.o === 'v') q.x += dx; else q.y += dy; return; } if (q.pts) q.pts = q.pts.map(function (p) { return [p[0] + dx, p[1] + dy]; }); if ('x1' in q) { q.x1 += dx; q.y1 += dy; q.x2 += dx; q.y2 += dy; } if ('x' in q) { q.x += dx; q.y += dy; } if (q.t === 'room') delete q.a0; }
  function onDown(ev) {
    if (ev.target.closest && ev.target.closest('#jjeAsk,.jje-float,#jjeLayers')) return; if (!shapes.length) return;
    pts[ev.pointerId] = [ev.clientX, ev.clientY]; var ids = Object.keys(pts);
    if (ids.length === 2) { var a = pts[ids[0]], b = pts[ids[1]]; draft = null; ptr = null; pinch = { d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, z: V.z, mx: (a[0] + b[0]) / 2, my: (a[1] + b[1]) / 2 }; return; }
    ev.preventDefault(); try { $('jjeWrap').setPointerCapture(ev.pointerId); } catch (e) {}
    var p = XY(ev), x = p[0], y = p[1], u = U(), grab = Math.max(u * 0.7, 14 / V.z), pan = tool === 'hand' || ev.button === 1 || ev.button === 2 || space;
    ptr = { id: ev.pointerId, x0: x, y0: y, cx: ev.clientX, cy: ev.clientY, moved: false, pan: pan, vx: V.x, vy: V.y, last: [x, y] }; if (pan) return;
    tipHide(); if (tool === 'select' && lite() && CLB.length) { for (var ci = 0; ci < CLB.length; ci++) { var cb = CLB[ci].b; if (x >= cb[0] && x <= cb[2] && y >= cb[1] && y <= cb[3]) { var CC = CLB[ci].C, NN = numbering(), ns = CC.ids.map(function (i) { return NN.nos[i]; }).filter(Boolean).sort(function (a, b) { return a - b; }), SS = SYMS[CC.k] || ['', '표시']; tip(SS[1] + (CC.qs.length > 1 ? ' ×' + CC.qs.length : '') + (CC.nt ? ' · ' + CC.nt : '') + (CC.room && CC.room.name ? ' — ' + CC.room.name : '') + (ns.length ? ' (' + (ns.length > 1 ? ns[0] + '~' + ns[ns.length - 1] : ns[0]) + '번)' : ''), (cb[0] + cb[2]) / 2, cb[1]); ptr.pan = true; ptr.blank = true; return; } } }
    if (tool === 'select') { var s = shapes[sel];
      if (s && s.pts && (s.t === 'room' || s.t === 'wk' || s.t === 'poly')) { var vi = -1; s.pts.forEach(function (q, i) { if (vi < 0 && Math.hypot(q[0] - x, q[1] - y) < grab) vi = i; }); if (vi >= 0) { ptr.vi = vi; return; } }
      if (s && 'x1' in s) { if (Math.hypot(s.x1 - x, s.y1 - y) < grab) { ptr.ep = 1; return; } if (Math.hypot(s.x2 - x, s.y2 - y) < grab) { ptr.ep = 2; return; } }
      var h = hit(x, y), ch = h !== sel, hq = shapes[h], big = hq && (hq.t === 'room' || (hq.t === 'wk' && (hq.f === 'a' || hq.loop))); sel = h; ptr.drag = h >= 0 && !(big && ch); if (h < 0 || (big && ch)) { ptr.pan = true; ptr.blank = true; }   /* 빈 곳을 끌면 화면이 움직인다. 공간·구역은 먼저 눌러 고른 뒤에만 끌려 옮겨진다(실수로 방이 밀리지 않게) */ if (ch) { propDraw(); ptr.newSel = h >= 0; if (hq && hq.t === 'wk' && SYMS[hq.k]) { var nn = numbering(), inf = wkInfo(h, nn); say(inf + ' · 끌어 옮기거나 오른쪽 칸에서 고칩니다'); tip(inf, x, y - U() * 0.8); } } redraw(); return; }
    var S = tool === 'wk' ? SYMS[wk.k] : null, sp = snapPt(x, y);
    if (tool === 'win' || tool === 'door') draft = { t: tool, c: tool === 'win' ? '#1d5fd0' : '#b06a00', x1: sp[0], y1: sp[1], x2: sp[0], y2: sp[1] };
    else if (tool === 'pen') draft = { t: 'pen', c: color, pts: [[x, y]] }; else if (tool === 'circle') draft = { t: 'circle', c: color, x: x, y: y, r: 0 }; else if (tool === 'arrow' || tool === 'rect') draft = { t: tool, c: color, x1: x, y1: y, x2: x, y2: y };
    else if (tool === 'dim' && lenA && lenA.kind === 'dim') { var e0 = straight(lenA.x, lenA.y, sp[0], sp[1]); draft = { t: 'dim', c: '#111827', x1: lenA.x, y1: lenA.y, x2: e0[0], y2: e0[1], fromA: true }; }   /* 첫 점을 찍어 둔 뒤 둘째 점을 누르면 거기까지 */
    else if (tool === 'dim') draft = { t: 'dim', c: '#111827', x1: sp[0], y1: sp[1], x2: sp[0], y2: sp[1] };
    else if (S && S[2] === 'l' && lenA && lenA.kind === 'wk' && lenA.k === wk.k) { sp = gsnap(sp[0], sp[1]); draft = { t: 'wk', k: wk.k, st: wk.st, f: 'l', pts: [[lenA.x, lenA.y], straight(lenA.x, lenA.y, sp[0], sp[1])], fromA: true }; }
    else if (S && S[2] === 'l') { var sp0 = sp; sp = gsnap(sp[0], sp[1]); draft = { t: 'wk', k: wk.k, st: wk.st, f: 'l', pts: [[sp[0], sp[1]], [sp[0], sp[1]]], atCorner: rooms().some(function (r) { return r.pts.some(function (q) { return q[0] === sp0[0] && q[1] === sp0[1]; }); }) }; }
    else if (S && S[2] === 'p') { sp = gsnap(x, y); draft = { t: '_row', k: wk.k, st: wk.st, a: [sp[0], sp[1]], b: [sp[0], sp[1]] }; } else draft = null;
    if (draft) redraw();
  }
  function rowPts(d) { var n = Math.max(1, Math.min(40, Math.round(Number(wk.row) || 1))); if (n < 2 || Math.hypot(d.b[0] - d.a[0], d.b[1] - d.a[1]) < U() * 1.2) return [d.a]; var out = []; for (var i = 0; i < n; i++) out.push([Math.round(d.a[0] + (d.b[0] - d.a[0]) * i / (n - 1)), Math.round(d.a[1] + (d.b[1] - d.a[1]) * i / (n - 1))]); return out; }
  function onMove(ev) {
    if (pts[ev.pointerId]) pts[ev.pointerId] = [ev.clientX, ev.clientY];
    if (pinch) { var ids = Object.keys(pts); if (ids.length < 2) return; var a = pts[ids[0]], b = pts[ids[1]], d = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1, mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2; V.x += mx - pinch.mx; V.y += my - pinch.my; pinch.mx = mx; pinch.my = my; zoomAt(mx, my, (pinch.z * d / pinch.d) / V.z); return; }
    if (!ptr) { if (lenAnchor()) lenHover(ev); return; }   /* 손가락·마우스를 떼고 움직일 때: 숫자로 그을 방향만 잡는다 */
    if (ev.pointerId !== ptr.id) return; ev.preventDefault();
    if (ptr.pan) { if (Math.abs(ev.clientX - ptr.cx) + Math.abs(ev.clientY - ptr.cy) > 5) ptr.moved = true; V.x = ptr.vx + ev.clientX - ptr.cx; V.y = ptr.vy + ev.clientY - ptr.cy; applyView(); return; }
    var p = XY(ev), x = p[0], y = p[1]; if (Math.hypot(ev.clientX - ptr.cx, ev.clientY - ptr.cy) > 6) ptr.moved = true;
    if (tool === 'select') { var s = shapes[sel]; if (!s || !ptr.moved) return; if (!ptr.snap) { snap(); ptr.snap = true; }
      if (ptr.vi != null) { var q = s.t === 'wk' && s.f === 'l' ? snapPt(x, y) : [x, y]; s.pts[ptr.vi] = q; if (s.t === 'room') delete s.a0; if (s.loop) delete s.loop; } else if (ptr.ep) { var e = (s.t === 'dim' || s.t === 'win' || s.t === 'door') ? snapPt(x, y) : [x, y]; if (ptr.ep === 1) { s.x1 = e[0]; s.y1 = e[1]; } else { s.x2 = e[0]; s.y2 = e[1]; } } else if (ptr.drag) shift(s, x - ptr.last[0], y - ptr.last[1]);
      ptr.last = [x, y]; redraw(); return; }
    if (!draft) return; var sp;
    if (draft.t === 'win' || draft.t === 'door') { sp = snapPt(x, y); sp = straight(draft.x1, draft.y1, sp[0], sp[1]); draft.x2 = sp[0]; draft.y2 = sp[1]; } else if (draft.t === 'arrow' || draft.t === 'rect') { draft.x2 = x; draft.y2 = y; } else if (draft.t === 'pen') draft.pts.push([x, y]); else if (draft.t === 'circle') draft.r = Math.round(Math.hypot(x - draft.x, y - draft.y));
    else if (draft.t === 'dim') { sp = snapPt(x, y); sp = straight(draft.x1, draft.y1, sp[0], sp[1]); draft.x2 = sp[0]; draft.y2 = sp[1]; }
    else if (draft.t === 'wk') { sp = snapPt(x, y); sp = gsnap(sp[0], sp[1]); draft.pts[1] = straight(draft.pts[0][0], draft.pts[0][1], sp[0], sp[1]); } else if (draft.t === '_row') { sp = gsnap(x, y); draft.b = straight(draft.a[0], draft.a[1], sp[0], sp[1]); }
    redraw();
  }
  function polyClose() { if (!poly || poly.pts.length < 3) return; var sh = poly; poly = null; snap(); if (sh.t === 'room') sh.name = '방' + (shapes.filter(function (q) { return q.t === 'room'; }).length + 1); shapes.push(rqStamp(sh)); sel = shapes.length - 1; if (sh.t !== 'wk') { tool = 'select'; railDraw(); say(''); } touch(sh.t === 'room'); if (sh.t === 'room') { pane = 'work'; sideDraw(); propDraw(true); } else propDraw(); }
  function wallSpan(x, y) {   // 누른 점이 든 방의 좌우·위아래 벽 사이
    var r = roomAt(x, y); if (!r) return []; var n = r.pts.length, L = -1e9, Rr = 1e9, T = -1e9, B = 1e9;
    for (var i = 0; i < n; i++) { var a = r.pts[i], b = r.pts[(i + 1) % n];
      if ((a[1] > y) !== (b[1] > y)) { var xx = a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]); if (xx < x && xx > L) L = xx; if (xx > x && xx < Rr) Rr = xx; }
      if ((a[0] > x) !== (b[0] > x)) { var yy = a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]); if (yy < y && yy > T) T = yy; if (yy > y && yy < B) B = yy; } }
    var out = []; if (L > -1e8 && Rr < 1e8) out.push({ t: 'dim', c: '#111827', x1: Math.round(L), y1: y, x2: Math.round(Rr), y2: y, auto: true }); if (T > -1e8 && B < 1e8) out.push({ t: 'dim', c: '#111827', x1: x, y1: Math.round(T), x2: x, y2: Math.round(B), auto: true }); return out;
  }
  function onUp(ev) {
    delete pts[ev.pointerId]; if (pinch) { if (Object.keys(pts).length < 2) pinch = null; return; }
    if (!ptr || ev.pointerId !== ptr.id) return; var P = ptr; ptr = null; if (P.pan && !(P.newSel && !P.moved)) return;
    var u = U(), sh = null, many = null, roomCh = false;
    if (tool === 'select' && P.newSel && !P.moved && root.innerWidth <= 860) { pane = 'work'; sideOpen(true); return; }   // 좁은 화면: 눌러 고르면(끌지 않았을 때만) 아래 칸을 펴서 고칠 것을 보여 준다
    if (tool === 'select') { if (P.snap) { var sr = shapes[sel]; if (sr && sr.t === 'room') { roomCh = true; if (P.vi == null) magnet(sr); } if (sr && sr.t === 'wk' && sr.f === 'p') { var gq = gsnap(sr.x, sr.y); sr.x = gq[0]; sr.y = gq[1]; } touch(roomCh); propDraw(); } return; }
    if (draft && (draft.t === 'win' || draft.t === 'door')) { sh = draft; if (!P.moved || Math.hypot(sh.x2 - sh.x1, sh.y2 - sh.y1) < u * 0.5) { sh = null; say((tool === 'win' ? '창' : '문') + '은 벽을 따라 끌어서 놓습니다.'); } else { sh.h = sh.t === 'win' ? 1200 : 2100; sh.name = sh.t === 'win' ? '창' : '문'; } }
    else if (draft && draft.t === '_row') { var rp = rowPts(draft), g = rp.length > 1 ? grpSeq++ : 0; many = rp.map(function (p) { var o = { t: 'wk', k: draft.k, st: draft.st, f: 'p', x: p[0], y: p[1] }; if (g) o.grp = g; if (draft.k === 'wc' || draft.k === 'bs') o.rot = autoRot(p[0], p[1]); if (draft.k === 'core') { o.dia = wk.dia; o.at = wk.at; } return o; }); }
    else if (draft && draft.t === 'wk') { sh = (P.moved || draft.fromA) && Math.hypot(draft.pts[1][0] - draft.pts[0][0], draft.pts[1][1] - draft.pts[0][1]) > u * 0.6 ? draft : null; if (draft.fromA) lenOff();
      if (sh) { delete sh.fromA; delete sh.atCorner; }
      else if (draft.fromA) { var p0 = draft.pts[0]; lenA = { x: p0[0], y: p0[1], kind: 'wk', k: draft.k, st: draft.st }; }
      else if (!P.moved && (!LOOPK.test(draft.k) || draft.atCorner || !roomAt(P.x0, P.y0))) { lenA = { x: draft.pts[0][0], y: draft.pts[0][1], kind: 'wk', k: draft.k, st: draft.st }; say(SYMS[draft.k][1] + ': 첫 점을 찍었습니다. 길이를 숫자로 치고 엔터(또는 화살표), 아니면 끝점을 누르세요.'); }   /* 2026-12-13 숫자로 길이 정해 긋기 */
      else { var rm = LOOPK.test(draft.k) ? roomAt(P.x0, P.y0) : null; if (rm) { sh = { t: 'wk', k: draft.k, st: draft.st, f: 'l', pts: rm.pts.concat([rm.pts[0]]).map(function (p) { return [p[0], p[1]]; }), loop: true }; say(rm.name + ' 둘레 전체에 넣었습니다. (문 폭은 빼지 않은 길이)'); } else say('선 기호는 끌어서 긋습니다.' + (LOOPK.test(draft.k) ? ' 방 안쪽을 한 번 누르면 둘레 전체에 들어갑니다.' : '')); } }
    else if (draft && draft.t === 'dim' && (draft.fromA || !P.moved)) { if (draft.fromA) { lenOff(); if (Math.hypot(draft.x2 - draft.x1, draft.y2 - draft.y1) >= u * 0.3) { sh = draft; delete sh.fromA; } else lenA = { x: draft.x1, y: draft.y1, kind: 'dim' }; } else { lenA = { x: draft.x1, y: draft.y1, kind: 'dim' }; say(mmpp() ? '길이 재기: 첫 점을 찍었습니다. 길이를 숫자로 치고 엔터(또는 화살표), 아니면 끝점을 누르세요.' : '척도가 없어 숫자로는 못 그립니다. 오른쪽 「측정」에서 척도를 잡아 주세요.'); } }
    else if (draft) { sh = draft; if (sh.t === 'circle' && sh.r < 6) sh.r = u * 2; if ((sh.t === 'arrow' || sh.t === 'dim' || sh.t === 'rect') && (!P.moved || Math.hypot(sh.x2 - sh.x1, sh.y2 - sh.y1) < u * 0.3)) sh = null; if (sh && sh.t === 'pen' && sh.pts.length < 2) sh = null; }
    else if (tool === 'scale') { if (!scaleP1) { scaleP1 = snapPt(P.x0, P.y0); say('척도: 둘째 점을 누르세요.'); } else { var p1 = scaleP1, p2 = snapPt(P.x0, P.y0); scaleP1 = null; ask('두 점 사이 실제 길이(mm) — 예: 도면에 적힌 3600', '3600', function (v) { var mm = Number(String(v).replace(/[^0-9.]/g, '')); if (!(mm > 0)) return; snap(); shapes = shapes.filter(function (q) { return q.t !== 'scale'; }); shapes.forEach(function (q) { delete q.a0; }); shapes.push({ t: 'scale', c: '#1d5fd0', x1: p1[0], y1: p1[1], x2: p2[0], y2: p2[1], mm: mm }); baseOk = false; touch(); setTool('select'); }); } }
    else if (tool === 'room' || tool === 'poly' || (tool === 'wk' && SYMS[wk.k] && SYMS[wk.k][2] === 'a')) { var isWk = tool === 'wk', q0 = tool === 'poly' ? [P.x0, P.y0] : snapPt(P.x0, P.y0);
      if (isWk && wk.whole && !poly) { var r = roomAt(P.x0, P.y0); if (!r) say('공간 안쪽을 눌러 주세요. 공간의 일부만이면 오른쪽에서 「직접 그리기」를 고르세요.'); else if (shapes.some(function (q) { return q.t === 'wk' && q.k === wk.k && q.f === 'a' && q.pts.length === r.pts.length && Math.abs(pxArea(q.pts) - pxArea(r.pts)) < 2 && inPoly(centroid(q.pts), r.pts); })) say(r.name + '에는 이미 ' + SYMS[wk.k][1] + '이(가) 있습니다.'); else { sh = { t: 'wk', k: wk.k, st: wk.st, f: 'a', pts: r.pts.map(function (p) { return [p[0], p[1]]; }) }; say(r.name + ' 전체에 넣었습니다.'); } }
      else if (!poly) poly = isWk ? { t: 'wk', k: wk.k, st: wk.st, f: 'a', pts: [q0] } : tool === 'poly' ? { t: 'poly', c: color, pts: [q0] } : { t: 'room', c: '#4F6B2C', pts: [q0], name: '' };
      else { var f = poly.pts[0]; if (poly.pts.length >= 3 && Math.hypot(f[0] - P.x0, f[1] - P.y0) < Math.max(u * 1.1, 18 / V.z)) { draft = null; polyClose(); return; } poly.pts.push(q0); }
      if (poly) say('모서리 ' + poly.pts.length + '개 — 첫 점을 다시 누르면 닫힙니다.'); }
    else if (tool === 'guide') { many = guideAt(P.x0, P.y0); if (many && !many.length) many = null; }
    else if (tool === 'wall') { var ds = wallSpan(P.x0, P.y0); if (!ds.length) say('방 안쪽을 눌러 주세요.'); else many = ds; }
    else if (tool === 'text') { var px = P.x0, py = P.y0; ask('적을 글자', '', function (s) { if (!s.trim()) return; snap(); shapes.push({ t: 'text', c: color, x: px, y: py, s: s.trim().slice(0, 60) }); sel = -1; touch(); }); }
    else if (tool === 'erase') { var bi = hit(P.x0, P.y0, true); if (bi >= 0 && structOk(shapes[bi])) { snap(); var rc = shapes[bi].t === 'room'; shapes.splice(bi, 1); sel = -1; touch(rc); } }
    draft = null;
    if (sh || many) { snap(); if (sh) shapes.push(rqStamp(sh)); else many.forEach(function (q) { shapes.push(rqStamp(q)); }); sel = -1; touch(); if (tool === 'guide') sideDraw(); } else redraw();
  }
  function onDbl(ev) {   // 선택한 공간·구역의 변을 두 번 누르면 꼭짓점 추가, 꼭짓점을 두 번 누르면 빼기
    if (tool !== 'select') return; var s = shapes[sel]; if (!s || !s.pts || !(s.t === 'room' || s.t === 'poly' || (s.t === 'wk' && s.f === 'a'))) return; var p = XY(ev), x = p[0], y = p[1], u = U(), vi = -1;
    s.pts.forEach(function (q, i) { if (vi < 0 && Math.hypot(q[0] - x, q[1] - y) < u * 0.75) vi = i; }); if (vi >= 0) { if (s.pts.length > 3) { snap(); s.pts.splice(vi, 1); touch(s.t === 'room'); } return; }
    var bi = -1, bd = u; for (var i = 0; i < s.pts.length; i++) { var d = segD(x, y, s.pts[i], s.pts[(i + 1) % s.pts.length]); if (d < bd) { bd = d; bi = i; } } if (bi >= 0) { snap(); s.pts.splice(bi + 1, 0, [x, y]); touch(s.t === 'room'); }
  }
  function magnet(s) { var u = U(), tol = u * 0.7, xs = [], ys = []; shapes.forEach(function (q) { if (q.t === 'room' && q !== s && q.pts) q.pts.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); }); }); if (!xs.length) return;
    var near = function (v, L) { var b = v, bd = tol; L.forEach(function (t) { var d = Math.abs(t - v); if (d < bd) { bd = d; b = t; } }); return b; }, dx = 0, dy = 0, bx = tol, by = tol;
    s.pts.forEach(function (p) { var nx = near(p[0], xs), ny = near(p[1], ys); if (nx !== p[0] && Math.abs(nx - p[0]) < bx) { bx = Math.abs(nx - p[0]); dx = nx - p[0]; } if (ny !== p[1] && Math.abs(ny - p[1]) < by) { by = Math.abs(ny - p[1]); dy = ny - p[1]; } }); if (dx || dy) shift(s, dx, dy); }
  function delSel() { if (sel < 0) return; if (!structOk(shapes[sel])) return; snap(); var rc = shapes[sel].t === 'room'; shapes.splice(sel, 1); sel = -1; touch(rc); propDraw(); }
  function dup() { var s = shapes[sel]; if (!s) return; snap(); var c = JSON.parse(JSON.stringify(s)); delete c.grp; shift(c, U() * 1.5, U() * 1.5); shapes.push(c); sel = shapes.length - 1; touch(c.t === 'room'); propDraw(); }
  function onKey(ev) {
    if (!active() || $('jjeSheet') || $('jje3d')) return; var typing = /INPUT|TEXTAREA|SELECT/.test((ev.target && ev.target.tagName) || ''), inMe = !typing || (ev.target.closest && ev.target.closest('#jjeRoot'));
    if (!inMe || (ev.target.isContentEditable)) return;
    if (ev.key === 'Escape') { if (typing) { ev.target.blur(); return; } if (draft || poly || scaleP1 || lenA) { draft = null; poly = null; scaleP1 = null; lenOff(); redraw(); return; } if ($('jjeLayers').style.display === 'block') { layOpen(); return; } if (sel >= 0) { sel = -1; redraw(); propDraw(); return; } if (tool !== 'select') { setTool('select'); return; } if (full && root.innerWidth > 860) { full = false; applyFull(); } return; }
    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey) { var k = /^Key[A-Z]$/.test(ev.code || '') ? ev.code.slice(3).toLowerCase() : String(ev.key || '').toLowerCase(); if (!typing && k === 'z') { ev.preventDefault(); ev.shiftKey ? redo() : undo(); } else if (!typing && k === 'y') { ev.preventDefault(); redo(); } else if (!typing && k === 'd' && sel >= 0) { ev.preventDefault(); dup(); } return; }
    if (typing || ev.altKey) return;
    if (ev.code === 'Space') { space = true; ev.preventDefault(); return; }
    if (lenAnchor() && /^[0-9.]$/.test(ev.key)) { var lk = $('jjeLenIn'); if (lk && !lk.disabled) { ev.preventDefault(); lk.value += ev.key; try { lk.focus(); } catch (e) {} redraw(); return; } }   /* 첫 점 뒤 숫자 → 길이 칸으로 */
    if (lenAnchor() && sel < 0 && /^Arrow/.test(ev.key)) { ev.preventDefault(); lenGo(LDIR[ev.key.slice(5)]); return; }
    if ((ev.key === 'Delete' || ev.key === 'Backspace') && sel >= 0) { ev.preventDefault(); delSel(); return; }
    if (ev.key === 'Enter' && poly && poly.pts.length >= 3) { polyClose(); return; }
    if (/^Arrow/.test(ev.key) && sel >= 0) { ev.preventDefault(); var d = ev.shiftKey ? 10 : 1, dx = ev.key === 'ArrowLeft' ? -d : ev.key === 'ArrowRight' ? d : 0, dy = ev.key === 'ArrowUp' ? -d : ev.key === 'ArrowDown' ? d : 0; snap(); shift(shapes[sel], dx, dy); touch(shapes[sel].t === 'room'); return; }
    if (ev.key === '+' || ev.key === '=') { zoomBy(1.25); return; } if (ev.key === '-') { zoomBy(0.8); return; } if (ev.key === '0') { fit(); return; }
    var kc = /^Key[A-Z]$/.test(ev.code || '') ? ev.code.slice(3) : String(ev.key || '').toUpperCase(); if (kc === 'L') { layOpen(); return; }
    var t = RAIL.filter(function (x) { return Array.isArray(x) && x[2] === kc; })[0]; if (t) setTool(t[0]);
  }
  function ask(label, def, cb) {
    var b = $('jjeAsk'); b.innerHTML = '<div style="font-size:15px;margin-bottom:8px">' + esc(label) + '</div><input id="jjeAskIn" autocomplete="off"><div style="display:flex;gap:6px;justify-content:flex-end;margin-top:8px"><button type="button" class="jje-b" id="jjeAskNo">취소</button><button type="button" class="jje-b dark" id="jjeAskOk">확인</button></div>';
    b.style.display = 'block'; var inp = $('jjeAskIn'); inp.value = def == null ? '' : String(def); var done = function (v) { b.style.display = 'none'; b.innerHTML = ''; if (v !== null) cb(v); };
    inp.onkeydown = function (e) { if (e.key === 'Enter') { e.preventDefault(); done(inp.value); } else if (e.key === 'Escape') { e.stopPropagation(); done(null); } }; $('jjeAskOk').onclick = function () { done(inp.value); }; $('jjeAskNo').onclick = function () { done(null); };
    setTimeout(function () { try { inp.focus(); inp.select(); } catch (e) {} }, 30);
  }
  function scaleInfo() { var el = $('jjeScale'); if (!el) return; var sc = shapes.filter(function (q) { return q.t === 'scale'; })[0], mm = mmpp();
    el.innerHTML = mm ? '척도: ' + (sc && sc.by === '면적' ? '전용면적 기준' : sc && /치수/.test(sc.by || '') ? '도면에 적힌 치수 기준' : sc && sc.by === '방 면적' ? '도면에 적힌 방 면적 기준' : sc && sc.by ? esc(sc.by) + ' 기준' : '직접 지정') : '<span style="color:#b4232a">척도 없음</span> — 「측정」에서 잡아 주세요'; }

  // ── 그리기
  // 번호: 작업지시서 묶음 순서로 1번부터. 한 줄로 놓은 같은 기호(grp)는 번호 하나를 같이 쓴다.
  function numbering() { var idx = []; shapes.forEach(function (q, i) { if (q.t === 'wk') idx.push(i); }); idx.sort(function (a, b) { return catOf(shapes[a].k) - catOf(shapes[b].k) || a - b; }); var nos = {}, show = {}, g = {}, n = 0; idx.forEach(function (i) { var q = shapes[i]; if (q.grp && g[q.grp + q.k]) { nos[i] = g[q.grp + q.k]; return; } n++; nos[i] = n; show[i] = true; if (q.grp) g[q.grp + q.k] = n; }); return { nos: nos, show: show }; }
  function hitObs(r) { for (var i = 0; i < OBS.length; i++) { var b = OBS[i]; if (r[0] < b[2] && r[2] > b[0] && r[1] < b[3] && r[3] > b[1]) return true; } return false; }
  function place(cands, w, h) { for (var i = 0; i < cands.length; i++) { var c = cands[i], r = [c[0] - w / 2, c[1] - h / 2, c[0] + w / 2, c[1] + h / 2]; if (!hitObs(r)) { OBS.push(r); return c; } } if (STRICT) return null; var c0 = cands[0]; OBS.push([c0[0] - w / 2, c0[1] - h / 2, c0[0] + w / 2, c0[1] + h / 2]); return c0; }
  function tag(g, tx, x, y, u, col) { u = AU(u); g.save(); g.setLineDash([]); g.font = '700 ' + (u * 0.44).toFixed(1) + 'px ' + FONT; var r = u * 0.33, w = Math.max(r * 2, g.measureText(tx).width + u * 0.3); g.fillStyle = col; g.beginPath(); g.moveTo(x - w / 2 + r, y - r); g.arcTo(x + w / 2, y - r, x + w / 2, y + r, r); g.arcTo(x + w / 2, y + r, x - w / 2, y + r, r); g.arcTo(x - w / 2, y + r, x - w / 2, y - r, r); g.arcTo(x - w / 2, y - r, x + w / 2, y - r, r); g.fill(); g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(tx, x, y + u * 0.02); g.restore(); }
  function tagW(g, tx, u) { u = AU(u); g.save(); g.font = '700 ' + (u * 0.44).toFixed(1) + 'px ' + FONT; var w = Math.max(u * 0.66, g.measureText(tx).width + u * 0.3); g.restore(); return w; }
  // 꼬리표: [번호] 글자 — 흰 바탕 작은 판. cands 가운데 다른 글자와 겹치지 않는 자리에 놓는다
  var LB = [];
  function label(g, tx, cands, u, col, no, sz) { sz = sz || 0.5; u = AU(u); if (lite() && no) { var tw0 = tagW(g, no, u), c1 = place(cands, tw0, u * 0.7); if (!c1) return null; tag(g, no, c1[0], c1[1], u, col); LB.push([c1[0] - tw0 / 2, c1[1] - u * 0.35, c1[0] + tw0 / 2, c1[1] + u * 0.35]); return c1; } if (lite() && !no && mute) return cands[0]; g.save(); g.setLineDash([]); g.font = '600 ' + (u * sz).toFixed(1) + 'px ' + FONT; var tw = g.measureText(tx).width, nw = no ? tagW(g, no, u) + u * 0.14 : 0, w = tw + nw + u * 0.36, h = u * Math.max(sz * 1.5, no ? 0.78 : 0), c = place(cands, w, h); if (!c) { g.restore(); return null; } var x0 = c[0] - w / 2;
    g.fillStyle = 'rgba(255,255,255,.94)'; g.fillRect(x0, c[1] - h / 2, w, h); g.strokeStyle = col; g.lineWidth = Math.max(0.6, u / 34); g.strokeRect(x0, c[1] - h / 2, w, h); if (no) tag(g, no, x0 + u * 0.12 + (nw - u * 0.14) / 2, c[1], u, col);
    g.fillStyle = col; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText(tx, x0 + u * 0.18 + nw, c[1] + u * 0.02); g.restore(); LB.push([x0, c[1] - h / 2, x0 + w, c[1] + h / 2]); return c; }
  // 기호 그림 — 실제 전기·설비 도면에서 쓰는 모양에 가깝게 선으로 그린다. (x,y) 가운데, r 반지름. 색·선 굵기는 부르는 쪽에서 정한다.
  function symDraw(g, k, x, y, r, rot, paper) {
    g.save(); g.translate(x, y); if (rot) g.rotate(rot * Math.PI / 180); g.setLineDash(g._dash || []); g.lineCap = 'round'; g.lineJoin = 'round';
    var col = g.strokeStyle, C = function (cx, cy, rr, fill) { g.beginPath(); g.arc(cx, cy, rr, 0, Math.PI * 2); if (fill) g.fill(); else g.stroke(); }, Ln = function () { g.beginPath(); for (var i = 0; i < arguments.length; i += 4) { g.moveTo(arguments[i], arguments[i + 1]); g.lineTo(arguments[i + 2], arguments[i + 3]); } g.stroke(); },
      bk = function (fn) { g.save(); g.fillStyle = paper || 'rgba(255,255,255,.95)'; g.beginPath(); fn(); g.fill(); g.restore(); }, bC = function (rr) { bk(function () { g.arc(0, 0, rr, 0, Math.PI * 2); }); }, bR = function (x0, y0, w, h) { bk(function () { g.rect(x0, y0, w, h); }); }, Rc = function (x0, y0, w, h) { g.beginPath(); g.rect(x0, y0, w, h); g.stroke(); },
      El = function (cx, cy, rx, ry) { g.beginPath(); g.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2); g.stroke(); }, d;
    if (k === 'dl') { bC(r * 0.72); C(0, 0, r * 0.72); Ln(-r * 0.72, 0, r * 0.72, 0, 0, -r * 0.72, 0, r * 0.72); }
    else if (k === 'cl') { bC(r); C(0, 0, r); d = r * 0.707; Ln(-d, -d, d, d, d, -d, -d, d); }
    else if (k === 'pd') { bC(r * 0.86); C(0, 0, r * 0.86); C(0, 0, r * 0.46); C(0, 0, r * 0.14, 1); }
    else if (k === 'sw') { bC(r * 0.5); C(0, 0, r * 0.32, 1); Ln(r * 0.22, -r * 0.22, r * 0.95, -r * 0.95, r * 0.95, -r * 0.95, r * 1.32, -r * 0.58); }
    else if (k === 'ol' || k === 'od') { bC(r * (k === 'od' ? 1.04 : 0.8)); C(0, 0, r * 0.8); Ln(-r * 0.27, -r * 0.42, -r * 0.27, r * 0.42, r * 0.27, -r * 0.42, r * 0.27, r * 0.42); if (k === 'od') C(0, 0, r * 1.04); }
    else if (k === 'db') { bR(-r * 1.15, -r * 0.7, r * 2.3, r * 1.4); Rc(-r * 1.15, -r * 0.7, r * 2.3, r * 1.4); g.beginPath(); g.moveTo(-r * 1.15, r * 0.7); g.lineTo(r * 1.15, -r * 0.7); g.lineTo(r * 1.15, r * 0.7); g.closePath(); g.fill(); }
    else if (k === 'nt') { bR(-r * 0.85, -r * 0.85, r * 1.7, r * 1.7); Rc(-r * 0.85, -r * 0.85, r * 1.7, r * 1.7); g.beginPath(); g.moveTo(0, -r * 0.5); g.lineTo(r * 0.52, r * 0.42); g.lineTo(-r * 0.52, r * 0.42); g.closePath(); g.fill(); }
    else if (k === 'fan') { bR(-r * 0.9, -r * 0.9, r * 1.8, r * 1.8); Rc(-r * 0.9, -r * 0.9, r * 1.8, r * 1.8); C(0, 0, r * 0.66); for (d = 0; d < 3; d++) { var a = d * Math.PI * 2 / 3 - Math.PI / 2; g.beginPath(); g.moveTo(0, 0); g.quadraticCurveTo(Math.cos(a + 0.7) * r * 0.5, Math.sin(a + 0.7) * r * 0.5, Math.cos(a) * r * 0.62, Math.sin(a) * r * 0.62); g.stroke(); } C(0, 0, r * 0.1, 1); }
    else if (k === 'wt') { bC(r * 0.58); C(0, 0, r * 0.58); Ln(-r * 0.58, 0, r * 0.58, 0, 0, -r * 0.58, 0, -r * 1.12, -r * 0.42, -r * 1.12, r * 0.42, -r * 1.12); C(0, r * 0.02, r * 0.15, 1); }
    else if (k === 'dr') { bC(r * 0.72); C(0, 0, r * 0.72); d = r * 0.26; var c1 = Math.sqrt(0.72 * 0.72 * r * r - d * d); Ln(-d, -c1, -d, c1, d, -c1, d, c1, -c1, -d, c1, -d, -c1, d, c1, d); }
    else if (k === 'wc') { bR(-r * 0.78, -r * 1.2, r * 1.56, r * 0.56); bk(function () { g.ellipse(0, r * 0.22, r * 0.64, r * 0.9, 0, 0, Math.PI * 2); }); Rc(-r * 0.78, -r * 1.2, r * 1.56, r * 0.56); El(0, r * 0.22, r * 0.64, r * 0.9); El(0, r * 0.32, r * 0.4, r * 0.6); }
    else if (k === 'bs') { bk(function () { g.rect(-r * 1.1, -r * 0.78, r * 2.2, r * 1.56); }); g.beginPath(); var rw = r * 1.1, rh = r * 0.78, rr = r * 0.28; g.moveTo(-rw, -rh); g.lineTo(rw, -rh); g.lineTo(rw, rh - rr); g.arcTo(rw, rh, rw - rr, rh, rr); g.lineTo(-rw + rr, rh); g.arcTo(-rw, rh, -rw, rh - rr, rr); g.closePath(); g.stroke(); El(0, r * 0.1, r * 0.74, r * 0.46); C(0, -r * 0.52, r * 0.1, 1); }
    else if (k === 'gas') { bR(-r * 0.8, -r * 1.0, r * 1.6, r * 1.8); Rc(-r * 0.8, -r * 1.0, r * 1.6, r * 1.8); C(0, -r * 0.2, r * 0.42); Ln(-r * 0.4, r * 0.8, -r * 0.4, r * 1.25, r * 0.4, r * 0.8, r * 0.4, r * 1.25); g.beginPath(); g.moveTo(0, -r * 0.45); g.quadraticCurveTo(r * 0.3, -r * 0.1, 0, r * 0.05); g.quadraticCurveTo(-r * 0.3, -r * 0.1, 0, -r * 0.45); g.fill(); }
    else if (k === 'core') { bC(r); C(0, 0, r); Ln(-r * 1.4, 0, r * 1.4, 0, 0, -r * 1.4, 0, r * 1.4); g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, r, -Math.PI / 2, 0); g.closePath(); g.fill(); g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, r, Math.PI / 2, Math.PI); g.closePath(); g.fill(); }
    else if (k === 'dmP') { bR(-r * 0.8, -r * 0.8, r * 1.6, r * 1.6); g.save(); g.setLineDash([r * 0.3, r * 0.2]); Rc(-r * 0.8, -r * 0.8, r * 1.6, r * 1.6); g.restore(); Ln(-r * 0.5, -r * 0.5, r * 0.5, r * 0.5, r * 0.5, -r * 0.5, -r * 0.5, r * 0.5); }
    else if (k === 'doorN') { bk(function () { g.moveTo(-r * 0.9, r * 0.8); g.lineTo(-r * 0.9, -r * 0.9); g.arc(-r * 0.9, r * 0.8, r * 1.7, -Math.PI / 2, 0); g.closePath(); }); Ln(-r * 0.9, r * 0.8, -r * 0.9, -r * 0.9, -r * 1.05, r * 0.8, r * 0.95, r * 0.8); g.save(); g.lineWidth = g.lineWidth * 0.6; g.beginPath(); g.arc(-r * 0.9, r * 0.8, r * 1.7, -Math.PI / 2, 0); g.stroke(); g.restore(); }
    else if (k === 'sash') { bR(-r * 1.15, -r * 0.5, r * 2.3, r); Rc(-r * 1.15, -r * 0.5, r * 2.3, r); Ln(0, -r * 0.5, 0, r * 0.5, -r * 1.15, 0, r * 1.15, 0); }
    else if (k === 'edge') { bC(r * 0.95); Ln(-r * 0.62, -r * 0.7, -r * 0.62, r * 0.62, -r * 0.62, r * 0.62, r * 0.7, r * 0.62); g.beginPath(); g.moveTo(-r * 0.62, r * 0.62); g.lineTo(-r * 0.62, -r * 0.08); g.lineTo(r * 0.08, r * 0.62); g.closePath(); g.fill(); }
    else { var S = SYMS[k] || ['', '', '', '?']; bC(r * 0.8); C(0, 0, r * 0.8); g.font = '700 ' + (r * 0.9).toFixed(1) + 'px ' + FONT; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = col; g.fillText(S[3], 0, r * 0.05); }
    g.restore();
  }
  function arrowHead(g, x, y, ang, h) { g.beginPath(); g.moveTo(x, y); g.lineTo(x - h * Math.cos(ang - 0.45), y - h * Math.sin(ang - 0.45)); g.lineTo(x - h * Math.cos(ang + 0.45), y - h * Math.sin(ang + 0.45)); g.closePath(); g.fill(); }
  function pathOf(g, P, close) { g.beginPath(); P.forEach(function (p, i) { if (i) g.lineTo(p[0], p[1]); else g.moveTo(p[0], p[1]); }); if (close) g.closePath(); }
  function drawWk(g, q, u, no, ord) {
    var S = SYMS[q.k] || ['표시', '표시', q.f || 'p', '?'], bc = tradeColor(S[0]), col = q.opt ? '#B45309' : q.st === 'keep' ? '#7b7f86' : q.st === 'remove' ? '#b4232a' : bc, mm = mmpp(), stTx = (q.opt ? '선택 ' : '') + (q.st && q.st !== 'new' && !(q.st === 'remove' && S[0] === '철거') ? ST.filter(function (s) { return s[0] === q.st; })[0][1] + ' ' : ''), showNo = no && (nums || sheetMode), k = q.k, x, y, r, c0;
    g.strokeStyle = col; g.fillStyle = col;
    if (q.f === 'p') { r = k === 'core' ? u * (0.3 + 0.0022 * Math.max(50, Math.min(200, q.dia || 100))) : u * 0.56; x = q.x; y = q.y; g.lineWidth = Math.max(1.1, u / 13); g._dash = q.st === 'move' ? [u * 0.16, u * 0.12] : null; symDraw(g, k, x, y, r, q.rot || 0); g._dash = null;
      if (q.st === 'remove' && k !== 'dmP') { g.save(); g.strokeStyle = '#b4232a'; g.lineWidth = Math.max(1.6, u / 8); g.lineCap = 'round'; g.beginPath(); g.moveTo(x - r * 1.15, y - r * 1.15); g.lineTo(x + r * 1.15, y + r * 1.15); g.moveTo(x + r * 1.15, y - r * 1.15); g.lineTo(x - r * 1.15, y + r * 1.15); g.stroke(); g.restore(); }
      else if (q.st === 'move') { g.save(); g.setLineDash([]); g.lineWidth = Math.max(1.1, u / 13); var ax = x + r * 1.15, ay = y + r * 1.15; g.beginPath(); g.moveTo(ax - r * 0.2, ay - r * 0.2); g.lineTo(ax + r * 0.75, ay + r * 0.75); g.stroke(); arrowHead(g, ax + r * 0.95, ay + r * 0.95, Math.PI / 4, r * 0.6); g.restore(); }
      var CQ = CLU && !GH ? CLU.of.get(q) : null, far = !!CQ && lite(); if (far || GH) return;   /* 멀리서는 묶음 꼬리표가 대신한다(paint 끝) */
      if (showNo) { var au = AU(u), w = tagW(g, String(no), u), o = r * 1.05 + au * 0.2, c = place([[x + o, y - o], [x - o, y - o], [x + o, y + o * (q.st === 'move' ? 1.9 : 1)], [x - o, y + o], [x, y - o * 1.45], [x, y + o * 1.45]], w, au * 0.66); tag(g, String(no), c[0], c[1], u, bc); LB.push([c[0] - w / 2, c[1] - au * 0.33, c[0] + w / 2, c[1] + au * 0.33]); }
      var nt = wkNote(q); if (nt && CQ && CQ.qs.length > 1) { if (CQ.rep !== q) return; nt = (nt.length > 16 ? nt.slice(0, 15) + '…' : nt) + ' ×' + CQ.qs.length; } if (nt) label(g, nt.length > 18 ? nt.slice(0, 17) + '…' : nt, [[x, y + r * 2.0], [x, y - r * 2.0], [x + r * 3, y], [x - r * 3, y], [x, y + r * 3]], u, k === 'core' ? bc : '#374151', '', k === 'core' ? 0.46 : 0.42);
      return; }
    if (q.f === 'l') { var P = q.pts; if (q.loop && P.length > 3) { P = inset(P.slice(0, -1), u * (0.2 + 0.2 * (ord || 0))); P = P.concat([P[0]]); }
      var a = P[0], b = P[P.length - 1]; g.lineCap = 'butt'; g.lineJoin = 'miter'; g.setLineDash([]);
      if (k === 'wallN') { g.lineWidth = Math.max(4, u / 3); pathOf(g, P); g.stroke(); g.save(); g.strokeStyle = '#fff'; g.lineWidth = Math.max(1.6, u / 7); pathOf(g, P); g.stroke(); g.restore(); }
      else if (k === 'dmL') { g.save(); g.strokeStyle = 'rgba(255,255,255,.9)'; g.lineWidth = Math.max(5, u / 2.4); pathOf(g, P); g.stroke(); g.restore(); g.strokeStyle = '#b4232a'; g.lineWidth = Math.max(2, u / 6); g.setLineDash([u * 0.42, u * 0.24]); pathOf(g, P); g.stroke(); }
      else if (k === 'ins') { g.lineWidth = Math.max(3, u / 3.4); g.setLineDash([u * 0.09, u * 0.09]); pathOf(g, P); g.stroke(); g.setLineDash([]); }
      else if (k === 'sink' || k === 'zen') { g.lineWidth = Math.max(4, u / 2.6); g.globalAlpha = 0.85; pathOf(g, P); g.stroke(); g.globalAlpha = 1; }
      else { g.lineWidth = Math.max(1.6, u / 9); g.setLineDash(k === 'mold' ? [u * 0.5, u * 0.14, u * 0.1, u * 0.14] : k === 'base' ? [u * 0.42, u * 0.2] : k === 'paint' ? [u * 0.12, u * 0.16] : k === 'll' ? [u * 0.05, u * 0.24] : k === 'pipe' ? [u * 0.5, u * 0.2] : k === 'wire' ? [u * 0.3, u * 0.12, u * 0.06, u * 0.12] : k === 'cbox' ? [u * 0.3, u * 0.16] : []); if (k === 'll') { g.lineCap = 'round'; g.lineWidth = Math.max(2.4, u / 5.5); } pathOf(g, P); g.stroke(); g.setLineDash([]);
        if (k === 'art' || k === 'trn') { g.save(); g.lineWidth = Math.max(0.8, u / 22); for (var i = 0; i + 1 < P.length; i++) { var L1 = Math.hypot(P[i + 1][0] - P[i][0], P[i + 1][1] - P[i][1]) || 1, nx = -(P[i + 1][1] - P[i][1]) / L1 * u * 0.16, ny = (P[i + 1][0] - P[i][0]) / L1 * u * 0.16; g.beginPath(); g.moveTo(P[i][0] + nx, P[i][1] + ny); g.lineTo(P[i + 1][0] + nx, P[i + 1][1] + ny); g.moveTo(P[i][0] - nx, P[i][1] - ny); g.lineTo(P[i + 1][0] - nx, P[i + 1][1] - ny); g.stroke(); } g.restore(); }
        if (k === 'tileW') { g.save(); g.lineWidth = Math.max(0.8, u / 22); for (var j = 0; j + 1 < P.length; j++) { var L2 = Math.hypot(P[j + 1][0] - P[j][0], P[j + 1][1] - P[j][1]) || 1, n2 = Math.max(1, Math.round(L2 / (u * 0.6))), tx0 = -(P[j + 1][1] - P[j][1]) / L2 * u * 0.2, ty0 = (P[j + 1][0] - P[j][0]) / L2 * u * 0.2; g.beginPath(); for (var t = 0; t <= n2; t++) { var px = P[j][0] + (P[j + 1][0] - P[j][0]) * t / n2, py = P[j][1] + (P[j + 1][1] - P[j][1]) * t / n2; g.moveTo(px - tx0, py - ty0); g.lineTo(px + tx0, py + ty0); } g.stroke(); } g.restore(); }
        if (k === 'pipe' || q.st === 'move') { var pa = P[P.length - 2]; arrowHead(g, b[0], b[1], Math.atan2(b[1] - pa[1], b[0] - pa[0]), u * 0.5); g.beginPath(); g.arc(a[0], a[1], u * 0.13, 0, Math.PI * 2); g.fill(); } }
      if (q.st === 'remove' || k === 'dmL') { g.save(); g.setLineDash([]); g.strokeStyle = '#b4232a'; g.lineWidth = Math.max(1.2, u / 11); g.lineCap = 'round'; for (var s2 = 0; s2 + 1 < P.length; s2++) { var A = P[s2], B = P[s2 + 1], L0 = Math.hypot(B[0] - A[0], B[1] - A[1]) || 1, n = Math.max(1, Math.round(L0 / (u * 1.5))), d = u * 0.22; g.beginPath(); for (var m = 0; m < n; m++) { var cx = A[0] + (B[0] - A[0]) * (m + 0.5) / n, cy = A[1] + (B[1] - A[1]) * (m + 0.5) / n; g.moveTo(cx - d, cy - d); g.lineTo(cx + d, cy + d); g.moveTo(cx + d, cy - d); g.lineTo(cx - d, cy + d); } g.stroke(); } g.restore(); }
      var la = a, lb = b, ll = -1; for (var z = 0; z + 1 < P.length; z++) { var dd = Math.hypot(P[z + 1][0] - P[z][0], P[z + 1][1] - P[z][1]); if (dd > ll) { ll = dd; la = P[z]; lb = P[z + 1]; } }
      var Lx = Math.hypot(lb[0] - la[0], lb[1] - la[1]) || 1, ux = (lb[0] - la[0]) / Lx, uy = (lb[1] - la[1]) / Lx, vx = -uy, vy = ux, cs = []; c0 = q.loop ? centroid(P.slice(0, -1)) : null; var sgn = c0 && ((c0[0] - la[0]) * vx + (c0[1] - la[1]) * vy) < 0 ? -1 : 1;
      [0.5, 0.28, 0.72, 0.14, 0.86].forEach(function (t) { var mx = la[0] + (lb[0] - la[0]) * t, my = la[1] + (lb[1] - la[1]) * t; cs.push([mx + vx * sgn * u * 0.62, my + vy * sgn * u * 0.62]); if (!q.loop) cs.push([mx - vx * sgn * u * 0.62, my - vy * sgn * u * 0.62]); }); if (!q.loop) [0.5, 0.25, 0.75].forEach(function (t) { var mx = la[0] + (lb[0] - la[0]) * t, my = la[1] + (lb[1] - la[1]) * t; cs.push([mx + vx * u * 1.35, my + vy * u * 1.35], [mx - vx * u * 1.35, my - vy * u * 1.35]); }); if (q.loop) [1.3, 2.0, 2.7].forEach(function (o) { cs.push([(la[0] + lb[0]) / 2 + vx * sgn * u * o, (la[1] + lb[1]) / 2 + vy * sgn * u * o]); });
      label(g, stTx + S[3] + mTag(q) + (mm ? ' ' + (lineLen(q.pts) * mm / 1000).toFixed(1) + 'm' : '') + (q.note ? ' · ' + String(q.note).slice(0, 12) : ''), cs, u, col, showNo ? String(no) : '', 0.44); return; }
    // 구역: 옅은 무늬 + 작은 꼬리표 (방 이름을 덮는 진한 빗금은 쓰지 않는다)
    if (q.pts.length < 3) { pathOf(g, q.pts); g.lineWidth = Math.max(1.4, u / 10); g.stroke(); return; }
    var Pz = inset(q.pts, u * (0.14 + 0.16 * (ord || 0))), xs = q.pts.map(function (p) { return p[0]; }), ys = q.pts.map(function (p) { return p[1]; }), x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs), y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys), cross = k === 'dmA' || q.st === 'remove', gap, tt;
    g.save(); pathOf(g, Pz, true); g.globalAlpha = 0.03; g.fill(); g.globalAlpha = cross ? 0.3 : 0.17; g.clip(); g.setLineDash([]); g.lineWidth = Math.max(0.7, u / 26); g.beginPath();
    if (cross) { gap = u * 1.5; for (tt = x0 - (y1 - y0); tt < x1; tt += gap) { g.moveTo(tt, y1); g.lineTo(tt + (y1 - y0), y0); g.moveTo(tt, y0); g.lineTo(tt + (y1 - y0), y1); } }
    else if (k === 'floor') { gap = u * 0.75; for (tt = y0 + gap * 0.5; tt < y1; tt += gap) { g.moveTo(x0, tt); g.lineTo(x1, tt); } }
    else if (k === 'tileF') { gap = u * 0.95; for (tt = x0 + gap; tt < x1; tt += gap) { g.moveTo(tt, y0); g.lineTo(tt, y1); } for (tt = y0 + gap; tt < y1; tt += gap) { g.moveTo(x0, tt); g.lineTo(x1, tt); } }
    else if (k === 'fur' || k === 'shoe') { g.moveTo(x0, y0); g.lineTo(x1, y1); g.moveTo(x1, y0); g.lineTo(x0, y1); }
    else if (k === 'ceil') { gap = u * 1.7; g.setLineDash([u * 0.3, u * 0.3]); for (tt = x0; tt < x1 + (y1 - y0); tt += gap) { g.moveTo(tt, y0); g.lineTo(tt - (y1 - y0), y1); } }
    else if (k === 'wp') { gap = u * 0.62; for (tt = x0 - (y1 - y0); tt < x1; tt += gap) { g.moveTo(tt, y1); g.lineTo(tt + (y1 - y0), y0); } }
    else if (k === 'tub') { var Pi = inset(Pz, u * 0.3); pathOf(g, Pi, true); }
    else { gap = u * 1.9; for (tt = x0 - (y1 - y0); tt < x1; tt += gap) { g.moveTo(tt, y1); g.lineTo(tt + (y1 - y0), y0); } }
    g.stroke(); g.restore();
    g.save(); pathOf(g, Pz, true); g.lineWidth = Math.max(1.1, u / 13); g.lineJoin = 'miter'; if (k !== 'fur' && k !== 'shoe' && k !== 'tub') g.setLineDash(q.opt || q.st === 'keep' || q.st === 'move' ? [u * 0.14, u * 0.14] : [u * 0.44, u * 0.2]); g.stroke(); g.restore();
    var txz = stTx + S[3] + mTag(q) + (mm ? ' ' + (pxArea(q.pts) * mm * mm / 1e6).toFixed(1) + '㎡' : '') + (q.note ? ' · ' + String(q.note).slice(0, 12) : ''); g.save(); g.font = '600 ' + (u * 0.46).toFixed(1) + 'px ' + FONT; var lw = g.measureText(txz).width + u * 1.2; g.restore();
    var ix = u * 0.45 + lw / 2, iy = u * 0.62, zc = []; c0 = centroid(q.pts);
    [[x0 + ix, y0 + iy], [x1 - ix, y0 + iy], [x0 + ix, y1 - iy], [x1 - ix, y1 - iy], [x0 + ix, y0 + iy + u * 0.85], [x1 - ix, y0 + iy + u * 0.85], [x0 + ix, y1 - iy - u * 0.85], [x1 - ix, y1 - iy - u * 0.85], [c0[0], y0 + iy], [c0[0], y1 - iy]].forEach(function (c) { if (x1 - x0 > lw + u * 0.4 && inPoly(c, q.pts)) zc.push(c); }); zc.push([c0[0], c0[1] + u * 1.3], [c0[0], c0[1] - u * 1.3], c0);
    label(g, txz, zc, u, col, showNo ? String(no) : '', 0.46);
  }
  // 창 기호(2026-11-12): 벽을 창 길이만큼 끊고, 그 자리에 틀(바깥 두 줄)과 유리(가운데 한 줄)를 그린다 — 건축 평면의 창 표기. 굵은 벽에 묻혀 안 보이던 것을 고침.
  function paperCol() { return sheetMode ? '#ffffff' : (bgOn && bgDark() ? '#212830' : '#f7f4ee'); }   /* 문·창 자리의 벽을 지우는 색 — 짙은 바탕에서는 짙게(흰 덩어리로 보이던 것) */
  function drawWin(g, q, u) { var L = Math.hypot(q.x2 - q.x1, q.y2 - q.y1) || 1, ux = (q.x2 - q.x1) / L, uy = (q.y2 - q.y1) / L, nx = -uy, ny = ux, mmD = mmpp(), T = Math.max(5, u / 1.6, mmD ? 260 / mmD : 0), hT = T / 2;
    g.save(); g.lineCap = 'butt'; g.strokeStyle = paperCol(); g.lineWidth = T + 1; g.beginPath(); g.moveTo(q.x1, q.y1); g.lineTo(q.x2, q.y2); g.stroke();
    g.strokeStyle = '#26302c'; g.lineWidth = Math.max(0.9, u / 18);
    [-hT, hT].forEach(function (o) { g.beginPath(); g.moveTo(q.x1 + nx * o, q.y1 + ny * o); g.lineTo(q.x2 + nx * o, q.y2 + ny * o); g.stroke(); });
    [[q.x1, q.y1], [q.x2, q.y2]].forEach(function (e) { g.beginPath(); g.moveTo(e[0] - nx * hT, e[1] - ny * hT); g.lineTo(e[0] + nx * hT, e[1] + ny * hT); g.stroke(); });
    g.strokeStyle = '#1d5fd0'; g.lineWidth = Math.max(1.2, u / 12); g.beginPath(); g.moveTo(q.x1, q.y1); g.lineTo(q.x2, q.y2); g.stroke(); g.restore(); }
  function drawDoor(g, q, u) { var L = Math.hypot(q.x2 - q.x1, q.y2 - q.y1) || 1, ux = (q.x2 - q.x1) / L, uy = (q.y2 - q.y1) / L, s = q.flip ? -1 : 1, nx = -uy * s, ny = ux * s, a0 = Math.atan2(ny, nx), a1 = Math.atan2(uy, ux);
    g.save(); g.strokeStyle = paperCol(); g.lineCap = 'butt'; var mmD = mmpp(); g.lineWidth = Math.max(4, u / 1.7, mmD ? 250 / mmD : 0); g.beginPath(); g.moveTo(q.x1, q.y1); g.lineTo(q.x2, q.y2); g.stroke();   // 문 자리의 벽선을 지운다
    g.strokeStyle = '#26302c'; g.lineWidth = Math.max(1.3, u / 11); g.beginPath(); g.moveTo(q.x1, q.y1); g.lineTo(q.x1 + nx * L, q.y1 + ny * L); g.stroke(); g.lineWidth = Math.max(0.7, u / 24); g.beginPath(); var dlt = a1 - a0; while (dlt > Math.PI) dlt -= Math.PI * 2; while (dlt < -Math.PI) dlt += Math.PI * 2; g.arc(q.x1, q.y1, L, a0, a0 + dlt, dlt < 0); g.stroke();
    g.lineWidth = Math.max(1.3, u / 11); var tk = u * 0.18; g.beginPath(); g.moveTo(q.x1 - ny * tk * s, q.y1 + nx * tk * s); g.lineTo(q.x1 + ny * tk * s, q.y1 - nx * tk * s); g.moveTo(q.x2 - nx * tk, q.y2 - ny * tk); g.lineTo(q.x2 + nx * tk, q.y2 + ny * tk); g.stroke(); g.restore(); }
  function drawOne(g, q, u, no, ord) {
    g.save(); g.strokeStyle = q.c || '#d8322e'; g.fillStyle = q.c || '#d8322e'; g.lineWidth = Math.max(1.6, u / 8); g.lineCap = 'round'; g.lineJoin = 'round';
    var mm = mmpp(), lab = function (tx, x, y, sz) { g.font = '700 ' + (u * (sz || 0.6)).toFixed(1) + 'px ' + FONT; g.lineWidth = Math.max(3, u / 4); g.strokeStyle = '#fff'; g.strokeText(tx, x, y); g.fillText(tx, x, y); };
    if (q.t === 'wk') drawWk(g, q, u, no, ord);
    else if (q.t === 'room') { var rc = q.c || '#4F6B2C'; pathOf(g, q.pts, !!q.name); g.strokeStyle = rc; g.lineWidth = Math.max(1.6, u / 9); g.stroke();
      if (q.name) { g.globalAlpha = 0.06; g.fillStyle = rc; g.fill(); g.globalAlpha = 1; var m = polyMeasure(q, mm), c0 = centroid(q.pts); g.fillStyle = rc; g.textAlign = 'center'; if (!bgOn) lab(q.name + (m ? ' ' + m.area.toFixed(1) + '㎡' : ''), c0[0], c0[1], 0.62); g.textAlign = 'start';
        if (mm && !sheetMode && (shapes[sel] === q || allLen)) { var n = q.pts.length; for (var i = 0; i < n; i++) { var a = q.pts[i], b = q.pts[(i + 1) % n], L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < u * 2.2) continue; var mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, nx = (b[1] - a[1]) / L, ny = -(b[0] - a[0]) / L, inw = (c0[0] - mx) * nx + (c0[1] - my) * ny > 0 ? 1 : -1; g.fillStyle = '#444'; g.textAlign = 'center'; lab(cmOn() ? fmtL(L * mm) : (L * mm / 1000).toFixed(2), mx + nx * inw * u * 0.7, my + ny * inw * u * 0.7 + u * 0.18, 0.46); } } } }
    else if (q.t === 'scale') { var sx = Math.hypot(q.x2 - q.x1, q.y2 - q.y1) || 1, kx = (q.x2 - q.x1) / sx, ky = (q.y2 - q.y1) / sx, tk = u * 0.2; var ink0 = bgOn && !sheetMode && bgDark() ? '#E8EAED' : '#26302c';   /* 짙은 바탕에서는 척도 막대·치수선을 밝게 */ g.strokeStyle = ink0; g.fillStyle = ink0; g.lineCap = 'butt'; g.lineWidth = Math.max(1, u / 14); g.beginPath(); g.moveTo(q.x1, q.y1); g.lineTo(q.x2, q.y2); g.moveTo(q.x1 + ky * tk, q.y1 - kx * tk); g.lineTo(q.x1 - ky * tk, q.y1 + kx * tk); g.moveTo(q.x2 + ky * tk, q.y2 - kx * tk); g.lineTo(q.x2 - ky * tk, q.y2 + kx * tk); g.stroke(); g.font = '600 ' + (u * 0.44).toFixed(1) + 'px ' + FONT; g.textAlign = 'center'; g.fillText(q.mm >= 1000 ? R2(q.mm / 1000) + 'm' : q.mm + 'mm', (q.x1 + q.x2) / 2, (q.y1 + q.y2) / 2 - u * 0.3); }
    else if (q.t === 'dim') { var Ld = Math.hypot(q.x2 - q.x1, q.y2 - q.y1) || 1, dx = (q.x2 - q.x1) / Ld, dy = (q.y2 - q.y1) / Ld, t2 = u * 0.26, ink1 = bgOn && !sheetMode && bgDark() ? '#E8EAED' : '#111827'; g.strokeStyle = ink1; g.fillStyle = ink1; g.lineCap = 'butt'; g.lineWidth = Math.max(1, u / 14);
      g.beginPath(); g.moveTo(q.x1, q.y1); g.lineTo(q.x2, q.y2); g.moveTo(q.x1 - dy * t2, q.y1 + dx * t2); g.lineTo(q.x1 + dy * t2, q.y1 - dx * t2); g.moveTo(q.x2 - dy * t2, q.y2 + dx * t2); g.lineTo(q.x2 + dy * t2, q.y2 - dx * t2); g.stroke(); g.lineWidth = Math.max(1.2, u / 11); g.beginPath(); [[q.x1, q.y1], [q.x2, q.y2]].forEach(function (p) { g.moveTo(p[0] - (dx - dy) * t2 * 0.6, p[1] - (dy + dx) * t2 * 0.6); g.lineTo(p[0] + (dx - dy) * t2 * 0.6, p[1] + (dy + dx) * t2 * 0.6); }); g.stroke();
      var txd = mm ? fmtL(Ld * mm) : '척도 없음', mxd = (q.x1 + q.x2) / 2, myd = (q.y1 + q.y2) / 2; var dc = []; [0.5, 0.25, 0.75, 0.12, 0.88].forEach(function (t) { var ax = q.x1 + (q.x2 - q.x1) * t, ay = q.y1 + (q.y2 - q.y1) * t; dc.push([ax - dy * u * 0.55, ay + dx * u * 0.55], [ax + dy * u * 0.55, ay - dx * u * 0.55]); }); label(g, txd, dc, u, mm ? '#111827' : '#b4232a', '', 0.5); }
    else if (q.t === 'win') drawWin(g, q, u);
    else if (q.t === 'door') drawDoor(g, q, u);
    else if (q.t === 'guide') { var ge = gExt(q), gv = q.o === 'v', sg = spanAt(q.x, q.y), gc = q.c || '#d11a2a'; g.strokeStyle = gc; g.lineCap = 'butt'; g.lineWidth = Math.max(0.9, u / 18); g.setLineDash([u * 0.55, u * 0.12, u * 0.07, u * 0.12]); g.beginPath(); if (gv) { g.moveTo(q.x, ge[0]); g.lineTo(q.x, ge[1]); } else { g.moveTo(ge[0], q.y); g.lineTo(ge[1], q.y); } g.stroke(); g.setLineDash([]);
      if (mm && sg) { var a1 = gv ? sg.L : sg.T, b1 = gv ? sg.R : sg.B, pv = gv ? q.x : q.y, both = !sheetMode && shapes[sel] === q, gtx = function (px) { return fmtL(px * mm); }, gl = function (m0, tx) { label(g, tx, gv ? [[m0, q.y], [m0, q.y - u * 0.9], [m0, q.y + u * 0.9], [m0, q.y - u * 1.8], [m0, q.y + u * 1.8]] : [[q.x, m0], [q.x - u * 1.5, m0], [q.x + u * 1.5, m0], [q.x - u * 3, m0], [q.x + u * 3, m0]], u, gc, '', 0.4); };
        if (a1 != null && b1 != null) { var nearA = pv - a1 <= b1 - pv; if ((nearA || both) && pv - a1 > u * 0.5) gl((a1 + pv) / 2, gtx(pv - a1)); if ((!nearA || both) && b1 - pv > u * 0.5) gl((pv + b1) / 2, gtx(b1 - pv)); } } }
    else if (q.t === 'circle') { g.beginPath(); g.arc(q.x, q.y, Math.max(1, q.r), 0, Math.PI * 2); g.stroke(); }
    else if (q.t === 'rect') { g.lineJoin = 'miter'; g.globalAlpha = 0.06; g.fillRect(Math.min(q.x1, q.x2), Math.min(q.y1, q.y2), Math.abs(q.x2 - q.x1), Math.abs(q.y2 - q.y1)); g.globalAlpha = 1; g.strokeRect(Math.min(q.x1, q.x2), Math.min(q.y1, q.y2), Math.abs(q.x2 - q.x1), Math.abs(q.y2 - q.y1)); }
    else if (q.t === 'poly') { pathOf(g, q.pts, q.pts.length > 2); if (q.pts.length > 2) { g.globalAlpha = 0.06; g.fill(); g.globalAlpha = 1; } g.stroke(); }
    else if (q.t === 'arrow') { g.beginPath(); g.moveTo(q.x1, q.y1); g.lineTo(q.x2, q.y2); g.stroke(); arrowHead(g, q.x2, q.y2, Math.atan2(q.y2 - q.y1, q.x2 - q.x1), u * 0.7); }
    else if (q.t === 'pen') { pathOf(g, q.pts); g.stroke(); }
    else if (q.t === 'text') { g.font = '700 ' + (u * 0.6).toFixed(1) + 'px ' + FONT; g.lineWidth = Math.max(3, u / 4); g.strokeStyle = '#fff'; g.strokeText(q.s, q.x, q.y); g.fillText(q.s, q.x, q.y); }
    g.restore();
  }
  // 같은 방에 겹쳐 놓인 구역·둘레 선은 차례로 조금씩 안쪽에 그려 서로 겹치지 않게 한다
  function orders(only) { var ord = {}, seen = []; shapes.forEach(function (q, i) { if (q.t !== 'wk' || !(q.f === 'a' || q.loop) || !visible(q) || (only && !only(q))) return; var P = q.loop ? q.pts.slice(0, -1) : q.pts, c = centroid(P), a = pxArea(P), n = 0; seen.forEach(function (s) { if (Math.abs(s.a - a) < a * 0.04 + 4 && Math.hypot(s.c[0] - c[0], s.c[1] - c[1]) < U()) n++; }); ord[i] = n; seen.push({ a: a, c: c }); }); return ord; }
  function paint(g, only, noSel) {
    var u = U(), N = numbering(), ord = orders(only), ok0 = function (q) { return visible(q) && (!only || only(q)); }; OBS = LABELS.slice(); LB = []; CLB = []; uNow = u; var scr = !sheetMode && !only && !LODOFF; CLU = scr ? clusters(ok0) : null;
    if (scr && GHOST.length) { g.save(); g.globalAlpha = 0.2; mute = true; GH = true; try { ['a', 'l', 'p'].forEach(function (f) { GHOST.forEach(function (q) { if (q.t === 'wk' && q.f === f) drawOne(g, q, u, 0, 0); }); }); } finally { mute = false; GH = false; } g.restore(); }
    if (TR.img && !sheetMode && !noSel) { g.save(); g.globalAlpha = TR.a; try { g.drawImage(TR.img, TR.x, TR.y, TR.w, TR.h); } catch (_t) {} g.restore(); }
    // 기호를 놓는 동안에는 고른 공종만 진하게, 다른 공종은 흐리게(글자 없이) 그린다 — 좁은 욕실에 여러 공종이 겹쳐도 지금 일이 보이게 (2026-11-11)
    var dim = function (q) { return focusOn && !only && !sheetMode && tool === 'wk' && q.t === 'wk' && SYMS[q.k] && SYMS[q.k][0] !== wk.trade; }, ok = function (q) { return ok0(q) && !dim(q); };
    if (shapes.some(function (q) { return ok0(q) && dim(q); })) { g.save(); g.globalAlpha = 0.25; mute = true; try { ['a', 'l', 'p'].forEach(function (f) { shapes.forEach(function (q, i) { if (q.t === 'wk' && q.f === f && ok0(q) && dim(q)) drawOne(g, q, u, 0, ord[i]); }); }); } finally { mute = false; } g.restore(); }
    shapes.forEach(function (q) { if (q.t === 'wk' && q.f === 'p' && ok(q)) { var r = u * 0.62; OBS.push([q.x - r, q.y - r, q.x + r, q.y + r]); } });
    shapes.forEach(function (q, i) { if (q.t === 'wk' && q.f === 'a' && ok(q)) drawOne(g, q, u, N.show[i] ? N.nos[i] : 0, ord[i]); });
    var late = function (q) { return q.t === 'win' || q.t === 'door'; };   // 창·문은 벽을 다 그린 다음에 — 벽에 묻히지 않게
    [false, true].forEach(function (ph) { shapes.forEach(function (q, i) { if (q.t === 'wk' || !ok(q) || late(q) !== ph) return; if (q.t === 'win' && q.auto && bgOn && baseOk && base && base.그림 && (noSel || shapes.indexOf(q) !== sel)) return; if ((q.t === 'door' || q.t === 'win') && bgOn && baseOk && base && base.그림 && (noSel || shapes.indexOf(q) !== sel)) return;   /* 문·창도 원본 검정선 그대로 보인다 — 겹쳐 그리지 않는다 */   /* 샷시·창은 원본을 따라 그린 바탕 그대로(대표 지시 2026-11-12) */ if (bgOn && (q.t === 'room' || q.t === 'win') && (noSel || i !== sel)) return; if (sheetMode && (q.t === 'scale')) return; drawOne(g, q, u); }); });
    shapes.forEach(function (q, i) { if (q.t === 'wk' && q.f === 'l' && ok(q)) drawOne(g, q, u, N.show[i] ? N.nos[i] : 0, ord[i]); });
    shapes.forEach(function (q, i) { if (q.t === 'wk' && q.f === 'p' && ok(q)) drawOne(g, q, u, N.show[i] ? N.nos[i] : 0); });
    if (CLU && lite()) clusterTags(g, u, N, ok);
    if (scr && LOCK === 'sheet' && bgOn && !hide['공간']) roomNames(g, u);
  }
  // 멀리서 볼 때: 묶음마다 꼬리표 하나. 큰 묶음부터 빈 자리를 찾아 놓고, 자리가 없으면 「×6」만, 그것도 없으면 가운데 기호 옆에 작게. 누르면 말풍선으로 내용이 뜬다
  function clusterTags(g, u, N, ok) { var au = AU(u), L = CLU.list.filter(function (C) { return C.qs.some(ok); }).sort(function (a, b) { return b.qs.length - a.qs.length; }), bx0 = BG ? BG.x : SX, by0 = BG ? BG.y : SY, X0 = bx0 + au * 0.1, X1 = bx0 + (BG ? BG.w : SW) - au * 0.1, Y0 = by0 + au * 0.1, Y1 = by0 + (BG ? BG.h : SH) - au * 0.1;
    g.save(); g.font = '600 ' + (au * 0.44).toFixed(1) + 'px ' + FONT;
    L.forEach(function (C) { var S = SYMS[C.k] || ['', '표시'], n = C.qs.length, col = tradeColor(S[0]), cx = 0, cy = 0; C.qs.forEach(function (q) { cx += q.x / n; cy += q.y / n; }); var ms = C.qs.slice().sort(function (a, b) { return Math.hypot(a.x - cx, a.y - cy) - Math.hypot(b.x - cx, b.y - cy); }).slice(0, 6);
      var nm = C.nt || S[1], tx = (nm.length > 12 ? nm.slice(0, 11) + '…' : nm) + (n > 1 ? ' ×' + n : ''), ew = g.measureText(tx).width + au * 0.36, eh = au * 0.66, r0 = u * 0.62, cs = [], from = [], c = null, b0 = LB.length;
      // 자리 후보: 가운데 기호부터, 가까운 고리(바로 위·아래·옆) → 먼 고리(지시선으로 잇는다). 화면 밖으로 나가는 자리는 뺀다
      [1, 1.9, 3].forEach(function (k) { ms.forEach(function (q) { var dy = (r0 + eh * 0.62) * k, dx = (r0 + ew / 2 + au * 0.08) * (k === 1 ? 1 : 0.6 + k * 0.4); [[0, -dy], [0, dy], [dx, 0], [-dx, 0], [dx, -dy], [-dx, -dy], [dx, dy], [-dx, dy]].slice(0, k === 1 ? 4 : 8).forEach(function (o) { var p = [q.x + o[0], q.y + o[1]]; if (p[0] - ew / 2 < X0 || p[0] + ew / 2 > X1 || p[1] - eh / 2 < Y0 || p[1] + eh / 2 > Y1) return; cs.push(p); from.push(k === 1 ? null : q); }); }); });
      STRICT = true; try { if ((n > 1 || C.nt) && cs.length) { c = label(g, tx, cs, u, col, '', 0.44); if (c) { var fq = from[cs.indexOf(c)]; if (fq) { var bx = LB[LB.length - 1], ex = Math.max(bx[0], Math.min(bx[2], fq.x)), ey = Math.max(bx[1], Math.min(bx[3], fq.y)), dl = Math.hypot(fq.x - ex, fq.y - ey) || 1; g.save(); g.setLineDash([]); g.strokeStyle = col; g.lineWidth = Math.max(0.7, au / 30); g.beginPath(); g.moveTo(ex, ey); g.lineTo(fq.x + (ex - fq.x) / dl * r0, fq.y + (ey - fq.y) / dl * r0); g.stroke(); g.restore(); } } }
        if (!c) { var t2 = n > 1 ? '×' + n : String(N.nos[C.ids[0]] || ''), w2 = tagW(g, t2, u), q0 = ms[0], o2 = r0 + au * 0.3, c2 = place([[q0.x + o2, q0.y - o2], [q0.x - o2, q0.y - o2], [q0.x + o2, q0.y + o2], [q0.x - o2, q0.y + o2], [q0.x, q0.y - o2 * 1.4], [q0.x, q0.y + o2 * 1.4], [q0.x + o2 * 1.5, q0.y], [q0.x - o2 * 1.5, q0.y], [q0.x + o2 * 1.7, q0.y - o2 * 1.7], [q0.x - o2 * 1.7, q0.y - o2 * 1.7], [q0.x + o2 * 1.7, q0.y + o2 * 1.7], [q0.x - o2 * 1.7, q0.y + o2 * 1.7]], w2, eh); STRICT = false; if (!c2) c2 = [q0.x + o2, q0.y - o2]; if (t2) { tag(g, t2, c2[0], c2[1], u, col); LB.push([c2[0] - w2 / 2, c2[1] - au * 0.33, c2[0] + w2 / 2, c2[1] + au * 0.33]); } } } finally { STRICT = false; }
      if (LB.length > b0) CLB.push({ b: LB[LB.length - 1], C: C }); }); g.restore(); }
  // 공정 시트: 방 이름은 기호·꼬리표와 겹치지 않는 자리에만 연하게 적는다(겹치면 숨김). 넓이·크기는 기본 도면 탭에서 본다
  function roomNames(g, u) { var au = AU(u), far = lite(); STRICT = true; g.save(); g.setLineDash([]); g.font = '600 ' + (au * 0.4).toFixed(1) + 'px ' + FONT; g.textAlign = 'center'; g.textBaseline = 'middle';
    try { rooms().forEach(function (q) { if (!q.name || (far && /^피트/.test(q.name))) return; var w = g.measureText(q.name).width + au * 0.2, h = au * 0.52, c0 = centroid(q.pts), xs = q.pts.map(function (p) { return p[0]; }), ys = q.pts.map(function (p) { return p[1]; }); if (w > (Math.max.apply(null, xs) - Math.min.apply(null, xs)) * 1.05) return;
        var c = place([c0, [c0[0], c0[1] - h * 1.3], [c0[0], c0[1] + h * 1.3], [c0[0], Math.min.apply(null, ys) + h], [c0[0], Math.max.apply(null, ys) - h]].filter(function (p) { return inPoly(p, q.pts); }), w, h); if (!c) return; g.lineWidth = au * 0.12; g.strokeStyle = bgDark() ? 'rgba(33,40,48,.85)' : 'rgba(255,255,255,.85)'; g.strokeText(q.name, c[0], c[1]); g.fillStyle = bgDark() ? '#9aa3ad' : '#868b82'; g.fillText(q.name, c[0], c[1]); }); } finally { STRICT = false; } g.restore(); }
  function redraw() {
    var cv = $('jjeCv'); if (!cv || !cv.width) return; var g = cv.getContext('2d'); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, cv.width, cv.height); g.setTransform(K, 0, 0, K, -SX * K, -SY * K);
    var u = U(); paint(g); hiDraw(g, u);
    if (draft && draft.t === '_row') rowPts(draft).forEach(function (p) { drawOne(g, { t: 'wk', k: draft.k, st: draft.st, f: 'p', x: p[0], y: p[1], dia: wk.dia, at: wk.at, rot: (draft.k === 'wc' || draft.k === 'bs') ? autoRot(p[0], p[1]) : 0 }, u); }); else if (draft) drawOne(g, draft, u);
    if (poly) { drawOne(g, poly, u); g.save(); g.fillStyle = '#fff'; g.strokeStyle = '#1d5fd0'; g.lineWidth = Math.max(1.5, u / 9); poly.pts.forEach(function (p, i) { g.beginPath(); g.arc(p[0], p[1], u * (i ? 0.2 : 0.34), 0, Math.PI * 2); g.fill(); g.stroke(); }); g.restore(); }
    if (scaleP1) { g.save(); g.fillStyle = '#1d5fd0'; g.beginPath(); g.arc(scaleP1[0], scaleP1[1], u * 0.26, 0, Math.PI * 2); g.fill(); g.restore(); }
    lenDraw(g, u); lenUI();
    var s = shapes[sel]; if (s && tool === 'select') { g.save(); g.strokeStyle = '#1d5fd0'; g.fillStyle = '#fff'; g.lineWidth = Math.max(1.2, u / 12); var hs = Math.max(u * 0.2, 5 / V.z), box = function (p) { g.beginPath(); g.rect(p[0] - hs, p[1] - hs, hs * 2, hs * 2); g.fill(); g.stroke(); };
      if (s.pts && s.t !== 'pen') { g.setLineDash([u * 0.3, u * 0.2]); pathOf(g, s.pts, s.t === 'room' || s.t === 'poly' || s.f === 'a'); g.stroke(); g.setLineDash([]); (s.loop ? [] : s.pts).forEach(box); }
      else if ('x1' in s) { box([s.x1, s.y1]); box([s.x2, s.y2]); } else if (s.pts) { var xs = s.pts.map(function (p) { return p[0]; }), ys = s.pts.map(function (p) { return p[1]; }); g.setLineDash([u * 0.3, u * 0.2]); g.strokeRect(Math.min.apply(null, xs) - hs, Math.min.apply(null, ys) - hs, Math.max.apply(null, xs) - Math.min.apply(null, xs) + hs * 2, Math.max.apply(null, ys) - Math.min.apply(null, ys) + hs * 2); }
      else { g.setLineDash([u * 0.3, u * 0.2]); g.beginPath(); g.arc(s.x, s.y, (s.r || u * 0.62) + u * 0.5, 0, Math.PI * 2); g.stroke(); } g.restore(); }
    scaleInfo();
  }

  // ── 오른쪽 판: 작업지시 · 측정 · 도면
  function sideDraw() {
    var tb = $('jjeTabs'); if (!tb) return; var opened = $('jjeRoot').classList.contains('side-open');
    tb.innerHTML = [['pick', '공사 고르기'], ['work', '직접 놓기'], ['take', '물량'], ['meas', '측정'], ['info', '도면']].map(function (p) { return '<button type="button" class="' + (pane === p[0] ? 'on' : '') + '" data-a="pane" data-v="' + p[0] + '">' + p[1] + '</button>'; }).join('') + '<button type="button" class="fold" data-a="fold" aria-label="' + (opened ? '접기' : '펴기') + '">' + (opened ? '접기' : '펴기') + '</button>';
    $('jjePanePick').classList.toggle('on', pane === 'pick'); $('jjePaneWork').classList.toggle('on', pane === 'work'); $('jjePaneTake').classList.toggle('on', pane === 'take'); $('jjePaneMeas').classList.toggle('on', pane === 'meas'); $('jjePaneInfo').classList.toggle('on', pane === 'info');
    if (pane === 'pick') { pickDraw(); return; }
    if (pane === 'take') { takeDraw(); return; }
    if (pane === 'meas') { $('jjePaneMeas').innerHTML = '<div class="jje-h">척도</div><div class="jje-chips"><button type="button" class="jje-chip" data-a="scaleArea">전용면적으로 척도 맞추기</button><button type="button" class="jje-chip" data-a="tool" data-v="scale">두 점으로 척도 잡기</button></div><div class="jje-h">재기</div><div class="jje-chips"><button type="button" class="jje-chip" data-a="tool" data-v="dim">길이 재기</button><button type="button" class="jje-chip" data-a="tool" data-v="wall">벽 사이 재기</button><button type="button" class="jje-chip" data-a="measShow">공간별 넓이·수량 보기</button><button type="button" class="jje-chip ' + (allLen ? 'on' : '') + '" data-a="allLen">모든 방 벽 길이 보기</button><button type="button" class="jje-chip" data-a="unit" title="화면 치수 단위 바꾸기 (작업지시서·파일은 늘 mm)">화면 치수 단위: ' + unitU + '</button></div><div id="jjeMeas" style="margin-top:12px;font-size:15px;line-height:1.7"></div>' +
      '<p class="jje-p">길이 재기는 두 점을 끌면 길이(mm)가 적힙니다. 벽 모서리 가까이에서는 모서리에 붙습니다. 벽 사이 재기는 방 안쪽을 누르면 좌우·위아래 벽 사이를 한 번에 잽니다. 도면의 치수는 어림값이며 현장 실측으로 확정합니다.</p>'; return; }
    if (pane === 'info') { $('jjePaneInfo').innerHTML = '<div class="jje-h">도면 이름</div><input type="text" id="jjeName" maxlength="30" value="' + esc(planName) + '" placeholder="예: 우리 집 84㎡">' +
      '<div class="jje-h">내보내기</div><div class="jje-chips"><button type="button" class="jje-chip" data-a="sheet">작업지시서</button><button type="button" class="jje-chip" data-a="styled">집지니 도면 그림 저장</button><button type="button" class="jje-chip" data-a="png">지금 화면 그대로 그림 저장</button><button type="button" class="jje-chip" data-a="v3d">입체로 보기</button></div><div class="jje-h">파일로 저장</div><div class="jje-chips"><button type="button" class="jje-chip" data-a="cadfile" data-v="dwg" title="오토캐드에서 바로 여는 오토캐드 고유 형식(2018 판). 벽·문·창·방이 층과 기호로 나뉘어 있습니다">오토캐드 파일 (.dwg)</button><button type="button" class="jje-chip" data-a="cadfile" data-v="dxf" title="어느 캐드 프로그램에서나 열리는 교환용 파일">캐드 교환 파일 (.dxf)</button><button type="button" class="jje-chip" data-a="imgfile" data-v="pdf" title="A3 한 장, 인쇄용">피디에프 (.pdf)</button><button type="button" class="jje-chip" data-a="imgfile" data-v="jpg" title="문자·메신저로 보내기 좋은 사진 파일">사진 파일 (.jpg)</button></div>' +
      '<div class="jje-h">정리</div><div class="jje-chips"><button type="button" class="jje-chip" data-a="clear">작업 기호·표시 모두 지우기</button><button type="button" class="jje-chip" data-a="restart" style="color:#b4232a">다른 도면으로 처음부터</button></div>' +
      '<p class="jje-p">도면과 표시는 이 기기(브라우저)에만 저장됩니다. 서버로 보내지 않습니다.</p>'; return; }
    if (tool === 'guide') { $('jjePaneWork').innerHTML = '<div id="jjeProp"></div>' + guidePane(); propDraw(); return; }
    var syms = Object.keys(SYMS).filter(function (k) { return SYMS[k][0] === wk.trade; }), cur = SYMS[wk.k] || [], on = tool === 'wk', nX = on && cur[2] === 'p' ? gCross().length : 0;
    $('jjePaneWork').innerHTML = '<div id="jjeProp"></div>' +
      '<div class="jje-h">공종 — 공사 순서</div><div class="jje-chips">' + TRADES.map(function (t, i) { return '<button type="button" class="jje-chip ' + (wk.trade === t[0] ? 'on' : '') + (hide[t[0]] ? ' off' : '') + '" data-a="trade" data-v="' + t[0] + '"><i style="background:' + t[1] + '"></i>' + (i + 1) + ' ' + t[0] + '</button>'; }).join('') + '</div>' +
      soloChips() + '<label class="jje-ck" style="margin-top:6px"><input type="checkbox" id="jjeFocus"' + (focusOn ? ' checked' : '') + '><span>놓는 동안 고른 공종만 진하게 보기</span></label>' +
      '<div class="jje-h">기호 — 고른 뒤 도면에 놓습니다</div><div class="jje-grid">' + syms.map(function (k) { return '<button type="button" class="jje-sym ' + (on && wk.k === k ? 'on' : '') + '" data-a="sym" data-v="' + k + '"><canvas width="80" height="80" data-ic="' + k + '"></canvas><span>' + SYMS[k][1] + '</span></button>'; }).join('') + '</div>' +
      '<div class="jje-h">구분</div><div class="jje-chips">' + ST.map(function (s) { return '<button type="button" class="jje-chip ' + (wk.st === s[0] ? 'on' : '') + '" data-a="st" data-v="' + s[0] + '">' + s[1] + '</button>'; }).join('') + '</div>' +
      (on && cur[2] === 'p' ? '<div class="jje-row"><label style="width:auto">끌어서 한 줄에</label><input type="number" id="jjeRow" min="1" max="40" value="' + wk.row + '" style="width:76px"><span style="font-size:14.5px;color:#6B6B6B">개 고르게 놓기</span></div>' : '') +
      (on && wk.k === 'core' ? '<div class="jje-h">타공 지름 (mm)</div><div class="jje-chips">' + [50, 65, 75, 100, 125, 150, 200].map(function (d) { return chipB('cdia', d, wk.dia === d, 'Ø' + d); }).join('') + '</div><div class="jje-row"><label style="width:auto">직접 넣기</label><input type="number" id="jjeDia" min="50" max="200" step="5" value="' + wk.dia + '" style="width:90px"><span style="font-size:14.5px;color:#6B6B6B">50~200</span></div><div class="jje-h">타공할 곳</div><div class="jje-chips">' + ['천장', '벽', '바닥'].map(function (t) { return chipB('cat', t, wk.at === t, t); }).join('') + '</div>' : '') +
      (on && MAP && Array.isArray(REQ[wk.k]) && REQ[wk.k].length > 1 ? '<div class="jje-h">의뢰서 항목</div><div class="jje-chips">' + REQ[wk.k].map(function (key, i) { return chipB('rq', key, (rqPick[wk.k] || REQ[wk.k][0]) === key, reqLabel(key)); }).join('') + '</div>' : '') +
      (on ? methPane() : '') +
      (nX ? '<div class="jje-chips" style="margin-top:8px"><button type="button" class="jje-chip" data-a="gFill">기준선이 만나는 곳마다 놓기 (' + nX + '곳)</button></div>' : '') +
      (on && cur[2] === 'a' ? '<div class="jje-chips" style="margin-top:8px"><button type="button" class="jje-chip ' + (wk.whole ? 'on' : '') + '" data-a="whole" data-v="1">공간 통째로</button><button type="button" class="jje-chip ' + (!wk.whole ? 'on' : '') + '" data-a="whole" data-v="0">직접 그리기</button></div>' : '') +
      (on && cur[2] === 'l' ? '<p class="jje-p">벽을 따라 끌어서 긋습니다. 거의 가로·세로이면 반듯하게 맞춥니다.' + (LOOPK.test(wk.k) ? ' 방 안쪽을 한 번 누르면 그 방 둘레 전체에 들어갑니다.' : '') + '</p>' : '') +
      '<div class="jje-h">수량표</div><div id="jjeQty"></div>' +
      '<div class="jje-chips" style="margin-top:12px"><button type="button" class="jje-chip on" data-a="sheet">작업지시서 보기</button><button type="button" class="jje-chip" data-a="copy">글로 복사</button><button type="button" class="jje-chip" data-a="layers">겹쳐 보기</button></div>' +
      '<p class="jje-p">「선택」으로 누르면 옮기기·고치기·지우기를 할 수 있습니다. 방을 누르면 방 이름을 바로 고칩니다. 두 손가락을 벌리거나 마우스 바퀴로 확대합니다.</p>';
    Array.prototype.forEach.call($('jjePaneWork').querySelectorAll('canvas[data-ic]'), function (c) { icon(c, c.getAttribute('data-ic'), wk.st); });
    propDraw(); qtyDraw();
  }
  // 기호 단추·범례에 넣는 작은 그림
  function icon(c, k, st) { var g = c.getContext('2d'), S = SYMS[k], col = st === 'keep' ? '#7b7f86' : st === 'remove' ? '#b4232a' : tradeColor(S[0]), s = c.width; g.clearRect(0, 0, s, s); g.strokeStyle = col; g.fillStyle = col; g.lineWidth = s / 26; g.lineCap = 'round';
    if (S[2] === 'p') { g._dash = st === 'move' ? [s * 0.06, s * 0.05] : null; symDraw(g, k, s / 2, s / 2 + (k === 'sw' ? s * 0.08 : k === 'wt' ? s * 0.08 : 0), s * 0.25, 0, 'rgba(255,255,255,0)'); g._dash = null; if (st === 'remove' && k !== 'dmP') { g.lineWidth = s / 18; g.beginPath(); g.moveTo(s * 0.2, s * 0.2); g.lineTo(s * 0.8, s * 0.8); g.moveTo(s * 0.8, s * 0.2); g.lineTo(s * 0.2, s * 0.8); g.stroke(); } }
    else { var u = s / 2.6, q = S[2] === 'l' ? { t: 'wk', k: k, st: st === 'remove' ? 'remove' : 'new', f: 'l', pts: [[s * 0.12, s * 0.5], [s * 0.88, s * 0.5]] } : { t: 'wk', k: k, st: st === 'remove' ? 'remove' : 'new', f: 'a', pts: [[s * 0.16, s * 0.2], [s * 0.84, s * 0.2], [s * 0.84, s * 0.8], [s * 0.16, s * 0.8]] }, keep = [OBS]; OBS = []; iconMode = true; try { drawWk(g, q, u, 0, 0); } finally { iconMode = false; } OBS = keep[0]; } }
  var iconMode = false, label0 = label; label = function () { if (iconMode || mute) return [0, 0]; return label0.apply(null, arguments); };
  // ── 싱크대 설계: 그린 싱크대 줄(꺾인 곳마다 한 벽)을 mm 로 바꿔 kitchen_plan.js 에 넘긴다. 깊이 방향은 그 공간 안쪽
  function kitGeo(s) { var mm = mmpp(); if (!mm || !s.pts || s.pts.length < 2) return null; var rm = shapeRoom(s), C = rm ? centroid(rm.pts) : centroid(s.pts), out = [];
    for (var i = 0; i + 1 < s.pts.length; i++) { var a = s.pts[i], b = s.pts[i + 1], L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L * mm < 300) continue; var ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, nx = -uy, ny = ux, mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
      if ((C[0] - mx) * nx + (C[1] - my) * ny < 0) { nx = -nx; ny = -ny; } out.push({ x: a[0] * mm, y: a[1] * mm, ux: ux, uy: uy, nx: nx, ny: ny, len: Math.round(L * mm / 10) * 10 }); }
    return out.length ? out : null; }
  function kitLayout(s) { var g = kitGeo(s); if (!g || !root.JJKitchen) return null; var o = {}; Object.keys(s.kp || {}).forEach(function (k) { o[k] = s.kp[k]; }); o.ceil = ceilH; return { L: root.JJKitchen.layout(g, o), g: g }; }
  function kitPane(s) { if (!root.JJKitchen || !root.JJStd) { kitLoad(function () { if (shapes[sel] === s) propDraw(); }); return '<p class="jje-p">싱크대 설계 불러오는 중…</p>'; }
    var g = kitGeo(s); if (!g) return '<div class="jje-h" style="margin-top:12px">싱크대 설계</div><p class="jje-p">' + (mmpp() ? '벽을 따라 30cm 넘게 그려 주세요.' : '척도가 없어 길이를 잴 수 없습니다. 「측정」에서 척도를 잡아 주세요.') + '</p>';
    var kp = s.kp || {}, D = root.JJKitchen.DEF, v = function (k) { return kp[k] != null && kp[k] !== '' ? kp[k] : D[k]; }, sel2 = function (k, lb, opts) { return '<div class="jje-row jje-mrow"><label>' + lb + '</label><select data-kp="' + k + '">' + opts.map(function (x) { return '<option value="' + x[0] + '"' + (String(v(k)) === String(x[0]) ? ' selected' : '') + '>' + x[1] + '</option>'; }).join('') + '</select></div>'; },
      walls = [[-1, '자동(가장 긴 벽)']].concat(g.map(function (r, i) { return [i, (i + 1) + '번 벽 ' + r.len.toLocaleString('ko-KR')]; })), at = [[15, '왼쪽 끝 쪽'], [35, '왼쪽'], [50, '가운데'], [65, '오른쪽'], [85, '오른쪽 끝 쪽']];
    var r = kitLayout(s), L = r && r.L, b = L && L.bom;
    return '<div class="jje-h" style="margin-top:12px">싱크대 설계 · ' + (g.length === 1 ? '일자' : g.length === 2 ? 'ㄱ자' : 'ㄷ자') + ' ' + g.map(function (x) { return x.len.toLocaleString('ko-KR'); }).join(' + ') + 'mm</div>' +
      sel2('sinkR', '개수대 벽', walls) + sel2('sinkAt', '개수대 자리', at) + sel2('cookR', '쿡탑 벽', [[-1, '자동']].concat(walls.slice(1))) + sel2('cookAt', '쿡탑 자리', at) +
      sel2('fr', '냉장고', [['auto', '자동'], ['start', '1번 벽 앞'], ['end', g.length + '번 벽 끝'], ['none', '따로 둠']]) + sel2('frW', '냉장고 폭', [[700, '700 (일반)'], [900, '900 (양문)'], [1200, '1200 (김치냉장고와 같이)']]) + sel2('tall', '키큰장', [[0, '없음'], [1, '1개'], [2, '2개']]) +
      sel2('dw', '식기세척기', [[1, '넣음'], [0, '안 넣음']]) + sel2('up', '상부장', [[1, '넣음'], [0, '안 넣음']]) + sel2('upSink', '개수대 위', [[1, '상부장'], [0, '비움(창)']]) +
      sel2('grade', '등급', [['a', '실속(사제 · PET 문짝)'], ['b', '중간(브랜드 보급형 수준)'], ['c', '고급(브랜드 상위 · 도장)']]) + sel2('top', '상판', [['solid', '인조대리석'], ['quartz', '엔지니어드스톤'], ['ceramic', '세라믹']]) +
      (L ? L.warn.map(function (t) { return '<p class="jje-p" style="color:#8a4b0f;margin-top:6px">확인: ' + esc(t) + '</p>'; }).join('') + (L.info || []).map(function (t) { return '<p class="jje-p" style="margin-top:6px">' + esc(t) + '</p>'; }).join('') + (root.JJKitchen.cost(L) ? '<p class="jje-p" style="margin-top:8px;font-size:15px;color:#1F5E2E;font-weight:600">어림 약 ' + Math.round(root.JJKitchen.cost(L).total / 10000).toLocaleString('ko-KR') + '만 원 <span style="font-weight:400;color:#6B7067;font-size:12px">부가세 10% 별도</span></p>' : '') + '<p class="jje-p" style="margin-top:8px">하부 ' + L.base.filter(function (m) { return m.t !== 'filler'; }).length + '칸 · 상부 ' + L.upper.length + '칸 · 상판 ' + b.상판_m + 'm · 문짝 ' + b.문짝 + ' · 서랍 ' + b.서랍 + '</p>' : '') +
      '<div class="jje-chips" style="margin-top:8px"><button type="button" class="jje-chip on" data-a="kitSheet">설계도·발주 수량 보기</button></div>'; }
  function kitSheet() { var s = shapes[sel]; if (!s) return; if (!root.JJMark) { noMark(); MK().catch(function () {}); return; } kitLoad(function () { var r = kitLayout(s); if (!r) { toast('척도와 싱크대 줄이 있어야 합니다.'); return; } var w = root.open('', '_blank'); if (!w) { toast('새 창이 막혔습니다. 팝업을 허용해 주세요.'); return; } w.document.open(); w.document.write(root.JJKitchen.sheet(r.L, r.g, { name: planName, date: new Date().toISOString().slice(0, 10) })); w.document.close(); }); }
  function propDraw(focusName) {
    var el = $('jjeProp'); if (!el) return; var s = shapes[sel]; if (!s) { el.innerHTML = ''; return; }
    var row = function (lb, html) { return '<div class="jje-row"><label>' + lb + '</label>' + html + '</div>'; }, inp = function (key, v, ph, type) { return '<input ' + (type ? 'type="' + type + '" ' : 'type="text" ') + 'data-p="' + key + '" value="' + esc(v == null ? '' : v) + '" placeholder="' + (ph || '') + '">'; }, title = '', body = '';
    if (s.t === 'room') { title = '공간 이름 고치기'; body = row('이름', inp('name', s.name)) + '<div class="jje-chips" style="margin-top:8px">' + ['거실', '안방', '방2', '방3', '주방', '욕실1', '욕실2', '현관', '발코니', '드레스룸', '다용도실'].map(function (n) { return '<button type="button" class="jje-chip" data-a="rname" data-v="' + n + '">' + n + '</button>'; }).join('') + '</div>'; }
    else if (s.t === 'win' || s.t === 'door') { title = s.t === 'win' ? '창' : '문'; body = row('이름', inp('name', s.name, s.t === 'win' ? '거실 큰 창' : '안방문')) + row('높이', inp('h', s.h, 'mm', 'number')) + (s.t === 'door' ? '<div class="jje-chips" style="margin-top:8px"><button type="button" class="jje-chip" data-a="flip">여는 쪽 바꾸기</button><button type="button" class="jje-chip" data-a="swap">경첩 쪽 바꾸기</button></div>' : ''); }
    else if (s.t === 'wk') { var S = SYMS[s.k] || ['', '표시']; title = S[0] + ' · ' + S[1]; body = '<div class="jje-chips" style="margin-top:8px">' + ST.map(function (x) { return '<button type="button" class="jje-chip ' + ((s.st || 'new') === x[0] ? 'on' : '') + '" data-a="pst" data-v="' + x[0] + '">' + x[1] + '</button>'; }).join('') + '<button type="button" class="jje-chip ' + (s.opt ? 'on' : '') + '" data-a="popt" title="기본 견적에 안 들어가는 선택 공사(별도 견적) — 도면에 주황 점선, 지시서·수량표에 따로">선택 공사</button></div>' + row('메모', inp('note', s.note, '예: 3구 · 바닥에서 300')) + (s.f === 'p' ? '<div class="jje-chips" style="margin-top:8px"><button type="button" class="jje-chip" data-a="rot" data-v="90">방향 돌리기 ↻</button><button type="button" class="jje-chip" data-a="rot" data-v="-90">반대로 ↺</button><button type="button" class="jje-chip" data-a="rot" data-v="45">45° 씩</button></div>' : '') +
      (function () { if (!MAP) return ''; var cs = reqCandsOf(s), cur = reqKey(s), it = MAP.items[cur], o = ''; if (cs.length > 1) o += '<div class="jje-h" style="margin-top:12px">의뢰서 항목</div><div class="jje-chips">' + cs.map(function (key) { return chipB('prq', key, cur === key, reqLabel(key)); }).join('') + '</div>'; else if (cur) o += '<p class="jje-p">의뢰서 항목: ' + esc(reqLabel(cur)) + '</p>';
        if (s.f === 'l' && it && it.measure === '면적') o += row('높이', inp('hm', s.hm || '', '비우면 ' + (s.k === 'tileW' ? '주방 800 · 그 밖 천장 높이' : '천장 높이'), 'number')); return o; })() +
      (function () { var key = reqKey(s), os = mOpts(s.k, key), o = '', row2 = function (lb, html) { return '<div class="jje-row jje-mrow"><label>' + lb + '</label>' + html + '</div>'; };
        if (os.length) o += '<div class="jje-h" style="margin-top:12px">공법 — 이 자리만</div>' + os.map(function (x) { return mSel('data-pm', x[0], x, mVal(s, x, key)); }).join('');
        if (s.k === 'zen') o += row2('높이 mm', inp('hm', s.hm || '', '비우면 1000', 'number')) + row2('폭 mm', inp('wm', s.wm || '', '비우면 150', 'number'));
        else if (s.k === 'wp') o += row2('벽 올림 mm', inp('hm', s.hm || '', '비우면 1200', 'number'));
        else if (s.k === 'edge') o += row2('높이 mm', inp('hm', s.hm || '', '비우면 천장 높이', 'number'));
        else if (s.k === 'ins') o += row2('두께 T', inp('tk', s.tk || '', '비우면 이보드 23 · 압출 50', 'number'));
        mWarn(s).forEach(function (t) { o += '<p class="jje-p" style="color:#b4232a;margin-top:8px">확인: ' + esc(t) + '</p>'; });
        return o; })() +
      (s.k === 'sink' && s.f === 'l' ? kitPane(s) : '') +
      (s.k === 'core' ? row('지름', inp('dia', s.dia || 100, '50~200', 'number')) + '<div class="jje-chips" style="margin-top:8px">' + [50, 75, 100, 125, 150, 200].map(function (d) { return chipB('pdia', d, (s.dia || 100) === d, 'Ø' + d); }).join('') + '</div><div class="jje-chips" style="margin-top:8px">' + ['천장', '벽', '바닥'].map(function (t) { return chipB('pat', t, (s.at || '벽') === t, t); }).join('') + '</div>' : ''); }
    else if (s.t === 'guide') { var gv = s.o === 'v', sg = spanAt(s.x, s.y), gm = mmpp(), gA = sg ? (gv ? sg.L : sg.T) : null, gB = sg ? (gv ? sg.R : sg.B) : null, pv = gv ? s.x : s.y, grow = function (lb, key, px) { return '<div class="jje-row"><label style="width:104px">' + lb + '</label>' + inp(key, Math.round(px * gm / 10) * 10, 'mm', 'number') + '</div>'; }; title = '기준선 · ' + (gv ? '세로' : '가로');
      body = '<div class="jje-chips" style="margin-top:8px">' + gColChips('pgC', s.c || '#d11a2a') + '</div>' + (gm && gA != null && gB != null ? grow(gv ? '왼쪽 벽에서' : '위쪽 벽에서', 'gA', pv - gA) + grow(gv ? '오른쪽 벽에서' : '아래쪽 벽에서', 'gB', gB - pv) + '<p class="jje-p">숫자(mm)를 고치면 줄이 그 자리로 옮겨집니다.</p>' : '<p class="jje-p">' + (gm ? '방 안에 놓인 기준선만 벽에서 띄운 거리를 맞출 수 있습니다.' : '척도가 없어 거리를 맞출 수 없습니다. 「측정」에서 척도를 잡아 주세요.') + '</p>'); }
    else if (s.t === 'text') { title = '글자'; body = row('글자', inp('s', s.s)); }
    else if (s.t === 'dim') { title = '치수'; var mm = mmpp(); body = '<div style="font-size:16px;margin-top:6px">' + (mm ? (cmOn() ? fmtL(Math.hypot(s.x2 - s.x1, s.y2 - s.y1) * mm) + ' cm (' : '') + Math.round(Math.hypot(s.x2 - s.x1, s.y2 - s.y1) * mm).toLocaleString('ko-KR') + ' mm' + (cmOn() ? ')' : '') : '척도 없음') + '</div>'; }
    else if (s.t === 'scale') { title = '척도'; body = row('길이', inp('mm', s.mm, 'mm', 'number')); }
    else title = '표시';
    el.innerHTML = '<div class="jje-card"><div style="display:flex;align-items:center;gap:6px"><b style="flex:1;font-size:15.5px">' + esc(title) + '</b><button type="button" class="jje-chip" data-a="dup">복제</button><button type="button" class="jje-chip" data-a="del" style="color:#b4232a">지우기</button></div>' + body + '</div>';
    if (focusName && root.innerWidth > 860) setTimeout(function () { var i = el.querySelector('[data-p=name]'); if (i) { try { i.focus(); i.select(); } catch (e) {} } }, 40);
  }
  function propSet(key, v) { var s = shapes[sel]; if (!s) return;
    if (key === 'gA' || key === 'gB') { var sg = spanAt(s.x, s.y), gm = mmpp(), n0 = Number(v), gv = s.o === 'v'; if (!sg || !gm || v === '' || !(n0 >= 0)) return; var A = gv ? sg.L : sg.T, B = gv ? sg.R : sg.B; if (A == null || B == null) return; var np = key === 'gA' ? A + n0 / gm : B - n0 / gm; if (np <= A || np >= B) return; if (gv) s.x = R2(np); else s.y = R2(np); var ot = EL.querySelector('[data-p=' + (key === 'gA' ? 'gB' : 'gA') + ']'); if (ot) ot.value = Math.round((key === 'gA' ? B - np : np - A) * gm / 10) * 10; redraw(); saveSoon(); return; }
    if (key === 'dia') { var dn = Math.round(Number(v)); if (dn >= 50 && dn <= 200) { s.dia = dn; redraw(); qtyDraw(); saveSoon(); } return; }
    if (key === 'hm' || key === 'wm' || key === 'tk') { var hv = Number(v); if (hv > 0) s[key] = hv; else delete s[key]; redraw(); qtyDraw(); if (pane === 'take') takeDraw(); saveSoon(); return; }
    if (key === 'h' || key === 'mm') { var n = Number(v); if (n > 0) s[key] = n; if (key === 'mm') { baseOk = false; shapes.forEach(function (q) { delete q.a0; }); } } else if (key === 'name') { s.name = String(v).trim().slice(0, 16) || s.name; if (s.t === 'room') s.kind = kindOf(s.name); } else s[key] = String(v).slice(0, 60); redraw(); qtyDraw(); if (s.t === 'room' || s.t === 'win' || key === 'mm') bgSoon(); saveSoon(); }

  // ── 수량표·작업지시서
  function workRows() {
    var mm = mmpp(), N = numbering(), out = [], byNo = {};
    shapes.forEach(function (q, i) { if (q.t !== 'wk') return; var S = SYMS[q.k] || ['표시', '표시', q.f, '?'], cx, cy, qty = 1, unit = '개', c0;
      if (q.f === 'p') { cx = q.x; cy = q.y; } else if (q.f === 'l') { cx = (q.pts[0][0] + q.pts[q.pts.length - 1][0]) / 2; cy = (q.pts[0][1] + q.pts[q.pts.length - 1][1]) / 2; if (q.loop) { c0 = centroid(q.pts.slice(0, -1)); cx = c0[0]; cy = c0[1]; } qty = mm ? R2(lineLen(q.pts) * mm / 1000) : 0; unit = 'm'; }
      else { c0 = centroid(q.pts); cx = c0[0]; cy = c0[1]; qty = mm ? R2(pxArea(q.pts) * mm * mm / 1e6) : 0; unit = '㎡'; }
      var room = roomAt(cx, cy); if (!room) { var bd = U() * 3; rooms().forEach(function (r) { var d = polyD(cx, cy, r.pts, true); if (d < bd) { bd = d; room = r; } }); }
      var st = q.st || 'new', row = { i: i, no: N.nos[i], trade: S[0], cat: catOf(q.k), k: q.k, f: q.f, label: q.k === 'core' ? '타공 Ø' + (q.dia || 100) + ' ' + (q.at || '벽') : S[1], st: st, stLabel: (q.opt ? '선택 공사 · ' : '') + ST.filter(function (x) { return x[0] === st; })[0][1], room: room ? room.name : '', qty: qty, unit: unit, n: 1, note: [mText(q), (function () { if (!mm) return ''; var hh; if (q.f === 'l' && /^(tileW|wallN|art|ins)$/.test(q.k)) { hh = q.hm || (q.k === 'tileW' && room && (room.kind || kindOf(room.name)) === '주방' ? 800 : ceilH); return '높이 ' + hh.toLocaleString('ko-KR') + ' · ' + R2(qty * hh / 1000) + '㎡'; } if (q.k === 'edge') return '높이 ' + (q.hm || ceilH).toLocaleString('ko-KR'); return ''; })(), q.note || ''].filter(Boolean).join(' — '), P: q.f === 'p' ? [[q.x, q.y]] : null };
      if (byNo[row.no]) { var b = byNo[row.no]; b.qty = R2(b.qty + qty); b.n++; if (b.P && row.P) b.P.push(row.P[0]); if (row.note && b.note.indexOf(row.note) < 0) b.note += (b.note ? ', ' : '') + row.note; if (row.room && b.room.split('·').indexOf(row.room) < 0) b.room += (b.room ? '·' : '') + row.room; return; }
      byNo[row.no] = row; out.push(row); });
    out.forEach(function (r) { if (!mm || !r.P || r.P.length < 2) return; var a = r.P[0], z = r.P[r.P.length - 1], d = Math.hypot(z[0] - a[0], z[1] - a[1]) / (r.P.length - 1) * mm; if (d > 50) r.note = [r.note, '간격 ' + (Math.round(d / 10) * 10).toLocaleString('ko-KR') + 'mm'].filter(Boolean).join(' — '); });
    out.sort(function (a, b) { return a.no - b.no; }); return out;
  }
  function workSum(rows) { var m = {}, order = []; rows.forEach(function (r) { var key = r.trade + '|' + r.label + '|' + r.stLabel + '|' + r.unit; if (!m[key]) { m[key] = { trade: r.trade, cat: r.cat, k: r.k, label: r.label, st: r.st, stLabel: r.stLabel, unit: r.unit, qty: 0, n: 0 }; order.push(key); } m[key].qty += r.qty; m[key].n += r.n; }); return order.map(function (k) { m[k].qty = R2(m[k].qty); return m[k]; }); }
  function qtyTx(s) { return s.unit === '개' ? s.qty + '개' : (s.qty ? s.qty + s.unit : s.n + '곳'); }
  function qtyDraw() {
    var el = $('jjeQty'); if (!el) return; var sum = workSum(workRows());
    if (!sum.length) { el.innerHTML = '<p class="jje-p" style="margin:0">아직 놓은 기호가 없습니다. 위에서 공종과 기호를 골라 도면에 놓으면 여기에 개수·길이·면적이 모입니다.</p>'; return; }
    var h = '<table class="jje-qty">'; TRADES.forEach(function (t) { var L = sum.filter(function (s) { return s.trade === t[0]; }); if (!L.length) return; h += '<tr class="tr"><td colspan="2"><i style="display:inline-block;width:4px;height:13px;vertical-align:-2px;margin-right:7px;background:' + t[1] + '"></i>' + t[0] + '</td></tr>'; L.forEach(function (s) { h += '<tr><td>' + esc(s.label) + (s.stLabel !== '신설' ? ' <span style="color:#6B6B6B">' + s.stLabel + '</span>' : '') + '</td><td>' + qtyTx(s) + '</td></tr>'; }); });
    el.innerHTML = h + '</table>' + (mmpp() ? '' : '<p class="jje-p" style="color:#b4232a">척도가 없어 길이·면적은 비어 있습니다. 「측정」에서 척도를 잡아 주세요.</p>');
  }
  function today() { var d = new Date(); return d.getFullYear() + '. ' + (d.getMonth() + 1) + '. ' + d.getDate() + '.'; }
  // 2026-11-14 대표 「같은 내용 반복은 통합해서 — 10~58 매입등 이런 식으로」: 지시 목록에서 같은 방·같은 항목·같은 구분·같은 지시가 번호로 이어지면 한 줄로 묶는다(개수 기호만). 도면 번호는 그대로.
  function mergeRows(L) { var out = []; L.forEach(function (r) { var p = out[out.length - 1];
      if (p && r.unit === '개' && p.unit === '개' && p.room === r.room && p.label === r.label && p.st === r.st && p.note === r.note && Number(r.no) === Number(p.noEnd || p.no) + 1) { p.noEnd = r.no; p.n += r.n; }
      else out.push(Object.assign({}, r)); }); return out; }
  function rowQty(r) { return r.unit === '개' ? r.n + '개' : (r.qty ? r.qty + r.unit : ''); }
  // 지시서에 넣을 공종: null = 전체 · 숫자 = 한 공종 · 배열 = 고른 공종들 (2026-11-11 켜고 끄는 단추)
  function ciHas(ci, c) { return ci == null || (Array.isArray(ci) ? ci.indexOf(c) >= 0 : ci === c); }
  function ciName(ci, sep) { return ci == null ? '전체 공종' : (Array.isArray(ci) ? ci : [ci]).map(function (i) { return CATS[i][0] + ' ' + CATS[i][1]; }).join(sep || ' · '); }
  function workText(ci) {
    var rows = workRows().filter(function (r) { return ciHas(ci, r.cat); }), L = ['[집지니 CAD 작업지시] ' + ciName(ci) + ' — ' + planName], last = -1;
    rows.forEach(function (r) { if (r.cat !== last) { last = r.cat; L.push(''); L.push('■ ' + CATS[r.cat][0] + ' ' + CATS[r.cat][1]); } L.push(r.no + '. ' + (r.room ? r.room + ' ' : '') + r.label + ' ' + r.stLabel + ' ' + rowQty(r) + (r.note ? ' — ' + r.note : '')); });
    L.push(''); L.push('합계: ' + workSum(rows).map(function (s) { return s.label + (s.stLabel !== '신설' ? '(' + s.stLabel + ')' : '') + ' ' + qtyTx(s); }).join(' · ')); L.push('※ 번호는 도면의 번호와 같습니다. 치수·위치가 현장과 다르면 현장 기준으로 하되, 바꾸기 전에 먼저 알려 주세요.'); return L.join('\n');
  }
  function copyText(tx) { var done = function () { toast('글로 복사했습니다. 문자나 카카오톡에 붙여 넣으세요.'); }, fb = function () { var ta = doc.createElement('textarea'); ta.value = tx; ta.style.cssText = 'position:fixed;left:-9999px;top:0'; doc.body.appendChild(ta); ta.select(); try { doc.execCommand('copy'); done(); } catch (e) { toast('복사하지 못했습니다.'); } ta.remove(); };
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(tx).then(done, fb); else fb(); }
  // 지시서에 넣는 도면 그림: 집지니 도면 바탕 + 그 묶음의 기호(번호). 원본 그림은 쓰지 않는다.
  function sheetImage(ci, cb) { MK().then(function () { sheetImage1(ci, cb); }, function () { noMark(); cb('', 0, 0); }); }
  function sheetImage1(ci, cb) {
    var only = function (q) { return q.t !== 'wk' || ciHas(ci, catOf(q.k)); }, xs = [], ys = [], u = U();
    shapes.forEach(function (q) { if (!visible(q) && q.t !== 'room') return; if (q.t === 'wk' && !only(q)) return; if (q.t === 'scale') return; if (q.pts) q.pts.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); }); if ('x1' in q) { xs.push(q.x1, q.x2); ys.push(q.y1, q.y2); } if ('x' in q && q.t !== 'circle') { xs.push(q.x); ys.push(q.y); } });
    if (baseOk && base.외곽) base.외곽.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); });
    var B = bgSvg({ plain: true, noMark: true, noLabels: false, noDims: false, plainBg: 'light', cadBg: 'light' });
    if (B) { xs.push(B.x, B.x + B.w); ys.push(B.y, B.y + B.h); } var m = B ? 0 : D0 * 0.1, x0 = Math.min.apply(null, xs) - m, y0 = Math.min.apply(null, ys) - m, x1 = Math.max.apply(null, xs) + m, y1 = Math.max.apply(null, ys) + m, cw = 1900;
    // 공종 한 가지만 뽑을 때는 그 공종 기호가 놓인 방들만 크게 잡는다 — 욕실처럼 좁은 곳의 번호와 글자가 겹치지 않게 (2026-11-11)
    if (ci != null) { var fx = [], fy = [], add = function (P) { P.forEach(function (p) { fx.push(p[0]); fy.push(p[1]); }); }; shapes.forEach(function (q) { if (q.t !== 'wk' || !ciHas(ci, catOf(q.k)) || !visible(q)) return; if (q.pts) add(q.pts); else add([[q.x, q.y]]); var rm = shapeRoom(q); if (rm) add(rm.pts); });
      if (fx.length) { var pd = D0 * 0.09, a0 = Math.max(x0, Math.min.apply(null, fx) - pd), b0 = Math.max(y0, Math.min.apply(null, fy) - pd), a1 = Math.min(x1, Math.max.apply(null, fx) + pd), b1 = Math.min(y1, Math.max.apply(null, fy) + pd); if ((a1 - a0) * (b1 - b0) < (x1 - x0) * (y1 - y0) * 0.6 && a1 - a0 > D0 * 0.15 && b1 - b0 > D0 * 0.12) { if ((a1 - a0) < (b1 - b0) * 1.2) { var need = (b1 - b0) * 1.2 - (a1 - a0); a0 = Math.max(x0, a0 - need / 2); a1 = Math.min(x1, a1 + need / 2); } x0 = a0; y0 = b0; x1 = a1; y1 = b1; } } }
    var k = cw / (x1 - x0), c = doc.createElement('canvas'); c.width = cw; c.height = Math.round((y1 - y0) * k);
    var g = c.getContext('2d'), fin = function (img) { g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.setTransform(k, 0, 0, k, -x0 * k, -y0 * k); if (img) { try { g.drawImage(img, B.x, B.y, B.w, B.h); } catch (e) {} } var keepSel = sel, keepBg = bgOn; sheetMode = true; sel = -1; bgOn = !!img; try { paint(g, only, true); } finally { sheetMode = false; sel = keepSel; bgOn = keepBg; } g.setTransform(1, 0, 0, 1, 0, 0); if (STAMP) { g.font = '600 26px ' + FONT; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; var sw = g.measureText(STAMP).width; g.fillStyle = '#fff'; g.fillRect(14, c.height - 52, sw + 20, 40); g.fillStyle = '#1C1F1B'; g.fillText(STAMP, 24, c.height - 23); } root.JJMark.canvas(g, 0, 0, c.width, c.height); var url = ''; try { url = c.toDataURL('image/png'); } catch (e) { url = ''; } cb(url, c.width, c.height); };
    if (!B) { fin(null); return; } var s = B.svg.replace('fill="#f7f4ee"/>', 'fill="#ffffff"/>').replace('background:#f7f4ee', 'background:#ffffff');
    var im = new Image(); im.onload = function () { fin(im); }; im.onerror = function () { fin(null); }; im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(s);
  }
  function legendIcons(rows) { var seen = {}, out = []; rows.forEach(function (r) { if (seen[r.k]) return; seen[r.k] = 1; var c = doc.createElement('canvas'); c.width = 66; c.height = 66; icon(c, r.k, 'new'); var u = ''; try { u = c.toDataURL('image/png'); } catch (e) {} out.push({ k: r.k, label: (SYMS[r.k] || [0, r.label])[1], url: u }); }); return out; }
  // 2026-12-14 작업지시서 창 상태. 전에는 이름이 그리는 판 높이(SH)와 같아, 작업지시서를 한 번 열면 그 뒤로 도면을 누르는 자리 셈이 깨져 모든 도구가 엉뚱한 곳에 찍히거나 안 찍혔다
  var WOS = null;
  function sheet(ci, done) {
    var all = workRows(); if (!all.length) { toast('놓은 작업 기호가 없습니다. 「작업지시」에서 기호를 골라 도면에 놓아 주세요.'); return; }
    if (Array.isArray(ci)) { ci = ci.filter(function (i) { return all.some(function (r) { return r.cat === i; }); }).sort(function (a, b) { return a - b; }); if (!ci.length) ci = null; } else if (ci != null && !all.some(function (r) { return r.cat === ci; })) ci = null;
    var cats = CATS.map(function (c, i) { return i; }).filter(function (i) { return all.some(function (r) { return r.cat === i; }); }), rows = all.filter(function (r) { return ciHas(ci, r.cat); }), sum = workSum(rows), mm = mmpp(), notes = shapes.filter(function (q) { return q.t === 'text' && q.s; });
    var box = $('jjeSheet'); if (!box) { box = doc.createElement('div'); box.id = 'jjeSheet'; doc.body.appendChild(box); box.addEventListener('click', function (ev) { var b = ev.target.closest('[data-s]'); if (!b) return; var a = b.getAttribute('data-s'), v = b.getAttribute('data-v'); if (a === 'tab') { if (v === '') { sheet(null); return; } var now = WOS && WOS.ci != null ? (Array.isArray(WOS.ci) ? WOS.ci.slice() : [WOS.ci]) : [], n = Number(v), at = now.indexOf(n); if (at >= 0) now.splice(at, 1); else now.push(n); sheet(now.length ? now : null); } else if (a === 'close') { box.remove(); WOS = null; } else if (a === 'print') sheetPrint(); else if (a === 'printAll') sheetPrintAll(); else if (a === 'teaser') sheetTeaser(); else if (a === 'png') sheetPng(); else if (a === 'copy') copyText(workText(WOS ? WOS.ci : null)); }); }
    var ttl = ciName(ci); if (Array.isArray(ci) && ci.length === cats.length) { ci = null; ttl = ciName(null); }
    box.innerHTML = '<div class="jjs-bar"><button type="button" class="jje-b ' + (ci == null ? 'dark' : '') + '" data-s="tab" data-v="">전체</button>' + cats.map(function (i) { return '<button type="button" class="jje-b ' + (ci != null && ciHas(ci, i) ? 'dark' : '') + '" data-s="tab" data-v="' + i + '">' + CATS[i][1] + '</button>'; }).join('') + '<span class="sp"></span><button type="button" class="jje-b dark" data-s="print">인쇄</button>' + (cats.length > 1 ? '<button type="button" class="jje-b" data-s="printAll">공종별로 나눠 인쇄</button>' : '') + (cats.length > 1 ? '<button type="button" class="jje-b" data-s="teaser" title="지금 고른 공종만 보이고 나머지는 흐리게 — 계약 전 고객에게 보내는 견본">고객 맛보기 인쇄</button>' : '') + '<button type="button" class="jje-b" data-s="png">그림으로 저장</button><button type="button" class="jje-b" data-s="copy">글로 복사</button><button type="button" class="jje-b" data-s="close">닫기</button></div><div class="jjsheet" id="jjeSheetIn"><p style="padding:30px 0;text-align:center">집지니가 작업지시서를 만들고 있습니다…</p></div>';
    sheetImage(ci, function (url, iw, ih) {
      var lg = legendIcons(rows), h = '';
      if (ci == null && rows.length > 20 && cats.length > 1) h += '<p class="nop" style="margin:0 0 10px;font-size:14.5px;color:#b4232a">지시가 ' + rows.length + '건이라 한 장에서는 그림이 겹칩니다. 위의 공종 단추를 눌러 필요한 공종만 켜거나, 「공종별로 나눠 인쇄」로 공종마다 한 장씩 뽑으세요.</p>';
      h += '<div class="tb"><div class="ti"><h2>작업지시서</h2><div class="s">' + esc(planName) + ' · ' + esc(ttl) + (STAMP ? '<br>도면 ' + esc(STAMP) : '') + '</div></div><dl><dt>작성일</dt><dd>' + today() + '</dd><dt>공종</dt><dd>' + esc(ttl) + '</dd><dt>지시</dt><dd>' + rows.length + '건</dd><dt>도면</dt><dd>집지니 CAD · 축척 없음' + (mm ? ' (치수 단위 mm)' : '') + '</dd></dl></div>';
      if (url) h += '<img class="dw" src="' + url + '" alt="공사 계획 도면">';
      h += '<div class="lg"><b>범례</b>' + lg.map(function (x) { return '<span>' + (x.url ? '<img src="' + x.url + '" alt="">' : '') + esc(x.label) + '</span>'; }).join('') + '<span style="color:#555">회색 = 유지 · 점선과 화살표 = 이설 · 붉은 가위표 = 철거 · 번호 = 아래 지시 목록의 번호' + (shapes.some(function (q) { return q.t === 'guide' && visible(q); }) ? ' · 일점쇄선 = 기준선(숫자는 가까운 벽에서 띄운 거리 mm)' : '') + '</span></div>';
      h += '<h3>수량표</h3><table><tr><th style="width:120px">공종</th><th>항목</th><th class="c" style="width:60px">구분</th><th class="r" style="width:90px">수량</th><th class="c" style="width:50px">단위</th></tr>';
      CATS.forEach(function (c, i) { var L = sum.filter(function (s) { return s.cat === i; }); L.forEach(function (s, j) { h += '<tr>' + (j ? '' : '<td rowspan="' + L.length + '"><b>' + c[0] + ' ' + c[1] + '</b></td>') + '<td>' + esc(s.label) + '</td><td class="c">' + s.stLabel + '</td><td class="r">' + (s.unit === '개' ? s.qty : (s.qty || '—')) + '</td><td class="c">' + s.unit + '</td></tr>'; }); });
      h += '</table>' + (mm ? '' : '<div class="ft">척도가 없어 길이·면적 수량은 비어 있습니다.</div>');
      h += '<h3>공종별 지시 목록</h3>';
      CATS.forEach(function (c, i) { var L = rows.filter(function (r) { return r.cat === i; }); if (!L.length) return;
        h += '<div class="grp"><h4>' + c[0] + ' ' + c[1] + '</h4><div class="wide"><table><tr><th class="c" style="width:62px">번호</th><th style="width:96px">위치</th><th>항목</th><th class="c" style="width:52px">구분</th><th class="r" style="width:78px">수량</th><th>공법 · 지시 내용</th><th class="c" style="width:44px">확인</th></tr>' + mergeRows(L).map(function (r) { return '<tr><td class="c"><span class="no" style="background:' + tradeColor(r.trade) + (r.noEnd ? ';border-radius:9px;padding:0 6px;width:auto;min-width:0' : '') + '">' + r.no + (r.noEnd ? '~' + r.noEnd : '') + '</span></td><td>' + esc(r.room) + '</td><td>' + esc(r.label) + '</td><td class="c">' + r.stLabel + '</td><td class="r">' + rowQty(r) + '</td><td>' + esc(r.note) + '</td><td></td></tr>'; }).join('') + '</table></div></div>'; });
      if (ci == null && notes.length) h += '<h4>12 기타 — 도면에 적은 글</h4><table>' + notes.map(function (q) { var rm = roomAt(q.x, q.y); return '<tr><td style="width:96px">' + esc(rm ? rm.name : '') + '</td><td>' + esc(q.s) + '</td></tr>'; }).join('') + '</table>';
      h += '<div class="memo"><b>특이사항</b><div contenteditable="true" id="jjeSheetNote"></div></div>';
      h += '<div class="ft">번호는 도면의 번호와 같습니다. 원본 평면도를 집지니가 읽어 다시 그린 참고용 도면이며, 수량은 도면 기준 어림입니다. 치수·위치가 현장과 다르면 현장 기준으로 하되 바꾸기 전에 먼저 알려 주세요. 자재 주문 전에는 실측으로 확정합니다. · 집지니 CAD jipjini.com/cad.html</div>';
      var inn = $('jjeSheetIn'); if (!inn) return; inn.innerHTML = h; WOS = { ci: ci, ttl: ttl, url: url, iw: iw, ih: ih, rows: rows, sum: sum, lg: lg, notes: ci == null ? notes : [] }; if (done) done(h);
    });
  }
  // 공종마다 한 장씩: 공종별 지시서를 차례로 만들어 한 번에 인쇄한다 (2026-11-11)
  // 2026-11-14 고객 맛보기(대표 「작업지시서를 다 주면 이탈할 수 있으니 1~2장만 공개하고 나머지는 모자이크」): 고른 공종은 그대로, 나머지는 도면을 모자이크한 그림과 빈 줄만 — 글자는 문서에 아예 넣지 않는다(흐림 아래 글자가 PDF에 남지 않게)
  function sheetTeaser() { if (!root.JJMark) { MK().then(sheetTeaser, noMark); return; } var all = workRows(), cats = CATS.map(function (c, i) { return i; }).filter(function (i) { return all.some(function (r) { return r.cat === i; }); }); if (!cats.length) return;
    var show = WOS && WOS.ci != null ? (Array.isArray(WOS.ci) ? WOS.ci : [WOS.ci]) : [cats[0]], out = [], k = 0, pr = $('cadPrint'); if (!pr) { pr = doc.createElement('div'); pr.id = 'cadPrint'; doc.body.appendChild(pr); }
    var pix = function (url, cb) { if (!url) { cb(''); return; } var im = new Image(); im.onload = function () { var w = im.width, h = im.height, s = 0.035, c1 = doc.createElement('canvas'); c1.width = Math.max(8, Math.round(w * s)); c1.height = Math.max(8, Math.round(h * s)); var g1 = c1.getContext('2d'); g1.drawImage(im, 0, 0, c1.width, c1.height); var c2 = doc.createElement('canvas'); c2.width = w; c2.height = h; var g2 = c2.getContext('2d'); g2.imageSmoothingEnabled = false; g2.drawImage(c1, 0, 0, w, h); var u = ''; try { u = c2.toDataURL('image/jpeg', 0.7); } catch (e) {} cb(u); }; im.onerror = function () { cb(''); }; im.src = url; };
    var hid = function (i, cb) { var n = all.filter(function (r) { return r.cat === i; }).length; sheetImage(i, function (url) { pix(url, function (u) { var bars = ''; for (var b = 0; b < Math.min(8, n); b++) bars += '<div style="height:12px;margin:10px 0;background:#EEF0EB;border-radius:2px;width:' + (60 + (b * 37) % 35) + '%"></div>';
      cb('<div class="tb"><div class="ti"><h2>작업지시서</h2><div class="s">' + esc(planName || '우리 집') + ' · ' + CATS[i][0] + ' ' + CATS[i][1] + '</div></div><dl><dt>공종</dt><dd>' + CATS[i][0] + ' ' + CATS[i][1] + '</dd><dt>지시</dt><dd>' + n + '건</dd></dl></div>' +
        '<div style="position:relative">' + (u ? '<img class="dw" src="' + u + '" alt="">' : '<div style="height:420px;background:#EEF0EB"></div>') + '<div style="position:absolute;left:50%;top:45%;transform:translate(-50%,-50%);background:#fff;border:1px solid #DCDFD8;border-left:6px solid #1F5E2E;padding:18px 28px;min-width:300px"><b style="display:block;font-size:20px;margin-bottom:4px">계약 후 전체 공개</b><span style="color:#6B7067">공정별 도면 · 지시 목록 · 수량표</span></div></div>' +
        '<h3>공종별 지시 목록</h3>' + bars); }); }); };
    var next = function () { if (k >= cats.length) { pr.innerHTML = out.map(function (h, j) { return '<div class="jjsheet"' + (j < out.length - 1 ? ' style="page-break-after:always;break-after:page"' : '') + '>' + h + '</div>'; }).join('') + root.JJMark.pageHtml({ behind: true }); if (OPT.onEvent) OPT.onEvent('cad_print_teaser'); toast('고른 공종 ' + show.length + '장은 그대로, 나머지 ' + (out.length - show.length) + '장은 모자이크로 인쇄합니다.'); setTimeout(function () { root.print(); }, 200); return; }
      var i = cats[k++]; if (show.indexOf(i) >= 0) sheet(i, function (h) { out.push(h); next(); }); else hid(i, function (h) { out.push(h); next(); }); }; next(); }
  function sheetPrintAll() { if (!root.JJMark) { MK().then(sheetPrintAll, noMark); return; } var all = workRows(), cats = CATS.map(function (c, i) { return i; }).filter(function (i) { return all.some(function (r) { return r.cat === i; }); }), out = [], k = 0, pr = $('cadPrint'); if (!pr) { pr = doc.createElement('div'); pr.id = 'cadPrint'; doc.body.appendChild(pr); }
    var next = function () { if (k >= cats.length) { pr.innerHTML = out.map(function (h, i) { return '<div class="jjsheet"' + (i < out.length - 1 ? ' style="page-break-after:always;break-after:page"' : '') + '>' + h + '</div>'; }).join('') + root.JJMark.pageHtml({ behind: true }); if (OPT.onEvent) OPT.onEvent('cad_print'); toast('공종 ' + out.length + '장을 인쇄합니다.'); setTimeout(function () { root.print(); }, 200); return; } sheet(cats[k++], function (h) { out.push(h); next(); }); }; next(); }
  function sheetPrint() { var inn = $('jjeSheetIn'), pr = $('cadPrint'); if (!inn) return; if (!root.JJMark) { MK().then(sheetPrint, noMark); return; } if (!pr) { pr = doc.createElement('div'); pr.id = 'cadPrint'; doc.body.appendChild(pr); } pr.innerHTML = '<div class="jjsheet">' + inn.innerHTML + '</div>' + root.JJMark.pageHtml({ behind: true }); if (OPT.onEvent) OPT.onEvent('cad_print'); setTimeout(function () { root.print(); }, 120); }
  // 2026-11-14 대표 「도면 우리 식으로 만들어서 워터마크 박아야」「워터마크 더 진하게」 — 도면 그림에는 sheetImage 가 굽고, 표와 글이 있는 나머지 종이에는 글 뒤에 깐다(2026-12-28 표식 한곳으로)
  // 지시서 한 장을 그림으로: 화면의 지시서와 같은 내용을 선과 표로 다시 그린다
  function sheetPng() {
    if (!WOS) return; if (!root.JJMark) { MK().then(sheetPng, noMark); return; } var S0 = WOS, im = new Image(), noteEl = $('jjeSheetNote'), memo = noteEl ? noteEl.innerText.trim() : '';
    var go = function (img) {
      var Wd = 1600, mg = 56, cw = Wd - mg * 2, c = doc.createElement('canvas'), g, y = 0, pass, LH = 40;
      var cell = function (tx, x, w, yy, al, bold, col) { g.font = (bold ? '700 ' : '400 ') + '22px ' + FONT; g.fillStyle = col || '#1c1c1c'; g.textBaseline = 'middle'; var t = String(tx == null ? '' : tx); while (t.length > 1 && g.measureText(t).width > w - 16) t = t.slice(0, -2) + '…'; g.textAlign = al || 'left'; g.fillText(t, al === 'right' ? x + w - 8 : al === 'center' ? x + w / 2 : x + 8, yy + LH / 2 + 1); },
        tbl = function (cols, head, rws) { var x, draw = function (r, hd) { x = mg; if (hd) { g.fillStyle = '#f0eee8'; g.fillRect(mg, y, cw, LH); } cols.forEach(function (cl, i) { var w = cl[0] * cw; if (pass) { g.strokeStyle = '#777'; g.lineWidth = 1; g.strokeRect(x + 0.5, y + 0.5, w, LH); if (r[i] && r[i].no) { g.fillStyle = r[i].col; g.beginPath(); g.arc(x + w / 2, y + LH / 2, 15, 0, Math.PI * 2); g.fill(); g.font = '700 19px ' + FONT; g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(r[i].no, x + w / 2, y + LH / 2 + 1); } else cell(r[i], x, w, y, hd ? 'center' : cl[1], hd); } x += w; }); y += LH; }; draw(head, true); rws.forEach(function (r) { draw(r); }); },
        bar = function (tx) { y += 26; if (pass) { g.fillStyle = '#1c1c1c'; g.fillRect(mg, y, cw, 42); g.font = '700 23px ' + FONT; g.fillStyle = '#fff'; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText(tx, mg + 12, y + 22); } y += 42; },
        sub = function (tx) { y += 20; if (pass) { g.font = '800 23px ' + FONT; g.fillStyle = '#1c1c1c'; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText(tx, mg, y + 16); g.fillRect(mg, y + 34, cw, 2); } y += 36; };
      var lay = function () { y = mg;
        if (pass) { g.strokeStyle = '#1c1c1c'; g.lineWidth = 2.5; g.strokeRect(mg, y, cw, 132); g.beginPath(); g.moveTo(mg + cw - 420, y); g.lineTo(mg + cw - 420, y + 132); g.stroke(); g.fillStyle = '#1c1c1c'; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; g.font = '800 44px ' + FONT; g.fillText('작업지시서', mg + 22, y + 66); g.font = '400 24px ' + FONT; g.fillStyle = '#555'; g.fillText(planName + ' · ' + S0.ttl, mg + 22, y + 106);
          [['작성일', today()], ['공종', S0.ttl], ['지시', S0.rows.length + '건'], ['도면', '집지니 CAD · 축척 없음']].forEach(function (r, i) { var yy = y + i * 33, x = mg + cw - 420; g.fillStyle = '#f0eee8'; g.fillRect(x + 1.5, yy + 1, 100, 32); g.strokeStyle = '#1c1c1c'; g.lineWidth = 1; g.beginPath(); if (i) { g.moveTo(x, yy); g.lineTo(x + 420, yy); } g.moveTo(x + 101, yy); g.lineTo(x + 101, yy + 33); g.stroke(); g.textBaseline = 'middle'; g.font = '700 20px ' + FONT; g.fillStyle = '#1c1c1c'; g.textAlign = 'left'; g.fillText(r[0], x + 12, yy + 18); g.font = '400 20px ' + FONT; g.fillText(r[1], x + 114, yy + 18); }); }
        y += 132; if (img) { var ih = Math.round(cw * S0.ih / S0.iw); if (pass) { g.drawImage(img, mg, y, cw, ih); g.strokeStyle = '#1c1c1c'; g.lineWidth = 2.5; g.strokeRect(mg, y, cw, ih); } y += ih; }
        if (pass) { g.strokeStyle = '#1c1c1c'; g.lineWidth = 2.5; g.strokeRect(mg, y, cw, 46); g.font = '400 20px ' + FONT; g.fillStyle = '#555'; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText('회색 = 유지 · 점선과 화살표 = 이설 · 붉은 가위표 = 철거 · 번호 = 아래 지시 목록의 번호', mg + 14, y + 24); } y += 46;
        bar('수량표'); var qr = []; CATS.forEach(function (ct, i) { S0.sum.filter(function (s) { return s.cat === i; }).forEach(function (s, j) { qr.push([j ? '' : ct[0] + ' ' + ct[1], s.label, s.stLabel, s.unit === '개' ? s.qty : (s.qty || '—'), s.unit]); }); }); tbl([[0.22, 'left'], [0.42, 'left'], [0.12, 'center'], [0.14, 'right'], [0.1, 'center']], ['공종', '항목', '구분', '수량', '단위'], qr);
        bar('공종별 지시 목록'); CATS.forEach(function (ct, i) { var L = S0.rows.filter(function (r) { return r.cat === i; }); if (!L.length) return; sub(ct[0] + ' ' + ct[1]); tbl([[0.06, 'center'], [0.11, 'left'], [0.16, 'left'], [0.08, 'center'], [0.11, 'right'], [0.42, 'left'], [0.06, 'center']], ['번호', '위치', '항목', '구분', '수량', '공법 · 지시 내용', '확인'], L.map(function (r) { return [{ no: String(r.no), col: tradeColor(r.trade) }, r.room, r.label, r.stLabel, rowQty(r), r.note, '']; })); });
        if (S0.notes.length) { sub('12 기타 — 도면에 적은 글'); tbl([[0.2, 'left'], [0.8, 'left']], ['위치', '내용'], S0.notes.map(function (q) { var rm = roomAt(q.x, q.y); return [rm ? rm.name : '', q.s]; })); }
        y += 26; var ml = memo ? memo.split(/\n/).slice(0, 6) : [], mh = Math.max(110, 52 + ml.length * 32); if (pass) { g.strokeStyle = '#777'; g.lineWidth = 1; g.strokeRect(mg + 0.5, y + 0.5, cw, mh); g.font = '700 22px ' + FONT; g.fillStyle = '#1c1c1c'; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText('특이사항', mg + 12, y + 24); g.font = '400 22px ' + FONT; ml.forEach(function (t, i) { g.fillText(t.slice(0, 70), mg + 12, y + 58 + i * 32); }); } y += mh;
        y += 34; if (pass) { g.font = '400 19px ' + FONT; g.fillStyle = '#555'; g.textAlign = 'left'; g.textBaseline = 'middle'; g.fillText('번호는 도면의 번호와 같습니다. 다시 그린 참고용 도면이며 수량은 어림입니다. 현장과 다르면 현장 기준, 자재 주문 전 실측으로 확정합니다.', mg, y); g.fillText('집지니 CAD · jipjini.com/cad.html', mg, y + 30); } y += 30 + mg; };
      pass = 0; g = c.getContext('2d'); lay(); c.width = Wd; c.height = Math.ceil(y); g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); root.JJMark.canvas(g, 0, 0, c.width, c.height, { size: 18, plain: true }); pass = 1; lay();
      var d = new Date(), name = '집지니CAD_작업지시서_' + (S0.ci == null ? '전체' : (Array.isArray(S0.ci) ? S0.ci : [S0.ci]).map(function (i) { return CATS[i][1].replace(/\s*·\s*/g, ''); }).join('+').slice(0, 40)) + '_' + d.getFullYear() + ('0' + (d.getMonth() + 1)).slice(-2) + ('0' + d.getDate()).slice(-2) + '.png';
      download(c, name); if (OPT.onEvent) OPT.onEvent('cad_save_png');
    };
    if (S0.url) { im.onload = function () { go(im); }; im.onerror = function () { go(null); }; im.src = S0.url; } else go(null);
  }
  // 캐드 파일로 저장(2026-11-12 대표 지시 「집지니 캐드 기능 전부 캐드와 연동」): 층·문·창 기호·방 경계·면적을 실제 mm 로 — assets/cad_io.js
  function fileName(ext) { return '집지니_도면_' + (planName || '우리집').replace(/[\\/:*?"<>|\s]+/g, '_') + '.' + ext; }
  function saveBlob(blob, name, msg) { var url = URL.createObjectURL(blob), a = doc.createElement('a'); a.href = url; a.download = name; doc.body.appendChild(a); a.click(); setTimeout(function () { a.remove(); URL.revokeObjectURL(url); }, 2000); toast(msg); }
  function cadSave(kind) { if (!root.JJMark) { MK().then(function () { cadSave(kind); }, noMark); return; } var IO = root.JJCadIO; if (!IO) { toast('캐드 저장 기능을 불러오지 못했습니다. 새로 고친 뒤 다시 눌러 주세요.'); return; }
    var st = getState(), say2 = function (c) { return '(벽 ' + c.벽 + ' · 문 ' + c.문 + ' · 창 ' + c.창 + (c.미닫이 ? ' · 미닫이 ' + c.미닫이 : '') + ' · 방 ' + c.방 + (c.공사 ? ' · 공사 표시 ' + c.공사 : '') + ')'; };
    if (kind === 'dwg') { toast('오토캐드 파일을 만들고 있습니다…'); IO.dwg(st, { title: titled(planName), syms: SYMS }, function (r, why) { if (!r) { toast(why === '척도' ? '축척(1m 막대)이 없어 실제 크기로 저장할 수 없습니다. 축척을 먼저 맞춰 주세요.' : '오토캐드 파일을 만들지 못했습니다. 캐드 교환 파일(.dxf)로 저장해 보세요.'); return; } saveBlob(new Blob([r.bytes], { type: 'application/acad' }), fileName('dwg'), '오토캐드 파일로 저장했습니다' + say2(r.count) + '.'); }); return; }
    var r = null; try { r = IO.dxf(st, { title: titled(planName), syms: SYMS }); } catch (e) { r = null; }
    if (!r) { toast('축척(1m 막대)이 없어 실제 크기로 저장할 수 없습니다. 축척을 먼저 맞춰 주세요.'); return; }
    saveBlob(new Blob([r.text], { type: 'application/dxf' }), fileName('dxf'), '캐드 교환 파일로 저장했습니다' + say2(r.count) + '. 어느 캐드에서나 열립니다.'); }
  // 사진(jpg)·피디에프: 집지니 도면 그림(바탕 평면 + 이름·치수)을 흰 바탕 사진으로 — 피디에프는 그 사진을 A3 가로 한 장에
  //   2026-12-14 기호·치수·메모가 놓인 도면(공정 시트)은 그것까지 든 그림으로 낸다 — 전에는 바탕 평면만 나가서 공정 시트를 피디에프로 받아도 기호가 하나도 없었다
  function imgSave(kind) { if (!root.JJPlanStyle) { toast('도면 그림 도구를 불러오는 중입니다. 잠시 뒤 다시 눌러 주세요.'); return; }
    var d = bgData(), marks = shapes.some(function (q) { return !/^(room|win|door|scale|guide)$/.test(q.t) && visible(q); }), src = marks ? new Promise(function (ok, no) { sheetImage(null, function (u) { u ? ok(u) : no(); }); }) : root.JJPlanStyle.png(d, { title: titled(planName || '평면 구성도'), date: today(), cadBg: 'light' }, 2400);
    toast(kind === 'jpg' ? '사진 파일을 만들고 있습니다…' : '피디에프를 만들고 있습니다…');
    src.then(function (u) { var im = new Image(); im.onload = function () {
      var c = doc.createElement('canvas'); c.width = im.naturalWidth; c.height = im.naturalHeight; var g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0);
      c.toBlob(function (b) { if (!b) { toast('그림으로 만들지 못했습니다.'); return; }
        if (kind === 'jpg') { saveBlob(b, fileName('jpg'), '사진 파일로 저장했습니다.'); return; }
        b.arrayBuffer().then(function (ab) { var bytes = root.JJCadIO && root.JJCadIO.pdf(new Uint8Array(ab), c.width, c.height); if (!bytes) { toast('피디에프를 만들지 못했습니다.'); return; } saveBlob(new Blob([bytes], { type: 'application/pdf' }), fileName('pdf'), '피디에프로 저장했습니다(A3 한 장).'); }); }, 'image/jpeg', 0.92); };
      im.onerror = function () { toast('그림으로 만들지 못했습니다.'); }; im.src = u; }, function () { toast('그림으로 만들지 못했습니다.'); }); }
  function download(c, name) { var done = function (url) { var a = doc.createElement('a'); a.href = url; a.download = name; doc.body.appendChild(a); a.click(); setTimeout(function () { a.remove(); if (/^blob:/.test(url)) URL.revokeObjectURL(url); }, 1500); toast('그림으로 저장했습니다. 내려받은 파일을 확인하세요.'); };
    try { if (c.toBlob) c.toBlob(function (b) { b ? done(URL.createObjectURL(b)) : done(c.toDataURL('image/png')); }, 'image/png'); else done(c.toDataURL('image/png')); } catch (e) { toast('그림으로 바꾸지 못했습니다. 「인쇄」를 써 주세요.'); } }
  function pngNow() { sheetImage(null, function (url) { if (!url) { toast('그림으로 만들지 못했습니다.'); return; } var a = doc.createElement('a'); a.href = url; a.download = '집지니CAD_도면_' + planName.replace(/[\\/:*?"<>|\s]+/g, '_') + '.png'; doc.body.appendChild(a); a.click(); a.remove(); toast('그림으로 저장했습니다.'); }); }
  function styledSave() { if (!root.JJPlanStyle) return; var d = bgData(); root.JJPlanStyle.png(d, { title: titled(planName || '평면 구성도'), date: today(), cadBg: 'light' }, 2200).then(function (u) { var a = doc.createElement('a'); a.href = u; a.download = '집지니_도면_' + planName.replace(/[\\/:*?"<>|\s]+/g, '_') + '.png'; doc.body.appendChild(a); a.click(); a.remove(); toast('집지니 도면을 그림으로 저장했습니다.'); }, function () { toast('저장하지 못했습니다.'); }); }

  // ── 측정
  function measureAll() {
    var mm = mmpp(); if (!mm) return null;
    var rs = rooms().map(function (q) { var m = polyMeasure(q, mm); return { name: q.name, area: R2(m.area), perim: R2(m.perim), height: ceilH / 1000, openM2: 0, doorW: 0 }; }), by = {}; rs.forEach(function (r) { by[r.name] = r; });
    var tol = Math.max(6, 400 / mm), wins = [], doors = [];
    shapes.forEach(function (q) { if (q.t !== 'win' && q.t !== 'door') return; var o = { name: q.name || (q.t === 'win' ? '창' : '문'), w_m: Math.round(Math.hypot(q.x2 - q.x1, q.y2 - q.y1) * mm) / 1000, h_m: Math.round(q.h || 0) / 1000 }, mx = (q.x1 + q.x2) / 2, my = (q.y1 + q.y2) / 2, best = null; rooms().forEach(function (r) { var d = polyD(mx, my, r.pts, true); if (!best || d < best.d) best = { d: d, r: r }; });
      if (best && best.d <= tol && by[best.r.name]) { o.room = best.r.name; by[o.room].openM2 += o.w_m * o.h_m; if (q.t === 'door') by[o.room].doorW += o.w_m; } (q.t === 'win' ? wins : doors).push(o); });
    var wallM2 = 0, ceilM2 = 0, baseM = 0, moldM = 0, bathWallM2 = 0, floor = 0;
    rs.forEach(function (r) { floor += r.area; var wall = Math.max(0, r.perim * r.height - r.openM2); if (/욕실|화장실/.test(r.name)) { bathWallM2 += wall; return; } if (/베란다|발코니|다용도|실외기/.test(r.name)) return; wallM2 += wall; ceilM2 += r.area; baseM += Math.max(0, r.perim - r.doorW); moldM += r.perim; });
    return { rooms: rs, windows: wins, doors: doors, floor: R2(floor), wallM2: R2(wallM2), ceilM2: R2(ceilM2), baseM: R2(baseM), moldM: R2(moldM), bathWallM2: R2(bathWallM2) };
  }
  function measShow() { var el = $('jjeMeas'); if (!el) return; measShow0(el); el.insertAdjacentHTML('beforeend', schedBlock()); el.insertAdjacentHTML('afterbegin', checkBlock()); }
  function measShow0(el) { var m = measureAll();
    if (!m) { el.innerHTML = '<b>척도가 없습니다.</b> 위의 「전용면적으로 척도 맞추기」를 누르거나, 「두 점으로 척도 잡기」로 길이를 아는 두 점을 눌러 주세요.'; return; }
    el.innerHTML = '<table class="jje-qty"><tr class="tr"><td colspan="2">공간 ' + m.rooms.length + '곳 · 바닥 합 ' + m.floor + '㎡</td></tr>' + m.rooms.map(function (r) { return '<tr><td>' + esc(r.name) + ' <span style="color:#6B6B6B">둘레 ' + r.perim + 'm</span></td><td>' + r.area + '㎡</td></tr>'; }).join('') +
      (m.windows.length ? '<tr class="tr"><td colspan="2">창 ' + m.windows.length + '곳</td></tr>' + m.windows.map(function (w) { return '<tr><td>' + esc(w.name) + (w.room ? ' <span style="color:#6B6B6B">' + esc(w.room) + '</span>' : '') + '</td><td>폭 ' + w.w_m + 'm</td></tr>'; }).join('') : '') + (m.doors.length ? '<tr class="tr"><td colspan="2">문 ' + m.doors.length + '곳</td></tr>' + m.doors.map(function (w) { return '<tr><td>' + esc(w.name) + (w.room ? ' <span style="color:#6B6B6B">' + esc(w.room) + '</span>' : '') + '</td><td>폭 ' + w.w_m + 'm</td></tr>'; }).join('') : '') +
      '<tr class="tr"><td colspan="2">어림 수량 (천장 높이 ' + R2(ceilH / 1000) + 'm 기준)</td></tr><tr><td>도배 벽</td><td>' + m.wallM2 + '㎡</td></tr><tr><td>도배 천장</td><td>' + m.ceilM2 + '㎡</td></tr><tr><td>걸레받이</td><td>' + m.baseM + 'm</td></tr><tr><td>몰딩</td><td>' + m.moldM + 'm</td></tr>' + (m.bathWallM2 ? '<tr><td>욕실 벽 타일</td><td>' + m.bathWallM2 + '㎡</td></tr>' : '') + '</table>'; }
  function scaleByArea(first) { if (locked()) { if (!first) toast('척도는 「기본 도면」 탭에서 「레이아웃 고치기」를 켠 뒤에 고칩니다.'); return; } var rs = rooms(); if (!rs.length) { toast('공간이 없습니다.'); return; }
    ask((first ? '이 도면에는 크기 기준이 없습니다. 전용면적을 넣으면 벽 길이를 거꾸로 셈해 넣습니다. ' : '') + '전용면적(㎡) — 등기부등본이나 부동산 앱의 「전용」 숫자. 발코니·다용도실은 합계에서 뺍니다.', '', function (v) { var m2 = Number(String(v).replace(/[^0-9.]/g, '')); if (!(m2 > 0)) { toast('면적 숫자를 넣어 주세요.'); return; }
      var inner = rs.filter(function (q) { return !/베란다|발코니|다용도|실외기/.test(q.name); }), px = inner.reduce(function (s, q) { return s + pxArea(q.pts); }, 0); if (!(px > 0)) { toast('전용 공간(방·거실·욕실 등)이 없습니다.'); return; }
      var mm = Math.sqrt(m2 * 1e6 / px), L = Math.round(1000 / mm), old = shapes.filter(function (q) { return q.t === 'scale'; })[0], xs = [], ys = []; rs.forEach(function (q) { q.pts.forEach(function (p) { xs.push(p[0]); ys.push(p[1]); }); }); var x0 = old ? old.x1 : Math.min.apply(null, xs), y0 = old ? old.y1 : Math.max.apply(null, ys) + D0 * 0.1;
      snap(); sel = -1; shapes = shapes.filter(function (q) { return q.t !== 'scale'; }); shapes.forEach(function (q) { delete q.a0; }); shapes.push({ t: 'scale', c: '#1d5fd0', x1: Math.round(x0), y1: Math.round(y0), x2: Math.round(x0) + L, y2: Math.round(y0), mm: 1000, by: '면적' }); baseOk = false; allLen = true; touch(); measShow(); var bw = Math.round((Math.max.apply(null, xs) - Math.min.apply(null, xs)) * mm / 10) * 10, bh = Math.round((Math.max.apply(null, ys) - Math.min.apply(null, ys)) * mm / 10) * 10; say('전용면적 ' + m2 + '㎡에서 거꾸로 셈해 벽 길이를 넣었습니다. 집 전체 가로 ' + bw.toLocaleString('ko-KR') + ' × 세로 ' + bh.toLocaleString('ko-KR') + 'mm (어림). 아는 치수가 있으면 「두 점으로 척도 잡기」로 바로잡으세요.'); if (OPT.onEvent) OPT.onEvent('cad_scale_area'); }); }
  // ── 견적 의뢰서로 넘길 묶음 (공간·면적·고른 공사·작업 목록. 그림은 넘기지 않는다)
  function quotePack() {
    var mm = mmpp(), rs = rooms(), inner = 0, R = rs.map(function (q) { var xs = q.pts.map(function (p) { return p[0]; }), ys = q.pts.map(function (p) { return p[1]; }), kd = q.kind || kindOf(q.name), w = 0, d = 0, a = 0;
      if (mm) { w = Math.round((Math.max.apply(null, xs) - Math.min.apply(null, xs)) * mm / 100) / 10; d = Math.round((Math.max.apply(null, ys) - Math.min.apply(null, ys)) * mm / 100) / 10; a = R2(pxArea(q.pts) * mm * mm / 1e6); if (!/베란다|발코니|다용도|실외기/.test(q.name)) inner += a; }
      return [String(q.name).slice(0, 12), kd, w, d, a]; }).slice(0, 24);
    var rows = workRows(), sums = workSum(rows), works = [], lines = [];
    var TW = { '철거': 'demolition', '창호': 'window', '설비': 'plumbing', '전기': 'lighting', '목공': 'carpentry', '타일': 'tile', '도장': 'painting', '도배': 'wallpaper', '바닥': 'flooring', '가구': 'sink' }, addW = function (w) { if (w && works.indexOf(w) < 0) works.push(w); };
    shapes.forEach(function (q) { if (q.t !== 'wk' || q.st === 'keep') return; var S = SYMS[q.k]; if (!S) return; var key = reqKey(q); addW(key ? key.split('.')[0] : TW[S[0]]); });
    Object.keys(chk).forEach(function (key) { if (chk[key]) addW(key.split('.')[0]); });
    TRADES.forEach(function (tt) { var t = tt[0], S = sums.filter(function (s) { return s.trade === t && s.st !== 'keep'; }); if (!S.length) return; lines.push(t + ': ' + S.map(function (s) { return s.label + (s.st !== 'new' ? '(' + s.stLabel + ')' : '') + ' ' + qtyTx(s); }).join(', ')); });
    var text = lines.join('\n'); if (text.length > 700) text = text.slice(0, 690) + ' …(이하 줄임)';
    if (STAMP) text = '[도면] ' + STAMP + (text ? '\n' + text : '');
    return { v: 1, g: STAMP || undefined, n: String(planName).slice(0, 30), a: mm ? Math.round(inner * 10) / 10 : 0, h: ceilH, r: R, w: works, c: rows.length, t: text };
  }
  // ── 입체로 보기 (사이트에 이미 있는 공용 입체 보기 도구를 불러 쓴다)
  var v3 = null;
  function view3d() { if (!rooms().length) return; var m = doc.createElement('div'); m.id = 'jje3d'; m.innerHTML = '<div class="bx"><div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:8px"><b style="font-size:17px;flex:1">입체로 보기</b><button type="button" class="jje-b" data-m="orbit">둘러보기</button><button type="button" class="jje-b" data-m="walk">걸어 보기</button><button type="button" class="jje-b" data-m="top">위에서</button><button type="button" class="jje-b dark" data-m="close">닫기</button></div><div id="jje3dBox" style="min-height:340px;border:1px solid #C8C4BC;background:#f4f1ea"></div></div>'; doc.body.appendChild(m);
    var close = function () { if (v3) { try { v3.destroy(); } catch (e) {} v3 = null; } m.remove(); }; m.addEventListener('click', function (ev) { if (ev.target === m) return close(); var b = ev.target.closest('[data-m]'); if (!b) return; var a = b.getAttribute('data-m'); if (a === 'close') close(); else if (v3) { if (a === 'top') v3.top(); else v3.setMode(a); } });
    var box = $('jje3dBox'), go = function () { try { v3 = root.JJPlan3D.mount(box, { shapes: shapes, mmpp: mmpp() || 0, wallH: 2400 }); } catch (e) { box.innerHTML = '<p style="padding:24px">입체로 보여 주지 못했습니다.</p>'; } };
    if (root.JJPlan3D) go(); else { box.innerHTML = '<p style="padding:24px;color:#6B6B6B">집지니가 입체 보기를 준비하고 있습니다…</p>'; var sc = doc.createElement('script'); sc.src = KBASE + 'plan3d.js?v=20261228c'; sc.onload = function () { box.innerHTML = ''; go(); }; sc.onerror = function () { box.innerHTML = '<p style="padding:24px;color:#b4232a">입체 보기를 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.</p>'; }; doc.head.appendChild(sc); } }

  // ── 단추 눌림 한곳에서 받기
  function onClick(ev) {
    var smn = $('jjeSaveMenu'); if (smn && !smn.hidden && !ev.target.closest('.jje-sv')) smn.hidden = true; else if (smn && !smn.hidden && ev.target.closest('.jje-svm [data-a]')) setTimeout(function () { smn.hidden = true; }, 0);
    var tb = ev.target.closest('[data-sheet],[data-shmopen],[data-shm]'); if (SHT && SHT._open && !(tb && tb.hasAttribute('data-shmopen'))) { SHT._open = false; sheetsDraw(); } if (tb) { if (tb.hasAttribute('data-shmopen')) { SHT._open = !SHT._open; sheetsDraw(); } else if (tb.hasAttribute('data-shm')) { var mid = tb.getAttribute('data-shm'); if (mid === 'lock') { setLock(LOCK === 'base' ? 'edit' : 'base'); toast(LOCK === 'edit' ? '레이아웃 고치기를 켰습니다. 벽·방·문·창을 고른 뒤 고치고, 지울 때는 한 번 더 묻습니다. 다 고치면 「메뉴」에서 다시 잠가 주세요.' : '레이아웃을 잠갔습니다.'); } else if (OPT.onSheetMenu) OPT.onSheetMenu(mid); } else if (SHT && tb.getAttribute('data-sheet') !== SHT.cur && OPT.onSheet) OPT.onSheet(tb.getAttribute('data-sheet')); return; }
    var b = ev.target.closest('[data-a]'); if (!b) return; var a = b.getAttribute('data-a'), v = b.getAttribute('data-v'), s = shapes[sel];
    if (a === 'tool') setTool(v);
    else if (a === 'unit') { unitU = unitU === 'cm' ? 'mm' : 'cm'; try { localStorage.setItem('jj_cad_unit', unitU); } catch (e) {} var ub = $('jjeUnit'); if (ub) ub.textContent = unitU; if (pane === 'meas') sideDraw(); redraw(); propDraw(); toast('화면 치수를 ' + unitU + '로 봅니다. 작업지시서·파일은 늘 mm 입니다.'); }
    else if (a === 'lenDir') lenGo(LDIR[v]); else if (a === 'lenOk') lenGo(); else if (a === 'lenNo') { lenOff(); if (poly && tool === 'room' && poly.pts.length < 2) poly = null; redraw(); }
    else if (a === 'color') { color = v; if (s && /^(circle|arrow|pen|text|rect|poly)$/.test(s.t)) { snap(); s.c = v; touch(); } railDraw(); }
    else if (a === 'undo') undo(); else if (a === 'redo') redo(); else if (a === 'sheet') sheet(null); else if (a === 'copy') { if (!workRows().length) toast('놓은 작업 기호가 없습니다.'); else copyText(workText(null)); }
    else if (a === 'full') { full = !full; applyFull(); if (!full) { try { EL.scrollIntoView({ block: 'start' }); } catch (e) {} } }
    else if (a === 'zoomIn') zoomBy(1.25); else if (a === 'zoomOut') zoomBy(0.8); else if (a === 'fit') fit();
    else if (a === 'trace') { var te = $('jjeTrace'); te.style.display = te.style.display === 'block' ? 'none' : 'block'; trDraw(); }
    else if (a === 'trFit') { trFit(); redraw(); }
    else if (a === 'trOff') { TR.img = null; trDraw(); redraw(); }
    else if (a === 'trS' || a === 'trSx' || a === 'trSy') { var f2 = Number(v) || 1, cx = TR.x + TR.w / 2, cy = TR.y + TR.h / 2; if (a !== 'trSy') TR.w *= f2; if (a !== 'trSx') TR.h *= f2; TR.x = cx - TR.w / 2; TR.y = cy - TR.h / 2; redraw(); }
    else if (a === 'trM') { var d2 = String(v).split(','), st2 = Math.max(TR.w, TR.h) / 200; TR.x += Number(d2[0]) * st2; TR.y += Number(d2[1]) * st2; redraw(); }
    else if (a === 'layers') layOpen(); else if (a === 'lay') layToggle(v); else if (a === 'layAll') { hide = { 무늬: hide['무늬'] }; nums = true; laySave(); layDraw(); redraw(); sideDraw(); bgApply(); }
    else if (a === 'pane') { pane = v; if (v === 'take' && OPT.onEvent) OPT.onEvent('cad_takeoff_open'); if (root.innerWidth <= 860 && !$('jjeRoot').classList.contains('side-open')) sideOpen(true); else sideDraw(); if (v === 'meas' && mmpp()) measShow(); }
    else if (a === 'fold') sideOpen(!$('jjeRoot').classList.contains('side-open'));
    else if (a === 'pk') { snap(); var onP = !pick[v], nP = pickSet(v, onP), PP = PICKS.filter(function (x) { return x[0] === v; })[0]; if (onP) { solo = PP[1]; if (hide[PP[1]]) { hide[PP[1]] = false; laySave(); layDraw(); } } say(onP ? (nP ? PP[2] + ' — ' + nP + '곳에 넣었습니다. 지금은 ' + PP[1] + '만 보입니다.' : PP[2] + ' — 넣을 자리가 없습니다(해당하는 방이 없음).') : PP[2] + '을(를) 뺐습니다.'); if (OPT.onEvent) OPT.onEvent('cad_pick'); touch(); sideDraw(); }
    else if (a === 'qtPlace') { qtText = ($('jjeQt') || {}).value || ''; var L = qtParse(qtText); if (!L.length) { toast('견적 줄을 붙여 넣어 주세요.'); return; } var res = qtPlace(L); say('견적 ' + L.length + '줄 중 ' + res.hit + '줄을 기호 ' + res.n + '개로 놓았습니다' + (res.incl ? ' (같은 기호를 가리키는 ' + res.incl + '줄은 큰 줄에 포함)' : '') + '.'); qtDraw(); if (OPT.onEvent) OPT.onEvent('cad_quote_place'); }
    else if (a === 'pkAll') { snap(); var tot = 0; PICKS.forEach(function (P) { if (P[4]) tot += pickSet(P[0], true); }); solo = '도배'; say('올수리 기본 공사를 모두 넣었습니다(' + tot + '곳). 안 할 공사는 체크를 끄세요. 도면은 공종 하나씩 나눠 봅니다.'); if (OPT.onEvent) OPT.onEvent('cad_pick_all'); touch(); sideDraw(); }
    else if (a === 'pkNone') { snap(); PICKS.forEach(function (P) { pickSet(P[0], false); }); solo = ''; say('자동으로 넣은 공사를 모두 뺐습니다. 직접 놓은 기호는 그대로입니다.'); touch(); sideDraw(); }
    else if (a === 'solo') { solo = v || ''; redraw(); sideDraw(); say(solo ? solo + ' 공종만 보고 있습니다.' : '모든 공종을 겹쳐서 보고 있습니다.'); }
    else if (a === 'trade') { if (hide[v]) { hide[v] = false; laySave(); layDraw(); } wk.trade = v; if ((SYMS[wk.k] || [])[0] !== v) wk.k = Object.keys(SYMS).filter(function (k) { return SYMS[k][0] === v; })[0]; if (v === '철거') wk.st = 'remove'; else if (wk.st === 'remove') wk.st = 'new'; if (tool === 'wk') { tool = 'select'; railDraw(); say(''); } sideDraw(); redraw(); }
    else if (a === 'sym') { wk.k = v; wk.trade = SYMS[v][0]; if (hide[wk.trade]) { hide[wk.trade] = false; laySave(); layDraw(); } if (SYMS[v][0] === '철거') wk.st = 'remove'; setTool('wk'); if (root.innerWidth <= 860) sideOpen(false); }
    else if (a === 'st') { wk.st = v; sideDraw(); }
    else if (a === 'rq') { rqPick[wk.k] = v; sideDraw(); } else if (a === 'prq' && s) { snap(); s.rq = v; touch(); propDraw(); }
    else if (a === 'xAll') { var usedW = {}; takeRows().forEach(function (r) { if (r.work) usedW[r.work] = 1; }); Object.keys(usedW).forEach(function (w) { (XITEMS[w] || []).forEach(function (x) { var k = w + '.' + x[0]; if (PRICE && PRICE.따로 && PRICE.따로[k] && !(root.JJCadCost && root.JJCadCost.covers(k))) chk[k] = true; }); }); takeDraw(); costDraw(); saveSoon(); }
    else if (a === 'shop') { if (OPT.onEvent) OPT.onEvent('cad_shop_click'); return; }
    else if (a === 'tkHi') { var tr = takeRows()[Number(v)]; if (tr) hiSet(tr.ix, tr.label + ' — 도면 ' + (tr.ix || []).length + '곳' + (tr.how.length ? ' · ' + tr.how.slice(0, 2).join(' / ') : '')); }
    else if (a === 'ckHi') { var ck = planCheck()[Number(v)]; if (ck && ck.ix.length) hiSet(ck.ix, ck.t); }
    else if (a === 'schHi') { var so = openSchedule()[Number(v)]; if (so) hiSet(so.ix, so.code + ' ' + so.kind + ' ' + so.n + '곳'); }
    else if (a === 'tkXlsx') basisXlsx();
    else if (a === 'tkCopy') { if (!takeRows().length) toast('놓은 작업 기호가 없습니다.'); else copyText(takeText()); } else if (a === 'tkQuote') { if (OPT.onEvent) OPT.onEvent('cad_quote_takeoff'); var cq = document.getElementById('cadQuote'); if (cq) { ev.preventDefault(); cq.click(); } }
    else if (a === 'arAll') { var stA = $('jjePaneTake').scrollTop, rsA = rooms(), syA = areaSym(v); rsA.forEach(function (r, i) { var wet = /욕실|발코니|베란다|다용도|실외|피트/.test(r.name || ''); if (wet && !/tile/i.test(v)) return; var j = areaAt(syA, r); if (!(j >= 0 && reqKey(shapes[j]) === v)) areaToggle(v, i); }); $('jjePaneTake').scrollTop = stA; }
    else if (a === 'arRoom') { var keepOpen = {}; Array.prototype.forEach.call($('jjePaneTake').querySelectorAll('details'), function (d, i) { keepOpen[i] = d.open; }); var stp = $('jjePaneTake').scrollTop; areaToggle(v, Number(b.getAttribute('data-r'))); Array.prototype.forEach.call($('jjePaneTake').querySelectorAll('details'), function (d, i) { if (keepOpen[i]) d.open = true; }); $('jjePaneTake').scrollTop = stp; }
    else if (a === 'gO') { gd.o = v; sideDraw(); } else if (a === 'gDiv') { gd.div = v === '1'; sideDraw(); say(gd.div ? '기준선: 나눌 방 안쪽을 누르세요.' : HINT.guide); } else if (a === 'gHalf') { gd.half = v === '1'; sideDraw(); } else if (a === 'gC') { gd.c = v; sideDraw(); } else if (a === 'pgC' && s) { snap(); s.c = v; gd.c = v; touch(); propDraw(); }
    else if (a === 'gFill') gFill(); else if (a === 'gClear') { snap(); shapes = shapes.filter(function (q) { return q.t !== 'guide'; }); sel = -1; touch(); sideDraw(); }
    else if (a === 'cdia') { wk.dia = Number(v); sideDraw(); } else if (a === 'cat') { wk.at = v; sideDraw(); }
    else if (a === 'pdia' && s) { snap(); s.dia = Number(v); touch(); propDraw(); } else if (a === 'pat' && s) { snap(); s.at = v; touch(); propDraw(); }
    else if (a === 'whole') { wk.whole = v === '1'; poly = null; sideDraw(); wkHint(); }
    else if (a === 'rname' && s) { snap(); propSet('name', v); propDraw(); }
    else if (a === 'pst' && s) { snap(); s.st = v; touch(); propDraw(); }
    else if (a === 'popt' && s) { snap(); s.opt = !s.opt; touch(); propDraw(); }
    else if (a === 'kitSheet') kitSheet();
    else if (a === 'rot' && s) { snap(); s.rot = (((s.rot || 0) + (parseInt(v, 10) || 90)) % 360 + 360) % 360; touch(); }
    else if (a === 'flip' && s) { snap(); s.flip = !s.flip; touch(); }
    else if (a === 'swap' && s) { snap(); var t = [s.x1, s.y1]; s.x1 = s.x2; s.y1 = s.y2; s.x2 = t[0]; s.y2 = t[1]; s.flip = !s.flip; touch(); }
    else if (a === 'dup') dup(); else if (a === 'del') delSel();
    else if (a === 'scaleArea') scaleByArea(); else if (a === 'allLen') { allLen = !allLen; sideDraw(); redraw(); } else if (a === 'measShow') measShow();
    else if (a === 'styled') styledSave(); else if (a === 'png') pngNow(); else if (a === 'v3d') view3d(); else if (a === 'cadBg') { bgFlip(); return; } else if (a === 'saveMenu') { var mn = $('jjeSaveMenu'); mn.hidden = !mn.hidden; b.setAttribute('aria-expanded', String(!mn.hidden)); return; } else if (a === 'cadfile') cadSave(v); else if (a === 'imgfile') imgSave(v);
    else if (a === 'clear') { if (!shapes.some(function (q) { return !/^(room|win|door|scale)$/.test(q.t); })) return; if (!root.confirm('작업 기호와 표시를 모두 지울까요? (「되돌리기」로 되살릴 수 있습니다)')) return; snap(); shapes = shapes.filter(function (q) { return /^(room|win|door|scale)$/.test(q.t); }); sel = -1; touch(); propDraw(); }
    else if (a === 'restart') { if (OPT.onRestart) OPT.onRestart(); }
  }
  function onInput(ev) { if (ev.target.id === 'jjeLenIn') { redraw(); return; } if (ev.target.id === 'jjeFocus') { focusOn = ev.target.checked; redraw(); return; } var t = ev.target, ma = t.getAttribute && t.getAttribute('data-m'), mp = t.getAttribute && t.getAttribute('data-pm'), ms = shapes[sel];
    var kq = t.getAttribute && t.getAttribute('data-kp'); if (kq) { if (ms) { var kv = /^(fr|grade|top)$/.test(kq) ? t.value : Number(t.value); if (!ms.kp || ms.kp[kq] !== kv) { snap(); ms.kp = ms.kp || {}; ms.kp[kq] = kv; touch(); } if (ev.type === 'change') propDraw(); } return; }
    if (ma) { if (mdef[ma] !== t.value) { mdef[ma] = t.value; redraw(); qtyDraw(); saveSoon(); } return; }
    if (mp) { if (ms) { if (!(ms.m && ms.m[mp] === t.value)) { snap(); ms.m = ms.m || {}; ms.m[mp] = t.value; touch(); } if (ev.type === 'change') propDraw(); } return; }
    if (t.id === 'jjeCeil') { var cv = Math.round(Number(t.value)); if (cv >= 2000 && cv <= 3500) { ceilH = cv; if (ev.type === 'change') takeDraw(); saveSoon(); } return; } if (t.getAttribute && t.getAttribute('data-chk')) { var ck = t.getAttribute('data-chk'); if (t.checked) chk[ck] = true; else delete chk[ck]; takeDraw(); costDraw(); saveSoon(); return; } if (t.id === 'jjeGNv') gd.nv = gN(t.value); else if (t.id === 'jjeGNh') gd.nh = gN(t.value); else if (t.id === 'jjeGOff') gd.off = t.value; else if (t.id === 'jjeDia') { var dv = Math.round(Number(t.value)); if (dv >= 50 && dv <= 200) wk.dia = dv; } else if (t.id === 'jjeRow') { wk.row = Math.max(1, Math.min(40, Number(t.value) || 1)); if (tool === 'wk') wkHint(); } else if (t.id === 'jjeName') { planName = t.value.trim().slice(0, 30) || '우리 집'; $('jjeNm').textContent = planName; saveSoon(); } else if (t.getAttribute && t.getAttribute('data-p')) propSet(t.getAttribute('data-p'), t.value); }
  function leave() { if (full) { full = false; applyFull(); } var s = $('jjeSheet'); if (s) s.remove(); }

  root.JJCadEditor = { say: say, note: note, mount: mount, open: open, swap: swap, sheets: setSheets, lock: setLock, ghost: function (L) { GHOST = Array.isArray(L) ? L.filter(function (q) { return q && q.t === 'wk'; }) : []; redraw(); }, flush: function () { clearTimeout(saveT); return getState(); }, fromQuote: function (lines) { var L = Array.isArray(lines) ? lines.map(function (x) { return { n: String(x.품목 || ''), t: [x.공종, x.품목, x.규격].filter(Boolean).join(' '), q: Number(x.수량) || 0, u: String(x.단위 || '') }; }) : qtParse(lines); var r = qtPlace(L); return { placed: r, compare: qtCompare(L) }; }, fromPlan: fromPlan, fromV1: fromV1, getState: getState, sheet: function (cb, ci) { sheetImage(ci == null ? null : ci, cb); }, workRows: function () { return workRows(); }, workText: function (ci) { return workText(ci == null ? null : ci); },   /* 2026-11-20 공종별 작업지시서 뽑기(콘솔 게시용) */ quote: quotePack, leave: leave, SYMS: SYMS, TRADES: TRADES, CATS: CATS,
    _test: { bgDark: function () { return bgDark(); }, lock: function () { return LOCK; }, lite: function () { return lite(); }, lod: function (on) { LODOFF = !on; if (LOCK === 'sheet') bgApply(); redraw(); }, clusters: function () { return CLB.map(function (c) { return { b: c.b, n: c.C.qs.length, k: c.C.k }; }); }, tip: function () { var t = $('jjeTip'); return t && t.style.display === 'block' ? t.textContent : ''; }, hit: function (x, y, er) { return hit(x, y, er); }, labels: function () { var r = $('jjeCv').getBoundingClientRect(), f = function (b) { return [r.left + (b[0] - SX) * r.width / SW, r.top + (b[1] - SY) * r.height / SH, r.left + (b[2] - SX) * r.width / SW, r.top + (b[3] - SY) * r.height / SH]; }; var su = U() * 0.56; return { tags: LB.map(f), names: LABELS.map(f), syms: shapes.filter(function (q) { return q.t === 'wk' && q.f === 'p' && visible(q); }).map(function (q) { return f([q.x - su, q.y - su, q.x + su, q.y + su]); }), u: U() * V.z, u0: U0() * V.z, font: AU(U()) * V.z * 0.42 }; }, check: function () { return planCheck(); }, sched: function () { return openSchedule(); }, book: function () { return basisBook(); }, shapes: function () { return shapes; }, select: function (i) { sel = i; propDraw(); }, kitSheet: function () { kitSheet(); }, warn: warnAll, take: takeRows, takeText: takeText, rows: workRows, sum: function () { return workSum(workRows()); }, toClient: function (x, y) { var r = $('jjeCv').getBoundingClientRect(); return [r.left + (x - SX) * r.width / SW, r.top + (y - SY) * r.height / SH]; }, mmpp: mmpp, view: function () { return V; } } };
})(window);
