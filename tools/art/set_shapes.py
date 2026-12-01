# -*- coding: utf-8 -*-
r"""세트 형태 — 상자 하나를 「형태가 있는 가구」로 쪼개고, 방 껍데기(구멍 뚫린 벽·문짝·창틀)와 창밖 먼 배경판(멀리 세운 건물 줄)을 짓는다.
(2026-12-01 무대 감독. set_build.py 가 scene3d 로 찍을 때, set_blender.py 가 자산이 없을 때 같은 함수를 쓴다 — 두 엔진이 같은 모양.)

원인(대표 캡처 08-2, 검수 56·57·97번): ① 식탁·상부장이 「크기만 맞는 상자」라 그림 모델이 흰 덩어리·뜬 상자로 칠함
② 창밖은 컷마다 하늘 조각을 사후에 붙여 창틀과 어긋나고 수전이 붙인 건물 사이에 낌.
→ ① 가구 종류마다 다리·상판·문짝·손잡이·걸레받이 조각으로 쪼갬(쪼갠 상자 = 3D 형태가 정해짐)
  ② 벽을 구멍 뚫린 상자로 짓고(창은 진짜 구멍), 창 바깥 14~60m 에 건물 줄·하늘판을 세트에 실제로 세움 — 어느 각도로 찍어도 시차·가림이 맞음.

좌표는 세트와 같음(방 남서 모서리 0,0 · 북 +y · 위 +z, 방향은 도 — 북 0·동 90). 돌림은 scene3d 와 같은 식(ex = (cos a, −sin a), ey = (sin a, cos a)).
표준 라이브러리만 씀(블렌더 파이썬에서도 그대로 불러 씀).
"""
import math, random

DARK = lambda c, k=0.62: [int(max(0, min(255, v * k))) for v in c]
LIGHT = lambda c, k=1.12: [int(max(0, min(255, v * k))) for v in c]
STEEL = [196, 200, 206]; BLACK = [52, 50, 54]; HANDLE = [92, 84, 78]


# ───────────────────────── 앞 방향 ─────────────────────────
def _room(S): R = S.get("방") or {}; return float(R.get("가로", 5)), float(R.get("세로", 4)), float(R.get("높이", 2.4)), bool(R.get("야외"))

def _axes(a):
    r = math.radians(a); return (math.cos(r), -math.sin(r)), (math.sin(r), math.cos(r))

def front_normal(it, S, tables=()):
    """물건의 앞(사람이 쓰는 쪽) 수평 단위 벡터. 벽에 0.3m 안으로 붙은 것 = 벽 반대쪽, 의자 = 가장 가까운 탁자 쪽, 그 밖 = 방향(없으면 남쪽)."""
    RW, RD, _, out = _room(S); x, y = it["자리"][:2]; sx, sy = (list(it.get("크기") or [0.5, 0.5]) + [0.5])[:2]
    k = str(it.get("종류", ""))
    if "의자" in k and tables:
        t = min(tables, key=lambda t: math.dist(t["자리"][:2], (x, y)))
        if math.dist(t["자리"][:2], (x, y)) < 1.6:
            dx, dy = t["자리"][0] - x, t["자리"][1] - y; n = math.hypot(dx, dy) or 1
            return (dx / n, dy / n)
    if not out:
        gaps = {(1, 0): x - sx / 2, (-1, 0): RW - (x + sx / 2), (0, 1): y - sy / 2, (0, -1): RD - (y + sy / 2)}
        n, g = min(gaps.items(), key=lambda kv: kv[1])
        if g < 0.3: return n
    if it.get("방향") is not None:
        r = math.radians(float(it["방향"])); return (math.sin(r), math.cos(r))
    return (0, -1)


