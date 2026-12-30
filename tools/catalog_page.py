# -*- coding: utf-8 -*-
"""데이터 카탈로그 쪽 data/catalog/index.html 을 만든다 (2026-12-26). 인쇄하면 그대로 A4 문서가 된다.
   숫자는 전부 data/catalog/numbers.json(catalog_data.py)과 견본 평형 자료에서 온다 — 이 파일에 숫자를 손으로 적지 않는다.
   쓰는 법: python3 tools/catalog_page.py
            python3 tools/catalog_page.py --out <파일>   보내는 판을 만들 때. 가격은 tools/price_table.py 한 곳에만 둔다"""
import argparse, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'tools'))
import live_numbers as LN
from apt_pages import plan_svg, plan_alt, esc
import plan_img, price_table, unit_name as U, data_words as W, data_pages as D
NOW, CONV, MAKE, TRY, OPEN, NOT = W.NOW, W.days(3), W.days(5), W.SOON, W.OPEN, W.SOON     # 상태 말은 data_words 의 것만 쓴다


def table(head, rows, cls='', right=()):
    c = lambda i: ' class="r"' if i in right else ''
    return ('<div class="tw"><table class="%s"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
        cls, ''.join(f'<th{c(i)}>{h}</th>' for i, h in enumerate(head)),
        ''.join('<tr>' + ''.join(f'<td{c(i)} data-h="{re.sub("<[^>]+>", "", head[i])}">{v}</td>' for i, v in enumerate(r)) + '</tr>' for r in rows)))


def plan(p, name, tn):
    """도면 그림(좌표가 남지 않게 그림으로 굽는다). 방 이름 자리는 단지 쪽 그림과 같은 규칙(plan_img.names)"""
    rooms = [(i, r['name'], r['area']) for i, r in enumerate(p['rooms']) if r['area'] > (1.8 if r['kind'] in ('현관', '욕실') else 2.5) and r['kind'] not in ('피트', '실외기실', '대피공간', '세대 밖')]
    return plan_img.inline(plan_svg(p), rooms, plan_alt(name, tn, p.get('sum') or {}, p['rooms']), maxw=1600, maxh=1400)


def bars(rows, unit):
    tot, mx = sum(v for _, v in rows), max(v for _, v in rows)
    return '<table class="bars">' + ''.join(f'<tr><th>{k}</th><td class="b"><i style="width:{v / mx * 100:.1f}%"></i></td><td class="r">{v:,}{unit}</td><td class="r q">{v / tot * 100:.1f}%</td></tr>' for k, v in rows) + '</table>'


