#!/usr/bin/env python3
"""「환기」 글(시사 갈고리) 공통 규칙 — 수집(trends.py)·검사(check.py)·블로그 검사(blog_check.py)가 같이 쓴다.
2026-12-11 대표 지시: 「분위기 환기용 멘트를 다른 최신 검색어들과 함께 작성한다. 예: 수능 → 부정행위 때문에 걱정 많으시죠?
… 사람들이 관심 있을 만한 검색어·순간 검색어·인기 검색어를 섞어 그 내용을 화두로 선두에 던진 다음 분위기 환기」
조사·근거: mk/채널기준.md 8절.

환기 글 꼴(queue 글 한 편):
  "유형": "환기",
  "화두": {"검색어": "수능", "파일": "mk/trends/hot/2026-12-11.json", "다리": "시험 감독 → 공사 감독"}
"""
import datetime, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]
FRESH_DAYS = 7          # 수집일부터 예약일까지 이 날수 안의 화두만
MAX_PER_WEEK = 2        # 한 주(한 묶음) 7편 중 환기 1~2편
MAX_TERM_REPEAT = 2     # 한 채널 글에 화두 검색어는 두 번까지(키워드 과다 삽입 = 네이버 스팸 기준)

# ── 금지 목록 ─────────────────────────────────────────────
# ① 검색어 자체에 걸리면 무조건 금지 — 재난·사고·사망·범죄(피해)·자살·정치 갈등·특정인 비방
BAN_WORD = re.compile(
    r"사망|숨져|숨진|별세|부고|추모|빈소|장례|참사|희생|사고|추락|화재|폭발|붕괴|침몰|지진|태풍|산불|홍수|침수|폭우|산사태|재난|실종|"
    r"살인|살해|흉기|폭행|성폭|성범죄|성추행|불법촬영|학대|납치|마약|보이스피싱|스토킹|피해자|피의자|용의자|구속|기소|체포|재판|선고|"
    r"수사|검찰|경찰|압수수색|자살|극단적|투신|대통령|국회|의원|정당|선거|탄핵|여당|야당|민주당|국민의힘|대법원|장관|총리|가결|부결|"
    r"계엄|정치|북한|전쟁|테러|미사일|폭격|시위|파업|셧다운|논란|비난|폭로|갑질|저격|악플|혐오|의혹|학폭|음주운전|열애|이혼|결별|파경|"
    r"응급|중환자|감염|확진|병원|암 투병|투병|규탄|사퇴|발언|여야|국정|정부|당대표|원내|급락|폭락|파산|부도|해고|감원|권한대행|헌재|헌법|법원|청문회|개헌|법안")
# ② 붙은 뉴스 제목에 걸리면 금지 — 검색어는 멀쩡해도 그 화제가 비극·정치인 경우(「수능」+「수험생 숨져」 등)
BAN_NEWS = re.compile(r"대법원|헌재|국회|정당|탄핵심판|권한대행|사망|숨져|숨진|별세|부고|참사|희생자|추락|폭발|붕괴|실종|살인|살해|성폭|자살|극단적 선택|투신|탄핵|계엄|전쟁|테러|대통령")
# ③ 실존 인물 의심 — 연예·스포츠 화제에서 작품·행사·대회 표지가 없는 검색어는 사람 이름일 가능성이 높다.
#    사람 이름은 광고에 엮지 않는다(초상권·퍼블리시티권, 허위 추천). 작품명·행사명은 가능.
WORK_MARK = re.compile(r"드라마|영화|시즌|시리즈|시상식|어워즈|콘서트|페스티벌|축제|월드컵|올림픽|아시안게임|리그|시리즈|개막|결승|대회|컵|"
                       r"오디션|예능|방송|개봉|게임|챔피언스|한국시리즈|가요대전|가요대축제|연기대상|연예대상|가요제|박람회|전시|"
                       r"(?i:nba|kbo|epl|mlb|nfl|ufc|kbl|wkbl|v리그|k리그|f1)")