def _frame(it, S, tables):
    """앞 방향 → (u 오른쪽 단위벡터 지역, v 앞 단위벡터 지역, 폭 W, 깊이 D). 지역 = 물건 방향(ex, ey) 축."""
    a = float(it.get("방향", 0) or 0); ex, ey = _axes(a); n = front_normal(it, S, tables)
    lx, ly = n[0] * ex[0] + n[1] * ex[1], n[0] * ey[0] + n[1] * ey[1]
    sx, sy, sz = (list(it.get("크기") or [0.5, 0.5, 0.5]) + [0.5])[:3]
    if abs(ly) >= abs(lx):   # 앞이 지역 y 축
        s = 1 if ly > 0 else -1; return (s, 0), (0, s), sx, sy, sz
    s = 1 if lx > 0 else -1; return (0, -s), (s, 0), sy, sx, sz


def _place(it, parts, u, v, front_axis_y):
    """앞 기준 조각 [(u, v, z0, 폭, 깊이, 높이, 색, 이름)] → 세트 상자 목록."""
    a = float(it.get("방향", 0) or 0); ex, ey = _axes(a); cx, cy = it["자리"][:2]; z0 = float(it.get("바닥", 0.0))
    out = []
    for (pu, pv, pz, pw, pd, ph, col, nm) in parts:
        lx = pu * u[0] + pv * v[0]; ly = pu * u[1] + pv * v[1]
        wx, wy = cx + lx * ex[0] + ly * ey[0], cy + lx * ex[1] + ly * ey[1]
        size = [pw, pd, ph] if front_axis_y else [pd, pw, ph]
        out.append({"종류": f"{it.get('종류')}_{nm}", "자리": [round(wx, 4), round(wy, 4)], "크기": [round(max(s, 0.004), 4) for s in size],
                    "바닥": round(z0 + pz, 4), "방향": a, "색": [int(c) for c in col], "_부모": it.get("종류")})
    return out


# ───────────────────────── 가구 모양(앞 = +v, 폭 W 은 u 쪽, 깊이 D 는 v 쪽) ─────────────────────────
def sh_table(W, D, H, c, drawer=False):
    t = 0.04; lg = 0.05; iu, iv = W / 2 - 0.06 - lg / 2, D / 2 - 0.06 - lg / 2
    p = [(0, 0, H - t, W, D, t, c, "상판"), (0, D / 2 - 0.07, H - t - 0.07, W - 0.16, 0.02, 0.07, DARK(c, 0.8), "앞띠")]
    p += [(su * iu, sv * iv, 0, lg, lg, H - t, DARK(c, 0.78), "다리") for su in (-1, 1) for sv in (-1, 1)]
    if drawer: p.append((W / 2 - 0.26, 0.02, H - t - 0.16, 0.4, D - 0.1, 0.16, DARK(c, 0.9), "서랍"))
    return p

def sh_chair(W, D, H, c):
    t = 0.04; lg = 0.035; iu, iv = W / 2 - lg / 2 - 0.01, D / 2 - lg / 2 - 0.01
    p = [(0, 0, H - t, W, D, t, c, "앉음판")]
    p += [(su * iu, sv * iv, 0, lg, lg, H - t, DARK(c, 0.75), "다리") for su in (-1, 1) for sv in (-1, 1)]
    p += [(su * iu, -iv, H, lg, lg, 0.42, DARK(c, 0.75), "등기둥") for su in (-1, 1)]
    p.append((0, -iv, H + 0.2, W - 0.04, 0.025, 0.2, c, "등판"))
    return p

def _doors(W, H, z0, v, n, c, gap=0.006, handle="아래"):
    p = []; dw = W / n
    for i in range(n):
        uc = -W / 2 + dw * (i + 0.5)
        p.append((uc, v, z0 + gap, dw - gap * 2, 0.02, H - gap * 2, LIGHT(c, 1.06), "문짝"))
        hu = uc + (dw / 2 - 0.05) * (1 if i % 2 == 0 else -1)
        hz = z0 + (0.06 if handle == "아래" else H - 0.16)
        p.append((hu, v + 0.018, hz, 0.018, 0.018, 0.1, HANDLE, "손잡이"))
    return p

