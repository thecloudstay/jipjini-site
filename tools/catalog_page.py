# -*- coding: utf-8 -*-
"""데이터 카탈로그 쪽 data/catalog/index.html 을 만든다 (2026-12-26). 인쇄하면 그대로 A4 문서가 된다.
   숫자는 전부 data/catalog/numbers.json(catalog_data.py)과 견본 평형 자료에서 온다 — 이 파일에 숫자를 손으로 적지 않는다.
   쓰는 법: python3 tools/catalog_page.py
            python3 tools/catalog_page.py --out <파일> --extra <끼울 조각.html>   보내는 판(가격표는 저장소 밖 조각에 둔다)"""
import argparse, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'tools'))
import live_numbers as LN
from apt_pages import plan_svg, esc
NOW, TRY, NOT = '지금 제공', '시험 제공', '준비 중'


def table(head, rows, cls='', right=()):
    c = lambda i: ' class="r"' if i in right else ''
    return ('<div class="tw"><table class="%s"><thead><tr>%s</tr></thead><tbody>%s</tbody></table></div>' % (
        cls, ''.join(f'<th{c(i)}>{h}</th>' for i, h in enumerate(head)),
        ''.join('<tr>' + ''.join(f'<td{c(i)} data-h="{re.sub("<[^>]+>", "", head[i])}">{v}</td>' for i, v in enumerate(r)) + '</tr>' for r in rows)))


def plan(p):
    """도면 그림 — 방 이름을 벽에서 가장 먼 자리에 놓는다(단지 쪽 그림은 꼭짓점 평균이라 좁은 발코니에서 벽과 겹쳤다)"""
    s = re.sub(r'<text.*?</text>', '', plan_svg(p)); w = float(re.search(r'viewBox="\S+ \S+ (\S+)', s).group(1)); fs = w / 40; o = ''
    def dist(x, y, P):
        ins, best = False, 1e9
        for (ax, ay), (bx, by) in zip(P, P[1:] + P[:1]):
            if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax: ins = not ins
            L = (bx - ax) ** 2 + (by - ay) ** 2; k = max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L)) if L else 0
            best = min(best, ((x - ax - k * (bx - ax)) ** 2 + (y - ay - k * (by - ay)) ** 2) ** .5)
        return best if ins else -best
    for r in p['rooms']:
        if r['area'] <= 3: continue
        X, Y = [q[0] for q in r['pts']], [q[1] for q in r['pts']]; cx, cy = (min(X) + max(X)) / 2, (min(Y) + max(Y)) / 2
        _, x, y = max((dist(a, b, r['pts']) - .02 * (abs(a - cx) + abs(b - cy)), a, b)
                      for a in range(min(X) + 3, max(X), 6) for b in range(min(Y) + 3, max(Y), 4))
        o += f'<text x="{x}" y="{y - 1:.0f}" text-anchor="middle" font-size="{fs:.1f}" font-weight="600" fill="#1C1F1B">{esc(r["name"])}</text><text x="{x}" y="{y + fs * .95:.0f}" text-anchor="middle" font-size="{fs * .82:.1f}" fill="#4E534B">{r["area"]:.1f}㎡</text>'
    return s.replace('</svg>', o + '</svg>')


def bars(rows, unit):
    tot, mx = sum(v for _, v in rows), max(v for _, v in rows)
    return '<table class="bars">' + ''.join(f'<tr><th>{k}</th><td class="b"><i style="width:{v / mx * 100:.1f}%"></i></td><td class="r">{v:,}{unit}</td><td class="r q">{v / tot * 100:.1f}%</td></tr>' for k, v in rows) + '</table>'


