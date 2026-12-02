# -*- coding: utf-8 -*-
r"""통장 3D 인형 — 사람 인형(doll3d.py, 4.5등신)이 맞지 않는 물건 인물(말하는 통장)의 입체 밑작업.

몸: 세로로 선 납작한 둥근 상자(통장 표지, 가로 0.42 · 세로 0.90 · 두께 0.07) + 짧은 팔 둘 + 짧은 다리 둘(규격서\인물\tongjang.json:
「표지 세로 1 : 다리 0.35」, 머리·머리카락·옷 없음). 앞면에 눈 두 점(정면 방향 표시용), 왼쪽 등(책등)은 조금 어둡게.
블렌더 없이 계산만으로(거리 함수 광선 추적, 정사영) 그린다 — 작은 카드·그래픽 카드를 쓰지 않음.

내놓는 것(인물표 큐원 주문이 쓰는 이름 그대로, 입체\큐원인물표\):
  통장_<각도>_색.png(밝기 음영) · 통장_<각도>_깊이.png(가까울수록 밝음) · 통장_<각도>_뼈그림.png(자세 뼈그림: 몸 가운데 줄·팔·다리 선)
  · 통장_<각도>_배치.png(인형 색 qwen_edit.EP_DOLL_FIX 「통장」 연두로 칠한 배치 캔버스, 흰 바탕, 갈색 윤곽)
쓰는 법: python 통장인형.py [출력폴더]      python 통장인형.py 자체검사
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw

W, H = 832, 1216
DOLL = (52, 168, 92)                 # qwen_edit.EP_DOLL_FIX["통장"]
VIEWS = {"정면": 0, "옆": 90, "뒤": 180}
BX, BY, BZ, BR = 0.19, 0.43, 0.022, 0.025     # 몸 상자 반너비·반높이·반두께·모서리 둥글기
BODY_C = np.array([0.0, 0.62, 0.0])
LEGS = [((-0.09, 0.20, 0.0), (-0.09, 0.05, 0.0)), ((0.09, 0.20, 0.0), (0.09, 0.05, 0.0))]
ARMS = [((-0.21, 0.70, 0.0), (-0.29, 0.47, 0.0)), ((0.21, 0.70, 0.0), (0.29, 0.47, 0.0))]
LR, AR = 0.045, 0.04
SCALE = H * 0.78 / 1.10              # 화소/미터(몸 전체 약 1.1 이 세로 78%)


def _box(p):
    q = np.abs(p - BODY_C) - np.array([BX, BY, BZ])
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - BR


def _cap(p, a, b, r):
    a, b = np.array(a), np.array(b); pa, ba = p - a, b - a
    h = np.clip((pa * ba).sum(-1) / (ba * ba).sum(), 0, 1)
    return np.linalg.norm(pa - h[..., None] * ba, axis=-1) - r


def sdf(p):
    """→ (거리, 부위 번호 0 몸 1 다리 2 팔)."""
    ds = [_box(p)] + [_cap(p, a, b, LR) for a, b in LEGS] + [_cap(p, a, b, AR) for a, b in ARMS]
    D = np.stack(ds, -1); k = D.argmin(-1)
    part = np.where(k == 0, 0, np.where(k <= 2, 1, 2))
    return D.min(-1), part


def render(yaw):
    """정사영 카메라를 몸 둘레로 yaw 도 돌려(0 정면·90 옆·180 뒤) → (맞음, 깊이 0~1, 부위, 앞면 눈 자리, 책등 자리)."""
    t = np.radians(yaw)
    fwd = np.array([-np.sin(t), 0, -np.cos(t)])   # 카메라가 보는 방향(정면이면 -z: 인형 앞면 +z 를 봄)
    right = np.array([np.cos(t), 0, -np.sin(t)]); up = np.array([0, 1.0, 0])
    xs = (np.arange(W) - W / 2) / SCALE; ys = (H * 0.90 - np.arange(H)) / SCALE
    X, Y = np.meshgrid(xs, ys)
    o = X[..., None] * right + Y[..., None] * up - fwd * 2.0
    dist = np.zeros((H, W)); hit = np.zeros((H, W), bool)
    for _ in range(90):
        p = o + dist[..., None] * fwd
        d, _ = sdf(p)
        hit |= d < 1e-3
        dist = np.where(hit, dist, dist + np.maximum(d, 1e-3))
        if (dist[~hit] > 4.0).all() if (~hit).any() else True: break
    p = o + dist[..., None] * fwd
    _, part = sdf(p)
    near, far = dist[hit].min() if hit.any() else 0, dist[hit].max() if hit.any() else 1
    depth = np.where(hit, 1.0 - (dist - near) / max(far - near, 1e-6) * 0.85, 0.0)
    # 앞면(+z 쪽 표지 위) 눈 두 점 · 책등(몸 -x 쪽 가장자리)
    lp = p - BODY_C
    front = hit & (part == 0) & (lp[..., 2] > BZ + BR * 0.5)
    eyes = np.zeros((H, W), bool)
    for ex in (-0.075, 0.075):
        eyes |= front & (((lp[..., 0] - ex) / 0.022) ** 2 + ((lp[..., 1] - 0.0) / 0.03) ** 2 < 1)
    spine = hit & (part == 0) & (lp[..., 0] < -BX - BR * 0.3)
    return hit, depth, part, eyes, spine


def _outline(hit, part, depth):
    e = np.zeros_like(hit)
    for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (-1, -1)):
        h2 = np.roll(np.roll(hit, dy, 0), dx, 1); p2 = np.roll(np.roll(part, dy, 0), dx, 1); d2 = np.roll(np.roll(depth, dy, 0), dx, 1)
        e |= hit & (~h2 | ((p2 != part) & (np.abs(d2 - depth) > 0.02)))
    return e


def bones(yaw):
    """자세 뼈그림(검은 바탕 색 선): 몸 가운데 세로줄 · 어깨 → 손 · 엉덩이 → 발. 정사영이라 3D 점을 그대로 옮김."""
    t = np.radians(yaw); right = np.array([np.cos(t), 0, -np.sin(t)])
    pt = lambda v: (W / 2 + float(np.dot(np.array(v), right)) * SCALE, H * 0.90 - v[1] * SCALE)
    im = Image.new("RGB", (W, H)); dr = ImageDraw.Draw(im)
    top, bot = (0, BODY_C[1] + BY, 0), (0, BODY_C[1] - BY, 0)
    segs = [((top, bot), (0, 160, 200))]
    cols = [(0, 90, 220), (40, 200, 120), (230, 150, 0), (200, 60, 200)]
    for (a, b), c in zip(LEGS + ARMS, cols): segs.append(((a, b), c))
    for (a, b), c in segs:
        dr.line([pt(a), pt(b)], fill=c, width=8)
        for q in (a, b): x, y = pt(q); dr.ellipse([x - 7, y - 7, x + 7, y + 7], fill=c)
    return im


def make(out):
    os.makedirs(out, exist_ok=True); info = {}
    for v, yaw in VIEWS.items():
        hit, depth, part, eyes, spine = render(yaw)
        edge = _outline(hit, part, depth)
        shade = 0.82 + 0.18 * depth
        g = np.where(hit, (200 * shade), 255).astype(np.uint8)
        Image.fromarray(np.stack([g] * 3, -1)).save(os.path.join(out, f"통장_{v}_색.png"))
        Image.fromarray((depth * 255).astype(np.uint8)).save(os.path.join(out, f"통장_{v}_깊이.png"))
        bones(yaw).save(os.path.join(out, f"통장_{v}_뼈그림.png"))
        c = np.full((H, W, 3), 255.0)
        c = np.where(hit[..., None], np.array(DOLL, float) * shade[..., None], c)
        c[spine] = np.array(DOLL) * 0.7
        c[eyes] = (40, 30, 25); c[edge] = (60, 40, 30)
        Image.fromarray(c.clip(0, 255).astype(np.uint8)).save(os.path.join(out, f"통장_{v}_배치.png"))
        ys, xs = np.nonzero(hit)
        info[v] = {"인형화소": round(float(hit.mean()), 4), "위": int(ys.min()), "아래": int(ys.max()), "왼": int(xs.min()), "오른": int(xs.max()), "눈": int(eyes.sum())}
        print(v, info[v], flush=True)
    return info


def 자체검사():
    import tempfile, shutil
    t = tempfile.mkdtemp(); ok = True
    try:
        i = make(t)
        f, s, b = i["정면"], i["옆"], i["뒤"]
        c1 = f["위"] > 20 and f["아래"] < H - 20 and f["왼"] > 20 and f["오른"] < W - 20   # 잘림 없음
        c2 = f["눈"] > 50 and b["눈"] == 0                                                 # 눈은 앞에서만
        c3 = (s["오른"] - s["왼"]) < (f["오른"] - f["왼"]) * 0.6                            # 옆은 납작
        c4 = all(os.path.exists(os.path.join(t, f"통장_{v}_{k}.png")) for v in VIEWS for k in ("색", "깊이", "뼈그림", "배치"))
        ok = all((c1, c2, c3, c4))
        print("자체검사:", "통과" if ok else f"실패 {[c1, c2, c3, c4]}")
    finally: shutil.rmtree(t, ignore_errors=True)
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "자체검사": sys.exit(자체검사())
    make(sys.argv[1] if len(sys.argv) > 1 else r"D:\art_train\입체\큐원인물표")
