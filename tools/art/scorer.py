# -*- coding: utf-8 -*-
r"""채점원 — 규격서의 기계 채점 항목으로 그림마다 점수를 매긴다(판 2: 채도는 화풍 폴더 실측 기준 — 규격서\\채점기준.json).

  python scorer.py <회차> [초안|완성]

항목: 같은 인물(필수 꼬리표 일치) · 등급(성인 그림 아님) · 깨짐(글자·워터마크·여러 화면) · 선 굵기(굵기·고르기)
      · 단색 면(색 수) · 채도(맑은 원색) · 등신·손가락(자세 뼈대가 있으면: sorter.py 가 그래픽카드로 뽑음)
내놓는 것: D:\art_train\결과\<회차>\<단계>_채점.csv  (id, 파일, 항목 점수…, 합계, 판정, 탈락사유)
"""
import csv, glob, json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ART = r"D:\art_train"
BAD_TAGS = {"text", "english text", "watermark", "signature", "artist name", "multiple views", "comic", "speech bubble",
            "web address", "dated", "extra arms", "extra legs", "extra fingers", "multiple girls", "multiple boys", "photo (medium)", "realistic"}
W = {"같은인물": 0.3, "선굵기": 0.2, "단색면": 0.15, "채도": 0.1, "등신": 0.15, "손가락": 0.1}

def ref_rules():
    """화풍 폴더 실측 기준(measure_ref.py 가 만듦). 없으면 빈 값 → 판 1 기준으로 채점."""
    try: return json.load(open(os.path.join(ART, "규격서", "채점기준.json"), encoding="utf-8")).get("항목", {})
    except Exception: return {}

def band_score(v, band, fall):
    """기준 띠(아래~위) 안이면 1점, 벗어나면 fall 만큼 멀어질 때 0점까지 줄어든다."""
    lo, hi = band.get("아래"), band.get("위")
    if lo is None or hi is None: return None
    if lo <= v <= hi: return 1.0
    return max(0.0, 1.0 - (lo - v if v < lo else v - hi) / fall)

def person(pid):
    try: return json.load(open(os.path.join(ART, "규격서", "인물", pid + ".json"), encoding="utf-8"))
    except Exception: return {}

def line_score(g):
    """검은 선의 굵기와 고르기. 그림 가로 832 기준으로 환산."""
    try:
        import cv2
    except Exception:
        return None, "선 측정 도구 없음"
    m = (g < 70).astype(np.uint8)
    if m.sum() < 500: return 0.0, "선이 거의 없음"
    d = cv2.distanceTransform(m, cv2.DIST_L2, 3)
    ridge = (d >= cv2.dilate(d, np.ones((3, 3), np.uint8))) & (d > 0.5)
    wd = 2 * d[ridge] * (832 / g.shape[1])
    if wd.size < 50: return 0.3, "선 측정 부족"
    med, cv = float(np.median(wd)), float(np.std(wd) / (np.mean(wd) + 1e-6))
    s = 1.0
    if med < 2.5: s -= 0.5          # 너무 가는 선
    if med > 9: s -= 0.3            # 너무 두꺼운 선
    if cv > 0.6: s -= min(0.4, (cv - 0.6))
    return max(0.0, s), f"선 굵기 {med:.1f}·편차 {cv:.2f}"

def color_scores(im):
    a = np.asarray(im.convert("RGB").resize((256, int(256 * im.height / im.width))))
    hsv = np.asarray(Image.fromarray(a).convert("HSV")).reshape(-1, 3) / 255.0
    rgb = a.reshape(-1, 3)
    body = (rgb.min(1) < 235) & (rgb.max(1) > 70)             # 흰 바탕·검은 선 뺀 칠한 면
    if body.sum() < 300: return 0.0, 0.0
    q = Image.fromarray(a).quantize(colors=32, method=Image.Quantize.MEDIANCUT)
    idx = np.asarray(q).reshape(-1)[body]
    cnt = np.sort(np.bincount(idx, minlength=32))[::-1]
    flat = float(cnt[:12].sum() / cnt.sum())                   # 12색 안에 면이 다 들어가면 단색 면
    sat = float(hsv[body, 1].mean())
    ref = ref_rules().get("채도")                               # 판 2: 채도는 화풍 폴더 실측 띠가 기준
    sat_s = band_score(sat, ref, 0.2) if ref else None
    if sat_s is None: sat_s = min(1.0, sat / 0.45)             # 기준 파일이 없으면 판 1 방식
    return min(1.0, max(0.0, (flat - 0.75) / 0.2)), sat_s        # 단색 면은 대표 지침(또렷한 셀 채색) 그대로

