#!/usr/bin/env python3
"""집지니 마케팅 팀 ⓪ 트렌드 수집기 — 매주 기획 전에 돈다(깃허브 작업 「마케팅 트렌드 모으기」, 토요일 08:10).
2026-12-11 대표 지시: 「콘텐츠 제작 시에는 요즘 트렌드를 항상 검색하고, 이슈, 그리고 연관검색어로 상승하는
관련 분야, 그런 것들을 종합적으로 판단해서 콘텐츠를 작성할 수 있도록 구성하자.」
조사 기록: mk/research/2026-12-11-트렌드-조사.md

쓰는 자료(모두 무료·공식 공개 경로만. 비공식 자동완성 긁기·pytrends 류 비공식 수집은 쓰지 않는다):
 ① 네이버 데이터랩 검색어 트렌드 공식 API — 분야별 검색어의 지난주 대 앞 4주 평균(상승률)   [열쇠 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET]
 ② 네이버 검색 공식 API(뉴스) — 분야별 이번 주 뉴스 제목 → 함께 나온 낱말(연관어) → ①로 연관어 상승률   [같은 열쇠]
 ③ 구글 트렌드 「지금 뜨는 검색어」 공개 피드(RSS, 한국) — 급상승 검색어와 붙은 뉴스
 ④ 구글 뉴스 공개 피드(RSS) — 분야별 최근 7일 이슈 뉴스(열쇠 없이도 이슈는 모인다)
 ⑤ 밈·신조어: 이미 쌓아 둔 mk/trends.json(밈 데이터베이스)을 그대로 읽는다 — 여기서 새로 조사하지 않는다.
 ⑥ 일반 인기 검색어(2026-12-11 대표 「분위기 환기용 멘트를 … 인기 검색어를 섞어 화두로 선두에 던진 다음」) — 집 분야와 무관한
    수능·드라마·영화·스포츠·날씨·명절 등. 열쇠 없는 공개 경로: 구글 트렌드 급상승 피드 · 시그널 실시간 검색어 · 네이트 실시간 이슈 키워드 ·
    줌 이슈 검색어 · 네이버 뉴스 많이 본 뉴스(제목만, 화두 맥락용). 금지 목록·인물 거름은 tools/mk/hwangi.py.
    → mk/trends/hot/<수집일>.json(시점성이 짧아 수집일을 같이 저장) + 주간 파일 「일반인기」 칸.
쓰임: python3 tools/mk/trends.py [--week 2026-W52]  → mk/trends/<주>.json (주 = 다음 월요일이 속한 주)
      python3 tools/mk/trends.py --hot              → 일반 인기 검색어만(수요일 추가 수집, 1분 안)
열쇠가 없거나 막힌 출처는 「출처상태」에 이유를 적고 나머지로 만든다(작업이 멈추지 않음)."""
import json, os, re, sys, time, datetime, urllib.request, urllib.parse, collections, xml.etree.ElementTree as ET, pathlib, html

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import hwangi as HW  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
KST = datetime.timezone(datetime.timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (compatible; jipjini-trends/1.0)"}

# 분야와 씨앗 검색어 — 씨앗은 첫 번째가 대표어. 데이터랩 한 번에 5묶음까지라 5개씩 끊어 묻는다.
FIELDS = {
    "인테리어": ["인테리어", "아파트 인테리어", "셀프 인테리어", "욕실 리모델링", "샷시 교체", "인테리어 견적", "도배", "싱크대 교체", "입주 청소"],
    "아파트": ["아파트", "아파트 시세", "재건축", "리모델링 아파트", "아파트 하자", "입주 박람회"],
    "관리비": ["관리비", "아파트 관리비", "관리비 조회", "난방비", "장기수선충당금", "관리비 고지서"],
    "누수": ["아파트 누수", "누수", "아랫집 누수", "누수 탐지", "일상생활배상책임", "결로", "동파"],
    "이사": ["포장 이사", "이사 비용", "이사 청소", "전입 신고", "손 없는 날"],   # 「이사」 하나로 뉴스를 찾으면 회사 이사회 기사만 나와(12-11 첫 실행) 뺐다
    "청약": ["청약", "청약홈", "무순위 청약", "줍줍", "특별공급", "청약 통장"],
    "부동산": ["부동산", "전세", "월세", "아파트 매매", "경매", "주택담보대출"],
    "생활비": ["생활비", "전기 요금", "가스 요금", "난방비 절약", "고정비", "가계부"],
}
# 연관어 뽑을 때 버리는 말(기사 상투어·기관명 꼬리 등)
STOP = set("""주째 계속 오르는 확인한다 한곳에서 줄여 확보 전략 시세 소진율 대상 결과 이유 모습 마련 계획 운영 관계자 업계 시장의 기업 제품 출시 판매 선정 수상 대상 우수상 공모전 개최 체결 협약
기자 뉴스 오늘 내일 어제 올해 지난해 이번 지난 최근 관련 위해 통해 대한 대해 가운데 이후 이전 경우 때문 정도 이상 이하 사진 제공 단독 종합 속보
지역 서울 경기 인천 부산 대구 광주 대전 울산 세종 전국 정부 국토부 국토교통부 시장 대표 회장 사업 시행 추진 발표 공개 확대 강화 지원 개최 진행 예정 가능 방안 대책 문제
있다 없다 한다 했다 된다 됐다 위한 하는 있는 없는 같은 많은 모든 그리고 하지만 그러나 또한 이날 이에 당시 현재 오전 오후 만원 억원 천원 퍼센트 기준 전년 대비 증가 감소 상승 하락""".split())
# 2026-12-11 추천에 「따르면」(기사 상투어)·「부담」(뜻 없는 일반 명사)이 섞였다 — 상투어·일반 명사를 더 막는다
STOP |= set("""따르면 밝혔다 밝혔 밝힌 전했다 말했다 설명했다 강조했다 덧붙였다 나타났다 알려졌다 보인다 보였다 예상된다 전망된다 꼽힌다
대해 대한 관련 관해 관한 지난 이번 오는 다음 해당 각각 일부 전체 주요 다양 새로운 최대 최고 최저 가장 함께 다시 모두 무엇 어떻게 얼마나 이른바
부담 평균 수준 상황 영향 효과 분석 조사 비중 규모 전망 우려 기대 필요 사실 내용 부분 방식 정보 사례 분야 효과적 실제 기간 시기 하루 이틀 주간 연간 월간
열린 따른 위한 통한 의한 오른 내린 이른 나선 나온 들어 받은 맞아 앞두고 앞둔 가진 같은""".split())
# 조사·어미가 붙은 꼴(동사·형용사 활용) — 명사가 아니므로 연관어에서 뺀다
VERBISH = re.compile(r"(르면|하면|되면|으면|라면|다면|이면|하며|되며|으며|했다|한다|된다|됐다|였다|었다|았다|겠다|밝혀|밝혔|했고|하고|되고|하는|되는|하던|되던|위한|열린|오른|내린|따른|대한|관한|통한|의한|하게|하여|되어|해서|지만|도록|려는|려고|이라|라는|다는|한다는|된다는|했던|됐던|하기|되기|했으며|이며)$")
# 숟가락 얹지 않는 이슈(재난·사망·정치·범죄) — 「전체 급상승」에서 표시만 하고 추천에는 넣지 않는다
TABOO = re.compile(r"사망|숨져|숨진|참사|추락|화재|폭발|살인|사고|피해자|실종|부고|별세|대통령|국회|의원|선거|탄핵|여당|야당|민주당|국민의힘|검찰|구속|기소|재판|전쟁|북한|테러")


def fetch(url, data=None, headers=None, timeout=20):
    req = urllib.request.Request(url, data=data, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_exact(url, data=None, headers=None, timeout=20):
    """헤더 이름 대소문자를 그대로 보낸다. urllib 은 「X-NCP-APIGW-API-KEY-ID」를 「X-ncp-apigw-api-key-id」로 바꿔 보내는데,
    2026-12-11 허브가 이를 「Authentication information are missing」(열쇠 없음)으로 거절 — http.client 로 직접 보낸다."""
    import http.client
    u = urllib.parse.urlsplit(url)
    c = http.client.HTTPSConnection(u.netloc, timeout=timeout)
    try:
        c.request("POST" if data is not None else "GET", u.path + ("?" + u.query if u.query else ""), body=data, headers={**UA, **(headers or {})})
        r = c.getresponse(); raw = r.read()
        if r.status >= 400:
            raise urllib.error.HTTPError(url, r.status, r.reason, r.headers, __import__("io").BytesIO(raw))
        return raw
    finally:
        c.close()


def naver_keys():
    i, s = os.environ.get("NAVER_CLIENT_ID", "").strip(), os.environ.get("NAVER_CLIENT_SECRET", "").strip()
    return (i, s) if i and s else None


def naver_call(path_hub, path_openapi, body=None, qs=""):
    """네이버 검색·데이터랩은 「네이버 API 허브」(네이버 클라우드)로 옮겨졌다 — 허브를 먼저 부르고, 개발자센터(openapi.naver.com)는 예비.
    허브 공식 문서: 공통 주소 naverapihub.apigw.ntruss.com, 헤더 X-NCP-APIGW-API-KEY-ID / X-NCP-APIGW-API-KEY,
    검색어 트렌드 POST /search-trend/v1/search(본문 json), 뉴스 GET /search/v1/news. 내용 형식(Content-Type)은 POST 에만.
    실패하면 오류 본문(errorCode·message)까지 남겨 헤더 문제인지 구독 문제인지 가른다(열쇠 값은 남기지 않음)."""
    k = naver_keys()
    if not k: raise RuntimeError("열쇠 없음(깃허브 비밀값 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET)")
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    ct = {"Content-Type": "application/json"} if data else {}
    errs = []
    for url, hd in ((f"https://naverapihub.apigw.ntruss.com{path_hub}{qs}", {"X-NCP-APIGW-API-KEY-ID": k[0], "X-NCP-APIGW-API-KEY": k[1]}),
                    (f"https://openapi.naver.com{path_openapi}{qs}", {"X-Naver-Client-Id": k[0], "X-Naver-Client-Secret": k[1]})):
        try:
            return json.loads(fetch_exact(url, data, {**hd, **ct}))
        except urllib.error.HTTPError as e:
            try: detail = re.sub(r"\s+", " ", e.read().decode("utf-8", "replace"))[:160]
            except Exception: detail = ""  # noqa: BLE001,E701
            for v in k: detail = detail.replace(v, "***")
            errs.append(f"{url.split('/')[2]} {e.code} {detail}")
        except Exception as e:  # noqa: BLE001
            errs.append(f"{url.split('/')[2]} {str(e)[:60]}")
    # 허브가 거절하면 아이디·비밀이 뒤바뀌어 저장됐는지 한 번 더 본다(되면 그대로 씀)
    try:
        return json.loads(fetch_exact(f"https://naverapihub.apigw.ntruss.com{path_hub}{qs}", data, {"X-NCP-APIGW-API-KEY-ID": k[1], "X-NCP-APIGW-API-KEY": k[0], **ct}))
    except urllib.error.HTTPError as e:
        errs.append(f"허브(아이디·비밀 바꿔) {e.code}")
    except Exception:  # noqa: BLE001
        pass
    shape = lambda v: f"{len(v)}자{'' if re.fullmatch(r'[A-Za-z0-9_-]+', v) else '(영숫자 외 문자 있음)'}"
    errs.append(f"열쇠 모양 아이디 {shape(k[0])}·비밀 {shape(k[1])}")
    raise RuntimeError(" / ".join(errs))


def datalab_growth(words, end):
    """검색어마다 지난주 값·앞 4주 평균·상승률(%). 한 번에 5개, 같은 호출 안에서만 비교되므로 상승률만 쓴다."""
    out = {}
    start = end - datetime.timedelta(weeks=9)
    for i in range(0, len(words), 5):
        chunk = words[i:i + 5]
        body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "timeUnit": "week",
                "keywordGroups": [{"groupName": w, "keywords": [w, w.replace(" ", "")] if " " in w else [w]} for w in chunk]}
        j = naver_call("/search-trend/v1/search", "/v1/datalab/search", body)
        for r in j.get("results", []):
            v = [d["ratio"] for d in r.get("data", [])]
            if len(v) < 3: continue
            last, prev = v[-1], v[-5:-1] if len(v) >= 5 else v[:-1]
            avg = sum(prev) / len(prev) if prev else 0
            out[r["title"]] = {"말": r["title"], "지난주": round(last, 1), "앞4주평균": round(avg, 1),
                              "상승률": round((last / avg - 1) * 100) if avg > 0 else None}
    return out


def naver_news(q, n=50):
    j = naver_call("/search/v1/news", "/v1/search/news.json", qs="?" + urllib.parse.urlencode({"query": q, "display": n, "sort": "date", "format": "json"}))
    clean = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s or ""))
    return [{"제목": clean(x.get("title")), "요약": clean(x.get("description")), "날짜": x.get("pubDate", ""), "주소": x.get("originallink") or x.get("link")} for x in j.get("items", [])]


