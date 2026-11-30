# -*- coding: utf-8 -*-
r"""1화 본편 3차 주문 — 「배경판만 다시 그리고 인물은 합성만 다시」(2026-12-01 기술 감독). 저장소 쪽에서만 돈다(그림 프로그램 없이).

까닭: 본편 2차(04:08~)가 인물 흰 바탕 그림을 먼저 확보하는 중이다. 배경판(살림 뼈대·간판 인쇄물·밤 색·학습 파일 끔·k09e 높은 부감)만 고쳐 다시 그리고,
인물은 2차·1차가 이미 그린 흰 바탕 그림(<id>_흰바탕.png)을 가져와 합성만 다시 한다(qwen_edit 「합성만」). 카메라가 바뀐 k09e_시점만 새로 그린다.

입력
  --입체 <폴더>        새로 뽑은 입체(<폴더>/s01L/<장소>/<컷>_* · <폴더>/s01L_시점/<장소>/<컷>_*) — 이 폴더에 든 컷이 곧 3차 대상
  --옛주문 <폴더,…>    본편 1차·2차 주문 폴더(배포_본편1/주문, 배포_본편2/주문) — 판 주문·인물 주문을 여기서 가져와 고침
  --출력 <폴더>        주문/ · 요청_맨마지막/ · 점검.json

대표 컴퓨터 입체 자리는 2차가 쓰는 입체\s01L\ 을 덮지 않게 입체\s01L본편3\ · 입체\s01L본편3_시점\ 로 따로 둔다(인형층은 같은 값 — 뽑을 때 대조함).
  python 본편3주문.py --입체 … --옛주문 …,… --출력 …
"""
import copy, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import bg_orders as BO

RN = {"본": "s01L본편3", "시점": "s01L본편3_시점"}
GEO = {"본": ("입체/s01L/", "입체/s01L본편3/"), "시점": ("입체/s01L_시점/", "입체/s01L본편3_시점/")}
SRC_WHITE = {"본": ["결과/s01L본편_화그림_평가용/완성", "결과/s01L본편1_화그림_평가용/완성"],
             "시점": ["결과/s01L본편_시점_화그림_평가용/완성", "결과/s01L본편1_시점_화그림_평가용/완성"]}
NEW_DRAW = {"k09e_시점"}   # 카메라가 바뀐 장(조감 → 높은 부감) — 인형층이 달라 새로 그림
# 이미 눈 판정을 통과한 판은 다시 그리지 않고 인쇄물만 붙임(painter 「원판붙임」) — 본편 1차 통과 k04a(준공표지가 작게 보임)
PASTE_ONLY = {"k04a": "결과/s01L본편1_배경판/완성/s01L-배경-아파트앞-오후-k04a.png"}

# k09e_시점: 바로 위(89도) → 높은 부감(약 60도). 카메라는 식탁 북쪽 높이에서 남쪽을 봄(부엌은 카메라 뒤) — 판 지시어의 조감·부엌 문장을 바꿈
K09E_FIG = ("Keep the same two characters as the reference images. High-angle view looking down steeply at about 60 degrees at a dining area at night: "
            "the woman from <image1> sits at the right side of a dining table with her arms folded on the table and a flat bored face, "
            "the man from <image2> with round glasses stands stiffly at the left of the table, frozen, his face drained of color. "
            "Gaze: they look at each other, nobody looks at the camera. Framing rule: seen from above at a steep angle, both faces, heads and shoulders are clearly visible and large, "
            "their whole bodies down to the feet are in the frame.")
K09E_PLATE = [(r"bird's-eye view looking straight down from directly above", "high-angle view looking down steeply at about 60 degrees"),
              (r"Seen from directly above with the ceiling removed; outside the room walls is plain solid black\.", "Seen from high above with the ceiling removed; one wall of the room is visible at the top of the picture."),
              (r"Behind it a real lived-in kitchen:[^.]*\.", "The kitchen counter is behind the camera and not visible; the far wall has faded floral wallpaper.")]


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a else d
def _load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)
def _dump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)