def build(extra=''):
    N = LN.J('catalog', 'numbers.json'); name, loc, t, q = LN.sample(); C = N['따로_확인한_값']; Q = N['구성검사']; W = N['물량']; n = N['열린_평형']
    f = lambda v: f'{v:,}'; d = N['기준일']; day = f'{d[:4]}년 {int(d[5:7])}월 {int(d[8:])}일'; g = N['마지막_공개']; gday = f'{int(g[5:7])}월 {int(g[8:])}일'
    m0, m1 = N['관리비_기준월'].split('~')
    st = lambda s: f'<b class="st{" on" if s == NOW else ""}">{s}</b>'
    goods = [
        ('평형별 표준 물량표', '평형', '방별 바닥·벽 면적, 둘레, 걸레받이 길이, 창·문 개수, 욕실 타일 면적', '엑셀, CSV', f'{f(n)}개 평형', NOW),
        ('평형별 재작도 도면', '평형', '벽·창·문·방을 층으로 나눈 도면. 바깥 치수와 방 이름 포함', '오토캐드(DWG·DXF)', f'{f(n)}개 평형<br><small>완성 파일 {N["캐드_평형"]}개, 나머지는 주문 뒤 변환</small>', NOW),
        ('단지 기본자료', '단지', '주소, 세대수, 동수, 준공일, 난방·관리 방식, 분양·임대. 건축물대장의 동별 구조·층수·연면적', 'CSV', f'{f(N["전체_단지"])}개 단지<br><small>건축물대장 결합 {f(C["건축물대장_결합"])}개 단지</small>', NOW),
        ('공정별 공사비 기준표', '항목', '공종별 물량 산식, 자재·노무 단가, 단가의 근거와 표본 수', '엑셀', f'{N["공종"]}개 공종<br>{N["공종_항목"]}개 항목', NOW),
        ('공종별 실견적 단가', '항목', '단가의 중앙값·최저·최고, 표본 줄 수. 월별 지수는 아직 없음', '엑셀', f'실견적 {N["실견적_건"]}건', TRY),
        ('노후 단지 분포', '시·군·구', '준공 연도 구간별 단지 수와 세대수', 'CSV, 엑셀', f'{f(N["준공확인_단지"])}개 단지<br><small>준공 연도가 확인된 곳</small>', TRY),
        ('평형별 조명 배치 계산', '방', '매입등 개수, 바닥 평균 밝기, 권장 밝기와의 차이', '엑셀', '견본 1개 평형', TRY),
        ('단지 관리비', '단지·월', '항목별 관리비, 비슷한 단지 10곳과의 비교 지수', 'CSV', f'{f(N["관리비_단지"])}개 단지<br><small>{m0[:4]}년 {int(m0[4:])}~{int(m1[4:])}월</small>', TRY),
        ('공용부 공사·용역 입찰', '입찰 건', '공고 제목, 공종, 공고일과 마감일, 낙찰·유찰', 'CSV', f'{f(N["입찰_건"])}건<br><small>전국, 2024~2026년</small>', TRY),
        ('단지 건물 입체', '동', '동별 외곽 도형, 층수, 높이', 'JSON', f'{f(N["입체_단지"])}개 단지', TRY),
        ('연동창구(API)', '호출', '단지·평형을 골라 물량과 도면을 불러오는 기능', 'JSON', '개통 전', NOT),
        ('실내 공사 수요 집계', '지역·분기', '의뢰를 지역·평형·예산 구간으로 묶은 집계', '엑셀', '표본 부족', NOT)]
    IN = [r for r in q['방'] if r['종류'] not in ('실외기실', '피트')]; dash = '<span class="na">해당 없음</span>'
    x = lambda v: dash if v is None else f'{v:.1f}'
    rooms = [(r['이름'], x(r['바닥']), x(r['둘레']), x(r['벽_전체']), x(r['벽_순']), x(r['걸레받이'])) for r in IN]
    first, bal = IN[0], next(r for r in IN if r['종류'] == '발코니')
    spec = [('단지 번호', '국토교통부 공동주택 단지 번호', '글자', LN.SAMPLE[0]), ('평형 이름', '단지 안에서 평형을 가르는 이름', '글자', t['이름']),
            ('전용면적', '세대 전용면적', '㎡', t['전용']), ('방 이름·종류', '거실, 방, 주방, 욕실, 현관, 드레스룸, 발코니, 실외기실, 피트, 기타', '글자', '안방 · 방'),
            ('바닥 면적', '방 테두리 안쪽 넓이', '㎡', f'{first["이름"]} {first["바닥"]:.1f}'), ('둘레', '방 테두리 길이', 'm', f'{first["이름"]} {first["둘레"]:.1f}'),
            ('벽 면적(전체)', '둘레 × 천장 높이 2.3m', '㎡', f'{first["이름"]} {first["벽_전체"]:.1f}'), ('벽 면적(창·문 뺌)', '전체에서 창·문 넓이를 뺀 값', '㎡', f'{first["이름"]} {first["벽_순"]:.1f}'),
            ('걸레받이', '둘레에서 문 폭을 뺀 길이. 거실·방·주방·드레스룸만', 'm', f'{first["이름"]} {first["걸레받이"]:.1f}'), ('발코니 면적', '방과 따로 잡은 발코니 넓이', '㎡', f'{bal["이름"]} {bal["바닥"]:.1f}'),
            ('창·문 개수', '세대 전체의 창과 문', '개', f'창 {q["창"]}, 문 {q["문"]}'), ('욕실 타일', '욕실 바닥과 벽의 타일 넓이', '㎡', f'바닥 {q["욕실바닥타일"]:.1f}, 벽 {q["욕실벽타일"]:.1f}'),
            ('방·벽·창 위치', '도면 위 위치와 축척', '㎜', '계약 뒤 제공'), ('원본 맞춤 점수', '다시 그린 도면을 원본과 겹쳐 잰 점수', '점', t['점수'])]
    sc = dict(map(tuple, N['점수'])); share = lambda k: f'{f(Q[k][0])}개({Q[k][1]}%)'
    kitchen, area15 = share('주방 없음'), share('방 넓이 합이 전용면적과 15% 넘게 다름')
    un = N['시도_미분류']
    sido = [(s, f(a), f(o), f(ty)) for s, a, o, ty in N['시도별']] + ([('지역 미분류', '0', f(un[0]), f(un[1]))] if un[0] else []) + [('<b>합계</b>', f'<b>{f(N["전체_단지"])}</b>', f'<b>{f(N["열린_단지"])}</b>', f'<b>{f(n)}</b>')]
    body = f'''
<section class="p first">
  <p class="doc">데이터 카탈로그 <span>기준일 {day}</span></p>
  <h1>수도권 아파트 평형별 도면·물량 자료</h1>
  <p class="lead">집지니는 서울·경기·인천 아파트의 평면을 다시 그리고, 그 도면에서 방별 바닥·벽·걸레받이 물량을 계산해 단지·평형 단위로 공급합니다.</p>
  <p class="lead">지금 드릴 수 있는 범위는 {f(N["열린_단지"])}개 단지, {f(n)}개 평형입니다. 연동창구는 아직 열지 않았고, 같은 자료를 파일로 먼저 드립니다.</p>
  {table(['구분', '수', '설명'], [('도면·물량이 있는 단지', f'<b class="g">{f(N["열린_단지"])}</b>', f'수도권 {f(N["전체_단지"])}개 단지 가운데 {N["열린_단지"] / N["전체_단지"] * 100:.0f}%'), ('도면·물량이 있는 평형', f'<b class="g">{f(n)}</b>', f'원본 맞춤 점수 {N["점수_최저"]}점 이상만 공개'), ('지역', '<b class="g">3</b>', '서울, 경기, 인천'), ('공사비 기준표 공종', f'<b class="g">{N["공종"]}</b>', f'세부 항목 {N["공종_항목"]}개')], 'key', (1,))}
</section>
<section class="p">
  <h2>1. 자료 목록</h2>
  <p>상태는 세 가지로 적었습니다. 지금 제공은 바로 드리는 자료, 시험 제공은 견본까지 나와 있는 자료, 준비 중은 아직 드릴 수 없는 자료입니다.</p>
  {table(['자료', '단위', '들어 있는 항목', '형식', '범위', '상태'], [(f'<b>{a}</b>', b, c, e, h, st(s)) for a, b, c, e, h, s in goods], 'goods')}
  <p class="nt">단지 기본자료, 건축물대장, 관리비, 입찰은 국토교통부 공개 자료를 바탕으로 합니다. 관리비와 입찰은 공공 자료 이용 조건을 확인한 뒤 계약합니다. CSV는 쉼표로 칸을 나눈 표 파일이고, JSON은 프로그램끼리 주고받는 글자 파일입니다.</p>
</section>
<section class="p">
  <h2>2. 보유 범위</h2>
  <h3>시·도별</h3>
  {table(['시·도', '전체 단지', '도면이 있는 단지', '도면이 있는 평형'], sido, 'num', (1, 2, 3))}
  <div class="two"><div><h3>전용면적별 평형 수</h3>{bars(N['면적대'], '')}</div><div><h3>준공 연대별 단지 수</h3>{bars(N['준공'], '')}</div></div>
  <p class="nt">시·군·구별 세부표는 계약 협의 때 드립니다.</p>
</section>
<section class="p">
  <h2>3. 견본 한 평형</h2>
  <p>{esc(loc)} {esc(name)} {esc(t['이름'])}, 전용 {t['전용']}㎡입니다. 도면과 표는 같은 자료에서 나왔습니다.</p>
  <figure>{plan(t['plan'])}<figcaption>그림 1. 집지니가 다시 그린 도면. 부동산 사이트의 원본 그림은 싣지도 팔지도 않습니다. 이름이 없는 칸은 계단·승강기 같은 공용부, 현관, 피트, 작은 발코니입니다.</figcaption></figure>
</section>
<section class="p flow">
  <h3>방별 물량표</h3>
  {table(['공간', '바닥 ㎡', '둘레 m', '벽 전체 ㎡', '벽 창·문 뺌 ㎡', '걸레받이 m'], rooms, 'num rooms', (1, 2, 3, 4, 5))}
  <p class="nt">천장 높이는 2.3m로 계산했습니다. 창 {q['창']}개와 문 {q['문']}개는 세대 전체 수입니다.</p>
</section>
<section class="p">
  <h3>자료 항목 명세</h3>
  {table(['항목', '뜻', '단위', '예시값'], [(f'<b>{a}</b>', b, c, e) for a, b, c, e in spec], 'spec')}
</section>
<section class="p">
  <h2>4. 만드는 방법과 품질 기준</h2>
  {table(['단계', '하는 일'], [('<b>수집</b>', '평형별 평면과 단지 공개 자료를 단지 번호로 맞춥니다.'), ('<b>인식</b>', '벽, 창, 문, 방을 찾아 집지니 도면으로 다시 그립니다.'), ('<b>채점</b>', '다시 그린 도면을 원본과 겹쳐 100점 만점으로 잽니다.'), ('<b>공개</b>', '85점 이상이고 주방 크기, 창 없는 방, 욕실 누락 검사를 지난 평형만 올립니다.')], 'step')}
  <h3>측정값</h3>
  {table(['항목', '값', '잰 방법'], [
      ('원본 맞춤 점수 가운데값', f'{N["점수_가운데"]}점', f'공개 평형 {f(n)}개 전부. 자동 채점'),
      ('95점 이상', f'{f(sc["95점 이상"])}개 ({sc["95점 이상"] / n * 100:.1f}%)', '위와 같음'), ('90~94점', f'{f(sc["90~94점"])}개 ({sc["90~94점"] / n * 100:.1f}%)', '위와 같음'), ('85~89점', f'{f(sc["85~89점"])}개 ({sc["85~89점"] / n * 100:.1f}%)', '위와 같음'),
      ('발코니가 방과 따로 잡힌 평형', f'{f(N["발코니_평형"])}개 ({N["발코니_평형"] / n * 100:.1f}%)', '공개 자료 전수 집계'), ('벽·걸레받이 물량이 나오는 평형', f'{f(W["벽"])}개', '공개 평형 전부에 물량 계산을 돌려 셈'),
      ('현장 실측과의 면적 오차', '측정 중', '잰 값이 모이면 적습니다')], 'meas')}
</section>
<section class="p flow">
  <h2>5. 알아 두실 한계</h2>
  {table(['구분', '내용'], [
      ('<b>면적</b>', '도면 축척은 대부분 전용면적에 맞춰 잡았습니다. 물량 검토와 예산용이며, 발주 전에는 현장에서 재야 합니다.'),
      ('<b>창·문 높이</b>', '평면에는 높이가 없습니다. 창 1.2m, 발코니 창 2.1m, 문 2.1m로 놓고 벽 면적에서 뺍니다.'),
      ('<b>기본형·확장형</b>', '원본 평면에 한 가지 상태만 그려져 있어 두 가지를 구분하지 못합니다.'),
      ('<b>치수선</b>', '받아 둔 평면의 약 48%에는 치수선이 없습니다. 이런 평형은 치수로 축척을 되짚어 볼 수 없습니다.'),
      ('<b>방 이름</b>', f'주방이 따로 잡히지 않은 평형이 {kitchen} 있습니다.'),
      ('<b>합계 차이</b>', f'방 넓이 합이 전용면적과 15% 넘게 다른 평형이 {area15} 있습니다.'),
      ('<b>갱신</b>', f'새 평면 수집은 2026년 12월 18일에 끝났습니다. 마지막 공개는 {gday}이며, 신규 단지의 갱신 주기는 약속드리지 않습니다.')], 'step')}
</section>
<section class="p">
  <h2>6. 받는 방법</h2>
  {table(['구분', '화면 끼워 넣기', '연동창구', '파일'], [
      ('<b>방식</b>', '집지니 화면을 상대 누리집 안에 띄움', '상대 프로그램이 자료를 불러감', '정한 범위를 한 번에 전달'),
      ('<b>자료가 나가는지</b>', '화면만 보이고 파일은 넘기지 않음', '요청한 평형만 나감', '계약한 범위가 나감'),
      ('<b>맞는 쓰임</b>', '고객에게 도면과 물량을 보여 줄 때', '견적·주문 프로그램에 붙일 때', '분석, 내부 검토'),
      ('<b>상대가 할 일</b>', '쪽에 한 줄 넣기', '프로그램 개발', '파일 열기'),
      ('<b>상태</b>', '상대 누리집에 맞춰 따로 만듦', NOT, NOW)], 'way')}
  <h2 class="gap">7. 이용 조건 요약</h2>
  {table(['구분', '조건'], [
      ('<b>화면 표시</b>', '계약한 서비스 안에서 최종 이용자에게 보여 줄 수 있습니다. 출처를 표시합니다.'),
      ('<b>저장</b>', '화면과 연동창구 방식은 24시간 임시 보관만 됩니다. 파일 방식은 계약 기간 동안 내부에 보관합니다.'),
      ('<b>재배포</b>', '원자료나 가공한 자료를 제3자에게 넘기거나 팔 수 없습니다. 인공지능 학습에 쓰려면 따로 협의합니다.'),
      ('<b>계약 종료 뒤</b>', '받은 자료와 사본을 지우고 확인서를 보냅니다.')], 'step')}
</section>
<section class="p flow">
  <h2>8. 진행 순서</h2>
  {table(['순서', '내용'], [
      ('<b>1. 문의</b>', '필요한 자료, 지역, 쓰실 곳을 알려 주십니다.'), ('<b>2. 비밀유지 약정</b>', '견본을 드리기 전에 맺습니다.'), ('<b>3. 견본</b>', '한 평형의 물량표와 도면을 무료로 드립니다.'),
      ('<b>4. 유료 시험</b>', '한 시·군 범위로 기간을 정해 써 보십니다.'), ('<b>5. 계약</b>', '범위, 방식, 기간, 금액을 정합니다.')], 'step')}
  <p class="nt">가격은 범위에 맞춰 견적합니다.</p>
</section>
{extra}
<section class="p flow">
  <h2>{'10' if extra else '9'}. 문의처</h2>
  {table(['구분', '내용'], [('<b>상호</b>', '집지니'), ('<b>대표</b>', '박찬영'), ('<b>사업자등록번호</b>', '874-10-00088'), ('<b>전자우편</b>', '<a href="mailto:thecloudstay@gmail.com">thecloudstay@gmail.com</a>'), ('<b>문의 양식</b>', '<a href="https://jipjini.com/data.html#buy">jipjini.com/data.html</a>')], 'step')}
</section>'''
    return f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>집지니 데이터 카탈로그 — 수도권 아파트 평형별 도면·물량 자료</title>
