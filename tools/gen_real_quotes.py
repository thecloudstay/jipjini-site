# -*- coding: utf-8 -*-
"""집지니 실견적 공개 자동 생성기 (2026-10-08)
카카오봇 웹앱 ?cases=1 (이미 이름·주소를 가린 자료)을 읽어
  ① cases/q-YYYYMMDD-지역-NNpy.html  실견적 1건당 1쪽
  ② interior-price-table.html       실견적 시세표 (지역·평형·공종별 평균과 범위)
  ③ cases/index.html · 지역 안내 쪽 · sitemap.xml · rss.xml 자동 연결
을 만든다. 자료를 못 읽으면 아무것도 바꾸지 않는다.
사용: python3 tools/gen_real_quotes.py            (웹앱에서 읽기)
      python3 tools/gen_real_quotes.py 자료.json  (시험용 파일)
"""
import os, re, sys, json, html, datetime, urllib.request

BOT = "https://script.google.com/macros/s/AKfycbyTMw196qwKBmpz_TA3erW4OcBsmRFWTYioecO5evjq4poPOEXpyqkSKZZ91eTHWUI-/exec?cases=1"
SITE = "https://jipjini.com/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today()

ROMA = {"김포시":"gimpo","인천":"incheon","강화군":"ganghwa","서구":"seogu","연수구":"yeonsu","부평구":"bupyeong","남동구":"namdong","미추홀구":"michuhol","계양구":"gyeyang","중구":"junggu","동구":"donggu",
        "강서구":"gangseo","노원구":"nowon","은평구":"eunpyeong","송파구":"songpa","마포구":"mapo","강남구":"gangnam","서초구":"seocho","양천구":"yangcheon","영등포구":"yeongdeungpo","관악구":"gwanak","구로구":"guro","동작구":"dongjak","성북구":"seongbuk","강동구":"gangdong","광진구":"gwangjin","도봉구":"dobong","중랑구":"jungnang","용산구":"yongsan","성동구":"seongdong","종로구":"jongno","금천구":"geumcheon","서대문구":"seodaemun","동대문구":"dongdaemun","강북구":"gangbuk",
        "고양시":"goyang","용인시":"yongin","성남시":"seongnam","부천시":"bucheon","수원시":"suwon","파주시":"paju","시흥시":"siheung","안산시":"ansan","화성시":"hwaseong","남양주시":"namyangju","하남시":"hanam","광명시":"gwangmyeong","김포":"gimpo","서울":"seoul","경기":"gg","안양시":"anyang","동안구":"dongan","만안구":"manan","청주시":"cheongju","청원구":"cheongwon","수지구":"suji","기흥구":"giheung","처인구":"cheoin","분당구":"bundang","일산동구":"ilsandong","일산서구":"ilsanseo","덕양구":"deogyang","의정부시":"uijeongbu","평택시":"pyeongtaek","군포시":"gunpo","의왕시":"uiwang","오산시":"osan","이천시":"icheon","구리시":"guri","양주시":"yangju","광주시":"gwangju","과천시":"gwacheon"}
REGION_PAGE = {}   # 지역 안내 쪽 삭제(2026-11-09)

GG = "수원 성남 고양 용인 부천 안산 안양 남양주 화성 평택 의정부 시흥 파주 김포 광명 광주 군포 하남 오산 이천 양주 구리 안성 포천 의왕 여주 동두천 과천 양평 가평 연천".split()
SIDO_CITY = {"청주": "충북", "충주": "충북", "천안": "충남", "아산": "충남", "춘천": "강원", "원주": "강원", "대전": "대전", "세종": "세종"}
SEOUL_GU = "강남 강동 강북 강서 관악 광진 구로 금천 노원 도봉 동대문 동작 마포 서대문 서초 성동 성북 송파 양천 영등포 용산 은평 종로 중랑".split()

def norm_region(r):
    t = [x for x in str(r or "").split() if x]
    if not t: return "수도권"
    a = re.sub(r"(특별시|광역시|특별자치시|시)$", "", t[0]) if re.match(r"^(서울|인천|부산|대구|광주|대전|울산|세종)", t[0]) else t[0]
    a = {"경기도": "경기", "강원도": "강원", "충청북도": "충북", "충청남도": "충남"}.get(a, a)
    rest = t[1:]
    if a in SEOUL_GU or (a.endswith("구") and a[:-1] in SEOUL_GU):
        return "서울 " + (a if a.endswith("구") else a + "구")
    base = re.sub(r"(시|군)$", "", a)
    if base in GG: return " ".join(["경기", base + "시"] + rest)
    if base in SIDO_CITY: return " ".join([SIDO_CITY[base], base + "시"] + rest)
    if a == "서울" and rest and not rest[0].endswith("구") and rest[0] in SEOUL_GU: rest[0] += "구"
    if a == "인천" and rest and not re.search(r"(구|군)$", rest[0]): rest[0] += "구"
    if a == "경기" and rest and not re.search(r"(시|군)$", rest[0]): rest[0] += "시"
    return " ".join([a] + rest)