def sh_upper(W, D, H, c):
    p = [(0, -0.01, 0, W, D - 0.02, H, DARK(c, 0.92), "몸통"), (0, 0, -0.012, W + 0.01, D, 0.012, DARK(c, 0.7), "밑판")]
    return p + _doors(W, H, 0, D / 2 - 0.01, max(1, round(W / 0.42)), c, handle="아래")

def sh_base(W, D, H, c, top=(222, 218, 208)):
    kick = 0.1; t = 0.035
    p = [(0, -0.04, 0, W, D - 0.08, kick, DARK(c, 0.45), "걸레받이"), (0, -0.015, kick, W, D - 0.03, H - kick - t, DARK(c, 0.92), "몸통"),
         (0, 0.015, H - t, W + 0.02, D + 0.03, t, list(top), "상판")]
    return p + _doors(W, H - kick - t - 0.03, kick, D / 2 - 0.02, max(1, round(W / 0.5)), c, handle="위")

def sh_fridge(W, D, H, c):
    split = H * 0.62
    return [(0, -0.01, 0, W, D - 0.02, H, DARK(c, 0.95), "몸통"),
            (0, D / 2 - 0.01, split, W - 0.01, 0.02, H - split - 0.01, LIGHT(c, 1.04), "위문"),
            (0, D / 2 - 0.01, 0.06, W - 0.01, 0.02, split - 0.07, LIGHT(c, 1.04), "아래문"),
            (W / 2 - 0.07, D / 2 + 0.02, split + 0.06, 0.025, 0.03, 0.26, HANDLE, "손잡이"),
            (W / 2 - 0.07, D / 2 + 0.02, split - 0.36, 0.025, 0.03, 0.3, HANDLE, "손잡이")]

def sh_stove(W, D, H, c):
    p = [(0, 0, 0, W, D, H, c, "몸통")]
    p += [(su * W / 4, 0.02, H, 0.17, 0.17, 0.012, BLACK, "화구") for su in (-1, 1)]
    p += [(su * 0.06, D / 2 + 0.008, H * 0.3, 0.03, 0.016, 0.03, BLACK, "손잡이") for su in (-1.5, -0.5, 0.5, 1.5)]
    return p

def sh_faucet(W, D, H, c):
    col = STEEL
    return [(0, -0.01, 0, 0.065, 0.065, 0.04, DARK(col, 0.85), "받침"), (0, -0.01, 0.04, 0.03, 0.03, 0.27, col, "기둥"),
            (0, 0.1, 0.27, 0.026, 0.22, 0.026, col, "꼭지"), (0, 0.205, 0.225, 0.022, 0.022, 0.05, col, "물나옴"),
            (0, -0.06, 0.3, 0.02, 0.1, 0.016, DARK(col, 0.8), "손잡이")]

def sh_sinkbowl(W, D, H, c):
    r = 0.025; g = DARK(STEEL, 0.72)
    return [(0, 0, 0, W, D, 0.008, g, "바닥"), (0, D / 2 - r / 2, 0, W, r, 0.012, STEEL, "테"), (0, -D / 2 + r / 2, 0, W, r, 0.012, STEEL, "테"),
            (-W / 2 + r / 2, 0, 0, r, D, 0.012, STEEL, "테"), (W / 2 - r / 2, 0, 0, r, D, 0.012, STEEL, "테")]

def sh_sofa(W, D, H, c):
    arm = 0.18; back = 0.2; seat = 0.42
    p = [(0, 0, 0.08, W, D, seat - 0.08 - 0.12, DARK(c, 0.85), "바탕"), (0, -D / 2 + back / 2, seat - 0.12, W - 2 * arm, back, max(H, 0.8) - seat + 0.12, c, "등"),
         (-W / 2 + arm / 2, 0, 0.08, arm, D, 0.6 - 0.08, DARK(c, 0.92), "팔걸이"), (W / 2 - arm / 2, 0, 0.08, arm, D, 0.6 - 0.08, DARK(c, 0.92), "팔걸이")]
    n = 2 if W < 1.8 else 3; cw = (W - 2 * arm) / n
    p += [(-W / 2 + arm + cw * (i + 0.5), back / 2, seat - 0.12, cw - 0.02, D - back - 0.02, 0.12, LIGHT(c, 1.05), "방석") for i in range(n)]
    p += [(su * (W / 2 - 0.06), sv * (D / 2 - 0.06), 0, 0.05, 0.05, 0.08, BLACK, "다리") for su in (-1, 1) for sv in (-1, 1)]
    return p

