# -*- coding: utf-8 -*-
"""「집지니 데이터」 쪽 만들기 (2026-12-27 대표 「정해진 것 홈페이지에 통일해 반영 · 네이버와 구글에 검색 잘 되도록」)
   만드는 쪽   sketchup.html(스케치업 입체 파일) · data-api.html(연동창구) · data-faq.html(자주 묻는 질문) · plan/ 아래 면적표 견본 다섯 쪽
   채우는 토막 data.html <!--PRICE--> <!--WHY--> <!--LD--> · index.html <!--DATAHOME-->
   문구는 data_words.py, 값은 price_table.py, 숫자는 data/catalog/numbers.json 에서만 온다. 이 파일에 요금·보유 수를 손으로 적지 않는다.
   맡긴 검색어
     data.html       아파트 평면도 자료 · 방별 면적 · 평형별 면적표
     sketchup.html   아파트 평면도 스케치업 · 아파트 스케치업 파일 · 스케치업 입체 도면
     data-api.html   인테리어 견적 프로그램 도면 연동 · 아파트 방별 면적 자동 입력
     data/catalog/   아파트 평면 자료 항목 · 가격표 · 아파트 도면 캐드 파일
     data-faq.html   아파트 평면도 자료 가격 · 정확도 · 스케치업 파일 치수
     plan/           단지 이름 + 주택형 + 평면도 · 면적표
   주택형 쪽(plan/)은 견본 다섯 개까지만 만든다. 글이 닮은 쪽을 한꺼번에 올리면 검색에서 손해를 본다(11월에 단지별 누수·경매 쪽 1,353개가 색인을 거절당했다).
   늘릴 때는 스케치업 제공 목록이 나온 뒤, 정식 등급이고 도면 치수로 크기를 잡은 주택형부터 한 주에 50쪽씩 늘리며 색인 비율을 본다.
   구글과 네이버는 2026년에 질문·답 펼침 표시를 끝냈다. 질문 구조화 자료는 인공지능 검색이 읽으라고 남겨 둔다.
   평면 말고 다른 자료의 쪽(공용부 공사, 단지·건물, 관리비, 공사비, 보고서, 가격표, 견본)은 data_goods.py 가 만들고 여기서 함께 부른다.
   쓰는 법: python3 tools/catalog_data.py && python3 tools/data_pages.py"""
import glob, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data_words as W, price_table as P, unit_name as U
from html import escape as esc
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); SITE = 'https://jipjini.com/'
SAMPLES = [('A13824006', '108A'), ('A41144003', '83'), ('A42370301', '110B'), ('A14272308', '110A'), ('A40523202', '111B')]
GA = ("<script async src=\"https://www.googletagmanager.com/gtag/js?id=G-35EM7T3M9W\"></script>\n<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag('js',new Date());"
      "(function(){try{if(/[?&]jj_staff=1/.test(location.search))localStorage.setItem('jj_staff','1');if(/[?&]jj_staff=0/.test(location.search))localStorage.removeItem('jj_staff');if(localStorage.getItem('jj_staff'))window['ga-disable-G-35EM7T3M9W']=true}catch(e){}})();gtag('config','G-35EM7T3M9W');</script>")
LINKS = [('data.html', '자료 소개'), ('data-works.html', '공용부 공사'), ('data-building.html', '단지·건물'), ('data-fee.html', '관리비·운영'), ('data-cost.html', '공사비·시방'), ('data-report.html', '보고서'),
         ('sketchup.html', '스케치업 파일'), ('data-api.html', '연동창구'), ('data-price.html', '가격표'), ('data-sample.html', '견본'), ('data/catalog/', '카탈로그'), ('data-faq.html', '자주 묻는 질문'), ('data.html#buy', '구입 문의')]
J = lambda *p: json.load(open(os.path.join(ROOT, 'data', *p), encoding='utf-8'))
w1, won = P.w1, P.won
N = J('catalog', 'numbers.json')
AREA = dict(P.WHOLE)
_sp = {}


def GD():
    import data_goods; return data_goods     # 서로 부르므로 쓸 때 연다


def spread():
    if not _sp: _sp.update(json.loads(subprocess.run(['node', os.path.join(ROOT, 'tools', 'wall_spread.js')], capture_output=True, text=True, check=True).stdout))
    return _sp


# ── 구조화 자료 ──
def ld_tag(*items):
    return '<script type="application/ld+json">' + json.dumps({'@context': 'https://schema.org', '@graph': list(items)}, ensure_ascii=False).replace('</', '<\\/') + '</script>'


def crumb(*more):
    L = [('집지니', ''), ('집지니 데이터', 'data.html'), *more]
    return {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + u} for i, (n, u) in enumerate(L)]}


ORG = {'@type': 'Organization', '@id': SITE + '#data', 'name': '집지니', 'url': SITE, 'logo': SITE + 'og-cover.png', 'email': 'thecloudstay@gmail.com', 'founder': {'@type': 'Person', 'name': '박찬영'}, 'sameAs': ['https://blog.naver.com/cloudstay_']}
BY = {'@id': SITE + '#data'}


def offer(name, price, unit, url, desc='', soon=False):
    o = {'@type': 'Offer', 'name': name, 'price': price, 'priceCurrency': 'KRW', 'url': SITE + url, 'seller': BY,
         'priceSpecification': {'@type': 'UnitPriceSpecification', 'price': price, 'priceCurrency': 'KRW', 'unitText': unit, 'valueAddedTaxIncluded': False}}
    if desc: o['description'] = desc
    if soon: o['availability'] = 'https://schema.org/OutOfStock'
    return o


SKP_OFFERS = [offer('스케치업 입체 파일 낱개', P.SKP_ONE, '1개', 'sketchup.html#price', W.SKP_STATE, W.SKP_STATE != W.ON)] + [offer(f'스케치업 정액 월 {n}개까지', v, '월', 'sketchup.html#price', W.SKP_STATE, W.SKP_STATE != W.ON) for n, v in P.SKP]
USE_OFFERS = [offer('건당 이용 월 기본료', P.BASE, '월', 'data.html#price', f'{P.FREE}건 포함, 매월 선불')] + [offer(f'범위 구독 {a}', v * 10000, '연', 'data.html#price', W.GET_SUB) for a, v in P.WHOLE]


