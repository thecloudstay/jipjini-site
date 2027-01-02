/* 집지니 표준 견적 줄 (2027-01-01 대표 「고객이 도면에서 요청했을 때 나오는 금액과 코디가 견적서에 넣는 금액이 똑같아야 된다. 작으면 안 된다」)
   도면에서 센 물량과 고른 공사로 견적서 줄을 만든다. 이 파일 하나를 화면(assets/cad_easy.js)과 콘솔(console/src/std_quote.gs, tools/std_sync.py 가 그대로 옮김)이 같이 쓴다 → 화면 금액 = 견적서 초안 금액.
   줄과 단가의 근거: 2026-12-21·12-23·12-27 에 보낸 올수리 견적 세 건과 12-30 부분 수리 견적 한 건, 콘솔 「단가일람」, docs/올수리_기본항목.md. 꼭 들어갈 줄은 콘솔 tools/codi/quote_calc.py check 의 목록과 맞춘다(코디가 점검하다 줄을 더하면 견적서가 화면보다 커지므로).
   도배 도급 단가에는 벽지·풀·초배(삼중지)·부분 퍼티·모서리 각대·인건비가 모두 들어 있다. 바닥 도급 단가에는 자재·본드·인건비가 들어 있다.
   JJStd.quote(물량, 공사[], 고른 것) → { 판, 줄:[{ w, 공종, 품목, 규격, 수량, 단위, 단가, 금액 }], 공사비, 코디비, 현장관리비, 나눔:{ 공사별 합 }, 공통 }   금액은 모두 원, 부가세 별도 */
