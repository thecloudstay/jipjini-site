# -*- coding: utf-8 -*-
r"""입체 배치의 배경 전용 출력·인형 층 — 배경판 2단계 방식(art/배경/_s01L_연결설계.md 4항 S1·S2·S3·S4·S6·S7).

scene3d.py 와 같은 카메라(인물 포함해 한 번 푼 카메라)로 다음을 더 뽑는다. scene3d.py 본문은 건드리지 않고 그 함수(build·render)를 빌려 씀
(2026-11-30: 3D 감독이 scene3d.py 를 고치는 중이라 같은 파일을 두 사람이 동시에 고치지 않으려고 따로 둠).

장마다 내놓는 것(<id> = 장 id)
  <id>_배경깊이.png      인물·인형·소품 없는 깊이(1/거리, 가까울수록 밝음, 맞은 것 없음·하늘 = 0). 정규화는 배경만으로
  <id>_배경윤곽.png      배경 면 경계(벽·바닥·천장·문·창·가구 면)만. 검은 바탕 + 흰 선(그림 프로그램 윤곽 조건 입력 형식). 바닥 격자·인물 없음
  <id>_인형층.png        투명 바탕 위에 보이는 인형(가구에 가려진 부분은 이미 빠짐) + 소품 상자(노랑)
  <id>_인형마스크.png    인형층의 보이는 부분(흰색 = 인형·소품)
  <id>_인형전체마스크.png 가림을 무시한 인물 실루엣
  <id>_앞가림.png        실루엣 중 가구가 앞에 있는 부분(흰색)
  <id>_바닥마스크.png    바닥 면만 흰색(방 바닥·길 바닥 + 가구 항목에 "바닥면": true 로 표시한 보도·인도 윗면). 벽·가구·하늘은 검정
  <id>_벽바닥경계.png    화면에서 바닥이 시작하는 선(열마다 바닥 맨 위 점) — 검은 바탕 흰 선
  「인물방향」(2026-11-30): 인물별 몸방향·얼굴방향을 카메라 기준 글(정면·비스듬 왼쪽/오른쪽·왼쪽/오른쪽 옆·비스듬 뒤·뒤)과 각도로,
                         시선 대상(인물이면 화면 어느 쪽인지, 좌표면 가까운 가구 이름)을 글로 — 검수 파일에도 같게
  「앉은자리」「자동의자」(2026-11-30): 앉은 인물 밑에 받칠 가구가 없으면 배경에만 의자(앉는 판+등받이)를 넣고 의자 접점 화면 좌표를 적음
  <id>_배경카메라.json   카메라 자리·보는점·화각·기울기·화면 크기 + 「바닥경계y」(32px 열마다, 바닥 없으면 null)·「발닿는점」(인물별 왼·오른 발 화면 좌표와
                         바닥마스크 안 여부)·「재질」(장소별 벽·바닥 재질과 색 — 배치 파일 공통 「재질」)
  발 검사(2026-11-30 대표 지시 「벽과 바닥을 구분, 인물은 바닥에 서 있어야」): 화면 안에 들어온 모든 발 닿는 점이 바닥마스크 안(받침면 위에 선 상자
  인형은 그 가구 윗면)이어야 함. 걸리면 <id>_검수.json 의 「검사」에 걸림으로 더하고 통과를 거짓으로 바꿈
  + scene3d 기본 출력(<id>_배치.png · _깊이.png · _뼈대.png · _검수.json)도 같은 폴더에 함께

야외(S4): 배치 파일 「방」에 "야외": true 이거나 실행 때 --야외 를 주면 벽 4장과 천장을 그리지 않는다 — 길 바닥(지평선까지)과 건물·가로등 상자만, 하늘 = 0.
  (2026-11-30부터 scene3d.py 의 배치·깊이 그림도 「방.야외」를 따름 — 배경 출력과 배치 그림의 하늘 자리가 같음)
소품(S3): 가구 항목에 "소품": true 이거나 실행 때 --소품 이름,이름 으로 준 종류는 배경에서 빼고 인형층에 노란 상자로 넣는다.

  python scene3d_bg.py <배치 목록.json> <출력 폴더> [--장 k12e,k04a] [--야외] [--소품 노트북본체,휴대폰]
  python scene3d_bg.py <배치 목록.json> <출력 폴더> --모음표만     (뽑아 둔 폴더에 모음표.png·검수_전체.json 만 다시)
  python scene3d_bg.py --자체검사
창 없이 뒤에서 도는 작업 줄(art_jobs)이 부르는 것을 전제로 하며, 같은 출력 폴더에 두 번 동시에 돌지 않게 잠금을 건다. 기록: <출력 폴더>\배경출력_기록.txt
"""
import json, math, os, sys, time
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scene3d as S

PROP_COL = (240, 210, 40)      # 소품 상자 색(인물 인형 색표에 없는 노랑) — 큐원 지시문 「flat yellow boxes」와 같게
# 2026-12-01 0110 k12e: 사람이 든 휴대폰을 노랑 상자로 주니 큐원이 노란 휴대폰을 그림(상자 색을 소품 색으로 받음).
# 사람이 나오는 장의 든 소품은 중립 회색 상자로, 색은 글(bg_orders.PROP_EN)로 정한다. 사람 없는 소품 컷은 노랑 그대로(지시문이 「yellow boxes」).
HELD_COL = (150, 150, 150)
OUT_FAR = S.OUT_FAR            # 야외: 바닥을 이 거리(미터)까지 넓혀 지평선까지 이어지게(scene3d 와 같은 값)
_LOG = None

def log(*a):
    s = time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    if _LOG:
        try:
            with open(_LOG, "a", encoding="utf-8") as f: f.write(s + "\n")
        except Exception: pass

class Lock(S.Lock):
    def __init__(self, folder): super().__init__(folder); self.p = os.path.join(folder, ".scene3d_bg.lock")

def is_prop(fu, names=()):
    if fu.get("_배경소품"): return False   # 가구 위에 놓인 소품 — 배경에 남김(아래 mark_resting)
    return bool(fu.get("소품")) or fu.get("종류") in names or fu.get("이름") in names

