# -*- coding: utf-8 -*-
r"""방식 B — 인물 그림 묶음 만들기. 인물마다 표정 × 자세 칸을 한 번 제대로 만들어 두고, 화마다 꺼내 쓴다.

  python library.py 주문 <인물id> [후보수=3]   ← 그래픽카드 없이 됨. 칸마다 씨앗이 다른 후보 주문을 만든다
  python library.py 만들기 <인물id>            ← 초안 후보 → 채점 → 칸마다 1등만 완성 → 채점 → 배경 지우기 → 묶음
  python library.py 다시 <인물id> <칸번호…>    ← 대표·작화 감독이 퇴짜 놓은 칸만 새 씨앗으로 다시

묶음: D:\art_train\묶음\<인물id>\<표정>__<자세>.png (배경 투명) + 목록.json + 모아보기.jpg(칸 번호·표정·자세 표시)
목록.json 은 영상 틀(촬영·편집 담당)이 읽는다: {"인물","칸":[{"번호","표정","자세","파일","점수","상태"}]}
"""
import csv, json, os, random, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ART = r"D:\art_train"

def person(pid): return json.load(open(os.path.join(ART, "규격서", "인물", pid + ".json"), encoding="utf-8"))

def rules():
    try: return json.load(open(os.path.join(ART, "규격서", "지시어.json"), encoding="utf-8"))
    except Exception: return {}

def slots(pid):
    p = person(pid)
    return [(e, a) for e in p.get("표정", {}) for a in p.get("자세", {})]

def make_orders(pid, n=3, only=None, seed_base=None):
    sh = rules().get("그림자_기본", "없음")
    import hashlib
    rnd = random.Random(seed_base or int(hashlib.md5(pid.encode()).hexdigest()[:8], 16))
    out = []
    for k, (e, a) in enumerate(slots(pid), 1):
        if only and k not in only: continue
        for c in range(n):
            out.append({"id": f"묶음-{pid}-{k:02d}-{c + 1}", "종류": "묶음", "칸": k, "인물": [pid], "장면": f"묶음 {e}·{a}",
                        "구도": "전신, 눈높이, 가운데", "자세": "없음", "표정": e, "몸짓": a, "배경": "흰 바탕", "그림자": sh,
                        "구도_꼬리표": "full body, solo, centered, simple white background", "씨앗": rnd.randint(1, 2 ** 31 - 1), "단계": "초안"})
    return out

def write_orders(pid, n=3):
    os.makedirs(os.path.join(ART, "주문"), exist_ok=True)
    o = make_orders(pid, n)
    json.dump(o, open(os.path.join(ART, "주문", f"묶음_{pid}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{pid}: 칸 {len(slots(pid))}개 × 후보 {n} = 주문 {len(o)}건")

def _scores(rn, stage):
    p = os.path.join(ART, "결과", rn, f"{stage}_채점.csv")
    with open(p, encoding="utf-8-sig") as f: return {r["id"]: r for r in csv.DictReader(f)}

def build(pid, only=None):
    import painter, scorer, sorter, cutout, comfy
    from loop import sheet
    if comfy.gpu_mem_gb() < 8: print("그래픽카드(8GB 이상)가 없어 묶음을 만들지 않습니다."); return
    rn = f"묶음_{pid}"
    orders = json.load(open(os.path.join(ART, "주문", rn + ".json"), encoding="utf-8"))
    ids = {o["id"] for o in orders if not only or o["칸"] in only}
    painter.paint(rn, "초안", ids); sorter.result_poses(rn, "초안"); scorer.score(rn, "초안")
    sc = _scores(rn, "초안"); best = {}
    for o in orders:
        if o["id"] not in ids: continue
        r = sc.get(o["id"])
        if not r or r["판정"] == "탈락": continue
        if o["칸"] not in best or float(r["합계"]) > float(sc[best[o["칸"]]]["합계"]): best[o["칸"]] = o["id"]
    painter.paint(rn, "완성", set(best.values())); sorter.result_poses(rn, "완성"); scorer.score(rn, "완성")
    fs = _scores(rn, "완성")
    lib = os.path.join(ART, "묶음", pid); os.makedirs(lib, exist_ok=True)
    idx_p = os.path.join(lib, "목록.json")
    idx = json.load(open(idx_p, encoding="utf-8")) if os.path.exists(idx_p) else {"인물": pid, "칸": []}
    cells = {c["번호"]: c for c in idx["칸"]}
    for k, (e, a) in enumerate(slots(pid), 1):
        if only and k not in only: continue
        oid = best.get(k); r = fs.get(oid) if oid else None
        if not r:
            cells[k] = {"번호": k, "표정": e, "자세": a, "파일": "", "점수": 0, "상태": "다시"}; continue
        dst = os.path.join(lib, f"{e}__{a}.png".replace(" ", "_"))
        area = cutout.cut(os.path.join(ART, "결과", rn, "완성", r["파일"]), dst)
        ok = r["판정"] == "통과" and 0.08 < area < 0.7
        cells[k] = {"번호": k, "표정": e, "자세": a, "파일": os.path.basename(dst), "원본": oid, "점수": float(r["합계"]),
                    "상태": "검수대기" if ok else "다시", "사유": r["탈락사유"]}
    idx["칸"] = [cells[k] for k in sorted(cells)]
    json.dump(idx, open(idx_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    files = [os.path.join(lib, c["파일"]) for c in idx["칸"] if c["파일"]]
    sheet(files, os.path.join(lib, "모아보기.jpg"), cols=8, w=200)
    n = {s: sum(1 for c in idx["칸"] if c["상태"] == s) for s in ("검수대기", "다시", "확정")}
    print(f"{pid} 묶음: {n} → {lib}")

def redo(pid, nums):
    o = make_orders(pid, 3, set(nums), seed_base=random.randint(1, 10 ** 6))
    p = os.path.join(ART, "주문", f"묶음_{pid}.json"); old = json.load(open(p, encoding="utf-8"))
    keep = [x for x in old if x["칸"] not in set(nums)]
    for x in old:
        if x["칸"] in set(nums):
            for st in ("초안", "완성"):
                for ext in (".png", ".json", "_pose.png", "_pose.json"):
                    try: os.remove(os.path.join(ART, "결과", f"묶음_{pid}", st, x["id"] + ext))
                    except Exception: pass
    json.dump(keep + o, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    build(pid, set(nums))

if __name__ == "__main__":
    a = sys.argv
    if len(a) < 3: print(__doc__); sys.exit(0)
    if a[1] == "주문": write_orders(a[2], int(a[3]) if len(a) > 3 else 3)
    elif a[1] == "만들기": build(a[2])
    elif a[1] == "다시": redo(a[2], [int(x) for x in a[3:]])
