# -*- coding: utf-8 -*-
r"""상비 줄 채우기 — 그래픽 카드가 빌 때 돌릴 주문서와 상비 요청을 만든다(그래픽 카드·망 없이, 저장소에서).

  python tools/art/도구/상비주문.py 만들기 <날짜표> <요청을 쓸 폴더> [종류,…]
      주문서  → art/주문/상비<날짜표>_<종류>_<대상>.json   (대표 컴퓨터 D:\art_train\주문\ 로 옮김)
      상비요청 → <요청 폴더>\P<우선>_<번호>_<이름>.json     (대표 컴퓨터 D:\art_train\상비요청\ 로 옮김)
  python tools/art/도구/상비주문.py 세기 <요청 폴더>   ← 장수·시간 어림
  python tools/art/도구/상비주문.py 자체검사

종류와 우선순위는 art/상비작업.json(상비 대장)을 따른다. 대장에 「자동」인 종류만 여기서 만든다.
한 요청은 30분 안팎으로 자른다 — 상비 작업이 도는 동안 들어온 본 작업이 오래 기다리지 않게.
지시어에는 작가·작품·캐릭터 이름을 쓰지 않는다(인물은 우리 설정 파일 art/인물/<id>.json 의 꼬리표만).
학습 파일: 사람 그림은 규격서 기본(본편과 같은 판), 소품은 허가가 확인된 공개 판(90s슬라이더, MIT)만 적어
규격서 사물 기본값(허가 「확인 필요」인 셀채색)이 저절로 걸리지 않게 한다.
"""
import hashlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
ORD = os.path.join(ROOT, "art", "주문")
SEC = {"인물": 80, "소품": 38, "채점": 120, "올리기": 90}   # 3060 장당 초 어림(캐글 배정표 T4 값 ÷ 1.5 + 참고 어댑터) · 요청마다 모델 올리기

MAIN = ("sae", "rang", "eomma")
SUPPORT = ("mil", "siljang", "codi", "neighbor", "jini", "dokkaebi")
BLINK = (("눈뜸", "eyes open, looking at viewer"), ("반감음", "half-closed eyes, looking at viewer"), ("감음", "closed eyes"))
MOUTH = (("다문입", "closed mouth"), ("살짝벌림", "parted lips"), ("아", "open mouth, wide open mouth"),
         ("이", "grin, showing teeth, clenched teeth"), ("오", "open mouth, :o, round mouth"), ("우", "pursed lips, pouting"))
NEUTRAL = "neutral expression, straight eyebrows"


