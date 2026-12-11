#!/usr/bin/env python3
"""지역(시·구)별 아파트 인테리어 비용 쪽 — 검색 유입용.

2026-12-11 대표 「되살리되 그냥 미끼용으로, 잘 안 보이는 곳으로 가고, 메인페이지로 가도록 구성」.
  · 메뉴·첫 화면에는 넣지 않는다. 사이트 지도와 단지 대문 맨 아래 작은 이음으로만 들어온다.
  · 들어온 사람은 큰 단추로 첫 화면(jipjini.com)과 견적 의뢰(request.html)로 보낸다.
    자동으로 넘기기(redirect)나 검색 로봇에게만 다른 내용 보여 주기는 하지 않는다 — 구글이 문지기 쪽으로 보고 사이트 전체를 깎는다.
  · 내용은 그 시·구 아파트들의 실제 숫자(data/apt-costs.json, 단지 대문과 같은 숫자)와 실견적.
  · 강화는 뺀다(대표 지시). 단지가 MIN_APT 곳보다 적은 곳도 뺀다(얇은 쪽).

만드는 것: region/<slug>.html, region/index.html, data/region-map.json(단지 대문이 이을 주소표)
"""
import os, re, json, sys
sys.path.insert(0, os.path.dirname(__file__))
from gen_real_quotes import head, faq_ld, crumb_ld, man, esc, norm_region, SITE, ROOT, TODAY, pyt
from seo_pages import faq_html, FOOT_NOTE, write, med

YEAR = TODAY.year
MIN_APT = 10
SKIP = ("강화",)

# 경기 「용인수지구」처럼 시와 구가 붙어 있는 이름 → (시, 구)
SPLIT_CITY = {"용인": ["수지", "기흥", "처인"], "성남": ["분당", "수정", "중원"], "수원": ["권선", "영통", "장안", "팔달"],
              "고양": ["덕양", "일산서", "일산동"], "안양": ["동안", "만안"], "안산": ["단원", "상록"],
              "부천": ["소사", "원미", "오정"], "화성": ["동탄", "병점", "만세", "효행"]}
ROM = {"서울": "seoul", "경기": "gg", "인천": "incheon",
       "강남": "gangnam", "강동": "gangdong", "강북": "gangbuk", "강서": "gangseo", "관악": "gwanak", "광진": "gwangjin", "구로": "guro",
       "금천": "geumcheon", "노원": "nowon", "도봉": "dobong", "동대문": "dongdaemun", "동작": "dongjak", "마포": "mapo", "서대문": "seodaemun",
       "서초": "seocho", "성동": "seongdong", "성북": "seongbuk", "송파": "songpa", "양천": "yangcheon", "영등포": "yeongdeungpo", "용산": "yongsan",
       "은평": "eunpyeong", "종로": "jongno", "중": "junggu", "중랑": "jungnang",
       "연수": "yeonsu", "부평": "bupyeong", "남동": "namdong", "계양": "gyeyang", "미추홀": "michuhol", "서해": "seogu", "검단": "geomdan",
       "영종": "yeongjong", "제물포": "jemulpo",
       "평택": "pyeongtaek", "남양주": "namyangju", "시흥": "siheung", "의정부": "uijeongbu", "파주": "paju", "김포": "gimpo", "하남": "hanam",
       "광주": "gwangju", "오산": "osan", "양주": "yangju", "구리": "guri", "광명": "gwangmyeong", "의왕": "uiwang", "이천": "icheon",
       "군포": "gunpo", "안성": "anseong", "동두천": "dongducheon", "포천": "pocheon", "여주": "yeoju", "양평": "yangpyeong", "과천": "gwacheon",
       "가평": "gapyeong", "연천": "yeoncheon",
       "용인": "yongin", "수지": "suji", "기흥": "giheung", "처인": "cheoin", "성남": "seongnam", "분당": "bundang", "수정": "sujeong", "중원": "jungwon",
       "수원": "suwon", "권선": "gwonseon", "영통": "yeongtong", "장안": "jangan", "팔달": "paldal", "고양": "goyang", "덕양": "deogyang",
       "일산서": "ilsanseo", "일산동": "ilsandong", "안양": "anyang", "동안": "dongan", "만안": "manan", "안산": "ansan", "단원": "danwon",
       "상록": "sangnok", "부천": "bucheon", "소사": "sosa", "원미": "wonmi", "오정": "ojeong", "화성": "hwaseong", "동탄": "dongtan",
       "병점": "byeongjeom", "만세": "manse", "효행": "hyohaeng"}