def sh_cabinet(W, D, H, c, n=None):
    p = [(0, -0.01, 0, W, D - 0.02, H, DARK(c, 0.92), "몸통"), (0, 0, H - 0.02, W + 0.02, D + 0.01, 0.025, DARK(c, 0.8), "윗판")]
    return p + _doors(W, H - 0.08, 0.05, D / 2 - 0.01, n or max(1, round(W / 0.45)), c, handle="위")

def sh_drawers(W, D, H, c, n=3):
    p = [(0, -0.01, 0, W, D - 0.02, H, DARK(c, 0.9), "몸통")]; dh = (H - 0.06) / n
    for i in range(n):
        z = 0.04 + dh * i
        p.append((0, D / 2 - 0.01, z + 0.005, W - 0.03, 0.02, dh - 0.01, LIGHT(c, 1.05), "서랍"))
        p.append((0, D / 2 + 0.015, z + dh * 0.55, 0.14, 0.02, 0.02, HANDLE, "손잡이"))
    return p

def sh_fluor(W, D, H, c):
    return [(0, 0, 0, W, D, H, [236, 236, 228], "등갓"), (0, 0, -0.012, W - 0.08, D * 0.5, 0.012, [252, 252, 240], "등관")]

def sh_laptop_base(W, D, H, c):
    return [(0, 0, 0, W, D, H, c, "몸통"), (0, 0.02, H, W - 0.04, D * 0.55, 0.003, DARK(c, 0.6), "자판")]

SHAPES = [   # (이름에 이 말이 있으면, 모양 함수, 추가 인자) — 위에서부터 먼저 맞는 것
    (("수도꼭지", "수전"), sh_faucet, {}), (("싱크볼",), sh_sinkbowl, {}), (("식탁의자", "책상의자", "책상 의자"), sh_chair, {}),
    (("식탁보",), None, {}), (("식탁", "거실탁자", "탁자", "좌탁"), sh_table, {}), (("책상",), sh_table, {"drawer": True}),
    (("상부장",), sh_upper, {}), (("싱크대", "하부장"), sh_base, {}), (("냉장고",), sh_fridge, {}), (("가스레인지",), sh_stove, {}),
    (("소파",), sh_sofa, {}), (("신발장", "TV 장식장", "TV장식장", "수납 선반"), sh_cabinet, {}), (("서랍장",), sh_drawers, {}),
    (("천 옷장", "옷장"), sh_cabinet, {"n": 2}), (("형광등",), sh_fluor, {}), (("노트북본체",), sh_laptop_base, {}),
]

def shape_of(kind):
    k = str(kind or "")
    for words, fn, kw in SHAPES:
        if any(w in k for w in words): return fn, kw
    return None, None


def parts_of(it, S, tables=()):
    """물건 하나 → 형태 조각 상자 목록(모양 없는 종류는 None = 상자 그대로)."""
    fn, kw = shape_of(it.get("종류"))
    if fn is None: return None
    u, v, W, D, H = _frame(it, S, tables)
    col = it.get("색") or [196, 188, 170]
    return _place(it, fn(W, D, H, col, **kw), u, v, front_axis_y=(u[1] == 0))


def tables_of(S):
    return [it for g in ("붙박이", "살림") for it in S.get(g) or [] if any(w in str(it.get("종류", "")) for w in ("식탁", "책상", "탁자")) and "의자" not in str(it.get("종류")) and "보" not in str(it.get("종류"))]


