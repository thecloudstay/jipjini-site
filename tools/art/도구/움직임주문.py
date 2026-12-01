# -*- coding: utf-8 -*-
r"""1화 움직임표 만들기(저장소 쪽에서만, 그림 프로그램 없이) — 대사 컷 전부의 눈·입 판 주문 + 층 설정 + 요청 파일 + 옮길곳.json.

읽는 것
  art/편집/s01L_편집목록.json 「컷」(갈래 「대사」, 그림·그림원본) — 어떤 그림이 화면에 쓰이는지
  tools/art/애니1화/s01L_각본.json 「장면」「줄」 — 자막 글을 각본 줄과 맞춰 누가·종류(대사·속말)를 얻음(속말이면 입 안 움직임)
  --주문 <폴더,…>  본편 화그림 주문(앞이 새것: 본편4 → 본편3 → 본편2차 → 본편1) — 배치검수·배경판·인물, 본편4 에 있으면 다시 그린 판을 열쇠 그림 1순위로
출력(--출력 폴더): 주문/<회차>.json · 요청_줄뒤/1_<회차>_판.json · 2_<회차>_영상.json · 코드/ · 옮길곳.json
  python 움직임주문.py --주문 a,b,c --출력 <폴더> [--회차 s01L움직임1]
"""
import argparse, copy, json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ART_CODE = os.path.dirname(HERE); ROOT = os.path.normpath(os.path.join(ART_CODE, "..", ".."))
sys.path.insert(0, ART_CODE)
import layer_motion as LM

EDIT = os.path.join(ROOT, "art", "편집", "s01L_편집목록.json")
SCRIPT = os.path.join(ART_CODE, "애니1화", "s01L_각본.json")
PSY = os.path.join(ROOT, "art", "작품", "s01L_심리.json")
# 첫 판 k05a: 손으로 잡은 부위 상자(완성 그림 1152×864 기준) + 후드 끈 두 가닥 옷자락(폭은 중값 12화소 — 2판에서 3 → 기본값)
FIRST = {"k05a": {"부위상자": {"눈": [480, 330, 700, 435], "입": [520, 440, 670, 530]},
                  "층": {"옷자락": [{"상자": [492, 612, 542, 818], "고정쪽": "위"},
                                   {"상자": [572, 612, 622, 818], "고정쪽": "위"}]}}}

