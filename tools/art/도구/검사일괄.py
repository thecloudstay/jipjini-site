# -*- coding: utf-8 -*-
r"""자동 검사 일괄(처리 장치만, 그래픽 카드·그림 프로그램 없이) — 둘째 줄 「검사일괄」.

  python 검사일괄.py <결과 폴더 이름|전체> [단계=완성] [한도분=50]
    전체: D:\art_train\결과\*\<단계>\ 가운데 검사 기록이 없거나 그 뒤에 그림이 새로 생긴 폴더만 차례로(한도분 안에서 끊고 다음 회에 이어감)

그림마다(큐원 쪽 최종 검사와 같은 함수 — qwen_edit.py 의 ep_doll_remain·ep_seam_check·ep_hand_check)
  인형 색 남음 : 인물 자리(<id>_인물자리.png 가 있으면 그 안, 없으면 흰색 아닌 곳)에 인형 색 덩어리가 화면 1% 넘게 남았나
  세로 이음선  : 인물 자리 가장자리에 곧은 세로줄(화면 높이 12% 넘게) — 인물자리 그림이 있을 때만
  손 없음      : 배치 검수 JSON(옆 .json 의 「배치검수」 또는 주문\<회차>.json 그림 항목)이 있을 때 인형 손목 둘레 살색
  흰 빈 자리   : 순백(250 넘음) 면적 — 배경판 컷이면 8% 넘으면 걸림(흰 바탕 설정표·소품은 「흰바탕」으로 표시만)
  깨진 파일    : 열리지 않음
인물 수 검사(자세 인식)는 그림 프로그램(3060)이 필요해서 여기서는 하지 않는다 — 큐원 쪽 최종 검사에 남김.
내놓는 것: 결과\<폴더>\검사일괄_<단계>.json(장마다·요약) · 결과\검사일괄_전체.json(폴더별 걸림 수, 전체 모드)
"""
import glob, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
ART = os.environ.get("JJ_ART", r"D:\art_train")
SKIP = ("_원본", "_인물자리", "_pose", "_depth", "_깊이", "_윤곽", "_따름", "_배치", "_뼈대", "_마스크", "_층", "_확대", "_모음", "모음표", "비교표", "붙임")


def _j(p):
    try: return json.load(open(p, encoding="utf-8-sig"))
    except Exception: return None


def order_checks(folder):
    rn = folder[:-4] if folder.endswith("_평가용") else folder
    o = _j(os.path.join(ART, "주문", rn + ".json"))
    items = (o.get("그림") if isinstance(o, dict) else o) or []
    out = {}
    for g in items:
        if not isinstance(g, dict) or not g.get("id"): continue
        chk = g.get("배치검수") or (g["배치"].replace("_배치.png", "_검수.json") if g.get("배치") else None)
        out[str(g["id"])] = {"검수": chk, "인물": g.get("인물들") or g.get("인물") or []}
    return out


def _abs(p):
    if not p: return None
    return p if os.path.isabs(p) else os.path.join(ART, p)


def check_one(png, oc, Q):
    import numpy as np
    from PIL import Image
    gid = os.path.basename(png)[:-4]
    r = {"id": gid, "걸림": []}
    try:
        im = Image.open(png); im.load(); a = np.asarray(im.convert("RGB"))
    except Exception as e:
        r["걸림"].append("깨진 파일"); r["오류"] = str(e)[:120]; return r
    H, W = a.shape[:2]; r["크기"] = [W, H]
    side = _j(png[:-4] + ".json") or {}
    info = oc.get(gid) or {}
    chk_p = _abs(side.get("배치검수") or (side.get("기록") or {}).get("배치검수") or info.get("검수"))
    chk = _j(chk_p) if chk_p and os.path.exists(chk_p) else None
    who = info.get("인물") or (side.get("주문") or {}).get("인물") or []
    who = [w for w in who if isinstance(w, str)]
    reg = Q._mask_of(png[:-4] + "_인물자리.png", W, H)
    white = float((a.min(-1) > 250).mean()); r["흰면적"] = round(white, 4)
    plate = reg is not None or chk is not None
    if plate and white >= 0.08: r["걸림"].append(f"흰 빈 자리 {white * 100:.1f}%")
    if not plate and white > 0.4: r["흰바탕"] = True
    try:
        rm = Q.ep_doll_remain(a, reg if reg is not None else (a.min(-1) < 235), chk, who)
        r["인형색"] = {"최대": rm["최대덩어리"], "색": rm["색"]}
        if rm["걸림"]: r["걸림"].append(f"인형 색 남음 {rm['색']} {rm['최대덩어리'] * 100:.1f}%")
    except Exception as e: r["인형색실패"] = str(e)[:120]
    if reg is not None:
        try:
            sm = Q.ep_seam_check(reg); r["세로이음선"] = sm
            if sm["걸림"]: r["걸림"].append(f"세로 이음선 x={sm['x']}")
        except Exception as e: r["이음선실패"] = str(e)[:120]
    if chk:
        try:
            hc = Q.ep_hand_check(a, chk); r["손"] = hc
            if hc["걸림"]: r["걸림"].append("손 없음 " + ",".join(hc["없음"]))
        except Exception as e: r["손실패"] = str(e)[:120]
    else: r["손"] = "배치 검수 없음 — 판단 못 함"
    return r