# ───────────────────────── 방 껍데기: 구멍 뚫린 벽·천장·문짝·창틀 ─────────────────────────
def _hole_boxes(wall, RW, RD, RH, holes, col, t=0.1):
    out = []; L = RW if wall in ("남", "북") else RD
    def put(a0, a1, z0, z1):
        if a1 - a0 < 0.01 or z1 - z0 < 0.01: return
        a = (a0 + a1) / 2
        if wall == "남": c, s = (a, -t / 2), (a1 - a0, t)
        elif wall == "북": c, s = (a, RD + t / 2), (a1 - a0, t)
        elif wall == "서": c, s = (-t / 2, a), (t, a1 - a0)
        else: c, s = (RW + t / 2, a), (t, a1 - a0)
        out.append({"종류": "벽", "자리": [round(c[0], 4), round(c[1], 4)], "크기": [round(s[0], 4), round(s[1], 4), round(z1 - z0, 4)], "바닥": round(z0, 4), "색": list(col), "_벽": wall})
    x = 0.0
    for (c, w, z0, h) in sorted(holes):
        a0, a1 = max(0.0, c - w / 2), min(L, c + w / 2)
        put(x, a0, 0, RH); put(a0, a1, 0, z0); put(a0, a1, z0 + h, RH); x = a1
    put(x, L, 0, RH)
    return out

def _on_wall(wall, RW, RD, a, inward, t):
    """벽 따라 a, 벽 안쪽으로 inward 미터 들어온 자리(+면 방 안). 두께 t 방향 크기 축."""
    if wall == "남": return [a, inward], "y"
    if wall == "북": return [a, RD - inward], "y"
    if wall == "서": return [inward, a], "x"
    return [RW - inward, a], "x"

def _bar(wall, RW, RD, a, inward, along, thick, z0, h, col, kind, tag):
    xy, ax = _on_wall(wall, RW, RD, a, inward, thick)
    size = [along, thick, h] if ax == "y" else [thick, along, h]
    return {"종류": kind, "자리": [round(xy[0], 4), round(xy[1], 4)], "크기": [round(s, 4) for s in size], "바닥": round(z0, 4), "색": list(col), "_벽": tag}

def shell(S, wall_col=None):
    """실내 세트 → 벽(구멍) · 천장 · 문짝(닫힘)·문틀·손잡이 · 창틀·가운데 살·창턱 상자. 「_벽」 = 그 벽 쪽(카메라가 벽 밖이면 그 벽 조각을 뺌)."""
    RW, RD, RH, out = _room(S)
    if out: return []
    mat = S.get("재질") or {}
    wcol = wall_col or (mat.get("벽") or {}).get("색값") or [226, 214, 186]
    holes = {w: [] for w in ("남", "북", "서", "동")}
    for d in S.get("문") or []: holes[d["벽"]].append((float(d["자리"]), float(d.get("폭", 0.9)), 0.0, 2.05))
    for w in S.get("창") or []: holes[w["벽"]].append((float(w["자리"]), float(w.get("폭", 1.2)), float(w.get("아래", 0.9)), float(w.get("높이", 1.1))))
    boxes = []
    for wall in holes: boxes += _hole_boxes(wall, RW, RD, RH, holes[wall], wcol)
    boxes.append({"종류": "천장", "자리": [RW / 2, RD / 2], "크기": [RW + 0.2, RD + 0.2, 0.08], "바닥": RH, "색": LIGHT(wcol, 1.08), "_벽": "천장"})
    fr = [236, 232, 222]
    for d in S.get("문") or []:
        wl, c, w = d["벽"], float(d["자리"]), float(d.get("폭", 0.9)); dc = d.get("색") or [150, 104, 72]
        boxes.append(_bar(wl, RW, RD, c, -0.05, w - 0.02, 0.04, 0.0, 2.03, dc, "문짝", wl))
        for s in (-1, 1): boxes.append(_bar(wl, RW, RD, c + s * (w / 2 + 0.03), 0.012, 0.06, 0.03, 0.0, 2.1, fr, "문틀", wl))
        boxes.append(_bar(wl, RW, RD, c, 0.012, w + 0.12, 0.03, 2.05, 0.06, fr, "문틀", wl))
        boxes.append(_bar(wl, RW, RD, c + w / 2 - 0.1, 0.03, 0.12, 0.04, 0.95, 0.03, STEEL, "문손잡이", wl))
    for wn in S.get("창") or []:
        wl, c, w = wn["벽"], float(wn["자리"]), float(wn.get("폭", 1.2)); z0, h = float(wn.get("아래", 0.9)), float(wn.get("높이", 1.1))
        fc = [232, 232, 228]; ft = 0.05
        for s in (-1, 1): boxes.append(_bar(wl, RW, RD, c + s * (w / 2 - ft / 2), -0.05, ft, 0.08, z0, h, fc, "창틀", wl))
        boxes.append(_bar(wl, RW, RD, c, -0.05, w, 0.08, z0 + h - ft, ft, fc, "창틀", wl))
        boxes.append(_bar(wl, RW, RD, c, -0.05, w, 0.08, z0, ft, fc, "창틀", wl))
        boxes.append(_bar(wl, RW, RD, c, -0.07, 0.04, 0.03, z0, h, fc, "창살", wl))               # 미닫이 두 짝이 겹치는 가운데 살
        boxes.append(_bar(wl, RW, RD, c, 0.06, w + 0.12, 0.14, z0 - 0.03, 0.03, fc, "창턱", wl))   # 안쪽 창턱
    return boxes


