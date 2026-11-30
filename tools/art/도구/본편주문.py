# -*- coding: utf-8 -*-
r"""1화 본편 주문 두 묶음 만들기(2026-12-01 기술 감독) — 저장소 쪽에서만 돈다(그림 프로그램 없이). 대표 컴퓨터에서는 만든 주문만 쓴다.

「본편 1차」(A): 장소마다 열쇠 컷 1개 + 시점판 3컷(대원경 k03a · 조감 k09e · 단지 전경 k13a 시작·끝)과 k04a(사람별 합성 첫 확인) · k12e(0330 통과 컷, 고친 것 되풀이 확인)
「본편 2차」(B): 나머지 전체(본편 64컷 배경판 + 인물, 시점판 12컷) — A 가 통과하면 그대로 넣음. 요청은 배경판 → 인물 차례.
같은 판을 쓰는 컷(bg_orders 공유 묶음)은 판을 A 에서 그렸으면 B 인물 주문이 A 판 자리를 가리킨다(두 번 그리지 않음).

입력
  --입체 <폴더>        scene3d_bg 로 뽑은 입체(<폴더>/s01L/<장소>/<컷>_* · <폴더>/s01L_시점/<장소>/<컷>_*)
  --화그림 <json>      컷 지시문 원본(s01L_화그림_배치맞춤.json)
  --동작 <json>        동작 기록 자세로 바뀐 컷의 지시문(art/주문/s01L동작_화그림.json) — 지시문만 덮어씀
  --통과 <json>        이미 눈 판정을 통과한 주문(배포_0330 s01L확인0330_화그림.json) — 같은 컷의 지시문·씨앗을 그대로
  --배경 <json>        본편 배경 주문(art/주문/s01L_배경.json)
  --시점화그림 <json> --시점배경 <json>   3D 감독 시점 묶음 주문(배포_시점)
  --배치 <폴더>        배치 파일(재질) — art/배치_동작
  --출력 <폴더>        여기에 A/ · B/ 하위 폴더로 주문·요청·점검을 씀

  python 본편주문.py --입체 … --화그림 … --동작 … --통과 … --배경 … --시점화그림 … --시점배경 … --배치 … --출력 …
"""
import copy, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import bg_orders as BO

A_MAIN = ["k01c", "k02c", "k04a", "k05c", "k10a", "k12e"]          # 방·무대·아파트앞(사람별 합성)·현관(신발 신은 채)·거실·식탁(0330 통과 컷)
A_VIEW = ["k03a_시점", "k09e_시점", "k13a_시점", "k13a_시점끝"]     # 대원경·조감·단지 전경(훑기 시작·끝)
LORA_CMP = "k04a"   # 「공개:셀채색」(허가대장 13번 확인 필요) 끈 비교판 1장 — 이용 조건이 끝내 확인되지 않을 때 갈아탈 수 있는지 그림으로 보려고
RN = {"A": ("s01L본편1", "s01L본편1_시점"), "B": ("s01L본편", "s01L본편_시점")}
LORA_NOTE = "공개:셀채색(허가대장 13번) 이용 조건 확인 전 — 본편 판정용. 올리는 영상에 쓰기 전 허가 확인 또는 셀채색끔 판으로 바꿈"


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a else d
def _load(p):
    with open(p, encoding="utf-8") as f: return json.load(f)
def _dump(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)


def main_hwa(base, motion, passed):
    """본편 화그림: 원본 지시문 → 동작 컷 지시문 덮어씀 → 통과 컷 지시문·씨앗."""
    h = copy.deepcopy(base); items = {g["id"]: g for g in h["그림"]}
    for g in (motion or {}).get("그림") or []:
        if g["id"] in items and g.get("지시문"): items[g["id"]]["지시문"] = g["지시문"]; items[g["id"]]["_지시문출처"] = "동작"
    for g in (passed or {}).get("그림") or []:
        k = re.sub(r"_다\d+$", "", g["id"])
        if k in items and g.get("지시문"):
            items[k]["지시문"] = g["지시문"]; items[k]["_지시문출처"] = "0330 통과"
            if g["id"].endswith("_다2") or "씨앗" not in items[k]: items[k]["씨앗"] = g.get("씨앗")
    return h


