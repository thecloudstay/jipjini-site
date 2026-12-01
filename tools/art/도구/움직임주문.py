# -*- coding: utf-8 -*-
r"""1화 움직임표 만들기(저장소 쪽에서만, 그림 프로그램 없이) — 대사 컷 전부의 눈·입 판 주문 + 층 설정 + 요청 파일 + 옮길곳.json.

읽는 것
  art/편집/s01L_편집목록.json 「컷」(갈래 「대사」, 그림·그림원본) — 어떤 그림이 화면에 쓰이는지
  tools/art/애니1화/s01L_각본.json 「장면」「줄」 — 자막 글을 각본 줄과 맞춰 누가·종류(대사·속말)를 얻음(속말이면 입 안 움직임)
  --주문 <폴더,…>  본편 화그림 주문(앞이 새것: 본편4 → 본편3 → 본편2차 → 본편1) — 배치검수·배경판·인물, 본편4 에 있으면 다시 그린 판을 열쇠 그림 1순위로
출력(--출력 폴더): 주문/<회차>.json · 요청_줄뒤/1_<회차>_판.json · 2_<회차>_영상.json · 코드/ · 옮길곳.json
  python 움직임주문.py --주문 a,b,c --출력 <폴더> [--회차 s01L움직임1]
"""
import argparse, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ART_CODE = os.path.dirname(HERE); ROOT = os.path.normpath(os.path.join(ART_CODE, "..", ".."))
sys.path.insert(0, ART_CODE)
import layer_motion as LM

EDIT = os.path.join(ROOT, "art", "편집", "s01L_편집목록.json")
SCRIPT = os.path.join(ART_CODE, "애니1화", "s01L_각본.json")
# 첫 판 k05a: 손으로 잡은 부위 상자(완성 그림 1152×864 기준) + 후드 끈 두 가닥 옷자락
FIRST = {"k05a": {"부위상자": {"눈": [480, 330, 700, 435], "입": [520, 440, 670, 530]},
                  "층": {"옷자락": [{"상자": [492, 612, 542, 818], "고정쪽": "위", "세기px": 3},
                                   {"상자": [572, 612, 622, 818], "고정쪽": "위", "세기px": 3}]}}}


def _norm(t): return re.sub(r"[\s∼~…,.!?'\"「」]", "", t or "")


def lines_of_script():
    d = json.load(open(SCRIPT, encoding="utf-8")); out = []
    for sc in d.get("장면") or []:
        for ln in sc.get("줄") or []: out.append((_norm(ln.get("글")), ln.get("누가"), ln.get("종류")))
    return out


def match_line(sub, lines):
    s = _norm(sub)
    for g, who, kind in lines:
        if g and s and (s in g or g in s): return who, kind
    return None, None


