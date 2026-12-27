# -*- coding: utf-8 -*-
"""쪽에 적힌 숫자 글자를 실제 자료 값으로 채워 둔다 (2026-12-26).
   원인: 숫자는 assets/live_stats.js 가 「쪽을 연 뒤」에만 채웠고 파일 속 글자를 다시 쓰는 작업이 없었다.
         그래서 검색 로봇·미리보기처럼 스크립트가 돌지 않는 곳에는 11월 13일 숫자(평형 79 · 단지 78)가 계속 보였다.
   고침: 매일 도는 사이트 자동화와 도면 공개 작업이 이 파일을 불러 글자까지 같은 값으로 바꾼다.
     data-live="이름"  live_stats.js 와 같은 이름·같은 셈
     data-num="이름"   data/catalog/numbers.json 의 값(스크립트로는 안 바뀌고 여기서만 채움)
   쓰는 법: python3 tools/catalog_data.py && python3 tools/live_numbers.py"""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unit_name as U
import data_words as DW
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ['index.html', 'apt.html', 'about.html', 'data.html', 'ir/index.html', 'classic.html']
J = lambda *p: json.load(open(os.path.join(ROOT, 'data', *p), encoding='utf-8'))
SAMPLE = ('A47296507', '110B')   # 견본 평형 하나 — 자료 판매 쪽과 카탈로그가 같이 쓴다
day = lambda s: '%d월 %d일' % (int(s[5:7]), int(s[8:10]))


def sample():
    d = J('plans', SAMPLE[0] + '.json'); t = next(x for x in d['평형'] if x['이름'] == SAMPLE[1])
    q = json.loads(subprocess.run(['node', os.path.join(ROOT, 'tools', 'catalog_count.js'), *SAMPLE], capture_output=True, text=True, check=True).stdout)
    loc = next(r[2] + ' ' + r[3] for r in J('apt', 'find.json') if r[0] == SAMPLE[0])
    name = d['단지']; dong = loc.split()[-1]
    return (name[len(dong):].strip() if name.startswith(dong + ' ') else name), loc, t, q


def sample_html():
    """data.html 의 「견본: 방별 물량표」 — 사이트 물량 계산(assets/qty_calc.js) 값 그대로"""
    name, loc, t, q = sample(); IN = [r for r in q['방'] if r['종류'] not in ('발코니', '실외기실', '피트')]; bal = [r for r in q['방'] if r['종류'] == '발코니']
    f = lambda v: '없음' if v is None else f'{v:.1f}'
    rows = '\n'.join(f"          <tr><td>{r['이름']}</td><td>{f(r['바닥'])}</td><td>{f(r['벽_순'])}</td><td>{f(r['걸레받이'])}</td></tr>" for r in IN)
    A, W, B = sum(r['바닥'] for r in IN), sum(r['벽_순'] for r in IN), sum(r['걸레받이'] or 0 for r in IN)
    if not DW.WALL_ON: return sample_flat(name, loc, t, q, IN, bal, f)     # 벽 넓이 계산을 고치는 동안 벽 칸을 뺀 표
    return f"""<!--SAMPLE-->
      <h2>견본: 방별 물량표</h2>
      <p class="sub">{loc} {name} {U.paren(t)}를 집지니가 다시 그린 도면에서 그대로 계산한 숫자입니다.</p>
      <div class="qs"><table>
        <thead><tr><th>공간</th><th>바닥 ㎡</th><th>벽 ㎡</th><th>걸레받이 m</th></tr></thead>
        <tbody>
{rows}
        </tbody>
        <tfoot><tr><td>실내 합계</td><td>{A:.1f}</td><td>{W:.1f}</td><td>{B:.1f}</td></tr></tfoot>
        <caption>벽 면적은 천장 높이 2.3m에서 문·창을 뺀 값입니다. 문 폭은 표준값(방 900㎜, 욕실 750㎜)입니다. 발코니 {len(bal)}곳, 창 {q['창']}개, 문 {q['문']}개가 자료에 함께 들어 있습니다. 자재를 주문하기 전에는 현장에서 재야 합니다.</caption>
      </table></div><!--/SAMPLE-->"""


def sample_flat(name, loc, t, q, IN, bal, f):
    rows = '\n'.join(f"          <tr><td>{r['이름']}</td><td>{f(r['바닥'])}</td><td>{f(r['둘레'])}</td></tr>" for r in IN)
    return f"""<!--SAMPLE-->
      <h2>견본: 방별 물량표</h2>
      <p class="sub">{loc} {name} {U.paren(t)}를 집지니가 다시 그린 도면에서 그대로 계산한 숫자입니다.</p>
      <div class="qs"><table>
        <thead><tr><th>공간</th><th>바닥 ㎡</th><th>둘레 m</th></tr></thead>
        <tbody>
{rows}
        </tbody>
        <tfoot><tr><td>실내 합계</td><td>{sum(r['바닥'] for r in IN):.1f}</td><td></td></tr></tfoot>
        <caption>벽과 걸레받이 물량도 자료에 들어 있습니다. 발코니 {len(bal)}곳, 창 {q['창']}개, 문 {q['문']}개가 함께 들어 있습니다. 자재를 주문하기 전에는 현장에서 재야 합니다.</caption>
      </table></div><!--/SAMPLE-->"""


