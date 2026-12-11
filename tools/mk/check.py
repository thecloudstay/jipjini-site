"""집지니 마케팅 팀 ④ 검수 — 통과(PASS) 못 하면 올라가지 않는다.
쓰임: python3 tools/mk/check.py mk/queue/<주>.json   (실패 시 종료 코드 1, 무엇이 왜 틀렸는지 줄마다)
규칙: 근거 칸(2026-12-21 예약분부터 — mk/trends 의 검색어·이슈, 글에 하나는 들어가야 함) · 분투기 릴스(연속극: 스레드·카드 없음, 이야기용 예시 표기) · 같은 영상 두 번 금지 · 채널 기준(mk/채널기준.md, 2026-12-20 예약분부터 — 스레드 반말·첫 줄 40자·인스타 본문과 다르게, 인스타 해시태그 3~5개·릴스 영상) · 숫자는 mk/facts.json 에 있는 것만 · 공사비 글은 「부가세 10% 별도」 · 환기 글(유형 「환기」: 화두가 수집 목록에 있고 7일 안·금지 목록·인물 아님·첫 줄 화두·집 이야기 다리·반복 2번까지·한 묶음 2편까지 — tools/mk/hwangi.py) · 이모지·과장 금지어 없음 · 길이 · 카드 3~7장(첫 장 hook, 끝 장 cta) · 링크는 jipjini.com(내부용) · 글·카드엔 「집지니 jipjini.com」(뒤 경로 금지) · 사진 파일 있음"""
import json, re, sys, os, pathlib, difflib
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import hwangi  # noqa: E402  환기 글(시사 갈고리) 규칙 — 2026-12-11 대표 「인기 검색어를 화두로 선두에 던진 다음 분위기 환기」
BAN = ["보장합니다", "최저가 보장", "무조건 싸", "100%", "업계 1위"]   # 2026-11-28 대표 「헐 미친 대박 등 … 더욱더 쌔고 자극적으로」 — 감탄·병맛은 허용, 사실을 장담하는 말만 막음
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55]")
OK_N = {"1", "2", "3", "10", "30", "2026", "2027"}
# 2026-12-11 채널 기준(mk/채널기준.md) — 이미 예약된 글은 건드리지 않게 이 날짜 예약분부터 기계 검사
CH_FROM = "2026-12-20"
# 2026-12-11 대표 지시로 12-12~12-19 예약 스레드 8편을 반말로 다시 씀 → 스레드 규칙만 12-12 예약분부터(인스타 카드·본문은 그대로 두었으므로 인스타 규칙은 CH_FROM 부터)
TH_FROM = "2026-12-12"
JONDAE = re.compile(r"(니다|세요|해요|에요|예요|어요|아요|네요|군요|나요|까요|거든요|잖아요|데요|드려요|게요|죠)(?=[\s.?!,~…)」]|$)")
TAG = re.compile(r"#[^\s#]+")
# 2026-12-11 대표 「요즘 트렌드·이슈·연관검색어로 상승하는 분야를 종합해 콘텐츠 작성」 — 이 날짜 예약분부터 글마다 「근거」 칸(트렌드 파일의 검색어·이슈) 필수
GR_FROM = "2026-12-21"
_TR = {}

def trend_text(path):
    """mk/trends/<주>.json 을 글자 하나로(근거 검색어가 실제로 그 파일에 있는지 대조용)"""
    if path not in _TR:
        f = ROOT / path
        if f.exists():   # 씨앗 검색어·안내 문구는 빼고 대조(씨앗은 늘 들어 있어 근거가 못 됨)
            d = json.loads(f.read_text(encoding="utf-8")); d.pop("읽는법", None); d.pop("출처상태", None)
            for v in (d.get("분야") or {}).values(): v.pop("씨앗", None)
            _TR[path] = re.sub(r"\s+", "", json.dumps(d, ensure_ascii=False))
        else: _TR[path] = None
    return _TR[path]

def ground_rules(i, it):
    """근거 칸: {"트렌드": [검색어…], "이슈": "뉴스 제목(있으면)", "파일": "mk/trends/2026-W52.json", "왜": "한 줄"}"""
    bad = []
    g = it.get("근거") or {}
    terms = [t for t in (g.get("트렌드") or []) if str(t).strip()]
    if not terms: return [f"{i}: 근거 칸 비었음 — mk/trends/<주>.json 의 추천·상승검색어·연관어·이슈·밈에서 골라 적는다 (대표 지시 12-11)"]
    tt = trend_text(g.get("파일", ""))
    if tt is None: bad.append(f"{i}: 근거 파일 없음 「{g.get('파일', '')}」")
    else:
        miss = [t for t in terms if re.sub(r"\s+", "", t) not in tt]
        if miss: bad.append(f"{i}: 근거 검색어 {miss} 가 트렌드 파일에 없음 — 지어낸 트렌드 금지")
    txt = re.sub(r"\s+", "", " ".join([it.get("제목", ""), it.get("본문", ""), it.get("스레드", "")] + [str(c.get("t", "")) + str(c.get("s", "")) for c in it.get("카드") or []]))
    if not any(re.sub(r"\s+", "", t) in txt for t in terms): bad.append(f"{i}: 근거 검색어가 첫 줄·본문·자막·태그 어디에도 없음 — 하나는 자연스럽게 넣는다")
    return bad