HOLD_DIST = 0.25   # 소품 가운데가 어느 인물 손목에서 이 거리(미터) 안이면 「손에 든 것」

def mark_resting(scene, prop_names=()):
    """(2026-12-01) 소품 중 손에 든 것만 인형층(노랑 상자)으로, 가구·바닥에 놓인 것은 배경에 남긴다 → (새 scene, 든 것 이름들, 놓인 것 이름들).
    원인(k12e 0020): 식탁 위 노트북·형광펜·줄자까지 인형층으로 빼니 흰 바탕 단계에서 노랑 상자가 받침 없이 허공에 떠 — 큐원이 그 둘레에 탁자를 그리거나
    (배경 그려짐 7~13%) 휴대폰 옆에 노란 잡물로 남김. 놓인 소품은 배경판이 그리고(같은 장소 컷끼리 같게), 사람은 든 것만 함께 그린다.
    가구 항목 「손에듦」: true/false 로 직접 정할 수 있음."""
    furn = []; held, rest = [], []
    hands = []
    for p in scene.get("인물") or []:
        J = getattr(p, "J", None) or {}
        for k in ("rwri", "lwri"):
            if k in J: hands.append(np.asarray(J[k], float))
    for fu in scene.get("가구") or []:
        if not is_prop(fu, prop_names): furn.append(fu); continue
        name = fu.get("이름") or fu.get("종류")
        if fu.get("손에듦") is not None: hold = bool(fu["손에듦"])
        else:
            sx, sy, sz = (list(fu.get("크기", [0.1, 0.1, 0.1])) + [0.1])[:3]
            c = np.array([fu["자리"][0], fu["자리"][1], float(fu.get("바닥", 0.0)) + sz / 2])
            hold = any(float(np.linalg.norm(c - h)) < HOLD_DIST for h in hands)
        if hold: furn.append(fu); held.append(name)
        else: furn.append(dict(fu, _배경소품=True)); rest.append(name)
    return dict(scene, 가구=furn), held, rest

def _edges(ID, thick=2):
    """다른 덩어리끼리 맞닿는 곳 = 선. 검은 바탕 흰 선(uint8)."""
    H, W = ID.shape; e = np.zeros((H, W), bool)
    e[:, 1:] |= ID[:, 1:] != ID[:, :-1]; e[1:, :] |= ID[1:, :] != ID[:-1, :]
    for _ in range(max(0, thick - 1)):
        e2 = e.copy(); e2[:, 1:] |= e[:, :-1]; e2[1:, :] |= e[:-1, :]; e = e2
    return np.where(e, 255, 0).astype(np.uint8)

OUT_GAMMA = 0.5   # 바깥 깊이 곡선(2026-11-30): 발치 길 바닥이 0~2m 로 아주 가까워 1/거리 정규화하면 8~20m 건물이 거의 검게 뭉침 → 제곱근으로 먼 쪽 층을 벌림

def _depth(Zinv_valid, inv, gamma=1.0):
    """1/거리 → 0~255(배경만으로 정규화, 맞은 것 없음 = 0). gamma < 1 이면 먼 쪽 밝기 차를 벌림(가까울수록 밝게는 그대로)."""
    v = inv[Zinv_valid]
    if v.size == 0: return np.zeros(inv.shape, np.uint8)
    lo, hi = np.percentile(v, 1), v.max()
    d = 20 + 235 * np.clip((inv - lo) / (hi - lo + 1e-9), 0, 1) ** gamma
    return np.where(Zinv_valid, d, 0).astype(np.uint8)

def bg_render(scene, cam, outdoor=False, prop_names=()):
    """인물·소품 없이 배경만 굽기 → (깊이 uint8, 윤곽 uint8, ID). 카메라는 그대로(S7)."""
    return bg_render_z(scene, cam, outdoor, prop_names)[:3]

def bg_render_z(scene, cam, outdoor=False, prop_names=()):
    """bg_render 와 같고 카메라 깊이(미터, 맞은 것 없음 = inf)를 넷째로 더 돌려줌(발 검사용)."""
    furn = [fu for fu in (scene.get("가구") or []) if not is_prop(fu, prop_names)]
    # 바깥: scene3d.render 가 「방.야외」를 직접 받음(2026-11-30) — 천장·벽 없이 길 바닥(지평선까지)과 건물 상자만. 실행 때 --야외 로도 켬
    room = dict(scene["방"], 야외=bool(outdoor))
    sc = dict(scene, 방=room, 가구=furn, **({"문": [], "창": []} if outdoor else {}))
    cam_used = cam
    _out, _dep, _v, _h, ID = S.render(sc, cam_used, [])
    global _LAST_FURN; _LAST_FURN = furn
    # 깊이: 같은 카메라의 광선으로 다시 재서(render 는 Z 를 돌려주지 않음) 배경만으로 정규화
    Z = _zbuf(sc, cam_used)
    valid = (ID >= 0) & np.isfinite(Z)
    inv = np.where(valid, 1.0 / np.maximum(np.where(valid, Z, 1.0), S.NEAR), 0.0)
    return _depth(valid, inv, OUT_GAMMA if outdoor else 1.0), _edges(ID), ID, Z

_LAST_FURN = []
WIN_COL = (190, 214, 230)   # 색 밑그림의 창(sky_gen.하늘마스크_색 기본값과 같게 — 창밖 하늘 붙일 자리)

