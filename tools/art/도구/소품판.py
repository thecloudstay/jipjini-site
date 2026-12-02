# -*- coding: utf-8 -*-
r"""소품 벌크 그리기 — 소품 여러 개를 한 장(판)에 모아 큐원 4걸음으로 그리고 칸대로 잘라 쓴다(대표 12-02 17:36 절대 규칙
「소품 등은 벌크 그리기 한다. 단, 벌크 그리기 실패한 건은 1개씩 가능」).

  python 소품판.py 만들기 <소품 주문 이름> [칸 2|3]   ← 낱장 소품 주문(주문\<이름>.json)을 판 주문(주문\<이름>_판_화그림.json)으로 바꿈
  python 소품판.py 자르기 <판 주문 이름>              ← 그린 판을 칸대로 잘라 결과\<원래 회차>_평가용\완성\<소품 id>.png 로 둠
  python 소품판.py 다시 <판 주문 이름> <소품 id>...   ← 판에서 실패한 소품만 낱장 주문(벌크실패다시: 참)으로
  python 소품판.py 자체검사
요청: {"작업": "실행", "파일": "소품판", "인자": ["만들기", "큐원소품_1화_보류분_화그림"]} → 만든 판 주문을 「큐원」 요청으로 올림
      판을 다 그리면 판 주문의 「뒤에」 요청이 자르기를 부름.

판 만드는 법: 소품마다 이미 있는 블렌더 그림(3D배경 색·깊이·윤곽, 입체\큐원소품\…)을 칸 크기로 줄여 한 장(1024×1024)에 모음 →
  지시문은 칸 자리마다 소품 설명을 적어 「한 칸에 하나씩, 서로 닿지 않게」. 덧칠은 소품이라 안 함(소품도 거짓).
자르기: 칸 경계로 자르고 흰 바탕 여백을 다듬음. 큐원 그림 표시(옆 .json)를 잘린 그림에도 복사해 허용목록 훑기가 큐원으로 인정.
창 없음. 지우지 않음.
"""
import json, os, re, shutil, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ART = os.environ.get("JJ_ART", r"D:\art_train")
W = 1024


def _load(p, d=None):
    try: return json.load(open(p, encoding="utf-8-sig"))
    except Exception: return d