def won(n): return f"{int(round(n)):,}원"
def man(n):
    n = int(round(n / 10000))
    return (f"{n // 10000}억 {n % 10000:,}만원" if n % 10000 else f"{n // 10000}억원") if n >= 10000 else f"{n:,}만원"
def esc(s): return html.escape(str(s if s is not None else ""), quote=True)
def rfc(d, h=20):
    return d.strftime(f"%a, %d %b %Y {h:02d}:00:00 +0900")

def slug(c):
    parts = c["region"].split()
    rs = [ROMA.get(p, "") for p in parts[1:]]
    rs = [x for x in rs if x] or [ROMA.get(parts[0], "") or "etc"]
    return f"q-{c['ymd']}-{'-'.join(rs)}" + (f"-{int(c['py'])}py" if c.get('py') else "")

def region_slug(r):
    parts = r.split()
    rs = [ROMA.get(p, "") for p in parts]
    rs = [x for x in rs if x]
    return "-".join(rs) if rs else "etc"

def py_band(py):
    py = int(py or 0)
    return "10평대 이하" if py < 20 else f"{py // 10 * 10}평대" if py < 50 else "50평 이상"

def short_region(r):
    p = r.split()
    return " ".join(p[1:]) if len(p) > 1 else r

CSS = """*{margin:0;padding:0;box-sizing:border-box}
body{font-family:"IBM Plex Sans KR",-apple-system,"Apple SD Gothic Neo","Malgun Gothic",sans-serif;background:#fff;color:#1C1F1B;font-size:16px;line-height:1.8;word-break:keep-all;overflow-wrap:break-word}
.wrap{max-width:800px;margin:0 auto;background:#fff;padding:0 0 24px}
header{background:#fff;color:#1C1F1B;padding:56px 20px 8px;text-align:left}
header .eb{display:none}
header h1{font-size:clamp(26px,4vw,36px);font-weight:600;margin-top:0;line-height:1.4;letter-spacing:-.4px;text-wrap:balance}
nav.bc{font-size:13.5px;color:#6B7067;padding:14px 20px 0}nav.bc a{color:#6B7067}
main{padding:20px 20px}
h2{font-size:21px;font-weight:600;line-height:1.45;margin:52px 0 14px;padding:0;border:0}
p{margin:12px 0}
main a{color:#1F5E2E;text-underline-offset:3px}
table{width:100%;border-collapse:collapse;margin:14px 0;background:#fff;font-size:15px;border-top:1.5px solid #1C1F1B;font-variant-numeric:tabular-nums}@media(max-width:680px){table{display:block;max-width:100%;overflow-x:auto;-webkit-overflow-scrolling:touch}}
th{background:#fff;color:#6B7067;font-weight:500;font-size:14px;padding:10px 12px 10px 0;text-align:left;border-bottom:1px solid #DCDFD8}
td{border-bottom:1px solid #DCDFD8;padding:11px 12px 11px 0}
td.r,th.r{text-align:right;white-space:nowrap}
tr.tot td{background:#fff;font-weight:700;border-bottom:1.5px solid #1C1F1B}
.kv{display:flex;flex-wrap:wrap;margin:18px 0;border-top:1px solid #1C1F1B;border-bottom:1px solid #DCDFD8}
.kv div{flex:1 1 150px;background:none;border:0;border-radius:0;padding:12px 14px 12px 0;font-size:13.5px;color:#6B7067}
.kv b{display:block;color:#1C1F1B;font-size:20px;font-weight:600}
details{background:#fff;border:0;border-bottom:1px solid #DCDFD8;border-radius:0;margin:0;overflow:hidden}
details summary{cursor:pointer;padding:14px 0;font-weight:600;font-size:16px}
details[open] summary{border-bottom:1px solid #DCDFD8;background:#fff}
summary .sum{float:right;font-weight:700}
table.dl{font-size:14px;margin:0;border-top:0}table.dl th{padding:8px 10px 8px 0;font-size:13px}table.dl td{padding:8px 10px 8px 0}
table.dl td.d{color:#6B7067;font-size:13px}
.okbox{background:#fff;border-left:2px solid #1F5E2E;padding:6px 0 6px 16px;font-size:15px;margin:16px 0;border-radius:0}
.faq .q{font-weight:600;font-size:17px;margin-top:28px}.faq .a{margin:6px 0 0}
.cta{background:#fff;color:#1C1F1B;border:0;border-top:1px solid #DCDFD8;border-radius:0;padding:28px 0 0;text-align:left;margin-top:48px}
.cta a{display:inline-block;margin:14px 10px 0 0;background:#fff;color:#1C1F1B;border:1px solid #1C1F1B;padding:12px 20px;border-radius:4px;text-decoration:none;font-weight:600}
.cta a:first-of-type{background:#1F5E2E;border-color:#1F5E2E;color:#fff}
.note{font-size:14px;color:#6B7067;margin-top:24px}
ul.rel{padding-left:18px}ul.rel li{margin:8px 0}
@media(max-width:520px){main{padding:16px 16px}header{padding:36px 16px 4px}nav.bc{padding:12px 16px 0}table{font-size:14px}}"""