def channel_rules(i, it, cs, insta=True):
    """채널별 점검 — 인스타는 보여 주기(릴스·여러 장), 스레드는 반말 말 걸기. 실패 목록, 경고 목록을 돌려준다."""
    bad, warn = [], []
    th, body, title = it.get("스레드", "") or "", it.get("본문", "") or "", (it.get("제목", "") or "").strip()
    first = th.strip().split("\n")[0].strip()
    # 스레드
    hit = sorted(set(m.group(1) for m in JONDAE.finditer(th)))
    if not th and it.get("연속극"): hit = []   # 분투기 릴스(유튜브 쇼츠와 같은 영상)는 인스타만 — 스레드 줄 없음
    if hit: bad.append(f"{i}: 스레드는 반말 — 존댓말 끝맺음 {hit} (채널기준 2-1)")
    if not th and it.get("연속극"): return reels_only(i, it, bad, warn) if insta else (bad, warn)
    if len(first) > 40: bad.append(f"{i}: 스레드 첫 줄 {len(first)}자 — 40자 안으로 (채널기준 2-2)")
    if title and first != title: bad.append(f"{i}: 스레드 첫 줄과 제목이 다름 — 콘솔이 제목을 한 줄 더 붙임, 첫 줄 = 제목으로 (채널기준 4-8)")
    if len(TAG.findall(th)) > 1: bad.append(f"{i}: 스레드 해시태그는 주제 태그 1개까지")
    sim = difflib.SequenceMatcher(None, re.sub(r"\s+", "", th), re.sub(r"\s+", "", TAG.sub("", body))).ratio()
    if sim > 0.5: bad.append(f"{i}: 스레드 글이 인스타 본문과 {sim:.0%} 같음 — 채널마다 새로 쓴다 (50% 넘으면 탈락)")
    if not (80 <= len(th) <= 280): warn.append(f"{i}: 스레드 {len(th)}자 — 권장 80~280자")
    if "?" not in th: warn.append(f"{i}: 스레드 끝에 경험 묻는 질문 없음 (채널기준 2-2)")
    if not insta: return bad, warn
    # 인스타그램
    n_tag = len(TAG.findall(body))
    if not (3 <= n_tag <= 5): bad.append(f"{i}: 인스타 해시태그 {n_tag}개 — 3~5개 (인스타 한도 5개)")
    if it.get("형식") == "릴스":
        if not it.get("영상"): bad.append(f"{i}: 릴스 편인데 영상 주소(영상) 없음")
        if not it.get("사진") and not it.get("표지"): bad.append(f"{i}: 릴스 편은 표지(첫 화면 그림 주소)나 카드 사진이 있어야 함")
        for k in ("영상", "표지"):
            u = str(it.get(k) or "")
            if u.startswith("https://jipjini.com/") and not (ROOT / u.split("jipjini.com/", 1)[1]).exists(): bad.append(f"{i}: {k} 파일이 저장소에 없음 {u}")
        if int(it.get("길이초") or 0) > 90: bad.append(f"{i}: 릴스 {it.get('길이초')}초 — 90초 안으로")
    elif it.get("형식") not in (None, "", "사진"): bad.append(f"{i}: 형식은 「릴스」 또는 「사진」")
    return bad, warn

def reels_only(i, it, bad, warn):
    n_tag = len(TAG.findall(it.get("본문", "")))
    if not (3 <= n_tag <= 5): bad.append(f"{i}: 인스타 해시태그 {n_tag}개 — 3~5개")
    return bad, warn

def nums(s):
    return {re.sub(r"[,]", "", m).rstrip(".") for m in re.findall(r"\d[\d,]*(?:\.\d+)?", s or "")}