def color_plate(ID, furn, mat=None, outdoor=False):
    """(2026-12-01 0230) 배경 색 밑그림: 인물 없는 배경 ID 를 장소 색표(배치 「재질」 색값 · 가구 「색」)로 평평하게 칠함.
    원인(0110 식탁 판): 깊이·윤곽은 모양만 주고 색은 그림 모델이 씨앗마다 마음대로 골라 올리브 벽·보라 냉장고·자주 벽이 나옴 →
    painter 가 이 그림을 밑그림(잡음 제거 세기 1 미만)으로 써서 색 배치를 붙잡는다."""
    H, W = ID.shape
    wall = np.array(((mat or {}).get("벽") or {}).get("색값") or (226, 220, 204), float)
    flo = np.array(((mat or {}).get("바닥") or {}).get("색값") or S.ROOM_COL["바닥"], float)
    out = np.zeros((H, W, 3), float)
    out[ID < 0] = (196, 214, 232) if outdoor else wall
    out[ID == 0] = flo
    out[ID == 1] = np.minimum(255, wall * 0.25 + 255 * 0.75)
    for i, k in zip(range(2, 6), (1.0, 0.93, 0.97, 0.9)): out[ID == i] = wall * k
    out[ID == 10] = (150, 112, 78); out[ID == 11] = WIN_COL
    for fi, fu in enumerate(furn):
        c = np.array(fu.get("색") or S.FURN_COL[fi % len(S.FURN_COL)], float)
        for face, sh in ((0, 0.86), (1, 0.74), (2, 1.0)): out[ID == 100 + fi * 3 + face] = c * sh
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)