def view_hwa(vo):
    """시점판 화그림(3D 감독 주문) → build 입력(그림 + 풍경을 사람 없는 그림으로)."""
    items = [dict(g) for g in vo.get("그림") or []]
    for s in vo.get("풍경") or []:
        items.append({"id": s["id"], "인물": "없음", "지시문": "", "입체": {"배치파일": "배치_시점/s01L_아파트앞.json", "장": s["id"]}})
    return {"그림": items}


def split(po, fo, tb, keep):
    """build 결과를 keep 컷(A)과 나머지(B)로. 판은 묶음 안에 A 컷이 하나라도 있으면 A."""
    a_pl = [o for o in po["주문"] if set(o["컷"]) & keep]; b_pl = [o for o in po["주문"] if not set(o["컷"]) & keep]
    a_cut = {k for o in a_pl for k in o["컷"]}
    fa = dict(fo, 그림=[g for g in fo["그림"] if g["id"] in keep], 풍경=[s for s in fo["풍경"] if s["id"] in keep])
    fb = dict(fo, 그림=[g for g in fo["그림"] if g["id"] not in keep], 풍경=[s for s in fo["풍경"] if s["id"] not in keep])
    return a_pl, b_pl, a_cut, fa, fb


def retarget(fig, plate_rn_by_cut):
    """인물·풍경 주문의 배경판 자리를 그 판을 실제로 그리는 회차 폴더로."""
    for g in list(fig.get("그림") or []) + list(fig.get("풍경") or []):
        m = re.match(r"결과/([^/]+)/완성/(.+)$", g.get("배경판") or "")
        if not m: continue
        cut = re.sub(r"\.png$", "", m.group(2)).split("-")[-1]
        rn = plate_rn_by_cut.get(cut)
        if rn: g["배경판"] = f"결과/{rn}/완성/{m.group(2)}"


def view_strength(plates, vbg):
    """시점판: 3D 감독 「깊이윤곽권장」 세기(카메라묶음.json)를 build 의 기본값 대신."""
    src = {k: o for o in vbg.get("주문") or [] for k in o.get("컷") or []}
    for o in plates:
        s = src.get(o["컷"][0]) or {}
        for key in ("깊이", "윤곽"):
            if isinstance(s.get(key), dict) and "세기" in s[key]: o[key] = dict(o[key], 세기=s[key]["세기"], 끝=s[key].get("끝", o[key].get("끝")))


def audit(figs, plates, sides):
    """점검: 안팎(신발) · 둥근 테 · 배경판 자리 · 3D 파일 이름."""
    rows, bad = [], []
    for g in figs:
        k = re.sub(r"_시점.*$", "", g["id"]); want = sides.get(k)
        r = {"컷": g["id"], "인물": g.get("인물"), "안팎": g.get("안팎"), "생활장소": g.get("생활장소")}
        if g.get("인물") not in ("소품",) and want and g.get("안팎") != want: bad.append(f"{g['id']}: 안팎 {g.get('안팎')} ≠ 의상표 {want}")
        if re.search(r"square|horn-rimmed", g.get("지시문") or "", re.I): bad.append(f"{g['id']}: 사각·뿔테 안경 문장 남음")
        rows.append(r)
    for o in plates:
        if (o.get("색밑그림") or {}).get("세기") not in (None, BO.COLOR_INIT): bad.append(f"{o['id']}: 색 밑그림 세기 {o['색밑그림']}")
    return rows, bad