# ── 틀 ──
def page(path, title, desc, body, ld, og='og-data.png', ogt=None):
    up = '../' * path.count('/'); cur = path
    nav = ''.join(f'<a href="{up}{h}"{" aria-current=page" if h == cur else ""}>{t}</a>' for h, t in LINKS)
    old = open(os.path.join(ROOT, path), encoding='utf-8').read() if os.path.exists(os.path.join(ROOT, path)) else ''
    import seo_hygiene as H     # 맨 아래 사이트 지도 띠는 사이트 공통 것 그대로
    foot = H.nav_block(path.count('/')) + f'\n<script src="{up}assets/chatbot.js" defer></script>'
    h = f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:type" content="website"><meta property="og:site_name" content="집지니"><meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(ogt or title.split(" | ")[0])}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{SITE}assets/data/{og}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}assets/home/home.css?v=20261122d">
<link rel="stylesheet" href="{up}assets/home/dpage.css?v=20261227d">
{GA}
{ld_tag(ORG, *ld)}
</head>
<body class="dp">
<header class="top">
  <a href="{up or "./"}" class="brand"><span class="mark">집</span>집지니<small class="btag">집에서 나가는 돈을 줄입니다</small></a>
  <nav class="links"><a href="{up}data.html">집지니 데이터</a><a href="{up}data.html#buy" class="go">구입 문의</a></nav>
</header>
<nav class="dl" aria-label="집지니 데이터">{nav}</nav>
<main>
{body.strip()}
</main>
<footer class="foot" style="margin-top:96px">
  <p class="fid"><b>집지니 데이터</b> · 수도권 아파트 평면을 방별 숫자와 입체 파일로 공급합니다.</p>
  <p>© 2026 집지니. 대표 박찬영, 사업자등록번호 874-10-00088, thecloudstay@gmail.com</p>
</footer>
{foot}
</body>
</html>
'''
    if h != old: os.makedirs(os.path.dirname(os.path.join(ROOT, path)) or ROOT, exist_ok=True); open(os.path.join(ROOT, path), 'w', encoding='utf-8').write(h); print('만듦', path)


def tb(head, rows, cls='s', right=()):
    c = lambda i: ' class="r"' if i in right else ''
    return (f'<table class="pt {cls}"><thead><tr>' + ''.join(f'<th{c(i)}>{h}</th>' for i, h in enumerate(head)) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td{c(i)}' + (f' data-h="{re.sub("<[^>]+>", "", head[i])}"' if i and len(head) > 2 else '') + f'>{v}</td>' for i, v in enumerate(r)) + '</tr>' for r in rows) + '</tbody></table>')


def spread_fig():
    s = spread()['84']; a, b = 160, 275; x = lambda v: f'{(v - a) / (b - a) * 100:.1f}%'
    return (f'<div class="sp" role="img" aria-label="집지니 도면에서 잰 전용 84제곱미터대 {s["수"]:,}개 주택형의 벽 넓이. 아래위 10퍼센트를 뺀 낮은 쪽 {s["낮은"]}, 가운데 {s["가운데"]}, 높은 쪽 {s["높은"]}제곱미터"><div class="ax">'
            f'<i style="left:{x(s["낮은"])};width:{(s["높은"] - s["낮은"]) / (b - a) * 100:.1f}%"></i>'
            + ''.join(f'<u style="left:{x(s[k])}"></u><span style="left:{x(s[k])}"><b>{s[k]}㎡</b>{t}</span>' for k, t in (('낮은', '아래 10%'), ('가운데', '가운데'), ('높은', '위 10%')))
            + f'</div><p>집지니 도면, 천장 2.3m 기준. 도면 치수로 크기를 잡은 전용 84㎡대 {s["수"]:,}개 주택형(욕실 둘)에서 아래위 10%를 뺀 폭입니다.</p></div>')


def gap():
    s = spread()['84']; return s, s['높은'] - s['낮은'], round((s['높은'] / s['낮은'] - 1) * 100)


# ── 가격 토막 ──
def price_rows():
    sub = ', '.join(f'{a.replace(" 전체", "")} {v:,}만' for a, v in P.WHOLE)
    st = P.STEPS
    return tb(['상품', '받는 것', '요금', '상태'], [
        ('건당 이용', W.GET_USE, f'<b class="g">월 {w1(P.BASE)}</b><small>{P.FREE}건 포함. {P.FREE + 1}건부터 건당 {st[0][1]}원, {st[0][0] + 1:,}건부터 {st[1][1]}원, {st[1][0] + 1:,}건부터 {st[2][1]}원. 매월 선불이고 연간 선결제는 {P.YEAR_OFF * 100:.0f}% 할인</small>', W.OPEN),
        ('범위 구독', W.GET_SUB, f'<b class="g">연 {won(P.WHOLE[0][1])}부터</b><small>{sub} 원. 건수와 관계없이 같은 요금, 최소 {P.MIN_MONTHS}개월</small>', W.OPEN),
        ('구입형', W.GET_BUY + '. 기준일 자료를 기한 없이 사용', f'<b class="g">연 이용료의 {P.BUY}배</b><small>한 번 냅니다. 그 뒤 추가·수정분은 들어 있지 않습니다</small>', '방별 면적표 지금 제공<small>좌표·도면 그림은 준비 중</small>'),
        ('혼합형', '구입형 파일과 해마다 추가·수정분', f'<b class="g">구입형 + 연 이용료의 {P.KEEP * 100:.0f}%</b><small>연 이용료의 {P.KEEP * 100:.0f}%는 2년째부터 냅니다</small>', '구입형과 같음'),
        ('<a href="/sketchup.html">스케치업 입체 파일</a>', '벽, 문과 창, 주방과 욕실 기구를 세운 입체 모형', f'<b class="g">월 {w1(P.SKP[0][1])}</b><small>월 {P.SKP[0][0]}개까지. 월 {P.SKP[1][0]}개까지는 {w1(P.SKP[1][1])}, 낱개는 1개 {won(P.SKP_ONE / 10000)}</small>', f'「배치 시안」 {W.SKP_STATE}<small>「원본 치수 반영」 {W.SOON}</small>')])


def price_block():
    return f'''<!--PRICE-->
<section id="price">
  <h2>상품과 가격</h2>
  <p class="sub">금액은 모두 부가세 별도입니다. 견본으로 주택형 {P.SAMPLES}개를 무료로 드립니다.</p>
  {price_rows()}
  <p class="qmn">{W.ONE} {W.ONE_NOT}</p>
  <p class="qmn">{W.FAIR} 한 달 건수별 금액과 범위별 구입형 금액은 <a href="data/catalog/#price">카탈로그 가격표</a>에, 단지·공사·관리비 자료의 값은 <a href="data-price.html">가격표</a>에 있습니다.</p>
</section>
<!--/PRICE-->'''


def why_flat():
    """벽 넓이 숫자를 내려 둔 동안(data_words.WALL_ON) 쓰는 둘째 구획. 주택형 수만 적는다"""
    n = sum(int(float(t['전용'] or 0)) == 84 for f in glob.glob(os.path.join(ROOT, 'data', 'plans', 'A*.json')) for t in json.load(open(f, encoding='utf-8'))['평형']); mx = max(v for _, v in N['면적대'])
    return f'''<!--WHY-->