# ── 연기 지시(2판): 각본 줄·장면 「연기」 + 심리표 「겉」 글 → 90년대식 사건 몇 개 ─────────────────────────
# 인물 내면서(art/인물/내면_*.md)의 「상황 → 몸짓」 표 낱말을 그대로 씀. 위에서부터 먼저 맞는 것을 모두 넣되 같은 동작은 한 번.
# 「굳음·멈춤」이 나오면 사건 없이 숨도 끔(말하는 컷이면 입·눈만, 말 없는 컷이면 「움직임 없음」 = 멈춤).
ACT_RULES = [
    (("으쓱", "자신만만", "근거 없는 낙관", "엄지"), [{"동작": "들썩", "때": "말시작", "길이초": 0.45}], "어깨 으쓱"),
    (("충격", "놀라", "놀람", "비명", "젖혀", "흠칫", "황당", "말도 안"), [{"동작": "들썩", "때": "말시작", "세기": 1.3, "길이초": 0.3}], "놀람에 어깨 들썩"),
    (("들떠", "들뜸", "신나", "외치", "외침", "환호", "달려", "급정지", "크게 웃", "활짝", "힘차", "까치발", "주먹을 높이"),
     [{"동작": "끄덕", "때": "말시작"}, {"동작": "들썩", "때": "말중간", "길이초": 0.35}], "들뜸 — 끄덕 + 들썩"),
    (("당당", "가슴 내", "거침없"), [{"동작": "들썩", "때": "말시작", "세기": 0.8, "길이초": 1.2}, {"동작": "끄덕", "때": "말끝"}], "당당 — 가슴 펴고 끝에 끄덕"),
    (("헛웃음", "어이없"), [{"동작": "들썩", "때": "말시작", "세기": 0.5, "길이초": 0.2}, {"동작": "갸웃", "때": "말중간", "방향": -1, "길이초": 1.0, "세기": 0.8}], "헛웃음 — 작은 들썩 + 갸웃"),
    (("인정", "동의", "수긍", "그렇지", "끄덕"), [{"동작": "끄덕", "때": "말끝"}], "끄덕"),
    (("의심", "갸웃", "기울", "궁금", "눈 가늘", "계산", "천진"), [{"동작": "갸웃", "때": "말중간", "방향": -1, "길이초": 0.9}], "고개 갸웃"),
    (("회피", "고개를 옆", "고개를 돌", "눈치", "머뭇", "조심"), [{"동작": "갸웃", "때": "말시작", "방향": 1, "길이초": 1.2, "세기": 0.7}], "고개를 살짝 돌림(회피)"),
    (("울먹", "서러", "훌쩍", "울컥", "눈물", "기죽", "기어들어"), [{"동작": "들썩", "때": "말시작", "세기": 0.5, "길이초": 0.25}, {"동작": "들썩", "때": "말중간", "세기": 0.5, "길이초": 0.25}], "기죽음·훌쩍임 — 작은 들썩 두 번"),
    (("다그", "몰아", "따지", "꾸짖", "삿대질"), [{"동작": "까딱", "때": "말시작", "세기": 1.6}, {"동작": "끄덕", "때": "말끝"}], "다그침 — 세게 까딱 + 끝 끄덕"),
    (("바람", "머리카락이 날", "창밖"), [{"동작": "바람", "때": "앞", "길이초": 0.6}], "바람 한 번(실외만)"),
]
STILL = ("담담", "무표정", "건조", "회상")   # 일부러 작게 — 사건 없이 숨만, 말 까딱도 끔
FREEZE = ("굳음", "굳은 채", "정지", "움직이지 않", "멈춤", "얼어")
OUTDOOR = ("거리", "길", "옥상", "공원", "마당", "바깥", "야외", "단지 앞", "놀이터", "시장")


def act_plan(texts, start_s, dur_s, spoken):
    """글 묶음 → (연기 목록, 근거, 멈춤 여부, 숨 끔 여부)."""
    t = " ".join(x for x in texts if x)
    if any(k in t for k in FREEZE):
        return [], "굳음: " + next(k for k in FREEZE if k in t), not spoken, True
    end = max(start_s + 0.6, min(dur_s, 4.0) - 0.5)
    at = {"앞": 0.3, "말시작": start_s + 0.05, "말중간": (start_s + end) / 2, "말끝": end}
    ev, why, seen = [], [], set()
    for keys, acts, name in ACT_RULES:
        if any(k in t for k in keys):
            for a in acts:
                if a["동작"] in seen: continue
                seen.add(a["동작"]); e = {k: v for k, v in a.items() if k != "때"}; e["초"] = round(at[a["때"]], 2); ev.append(e)
            why.append(name)
    if not ev and any(k in t for k in STILL): return [], "담담 — 숨만(말 까딱 끔)", False, "까딱끔"
    return ev, " · ".join(why) or "글에 몸짓 낱말 없음 — 숨·말 까딱만", False, False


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


def script_texts(sub):
    """자막 → (그 줄의 「연기」, 장면 「연기」, 장면 「장소」)."""
    d = json.load(open(SCRIPT, encoding="utf-8")); s = _norm(sub)
    for sc in d.get("장면") or []:
        for ln in sc.get("줄") or []:
            g = _norm(ln.get("글"))
            if g and s and (s in g or g in s): return ln.get("연기") or "", sc.get("연기") or "", sc.get("장소") or ""
    return "", "", ""


WHO = {"sin": "새신랑", "sae": "새댁", "eomma": "엄마", "banjang": "통장"}