def quality_html(N, table):
    """「품질 관리」 표 — 자료 판매 쪽과 카탈로그가 같은 글을 쓴다. table(머리, 줄) 은 쪽마다 다른 표 그리기.
       2026-12-27 대표 지시: 하는 일만 적는다. 내린 수·틀린 수는 적지 않는다"""
    return table(['단계', '하는 일'], [
        ('<b>1. 자동 변환</b>', '평면을 집지니 도면으로 다시 그리고, 원본과 닮은 정도를 점수로 매깁니다.'),
        ('<b>2. 원본 대조</b>', '원본 그림과 겹쳐 봅니다. 검수&nbsp;전 주택형은 바닥색, 방 수, 방 넓이도 맞춰 봅니다. 여러 단지가 같은 평면을 쓰면 그 단지에 있는 넓이인지 봅니다.'),
        ('<b>3. 독립 감사</b>', '만든 쪽과 따로 합니다. 새로 연 묶음에서 표본을 뽑아 원본과 하나씩 맞춰 봅니다.'),
        ('<b>4. 공개</b>', f'{N["점수_최저"]}점 이상이고 공개 기준을 통과한 주택형만 올립니다. 수시로 추가하며 {DW.GRADE}')])


def area_note(N):
    """방 넓이를 재는 기준. 비율은 공개 주택형 전부의 가운데값(plan_quality.py 가 계산)"""
    return (f'{DW.ACC} 전용면적에는 세대 안 칸막이벽이 들어가므로, 방 넓이를 모두 더하면 보통 전용면적의 약 {N["방넓이합_비율"]}%입니다. '
            '비율은 주택형마다 다르고, 발코니를 넓혀 그린 평면은 전용면적을 넘기도 합니다. '
            '')


def quality_note(N):
    return (DW.ACC, area_note(N).replace(DW.ACC + ' ', ''),
            '「검수&nbsp;전」은 사람이 한 장씩 확인하기 전이라는 표시입니다. 견적에 쓰면 현장 실측 뒤 정산합니다.')


def quality_page():
    """data.html 의 「품질 관리」 토막"""
    N = J('catalog', 'numbers.json')
    tb = lambda head, rows: '<table class="qmt"><thead><tr>' + ''.join(f'<th>{h}</th>' for h in head) + '</tr></thead><tbody>\n' + '\n'.join('    <tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows) + '\n  </tbody></table>'
    return f"""<!--QUALITY-->
  <h3 class="qmh" id="quality">품질 관리</h3>
  {quality_html(N, tb)}
  <p class="qmn">{('</p>' + chr(10) + '  <p class="qmn">').join(quality_note(N))}</p>
  <!--/QUALITY-->"""


def cover(N):
    """수도권 전체 단지 가운데 평면 자료가 있는 비율(%)"""
    return '%.1f' % (N['열린_단지'] / N['단지_원천'] * 100)


def values():
    t = J('apt', 'index.json')['합계']; log = J('plans', 'opened.json'); last, prev = log[-1], log[-2]; N = J('catalog', 'numbers.json')
    op, al = max(t[2], last['단지']), N['단지_원천']
    live = {'all': f'{al:,}', 'open': f'{op:,}', 'types': f"{last['평형']:,}", 'today': f"{max(0, last['평형'] - prev['평형']):,}",
            'pctAll': '%.1f' % (op / al * 100), 'date': day(last['날']), 'grew': day(N['마지막_공개'])}
    num = {k: f'{v:,}' for k, v in N.items() if isinstance(v, int)}
    num['공개율'] = cover(N)
    num['건축물대장'] = f"{N['따로_확인한_값']['건축물대장_결합']:,}"
    return live, num


def main():
    live, num = values(); miss = []
    def fill(attr, S):
        def f(m):
            if m.group(2) not in S: miss.append(m.group(2)); return m.group(0)
            return m.group(1) + S[m.group(2)] + '<'
        return lambda s: re.sub(r'(<[^<>]*\b%s="([^"]+)"[^<>]*>)[^<]*<' % attr, f, s)
    for p in PAGES:
        fp = os.path.join(ROOT, p); s = o = open(fp, encoding='utf-8', newline='').read()
        if '<!--SAMPLE-->' in s: s = re.sub(r'<!--SAMPLE-->.*?<!--/SAMPLE-->', lambda m: sample_html(), s, flags=re.S)
        if '<!--QUALITY-->' in s: s = re.sub(r'<!--QUALITY-->.*?<!--/QUALITY-->', lambda m: quality_page(), s, flags=re.S)
        s = fill('data-num', num)(fill('data-live', live)(s))
        s = re.sub(r'(data-num-bar="([^"]+)" style="width:)[\d.]+%', lambda m: m.group(1) + num[m.group(2)] + '%', s)
        s = re.sub(r'(data-live-bar="(\w+)" style="width:)[\d.]+%', lambda m: m.group(1) + live[m.group(2)] + '%', s)
        if s != o: open(fp, 'w', encoding='utf-8', newline='').write(s); print('고침', p)
    for p in ('llms.txt', 'llms-full.txt'):   # 인공지능 검색 안내 글
        fp = os.path.join(ROOT, p); s = o = open(fp, encoding='utf-8', newline='').read()
        s, k = re.subn(r'(서울·경기·인천 )[\d,]+개 단지, [\d,]+개 평형', lambda m: f"{m.group(1)}{live['open']}개 단지, {live['types']}개 평형", s)
        if not k: miss.append(p + ' 단지·평형 줄')
        if s != o: open(fp, 'w', encoding='utf-8', newline='').write(s); print('고침', p)
    if miss: sys.exit('채울 값을 못 찾음: ' + ', '.join(sorted(set(miss))))   # 조용히 낡지 않게 멈춘다


if __name__ == '__main__': main()