def new_cuts(root):
    """입체 폴더 → {종류(본/시점): {컷: (장소, 배경카메라 사전)}}."""
    out = {"본": {}, "시점": {}}
    for kind, sub in (("본", "s01L"), ("시점", "s01L_시점")):
        for p in sorted(glob.glob(os.path.join(root, sub, "*", "*_배경카메라.json"))):
            k = os.path.basename(p)[:-len("_배경카메라.json")]
            out[kind][k] = (os.path.basename(os.path.dirname(p)), _load(p))
    return out


def old_orders(dirs):
    """옛 주문 폴더들 → (판 주문 목록, 인물 항목 {id: (항목, 주문 머리)}, 풍경 {id: 항목})."""
    plates, figs, scen = [], {}, {}
    for d in dirs:
        for p in sorted(glob.glob(os.path.join(d, "*_배경판.json"))):
            for o in _load(p).get("주문") or []:
                if not o["id"].endswith("-셀채색끔"): plates.append(o)
        for p in sorted(glob.glob(os.path.join(d, "*_화그림.json"))):
            f = _load(p); head = {k: v for k, v in f.items() if k not in ("그림", "풍경")}
            for g in f.get("그림") or []: figs.setdefault(g["id"], (g, head))
            for s in f.get("풍경") or []: scen.setdefault(s["id"], s)
    return plates, figs, scen


def _regeo(v, kind):
    a, b = GEO[kind]
    if isinstance(v, str): return v.replace(a, b)
    if isinstance(v, dict): return {k: _regeo(x, kind) for k, x in v.items()}
    if isinstance(v, list): return [_regeo(x, kind) for x in v]
    return v


def plate_of(plates, cut):
    for o in plates:
        if cut in (o.get("컷") or []): return o
    return None


def build(root, old_dirs):
    cuts = new_cuts(root); plates, figs, scen = old_orders(old_dirs)
    res = {}; miss = []
    for kind in ("본", "시점"):
        rn = RN[kind]; prn = rn + "_배경판"; P, F, SC = [], [], []
        done_plates = {}
        for cut, (place, cam) in sorted(cuts[kind].items()):
            o0 = plate_of(plates, cut)
            if not o0: miss.append(f"{cut}: 옛 판 주문 없음"); continue
            if o0["id"] not in done_plates:
                o = BO.plate_fix(_regeo(copy.deepcopy(o0), kind), cam)
                o["컷"] = [k for k in o0["컷"] if k in cuts[kind]] or [cut]
                if cut in NEW_DRAW:
                    for a, b in K09E_PLATE: o["지시어_추가"] = re.sub(a, b, o["지시어_추가"])
                    o["장면"] = (o.get("장면") or "").replace("조감", "높은 부감")
                o["_3차"] = "본편 3차 배경판 다시(살림 뼈대·간판 인쇄물·밤 색·학습 파일 끔)"
                if cut in PASTE_ONLY:
                    o = dict(_regeo(copy.deepcopy(o0), kind), 원판붙임=PASTE_ONLY[cut], 인쇄물붙이기=o.get("인쇄물붙이기"), 컷=o["컷"],
                             _3차="본편 1차 통과 판 — 다시 그리지 않고 인쇄물만 붙임")
                P.append(o); done_plates[o0["id"]] = o
            plate_path = f"결과/{prn}/완성/{done_plates[o0['id']]['id']}.png"
            if cut in figs:
                g = _regeo(copy.deepcopy(figs[cut][0]), kind); g["배경판"] = plate_path
                if cut in NEW_DRAW: g["새로그림"] = True; g["지시문"] = K09E_FIG; g["비고"] = "시점 묶음 「조감」 사람 있음 → 높은 부감 60도(본편 1차 바로 위는 사람이 점 두 개로 뭉개짐) — 새로 그림"
                F.append(g)
            elif cut in scen:
                s = _regeo(copy.deepcopy(scen[cut]), kind); s["배경판"] = plate_path; SC.append(s)
            else: miss.append(f"{cut}: 옛 인물·풍경 주문 없음(판만 그림)")
        head = copy.deepcopy(next((figs[g["id"]][1] for g in F if g["id"] in figs), {}))
        head.update({"화": rn, "합성만": True, "흰바탕가져옴": SRC_WHITE[kind], "합성뒤검사": True, "변형끔": True, "기준다시": [],
                     "설명": "본편 3차: 배경판만 다시(살림 뼈대·간판 인쇄물·밤 색·학습 파일 끔) + 인물은 2차·1차 흰 바탕 그림을 가져와 합성만 다시. "
                             "「새로그림」 장(카메라가 바뀐 k09e_시점)만 새로 그림. 원본이 없는 장은 그리지 않고 합성만_요약.json 「원본없음」에 적음."})
        res[kind] = {"판": {"회차": prn, "설명": "본편 3차 배경판(살림 뼈대 3D · 간판 빈 판 + 인쇄물 붙이기 · 밤 색 완화 · 공개:셀채색 끔)", "주문": P},
                     "인물": dict(head, 그림=F, 풍경=SC)}
    return res, miss


