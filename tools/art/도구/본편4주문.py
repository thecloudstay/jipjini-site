# -*- coding: utf-8 -*-
r"""1화 본편 4차 주문 — 「엄마 설정표 → 엄마·인형 남은 컷만 인물 다시 그리기」(2026-12-01 기술 감독). 저장소 쪽에서만 돈다(그림 프로그램 없이).

까닭(원인 확정은 점검.json 「원인」):
  ① 인형층에 서 있는데 주문의 인물·함께에 없는 사람 → 큐원이 민무늬 인형으로 남기거나 엉뚱한 사람으로 그림(k01b·k03c·k06d·k06g)
  ② 지시문 그림 번호가 인물 차례와 뒤바뀜 → 새댁 자리에 파란 옷 남자(k03f·k03f_시점)
  ③ 인형이 주문에 있어도 큐원이 인형을 남기고 사람을 옆에 그림(k05d·k02e) — 흰 바탕 검사 「인형 색 남음」으로 다시 그림
  ④ 엄마 설정 신설(검은 올림머리·안경 없음) — 지금 엄마 컷은 옛 기준(회색 머리·둥근 안경)으로 그려짐
배경판은 다시 그리지 않는다(본편 3차 판, 3차에 없던 컷은 2차 판). 인물만 흰 바탕에 다시 그려 합성.

입력
  --옛주문 <폴더,…>   본편 3차·2차·1차 주문 폴더(앞 폴더가 먼저) — 같은 컷은 앞 폴더 항목을 씀
  --입체맵 <자리=폴더;…>  주문의 입체 경로 머리(입체/s01L본편3 등) → 이 작업 공간의 사본 폴더(검수·인형층 읽기, 지운 사본 미리 보기)
  --출력 <폴더>        주문/ · 요청_맨마지막/ · 점검.json
  python 본편4주문.py --옛주문 … --입체맵 … --출력 …
"""
import copy, glob, json, os, re, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.dirname(HERE))
import qwen_edit as Q

RN = {"본": "s01L본편4", "시점": "s01L본편4_시점"}
MUST = ["k01b", "k02e", "k03c", "k03f", "k05d", "k10a", "k10b", "k10c", "k10d", "k10e", "k10f", "k10g"]   # 총감독 지시(10장면 전부 포함)
REVIEW = os.path.join(ROOT, "art", "점검", "검수_s01L_컷별.json")   # 조감독 검수(2026-12-01) — 「다시 그리기」·「교체 예정」 중 인물이 걸린 컷
# 다시 그릴 차례(조감독 요약 6절 — 인물·인형 결함 심함 3 먼저, 엄마 묶음, 그다음 나머지)
PRIORITY = ["k13e", "k06g", "k11a", "k06d", "k03c", "k12c", "k12b", "k03b", "k09e_시점", "k01b", "k05d", "k03f", "k03f_시점",
            "k02e", "k10a", "k10a_시점", "k10b", "k10c", "k10e", "k10g", "k10d", "k09f", "k08c", "k13c", "k10f"]
# 검수 「다시 그리기 지시」 중 인물 그림으로 풀 수 있는 것(영어 지시문에 덧붙임). 배치(3D)·배경판이 바뀌어야 하는 것은 점검.json 「배치·배경 몫」에 남김
ADD = {"k03b": "The woman holds the contract paper with both hands in front of her chest, tears running down her cheeks and a happy smiling mouth. Both of the man's hands are fully visible.",
       "k09e_시점": "Both of the woman's arms and hands are fully visible on the table top. Both of the man's slippers are black.",
       "k10b": "Her outstretched arm and the tip of her pointing finger stay fully inside the frame.",
       "k10c": "Leave only a small margin above the top of her head.",
       "k10g": "The woman's whole face, both eyes included, is inside the frame.",
       "k12b": "Both of his hands are visible, one holding a smartphone; his body leans forward as he skids to a sudden stop.",
       "k13e": "Both of them are asleep side by side with their heads resting on their folded arms, seen from behind; the man is asleep too and does not look at the camera.",
       "k11a": "There is only one laptop.",
       "k13c": "No people at all. One worn highlighter pen, one open laptop with plain blank keys, one tape measure.",
       "k08c": "A close-up of one index finger pressing the Enter key, a hand with five fingers and the cuff of a cream knit sleeve."}