<section id="why">
  <h2>전용 84㎡대 주택형만 {n:,}개입니다</h2>
  <p class="sub">전용 84㎡ 두 집을 같은 값으로 견적 내면 한쪽은 자재가 남고 한쪽은 모자랍니다. 도배, 타일, 걸레받이는 평수가 아닌 벽 길이를 따라갑니다.</p>
  <table class="pt hbar"><tbody>{"".join(f'<tr><td class="w">{k}</td><td class="b"><i{"" if k == "60~85㎡" else " class=q"} style="width:{v / mx * 100:.1f}%"></i></td><td class="r">{v:,}개</td></tr>' for k, v in N["면적대"])}</tbody></table>
  <p class="qmn">전용면적으로 나눈 주택형 수입니다. 집지니는 평면을 다시 그려 방마다 넓이와 둘레를 재고, 거기서 벽과 걸레받이를 계산해 두었습니다. 단지 이름과 주택형만 고르면 그 집의 숫자가 나옵니다.</p>
  <p class="qmn">{W.ACC}</p>
</section>
<!--/WHY-->'''


def why_block():
    if not W.WALL_ON: return why_flat()
    s, d, p = gap()
    return f'''<!--WHY-->
<section id="why">
  <h2>같은 전용 84㎡, 벽 넓이는 {s["낮은"]}~{s["높은"]}㎡</h2>
  <p class="sub">전용 84㎡ 두 집을 같은 값으로 견적 내면 한쪽은 자재가 남고 한쪽은 모자랍니다. 도배, 타일, 걸레받이는 평수가 아닌 벽 길이를 따라갑니다.</p>
  {spread_fig()}
  <p class="qmn">집지니는 평면을 다시 그려 방마다 넓이와 둘레를 재고, 거기서 벽과 걸레받이를 계산해 두었습니다. 단지 이름과 주택형만 고르면 그 집의 숫자가 나옵니다.</p>
  <p class="qmn">{W.ACC}</p>
</section>
<!--/WHY-->'''


def home_block():
    return f'''<!--DATAHOME-->
<section class="dhome" id="data">
  <header class="pn"><h3>집지니 데이터</h3><p>수도권 아파트 평면, 단지, 공용부 공사, 관리비 자료를 숫자로 업체에 공급합니다</p></header>
  <div class="dt">
    <div class="row"><span class="no">01</span><h3><a href="sketchup.html">스케치업 입체 파일</a><small>디자이너 · 인테리어 업체</small></h3>
      <p class="what">벽, 문과 창, 주방과 욕실 기구를 세워 둔 밑그림입니다. {W.SKP_STATE}이며, 열리면 문의하신 순서대로 알려 드립니다.</p>
      <p class="spec"><b>1개 {won(P.SKP_ONE / 10000)}</b><span>월 {P.SKP[0][0]}개 {w1(P.SKP[0][1])}, 월 {P.SKP[1][0]}개 {w1(P.SKP[1][1])}</span></p></div>
    <div class="row"><span class="no">02</span><h3><a href="data-api.html">견적 프로그램 연동</a><small>자재 · 견적 · 가구 회사</small></h3>
      <p class="what">단지와 주택형을 고르면 {W.GET_USE}가 견적 화면에 들어옵니다. {W.OPEN}합니다.</p>
      <p class="spec"><b>월 {w1(P.BASE)}</b><span>{P.FREE}건 포함</span></p></div>
    <div class="row"><span class="no">03</span><h3><a href="data.html#price">범위 구독과 파일 구입</a><small>대량으로 쓰는 회사</small></h3>
      <p class="what">수도권 {N["열린_단지"]:,}단지, {N["열린_평형"]:,} 주택형. 인천·서울·경기 가운데 고르거나 보유분 전체로 받습니다.</p>
      <p class="spec"><b>연 {won(P.WHOLE[0][1])}부터</b><span>파일로 사시면 그 {P.BUY}배, 한 번</span></p></div>{GD().home_rows()}
  </div>
  <p class="note">금액은 부가세 별도입니다.</p>
  <div class="dact"><a class="btn" href="data.html">자료 소개 보기</a><a class="btn ghost" href="data-price.html">가격표 보기</a></div>
</section>
<!--/DATAHOME-->'''


# ── 스케치업 ──
def sketchup():
    rows = [('낱개', w1(P.SKP_ONE), w1(P.SKP_ONE))] + [(f'정액, 월 {n}개까지', f'월 {w1(v)}', w1(v / n)) for n, v in P.SKP] + [('그보다 많이, 또는 지역 전체', '따로 견적', '협의')]
    body = f'''
<section>
  <div class="ga">
    <div>
      <h1>아파트 평면도 스케치업 파일을 준비하고 있습니다</h1>
      <p class="ld">벽, 문과 창, 주방과 욕실 기구를 세운 입체 파일입니다. 지금은 {W.SKP_STATE}입니다. 단지 이름과 주택형을 남겨 주시면 열릴 때 먼저 알려 드립니다.</p>
      <div class="hb"><a class="btn" href="data.html#buy-skp">열리면 알림 받기</a><a class="btn ghost" href="#price">가격 보기</a></div>
    </div>
    <figure><img src="assets/data/sketchup-iso.webp" width="962" height="710" alt="아파트 110형 스케치업 입체 도면. 벽, 문, 창, 주방 가구와 욕실이 세워진 모습" fetchpriority="high"><figcaption>월곶3차풍림아이원 110형, 전용 84.8㎡. 「배치 시안」 등급 견본입니다.</figcaption></figure>
  </div>
</section>
<section>
  <h2>밑그림을 세워 둔 상태로 드리려고 합니다</h2>
  <p class="tx">첫 상담에서 고객이 보고 싶어 하는 것은 고친 뒤의 모습입니다. 그런데 시안을 그리려면 평면도를 깔고 벽과 창부터 세워야 합니다.</p>
  <p class="tx">집지니 파일에는 벽과 창 자리가 먼저 서 있습니다. 배치를 보며 상담하시고, 치수는 실측한 뒤 맞추시면 됩니다.</p>
