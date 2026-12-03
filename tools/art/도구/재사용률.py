# -*- coding: utf-8 -*-
r"""재사용률 — 콘티 배정표로 화별 재사용률(완성 그림·인형 자세·배경·소품·입눈)을 자동으로 세고,
목표선에 못 미치면 어느 컷을 바꾸면 되는지 후보를 낸다. (재사용구조설계 2026-12-03, 감독 지시 5번)

  python 재사용률.py <배정.json> [--요약에]     ← 셈 결과를 <배정>_셈.json 으로, --요약에 이면 기록\재사용률.json·감독요약 한 줄
  python 재사용률.py 자체검사

배정.json 형식(콘티 일꾼이 콘티 상세와 함께 냄 — 콘티 메뉴얼 13절 칸과 같음):
 {"화": "s02L", "안": "나안",
  "컷": [{"id": "k03b", "장면": 3, "장소": "거실", "카메라자리": "거실_1",
          "배경": {"판정": "재사용|새로|없음", "출처": "배경_식탁_1"},
          "인물": [{"누구": "sae", "자세": "턱괴기", "판정": "재사용|자세만 재사용|새로", "항목": "<대장 id>",
                    "배율": 0.8, "뒤집기": false, "새로필수": "", "방향": "정면", "카메라": "C1"}],
          "기법": "느린 밀기", "말": ["sae"]}],
  "소품": [{"이름": "노트북", "판정": "재사용|새로"}],
  "입눈뱅크": {"있음": ["sae", "sin", "엄마"], "새로": ["tileking"]}}
목표선(감독 20:36, 2화 기준): 완성 그림 30% · 인형 자세 50%(자세를 새로 잡지 않은 비율 = 완성 재사용 + 자세만) · 배경 50% · 소품 60% · 입눈 100%.
한도: 같은 완성 그림 한 화 3번까지 · 이어진 두 컷 연달아 금지 · 같은 그림 다시 쓸 때 기법이 앞과 같으면 경고(변주 규칙).
"""
import json, os, sys, time, collections

ROOT = os.environ.get("JJ_ART", r"D:\art_train")
REC = os.path.join(ROOT, "기록")
TARGET = {"완성그림": 0.30, "인형자세": 0.50, "배경": 0.50, "소품": 0.60, "입눈": 1.00}


def rate(a, b):
    return round(a / b, 3) if b else None


def count(plan, book=None):
    cuts = plan["컷"]
    P = [(c, p) for c in cuts for p in c.get("인물", [])]
    n = len(P)
    full = sum(1 for _, p in P if p["판정"] == "재사용")
    pose_only = sum(1 for _, p in P if p["판정"] == "자세만 재사용")
    bg = [c for c in cuts if (c.get("배경") or {}).get("판정") in ("재사용", "새로")]
    bg_re = sum(1 for c in bg if c["배경"]["판정"] == "재사용")
    props = plan.get("소품", [])
    pr_re = sum(1 for x in props if x["판정"] == "재사용")
    talk = [(c, w) for c in cuts for w in c.get("말", [])]
    bank = set((plan.get("입눈뱅크") or {}).get("있음", [])) | set((plan.get("입눈뱅크") or {}).get("새로", []))
    talk_bank = sum(1 for _, w in talk if w in bank)
    r = {"인물그림수": n, "완성재사용": full, "자세만재사용": pose_only, "새로그림": n - full,
         "새자세잡기": n - full - pose_only,
         "완성그림률": rate(full, n), "인형자세률": rate(full + pose_only, n), "자세만률": rate(pose_only, n),
         "배경컷수": len(bg), "배경재사용": bg_re, "배경률": rate(bg_re, len(bg)),
         "소품수": len(props), "소품재사용": pr_re, "소품률": rate(pr_re, len(props)),
         "말하는컷인물": len(talk), "입눈뱅크로": talk_bank, "입눈률": rate(talk_bank, len(talk)),
         "입눈새뱅크": len((plan.get("입눈뱅크") or {}).get("새로", []))}
    r["목표"] = {k: {"목표": v, "값": r[{"완성그림": "완성그림률", "인형자세": "인형자세률", "배경": "배경률", "소품": "소품률", "입눈": "입눈률"}[k]]}
               for k, v in TARGET.items()}
    for k, v in r["목표"].items():
        v["넘음"] = (v["값"] is not None and v["값"] + 1e-9 >= v["목표"])
    return r


def limits(plan):
    """한 화 3번 · 연달아 금지 · 같은 그림+같은 기법 연속 금지."""
    use = collections.defaultdict(list)
    bad = []
    prev = set(); prev_tech = {}
    for i, c in enumerate(plan["컷"]):
        cur = set()
        for p in c.get("인물", []):
            if p["판정"] != "재사용" or not p.get("항목"): continue
            it = p["항목"]; use[it].append(c["id"]); cur.add(it)
            if it in prev: bad.append({"컷": c["id"], "항목": it, "어김": "이어진 두 컷 연달아"})
            t = c.get("기법") or "고정"
            if prev_tech.get(it) == t: bad.append({"컷": c["id"], "항목": it, "어김": f"같은 그림에 같은 기법 「{t}」 다시"})
            prev_tech[it] = t
        prev = cur
    for it, cs in use.items():
        if len(cs) > 3: bad.append({"항목": it, "컷": cs, "어김": f"한 화 {len(cs)}번(3번까지)"})
    return bad


