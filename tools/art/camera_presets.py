# -*- coding: utf-8 -*-
r"""시점 묶음(카메라 프리셋) — scene3d 에 붙이는 작은 모듈 (2026-12-01 3D 감독).

대표 지적: 「지금 시점이 눈높이 한 가지에 고정돼 있다. 조감·장대한 시점 등 여러 시점을 구성해야 한다.」
1화 64컷을 재 보니 카메라 높이 1.2~1.6m·숙임 ±10도 안이 다수였다(art/점검/카메라.md). 그래서 촬영 문법의 시점 13가지를
tools/art/카메라묶음.json 에 높이·각도·화각·인물 크기 규칙과 「언제 쓰는가」로 적고, 여기서 그 값으로 scene3d 카메라를 푼다.

쓰는 법(배치 파일 장의 「카메라」)
  {"크기": "원경", "보는대상": ["sae", "sin"], "방위": 180, "묶음": "대원경", "묶음값": {"인물키": [0.08, 0.1]}}
  scene3d.solve_camera 첫 줄의 갈림(「묶음」이 있으면 여기 solve 로)과 measure 끝의 갈림(여기 check 로) 두 곳만 scene3d 에 덧붙였다.
  scene3d 본문 계산(원근·그리기·검수)은 그대로 쓴다.

넓은 시점에서 생기는 문제와 여기서의 처리
  - 천장: 카메라가 천장보다 높으면 scene3d.render 가 천장 면을 그리지 않는다(뒷면 버림) → 조감·높은 부감은 천장이 저절로 걷힘.
    카메라 쪽 벽도 같은 까닭으로 잘려 「인형집 단면」이 된다. 남는 벽 위 끝은 두께가 없어 선 하나로 보이므로 벽 바깥에 두께 상자(단면 띠)를 더함.
  - 장면 밖: 실내 조감·부감은 방 밖이 빈다 → 방을 화면에 맞춰 빈 자리를 줄이고 비율을 검사(바깥비율). 바깥 장소는 배치 구역 밖 땅이
    지평선까지 비므로 「채움」(거리: 낮은 상가, 단지: 아파트 동)을 배치 구역 밖에 둘러 세움(카메라 앞을 가리지 않는 자리만).
  - 창밖: 카메라가 창 있는 벽 바깥이면 그 벽이 통째로 잘려 창틀이 사라짐 → 창 구멍 둘레에 벽 상자 4개(위·아래·왼·오른)를 더해 창틀을 만듦.
  - 작은 인물: 화면 키 12% 아래면 「점경 인물」로 검수에 적음(흰 바탕 인물 그리기 대신 크게 그려 줄이거나 배경판에 작은 사람으로).
    발 닿기는 scene3d_bg 발 검사가 그대로 봄(화면 안 모든 발 점이 바닥마스크 안).

  python camera_presets.py 자체검사
  python camera_presets.py 분포 <scene3d 결과 폴더(장소별 하위 폴더)> <출력 json> <출력 md>
  python camera_presets.py 만들기 <작업 파일 art/입체/s01L.json> <배치 폴더> <출력 배치 폴더> <입체 출력 폴더> [<전 결과 폴더> <보기 폴더>]
"""
import copy, glob, hashlib, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
TABLE = os.path.join(HERE, "카메라묶음.json")
_CACHE = {}

def table():
    if "t" not in _CACHE:
        with open(TABLE, encoding="utf-8") as f: _CACHE["t"] = json.load(f)
        global MAX_PITCH_PEOPLE
        MAX_PITCH_PEOPLE = float((_CACHE["t"].get("인물최대숙임") or {}).get("값", MAX_PITCH_PEOPLE))
    return _CACHE["t"]

MAX_PITCH_PEOPLE = 65.0   # 인물이 든 장의 최대 숙임(도). table() 를 처음 읽을 때 카메라묶음.json 「인물최대숙임」 값으로 바꿈

def preset(cs):
    """카메라 사전의 「묶음」 + 「묶음값」 → 합친 묶음 값."""
    name = cs.get("묶음")
    t = table()["묶음"]
    if name not in t: raise KeyError(f"시점 묶음 「{name}」 없음 — 카메라묶음.json 의 {list(t)}")
    p = copy.deepcopy(t[name]); p["이름"] = name
    for k, v in (cs.get("묶음값") or {}).items():
        if k == "검사" and isinstance(v, dict): p.setdefault("검사", {}).update(v)
        else: p[k] = v
    return p

def preset_people(P, has_people):
    """묶음 값에 「사람있을때」가 있고 사람이 든 장이면 그 값으로 덮은 묶음(검사 값은 통째로 바꿈) → (묶음, 바꿨나)."""
    if not (has_people and P.get("사람있을때")): return P, False
    P = copy.deepcopy(P); alt = P.pop("사람있을때")
    P.update({k: copy.deepcopy(v) for k, v in alt.items() if k != "까닭"}); return P, True

def _mid(v, default):
    if isinstance(v, (list, tuple)) and len(v) == 2: return (float(v[0]) + float(v[1])) / 2
    if isinstance(v, (int, float)): return float(v)
    return default

# ───────────────────────── 장면 덧붙임(배경 상자) ─────────────────────────
SECTION_COL = [92, 88, 82]      # 벽 두께(단면 띠)
OUTWALL_COL = [196, 194, 188]   # 창밖에서 본 바깥벽
FILL_COL = [176, 178, 184]      # 채움 건물

def wall_caps(room, C, t=0.12):
    """카메라가 안쪽에 있는 벽마다 바깥쪽에 두께 상자(바닥~천장). 위에서 보면 벽 위 끝이 띠로 보임. 잘린 벽(카메라가 바깥)에는 넣지 않음."""
    RW, RD, RH = room["가로"], room["세로"], room["높이"]; out = []
    if C[1] > 0: out.append({"종류": "벽두께(남)", "자리": [RW / 2, -t / 2], "크기": [RW + 2 * t, t, RH], "색": SECTION_COL, "_시점": True})
    if C[1] < RD: out.append({"종류": "벽두께(북)", "자리": [RW / 2, RD + t / 2], "크기": [RW + 2 * t, t, RH], "색": SECTION_COL, "_시점": True})
    if C[0] > 0: out.append({"종류": "벽두께(서)", "자리": [-t / 2, RD / 2], "크기": [t, RD, RH], "색": SECTION_COL, "_시점": True})
    if C[0] < RW: out.append({"종류": "벽두께(동)", "자리": [RW + t / 2, RD / 2], "크기": [t, RD, RH], "색": SECTION_COL, "_시점": True})
    return out

WALL_AX = {"서": ("x", 0.0, -1), "동": ("x", None, 1), "남": ("y", 0.0, -1), "북": ("y", None, 1)}
WALL_ALIAS = {"왼": "서", "오른": "동", "앞": "남", "뒤": "북"}

def window_geom(room, w):
    """창 → (창 가운데 3D, 바깥 법선, 벽을 따라가는 축 벡터, 폭, 아래, 높이, 벽 이름)."""
    wall = WALL_ALIAS.get(w.get("벽"), w.get("벽", "북")); ax, val, sg = WALL_AX[wall]
    c = float(w.get("자리", 1.0)); wd = float(w.get("폭", 1.2)); z0 = float(w.get("아래", 0.9)); hh = float(w.get("높이", 1.2))
    if ax == "y":
        y = room["세로"] if val is None else val
        return np.array([c, y, z0 + hh / 2]), np.array([0.0, float(sg), 0.0]), np.array([1.0, 0, 0]), wd, z0, hh, wall
    x = room["가로"] if val is None else val
    return np.array([x, c, z0 + hh / 2]), np.array([float(sg), 0.0, 0.0]), np.array([0, 1.0, 0]), wd, z0, hh, wall