</section>
<section>
  <div class="ga t">
    <figure><img src="assets/data/sketchup-top.webp" width="831" height="833" alt="같은 집 스케치업 파일을 위에서 본 모습. 방, 욕실, 주방, 발코니 배치" loading="lazy"><figcaption>같은 파일을 위에서 본 모습입니다.</figcaption></figure>
    <div>
      <h2>파일에 들어 있는 것</h2>
      {tb(['부분', '파일 안에서'], [
        ('벽', '한 덩어리로 이어져 있고 문과 창 자리만 뚫려 있습니다'),
        ('문과 창', '하나씩 따로 놓여 있고, 지우면 벽에 그 자리만 남습니다'),
        ('방', '방마다 바닥, 벽 마감, 천장이 묶여 있습니다'),
        ('주방과 욕실', '조리대, 개수대, 가열대, 변기, 세면대, 욕조가 놓여 있습니다'),
        ('붙박이', '붙박이장과 신발장이 따로 놓여 있습니다')])}
      <p class="nt">위 견본 파일 기준입니다. 주택형마다 들어 있는 기구가 다를 수 있습니다.</p>
    </div>
  </div>
</section>
<section id="files">
  <h2>받으시는 파일 네 가지</h2>
  <p class="tx">위 그림의 월곶3차풍림아이원 110형을 예로 들면 이런 이름으로 받으십니다.</p>
  {tb(['파일', '들어 있는 것'], [('월곶3차풍림아이원_110형.skp', '벽, 문과 창, 주방과 욕실 기구를 세운 입체 파일'), ('월곶3차풍림아이원_110형_빈집.skp', '문, 창, 가구를 뺀 빈집'), ('월곶3차풍림아이원_110형_요소별치수.csv', '방, 문, 창마다 넣은 치수와 그 근거'), ('월곶3차풍림아이원_110형_먼저_읽어주세요.txt', '크기를 잡은 방법, 표준값으로 넣은 것, 실측하실 곳')], 'fls')}
</section>
<section id="grade">
  <h2>등급과 치수</h2>
  {tb(['등급', '치수', '상태'], [('배치 시안', W.SKP_HONEST, W.SKP_STATE), ('원본 치수 반영', '도면에 적힌 치수를 벽마다 반영하는 등급입니다', W.SOON)])}
  <p class="nt">문 폭, 벽 두께, 천장과 창 높이, 기구 크기는 표준값입니다. {W.SKP_SCOPE}</p>
  <p class="nt">{W.SKP_ACC}</p>
</section>
<section id="price">
  <h2>스케치업 파일 가격 <small>{W.SOON}, 열 때 이 값으로 받습니다</small></h2>
  {tb(['이용 방법', '요금', '1개에'], rows, '', (1, 2))}
  <p class="nt">부가세 별도입니다. 정액은 한 사업자에 계정 하나이고 남은 개수는 다음 달로 넘기지 않습니다. 자료를 구독하지 않는 업체도 가입하실 수 있습니다. 낱개는 1회 무상으로 정정해 드립니다.</p>
  <p class="nt">받은 파일은 정액이 끝나도 계속 쓰실 수 있습니다. 가입한 사업자 안에서만 쓰시고, 최종 고객에게는 그림이나 화면으로 보여 주세요. 파일을 다시 나눠 주거나 파는 것은 안 됩니다.</p>
</section>
<section id="how">
  <h2>열린 뒤 받는 순서</h2>
  <ol class="st">
    <li><i>1</i><b>주택형 알려 주기</b><span>단지 이름과 주택형, 필요한 개수를 문의 양식에 적습니다.</span></li>
    <li><i>2</i><b>가능 여부 확인</b><span>변환 검사를 통과한 주택형인지 확인해 답을 드립니다.</span></li>
    <li><i>3</i><b>결제</b><span>낱개나 정액 가운데 고르십니다.</span></li>
    <li><i>4</i><b>파일 받기</b><span>스케치업에서 바로 여시면 됩니다.</span></li>
  </ol>
  <div class="hb"><a class="btn" href="data.html#buy-skp">열리면 알림 받기</a></div>
  <p class="nt">방별 넓이와 벽 물량이 함께 필요하시면 <a href="data.html">집지니 데이터 자료 소개</a>를, 표로 된 견본은 <a href="plan/{slug(*SAMPLES[0])}.html">잠실파크리오 108A 면적표</a>를 보세요.</p>
</section>'''
    prod = {'@type': 'Product', '@id': SITE + 'sketchup.html#product', 'name': '아파트 평면 스케치업 입체 파일', 'category': '건축 입체 도면 파일', 'brand': {'@type': 'Brand', 'name': '집지니 데이터'},
            'image': [SITE + 'assets/data/sketchup-iso.webp', SITE + 'assets/data/sketchup-top.webp'], 'description': '수도권 아파트 주택형의 벽, 문, 창, 주방과 욕실 기구를 세운 스케치업 입체 파일. ' + W.SKP_HONEST, 'offers': SKP_OFFERS}
    page('sketchup.html', f'아파트 평면도 스케치업 파일 — 벽·문·창 세운 입체 도면 1개 {won(P.SKP_ONE / 10000)} | 집지니 데이터',
         f'벽, 문과 창, 주방과 욕실 기구를 세운 아파트 스케치업 파일. 지금은 준비 중이며 열리면 먼저 알려 드립니다. 낱개 {won(P.SKP_ONE / 10000)}, 월 {P.SKP[0][0]}개 {w1(P.SKP[0][1])}, 월 {P.SKP[1][0]}개 {w1(P.SKP[1][1])}. 부가세 별도.',
         body, [crumb(('스케치업 입체 파일', 'sketchup.html')), prod], 'og-sketchup.png')


# ── 연동창구 ──
def api_sample():
    """고객사 통로(supabase/functions/jj-embed/core.js 의 m=qty)가 돌려주는 모양 그대로, 견본 주택형의 값 일부. 벽 넓이가 든 줄은 뺀다"""
    js = "const Q=require('./assets/qty_calc.js'),d=require('./data/plans/A47296507.json'),t=d.평형[0],v=Q.calc(t.plan,2300);console.log(JSON.stringify({단지:d.단지,이름:t.이름,전용:t.전용,공정:v.공정}))"
    v = json.loads(subprocess.run(['node', '-e', js], cwd=ROOT, capture_output=True, text=True, check=True).stdout); assert v['이름'] == '110B'
    L = ['{', f' "단지": "{v["단지"]}",', ' …', f' "이름": "{v["이름"]}",', f' "표기": "전용 {float(v["전용"]):.2f}㎡",', ' "등급": null,', ' "천장": 2300,', ' "공정": [', '  …']
    for g in v['공정']:
        if g['이름'] != '창호': continue
        L += [f'  {{ "이름": "{g["이름"]}", "줄": ['] + [f'    {{ "품목": "{x["n"]}", "수량": {x["q"]}, "단위": "{x["u"]}" }},' for x in g['줄'][:2]] + ['    …', '  ] },', '  …']
    return '\n'.join(L + [' ],', ' "안내": "넓이는 벽 안쪽 기준이며 현장 실측과 다를 수 있습니다. …"', '}'])


def api():
    s, d, p = gap(); ex = [200, 500, 1000, 2000, 6000]; mx = P.per_use(ex[-1]); code, tn = SAMPLES[0]; name, loc, t, q = unit(code, tn); IN = inner(q)
    cross = next(n for n in range(200, 20000, 100) if P.per_use(n) >= AREA['수도권 보유분 전체'] * 10000 / 12 - 6000)
    body = f'''