def audit(res, cuts):
    bad = []; rows = {}
    for kind, r in res.items():
        for o in r["판"]["주문"]:
            if o.get("학습파일") and not o.get("원판붙임"): bad.append(f"{o['id']}: 학습 파일 남음 {o['학습파일']}")
            if "참고토큰" in o and any(kk in o["id"] for kk in ("-방-", "-현관-", "-거실-")): bad.append(f"{o['id']}: 살림 장소에 옛 참고토큰")
            for k in ("깊이", "윤곽", "색밑그림"):
                g = (o.get(k) or {}).get("그림", "")
                if g and GEO[kind][1] not in g: bad.append(f"{o['id']}: {k} 경로가 3차 입체가 아님 {g}")
            cam = cuts[kind].get(o["컷"][0], (None, {}))[1]
            rows[o["id"]] = {"살림": len(((cam or {}).get("살림") or {}).get("넣음") or []), "붙일면": (o.get("인쇄물붙이기") or {}).get("면")}
        for g in r["인물"]["그림"]:
            for k in ("인형층", "배경카메라", "배치검수", "앞가림", "바닥마스크"):
                if GEO[kind][1] not in (g.get(k) or ""): bad.append(f"{g['id']}: {k} 경로가 3차 입체가 아님")
            if not g["배경판"].startswith(f"결과/{RN[kind]}_배경판/"): bad.append(f"{g['id']}: 배경판 자리 {g['배경판']}")
    return bad, rows


def main(a):
    root = _arg(a, "--입체"); out = _arg(a, "--출력"); dirs = (_arg(a, "--옛주문") or "").split(",")
    res, miss = build(root, dirs); cuts = new_cuts(root)
    reqs = []
    for kind in ("본", "시점"):
        r = res[kind]
        if r["판"]["주문"]: _dump(os.path.join(out, "주문", r["판"]["회차"] + ".json"), r["판"]); reqs.append({"작업": "그리기", "회차": r["판"]["회차"], "단계": "완성", "먼저": True})
    for kind in ("본", "시점"):
        r = res[kind]
        if r["인물"]["그림"] or r["인물"]["풍경"]: _dump(os.path.join(out, "주문", RN[kind] + "_화그림.json"), r["인물"]); reqs.append({"작업": "큐원", "회차": RN[kind] + "_화그림", "먼저": True})
    for i, q in enumerate(reqs, 1): _dump(os.path.join(out, "요청_맨마지막", f"{i}_{q['회차']}.json"), q)
    bad, rows = audit(res, cuts)
    summ = {"배경판": sum(len(r["판"]["주문"]) for r in res.values()), "인물합성": sum(len(r["인물"]["그림"]) for r in res.values()),
            "풍경": sum(len(r["인물"]["풍경"]) for r in res.values()), "새로그림": sorted(NEW_DRAW & {g["id"] for r in res.values() for g in r["인물"]["그림"]}),
            "컷": {k: sorted(cuts[k]) for k in cuts}, "요청": [q["회차"] for q in reqs], "빠짐": miss, "점검걸림": bad, "판별": rows}
    _dump(os.path.join(out, "점검.json"), summ)
    print(f"배경판 {summ['배경판']} · 인물 합성 {summ['인물합성']} · 풍경 {summ['풍경']} · 새로 그림 {summ['새로그림']} · 요청 {summ['요청']} · 빠짐 {len(miss)} · 점검 걸림 {len(bad)}")
    for x in miss + bad: print("  ", x)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
