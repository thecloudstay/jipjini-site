# -*- coding: utf-8 -*-
"""「집지니 데이터」 가운데 평면 말고 다른 자료의 쪽 (2026-12-27 기획안 감독 확정)
   만드는 쪽   data-works.html(공용부 공사) · data-building.html(단지·건물) · data-fee.html(관리비·운영) · data-cost.html(공사비·시방)
               data-report.html(보고서·대행) · data-price.html(가격표) · data-price-print.html(인쇄용, 검색 제외) · data-sample.html(견본 모음)
   값은 price_table.py, 한계 문장과 상태 말은 data_words.py, 숫자는 data/catalog/goods.json(goods_count.py 가 셈)에서만 온다. 이 파일에 요금·건수를 손으로 적지 않는다.
   낙찰 금액과 단지 이름은 goods.json 에 이미 가린 글자로 들어 있다. 원 금액·업체 이름을 이 파일이나 쪽에 적지 않는다.
   맡긴 검색어
     data-works.html     아파트 외벽 도장 낙찰가 · 외벽 면적 · 옥상 방수 낙찰 · 승강기 교체 입찰
     data-building.html  아파트 단지 목록 자료 · 건축물대장 단지 자료
     data-fee.html       아파트 관리비 비교 · 입주자대표회의 보고서 · 장기수선 공사비
     data-cost.html      인테리어 공사비 기준표 · 공정별 단가표 · 시방 규칙
     data-report.html    아파트 공사비 미리 계산 · 누수 복구비 근거
     data-price.html     아파트 자료 가격 · 자료 이용료
     data-sample.html    아파트 자료 견본
   data_pages.py 가 매일 함께 부른다."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data_words as W, price_table as P, data_pages as D
from html import escape as esc
G = D.J('catalog', 'goods.json'); N = D.N; tb, won, w1 = D.tb, P.won, P.w1; K = P.AREA_GOODS
c = lambda v: f'{v:,}'
F, L9, RF, BD, EV, CX, OLD, FE, CK, CO = (G[k] for k in ('외벽', '외벽목록', '옥상주차장목록', '입찰', '승강기', '단지', '노후', '관리비', '점검', '공사비'))
O5 = F['오백']; LIMIT = [s.format(전체=CX['기본'], 도형=F['단지'], 추정=F['추정높이_동']) for s in W.FACADE]
won4 = lambda v: f'{v // 10000:,}만 {v % 10000:,}원' if v >= 10000 else f'{v:,}원'
eok = lambda v: f'{v // 10000}조 {v % 10000:,}억' if v >= 10000 else f'{v:,}억'
man = lambda v: f'{v // 10000}만' + (f' {v % 10000 // 1000}천' if v % 10000 >= 1000 else '')
SC = {'제목에 다른 공종 안 보임': '단독', '여러 공사 묶음': '묶음', '부분 공사': '부분', '범위를 가릴 수 없음': '가릴 수 없음'}
btn = lambda *L: '<div class="hb">' + ''.join(f'<a class="btn{" ghost" if i else ""}" href="{h}">{t}</a>' for i, (h, t) in enumerate(L)) + '</div>'
nt = lambda *S: ''.join(f'\n  <p class="nt">{s}</p>' for s in S)


def hbars(rows, unit, mx=None, note=lambda r: '', on=()):
    """막대 표. rows = (이름, 값, …)"""
    mx = mx or max(r[1] for r in rows)
    return '<table class="pt hbar"><tbody>' + ''.join(f'<tr><td class="w">{r[0]}</td><td class="b"><i{"" if not on or r[0] in on else " class=q"} style="width:{r[1] / mx * 100:.1f}%"></i></td><td class="r">{r[1]:,}{unit}{note(r)}</td></tr>' for r in rows) + '</tbody></table>'


def price(keys, extra=()):
    """이 쪽 상품만 뽑은 값 표"""
    st = tb(['상품', '받는 꼴', '상태'], [(K[k][0], SHAPE[k], K[k][3]) for k in keys] + [(a, b, s) for a, b, s, _ in extra], 's')
    ar = tb(['범위별 값 <small>만 원, 부가세 별도</small>', *P.REG], [(f'{K[k][0]} <small>{K[k][2]}</small>', *P.line(K[k][1])) for k in keys], 'four', (1, 2, 3, 4)) if keys else ''
    ex = tb(['상품', '값'], [(a, v) for a, _, _, v in extra], '', (1,)) if extra else ''
    return st + ar + ex


SHAPE = {'외벽': '표 파일 5종과 설명서', '옥상': '표 파일. 건별 목록과 단지별 옥상 자리 넓이', '승강기': '표 파일과 설명서', '대장': '표 파일 한 벌. 노후 단지 분포표를 덤으로 드립니다', '관리비': f'표 파일. {W.FEE_NEW}', '점검': '표 파일'}
AREA_RULE = f'「연」은 최소 {P.MIN_MONTHS}개월이며 그동안 나온 갱신본이 들어 있습니다. 기한 없이 쓰는 구입형은 연 값의 {P.BUY}배입니다.'
ONCE_RULE = f'기준일 판을 한 번에 사시는 값입니다. {P.MIN_MONTHS}개월 안에 갱신본이 나오면 1회 무상으로 드립니다.'
PRICE_LINK = '묶음과 시범 값은 <a href="data-price.html#pack">가격표</a>에 있습니다.'


def data_ld(path, name, desc, keys, more=(), kw=()):
    of = [D.offer(f'{K[k][0]} {a}', v * 10000, K[k][2], path) for k in keys for a, v in zip(P.REG, P.line(K[k][1]))] + [D.offer(a, v, u, path) for a, v, u in more]
    return {'@type': 'Dataset', '@id': D.SITE + path + '#dataset', 'name': name, 'description': desc, 'url': D.SITE + path, 'inLanguage': 'ko', 'isAccessibleForFree': False, 'creator': D.BY, 'publisher': D.BY, 'dateModified': G['센_날'], 'keywords': list(kw), 'license': D.SITE + 'data/catalog/#terms', 'offers': of}


# ── 실물 예시와 받는 모습 (2026-12-27 대표 「예시 사진 등 시각자료가 부족하다, 어떻게 받는지 예시같은것도 같이 보여주자」) ──
#   표는 좁은 화면에서도 읽히게 진짜 표로 넣고, 그림은 도면·건물 외곽·문서에만 쓴다. 그림은 tools/goods_shots.py 가 실제 자료로 그린다(금액과 이름은 가린 뒤에 그림)
IMG = {'rooms': ('ex-open-rooms', 1400, 760), 'base': ('ex-open-base', 1500, 608), 'dong': ('ex-open-dong', 1500, 653), 'plan': ('ex-plan', 1400, 1173), 'site': ('ex-site', 1300, 1138), 'est': ('ex-est', 1100, 1712), 'order': ('ex-order', 1100, 2115), 'guide': ('ex-guide', 1100, 1455), 'mtg': ('ex-mtg', 1100, 1605), 'skp': ('sketchup-iso', 962, 710)}


MV = '<span class="mv"> 옆으로 밀면 이어집니다.</span>'


def fig(k, alt, cap, cls=''):
    f, w, h = IMG[k]; src = f'assets/data/{f}.webp'
    return f'<figure class="ex {cls}"><a href="{src}"><img src="{src}" width="{w}" height="{h}" alt="{esc(alt)}" loading="lazy"></a><figcaption>{cap}{MV if cls else ""}</figcaption></figure>'


def xl(name, rows, cap):
    """표 파일을 연 모습. 첫 줄이 칸 이름"""
    num = lambda v: re.fullmatch(r'[\d,.]+', v) is not None
    return (f'<figure class="xlf"><div class="xl"><p>{name}</p><div><table><tbody>' + ''.join(f'<tr><th>{i + 1}</th>' + ''.join(f'<td{" class=r" if i and num(v) else ""}>{esc(v)}</td>' for v in r) + '</tr>' for i, r in enumerate(rows)) + f'</tbody></table></div></div><figcaption>{cap}{MV}</figcaption></figure>')


def xl_rooms(): return xl('01_방별_면적표_견본.csv', [r[1:3] + r[4:] for r in G['방별견본']], '별내청학주공3단지 110B의 견본 파일을 연 모습입니다. 칸 일부만 옮겼습니다.')


def xl_dong(n=11):
    a = G['견본단지'][0]; return xl('물량표_동별.csv', [['단지 이름', '시·도', '시·군·구', '준공 연도', '동 이름', '층수', '높이 m', '둘레 m', '외벽 겉넓이 ㎡', '옥상 자리 ㎡']] + [['■■■', a['시도'], '■■구', a['준공'], d[0], str(d[1]), str(d[2]), str(d[3]), str(d[4]), str(d[5])] for d in a['동'][:n]], '동별 물량표를 연 모습입니다. 단지 이름과 구는 비우고 준공 연도는 범위로 적었습니다.')


def xl_base():
    import csv
    R = list(csv.reader(open(os.path.join(D.ROOT, 'files', 'data-samples', '03-complex-base-sample.csv'), encoding='utf-8-sig'))); ix = [R[0].index(k) for k in ('단지 번호', '단지', '시·군·구', '세대수', '동수', '사용승인일', '난방 방식', '승강기 대수', '주차 대수', '감시 카메라 대수', '관리 업체')]
    return xl('단지 대장_견본.csv', [[r[i] for i in ix] for r in R], '단지 대장 견본 10줄을 연 모습입니다. 관리 업체 칸은 가렸습니다.')


def range_bar():
    """외벽 낙찰 참고값의 범위"""
    lo, mid, hi = F['시세']['외벽겉넓이㎡']; a, b = 4500, 8600; x = lambda v: f'{(v - a) / (b - a) * 100:.1f}%'
    return (f'<div class="sp" role="img" aria-label="수도권 외벽 재도장 낙찰 {F["시세"]["건"]}건의 겉넓이 1제곱미터당 참고값. 아래 25퍼센트 {lo:,}원, 가운데 {mid:,}원, 위 25퍼센트 {hi:,}원"><div class="ax"><i style="left:{x(lo)};width:{(hi - lo) / (b - a) * 100:.1f}%"></i>'
            + ''.join(f'<u style="left:{x(v)}"></u><span style="left:{x(v)}"><b>{v:,}원</b>{t}</span>' for v, t in ((lo, '아래 25%'), (mid, '가운데'), (hi, '위 25%'))) + f'</div><p>수도권 외벽 재도장 낙찰 {F["시세"]["건"]}건, 겉넓이 1㎡당 참고값입니다. 견적 단가가 아닙니다.</p></div>')


COORD = """{
 "단지_이름": "별내청학주공3단지",
 "주택형_이름": "110B",
 "전용면적_㎡": 84.8,
 "공간": [
  { "이름": "안방", "종류": "방", "넓이_㎡": 17.76,
    "경계_㎜": [
      [1757, 4759], [1757, 0],
      [5489, 0], [5489, 4759]
    ] },
  …"""
kb = lambda v: f'{v / 1048576:.1f}메가바이트' if v > 1048576 else f'{v / 1024:.0f}킬로바이트'
SITE_CAP = f'서울의 {G["견본단지"][0]["세대"]} 단지를 위에서 본 외곽입니다. 동 이름 아래 숫자가 외벽 겉넓이입니다. 건물 도형으로 그렸습니다.'
SITE_ALT = '견본 단지의 주거동 10개와 부대동을 위에서 본 외곽선. 동마다 이름과 외벽 겉넓이가 적혀 있음'
EST_FIG = lambda: fig('est', '우리 단지 공사비 미리 계산 견본. 동별 물량 표, 지난 낙찰 세 건, 비슷한 단지 낙찰 참고값. 금액은 가림', '서울의 한 단지 자료로 만든 견본입니다. 단지 이름은 적지 않았고 금액은 앞 한 자리만 보입니다. 누르면 크게 보입니다.', 'docf')
MTG_FIG = lambda: fig('mtg', '입주자대표회의 보고서 첫 장. 관리비 항목 9가지 지수 막대, 공사와 용역 이력, 외벽과 옥상 물량. 금액은 가림', '서울의 한 단지 자료로 만든 견본 첫 장입니다. 단지 이름은 적지 않았고 금액은 앞 한 자리만 보입니다. 누르면 크게 보입니다.', 'docf')
ORDER_FIG = lambda: fig('order', '한 장짜리 자료 주문서. 주문하시는 분, 상품과 범위 표시 칸, 결제, 서명 칸', '주문서 한 장입니다. 상품과 범위에 표시하고 서명하시면 됩니다. 누르면 크게 보입니다.', 'docf')


def step(n, t, s, v): return f'<li><div><i>{n}</i><h3>{t}</h3><p>{s}</p></div><div>{v}</div></li>'


def get_file(sample, name=None, won_=None, files=True, days=None, send='문의 양식에서 자료를 고르시면 견본 제공 확인서 한 장을 받은 뒤 견본 파일을 보내 드립니다.'):
    """파일 상품을 받는 네 걸음. files 는 실제로 드리는 폴더의 (이름, 내용, 크기). True 면 외벽 도장 자료의 것"""
    v = won_ or P.line(K['외벽'][1])[0] * 10000; name = name or f'{K["외벽"][0]} {P.REG[0]}분'; own = files is True; L = G['받는파일'] if own else files
    got = (tb(['파일', '내용', '크기'], [(esc(n), esc(w), kb(z)) for n, w, z in L], 'fls', (2,)) if L else '') + (fig('guide', '외벽 도장 자료 설명서. 파일 목록, 계산식, 한계', '함께 드리는 설명서의 앞부분을 문서로 옮긴 것입니다. 누르면 크게 보입니다.', 'docf') if own else '')
    last = (f'{W.days(days)}에 ' if days else '') + '파일과 설명서를 드립니다.' + (' 표는 ' + ('외벽 도장 자료의 ' if own else '') + '실제 파일 목록입니다.' if L else '')
    return ('<ol class="get">' + step(1, '견본 받기', send, sample) + step(2, '주문서', '상품과 범위에 표시해 보내 주십니다.', ORDER_FIG())
            + step(3, '입금', f'주문서에 적힌 금액을 입금하십니다. 예로 {name}을 셈했습니다.', tb(['구분', '금액'], [('공급가액', w1(v)), ('부가세 10%', w1(v // 10)), ('합계', f'<b>{w1(v + v // 10)}</b>')], '', (1,)))
            + step(4, '파일과 설명서 받기', last, got) + '</ol>')


LEDGER = [('단지_대장.csv', '10,245개 단지. 시설 칸은 9,918개 단지에 붙음', 2665685), ('노후_단지_분포표.csv', '82개 시·군·구', 4418), ('설명.txt', '칸 설명과 알아 두실 점', 3547)]     # 2026-12-28 다시 만든 판매본의 실제 크기


def xl_cost():
    t = D.J('takeoff-map.json'); rows, seen = [], set()
    for k, v in t['items'].items():
        if v['work'] in seen or not v.get('unit') or not v.get('measure'): continue
        seen.add(v['work']); rows.append([t['works'][v['work']], v['label'].replace('LED ', ''), v['unit'], v['measure'], '■■■', '■■■'])
    return xl('공정별 공사비 기준표', [['공종', '항목', '단위', '물량 기준', '자재비', '노무비']] + rows[:12], '표에 들어가는 칸을 공종마다 한 항목씩 옮겼습니다. 단가 칸은 가렸고, 견본 엑셀에는 첫 줄 산식이 열려 있습니다.')


def get_doc(doc, days, name):
    return ('<ol class="get">' + step(1, '단지 이름 적기', '문의 양식의 「지역·범위」 칸에 단지 이름을 적습니다. 되는 단지인지 먼저 확인해 드립니다.', tb(['칸', '적는 예'], [('필요한 자료', name), ('지역·범위', '서울 서초구 ○○아파트')]))
            + step(2, '입금', '주문서를 보내 주시고 입금하십니다.', ORDER_FIG()) + step(3, '문서 받기', f'{W.days(days)}에 문서 한 부를 드립니다.', doc) + '</ol>')


def real_block():
    a = G['견본단지'][0]; R = [r for r in G['방별견본'][1:] if r[7] != '발코니']
    return f"""<!--REAL-->
<section id="real">
  <h2>받으시는 자료를 먼저 보십시오</h2>
  <p class="sub">모두 실제 자료로 만들었습니다. 낙찰 금액은 앞 한 자리만 보이고, 보고서 견본에는 단지 이름을 적지 않았습니다.</p>
  <h3 class="xh">방별 넓이와 도면</h3>
  <div class="ex2">{fig('plan', '별내청학주공3단지 110B 전용 84.8제곱미터 도면. 거실, 안방, 주방, 방 2개, 욕실 2개, 발코니 5곳의 이름과 넓이가 적혀 있음', '별내청학주공3단지 110B. 집지니가 다시 그린 도면입니다.', 'wd')}
  <div>{tb(['공간', '넓이', '둘레'], [(r[6], r[8] + '㎡', r[9] + 'm') for r in R], '', (1, 2))}<p class="qmn">도면과 같은 집입니다. 주택형마다 이 표가 한 벌씩 있습니다.</p></div></div>
  <h3 class="xh">방 경계 좌표와 스케치업 파일</h3>
  <div class="ex2 ev"><figure class="ex"><pre class="cd" tabindex="0">{esc(COORD)}</pre><figcaption>위 도면의 좌표 파일 앞부분입니다. 방마다 꼭짓점이 밀리미터로 적혀 있습니다. 범위 구독부터 드립니다.</figcaption></figure>
  {fig('skp', '아파트 110형 스케치업 입체 도면. 벽, 문, 창, 주방 가구와 욕실이 세워진 모습', '월곶3차풍림아이원 110형 스케치업 파일을 연 모습입니다. 「배치 시안」 등급입니다.')}</div>
  <h3 class="xh">외벽 물량과 낙찰 참고값</h3>
  <div class="ex2">{fig('site', SITE_ALT, SITE_CAP, 'wd')}
  <div>{range_bar()}{tb(['동', '층수', '둘레', '외벽 겉넓이'], [(d[0], d[1], f'{d[3]:.1f}m', f'{d[4]:,}㎡') for d in a['동'][:5]], '', (1, 2, 3))}<p class="qmn">겉넓이는 창과 발코니를 빼지 않은 값이며 칠하는 넓이가 아닙니다. <a href="data-works.html">공용부 공사 자료 보기</a></p></div></div>
  <h3 class="xh">단지 대장</h3>
  {xl_base()}
  <h3 class="xh">보고서</h3>
  <div class="ex2 ev">{EST_FIG()}{MTG_FIG()}</div>
</section>
<!--/REAL-->"""


def get_block():
    return f"""<!--GET-->
<section id="get">
  <h2>견본부터 파일까지 네 걸음입니다</h2>
  <p class="sub">외벽 도장 자료와 옥상·주차장 낙찰 목록은 {W.NOW}합니다. 다른 자료는 상품마다 적힌 영업일을 따르고, 연동창구는 {W.OPEN}합니다.</p>
  {get_file(xl_rooms())}
  <p class="qmn">상품별 날수는 <a href="data-price.html#state">가격표</a>에 있습니다.</p>
</section>
<!--/GET-->"""


# ── 공용부 공사 ──
def works():
    S = G['견본단지']; a, b = S[0], S[1]; pr = F['시세']; V = lambda k: [w1(v) for v in pr[k]]; sh = '■,■■■원'
    scope = lambda R: [(k, *(c(v.get(x, 0)) for x in ('제목에 다른 공종 안 보임', '여러 공사 묶음', '부분 공사', '공고 제목만으로는 범위를 가릴 수 없음')), c(sum(v.values()))) for k, v in R['범위'].items()]
    where = lambda R: ', '.join(f'{k} {R["시도"][k]:,}건' for k in P.REG[:3]); ym = lambda d: f'{d[:4]}년 {int(d[5:7])}월'
    lst = lambda R: tb(['공고일', '시·도', '단지', '공종', '범위', '낙찰 금액'], [(d, s, n, k, SC[x], m) for d, s, n, k, x, m in R['열줄']], 's lst', (5,))
    body = f'''
<section>
  <h1>같은 500세대인데 외벽은 {man(O5["낮은"])}㎡에서 {man(O5["높은"])}㎡까지 갈립니다</h1>
  <p class="ld">집지니는 수도권 {c(F["단지"])}단지의 동마다 둘레와 높이로 겉넓이를 계산하고, 그 단지의 지난 낙찰을 옆에 붙였습니다. 현장에 가기 전에 넓이와 낙찰가를 함께 보십니다.</p>
  {btn(("data.html#buy-works", "견본 3단지 받기"), ("#price", "값 보기"))}
  <h2 class="fh">450~550세대 단지의 외벽 겉넓이</h2>
  {hbars(O5["칸"], "단지")}
  {nt(f"세대수가 450~550인 {O5['단지']}단지를 겉넓이로 나눈 수입니다. 아래 10% 자리가 {c(O5['낮은'])}㎡, 가운데가 {c(O5['가운데'])}㎡, 위 10% 자리가 {c(O5['높은'])}㎡입니다. 겉넓이는 창과 발코니를 빼지 않은 값이며 칠하는 넓이가 아닙니다.")}
</section>
<section>
  <h2>세대수로 잡은 견적은 단지마다 어긋납니다</h2>
  <p class="tx">{b["시도"]}의 한 단지({b["세대"]})는 외벽이 약 {b["겉넓이_만"]}만㎡입니다. 세대수가 훨씬 적은 {a["시도"]}의 한 단지({a["세대"]})는 약 {a["겉넓이_만"]}만㎡로 더 넓습니다.</p>
  {tb(["견본 단지", "외벽 겉넓이", "세대당"], [(f'{s["시도"]}, {s["세대"]}<small>{s["준공"]} 준공</small>', f'약 {s["겉넓이_만"]}만㎡', f'약 {s["세대당_십"]}㎡') for s in S], "", (1, 2))}
  {nt("층수, 동 수, 한 층에 들어간 집 수가 다르기 때문입니다.")}
</section>
<section>
  <h2>동마다 이렇게 들어 있습니다</h2>
  <p class="tx">{a["시도"]}, {a["준공"]} 준공, {a["세대"]} 단지의 주거동입니다.</p>
  <div class="ex2 ev">{fig('site', SITE_ALT, SITE_CAP, 'wd')}
  {tb(["동", "층수", "높이", "둘레", "외벽 겉넓이", "옥상 자리"], [(d[0], d[1], f"{d[2]:.1f}m", f"{d[3]:.1f}m", f"{c(d[4])}㎡", f"{c(d[5])}㎡") for d in a["동"]] + [("합계", "", "", "", f"<b>{c(a['겉넓이'])}㎡</b>", f"<b>{c(a['옥상'])}㎡</b>")], "dong", (1, 2, 3, 4, 5))}</div>
  {btn(("data.html#buy-works", "견본 3단지 받기"))}
  {nt("서울, 경기, 인천 한 곳씩 동별 물량과 지난 낙찰을 요약한 문서입니다. 견본 제공 확인서를 받은 뒤 금액을 가리지 않고 드립니다.")}
</section>
<section>
  <h2>외벽 재도장 낙찰, 겉넓이 ㎡당 가운데 {w1(pr["외벽겉넓이㎡"][1])}</h2>
  <p class="tx">수도권 {pr["건"]}건입니다. 절반이 {c(pr["외벽겉넓이㎡"][0])}~{w1(pr["외벽겉넓이㎡"][2])} 사이에 있습니다.</p>
  {range_bar()}
  {tb(["나눈 기준", "아래 25%", "가운데", "위 25%"], [("겉넓이 1㎡당", *V("외벽겉넓이㎡")), ("1세대당", *V("세대")), ("연면적 1㎡당", *V("연면적㎡"))], "", (1, 2, 3))}
  <h3>지역, 준공 연대, 세대수로 나눈 칸</h3>
  {tb(["칸", "건수", "아래 25%", "가운데", "위 25%"], [(k, f"{n}건", sh, sh, sh) for _, k, n in F["가린칸"]], "msk", (1, 2, 3, 4))}
  {nt("제목에 외벽이나 외부가 있고 다른 공종이 보이지 않는 2024~2026년 낙찰만 셌습니다. 표본이 30건 아래인 칸은 값을 내지 않습니다.", LIMIT[1])}
</section>
<section id="list">
  <h2>외벽 낙찰 {c(L9["건"])}건을 한 건씩 봅니다</h2>
  <p class="tx">수도권 단지가 {ym(L9["처음"])}부터 {ym(L9["끝"])}까지 낸 공고입니다. {where(L9)}이며, 최신 10줄을 옮겼습니다.</p>
  {lst(L9)}
  {tb(["공종", "단독", "묶음", "부분", "가릴 수 없음", "합계"], scope(L9), "", (1, 2, 3, 4, 5))}
  {nt(f"「단독」은 제목에 다른 공종이 보이지 않는 건, 「묶음」은 여러 공사를 합친 건입니다. 위 참고값에는 단독 가운데 물량과 이어지는 {pr['건']}건만 썼습니다.")}
</section>
<section id="roof">
  <h2>옥상 방수와 지하주차장 낙찰 {c(RF["건"])}건</h2>
  <p class="tx">수도권 단지가 {ym(RF["처음"])}부터 {ym(RF["끝"])}까지 낸 공고입니다. {where(RF)}입니다. 비슷한 단지가 얼마에 맡겼는지 목록에서 바로 찾습니다.</p>
  {lst(RF)}
  {tb(["공종", "단독", "묶음", "부분", "합계"], [(r[0], r[1], r[2], r[3], r[5]) for r in scope(RF)], "", (1, 2, 3, 4))}
  {nt(W.ROOF)}
  {btn(("data.html#buy-roof", "옥상·주차장 견본 받기"))}
</section>
<section id="ev">
  <h2>승강기 한 대 교체, 낙찰 가운데 {c(EV["대당_만"])}만 원(표본 {EV["표본"]}건)</h2>
  <p class="tx">교체 시기가 온 단지와 유찰이 잦은 단지를 먼저 보십니다. 수도권 {c(EV["단지"])}단지의 승강기 대수와 준공 연도를 함께 담습니다.</p>
  {tb(["들어 있는 것", "수", "범위"], [("단지별 승강기 대수와 준공 연도", f"{c(EV['단지'])}단지", "수도권"), ("승강기 교체 공고", f"{c(EV['공고'])}건", "전국, 2024~2026년"), ("그 가운데 금액이 적힌 낙찰", f"{EV['낙찰']}건", "전국"), ("대당 낙찰 참고값", f"표본 {EV['표본']}건", "전국"), ("유찰이 잦은 단지", f"{EV['유찰단지']}곳", "전국"), ("교체 예측 명단 <small>덤</small>", f"{EV['예측']}곳", "수도권")], "", (1,))}
  <h3>유찰이 잦은 단지</h3>
  {tb(["지역", "단지", "유찰"], [(f"{s} {g}", n, f"{k}번") for s, g, n, k in EV["유찰줄"]], "", (2,))}
  {nt(W.EV.format(n=EV["표본"]) + " 대당 2,500만 원보다 낮거나 1억 6천만 원보다 높은 건은 대당 값 계산에서 뺐습니다.")}
  {btn(("data.html#buy-ev", "승강기 견본 요청"))}
</section>
<section id="bid">
  <h2>공용부 공사·용역 입찰 {c(BD["건"])}건, 낙찰 {BD["낙찰_조"]}조 원</h2>
  <p class="tx">전국 {c(BD["단지"])}단지가 {ym(BD["처음"])}부터 {ym(BD["끝"])}까지 낸 공사와 용역 공고입니다. 금액이 적힌 낙찰은 {c(BD["낙찰"])}건입니다.</p>
  {tb(["제목으로 나눈 종류", "공고", "낙찰", "낙찰 금액 합"], [(k, c(n), c(w), eok(s) + " 원") for k, n, w, s in BD["종류"]], "", (1, 2, 3))}
  {nt(f"응찰 대장은 공고 {c(BD['응찰공고'])}건, 업체 {c(BD['응찰업체'])}곳이며 공고 한 건에 평균 {BD['응찰줄'] / BD['응찰공고']:.1f}곳이 응찰했습니다. {W.BIDS}", "종류는 공고 제목의 낱말로 나눴습니다. 「승강기 공사·부품 교체」에는 부품만 바꾼 공사가 들어 있어 위의 교체 공고 수보다 많습니다.")}
  {btn(("data.html#buy-bid", "입찰 대장 견본 요청"))}
</section>
<section id="est">
  <h2>우리 단지 공사비 미리 계산</h2>
  <p class="tx">단지 이름을 주시면 동별 물량, 지난 낙찰, 비슷한 단지의 낙찰 참고값을 문서 한 부로 묶어 드립니다. 건물 도형이 있는 {c(F["단지"])}단지에서 됩니다.</p>
  {nt(f"단지 1곳 {won(P.EST_ONE / 10000)}, {W.days(3)}. {W.EST}")}
  {btn(("data.html#buy-est", "단지 이름으로 주문"), ("data-report.html", "보고서 보기"))}
</section>
<section id="price">
  <h2>공용부 공사 자료 값</h2>
  {price(["외벽", "옥상", "승강기"], [("공용부 입찰 대장", "표 파일. 달마다 갱신본", W.days(3), f"월 {w1(P.MONTH['입찰'])}<small>연간 선결제 {won(P.year(P.MONTH['입찰']))}</small>"), ("우리 단지 공사비 미리 계산", "문서 한 부", W.days(3), f"1곳 {won(P.EST_ONE / 10000)}")])}
  {nt(AREA_RULE + " " + W.PUB, f"외벽 도장 자료와 승강기 교체 자료는 시·군·구 한 곳분을 한 달 먼저 써 보실 수 있습니다. 연 값의 {P.TRY * 100:.0f}%, 최소 {won(P.TRY_MIN)}이며 {P.TRY_DAYS}일 안에 본계약하시면 전액을 뺍니다. " + PRICE_LINK)}
  {btn(("data.html#buy-try", "시범 신청"), ("data.html#buy-works", "구입 문의"))}
</section>
<section id="get">
  <h2>견본부터 파일까지 네 걸음입니다</h2>
  {get_file(xl_dong())}
  {nt(f"승강기 교체 자료는 {W.days(7)}, 공용부 입찰 대장과 공사비 미리 계산은 {W.days(3)}입니다.")}
</section>
<section id="limit">
  <h2>외벽 자료를 쓰시기 전에</h2>
  <ol class="lim">{"".join(f"<li>{x}</li>" for x in LIMIT)}</ol>
  <h3>준공 연대별로 물량표에 실린 단지</h3>
  {tb(["준공 연대", "", "실린 단지", "비율"], [(k, f'<i style="width:{r:.1f}%"></i>', c(h), f"{r}%") for k, t, h, r in F["연대"]], "hbar cv", (2, 3))}
  {nt("비율은 준공 연대마다 시설 자료가 있는 단지 가운데 물량표에 실린 몫입니다.")}
</section>'''
    body = re.sub(r'(?<=[\d만천])㎡', '\u2060㎡', body).replace('㎡당', '㎡\u2060당')     # 숫자와 ㎡ 사이에서 줄이 갈리지 않게
    desc = f'수도권 {c(F["단지"])}단지 {c(F["동"])}개 동의 외벽 겉넓이와 옥상 자리 넓이, 외벽 재도장 낙찰 참고값, 옥상 방수·지하주차장 낙찰 목록, 승강기 교체와 공용부 입찰 대장.'
    D.page('data-works.html', '아파트 외벽 도장 낙찰가·외벽 면적, 옥상 방수·승강기 교체 입찰 자료 | 집지니 데이터', desc + f' 연 {won(P.line(P.SMALL)[0])}부터.', body,
           [D.crumb(('공용부 공사 자료', 'data-works.html')), data_ld('data-works.html', '수도권 아파트 외벽 물량과 공용부 공사 낙찰 자료', desc + ' ' + LIMIT[0], ['외벽', '옥상', '승강기'], [('공용부 입찰 대장', P.MONTH['입찰'], '월'), ('우리 단지 공사비 미리 계산', P.EST_ONE, '단지 1곳')], ['아파트 외벽 도장 낙찰가', '아파트 외벽 면적', '옥상 방수 낙찰', '승강기 교체 입찰'])])


# ── 단지·건물 ──
def building():
    v = dict(CX['칸']); hdr = ['단지', '시·군·구', '준공', '세대', '승강기', '주차', '감시 카메라', '수전 용량', '관리 업체']
    body = f'''
<section>
  <h1>승강기 {c(v["승강기 대수"])}단지, 주차 {c(v["주차 대수"])}단지를 표 한 장에 맞춰 두었습니다</h1>
  <p class="ld">영업 갈 단지를 고르려면 단지 목록, 건축물대장, 시설 현황을 따로 찾아 맞춰야 합니다. 집지니는 수도권 {c(CX["기본"])}단지를 단지 번호로 묶어 한 줄에 놓았습니다.</p>
  {btn(("files/data-samples/03-complex-base-sample.csv", "견본 10줄 내려받기"), ("#price", "값 보기"))}
</section>
<section>
  <h2>칸마다 값이 있는 단지</h2>
  <h3>단지 기본자료 {c(CX["기본"])}단지</h3>
  {hbars(CX["기본칸"], "단지", CX["기본"])}
  <h3>시설 자료 {c(CX["시설"])}단지</h3>
  {hbars(CX["칸"], "단지", CX["기본"])}
  {nt(f"단지 이름, 시·도, 시·군·구, 읍·면·동은 모든 단지에 있습니다. 막대의 끝은 수도권 전체 단지입니다. 기본자료에 세대수가 없던 {c(CX['세대채움'])}단지는 시설 자료로 채워 드리며, 채우면 {c(CX['기본칸'][0][1] + CX['세대채움'])}단지입니다.", W.BASE)}
</section>
<section id="sample">
  <h2>견본 10줄</h2>
  {tb(hdr, [(r[0], r[1], r[2] + "년", f"{int(r[3]):,}", *(f"{int(x):,}{u}" if x else "" for x, u in zip(r[4:8], ("대", "대", "대", "킬로와트"))), r[8]) for r in CX["열줄"]], "s wide", (3, 4, 5, 6, 7))}
  {nt("관리 업체 칸은 가렸습니다. 내려받으시는 표에는 도로명 주소, 동수, 난방과 관리 방식, 구조, 최고 층수, 연면적이 함께 있습니다.")}
  {btn(("files/data-samples/03-complex-base-sample.csv", "견본 10줄 내려받기"))}
</section>
<section id="old">
  <h2>손볼 집이 몰린 시·군·구</h2>
  <p class="tx">단지 대장을 사시면 노후 단지 분포표를 덤으로 드립니다. 준공 연도가 확인된 {c(OLD["확인"])}단지를 시·군·구와 연식으로 나눈 표입니다.</p>
  {tb(["시·군·구", "15~25년 단지", "세대", "26~35년 단지", "세대"], [(r[0], c(r[1]), c(r[2]), c(r[3]), c(r[4])) for r in OLD["줄"]], "msk2", (1, 2, 3, 4))}
  {nt("2026년 기준이며 26~35년 단지가 많은 열 곳입니다. 세대수가 빈 단지는 세대 합에 들어 있지 않습니다.")}
</section>
<section id="price">
  <h2>단지 대장 값</h2>
  {price(["대장"])}
  {nt(ONCE_RULE, "승강기, 주차, 자재 업체의 영업 명단과 지역 배분에 쓰십니다. 지금 어느 업체가 관리하는지 확인하는 용도로는 맞지 않습니다. " + PRICE_LINK)}
  {btn(("data.html#buy-base", "단지 대장 구입 문의"))}
</section>
<section id="get">
  <h2>견본은 바로, 파일은 주문 뒤에 드립니다</h2>
  {get_file(xl_base(), f"단지 대장 {P.REG[-1]}분", P.line(P.SMALL)[-1] * 10000, LEDGER, 5, send="견본 10줄은 이 쪽에서 바로 내려받으실 수 있습니다.")}
</section>'''
    desc = f'수도권 아파트 {c(CX["기본"])}단지의 세대수, 준공, 난방, 건축물대장에 승강기, 주차, 감시 카메라, 수전 용량을 붙인 단지 대장. 견본 10줄을 바로 내려받으실 수 있습니다.'
    D.page('data-building.html', '아파트 단지 목록 자료 — 건축물대장·승강기·주차 한 표 | 집지니 데이터', desc + f' {won(P.line(P.SMALL)[0])}부터.', body,
           [D.crumb(('단지·건물 자료', 'data-building.html')), data_ld('data-building.html', '수도권 아파트 단지 대장', desc + ' ' + W.BASE, ['대장'], (), ['아파트 단지 목록 자료', '건축물대장 단지 자료'])])


# ── 관리비·운영 ──
def band(rows, top=40):
    """준공 뒤 몇 년째에 공사를 냈는지. 가운데 절반을 띠로, 가운데값을 눈금으로"""
    x = lambda v: f'{v / top * 100:.1f}%'
    return '<div class="rg">' + ''.join(f'<div><b>{k}</b><span class="ax"><i style="left:{x(a)};width:{x(z - a)}"></i><u style="left:{x(m)}"></u></span><span class="v"><b>{m}년</b> {a}~{z}년</span></div>' for k, _, a, m, z in rows) + '</div>'


def fee():
    s = FE['견본']; J9 = [({'수선유지': '수선유지비', '장충금': '장기수선충당금'}.get(k, k), v) for k, v in s['지수']]; mx = max(v for _, v in J9); top = max(J9, key=lambda r: r[1])
    body = f'''
<section>
  <h1>비슷한 단지 10곳과 항목 9가지를 견주면 어디서 더 나가는지 보입니다</h1>
  <p class="ld">비슷한 단지 10곳 안에서도 ㎡당 관리비는 가운데값으로 {FE["벌어짐"]}배 벌어집니다. 집지니는 {c(FE["단지"])}단지에 견줄 단지를 골라 항목별로 맞춰 놓았습니다.</p>
  {btn(("data.html#buy-mtg", "보고서 견본 요청"), ("#price", "값 보기"))}
  {nt(f"단지마다 비슷한 10곳의 가장 높은 값을 가장 낮은 값으로 나눈 뒤, {c(FE['벌어짐_단지'])}단지의 가운데값을 잡았습니다.")}
</section>
<section id="fee">
  <h2>비슷한 단지보다 {top[0]}가 높게 나온 견본</h2>
  <p class="tx">서울, {s["준공"]} 준공, {s["세대"]} 단지입니다. 비슷한 단지 10곳의 값을 100으로 놓았습니다.</p>
  {tb(["항목", "", "지수"], [(k, f'<i{"" if v > 100 else " class=q"} style="width:{v / mx * 100:.1f}%"></i>', v) for k, v in J9], "hbar", (2,))}
  {nt(W.FEE + " 지수가 높다고 관리가 잘못됐다는 뜻은 아닙니다. 공사를 한 해에는 수선유지비가 오릅니다.")}
  {btn(("data.html#buy-fee", "관리비 비교 견본 요청"), ("acb/", "직접 찾아보기"))}
</section>
<section id="report">
  <h2>입주자대표회의에 올릴 한 부</h2>
  <p class="tx">회의 자료를 만들려면 관리비 내역, 지난 공사, 다른 단지 낙찰가를 며칠씩 찾아야 합니다. 단지 이름을 주시면 {c(FE["보고서_단지"])}단지에서 한 부로 묶어 드립니다.</p>
  {tb(["차례", "들어가는 것"], [("1. 관리비 비교", "항목 9가지와 비슷한 단지 10곳의 지수"), ("2. 공용부 공사 이력", "지난 입찰과 낙찰 참고값"), ("3. 외벽과 옥상 물량", "건물 도형이 있는 단지만 동별로"), ("4. 방수·배관 점검", "공사 이력과 준공 연도로 본 순서"), ("5. 다음 공사 시기 어림", "비슷한 단지가 공사를 낸 해"), ("덤. 지원 사업 목록", "신청할 수 있는 사업을 한 쪽으로")])}
  {nt(f"단지 1곳 {won(P.MTG_ONE / 10000)}, {W.days(5)}. {W.MTG}")}
  {btn(("data.html#buy-mtg", "우리 단지로 주문"))}
  <div class="mt">{MTG_FIG()}</div>
</section>
<section id="check">
  <h2>옥상 {CK["종류"][0][3]}년, 외벽 {CK["종류"][1][3]}년, 배관 {CK["종류"][2][3]}년</h2>
  <p class="tx">수도권 단지가 준공 뒤 공사를 낸 해의 가운데값입니다. 방수·배관 점검 순서표는 이 시기와 공사 이력을 견줘 {c(CK["단지"])}단지를 줄 세웁니다.</p>
  {band(CK["종류"])}
  {nt("띠는 가운데 절반, 세로 눈금은 가운데값입니다. 2024년 1월부터 2026년 11월까지 나온 공고로 셌습니다.")}
  {tb(["공사", "이력이 있는 단지"], [(k, f"{c(n)}단지") for k, n, *_ in CK["종류"]], "", (1,))}
  {nt("한 단지에 공사가 여럿이면 각각 셌습니다. " + W.LEAK)}
  {btn(("data.html#buy-check", "점검 순서표 견본 요청"))}
</section>
<section id="price">
  <h2>관리비·운영 자료 값</h2>
  {price(["관리비", "점검"], [("입주자대표회의 보고서", "문서 한 부", W.days(5), f"1곳 {won(P.MTG_ONE / 10000)}<small>" + ", ".join(f"{a}곳 {won(v)}" for a, v in P.MTG_SET) + "</small>")])}
  {nt(f"관리비 비교표는 {W.FEE_NEW}입니다. {ONCE_RULE}", AREA_RULE.replace("「연」은", "점검 순서표는 연 이용이고") + " " + W.PUB + " " + PRICE_LINK)}
  {btn(("data.html#buy-fee", "구입 문의"))}
</section>
<section id="get">
  <h2>단지 이름부터 보고서까지 세 걸음입니다</h2>
  {get_doc(MTG_FIG(), 5, "입주자대표회의 보고서")}
  {nt(f"관리비 비교표와 점검 순서표는 주문서와 입금을 확인하고 {W.days(5)}에 표 파일로 드립니다.")}
</section>'''
    body = body.replace('이고 최소', '이고, 최소')
    desc = f'수도권 {c(FE["단지"])}단지의 관리비를 비슷한 단지 10곳과 항목 9가지로 견준 표, 입주자대표회의 보고서, 방수·배관 점검 순서표.'
    D.page('data-fee.html', '아파트 관리비 비교 자료·입주자대표회의 보고서·장기수선 공사비 | 집지니 데이터', desc + f' 보고서는 단지 1곳 {won(P.MTG_ONE / 10000)}, 관리비는 2026년 1~9월분입니다.', body,
           [D.crumb(('관리비·운영 자료', 'data-fee.html')), data_ld('data-fee.html', '수도권 아파트 관리비 비교 자료', desc + ' ' + W.FEE, ['관리비', '점검'], [('입주자대표회의 보고서', P.MTG_ONE, '단지 1곳')], ['아파트 관리비 비교', '입주자대표회의 보고서', '장기수선 공사비'])])


# ── 공사비·시방 ──
def cost():
    body = f'''
<section>
  <h1>{CO["공종"]}공종 {CO["항목"]}항목, 단가마다 근거를 붙였습니다</h1>
  <p class="ld">견적 단가표를 처음부터 만들면 항목을 빠뜨리고 단가의 출처가 남지 않습니다. 집지니는 실제로 낸 견적과 시중가에서 뽑은 단가에 산식과 표본 수를 함께 적었습니다.</p>
  {btn(("files/data-samples/04-cost-table-sample.xlsx", "견본 엑셀 받기"), ("#price", "값 보기"))}
</section>
<section>
  <h2>㎡당 15,100원이 나오는 까닭</h2>
  <p class="fx">철거공 0.05품 × 20만 원 + 잡부 0.03품 × 17만 원 = <b>15,100원</b></p>
  {nt("일반 철거 1㎡의 산식입니다. 품삯이나 품이 바뀌면 숫자만 고쳐 쓰십니다.")}
</section>
<section>
  <h2>공종별 항목 수</h2>
  {hbars(CO["공종별"], "항목")}
  {nt(f"물량 산식이 있는 항목은 {N['공종_산식']}개입니다. 여기에 사양 단가 283줄, 자재 단가 279줄, 노무 단가 29줄이 붙습니다.")}
</section>
<section id="sample">
  <h2>단가 견본</h2>
  {tb(["항목", "단위", "가운데값", "표본"], [(a, b, w1(v), f"{n}줄") for a, b, v, n in CO["단가견본"]], "", (2, 3))}
  {nt("" + W.COST)}
  {btn(("files/data-samples/04-cost-table-sample.xlsx", "견본 엑셀 받기"))}
</section>
<section id="spec">
  <h2>시방 규칙 {CO["규칙"]}개로 빠뜨린 일을 걸러 냅니다</h2>
  <p class="tx">{CO["규칙공종"]}공종의 순서, 수치, 금지 사항을 한 줄씩 규칙으로 적었습니다. 국가 표준시방서와 하자 판정 기준 등 근거 문서 {CO["근거문서"]}건을 목록으로 붙입니다.</p>
  {tb(["공종", "규칙", "근거"], [(a, esc(b), esc(d)) for a, b, d in CO["규칙견본"]], "s")}
  {btn(("data.html#buy-spec", "시방 규칙 견본 요청"))}
</section>
<section id="price">
  <h2>공사비·시방 자료 값</h2>
  {price([], [("공정별 공사비 기준표", "엑셀. 반기마다 갱신", W.days(5), f"월 {w1(P.MONTH['공사비'])}<small>연간 선결제 {won(P.year(P.MONTH['공사비']))}</small>"), ("시방 규칙 묶음", "엑셀. 반기마다 갱신", W.days(5), f"월 {w1(P.MONTH['시방'])}<small>연간 선결제 {won(P.year(P.MONTH['시방']))}</small>")])}
  {nt(f"부가세 별도이며 월 결제의 최소 이용 기간은 {P.MONTH_MIN}개월입니다. 분쟁의 손해액을 정하는 근거로는 쓰지 마십시오. " + PRICE_LINK)}
  {btn(("data.html#buy-cost", "구입 문의"))}
</section>
<section id="get">
  <h2>견본은 바로, 파일은 주문 뒤에 만들어 드립니다</h2>
  {get_file(xl_cost(), "공정별 공사비 기준표 첫 달분", P.MONTH["공사비"], [], 5, "견본 엑셀은 이 쪽에서 바로 내려받으실 수 있습니다.")}
</section>'''
    desc = f'인테리어 {CO["공종"]}공종 {CO["항목"]}항목의 물량 산식과 자재·노무 단가, 근거와 표본 수를 담은 공사비 기준표. 시방 규칙 {CO["규칙"]}개 묶음도 있습니다.'
    D.page('data-cost.html', '인테리어 공사비 기준표 — 공정별 단가표와 시방 규칙 | 집지니 데이터', desc + f' 각 월 {w1(P.MONTH["공사비"])}.', body,
           [D.crumb(('공사비·시방 자료', 'data-cost.html')), data_ld('data-cost.html', '인테리어 공정별 공사비 기준표', desc + ' ' + W.COST, [], [('공정별 공사비 기준표', P.MONTH['공사비'], '월'), ('시방 규칙 묶음', P.MONTH['시방'], '월')], ['인테리어 공사비 기준표', '공정별 단가표', '시방 규칙'])])


# ── 보고서·대행 ──
def report():
    a = G['견본단지'][0]
    body = f'''
<section>
  <h1>단지 이름만 주시면 영업일 3일 뒤 한 부가 갑니다</h1>
  <p class="ld">공사를 앞두고 대략 얼마인지 궁금할 때, 견적을 부르기 전에 받아 보는 문서입니다. 단지 1곳 {won(P.EST_ONE / 10000)}입니다.</p>
  {btn(("data.html#buy-est", "단지 이름으로 주문"))}
</section>
<section id="est">
  <h2>우리 단지 공사비 미리 계산</h2>
  <div class="mt">{EST_FIG()}</div>
  {nt(f"건물 도형이 있는 {c(F['단지'])}단지에서 됩니다. {W.EST}")}
</section>
<section id="mtg">
  <h2>입주자대표회의 보고서</h2>
  <p class="tx">관리비 비교, 공용부 공사 이력, 외벽과 옥상 물량, 방수·배관 점검, 다음 공사 시기 어림을 한 부로 묶습니다. {c(FE["보고서_단지"])}단지에서 되고 {W.days(5)}에 드립니다.</p>
  {tb(["단지 수", "값"], [("1곳", won(P.MTG_ONE / 10000))] + [(f"{n}곳", won(v)) for n, v in P.MTG_SET], "", (1,))}
  {nt(W.MTG + " " + W.PUB)}
  {btn(("data.html#buy-mtg", "우리 단지로 주문"), ("data-fee.html#report", "들어가는 것 보기"))}
  <div class="mt">{MTG_FIG()}</div>
</section>
<section id="svc">
  <h2>도면과 견적을 대신 만들어 드립니다</h2>
  {tb(["일", "드리는 것", "값"], [("사진 도면을 캐드로", "사진, 스캔본, 종이 도면을 다시 그린 캐드 도면과 방별 물량표", "장당 정액, 여러 장은 묶음 견적"), ("맞춤 산정·도면화", "복구 범위의 공정별 물량 근거, 장기수선 물량 정리, 대량 도면 캐드화", "범위 확인 뒤 견적"),
     ("누수·하자 복구비 산정 근거", "그 평형 도면에서 잡은 피해 면적과 공정별 물량, 단가 근거", "건당 3만 원"), ("인테리어 업체 전용 대행", "견적서, 물량표, 작업지시서. 수정 3회 포함", "각 10만 원")], "s")}
  {nt('자세한 내용과 맛보기는 <a href="data.html#list">자료 목록</a> 05, 06, 09, 13번에 있습니다. 부가세 별도입니다.')}
</section>
<section id="how">
  <h2>받는 순서</h2>
  {get_doc(EST_FIG(), 3, "우리 단지 공사비 미리 계산")}
  {nt(f"입주자대표회의 보고서는 {W.days(5)}입니다.")}
  {btn(("data.html#buy-est", "단지 이름으로 주문"))}
</section>'''
    D.page('data-report.html', '아파트 공사비 미리 계산·입주자대표회의 보고서·누수 복구비 근거 | 집지니 데이터',
           f'단지 이름을 주시면 외벽과 옥상 물량, 지난 낙찰, 비슷한 단지 참고값을 한 부로 드립니다. 공사비 미리 계산 {won(P.EST_ONE / 10000)}, 입주자대표회의 보고서 {won(P.MTG_ONE / 10000)}.', body,
           [D.crumb(('보고서와 대행', 'data-report.html')), {'@type': 'Service', '@id': D.SITE + 'data-report.html#service', 'name': '우리 단지 공사비 미리 계산', 'serviceType': '아파트 공용부 공사비 참고 보고서', 'provider': D.BY, 'areaServed': ['서울특별시', '경기도', '인천광역시'], 'description': W.EST,
             'offers': [D.offer('우리 단지 공사비 미리 계산', P.EST_ONE, '단지 1곳', 'data-report.html'), D.offer('입주자대표회의 보고서', P.MTG_ONE, '단지 1곳', 'data-report.html')]}])


# ── 가격표 ──
def prices():
    T, R, S, A, SK, X = P.blocks(tb, 'h2'); g = P.goods_blocks(tb, 'h2'); lo, hi = P.line(P.SMALL), P.line(P.BIG)
    sec = lambda *B, i='': ''.join(f'\n<section{f" id={i}" if i and not n else ""}>\n  {b}\n</section>' for n, b in enumerate(B))
    body = f'''
<section>
  <h1>단지·공사 자료는 연 {lo[0]}만 원부터입니다</h1>
  <p class="ld">인천, 서울, 경기, 수도권 가운데 범위를 고르시면 값이 정해집니다. 인천은 {lo[0]}만 원이나 {hi[0]}만 원, 수도권은 {lo[-1]}만 원이나 {hi[-1]}만 원입니다. 평면 자료는 건당 이용이 월 {w1(P.BASE)}부터입니다. 부가세 별도입니다.</p>
  {btn(("data.html#buy", "주문서 받기"), ("data-price-print.html", "가격표 인쇄본"))}
</section>
<section id="state">
  <h2>단지·공사 자료의 상태</h2>
  {P.goods_state(tb)}
  {nt("공용부 공사와 관리비·운영 자료는 " + W.PUB)}
</section>
<section id="plan">
  <h2>평면 자료의 상태</h2>
  {T}{D.local_nt("평면 자료의 요금은 수도권 자료의 값입니다. 지방 자료는 문의해 주십시오.")}
</section>''' + sec(A, S, SK) + sec(g[0], i='area') + sec(g[1], g[2]) + sec(g[3], i='pack') + sec(g[4], i='try') + sec(R, X) + f'''
<section>
  <h2>주문에서 받기까지</h2>
  {get_file(xl_rooms())}
  {nt("보고서는 단지 이름 적기, 입금, 받기 세 걸음입니다. " + '<a href="data-report.html#how">보고서 받는 순서</a>')}
  {btn(("data.html#buy", "주문서 받기"), ("data-price-print.html", "가격표 인쇄본"))}
</section>'''
    body = body.replace('「단지·공사 자료」 표에 따로 적었습니다', '위 표에 따로 적었습니다')
    of = [D.offer(f'{K[k][0]} {a}', v * 10000, K[k][2], 'data-price.html') for k in K for a, v in zip(P.REG, P.line(K[k][1]))]
    D.page('data-price.html', '아파트 자료 가격표 — 평면·단지·외벽·낙찰·관리비 자료 이용료 | 집지니 데이터',
           f'평면 자료는 건당 이용 월 {w1(P.BASE)}부터, 단지와 공사 자료는 인천 {lo[0]}만 원부터 수도권 {hi[-1]}만 원까지. 묶음 {P.PACK_OFF * 100:.0f}% 할인과 한 달 시범, 상품별 상태를 한 쪽에 모았습니다.', body,
           [D.crumb(('가격표', 'data-price.html')), {'@type': 'OfferCatalog', '@id': D.SITE + 'data-price.html#catalog', 'name': '집지니 데이터 가격표', 'url': D.SITE + 'data-price.html', 'itemListElement': D.USE_OFFERS + of}])
    h = P.sheet(public=True).replace('<meta name="author"', '<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><meta name="author"', 1).replace('</style>', '@media screen{body{background:#EEF0EC}.pg{background:#fff;margin:24px auto;zoom:var(--z,1)}.bar{padding:16px 24px;font-size:15px;background:#fff;border-bottom:1px solid #DCDFD8;display:flex;gap:24px}.bar a,.bar button{font:inherit;color:#1C1F1B;background:none;border:0;cursor:pointer;text-decoration:underline;text-underline-offset:3px}}@media screen and (max-width:820px){:root{--z:.46}}@media print{.bar{display:none}}</style>', 1).replace('<body>', '<body><div class="bar"><button type="button" onclick="print()">인쇄하기</button><a href="data-price.html">가격표로 돌아가기</a></div>', 1)
    fp = os.path.join(D.ROOT, 'data-price-print.html'); old = open(fp, encoding='utf-8').read() if os.path.exists(fp) else ''
    if h != old: open(fp, 'w', encoding='utf-8').write(h); print('만듦 data-price-print.html')


# ── 견본 모음 ──
def gallery():
    L = [('plan', '주택형 도면', 'data.html#real'), ('rooms', '방별 면적표', 'data.html#real'), ('skp', '스케치업 파일', 'sketchup.html'), ('base', '단지 대장', 'data-building.html#sample'), ('site', '외벽 물량', 'data-works.html'), ('dong', '동별 물량표', 'data-works.html'), ('est', '공사비 미리 계산', 'data-report.html'), ('mtg', '입주자대표회의 보고서', 'data-report.html#mtg')]
    return ''.join(f'<figure><a href="{h}"><img src="assets/data/{IMG[k][0]}.webp" width="{IMG[k][1]}" height="{IMG[k][2]}" alt="{t} 견본" loading="lazy"></a><figcaption>{t}</figcaption></figure>' for k, t, h in L)


def samples():
    f = lambda n: f'<a href="files/data-samples/{n}" download>바로 받기</a>'; ask = lambda k, t='견본 받기': f'<a href="data.html#buy-{k}">{t}</a>'; see = lambda h: f'<a href="{h}">화면에서 보기</a>'; rq = '견본 요청'
    U = D.SAMPLES[0]; GR = [
        ('세대 안 자료', [('주택형 1개 물량표와 도면', '방별 면적표, 도면 그림', ask('plan')), (f'주택형 면적표 {len(D.SAMPLES)}쪽', '방별 넓이, 둘레, 걸레받이', see(f'plan/{D.slug(*U)}.html')), ('캐드 도면 1장', '집지니가 다시 그린 도면', ask('cad')), ('스케치업 입체 파일 그림', '「배치 시안」 등급', see('sketchup.html')), ('조명 배치 계산', '주택형 1개', f('12-lighting-sample.xlsx'))]),
        ('단지·건물', [('단지 대장 10줄', '기본자료와 시설 칸', f('03-complex-base-sample.csv')), ('노후 단지 분포표', '시·군·구 연식 표', f('10-remodel-demand-sample.xlsx'))]),
        ('공용부 공사', [('외벽 요약 3단지', '서울, 경기, 인천 한 곳씩 동별 물량과 지난 낙찰', ask('works')), ('외벽 건별 낙찰 10줄', '금액과 이름 일부 가림', see('data-works.html#list')), ('옥상·주차장 낙찰 10줄', '금액과 이름 일부 가림', see('data-works.html#roof')), ('승강기 교체 자료', '유찰이 잦은 단지 일부', ask('ev', rq)), ('공용부 입찰 대장', '종류별 건수와 금액 합', see('data-works.html#bid'))]),
        ('관리비·운영', [('관리비 비교', '한 단지, 항목 9가지', ask('fee', rq)), ('입주자대표회의 보고서', '한 부', ask('mtg', rq)), ('방수·배관 점검 순서표', '시·군·구 한 곳', ask('check', rq))]),
        ('공사비·시방', [('공정별 공사비 기준표', '산식 첫 줄 공개', f('04-cost-table-sample.xlsx')), ('실견적 단가', '항목별 가운데값과 표본 수', f('08-unit-price-sample.xlsx')), ('시방 규칙', '공종마다 1개', ask('spec', rq)), ('누수 복구비 산정 근거', '천장 6㎡ 예시', f('09-leak-estimate-sample.xlsx'))])]
    n = sum(len(x) for _, x in GR); now = sum('바로 받기' in r[2] for _, x in GR for r in x)
    body = f'''
<section>
  <h1>견본 {n}가지를 확인서 한 장으로 받습니다</h1>
  <p class="ld">{now}가지는 지금 바로 내려받으실 수 있습니다. 나머지는 문의 양식을 보내 주시면 견본 제공 확인서 한 장을 받은 뒤 드립니다.</p>
  <div class="gal">{gallery()}</div>
</section>
''' + '\n'.join(f'<section>\n  <h2>{g}</h2>\n  {tb(["견본", "들어 있는 것", "받는 법"], x, "smp")}\n</section>' for g, x in GR) + f'''
<section>
  <h2>가린 칸에 대하여</h2>
  <p class="tx">화면에 보이는 낙찰 금액은 앞 한 자리와 자릿수만, 단지 이름은 앞 두 글자만 남겼습니다. 확인서를 받은 뒤 보내 드리는 견본 파일은 가리지 않습니다.</p>
  {nt("「견본 요청」은 아직 견본 파일을 만드는 중인 자료입니다. 요청하시면 만들어지는 대로 보내 드립니다.")}
  {btn(("data.html#buy", "견본 문의"), ("data-price.html", "가격표 보기"))}
</section>'''
    D.page('data-sample.html', f'아파트 자료 견본 {n}가지 — 물량표·단지 대장·낙찰 목록 | 집지니 데이터', f'아파트 평면 물량표, 단지 대장, 외벽 물량과 낙찰, 관리비 비교, 공사비 기준표 견본 {n}가지. {now}가지는 확인서 없이 바로 내려받으실 수 있습니다.', body, [D.crumb(('견본 모음', 'data-sample.html'))])


# ── 다른 쪽에 넣는 토막 ──
def who_block():
    """data.html 「누가 쓰십니까」 여섯 칸"""
    L = [('인테리어 업체, 견적 프로그램', c(N['열린_평형']), '주택형', '실측 전에 방 넓이로 첫 견적을 냅니다', '#price', '#buy-plan'), ('도장·방수 업체', c(F['단지']), '단지', '외벽 겉넓이와 지난 낙찰가로 들어갈 단지를 고릅니다', 'data-works.html', '#buy-works'),
         ('승강기 업체', c(EV['단지']), '단지', '승강기 대수와 준공 연도로 교체 시기를 봅니다', 'data-works.html#ev', '#buy-ev'), ('위탁관리 회사, 입주자대표회의', c(FE['단지']), '단지', '비슷한 단지 10곳과 관리비를 견줍니다', 'data-fee.html', '#buy-mtg'),
         ('자재 유통, 시설 업체', c(CX['기본']), '단지', '세대수, 준공, 주차, 난방으로 영업할 단지를 추립니다', 'data-building.html', '#buy-base'), ('견적 단가표가 필요한 업체', str(CO['항목']), '항목', '산식과 근거가 붙은 단가표로 시작합니다', 'data-cost.html', '#buy-cost')]
    return f'''<!--WHO-->
<section id="who">
  <h2>누가 쓰십니까</h2>
  <p class="sub">수도권 아파트 {c(CX["기본"])}단지. 세대 안 넓이부터 외벽 겉넓이, 낙찰가까지 숫자로 드립니다.</p>
  <div class="six">{"".join(f'<div><h3>{a}</h3><p class="n"><b>{n}</b>{u}</p><p>{t}</p><p class="go"><a href="{h}">자료 보기</a><a href="{b}">견본 받기</a></p></div>' for a, n, u, t, h, b in L)}</div>
  <p class="qmn">상품별 상태와 값은 <a href="data-price.html">가격표</a>에, 견본은 <a href="data-sample.html">견본 모음</a>에 있습니다.</p>
</section>
<!--/WHO-->'''


def home_rows():
    r = lambda no, h, t, s, w, b, x: f'''
    <div class="row"><span class="no">{no}</span><h3><a href="{h}">{t}</a><small>{s}</small></h3>
      <p class="what">{w}</p>
      <p class="spec"><b>{b}</b><span>{x}</span></p></div>'''
    return (r('04', 'data-works.html', '외벽 물량과 공용부 낙찰', '도장 · 방수 · 승강기 업체', f'수도권 {c(F["단지"])}단지의 동별 외벽 겉넓이와 지난 낙찰을 한 표에 붙였습니다.', f'연 {won(P.line(P.SMALL)[0])}부터', '외벽 도장 자료는 연 ' + won(P.line(P.BIG)[0]) + '부터')
            + r('05', 'data-building.html', '단지 대장', '자재 · 시설 업체', f'{c(CX["기본"])}단지의 세대수, 준공, 난방에 승강기와 주차 대수를 붙였습니다.', f'{won(P.line(P.SMALL)[0])}부터', '노후 단지 분포표는 덤')
            + r('06', 'data-report.html', '공사비 미리 계산, 입주자대표회의 보고서', '관리사무소 · 위탁관리 회사', '단지 이름을 주시면 물량, 지난 낙찰, 관리비 비교를 한 부로 묶어 드립니다.', f'1곳 {won(P.EST_ONE / 10000)}부터', f'입주자대표회의 보고서는 {won(P.MTG_ONE / 10000)}'))


def facts():
    s = lambda k: f'{K[k][0]}({K[k][2]}): ' + ', '.join(f'{a} {v}만 원' for a, v in zip(P.REG, P.line(K[k][1]))) + f'. {K[k][3]}.'
    return [f'외벽 도장 자료: 수도권 {c(F["단지"])}단지 {c(F["동"])}개 동의 외벽 겉넓이와 외벽 재도장 낙찰 {c(L9["건"])}건. {LIMIT[0]} {LIMIT[1]}', s('외벽'), s('옥상') + f' 수도권 {c(RF["건"])}건. {W.ROOF}', s('승강기') + ' ' + W.EV.format(n=EV['표본']), s('대장') + f' {c(CX["기본"])}단지. {W.BASE}', s('관리비') + ' ' + W.FEE, s('점검') + ' ' + W.LEAK,
            f'공용부 입찰 대장: 전국 {c(BD["건"])}건, 월 {w1(P.MONTH["입찰"])}. {W.days(3)}. {W.BIDS}', f'공정별 공사비 기준표와 시방 규칙 묶음: 각 월 {w1(P.MONTH["공사비"])}. {W.days(5)}. {W.COST}', f'우리 단지 공사비 미리 계산 1곳 {won(P.EST_ONE / 10000)}({W.days(3)}), 입주자대표회의 보고서 1곳 {won(P.MTG_ONE / 10000)}({W.days(5)}). {W.EST}']


FAQ = ('단지·공사 자료', [
    ('외벽 겉넓이가 칠하는 넓이인가요?', '아닙니다. ' + LIMIT[0].replace('외벽 겉넓이는 ', '') + ' 발주 물량은 현장에서 따로 재셔야 합니다.'),
    ('낙찰 참고값을 견적에 그대로 써도 되나요?', LIMIT[1] + ' 우리 견적이 어느 자리에 있는지 견줘 보는 데 쓰십시오.'),
    ('옥상과 지하주차장은 왜 ㎡당 값이 없나요?', '공고 제목과 금액만으로는 몇 ㎡를 공사했는지 알 수 없습니다. ' + W.ROOF.split('. ')[1] + '. 그래서 건별 목록만 드립니다.'),
    ('자료는 얼마나 자주 갱신하나요?', f'공용부 입찰 대장은 달마다, 공사비 기준표와 시방 규칙은 반기마다 갱신합니다. 연 이용 자료는 이용하시는 동안 나온 갱신본을 드립니다. 단지 대장과 관리비 비교표는 기준일 판이며, {P.MIN_MONTHS}개월 안에 갱신본이 나오면 1회 무상입니다.'),
    ('시범 값은 본계약에서 빼 주나요?', f'네. 시범을 시작하고 {P.TRY_DAYS}일 안에 본계약하시면 전액을 뺍니다. 시범은 시·군·구 한 곳분을 한 달 쓰시는 것이고, 값은 연 값의 {P.TRY * 100:.0f}%, 최소 {won(P.TRY_MIN)}입니다.'),
    ('연 이용이 끝나면 받은 파일은 어떻게 하나요?', '단지·공사 자료의 연 이용분은 평면 자료 구독과 같이 지우셔야 합니다. 구입형으로 사신 파일과 한 번 값으로 사신 파일은 기한 없이 쓰십니다. 보고서도 그대로 두고 쓰십니다.')])


def main():
    works(); building(); fee(); cost(); report(); prices(); samples()


PAGES = ('data-works.html', 'data-building.html', 'data-fee.html', 'data-cost.html', 'data-report.html', 'data-price.html', 'data-price-print.html', 'data-sample.html')


def check():
    """새 쪽에 쓰지 않기로 한 말과 가리지 않은 낙찰 금액이 있는지 본다. 원 금액과 하나씩 맞춰 보는 검사는 goods_mask.py"""
    ok = {w1(v) for v in [P.BASE, P.SKP_ONE, round(P.BASE * 12 * (1 - P.YEAR_OFF)), *P.MONTH.values(), *(v for _, v in P.SKP), *(P.per_use(n) for n in (200, 500, 1000, 2000, 6000)), *(v for L in list(F['시세'].values())[1:] for v in L), *(r[2] for r in CO['단가견본'])]} | {'15,100원'} | {w1(x) for v in (P.line(P.BIG)[0] * 10000, P.line(P.SMALL)[-1] * 10000, P.MONTH['공사비']) for x in (v, v // 10, v + v // 10)}; bad = []
    for p in PAGES:
        s = open(os.path.join(D.ROOT, p), encoding='utf-8').read(); m = s.split('<!--SITENAV-->')[0]; t = re.sub(r'<style.*?</style>|<[^>]+>', ' ', m, flags=re.S)
        bad += [f'{p}: 「{w}」' for w in ('반값', '상주', '시공 상담 연결', '누수 위험', '500개까지', '24시간까지', '2,000개', '벽 넓이는', '이용 가능하며 5%', '5% 안') if w in t]
        bad += [f'{p}: 채우지 않은 자리 {x}' for x in re.findall(r'\{[A-Za-z][^{}<>\n]{0,40}\}', re.sub(r'<script.*?</script>', ' ', t if '<script' not in m else re.sub(r'<style.*?</style>|<script.*?</script>|<[^>]+>', ' ', m, flags=re.S), flags=re.S))]
        bad += [f'{p}: 가리지 않은 금액 {x}' for x in re.findall(r'\d{1,3}(?:,\d{3})+원', m) if x not in ok]
    if bad: sys.exit('새 자료 쪽에 고칠 말이 있음\n' + '\n'.join(bad))