OLD_NAME = {"서해": "서구"}   # 2026 인천 행정구역 개편 — 옛 이름도 함께 적어 둔다


def parse(key):
    """「경기 용인수지구」 → (sido, city, gu, label, slug). city 는 시 단위(용인), gu 는 구 단위(수지) 또는 None."""
    t = key.split()
    if len(t) < 2: return None
    sido, b = t[0], t[1]
    base = re.sub(r"(시|군|구)$", "", b)
    for city, gus in SPLIT_CITY.items():
        if sido == "경기" and base.startswith(city) and base[len(city):] in gus:
            gu = base[len(city):]
            return sido, city, gu, f"{city}시 {gu}구", f"gg-{ROM[city]}-{ROM[gu]}"
    if base not in ROM: return None
    old = OLD_NAME.get(base)
    label = (f"{sido} " if sido != "경기" else "") + b + (f"(옛 {old})" if old else "")
    return sido, base, None, label, f"{ROM[sido]}-{ROM[base]}"


def load():
    p = os.path.join(ROOT, "data", "apt-costs.json")
    if not os.path.exists(p): return []
    return json.load(open(p, encoding="utf-8")).get("목록", [])


def load_cases():
    p = os.path.join(ROOT, "data", "real-quotes.json")
    if not os.path.exists(p): return []
    out = []
    for c in json.load(open(p, encoding="utf-8")).get("cases", []):
        c = dict(c); c["region"] = norm_region(c["region"]); out.append(c)
    return out


def case_hit(c, sido, city, gu):
    t = c["region"].split()
    if not t or t[0] != sido or len(t) < 2: return False
    names = {city, OLD_NAME.get(city, city)}
    if re.sub(r"(시|군|구)$", "", t[1]) not in names: return False
    if gu and len(t) > 2 and re.sub(r"구$", "", t[2]) != gu: return False
    return True


BTN = ('<div class="go"><a class="b1" href="https://jipjini.com/request.html">{a}</a>'
       '<a class="b2" href="https://jipjini.com/">{b}</a></div>')
STYLE = ('<style>.go{display:flex;flex-wrap:wrap;gap:10px;margin:18px 0}.go a{flex:1 1 220px;text-align:center;padding:16px 14px;border-radius:10px;'
         'font-weight:700;font-size:17px;text-decoration:none}.go .b1{background:#2A2A2A;color:#F5F1E8}.go .b2{background:#fff;color:#2A2A2A;border:2px solid #2A2A2A}</style>')


def band(py):
    return "20평 미만" if py < 20 else f"{py // 10 * 10}평대" if py < 50 else "50평 이상"