def suggest(plan, book, r, k=8):
    """목표 못 미친 항목을 채울 컷 후보: 새로·자세만인 인물 가운데 대장에 같은 인물·자세가 있는데
    방향·카메라·크기만 달라서 놓친 것 → 그 값으로 바꾸면 완성 재사용."""
    out = []
    if not book: return out
    items = [e for e in book["항목"] if e["종류"] == "완성그림" and e.get("원판") and e.get("카메라") not in (None, "규격밖")]
    for c in plan["컷"]:
        for p in c.get("인물", []):
            if p["판정"] == "재사용" or p.get("새로필수"): continue
            same = [e for e in items if e.get("인물") == p.get("누구") and e.get("자세") == p.get("자세")
                    and not (plan.get("화") == "s01L" and e.get("만든컷") == c["id"])]
            if same:
                e = same[0]
                ch = [f"{nm} {p.get(kk)}→{e.get(kk)}" for kk, nm in (("방향", "방향"), ("카메라", "카메라")) if p.get(kk) != e.get(kk)]
                out.append({"컷": c["id"], "누구": p["누구"], "자세": p.get("자세"), "바꿀것": ch or ["크기를 원판 범위 안으로"], "쓸그림": e["id"], "얻음": "완성 그림 1장"})
            elif p["판정"] == "새로":
                pose = [e for e in book["항목"] if e["종류"] == "인형자세" and e.get("자세") == p.get("자세")]
                if not pose:
                    out.append({"컷": c["id"], "누구": p["누구"], "자세": p.get("자세"), "바꿀것": ["자세를 뱅크 기본 동작으로(연출 판단)"], "얻음": "자세 잡기 1번"})
    order = {"완성 그림 1장": 0, "자세 잡기 1번": 1}
    return sorted(out, key=lambda x: order.get(x["얻음"], 9))[:k]


def one_line(plan, r):
    t = r["목표"]
    def f(key, nm):
        v = t[key]["값"]
        return f"{nm} {round(v*100) if v is not None else '-'}%{'' if t[key]['넘음'] else '↓'}"
    return (f"재사용률 {plan.get('화')}({plan.get('안', '')}): " + " · ".join([f("완성그림", "완성"), f("인형자세", "자세"), f("배경", "배경"), f("소품", "소품"), f("입눈", "입눈")])
            + f" · 새로 그릴 인물 {r['새로그림']}/{r['인물그림수']}장")


def to_summary(line, path_rec=None):
    """기록\재사용률.json 에 쓰고, 감독요약.json 에 「재사용률」 칸을 바로 넣음(자원순찰이 다음에 덮어써도 순찰 코드가 이 파일을 다시 읽어 넣음)."""
    path_rec = path_rec or os.path.join(REC, "재사용률.json")
    json.dump({"때": time.strftime("%Y-%m-%d %H:%M:%S"), "한줄": line}, open(path_rec, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    sp = os.path.join(REC, "감독요약.json")
    try:
        s = json.load(open(sp, encoding="utf-8")); s["재사용률"] = line
        tmp = sp + ".재사용률.tmp"; json.dump(s, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, sp)
    except Exception as e:
        print("감독요약 넣기 실패", e)


def run(path, to_sum=False, book=None):
    plan = json.load(open(path, encoding="utf-8"))
    if book is None:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import 자산대장 as A
            book = A.load(plan.get("대장") or A.DEF_PATH)
        except Exception:
            book = None
    r = count(plan); r["한도어김"] = limits(plan); r["바꿀후보"] = suggest(plan, book, r); r["한줄"] = one_line(plan, r)
    out = os.path.splitext(path)[0] + "_셈.json"
    json.dump(r, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if to_sum: to_summary(r["한줄"])
    return r


def selftest():
    plan = {"화": "t", "안": "나안", "컷": [
        {"id": "a", "배경": {"판정": "새로"}, "인물": [{"누구": "sae", "자세": "서기", "판정": "새로"}], "말": ["sae"]},
        {"id": "b", "배경": {"판정": "재사용"}, "인물": [{"누구": "sae", "자세": "서기", "판정": "재사용", "항목": "x"}], "말": ["sae"], "기법": "밀기"},
        {"id": "c", "배경": {"판정": "재사용"}, "인물": [{"누구": "sae", "자세": "서기", "판정": "재사용", "항목": "x"}], "기법": "밀기"},
        {"id": "d", "배경": {"판정": "없음"}, "인물": [{"누구": "sin", "자세": "앉기", "판정": "자세만 재사용"}]}],
        "소품": [{"이름": "노트북", "판정": "재사용"}, {"이름": "버스", "판정": "새로"}], "입눈뱅크": {"있음": ["sae"]}}
    r = count(plan); bad = limits(plan); ok = True
    def must(c, m):
        nonlocal ok; print(("통과 " if c else "실패 ") + m); ok &= bool(c)
    must(r["완성그림률"] == 0.5 and r["인형자세률"] == 0.75, "완성 2/4 · 자세 3/4")
    must(r["배경률"] == 0.667 and r["소품률"] == 0.5 and r["입눈률"] == 1.0, "배경 2/3 · 소품 1/2 · 입눈 2/2")
    must(any(b["어김"].startswith("이어진") for b in bad), "b→c 연달아 잡음")
    must(any("같은 기법" in b["어김"] for b in bad), "같은 그림 같은 기법 잡음")
    must(one_line(plan, r).startswith("재사용률 t(나안): 완성 50%"), "한 줄")
    print("자체검사", "통과" if ok else "실패"); return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "자체검사":
        sys.exit(0 if selftest() else 1)
    r = run(a[0], to_sum=("--요약에" in a))
    print(r["한줄"]); print(json.dumps(r["한도어김"][:5], ensure_ascii=False))