def google_news(q, n=8):
    """구글 뉴스 공개 피드. 2026-12-11 첫 실행에서 연달아 부르다 429(너무 잦음) — 부를 때마다 3초 쉬고, 429 면 20초 뒤 한 번 더."""
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:7d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
    time.sleep(3)
    try: raw = fetch(url)
    except urllib.error.HTTPError as e:
        if e.code != 429: raise
        time.sleep(20); raw = fetch(url)
    root = ET.fromstring(raw)
    out = []
    for it in root.iter("item"):
        src = it.find("source")
        t = it.findtext("title", "")
        if src is not None and src.text and t.endswith(" - " + src.text): t = t[: -len(src.text) - 3]   # 제목 끝 「 - 언론사」 떼기(연관어에 언론사 이름이 끼던 것)
        out.append({"제목": t, "출처": src.text if src is not None else "", "날짜": it.findtext("pubDate", ""), "주소": it.findtext("link", "")})
        if len(out) >= n: break
    return out


def google_trending():
    """구글 트렌드 「지금 뜨는 검색어」 공개 피드(한국). 항목마다 검색량 대략치와 붙은 뉴스."""
    root = ET.fromstring(fetch("https://trends.google.com/trending/rss?geo=KR"))
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for it in root.iter("item"):
        news = [{"제목": n.findtext("ht:news_item_title", "", ns), "출처": n.findtext("ht:news_item_source", "", ns), "주소": n.findtext("ht:news_item_url", "", ns)}
                for n in it.findall("ht:news_item", ns)]
        out.append({"말": it.findtext("title", ""), "검색량": it.findtext("ht:approx_traffic", "", ns), "날짜": it.findtext("pubDate", ""), "뉴스": news[:2]})
    return out