def main(qf):
    q = json.load(open(qf, encoding="utf-8")); fx = json.load(open(ROOT / "mk" / "facts.json", encoding="utf-8"))["소재"]
    allow = set(OK_N)
    for f in fx:
        allow |= nums(f["한줄"]) | nums(json.dumps(f["숫자"], ensure_ascii=False))
    bad, warn = [], []
    for it in q.get("글", []):
        i = it.get("id", "?"); cs = it.get("카드") or []
        txt = " ".join([it.get("제목", ""), it.get("본문", ""), it.get("스레드", "")] + [" ".join(str(c.get(k, "")) for k in ("t", "s", "n", "u")) + " " + " ".join(" ".join(map(str, b)) for b in c.get("bars", []) + c.get("chat", []) + c.get("rows", [])) for c in cs])
        if not re.match(r"^\d{4}-\d\d-\d\d \d\d:\d\d$", it.get("예약시각", "")): bad.append(f"{i}: 예약시각 형식(yyyy-MM-dd HH:mm)")
        serial = bool(it.get("연속극"))   # 분투기 릴스 — 카드 없음, 숫자는 이야기용 예시(본문에 표기)
        if serial and "이야기용 예시" not in it.get("본문", ""): bad.append(f"{i}: 연속극 릴스 본문에 「이야기용 예시」 표기")
        if serial: pass
        elif not (3 <= len(cs) <= 10): bad.append(f"{i}: 카드 {len(cs)}장 (3~10장, 인스타 묶음 한도 10장)")
        elif cs[0].get("k", "hook") not in ("hook", "chat", "bill") or cs[-1].get("k") != "cta": bad.append(f"{i}: 첫 장은 hook, 끝 장은 cta")
        if len(it.get("본문", "")) > 2000: bad.append(f"{i}: 인스타 본문 2,000자 넘음")
        if (not it.get("스레드") and not serial) or len(it.get("스레드") or "") > 450: bad.append(f"{i}: 스레드 글 없음 또는 450자 넘음")
        if not str(it.get("링크", "")).startswith("https://jipjini.com"): bad.append(f"{i}: 링크는 jipjini.com 깊은 쪽으로")
        shown = " ".join([it.get("본문", ""), it.get("스레드", "")] + [str(c.get("url", "")) for c in cs])
        if re.search(r"jipjini\.com/\S|https?://", shown): bad.append(f"{i}: 주소는 jipjini.com 까지만 — /apt 같은 뒤쪽 경로 금지 (2026-11-28 대표)")
        extra = sorted(n for n in nums(txt) - allow if not re.fullmatch(r"\d{1,2}", n) or int(n) > 12)
        if extra and not serial: bad.append(f"{i}: 소재에 없는 숫자 {extra} — facts.json 숫자만 쓴다")
        for w in BAN:
            if w in txt: bad.append(f"{i}: 금지어 「{w}」")
        if EMOJI.search(txt): bad.append(f"{i}: 이모지")
        if re.search(r"[A-Za-z]{3,}", re.sub(r"https?://\S+|jipjini\.com\S*|CAD", "", txt)): bad.append(f"{i}: 영어 낱말")
        if any(f.startswith("cost") for f in it.get("소재", [])) and "부가세 10% 별도" not in txt: bad.append(f"{i}: 공사비 글은 「부가세 10% 별도」")
        if it.get("예약시각", "")[:10] >= TH_FROM:
            b, w = channel_rules(i, it, cs, insta=it.get("예약시각", "")[:10] >= CH_FROM); bad += b; warn += w
        if it.get("예약시각", "")[:10] >= GR_FROM and not serial: bad += ground_rules(i, it)
        bad += hwangi.rules(i, it)
        for u in it.get("사진", []):
            if not (ROOT / "mk" / "img" / u.rsplit("/", 1)[-1]).exists(): bad.append(f"{i}: 사진 파일 없음 {u}")
    bad += hwangi.week_rules(q.get("글", []))
    vids = [it.get("영상") for it in q.get("글", []) if it.get("영상")]
    for v in sorted(set(x for x in vids if vids.count(x) > 1)): bad.append(f"같은 영상이 두 번 예약됨 {v}")
    new = [it for it in q.get("글", []) if it.get("예약시각", "")[:10] >= CH_FROM]
    rf = ROOT / "mk" / "queue" / "reels.json"   # 분투기 릴스(매일 12:10)도 그 주 릴스 수에 센다
    days = {it["예약시각"][:10] for it in new}
    serial_n = sum(1 for r in (json.load(open(rf, encoding="utf-8"))["글"] if rf.exists() and pathlib.Path(qf).resolve() != rf.resolve() else []) if r["예약시각"][:10] in days)
    if new and sum(1 for it in new if it.get("형식") == "릴스") + serial_n < 3: warn.append(f"이번 묶음 릴스 {sum(1 for it in new if it.get('형식') == '릴스')}편 — 한 주 3편 이상 권장 (채널기준 1-1)")
    print("\n".join(["검수 실패 " + str(len(bad)) + "건"] + bad) if bad else f"검수 통과 — {len(q.get('글', []))}편")
    if warn: print("\n".join(["참고(탈락 아님) " + str(len(warn)) + "건"] + warn))
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