def jload(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d


def rules(): return jload(os.path.join(ROOT, "art", "규격서_지시어.json"), {}) or {}


def person(pid): return jload(os.path.join(ROOT, "art", "인물", pid + ".json"), {}) or {}


def seed(*k): return int(hashlib.md5("|".join(map(str, k)).encode()).hexdigest()[:7], 16) + 1000


def common(drop):
    """규격서 공통에서 구도와 싸우는 낱말(full body·standing·front view)을 뺀 판."""
    return ", ".join(t for t in (rules().get("공통") or "").split(", ") if t.strip() not in drop)


UP = ("full body", "standing", "front view")


def face_sheet(tag, pid):
    """주요 인물 표정 판: 설정 파일의 표정 전부(12) × 씨앗 2, 가슴 위 정면."""
    out = []
    for k, e in enumerate((person(pid).get("표정") or {}), 1):
        for c in (1, 2):
            out.append({"id": f"상비{tag}-표정-{pid}-{k:02d}-{c}", "종류": "표정판", "인물": [pid], "장면": f"표정 판 {e}",
                        "구도": "상반신, 정면, 눈높이", "자세": "없음", "표정": e, "몸짓": "없음", "배경": "흰 바탕", "그림자": "한단계",
                        "공통": common(UP), "구도_꼬리표": "upper body, portrait, facing viewer, centered",
                        "등신검사": False, "씨앗": seed(tag, pid, "표정", c), "단계": "완성"})
    return out


def blink_mouth(tag, pid):
    """눈 깜빡임 3칸 + 입 모양 6칸. 한 묶음 안은 같은 씨앗·같은 지시어에 눈·입 낱말만 바꿔 얼굴 틀이 덜 흔들리게. 묶음 2개."""
    out = []
    for c in (1, 2):
        s = seed(tag, pid, "눈입", c)
        for kind, rows, other in (("눈", BLINK, "closed mouth"), ("입", MOUTH, "eyes open, looking at viewer")):
            for k, (nm, t) in enumerate(rows, 1):
                out.append({"id": f"상비{tag}-{kind}-{pid}-{c}-{k}{nm}", "종류": "눈입판", "인물": [pid], "장면": f"{kind} 모양 {nm}",
                            "구도": "얼굴 크게, 정면", "자세": "없음", "표정": "없음", "몸짓": "없음", "배경": "흰 바탕", "그림자": "한단계",
                            "공통": common(UP), "구도_꼬리표": "portrait, close-up, face focus, facing viewer, centered",
                            "표정_꼬리표": f"{NEUTRAL}, {t}, {other}", "등신검사": False, "씨앗": s, "단계": "완성", "묶음": f"{pid}-{c}"})
    return out


def support_sheet(tag, pid):
    """조연·단역 설정표 7장(앞·옆·뒤 전신 + 상반신 표정 4) × 씨앗 2 — 기존 art/주문/설정_<id>.json 과 같은 틀."""
    P = person(pid); ex = list((P.get("표정") or {}).keys())
    rows = [("01", "기준 앞모습", "전신, 정면, 눈높이 수평, 화면 가운데", "기본", "front view, standing, arms at sides", None),
            ("02", "기준 옆모습", "전신, 오른쪽 옆, 눈높이 수평", "기본", "from side, profile, standing, full body", common(("front view",))),
            ("03", "기준 뒷모습", "전신, 뒤, 눈높이 수평", "없음", "from behind, standing, full body", common(("front view",)))]
    for i, e in enumerate((ex + ex)[:4], 4):   # 표정이 3개뿐인 인물은 기본을 한 번 더(다른 씨앗이라 후보가 늘어남)
        rows.append((f"{i:02d}", f"표정 시험 — {e}", "상반신, 정면", e, "upper body", common(UP)))
    out = []
    for c in (1, 2):
        for k, scene, comp, e, add, com in rows:
            o = {"id": f"상비{tag}-설정-{pid}-{k}-{c}", "종류": "설정표", "인물": [pid], "장면": scene, "구도": comp, "자세": "없음",
                 "표정": e, "몸짓": "두 팔 내려 차렷" if k <= "03" else "없음", "배경": "흰 바탕", "그림자": "없음",
                 "지시어_추가": add, "씨앗": seed(tag, pid, "설정", c), "단계": "완성"}
            if com: o["공통"] = com
            out.append(o)
    return out


PROP_COMMON = ("no humans, still life, solo, centered, white background, simple background, 1990s (style), retro artstyle, "
               "cel animation, anime coloring, colored lineart, thin outlines, muted colors")
PROP_NEG = ("lowres, text, error, cropped, worst quality, low quality, low score, bad score, average score, signature, watermark, username, "
            "blurry, multiple views, realistic, 3d, photo, nsfw, gradient background, colored background, gradient, soft shading, sketch, "
            "drop shadow, cast shadow, sticker, clip art, vector art, icon, emoji, logo, white border, glossy, shiny, neon colors, render, "
            "cute face on object, anthropomorphic, character, 1girl, 1boy, humans, floor, ground shadow")


def prop_sheets(tag, per=20):
    """소품 설정표: 소품목록.json 60종 × 3각도, 20장씩 회차를 나눔.
    2026-12-02 대표 「무조건 큐원, 모든 제작 과정에서」(기록\\큐원_전면_지시.md): 공개 그림체 파일(공개:90s슬라이더)로 원본을 뽑던 painter 주문을 버리고
    큐원 4걸음 화그림 주문(소품벌크.make_order 와 같은 흰캔버스 틀·지시문, 읽기크기 0·인물축소 512·걸음 4)으로 바꿈. 마무리는 자체 모델 덧칠(「덧칠」.「소품도」).
    고정 공정 순서(3D 배경 → 뼈대 → 큐원 4걸음 → 덧칠): 소품목록 항목에 「3D배경」·「뼈대」(그 소품 3D 자산을 찍은 그림 경로)가 있을 때만 장에 적는다.
    없으면 주문서점검.공정점검 이 막아 build 가 줄에 올리지 않고 사유만 남긴다."""
    import 소품벌크 as PB
    L = (jload(os.path.join(HERE, "..", "소품목록.json"), {}) or jload(os.path.join(ROOT, "tools", "art", "소품목록.json"), {}) or {}).get("대상", [])
    allo = []
    for it in L:
        for a, ang in enumerate(it.get("각도") or ["front view"], 1):
            what = it["묘사"] + (" (an animal, drawn with the same simple cel style)" if it.get("동물") else "")
            o = {"id": f"상비{tag}-소품-{it['키']}-{a}", "인물": "소품", "흰캔버스": [1024, 1024], "씨앗": seed(tag, it["키"]),
                 "지시문": PB.PROMPT.format(what=what, view=ang), "키": it["키"], "꼬리표": it["꼬리표"], "동물": bool(it.get("동물")),
                 "비고": f"소품 설정 {it['이름']} {a} · {ang}"}
            for k in ("3D배경", "뼈대"):
                if it.get(k): o[k] = it[k]
            allo.append(o)
    head = {"화": "상비소품", "기준만": False, "기준다시": [], "변형끔": True, "레트로끔": True, "읽기크기": 0, "인물축소": 512, "걸음": 4,
            "덧칠": {"소품도": True, "세기": 0.45}}
    return [dict(head, 그림=allo[i:i + per]) for i in range(0, len(allo), per)]


def eval_sheets(tag, parts=2):
    """화풍 학습용 평가 그림: 고정 시험 50건을 지금 판으로 새 회차에(결과 폴더가 회차별이라 지난 판과 나란히 비교됨)."""
    L = jload(os.path.join(ORD, "고정시험.json"), []) or []
    L = [dict(o, 단계="완성") for o in L]
    n = -(-len(L) // parts)
    return [L[i:i + n] for i in range(0, len(L), n)]


def build(tag, reqdir, kinds=("표정", "눈입", "설정", "소품", "평가")):
    os.makedirs(reqdir, exist_ok=True)
    made = []   # (우선, 요청이름, 요청, 장수, 종류)
    solo = []   # 2026-12-02 뿌리 고침: 자체 모델 단독 그리기 주문은 만들지 않는다(요청 입구도 거절). 큐원 4걸음 + 덧칠 틀로 옮기기 전까지 사유만 남김
    def put(pri, name, rn, orders, kind):
        solo.append({"회차": rn, "종류": kind, "장수": len(orders), "까닭": "자체 모델 단독 그리기(painter) — 큐원 4걸음 + 덧칠 틀이 없어 올리지 않음"})
    if "표정" in kinds:
        for pid in MAIN: put(1, f"표정_{pid}", f"상비{tag}_표정_{pid}", face_sheet(tag, pid), "표정판")
    if "눈입" in kinds:
        for pid in MAIN: put(1, f"눈입_{pid}", f"상비{tag}_눈입_{pid}", blink_mouth(tag, pid), "눈입판")
    if "설정" in kinds:
        for pid in SUPPORT: put(2, f"설정_{pid}", f"상비{tag}_설정_{pid}", support_sheet(tag, pid), "조연설정")
    if "소품" in kinds:
        import 주문서점검 as JC
        blocked = []
        for i, ch in enumerate(prop_sheets(tag), 1):
            rn = f"상비{tag}_소품_{i}_화그림"; bad = [m for lv, n, m in JC.공정점검(ch) if lv == JC.오류]
            if bad: blocked.append({"회차": rn, "까닭": bad}); continue   # 고정 공정 순서가 아니면 주문서도 요청도 만들지 않음
            json.dump(ch, open(os.path.join(ORD, rn + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            made.append((3, f"소품_{i}", {"작업": "큐원", "회차": rn, "상비": "소품설정"}, len(ch["그림"]), "소품설정"))
        if blocked:
            json.dump(blocked, open(os.path.join(reqdir, "막힘_공정.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if "평가" in kinds:
        ev = eval_sheets(tag)
        for i, ch in enumerate(ev):
            put(4, f"평가_{'가나다라'[i]}", f"상비{tag}_평가_{'가나다라'[i]}", ch, "평가그림")
    if solo:
        json.dump(solo, open(os.path.join(reqdir, "막힘_단독그리기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    seq = {}
    for pri, name, req, n, kind in made:
        seq[pri] = seq.get(pri, 0) + 1
        json.dump(req, open(os.path.join(reqdir, f"P{pri}_{seq[pri]:02d}_{name}.json"), "w", encoding="utf-8"), ensure_ascii=False)
    return count(reqdir)


def count(reqdir):
    rows, tot_n, tot_s = [], 0, 0
    for f in sorted(x for x in os.listdir(reqdir) if x.endswith(".json") and not x.startswith("막힘_")):
        j = jload(os.path.join(reqdir, f), {}) or {}
        if j.get("작업") == "채점": n, s = 0, SEC["채점"]
        else:
            L = jload(os.path.join(ORD, str(j.get("회차")) + ".json"), []) or []
            if isinstance(L, dict): L = L.get("그림") or []
            n = len(L); s = SEC["올리기"] + sum(SEC["인물"] if o.get("인물") else SEC["소품"] for o in L)
        rows.append((f, n, s)); tot_n += n; tot_s += s
    return rows, tot_n, tot_s


def self_test():
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    f = face_sheet("t", "sae"); must(len(f) == 24 and all("full body" not in o["공통"] for o in f), "새댁 표정 판 12표정 × 2, 전신 낱말 뺌")
    b = blink_mouth("t", "rang"); must(len(b) == 18 and len({o["씨앗"] for o in b if o["묶음"] == "rang-1"}) == 1, "눈입 판 9칸 × 2묶음, 묶음 안은 같은 씨앗")
    s = support_sheet("t", "jini"); must(len(s) == 14 and len({o["id"] for o in s}) == 14, "조연 설정표 7장 × 씨앗 2, 이름 겹침 없음")
    p = prop_sheets("t"); must(sum(len(ch["그림"]) for ch in p) == 180 and max(len(ch["그림"]) for ch in p) <= 20, "소품 60종 × 3각도 = 180, 회차당 20장 이하")
    must(all(ch["걸음"] == 4 and ch["읽기크기"] == 0 and ch["인물축소"] == 512 and (ch.get("덧칠") or {}).get("소품도") for ch in p)
         and "공개:" not in json.dumps(p, ensure_ascii=False), "소품은 큐원 4걸음 화그림(읽기크기 0·인물축소 512) + 자체 모델 덧칠, 공개 그림체 파일 없음")
    import 주문서점검 as JC
    must(all("뼈대 없음" in str(JC.공정점검(ch, {"초당": 8})) for ch in p), "3D 배경·뼈대가 없는 소품 주문은 공정 점검에서 막힘(줄에 안 올림)")
    e = eval_sheets("t"); must(sum(map(len, e)) == 50, "평가 그림 = 고정 시험 50건")
    import re
    txt = json.dumps([f, b, s, p], ensure_ascii=False).lower()
    must(not re.search(r"\b(ghibli|disney|pixar|sailor|pokemon|studio|artist:|in the style of|by [a-z]+ [a-z]+)\b", txt), "지시어에 작가·작품·회사 이름 없음")
    must(all(re.match(r"^[0-9A-Za-z가-힣_\-]{1,40}$", f"상비1201_{k}") for k in ("표정_eomma", "눈입_sae", "설정_dokkaebi", "소품_9", "평가_나")),
         "회차 이름이 감시 프로그램 허용 글자·길이(40) 안")
    print("자체 검사", "통과" if ok else "실패"); return ok


if __name__ == "__main__":
    a = sys.argv[1:] or ["자체검사"]
    if a[0] == "자체검사": sys.exit(0 if self_test() else 1)
    if a[0] == "만들기":
        rows, n, s = build(a[1], a[2], tuple(a[3].split(",")) if len(a) > 3 else ("표정", "눈입", "설정", "소품", "평가"))
    else: rows, n, s = count(a[1])
    for f, k, t in rows: print(f"  {f:34s} {k:4d}장 {t / 60:6.1f}분")
    print(f"합계 요청 {len(rows)}개 · {n}장 · 약 {s / 3600:.1f}시간")