JOSA = re.compile(r"(으로|에서|에게|까지|부터|보다|처럼|이다|했다|한다|된다|의|은|는|이|가|을|를|에|로|도|와|과|만)$")
MEDIA = re.compile(r"(일보|신문|뉴스|방송|경제|타임즈|타임스|투데이|데일리|저널|미디어|인포맥스|포스트|헤럴드|통신|매거진|스트레이트)$")


def tokens(text):
    """2~6자 한글 낱말 — 조사 떼고, 언론사 이름·상투어 빼기"""
    out = []
    for w in re.findall(r"[가-힣]{2,8}", re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", text)):
        w = JOSA.sub("", w) if len(w) > 2 else w
        if 2 <= len(w) <= 6 and w not in STOP and not MEDIA.search(w) and not VERBISH.search(w): out.append(w)
    return out


SENT = re.compile(r"(?<=[.!?…])\s+|[\n|…]+|\s[-–—]\s")


def anchors(seeds):
    """분야 씨앗어 — 붙여 쓴 꼴까지. 「포장 이사」는 「포장이사」도 본다(「포장」 하나로는 포장재·수출 기사가 걸린다)."""
    a = set()
    for s in seeds:
        a.add(s); a.add(s.replace(" ", ""))
    return a


def related_words(field, seeds, items, k=10):
    """연관어 = 분야 씨앗어와 「같은 문장」 안에 함께 나온 명사만. 같은 기사라도 다른 문장(다른 화제)에 나온 말은 연관어가 아니다.
    2026-12-11 「포장 이사」 뉴스에서 포장재 수출 기사의 「수출」「무역」이 연관어로 올라온 일을 막는다."""
    seed_parts = set(t for s in seeds for t in s.split()) | {v[0] for v in FIELDS.values()}   # 다른 분야 대표어(아파트·부동산 등)는 연관어로 치지 않음
    anc = anchors(seeds)
    c = collections.Counter()
    for x in items:
        seen = set()
        for sent in SENT.split(x["제목"] + " . " + x.get("요약", "")):
            if not any(a in sent for a in anc): continue   # 씨앗어가 없는 문장은 보지 않는다
            seen.update(tokens(sent))
        c.update(w for w in seen if w not in seed_parts and not any(w in s or s in w for s in seed_parts))
    return [{"말": w, "기사수": n, "근거": "씨앗어와 같은 문장"} for w, n in c.most_common(k) if n >= 3]   # 기사 3건 이상에서 같은 문장에 나온 것만


def rel_score(r):
    """연관어 추천 점수 — 근거(같은 문장 동시 출현)가 있는 말만 들어온다. 데이터랩 상승률이 오르는 말을 앞에, 내리는 말은 상승분 없이."""
    s = r.get("상승률")
    up = s is not None and s > 0
    return r["기사수"] * 2 + (min(s, 300) if up else 0) + (20 if up else 0)


# ── ⑥ 일반 인기 검색어 ─────────────────────────────────
def _txt(raw):
    for enc in ("utf-8", "euc-kr", "cp949"):
        try: return raw.decode(enc)
        except UnicodeDecodeError: pass
    return raw.decode("utf-8", "replace")


def hot_signal():
    """시그널(signal.bz) — 네이버 앱 기반 실시간 검색어를 다시 보여 주는 공개 누리집. 공개 주소가 돌려주는 순위 목록."""
    j = json.loads(_txt(fetch("https://api.signal.bz/news/realtime", headers={"Referer": "https://www.signal.bz/"})))
    rows = j.get("top10") or j.get("data") or j.get("list") or (j if isinstance(j, list) else [])
    return [str(r.get("keyword") or r.get("word") or r.get("title") or "").strip() for r in rows if isinstance(r, dict)]


def hot_nate():
    """네이트 첫 화면 「실시간 이슈 키워드」 자료(자바스크립트 배열, euc-kr). 칸 [순위, 검색어, …]."""
    t = _txt(fetch("https://www.nate.com/js/data/jsonLiveKeywordDataV1.js?v=" + str(int(time.time())), headers={"Referer": "https://www.nate.com/"}))
    try:
        rows = json.loads(t[t.index("["): t.rindex("]") + 1])
        return [str(r[1]).strip() for r in rows if isinstance(r, list) and len(r) > 1]
    except (ValueError, json.JSONDecodeError):
        return re.findall(r'\[\s*"\d+"\s*,\s*"([^"]+)"', t)


def hot_zum():
    """줌 첫 화면 「이슈 검색어」 — 쪽 안에 박힌 자료에서 검색어만 뽑는다(모양이 바뀌면 0개 → 출처상태에 남음)."""
    t = _txt(fetch("https://zum.com/"))
    words = re.findall(r'"(?:issueKeyword|keyword|word)"\s*:\s*"([^"]{2,30})"', t)
    return list(dict.fromkeys(w for w in words if re.search(r"[가-힣A-Za-z0-9]", w)))[:20]


def hot_naver_news():
    """네이버 뉴스 「많이 본 뉴스」 언론사별 상위 제목(화두 맥락용, 검색어 아님)"""
    t = _txt(fetch("https://news.naver.com/main/ranking/popularDay.naver"))
    return [html.unescape(x).strip() for x in re.findall(r'class="list_title[^"]*"[^>]*>([^<]{6,120})<', t)][:60]


def collect_hot(gt=None):
    """일반 인기 검색어 — 출처마다 순위 점수(1위 10점 … 10위 1점)를 더해 묶는다. 실패한 출처는 「출처상태」에 이유만 남긴다."""
    now = datetime.datetime.now(KST)
    status, pool = {}, collections.OrderedDict()
    def add(src, words, news=None):
        for r, w in enumerate(words[:20]):
            w = re.sub(r"\s+", " ", w).strip()
            if not w: continue
            k = HW.norm(w)
            e = pool.setdefault(k, {"말": w, "점수": 0, "출처": [], "뉴스": []})
            e["점수"] += max(1, 10 - r); e["출처"].append(f"{src} {r + 1}위")
            if news and news.get(w): e["뉴스"] = (e["뉴스"] + news[w])[:3]
    if gt is None:
        try: gt = google_trending()
        except Exception as e:  # noqa: BLE001
            gt = []; status["구글 트렌드 급상승"] = f"실패 {str(e)[:80]}"
    if gt:
        status["구글 트렌드 급상승"] = f"ok {len(gt)}개"
        add("구글", [t["말"] for t in gt], {t["말"]: [{"제목": n["제목"], "출처": n["출처"]} for n in t["뉴스"]] for t in gt})
    for name, fn in (("시그널 실시간 검색어", hot_signal), ("네이트 실시간 이슈", hot_nate), ("줌 이슈 검색어", hot_zum)):
        try:
            ws = [w for w in fn() if w]
            status[name] = f"ok {len(ws)}개" if ws else "0개(쪽 모양이 바뀌었을 수 있음)"
            add(name.split()[0], ws)
        except Exception as e:  # noqa: BLE001
            status[name] = f"실패 {str(e)[:80]}"
    try:
        top_news = hot_naver_news(); status["네이버 많이 본 뉴스"] = f"ok {len(top_news)}개"
    except Exception as e:  # noqa: BLE001
        top_news = []; status["네이버 많이 본 뉴스"] = f"실패 {str(e)[:80]}"
    # 많이 본 뉴스 제목에 여러 번 나온 낱말·두 낱말 묶음도 화두 후보(예: 「수능 만점」이 제목 3건) — 2026-12-11 첫 실행에서
    # 실검형 출처가 정치·사건 위주라 쓸 만한 가벼운 화두가 적었다. 한 낱말은 분류가 잡히는 것(시험·날씨·명절 등)만, 묶음은 2건 이상이면.
    if top_news:
        uni, bi = collections.Counter(), collections.Counter()
        for t in top_news:
            tk = tokens(t)
            tk = [x for x in tk if not re.search(r"(한|된|는|던|을|진|운|른|웠|았|었)$", x)]   # 「공개한」 같은 꾸밈꼴 빼기
            uni.update(set(tk)); bi.update(set(f"{a} {b}" for a, b in zip(tk, tk[1:])))
        cand = [(w, n) for w, n in bi.items() if n >= 2] + [(w, n) for w, n in uni.items() if n >= 2 and HW.category(w) != "기타"]
        for w, n in sorted(cand, key=lambda x: -x[1])[:15]:
            k = HW.norm(w)
            e = pool.setdefault(k, {"말": w, "점수": 0, "출처": [], "뉴스": []})
            e["점수"] += 3 * n; e["출처"].append(f"네이버 많이 본 뉴스 제목 {n}건")
            e["뉴스"] = (e["뉴스"] + [{"제목": t, "출처": "네이버 많이 본 뉴스"} for t in top_news if all(x in t for x in w.split())])[:3]
    # 구글 외 출처의 검색어는 붙은 뉴스가 없어 많이 본 뉴스 제목에서 같은 낱말이 든 제목을 붙인다(금지 판단·맥락용)
    for e in pool.values():
        if not e["뉴스"]:
            e["뉴스"] = [{"제목": t, "출처": "네이버 많이 본 뉴스"} for t in top_news if HW.norm(e["말"].split()[0]) in HW.norm(t)][:2]
    ok, out = [], []
    for e in sorted(pool.values(), key=lambda e: -e["점수"]):
        nt = " ".join(n["제목"] for n in e["뉴스"])
        cat = HW.category(e["말"], nt)
        good, why = HW.judge(e["말"], nt, cat)
        row = {"말": e["말"], "분류": cat, "점수": e["점수"], "출처": e["출처"], "수집일": now.date().isoformat(),
               "뉴스": e["뉴스"], "금지": not good, "금지이유": why}
        (ok if good else out).append(row)
    return {
        "수집일": now.date().isoformat(), "수집시각": now.strftime("%Y-%m-%d %H:%M"),
        "쓸수있는날까지": (now.date() + datetime.timedelta(days=HW.FRESH_DAYS)).isoformat(),
        "읽는법": "환기 글(주 7편 중 1~2편)의 첫 줄 화두는 「목록」에서 「금지」가 아닌 것만 고른다. 수집일부터 7일 넘은 화두는 쓰지 않는다. "
                 "사람 이름은 쓰지 않고 작품·행사명만. 비극을 우스개로 쓰지 않는다. 규칙: mk/채널기준.md 8절.",
        "출처상태": status,
        "목록": ok + out,
        "쓸수있음": [r["말"] for r in ok][:15],
        "걸러짐": [{"말": r["말"], "이유": r["금지이유"]} for r in out],
        "많이본뉴스": [t for t in top_news if not HW.BAN_NEWS.search(t) and not HW.BAN_WORD.search(t)][:20],
    }


def save_hot(h):
    d = ROOT / "mk" / "trends" / "hot"; d.mkdir(parents=True, exist_ok=True)
    p = d / f"{h['수집일']}.json"
    json.dump(h, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"일반 인기 검색어 {p.relative_to(ROOT)} — 쓸 수 있음 {len(h['쓸수있음'])}개 · 걸러짐 {len(h['걸러짐'])}개 · 출처 {h['출처상태']}")
    print("  상위 10(쓸 수 있음): " + " · ".join(h["쓸수있음"][:10]))
    print("  걸러짐: " + " · ".join(f"{x['말']}({x['이유'][0]})" for x in h["걸러짐"][:15]))
    return p


def memes(today):
    f = ROOT / "mk" / "trends.json"
    if not f.exists(): return {"상태": "밈 데이터베이스 없음", "쓸것": [], "다시확인": []}
    d = json.load(open(f, encoding="utf-8"))
    base = d.get("확인일", "")
    fresh, stale = [], []
    for m in d.get("밈", []):
        day = m.get("확인일", base)
        try: age = (today - datetime.date.fromisoformat(day)).days
        except ValueError: age = 999
        (fresh if age <= 90 else stale).append({"단어": m["단어"], "뜻": m.get("뜻", ""), "쓰임": m.get("쓰임", [])[:2], "확인일": day})
    return {"상태": f"mk/trends.json 에서 읽음(확인일 {base})", "규칙": d.get("규칙", []), "쓸것": fresh, "다시확인": [m["단어"] for m in stale]}


def main():
    if "--hot" in sys.argv:   # 수요일 추가 수집 — 일반 인기 검색어만
        h = collect_hot(); save_hot(h)
        return 0 if h["목록"] else 1
    now = datetime.datetime.now(KST); today = now.date()
    nxt = today + datetime.timedelta(days=(7 - today.weekday()) % 7 or 7)  # 다음 월요일
    y, w, _ = nxt.isocalendar()
    week = sys.argv[sys.argv.index("--week") + 1] if "--week" in sys.argv else f"{y}-W{w:02d}"
    end = today - datetime.timedelta(days=today.weekday() + 1)  # 지난 일요일(데이터랩 주 단위가 꽉 찬 주)
    status, fields = {}, {}

    # ③ 구글 급상승
    try:
        gt = google_trending(); status["구글 트렌드 급상승 피드"] = f"ok {len(gt)}개"
    except Exception as e:  # noqa: BLE001
        gt = []; status["구글 트렌드 급상승 피드"] = f"실패 {str(e)[:80]}"

    for name, seeds in FIELDS.items():
        f = {"씨앗": seeds, "상승검색어": [], "연관어": [], "뉴스": []}
        # ① 데이터랩
        try:
            g = datalab_growth(seeds, end)
            f["상승검색어"] = sorted(g.values(), key=lambda r: -(r["상승률"] if r["상승률"] is not None else -999))
            status["네이버 데이터랩"] = "ok"
        except Exception as e:  # noqa: BLE001
            status["네이버 데이터랩"] = f"못 씀 — {str(e)[:420]}"
        # ② 네이버 뉴스 → 연관어 (+ 연관어 상승률)
        items = []
        try:
            items = naver_news(seeds[0]) + naver_news(seeds[1], 30)
            status["네이버 뉴스 검색"] = "ok"
        except Exception as e:  # noqa: BLE001
            status["네이버 뉴스 검색"] = f"못 씀 — {str(e)[:420]}"
        # ④ 구글 뉴스(열쇠 없이) — 이슈 목록, 네이버가 없으면 연관어도 여기서
        try:
            gn = google_news(seeds[0], 12)
            status["구글 뉴스 피드"] = "ok"
        except Exception as e:  # noqa: BLE001
            gn = []; status["구글 뉴스 피드"] = f"실패 {str(e)[:80]}"
        f["뉴스"] = ([{"제목": x["제목"], "출처": "네이버 뉴스", "날짜": x["날짜"], "주소": x["주소"]} for x in items[:5]] + gn)[:10]
        rel = related_words(name, seeds, items or [{"제목": x["제목"]} for x in gn])
        if rel and naver_keys():
            try:
                g2 = datalab_growth([r["말"] for r in rel[:10]], end)
                for r in rel:
                    if r["말"] in g2: r["상승률"] = g2[r["말"]]["상승률"]
            except Exception:  # noqa: BLE001
                pass
        f["연관어"] = rel
        # 급상승 중 이 분야와 닿는 것
        keys = anchors(seeds) | {r["말"] for r in rel[:5]}   # 씨앗어 낱조각(「포장」 등)으로 넓게 잇지 않는다
        f["급상승_연결"] = [t["말"] for t in gt if any(k in (t["말"] + " ".join(n["제목"] for n in t["뉴스"])) for k in keys)]
        fields[name] = f

    # 추천: 분야를 가로질러 점수 — 상승률(데이터랩) · 급상승 연결 · 뉴스에 반복 등장
    picks = []
    for name, f in fields.items():
        for r in f["상승검색어"]:
            if r["상승률"] is not None and r["상승률"] >= 15 and r["지난주"] >= 5:
                picks.append({"말": r["말"], "분야": name, "근거": f"데이터랩 지난주 {r['상승률']:+d}% (앞 4주 평균 대비)", "점수": r["상승률"]})
        for r in f["연관어"][:6]:
            s = r.get("상승률")
            picks.append({"말": r["말"], "분야": name, "근거": f"「{f['씨앗'][0]}」 뉴스 {r['기사수']}건에서 씨앗어와 같은 문장에 나옴" + (f", 데이터랩 {s:+d}%" if s is not None else ""), "점수": rel_score(r)})
        for t in f["급상승_연결"]:
            picks.append({"말": t, "분야": name, "근거": "구글 트렌드 급상승(한국) — 이 분야 낱말과 닿음", "점수": 60})
    seen, rec = set(), []
    for p in sorted(picks, key=lambda p: -p["점수"]):
        if p["말"] in seen or TABOO.search(p["말"]) or p["말"] in STOP or VERBISH.search(p["말"]): continue
        seen.add(p["말"]); rec.append(p)
    out = {
        "주": week, "만든시각": now.strftime("%Y-%m-%d %H:%M"), "데이터랩_기준주끝": end.isoformat(),
        "읽는법": "기획 담당은 「추천」에서 글마다 하나 이상 골라 그 글의 「근거」 칸에 적는다. 숫자는 여전히 facts.json 만 — 이 파일의 비율·건수는 글에 숫자로 쓰지 않는다. 「전체 급상승」은 시의성 참고만, 재난·정치·사람 이슈에 숟가락 얹기 금지.",
        "출처상태": status,
        "추천": rec[:15],
        "분야": fields,
        "전체 급상승": [{**t, "금기": bool(TABOO.search(t["말"] + " ".join(n["제목"] for n in t["뉴스"])))} for t in gt[:20]],
        "밈": memes(today),
    }
    # ⑥ 일반 인기 검색어 — 하나도 못 모아도 주간 수집은 그대로(따로 감싼다)
    try:
        h = collect_hot(gt); save_hot(h); out["일반인기"] = h
    except Exception as e:  # noqa: BLE001
        out["일반인기"] = {"출처상태": {"전체": f"실패 {str(e)[:120]}"}, "목록": []}
    d = ROOT / "mk" / "trends"; d.mkdir(parents=True, exist_ok=True)
    p = d / f"{week}.json"
    json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"저장 {p.relative_to(ROOT)} — 추천 {len(rec[:15])}개 · 출처 {status}")
    if not rec and not any(f["뉴스"] for f in fields.values()):
        print("모든 출처가 비었음 — 출처상태를 보세요"); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
