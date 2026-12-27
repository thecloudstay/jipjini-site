# -*- coding: utf-8 -*-
"""이용 가격 한 벌 (2026-12-27 대표 확정, 같은 날 범위 구독·건당 이용으로 개편). 카탈로그의 「이용 방식과 가격」 토막과 인쇄용 가격표가 같은 값을 쓴다. 가격은 이 파일에서만 고친다.
   쓰는 법: python3 tools/catalog_page.py                     카탈로그 쪽
            python3 tools/price_table.py --out <파일.html>     인쇄용 가격표(A4 두 쪽). 크롬으로 피디에프를 만든다"""
import argparse, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_MONTHS, SAMPLES = 12, 1        # 범위 구독 최소 계약 개월 · 무료 견본 주택형 수
# 범위 구독: 연 이용료(만 원, 좌표 포함). 방별 면적표만 쓰면 절반
TIERS = [(150, '주택형 150개 이하', 100), (300, '주택형 151~300개', 170), (10 ** 9, '주택형 301개 이상', 240)]
WHOLE = [('인천 전체', 500), ('서울 전체', 1200), ('경기 전체', 1400), ('수도권 전체', 2400)]
NEXT_OFF, TABLE_ONLY = .2, .5     # 둘째 시·군·구부터 할인 · 방별 면적표만 쓸 때
BUY, KEEP = 3, .3               # 구입형은 연 이용료의 몇 배 · 혼합형 둘째 해부터 연 이용료의 몫
# 건당 이용: 월 기본료(원)와 들어 있는 건수, (몇 건까지, 건당 원)
BASE, FREE, STEPS = 300000, 200, [(1000, 500), (5000, 300), (10 ** 9, 200)]
SHOW = ['경기 양주시', '경기 동두천시', '경기 포천시', '경기 구리시', '경기 하남시', '경기 김포시', '서울 노원구', '경기 남양주시', '경기 의정부시', '서울 강남구', '경기 평택시']   # 예로 드는 곳. 어느 줄에 들어갈지는 주택형 수로 정한다
EX = ['경기 남양주시', '경기 구리시', '경기 하남시']
won = lambda v: f'{v:,.0f}만 원'
short = lambda k: k.split()[-1][:-1]


def counts():
    c = {}
    for r in json.load(open(os.path.join(ROOT, 'data', 'plans', 'open.json'), encoding='utf-8'))['목록']: c[r[2]] = c.get(r[2], 0) + r[6]
    return c


def tier(n): return next(k for k, (lim, _, _) in enumerate(TIERS) if n <= lim)


def per_use(n):
    """건당 이용 한 달 요금(원)"""
    t, lo = BASE, FREE
    for hi, w in STEPS: t += max(0, min(n, hi) - lo) * w; lo = hi
    return t


assert (240 * BUY, 240 * KEEP) == (720, 72), '구입형·혼합형 셈이 확정값과 다름'
assert [per_use(n) for n in (200, 500, 2000, 6000)] == [300000, 450000, 1000000, 2100000], '건당 요금 셈이 확정값과 다름'


def rules():
    return [('<b>계약 기간</b>', f'범위 구독은 최소 {MIN_MONTHS}개월입니다. 건당 이용은 달마다 기본료와 쓴 건수로 냅니다.'),
            ('<b>구독 기간 동안</b>', '새 주택형과 고친 자료를 수시로 추가하며 주택형마다 등급(정식 / 검수 전)을 표시합니다.'),
            ('<b>기간이 끝나면</b>', '받은 자료는 지웁니다. 고객에게 내준 견적서의 총액 기록만 남길 수 있습니다.'),
            ('<b>견본</b>', f'주택형 {SAMPLES}개를 무료로 드립니다. 견본 제공 확인서를 받은 뒤 보냅니다.')]