def pose_scores(pj):
    """오픈포즈 형식 자세 뼈대 → (등신 점수, 손가락 점수, 설명)."""
    try:
        js = json.load(open(pj, encoding="utf-8"))
        ppl = (js[0] if isinstance(js, list) else js).get("people") or []
    except Exception:
        return None, None, "자세 뼈대 없음"
    if not ppl: return 0.3, 0.5, "사람 못 찾음"
    p = ppl[0]; k = np.array(p.get("pose_keypoints_2d") or []).reshape(-1, 3)
    if len(k) < 14: return 0.3, 0.5, "뼈대 부족"
    ok = lambda i: k[i, 2] > 0.3
    eyes = [k[i, 1] for i in (14, 15) if len(k) > 15 and ok(i)]
    ank = [k[i, 1] for i in (10, 13) if ok(i)]
    hs, fs, why = None, None, []
    if eyes and ok(1) and ank:
        ey = float(np.mean(eyes)); top = ey - (k[1, 1] - ey) * 0.9
        head = k[1, 1] - top; ratio = (max(ank) - top) / max(head, 1)
        hs = 1.0 if 4.0 <= ratio <= 5.2 else max(0.0, 1 - min(abs(ratio - 4.0), abs(ratio - 5.2)) / 1.5)
        why.append(f"등신 {ratio:.1f}")
    hands = [np.array(p.get(f"hand_{s}_keypoints_2d") or []).reshape(-1, 3) for s in ("left", "right")]
    vis = [h for h in hands if len(h) == 21 and h[0, 2] > 0.3]
    if vis:
        good = [int((h[1:, 2] > 0.3).sum()) for h in vis]
        fs = min(1.0, min(good) / 16); why.append(f"손 점 {min(good)}/20")
    return hs, fs, " · ".join(why) or "측정 안 됨"

def score(round_name, stage="초안"):
    import tagger
    d = os.path.join(ART, "결과", round_name, stage)
    rows = []
    for png in sorted(glob.glob(os.path.join(d, "*.png"))):
        if png.endswith("_pose.png") or png.endswith("_depth.png"): continue
        oid = os.path.basename(png)[:-4]
        meta = {}
        try: meta = json.load(open(png[:-4] + ".json", encoding="utf-8")).get("주문", {})
        except Exception: pass
        why, hard = [], False
        tg, rate = tagger.tags(png)
        if rate not in ("general", ""): hard = True; why.append(f"등급 {rate}")
        bad = sorted(BAD_TAGS & set(tg))
        if bad: hard = True; why.append("깨짐 " + ",".join(bad))
        need = [t for pid in meta.get("인물") or [] for t in person(pid).get("필수꼬리표", [])]
        ident = (sum(1 for t in need if t in tg) / len(need)) if need else None
        if ident is not None and ident < 0.5: why.append(f"인물 꼬리표 {ident:.0%}")
        im = Image.open(png); g = np.asarray(im.convert("L"))
        ls, lw = line_score(g); why.append(lw)
        flat, sat = color_scores(im)
        hs, fs, pw = pose_scores(png[:-4] + "_pose.json"); why.append(pw)
        sc = {"같은인물": ident, "선굵기": ls, "단색면": flat, "채도": sat, "등신": hs, "손가락": fs}
        have = {k: v for k, v in sc.items() if v is not None}
        total = sum(W[k] * v for k, v in have.items()) / max(sum(W[k] for k in have), 1e-6)
        verdict = "탈락" if hard or total < 0.55 else ("통과" if total >= 0.7 else "경계")
        rows.append([oid, os.path.basename(png)] + [("" if sc[k] is None else round(sc[k], 2)) for k in W] +
                    [round(total, 3), verdict, " / ".join(w for w in why if w), " ".join(list(tg)[:40])])
    out = os.path.join(ART, "결과", round_name, f"{stage}_채점.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)  # 2026-12-02: 결과\<회차> 폴더가 아직 없는 새 회차(그림이 하나도 안 쌓인 채점만 있는 경우)에서 FileNotFoundError 나던 것 — 쓰기 전에 폴더부터 만든다
    with open(out, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["id", "파일"] + list(W) + ["합계", "판정", "탈락사유", "꼬리표"]); w.writerows(rows)
    n = {v: sum(1 for r in rows if r[-3] == v) for v in ("통과", "경계", "탈락")}
    print(f"채점 {len(rows)}장 · {n} → {out}")
    return rows

if __name__ == "__main__":
    score(sys.argv[1] if len(sys.argv) > 1 else "고정시험", sys.argv[2] if len(sys.argv) > 2 else "초안")