GTAG = """<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-35EM7T3M9W"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
  (function(){try{if(/[?&]jj_staff=1/.test(location.search))localStorage.setItem('jj_staff','1');if(/[?&]jj_staff=0/.test(location.search))localStorage.removeItem('jj_staff');if(localStorage.getItem('jj_staff'))window['ga-disable-G-35EM7T3M9W']=true}catch(e){}})();gtag('config', 'G-35EM7T3M9W');
</script>"""

def head(url, title, desc, ld):
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="canonical" href="{url}">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:type" content="article"><meta property="og:site_name" content="집지니">
<meta property="og:image" content="https://jipjini.com/og-cover.png"><meta name="twitter:card" content="summary_large_image">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}">
<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@500;600;700&display=swap" rel="stylesheet">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
{GTAG}
</head>"""

def faq_ld(qas): return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qas]}
def crumb_ld(items): return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}

def case_title(c):
    trades = [s["trade"] for s in c["sections"]]
    scope = "올수리" if len(trades) >= 8 else "·".join(trades[:3]) + (" 등" if len(trades) > 3 else "")
    return f"{c['region']} {pyt(c)}{c['type'] or '아파트'} {scope} 실견적 — 시공총액 {man(c['total'])}"

def pyt(c): return f"{int(c['py'])}평 " if c.get("py") else ""

def case_page(c, fname, others):
    url = SITE + "cases/" + fname
    d = datetime.datetime.strptime(c["ymd"], "%Y%m%d").date()
    py = c["py"] or 0
    secs = sorted(c["sections"], key=lambda s: -s["subtotal"])
    trades = [s["trade"] for s in c["sections"]]
    nlines = sum(len(s["lines"]) for s in c["sections"])
    per_py = c["total"] / py if py else 0
    extra = c["codi"] + (c["pm"] or 0)
    grand = c["total"] + extra
    title = case_title(c) + " · 집지니"
    desc = (f"{c['region']} {pyt(c)}{c['type'] or '아파트'} 실제 견적서를 개인정보만 가리고 공개합니다. "
            f"{len(trades)}개 공종 {nlines}줄, 시공총액 {won(c['total'])}" + (f"(평당 {man(per_py)})" if per_py else "") +
            f", 코디비 포함 {won(grand)}(공급가액). 상표·규격·수량·단가 전부 공개.")
    qas = [
        (f"{short_region(c['region'])} {pyt(c)}인테리어 비용은 얼마인가요?",
         f"{d.year}년 {d.month}월 집지니 실견적 기준 시공총액(자재+인건비)은 {won(c['total'])}" + (f", 평당 약 {man(per_py)}" if per_py else "") +
         f"입니다. 집지니 코디비" + (" ·현장관리비" if c['pm'] else "") + f"를 더한 총액은 {won(grand)}(부가세 10% 별도)입니다."),
        ("어떤 공사가 포함됐나요?", f"{', '.join(trades)} — 총 {len(trades)}개 공종, {nlines}줄입니다. 공종마다 자재(상표·규격)와 인건비를 나눠 적었습니다."),
        ("일반 인테리어 업체보다 왜 싼가요?", "집지니는 자재상·기술자와 직접 거래하고 자재·인건비에 마진을 붙이지 않습니다. 정찰제 코디비만 받기 때문에 같은 범위라도 업체 이윤·관리비(보통 15~20%)만큼 낮아집니다."),
    ]
    if c.get("days"):
        qas.append(("공사 기간은 얼마나 걸리나요?", f"이 견적의 예상 공정은 약 {c['days']}일({c['phases']}단계)입니다. 착공일과 실측 결과에 따라 달라질 수 있습니다."))
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": case_title(c), "description": desc, "datePublished": d.isoformat(), "dateModified": TODAY.isoformat(),
         "author": {"@type": "Organization", "name": "집지니", "url": SITE}, "publisher": {"@type": "Organization", "name": "집지니", "url": SITE},
         "mainEntityOfPage": url, "about": f"{c['region']} 인테리어 비용"},
        crumb_ld([("집지니", SITE), ("견적 사례", SITE + "cases/"), (f"{c['region']} {pyt(c)}실견적", url)]),
        faq_ld(qas)]}
    rows = "\n".join(f'<tr><td>{esc(s["trade"])}</td><td class="r">{won(s["subtotal"])}</td></tr>' for s in secs)
    det = []
    for s in c["sections"]:
        lr = "\n".join(f'<tr><td>{esc(l["item"])}' + (f'<br><span class="d" style="color:#6B6B6B;font-size:12px">{esc(l["spec"])}</span>' if l.get("spec") else "") +
                       f'</td><td class="r">{l["qty"]:g} {esc(l["unit"])}</td><td class="r">{won(l["price"])}</td><td class="r">{won(l["amount"])}</td></tr>' for l in s["lines"])
        det.append(f'<details><summary>{esc(s["trade"])} <span style="color:#6B6B6B;font-weight:400;font-size:12px">{len(s["lines"])}줄</span><span class="sum">{won(s["subtotal"])}</span></summary>'
                   f'<table class="dl"><tr><th>품목 · 상표·규격</th><th class="r">수량</th><th class="r">단가</th><th class="r">금액</th></tr>{lr}</table></details>')
    meta = [("작성", f"{d.year}년 {d.month}월"), ("지역", c["region"]), ("평형", (f"{int(py)}평 " if py else "") + esc(c['type'] or '')),
            ("구조", (f"방 {int(c['rooms'])} · 욕실 {int(c['baths'])}" if c.get("rooms") else "실측 기준")), ("준공", (c["built"] + "년") if c.get("built") else "구축"),
            ("공사 방식", c["method"]), ("공정", f"약 {c['days']}일" if c.get("days") else "착공 후 확정"), ("평당 시공비", man(per_py) if per_py else "-")]
    kv = "".join(f"<div>{k}<b>{v}</b></div>" for k, v in meta)
    rp = REGION_PAGE.get(c["region"].split()[-1]) or REGION_PAGE.get(c["region"].split()[0])
    rel = "".join(f'<li><a href="{o[0]}">{esc(o[1])}</a></li>' for o in others[:5])
    region_link = f'<li><a href="../{rp[0]}">{rp[1]} 인테리어 안내 — 마진 0 코디</a></li>' if rp else ""
    status = "계약 진행" if c.get("contracted") else "견적 발송"
    return head(url, title, desc, ld) + f"""