def state(table):
    """상품별로 지금 쓸 수 있는지. 상태가 바뀌면 여기만 고친다"""
    on, half, off = '<b class="on">지금 이용 가능</b>', '견본 가능<span class="cm">, </span><br><span class="off">전체본 준비 중</span>', '<span class="off">준비 중</span>'; one = TIERS[0][2]
    return table(['상품', '상태', '이용료'], [
        ('<b>방별 면적표·주택형별 요약</b>', on, f'연 {won(one * TABLE_ONLY)}부터'), ('<b>좌표·도면 그림 포함</b>', half, f'연 {won(one)}부터'), ('<b>건당 이용</b>', off, f'월 {won(BASE / 10000)}부터'),
        ('<b>화면 끼워 넣기, 연동창구</b>', off, '연동 방식은 협의'), ('<b>기본형·확장형 구분</b>', off, '열 때 안내')], 'num price3 state', (2,))


def blocks(table, h='h3'):
    """(상품과 상태, 이용 방식, 범위 구독, 구입형·혼합형, 건당 이용, 예시) 토막. table(머리, 줄, 꼴, 오른쪽 맞춤 칸)"""
    C = counts(); g = lambda v: f'<b class="amt">{v}</b>'; pc = lambda v: f'{v * 100:.0f}%'
    where = [[], [], []]
    for k in SHOW: where[tier(C[k])].append(f'{short(k)}&nbsp;{C[k]:,}')
    rows = [(f'시·군·구 1곳<br><small>{nm}</small>', ', '.join(where[i]), won(v)) for i, (_, nm, v) in enumerate(TIERS)]
    rows += [(a, '', won(v)) for a, v in WHOLE[:-1]] + [(f'<b>{WHOLE[-1][0]}</b>', '', g(won(WHOLE[-1][1])))]
    fee = [TIERS[tier(C[k])][2] for k in EX]; three = [fee[0]] + [v * (1 - NEXT_OFF) for v in fee[1:]]; names = ' + '.join(short(k) for k in EX)
    lo, steps = FREE, [(f'월 기본료 <small>{FREE}건 포함</small>', won(BASE / 10000))]
    for hi, w in STEPS: steps.append((f'{lo + 1:,}~{hi:,}건' if hi < 10 ** 9 else f'{lo + 1:,}건부터', f'건당 {w}원')); lo = hi
    return [
        state(table) + '\n  <p class="nt">단지 기본자료, 공사비 기준표, 캐드 파일은 별도로 문의해 주세요.</p>',
        f'<{h}>이용 방식</{h}>\n  ' + table(['구분', '내용'], rules(), 'step'),
        f'<{h}>범위 구독</{h}>\n  ' + table(['이용 범위', '해당하는 곳의 예와 주택형 수', '연 이용료'], rows, 'num area', (2,))
        + f'\n  <p class="nt">방별 면적표·주택형별 요약은 지금 이용 가능, 좌표·도면 그림은 견본 가능·전체본 준비 중입니다. 위 금액은 방 넓이, 방 경계 좌표, 도면 그림이 모두 들어 있는 값입니다. 방별 면적표만 쓰시면 각 금액의 절반입니다. 둘째 시·군·구부터는 그 금액에서 {pc(NEXT_OFF)}를 뺍니다.</p>',
        f'<{h}>구입형과 혼합형</{h}>\n  <p class="buy">구입형은 같은 범위 연 이용료의 {BUY}배이며, 기준일의 자료를 기간 제한 없이 쓰십니다. 이후 추가되거나 고친 자료는 들어 있지 않습니다. 혼합형은 구입(연 이용료의 {BUY}배)한 뒤 2년째부터 연 이용료의 <span style="white-space:nowrap">{pc(KEEP)}로</span> 추가·수정 자료를 이어 받습니다.</p>',
        f'<{h}>건당 이용 <span class="soon">준비 중</span></{h}>\n  ' + table(['한 달 확정 건수', '이용료'], steps, 'num price2', (1,))
        + '\n  <p class="nt">범위는 수도권 전체이며, 연동창구로 한 건씩 드립니다. 1건은 고객이 주택형을 열어 공간을 고르고 견적을 확정한 것입니다. 단지 찾기와 목록 보기, 같은 고객이 같은 주택형을 30분 안에 다시 확정한 것, 시험용은 세지 않습니다.</p>',
        f'<{h}>이용 예시</{h}>\n  ' + table(['쓰는 경우', '이용료'], [
            (f'범위 구독, {short(EX[0])} 1곳 <small>주택형 {C[EX[0]]:,}개</small>', g(f'연 {won(fee[0])}')),
            (f'범위 구독, {names} <small>{" + ".join(f"{v:,.0f}" for v in three)}</small>', g(f'연 {won(sum(three))}')),
            ('범위 구독, 수도권 전체', g(f'연 {won(WHOLE[-1][1])}')),
            (f'구입형, {short(EX[0])} 1곳 <small>{fee[0]} × {BUY}</small>', g(won(fee[0] * BUY))),
            (f'혼합형, {short(EX[0])} 1곳 <small>첫해 {won(fee[0] * BUY)}</small>', g(f'2년째부터 연 {won(fee[0] * KEEP)}'))] + [(f'건당 이용, 한 달 {n:,}건', g(f'월 {won(per_use(n) / 10000)}')) for n in (200, 500, 2000, 6000)], 'num price2 ex', (1,))]