def check_folder(folder, stage, Q, deadline):
    d = os.path.join(ART, "결과", folder, stage)
    pngs = [p for p in sorted(glob.glob(os.path.join(d, "*.png"))) if not any(s in os.path.basename(p) for s in SKIP)]
    if not pngs: return None
    oc = order_checks(folder); rows = []
    for p in pngs:
        if time.time() > deadline: print("  한도 시간 — 다음 회에 이어감", flush=True); return "끊김"
        rows.append(check_one(p, oc, Q))
    bad = [x["id"] for x in rows if x["걸림"]]
    kinds = {}
    for x in rows:
        for g in x["걸림"]:
            k = next((p for p in ("인형 색 남음", "세로 이음선", "손 없음", "흰 빈 자리", "깨진 파일") if g.startswith(p)), g)
            kinds[k] = kinds.get(k, 0) + 1
    summ = {"폴더": folder, "단계": stage, "검사때": time.strftime("%Y-%m-%d %H:%M:%S"), "장수": len(rows), "걸림장수": len(bad), "걸림": bad,
            "종류별": kinds, "장": rows, "빠진검사": "인물 수(자세 인식은 그림 프로그램 필요)"}
    json.dump(summ, open(os.path.join(ART, "결과", folder, f"검사일괄_{stage}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"  {folder}: {len(rows)}장 · 걸림 {len(bad)} {kinds}", flush=True)
    return summ


def stale(folder, stage):
    rep = os.path.join(ART, "결과", folder, f"검사일괄_{stage}.json")
    pngs = glob.glob(os.path.join(ART, "결과", folder, stage, "*.png"))
    if not pngs: return False
    if not os.path.exists(rep): return True
    return max(os.path.getmtime(p) for p in pngs) > os.path.getmtime(rep)


def main():
    a = sys.argv[1:]
    what = a[0] if a else "전체"; stage = a[1] if len(a) > 1 else "완성"; lim = float(a[2]) if len(a) > 2 else 50
    deadline = time.time() + lim * 60
    import qwen_edit as Q
    print(time.strftime("%Y-%m-%d %H:%M:%S"), "검사 일괄", what, stage, flush=True)
    if what != "전체":
        r = check_folder(what, stage, Q, deadline); sys.exit(0 if r else 1)
    todo = sorted((f for f in os.listdir(os.path.join(ART, "결과")) if stale(f, stage)),
                  key=lambda f: -os.path.getmtime(os.path.join(ART, "결과", f, stage)))
    print(f"  검사할 폴더 {len(todo)}개", flush=True)
    allp = os.path.join(ART, "결과", "검사일괄_전체.json"); tot = _j(allp) or {}
    for f in todo:
        r = check_folder(f, stage, Q, deadline)
        if r == "끊김": break
        if r: tot[f] = {"장수": r["장수"], "걸림장수": r["걸림장수"], "종류별": r["종류별"], "검사때": r["검사때"]}
        json.dump(tot, open(allp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    left = sum(1 for f in todo if stale(f, stage))
    print(f"  ── 남은 폴더 {left}개" + (" (다음 요청에서 이어감)" if left else ""), flush=True)


if __name__ == "__main__":
    main()