def psy_texts(cut_no, who=None):
    """편집 컷 「05-1」 → 심리표 S05-01 에서 말하는 인물의 「겉」(다른 인물 몸짓이 섞이지 않게)."""
    if not os.path.exists(PSY): return ""
    try: a, b = cut_no.split("-"); key = f"S{int(a):02d}-{int(b):02d}"
    except Exception: return ""
    for z in json.load(open(PSY, encoding="utf-8")).get("줄") or []:
        if z.get("id") == key:
            P = z.get("인물") or {}; nm = WHO.get(who, who)
            if nm in P: return (P[nm] or {}).get("겉", "")
            return (P.get(z.get("누가")) or {}).get("겉", "") if z.get("누가") in P else " ".join((v or {}).get("겉", "") for v in P.values())
    return ""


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
        ln_act, sc_act, place = script_texts((c.get("자막") or [""])[0]); psy = psy_texts(c["컷"], item.get("인물"))
        ev, why, freeze, no_breath = act_plan([ln_act, psy], item["대사시작초"], float(c.get("길이초") or 4.0), (kind or "대사") == "대사")
        item["실내"] = not any(k in place for k in OUTDOOR)
        item["연기"] = ev; item["연기근거"] = f"{why} ← 각본 「{ln_act}」 · 심리 「{psy}」"
        if freeze: item["멈춤"] = True; item["연기근거"] = "움직임 없음 — " + item["연기근거"]
        if no_breath == "까딱끔": item["까딱끔"] = True
        elif no_breath: item.setdefault("층", {})["숨"] = False
        if not item["실내"] and not freeze and not any(e["동작"] == "바람" for e in ev):   # 실외: 바람 한 번(실내엔 이유 없는 바람 안 넣음)
            ev.insert(0, {"동작": "바람", "초": 0.3, "길이초": 0.6, "방향": 1}); item["연기근거"] = "실외 바람 한 번 · " + item["연기근거"]
        if kind and kind != "대사": notes.append(f"{gid}: 각본에서 「{kind}」 — 입 판 없이 눈 판만")
        if not ents: notes.append(f"{gid}: 주문 기록 없음 — 배치검수 없이(머리 자리는 그림 위쪽 가운데로 어림)")
        seen[gid] = item; cuts.append(item)
    table = {"회차": rn, "칸수": 96, "설명": "1화 대사 컷 층 움직임 2판(대표 「하나도 안 움직이네」 뒤). 눈·입 판(큐원 「부위만」) + 연기 지시(들썩·끄덕·갸웃·까딱·숨) → 96칸. 세기 「중」.",
             "기본": {"잡기": 3, "세기": "중", "상한": dict(LM.DEFAULT["상한"])}, "판지시문": {}, "컷": cuts}
    return table, notes