# ───────────────────────── 창밖 먼 배경판(세트 안에 실제로 세움) ─────────────────────────
OUT_PAL = {   # 시간대 → 건물 앞면·먼 건물·불 켠 창·땅
    "낮": ([214, 206, 190], [184, 192, 204], None, [150, 158, 140]), "아침": ([220, 210, 190], [186, 196, 210], None, [150, 158, 140]),
    "오후": ([222, 204, 178], [190, 190, 196], None, [150, 156, 136]),
    "밤": ([70, 74, 106], [52, 58, 90], [246, 210, 120], [40, 44, 60]), "새벽3시": ([50, 54, 84], [40, 44, 72], [236, 200, 120], [30, 34, 48]),
    "동트기전": ([104, 110, 150], [120, 128, 170], [236, 206, 140], [70, 76, 96]), "일출": ([200, 160, 150], [214, 170, 160], None, [120, 110, 100]),
}

def outside(S, t="낮", seed=7):
    """창이 난 벽마다 바깥에 맞은편 동(14~22m)·먼 동(34~48m) 줄을 세움 + 바깥 땅 판 + 층마다 창 띠(밤엔 불 켠 창 몇 칸).
    창밖은 그림을 붙이지 않는다 — 이 상자들이 세트의 일부로 깊이·윤곽·가림을 같이 낸다(수전·창틀이 항상 앞)."""
    RW, RD, RH, od = _room(S)
    if od or not S.get("창"): return []
    near, far, lit, ground = OUT_PAL.get(t) or OUT_PAL["낮"]
    rnd = random.Random(seed); out = []
    walls = sorted({w["벽"] for w in S["창"]})
    for wl in walls:
        for (d0, dd, col, lo, hi) in ((16.0, 12.0, near, 24.0, 36.0), (38.0, 12.0, far, 30.0, 46.0)):
            a = -30.0
            while a < (RW if wl in ("남", "북") else RD) + 30.0:
                w = rnd.uniform(14, 20); h = rnd.uniform(lo, hi); gap = rnd.uniform(6, 12)
                ac = a + w / 2; inward = -(d0 + dd / 2)
                xy, ax = _on_wall(wl, RW, RD, ac, inward, dd)
                size = [w, dd, h] if ax == "y" else [dd, w, h]
                out.append({"종류": "창밖동", "자리": [round(xy[0], 2), round(xy[1], 2)], "크기": [round(s, 2) for s in size], "바닥": -14.0, "색": list(col), "_창밖": wl})
                if d0 < 20:   # 맞은편 동 앞면: 층마다 창 띠(유리색), 밤엔 몇 칸 불
                    face = -(d0 - 0.06)
                    for fl in range(int(h // 2.8) - 1):   # 땅(방 바닥 14m 아래)부터 지붕 아래까지 층마다
                        z = -14.0 + fl * 2.8 + 1.0
                        out.append(_bar(wl, RW, RD, ac, face, w - 1.2, 0.1, z, 1.2, DARK(col, 0.78), "창밖창띠", None) | {"_창밖": wl})
                        if lit and rnd.random() < 0.35:
                            k = rnd.randint(0, 3); bw = (w - 1.2) / 4
                            out.append(_bar(wl, RW, RD, ac - (w - 1.2) / 2 + bw * (k + 0.5), face + 0.04, bw - 0.4, 0.1, z + 0.1, 1.0, lit, "창밖불창", None) | {"_창밖": wl})
                a += w + gap
        # 바깥 땅(방 바닥 높이 아래 14m — 위층 집이라 땅은 아래로 보임)
        xy, ax = _on_wall(wl, RW, RD, (RW if wl in ("남", "북") else RD) / 2, -60.0, 0)
        out.append({"종류": "창밖땅", "자리": [round(xy[0], 2), round(xy[1], 2)], "크기": [200.0, 110.0, 0.2] if ax == "y" else [110.0, 200.0, 0.2], "바닥": -14.2, "색": list(ground), "_창밖": wl})
    for o in out: o.pop("_벽", None)
    return out


def sky_of(S, t):
    L = (S.get("빛") or {}).get(t) or {}
    if L.get("하늘색"): return list(L["하늘색"])
    return {"밤": [40, 52, 96], "새벽3시": [24, 30, 66], "동트기전": [120, 140, 196], "일출": [250, 196, 150]}.get(t, [190, 212, 230])


# ───────────────────────── 그림 담당(물건마다 하나) ─────────────────────────
def owner(S, ledger, place):
    """소품 대장 → {물건: 세트|인물}, 걸림. 「손소품」은 인물 층만, 「놓인·붙박이·거리」는 세트만.
    손소품이 세트에도 놓여 있으면(예: 형광펜·휴대폰이 식탁 위) 그 물건이 손에 든 컷에서는 세트에서 빼고, 나머지 컷에서는 인물 주문에 넣지 않는다."""
    items = [it for g in ("붙박이", "살림", "소품") for it in S.get(g) or []]
    names = {str(it.get("종류", "")) for it in items}
    rows, hit = [], []
    syn = {"휴대전화": "휴대폰", "노트북": "노트북"}
    for x in (ledger or {}).get("물건") or []:
        if place not in (x.get("장소") or []): continue
        nm = x["이름"]; key = next((v for k, v in syn.items() if k in nm), nm.split("(")[0].split(" ")[-1])
        in_set = sorted(n for n in names if key and (key in n or n in nm))
        hand = str(x.get("갈래", "")).startswith("손소품")
        who = "인물" if hand else "세트"
        r = {"id": x["id"], "물건": nm, "그리는쪽": who, "세트에놓인것": in_set, "컷": x.get("컷") or []}
        if hand and in_set:
            r["규칙"] = "손에 든 컷 = 인물만(그 컷 세트에서 뺌) · 놓인 컷 = 세트만(인물 주문 빼는말에 넣음)"; hit.append(f"{nm}: 손소품인데 세트에도 놓임({', '.join(in_set)}) — 컷마다 한쪽만")
        if not hand and "인물" in str(x.get("방법", "")) and in_set:
            hit.append(f"{nm}: 놓인 물건인데 인물 그림 방법이 적힘 — 세트만 그림")
        if not hand and in_set: r["인물주문_빼는말"] = nm
        rows.append(r)
    return {"원칙": "세트에 놓인 물건은 세트만, 손에 든 물건은 인물만 그린다. 같은 물건이 두 층에 있으면 걸림.", "물건": rows, "걸림": hit}