<section>
  <h1>견적 프로그램에 아파트 방별 넓이를 바로 넣습니다</h1>
  <p class="ld">고객이 단지와 주택형을 고르면 방별 넓이와 집 전체 물량 합계가 견적 화면에 들어갑니다. 방문 실측 전에 첫 견적을 내실 수 있습니다.</p>
  <div class="hb"><a class="btn" href="data.html#buy-api">연동 문의</a><a class="btn ghost" href="#price">요금 보기</a></div>
</section>
<section>
  <h2>평수로 낸 견적은 집마다 어긋납니다</h2>
  <p class="tx">같은 전용 84㎡라도 열 집 가운데 여덟 집의 벽 넓이가 {s["낮은"]}㎡에서 {s["높은"]}㎡ 사이에 흩어집니다. 벽지 물량도 그만큼 달라집니다.</p>
  {spread_fig()}
</section>
<section>
  <h2>세 번 주고받으면 끝납니다</h2>
  <ol class="st">
    <li><i>1</i><b>단지 찾기</b><span>이름, 도로명, 지번으로 찾습니다. 건수로 세지 않습니다.</span></li>
    <li><i>2</i><b>주택형 고르기</b><span>전용면적, 방과 욕실 수, 등급이 함께 나옵니다. 건수로 세지 않습니다.</span></li>
    <li><i>3</i><b>값 받기</b><span>{W.GET_USE}를 받습니다. 여기서 1건으로 셉니다.</span></li>
  </ol>
  <h2 style="margin-top:72px">이렇게 들어옵니다</h2>
  <p class="tx">{esc(name)} {esc(U.paren(t))}의 실제 값입니다.</p>
  {tb(['공간', '넓이', '둘레'], [(esc(r["이름"]), f'{r["바닥"]:.1f}㎡', f'{r["둘레"]:.1f}m') for r in IN], '', (1, 2))}
  <p class="nt">집 전체 합계는 벽 {sum(r["벽_순"] for r in IN):.1f}㎡, 걸레받이 {base(IN):.1f}m, 욕실 벽 타일 {q["욕실벽타일"]:.1f}㎡입니다. <a href="plan/{slug(code, tn)}.html">방별 벽 물량까지 보기</a></p>
</section>
<section id="call">
  <h2>부르면 이렇게 돌아옵니다</h2>
  <p class="tx">단지 번호와 주택형 순번을 적어 부르시면 글자 자료가 돌아옵니다.</p>
  <figure class="ex"><pre class="cd" tabindex="0">GET (개통 때 드리는 주소)?m=qty&amp;c=A47296507&amp;i=0</pre><figcaption>별내청학주공3단지 110B의 물량을 부르는 한 줄입니다.</figcaption></figure>
  <figure class="ex" style="margin-top:28px"><pre class="cd" tabindex="0">{esc(api_sample())}</pre><figcaption>돌아오는 값의 일부입니다. 같은 계산기에 이 주택형을 넣어 나온 숫자이며, 줄인 곳은 …으로 적었습니다. {W.OPEN}합니다.</figcaption></figure>
</section>
<section>
  <h2>방식마다 받는 것</h2>
  {tb(['방식', '받는 것', '상태'], [('건당 이용', W.GET_USE, W.OPEN), ('범위 구독', W.GET_SUB, W.OPEN), ('구입형, 혼합형', W.GET_BUY + ' 드립니다. 연동창구로 보내는 방별 물량은 준비 중입니다', '방별 면적표 지금 제공'), W.USAGE])}
  <p class="nt">{W.ACC} {W.GRADE}</p>
</section>
<section id="price">
  <h2>쓴 만큼 내는 요금</h2>
  <p class="tx">월 기본료 {w1(P.BASE)}에 {P.FREE}건이 들어 있습니다. 매월 선불이고, 연간 선결제는 {P.YEAR_OFF * 100:.0f}% 할인해 연 {w1(P.BASE * 12 * (1 - P.YEAR_OFF))}입니다.</p>
  <table class="pt hbar"><thead><tr><th>한 달 건수</th><th></th><th class="r">한 달 요금</th></tr></thead><tbody>{"".join(f'<tr><td class="w">{n:,}건</td><td class="b"><i style="width:{P.per_use(n) / mx * 100:.1f}%"></i></td><td class="r">{w1(P.per_use(n))}</td></tr>' for n in ex)}</tbody></table>
  <p class="nt">{W.ONE} {W.ONE_NOT}</p>
  <p class="nt">한 달에 {cross:,}건쯤을 넘기시면 수도권 보유분 전체 구독(연 {won(AREA["수도권 보유분 전체"])})이 더 낫습니다. {W.FAIR} 부가세 별도입니다.</p>
</section>
<section>
  <h2>여는 순서</h2>
  <ol class="st">
    <li><i>1</i><b>문의</b><span>쓰실 곳과 한 달 건수를 알려 주십니다.</span></li>
    <li><i>2</i><b>견본</b><span>주택형 {P.SAMPLES}개를 무료로 드립니다. 견본 제공 확인서를 먼저 받습니다.</span></li>
    <li><i>3</i><b>계약과 첫 달 기본료</b><span>입금을 확인한 뒤 접속 열쇠와 설명서를 드립니다.</span></li>
    <li><i>4</i><b>개통</b><span>값을 받을 때마다 이번 달 몇 번째 건인지 함께 알려 드립니다.</span></li>
  </ol>
  <div class="hb"><a class="btn" href="data.html#buy-api">연동 문의</a><a class="btn ghost" href="data-faq.html">자주 묻는 질문</a></div>