<meta name="description" content="서울·경기·인천 {f(N['열린_단지'])}개 단지, {f(n)}개 평형의 재작도 도면과 방별 물량 자료. 자료 목록, 보유 범위, 견본, 품질 기준, 한계, 이용 조건.">
<link rel="canonical" href="https://jipjini.com/data/catalog/">
<meta property="og:type" content="website"><meta property="og:title" content="집지니 데이터 카탈로그"><meta property="og:description" content="수도권 아파트 평형별 도면·물량 자료의 항목, 범위, 견본, 한계"><meta property="og:url" content="https://jipjini.com/data/catalog/"><meta property="og:image" content="https://jipjini.com/og-cover.png">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<header><a href="/" class="brand"><span>집</span>집지니</a><nav><a href="/data.html">자료 판매</a><button type="button" onclick="print()">인쇄</button><a href="/data.html#buy" class="go">견본 문의</a></nav></header>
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
.tw th:first-child,.tw td:first-child{padding-left:0}.tw th:last-child,.tw td:last-child{padding-right:0}
.tw .r{text-align:right;white-space:nowrap}
td b{font-weight:600}td small{font-size:13px;color:#6B7067}
.na{color:#6B7067;font-size:13.5px}
.key{max-width:720px}.key .r{padding-right:36px}
.g{font-size:26px;font-weight:300;color:#1F5E2E;line-height:1.3}.key td{vertical-align:middle}
.st{white-space:nowrap;color:#6B7067;font-weight:500}.st.on{color:#1C1F1B;font-weight:700}
.goods td:nth-child(1){width:19%}.goods td:nth-child(2){width:9%}.goods td:nth-child(4){width:14%}.goods td:nth-child(5){width:19%}.goods td:nth-child(6){width:10%}
.step td:first-child{width:22%}.spec td:nth-child(1){width:22%}.spec td:nth-child(3){width:9%}.spec td:nth-child(4){width:22%}
.meas td:first-child{width:36%}.meas td:nth-child(2){width:26%}.way td:first-child{width:18%}.way td{width:27%}
.num th:not(:first-child),.num td:not(:first-child){width:15%}
.two{display:grid;grid-template-columns:1fr 1fr;gap:48px;margin-top:12px}
.bars{font-size:14.5px}.bars th{font-weight:400;text-align:left;white-space:nowrap;width:92px;padding:7px 0}.bars td{padding:7px 0}
.bars .b{padding:0 12px}.bars i{display:block;height:9px;background:#1C1F1B}
.bars .r{text-align:right;width:52px}.bars .q{color:#6B7067;width:54px}
figure{margin-top:22px}figure svg{width:100%;max-height:640px;display:block}
figcaption{font-size:14px;color:#6B7067;margin-top:14px}
footer{max-width:960px;margin:40px auto 0;padding:20px 24px 48px;border-top:1px solid #DCDFD8;font-size:14px;color:#6B7067}
@media screen and (max-width:720px){
 header{padding:14px 18px}nav{gap:14px}nav button,nav a:first-child{display:none}main{padding:0 18px 32px}footer{padding:18px}
 h1{font-size:30px}h2{font-size:23px}.lead{font-size:17px}.p{padding-top:56px}.two{grid-template-columns:1fr;gap:8px}
 .goods,.spec,.meas,.way,.step,.price{display:block}.goods thead,.spec thead,.meas thead,.way thead,.step thead,.price thead{display:none}
 .goods tbody,.spec tbody,.meas tbody,.way tbody,.step tbody,.price tbody{display:block;border-top:1px solid #1C1F1B}
 .goods tr,.spec tr,.meas tr,.way tr,.step tr,.price tr{display:block;padding:14px 0;border-bottom:1px solid #DCDFD8}
 .tw .goods td,.tw .spec td,.tw .meas td,.tw .way td,.tw .step td,.tw .price td{display:grid;grid-template-columns:92px 1fr;gap:0 10px;border:0;padding:3px 0;width:auto!important;text-align:left;white-space:normal}
 .goods td::before,.spec td::before,.meas td::before,.way td::before,.price td::before{content:attr(data-h);color:#6B7067;font-size:14px}
 .goods td br{display:none}.goods td small{grid-column:2}.goods td small::before{content:""}
 .tw .step td{display:block}.tw .goods td:first-child,.tw .spec td:first-child,.tw .meas td:first-child,.tw .way td:first-child,.tw .price td:first-child{display:block;font-size:16px;padding-bottom:5px}
 .goods td:first-child::before,.spec td:first-child::before,.meas td:first-child::before,.way td:first-child::before,.price td:first-child::before{content:none}
 .num,.num thead th{font-size:13.5px}.num td,.num thead th{padding-left:4px;padding-right:4px}.num thead th{white-space:normal!important}.key .r{padding-right:14px}
}
@page{size:A4;margin:17mm 17mm 18mm}
@media print{
 body{font-size:10.5pt;line-height:1.7;-webkit-print-color-adjust:exact;print-color-adjust:exact}
 nav,footer{display:none}header{padding:0 0 10px;max-width:none}main{max-width:none;padding:0}
 .p{padding-top:0;break-before:page}.p.first,.p.flow{break-before:auto}.p.flow{break-inside:avoid}.p.first{padding-top:120px}.p.flow{padding-top:26px}
 .p>h3:first-child{margin-top:0}
 h1{font-size:25pt}h2{font-size:16pt;break-after:avoid}h3{font-size:12pt;margin-top:24px;break-after:avoid}h2.gap{margin-top:40px}
 .lead{font-size:11.5pt}table{font-size:9.6pt;line-height:1.6}.tw thead th{font-size:9pt}.nt,figcaption{font-size:9pt}td small,.na{font-size:8.6pt}.bars{font-size:9.4pt}
 .tw td{padding:7px 8px}.tw .rooms td{padding-top:4.5px;padding-bottom:4.5px}tr,figure,.two>div{break-inside:avoid}thead{display:table-header-group}
 figure svg{max-height:78mm}.g{font-size:18pt}a{text-decoration:none}.two{gap:32px}.bars th{width:80px}
}
'''

if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--out', default=os.path.join(ROOT, 'data', 'catalog', 'index.html')); a.add_argument('--extra'); a = a.parse_args()
    h = build(open(a.extra, encoding='utf-8').read() if a.extra else ''); open(a.out, 'w', encoding='utf-8').write(h); print('카탈로그', a.out)