def body_for(label, rows, cases, sub_links):
    apts = {}
    for r in rows: apts.setdefault(r["단지번호"], []).append(r)
    n_apt = len(apts)
    per = med([r["올수리기본"] / float(r["공급평"]) for r in rows if r.get("공급평")])
    p30 = [r["올수리기본"] for r in rows if 30 <= float(r.get("공급평") or 0) < 40]
    bands = {}
    for r in rows:
        try: bands.setdefault(band(int(round(float(r["공급평"])))), []).append(r)
        except Exception: pass
    order = ["20평 미만", "20평대", "30평대", "40평대", "50평 이상"]
    btr = "".join(f'<tr><td>{b}</td><td class="r">{len(bands[b]):,}</td><td class="r">{man(med([r["올수리기본"] for r in bands[b]]))}</td>'
                  f'<td class="r">{man(med([r.get("샷시포함") or 0 for r in bands[b]]))}</td></tr>' for b in order if b in bands)
    top = sorted(apts.values(), key=lambda rs: -(rs[0].get("세대") or 0))[:20]
    def rng(rs):
        v = sorted(r["올수리기본"] for r in rs); return man(v[0]) if v[0] == v[-1] else f"{man(v[0])} ~ {man(v[-1])}"
    atr = "".join(f'<tr><td><a href="../apt/{esc(rs[0]["단지번호"])}/">{esc(rs[0]["단지"])}</a><br><span style="color:#6B6B6B;font-size:12px">'
                  f'{esc((rs[0].get("지역") or "").split(" ")[-1])}{(" · " + str(rs[0]["사용승인"]) + "년") if rs[0].get("사용승인") else ""}'
                  f'{(" · " + format(rs[0]["세대"], ",") + "세대") if rs[0].get("세대") else ""}</span></td><td class="r">{len(rs)}개</td><td class="r">{rng(rs)}</td></tr>'
                  for rs in top)
    ctr = "".join(f'<li><a href="../{esc(c["file"])}">{esc(c["region"])} {pyt(c)}실견적 {man(c["total"])}</a></li>' for c in cases[:6] if c.get("file"))
    kv = (f'<div class="kv"><div>집지니 도면 있는 단지<b>{n_apt:,}곳</b></div>'
          + (f'<div>30평대 올수리 가운데값<b>{man(med(p30))}</b></div>' if p30 else '')
          + (f'<div>평당 올수리 가운데값<b>{man(per)}</b></div>' if per else '') + '</div>')
    html = f"""{STYLE}
<p>{esc(label)} 아파트 {n_apt:,}곳의 평형별 올수리 예상 공사비를 집지니 도면과 단가표로 계산했습니다(샷시 제외 기본, 부가세 별도). 우리 집 금액은 의뢰서 한 장이면 무료로 줄마다 적어 드립니다.</p>
{BTN.format(a="우리 집 무료 견적 받기", b="집지니 처음 보기")}
{kv}
<h2>{esc(label)} 평형대별 올수리 비용</h2>
<table><tr><th>평형대</th><th class="r">평형 수</th><th class="r">올수리 기본</th><th class="r">샷시 포함</th></tr>{btr}</table>
<p>같은 평형이어도 연식·구조·공사 범위에 따라 금액이 크게 달라집니다. 집지니는 자재상·기술자와 직거래해 자재·인건비에 마진을 붙이지 않습니다.</p>
{BTN.format(a="이 금액으로 견적 받아 보기", b="집지니가 어떻게 싼지 보기")}
<h2>{esc(label)} 세대 많은 단지 {len(top)}곳</h2>
<table><tr><th>단지</th><th class="r">평형</th><th class="r">올수리 기본</th></tr>{atr}</table>
{('<h2>' + esc(label) + ' 실제로 보낸 견적서</h2><ul class="rel">' + ctr + '</ul>') if ctr else ''}
{('<h2>구별로 보기</h2><ul class="rel">' + sub_links + '</ul>') if sub_links else ''}
"""
    return html, n_apt, per, (med(p30) if p30 else 0)


def page(url, title, desc, ld, h1, here, body):
    return head(url, title, desc, {"@context": "https://schema.org", "@graph": ld}) + f"""
<body><div class="wrap">
<header><div class="eb">JIPJINI · 지역별 아파트 공사비</div><h1>{h1}</h1></header>
<nav class="bc"><a href="../">집지니</a> › <a href="./">지역별 비용</a> › {here}</nav>
<main>
{body}
</main></div></body></html>
"""


def make(label, slug, rows, cases, sub_links=""):
    url = f"{SITE}region/{slug}.html"
    body, n_apt, per, p30 = body_for(label, rows, cases, sub_links)
    head_amt = f"30평대 올수리 약 {man(p30)}" if p30 else f"평당 약 {man(per)}"
    title = f"{label} 아파트 인테리어 비용 ({YEAR}) — {head_amt} · 단지 {n_apt:,}곳 기준 · 집지니"
    desc = (f"{label} 아파트 {n_apt:,}곳의 평형별 올수리 인테리어 예상 공사비. " + (f"30평대 가운데값 {man(p30)}, " if p30 else "")
            + (f"평당 {man(per)}. " if per else "") + "단지별 금액과 실제 견적서, 무료 견적 5분.")
    qas = [(f"{label} 아파트 30평대 올수리 비용은 얼마인가요?",
            f"집지니가 계산한 {label} 30평대 아파트 올수리 기본 공사비 가운데값은 {man(p30)}입니다(샷시 제외, 부가세 별도). 연식과 공사 범위에 따라 달라지니 의뢰서로 우리 집 금액을 받아 보세요." if p30 else
            "평형과 공사 범위에 따라 다릅니다. 의뢰서를 보내 주시면 무료로 줄마다 적힌 견적서를 드립니다."),
           (f"{label}도 시공하나요?", "네. 집지니는 수도권 전역을 같은 단가표로 코디합니다. 지역에 따른 추가 요금이 없습니다."),
           ("일반 업체보다 얼마나 싼가요?", "자재상·기술자 직거래라 자재·인건비 마진이 0원이고 정찰제 코디비만 더해집니다. 같은 범위 턴키보다 보통 20~30% 낮습니다.")]
    ld = [crumb_ld([("집지니", SITE), ("지역별 비용", SITE + "region/"), (label, url)]), faq_ld(qas)]
    full = body + faq_html(qas) + BTN.format(a="무료 견적 신청 (5분)", b="집지니 첫 화면으로") + FOOT_NOTE
    write(f"region/{slug}.html", page(url, title, desc, ld, f"{esc(label)} 아파트 인테리어 비용<br>— {head_amt}", esc(label), full))
    return n_apt


