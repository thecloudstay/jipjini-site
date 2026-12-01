# -*- coding: utf-8 -*-
r"""같은 카메라 검사 — 배우 층·칠한 배경이 세트를 찍은 그 카메라와 맞는지 잰다(2026-12-01 무대 감독, 세트 규칙 다).

  python 같은카메라검사.py 배우 <찍은 폴더> <각도id> <누구> <배우층.png(투명 바탕)> [--발 8] [--키 0.1]
      세트 부위 지도(<id>_부위.json)의 인형 상자·발 닿는 점과 배우 층의 그림 상자·발끝 줄을 비교
      → 발끝 차(화소), 키 비(배우 ÷ 인형), 가로 가운데 차, 지평선 줄(카메라 눈높이)
  python 같은카메라검사.py 배경 <찍은 폴더> <각도id> <칠한 배경.png> [--거리 6] [--기준 0.7]
      세트 윤곽(<id>_윤곽.png)의 선 화소 가운데 칠한 그림의 경계가 「거리」 화소 안에 있는 비율 → 형태가 세트를 따랐는지
      (같은 세트 다른 각도들이 모두 기준을 넘으면 「가구·벽·창이 같은 자리」로 봄)

결과는 화면에 한 줄 JSON. 통과 여부는 「통과」.
"""
import json, math, os, sys

import numpy as np
from PIL import Image


def _arg(a, k, d):
    return type(d)(a[a.index(k) + 1]) if k in a and a.index(k) + 1 < len(a) else d


def horizon_y(cam, W, H):
    """카메라 눈높이 수평선(지평선)의 화면 세로 자리. 기울기는 무시(가운데 기준)."""
    C = np.array(cam["자리"], float); L = np.array(cam["보는점"], float); f = L - C; f /= np.linalg.norm(f)
    pitch = math.asin(max(-1, min(1, f[2]))); fy = (H / 2) / math.tan(math.radians(float(cam["세로화각"])) / 2)
    return round(H / 2 + fy * math.tan(pitch), 1)


def actor(folder, sid, who, layer, foot_tol=8.0, h_tol=0.1):
    P = json.load(open(os.path.join(folder, sid + "_부위.json"), encoding="utf-8"))
    cam = json.load(open(os.path.join(folder, sid + "_카메라.json"), encoding="utf-8"))
    W, H = P["화면"]; d = P["배우"][who]
    boxes = [v["상자"] for v in d["부위"].values()]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes); x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    feet = [v for v in d.get("발닿는점", {}).values()]
    foot_y = max(v[1] for v in feet) if feet else y1
    a = np.asarray(Image.open(layer).convert("RGBA").resize((W, H)))[..., 3] > 16
    ys, xs = np.nonzero(a)
    if not len(ys): return {"통과": False, "걸림": ["배우 층이 비었음"]}
    ax0, ax1, ay0, ay1 = xs.min(), xs.max(), ys.min(), ys.max()
    sitting = d.get("앉음")
    r = {"각도": sid, "누구": who, "인형상자": [x0, y0, x1, y1], "배우상자": [int(ax0), int(ay0), int(ax1), int(ay1)],
         "발끝차": round(float(ay1 - foot_y), 1), "키비": round(float((ay1 - ay0) / max(1, (y1 - y0))), 3),
         "가운데차": round(float((ax0 + ax1) / 2 - (x0 + x1) / 2), 1), "지평선y": horizon_y(cam, W, H), "앉음": sitting}
    f = []
    if not sitting and abs(r["발끝차"]) > foot_tol: f.append(f"발끝이 세트 바닥 닿는 점에서 {r['발끝차']}화소 {'아래(묻힘)' if r['발끝차'] > 0 else '위(뜸)'}")
    if abs(r["키비"] - 1) > h_tol: f.append(f"키가 세트 카메라로 잰 키의 {r['키비']}배 — 원근이 다른 카메라")
    if abs(r["가운데차"]) > (x1 - x0) * 0.5: f.append(f"가로 자리가 {r['가운데차']}화소 어긋남")
    r["걸림"] = f; r["통과"] = not f; return r


def background(folder, sid, painted, dist=6, need=0.7):
    e = np.asarray(Image.open(os.path.join(folder, sid + "_윤곽.png")).convert("L")) > 0
    H, W = e.shape
    g = np.asarray(Image.open(painted).convert("L").resize((W, H))).astype(np.float32)
    gx = np.zeros_like(g); gy = np.zeros_like(g); gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1, :] = g[2:, :] - g[:-2, :]
    mag = np.hypot(gx, gy); pe = mag > max(18.0, np.percentile(mag, 88))
    near = pe.copy()   # 경계를 dist 화소만큼 넓힘(정사각 팽창)
    for _ in range(dist):
        n2 = near.copy(); n2[1:, :] |= near[:-1, :]; n2[:-1, :] |= near[1:, :]; n2[:, 1:] |= near[:, :-1]; n2[:, :-1] |= near[:, 1:]; near = n2
    hit = float((e & near).sum()) / max(1, int(e.sum()))
    r = {"각도": sid, "세트선따름": round(hit, 3), "기준": need}
    r["통과"] = hit >= need
    r["걸림"] = [] if r["통과"] else [f"세트 선의 {round(hit * 100)}% 만 칠한 그림에 있음 — 그림 모델이 형태를 바꿈(칠 세기 낮출 것)"]
    return r


def main(a):
    if len(a) < 4: print(__doc__); return 2
    if a[0] == "배우": r = actor(a[1], a[2], a[3], a[4], _arg(a, "--발", 8.0), _arg(a, "--키", 0.1))
    elif a[0] == "배경": r = background(a[1], a[2], a[3], _arg(a, "--거리", 6), _arg(a, "--기준", 0.7))
    else: print(__doc__); return 2
    print(json.dumps(r, ensure_ascii=False, default=int)); return 0 if r["통과"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