</section>'''
    svc = {'@type': 'Service', '@id': SITE + 'data-api.html#service', 'name': '아파트 평면 자료 연동창구', 'serviceType': '아파트 방별 넓이와 물량 자료 연동', 'provider': BY, 'areaServed': ['서울특별시', '경기도', '인천광역시'], 'description': f'단지와 주택형을 고르면 {W.GET_USE}를 받는 창구. {W.OPEN}.', 'offers': USE_OFFERS}
    page('data-api.html', '인테리어 견적 프로그램 도면 연동 — 아파트 방별 면적 자동 입력 | 집지니 데이터',
         f'견적 프로그램에서 단지와 주택형을 고르면 방별 넓이와 집 전체 물량 합계가 들어옵니다. 수도권 {N["열린_단지"]:,}단지 {N["열린_평형"]:,} 주택형, 월 {w1(P.BASE)}에 {P.FREE}건 포함. 계약 뒤 개통합니다.',
         body, [crumb(('연동창구', 'data-api.html')), svc])


# ── 자주 묻는 질문 ──
def faq():
    st = P.STEPS; buy = P.WHOLE[0][1] * P.BUY
    G = [('자료와 정확도', [
        ('어느 아파트까지 있나요?', W.have(N) + ' 찾는 단지가 있는지는 <a href="apt/">아파트별 도면 목록</a>에서 바로 확인하실 수 있습니다.'),
        ('방 넓이는 얼마나 정확한가요?', W.ACC),
        ('원본 평면도 그림도 받을 수 있나요?', '원본 평면 그림은 드리지 않습니다. 집지니가 다시 그린 도면과 거기서 계산한 값을 드립니다.'),
        ('등급은 무엇인가요?', W.GRADE + ' 「검수 전」은 사람이 한 장씩 확인하기 전이라는 뜻입니다.')]),
      ('요금과 건수', [
        ('자료 이용료는 얼마인가요?', f'건당 이용은 월 {w1(P.BASE)}에 {P.FREE}건이 들어 있고, 그다음부터 건당 {st[0][1]}원에서 {st[-1][1]}원입니다. 범위 구독은 인천 연 {AREA["인천"]:,}만 원, 서울 {AREA["서울"]:,}만 원, 경기 {AREA["경기"]:,}만 원, 수도권 보유분 전체 {won(AREA["수도권 보유분 전체"])}입니다. 부가세 별도입니다.'),
        ('1건은 무엇을 뜻하나요?', W.ONE + ' ' + W.ONE_NOT),
        ('건당 이용과 범위 구독은 무엇이 다른가요?', f'건당 이용은 쓴 만큼 내고 {W.GET_USE}를 받습니다. 범위 구독은 건수와 관계없이 같은 요금이고 방 경계 좌표까지 받습니다.'),
        ('파일로 살 수 있나요?', f'구입형으로 사실 수 있습니다. 같은 범위 연 이용료의 {P.BUY}배를 한 번 내며, 인천이면 {won(buy)}입니다. 2년째부터 연 이용료의 {P.KEEP * 100:.0f}%를 내면 추가·수정분도 받는 혼합형이 됩니다.')]),
      ('스케치업과 캐드 파일', [
        ('스케치업 파일은 치수가 맞나요?', W.SKP_HONEST + ' ' + W.SKP_ACC),
        ('모든 주택형을 스케치업으로 받을 수 있나요?', '지금은 ' + W.SKP_STATE + '입니다. ' + W.SKP_SCOPE + ' <a href="sketchup.html">스케치업 파일 안내</a>'),
        ('캐드 도면도 있나요?', '있습니다. 집지니가 다시 그린 도면을 요청받은 순서대로 캐드 파일로 변환해 드립니다.')]),
      ('계약과 이용', [
        ('계약은 어떤 순서로 하나요?', f'문의, 견본 제공 확인서, 무료 견본, 계약 순서입니다. 견본은 주택형 {P.SAMPLES}개를 드립니다. 연동창구는 계약과 첫 입금을 확인한 뒤 열어 드립니다.'),
        ('계약이 끝나면 받은 자료는 어떻게 하나요?', '건당 이용과 범위 구독은 받은 값을 지우셔야 합니다. 견적서 총액과 건 번호, 시각, 주택형 부호는 남기실 수 있습니다. 구입형 파일은 기한 없이 쓰십니다.')]), GD().FAQ]
    n = sum(len(q) for _, q in G)
    body = f'''
<section class="fq">
  <h1>아파트 평면 자료, 자주 묻는 질문</h1>
  <p class="ld">가격, 정확도, 받는 방식, 계약 순서를 모았습니다.</p>
  <div style="height:56px"></div>
  {"".join(f'<h2>{g}</h2>' + "".join(f"<h3>{q}</h3><p>{a}</p>" for q, a in L) for g, L in G)}
  <div class="hb" style="margin-top:64px"><a class="btn" href="data.html#buy">견본과 견적 받기</a><a class="btn ghost" href="data/catalog/#price">가격표 보기</a></div>
</section>'''
    ld = {'@type': 'FAQPage', '@id': SITE + 'data-faq.html#faq', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': re.sub('<[^>]+>', '', re.sub(r'\s*<a [^>]*>[^<]*</a>$', '', a))}} for _, L in G for q, a in L]}
    page('data-faq.html', f'아파트 평면도 자료 가격·정확도·계약 질문 {n}가지 | 집지니 데이터',
         f'아파트 평면 자료 이용료는 월 {w1(P.BASE)}부터입니다. 1건을 세는 방법, 방 넓이 정확도, 스케치업과 캐드 파일, 파일 구입, 계약 순서까지 {n}가지 질문에 답합니다.',
         body, [crumb(('자주 묻는 질문', 'data-faq.html')), ld])


# ── 주택형 면적표 견본 ──
def slug(code, tn): return code + '-' + re.sub(r'[^0-9a-z]+', '-', tn.lower()).strip('-')


def unit(code, tn):
    d = J('plans', code + '.json'); t = next(x for x in d['평형'] if x['이름'] == tn)
    q = json.loads(subprocess.run(['node', os.path.join(ROOT, 'tools', 'catalog_count.js'), code, tn], capture_output=True, text=True, check=True).stdout)
    r = next(r for r in J('apt', 'find.json') if r[0] == code); return d['단지'], r, t, q


def inner(q): return [r for r in q['방'] if r['종류'] not in ('발코니', '실외기실', '피트')]


def base(IN):
    """걸레받이 합계. 표에 적힌 한 자리 값을 그대로 더해 표와 글이 어긋나지 않게 한다"""
    return sum(x['걸레받이'] or 0 for x in IN)


def plan(code, tn):
    name, r, t, q = unit(code, tn); IN = inner(q); bal = [x for x in q['방'] if x['종류'] == '발코니']; A = sum(x['바닥'] for x in IN); WL = sum(x['벽_순'] for x in IN); path = f'plan/{slug(code, tn)}.html'
    f = lambda v: '' if v is None else f'{v:.1f}'; full = f'{name} {tn}'; loc = f'{r[2]} {r[3]}'; nb = sum(x['종류'] in ('방',) or x['이름'].startswith('안방') for x in IN); bath = sum(x['종류'] == '욕실' for x in IN)
    k = str(int(t['전용'])); s = spread().get(k) if bath == 2 else None; big = max(IN, key=lambda x: x['바닥']); py = U.py(t)
    cmp_ = ''
    if s:
        df = round(WL) - s['가운데']; cmp_ = f'도면 치수로 크기를 잡은 전용 {k}㎡대 {s["수"]:,}개 주택형의 가운데값 {s["가운데"]}㎡' + (f'보다 {abs(df)}㎡ {"많습니다" if df > 0 else "적습니다"}.' if df else '와 같습니다.')
    how = '이 주택형은 도면에 적힌 치수로 크기를 잡았습니다.' if (t['plan'].get('척도') or {}).get('방식') == '치수' else '이 주택형은 전용면적에 맞춘 추정값입니다.'
    img = f'../apt/{code}/{re.sub(r"[^0-9a-z]+", "-", tn.lower()).strip("-")}.webp'
    from PIL import Image; iw, ih = Image.open(os.path.join(ROOT, 'plan', img)).size
    others = ' · '.join(f'<a href="{slug(c, n)}.html">{esc(J("plans", c + ".json")["단지"])} {esc(n)}</a>' for c, n in SAMPLES if (c, n) != (code, tn))
    body = f'''
