# -*- coding: utf-8 -*-
"""이용권 가격 한 벌 (2026-12-27 대표 확정). 카탈로그의 「이용 방식과 가격」 토막과 인쇄용 가격표가 같은 값을 쓴다. 가격은 이 파일에서만 고친다.
   쓰는 법: python3 tools/catalog_page.py                     카탈로그 쪽
            python3 tools/price_table.py --out <파일.html>     인쇄용 가격표(A4 두 쪽). 크롬으로 피디에프를 만든다"""
import argparse, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN_MONTHS, SAMPLES, XY = 12, 3, 2          # 최소 계약 개월 · 무료 견본 수 · 좌표 포함은 면적표의 몇 배
AREA = [('시·군·구 1곳', 120), ('시·군·구 추가 1곳', 60), ('인천 전체', 250), ('서울 전체', 600), ('경기 전체', 700), ('수도권 전체', 1200)]   # 연 이용료, 만 원
EMBED = [('3,000건까지', 49), ('1만 건까지', 99), ('3만 건까지', 190)]                                                                # 월 이용료, 만 원
SETUP, TRIAL = 100, 30
EX_CITY = '경기 남양주시'                      # 예시로 드는 한 시. 주택형 수는 열린 목록에서 센다
won = lambda v: f'{v:,}만 원'


def city_types():
    return sum(r[6] for r in json.load(open(os.path.join(ROOT, 'data', 'plans', 'open.json'), encoding='utf-8'))['목록'] if r[2] == EX_CITY)


def rules():
    return [('<b>계약 기간</b>', f'기간을 정해 쓰는 이용권입니다. 최소 계약은 {MIN_MONTHS}개월입니다.'),
            ('<b>이용 기간 동안</b>', '새 주택형과 고친 자료를 검증을 마친 것부터 수시로 더해 드립니다.'),
            ('<b>기간이 끝나면</b>', '받은 자료는 지웁니다. 그동안 발행한 견적서는 그대로 두셔도 됩니다.'),
            ('<b>견본</b>', f'주택형 {SAMPLES}개까지 무료입니다.')]


def state(table):
    """상품별로 지금 쓸 수 있는지. 상태가 바뀌면 여기만 고친다"""
    P = dict(AREA); on, off = '<b class="on">지금 이용 가능</b>', '<span class="off">준비 중</span>'; one = P['시·군·구 1곳']
    return table(['상품', '상태', '이용료'], [
        ('<b>방별 면적표 이용권</b>', on, f'연 {won(one)}부터'), ('<b>좌표 포함 이용권</b>', on, f'연 {won(one * XY)}부터'),
        ('<b>화면 끼워 넣기</b>', off, f'예정 월 {won(EMBED[0][1])}부터'), ('<b>연동창구</b>', off, '열 때 안내'), ('<b>기본형·확장형 구분</b>', off, '열 때 안내')], 'num price3 state', (2,))


def blocks(table, h='h3'):
    """(상품과 상태, 이용 방식, 이용권 가격, 화면 끼워 넣기, 예시) 토막. table(머리, 줄, 꼴, 오른쪽 맞춤 칸)"""
    P = dict(AREA); one, every = P['시·군·구 1곳'], P['수도권 전체']; g = lambda v: f'<b class="amt">{won(v)}</b>'
    n = city_types()
    return [
        state(table) + '\n  <p class="nt">단지 기본자료, 공사비 기준표, 캐드 파일은 별도로 문의해 주세요.</p>',
        f'<{h}>이용 방식</{h}>\n  ' + table(['구분', '내용'], rules(), 'step'),
        f'<{h}>자료 이용권 <span class="soon on">지금 이용 가능</span></{h}>\n  ' + table(['이용 범위', '방별 면적표<br><small>연 이용료</small>', '좌표 포함<br><small>연 이용료</small>'], [(a, won(v), won(v * XY)) for a, v in AREA[:-1]] + [(f'<b>{AREA[-1][0]}</b>', g(every), g(every * XY))], 'num price3', (1, 2))
        + '\n  <p class="nt">방별 면적표는 방마다 바닥·벽·걸레받이와 발코니 넓이를 적은 표입니다. 좌표 포함은 여기에 방 경계 좌표와 도면을 더한 것입니다. 추가 1곳은 첫 시·군·구와 함께 계약할 때의 값입니다.</p>',
        f'<{h}>화면 끼워 넣기 <span class="soon">준비 중 · 예정 가격</span></{h}>\n  ' + table(['월 사용량', '이용료'], [(a, f'월 {won(v)}') for a, v in EMBED] + [('설치 <small>처음 한 번</small>', won(SETUP))], 'num price2', (1,))
        + f'\n  <p class="nt">1건은 고객이 주택형에서 넓이 합을 확정한 한 번입니다. 시험은 {won(TRIAL)}이며, 이어서 계약하시면 설치비에서 뺍니다.</p>',
        f'<{h}>이용 예시</{h}>\n  ' + table(['쓰는 경우', '이용권', '연 이용료'], [
            (f'자재 유통사가 남양주시 한 곳의 자료를 씀<br><small>주택형 {n:,}개</small>', '방별 면적표', g(one)),
            (f'같은 범위를 방 경계 좌표와 도면까지 씀<br><small>주택형 {n:,}개</small>', '좌표 포함', g(one * XY)),
            ('수도권 전체의 면적표를 씀', '방별 면적표', g(every))], 'num price3 ex', (2,))]