<body><div class="wrap">
<header><div class="eb">JIPJINI · 실견적 공개</div><h1>{esc(c['region'])} {pyt(c)}{esc(c['type'] or '아파트')}<br>— 시공총액 {man(c['total'])} · {len(trades)}개 공종 {nlines}줄</h1></header>
<nav class="bc"><a href="../">집지니</a> › <a href="./">견적 사례</a> › {esc(c['region'])} {pyt(c)}</nav>
<main>
<p>{d.year}년 {d.month}월 {esc(c['name'] or '')} 고객님께 실제로 보낸 견적서({status})를 개인정보만 가리고 그대로 공개합니다.
이름은 성만 남겼고, 단지명·동호수·연락처는 별표(***)로 가렸습니다. 금액은 모두 공급가액(부가세 10% 별도)이며 수량은 실측 후 정산합니다.</p>
<div class="kv">{kv}</div>

<h2>공종별 금액</h2>
<table><tr><th>공종</th><th class="r">금액</th></tr>
{rows}
<tr class="tot"><td>시공총액 (자재+인건비 · 마진 0)</td><td class="r">{won(c['total'])}</td></tr>
<tr><td>집지니 코디비</td><td class="r">{won(c['codi'])}</td></tr>
{f'<tr><td>현장관리(PM 파견)</td><td class="r">{won(c["pm"])}</td></tr>' if c.get('pm') else ''}
<tr class="tot"><td>총 예상액 (공급가액 · 부가세 10% 별도)</td><td class="r">{won(grand)}</td></tr></table>