<section>
  <div class="ga t">
    <div>
      <h1>{esc(full)} 평면 면적표<small style="display:block;margin-top:8px;font-size:.5em;font-weight:500;letter-spacing:-.3px">전용 {int(t["전용"])}㎡</small></h1>
      <p class="ld">{esc(loc)} · {r[4]}년 · {int(r[5]):,}세대<br>{esc(U.sub(t))} · 방 {nb} · 욕실 {bath}</p>
      <p class="tx">실내 벽 넓이는 {WL:.1f}㎡입니다. {cmp_}</p>
      <p class="tx">가장 넓은 곳은 {esc(big["이름"])} {big["바닥"]:.1f}㎡이고, 발코니는 {len(bal)}곳에 모두 {sum(x["바닥"] for x in bal):.1f}㎡입니다. 걸레받이는 {base(IN):.1f}m가 들어갑니다.</p>
    </div>
    <figure><img src="{img}" alt="{esc(full)} 평면도. 방 {nb}개, 욕실 {bath}개, 발코니 {len(bal)}곳의 배치와 넓이" width="{iw}" height="{ih}"><figcaption>집지니가 다시 그린 도면입니다.</figcaption></figure>
  </div>
</section>
<section>
  <h2>방별 넓이와 벽 물량</h2>
  {tb(['공간', '바닥 ㎡', '둘레 m', '벽 ㎡', '걸레받이 m'], [(esc(x["이름"]), f(x["바닥"]), f(x["둘레"]), f(x["벽_순"]), f(x["걸레받이"]) or "없음") for x in IN] + [("실내 합계", f'<b>{A:.1f}</b>', "", f'<b>{WL:.1f}</b>', f'<b>{base(IN):.1f}</b>')] + [(esc(x["이름"]), f(x["바닥"]), f(x["둘레"]), "따로", "없음") for x in bal], '', (1, 2, 3, 4))}
  <p class="nt">집지니 도면 기준입니다. 벽은 천장 높이 2.3m에서 문과 창을 뺀 넓이입니다. 욕실 타일은 바닥 {q["욕실바닥타일"]:.1f}㎡, 벽 {q["욕실벽타일"]:.1f}㎡, 문은 {q["문"]}개, 창은 {q["창"]}개입니다.</p>
  <p class="nt">{how} 방 넓이는 벽 안쪽 기준이며, 발주 전 현장 실측을 권합니다.</p>
</section>
<section>
  <h2>이 집을 업무에 쓰시려면</h2>
  {tb(['필요한 것', '보실 곳'], [
    ('이 주택형의 스케치업 파일', f'<a href="../sketchup.html">스케치업 파일 안내</a>. {W.SKP_STATE}. 열리면 낱개 {won(P.SKP_ONE / 10000)}'),
    ('다른 주택형의 면적표', f'<a href="../data.html">집지니 데이터 자료 소개</a>. 수도권 {N["열린_평형"]:,} 주택형'),
    ('이 단지 공사비', f'<a href="../apt/{code}/">{esc(name)} 인테리어 비용</a>')])}
  <p class="nt">다른 견본: {others}</p>