def main():
    rows = [r for r in load() if r.get("올수리기본")]
    if not rows: print("아파트 공사비 자료 없음 — 변경 안 함"); return
    cases = load_cases()
    groups = {}
    for r in rows:
        key = " ".join((r.get("지역") or "").split()[:2])
        if any(s in key for s in SKIP): continue
        groups.setdefault(key, []).append(r)
    made, rmap, cities = [], {}, {}
    for key, rs in groups.items():
        p = parse(key)
        if not p: continue
        sido, city, gu, label, slug = p
        if len({r["단지번호"] for r in rs}) < MIN_APT: continue
        cs = sorted([c for c in cases if case_hit(c, sido, city, gu)], key=lambda c: c.get("ymd", ""), reverse=True)
        n = make(label, slug, rs, cs)
        made.append((sido, label, slug, n)); rmap[key] = {"slug": slug, "label": label}
        if gu: cities.setdefault(city, []).append((label, slug, rs))
    for city, parts in cities.items():
        rs = [r for _, _, x in parts for r in x]
        cs = sorted([c for c in cases if case_hit(c, "경기", city, None)], key=lambda c: c.get("ymd", ""), reverse=True)
        subs = "".join(f'<li><a href="{s}.html">{esc(l)} 아파트 인테리어 비용</a></li>' for l, s, _ in sorted(parts))
        slug = f"gg-{ROM[city]}"
        n = make(f"{city}시", slug, rs, cs, subs)
        made.append(("경기", f"{city}시", slug, n))
    # 묶음 쪽 — 사이트 지도로만 들어온다
    made.sort(key=lambda x: (["서울", "경기", "인천"].index(x[0]) if x[0] in ("서울", "경기", "인천") else 9, x[1]))
    secs = ""
    for sido in ("서울", "경기", "인천"):
        lis = "".join(f'<li><a href="{s}.html">{esc(l)}</a> <span style="color:#6B6B6B;font-size:13px">단지 {n:,}곳</span></li>' for sd, l, s, n in made if sd == sido)
        if lis: secs += f"<h2>{sido}</h2><ul class=\"rel\">{lis}</ul>"
    url = SITE + "region/"
    qas = [("지역마다 인테리어 비용이 다른가요?", "집지니는 수도권 전역에 같은 단가표를 적용합니다. 지역별 차이는 단지 연식·평형 분포·공사 범위에서 나옵니다.")]
    body = (STYLE + f"<p>서울·경기·인천 {len(made)}개 지역의 아파트 인테리어 예상 공사비를 집지니 도면이 있는 단지 기준으로 모았습니다.</p>"
            + BTN.format(a="우리 집 무료 견적 받기", b="집지니 처음 보기") + secs + faq_html(qas) + FOOT_NOTE)
    write("region/index.html", (head(url, f"지역별 아파트 인테리어 비용 ({YEAR}) — 서울·경기·인천 {len(made)}개 시·구 · 집지니",
                                     f"서울·경기·인천 {len(made)}개 시·구 아파트 올수리 인테리어 예상 공사비. 단지별 금액과 무료 견적.",
                                     {"@context": "https://schema.org", "@graph": [crumb_ld([("집지니", SITE), ("지역별 비용", url)]), faq_ld(qas)]})
                                + f'\n<body><div class="wrap">\n<header><div class="eb">JIPJINI · 지역별 아파트 공사비</div><h1>지역별 아파트 인테리어 비용</h1></header>\n'
                                  f'<nav class="bc"><a href="../">집지니</a> › 지역별 비용</nav>\n<main>\n{body}\n</main></div></body></html>\n'))
    # 지난 쪽 가운데 이번에 안 만든 것은 지운다(강화 등) — region/ 은 이 도구만 쓴다
    keep = {s for _, _, s, _ in made} | {"index"}
    rd = os.path.join(ROOT, "region")
    for f in os.listdir(rd):
        if f.endswith(".html") and f[:-5] not in keep: os.remove(os.path.join(rd, f))
    json.dump(rmap, open(os.path.join(ROOT, "data", "region-map.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"지역 쪽 {len(made)}개 (구 단위 {len(rmap)} · 시 묶음 {len(cities)})")


if __name__ == "__main__":
    main()