LAYOUT_TODO = {"k06g": "각본대로 통장이 앞, 부부는 뒤쪽에 작게·바닥에 서게 — 3D 배치를 바꿔야 함(이번엔 인물 이음선만 고침, 통장 인형은 기준 그림 자리가 없어 지움)",
               "k10a": "초록·검은 상자(배경판)와 새댁 위치 — 배경판·배치 다시(세트 방식 뒤)", "k03c": "새댁 상반신 컷으로 — 3D 끼워 넣기 배치를 바꿔야 함",
               "k09f": "얼굴이 가로 0.60~0.92 안 — 합성 머리 맞춤에 얼굴 안전 여백 5%를 넣음(근본은 3D 배치 안전 여백)", "k10d": "소파 모양·거실 색 — 배경판(세트 방식 뒤)",
               "k12b": "의자·장이 상자 — 배경판(세트 방식 뒤)", "k13e": "창밖 해돋이·식탁 — 배경판", "k11a": "어두운 거실·시계 3시 — 배경판",
               "k05d": "검수는 「왼쪽 인형을 새신랑으로」라 했으나 3D 배치에 새신랑은 화면 밖(보이는 비율 0)이고 남은 것은 새댁 인형 — 새댁 혼자 컷으로 다시 그림"}
REF_IMPORT = [{"그림": "결과/설정_eomma/완성/설정-eomma-01.png", "이름": "엄마_가안.png", "까닭": "설정표 앞모습 전신 — 대표 승인 전 가안. 승인 뒤 고른 그림을 규격서\\인물\\eomma_기준.png 로 넣으면 그것을 씀"}]
LEDGER = os.path.join(ROOT, "art", "의상", "의상대장.json"); TABLE = os.path.join(ROOT, "art", "의상", "장면별의상표_s01L.json")


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a else d
def _load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)
def _dump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)


def latest_items(dirs):
    """→ {id: (항목, 머리, 종류 본/시점, 출처 폴더)} — 앞 폴더 우선."""
    out = {}
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(d, "*_화그림.json"))):
            f = _load(p); head = {k: v for k, v in f.items() if k not in ("그림", "풍경")}
            kind = "시점" if "_시점_" in os.path.basename(p) else "본"
            for g in f.get("그림") or []: out.setdefault(g["id"], (g, head, kind, d))
    return out


def mirror(mp):
    """주문의 입체 경로 머리 → 이 작업 공간 사본으로 잇는 임시 art_train(심볼 링크)."""
    root = tempfile.mkdtemp(prefix="art4_")
    for k, v in mp.items():
        dst = os.path.join(root, k); os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(v) and not os.path.exists(dst): os.symlink(os.path.abspath(v), dst)
    return root


# ── 신발: 의상 대장 「안팎」 규칙(장면별의상표 → 벌 → 지시어_신발) ──────────────────────────────
def _side(v):
    v = str(v or "")
    if v.startswith(("바깥", "밖")) or (v.startswith("현관") and ("신은" in v or "신발" in v)): return "바깥"
    if v.startswith(("실내", "안", "현관")): return "실내"
    return None


def outfit_of(cut, who, T):
    """장면별의상표 → (벌 번호, 근거). 컷이 든 장면의 「입는것」에서 그 인물(컷별 칸 「k02d·k02e」도 읽음)."""
    base = re.sub(r"_시점.*$", "", cut)
    for sc in T.get("장면") or []:
        if base not in (sc.get("컷") or []): continue
        iw = sc.get("입는것") or {}
        if isinstance(iw.get(who), dict) and iw[who].get("벌"): return iw[who]["벌"], f"{sc.get('장면')}장면 표"
        for k, v in iw.items():
            if isinstance(v, dict) and base in re.split(r"[·・,\s]+", k) and isinstance(v.get(who), dict) and v[who].get("벌"): return v[who]["벌"], f"{sc.get('장면')}장면 표({k})"
        return None, f"{sc.get('장면')}장면 표에 {who} 없음"
    return None, "표에 컷 없음"


def shoes_for(g, L, T):
    """→ ({인물: 신발 낱말}, {인물: 근거}). 안팎이 없으면(무대 등) 빈 사전."""
    side = _side(g.get("안팎")); out, why = {}, {}
    if not side: return out, why
    for w in Q.ep_who(g):
        P = (L.get("인물") or {}).get(w) or {}
        if not P.get("벌"): continue
        no, src = outfit_of(g["id"], w, T)
        if not no:   # 표에 없으면 같은 사람의 기본 벌(실내 -01, 바깥 -02)로 — 근거에 「추정」
            no = f"{w}-01" if side == "실내" else f"{w}-02"; src += " → 추정 " + no
        b = next((x for x in P["벌"] if x.get("번호") == no), None)
        s = ((b or {}).get("지시어_신발") or {}).get(side)
        if s: out[w] = s; why[w] = f"{no} {side}({src})"
        else: why[w] = f"{no} {side} 신발 낱말 없음({src}) — 생활규칙 낱말"
    return out, why