# 2026-12-11 첫 실행에서 「마이클 조던」「김수현, …」「장동혁 대표의 …」가 「기타」로 빠져나감 → 첫 낱말이 사람 이름 꼴이면 거른다
SURNAME = set("김이박최정강조윤장임한오서신권황안송류전홍고문양손배백허유남심노하곽성차주우구민진지엄채원천방공현함변염여추도소석선설마길연위표명기반왕금옥육인맹제모탁국어은편용예봉경")
COMMON3 = set("""김장철 김장날 조추첨 신년회 송년회 성탄절 이번주 이사철 장마철 전세금 장기전 한파주 정시모 수능날 고사장 수험표 수험생 조기축구
공무원 대학생 중학생 고등학생 초등학생 신입생 직장인 주부들 공시생 취준생 신혼집 신혼부부 이벤트 연말정 연휴날 성적표 신메뉴 신학기 고등어 정월달 안전띠 한라산 지리산 설악산 강화도 제주도 부산역 서울역 마라톤 마트들 이마트 홈플러스""".split())
FOREIGN_GIVEN = set("""마이클 카를로스 존 제임스 크리스 데이비드 로버트 윌리엄 리오넬 크리스티아누 일론 도널드 테일러 저스틴 케빈 스티븐 조지 토마스 다니엘
알렉스 브라이언 라이언 에릭 앤드루 피터 폴 마크 제프 빌 톰 잭 해리 찰스 루이스 킬리안 엘링 오타니 쇼헤이 레오 브래드 조니 제니퍼 엠마 셀레나
아리아나 빌리 에드 샘 맷 휴 니콜 케이티 마리아 안나 소피아 올리비아 루카 미겔 호세 후안 디에고 안드레 세르히오 페드로 파블로 알렉산더 이반""".split())
PERSON_CAT = {"스포츠", "연예·음악", "드라마·방송", "영화"}

# ── 분류 ─────────────────────────────────────────────────
CATS = [
    ("시험", r"수능|모의고사|모평|시험|합격|성적|입시|정시|수시|등급컷|토익|자격증|공무원|면접|기말|중간고사"),
    ("날씨", r"날씨|한파|폭설|첫눈|눈 소식|폭염|장마|미세먼지|황사|기온|추위|영하|체감온도|일교차|꽃샘|무더위|소나기"),
    ("명절·행사", r"크리스마스|성탄|연말|새해|신정|해돋이|해넘이|설날|설 연휴|추석|연휴|발렌타인|화이트데이|빼빼로|블랙프라이데이|할로윈|"
                r"어린이날|어버이날|수험생 할인|송년|신년|불꽃|벚꽃|단풍|휴가|방학|졸업|입학|개학"),
    ("드라마·방송", r"드라마|예능|방송|시즌|회차|넷플릭스|티빙|웨이브|쿠팡플레이|디즈니|시청률|출연|최종회|첫 방송|오티티|연기대상|연예대상"),
    ("영화", r"영화|개봉|관객|박스오피스|시사회|천만"),
    ("스포츠", r"야구|축구|농구|배구|골프|경기(?!도)|리그|월드컵|올림픽|선수|프로|kbo|nba|epl|ufc|mlb|nfl|헤비급|챔피언|우승|결승|배드민턴|"
              r"이적|연봉|자유계약|국가대표|대표팀|홈런|골|득점|타이거즈|자이언츠|트윈스|베어스|라이온즈|이글스|위즈|랜더스|히어로즈|다이노스"),
    ("연예·음악", r"가수|아이돌|콘서트|앨범|컴백|팬미팅|뮤직|음원|시상식|배우|가요|차트|뮤직비디오|팬덤"),
    ("쇼핑·생활", r"할인|세일|출시|아이폰|갤럭시|로또|연말정산|요금|물가|쿠폰|이벤트|당첨|배달|편의점|신메뉴|맛집|여행|항공권|청약|전기요금|난방비"),
]
HOUSE = re.compile(r"집|인테리어|공사|견적|관리비|누수|샷시|아파트|도배|장판|욕실|화장실|주방|셀인|리모델링|장충금|이사|입주|전세|월세|단지|평형|㎡|평수|베란다|결로|곰팡이|난방")


def norm(s):
    return re.sub(r"\s+", "", str(s or "")).lower()