def _zbuf(sc, cam):
    """render 와 같은 면·상자 교차로 카메라 깊이만(인물 없음)."""
    room = sc["방"]; RW, RD, RH = room["가로"], room["세로"], room["높이"]
    dirs = S._rays(cam); C = cam.C; H, W = dirs.shape[:2]
    Z = np.full((H, W), np.inf)
    od = bool(room.get("야외"))
    planes = [(2, 0.0, +1), (2, RH, -1), (0, 0.0, +1), (0, RW, -1), (1, 0.0, +1), (1, RD, -1)]
    lo_l, lim = ([-OUT_FAR, -OUT_FAR, 0.0], [RW + OUT_FAR, RD + OUT_FAR, RH]) if od else ([0.0, 0.0, 0.0], [RW, RD, RH])
    if od: planes = planes[:1]   # 바깥은 길 바닥만
    for ax, val, sg in planes:
        if (C[ax] - val) * sg <= 0: continue
        with np.errstate(divide="ignore", invalid="ignore"): t = (val - C[ax]) / dirs[..., ax]
        P3 = C[None, None, :] + dirs * t[..., None]; ok = t > S.NEAR
        for o in range(3):
            if o != ax: ok &= (P3[..., o] >= lo_l[o] - 1e-6) & (P3[..., o] <= lim[o] + 1e-6)
        win = ok & (t < Z); Z[win] = t[win]
    for fu in sc.get("가구") or []:
        cx, cy = fu["자리"][:2]; sx, sy, sz = (list(fu.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; z0 = float(fu.get("바닥", 0.0))
        a = math.radians(float(fu.get("방향", 0))); ex = np.array([math.cos(a), -math.sin(a), 0]); ey = np.array([math.sin(a), math.cos(a), 0]); ez = S.UP
        if fu.get("세움각"):
            pa = math.radians(float(fu["세움각"])); ey, ez = math.cos(pa) * ey + math.sin(pa) * S.UP, -math.sin(pa) * ey + math.cos(pa) * S.UP
        o = C - np.array([cx, cy, z0 + sz / 2]); lo_ = np.array([-sx / 2, -sy / 2, -sz / 2]); hi_ = -lo_
        ol = np.array([o @ ex, o @ ey, o @ ez]); dl = np.stack([dirs @ ex, dirs @ ey, dirs @ ez], -1)
        with np.errstate(divide="ignore", invalid="ignore"): t1 = (lo_ - ol) / dl; t2 = (hi_ - ol) / dl
        tn = np.nanmax(np.minimum(t1, t2), -1); tf = np.nanmin(np.maximum(t1, t2), -1)
        hit = (tn <= tf) & (tn > S.NEAR) & (tn < Z); Z[hit] = tn[hit]
    return Z

def floor_mask(scene, ID, prop_names=()):
    """배경 ID(인물 없음)에서 바닥 면: 방·길 바닥(0) + 「바닥면」 표시 가구의 윗면. 받침면(가구 윗면 전부)도 따로 돌려줌."""
    furn = [fu for fu in (scene.get("가구") or []) if not is_prop(fu, prop_names)]
    m = ID == 0; tops = np.zeros(ID.shape, bool)
    for fi, fu in enumerate(furn):
        t = ID == 100 + fi * 3 + 2
        tops |= t
        if fu.get("바닥면"): m |= t
    return m, tops

def floor_edge(m, step=32):
    """열마다 바닥 맨 위 y(화면 좌표) — 벽·건물과 바닥이 만나는 화면 선."""
    H, W = m.shape; has = m.any(0); top = np.where(has, m.argmax(0), -1)
    line = np.zeros((H, W), np.uint8)
    xs = np.nonzero(has)[0]
    for x in xs:
        y = top[x]; line[max(0, y - 1):y + 2, x] = 255
    pts = [[int(x), (int(top[x]) if has[x] else None)] for x in range(0, W, step)] + [[W - 1, int(top[W - 1]) if has[W - 1] else None]]
    return line, pts, top

def feet_points(scene, cam):
    """인물별 발 닿는 점(왼·오른 발목 바로 아래 받침면 높이) → 화면 좌표·카메라 깊이·세계 점. 상자 인형은 바닥 가운데 한 점."""
    out = {}
    for p in scene["인물"]:
        if getattr(p, "상자", False) or not hasattr(p, "J") or "rank" not in p.J:
            pts = {"가운데": np.array([p.pos[0], p.pos[1], p.base])}
        else:
            pts = {nm: p.J[a] * np.array([1, 1, 0]) + S.UP * p.base for nm, a in (("오른발", "rank"), ("왼발", "lank"))}
        d = {}
        for nm, q in pts.items():
            u, v, z = cam.proj(q); d[nm] = (float(u), float(v), float(z), q)
        d["_받침"] = p.base; d["_앉음"] = bool(getattr(p, "sitting", False)); out[p.id] = d
    return out

def _facing_word(cam, P, vec):
    """세계 방향 vec(앞쪽)을 카메라 기준 글로: 정면·비스듬 왼쪽/오른쪽·왼쪽 옆/오른쪽 옆·비스듬 뒤 왼쪽/오른쪽·뒤.
    왼쪽·오른쪽 = 그 사람이 화면의 어느 쪽을 향하는지(화면 기준)."""
    v = np.array([vec[0], vec[1], 0.0]); tc = cam.C - P; tc[2] = 0
    if np.linalg.norm(v) < 1e-9 or np.linalg.norm(tc) < 1e-9: return None, None
    a = math.degrees(math.acos(np.clip(v @ tc / np.linalg.norm(v) / np.linalg.norm(tc), -1, 1)))
    u0 = cam.proj(P)[0]; u1 = cam.proj(P + v / np.linalg.norm(v) * 0.3)[0]
    side = "왼쪽" if (np.isfinite(u0) and np.isfinite(u1) and u1 < u0) else "오른쪽"
    if a < 25: w = "정면"
    elif a < 65: w = f"비스듬 {side}(정면에서 {side}으로 돎)"
    elif a < 115: w = f"{side} 옆(옆모습, 화면 {side}을 봄)"
    elif a < 155: w = f"비스듬 뒤 {side}(뒤에서 {side}으로 돎)"
    else: w = "뒤(뒷모습)"
    return w, round(a, 1)

def facing_record(scene, cam, furn=()):
    """인물별 몸방향·얼굴방향(카메라 기준 글)·시선 대상(글) — 기술 감독이 지시문에 붙임(2026-11-30)."""
    rec = {}; ids = {p.id: p for p in scene["인물"]}
    for p in scene["인물"]:
        bf = getattr(p, "bf", None); hf = getattr(p, "hf", None)
        P = np.array([p.pos[0], p.pos[1], float(p.hc[2]) if hasattr(p, "hc") else 1.0])
        bw, ba = _facing_word(cam, P, bf) if bf is not None else (None, None)
        fw, fa = _facing_word(cam, P, hf) if hf is not None else (None, None)
        g = (p.spec or {}).get("시선"); gt = None
        if isinstance(g, str):
            if g in ids:
                u = cam.proj(ids[g].hc)[0]; uo = cam.proj(p.hc)[0]
                gt = f"{g}(화면 {'왼쪽' if u < uo else '오른쪽'})" if np.isfinite(u) and np.isfinite(uo) else g
            else: gt = g
        elif isinstance(g, (list, tuple)) and len(g) >= 2:
            q = np.array(list(g) + [1.0] * (3 - len(g)), float)[:3]; best = None
            for fu in furn:   # 상자 겉면까지 거리(돌림 무시)가 가장 짧은 가구
                sx, sy, sz = (list(fu.get("크기", [1, 1, 0.75])) + [0.75])[:3]; z0 = float(fu.get("바닥", 0))
                lo_ = np.array([fu["자리"][0] - sx / 2, fu["자리"][1] - sy / 2, z0]); hi_ = np.array([fu["자리"][0] + sx / 2, fu["자리"][1] + sy / 2, z0 + sz])
                dd = float(np.linalg.norm(np.maximum(0, np.maximum(lo_ - q, q - hi_))))
                if best is None or dd < best[0]: best = (dd, fu.get("종류"))
            gt = (f"{best[1]}(높이 {q[2]:.1f}m 쪽)" if q[2] > 2.5 else best[1]) if best and best[0] < 0.5 else f"좌표 {[round(float(x), 2) for x in q]}"
        rec[p.id] = {"몸방향": bw, "몸과카메라각": ba, "얼굴방향": fw, "얼굴과카메라각": fa, "시선대상": gt,
                     "자세": (p.spec or {}).get("자세") if isinstance((p.spec or {}).get("자세"), str) else "동작 기록"}
    return rec

CHAIR_COL = (150, 120, 92)
def auto_chairs(scene, prop_names=()):
    """(2026-11-30) 앉은 인물 엉덩이 밑에 받칠 가구가 없으면 배경용 의자(앉는 판 + 등받이)를 더한다 — 배경 그림에 의자가 들어가고
    앉은 인물이 공중에 앉지 않게. 배경 출력(깊이·윤곽·바닥마스크)에만 쓰고 배치.png(인물 그림)에는 넣지 않는다."""
    furn = [fu for fu in (scene.get("가구") or []) if not is_prop(fu, prop_names)]; add = []
    for p in scene["인물"]:
        if not getattr(p, "sitting", False) or getattr(p, "상자", False) or not hasattr(p, "J"): continue
        h = p.J["hipm"]; seat = float(h[2] - 50 * p.s)
        if seat < 0.15: continue   # 바닥에 앉음(좌식) — 의자 없음
        under = False
        for fu in furn:
            sx, sy, sz = (list(fu.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; z0 = float(fu.get("바닥", 0.0)); a = math.radians(float(fu.get("방향", 0)))
            dx, dy = h[0] - fu["자리"][0], h[1] - fu["자리"][1]
            lx, ly = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
            if abs(lx) < sx / 2 + 0.05 and abs(ly) < sy / 2 + 0.05 and abs(z0 + sz - seat) < 0.25: under = True; break
        if under: continue
        bf = getattr(p, "bf", np.array([0.0, 1.0, 0.0])); c = h[:2] - bf[:2] * 0.04; bk = h[:2] - bf[:2] * 0.25
        add.append({"종류": "의자(자동)", "자리": [round(float(c[0]), 3), round(float(c[1]), 3)], "크기": [0.42, 0.42, round(seat, 3)], "방향": p.dir, "색": list(CHAIR_COL), "_앉은이": p.id})
        add.append({"종류": "의자등받이(자동)", "자리": [round(float(bk[0]), 3), round(float(bk[1]), 3)], "크기": [0.42, 0.05, 0.42], "바닥": round(seat, 3), "방향": p.dir, "색": list(CHAIR_COL), "_앉은이": p.id})
    return add

def seat_points(scene, cam, chairs):
    """앉은 인물의 의자 접점(엉덩이 밑 앉는 판 윗면) 화면 좌표."""
    out = {}
    for p in scene["인물"]:
        if not getattr(p, "sitting", False) or not hasattr(p, "J"): continue
        ch = [c for c in chairs if c.get("_앉은이") == p.id and c["종류"] == "의자(자동)"]
        z = ch[0]["크기"][2] if ch else float(p.J["hipm"][2] - 50 * p.s)
        u, v, _z = cam.proj(np.array([p.J["hipm"][0], p.J["hipm"][1], z]))
        out[p.id] = {"점": [round(float(u), 1), round(float(v), 1)] if np.isfinite(u) else None, "받침": "자동 의자" if ch else "있는 가구", "앉는판높이m": round(z, 3)}
    return out

def _in_box(q, furn):
    for fu in furn:
        sx, sy, sz = (list(fu.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; z0 = float(fu.get("바닥", 0.0)); a = math.radians(float(fu.get("방향", 0)))
        dx, dy = q[0] - fu["자리"][0], q[1] - fu["자리"][1]
        lx, ly = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
        if abs(lx) < sx / 2 - 0.02 and abs(ly) < sy / 2 - 0.02 and z0 + 0.01 < q[2] + 0.005 < z0 + sz - 0.01 and not fu.get("바닥면"):
            return fu.get("종류")
    return None

def feet_check(feet, m, tops, Z=None, furn=(), tol=4):
    """화면 안 발 점 판정: 바닥 위(바닥마스크 안, 받침면 > 0 이면 가구 윗면도) · 가구 뒤(앞 가구에 가려짐 — 앞가림으로 처리, 통과) ·
    바닥 밖(뒤에 벽·건물·하늘 = 바닥이 없는 자리, 걸림) · 가구 속(발이 상자 안에 묻힘, 걸림)."""
    H, W = m.shape; rec = {}; fails = []
    for pid, d in feet.items():
        base = d.get("_받침", 0.0); r = {}
        for nm, val in d.items():
            if nm.startswith("_"): continue
            u, v = val[0], val[1]; zf = val[2] if len(val) > 2 else None; q = val[3] if len(val) > 3 else None
            if q is not None and _in_box(q, furn):
                r[nm] = {"점": [round(u, 1), round(v, 1)] if np.isfinite(u) else None, "판정": f"가구 속({_in_box(q, furn)})"}
                fails.append(f"{pid} {nm} 이(가) 「{_in_box(q, furn)}」 상자 속에 묻힘"); continue
            if not (np.isfinite(u) and np.isfinite(v)) or not (0 <= u < W and 0 <= v < H):
                r[nm] = {"점": None if not np.isfinite(u) else [round(u, 1), round(v, 1)], "판정": "화면 밖(검사 안 함)"}; continue
            x, y = int(u), int(v); y0, y1, x0, x1 = max(0, y - tol), min(H, y + tol + 1), max(0, x - tol), min(W, x + tol + 1)
            ok = bool(m[y0:y1, x0:x1].any()) or (base > 0.01 and bool(tops[y0:y1, x0:x1].any()))
            if ok: r[nm] = {"점": [round(u, 1), round(v, 1)], "판정": "바닥 위"}; continue
            if Z is not None and zf is not None and np.isfinite(Z[y, x]) and Z[y, x] < zf - 0.03:
                r[nm] = {"점": [round(u, 1), round(v, 1)], "판정": "가구 뒤(앞가림)"}; continue
            r[nm] = {"점": [round(u, 1), round(v, 1)], "판정": "바닥 밖"}
            fails.append(f"{pid} {nm} 닿는 점({x},{y})이 바닥마스크 밖(뒤에 벽·건물·하늘)")
        if d.get("_앉음"): r["앉음"] = True
        rec[pid] = r
    return rec, fails

def doll_layers(scene, cam, prop_names=(), prop_col=None):
    """(인형층 RGBA, 보이는 마스크, 가림 무시 실루엣, 앞가림). 소품 상자도 인형층·마스크에 넣는다. prop_col: 소품 상자 색(없으면 노랑)."""
    persons = scene["인물"]
    out, _dep, _v, _h, ID = S.render(scene, cam, persons)   # 배치.png 와 같은 그림(같은 카메라 확인용)
    vis_p = ID >= 1000
    props = [i for i, fu in enumerate(scene.get("가구") or []) if is_prop(fu, prop_names)]
    vis_q = np.zeros(ID.shape, bool); shade = np.ones(ID.shape)
    for fi in props:
        for face, sh in ((0, 0.82), (1, 0.70), (2, 1.0)):
            m = ID == 100 + fi * 3 + face; vis_q |= m; shade[m] = sh
    rgba = np.zeros(ID.shape + (4,), np.uint8)
    rgba[vis_p, :3] = out[vis_p]; rgba[vis_p, 3] = 255
    pc = np.clip(np.array(prop_col or PROP_COL, float)[None, :] * shade[vis_q][:, None], 0, 255).astype(np.uint8)
    rgba[vis_q, :3] = pc; rgba[vis_q, 3] = 255
    _o2, _d2, _v2, _h2, ID2 = S.render(dict(scene, 가구=[]), cam, persons)
    sil = ID2 >= 1000
    front = sil & ~vis_p
    return rgba, (vis_p | vis_q), sil, front, out

def run_one(shot, out_dir, outdoor=None, prop_names=()):
    prev = (S.W, S.H); S.set_screen(S.screen_of(shot))
    try:
        res, _plan = S._run_shot(shot, out_dir)   # 기본 출력(배치·깊이·뼈대·검수) — 같은 장을 같은 계산으로
        scene, cam, *_ = S.build(shot)
        od = bool((shot.get("방") or {}).get("야외")) if outdoor is None else bool(outdoor)
        pn = tuple(prop_names) + tuple(fu.get("종류") for fu in (shot.get("가구") or []) if fu.get("소품"))
        held, rest = list(pn), []
        if shot.get("놓인소품배경", True): scene, held, rest = mark_resting(scene, pn)
        chairs = auto_chairs(scene, pn)
        scene_bg = dict(scene, 가구=list(scene.get("가구") or []) + chairs)   # 배경만: 앉은 인물 밑 의자 포함
        dep, edge, _ID, _Z = bg_render_z(scene_bg, cam, od, pn)
        pcol = HELD_COL if (scene.get("인물") and shot.get("든소품회색", True)) else PROP_COL
        rgba, vis, sil, front, full = doll_layers(scene, cam, pn, pcol)
        sid = str(shot.get("id") or "장"); pre = os.path.join(out_dir, sid)
        Image.fromarray(color_plate(_ID, list(_LAST_FURN), shot.get("재질"), od)).save(pre + "_배경색.png")
        Image.fromarray(np.stack([dep] * 3, -1)).save(pre + "_배경깊이.png")
        Image.fromarray(edge).save(pre + "_배경윤곽.png")
        Image.fromarray(rgba, "RGBA").save(pre + "_인형층.png")
        Image.fromarray(np.where(vis, 255, 0).astype(np.uint8)).save(pre + "_인형마스크.png")
        Image.fromarray(np.where(sil, 255, 0).astype(np.uint8)).save(pre + "_인형전체마스크.png")
        Image.fromarray(np.where(front, 255, 0).astype(np.uint8)).save(pre + "_앞가림.png")
        sc_bg = scene_bg
        fm, tops = floor_mask(sc_bg, _ID, pn)
        Image.fromarray(np.where(fm, 255, 0).astype(np.uint8)).save(pre + "_바닥마스크.png")
        eline, epts, _top = floor_edge(fm)
        Image.fromarray(eline).save(pre + "_벽바닥경계.png")
        feet = feet_points(scene, cam)
        feet_rec, feet_fail = feet_check(feet, fm, tops, _Z, [fu for fu in sc_bg["가구"] if not is_prop(fu, pn)])
        camj = {"id": sid, "화면": [S.W, S.H], "자리": [round(float(x), 4) for x in cam.C], "보는점": [round(float(x), 4) for x in cam.L],
                "세로화각": round(float(cam.vfov), 3), "가로화각": round(cam.hfov(), 3), "기울기": round(float(cam.roll), 3), "숙임각": round(cam.pitch(), 3),
                "야외": od, "소품색": ("회색" if pcol == HELD_COL else "노랑"), "소품": sorted(set(x for x in held if x)), "배경에둔소품": sorted(set(x for x in rest if x)), "깊이곡선": ("1/거리 제곱근(먼 건물 층 벌림)" if od else "1/거리"),
                "바닥경계y": epts, "바닥면적": round(float(fm.mean()), 4), "발닿는점": feet_rec, "발검사": {"통과": not feet_fail, "걸림": feet_fail},
                "재질": shot.get("재질"), "인물방향": facing_record(scene, cam, sc_bg["가구"]),
                "앉은자리": seat_points(scene, cam, chairs), "자동의자": [{k: v for k, v in c.items()} for c in chairs]}
        with open(pre + "_배경카메라.json", "w", encoding="utf-8") as f: json.dump(camj, f, ensure_ascii=False, indent=1)
        same = os.path.exists(pre + "_배치.png") and np.array_equal(np.asarray(Image.open(pre + "_배치.png").convert("RGB")), full)
        chk = dict(res.get("검사") or {"통과": True, "걸림": []})
        if feet_fail:   # 발 검사 결과를 장의 검수 파일에도 더함
            chk = {"통과": False, "걸림": list(chk.get("걸림", [])) + feet_fail}
        try:
            jp = pre + "_검수.json"; jr = json.load(open(jp, encoding="utf-8"))
            jr["검사"] = chk; jr["발검사"] = camj["발검사"]; jr["발닿는점"] = feet_rec; jr["인물방향"] = camj["인물방향"]
            with open(jp, "w", encoding="utf-8") as f: json.dump(jr, f, ensure_ascii=False, indent=1)
        except Exception as e: log("  검수 파일에 발 검사 못 씀", repr(e))
        info = {"id": sid, "야외": od, "같은카메라": bool(same), "배경면적": float((dep > 0).mean()), "인형면적": float(vis.mean()),
                "앞가림면적": float(front.mean()), "바닥면적": camj["바닥면적"], "발검사": camj["발검사"], "소품": camj["소품"], "배경에둔소품": camj["배경에둔소품"], "검사": chk}
        log(f"  {sid}: 야외 {od} · 같은 카메라 {same} · 배경 {info['배경면적']:.2f} · 바닥 {info['바닥면적']:.2f} · 인형 {info['인형면적']:.3f} · 앞가림 {info['앞가림면적']:.3f} · 발 {'통과' if not feet_fail else '걸림 ' + ' / '.join(feet_fail)}")
        return info
    finally: S.set_screen(prev)

def run(list_path, out_dir, ids=None, outdoor=None, prop_names=()):
    global _LOG
    os.makedirs(out_dir, exist_ok=True); _LOG = os.path.join(out_dir, "배경출력_기록.txt")
    try:
        with Lock(out_dir):
            shots = S.load_shots(list_path)
            if ids: shots = [s for s in shots if s.get("id") in ids]
            log("배경 전용 출력 시작", list_path, f"{len(shots)}장")
            out = [run_one(s, out_dir, outdoor, prop_names) for s in shots]
            if not ids: contact_sheet(shots, out_dir)
            log("끝", f"{len(out)}장")
            return out
    except FileExistsError:
        log("이미 도는 중(잠금)", out_dir); return None

def contact_sheet(shots, out_dir):
    """(2026-11-30) 묶음 전체를 돌렸을 때 scene3d 와 같은 모음표.png·검수_전체.json — 검수는 발 검사까지 더한 장별 검수 파일에서 읽음."""
    results, plans = [], []
    for sh in shots:
        jp = os.path.join(out_dir, f"{sh.get('id')}_검수.json")
        if not os.path.exists(jp): continue
        prev = (S.W, S.H); S.set_screen(S.screen_of(sh))
        try:
            scene, cam, *_ = S.build(sh); plans.append(S.plan_view(scene, cam)); results.append(json.load(open(jp, encoding="utf-8")))
        except Exception as e: log("  모음표용 다시 세우기 실패", sh.get("id"), repr(e))
        finally: S.set_screen(prev)
    if not results: return
    S.contact(results, plans, os.path.join(out_dir, "모음표.png"))
    with open(os.path.join(out_dir, "검수_전체.json"), "w", encoding="utf-8") as f: json.dump(results, f, ensure_ascii=False, indent=1)
    log("모음표", f"{len(results)}장 · 통과 {sum(bool(r.get('검사', {}).get('통과')) for r in results)}")

# ───────────────────────── 자체 검사 ─────────────────────────
def self_test(out_dir=None):
    import tempfile
    out_dir = out_dir or tempfile.mkdtemp(prefix="scene3d_bg_")
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m, flush=True); ok = ok and bool(c)
    F = [1152, 864]
    inner = {"id": "안", "화면": F, "방": {"가로": 5.0, "세로": 4.0, "높이": 2.4},
             "가구": [{"종류": "식탁", "자리": [2.5, 2.85], "크기": [1.4, 0.8, 0.75]}, {"종류": "휴대폰", "자리": [2.6, 2.7], "크기": [0.07, 0.15, 0.01], "바닥": 0.75, "손에듦": True},
                      {"종류": "줄자", "자리": [2.2, 2.7], "크기": [0.07, 0.07, 0.05], "바닥": 0.75, "소품": True}],
             "창": [{"벽": "북", "자리": 2.5, "폭": 1.6, "아래": 0.9, "높이": 1.1}],
             "인물": [{"누구": "sin", "자리": [1.8, 1.55], "몸방향": 61, "자세": "서기", "시선": "sae"}, {"누구": "sae", "자리": [2.5, 3.5], "몸방향": 180, "자세": "앉기", "시선": "sin"}],
             "카메라": {"크기": "허리", "각도": "눈높이", "보는대상": ["sin", "sae"], "방위": 180}}
    outer = {"id": "밖", "화면": F, "방": {"가로": 12.0, "세로": 14.0, "높이": 12.0, "야외": True},
             "가구": [{"종류": "건물", "자리": [6.0, 13.0], "크기": [10.0, 1.6, 11.0]}, {"종류": "가로등", "자리": [1.5, 6.0], "크기": [0.15, 0.15, 3.5]}], "문": [],
             "인물": [{"누구": "sae", "자리": [5.2, 6.0], "몸방향": 0, "자세": "서기"}, {"누구": "sin", "자리": [6.2, 6.0], "몸방향": 0, "자세": "서기"}],
             "카메라": {"크기": "전신", "각도": "뒷모습", "보는대상": ["sae", "sin"], "방위": 180, "높낮이각": -12}}
    os.makedirs(out_dir, exist_ok=True); p = os.path.join(out_dir, "배치.json")
    with open(p, "w", encoding="utf-8") as f: json.dump([inner, outer], f, ensure_ascii=False)
    r = run(p, out_dir, prop_names=("휴대폰",)) or []
    must(len(r) == 2, "두 장 모두 나옴")
    for x in r: must(x["같은카메라"], f"{x['id']}: 인형층을 뽑은 카메라가 배치.png 와 같음(다시 풀지 않음)")
    ld = lambda n: np.asarray(Image.open(os.path.join(out_dir, n)))
    for sid in ("안", "밖"):
        for k in ("배경깊이", "배경윤곽", "인형층", "인형마스크", "인형전체마스크", "앞가림"):
            im = Image.open(os.path.join(out_dir, f"{sid}_{k}.png")); must(im.size == tuple(F), f"{sid}_{k} 크기 1152×864")
    # 배경 깊이에 인물 모양이 비치지 않음: 인형 자리 깊이 = 인물 없는 같은 자리 깊이(사람 몸 깊이 아님)
    dep_full = ld("안_깊이.png")[..., 0].astype(int); dep_bg = ld("안_배경깊이.png")[..., 0].astype(int); m = ld("안_인형마스크.png") > 0
    must(m.mean() > 0.02, f"안: 인형이 화면에 있음({m.mean():.3f})")
    e_bg = ld("안_배경윤곽.png") > 0
    must(e_bg[m].mean() < 0.08, f"안: 배경 윤곽에 인물 모양 선이 없음(인형 자리 선 비율 {e_bg[m].mean():.3f})")
    must(not np.array_equal(dep_full, dep_bg), "안: 배경 깊이는 인물 포함 깊이와 다름")
    # 소품은 배경에서 빠지고 인형층(노랑)에 들어감
    lay = ld("안_인형층.png"); rgb = lay[..., :3].astype(float)
    yel = (lay[..., 3] > 0) & (np.abs(rgb[..., 0] - rgb[..., 1]) < 2) & (np.abs(rgb[..., 1] - rgb[..., 2]) < 2) & (rgb[..., 0] < 160) & (rgb[..., 0] > 90)   # 중립 회색(면 밝기만 다름)
    must(yel.sum() > 20, f"안: 사람이 든 휴대폰은 인형층에 회색 상자로({yel.sum()}픽셀 — 노랑이면 큐원이 노란 휴대폰을 그림)")
    cp = ld("안_배경색.png"); cjw = json.load(open(os.path.join(out_dir, "안_배경카메라.json"), encoding="utf-8"))
    must(cp.shape[:2] == (F[1], F[0]) and (np.abs(cp.astype(int) - WIN_COL).max(-1) == 0).mean() > 0.01 and cjw["소품색"] == "회색", "안: 배경 색 밑그림(창 색 자리 있음) · 소품색 기록")
    cj0 = json.load(open(os.path.join(out_dir, "안_배경카메라.json"), encoding="utf-8"))
    must(set(cj0["소품"]) == {"휴대폰"} and cj0["배경에둔소품"] == ["줄자"], f"안: 배경카메라 기록 — 든 소품 {cj0['소품']}, 식탁에 놓인 소품은 배경에 {cj0['배경에둔소품']}")
    sc_t = {"인물": [], "가구": [{"종류": "줄자", "자리": [2.2, 2.7], "크기": [0.07, 0.07, 0.05], "바닥": 0.75, "소품": True}]}
    class _P: J = {"rwri": np.array([2.2, 2.65, 0.8]), "lwri": np.array([0.0, 0.0, 0.0])}
    must(mark_resting(dict(sc_t, 인물=[_P()]))[1] == ["줄자"] and mark_resting(sc_t)[2] == ["줄자"], "손목 0.25m 안 소품은 든 것, 아니면 놓인 것")
    # 야외: 위쪽(하늘)은 0, 아래(길 바닥)는 값 있음, 방 벽 없음
    od = ld("밖_배경깊이.png")[..., 0]; hz = json.load(open(os.path.join(out_dir, "밖_검수.json"), encoding="utf-8")).get("지평선")
    bmask = od > 0
    must(od[-5:, :].min() > 0, "밖: 화면 아래(길 바닥)에 깊이 있음")
    top = od[:20, :]; must((top == 0).mean() > 0.05 or (top > 0).mean() > 0.9, "밖: 위쪽은 하늘(0) 또는 건물")
    # 건물 상자 좌우 바깥 하늘이 0 인지 — 방이었다면 벽이 깊이를 채움
    S.set_screen(F); sc, cam, *_ = S.build(outer); dep_in, _e, ID_in = bg_render(sc, cam, outdoor=False); dep_out, _e2, ID_out = bg_render(sc, cam, outdoor=True); S.set_screen(S.DEFAULT_SCREEN)
    must((dep_in == 0).mean() < (dep_out == 0).mean(), f"밖: 야외 표시면 하늘(0)이 늘어남(방 {(dep_in == 0).mean():.3f} → 야외 {(dep_out == 0).mean():.3f})")
    must(not ((ID_out >= 1) & (ID_out <= 5)).any(), "밖: 야외 배경에 천장·벽 면 없음")
    # 앞가림: 식탁 뒤에 앉은 사람의 다리 → 앞가림이 있어야
    fr = ld("안_앞가림.png") > 0; sil = ld("안_인형전체마스크.png") > 0
    must(fr.sum() > 0 and not (fr & m & (ld("안_인형층.png")[..., 3] > 0) & ~yel).any() and (fr <= sil).all(), f"안: 식탁 뒤 다리가 앞가림에({fr.sum()}픽셀), 앞가림은 실루엣 안·보이는 인형 밖")
    must(bmask.mean() > 0.3, f"밖: 배경 깊이 면적 {bmask.mean():.2f}")
    # 바닥마스크·벽바닥경계·발 검사(2026-11-30)
    for sid in ("안", "밖"):
        for k in ("바닥마스크", "벽바닥경계"):
            must(Image.open(os.path.join(out_dir, f"{sid}_{k}.png")).size == tuple(F), f"{sid}_{k} 크기 1152×864")
        cj = json.load(open(os.path.join(out_dir, f"{sid}_배경카메라.json"), encoding="utf-8"))
        fm = ld(f"{sid}_바닥마스크.png") > 0
        must(fm.mean() > 0.05, f"{sid}: 바닥마스크 면적 {fm.mean():.2f}")
        must(cj["발검사"]["통과"], f"{sid}: 발 닿는 점이 바닥 위이거나 가구 뒤 {cj['발검사']['걸림']}")
        must(any(y is not None for _x, y in cj["바닥경계y"]), f"{sid}: 바닥 경계 y 기록")
    # 벽·건물에 발을 둔 경우(바닥 경계 위) 걸려야 함: 발 점을 벽 위로 옮겨 검사
    fmb = ld("밖_바닥마스크.png") > 0; tops0 = np.zeros_like(fmb)
    _r, bad = feet_check({"x": {"오른발": (F[0] / 2, 3.0)}}, fmb, tops0)
    must(bool(bad), "밖: 하늘·건물 자리 발 점은 걸림")
    must(any(v.get("판정") == "가구 뒤(앞가림)" for v in json.load(open(os.path.join(out_dir, "안_배경카메라.json"), encoding="utf-8"))["발닿는점"]["sae"].values() if isinstance(v, dict)), "안: 식탁 뒤 새댁 발은 「가구 뒤」로 판정")
    _r2, bad2 = feet_check({"y": {"오른발": (100.0, 100.0, 2.0, np.array([2.5, 2.85, 0.3]))}}, fmb, tops0, None, [{"종류": "식탁", "자리": [2.5, 2.85], "크기": [1.4, 0.8, 0.75]}])
    must(bool(bad2), "상자 속에 묻힌 발은 걸림")
    cj = json.load(open(os.path.join(out_dir, "안_배경카메라.json"), encoding="utf-8"))
    must(any(c["종류"] == "의자(자동)" and c["_앉은이"] == "sae" for c in cj["자동의자"]) and cj["앉은자리"]["sae"]["점"], "안: 앉은 새댁 밑에 자동 의자·의자 접점 기록")
    must(all(cj["인물방향"][k]["몸방향"] and cj["인물방향"][k]["시선대상"] for k in ("sin", "sae")), f"안: 인물별 몸방향·시선 대상 글 기록 {cj['인물방향']}")
    cb = json.load(open(os.path.join(out_dir, "밖_배경카메라.json"), encoding="utf-8"))
    must(all("뒤" in cb["인물방향"][k]["몸방향"] for k in ("sae", "sin")), "밖: 뒷모습 장은 몸방향 「뒤」")
    print("자체 검사", "통과" if ok else "실패", flush=True)
    return ok

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] in ("--자체검사", "--selftest"): sys.exit(0 if self_test(a[1] if len(a) > 1 else None) else 1)
    if len(a) < 2: print(__doc__); sys.exit(2)
    ids = od = None; props = ()
    if "--장" in a: ids = set(a[a.index("--장") + 1].split(","))
    if "--야외" in a: od = True
    if "--소품" in a: props = tuple(x for x in a[a.index("--소품") + 1].split(",") if x)
    if "--모음표만" in a:   # 이미 뽑은 폴더에 모음표·검수_전체만 다시
        contact_sheet(S.load_shots(a[0]), a[1]); sys.exit(0)
    r = run(a[0], a[1], ids, od, props)
    sys.exit(0 if r else 1)