<h2>상세 명세 — 상표·규격·수량·단가</h2>
<p>공종을 누르면 줄마다 자재 상표와 규격, 수량, 단가가 펼쳐집니다.</p>
{''.join(det)}

<div class="okbox"><b>이 견적을 읽는 법</b> — 「인건비」 줄은 기술자 하루 품(일) 단위이고, 자재 줄은 자재상 직거래 단가입니다.
집지니는 두 줄 어디에도 마진을 붙이지 않고, 위 표의 코디비만 받습니다.</div>

<h2>자주 묻는 질문</h2>
<div class="faq">{''.join(f'<div class="q">{esc(q)}</div><div class="a">{esc(a)}</div>' for q, a in qas)}</div>

<h2>함께 보면 좋은 실견적</h2>
<ul class="rel"><li><a href="../interior-price-table.html">실견적 인테리어 시세표 — 지역·평형·공종별 평균</a></li>{region_link}{rel}</ul>

<div class="cta"><div style="font-size:17px;font-weight:600">우리 집도 이렇게 줄마다 공개된 견적을 받아 보세요</div>
<a href="https://jipjini.com/request.html">무료 견적 신청 (5분)</a><a href="https://pf.kakao.com/_NjpxhC/chat">카톡 문의</a></div>
<p class="note">※ 실제 고객 견적서 원본에서 자동으로 만든 쪽입니다. 개인정보 보호를 위해 이름·주소·연락처는 별표로 가렸습니다. 자재 단가는 작성 시점 기준이며 시기·물량에 따라 달라질 수 있습니다.</p>
</main></div></body></html>
"""

def stat(vals):
    vals = [v for v in vals if v]
    if not vals: return None
    return (sum(vals) / len(vals), min(vals), max(vals), len(vals))

def table_page(cases, files):
    url = SITE + "interior-price-table.html"
    n = len(cases)
    per = stat([c["total"] / c["py"] for c in cases if c.get("py")])
    # 공종별 평당 금액
    tr = {}
    for c in cases:
        if not c.get("py"): continue
        for s in c["sections"]:
            tr.setdefault(s["trade"], []).append(s["subtotal"] / c["py"])
    trows = sorted(((t, stat(v)) for t, v in tr.items() if stat(v)), key=lambda x: -x[1][3] * 1e9 - x[1][0])
    # 지역·평형대
    rg = {}
    for c in cases:
        if not c.get("py"): continue
        rg.setdefault((c["region"], py_band(c["py"])), []).append(c)
    rrows = sorted(rg.items(), key=lambda x: (x[0][0], x[0][1]))
    title = f"실견적 인테리어 시세표 ({TODAY.year}) — 지역·평형·공종별 평균 · 집지니"
    desc = (f"집지니가 실제로 보낸 인테리어 견적 {n}건으로 만든 시세표입니다. " + (f"평당 시공비 평균 {man(per[0])}(범위 {man(per[1])}~{man(per[2])}). " if per else "") +
            "지역·평형·공종별 평균과 최저·최고를 공개하고, 견적이 쌓일 때마다 자동으로 갱신합니다.")
    qas = [("인테리어 평당 비용은 얼마인가요?", (f"집지니 실견적 {per[3]}건 기준 평당 시공비(자재+인건비)는 평균 {man(per[0])}, 범위 {man(per[1])}~{man(per[2])}입니다. 공사 범위에 따라 차이가 큽니다." if per else "견적이 쌓이는 대로 공개합니다.")),
           ("이 시세표는 어떻게 만들었나요?", "집지니가 고객에게 실제로 보낸 견적서를 공종별로 나눠 평수로 나눈 값입니다. 개인정보는 가렸고, 새 견적이 생기면 매일 자동으로 갱신됩니다."),
           ("공종별 금액은 왜 범위가 넓나요?", "같은 욕실이라도 철거 후 재시공인지 덧방인지, 욕실이 1개인지 2개인지에 따라 달라집니다. 각 실견적 쪽에서 줄마다 상표·수량을 확인할 수 있습니다.")]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "Dataset", "name": "집지니 실견적 인테리어 시세표", "description": desc, "url": url, "creator": {"@type": "Organization", "name": "집지니", "url": SITE},
         "dateModified": TODAY.isoformat(), "spatialCoverage": "대한민국 수도권", "variableMeasured": ["평당 시공비", "공종별 평당 금액", "시공총액"], "isAccessibleForFree": True,
         "license": "https://jipjini.com/"},
        crumb_ld([("집지니", SITE), ("실견적 시세표", url)]), faq_ld(qas)]}
    t1 = "\n".join(f'<tr><td>{esc(t)}</td><td class="r">{s[3]}건</td><td class="r">{man(s[0])}</td><td class="r">{man(s[1])} ~ {man(s[2])}</td></tr>' for t, s in trows)
    t2 = "\n".join(f'<tr><td>{esc(k[0])}</td><td>{k[1]}</td><td class="r">{len(v)}건</td><td class="r">{man(sum(x["total"] for x in v) / len(v))}</td><td class="r">{man(sum(x["total"] / x["py"] for x in v) / len(v))}</td></tr>' for k, v in rrows)
    t3 = "\n".join(f'<tr><td><a href="cases/{f}">{esc(c["region"])} {pyt(c)}</a></td><td>{c["ymd"][:4]}.{c["ymd"][4:6]}</td><td class="r">{len(c["sections"])}</td><td class="r">{man(c["total"])}</td><td class="r">{man(c["total"] / c["py"]) if c.get("py") else "-"}</td></tr>' for c, f in zip(cases, files))
    return head(url, title, desc, ld) + f"""