def main(a):
    root = _arg(a, "--입체"); out = _arg(a, "--출력")
    base, motion, passed = _load(_arg(a, "--화그림")), _load(_arg(a, "--동작")), _load(_arg(a, "--통과"))
    bg, vbg, vfig = _load(_arg(a, "--배경")), _load(_arg(a, "--시점배경")), _load(_arg(a, "--시점화그림"))
    mats = BO.load_mats(_arg(a, "--배치")); sides = BO.outfit_sides()
    cams, place = BO.load_cams(os.path.join(root, "s01L")); vcams, vplace = BO.load_cams(os.path.join(root, "s01L_시점"))
    res = {}
    for grp in ("A", "B"):
        res[grp] = {}
    # 본편
    hwa = main_hwa(base, motion, passed)
    po, fo, tb = BO.build(hwa, bg, cams, place, rn="본", plate_rn="판", mats=mats, sides=sides, geo="입체/s01L")
    pv, fv, tv = BO.build(view_hwa(vfig), vbg, vcams, vplace, rn="시점", plate_rn="시점판", mats=mats, sides=sides, geo="입체/s01L_시점")
    view_strength(pv["주문"], vbg)
    keep_m, keep_v = set(A_MAIN), set(A_VIEW)
    a_pl, b_pl, a_cut, fa, fb = split(po, fo, tb, keep_m)
    av_pl, bv_pl, av_cut, fva, fvb = split(pv, fv, tv, keep_v)
    plate_rn = {}
    for o in a_pl: plate_rn.update({k: RN["A"][0] + "_배경판" for k in [o["id"].split("-")[-1]]})
    for o in b_pl: plate_rn.update({k: RN["B"][0] + "_배경판" for k in [o["id"].split("-")[-1]]})
    for o in av_pl: plate_rn.update({k: RN["A"][1] + "_배경판" for k in [o["id"].split("-")[-1]]})
    for o in bv_pl: plate_rn.update({k: RN["B"][1] + "_배경판" for k in [o["id"].split("-")[-1]]})
    for f in (fa, fb, fva, fvb): retarget(f, plate_rn)
    for o in a_pl + b_pl + av_pl + bv_pl: o.setdefault("_허가", LORA_NOTE)
    # 셀채색 끈 비교판(A)
    cmp_ = [copy.deepcopy(o) for o in a_pl if LORA_CMP in o["컷"]]
    for o in cmp_:
        o["id"] += "-셀채색끔"; o["학습파일"] = []; o["쓰는곳"] = "비교판 — 인물 합성에는 안 씀(허가 확인 전 대안 확인)"; o["_허가"] = "학습 파일 없음"
    a_pl_all = a_pl + cmp_
    note = {"A": "본편 1차(판정용): 장소마다 열쇠 컷 1개 + 시점판(대원경·조감·단지 전경). 통과하면 B(본편 2차)를 그대로 넣음.",
            "B": "본편 2차: A 를 뺀 나머지 전체. A 와 판을 같이 쓰는 컷은 A 판(결과/s01L본편1*_배경판)을 가리킴."}
    packs = {"A": [(RN["A"][0], a_pl_all, fa), (RN["A"][1], av_pl, fva)], "B": [(RN["B"][0], b_pl, fb), (RN["B"][1], bv_pl, fvb)]}
    summary = {}
    for grp, lst in packs.items():
        d = os.path.join(out, grp); reqs_p, reqs_f = [], []
        figs_all, plates_all = [], []
        for rn, pls, fig in lst:
            if pls:
                _dump(os.path.join(d, "주문", rn + "_배경판.json"), {"회차": rn + "_배경판", "설명": note[grp] + " 배경판(색 밑그림 0.9 · 거리 꾸밈 3D · 시간대 색 기울임 · 셀풍 하늘).", "주문": pls})
                reqs_p.append({"작업": "그리기", "회차": rn + "_배경판", "단계": "완성", "먼저": True})
            if fig["그림"] or fig["풍경"]:
                f2 = dict(fig, 화=rn, 설명=note[grp] + " 「다」 방식(흰 바탕 인물 → 사람별 오려 배경판 위 합성). 따름 검사: 한 팔 한 마디 각도만 다르면 경고만(0330 고침).")
                f2.pop("기준다시", None); f2["기준다시"] = []
                _dump(os.path.join(d, "주문", rn + "_화그림.json"), f2)
                reqs_f.append({"작업": "큐원", "회차": rn + "_화그림", "먼저": True})
            figs_all += fig["그림"]; plates_all += pls
        reqs = reqs_p + reqs_f
        for i, r in enumerate(reqs, 1): _dump(os.path.join(d, "요청_맨마지막", f"{i}_{r['회차']}.json"), r)
        rows, bad = audit(figs_all, plates_all, sides)
        summary[grp] = {"배경판": len(plates_all), "인물": len(figs_all), "풍경": sum(len(f["풍경"]) for _, _, f in lst),
                        "컷": sorted({k for o in plates_all for k in o["컷"]} | {g["id"] for _, _, f in lst for g in f["그림"] + f["풍경"]}),
                        "요청": [r["회차"] for r in reqs], "점검걸림": bad, "안팎": rows}
        _dump(os.path.join(d, "점검.json"), summary[grp])
    _dump(os.path.join(out, "공유표.json"), {"본편": tb, "시점": tv})
    for g, s in summary.items():
        print(g, f"배경판 {s['배경판']} · 인물 {s['인물']} · 풍경 {s['풍경']} · 요청 {s['요청']} · 점검 걸림 {len(s['점검걸림'])}", s["점검걸림"][:5])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