def _dump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True); t = p + ".쓰는중"
    json.dump(d, open(t, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(t, p)
def A(*a): return os.path.join(ART, *a)
def abs_(p): return p if os.path.isabs(p) else A(*re.split(r"[\\/]", p))


def desc(text):
    t = re.sub(r"^A prop model sheet drawing of (a single |an? )?", "", (text or "").strip(), flags=re.I)
    t = re.sub(r",?\s*alone and centered\.?$", "", t, flags=re.I)
    return t.rstrip(". ")


POS = {2: ["top left", "top right", "bottom left", "bottom right"],
       3: ["top left", "top middle", "top right", "middle left", "center", "middle right", "bottom left", "bottom middle", "bottom right"]}


def tile(paths, n, out, mode):
    from PIL import Image
    c = W // n; bg = (255, 255, 255) if mode == "RGB" else 0
    sheet = Image.new(mode, (W, W), bg)
    for i, p in enumerate(paths):
        if not p or not os.path.isfile(p): continue
        im = Image.open(p).convert(mode); im.thumbnail((c - 16, c - 16))
        x, y = (i % n) * c + (c - im.width) // 2, (i // n) * c + (c - im.height) // 2
        sheet.paste(im, (x, y))
    os.makedirs(os.path.dirname(out), exist_ok=True); sheet.save(out); return out


def make(name, n=2):
    src = _load(A("주문", name + ".json"))
    if not src: raise SystemExit(f"주문 없음: {name}")
    items = [g for g in src.get("그림", []) if g.get("인물") == "소품"]
    per = n * n; base = re.sub(r"_화그림$", "", name); rn = f"{base}_판_화그림"
    sheets = []; idx = {}
    for k in range(0, len(items), per):
        grp = items[k:k + per]; sid = f"판{k // per + 1:02d}"; d = A("입체", "소품판", rn)
        col = tile([abs_(g.get("3D배경") or g.get("배치", "")) for g in grp], n, os.path.join(d, f"{sid}_색.png"), "RGB")
        dep = tile([abs_((g.get("뼈대") or {}).get("깊이", "")) for g in grp], n, os.path.join(d, f"{sid}_깊이.png"), "L")
        lin = tile([abs_((g.get("뼈대") or {}).get("윤곽", "")) for g in grp], n, os.path.join(d, f"{sid}_윤곽.png"), "L")
        parts = "; ".join(f"{POS[n][i]}: {desc(g.get('지시문'))}" for i, g in enumerate(grp))
        rel = lambda p: os.path.relpath(p, ART).replace("\\", "/")
        sheets.append({"id": sid, "인물": "소품", "씨앗": int(grp[0].get("씨앗", 71000)) + 500, "배치": rel(col), "배치캔버스": True, "3D배경": rel(col),
                       "뼈대": {"깊이": rel(dep), "윤곽": rel(lin)},
                       "지시문": (f"A prop model sheet with {len(grp)} separate objects arranged in a {n} by {n} grid, each object alone inside its own cell, "
                               f"not touching or overlapping, on a plain white background, no text: {parts}."),
                       "판칸": [{"자리": i, "id": g["id"]} for i, g in enumerate(grp)], "비고": f"벌크 {len(grp)}개 · " + ", ".join(g["id"] for g in grp)})
        for i, g in enumerate(grp): idx[g["id"]] = {"판": sid, "자리": i}
    d = {k: v for k, v in src.items() if k != "그림"}
    d.update({"그림": sheets, "벌크판": {"칸": n, "원래회차": name, "자리": idx}, "덧칠": {"소품도": False, "세기": (src.get("덧칠") or {}).get("세기", 0.45)},
              "설명": (src.get("설명") or "") + f" [벌크 판 {n}×{n}: {len(items)}개 → {len(sheets)}장]"})
    _dump(A("주문", rn + ".json"), d)
    return rn, len(items), len(sheets)


def cut(rn):
    from PIL import Image
    d = _load(A("주문", rn + ".json")) or {}; bp = d.get("벌크판") or {}; n = int(bp.get("칸", 2)); c = W // n
    src_rn = bp.get("원래회차", rn); out_dir = A("결과", src_rn + "_평가용", "완성"); os.makedirs(out_dir, exist_ok=True)
    done, miss = [], []
    for s in d.get("그림", []):
        png = A("결과", rn + "_평가용", "완성", s["id"] + ".png")
        if not os.path.isfile(png): miss += [x["id"] for x in s.get("판칸", [])]; continue
        im = Image.open(png).convert("RGB"); sx, sy = im.width / W, im.height / W
        for x in s.get("판칸", []):
            i = x["자리"]; box = (int((i % n) * c * sx), int((i // n) * c * sy), int(((i % n) + 1) * c * sx), int(((i // n) + 1) * c * sy))
            piece = im.crop(box); dst = os.path.join(out_dir, x["id"] + ".png"); piece.save(dst)
            sj = png[:-4] + ".json"
            if os.path.isfile(sj): shutil.copy2(sj, dst[:-4] + ".json")
            done.append(x["id"])
    _dump(A("기록", "소품판", rn + ".json"), {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "잘림": done, "그림없음": miss})
    return done, miss


def redo(rn, ids):
    d = _load(A("주문", rn + ".json")) or {}; src = _load(A("주문", (d.get("벌크판") or {}).get("원래회차", "") + ".json")) or {}
    pick = [g for g in src.get("그림", []) if g.get("id") in set(ids)]
    if not pick: raise SystemExit("다시 그릴 소품 없음")
    base = re.sub(r"_판_화그림$", "", rn); nr = f"{base}_벌크실패_{time.strftime('%H%M')}_화그림"
    _dump(A("주문", nr + ".json"), dict({k: v for k, v in src.items() if k != "그림"}, 그림=pick, 벌크실패다시=True, 벌크판출처=rn))
    return nr


def selftest():
    import tempfile
    from PIL import Image
    global ART
    bad = []
    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    ART = tempfile.mkdtemp(prefix="소품판시험_"); items = []
    for i in range(5):
        for k, mode in (("색", "RGB"), ("깊이", "L"), ("윤곽", "L")):
            p = A("입체", "큐원소품", f"o{i}_{k}.png"); os.makedirs(os.path.dirname(p), exist_ok=True); Image.new(mode, (400, 300), 120).save(p)
        items.append({"id": f"p{i}", "인물": "소품", "씨앗": 1 + i, "3D배경": f"입체/큐원소품/o{i}_색.png",
                      "뼈대": {"깊이": f"입체/큐원소품/o{i}_깊이.png", "윤곽": f"입체/큐원소품/o{i}_윤곽.png"},
                      "지시문": f"A prop model sheet drawing of a single red box number {i}, front view, alone and centered."})
    _dump(A("주문", "시험소품_화그림.json"), {"걸음": 4, "덧칠": {"소품도": False, "세기": 0.45}, "그림": items})
    rn, n_items, n_sheets = make("시험소품_화그림", 2)
    d = _load(A("주문", rn + ".json"))
    must(rn == "시험소품_판_화그림" and n_items == 5 and n_sheets == 2, f"5개 → 판 2장 ({n_sheets})")
    must("top left: red box number 0, front view" in d["그림"][0]["지시문"] and d["벌크판"]["자리"]["p4"] == {"판": "판02", "자리": 0}, "칸 자리별 지시문·자리표")
    for s in d["그림"]:
        p = A("결과", rn + "_평가용", "완성", s["id"] + ".png"); os.makedirs(os.path.dirname(p), exist_ok=True); Image.new("RGB", (1024, 1024), "white").save(p)
        _dump(p[:-4] + ".json", {"모델": "큐원"})
    done, miss = cut(rn)
    must(len(done) == 5 and not miss and os.path.isfile(A("결과", "시험소품_화그림_평가용", "완성", "p3.json")), "잘라서 원래 회차 폴더에 + 큐원 표시 복사")
    nr = redo(rn, ["p2"]); r = _load(A("주문", nr + ".json"))
    must(r["벌크실패다시"] and [g["id"] for g in r["그림"]] == ["p2"], "실패한 소품만 낱장 주문(벌크실패다시)")
    print("자체검사", "통과" if not bad else "걸림"); return 0 if not bad else 1


def main(a):
    if not a or a[0] == "자체검사": return selftest()
    if a[0] == "만들기":
        rn, ni, ns = make(a[1], int(a[2]) if len(a) > 2 else 2); print(f"판 주문 {rn}: 소품 {ni}개 → {ns}장"); return 0
    if a[0] == "자르기":
        done, miss = cut(a[1]); print(f"잘림 {len(done)} · 그림 없음 {len(miss)}"); return 0 if not miss else 1
    if a[0] == "다시": print(redo(a[1], a[2:])); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
