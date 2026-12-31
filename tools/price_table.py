# -*- coding: utf-8 -*-
"""이용 가격 한 벌 (2026-12-27 대표 확정, 같은 날 21시 24분 확정본으로 다시 고침). 카탈로그의 「이용 방식과 가격」 토막과 인쇄용 가격표가 같은 값을 쓴다. 가격은 이 파일에서만 고친다.
   쓰는 법: python3 tools/catalog_page.py                     카탈로그 쪽
            python3 tools/price_table.py --out <파일.html>     인쇄용 가격표(A4 다섯 쪽). 크롬으로 피디에프를 만든다. --public 은 누리집에 두는 판"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data_words as W
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_MONTHS, SAMPLES = 12, 1        # 범위 구독 최소 계약 개월 · 무료 견본 주택형 수
# 범위 구독: 연 이용료(만 원, 좌표 포함). 시·도 단위 보유분만 있다
WHOLE = [('인천', 500), ('서울', 1200), ('경기', 1400), ('수도권 보유분 전체', 2400)]
BUY, KEEP = 3, .3                  # 구입형은 연 이용료의 몇 배 · 혼합형 2년째부터 연 이용료의 몫
# 건당 이용: 월 기본료(원, 선불)와 들어 있는 건수, 연간 선결제 할인, (몇 건까지, 건당 원)
BASE, FREE, YEAR_OFF, STEPS = 94500, 200, .2, [(1000, 500), (5000, 300), (10 ** 9, 200)]
# 스케치업 입체 파일: 정액(월 개수, 월 원) · 낱개(원)
SKP, SKP_ONE = [(10, 99000), (20, 165000)], 30000
# ── 단지·건물, 공용부 공사, 관리비·운영, 공사비·시방 (2026-12-27 기획안 감독 확정: 권장 줄) ──
# 범위 자료는 값이 두 줄뿐이다. 평면 연 구독(WHOLE)의 몫으로 셈하므로 줄을 올리고 내릴 때는 이 두 숫자만 고친다
SMALL, BIG = .05, .10
PACK_OFF = .2                      # 묶음 할인. 월 결제 상품의 연간 선결제 할인은 YEAR_OFF 와 같다
CAD_ONE, LIGHT_ONE, EST_ONE, MTG_ONE = 30000, 50000, 50000, 100000     # 캐드 도면 · 조명 계산(열 때 적용) · 우리 단지 공사비 미리 계산 · 입주자대표회의 보고서 (원)
MTG_SET, MTG_PACK = [(20, 150), (50, 300), (100, 500)], 70000          # 보고서 여러 곳(만 원) · 묶음 고객의 한 건(원)
MONTH = {'입찰': 125000, '공사비': 62500, '시방': 62500}                 # 월 결제(원)
MONTH_MIN = 3                                                          # 공사비 기준표·시방 규칙 묶음 월 결제의 최소 이용 개월(건당 이용과 같음)
TRY, TRY_MIN, TRY_DAYS = .1, 10, 30                                    # 시범: 연 값의 몫 · 최소(만 원) · 본계약 때 빼 주는 기한(일)
REG = [a.split()[0] for a, _ in WHOLE]
line = lambda r: [round(v * r) for _, v in WHOLE]
# 범위 자료: 부호 → (이름, 줄, 연/한 번, 상태, 쪽)
AREA_GOODS = {
    '외벽': ('외벽 도장 자료', BIG, '연', W.NOW, 'data-works.html'), '승강기': ('승강기 교체 자료', BIG, '연', W.days(7), 'data-works.html#ev'),
    '대장': ('단지 대장', SMALL, '한 번', W.days(5), 'data-building.html'), '옥상': ('옥상 방수·지하주차장 낙찰 목록', SMALL, '연', W.NOW, 'data-works.html#roof'),
    '점검': ('방수·배관 점검 순서표', SMALL, '연', W.days(5), 'data-fee.html#check'), '관리비': ('관리비 비교표', SMALL, '한 번', W.days(5), 'data-fee.html')}
PACKS = [('도장·방수 업체용', ('외벽', '옥상', '점검', '대장'), ''), ('승강기 업체용', ('승강기', '대장'), '입찰 대장의 승강기 공종분'),
         ('위탁관리·입주자대표회의용', ('관리비', '점검', '대장'), f'보고서는 건당&nbsp;{MTG_PACK // 10000}만&nbsp;원')]
won = lambda v: f'{v:,.0f}만 원'
w1 = lambda v: f'{v:,.0f}원'


def per_use(n):
    """건당 이용 한 달 요금(원)"""
    t, lo = BASE, FREE
    for hi, w in STEPS: t += max(0, min(n, hi) - lo) * w; lo = hi
    return t


assert [(v * BUY, round(v * KEEP)) for _, v in WHOLE] == [(1500, 150), (3600, 360), (4200, 420), (7200, 720)], '구입형·혼합형 셈이 확정값과 다름'
assert [per_use(n) for n in (200, 500, 1000, 2000, 6000)] == [94500, 244500, 494500, 794500, 1894500], '건당 요금 셈이 확정값과 다름'
assert round(BASE * 12 * (1 - YEAR_OFF)) == 907200, '연간 선결제 셈이 확정값과 다름'
year = lambda m: round(m * 12 * (1 - YEAR_OFF) / 10000)            # 월 값의 연간 선결제(만 원)
pack = lambda ks: [round(sum(line(AREA_GOODS[k][1])[i] for k in ks) * (1 - PACK_OFF)) for i in range(len(WHOLE))]
STUFF = (year(MONTH['공사비']) + year(MONTH['시방']) + line(SMALL)[-1], round((year(MONTH['공사비']) + year(MONTH['시방']) + line(SMALL)[-1]) * (1 - PACK_OFF)))   # 자재 유통·인테리어용: 낱개 합, 묶음(수도권만)
trial = lambda v: max(TRY_MIN, round(v * TRY))
assert line(SMALL) == [25, 60, 70, 120] and line(BIG) == [50, 120, 140, 240], '두 줄 값이 확정값과 다름'
assert [pack(k) for _, k, _ in PACKS] == [[100, 240, 280, 480], [60, 144, 168, 288], [60, 144, 168, 288]] and STUFF == (240, 192), '묶음 셈이 확정값과 다름'
assert (year(MONTH['입찰']), year(MONTH['공사비'])) == (120, 60) and trial(pack(PACKS[0][1])[-1]) == 48 and trial(line(BIG)[0]) == 10, '월 결제·시범 셈이 확정값과 다름'


def types():
    """시·도별 열린 주택형 수(data/catalog/numbers.json)"""
    c = {r[0]: r[3] for r in json.load(open(os.path.join(ROOT, 'data', 'catalog', 'numbers.json'), encoding='utf-8'))['시도별']}
    c[WHOLE[-1][0]] = sum(c.values()); return c


def rules():
    return [('<b>계약 기간</b>', f'범위 구독은 최소 {MIN_MONTHS}개월입니다. 건당 이용의 최소 이용 기간은 계약서에 적습니다.'),
            ('<b>이용 기간 동안</b>', '새 주택형과 고친 자료를 수시로 추가합니다. ' + W.GRADE),
            ('<b>기간이 끝나면</b>', '받은 자료는 지웁니다. 견적서 총액과 건 번호, 시각, 주택형 부호만 남길 수 있습니다.'),
            ('<b>공정 이용</b>', W.FAIR),
            ('<b>견본</b>', f'주택형 {SAMPLES}개를 무료로 드립니다. 견본 제공 확인서를 받은 뒤 보냅니다.')]


def state(table):
    """상품별로 지금 쓸 수 있는지. 상태가 바뀌면 여기만 고친다"""
    on, off, op = f'<b class="on">{W.ON}</b>', f'<span class="off">{W.SOON}</span>', W.OPEN
    half = '방별 면적표 지금 제공<span class="cm">, </span><br><span class="off">좌표·도면 그림 준비 중</span>'
    return table(['상품', '상태', '이용료'], [
        ('<b>건당 이용</b>', op, f'월 {w1(BASE)}부터'), ('<b>범위 구독</b>', op, f'연 {won(WHOLE[0][1])}부터'), ('<b>구입형, 혼합형</b>', half, f'{won(WHOLE[0][1] * BUY)}부터'),
        ('<b>스케치업 배치 시안</b>', on, f'월 {w1(SKP[0][1])}부터'), ('<b>스케치업 원본 치수 반영</b>', off, '열 때 안내'),
        ('<b>화면 끼워 넣기</b>', off, '연동 방식은 협의'), ('<b>기본형·확장형 구분</b>', f'<b class="on">구분 표시 제공</b><span class="cm">, </span><br><span class="{"on" if NUM.get("확장형_도면") else "off"}">확장형 도면 {"일부 제공" if NUM.get("확장형_도면") else W.SOON}</span>', '문의 때 안내')], 'num price3 state', (2,))


def goods_state(table):
    """단지·공사·관리비·공사비 자료의 상태 표. 상태 말은 셋뿐이다"""
    lo, hi = (lambda r, t: f'{t + " " if t == "연" else ""}{won(line(r)[0])}부터'), W.days
    st = lambda s: f'<b class="on">{s}</b>' if s == W.NOW else s
    return table(['상품', '상태', '이용료'], [(f'<b>{n}</b>', st(s), lo(r, t)) for n, r, t, s, _ in AREA_GOODS.values()] + [
        ('<b>공용부 입찰 대장</b>', hi(3), f'월 {w1(MONTH["입찰"])}'), ('<b>공사비 기준표, 시방 규칙 묶음</b>', hi(5), f'각 월 {w1(MONTH["공사비"])}'),
        ('<b>우리 단지 공사비 미리 계산</b>', hi(3), f'1곳 {won(EST_ONE / 10000)}'), ('<b>입주자대표회의 보고서</b>', hi(5), f'1곳 {won(MTG_ONE / 10000)}'),
        ('<b>캐드 도면</b>', f'<b class="on">{CAD_N}개 {W.NOW}</b><span class="cm">, </span><br>그 밖은 {hi(3)}', f'1개 {won(CAD_ONE / 10000)}'), ('<b>조명 배치 계산</b>', f'<span class="off">{W.SOON}</span>', f'1개 {won(LIGHT_ONE / 10000)}, 열 때 적용')], 'num price3 state', (2,))


NUM = json.load(open(os.path.join(ROOT, 'data', 'catalog', 'numbers.json'), encoding='utf-8')); CAD_N = NUM['캐드_평형']     # 바로 드릴 수 있는 캐드 도면 수


def goods_blocks(table, h='h3', up=''):
    """(두 줄 표, 달마다 내는 자료, 낱개와 보고서, 묶음, 시범) 토막. up 이 None 이면 쪽으로 가는 고리를 달지 않는다(인쇄본)"""
    n = lambda k: AREA_GOODS[k][0] if up is None else f'<a href="{up}{AREA_GOODS[k][4]}">{AREA_GOODS[k][0]}</a>'
    row = lambda k: (f'{n(k)} <small>{AREA_GOODS[k][2]}</small>', *line(AREA_GOODS[k][1])); yr = ', '.join(AREA_GOODS[k][0] for k in AREA_GOODS if AREA_GOODS[k][2] == '연')
    g = lambda v: f'<b class="amt">{v}</b>'
    return [
        f'<{h}>범위로 고르는 자료</{h}>\n  ' + table(['자료 <small>만 원</small>', *REG], [row(k) for k in AREA_GOODS], 'num four', (1, 2, 3, 4))
        + f'\n  <p class="nt">평면 자료와 같은 네 범위입니다. 「연」은 최소 {MIN_MONTHS}개월이며 그동안 나온 갱신본이 들어 있습니다. 「한 번」은 기준일 판을 사시는 것이고, {MIN_MONTHS}개월 안에 갱신본이 나오면 1회 무상으로 드립니다.</p>\n  <p class="nt">연 이용 자료({yr})는 기한 없이 쓰는 구입형으로도 드립니다. 연 값의 {BUY}배를 한 번 내시고, 2년째부터 연 값의 {KEEP * 100:.0f}%를 더 내시면 추가·수정분을 이어 받는 혼합형이 됩니다.</p>',
        f'<{h}>달마다 내는 자료</{h}>\n  ' + table(['자료', '월', '연간 선결제'], [('공용부 입찰 대장 <small>전국, 달마다 갱신</small>', w1(MONTH['입찰']), won(year(MONTH['입찰']))), ('공정별 공사비 기준표 <small>반기 갱신</small>', w1(MONTH['공사비']), won(year(MONTH['공사비']))), ('시방 규칙 묶음 <small>반기 갱신</small>', w1(MONTH['시방']), won(year(MONTH['시방'])))], 'num price3', (1, 2))
        + f'\n  <p class="nt">연간 선결제는 {YEAR_OFF * 100:.0f}% 할인한 값입니다. 공사비 기준표와 시방 규칙 묶음의 최소 이용 기간은 {MONTH_MIN}개월입니다.</p>',
        f'<{h}>낱개와 보고서</{h}>\n  ' + table(['상품', '이용료'], [('우리 단지 공사비 미리 계산 <small>단지 1곳</small>', won(EST_ONE / 10000)), ('입주자대표회의 보고서 <small>단지 1곳</small>', won(MTG_ONE / 10000)), *((f'입주자대표회의 보고서 <small>{a}곳</small>', won(v)) for a, v in MTG_SET),
            ('캐드 도면 <small>1개, 1회 무상 정정</small>', won(CAD_ONE / 10000)), ('조명 배치 계산 <small>주택형 1개, 준비 중</small>', f'{won(LIGHT_ONE / 10000)} <small>열 때 적용</small>')], 'num price2', (1,)) + '\n  <p class="nt">캐드 도면이 20개를 넘으면 따로 견적을 드립니다.</p>',
        f'<{h}>묶음</{h}>\n  ' + table(['묶음 <small>연, 만 원</small>', *REG], [(f'<b>{a}</b><small class="in">{", ".join(AREA_GOODS[k][0] for k in ks)}{". " + x if x else ""}</small>', *pack(ks)[:-1], g(pack(ks)[-1])) for a, ks, x in PACKS]
            + [('<b>자재 유통·인테리어용</b><small class="in">공정별 공사비 기준표, 시방 규칙 묶음, 단지 대장(수도권). 평면 자료는 고르신 방식의 값을 그대로 더합니다</small>', '', '', '', g(STUFF[1]))], 'num four pack', (1, 2, 3, 4))
        + f'\n  <p class="nt">낱개로 사실 때보다 {PACK_OFF * 100:.0f}% 낮은 값입니다. 도장·방수 업체용 수도권은 낱개 합 {sum(line(AREA_GOODS[k][1])[-1] for k in PACKS[0][1])}만 원이 {pack(PACKS[0][1])[-1]}만 원이 됩니다.</p>',
        f'<{h}>한 달 시범</{h}>\n  ' + table(['구분', '내용'], [('<b>대상</b>', '외벽 도장 자료, 승강기 교체 자료, 묶음 네 가지'), ('<b>범위와 기간</b>', '고르신 시·군·구 한 곳분을 한 달'), ('<b>값</b>', f'고르신 상품 연 값의 {TRY * 100:.0f}%, 최소 {won(TRY_MIN)}. 수도권 도장·방수 묶음이면 {won(trial(pack(PACKS[0][1])[-1]))}, 인천 외벽 도장이면 {won(trial(line(BIG)[0]))}'),
            ('<b>차감</b>', f'시범을 시작하고 {TRY_DAYS}일 안에 본계약하시면 시범 값 전액을 뺍니다'), ('<b>알아 두실 점</b>', '구독이 아닌 한 달 한정 이용이며 주문서에 그렇게 적습니다')], 'step')]


def blocks(table, h='h3', public=True):
    """(상품과 상태, 이용 방식, 건당 이용, 범위 구독·구입형·혼합형, 스케치업, 예시) 토막. table(머리, 줄, 꼴, 오른쪽 맞춤 칸).
       public=True 는 누리집에 싣는 판이라 하루 한도와 저장 시간을 숫자로 적지 않는다(2026-12-27)"""
    C = types(); g = lambda v: f'<b class="amt">{v}</b>'; pc = lambda v: f'{v * 100:.0f}%'; last = WHOLE[-1][0]
    rows = [(f'{"<b>" if a == last else ""}{a}{"</b>" if a == last else ""}<br><small>주택형 {C[a]:,}개</small>', g(won(v)) if a == last else won(v), won(v * BUY), won(v * KEEP)) for a, v in WHOLE]
    lo, steps = FREE, [(f'월 기본료 <small>{FREE}건 포함</small>', w1(BASE))]
    for hi, w in STEPS: steps.append((f'{lo + 1:,}~{hi:,}건' if hi < 10 ** 9 else f'{lo + 1:,}건부터', f'건당 {w}원')); lo = hi
    steps.append((f'기본료 연간 선결제 <small>{pc(YEAR_OFF)} 할인</small>', f'연 {w1(BASE * 12 * (1 - YEAR_OFF))}'))
    return [
        state(table) + '\n  <p class="nt">단지, 공용부 공사, 관리비, 공사비 자료의 상태와 값은 「단지·공사 자료」 표에 따로 적었습니다. 기본형·확장형 구분 표시는 ' + W.form_have(NUM) + '에 있습니다.</p>',
        f'<{h}>이용 방식</{h}>\n  ' + table(['구분', '내용'], rules(), 'step'),
        f'<{h}>건당 이용 <span class="soon">계약 뒤 개통</span></{h}>\n  ' + table(['한 달 건수', '이용료'], steps, 'num price2', (1,))
        + '\n  <p class="nt">수도권 보유분 전체를 연동창구로 쓰시며, 기본료는 매월 선불입니다. ' + W.ONE + ' ' + W.ONE_NOT + '</p>\n  <p class="nt">연동창구로 방별 넓이와 집 전체 물량 합계(바닥, 벽, 걸레받이, 타일 등)를 드립니다. 방별 물량은 준비 중이며, 방 경계 좌표는 범위 구독부터 드립니다.</p>',
        f'<{h}>범위 구독, 구입형, 혼합형</{h}>\n  ' + table(['범위', '구독 <small>연</small>', '구입형 <small>한 번</small>', '혼합형 <small>2년째부터 연</small>'], rows, 'num area', (1, 2, 3))
        + f'\n  <p class="nt">구독은 연동창구로 드리며 계약 뒤 개통합니다. 건수와 관계없이 같은 요금이고 방 경계 좌표가 들어 있습니다. {W.FAIR if public else "하루에 새로 받는 주택형은 500개까지, 받은 값 저장은 24시간까지입니다."}</p>\n  <p class="nt">구입형은 연 이용료의 {BUY}배이며, 기준일의 자료를 기간 제한 없이 쓰십니다. 이후 추가되거나 고친 자료는 들어 있지 않습니다. 혼합형은 구입형 금액을 낸 뒤 2년째부터 연 이용료의 <span style="white-space:nowrap">{pc(KEEP)}로</span> 추가·수정 자료를 이어 받습니다. 두 방식은 파일로 드립니다.</p>',
        f'<{h}>스케치업 입체 파일</{h}>\n  ' + table(['이용 방법', '이용료'], [(f'정액 <small>월 {n}개까지</small>', f'월 {w1(v)}') for n, v in SKP] + [('낱개', f'1개 {won(SKP_ONE / 10000)}'), ('그보다 많을 때', '따로 견적')], 'num price2', (1,))
        + '\n  <p class="nt">' + W.SKP_GRADE + ' ' + W.SKP_SCOPE + '</p>\n  <p class="nt">' + W.SKP_HONEST + '</p>\n  <p class="nt">정액은 한 사업자에 계정 하나이고 남은 개수는 다음 달로 넘기지 않습니다. 받은 파일은 정액이 끝나도 가입한 사업자 안에서 계속 쓰실 수 있습니다. 낱개는 1회 무상으로 정정해 드립니다.</p>',
        f'<{h}>이용 예시</{h}>\n  ' + table(['쓰는 경우', '이용료'], [(f'건당 이용, 한 달 {n:,}건', g(f'월 {w1(per_use(n))}')) for n in (200, 500, 1000, 2000, 6000)] + [
            (f'구독, {WHOLE[0][0]} <small>{MIN_MONTHS}개월</small>', g(won(WHOLE[0][1]))), (f'구입형, {WHOLE[0][0]} <small>{WHOLE[0][1]} × {BUY}</small>', g(won(WHOLE[0][1] * BUY))),
            (f'혼합형, {WHOLE[0][0]} <small>첫해 {won(WHOLE[0][1] * BUY)}</small>', g(f'2년째부터 연 {won(WHOLE[0][1] * KEEP)}'))], 'num price2 ex', (1,))]


def sheet(public=False):
    """인쇄용 가격표 다섯 쪽. 꾸밈은 카탈로그(catalog_page.py)와 같은 문서 양식. public=True 는 누리집에 두는 판(하루 한도·저장 시간 숫자 없음)"""
    import catalog_page as C, live_numbers as LN
    N = LN.J('catalog', 'numbers.json'); d = N['기준일']; day = f'{d[:4]}년 {int(d[5:7])}월 {int(d[8:])}일'; T, R, S, A, K, X = blocks(C.table, 'h2', public=public); GS = goods_state(C.table); G = goods_blocks(C.table, 'h2', None)
    return f'''<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8"><meta name="author" content="집지니"><title>집지니 자료 이용 가격표</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
@page{{size:A4;margin:0}}
body{{color:#1C1F1B;font:400 9.8pt/1.5 "IBM Plex Sans KR",sans-serif;word-break:keep-all;font-variant-numeric:tabular-nums;-webkit-print-color-adjust:exact}}
.pg{{width:210mm;height:297mm;padding:16mm 19mm 14mm;display:flex;flex-direction:column;break-after:page;overflow:hidden}}.pg:last-child{{break-after:auto}}
.top{{display:flex;justify-content:space-between;align-items:center;padding-bottom:4mm;border-bottom:1px solid #DCDFD8;font-size:9.5pt;color:#6B7067}}
.brand{{display:flex;gap:7px;align-items:center;font-weight:700;font-size:12.5pt;color:#1C1F1B}}.brand span{{width:22px;height:22px;border-radius:4px;background:#1F5E2E;color:#fff;display:grid;place-items:center;font-size:10pt}}
h1{{font-size:23pt;line-height:1.35;font-weight:700;letter-spacing:-.5px;margin:6mm 0 1.5mm}}
.lead{{font-size:11pt;color:#1C1F1B;margin-bottom:0}}
h2{{font-size:14pt;font-weight:600;margin:7mm 0 1.2mm;letter-spacing:-.2px}}
.soon{{font-size:9.5pt;font-weight:400;color:#6B7067;margin-left:8px;letter-spacing:0}}
table{{width:100%;border-collapse:collapse}}
th{{font-weight:500;font-size:9.3pt;line-height:1.5;color:#6B7067;text-align:left;border-bottom:1px solid #1C1F1B;padding:2mm 2mm;vertical-align:bottom}}
td{{border-bottom:1px solid #DCDFD8;padding:1.75mm 2mm;vertical-align:top}}
th:first-child,td:first-child{{padding-left:0}}th:last-child,td:last-child{{padding-right:0}}
.r{{text-align:right;white-space:nowrap}}td b{{font-weight:600}}small{{font-size:9pt;color:#6B7067}}
.step td:first-child{{width:25%}}.price3 th:nth-child(n+2){{width:27%}}.price2 th:nth-child(2){{width:34%}}.area th:nth-child(n+2){{width:19%}}
.amt{{color:#1F5E2E}}.soon.on{{color:#1C1F1B;font-weight:600}}.off{{color:#6B7067}}.ex small,.area small{{margin-left:6px}}.area br,.state br{{display:none}}.pg td{{padding-top:1.5mm;padding-bottom:1.5mm}}.pg:first-of-type td{{padding-top:1.05mm;padding-bottom:1.05mm}}.buy{{font-size:10pt;line-height:1.7}}.state th:nth-child(2){{width:44%}}.state th:nth-child(3){{width:22%}}.state .off{{white-space:nowrap}}.four th:nth-child(n+2){{width:12%}}.in{{display:block}}.nt{{font-size:9.3pt;line-height:1.65;color:#6B7067;margin-top:2.2mm}}
.ft{{margin-top:auto;padding-top:4mm;border-top:1px solid #DCDFD8;display:flex;justify-content:space-between;font-size:8.8pt;color:#6B7067;line-height:1.7}}
</style></head><body>
''' + ''.join(f'''<section class="pg"><div class="top"><div class="brand"><span>집</span>집지니</div><div>자료 이용 가격표</div></div>
{b}
<div class="ft"><div>집지니 · 대표 박찬영 · 사업자등록번호 874-10-00088<br>인천광역시 강화군 동문로 33 · thecloudstay@gmail.com · jipjini.com/data.html</div><div>{i} / 5</div></div></section>
''' for i, b in ((1, f'<h1>자료 이용 가격표</h1><p class="lead">수도권 아파트 평면, 단지, 공용부 공사, 관리비 자료 · {day} 기준 · 부가세 별도</p><h2>상품과 상태</h2>{T}<h2>단지·공사 자료</h2>{GS}'), (2, f'{R}{S}{A}'), (3, f'{K}{X}'), (4, f'{G[0]}{G[1]}{G[2]}'), (5, f'{G[3]}{G[4]}<h2>이용 조건</h2><p class="nt">{W.PUB.replace("공공", "공용부 공사와 관리비·운영 자료는 공공")} 자료별 한계는 jipjini.com/data-price.html 에서 상품 이름을 누르시면 나옵니다.</p>'))) + '</body></html>\n'


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--out', required=True); a.add_argument('--public', action='store_true'); a = a.parse_args()
    open(a.out, 'w', encoding='utf-8').write(sheet(a.public)); print('가격표', a.out)