def build(orders, rn):
    edit = json.load(open(EDIT, encoding="utf-8")); lines = lines_of_script()
    book = {}   # id → (주문 회차, 항목) 새것 먼저
    for p in orders:
        o = json.load(open(p, encoding="utf-8")); r = o.get("화")
        for g in o.get("그림") or []: book.setdefault(g["id"], []).append((r, g))
    cuts, seen, notes = [], {}, []
    for c in edit["컷"]:
        if c.get("갈래") != "대사": continue
        gid = c["그림"]; sub = " ".join(c.get("자막") or [])
        who, kind = match_line((c.get("자막") or [""])[0], lines)
        if gid in seen:
            seen[gid]["편집컷"].append(c["컷"]); notes.append(f"{gid}: {c['컷']} 도 같은 그림 — 첫 대사로 판 한 벌"); continue
        src = c["그림원본"].split("/결과/")[-1]; src = "결과/" + src
        cand = []
        ents = book.get(gid) or []
        for r, g in ents:
            if r and r.startswith("s01L본편4"): cand.append(f"결과/{r}_화그림_평가용/완성/{gid}.png")
        cand.append(src)
        ver = src.split("/")[1].replace("_화그림_평가용", "")
        ent = next((g for r, g in ents if r == ver), ents[0][1] if ents else {})
        item = {"id": gid, "편집컷": [c["컷"]], "인물": who if who not in (None, "해설") else ent.get("인물"), "대사": sub,
                "대사종류": kind or "대사", "대사시작초": 0.3, "열쇠그림후보": list(dict.fromkeys(cand)),
                "배치검수": ent.get("배치검수"), "배경판": ent.get("배경판"), "검수등급": c.get("검수등급")}
        if gid in FIRST: item.update(FIRST[gid]); item["대사시작초"] = 0.9
        if kind and kind != "대사": notes.append(f"{gid}: 각본에서 「{kind}」 — 입 판 없이 눈 판만")
        if not ents: notes.append(f"{gid}: 주문 기록 없음 — 배치검수 없이(머리 자리는 그림 위쪽 가운데로 어림)")
        seen[gid] = item; cuts.append(item)
    table = {"회차": rn, "칸수": 96, "설명": "1화 대사 컷 층 움직임 첫 판(대표 확정 「다」). 눈·입 판(큐원 「부위만」) → 머리카락·숨·눈·입(+k05a 후드 끈) 96칸.",
             "기본": {"잡기": 3, "상한": dict(LM.DEFAULT["상한"]), "층": {"숨": {"px": 1}}}, "판지시문": {}, "컷": cuts}
    return table, notes


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--주문", required=True); ap.add_argument("--출력", required=True); ap.add_argument("--회차", default="s01L움직임1")
    a = ap.parse_args(); rn = a.회차; out = a.출력
    table, notes = build([p for p in a.주문.split(",") if p], rn)
    for sub in ("주문", "요청_줄뒤", "코드", os.path.join("코드", "도구")): os.makedirs(os.path.join(out, sub), exist_ok=True)
    json.dump(table, open(os.path.join(out, "주문", rn + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    reqs = [("1_" + rn + "_판.json", {"작업": "실행", "파일": "움직임", "인자": ["판", rn]}),
            ("2_" + rn + "_영상.json", {"작업": "실행", "파일": "움직임", "인자": ["영상", rn]})]
    for nm, j in reqs: json.dump(j, open(os.path.join(out, "요청_줄뒤", nm), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    shutil.copyfile(os.path.join(ART_CODE, "layer_motion.py"), os.path.join(out, "코드", "layer_motion.py"))
    shutil.copyfile(os.path.join(HERE, "움직임.py"), os.path.join(out, "코드", "도구", "움직임.py"))
    _, jobs, _ = LM.plate_jobs(table, rn, art=r"D:\art_train", exists=lambda p: True)
    move = {"설명": [f"층 나눠 움직이기 첫 판: 1화 대사 컷 {len(table['컷'])}장의 눈·입 판 {len(jobs)}장(큐원 「부위만」) → 컷마다 96칸·mp4·판정.",
                     "요청은 「먼저」 없이 줄 뒤에 섬(본편 4차가 끝난 뒤). 1 판(그래픽 카드, 장마다 약 40~60초 + 모델 올리기 약 3분) → 2 영상(그래픽 카드 없이, 컷마다 약 40초~1분).",
                     "qwen_edit.py 는 바꾸지 않음(지금 도는 판 그대로 _ep_batch 를 빌려 씀). art_jobs.py 는 「실행」 → 코드\\도구\\움직임.py 그대로."] + notes,
            "결과자리": [f"D:\\art_train\\결과\\{rn}_평가용\\완성\\(판)", f"D:\\art_train\\결과\\{rn}_평가용\\움직임\\<id>\\(칸·mp4·칸붙임·판정)"],
            "가져올것": [f"결과\\{rn}_평가용\\움직임_요약.json", f"결과\\{rn}_평가용\\움직임\\*\\*.mp4 · *_칸붙임.jpg · 판정.json",
                       f"결과\\{rn}_평가용\\완성\\*_눈*.png · *_입*.png(판 눈 검사용)", "요청\\기록\\1_·2_ 기록"],
            "파일": [{"파일": "코드/layer_motion.py", "목적지": "D:\\croll\\코드\\", "순서": 1},
                     {"파일": "코드/도구/움직임.py", "목적지": "D:\\croll\\코드\\도구\\", "순서": 1},
                     {"파일": f"주문/{rn}.json", "목적지": "D:\\art_train\\주문\\", "순서": 2}] +
                    [{"파일": "요청_줄뒤/" + nm, "목적지": "D:\\art_train\\요청\\", "순서": 3} for nm, _ in reqs],
            "옮긴뒤확인": ["python D:\\croll\\코드\\layer_motion.py 자체검사"], "먼저": False, "만든때": "2026-12-01"}
    json.dump(move, open(os.path.join(out, "옮길곳.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"컷 {len(table['컷'])} · 판 {len(jobs)}장")
    for n in notes: print(" ", n)
    for c in table["컷"]: print(f"  {c['id']} {c['편집컷']} {c['인물']} {c['대사종류']} 후보 {len(c['열쇠그림후보'])} {c['열쇠그림후보'][0]}")


if __name__ == "__main__":
    main()