def build():
    N = LN.J('catalog', 'numbers.json'); name, loc, t, q = LN.sample(); C = N['따로_확인한_값']; n = N['열린_평형']; ALL = N['단지_원천']
    f = lambda v: f'{v:,}'; pc = lambda v: f'{v / n * 100:.1f}%'; d = N['기준일']; day = f'{d[:4]}년 {int(d[5:7])}월 {int(d[8:])}일'
    m0, m1 = N['관리비_기준월'].split('~')
    st = lambda s: f'<b class="st{" on" if s in (NOW, W.NOW) else ""}">{s}</b>'
    goods = [
        ('주택형별 표준 물량표', '주택형', '방별 바닥·벽 면적, 둘레, 걸레받이 길이, 창·문 개수, 욕실 타일 면적', '표 파일, 엑셀', f'{f(n)}개 주택형', NOW),
        ('단지 기본자료', '단지', '주소, 세대수, 동수, 준공일, 난방·관리 방식, 분양·임대. 건축물대장의 구조·층수·연면적', '표 파일', f'{f(ALL)}개 단지<br><small>건축물대장 결합 {f(C["건축물대장_결합"])}개 단지</small>', MAKE),
        ('주택형별 캐드 도면', '주택형', '집지니가 다시 그린 도면. 벽·창·문·방을 층으로 나누고 바깥 치수와 방 이름을 넣음', '캐드 파일', f'{f(n)}개 주택형<br><small>요청 순으로 변환</small>', CONV),
        ('스케치업 입체 파일', '주택형', '벽, 문과 창, 주방과 욕실 기구를 세운 입체 모형. ' + W.SKP_HONEST + ' ' + W.SKP_SCOPE, '스케치업', '「배치 시안」 등급<br><small>「원본 치수 반영」 등급은 준비 중</small>', NOW),
        ('공정별 공사비 기준표', '항목', '공종별 물량 산식, 자재·노무 단가, 단가의 근거와 표본 수', '엑셀', f'{N["공종"]}개 공종, {N["공종_항목"]}개 항목<br><small>산식이 있는 항목 {N["공종_산식"]}개</small>', MAKE),
        ('공종별 실견적 단가', '항목', '단가의 가운데값과 표본 줄 수. 월별 지수는 아직 없음', '엑셀', f'{N["단가_표본항목"]}개 항목<br><small>실견적 표본이 있는 것</small>', TRY),
        ('노후 단지 분포', '시·군·구', '준공 연도 구간별 단지 수와 세대수', '엑셀', f'{f(N["준공확인_단지"])}개 단지<br><small>준공 연도가 확인된 곳</small>', MAKE),
        ('평형별 조명 배치 계산', '방', '매입등 개수, 바닥 평균 밝기, 권장 밝기와의 차이', '엑셀', '견본 1개 주택형', TRY),
        ('단지 관리비', '단지·월', '항목별 관리비, 비슷한 단지 10곳과의 비교 지수', '표 파일', f'{f(N["관리비_단지"])}개 단지<br><small>{m0[:4]}년 {int(m0[4:])}~{int(m1[4:])}월, 새 달 갱신 준비 중</small>', W.days(5)),
        ('공용부 공사·용역 입찰', '입찰 건', '공고 제목, 공종, 공고일과 마감일, 낙찰·유찰', '표 파일', f'{f(N["입찰_건"])}건<br><small>전국, 2024~2026년</small>', W.days(3)),
        ('외벽 물량과 낙찰 참고값', '동, 낙찰 건', '둘레, 높이, 외벽 겉넓이, 옥상 자리 넓이. 외벽·옥상·주차장 건별 낙찰', '표 파일', f'{f(N["입체_단지"])}개 단지', W.NOW),
        ('단지 건물 입체', '동', '동별 외곽 도형, 층수, 높이', '글자 자료', f'{f(N["입체_단지"])}개 단지', TRY),
        ('연동창구', '건', f'단지를 찾아 {W.GET_USE}를 받아 가는 창구. 방별 물량은 준비 중', '글자 자료', f'{f(n)}개 주택형', OPEN),
        (W.USAGE[0], '건', W.USAGE[1], '글자 자료', '연동창구 이용 고객', W.USAGE[2]),
        ('실내 공사 수요 집계', '지역·분기', '의뢰를 지역·평형·예산 구간으로 묶은 집계', '엑셀', '표본 부족', NOT)]
    IN = [r for r in q['방'] if r['종류'] not in ('실외기실', '피트', '대피공간', '세대 밖')]; INSUM = sum(r['area'] for r in t['plan']['rooms'] if r['kind'] not in ('발코니', '실외기실', '피트', '대피공간', '세대 밖')); dash = '<span class="na">해당 없음</span>'
    x = lambda v: dash if v is None else f'{v:.1f}'
    rooms = [(r['이름'], x(r['바닥']), x(r['둘레']), x(r['벽_전체']), x(r['벽_순']), x(r['걸레받이'])) for r in IN]
    first, bal = IN[0], next(r for r in IN if r['종류'] == '발코니'); z = lambda k: f'{first["이름"]} {first[k]:.1f}'
    spec = [('단지 번호', '국토교통부 공동주택 단지 번호', '글자', LN.SAMPLE[0]), ('주택형 이름', '단지 안에서 주택형을 가르는 이름. 숫자는 공급면적(㎡)', '글자', t['이름']),
            ('전용면적', '세대 전용면적', '㎡', t['전용']), ('원본 맞춤 점수', '다시 그린 도면이 원본 평면과 닮은 정도', '점', t['점수']),
            ('공간 이름·종류', '거실, 방, 주방, 욕실, 현관, 드레스룸, 복도, 알파룸, 수납, 다용도실, 대피공간, 발코니, 실외기실, 피트, 기타', '글자', '안방, 방'),
            ('바닥 면적', '벽 안쪽을 잰 넓이', '㎡', z('바닥')), ('둘레', '공간 테두리 길이', 'm', z('둘레')),
            ('벽 면적(전체)', '둘레 × 천장 높이 2.3m', '㎡', z('벽_전체')), ('벽 면적(창·문 뺌)', '전체에서 창·문 넓이를 뺀 값', '㎡', z('벽_순')),
            ('걸레받이', '둘레에서 문 폭을 뺀 길이. 거실·방·주방·드레스룸만', 'm', z('걸레받이')), ('발코니 면적', '방과 따로 잡은 발코니 넓이', '㎡', f'{bal["이름"]} {bal["바닥"]:.1f}'),
            ('욕실 타일', '욕실 바닥과 벽의 타일 넓이', '㎡', f'바닥 {q["욕실바닥타일"]:.1f}, 벽 {q["욕실벽타일"]:.1f}'), ('넓이 기준', '바닥 면적을 잰 자리. 모든 줄이 같음', '글자', '벽 안쪽'), ('창·문 개수', '세대 전체', '개', f'세대 전체 창 {q["창"]}, 문 {q["문"]}')]
    sc = dict(map(tuple, N['점수'])); cnt = lambda v: f'{f(v)}개 ({pc(v)})'
    sido = [(s, f(a), f(o), f(ty)) for s, a, o, ty in N['시도별']] + [('<b>합계</b>', f'<b>{f(ALL)}</b>', f'<b>{f(N["열린_단지"])}</b>', f'<b>{f(n)}</b>')]
    assert not N['시도_미분류'][0] and sum(r[1] for r in N['시도별']) == ALL and sum(r[3] for r in N['시도별']) == n, '시·도 합이 전체와 다름'
    T, R, S, A, K, X = price_table.blocks(table); GS = price_table.goods_state(table); G = price_table.goods_blocks(table, 'h3', '/')
    body = f'''
<section class="p first">
  <p class="doc">데이터 카탈로그 <span>기준일 {day}</span></p>
  <h1>수도권 아파트 평면 자료 카탈로그</h1>
  <p class="lead">평수가 같아도 집마다 벽 넓이가 다릅니다. 집지니는 서울·경기·인천 아파트의 평면을 다시 그리고, 그 도면에서 방별 넓이와 물량을 계산해 주택형 단위로 공급합니다.</p>
  {table(['구분', '수', '설명'], [('평면 자료가 있는 단지', f'<b class="g">{f(N["열린_단지"])}</b>', f'수도권 {f(ALL)}개 단지의 {N["열린_단지"] / ALL * 100:.0f}%. 국토교통부 공동주택 목록 기준'), ('평면 자료가 있는 주택형', f'<b class="g">{f(n)}</b>', f'원본 맞춤 점수 {N["점수_최저"]}점 이상만 공개'), ('공사비 기준표 공종', f'<b class="g">{N["공종"]}</b>', f'세부 항목 {N["공종_항목"]}개')], 'key', (1,))}
  <p class="nt">{W.ACC}<br>치수로 잡은 주택형이 {cnt(N["축척_치수"])}, 전용면적에 맞춘 주택형이 {cnt(N["축척_전용면적"])}입니다.<br>원본 맞춤 점수는 원본 평면과 닮은 정도입니다. 실제 집과의 오차가 아닙니다.</p>
</section>
<section class="p flow">
  <h2>1. 보유 범위</h2>
  <table class="bars cov">{''.join(f'<tr><th>{k}</th><td class="b"><i style="width:{v / ALL * 100:.1f}%"></i></td><td class="r">{f(v)}단지</td><td class="r q">{v / ALL * 100:.1f}%</td><td class="r q">{w}</td></tr>' for k, v, w in (('수도권 전체', ALL, ''), ('도면 공개', N['열린_단지'], f(n) + ' 주택형')))}</table>
  <p class="nt">{W.have(N)} 수시로 추가하며 {W.GRADE}</p>
  {table(['시·도', '전체 단지', '평면 자료가 있는 단지', '주택형'], sido, 'num', (1, 2, 3))}
  <div class="two"><div><h3>전용면적별 주택형 수</h3>{bars(N['면적대'], '')}</div><div><h3>준공 연대별 단지 수</h3>{bars(N['준공'], '')}</div></div>
  <p class="nt">시·군·구별 세부표는 계약 협의 때 드립니다.</p>
  {f'<h3>수도권 밖 보유분</h3><p class="nt">{W.local_have()}</p>' if W.local_have() else ''}
</section>
<section class="p">
  <h2>2. 자료 목록</h2>
<p>「지금 제공」은 바로 드릴 수 있는 자료이고, 「주문 뒤 영업일」은 주문을 받아 그 날수 안에 드립니다. 「계약 뒤 개통」은 계약하신 뒤 열어 드리는 연동창구입니다.</p>
  {table(['자료', '단위', '들어 있는 항목', '형식', '범위', '상태'], [(f'<b>{a}</b>', b, c, e, h, st(s)) for a, b, c, e, h, s in goods], 'goods')}
  <p class="nt">단지 기본자료, 건축물대장, 관리비, 입찰은 국토교통부 공개 자료를 바탕으로 합니다. 관리비와 입찰은 공공 자료 이용 조건을 확인한 뒤 계약합니다. 표 파일(.csv)은 엑셀에서, 캐드 파일(.dwg, .dxf)은 오토캐드에서 열립니다. 글자 자료는 제이슨 형식(.json) 파일로, 프로그램에서 바로 읽습니다.</p>
</section>
<section class="p">
  <h2>3. 견본 한 주택형</h2>
  <p>{esc(loc)} {esc(name)} {esc(U.label(t))}. 도면과 표는 같은 자료입니다.</p>
  <figure>{plan(t['plan'], name, U.paren(t))}<figcaption>그림 1. 집지니가 다시 그린 도면. 원본 평면 그림은 제공하지 않으며, 다시 그린 도면과 계산값을 드립니다.</figcaption></figure>
</section>
<section class="p flow">
  <h3>방별 물량표</h3>
  {table(['공간', '바닥 ㎡', '둘레 m', '벽 전체 ㎡', '벽 창·문 뺌 ㎡', '걸레받이 m'], rooms, 'num rooms', (1, 2, 3, 4, 5))}
  <p class="nt">발코니를 뺀 방 넓이의 합은 {INSUM:.1f}㎡로, 전용면적의 {INSUM / t['전용'] * 100:.1f}%입니다. 나머지는 세대 안 칸막이벽 몫입니다.</p>
  <p class="nt">세대 전체의 문은 {q['문']}개, 창은 {q['창']}개입니다.</p>
</section>
<section class="p">
  <h3>자료 항목 명세</h3>
  {table(['항목', '뜻', '단위', '예시값'], [(f'<b>{a}</b>', b, c, e) for a, b, c, e in spec], 'spec')}
</section>
<section class="p flow">
  <h2>4. 만드는 방법과 품질 기준</h2>
  {table(['단계', '하는 일'], [('<b>자료 맞추기</b>', '주택형별 평면과 단지 공개 자료를 단지 번호로 맞춥니다.'), ('<b>인식</b>', '벽, 창, 문, 방을 찾아 집지니 도면으로 다시 그립니다.'), ('<b>채점</b>', '다시 그린 도면을 원본 평면과 겹쳐 100점 만점으로 잽니다.'), ('<b>공개</b>', '85점 이상인 주택형을 올립니다. 주방 크기, 창 없는 방, 욕실 수를 자동으로 검사하지만 놓치는 것이 있어 5번에 적었습니다.')], 'step')}
</section>
<section class="p flow">
  <h3>품질 관리</h3>
  {LN.quality_html(N, lambda head, rows: table(head, rows, 'step'))}
  <div class="qn">{''.join(f'<p>{x}</p>' for x in LN.quality_note(N)[1:])}</div>
</section>
<section class="p flow">
  <h3>측정값</h3>
  {table(['항목', '값', '잰 방법'], [
      ('원본 맞춤 점수 가운데값', f'{N["점수_가운데"]}점', f'공개 주택형 {f(n)}개 전부, 자동 채점'),
      ('90점 이상인 주택형', pc(sc['95점 이상'] + sc['90~94점']), '위와 같음'),
      ('발코니가 방과 따로 잡힌 주택형', cnt(N['발코니_평형']), '공개 주택형 전부를 셈'),
      ('현장 실측과의 면적 오차', '측정 중', '잰 값이 모이면 적습니다')], 'meas')}
</section>
<section class="p flow">
  <h2>5. 알아 두실 한계</h2>
  {table(['구분', '내용'], [
      ('<b>축척과 면적</b>', '도면 치수로 잡았는지 전용면적에 맞췄는지 주택형 자료마다 적어 둡니다. 물량 검토와 예산용이며 발주 전에는 현장에서 재야 합니다.'),
      ('<b>창·문 크기</b>', '문 폭은 표준값입니다. 방 900㎜, 욕실 750㎜, 드레스룸 800㎜, 현관 1,000㎜를 씁니다. 높이도 평면에 없어 창 1.2m, 발코니 창 2.1m, 문 2.1m로 놓습니다.'),
      ('<b>기본형·확장형</b>', '주택형마다 도면 한 가지이며 발코니 넓이는 칸마다 따로 드립니다. 구분 표시는 ' + W.form_have(N) + '에 있습니다. ' + W.FORM_HOW + ' ' + W.FORM_SCOPE + ' ' + W.FORM_NONE + ' 확장형 도면은 준비하고 있습니다.'),
      ('<b>방 넓이 기준</b>', LN.area_note(N).replace(W.ACC + ' ', '')),
      ('<b>이름 없는 칸</b>', '쓰임을 정하지 못한 칸은 「기타」로 적습니다.'),
      ('<b>빠진 공간</b>', '원본 평면에서 따로 나누지 못한 공간은 옆 공간에 합쳐져 있거나 빠져 있을 수 있습니다. 쓰실 주택형은 견본으로 먼저 확인해 주세요.'),
      ('<b>검수&nbsp;전 표시</b>', '사람이 한 장씩 확인하기 전인 주택형입니다. 견적에 쓰면 현장 실측 뒤 정산합니다.'),
      ('<b>갱신</b>', '수시로 추가하며 ' + W.GRADE)], 'step')}
</section>
<section class="p flow">
  <h2>6. 받는 방법</h2>
  {table(['구분', '화면 끼워 넣기', '연동창구', '파일'], [
      ('<b>방식</b>', '집지니 화면을 상대 누리집 안에 띄움', '상대 프로그램이 자료를 불러감', '정한 범위를 파일로 드림. 구입형과 혼합형'),
      ('<b>맞는 쓰임</b>', '고객에게 도면과 물량을 보여 줌', '견적·주문 프로그램에 붙임', '분석, 내부 검토'),
      ('<b>상대가 할 일</b>', '쪽에 한 줄 넣기', '프로그램 개발', '파일 열기'),
      ('<b>받는 것</b>', '협의', f'건당 이용: {W.GET_USE}<br>범위 구독: 여기에 방 경계 좌표', W.GET_BUY), ('<b>상태</b>', NOT, OPEN, '7번 표의 상태를 따름')], 'way')}
</section>
<section class="p flow" id="price">
  <h2>7. 이용 방식과 가격</h2>
  <p>금액은 모두 부가세 별도입니다. 상품별 설명은 <a href="/sketchup.html">스케치업 입체 파일</a>, <a href="/data-api.html">연동창구</a>, <a href="/data-faq.html">자주 묻는 질문</a>에, 단지와 공사 자료는 <a href="/data-price.html">가격표</a>에 있습니다.</p>
  {T}
  {R}
</section>
<section class="p flow">
  {S}
</section>
<section class="p flow">
  {A}
</section>
<section class="p flow">
  {K}
</section>
<section class="p flow">
  {X}
</section>
<section class="p flow" id="goods">
  <h3>단지·공사 자료</h3>
  {GS}
  <p class="nt">공용부 공사와 관리비·운영 자료는 {W.PUB}</p>
</section>
<section class="p flow">
  {G[0]}
</section>
<section class="p flow">
  {G[1]}
</section>
<section class="p flow">
  {G[2]}
</section>
<section class="p flow">
  {G[3]}
</section>
<section class="p flow">
  {G[4]}
</section>
<section class="p flow" id="terms">
  <h2>8. 이용 조건과 진행 순서</h2>
  <p>상업 이용 허락 범위와 재배포 조건은 계약서에서 정합니다.</p>
  {table(['순서', '내용'], [
      ('<b>1. 문의</b>', '필요한 자료, 지역, 쓰실 곳을 알려 주십니다.'), ('<b>2. 견본 제공 확인서</b>', '견본을 드리기 전에 받습니다.'), ('<b>3. 견본</b>', f'주택형 {price_table.SAMPLES}개의 물량표와 도면을 무료로 드립니다.'),
      ('<b>4. 계약</b>', f'이용 방식과 범위를 정합니다. 범위 구독은 최소 {price_table.MIN_MONTHS}개월입니다.')], 'step')}
</section>
<section class="p flow">
  <h2>9. 문의처</h2>
  {table(['구분', '내용'], [('<b>문의 양식</b>', '<a href="https://jipjini.com/data.html#buy">집지니 데이터 구입 문의</a>'), ('<b>전자우편</b>', '<a href="mailto:thecloudstay@gmail.com">thecloudstay@gmail.com</a>'), ('<b>사업자</b>', '집지니, 대표 박찬영, 사업자등록번호 874-10-00088')], 'step')}
</section>'''
    return page(body, f(N['열린_단지']), f(n))