def sheet():
    """인쇄용 가격표. 꾸밈은 카탈로그(catalog_page.py)와 같은 문서 양식"""
    import catalog_page as C, live_numbers as LN
    N = LN.J('catalog', 'numbers.json'); d = N['기준일']; day = f'{d[:4]}년 {int(d[5:7])}월 {int(d[8:])}일'; T, R, A, S, X = blocks(C.table, 'h2')
    return f'''<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8"><meta name="author" content="집지니"><title>집지니 자료 이용권 가격표</title>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
@page{{size:A4;margin:0}}
body{{color:#1C1F1B;font:400 10.5pt/1.75 "IBM Plex Sans KR",sans-serif;word-break:keep-all;font-variant-numeric:tabular-nums;-webkit-print-color-adjust:exact}}
.pg{{width:210mm;height:297mm;padding:16mm 19mm 14mm;display:flex;flex-direction:column;break-after:page;overflow:hidden}}.pg:last-child{{break-after:auto}}
.top{{display:flex;justify-content:space-between;align-items:center;padding-bottom:4mm;border-bottom:1px solid #DCDFD8;font-size:9.5pt;color:#6B7067}}
.brand{{display:flex;gap:7px;align-items:center;font-weight:700;font-size:12.5pt;color:#1C1F1B}}.brand span{{width:22px;height:22px;border-radius:4px;background:#1F5E2E;color:#fff;display:grid;place-items:center;font-size:10pt}}
h1{{font-size:23pt;line-height:1.35;font-weight:700;letter-spacing:-.5px;margin:12mm 0 3mm}}
.lead{{font-size:11pt;color:#1C1F1B;margin-bottom:8mm}}
h2{{font-size:14pt;font-weight:600;margin:9mm 0 2.5mm;letter-spacing:-.2px}}.pg:nth-child(2)>h2:first-of-type{{margin-top:7mm}}
.soon{{font-size:9.5pt;font-weight:400;color:#6B7067;margin-left:8px;letter-spacing:0}}
table{{width:100%;border-collapse:collapse}}
th{{font-weight:500;font-size:9.3pt;line-height:1.5;color:#6B7067;text-align:left;border-bottom:1px solid #1C1F1B;padding:2mm 2mm;vertical-align:bottom}}
td{{border-bottom:1px solid #DCDFD8;padding:2.3mm 2mm;vertical-align:top}}
th:first-child,td:first-child{{padding-left:0}}th:last-child,td:last-child{{padding-right:0}}
.r{{text-align:right;white-space:nowrap}}td b{{font-weight:600}}small{{font-size:9pt;color:#6B7067}}
.step td:first-child{{width:25%}}.price3 th:nth-child(n+2){{width:27%}}.ex th:nth-child(3){{width:24%}}.ex th:nth-child(2){{width:22%}}
.amt{{color:#1F5E2E}}.soon.on{{color:#1C1F1B;font-weight:600}}.off{{color:#6B7067}}.pg:nth-child(2) td{{padding-top:1.8mm;padding-bottom:1.8mm}}.pg:nth-child(2) h2{{margin-top:7mm}}.ex br{{display:none}}.ex small{{margin-left:6px}}.state th:nth-child(2){{width:30%}}.state td{{padding-top:3mm;padding-bottom:3mm}}.nt{{font-size:9.3pt;line-height:1.75;color:#6B7067;margin-top:3.5mm}}
.ft{{margin-top:auto;padding-top:4mm;border-top:1px solid #DCDFD8;display:flex;justify-content:space-between;font-size:8.8pt;color:#6B7067;line-height:1.7}}
</style></head><body>
''' + ''.join(f'''<section class="pg"><div class="top"><div class="brand"><span>집</span>집지니</div><div>자료 이용권 가격표</div></div>
{b}
<div class="ft"><div>집지니 · 대표 박찬영 · 사업자등록번호 874-10-00088<br>인천광역시 강화군 동문로 33 · thecloudstay@gmail.com · jipjini.com/data.html</div><div>{i} / 2</div></div></section>
''' for i, b in ((1, f'<h1>자료 이용권 가격표</h1><p class="lead">수도권 아파트 주택형별 방 면적과 도면 자료 · {day} 기준 · 부가세 별도</p><h2>상품과 상태</h2>{T}{R}'), (2, f'{A}{S}{X}'))) + '</body></html>\n'


if __name__ == '__main__':
    a = argparse.ArgumentParser(); a.add_argument('--out', required=True); a = a.parse_args()
    open(a.out, 'w', encoding='utf-8').write(sheet()); print('가격표', a.out)
