# -*- coding: utf-8 -*-
"""프리오타 쪽 대조 검사 — 쪽마다 값·목록·객실 수·약속이 서로 같은지 본다. 자동으로 돌지 않는다(손으로 부른다).

  python3 tools/freeota/check.py          결함이 없으면 0, 있으면 1
  python3 tools/freeota/check.py --sync   freeota/values.js 의 값을 쪽 글에 넣고, 질문 구조화 자료를 본문에서 다시 만든다

FREEOTA_CHECK_ROOT 를 걸면 다른 폴더(일부러 망가뜨린 복사본)를 본다.
"""
import html, json, os, re, sys
ROOT = os.environ.get("FREEOTA_CHECK_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME, TERMS, STAY, START, FREE = "freeota/index.html", "freeota/terms/index.html", "stay/index.html", "stay/start/index.html", "stay/free/index.html"
HELP, PRIV = "freeota/help/index.html", "privacy.html"
HAS_TERMS = os.path.exists(os.path.join(ROOT, TERMS))   # 이용 조건은 약속 값이 확정될 때까지 올리지 않는다
SALE = [HOME] + ([TERMS] if HAS_TERMS else []) + [STAY, START, FREE]
OWN = [HOME] + ([TERMS] if HAS_TERMS else [])           # 값 묶음을 읽는 쪽
ALL = SALE + [HELP, PRIV]
bad = []

# ── 기준 값. 쪽끼리 같기만 하면 통과하는 일이 없도록 여기 박아 둔 값과 견준다. 대표가 바꾸라고 할 때만 고친다 ──
INTAKE = "https://pnqyysuyrovgnmrchrrg.supabase.co/functions/v1/freeota-intake"
PRICE = [("프로그램", "0원"), ("초기 세팅 대행", "20만 원"), ("도어락·카드 연동 설치", "10만 원 + 1대당 3만 원"), ("추가 방문, 기기 설치, 카드키 세트", "1건당 3만 원"), ("키오스크 같은 장비", "산 값 그대로")]
NEAR = [(r"세팅(?: 대행)?(?: 처음 한 번)? (\d+)만 원", "20"), (r"연동(?: 기본| 설치| 처음 한 번)* (\d+)만 원", "10"), (r"1대당 (\d+)만 원", "3"), (r"1건당 (\d+)만 원", "3")]
CANNOT = {"키오스크 카드 결제·환불": "결제는 쓰던 단말기로 받고 장부에 적습니다", "성인 인증": "나이 확인 기능이 없습니다", "본인 확인": "따로 본인 확인은 하지 않습니다", "영수증 출력": "나오지 않습니다", "예약 앱 자동 연동": "저절로 들어오지 않습니다",
          "직원별 로그인·권한": "암호 하나를 같이 씁니다", "여러 지점 관리": "한 지점씩만 씁니다", "다국어 화면": "한국어뿐입니다", "냉난방 제어": "켜고 끄지 못합니다", "밤 시간 문자·알림": "나가지 않습니다"}
AGE = "나이 확인 기능이 없습니다. 성인 인증 설비가 따로 있거나 직원이 확인하는 숙소만 쓸 수 있습니다."
SCOPE = {HOME: "지금은 1번(무료 진단)과 설치 순서 접수까지 받습니다", STAY: "지금은 무료 진단과 설치 순서 접수만 받습니다", START: "지금은 무료 진단과 설치 순서 접수만 받습니다"}
SELLER = ("상호 집지니", "대표 박찬영", "874-10-00088", "010-9806-0422", "공항대로41길 66")
NEVER = ("지금 받음", "오늘 결제", "결제하면", "결제하기", "주문하기", "구매하기", "바로 설치", "내일 설치", "당일 설치", "하루 설치", "24시간", "카드 결제가 됩니다", "카드 결제 됩니다", "결제가 됩니다", "날짜 겹침 방지", "날짜 겹침을 막",
         "평생 유지", "앞으로도 계속", "지금도 계속", "성인 인증 됩니다", "성인 인증이 됩니다", "미성년자 차단", "법정 설비", "법에 맞는 인증", "마스터키", "역설계", "벤디트", "온다플러스", "산하정보", "웅진", "야놀자", "여기어때", "샘플실 서울", "예시 자료")
# 확인된 도어락 기종. 2026-12-31 석모점 라벨로 확인한 한 가지뿐이다. 다른 기종은 실제로 문을 열어 본 뒤에만 더한다
LOCK, LOCK_KIND, LOCK_LABEL = "하이원플러스 H-5130", "(카드키 방식 디지털 도어록)", [("제조자", "(주)하이원플러스"), ("모델명", "H-5130")]
LOCK_SEE, LOCK_OTHER = "문 안쪽 옆면의 라벨에서 제조자와 모델명을 보세요", "다른 기종은 아직 확인 전이며, 라벨 사진을 보내 주시면 되는지 먼저 봐 드립니다"
LOCK_NEVER = (r"GA\d{6,}", r"(?i)hivic", r"(?:모든|전 기종|다른)\s*하이원플러스", r"하이원플러스\s*(?:전|모든)\s*(?:기종|제품)")
AGREE = {"쓰는 곳": "진단 결과를 알려 드리는 연락", "받는 정보": "숙소 이름, 객실 수, 전화번호, 도어락 종류, 하고 싶은 말", "보관": "1년", "나라 밖": "싱가포르", "거부": "동의하지 않으셔도 됩니다"}
PRIVACY = ("프리오타 진단 신청 숙소 이름, 객실 수, 휴대폰 번호, 도어락 종류, 적어 주신 말", "프리오타 진단만 받고 설치하지 않은 경우: 접수한 날부터 1년", "프리오타 진단 신청 보관", "텔레그램 프리오타 접수 알림", "나라 밖으로 나가는 정보(프리오타 진단 신청)", "Supabase Pte. Ltd.", "Telegram Messenger Inc.", "원하지 않으시면 양식을 쓰지 마시고")
DUTY = ("책임집니다", "저희가 일부러 했거나 크게 잘못한 경우에는 이 한도를 두지 않습니다", "간접 손해는 맡지 않습니다", "손님에게 직접 생긴 손해는 위 한도 안에서 책임집니다")


def read(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()
def no(kind, where, why): bad.append((kind, where, why))
def text(h):
    h = re.sub(r"<!--SITENAV-->.*?<!--/SITENAV-->|<script.*?</script>|<style.*?</style>", " ", h, flags=re.S)
    h = re.sub(r"<br[^>]*>|</(?:td|th|p|li|div|h\d|dt|dd|tr|small|option|label)>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()
def values(): return dict(re.findall(r'^\s*"(\w+)":\s*"([^"]*)"', read("freeota/values.js"), re.M))
def faq(h): return [(text(a), text(b)) for a, b in re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", h, re.S)]
def ld(h): return [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)]
def ld_faq(h): return next(([(q["name"], q["acceptedAnswer"]["text"]) for q in d["mainEntity"]] for d in ld(h) if d.get("@type") == "FAQPage"), [])
def section(h, i): return h[h.index('id="%s"' % i):].split("</section>")[0]
def rows(sec): return [[(text(a), text(b)) for a, b in re.findall(r"<tr><t[hd][^>]*>(.*?)</t[hd]><td[^>]*>(.*?)</td></tr>", t, re.S)] for t in re.findall(r"<table[^>]*>(.*?)</table>", sec, re.S)]


def sync():
    v = values()
    for p in OWN:
        h = re.sub(r'(<span data-p="(\w+)">)[^<]*(</span>)', lambda m: m[1] + v[m[2]] + m[3], read(p))
        if p == HOME:
            d = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq(h)]}
            h = re.sub(r'(<script type="application/ld\+json">)\{"@context": "https://schema.org", "@type": "FAQPage".*?(</script>)', lambda m: m[1] + json.dumps(d, ensure_ascii=False) + m[2], h, flags=re.S)
        open(os.path.join(ROOT, p), "w", encoding="utf-8").write(h)


def check():
    H = {p: read(p) for p in ALL}; T = {p: text(h) for p, h in H.items()}; v = values()
    # 1 값 묶음 = 쪽 글
    for p in OWN:
        for k, t in re.findall(r'<span data-p="(\w+)">([^<]*)</span>', H[p]):
            if v.get(k) != t: no("약속값", p, "%s: 값 묶음 「%s」, 쪽 「%s」" % (k, v.get(k), t))
    for k in v:
        if not any('data-p="%s"' % k in H[p] for p in OWN): no("약속값", "freeota/values.js", k + " 를 쓰는 곳이 없음")
    # 2 확정 가격
    for p in OWN + [STAY, START]:
        for w in ("20만 원", "10만 원", "1대당 3만 원", "1건당", "3만 원", "산 값 그대로", "부가세 별도", "0원"):
            if w not in T[p]: no("가격", p, "「%s」 없음" % w)
    ok = {"20만", "10만", "3만", "33만", "396만", "90만", "60만", "1,980만", "1,000만", "306만", "1,000만"}   # 306만 = 계산기 예시 결과
    for p in SALE:
        for m in re.findall(r"(\d[\d,.]*만)\s*원", T[p]):
            if m not in ok: no("가격", p, "정해 둔 금액이 아닌 「%s 원」" % m)
    # 3 되는 것·안 되는 것
    a, b = rows(section(H[HOME], "now")), rows(section(H[STAY], "now"))
    if a != b: no("목록", STAY, "프리오타 소개의 되는 것·안 되는 것 표와 다름")
    for p in (HOME, STAY):
        m = re.search(r"되는 것 (\d+)가지, 아직 안 되는 것 (\d+)가지", text(section(H[p], "now")))
        if not m or [int(m[1]), int(m[2])] != [len(x) for x in a]: no("목록", p, "제목의 가짓수와 표의 줄 수가 다름 %s" % [len(x) for x in a])
    if len(re.findall(r"<i></i>", section(H[STAY], "now"))) != len(a[0]): no("목록", STAY, "칸 그림의 수가 다름")
    m = re.search(r'안 되는 기능 (\d+)가지', re.search(r'name="description" content="([^"]*)"', H[HOME])[1])
    if not m or int(m[1]) != len(a[1]): no("목록", HOME, "검색 설명의 안 되는 기능 수가 다름")
    # 4 객실 수: 실제 값이 정해지기 전에는 석모점 객실 수를 적지 않는다. 20실은 「예시」로만
    for p in SALE + [HELP]:
        for m in re.finditer(r"(\d+)실(?![기행])", T[p]):
            around = T[p][max(0, m.start() - 14):m.end() + 8]
            if not (("예시" in around and m[1] == "20") or "에서 500실" in around): no("객실수", p, "「%s」" % around)
    # 5 시작 순서 금액
    start = text(section(H[START], "step"))
    for w in ("무료 진단", "초기 세팅", "20만 원", "10만 원", "3만 원"):
        if w not in start or w not in text(section(H[HOME], "how")): no("순서", START, "「%s」 가 두 쪽에 같이 없음" % w)
    # 6 질문 구조화 자료 = 본문
    if ld_faq(H[HOME]) != faq(H[HOME]): no("질문자료", HOME, "본문과 다름 (--sync)")
    body = [(text(q), text(x)) for q, x in re.findall(r'class="fd-t">(.*?)</span>.*?<p>(.*?)</p>', H[START], re.S)]
    if ld_faq(H[START]) != body: no("질문자료", START, "본문과 다름")
    for p in SALE:
        if not any(d.get("@type") == "BreadcrumbList" for d in ld(H[p])): no("위치경로", p, "없음")
    # 7 쓰면 안 되는 말
    for p in SALE + [HELP]:
        for w in NEVER:
            if w in T[p]: no("금지어", p, w)
        if AGE not in T[p]: no("필수문장", p, "나이 확인 기능이 없다는 두 문장이 없음")
    # 8 주소·그림
    for p in ALL + ["index.html", "about.html", "sitemap.html"]:
        h = re.sub(r"<script(?![^>]*src).*?</script>", "", read(p), flags=re.S)
        for m in set(re.findall(r'(?:href|src)="([^"]+)"', h)):
            if re.match(r"https?:|mailto:|sms:|tel:|data:|javascript:|//", m): continue
            path, _, frag = m.partition("#"); path = path.split("?")[0]
            t = os.path.normpath(os.path.join(ROOT, path.lstrip("/")) if path.startswith("/") else os.path.join(ROOT, os.path.dirname(p), path)) if path else os.path.join(ROOT, p)
            if os.path.isdir(t): t = os.path.join(t, "index.html")
            if not os.path.exists(t): no("끊긴연결", p, m)
            elif frag and os.path.relpath(t, ROOT) == os.path.join("portfolio", "index.html"):   # 시공 사진 자리는 자료 파일로 그린다
                if frag not in [x["id"] for x in json.loads(read("portfolio/data.json"))]: no("끊긴연결", p, m + " 자리 없음")
            elif frag and t.endswith(".html") and not re.search(r'(?:id|name)="?%s["\s>]' % re.escape(frag), open(t, encoding="utf-8").read()): no("끊긴연결", p, m + " 자리 없음")
        if p not in ("index.html", "about.html", "sitemap.html", PRIV) and re.search(r'(?:href|src)="[^"]*/?console/', h): no("관리화면", p, "관리 화면 경로로 가는 연결")
    # 9 인테리어 사이트 지도·상담 도우미가 자동으로 붙었는지
    for p in OWN + [HELP]:
        if "SITENAV" in H[p] or "chatbot.js" in H[p]: no("자동주입", p, "인테리어 사이트 지도나 상담 도우미가 붙어 있음")

    # 10 확정 가격: 표의 줄마다, 그리고 항목 이름 곁의 금액마다
    cost = {text(a): text(b) for a, b in re.findall(r'<tr[^>]*><th scope="row">(.*?)</th>.*?<td class="r"[^>]*>(.*?)</td></tr>', section(H[HOME], "cost"), re.S)}
    if list(cost.items()) != PRICE: no("가격", HOME, "비용 표가 확정 가격과 다름 %s" % [x for x in cost.items() if x not in PRICE])
    for p in SALE:
        for rx, want in NEAR:
            for m in re.finditer(rx, T[p]):
                if m[1] != want: no("가격", p, "확정 가격과 다름 「%s」" % m[0])
    for w in ("0원", "20만 원", "10만 원 + 1대당 3만 원"):
        if w not in text(section(H[HOME], "how")): no("가격", HOME, "순서 표에 「%s」 없음" % w)
    # 11 안 되는 것 열 줄의 이름과 뜻
    for p, sec in ((HOME, rows(section(H[HOME], "now"))), (STAY, rows(section(H[STAY], "now")))):
        got = dict(sec[1])
        for k, w in CANNOT.items():
            if w not in got.get(k, ""): no("안되는것", p, "「%s」 줄이 없거나 뜻이 바뀜" % k)
        if set(got) != set(CANNOT): no("안되는것", p, "줄 이름이 기준과 다름")
    # 12 판매 범위와 파는 곳
    for p, w in SCOPE.items():
        if w not in T[p]: no("판매범위", p, "「%s」 없음" % w)
    if text(section(H[START], "type")).count("지금은 진단과 순서 대기만 받습니다") != 6: no("판매범위", START, "여섯 유형 모두에 순서 대기 문장이 있어야 함")
    for p in SALE:
        for w in SELLER:
            if w not in T[p]: no("파는곳", p, "「%s」 없음" % w)
    # 13 양식: 고지 표, 동의 칸, 함수 주소, 공개 스위치
    form = H[HOME][H[HOME].index('id="formbox"'):].split("</section>")[0]
    agree = {text(a): text(b) for a, b in re.findall(r'<tr><th scope="row">(.*?)</th><td>(.*?)</td></tr>', form, re.S)}
    for k, w in AGREE.items():
        if w not in agree.get(k, ""): no("양식고지", HOME, "「%s」 줄이 없거나 「%s」 가 빠짐" % (k, w))
    m = re.search(r'<input type="checkbox" id="ok"[^>]*>', form)
    if not m or "checked" in m[0]: no("양식고지", HOME, "동의 칸이 없거나 미리 켜져 있음")
    if re.findall(r'https://[^"]*supabase[^"]*', H[HOME]) != [INTAKE]: no("함수주소", HOME, "접수 함수 주소가 기준과 다름")
    if not re.search(r"FREEOTA_OPEN = \{ form: (true|false) \}", read("freeota/values.js")) or 'id="formbox" hidden' not in H[HOME] or "FREEOTA_OPEN.form" not in H[HOME]: no("공개스위치", HOME, "양식 공개 스위치가 끊김")
    # 14 처리방침
    for w in PRIVACY:
        if w not in T[PRIV]: no("처리방침", PRIV, "「%s」 없음" % w)
    # 15 이용 조건의 책임 문장
    if HAS_TERMS:
        for w in DUTY:
            if w not in T[TERMS]: no("이용조건", TERMS, "「%s」 없음" % w)
    # 16 그림 설명
    for p in (HOME, HELP):
        for c in re.findall(r"<figcaption>(.*?)</figcaption>", H[p], re.S):
            if "(예시 화면)" not in c: no("그림설명", p, "「예시 화면」 표시 없음: " + text(c)[:30])

    # 17 확인된 도어락 기종: 쪽마다 같은 표기, 라벨 표의 두 칸, 넓힌 표현 금지
    if v.get("lock") != LOCK: no("도어락", "freeota/values.js", "확인된 기종이 기준 「%s」 과 다름" % LOCK)
    for p in (HOME, STAY, START, FREE, HELP):
        for w in (LOCK + " " + LOCK_KIND, LOCK_SEE, LOCK_OTHER):
            if w not in T[p]: no("도어락", p, "「%s」 없음" % w)
        for m in re.finditer(r"H\s?-?\s?\d{4}", T[p]):
            if m[0] != "H-5130": no("도어락", p, "확인 안 된 모델명이거나 표기가 다름 「%s」" % m[0])
        for m in re.finditer("하이원플러스", T[p]):
            if not T[p].startswith(LOCK, m.start()) and T[p][max(0, m.start() - 3):m.start()] != "(주)": no("도어락", p, "표기가 다름 「%s」" % T[p][m.start():m.end() + 10])
        for rx in LOCK_NEVER:
            for m in re.finditer(rx, H[p]): no("도어락", p, "쓰면 안 되는 표현 「%s」" % m[0])
    for p in (HOME, START, HELP):
        t = [(text(a), text(b)) for a, b in re.findall(r"<tr><t[hd][^>]*>(제조자|모델명)</t[hd]><td[^>]*>(.*?)</td></tr>", H[p])]
        if t != LOCK_LABEL: no("도어락", p, "라벨 표가 기준과 다름 %s" % t)


if __name__ == "__main__":
    if "--sync" in sys.argv: sync()
    check()
    for x in bad: print("· [%s] %s — %s" % x)
    print("프리오타 대조 검사: 결함 %d건" % len(bad))
    sys.exit(1 if bad else 0)