var JJStd = (function () {
  'use strict';
  var VER = '2027-01-02가';
  // 도급 단가(자재+시공). 곱하는 것: 도배는 바닥 넓이+현관, 바닥재는 바닥 넓이. std = 실제 견적에 그 등급 줄이 아직 없어 콘솔 기준표로 셈
  var PAPER = { hapji: { n: '합지 (종이 벽지)', p: 32000, std: 1 }, silk: { n: '실크 (개나리·신한)', p: 42000 }, diamant: { n: '실크 (LX 디아망)', p: 46000, std: 1, roll: 65000 } };
  var FLOOR = { jang18: { n: '얇은 장판 (1.8T)', p: 16000, std: 1 }, jang22: { n: '보통 장판 (2.2T)', p: 21000 }, jang28: { n: '두꺼운 장판 (2.8T)', p: 27000, std: 1 }, gangmaru: { n: '강마루 (동화·구정)', p: 45000 }, tilemaru: { n: '타일 모양 강마루', p: 60000, few: 1 } };
  function r1(v) { return Math.round(v * 10) / 10; }
  function half(v) { return Math.ceil(v * 2 - 1e-9) / 2; }
  function codi(t) { t = Number(t) || 0; var r = t <= 5e6 ? .15 : t <= 1e7 ? .11 : t <= 2e7 ? .085 : t <= 3e7 ? .07 : t <= 4e7 ? .06 : t <= 5e7 ? .05 : t <= 7e7 ? .045 : t <= 1e8 ? .04 : .035; return t > 0 ? (t <= 5e6 ? Math.max(750000, Math.round(t * r)) : Math.round(t * r)) : 0; }   // pricing.html · 콘솔 pricing.gs 와 같은 표
  function pm(t) { t = Number(t) || 0; if (!(t > 0)) return 0; var B = [[0, 8e5, 0], [1e7, 8e5, .06], [2e7, 14e5, .09], [3e7, 23e5, .06], [5e7, 35e5, .075], [7e7, 5e6, .2 / 3], [1e8, 7e6, .06]], b = B[0]; for (var i = 0; i < B.length; i++) if (t > B[i][0]) b = B[i]; return Math.round((b[1] + (t - b[0]) * b[2]) / 1e4) * 1e4; }

  // 평형을 보고 잡는 싱크대 길이(m). 실제 견적: 33㎡ 1.8m, 60㎡ 3.5m, 85㎡ 4.15m. 올림: 실제보다 짧게 잡히지 않게
  function sinkEst(A) { var ex = A.전용 || A.바닥 * 1.25; return Math.ceil(Math.max(2, Math.min(5.5, ex < 50 ? 3.3 - (50 - ex) * .076 : 2.05 + ex * .025)) * 10 - 1e-9) / 10; }
  function quote(A, works, o) {
    o = o || {}; var L = [], later = [], has = function (w) { return works.indexOf(w) >= 0; }, all = has('whole'), paper = all || has('paper'), floor = all || has('floor'), bath = all ? A.욕실 : has('bath') ? Math.min(Number(o.bath) || A.욕실, A.욕실) : 0, kit = all || has('kitchen');
    var add = function (w, t, n, s, q, u, p) { q = Math.round(q * 100) / 100; if (!(q > 0) || !(p > 0)) return; L.push({ w: all && w !== 'common' && w !== 'closet' ? 'whole' : w, 공종: t, 품목: n, 규격: s + (s ? ', ' : '') + '실측 뒤 정산', 수량: q, 단위: u, 단가: p, 금액: Math.round(q * p) }); };
    var ton = 0, trades = {}, pk = PAPER[o.paper] ? o.paper : 'silk', fk = FLOOR[o.floor] ? o.floor : 'gangmaru', hard = fk === 'gangmaru' || fk === 'tilemaru';
    // 도배
    if (paper) {
      var P = PAPER[pk], pp = P.p * A.도배바닥;
      if (P.roll) pp = Math.max(pp, (A.롤 + 1) * P.roll + 200000 + half(A.도배바닥 / 15) * 280000 + 150000);   // 디아망은 12-30 견적의 셈(롤 값 + 밑종이·퍼티·각대 + 도배 품)보다 작게 나오지 않게
      add('paper', '도배', '도배 — 벽·천장 ' + P.n, '벽과 천장 약 ' + r1(A.도배) + '㎡. 초배(삼중지), 부분 퍼티, 모서리 각대, 풀, 인건비 포함. 바닥 넓이(현관 포함)로 셈하는 금액', A.도배바닥, '㎡', P.roll ? Math.ceil(pp / A.도배바닥 / 100 - 1e-9) * 100 : P.p);
      if (o.strip !== false) add('paper', '도배', '기존 벽지 제거', '도배 넓이와 같음', A.도배, '㎡', 1500);
      if (!all) add('paper', '전기·조명', '화재·열감지기 교체', '천장 도배 때 떼고 새것으로', 1, '식', 175000);
      trades.도배 = 1; ton += .3;
    }
    // 바닥
    if (floor) {
      if (o.fstrip !== false) add('floor', '철거·폐기', '기존 바닥 철거와 면 고르기', '마루로 보고 셈함(본드 자국 갈기 포함). 장판이면 줄어듦', A.바닥, '㎡', all ? 15000 : Math.max(15000, Math.ceil((370000 / A.바닥 + 10000) / 100) * 100));   // 부분 공사는 철거 인력 2명 몫(37만)이 작은 집에서도 든다(12-23 부분 견적)
      add('floor', '바닥', '바닥재 — ' + FLOOR[fk].n, '자재, ' + (hard ? '본드' : '부자재') + ', 인건비 포함. 현관·욕실·발코니 제외', A.바닥, '㎡', FLOOR[fk].p);
      if (o.base !== false) { add('floor', '목공', '걸레받이 새로 설치', '벽 둘레에서 문 자리를 뺀 길이, 자투리 5% 포함', r1(A.걸레받이 * 1.05), 'm', 2800); add('floor', '목공', '걸레받이 고정재(본드·타카핀)', '', A.걸레받이, 'm', 1000); add('floor', '목공', '목공 기술자 — 걸레받이', '하루 320,000원', Math.max(1, half(A.걸레받이 / 60)), '일', 320000); trades.목공 = 1; }
      if (hard && !all && A.방문) { add('floor', '목공', '문 아래 재단과 문틀 아래 마감', '바닥 높이가 달라지는 문. 필요 없으면 뺌', A.방문, '짝', 47000); trades.목공 = 1; }
      add('floor', '철거·폐기', '난방 배관 손상 복구 예비비', '손상이 없으면 정산에서 뺌', 1, '식', 150000);
      trades.바닥 = 1; if (o.fstrip !== false) ton += A.바닥 * .022;
    }
    // 욕실 — 덧방이 기본(대표 2026-12-21). tear: 타일을 모두 뜯어내고 새로(실제 견적 12-09·12-10·12-27 의 줄)
    if (bath) {
      var tear = o.tear === true, td = half((tear ? 3 : 2.25) * bath), tp = tear ? 30000 : 27000, tn = tear ? '' : ' 덧방'; var sh = bath / (A.욕실 || 1), w = A.욕실벽 * sh * 1.1, f = A.욕실바닥 * sh * 1.1;
      if (tear) { add('bath', '철거·폐기', '욕실 ' + bath + '곳 전체 철거 — 벽·바닥 타일, 도기, 천장', '', bath * 2, '품', 200000); add('bath', '욕실', '욕실 방수 — 액체방수 2회와 도막방수', '', bath, '곳', 450000); add('bath', '욕실', '철거로 드러난 급수·급탕 배관 교체', '드러난 구간만', bath, '곳', 240000); }
      else add('bath', '철거·폐기', '욕실 ' + bath + '곳 도기·천장 떼어 내기', '벽·바닥 타일은 덧방. 현장 점검 뒤 전부 뜯는 것으로 바뀔 수 있음', bath * .5, '품', 200000);
      add('bath', '욕실', '욕실 벽 타일' + tn + ' 300×600 무광 포세린', '자투리 10% 포함', r1(w), '㎡', tp); add('bath', '욕실', '욕실 바닥 타일' + tn + ' 300×300 논슬립', '자투리 10% 포함', r1(f), '㎡', tp);
      add('bath', '욕실', '양변기(원피스 절수형)', '', bath, '개', 250000); add('bath', '욕실', '세면대(반다리형)', '', bath, '개', 200000); add('bath', '욕실', '세면 수전', '', bath, '개', 70000); add('bath', '욕실', '샤워 수전(해바라기 샤워 포함)', '', bath, '개', 150000);
      add('bath', '욕실', '도기 설치 실리콘·고정 앙카', '', bath, '곳', 9400); add('bath', '욕실', '설비 기술자 — 도기·수전 설치', '하루 320,000원', bath, '일', 320000);
      add('bath', '욕실', '욕실 평천장(점검구, 환풍기·등 자리 포함)', '', bath, '곳', 250000); add('bath', '욕실', '욕실 환풍기 교체(역류 방지)', '', bath, '대', 35000); add('bath', '욕실', '욕실 액세서리·거울 수납장·배수구', '', bath, '곳', 276000);
      add('bath', '타일', '타일 부자재 — 욕실', '압착 시멘트·세라픽스·줄눈·코너비드·커팅날', 1, '식', Math.ceil((w * 6935 + f * 14225) / 1000) * 1000);
      add('bath', '타일', '타일 기술자 — 욕실', '하루 350,000원', td, '일', 350000); add('bath', '타일', '타일 보조 — 욕실', '하루 170,000원', td, '일', 170000);
      if (!all) { add('bath', '전기·조명', '욕실 등과 환풍기 설치', '등 2개, 전기 기술자 0.5일', bath, '곳', 232000); }
      trades.욕실 = trades.타일 = trades.전기 = 1; ton += bath * (tear ? 1.25 : .35);
    }
    // 주방
    if (kit) {
      var est = A.전용 > 0 || A.바닥 > 0 || !(Number(o.sinkLen) >= 1.2) ? sinkEst(A) : 0, len = Number(o.sinkLen) >= 1.2 ? Math.max(est, Math.ceil(Math.min(24, Number(o.sinkLen)) * 10 - 1e-9) / 10) : est;   // 올림: 실제보다 짧게 잡히지 않게. 실제 견적: 33㎡ 1.8m, 60㎡ 3.5m, 85㎡ 4.15m
      if (!all) add('kitchen', '철거·폐기', '싱크대 상·하부장 철거', '', 2, '품', 185000);
      add('kitchen', '가구', '싱크대 상·하부장(무광 PET 도어, 국산 댐핑 경첩, 후드장 포함)', '길이 약 ' + len + 'm로 봄. 업체를 직접 정하셔도 됨', len, 'm', 812000); add('kitchen', '가구', '싱크대 상판 인조대리석', '', len, 'm', 266000);
      add('kitchen', '가구', '사각 싱크볼 공급·설치', '', 1, '개', 310000); add('kitchen', '가구', '주방 후드 교체(슬림형 600)', '', 1, '대', 350000);
      if (o.induc === true) { add('kitchen', '가구', '인덕션 설치·결선', '인덕션 본체는 고객 구매 또는 쓰던 것', 1, '식', 80000); add('kitchen', '설비', '주방 가스 배관 철거·막음', '', 1, '식', 150000); add('kitchen', '전기·조명', '인덕션 전용 회로 새로 놓기', '분전반에서 단독 회로, 전기 기술자 품 포함', 1, '회로', all ? 240000 : 400000); trades.전기 = 1; }
      else add('kitchen', '가구', '쿡탑 다시 설치·연결', '쿡탑 본체는 고객 구매 또는 쓰던 것', 1, '식', 80000);
      add('kitchen', '설비', '싱크대 배관 연결, 주방 수전 새로 설치', '', 1, '식', 425000);
      add('kitchen', '타일', '주방 벽 타일 덧방', '', r1(len * 1.15), '㎡', 27000); add('kitchen', '타일', '타일 부자재·기술자·보조 — 주방', '0.5일', 1, '식', 290000);
      trades.가구 = trades.타일 = trades.설비 = 1; ton += .5;
    }
    // 붙박이장·드레스룸 (2027-01-02, assets/closet_plan.js 가 잰 길이). 드레스룸과 서랍은 값을 매기지 않고 later 에 적는다
    if (has('closet') && !(Array.isArray(o.closet) && o.closet.length)) later.push('붙박이장·드레스룸(벽은 상담 때)');
    if (has('closet')) (Array.isArray(o.closet) ? o.closet : []).forEach(function (c) {
      var m = Math.ceil(Number(c.m) * 10 - 1e-9) / 10, at = c.방 ? ' — ' + c.방 : ''; if (!(m >= .4 && m <= 20)) return;
      if (c.k === '드레스룸') { later.push('드레스룸' + at + ' 약 ' + m + 'm'); return; }
      add('closet', '가구', '붙박이장 새로 제작·설치' + at, '길이 약 ' + m + 'm, 칸 ' + (c.칸 || []).length + '개(' + (c.칸 || []).join('·') + '), 여닫이 문. 업체를 직접 정하셔도 됨', m, 'm', 840000); trades.가구 = 1;
      if (Number(c.서랍) > 0) later.push('붙박이장 서랍' + at + ' ' + Math.round(c.서랍) + '칸'); });
    // 집 전체에만 드는 것
    if (all) {
      var lamp = Math.round(A.바닥 * .535) + 2 * bath, sw = Math.round(22 + A.바닥 * .25), days = half(lamp / 10 + .3);
      add('whole', '철거·폐기', '일반 철거 — 싱크대·신발장·문·걸레받이', '', 4, '품', 185000); add('whole', '철거·폐기', '양중 보조 — 자재·폐기물 나르는 인력', '', 1, '식', 170000); add('whole', '철거·폐기', '사다리차 1대', '못 닿으면 엘리베이터로 바꾸고 정산', 1, '대', 450000);
      add('whole', '전기·조명', '스위치·콘센트 전체 교체', '', sw, '개', 9000); add('whole', '전기·조명', '매입등 신설(LED 4인치)', '등, 천장 타공, 배선 포함', lamp, '개', 36000); add('whole', '전기·조명', '현관 센서등', '', 1, '개', 50000); add('whole', '전기·조명', '화재·열감지기 교체', '', 1, '식', 175000); add('whole', '전기·조명', '텔레비전·인터넷 단자 교체', '', 4, '개', 8000); add('whole', '전기·조명', '전기 기술자', '하루 320,000원', days, '일', 320000);
      if (A.방문) { add('whole', '목공', '방문·욕실문 교체 — 문짝·문틀·9미리 문선·손잡이·경첩', '', A.방문, '짝', 290000); add('whole', '목공', '목공 기술자 — 문', '하루 320,000원', half(A.방문 * .5), '일', 320000); add('whole', '목공', '목재·부자재', '', 1, '식', 150000); }
      var sl = Math.round(Math.max(1.8, Math.min(2, 1.8 + ((A.전용 || A.바닥 * 1.25) - 60) * .008)) * 10) / 10;   // 실제 견적: 52㎡ 1.7m, 60㎡ 1.5~1.9m, 85㎡ 2.0m
      add('whole', '가구', '신발장 새로 제작·설치', '약 ' + sl + 'm로 봄. 업체를 직접 정하셔도 됨', sl, 'm', 685000);
      if (A.현관) { add('whole', '타일', '현관 바닥 타일 덧방', '자투리 10% 포함', r1(A.현관 * 1.1), '㎡', 27000); add('whole', '타일', '타일 부자재·기술자·보조 — 현관', '0.5일', 1, '식', 290000); }
      if (A.발코니 > 2) { var pa = r1(A.발코니 + (A.발코니벽 || 0)), pn = '발코니 벽·천장 곰팡이 방지 수성 페인트'; if (pa * 8800 < 300000) add('whole', '도장', pn, '약 ' + pa + '㎡. 작은 발코니는 하루 기본 품', 1, '식', 300000); else add('whole', '도장', pn, '', pa, '㎡', 8800); }   // 실제 견적의 가장 작은 값 30만 원
      add('whole', '필름', '현관문 안쪽 필름(방염 인증)', '', 1, '식', 199300);
      trades.목공 = trades.전기 = trades.가구 = trades.필름 = trades.타일 = 1; if (A.발코니 > 2) trades.도장 = 1; ton += .3 + (A.방문 || 0) * .04;
    }
    if (L.length) {   // 어느 공사든 함께 드는 것
      var big = floor || bath || kit, wet = (bath ? 1 : 0) + (kit ? 1 : 0);
      add('common', '사전준비', '관리사무소 공사 신고·이웃 동의서, 엘리베이터·복도 보양', '보양재와 설치 인건비 포함', 1, '식', big ? 250000 : 200000); add('common', '사전준비', '착공 전 실측', '도면 수량을 실제 치수로 확정', 1, '식', 80000);
      add('common', '철거·폐기', '폐기물 운반·처리', '1톤 300,000원, 실제 나온 양으로 정산', Math.max(.5, Math.ceil(ton * 20 - 1e-9) / 20), '톤', 300000);
      if ((wet || (floor && o.fstrip !== false)) && !all) add('common', '철거·폐기', '양중 보조 — 자재·폐기물 나르는 인력', '', 1, '식', 170000);
      if (!all && (floor ? 1 : 0) + wet >= 2) add('common', '철거·폐기', '사다리차 1대', '못 닿으면 엘리베이터로 바꾸고 정산', 1, '대', 450000);   // 바닥·욕실·주방 가운데 둘 이상이면 실제 부분 견적에도 들어간다
      add('common', '마감', '자재 운반 운임', '공종마다 50,000원', Math.max(1, Object.keys(trades).length), '공종', 50000);
      if (wet || floor) add('common', '마감', '마감 실리콘', '', 1, '식', all || wet > 1 ? 230000 : wet ? 120000 : 80000);
      add('common', '마감', '마감 잔손·점검', '인도 전 하자 점검과 보수', 1, '식', 200000);
    }
    var sum = 0, by = {}, com = 0; L.forEach(function (x) { sum += x.금액; if (x.w === 'common') com += x.금액; else by[x.w] = (by[x.w] || 0) + x.금액; });
    return { 판: VER, 줄: L, 나중: later, 공사비: sum, 코디비: codi(sum), 현장관리비: pm(sum), 나눔: by, 공통: com };
  }
  return { ver: VER, quote: quote, codi: codi, pm: pm, PAPER: PAPER, FLOOR: FLOOR, sinkEst: sinkEst };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = JJStd;