<body><div class="wrap">
<header><div class="eb">JIPJINI · 실견적 시세표</div><h1>실견적 인테리어 시세표<br>— 실제 견적 {n}건, 줄마다 공개</h1></header>
<nav class="bc"><a href="./">집지니</a> › 실견적 시세표</nav>
<main>
<p>광고용 「평당 얼마」가 아니라 집지니가 고객에게 실제로 보낸 견적서 {n}건을 모아 만든 표입니다.
모든 금액은 자재+인건비(시공총액) 기준 공급가액이며, 새 견적이 생기면 매일 자동으로 갱신됩니다. (마지막 갱신 {TODAY.year}년 {TODAY.month}월 {TODAY.day}일)</p>
{f'<div class="kv"><div>평당 시공비 평균<b>{man(per[0])}</b></div><div>최저 ~ 최고<b>{man(per[1])} ~ {man(per[2])}</b></div><div>표본<b>실견적 {per[3]}건</b></div></div>' if per else ''}

<h2>공종별 평당 금액</h2>
<table><tr><th>공종</th><th class="r">표본</th><th class="r">평균(평당)</th><th class="r">범위(평당)</th></tr>
{t1}</table>

<h2>지역·평형대별 평균</h2>
<table><tr><th>지역</th><th>평형대</th><th class="r">표본</th><th class="r">평균 시공총액</th><th class="r">평당</th></tr>
{t2}</table>

<h2>실견적 전체 목록</h2>
<table><tr><th>견적</th><th>작성</th><th class="r">공종</th><th class="r">시공총액</th><th class="r">평당</th></tr>
{t3}</table>

<h2>자주 묻는 질문</h2>
<div class="faq">{''.join(f'<div class="q">{esc(q)}</div><div class="a">{esc(a)}</div>' for q, a in qas)}</div>