def category(word, news_titles=""):
    """검색어 먼저, 모자라면 붙은 뉴스 제목으로 분류"""
    for hay in (word, word + " " + news_titles):
        for name, pat in CATS:
            if re.search(pat, hay, re.I): return name
    return "기타"


def judge(word, news_titles="", cat=None):
    """돌려줌: (쓸수있음, 이유 목록) — 이유가 하나라도 있으면 갈고리로 쓰지 않는다"""
    why = []
    m = BAN_WORD.search(word)
    if m: why.append(f"금지어 「{m.group(0)}」")
    m = BAN_NEWS.search(news_titles or "")
    if m: why.append(f"붙은 뉴스가 비극·정치(「{m.group(0)}」)")
    cat = cat or category(word, news_titles)
    if person_like(word, cat): why.append("실존 인물 이름으로 보임 — 작품·행사명만 쓴다")
    return (not why), why


def person_like(word, cat):
    """연예·스포츠·방송·영화 화제에서 작품·행사 표지가 없으면 사람 이름으로 본다(보수적으로).
    「기타」 분류라도 한글 2~4자 낱말 하나 + 뒤에 「경기」「선수」 같은 말이 붙은 꼴(「안세영 경기」)은 사람으로 본다."""
    w = str(word).strip()
    if WORK_MARK.search(w): return False
    if cat in PERSON_CAT: return True
    toks = [t for t in (re.sub(r"[^가-힣A-Za-z]", "", x) for x in w.split()) if t]
    if not toks: return False
    t0 = toks[0]
    if t0 in FOREIGN_GIVEN: return True                                          # 「마이클 조던」
    if len(t0) == 3 and re.fullmatch(r"[가-힣]{3}", t0) and t0[0] in SURNAME and t0 not in COMMON3: return True   # 「김수현, …」「장동혁 …」
    head = w.split()[0] if w.split() else w
    if re.fullmatch(r"[가-힣]{2,4}", head) and re.search(r"\s(경기|선수|감독|결혼|근황|나이|인스타|키|프로필|복귀|은퇴)$", w): return True
    return False


# ── 검사(check.py·시험이 부름) ───────────────────────────
def load_hot(path):
    f = pathlib.Path(path)
    if not f.is_absolute(): f = ROOT / path
    if not f.is_file(): return None
    d = json.loads(f.read_text(encoding="utf-8"))
    return d.get("일반인기", d)   # 주간 트렌드 파일이면 그 안의 「일반인기」 칸


def find_term(hot, term):
    t = norm(term)
    for x in (hot or {}).get("목록", []):
        m = norm(x.get("말"))
        if t and (t == m or t in m or m in t): return x
    return None


def tags(s):
    return re.findall(r"#[^\s#]+", s or "")