REV = {}
def load_review(path=REVIEW):
    """검수 컷별 → {컷(시점판은 _시점): 「등급·대상」}. 인물만·둘 다·교체 예정만."""
    try: d = _load(path)
    except Exception: return {}
    out = {}
    for k, v in (d.get("컷") or {}).items():
        if v.get("등급") == "교체 예정" or (v.get("등급") == "다시 그리기" and v.get("대상") in ("인물만", "둘 다")):
            out[k + ("_시점" if "시점" in str(v.get("판")) else "")] = f"{v.get('등급')}·{v.get('대상') or '엄마'}"
            REVIEW_TXT[k + ("_시점" if "시점" in str(v.get("판")) else "")] = v.get("다시그리기")
    return out
REVIEW_TXT = {}

def choose(items, art):
    """다시 그릴 컷: 지시 + 엄마가 나오는 컷 + 인형층에 주문에 없는 사람이 있는 컷 + 그림 번호가 뒤바뀐 컷."""
    pick = {}
    for k, (g, head, kind, d) in items.items():
        why = []
        if k in MUST: why.append("지시")
        if k in REV: why.append("검수 " + REV[k])
        if "엄마" in Q.ep_who(g): why.append("엄마 나옴")
        ck = Q._load_json(os.path.join(art, g["배치검수"])) if g.get("배치검수") else None
        if ck and Q.ep_cast(g, ck)["기록"]: why.append("인형층에 주문에 없는 사람")
        if Q.ep_fix_refs(g.get("지시문") or "", Q.ep_who(g))[1]: why.append("그림 번호 뒤바뀜")
        if why: pick[k] = why
    return pick


def build_item(g, art, L, T):
    """옛 항목 → 4차 항목 + 점검 줄."""
    n = copy.deepcopy(g)
    for k in ("새로그림", "원본id", "_3차", "_지시문출처"): n.pop(k, None)
    row = {"컷": n["id"]}
    fx, chg = Q.ep_fix_refs(n.get("지시문") or "", Q.ep_who(n))
    if chg: n["지시문"] = fx; n["_번호고침"] = chg; row["번호고침"] = chg
    ck = Q._load_json(os.path.join(art, n["배치검수"])) if n.get("배치검수") else None
    if ck:
        cs = Q.ep_cast(n, ck)
        if cs["기록"]:
            n["함께"] = cs["함께"]
            if cs["안그림"]: n["안그림"] = cs["안그림"]
            n["_출연고침"] = cs["기록"]; row["출연"] = cs["기록"]
    sh, why = shoes_for(n, L, T)
    if sh: n["신발"] = sh
    row["신발"] = why
    if ADD.get(n["id"]): n["지시문"] = n["지시문"].rstrip() + " " + ADD[n["id"]]; row["검수덧붙임"] = ADD[n["id"]]
    if REVIEW_TXT.get(n["id"]): n["_검수지시"] = REVIEW_TXT[n["id"]]
    if LAYOUT_TODO.get(n["id"]): n["_배치배경몫"] = LAYOUT_TODO[n["id"]]; row["배치배경몫"] = LAYOUT_TODO[n["id"]]
    n["_4차"] = "본편 4차: 인물만 다시 그림(배경판은 그대로)"
    return n, row


def prompt_check(n, art):
    """이 항목의 흰 바탕 지시문을 조립해(그림 프로그램 없이) 신발·엄마 문장·번호를 확인 → (지시문, 걸림 목록)."""
    old = Q.ART; Q.ART = art
    try:
        g = dict(n)
        if g.get("안그림"):   # 지운 사본을 실제로 만들어 그 검수로 조립(발 보임 판정이 지운 사람에 끌리지 않게)
            er = Q.ep_erase_cast(g, g["id"], g["안그림"], art)
            if er: g.update({k: v for k, v in er.items() if k != "지운화소"})
        p = Q.ep_canvas(dict(g, 배치캔버스=True), bool(Q.ep_with(g)))
    finally: Q.ART = old
    bad = []
    who = Q.ep_who(n); feet = None
    try:
        old = Q.ART; Q.ART = art; feet = Q.ep_feet_in_frame(g)
    finally: Q.ART = old
    if feet:
        if "Footwear rule" not in p: bad.append("발이 보이는데 신발 문장 없음")
        for w, s in (n.get("신발") or {}).items():
            if s not in p: bad.append(f"{w} 신발 「{s}」 없음")
        side = _side(n.get("안팎"))
        nouns = {"sae": "woman", "sin": "man", "엄마": "mother"}
        for w in who:
            m = re.search(r"the " + nouns.get(w, "x") + r" wears ([^;.]*)", p)
            if not m: continue
            if side == "실내" and re.search(r"sneakers|pumps|flats|outdoor shoes", m.group(1)): bad.append(f"실내인데 {w} 바깥 신발 「{m.group(1)}」")
            if side == "바깥" and re.search(r"slippers|socks|no shoes|barefoot|pantyhose", m.group(1)): bad.append(f"바깥·현관(신은 채)인데 {w} 실내 신발 「{m.group(1)}」")
    if "엄마" in who and "never wears glasses" not in p: bad.append("엄마 고정 설정 문장 없음")
    if "older woman" in p: bad.append("엄마를 older woman 으로 부름(회색 머리로 끌림)")
    return p, bad, feet