</section>'''
    fp = {'@type': 'FloorPlan', '@id': SITE + path + '#plan', 'name': f'{full} 평면', 'image': SITE + img[3:], 'floorSize': {'@type': 'QuantitativeValue', 'value': t['전용'], 'unitCode': 'MTK'}, 'numberOfBedrooms': nb, 'numberOfBathroomsTotal': bath,
          'isPlanForApartment': {'@type': 'ApartmentComplex', 'name': name, 'address': {'@type': 'PostalAddress', 'addressLocality': r[2], 'streetAddress': r[3], 'addressCountry': 'KR'}}}
    page(path, f'{full} 전용 {k}㎡ 평면도 면적표 — 방별 넓이와 벽 물량 | 집지니 데이터',
         f'{loc} {name} {U.paren(t)} 방별 면적표. {", ".join(x["이름"] + " " + f(x["바닥"]) + "㎡" for x in sorted(IN, key=lambda x: -x["바닥"])[:4])}, 실내 벽 {WL:.1f}㎡, 걸레받이 {base(IN):.1f}m.',
         body, [crumb((full + ' 면적표', path)), fp])


def data_ld():
    ds = {'@type': 'Dataset', '@id': SITE + 'data.html#dataset', 'name': '수도권 아파트 평면 자료', 'alternateName': '아파트 주택형별 방 넓이·물량 자료', 'url': SITE + 'data.html', 'inLanguage': 'ko', 'isAccessibleForFree': False, 'creator': BY, 'publisher': BY, 'dateModified': N['기준일'],
          'description': W.have(N) + ' 방별 넓이와 둘레, 벽·걸레받이·욕실 타일 물량, 방 경계 좌표를 주택형 단위로 담았습니다. ' + W.ACC,
          'keywords': ['아파트 평면도 자료', '방별 면적', '평형별 면적표', '인테리어 물량', '아파트 도면'], 'spatialCoverage': [{'@type': 'Place', 'name': x} for x in ('서울특별시', '인천광역시', '경기도')], 'variableMeasured': ['방별 바닥 넓이', '방별 둘레', '벽 넓이', '걸레받이 길이', '욕실 타일 넓이', '문과 창 개수'],
          'license': SITE + 'data/catalog/#terms', 'offers': USE_OFFERS}
    return '<!--LD-->' + ld_tag(ORG, crumb(), ds) + '<!--/LD-->'


def facts():
    st = P.STEPS
    return [W.have(N), f'건당 이용: 월 {w1(P.BASE)}에 {P.FREE}건 포함, 그다음부터 건당 {st[0][1]}·{st[1][1]}·{st[2][1]}원. {W.GET_USE}를 받는다. {W.OPEN}.',
            '범위 구독(연): ' + ', '.join(f'{a} {won(v)}' for a, v in P.WHOLE) + f'. {W.GET_SUB}를 받는다. {W.OPEN}.', f'구입형은 연 이용료의 {P.BUY}배를 한 번, 혼합형은 2년째부터 연 이용료의 {P.KEEP * 100:.0f}%를 더 낸다. {W.GET_BUY} 받는다.',
            f'스케치업 입체 파일: 월 {P.SKP[0][0]}개 {w1(P.SKP[0][1])}, 월 {P.SKP[1][0]}개 {w1(P.SKP[1][1])}, 낱개 {won(P.SKP_ONE / 10000)}. {W.SKP_GRADE} {W.SKP_HONEST}', '정확도: ' + W.ACC, *GD().facts(), '모든 금액은 부가세 별도이다.']


def llms_block():
    return ('<!--DATA-->\n## 집지니 데이터 (업체용 아파트 평면 자료)\n' + '\n'.join('- ' + x for x in facts())
            + f'\n- 쪽: [자료 소개]({SITE}data.html) · [스케치업 파일]({SITE}sketchup.html) · [견적 프로그램 연동]({SITE}data-api.html) · [카탈로그와 가격표]({SITE}data/catalog/) · [질문과 답]({SITE}data-faq.html) · [공용부 공사 자료]({SITE}data-works.html) · [단지·건물 자료]({SITE}data-building.html) · [관리비·운영 자료]({SITE}data-fee.html) · [공사비·시방 자료]({SITE}data-cost.html) · [보고서와 대행]({SITE}data-report.html) · [가격표]({SITE}data-price.html) · [견본 모음]({SITE}data-sample.html)\n<!--/DATA-->')


def ai_block():
    f = facts()
    return ('<!--DATAQ--><section id="q17"><h2>아파트 평면도 자료나 스케치업 파일을 업체가 살 수 있나요?</h2><p>네. ' + f[0] + '</p><p>' + '</p><p>'.join(x.replace('받는다', '받습니다').replace('낸다', '냅니다').replace('별도이다', '별도입니다') for x in f[1:])
            + f'</p><p>안내: <a href="data.html">집지니 데이터</a>, <a href="sketchup.html">스케치업 파일</a>, <a href="data-works.html">외벽·공용부 공사 자료</a>, <a href="data-price.html">가격표</a>, <a href="data-faq.html">질문과 답</a></p></section><!--/DATAQ-->')


def fill():
    def put(path, **B):
        fp = os.path.join(ROOT, path); s = o = open(fp, encoding='utf-8', newline='').read()
        for k, v in B.items():
            s, c = re.subn(f'<!--{k}-->.*?<!--/{k}-->', lambda m: v, s, flags=re.S)
            if c != 1: sys.exit(f'{path} 에서 {k} 자리를 {c}곳 찾음(하나여야 함)')
        if s != o: open(fp, 'w', encoding='utf-8', newline='').write(s); print('채움', path)
    samp = '<!--UNITS-->' + ' · '.join(f'<a href="plan/{slug(c, n)}.html">{esc(J("plans", c + ".json")["단지"])} {esc(n)}</a>' for c, n in SAMPLES) + '<!--/UNITS-->'
    nav = '<!--NAV-->' + ''.join(f'<a href="{h}"{" aria-current=page" if h == "data.html" else ""}>{t}</a>' for h, t in LINKS) + '<!--/NAV-->'
    put('data.html', NAV=nav, REAL=GD().real_block(), GET=GD().get_block(), WHO=GD().who_block(), PRICE=price_block(), WHY=why_block(), LD=data_ld(), UNITS=samp); put('index.html', DATAHOME=home_block()); put('ai-answers.html', DATAQ=ai_block())
    for p in ('llms.txt', 'llms-full.txt'): put(p, DATA=llms_block())


def check():
    """손으로 쓴 쪽에 옛 요금이나 쓰지 않기로 한 말이 남았는지 본다"""
    bad = []
    for p in ('index.html', 'apt.html', 'classic.html', 'data.html', 'ir/index.html', 'data/catalog/index.html', 'sketchup.html', 'data-api.html', 'data-faq.html'):
        s = open(os.path.join(ROOT, p), encoding='utf-8').read(); s = re.sub(r'base64,[^"]+', '', s)
        bad += [f'{p}: {v} 없음' for v in ([w1(P.BASE), w1(P.SKP[0][1]), w1(P.SKP[1][1])] if p[:4] in ('data', 'ir/i') and p not in ('data-api.html', 'data-faq.html') else []) if v not in s]
        bad += [f'{p}: 「{w}」' for w in ('월 30만 원', '55,000원', '치수 대조', '구독 전환', '500개까지', '24시간까지', '2,000개', '7,453', '35,641', '31,661', '47,981', '보통 하루 안', 'jipjini-ir.pdf', '반값') if w in s]
        if re.search(r'(건당 이용|범위 구독|연동창구)\s*(은|는)?\s*지금 제공', re.sub('<[^>]+>', ' ', s)): bad.append(f'{p}: 연동창구에 「지금 제공」')     # 2026-12-27 단지·공사 자료에는 「지금 제공」 을 쓴다. 연동창구만 막는다
    if W.SKP_STATE != W.ON:      # 스케치업 판매를 멈춘 동안 「지금 제공」 이 남지 않게
        for p in ('index.html', 'data.html', 'ir/index.html', 'data/catalog/index.html', 'sketchup.html', 'data-faq.html', 'data-price.html', 'data-price-print.html', 'data-sample.html', 'ai-answers.html', 'llms.txt', 'llms-full.txt'):
            t = re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', open(os.path.join(ROOT, p), encoding='utf-8').read()))
            if re.search(r'배치 시안」?\s*(등급은 |등급 )?지금 (이용 )?(제공|가능)', t): bad.append(f'{p}: 스케치업에 「지금 제공」')
    if not W.WALL_ON and re.search(r'벽 넓이는 \d|<th>벽 ㎡', open(os.path.join(ROOT, 'data.html'), encoding='utf-8').read()): bad.append('data.html: 내려 두기로 한 벽 넓이 숫자')
    GD().check()
    if bad: sys.exit('자료 쪽에 고칠 말이 있음\n' + '\n'.join(bad))


if __name__ == '__main__':
    fill(); sketchup(); api(); faq(); GD().main()
    for c, n in SAMPLES: plan(c, n)
    check()