def upgrade(table):
    """이미 대표 컴퓨터에 올라간 움직임표(1판)에 2판 연기 지시·기본값을 덧씀(판 일감 이름·열쇠 그림 후보는 그대로 — 판 59장 주문이 안 바뀜)."""
    edit = {c["그림"]: c for c in json.load(open(EDIT, encoding="utf-8"))["컷"] if c.get("갈래") == "대사"}
    table["기본"] = {"잡기": 3, "세기": "중", "상한": dict(LM.DEFAULT["상한"])}
    notes = []
    for it in table["컷"]:
        c = edit.get(it["id"]) or {"컷": (it.get("편집컷") or [""])[0], "자막": [it.get("대사", "")], "길이초": 4.0}
        if it["id"] in FIRST: it.update(copy.deepcopy(FIRST[it["id"]]))
        for k in ("연기", "연기근거", "멈춤", "까딱끔"): it.pop(k, None)
        ln_act, sc_act, place = script_texts((c.get("자막") or [""])[0]); psy = psy_texts(c["컷"], it.get("인물"))
        ev, why, freeze, no_breath = act_plan([ln_act, psy], float(it.get("대사시작초") or 0.3), float(c.get("길이초") or 4.0), it.get("대사종류", "대사") == "대사")
        it["실내"] = not any(k in place for k in OUTDOOR); it["연기"] = ev; it["연기근거"] = f"{why} ← 각본 「{ln_act}」 · 심리 「{psy}」"
        if freeze: it["멈춤"] = True; it["연기근거"] = "움직임 없음 — " + it["연기근거"]
        if no_breath == "까딱끔": it["까딱끔"] = True
        elif no_breath: it.setdefault("층", {})["숨"] = False
        if not it["실내"] and not freeze and not any(e["동작"] == "바람" for e in ev):   # 실외: 바람 한 번(실내엔 이유 없는 바람 안 넣음)
            ev.insert(0, {"동작": "바람", "초": 0.3, "길이초": 0.6, "방향": 1}); it["연기근거"] = "실외 바람 한 번 · " + it["연기근거"]
        notes.append(f"{it['id']}: {'멈춤' if freeze else ', '.join(e['동작'] for e in ev) or '숨·까딱만'} — {why}")
    table["설명"] = "1화 대사 컷 층 움직임 2판(대표 「하나도 안 움직이네」 뒤). 눈·입 판(큐원 「부위만」) + 연기 지시(들썩·끄덕·갸웃·까딱·숨) → 96칸. 세기 「중」."
    return table, notes


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--주문", default=""); ap.add_argument("--바탕", default=""); ap.add_argument("--출력", required=True); ap.add_argument("--회차", default="s01L움직임1")
    a = ap.parse_args(); rn = a.회차; out = a.출력
    if a.바탕: table, notes = upgrade(json.load(open(a.바탕, encoding="utf-8"))); rn = table.get("회차") or rn
    else: table, notes = build([p for p in a.주문.split(",") if p], rn)
    for sub in ("주문", "요청_줄뒤", "코드", os.path.join("코드", "도구")): os.makedirs(os.path.join(out, sub), exist_ok=True)
    json.dump(table, open(os.path.join(out, "주문", rn + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    reqs = [("1_" + rn + "_판.json", {"작업": "실행", "파일": "움직임", "인자": ["판", rn]}),
            ("2_" + rn + "_영상.json", {"작업": "실행", "파일": "움직임", "인자": ["영상", rn]})]
    for nm, j in reqs: json.dump(j, open(os.path.join(out, "요청_줄뒤", nm), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    shutil.copyfile(os.path.join(ART_CODE, "layer_motion.py"), os.path.join(out, "코드", "layer_motion.py"))
    shutil.copyfile(os.path.join(HERE, "움직임.py"), os.path.join(out, "코드", "도구", "움직임.py"))
    _, jobs, _ = LM.plate_jobs(table, rn, art=r"D:\art_train", exists=lambda p: True)
    move = {"설명": [f"층 나눠 움직이기 2판: 1화 대사 컷 {len(table['컷'])}장의 눈·입 판 {len(jobs)}장(큐원 「부위만」, 1판과 같은 일감 — 이미 그린 판은 건너뜀) → 연기 지시대로 컷마다 96칸·mp4·판정(「보이나」 포함).",
                     "1판과 바뀐 점: 상한(머리카락 머리 폭 10%·최대 40화소, 옷자락 20, 숨 6+몸통 늘임), 연기 지시(들썩·끄덕·갸웃·까딱), 가닥 무리 5갈래, 배경 메움, 자체검사 경로 비교 고침(대표 컴퓨터 실패 항목 「판 일감」 — 저장소 파일 없이 돎).",
                     "D:\\art_train\\_임시\\움직임1요청\\ 에 보류해 둔 요청 두 개는 지우고 이 묶음의 요청_줄뒤 두 개를 넣음(내용 같음, 순서 1 판 → 2 영상).",
                     "요청은 「먼저」 없이 줄 뒤에 섬. 1 판(그래픽 카드, 장마다 약 40~60초 + 모델 올리기 약 3분) → 2 영상(그래픽 카드 없이, 컷마다 약 30초~1분).",
                     "qwen_edit.py 는 바꾸지 않음(지금 도는 판 그대로 _ep_batch 를 빌려 씀). art_jobs.py 는 「실행」 → 코드\\도구\\움직임.py 그대로. scipy 는 대표 컴퓨터 파이썬 3.15 에 이미 있음(1.18.1)."] + notes,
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