def main(a):
    dirs = (_arg(a, "--옛주문") or "").split(","); out = _arg(a, "--출력")
    mp = dict(x.split("=", 1) for x in (_arg(a, "--입체맵") or "").split(";") if "=" in x)
    art = mirror(mp); L, T = _load(LEDGER), _load(TABLE)
    REV.update(load_review())
    items = latest_items(dirs); pick = choose(items, art)
    res = {"본": [], "시점": []}; heads = {}; rows = []; bad_all = []
    for k in sorted(pick, key=lambda k: (PRIORITY.index(k) if k in PRIORITY else 99, k)):
        g, head, kind, d = items[k]
        n, row = build_item(g, art, L, T); row.update({"까닭": pick[k], "출처": os.path.basename(os.path.dirname(d.rstrip("/"))), "배경판": n.get("배경판")})
        p, bad, feet = prompt_check(n, art); row["발보임"] = feet; row["걸림"] = bad
        if bad: bad_all += [f"{k}: {b}" for b in bad]
        res[kind].append(n); heads.setdefault(kind, head); rows.append(row)
    # 신발 다시 확인(지시 C): 모든 컷 — 4차 조립(의상 대장) 기준으로 실내·바깥 신발 문장이 빠짐없는지
    shoe_rows = []
    for k, (g, head, kind, d) in sorted(items.items()):
        n, _ = build_item(g, art, L, T)
        p, bad, feet = prompt_check(n, art)
        if feet: shoe_rows.append({"컷": k, "안팎": n.get("안팎"), "신발": n.get("신발"), "걸림": bad})
    shoe_bad = [r for r in shoe_rows if r["걸림"]]
    reqs = [{"작업": "그리기", "회차": "설정_eomma", "단계": "완성", "먼저": True}]
    for kind in ("본", "시점"):
        if not res[kind]: continue
        h = {k: v for k, v in copy.deepcopy(heads[kind]).items() if k not in ("합성만", "흰바탕가져옴", "합성뒤검사", "설명")}
        h.update({"화": RN[kind], "기준다시": [], "변형끔": True, "따름재시도": 2, "기준가져오기": REF_IMPORT,
                  "설명": "본편 4차: 엄마 설정표(설정_eomma) 앞모습을 엄마_가안 기준으로 가져와, 엄마 컷·인형이 남은 컷의 인물만 흰 바탕에 다시 그려 본편 3차(없으면 2차) 배경판에 합성. "
                          "인형층에 주문에 없는 사람은 함께에 넣거나 지운 사본으로(안그림), 그림 번호는 인물 차례로, 신발은 의상 대장 벌의 지시어_신발. 흰 바탕 검사 「인형 색 남음」이면 씨앗 바꿔 다시(2번까지)."})
        _dump(os.path.join(out, "주문", RN[kind] + "_화그림.json"), dict(h, 그림=res[kind], 풍경=[]))
        reqs.append({"작업": "큐원", "회차": RN[kind] + "_화그림", "먼저": True})
    for i, q in enumerate(reqs, 1): _dump(os.path.join(out, "요청_맨마지막", f"{i}_{q['회차']}.json"), q)
    summ = {"다시그림": {k: [x["id"] for x in v] for k, v in res.items()}, "장수": {"설정표": 7, "본": len(res["본"]), "시점": len(res["시점"])},
            "요청": [q["회차"] for q in reqs], "컷": rows, "점검걸림": bad_all,
            "신발확인": {"발보이는컷": len(shoe_rows), "걸림": shoe_bad, "표": shoe_rows}}
    _dump(os.path.join(out, "점검.json"), summ)
    print(f"다시 그림: 본 {len(res['본'])} {[x['id'] for x in res['본']]} · 시점 {len(res['시점'])} {[x['id'] for x in res['시점']]}")
    for r in rows: print("  ", r["컷"], r["까닭"], "| 출연", r.get("출연") or "-", "| 번호", r.get("번호고침") or "-", "| 신발", r["신발"] or "-", "| 걸림", r["걸림"] or "-")
    print(f"신발 확인: 발 보이는 컷 {len(shoe_rows)} · 걸림 {len(shoe_bad)}")
    for r in shoe_bad: print("   ", r["컷"], r["걸림"])
    return 0 if not bad_all and not shoe_bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