def window_wall(room, w, t=0.14, big=5.0):
    """창 구멍을 둘러싼 바깥벽 상자 4개(카메라가 벽 바깥이라 실제 벽 면이 잘릴 때 창틀 대신)."""
    ctr, n, along, wd, z0, hh, wall = window_geom(room, w)
    off = n * t / 2; out = []
    def box(name, a0, a1, zlo, zhi):
        mid = ctr + along * (a0 + a1) / 2 + off
        size_al = a1 - a0
        sz = [size_al, t] if along[0] else [t, size_al]
        out.append({"종류": f"바깥벽({name})", "자리": [float(mid[0]), float(mid[1])], "크기": [float(sz[0]), float(sz[1]), float(zhi - zlo)],
                    "바닥": float(zlo), "색": OUTWALL_COL, "_시점": True})
    box("왼", -wd / 2 - big, -wd / 2, -big, room["높이"] + big)
    box("오른", wd / 2, wd / 2 + big, -big, room["높이"] + big)
    box("아래", -wd / 2, wd / 2, -big, z0)
    box("위", -wd / 2, wd / 2, z0 + hh, room["높이"] + big)
    return out

def _h(s):
    return int(hashlib.md5(s.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF

def fill_blocks(room, C, L, hfov, kind="단지", reach=None):
    """배치 구역 밖 땅에 채움 건물(거리: 낮은 상가, 단지: 아파트 동). 카메라에서 대상보다 가까운데 화각 안에 드는 자리는 뺌(앞을 가리지 않게).
    같은 장소·같은 종류면 늘 같은 자리(이름 기반 난수)."""
    RW, RD = room["가로"], room["세로"]; cx, cy = RW / 2, RD / 2
    reach = reach or (200.0 if kind == "단지" else 90.0)
    step = (36.0, 30.0) if kind == "단지" else (18.0, 16.0)
    fwd = np.array([L[0] - C[0], L[1] - C[1]]); dL = float(np.linalg.norm(fwd)); fwd = fwd / (dL or 1)
    out = []
    for i in range(-int(reach // step[0]), int(reach // step[0]) + 1):
        for j in range(-int(reach // step[1]), int(reach // step[1]) + 1):
            key = f"{kind}:{i}:{j}"; r1, r2, r3 = _h(key + "a"), _h(key + "b"), _h(key + "c")
            x = cx + i * step[0] + (r1 - 0.5) * step[0] * 0.3; y = cy + j * step[1] + (r2 - 0.5) * step[1] * 0.3
            if kind == "단지": sx, sy = (32.0 if r3 < 0.6 else 46.0), 11.0; hgt = 12.5 + 2.8 * int(r1 * 2)   # 4~5층 판상형
            else: sx, sy = 9.0 + 6 * r3, 9.0 + 4 * r1; hgt = 3.6 * (1 + int(r2 * 3))                          # 1~3층 상가
            if kind == "단지" and math.hypot(x - cx, y - cy) > 120: hgt = 24 + 18 * r3                        # 먼 고층(배경 지평선 높이 변화)
            if -sx / 2 - 10 < x - 0 and x < RW + sx / 2 + 10 and -sy / 2 - 10 < y and y < RD + sy / 2 + 10: continue   # 배치 구역(+10m) 안
            v = np.array([x - C[0], y - C[1]]); dist = float(np.linalg.norm(v))
            if dist < max(sx, sy) / 2 + 8: continue
            dep = float(v @ fwd); lat = abs(float(v[0] * fwd[1] - v[1] * fwd[0]))
            inview = dep > 0 and lat - max(sx, sy) / 2 < dep * math.tan(math.radians(hfov / 2 + 12))
            if inview and dep < dL + 6: continue                                                                # 대상 앞을 가림
            wide = dep > 0 and lat - max(sx, sy) / 2 < dep * math.tan(math.radians(hfov / 2 + 35))
            if not wide: continue                                                                               # 화각(훑기 여유 35도) 밖 — 그려도 안 보임
            out.append({"종류": f"채움{kind}", "자리": [round(x, 2), round(y, 2)], "크기": [sx, sy, round(hgt, 2)], "방향": 0 if r2 < 0.7 else 90,
                        "색": FILL_COL, "_시점": True, "_채움": True})
    return out

def sky_ratio(furn, cam, nx=64, ny=48, far=600.0):
    """바깥 장소의 하늘 비율 어림(성긴 광선 64×48): 땅(높이 0, far 안)과 가구 상자 어디에도 안 맞는 광선의 비율."""
    import scene3d as S
    xs = (np.arange(nx) + 0.5) / nx * S.W - S.W / 2; ys = (np.arange(ny) + 0.5) / ny * S.H - S.H / 2
    X, Y = np.meshgrid(xs / cam.fp, -ys / cam.fp)
    d = cam.f[None, None, :] + X[..., None] * cam.r[None, None, :] + Y[..., None] * cam.u[None, None, :]
    C = cam.C; hit = np.zeros(X.shape, bool)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = -C[2] / d[..., 2]
    P_ = C[None, None, :] + d * np.where(np.isfinite(t), t, 0)[..., None]
    hit |= (t > 0) & (np.abs(P_[..., 0] - C[0]) < far) & (np.abs(P_[..., 1] - C[1]) < far)
    for fu in furn:
        cx, cy = fu["자리"][:2]; sx, sy, sz = (list(fu.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; z0 = float(fu.get("바닥", 0.0))
        a = math.radians(float(fu.get("방향", 0))); ex = np.array([math.cos(a), -math.sin(a), 0]); ey = np.array([math.sin(a), math.cos(a), 0])
        o = C - np.array([cx, cy, z0 + sz / 2]); ol = np.array([o @ ex, o @ ey, o[2]]); dl = np.stack([d @ ex, d @ ey, d[..., 2]], -1)
        hs = np.array([sx / 2, sy / 2, sz / 2])
        with np.errstate(divide="ignore", invalid="ignore"):
            t1 = (-hs - ol) / dl; t2 = (hs - ol) / dl
        tn = np.nanmax(np.minimum(t1, t2), -1); tf = np.nanmin(np.maximum(t1, t2), -1)
        hit |= (tn <= tf) & (tf > 0)
    return float((~hit).mean())

# ───────────────────────── 카메라 풀기 ─────────────────────────
def _targets(scene, S):
    cs = scene["카메라_원본"]; tg = cs.get("보는대상") or [p.id for p in scene["인물"]][:1]
    if isinstance(tg, str): tg = [tg]
    people = [scene["찾기"](t) for t in tg]
    persons = [x for x in people if isinstance(x, S.Person)]
    return tg, people, persons

def _group_pts(persons, crop="발"):
    tops = [np.array([p.hc[0], p.hc[1], p.top()]) for p in persons]
    bots = [p.cut(crop) for p in persons]
    if crop == "발":
        for p in persons:
            if hasattr(p, "J") and "rank" in p.J and not getattr(p, "상자", False):
                bots += [p.J[a] * np.array([1, 1, 0]) + S_UP() * p.base for a in ("rank", "lank")]
    return tops, bots

def S_UP(): return np.array([0.0, 0.0, 1.0])

def _frame(S, cam, tops, bots, hpts, top_t, bot_t, it=6):
    """보는점을 옮겨 무리(머리 가운데 가로 평균)를 가로 가운데, 머리 꼭대기~자르는 곳 가운데를 목표 세로 자리에. → 세로 비율."""
    W, H = S.W, S.H
    def hi(): return min(tops, key=lambda q: cam.proj(q)[1] if np.isfinite(cam.proj(q)[1]) else 1e9)
    def lo(): return max(bots, key=lambda q: cam.proj(q)[1] if np.isfinite(cam.proj(q)[1]) else -1e9)
    hc = np.mean(hpts, 0)
    for _ in range(it):
        uT, vT, _z = cam.proj(hi()); uB, vB, _z2 = cam.proj(lo()); uh, vh, zh = cam.proj(hc)
        if not (np.isfinite(vT) and np.isfinite(vB) and np.isfinite(uh)):
            cam.L = hc.copy(); cam.update(); continue
        du = uh - W / 2; dv = (vT + vB) / 2 - H * (top_t + bot_t) / 2
        cam.L = cam.L + cam.r * du / cam.fp * zh - cam.u * dv / cam.fp * zh; cam.update()
    uT, vT, _ = cam.proj(hi()); uB, vB, _ = cam.proj(lo())
    return (vB - vT) / H if np.isfinite(vT) and np.isfinite(vB) else 9.0

def _az(scene, cs, S, anchor, persons):
    if cs.get("방위") is not None: return float(cs["방위"])
    if persons: return persons[0].dir
    return 180.0

def solve_fixed(scene):
    """「묶음」: "고정", 「고정」: {자리, 보는점, 세로화각, 기울기} — 세트 자리 카메라(원판·컷)를 풀지 않고 그대로 씀(2026-12-01 세트 방식).
    → scene3d 와 같은 꼴 (cam, 크기, 각도, 주인공, 대상 인물들, 메모, 방위)."""
    import scene3d as S
    cs = scene["카메라_원본"]; fx = cs["고정"]
    C = np.asarray(fx["자리"], float); L = np.asarray(fx["보는점"], float)
    cam = S.Cam(C, L, float(fx["세로화각"]), float(fx.get("기울기") or 0.0))
    tg, people, persons = _targets(scene, S) if scene.get("인물") else ([], [], [])
    main = people[0] if people else None
    f = L - C; az = (math.degrees(math.atan2(f[0], f[1])) + 360.0) % 360.0
    note = [f"고정 카메라(세트 {fx.get('세트자리') or '자리'})"]
    return cam, S.norm_size(cs.get("크기") or "전신"), S.norm_angle(cs.get("각도") or "눈높이"), main, persons, note, az

def solve(scene):
    """scene3d.solve_camera 갈림에서 부름 → scene3d 와 같은 꼴 (cam, 크기, 각도, 주인공, 대상 인물들, 메모, 방위)."""
    import scene3d as S
    cs = scene["카메라_원본"]
    if isinstance(cs.get("고정"), dict): return solve_fixed(scene)   # 2026-12-01 세트 방식(set_plan.py): 정해 둔 카메라 그대로
    P = preset(cs); kind = P["풀이"]
    size = S.norm_size(cs.get("크기")); note = [f"시점 묶음 「{P['이름']}」({kind})"]
    room = scene["방"]; outdoor = bool(room.get("야외"))
    if kind == "기존":   # scene3d 기존 풀이에 각도·기울기만 바꿔 넣음
        scene["카메라_원본"] = dict(cs, **P.get("기존", {}))
        r = S._solve_camera(scene, None); r[5].extend(note); return r
    tg, people, persons = _targets(scene, S)
    main = people[0] if people else None
    P, swapped = preset_people(P, bool(persons))   # 2026-12-01 k09e_시점: 사람이 든 조감은 바로 위 대신 높은 부감(인물 최대 숙임 65도)
    if swapped:
        kind = P["풀이"]
        note.append(f"사람이 있어 바로 위 대신 높은 부감 {P.get('높낮이각')}도(인물 최대 숙임 {MAX_PITCH_PEOPLE}도 — 그림 모델이 바로 위에서 본 사람을 못 그림)")
    roll = float(P.get("기울기", cs.get("기울기", 0.0)) or 0.0)
    vfov = float(P["화각"]) if isinstance(P.get("화각"), (int, float)) else 45.0
    add = []
    if persons:
        anchor = np.mean([p.pos for p in persons], 0)
    elif main is not None and not isinstance(main, S.Person):
        anchor = np.asarray(scene["점"](tg[0]), float).copy(); anchor[2] = 0
    else:
        anchor = np.array([room["가로"] / 2, room["세로"] / 2, 0.0])
    az = _az(scene, cs, S, anchor, persons); adir = S.compass(az)
    W, H = S.W, S.H
    angle = "눈높이"

    if kind == "위":
        RW, RD, RH = room["가로"], room["세로"], room["높이"]
        a0 = round(az / 90.0) * 90.0
        def need_h(a):
            ad = S.compass(a); ctr = np.array([RW / 2, RD / 2, 0.0]) if P.get("범위", "방") == "방" else anchor
            pts = [np.array([x, y, z]) for x in (0, RW) for y in (0, RD) for z in (0.0, RH)] if P.get("범위", "방") == "방" else \
                  [q for p in persons for q in (p.hc, p.cut("발"))]
            cam = S.Cam(ctr + S.UP * 5, ctr, vfov, roll, upref=-ad)
            def spread(h):
                cam.C = ctr + S.UP * h + ad * 0.001; cam.L = ctr.copy(); cam.update()
                return max(max(abs(u - W / 2) / (W / 2), abs(v - H / 2) / (H / 2)) for u, v, z in (cam.proj(q) for q in pts))
            h = S._bisect(spread, RH + 0.3 if not outdoor else 2.0, 200, float(P.get("채움비율", 0.94)), increasing=False); spread(h)
            return h, cam
        cands = sorted([(need_h(a), a) for a in (a0, a0 + 90)], key=lambda x: (x[0][0], abs(((x[1] - az + 180) % 360) - 180)))
        (h, cam), a = cands[0]
        if a != a0: note.append(f"방 긴 변을 화면 가로에 맞추려 화면 위쪽 방향을 {a0 % 360:.0f}→{a % 360:.0f}도로 돌림")
        angle = "바로 위"
        if not outdoor: add += wall_caps(room, cam.C)
        note.append(f"조감 높이 {cam.C[2]:.1f}m(천장 {room['높이']}m 위 — 천장 걷어 냄)" if cam.C[2] > room["높이"] else f"조감 높이 {cam.C[2]:.1f}m")

    elif kind in ("거리맞춤", "높이맞춤"):
        crop = P.get("자르기", "발"); want = _mid(P.get("인물키"), 0.5)
        top0 = 0.5 - want / 2; bot0 = 0.5 + want / 2
        if crop == "무릎": top0, bot0 = 0.97 - want, 0.97
        grp = persons or [main]
        tops, bots = _group_pts(grp, crop); hpts = [p.hc for p in grp]
        zc = (max(q[2] for q in tops) + min(q[2] for q in bots)) / 2
        Sx = np.array([anchor[0], anchor[1], zc])
        cam = S.Cam(Sx + adir, Sx, vfov, roll)
        base = max([float(getattr(p, "base", 0.0)) for p in grp] + [0.0]) if P.get("받침면위") else 0.0
        hcam = base + float(P.get("카메라높이", 0.4))
        def fit(shift, e_deg):
            top_t, bot_t = top0 + shift, bot0 + shift; e = math.radians(e_deg)
            def at(d):
                if kind == "거리맞춤":
                    C = Sx + d * (adir * math.cos(e) + S.UP * math.sin(e)); C[2] = max(C[2], 0.06)
                else: C = np.array([Sx[0] + adir[0] * d, Sx[1] + adir[1] * d, hcam])
                cam.C = C; cam.L = Sx.copy(); cam.vfov = vfov; cam.update(); return _frame(S, cam, tops, bots, hpts, top_t, bot_t)
            d = S._bisect(at, 0.25, 400, want, increasing=False); at(d); return d
        e0 = float(P.get("높낮이각", 0.0)); shift = 0.0; d = fit(0.0, e0)
        smin = (P.get("검사") or {}).get("하늘비율최소")
        if outdoor and smin:   # 바깥 열쇠 컷 하늘 기준: 인물을 화면 아래로 내리고(보는 곳을 위로), 모자라면 카메라를 낮춰 올려봄
            lim = 1.0 - bot0 if crop == "발" else 0.06
            for _ in range(24):
                fb = fill_blocks(room, cam.C, cam.L, cam.hfov(), P["채움"]) if P.get("채움") else []
                sk = sky_ratio(list(scene.get("가구") or []) + fb, cam)
                if sk >= smin + 0.02: break
                if shift + 0.03 <= lim - 0.02: shift += 0.03
                elif kind == "거리맞춤" and e0 > -24: e0 -= 3
                else: break
                d = fit(shift, e0)
            if shift or e0 != float(P.get("높낮이각", 0.0)): note.append(f"하늘 {smin:.0%} 맞추려 인물을 화면 아래로 {shift:.2f}·높낮이 {e0:+.0f}도")
        e_set = e0
        while persons and kind == "거리맞춤" and cam.pitch() < -MAX_PITCH_PEOPLE and e0 > 20:   # 인물 최대 숙임(카메라묶음.json 「인물최대숙임」)
            e0 -= 3; d = fit(shift, e0)
        if e0 != e_set: note.append(f"인물 최대 숙임 {MAX_PITCH_PEOPLE}도를 넘어 높낮이각 {e_set:.0f}→{e0:.0f}도")
        pitch = cam.pitch()
        angle = "내려보기" if pitch < -25 else "눈높이"
        if not outdoor and (cam.C[2] > room["높이"] or not (0 <= cam.C[0] <= room["가로"] and 0 <= cam.C[1] <= room["세로"])):
            add += wall_caps(room, cam.C); note.append("카메라가 방 밖·천장 위 — 카메라 쪽 벽·천장을 걷어 내고 남은 벽에 두께")
        note.append(f"거리 {d:.1f}m · 높이 {cam.C[2]:.2f}m · 숙임 {pitch:+.0f}도 · 화각 {vfov:.0f}도")

    elif kind == "천장":
        RW, RD, RH = room["가로"], room["세로"], room["높이"]; ins = 0.18
        corners = [np.array([x, y]) for x in (ins, RW - ins) for y in (ins, RD - ins)]
        far = max(corners, key=lambda c: float(np.linalg.norm(c - anchor[:2])))
        C = np.array([far[0], far[1], RH - 0.08])
        Lp = np.array([(anchor[0] + RW / 2) / 2, (anchor[1] + RD / 2) / 2, 0.55])
        grp = persons or []
        pts = [q for p in grp for q in (np.array([p.hc[0], p.hc[1], p.top()]), p.cut("발"))] + [np.array([RW / 2, RD / 2, 0.0])]
        cam = S.Cam(C, Lp, 70, roll)
        lo, hi = (P["화각"] if isinstance(P.get("화각"), list) else (58, 96))
        def fits(vf):
            cam.vfov = vf; cam.L = Lp.copy(); cam.update()
            if grp: _frame(S, cam, [q for q in pts[:-1:2]], [q for q in pts[1:-1:2]], [p.hc for p in grp], 0.5 - 0.2, 0.5 + 0.2, it=4)
            return max(max(abs(u - W / 2) / (W / 2), abs(v - H / 2) / (H / 2)) if np.isfinite(u) else 9 for u, v, z in (cam.proj(q) for q in pts))
        vf = S._bisect(fits, lo, hi, 0.86, increasing=False); fits(vf); vfov = vf
        note.append(f"천장 구석({C[0]:.1f},{C[1]:.1f}) 높이 {C[2]:.2f}m · 화각 {vf:.0f}도"); angle = "내려보기"

    elif kind == "창밖":
        wins = scene.get("창") or []
        if not wins: raise ValueError("창밖 시점: 이 장소에 창이 없음")
        wi = int(P.get("창", 0)); w = wins[wi]
        ctr, n, along, wd, z0, hh, wall = window_geom(room, w)
        grp = persons or [main]
        look = np.mean([(p.hc + p.cut("가슴")) / 2 for p in grp], 0) if grp and isinstance(grp[0], S.Person) else ctr - n
        cam = S.Cam(ctr + n * 2, look, vfov, roll)
        hf = math.radians(cam.hfov() / 2); want = float(P.get("창비율", 0.82))
        d = (wd / 2) / (want * math.tan(hf))
        C = ctr + n * d; C[2] = float(P.get("눈높이", ctr[2] + 0.05))
        cam.C = C; cam.L = look; cam.update()
        add += window_wall(room, w, float(P.get("벽두께", 0.14)))
        note.append(f"창밖: {wall}벽 창 바깥 {d:.2f}m, 높이 {C[2]:.2f}m — 바깥벽 상자로 창틀"); angle = "눈높이"

    elif kind == "시선":
        own = scene["찾기"](P.get("주인") or cs.get("주인"))
        if not isinstance(own, S.Person): raise ValueError("인물시선: 「묶음값.주인」에 보는 사람 id 가 필요")
        tgt = np.asarray(scene["점"](tg[0]), float) if not isinstance(main, S.Person) else main.eye()
        g = S.nrm(tgt - own.eye())
        C = own.eye() + g * own.head_r() * 1.25 + S.UP * 0.01
        cam = S.Cam(C, tgt, vfov, roll)
        note.append(f"{own.id} 눈 앞에서 {tg[0]} 를 봄(그 사람은 화면 밖)"); angle = "눈높이"

    elif kind == "공중":
        Lp = np.asarray(scene["점"](tg[0]), float) if tg else np.array([room["가로"] / 2, room["세로"], 6.0])
        dist = float(P.get("거리", 58)); hgt = float(P.get("높이", 22))
        C = np.array([Lp[0] + adir[0] * dist, Lp[1] + adir[1] * dist, hgt])
        yaw = float(P.get("훑기각", 0.0))
        if yaw:
            v = Lp - C; a = math.radians(-yaw)   # + = 오른쪽으로 돎(위에서 보아 시계 방향)
            v = np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a), v[2]]); Lp = C + v
            note.append(f"훑기 {yaw:+.0f}도")
        cam = S.Cam(C, Lp, vfov, roll)
        smin = (P.get("검사") or {}).get("하늘비율최소")
        if smin:
            for k in range(30):
                fb = fill_blocks(room, cam.C, cam.L, cam.hfov(), P["채움"]) if P.get("채움") else []
                if sky_ratio(list(scene.get("가구") or []) + fb, cam) >= smin + 0.03: break
                cam.L = cam.L + S.UP * (np.linalg.norm(cam.L - cam.C) * math.tan(math.radians(1.0))); cam.update()
            if k: note.append(f"하늘 {smin:.0%} 맞추려 {k}도 올려 봄")
        angle = "내려보기" if cam.pitch() < -25 else "눈높이"
        note.append(f"공중 높이 {hgt:.0f}m · 거리 {dist:.0f}m")
    else:
        raise ValueError(f"풀이 「{kind}」 모름")

    if P.get("채움") and outdoor:
        add += fill_blocks(room, cam.C, cam.L, cam.hfov(), P["채움"])
        note.append(f"배치 구역 밖 채움({P['채움']}) {sum(1 for a in add if a.get('_채움'))}채")
    if add: scene["가구"] = list(scene.get("가구") or []) + add   # 새 목록(원래 장의 가구 목록은 건드리지 않음)
    cam.update()
    if S.norm_angle(cs.get("각도")) == "뒷모습" and kind not in ("위", "시선"): angle = "뒷모습"   # 원래 뒷모습 컷은 얼굴 검사 빼기를 이어받음
    return cam, size, angle, main, persons, note, az

# ───────────────────────── 검사 ─────────────────────────
FACE_FAIL = ("얼굴이 거의 안 보임", "얼굴이 보이는 면", "뒤통수", "얼굴 면이 화면 가장자리")

def check(shot, scene, cam, ID, res, fails):
    """scene3d.measure 끝 갈림에서 부름 → 고친 걸림 목록. 묶음이 크기 규칙을 따로 주면(검사.인물키가 목록) 크기 이름 검사를 그 규칙으로 바꿈."""
    import scene3d as S
    cs = shot.get("카메라") or {}
    if isinstance(cs.get("고정"), dict): return [f for f in fails if "크기" not in str(f)]   # 세트 고정 카메라: 구도는 감독이 정함 — 크기 이름 검사만 뺌
    has_p = any(not getattr(p, "상자", False) for p in scene.get("인물") or [] if p.id in (cs.get("보는대상") or []))
    P, _sw = preset_people(preset(cs), has_p); chk = P.get("검사") or {}
    W, H = S.W, S.H; size = res.get("크기"); out = []
    tps = [p for p in scene["인물"] if p.id in (cs.get("보는대상") or []) and not getattr(p, "상자", False)]
    small = {pid for pid, q in res.get("인물", {}).items() if (q.get("머리폭px") or 0) < 40}
    replace_size = isinstance(chk.get("인물키"), list)
    for f in fails:
        if replace_size and size and f.startswith(size + ":"): continue
        if any(k in f for k in FACE_FAIL) and (P["풀이"] in ("위",) or any(f.startswith(pid) for pid in small)): continue
        if "화면 양끝으로 밀림" in f and P["풀이"] in ("천장", "위"): continue
        out.append(f)
    rec = {"묶음": P["이름"], "풀이": P["풀이"], "숙임각": round(cam.pitch(), 1), "높이m": round(float(cam.C[2]), 2), "세로화각": round(float(cam.vfov), 1)}
    tops = [res["인물"][p.id]["머리꼭대기"][1] for p in tps if res["인물"].get(p.id, {}).get("머리꼭대기")]
    fts = [res["인물"][p.id]["발"][1] for p in tps if res["인물"].get(p.id, {}).get("발")]
    if tops and fts:
        rec["인물키"] = round((max(fts) - min(tops)) / H, 3)
        rng = chk.get("인물키")
        if isinstance(rng, list) and len(rng) == 2 and not (rng[0] <= rec["인물키"] <= rng[1]):
            out.append(f"{P['이름']}: 인물키 {rec['인물키']}(기대 {rng[0]}~{rng[1]})")
    if chk.get("발화면안"):
        for p in tps:
            if not res["인물"][p.id]["발화면안"]: out.append(f"{P['이름']}: {p.id} 발이 화면 밖")
    if chk.get("숙임각"):
        lo, hi = chk["숙임각"]
        if not (lo <= cam.pitch() <= hi): out.append(f"{P['이름']}: 숙임각 {cam.pitch():.0f}도(기대 {lo}~{hi})")
    if ID is not None:
        void = float((ID < 0).mean())
        if scene["방"].get("야외"):
            rec["하늘비율"] = round(void, 3)
            if chk.get("하늘비율최대") is not None and void > chk["하늘비율최대"]: out.append(f"{P['이름']}: 하늘 {void:.0%}(최대 {chk['하늘비율최대']:.0%})")
            if chk.get("하늘비율최소") is not None and void < chk["하늘비율최소"]: out.append(f"{P['이름']}: 하늘 {void:.0%}(바깥 열쇠 컷 최소 {chk['하늘비율최소']:.0%})")
        else:
            rec["바깥비율"] = round(void, 3)
            if chk.get("바깥비율최대") is not None and void > chk["바깥비율최대"]: out.append(f"{P['이름']}: 방 밖 빈 자리 {void:.0%}(최대 {chk['바깥비율최대']:.0%})")
    if chk.get("창안") and scene.get("창"):
        ctr, n, along, wd, z0, hh, wall = window_geom(scene["방"], scene["창"][int(P.get("창", 0))])
        cs_ = [cam.proj(ctr + along * a * wd / 2 + S.UP * (b * hh / 2)) for a in (-1, 1) for b in (-1, 1)]
        us = [c[0] for c in cs_]; vs = [c[1] for c in cs_]
        rec["창화면"] = [round(min(us), 1), round(min(vs), 1), round(max(us), 1), round(max(vs), 1)]
        for p in tps:
            hc = res["인물"][p.id].get("머리가운데")
            if not hc or not (min(us) <= hc[0] <= max(us) and min(vs) <= hc[1] <= max(vs)): out.append(f"창밖: {p.id} 머리가 창 구멍 밖")
    dots = []
    for p in scene["인물"]:
        q = res["인물"].get(p.id, {})
        if q.get("머리꼭대기") and q.get("발") and q.get("발화면안"):
            hp = q["발"][1] - q["머리꼭대기"][1]
            if 0 < hp < 0.12 * H: dots.append({"누구": p.id, "키px": round(hp, 1)})
    if dots:
        rec["점경인물"] = dots
        res["주의"].append("점경 인물 " + ", ".join(f"{d['누구']} {d['키px']:.0f}px" for d in dots) + " — 흰 바탕 인물은 크게 그려 줄여 붙이고, 인형 표시는 둘레 고리로 확인")
    res["시점"] = rec
    return out

# ───────────────────────── 분포(카메라 통계) ─────────────────────────
HEIGHT_BINS = [(0, 0.3, "바닥(0~0.3m)"), (0.3, 0.9, "낮음(0.3~0.9m)"), (0.9, 1.2, "앉은 눈·허리(0.9~1.2m)"), (1.2, 1.6, "선 눈높이(1.2~1.6m)"),
               (1.6, 2.5, "머리 위(1.6~2.5m)"), (2.5, 8, "높은 자리(2.5~8m)"), (8, 1e9, "공중(8m~)")]
PITCH_BINS = [(-91, -60, "조감·바로 위(-60도 아래)"), (-60, -30, "높은 부감(-60~-30)"), (-30, -10, "약한 내려봄(-30~-10)"), (-10, 10, "수평(±10)"),
              (10, 20.5, "약한 올려봄(+10~+20)"), (20.5, 91, "강한 앙각(+20 위)")]
FOV_BINS = [(0, 20, "망원(20도 아래)"), (20, 30, "좁음(20~30)"), (30, 40, "표준 좁음(30~40)"), (40, 55, "표준(40~55)"), (55, 70, "넓음(55~70)"), (70, 180, "초광각(70 위)")]
SCALE = ["큰 얼굴", "가슴", "허리", "무릎", "전신", "원경", "대원경", "끼워 넣기(물건)"]

def _bin(v, bins):
    for lo, hi, nm in bins:
        if lo <= v < hi: return nm
    return bins[-1][2]

def scale_of(r):
    """검수 → 화면 크기 분류. 사람 장은 「크기」, 끼워 넣기는 화면 실제 폭을 사람 키 1.6m 비율로 바꿔 원경·대원경을 가름."""
    sz = r["크기"]
    if sz in ("얼굴", "아주 가까이"): return "큰 얼굴"
    if sz in ("가슴", "허리", "무릎", "전신"): return sz
    if sz == "원경":
        ks = [v.get("키비율") for v in r["인물"].values() if v.get("키비율")]
        return "대원경" if ks and max(ks) < 0.15 else "원경"
    if sz == "끼워 넣기":
        wd = (r.get("끼워넣기") or {}).get("화면실제폭m") or 0
        eq = 1.6 / max(1e-6, wd * r["화면"][1] / r["화면"][0])
        if wd >= 6: return "대원경" if eq < 0.15 else "원경"
        return "끼워 넣기(물건)"
    return sz

def distribution(root):
    rows = []
    for p in sorted(glob.glob(os.path.join(root, "*", "검수_전체.json"))):
        for r in json.load(open(p, encoding="utf-8")):
            c = r["카메라"]
            rows.append({"컷": r["id"], "장소": os.path.basename(os.path.dirname(p)), "크기": r["크기"], "각도": r["각도"], "높이m": c["높이"],
                         "숙임각": c["숙임각"], "세로화각": c["세로화각"], "화면크기": scale_of(r), "기울기": c.get("기울기") or 0,
                         "실제폭m": (r.get("끼워넣기") or {}).get("화면실제폭m")})
    rows.sort(key=lambda x: x["컷"])
    n = len(rows)
    def count(key, bins=None, order=None):
        c = {}
        for x in rows:
            k = _bin(x[key], bins) if bins else x[key]; c[k] = c.get(k, 0) + 1
        names = [b[2] for b in bins] if bins else (order or sorted(c))
        return [{"구간": nm, "컷수": c.get(nm, 0), "비율": round(c.get(nm, 0) / n, 3)} for nm in names]
    eye = [x for x in rows if 1.2 <= x["높이m"] < 1.6 and abs(x["숙임각"]) < 10]
    level = [x for x in rows if abs(x["숙임각"]) < 10]
    std_fov = [x for x in rows if 25 <= x["세로화각"] < 55]
    hum = [x for x in rows if 0.9 <= x["높이m"] < 1.6]
    people = [x for x in rows if x["화면크기"] != "끼워 넣기(물건)"]
    summ = {
        "컷수": n,
        "선눈높이_수평": {"컷수": len(eye), "비율": round(len(eye) / n, 3), "뜻": "카메라 높이 1.2~1.6m 이고 숙임 ±10도 안"},
        "수평": {"컷수": len(level), "비율": round(len(level) / n, 3), "뜻": "숙임 ±10도 안(높이 무관)"},
        "사람눈높이대": {"컷수": len(hum), "비율": round(len(hum) / n, 3), "뜻": "카메라 높이 0.9~1.6m(앉은 눈~선 눈)"},
        "표준화각": {"컷수": len(std_fov), "비율": round(len(std_fov) / n, 3), "뜻": "세로 화각 25~55도"},
        "높이_가운데값m": round(float(np.median([x["높이m"] for x in rows])), 2),
        "숙임_가운데값": round(float(np.median([x["숙임각"] for x in rows])), 1),
        "화각_가운데값": round(float(np.median([x["세로화각"] for x in rows])), 1),
        "없는시점": [nm for nm, cond in (("조감(사람 장면)", any(x["숙임각"] < -60 and x["화면크기"] != "끼워 넣기(물건)" for x in rows)),
                                          ("높은 부감(-60~-30, 사람)", any(-60 <= x["숙임각"] < -30 and x["화면크기"] in ("전신", "원경", "대원경", "무릎") for x in rows)),
                                          ("강한 앙각(+20 위)", any(x["숙임각"] >= 20.5 for x in rows)), ("벌레 눈높이(0.3m 아래, 사람)", any(x["높이m"] < 0.3 and x["화면크기"] != "끼워 넣기(물건)" for x in rows)),
                                          ("망원(20도 아래, 어깨 너머 빼고)", any(x["세로화각"] < 20 and x["각도"] != "어깨 너머" for x in rows)), ("초광각(55도 위)", any(x["세로화각"] >= 55 for x in rows)),
                                          ("대원경(사람 있는 장)", any(x["화면크기"] == "대원경" and x["크기"] != "끼워 넣기" for x in rows)),
                                          ("창밖·천장 구석", False)) if not cond],
    }
    return {"갈래": "카메라 분포", "화": "s01L", "기준": "scene3d 검수(지금 배치 파일 art/배치_동작/s01L_*.json 그대로 돌린 결과)",
            "요약": summ, "높이": count("높이m", HEIGHT_BINS), "숙임각": count("숙임각", PITCH_BINS), "세로화각": count("세로화각", FOV_BINS),
            "화면크기": count("화면크기", order=SCALE), "각도이름": count("각도"), "컷별": rows}

def _bar(k, n, w=24):
    return "█" * int(round(w * k / max(1, n))) + "·" * (w - int(round(w * k / max(1, n))))

def distribution_md(d, after=None):
    s = d["요약"]; n = s["컷수"]
    L = ["# 1화(s01L) 카메라 분포 점검", "", "작성 2026-12-01 3D 감독. 같은 내용의 기계용 판은 `art/점검/카메라.json`.", "",
         f"요지: 64컷 중 {s['사람눈높이대']['컷수']}컷({s['사람눈높이대']['비율']:.0%})이 사람 눈높이대(0.9~1.6m), "
         f"{s['수평']['컷수']}컷({s['수평']['비율']:.0%})이 수평(숙임 ±10도), {s['표준화각']['컷수']}컷({s['표준화각']['비율']:.0%})이 표준 화각(25~55도)이다. "
         f"「눈높이 고정」 지적은 숫자로 맞다.", "",
         f"근거: 지금 배치 파일 7개를 scene3d 로 그대로 돌린 검수 64장. 가운데값 — 높이 {s['높이_가운데값m']}m · 숙임 {s['숙임_가운데값']:+}도 · 세로 화각 {s['화각_가운데값']}도.", "",
         "&nbsp;", "", "## 1. 숫자", "", "| 항목 | 컷 | 비율 |", "|---|---:|---:|"]
    for k in ("선눈높이_수평", "수평", "사람눈높이대", "표준화각"):
        L.append(f"| {s[k]['뜻']} | {s[k]['컷수']} | {s[k]['비율']:.0%} |")
    for title, key in (("카메라 높이", "높이"), ("숙임각(+ 올려봄, - 내려봄)", "숙임각"), ("세로 화각", "세로화각"), ("화면 크기", "화면크기")):
        L += ["", "&nbsp;", "", f"## {title}", "", "| 구간 | 컷 | 막대 |", "|---|---:|---|"]
        for x in d[key]: L.append(f"| {x['구간']} | {x['컷수']} | `{_bar(x['컷수'], n)}` |")
    L += ["", "&nbsp;", "", "## 없는 시점", ""] + [f"- {x}" for x in s["없는시점"]]
    top = [x["컷"] for x in d["컷별"] if x["숙임각"] < -60]; big = [x["컷"] for x in d["컷별"] if x["화면크기"] == "대원경"]
    L += ["", f"읽는 법: 숙임이 -60도 아래인 {len(top)}컷({'·'.join(top)})은 모두 책상·탁자 위 물건 끼워 넣기이고, 사람이 든 장면을 위에서 내려다본 컷은 없다. "
          "올려봄은 scene3d 상한 +20도 때문에 강한 앙각이 한 장도 없다. "
          f"대원경 {len(big)}컷({'·'.join(big)})은 사람 없는 건물 끼워 넣기다. 화면 크기는 큰 얼굴·가슴·허리가 절반을 넘고 원경·대원경은 6컷뿐이다.", ""]
    if after:
        L += ["&nbsp;", "", "## 시점 묶음 적용 뒤(바꾼 컷)", "", "| 컷 | 장소 | 묶음 | 높이 | 숙임 | 화각 | 인물키 | 검사 |", "|---|---|---|---:|---:|---:|---:|---|"]
        for a in after:
            L.append(f"| {a['새컷']} | {a['장소']} | {a['묶음']} | {a['높이m']}m | {a['숙임각']:+} | {a['세로화각']} | {(a.get('인물키') if (a.get('인물키') or 0) <= 1 else '무릎 자름') or ''} | {'통과' if a['통과'] else '걸림'} |")
        L.append("")
        L += WIDE_NOTES
    return "\n".join(L)

WIDE_NOTES = ["&nbsp;", "", "## 넓은 시점에서 걸리는 것과 처리", "",
 "| 문제 | 원인 | 처리(이번에 넣은 것) | 남은 것 |", "|---|---|---|---|",
 "| 방 밖이 빔(실내 조감·부감) | 방 6면 밖은 아무것도 없음 | 방을 화면 94% 에 맞추고 방 긴 변을 화면 가로로 돌림, 「바깥비율」 12% 상한 검사(k09e 8%) | 남은 빈 자리는 배경판 지시어에 「방 밖은 검은 단면」으로 적어야 함 |",
 "| 천장·카메라 쪽 벽 | 카메라가 천장 위·벽 밖 | scene3d 가 뒷면을 버려 저절로 걷힘(인형집 단면). 남은 벽 위 끝은 두께 0 이라 벽 바깥에 두께 상자(단면 띠)를 더함 | 잘린 벽 자리 바닥 끝에 걸레받이 선이 없어 그림이 벽을 다시 그릴 수 있음 — 지시어로 막음 |",
 "| 단지·거리 바깥 땅이 빔 | 배치 구역 밖 땅이 지평선까지 맨땅 | 「채움」: 거리=1~3층 상가, 단지=4~5층 판상동(먼 곳 고층), 카메라 앞·대상 앞은 비움, 화각+35도 밖은 안 넣음 | 채움 동은 상자뿐 — 창 줄·지붕 모양은 배경판 그림이 정함 |",
 "| 하늘 | 바깥 열쇠 컷 하늘 8% 기준(기술 감독 0110 제안) | 바깥 시점(대원경·긴화각·넓은화각·단지·낮은앙각)은 인물을 화면 아래로 내리고 모자라면 카메라를 낮춰 하늘 8%+2% 를 맞춤 | 긴 화각은 하늘과 인물 크기가 맞바뀜(12.7m 건물 뒤에 하늘을 남기려면 인물키 0.12~0.15) |",
 "| 창밖에서 창틀이 사라짐 | 카메라가 벽 밖이면 그 벽 면이 통째로 버려짐 | 창 구멍 둘레 바깥벽 상자 4개(두께 14cm)로 창틀·창턱 깊이를 만듦 | 유리 반사·방범창은 그림 몫 |",
 "| 작은 인물(점경) | 대원경·조감에서 키 30~90px | 검수 「시점.점경인물」과 주의 줄로 표시. 발 검사는 그대로(작아도 바닥마스크 안 판정 통과) | 흰 바탕 인물 그리기는 512 로 줄여 읽으므로 키 90px 아래 인물은 크게 그려 줄여 붙이는 단계가 필요(qwen_edit 몫, 이번에 안 고침) |",
 "| 큰 원경의 깊이·윤곽 | 1/거리 정규화라 먼 곳이 한 밝기로 뭉침, 망원은 깊이 차 자체가 작음 | 깊이 고유값·사분위폭·윤곽 밀도를 재서 묶음별 세기 권장(카메라묶음.json 「깊이윤곽권장」). 긴 화각 k04a 사분위폭 40(보통 k12e 51), 단지 110~140 | 망원·대원경은 깊이 0.5~0.55, 윤곽 0.45~0.5 로 시험해 봐야 확정 |", ""]

# ───────────────────────── 만들기(작업 파일 → 배치 → 입체) ─────────────────────────
DROP_CAM = ("높낮이각", "위기준", "아래자리", "위자리", "화면내림", "방안", "어깨", "뒤로", "겹침")

def derive(job, lay_dir):
    """작업 파일 → {장소: 배치 사전}. 원래 배치 파일의 공통(방·가구·재질)을 그대로 복사하고, 장은 원래 장의 인물·자세를 그대로 둔 채 카메라만 바꿈."""
    out = {}
    for it in job["컷"]:
        src = os.path.join(lay_dir, it["배치파일"])
        with open(src, encoding="utf-8") as f: d = json.load(f)
        place = it["배치파일"][len("s01L_"):-len(".json")]
        o = out.setdefault(place, {"설명": f"(시점 묶음 판 — 원본 {it['배치파일']} 의 공통·인물·자세 그대로, 카메라만 바꿈. camera_presets.py 만들기로 생성)",
                                   "공통": d["공통"], "장": []})
        orig = [s for s in d["장"] if s["id"] == it["컷"]][0]
        for k_, cam in it_cams(it, orig):
            sh = copy.deepcopy(orig); sh["id"] = k_
            sh["설명"] = f"[시점 {it['묶음']}] " + (orig.get("설명") or "")
            sh["카메라"] = cam
            o["장"].append(sh)
    return out

def it_cams(it, orig):
    base = {k: v for k, v in (orig.get("카메라") or {}).items() if k not in DROP_CAM}
    base.update(it.get("카메라덧붙임") or {})
    base["묶음"] = it["묶음"]
    if it.get("묶음값"): base["묶음값"] = dict(it["묶음값"])
    nid = it.get("새컷") or it["컷"] + "_시점"
    mv = it.get("움직임")
    if not mv: return [(nid, base)]
    res = []
    for tag, over in (("시작", mv["시작"]), ("끝", mv["끝"])):
        c = copy.deepcopy(base); c.setdefault("묶음값", {}).update(over); res.append((nid if tag == "시작" else nid + "끝", c))
    return res

def build_all(job_path, lay_dir, out_lay, out_3d, before=None, view=None):
    import scene3d_bg as B
    with open(job_path, encoding="utf-8") as f: job = json.load(f)
    lays = derive(job, lay_dir); os.makedirs(out_lay, exist_ok=True)
    summary = []
    for place, d in lays.items():
        p = os.path.join(out_lay, f"s01L_{place}.json")
        with open(p, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
        od = os.path.join(out_3d, place)
        B.run(p, od)
        for sh in d["장"]:
            r = json.load(open(os.path.join(od, sh["id"] + "_검수.json"), encoding="utf-8"))
            bc = json.load(open(os.path.join(od, sh["id"] + "_배경카메라.json"), encoding="utf-8"))
            dq = depth_quality(os.path.join(od, sh["id"] + "_배경깊이.png"), os.path.join(od, sh["id"] + "_배경윤곽.png"))
            row = {"새컷": sh["id"], "원컷": sh["id"].split("_")[0], "장소": place, "묶음": sh["카메라"]["묶음"], "통과": r["검사"]["통과"], "걸림": r["검사"]["걸림"],
                   "높이m": r["카메라"]["높이"], "숙임각": r["카메라"]["숙임각"], "세로화각": r["카메라"]["세로화각"], "인물키": (r.get("시점") or {}).get("인물키"),
                   "시점": r.get("시점"), "발검사": bc.get("발검사"), "깊이윤곽": dq}
            summary.append(row)
    if before and view: compare(summary, before, out_3d, view)
    return summary

def depth_quality(dp, ep):
    """배경 깊이 그림의 쓸모: 비어 있지 않은 칸의 밝기 고유값 수·사분위 폭·하늘(0) 비율, 윤곽 밀도."""
    from PIL import Image
    d = np.asarray(Image.open(dp).convert("L")).astype(int); e = np.asarray(Image.open(ep).convert("L"))
    v = d[d > 0]
    if v.size == 0: return {"빈깊이": True}
    q1, q3 = np.percentile(v, [25, 75])
    return {"고유값": int(len(np.unique(v))), "사분위폭": int(q3 - q1), "하늘비율": round(float((d == 0).mean()), 3), "윤곽밀도": round(float((e > 0).mean()), 3)}

def compare(summary, before, out_3d, view):
    """전후 비교: 왼쪽 지금 배치, 오른쪽 새 배치, 아래 새 배경 깊이·윤곽."""
    from PIL import Image, ImageDraw
    import scene3d as S
    os.makedirs(view, exist_ok=True); f1, f2 = S._font(22), S._font(16); tiles = []
    for r in summary:
        a = os.path.join(before, r["장소"], r["원컷"] + "_배치.png"); b = os.path.join(out_3d, r["장소"], r["새컷"] + "_배치.png")
        if not (os.path.exists(a) and os.path.exists(b)): continue
        A = Image.open(a).convert("RGB").resize((576, 432)); Bi = Image.open(b).convert("RGB").resize((576, 432))
        Dp = Image.open(os.path.join(out_3d, r["장소"], r["새컷"] + "_배경깊이.png")).convert("RGB").resize((288, 216))
        Ed = Image.open(os.path.join(out_3d, r["장소"], r["새컷"] + "_배경윤곽.png")).convert("RGB").resize((288, 216))
        im = Image.new("RGB", (576 * 2 + 30, 432 + 216 + 110), (255, 255, 255)); d = ImageDraw.Draw(im)
        im.paste(A, (10, 70)); im.paste(Bi, (586 + 10, 70)); im.paste(Dp, (586 + 10, 70 + 432 + 8)); im.paste(Ed, (586 + 10 + 288, 70 + 432 + 8))
        bf = json.load(open(os.path.join(before, r["장소"], r["원컷"] + "_검수.json"), encoding="utf-8"))["카메라"]
        d.text((10, 8), f"{r['원컷']}  →  {r['새컷']}  ·  {r['묶음']}  ·  {'검사 통과' if r['통과'] else '걸림'}", fill=(28, 31, 27), font=f1)
        d.text((10, 40), f"지금: 높이 {bf['높이']:.2f}m · 숙임 {bf['숙임각']:+.0f}도 · 화각 {bf['세로화각']:.0f}도", fill=(107, 112, 103), font=f2)
        d.text((596, 40), f"새: 높이 {r['높이m']:.2f}m · 숙임 {r['숙임각']:+.0f}도 · 화각 {r['세로화각']:.0f}도 · 인물키 {r['인물키']}", fill=(107, 112, 103), font=f2)
        dq = r["깊이윤곽"]
        d.text((10, 70 + 432 + 14), f"새 배경 깊이·윤곽(오른쪽 아래): 깊이 고유값 {dq.get('고유값')} · 사분위폭 {dq.get('사분위폭')} · 하늘 {dq.get('하늘비율')} · 윤곽 밀도 {dq.get('윤곽밀도')}", fill=(107, 112, 103), font=f2)
        if not r["통과"]: d.text((10, 70 + 432 + 40), ("걸림: " + " / ".join(r["걸림"]))[:90], fill=(180, 40, 40), font=f2)
        p = os.path.join(view, f"{r['새컷']}_전후.jpg"); im.save(p, quality=90); tiles.append(im)
    if tiles:
        cols = 2; rows = math.ceil(len(tiles) / cols); tw, th = tiles[0].width // 2, tiles[0].height // 2
        sheet = Image.new("RGB", (cols * tw, rows * th), (255, 255, 255))
        for i, t in enumerate(tiles): sheet.paste(t.resize((tw, th)), ((i % cols) * tw, (i // cols) * th))
        sheet.save(os.path.join(view, "시점_전후_모음.jpg"), quality=88)

# ───────────────────────── 자체 검사 ─────────────────────────
def self_test(out_dir=None):
    import tempfile, scene3d as S, scene3d_bg as B
    out_dir = out_dir or tempfile.mkdtemp(prefix="시점묶음_"); bad = []
    F = [1152, 864]
    room = {"가로": 5.0, "세로": 4.0, "높이": 2.4}
    ppl = [{"누구": "sae", "자리": [2.0, 1.8], "자세": "서기", "시선": "sin"}, {"누구": "sin", "자리": [3.0, 1.8], "자세": "서기", "시선": "sae"}]
    base = {"방": room, "화면": F, "가구": [{"종류": "식탁", "자리": [2.5, 2.9], "크기": [1.4, 0.8, 0.75]}],
            "창": [{"벽": "북", "자리": 2.5, "폭": 1.6, "아래": 0.9, "높이": 1.1}], "문": [{"벽": "서", "자리": 1.2, "폭": 0.9}], "인물": ppl}
    two = ["sae", "sin"]
    shots = [dict(base, id="시_조감", 카메라={"크기": "전신", "보는대상": two, "방위": 180, "묶음": "조감"}),
             dict(base, id="시_높은부감", 카메라={"크기": "전신", "보는대상": two, "방위": 180, "묶음": "높은부감"}),
             dict(base, id="시_낮은앙각", 카메라={"크기": "무릎", "보는대상": two, "방위": 180, "묶음": "낮은앙각"}),
             dict(base, id="시_천장구석", 카메라={"크기": "전신", "보는대상": two, "묶음": "천장구석"}),
             dict(base, id="시_창밖", 인물=[dict(ppl[0], 자리=[2.5, 2.6], 시선=[2.5, 4.0, 1.2], 몸방향=0)], 카메라={"크기": "허리", "보는대상": ["sae"], "묶음": "창밖"}),
             dict(base, id="시_시선", 카메라={"크기": "끼워 넣기", "보는대상": ["식탁"], "묶음": "인물시선", "묶음값": {"주인": "sae"}}),
             dict(base, id="시_어깨너머", 카메라={"크기": "얼굴", "보는대상": ["sin", "sae"], "묶음": "어깨너머"}),
             dict(base, id="시_기울인구도", 카메라={"크기": "가슴", "보는대상": ["sae"], "방위": 160, "묶음": "기울인구도"}),
             dict(base, id="시_벌레", 인물=[{"종류": "상자", "누구": "통장", "자리": [2.5, 2.9], "키": 0.3, "색": [150, 205, 150], "자세": "서기", "바닥높이": 0.75, "몸방향": 180}],
                  카메라={"크기": "전신", "보는대상": ["통장"], "방위": 180, "묶음": "벌레눈높이"})]
    out_room = {"가로": 12.0, "세로": 14.0, "높이": 10.0, "야외": True}
    ob = {"방": out_room, "화면": F, "가구": [{"종류": "건물", "자리": [6.0, 13.0], "크기": [10.0, 1.6, 11.0]}],
          "인물": [{"누구": "sae", "자리": [5.5, 6.0], "자세": "서기", "몸방향": 0}, {"누구": "sin", "자리": [6.5, 6.0], "자세": "서기", "몸방향": 0}]}
    shots += [dict(ob, id="시_대원경", 카메라={"크기": "원경", "보는대상": two, "방위": 180, "묶음": "대원경"}),
              dict(ob, id="시_긴화각", 카메라={"크기": "전신", "각도": "뒷모습", "보는대상": two, "방위": 180, "묶음": "긴화각압축"}),
              dict(ob, id="시_넓은화각", 카메라={"크기": "전신", "보는대상": two, "방위": 180, "묶음": "넓은화각과장"}),
              dict(ob, id="시_단지", 인물=[], 카메라={"크기": "끼워 넣기", "보는대상": [[6.0, 12.2, 6.0]], "방위": 165, "풍경": True, "묶음": "단지전경", "묶음값": {"훑기각": -10}})]
    os.makedirs(out_dir, exist_ok=True); p = os.path.join(out_dir, "시점_자체검사.json")
    with open(p, "w", encoding="utf-8") as f: json.dump(shots, f, ensure_ascii=False)
    res = B.run(p, out_dir) or []
    by = {}
    for s in shots:
        try: by[s["id"]] = json.load(open(os.path.join(out_dir, s["id"] + "_검수.json"), encoding="utf-8"))
        except Exception as e: bad.append(f"{s['id']} 검수 없음 {e}")
    def must(c, m):
        if not c: bad.append(m)
    for k, r in by.items():
        if not r["검사"]["통과"]: bad.append(f"{k} 걸림 {r['검사']['걸림']}")
        must(r.get("시점") or k in ("시_어깨너머", "시_기울인구도"), f"{k} 「시점」 칸 없음")
    g = lambda k: by.get(k, {}).get("카메라", {})
    # 2026-12-01: 사람이 든 조감은 높은 부감(55~65도) · 사람 키 화면 25% 이상(바로 위는 그림 모델이 사람을 점으로 뭉갬)
    must(-65.5 <= g("시_조감").get("숙임각", 0) <= -50 and (by.get("시_조감", {}).get("시점") or {}).get("인물키", 0) >= 0.25,
         f"조감(사람 있음): 숙임 {g('시_조감').get('숙임각')} · 인물키 {(by.get('시_조감', {}).get('시점') or {}).get('인물키')} — 숙임 50~65도·키 25% 이상이어야")
    must(-60 <= g("시_높은부감").get("숙임각", 0) <= -35, f"높은부감 숙임 {g('시_높은부감').get('숙임각')}")
    must(g("시_낮은앙각").get("높이", 9) < 0.5 and g("시_낮은앙각").get("숙임각", 0) > 8, "낮은앙각: 낮고 올려봐야")
    must(abs(g("시_천장구석").get("높이", 0) - (room["높이"] - 0.08)) < 0.01, "천장구석: 천장 8cm 아래")
    must(g("시_창밖").get("자리", [0, 0])[1] > room["세로"], "창밖: 카메라가 북벽 바깥이어야")
    must(g("시_긴화각").get("세로화각") == 12.0 and g("시_넓은화각").get("세로화각") == 82.0, "긴·넓은 화각 값")
    must((by.get("시_대원경", {}).get("시점") or {}).get("인물키", 1) < 0.18, "대원경 인물키")
    must(g("시_벌레").get("높이", 9) < 0.75 + 0.1, "벌레: 받침면 바로 위")
    must(by.get("시_어깨너머", {}).get("각도") == "어깨 너머" and abs((g("시_기울인구도").get("기울기") or 0) - 20) < 1e-6, "기존 풀이 묶음")
    try:
        cw = json.load(open(os.path.join(out_dir, "시_창밖_배경카메라.json"), encoding="utf-8")); must(cw["발검사"]["통과"], "창밖 발 검사")
    except Exception as e: bad.append(f"창밖 배경카메라 {e}")
    # 원래 장 가구 목록을 건드리지 않음(두 번 지어도 덧붙임이 쌓이지 않음)
    S.set_screen(F); sc, *_ = S.build(copy.deepcopy(shots[0])); sc2, *_ = S.build(copy.deepcopy(shots[0]))
    must(len(sc["가구"]) == len(sc2["가구"]) >= 1, f"조감 덧붙임 상자 수 {len(sc['가구'])}·{len(sc2['가구'])}(두 번 지어도 같아야)")
    S.set_screen(S.DEFAULT_SCREEN)
    print(f"시점 묶음 자체 검사: {len(by)}장 · 걸림 {len(bad)}")
    for b in bad: print("  걸림", b)
    return not bad

def main(argv):
    cmd = argv[0] if argv else "자체검사"
    if cmd == "자체검사": return 0 if self_test(argv[1] if len(argv) > 1 else None) else 1
    if cmd == "분포":
        d = distribution(argv[1]); after = None
        if len(argv) > 4 and os.path.exists(argv[4]): after = json.load(open(argv[4], encoding="utf-8"))
        if after: d["바꾼컷"] = after
        with open(argv[2], "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
        with open(argv[3], "w", encoding="utf-8") as f: f.write(distribution_md(d, after))
        print(json.dumps(d["요약"], ensure_ascii=False)); return 0
    if cmd == "만들기":
        s = build_all(*argv[1:5], *(argv[5:7] if len(argv) >= 7 else (None, None)))
        with open(os.path.join(argv[4], "요약.json"), "w", encoding="utf-8") as f: json.dump(s, f, ensure_ascii=False, indent=1)
        for r in s: print(r["새컷"], r["묶음"], "통과" if r["통과"] else "걸림 " + " / ".join(r["걸림"]))
        return 0 if all(r["통과"] for r in s) else 1
    print(__doc__); return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