<div class="cta"><div style="font-size:17px;font-weight:600">우리 집은 얼마일까요?</div>
<a href="https://jipjini.com/request.html">무료 견적 신청 (5분)</a><a href="https://jipjini.com/cases/">견적 사례 전체</a></div>
<p class="note">※ 표본이 적은 칸은 참고용입니다. 공사 범위·자재 등급·구조에 따라 실제 금액은 달라집니다. 개인정보는 모두 가렸습니다.</p>
</main></div></body></html>
"""

def put_block(path, start, end, block, anchor_re, before=True):
    p = os.path.join(ROOT, path)
    if not os.path.exists(p): return False
    s = open(p, encoding="utf-8").read()
    full = f"{start}\n{block}\n{end}"
    if start in s:
        s2 = re.sub(re.escape(start) + r".*?" + re.escape(end), lambda m: full, s, flags=re.S)
    else:
        m = re.search(anchor_re, s)
        if not m: return False
        i = m.start() if before else m.end()
        s2 = s[:i] + full + "\n" + s[i:]
    if s2 != s: open(p, "w", encoding="utf-8").write(s2)
    return True

def main():
    if len(sys.argv) > 1:
        data = json.load(open(sys.argv[1], encoding="utf-8"))
    else:
        import time
        data, last = None, ""
        for i in range(4):
            try:
                req = urllib.request.Request(BOT, headers={"User-Agent": "jipjini-site-bot"})
                raw = urllib.request.urlopen(req, timeout=180).read().decode("utf-8")
                data = json.loads(raw); break
            except Exception as e:
                last = f"{type(e).__name__}: {e} / {raw[:300] if 'raw' in dir() else ''}"; time.sleep(20)
        if data is None: print("자료 읽기 실패 — 변경 안 함:", last); return
    if not data.get("ok") or not isinstance(data.get("cases"), list):
        print("자료 없음 — 변경 안 함", str(data)[:200]); return
    cases = [c for c in data["cases"] if c.get("total") and c.get("sections")]
    if not cases: print("공개할 실견적 0건 — 변경 안 함"); return
    for c in cases: c["region"] = norm_region(c["region"])
    # 지역이 아닌 글(예: 「주소드립니다.」처럼 주소 칸에 적은 말)은 공개하지 않는다 (2026-11-09 대표 지시)
    SIDO_OK = ("서울", "경기", "인천", "부산", "대구", "광주", "대전", "울산", "세종", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주", "수도권")
    bad = [c for c in cases if c["region"].split()[0] not in SIDO_OK]
    for c in bad: print("지역 아님 — 제외:", c.get("ymd"), repr(c["region"]), c.get("py"), "평")
    cases = [c for c in cases if c not in bad]
    if not cases: print("공개할 실견적 0건 — 변경 안 함"); return
    # 같은 고객이 다시 접수한 중복(같은 가린 이름·같은 시·7일 안)은 계약 건 > 최근 건 하나만
    keep = []
    for c in sorted(cases, key=lambda c: (not c.get("contracted"), -int(c["ymd"]))):
        d = datetime.datetime.strptime(c["ymd"], "%Y%m%d")
        dup = [k for k in keep if k.get("name") and k["name"] == c.get("name") and k["region"].split()[:2] == c["region"].split()[:2]
               and abs((datetime.datetime.strptime(k["ymd"], "%Y%m%d") - d).days) <= 7]
        if not dup: keep.append(c)
    cases = sorted(keep, key=lambda c: c["ymd"], reverse=True)
    files, used = [], set()
    for c in cases:
        f = slug(c)
        if f in used: f += "-" + c["key"][:4]
        used.add(f); files.append(f + ".html")
    os.makedirs(os.path.join(ROOT, "cases"), exist_ok=True)
    # 쪽 이름 기록(열쇠 → 파일). 이름이 바뀌었거나 빠진 견적의 옛 쪽은 지운다 (자료가 갑자기 반 넘게 줄면 지우지 않음)
    mp = os.path.join(ROOT, "tools", "real_quotes_map.json")
    old = json.load(open(mp, encoding="utf-8")) if os.path.exists(mp) else {}
    new = {c["key"]: f for c, f in zip(cases, files)}
    gone = [f for k, f in old.items() if new.get(k) != f and f not in new.values()]
    import glob
    if not old: gone = [os.path.basename(x) for x in glob.glob(os.path.join(ROOT, "cases", "q-*.html")) if os.path.basename(x) not in new.values()]
    if len(cases) >= len(old) * 0.5:
        for f in gone:
            fp = os.path.join(ROOT, "cases", f)
            if os.path.exists(fp): os.remove(fp)
        sp0 = os.path.join(ROOT, "sitemap.xml"); s0 = open(sp0, encoding="utf-8").read()
        rp0 = os.path.join(ROOT, "rss.xml"); r0 = open(rp0, encoding="utf-8").read()
        for f in gone:
            s0 = re.sub(r"\s*<url><loc>" + re.escape(SITE + "cases/" + f) + r"</loc>.*?</url>", "", s0)
            r0 = re.sub(r"\s*<item>\s*<title>[^<]*</title>\s*<link>" + re.escape(SITE + "cases/" + f) + r"</link>.*?</item>", "", r0, flags=re.S)
        open(sp0, "w", encoding="utf-8").write(s0); open(rp0, "w", encoding="utf-8").write(r0)
    json.dump(new, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    titles = [case_title(c) for c in cases]
    for i, (c, f) in enumerate(zip(cases, files)):
        same = [(files[j], titles[j]) for j in range(len(cases)) if j != i and cases[j]["region"].split()[:2] == c["region"].split()[:2]]
        near = [(files[j], titles[j]) for j in sorted(range(len(cases)), key=lambda j: abs((cases[j]["py"] or 0) - (c["py"] or 0))) if j != i]
        others = []
        for o in same + near:
            if o not in others: others.append(o)
        open(os.path.join(ROOT, "cases", f), "w", encoding="utf-8").write(case_page(c, f, others))
    open(os.path.join(ROOT, "interior-price-table.html"), "w", encoding="utf-8").write(table_page(cases, files))
    # 공개 자료(이미 가린 것): 지역·평형·공종별 통계용 + 외부 공개 자료
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    json.dump({"updated": TODAY.isoformat(), "count": len(cases), "note": "집지니 실견적 공개 자료 — 개인정보 제거, 금액은 공급가액(원)",
               "cases": [dict(c, file="cases/" + f) for c, f in zip(cases, files)]},
              open(os.path.join(ROOT, "data", "real-quotes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # 사례 목록
    lis = "\n".join(f'<li><a href="{f}">{esc(t)}</a></li>' for f, t in zip(files, titles))
    put_block("cases/index.html", "<!--REALQ-START-->", "<!--REALQ-END-->",
              f'<h2 style="font-size:19px;margin:6px 0 8px">실견적 공개 — 실제 고객 견적서 {len(cases)}건</h2>\n<p class="sub" style="margin:0 0 8px">개인정보만 가리고 줄마다 공개합니다. <a href="../interior-price-table.html">실견적 시세표 보기 →</a></p>\n<ul>{lis}</ul>\n<h2 style="font-size:19px;margin:22px 0 8px">평형·공정별 산출 사례</h2>',
              r"<ul>", before=True)
    # 지역 안내 쪽
    for key, (page, label) in {"김포시": REGION_PAGE["김포시"], "인천": REGION_PAGE["인천"]}.items():
        mine = [(f, t) for c, f, t in zip(cases, files, titles) if key in c["region"].split() or (key == "인천" and c["region"].startswith("인천"))]
        if key == "인천": mine += [(f, t) for c, f, t in zip(cases, files, titles) if "강화군" in c["region"] and (f, t) not in mine]
        if not mine: continue
        block = f'<h2>{label} 실견적 공개</h2>\n<ul>' + "".join(f'<li><a href="cases/{f}">{esc(t)}</a></li>' for f, t in mine[:8]) + f'</ul>\n<p><a href="interior-price-table.html">실견적 시세표 전체 보기 →</a></p>\n'
        put_block(page, "<!--REALQ-START-->", "<!--REALQ-END-->", block, r"<h2>진행 방법</h2>", before=True)
    # 사이트 지도
    sp = os.path.join(ROOT, "sitemap.xml"); s = open(sp, encoding="utf-8").read()
    add = ""
    for u, pr in [("interior-price-table.html", "0.9")] + [("cases/" + f, "0.7") for f in files]:
        loc = SITE + u
        if loc in s:
            s = re.sub(r"(<loc>" + re.escape(loc) + r"</loc><lastmod>)[^<]+", lambda m: m.group(1) + TODAY.isoformat(), s) if u == "interior-price-table.html" else s
        else:
            add += f"  <url><loc>{loc}</loc><lastmod>{TODAY.isoformat()}</lastmod><changefreq>monthly</changefreq><priority>{pr}</priority></url>\n"
    s = s.replace("</urlset>", add + "</urlset>")
    open(sp, "w", encoding="utf-8").write(s)
    # 새 글 목록
    rp = os.path.join(ROOT, "rss.xml"); r = open(rp, encoding="utf-8").read(); items = ""
    for c, f, t in zip(cases, files, titles):
        loc = SITE + "cases/" + f
        if loc in r: continue
        d = datetime.datetime.strptime(c["ymd"], "%Y%m%d").date()
        items += f"""  <item>
    <title>{esc(t)}</title>
    <link>{loc}</link>
    <guid>{loc}</guid>
    <pubDate>{rfc(d)}</pubDate>
    <description>{esc(c['region'])} {pyt(c)}실제 견적서 공개 — {len(c['sections'])}개 공종, 시공총액 {won(c['total'])}. 상표·규격·수량·단가 전부 공개.</description>
  </item>
"""
    if SITE + "interior-price-table.html" not in r:
        items += f"""  <item>
    <title>실견적 인테리어 시세표 — 지역·평형·공종별 평균</title>
    <link>{SITE}interior-price-table.html</link>
    <guid>{SITE}interior-price-table.html</guid>
    <pubDate>{rfc(TODAY, 19)}</pubDate>
    <description>집지니 실제 견적서로 만든 인테리어 시세표. 매일 자동 갱신.</description>
  </item>
"""
    if items:
        r = re.sub(r"<lastBuildDate>[^<]+", "<lastBuildDate>" + rfc(TODAY, 19), r)
        r = r.replace("</channel>", items + "</channel>")
        open(rp, "w", encoding="utf-8").write(r)
    print(f"실견적 {len(cases)}건 · 쪽 생성 완료")

if __name__ == "__main__":
    main()
