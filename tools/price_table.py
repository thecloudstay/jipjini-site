# -*- coding: utf-8 -*-
"""이용 가격 한 벌 (2026-12-27 대표 확정, 같은 날 21시 24분 확정본으로 다시 고침). 카탈로그의 「이용 방식과 가격」 토막과 인쇄용 가격표가 같은 값을 쓴다. 가격은 이 파일에서만 고친다.
   쓰는 법: python3 tools/catalog_page.py                     카탈로그 쪽
            python3 tools/price_table.py --out <파일.html>     인쇄용 가격표(A4 세 쪽). 크롬으로 피디에프를 만든다"""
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
    half = '방별 면적표 이용 가능<span class="cm">, </span><br><span class="off">좌표·도면 그림 준비 중</span>'
    return table(['상품', '상태', '이용료'], [
        ('<b>건당 이용</b>', op, f'월 {w1(BASE)}부터'), ('<b>범위 구독</b>', op, f'연 {won(WHOLE[0][1])}부터'), ('<b>구입형, 혼합형</b>', half, f'{won(WHOLE[0][1] * BUY)}부터'),
        ('<b>스케치업 배치 시안</b>', on, f'월 {w1(SKP[0][1])}부터'), ('<b>스케치업 원본 치수 반영</b>', off, '열 때 안내'),
        ('<b>화면 끼워 넣기</b>', off, '연동 방식은 협의'), ('<b>기본형·확장형 구분</b>', off, '열 때 안내')], 'num price3 state', (2,))


def blocks(table, h='h3', public=True):
    """(상품과 상태, 이용 방식, 건당 이용, 범위 구독·구입형·혼합형, 스케치업, 예시) 토막. table(머리, 줄, 꼴, 오른쪽 맞춤 칸).
       public=True 는 누리집에 싣는 판이라 하루 한도와 저장 시간을 숫자로 적지 않는다(2026-12-27)"""
    C = types(); g = lambda v: f'<b class="amt">{v}</b>'; pc = lambda v: f'{v * 100:.0f}%'; last = WHOLE[-1][0]
    rows = [(f'{"<b>" if a == last else ""}{a}{"</b>" if a == last else ""}<br><small>주택형 {C[a]:,}개</small>', g(won(v)) if a == last else won(v), won(v * BUY), won(v * KEEP)) for a, v in WHOLE]
    lo, steps = FREE, [(f'월 기본료 <small>{FREE}건 포함</small>', w1(BASE))]
    for hi, w in STEPS: steps.append((f'{lo + 1:,}~{hi:,}건' if hi < 10 ** 9 else f'{lo + 1:,}건부터', f'건당 {w}원')); lo = hi
    steps.append((f'기본료 연간 선결제 <small>{pc(YEAR_OFF)} 할인</small>', f'연 {w1(BASE * 12 * (1 - YEAR_OFF))}'))
    return [
        state(table) + '\n  <p class="nt">단지 기본자료, 공사비 기준표, 캐드 파일은 별도로 문의해 주세요.</p>',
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


def sheet():
    """인쇄용 가격표. 꾸밈은 카탈로그(catalog_page.py)와 같은 문서 양식"""
    import catalog_page as C, live_numbers as LN
    N = LN.J('catalog', 'numbers.json'); d = N['기준일']; day = f'{d[:4]}년 {int(d[5:7])}월 {int(d[8:])}일'; T, R, S, A, K, X = blocks(C.table, 'h2', public=False)
    return f'''<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8"><meta name="author" content="집지니"><title>집지니 자료 이용 가격표</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
@page{{size:A4;margin:0}}
body{{color:#1C1F1B;font:400 10.2pt/1.6 "IBM Plex Sans KR",sans-serif;word-break:keep-all;font-variant-numeric:tabular-nums;-webkit-print-color-adjust:exact}}
.pg{{width:210mm;height:297mm;padding:16mm 19mm 14mm;display:flex;flex-direction:column;break-after:page;overflow:hidden}}.pg:last-child{{break-after:auto}}
.top{{display:flex;justify-content:space-between;align-items:center;padding-bottom:4mm;border-bottom:1px solid #DCDFD8;font-size:9.5pt;color:#6B7067}}
.brand{{display:flex;gap:7px;align-items:center;font-weight:700;font-size:12.5pt;color:#1C1F1B}}.brand span{{width:22px;height:22px;border-radius:4px;background:#1F5E2E;color:#fff;display:grid;place-items:center;font-size:10pt}}
h1{{font-size:23pt;line-height:1.35;font-weight:700;letter-spacing:-.5px;margin:8mm 0 2mm}}
.lead{{font-size:11pt;color:#1C1F1B;margin-bottom:0}}
h2{{font-size:14pt;font-weight:600;margin:7.5mm 0 1.5mm;letter-spacing:-.2px}}
.soon{{font-size:9.5pt;font-weight:400;color:#6B7067;margin-left:8px;letter-spacing:0}}
table{{width:100%;border-collapse:collapse}}
th{{font-weight:500;font-size:9.3pt;line-height:1.5;color:#6B7067;text-align:left;border-bottom:1px solid #1C1F1B;padding:2mm 2mm;vertical-align:bottom}}
td{{border-bottom:1px solid #DCDFD8;padding:1.75mm 2mm;vertical-align:top}}
th:first-child,td:first-child{{padding-left:0}}th:last-child,td:last-child{{padding-right:0}}
.r{{text-align:right;white-space:nowrap}}td b{{font-weight:600}}small{{font-size:9pt;color:#6B7067}}
.step td:first-child{{width:25%}}.price3 th:nth-child(n+2){{width:27%}}.price2 th:nth-child(2){{width:34%}}.area th:nth-child(n+2){{width:19%}}
.amt{{color:#1F5E2E}}.soon.on{{color:#1C1F1B;font-weight:600}}.off{{color:#6B7067}}.ex small,.area small{{margin-left:6px}}.area br,.state br{{display:none}}.pg td{{padding-top:2.1mm;padding-bottom:2.1mm}}.buy{{font-size:10pt;line-height:1.7}}.state th:nth-child(2){{width:44%}}.state th:nth-child(3){{width:22%}}.state .off{{white-space:nowrap}}.nt{{font-size:9.3pt;line-height:1.7;color:#6B7067;margin-top:2.5mm}}
.ft{{margin-top:auto;padding-top:4mm;border-top:1px solid #DCDFD8;display:flex;justify-content:space-between;font-size:8.8pt;color:#6B7067;line-height:1.7}}
</style></head><body>
''' + ''.join(f'''<section class="pg"><div class="top"><div class="brand"><span>집</span>집지니</div><div>자료 이용 가격표</div></div>
{b}
<div class="ft"><div>집지니 · 대표 박찬영 · 사업자등록번호 874-10-00088<br>인천광역시 강화군 동문로 33 · thecloudstay@gmail.com · jipjini.com/data.html</div><div>{i} / 3</div></div></section>
''' for i, b in ((1, f'<h1>자료 이용 가격표</h1><p class="lead">수도권 아파트 주택형별 방 면적과 도면 자료 · {day} 기준 · 부가세 별도</p><h2>상품과 상태</h2>{T}{R}'), (2, f'{S}{A}'), (3, f'{K}{X}'))) + '</body></html>\n'


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--out', required=True); a = a.parse_args()
    open(a.out, 'w', encoding='utf-8').write(sheet()); print('가격표', a.out)