def page(body, apts='', types=''):
    return f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>아파트 평면 자료 카탈로그 — 항목·보유 범위·가격표 | 집지니 데이터</title>
<meta name="description" content="수도권 아파트 {apts}단지 {types} 주택형의 방별 넓이, 벽·걸레받이 물량, 캐드 도면, 스케치업 입체 파일. 자료 항목과 시·도별 보유 수, 견본 한 주택형, 품질 기준과 한계, 가격표를 한 문서에 담았습니다.">
<link rel="canonical" href="https://jipjini.com/data/catalog/">
<meta property="og:type" content="website"><meta property="og:site_name" content="집지니"><meta property="og:title" content="아파트 평면 자료 카탈로그 — 항목·보유 범위·가격표"><meta property="og:description" content="수도권 {apts}단지 {types} 주택형. 자료 항목, 견본, 품질 기준, 가격표"><meta property="og:url" content="https://jipjini.com/data/catalog/"><meta property="og:image" content="https://jipjini.com/assets/data/og-data.png"><meta name="twitter:card" content="summary_large_image">
{D.ld_tag(D.crumb(("데이터 카탈로그", "data/catalog/")))}
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<header><a href="/" class="brand"><span>집</span>집지니</a><nav><a href="/data.html">자료 소개</a><a href="/sketchup.html">스케치업</a><a href="/data-faq.html">질문</a><button type="button" onclick="print()">인쇄</button><a href="/data.html#buy" class="go">견본 문의</a></nav></header>
<main>{body}</main>
<footer>집지니 · 사업자등록번호 874-10-00088 · thecloudstay@gmail.com</footer>
</body>
</html>
'''


CSS = '''
*{box-sizing:border-box;margin:0;padding:0}
body{background:#fff;color:#1C1F1B;font:400 16px/1.8 "IBM Plex Sans KR",-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;word-break:keep-all;overflow-wrap:break-word;font-variant-numeric:tabular-nums}
a{color:inherit}
header{display:flex;justify-content:space-between;align-items:center;max-width:960px;margin:0 auto;padding:18px 24px;border-bottom:1px solid #DCDFD8}
.brand{display:flex;gap:9px;align-items:center;font-weight:700;font-size:18px;text-decoration:none}
.brand span{width:28px;height:28px;border-radius:4px;background:#1F5E2E;color:#fff;display:grid;place-items:center;font-size:15px}
nav{display:flex;gap:22px;align-items:center;font-size:15px;color:#6B7067}
nav a{text-decoration:none}nav button{font:inherit;color:inherit;background:none;border:0;cursor:pointer}
nav .go{color:#fff;background:#1C1F1B;padding:7px 14px;border-radius:4px;font-weight:600}
main{max-width:960px;margin:0 auto;padding:0 24px 40px}
.p{padding-top:72px}.p.first{padding-top:56px}
.p>h3:first-child{margin-top:-16px}
.doc{font-weight:600;font-size:15px}.doc span{font-weight:400;color:#6B7067;margin-left:14px}
h1{font-size:40px;line-height:1.35;font-weight:700;letter-spacing:-.8px;margin:14px 0 26px;text-wrap:balance}
h2{font-size:26px;line-height:1.4;font-weight:600;letter-spacing:-.4px;margin-bottom:16px}
h2.gap{margin-top:64px}
h3{font-size:18px;line-height:1.5;font-weight:600;margin:36px 0 12px}
p{max-width:40em;margin-bottom:14px;text-wrap:pretty}
.lead{font-size:18px}
.nt{font-size:14px;color:#6B7067;margin-top:14px}
.tw{margin-top:22px}
h3+.tw{margin-top:0}
table{width:100%;border-collapse:collapse;font-size:15px;line-height:1.65}
.tw thead th{font-weight:500;font-size:14px;color:#6B7067;text-align:left;border-bottom:1px solid #1C1F1B;padding:8px 10px;vertical-align:bottom}
.tw td{border-bottom:1px solid #DCDFD8;padding:11px 10px;vertical-align:top}
.tw th:first-child,.tw td:first-child{padding-left:0}.tw th:last-child,.tw td:last-child{padding-right:16px}.tw .r:last-child{padding-right:0}
.tw .r{text-align:right;white-space:nowrap}
td b{font-weight:600}td small{font-size:13px;color:#6B7067}
.na{color:#6B7067;font-size:13.5px}
.key{max-width:720px}.key .r{padding-right:36px}
.g{font-size:26px;font-weight:300;color:#1F5E2E;line-height:1.3}.key td{vertical-align:middle}
.st{white-space:nowrap;color:#6B7067;font-weight:500}.st.on{color:#1C1F1B;font-weight:700}
.goods td:nth-child(1){width:19%}.goods td:nth-child(2){width:9%}.goods td:nth-child(4){width:14%}.goods td:nth-child(5){width:19%}.goods td:nth-child(6){width:10%}
.step td:first-child{width:22%}.spec td:nth-child(1){width:22%}.spec td:nth-child(3){width:9%}.spec td:nth-child(4){width:22%}
.cov{margin:22px 0 14px}.bars.cov th{width:104px}.bars.cov .r{width:104px}.bars.cov .r.q{width:104px;white-space:nowrap}.qn{margin-top:20px}.qn p{font-size:15px;max-width:none;margin-bottom:8px}.meas td:first-child{width:36%}.meas td:nth-child(2){width:26%}.way td:first-child{width:18%}.way td{width:27%}
.num th:not(:first-child),.num td:not(:first-child){width:15%}.rooms th:not(:first-child),.rooms td:not(:first-child){width:13.5%}.tight td{padding-top:7px;padding-bottom:7px}.tight td:first-child{width:28%}
.two{display:grid;grid-template-columns:1fr 1fr;gap:48px;margin-top:12px}
.bars{font-size:14.5px}.bars th{font-weight:400;text-align:left;white-space:nowrap;width:92px;padding:7px 0}.bars td{padding:7px 0}
.bars .b{padding:0 12px}.bars i{display:block;height:9px;background:#1C1F1B}
.bars .r{text-align:right;width:52px}.bars .q{color:#6B7067;width:54px}
.soon{font-size:14px;font-weight:400;color:#6B7067;margin-left:8px;white-space:nowrap}.amt{color:#1F5E2E}.soon.on{color:#1C1F1B;font-weight:600}.on{white-space:nowrap}.off{color:#6B7067;white-space:nowrap}.cm{display:none}.tw .price3 th:nth-child(n+2),.tw .price3 td:nth-child(n+2){width:26%}.tw .four th:nth-child(n+2),.tw .four td:nth-child(n+2){width:12%}.in{display:block;margin-top:2px}.tw .price2 th:nth-child(2),.tw .price2 td:nth-child(2){width:40%}.tw .area th:nth-child(n+2),.tw .area td:nth-child(n+2){width:20%}.ex small{margin-left:6px;white-space:nowrap}.area small{white-space:nowrap}
figure{margin-top:22px}figure img{width:100%;height:auto;max-height:640px;object-fit:contain;display:block}
figcaption{font-size:14px;color:#6B7067;margin-top:14px}
footer{max-width:960px;margin:40px auto 0;padding:20px 24px 48px;border-top:1px solid #DCDFD8;font-size:14px;color:#6B7067}
@media screen and (max-width:720px){
 header{padding:14px 18px}nav{gap:14px}nav button,nav a:not(.go):not(:first-child){display:none}main{padding:0 18px 32px}footer{padding:18px}
 h1{font-size:30px}h2{font-size:23px}.lead{font-size:17px}.p{padding-top:56px}.two{grid-template-columns:1fr;gap:8px}
 .goods,.spec,.meas,.way,.step,.price{display:block}.goods thead,.spec thead,.meas thead,.way thead,.step thead,.price thead{display:none}
 .goods tbody,.spec tbody,.meas tbody,.way tbody,.step tbody,.price tbody{display:block;border-top:1px solid #1C1F1B}
 .goods tr,.spec tr,.meas tr,.way tr,.step tr,.price tr{display:block;padding:14px 0;border-bottom:1px solid #DCDFD8}
 .tw .goods td,.tw .spec td,.tw .meas td,.tw .way td,.tw .step td,.tw .price td{display:grid;grid-template-columns:92px 1fr;gap:0 10px;border:0;padding:3px 0;width:auto!important;text-align:left;white-space:normal}
 .goods td::before,.spec td::before,.meas td::before,.way td::before,.price td::before{content:attr(data-h);color:#6B7067;font-size:14px}
 .goods td br{display:none}.goods td small{grid-column:2}.goods td small::before{content:""}
 .tw .step td{display:block}.tw .goods td:first-child,.tw .spec td:first-child,.tw .meas td:first-child,.tw .way td:first-child,.tw .price td:first-child{display:block;font-size:16px;padding-bottom:5px}
 .goods td:first-child::before,.spec td:first-child::before,.meas td:first-child::before,.way td:first-child::before,.price td:first-child::before{content:none}
 .tw .area th:nth-child(n+2),.tw .area td:nth-child(n+2){width:23%}.area th small{display:block}.ex small{display:block;margin-left:0}
 .bars.cov .b{display:none}.bars.cov .r,.bars.cov .r.q{width:auto}
 .num,.num thead th{font-size:13.5px}.num td,.num thead th{padding-left:4px;padding-right:4px}.num thead th{white-space:normal!important}.key .r{padding-right:14px}
}
@page{size:A4;margin:17mm 17mm 18mm}
@media print{
 body{font-size:10.5pt;line-height:1.7;-webkit-print-color-adjust:exact;print-color-adjust:exact}
 nav,footer{display:none}header{padding:0 0 10px;max-width:none}main{max-width:none;padding:0}
 .p{padding-top:0;break-before:page}.p.first,.p.flow{break-before:auto}.p.flow{break-inside:avoid}.p.first{padding-top:26px}.p.flow{padding-top:26px}
 .p>h3:first-child{margin-top:0}
 h1{font-size:22pt;margin:8px 0 14px}h2{font-size:16pt;break-after:avoid}h3{font-size:12pt;margin-top:24px;break-after:avoid}h2.gap{margin-top:40px}
 .lead{font-size:11.5pt}table{font-size:9.6pt;line-height:1.6}.tw thead th{font-size:9pt}.nt,figcaption{font-size:9pt}td small,.na{font-size:8.6pt}.bars{font-size:9.4pt}
 .tw td{padding:7px 8px}.tw .rooms td{padding-top:3px;padding-bottom:3px}.bars th,.bars td{padding:4px 0}.bars .b{padding:4px 12px}.tw .num td{padding-top:4.5px;padding-bottom:4.5px}.tw .num.rooms td{padding-top:3px;padding-bottom:3px}.p.flow h3:first-child{margin-top:0}.two{margin-top:16px}tr,figure,.two>div{break-inside:avoid}thead{display:table-header-group}
 figure img{max-height:80mm}.g{font-size:15pt}a{text-decoration:none}.two{gap:32px}.bars th{width:80px}
}
'''

if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--out', default=os.path.join(ROOT, 'data', 'catalog', 'index.html')); a = a.parse_args()
    h = build(); open(a.out, 'w', encoding='utf-8').write(h); print('카탈로그', a.out)