def sheet():
    """인쇄용 가격표. 꾸밈은 카탈로그(catalog_page.py)와 같은 문서 양식"""
    import catalog_page as C, live_numbers as LN
    N = LN.J('catalog', 'numbers.json'); d = N['기준일']; day = f'{d[:4]}년 {int(d[5:7])}월 {int(d[8:])}일'; T, R, A, B, S, X = blocks(C.table, 'h2')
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
.step td:first-child{{width:25%}}.price3 th:nth-child(n+2){{width:27%}}.price2 th:nth-child(2){{width:34%}}.area th:nth-child(1){{width:29%}}.area th:nth-child(3){{width:20%}}
.pg:last-child h2{{margin-top:5.5mm}}.pg:last-child td{{padding-top:1.25mm;padding-bottom:1.25mm}}
.amt{{color:#1F5E2E}}.soon.on{{color:#1C1F1B;font-weight:600}}.off{{color:#6B7067}}.ex small,.area small{{margin-left:6px}}.area br,.state br{{display:none}}.pg td{{padding-top:1.35mm;padding-bottom:1.35mm}}.buy{{font-size:10pt;line-height:1.7}}.state th:nth-child(2){{width:30%}}.nt{{font-size:9.3pt;line-height:1.7;color:#6B7067;margin-top:2.5mm}}
.ft{{margin-top:auto;padding-top:4mm;border-top:1px solid #DCDFD8;display:flex;justify-content:space-between;font-size:8.8pt;color:#6B7067;line-height:1.7}}
</style></head><body>
''' + ''.join(f'''<section class="pg"><div class="top"><div class="brand"><span>집</span>집지니</div><div>자료 이용 가격표</div></div>
{b}
<div class="ft"><div>집지니 · 대표 박찬영 · 사업자등록번호 874-10-00088<br>인천광역시 강화군 동문로 33 · thecloudstay@gmail.com · jipjini.com/data.html</div><div>{i} / 2</div></div></section>
''' for i, b in ((1, f'<h1>자료 이용 가격표</h1><p class="lead">수도권 아파트 주택형별 방 면적과 도면 자료 · {day} 기준 · 부가세 별도</p><h2>상품과 상태</h2>{T}{A}{B}'), (2, f'{R}{S}{X}'))) + '</body></html>\n'


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--out', required=True); a = a.parse_args()
    open(a.out, 'w', encoding='utf-8').write(sheet()); print('가격표', a.out)