def rules(i, it):
    """환기 글 한 편 검사 — 실패 목록"""
    if it.get("유형") != "환기": return []
    bad = []
    h = it.get("화두") or {}
    term = str(h.get("검색어") or "").strip()
    if not term: return [f"{i}: 환기 글인데 화두 검색어 없음 — mk/trends/hot/<날짜>.json 「목록」에서 고른다"]
    hot = load_hot(h.get("파일", ""))
    if hot is None: return [f"{i}: 화두 파일 없음 「{h.get('파일', '')}」"]
    x = find_term(hot, term)
    if not x: bad.append(f"{i}: 화두 「{term}」가 수집 목록에 없음 — 지어낸 인기 검색어 금지")
    # 날짜: 수집일(항목 > 파일) → 예약일까지 0~7일
    day = (x or {}).get("수집일") or hot.get("수집일") or ""
    try:
        got = datetime.date.fromisoformat(day[:10]); due = datetime.date.fromisoformat(it.get("예약시각", "")[:10])
        gap = (due - got).days
        if gap < 0 or gap > FRESH_DAYS: bad.append(f"{i}: 화두 수집일 {got} → 예약일 {due} ({gap}일) — 수집 {FRESH_DAYS}일 안의 화두만 (철 지난 화두 금지)")
    except ValueError:
        bad.append(f"{i}: 화두 수집일을 알 수 없음")
    ok, why = judge(term, " ".join(n.get("제목", "") for n in (x or {}).get("뉴스", [])), (x or {}).get("분류"))
    if x and x.get("금지"): why = list(dict.fromkeys(why + list(x.get("금지이유") or ["수집기가 금지로 표시"])))
    if why: bad.append(f"{i}: 화두 「{term}」 금지 — {', '.join(why)}")
    # 첫 줄: 화두가 제목(=스레드 첫 줄)이나 첫 카드에
    th = it.get("스레드", "") or ""
    first = (th.strip().split("\n")[0] if th.strip() else "") + " " + str(it.get("제목", ""))
    cs = it.get("카드") or []
    c0 = (str(cs[0].get("t", "")) + str(cs[0].get("s", ""))) if cs else ""
    if norm(term) not in norm(first) and norm(term) not in norm(c0): bad.append(f"{i}: 화두 「{term}」가 첫 줄(제목·스레드 첫 줄·첫 카드)에 없음 — 화두를 선두에 던진다")
    # 다리: 집 이야기로 넘어가야 함
    if not str(h.get("다리") or "").strip(): bad.append(f"{i}: 화두 → 집 이야기 「다리」 칸 비었음 (예: 시험 감독 → 공사 감독)")
    rest = " ".join([th.split("\n", 1)[1] if "\n" in th else "", it.get("본문", "")] + [str(c.get("t", "")) + str(c.get("s", "")) for c in cs[1:]])
    if not HOUSE.search(rest): bad.append(f"{i}: 화두 뒤에 집 이야기(공사·견적·관리비·누수 등)가 없음 — 화두만 던지고 끝나면 낚시글")
    # 반복·태그: 키워드 과다 삽입 금지, 인기 검색어 태그 1개까지
    for name, s in (("스레드", th), ("인스타 본문", it.get("본문", ""))):
        n = norm(s).count(norm(term))
        if n > MAX_TERM_REPEAT: bad.append(f"{i}: {name}에 화두 「{term}」 {n}번 — {MAX_TERM_REPEAT}번까지(키워드 과다 삽입은 노출 제한)")
    if len(tags(it.get("본문", ""))) and len([t for t in tags(it.get("본문", "")) if norm(term) in norm(t)]) > 1: bad.append(f"{i}: 인스타 인기 검색어 태그는 1개까지")
    if len(tags(th)) > 1: bad.append(f"{i}: 스레드 태그는 1개까지")
    return bad


def week_rules(items):
    n = sum(1 for it in items if it.get("유형") == "환기")
    return [f"환기 글 {n}편 — 한 묶음 {MAX_PER_WEEK}편까지(7편 중 1~2편)"] if n > MAX_PER_WEEK else []


def blog_rules(post):
    """블로그: 시사 화두는 제목·첫 문단에 한 번씩만, 나머지는 집 정보(품질 지수 — 주제 일관성·키워드 과다 삽입 감점 피하기)"""
    h = post.get("화두") or {}
    term = str(h.get("검색어") or "").strip()
    if post.get("유형") != "환기" or not term: return []
    bad = []
    body = [b for b in post.get("본문", []) if "글" in b]
    first = str(body[0]["글"]) if body else ""
    rest = " ".join(str(b["글"]) for b in body[1:]) + " ".join(str(b.get("소제목", "")) for b in post.get("본문", []))
    if norm(term) not in norm(post.get("제목", "")): bad.append(f"화두 「{term}」를 제목에 한 번")
    if norm(term) not in norm(first): bad.append(f"화두 「{term}」를 첫 문단에 한 번")
    if norm(post.get("제목", "")).count(norm(term)) > 1 or norm(first).count(norm(term)) > 1: bad.append("화두는 제목·첫 문단에 한 번씩만")
    if norm(rest).count(norm(term)) > 0: bad.append(f"화두 「{term}」가 첫 문단 뒤에도 나옴 — 본문은 집 정보로만(주제 일관성)")
    hot = load_hot(h.get("파일", ""))
    x = find_term(hot, term) if hot else None
    if not x: bad.append(f"화두 「{term}」가 수집 목록에 없음")
    else:
        ok, why = judge(term, " ".join(n.get("제목", "") for n in x.get("뉴스", [])), x.get("분류"))
        if not ok or x.get("금지"): bad.append(f"화두 「{term}」 금지 — {', '.join(why or x.get('금지이유') or [])}")
    return bad
