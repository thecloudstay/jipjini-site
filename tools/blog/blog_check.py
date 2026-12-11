# -*- coding: utf-8 -*-
"""블로그 글 검사 (2026-12-11 대표 「그와 비슷한 논리를 블로그에도 적용해서 콘텐츠 작성에 반영할 것」)
기준: mk/채널기준.md 「6. 네이버 블로그」 · tools/blog/STYLE.md(법원 서면 서식) · 조사 mk/research/2026-12-11-트렌드-조사.md
쓰임: python3 tools/blog/blog_check.py blog-draft/<글번호>/post.json   (blog_draft.py 가 초안을 만들기 전에 저절로 부른다)
글번호 날짜가 2026-12-12 이후인 글만 본다(이미 발행한 옛 글은 그대로)."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "mk"))
import hwangi  # noqa: E402  환기 글은 화두를 제목·첫 문단에 한 번씩만(2026-12-11)
FROM = "2026-12-12"
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕]")
DECOR = ["혁신적인", "완벽한", "한눈에", "업계 1위", "보장합니다", "100%"]


def _text(post):
    return "\n".join(str(b.get("글", "")) for b in post.get("본문", []) if "글" in b)


def _nums(s):
    return {m.replace(",", "") for m in re.findall(r"\d[\d,]*(?:\.\d+)?", s or "")}


def check(post):
    pid = str(post.get("글번호", ""))
    if pid[:10] < FROM:
        return []
    bad = []
    body = post.get("본문", [])
    heads = [str(b["소제목"]) for b in body if "소제목" in b]
    text = _text(post)
    # 1. 요지 먼저(법원 서면 서식) — 첫 화면에 답
    if not (3 <= len(post.get("요지") or []) <= 4): bad.append("요지 3~4줄(대상·핵심 숫자·범위·이 글에서 볼 것)")
    # 2. 제목: 검색어 앞쪽 + 숫자, 물음 제목 금지
    t = str(post.get("제목", ""))
    if not (20 <= len(t) <= 60): bad.append(f"제목 {len(t)}자 — 20~60자")
    if t.endswith("?"): bad.append("제목은 물음 대신 사실(숫자)로")
    # 3. 구성: 소제목 4~7개, 본문 1,200~3,000자, 그림·표·영상 3개 이상
    if not (4 <= len(heads) <= 7): bad.append(f"소제목 {len(heads)}개 — 4~7개")
    allt = text + " ".join(post.get("요지") or []) + " ".join(" ".join(map(str, r)) for b in body if "표" in b for r in b["표"])
    n = len(re.sub(r"\s+", "", allt))
    if not (1200 <= n <= 3000): bad.append(f"본문 {n:,}자(빈칸 빼고, 요지·표 포함) — 1,200~3,000자")
    media = sum(1 for b in body if any(k in b for k in ("그림", "그림파일", "표", "영상")))
    if media < 3: bad.append(f"그림·표·영상 {media}개 — 3개 이상(체류 시간)")
    if not any("표" in b for b in body): bad.append("숫자 비교 표 1개 이상")
    if not post.get("근거"): bad.append("숫자 근거 목록 없음")
    if not (8 <= len(post.get("태그") or []) <= 10): bad.append("태그 8~10개")
    # 4. 트렌드 근거(마케팅 팀과 같은 규칙): mk/trends/<주>.json 에 있는 검색어를 제목이나 소제목에
    g = post.get("트렌드근거") or {}
    terms = [x for x in (g.get("검색어") or []) if str(x).strip()]
    if not terms:
        bad.append("트렌드근거 칸 비었음 — mk/trends/<주>.json 의 추천·상승검색어·연관어·이슈에서 골라 적는다")
    else:
        f = ROOT / str(g.get("파일", ""))
        if not f.is_file(): bad.append(f"트렌드 파일 없음 「{g.get('파일', '')}」")
        else:
            d = json.loads(f.read_text(encoding="utf-8")); d.pop("읽는법", None); d.pop("출처상태", None)
            for v in (d.get("분야") or {}).values(): v.pop("씨앗", None)   # 씨앗 검색어는 늘 들어 있어 근거가 못 됨
            tt = re.sub(r"\s+", "", json.dumps(d, ensure_ascii=False))
            miss = [x for x in terms if re.sub(r"\s+", "", x) not in tt]
            if miss: bad.append(f"트렌드 파일에 없는 검색어 {miss} — 지어낸 트렌드 금지")
        hay = re.sub(r"\s+", "", t + " ".join(heads))
        if not any(re.sub(r"\s+", "", x) in hay for x in terms): bad.append("트렌드 검색어가 제목·소제목 어디에도 없음")
    # 5. 분투기 묶음 글: 같은 화 영상 + 같은 날
    if post.get("종류") == "분투기":
        if not any("영상" in b for b in body): bad.append("분투기 글은 그 화 영상(영상 칸) 삽입")
        if not post.get("예정일"): bad.append("분투기 글은 예정일(같은 화 릴스 날)")
        if "이야기용 예시" not in text + " ".join(post.get("요지") or []): bad.append("이야기 속 금액은 「이야기용 예시」라고 밝힌다")
    # 6. 숫자: 글감 파일의 실제 숫자만(이야기 숫자는 「이야기용 예시」 문장 안에서만)
    gf = ROOT / str(post.get("글감", ""))
    if post.get("글감") and gf.is_file():
        allow = _nums(gf.read_text(encoding="utf-8")) | {str(i) for i in range(0, 13)} | {"2026", "2027", "10", "30", "24"}
        extra = sorted(x for x in _nums(text) - allow)
        if extra: bad.append(f"글감에 없는 숫자 {extra[:8]} — 지어낸 숫자 금지")
    # 7. 서식·말투 금지
    if EMOJI.search(text + t): bad.append("이모지")
    if "!" in text or "!" in t: bad.append("느낌표")
    for w in DECOR:
        if w in text + t: bad.append(f"꾸밈말·장담 「{w}」")
    if re.search(r"[A-Za-z]{3,}", re.sub(r"https?://\S+|jipjini\.com\S*|CAD", "", text + t)): bad.append("영어 낱말")
    bad += hwangi.blog_rules(post)
    q = sum(1 for h in heads if h.strip().endswith("?"))
    if q > 1: bad.append(f"물음 소제목 {q}개 — 서술형으로")
    return bad


if __name__ == "__main__":
    p = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    b = check(p)
    print(("블로그 검사 실패 " + str(len(b)) + "건\n" + "\n".join(b)) if b else "블로그 검사 통과")
    sys.exit(1 if b else 0)
