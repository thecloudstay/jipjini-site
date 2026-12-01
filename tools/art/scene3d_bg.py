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

  python scene3d_bg.py <배치 목록.json> <출력 폴더> [--장 k12e,k04a] [--야외] [--소품 노트북본체,휴대폰] [--살림 <살림 파일> | --살림끔]
살림 뼈대(2026-12-01): art/배치_살림/<화>.json 의 장소(목록 파일 이름 <화>_<장소>.json 으로 찾음) 상자를 배경 출력에만 더함(인물을 가리는 상자는 뺌) → 배경카메라.json 「살림」.
인쇄물 붙일 면(2026-12-01): 간판·돌출간판·준공표지(또는 가구 「인쇄물」 칸) 상자의 카메라 쪽 면 네 꼭짓점 → 배경카메라.json 「붙일면」 + <id>_붙임_<인쇄물>.png.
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

def feet_points(scene, cam, edges=False):
    """인물별 발 닿는 점(왼·오른 발목 바로 아래 받침면 높이) → 화면 좌표·카메라 깊이·세계 점. 상자 인형은 바닥 가운데 한 점.
    edges=True(세트 중간점검용): 발끝·뒤꿈치 바닥 점(발목에서 앞 78·뒤 30 단위)과 상자 인형 밑면 네 귀를 더함.
    배경카메라.json·그림 고침(qwen_edit) 쪽은 지금처럼 edges=False — 그쪽 「두 발 가운데」 뜻을 바꾸지 않으려고."""
    out = {}
    for p in scene["인물"]:
        if getattr(p, "상자", False) or not hasattr(p, "J") or "rank" not in p.J:
            pts = {"가운데": np.array([p.pos[0], p.pos[1], p.base])}
            # 고침 2026-12-01(카메라 원인 ②): 상자 인형은 밑면 가운데 한 점이면 앞 모서리가 화면 아래로 더 내려와 바닥차가 생김 → 밑면 네 귀
            if edges and getattr(p, "상자", False) and hasattr(p, "ex"):
                bot = p.c - p.ey * p.h / 2
                for a, nm1 in ((-1, "오른"), (1, "왼")):
                    for g, nm2 in ((1, "앞귀"), (-1, "뒤귀")):
                        q = bot + p.ex * a * p.w / 2 + p.ez * g * p.t / 2; pts[nm1 + nm2] = np.array([q[0], q[1], p.base])
        else:
            pts = {nm: p.J[a] * np.array([1, 1, 0]) + S.UP * p.base for nm, a in (("오른발", "rank"), ("왼발", "lank"))}
            # 고침 2026-12-01(카메라 원인 ②): 발목 아래 한 점만 쓰면 발끝(앞 약 0.1m)이 화면 아래로 더 내려와 정면에서 -0.02~-0.025 가 생김 → 발끝·뒤꿈치 바닥 점 추가
            if edges and hasattr(p, "bf"):
                f = np.asarray(p.bf, float); f = f / (np.linalg.norm(f) or 1.0)
                for nm, a in (("오른", "rank"), ("왼", "lank")):
                    g0 = p.J[a] * np.array([1, 1, 0]) + S.UP * p.base
                    for tag, k in (("발끝바닥", 78.0), ("뒤꿈치바닥", -30.0)): pts[nm + tag] = g0 + f * k * p.s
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

# ───────────────────────── 거리 꾸밈(2026-12-01 기술 감독, 대원경 0300 판정) ─────────────────────────
# 원인(0300 대원경 배경판): ① 뒤쪽 건물(먼건물·먼동·채움 동)이 창 하나 없는 상자라 깊이·윤곽·색 밑그림 모두 회색 민무늬 판 → 그림 모델도 회색 민무늬로 그림
#   (camera_presets 표 「채움 동은 상자뿐 — 창 줄·지붕 모양은 배경판 그림이 정함」을 그림 모델이 못 채움)
#   ② 길(바닥 면 0번)이 지평선까지 한 장, 색 밑그림도 회청색(120,128,140) 한 장 → 짙은 남색 한 장
# → 건물 상자 옆면에 층수만큼 창·발코니 줄을, 길에 차선·횡단보도·맨홀(주차장이면 주차 칸 선)을 3D 자리(광선이 맞은 점의 상자 안 좌표·땅 좌표)로 절차 생성해
#   배경깊이(창은 들어가고 발코니는 나옴)·배경윤곽(창틀·차선 선)·배경색(유리·발코니·차선 색)에 같이 넣는다. 주차된 차·화단은 상자로 더함(배경만, 인물·시선 앞은 비움).
# 배치 파일 가구 항목 「외벽」: false 면 그 상자는 꾸미지 않음, 사전이면 층높이·칸폭 등 덮어씀. 장 「거리꾸밈」: false 면 이 절 전체를 끔.
FACADE_KINDS = ("먼건물", "먼동", "채움거리", "채움단지", "뒷건물", "주변건물")
FACADE = {"아파트": {"층높이": 2.8, "칸폭": 3.0, "창폭": 1.9, "창아래": 1.05, "창위": 2.35, "발코니": 1.0, "발코니나옴": 1.1, "세대벽": 2, "창들어감": 0.25},
          "상가": {"층높이": 3.4, "칸폭": 3.2, "창폭": 1.5, "창아래": 1.0, "창위": 2.3, "발코니": 0.0, "발코니나옴": 0.0, "세대벽": 0, "창들어감": 0.2, "가게": True}}
FACADE_PAL = {"아파트": [(228, 216, 196), (234, 222, 202), (218, 206, 188), (238, 228, 212), (226, 210, 190)],
              "상가": [(222, 208, 186), (184, 132, 108), (228, 216, 194), (204, 192, 176), (196, 150, 120)]}
GLASS, FRAME, SHOPGLASS = (120, 142, 162), (238, 238, 232), (156, 180, 194)
ROAD = {"아스팔트": (140, 142, 146), "흰선": (236, 236, 230), "노란선": (228, 192, 84), "맨홀": (98, 100, 104), "건너편인도": (196, 192, 184)}
CAR_WORDS = ("자동차", "승용차", "트럭", "택시", "버스", "주차된차")
CAR_COLS = [(232, 232, 228), (186, 188, 192), (72, 86, 112), (212, 198, 172), (150, 60, 56)]
L_WALL, L_CAP, L_PARA, L_WIN, L_FRAME, L_SHOP, L_SEP = 0, 1, 2, 3, 4, 5, 6
M_NONE, M_WHITE, M_YELLOW, M_HOLE, M_FAR = 0, 1, 2, 3, 4

def _hash(*a):
    import hashlib
    return int(hashlib.md5(":".join(str(x) for x in a).encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF

def facade_spec(fu):
    """가구 항목 → 외벽 꾸밈 값(아파트·상가) 또는 None."""
    if fu.get("외벽") is False or fu.get("소품") or fu.get("_자동"): return None
    k = str(fu.get("종류") or ""); sz = (list(fu.get("크기", [1, 1, 1])) + [1])[:3]
    if not (isinstance(fu.get("외벽"), dict) or k in FACADE_KINDS): return None
    if sz[2] < 3.0: return None
    kind = "아파트" if ("단지" in k or "동" in k or sz[2] >= 10.5) else "상가"
    sp = dict(FACADE[kind], 종류=kind)
    if isinstance(fu.get("외벽"), dict): sp.update(fu["외벽"])
    return sp

def _box_frame(fu):
    sx, sy, sz = (list(fu.get("크기", [1, 0.6, 0.75])) + [0.75])[:3]; z0 = float(fu.get("바닥", 0.0))
    a = math.radians(float(fu.get("방향", 0))); ex = np.array([math.cos(a), -math.sin(a), 0]); ey = np.array([math.sin(a), math.cos(a), 0])
    return np.array([fu["자리"][0], fu["자리"][1], z0 + sz / 2]), ex, ey, np.array([0.0, 0.0, 1.0]), (sx, sy, sz)

def facade_labels(cam, ID, Z, furn):
    """건물 옆면 화소마다 꾸밈 칸(벽·지붕턱·발코니·창·창틀·가게 유리·세대벽) → (칸 그림, 깊이 차(미터, +면 멀어짐), 색 그림(없으면 0), 칸 높이 화소)."""
    H, W = ID.shape; lab = np.full((H, W), -1, np.int16); dz = np.zeros((H, W), np.float32)
    col = np.zeros((H, W, 3), np.float32); has = np.zeros((H, W), bool); pxf = np.zeros((H, W), np.float32)
    dirs = S._rays(cam); C = cam.C
    for fi, fu in enumerate(furn):
        sp = facade_spec(fu)
        if not sp: continue
        ctr, ex, ey, ez, (sx, sy, sz) = _box_frame(fu)
        pal = FACADE_PAL[sp["종류"]]; neutral = (max(fu.get("색") or (0, 0, 0)) - min(fu.get("색") or (0, 0, 0))) < 14 or fu.get("_채움")
        base = np.array(pal[int(_hash(fu["자리"][0], fu["자리"][1], sz) * len(pal)) % len(pal)] if neutral else (fu.get("색") or pal[0]), np.float32)
        fh, bw = float(sp["층높이"]), float(sp["칸폭"]); nfl = int((sz - 0.35) // fh)
        for face, nrm_, width in ((0, ex, sy), (1, ey, sx)):
            m = ID == 100 + fi * 3 + face
            if not m.any(): continue
            ys, xs = np.nonzero(m); d = dirs[ys, xs]; t = Z[ys, xs]
            ok = np.isfinite(t)
            ys, xs, d, t = ys[ok], xs[ok], d[ok], t[ok]
            P = C[None, :] + d * t[:, None]; q = P - ctr[None, :]
            u = (q @ (ey if face == 0 else ex)) + width / 2; h = (q @ ez) + sz / 2
            nb = int(width // bw); margin = (width - nb * bw) / 2; uu = u - margin
            fl = np.floor(h / fh).astype(int); hf = h - fl * fh; b = np.floor(uu / bw).astype(int); ub = uu - b * bw
            inb = (uu >= 0) & (uu < nb * bw) & (fl < nfl) & (h > 0.25)
            L = np.full(len(ys), L_WALL, np.int16); D = np.zeros(len(ys), np.float32)
            cosv = np.maximum(np.abs(d @ nrm_) / np.linalg.norm(d, axis=1), 0.2)
            if sp.get("발코니"):
                para = inb & (hf < float(sp["발코니"])) & (fl >= 0)
                if sp.get("세대벽"): sep = inb & ((b + 1) % int(sp["세대벽"]) == 0) & (ub > bw - 0.3); L[sep & para] = L_SEP; para &= ~sep
                L[para] = L_PARA; D[para] = -float(sp["발코니나옴"]) / cosv[para]
            win = inb & (hf >= float(sp["창아래"])) & (hf <= float(sp["창위"])) & (np.abs(ub - bw / 2) <= float(sp["창폭"]) / 2)
            if sp.get("가게"): win &= fl >= 1
            L[win] = L_WIN; D[win] = float(sp["창들어감"]) / cosv[win]
            mull = win & (np.abs(ub - bw / 2) <= 0.05); L[mull] = L_FRAME
            if sp.get("가게"):
                shop = inb & (fl == 0) & (hf >= 0.25) & (hf <= 2.6) & (ub >= 0.3) & (ub <= bw - 0.3)
                L[shop] = L_SHOP; D[shop] = 0.15 / cosv[shop]
            cap = h > sz - 0.35; L[cap] = L_CAP
            D = np.clip(D, -0.15 * t, 0.15 * t)
            lab[ys, xs] = L; dz[ys, xs] = D; pxf[ys, xs] = fh * cam.fp / np.maximum(t, 1e-3)
            sh = 0.86 if face == 0 else 0.74
            cc = np.repeat(base[None, :], len(ys), 0)
            cc[L == L_PARA] = np.minimum(255, base * 1.06 + 6); cc[L == L_SEP] = base * 0.92; cc[L == L_CAP] = base * 0.9
            cc[L == L_WIN] = GLASS; cc[L == L_FRAME] = FRAME; cc[L == L_SHOP] = SHOPGLASS
            col[ys, xs] = cc * sh; has[ys, xs] = True
    return lab, dz, col, has, pxf

def road_plan(scene):
    """바깥 장 땅 꾸밈 계획: 인도(바닥면 보도·인도)에서 건물 반대쪽으로 차로 7m(가운데 노란 겹선·가장자리 흰 선·횡단보도·맨홀), 주차턱이 있으면 주차 칸.
    축이 기운 인도(방향 0·90·180·270 밖)는 건너뜀 → 계획 사전 또는 None."""
    furn = scene.get("가구") or []
    walks = [fu for fu in furn if fu.get("바닥면") and any(k in str(fu.get("종류") or "") for k in ("인도", "보도"))]
    stops = [fu for fu in furn if str(fu.get("종류") or "") == "주차턱"]
    blds = [fu for fu in furn if "건물" in str(fu.get("종류") or "") or (str(fu.get("종류") or "") in ("건물", "계단실") ) or ((list(fu.get("크기", [0, 0, 0])) + [0])[2] >= 3.0 and not fu.get("_채움") and "전봇대" not in str(fu.get("종류")) and "가로" not in str(fu.get("종류")))]
    if not walks and not stops: return None
    plan = {"주차": [], "길": None}
    bc = np.mean([fu["자리"][:2] for fu in blds], 0) if blds else None
    if walks:
        w = max(walks, key=lambda fu: fu["크기"][0] * fu["크기"][1])
        if int(round(float(w.get("방향", 0)))) % 90 == 0:
            ax = 0 if (w["크기"][0] >= w["크기"][1]) != (int(round(float(w.get("방향", 0)))) % 180 == 90) else 1
            half = (w["크기"][1] if ax == 0 else w["크기"][0]) / 2; cpos = w["자리"][1 - ax]
            side = -1.0 if (bc is None or bc[1 - ax] >= cpos) else 1.0   # 건물 반대쪽
            curb = cpos + side * half
            if not stops: plan["길"] = {"축": ax, "연석": curb, "쪽": side, "폭": 7.0, "인도": w}
    for st in stops:
        ax = 0 if st["크기"][0] >= st["크기"][1] else 1
        side = -1.0 if (bc is None or bc[1 - ax] >= st["자리"][1 - ax]) else 1.0
        plan["주차"].append({"자리": list(st["자리"][:2]), "축": ax, "쪽": side, "폭": 2.5, "길이": 5.0})
    return plan if (plan["길"] or plan["주차"]) else None

def _persons_xy(scene):
    out = []
    for p in scene.get("인물") or []:
        J = getattr(p, "J", None) or {}
        if "hipm" in J: out.append(np.asarray(J["hipm"], float)[:2])
        elif J: out.append(np.mean([np.asarray(v, float)[:2] for v in J.values()], 0))
        elif isinstance(p, dict) and p.get("자리"): out.append(np.asarray(p["자리"][:2], float))
    return out

def _blocks_view(xy, r, cam, persons):
    """상자 가운데 xy(반지름 r)가 카메라→인물 시선 띠(2.2m) 안이고 인물보다 가까우면 참."""
    C = np.asarray(cam.C[:2], float)
    for p in persons:
        v = p - C; L2 = float(v @ v)
        if L2 < 1e-6: continue
        t = float(np.clip((np.asarray(xy) - C) @ v / L2, 0, 1))
        if t < 0.98 and float(np.linalg.norm(np.asarray(xy) - (C + t * v))) < 1.6 + r: return True
    return False

def _road_span(plan, room):
    """차로를 따라 꾸밀 범위(인도 길이 안, 없으면 배치 구역)."""
    g = plan["길"]; ax = g["축"]; w = g.get("인도")
    if w:
        c, L_ = float(w["자리"][ax]), float(w["크기"][0] if ax == 0 else w["크기"][1])
        return c - L_ / 2 + 1.5, c + L_ / 2 - 1.5
    lim = room["가로"] if ax == 0 else room["세로"]; return 1.5, lim - 1.5

def _cross_at(plan, scene, room):
    """횡단보도 자리(차로 축 좌표). 인물이 차로 위에 서 있으면 그 자리(길에 선 까닭이 보이게 — 0300 대원경: 두 사람이 연석에서 2.6m 차로 위),
    아니면 인물에서 4m 넘게 떨어진 곳."""
    g = plan["길"]; ax = g["축"]; persons = _persons_xy(scene)
    on = [p for p in persons if 0 <= (p[1 - ax] - g["연석"]) * g["쪽"] <= g["폭"]]
    if on: return float(np.mean([p[ax] for p in on]))
    lo, hi = _road_span(plan, room)
    cands = [x for x in np.arange(lo, hi + 1e-6, 0.5) if all(abs(x - p[ax]) >= 4.0 for p in persons)]
    if not cands: return None
    return float(cands[int(_hash("횡단", lo, hi) * len(cands)) % len(cands)])

def _in_view(cam, xyz):
    try:
        u, v, z = cam.proj(np.asarray(xyz, float))
        return bool(np.isfinite(u) and 0 <= u < S.W and 0 <= v < S.H)
    except Exception: return False

def street_props(scene, cam, shot):
    """주차된 차(차로 연석 쪽·주차 칸)와 화단(인도 건물 쪽) 상자 — 배경만. 인물 3.5m 안·카메라→인물 시선 앞은 비움. 배치에 차가 있으면 차는 안 넣음."""
    room = scene.get("방") or {}
    if not room.get("야외"): return []
    plan = road_plan(scene)
    if not plan: return []
    furn = scene.get("가구") or []; persons = _persons_xy(scene); out = []
    has_car = any(any(w in str(fu.get("종류") or "") for w in CAR_WORDS) for fu in furn)
    far = lambda xy, d: all(float(np.linalg.norm(np.asarray(xy) - p)) >= d for p in persons)
    def car(xy, ax, key):
        c = CAR_COLS[int(_hash("차색", key) * len(CAR_COLS)) % len(CAR_COLS)]; dirg = 0 if ax == 0 else 90
        L_, Wd = 4.3, 1.75
        body = {"종류": "주차된차", "자리": [round(float(xy[0]), 2), round(float(xy[1]), 2)], "크기": [L_, Wd, 0.78], "바닥": 0.22, "방향": dirg, "색": list(c), "_자동": True}
        off = np.array([0.25, 0.0]) if ax == 0 else np.array([0.0, 0.25])
        cab = {"종류": "주차된차", "자리": [round(float(xy[0] - off[0]), 2), round(float(xy[1] - off[1]), 2)], "크기": [2.3, 1.52, 0.62], "바닥": 1.0, "방향": dirg,
               "색": [int(c[0] * 0.55 + 60), int(c[1] * 0.55 + 70), int(c[2] * 0.55 + 85)], "_자동": True}
        tyre = []
        for sx_ in (-1, 1):
            for sy_ in (-1, 1):
                d_ = np.array([sx_ * 1.35, sy_ * 0.7]) if ax == 0 else np.array([sy_ * 0.7, sx_ * 1.35])
                tyre.append({"종류": "주차된차", "자리": [round(float(xy[0] + d_[0]), 2), round(float(xy[1] + d_[1]), 2)], "크기": [0.62, 0.3, 0.42] if ax == 0 else [0.3, 0.62, 0.42], "색": [52, 52, 56], "_자동": True})
        return [body, cab] + tyre
    if plan.get("길"):
        g = plan["길"]; ax = g["축"]; lo, hi = _road_span(plan, room); cross = _cross_at(plan, scene, room)
        xyz = lambda v, off, z: (v, off, z) if ax == 0 else (off, v, z)
        if not has_car:
            lane = g["연석"] + g["쪽"] * 1.25; n = 0
            for x in sorted(np.arange(lo + 1.0, hi - 1.0 + 1e-6, 0.5), key=lambda v: (not _in_view(cam, xyz(v, lane, 0.8)), _hash("차자리", v))):
                xy = (x, lane) if ax == 0 else (lane, x)
                if n >= 2 or not far(xy, 3.5) or (cross is not None and abs(x - cross) < 4.5) or _blocks_view(xy, 2.2, cam, persons): continue
                if any(abs(x - (o["자리"][ax])) < 5.5 for o in out if o.get("_차몸")): continue
                cs = car(xy, ax, f"{x:.1f}"); cs[0]["_차몸"] = True; out += cs; n += 1
        w = g["인도"]; wz = float(w.get("바닥", 0.0)) + float((list(w.get("크기")) + [0.15])[2])
        back = g["연석"] - g["쪽"] * ((w["크기"][1] if ax == 0 else w["크기"][0]) - 0.45)
        doors = [fu["자리"][ax] for fu in furn if "문" in str(fu.get("종류") or "")]
        has_bed = any("화단" in str(fu.get("종류") or "") for fu in furn); n = 0
        for x in sorted(np.arange(lo, hi + 1e-6, 0.5), key=lambda v: (not _in_view(cam, xyz(v, back, 0.5)), _hash("화단자리", v))):
            xy = (x, back) if ax == 0 else (back, x)
            if has_bed or n >= 3 or not far(xy, 1.8) or any(abs(x - d) < 1.4 for d in doors) or _blocks_view(xy, 0.9, cam, persons): continue
            if any(abs(x - o["자리"][ax]) < 3.0 for o in out if o.get("_화단")): continue
            box = {"종류": "화단(자동)", "자리": [round(float(xy[0]), 2), round(float(xy[1]), 2)], "크기": [1.6, 0.55, 0.42] if ax == 0 else [0.55, 1.6, 0.42], "바닥": wz, "색": [150, 118, 88], "_자동": True, "_화단": True}
            leaf = dict(box, 종류="화단(자동)", 크기=[1.45, 0.45, 0.38] if ax == 0 else [0.45, 1.45, 0.38], 바닥=wz + 0.42, 색=[112, 152, 96]); leaf.pop("_화단", None)
            out += [box, leaf]; n += 1
    if plan.get("주차") and not has_car:
        for i, st in enumerate(plan["주차"]):
            ax = st["축"]; xy = np.array(st["자리"], float); xy[1 - ax] += st["쪽"] * 2.6
            if _hash("주차칸", i, st["자리"][0]) < 0.35 or not far(xy, 3.4) or _blocks_view(xy, 2.2, cam, persons): continue
            out += car(tuple(xy), 1 - ax, f"칸{i}")
    for o in out: o.pop("_차몸", None); o.pop("_화단", None)
    return out

def road_labels(scene, cam, ID, Z):
    """바깥 땅(0번 면) 화소마다 표시(흰 선·노란 선·맨홀·건너편 인도) → (표시 그림, 1m 화소)."""
    H, W = ID.shape; lab = np.zeros((H, W), np.int8); pm = np.zeros((H, W), np.float32)
    room = scene.get("방") or {}
    if not room.get("야외"): return lab, pm
    plan = road_plan(scene)
    if not plan: return lab, pm
    m = (ID == 0) & np.isfinite(Z)
    ys, xs = np.nonzero(m)
    if not len(ys): return lab, pm
    d = S._rays(cam)[ys, xs]; t = Z[ys, xs]; P = cam.C[None, :] + d * t[:, None]
    L = np.zeros(len(ys), np.int8); pm[ys, xs] = cam.fp / np.maximum(t, 1e-3)
    g = plan.get("길")
    if g:
        ax = g["축"]; a = P[:, ax]; o = (P[:, 1 - ax] - g["연석"]) * g["쪽"]   # o: 연석에서 차로 쪽으로 미터
        road = (o >= 0) & (o <= g["폭"])
        L[road & (np.abs(o - 0.25) <= 0.07)] = M_WHITE; L[road & (np.abs(o - (g["폭"] - 0.25)) <= 0.07)] = M_WHITE
        c = g["폭"] / 2; L[road & ((np.abs(o - (c - 0.11)) <= 0.07) | (np.abs(o - (c + 0.11)) <= 0.07))] = M_YELLOW
        cross = _cross_at(plan, scene, room)
        if cross is not None:
            zb = road & (np.abs(a - cross) <= 2.0); stripe = (np.floor((o - 0.45) / 0.45).astype(int) % 2 == 0) & (o >= 0.45) & (o <= g["폭"] - 0.45)
            L[zb] = 0; L[zb & stripe] = M_WHITE
        for i in range(3):
            lo, hi = _road_span(plan, room); mx = lo + _hash("맨홀", i) * max(1.0, hi - lo); mo = 1.6 + _hash("맨홀o", i) * (g["폭"] - 3.2)
            if cross is not None and abs(mx - cross) < 3.0: continue
            r = np.hypot(a - mx, o - mo); L[road & (r <= 0.36)] = M_HOLE
        L[(o > g["폭"]) & (o <= g["폭"] + 3.0)] = M_FAR
        L[(o > g["폭"]) & (np.abs(o - g["폭"]) <= 0.1)] = M_WHITE   # 건너편 연석
    for st in plan.get("주차") or []:
        ax = st["축"]; a = P[:, ax] - st["자리"][ax]; o = (P[:, 1 - ax] - st["자리"][1 - ax]) * st["쪽"]
        inb = (o >= -0.3) & (o <= st["길이"])
        L[inb & ((np.abs(a - st["폭"] / 2) <= 0.06) | (np.abs(a + st["폭"] / 2) <= 0.06))] = M_WHITE
    lab[ys, xs] = L
    return lab, pm

def street_detail(scene, cam, ID, Z, furn, outdoor):
    """거리 꾸밈 한 벌 → {"Z": 고친 깊이, "선": 더할 윤곽(bool), "칠": (색, 마스크) 목록, "기록": 사전} 또는 None."""
    if not outdoor: return None
    H, W = ID.shape
    lab, dz, col, has, pxf = facade_labels(cam, ID, Z, furn)
    rl, pm = road_labels(scene, cam, ID, Z)
    Z2 = np.where(np.isfinite(Z), Z + dz, Z)
    det_px = has & (pxf >= 9)                                  # 층 높이가 9화소 넘는 곳만 창 줄(더 멀면 뭉개져 무늬가 됨 — 색만 바탕색으로)
    lab_e = np.where(det_px, lab, -1).astype(np.int32)
    e = np.zeros((H, W), bool)
    e[:, 1:] |= (lab_e[:, 1:] != lab_e[:, :-1]) & (lab_e[:, 1:] >= 0) & (lab_e[:, :-1] >= 0)
    e[1:, :] |= (lab_e[1:, :] != lab_e[:-1, :]) & (lab_e[1:, :] >= 0) & (lab_e[:-1, :] >= 0)
    road_px = pm >= 10                                         # 1m 가 10화소 넘는 땅만 차선 선
    rle = np.where(road_px & (rl != M_FAR), rl, 0).astype(np.int32)
    e[:, 1:] |= (rle[:, 1:] != rle[:, :-1]) & road_px[:, 1:]; e[1:, :] |= (rle[1:, :] != rle[:-1, :]) & road_px[1:, :]
    paint = []
    far_fac = has & ~det_px
    col_f = col.copy()
    if far_fac.any():   # 먼 건물: 창 줄 대신 바탕색만(회색 민무늬 대신 따뜻한 외벽 색)
        lab_far = np.where(far_fac, lab, -1)
        win_far = (lab_far == L_WIN) | (lab_far == L_FRAME) | (lab_far == L_SHOP)
        col_f[win_far] = col_f[win_far] * 0.55 + np.array(GLASS, np.float32) * 0.45 * (1.0 if True else 0)
    paint.append((col_f, has))
    rc = np.zeros((H, W, 3), np.float32); rm = (ID == 0)
    rc[rm] = ROAD["아스팔트"]
    for code, key in ((M_WHITE, "흰선"), (M_YELLOW, "노란선"), (M_HOLE, "맨홀"), (M_FAR, "건너편인도")):
        mm = rl == code
        if code in (M_WHITE, M_YELLOW): mm &= pm >= 4   # 너무 먼 선은 안 칠함(가는 선이 깜빡이는 점이 됨)
        rc[mm] = ROAD[key]
    plan = road_plan(scene)
    if plan and plan.get("길"): paint.append((rc, rm))
    elif plan:
        rc2 = np.zeros((H, W, 3), np.float32); mm = (rl == M_WHITE) & (pm >= 4); rc2[mm] = ROAD["흰선"]; paint.append((rc2, mm))
    rec = {"꾸민건물": int(sum(1 for fu in furn if facade_spec(fu))), "창줄면적": round(float(det_px.mean()), 4), "땅표시면적": round(float((rl > 0).mean()), 4),
           "길": bool(plan and plan.get("길")), "주차칸": len((plan or {}).get("주차") or [])}
    return {"Z": Z2, "선": e, "칠": paint, "기록": rec}

# ───────────────────────── 살림 뼈대(2026-12-01 본편 1차 「실내가 텅 빔」) ─────────────────────────
# 원인: 방·현관·거실 배치에 가구 상자가 1~3개뿐이라 배경깊이·윤곽·색 밑그림이 빈 상자(벽·바닥·창) → 색 밑그림 0.9 가 빈 방을 붙잡아 그림도 빈 방.
# 식탁은 배치 파일에 부엌 살림을 넣어 풀렸음(0020). 방·현관·거실은 3D 감독 배치 파일을 건드리지 않고 art/배치_살림/<화>.json 의 장소별 상자를
# 배경 출력에만 더한다(의자·거리 소품과 같은 길). 인물을 가리거나 인물 자리에 겹치는 상자는 빼서 인형층·앞가림이 그대로 — 이미 그린 흰 바탕 인물을 다시 씀.
HOME_CLEAR = 0.35     # 인물 엉덩이(바닥 위 점)에서 상자 가장자리까지 최소 거리(미터)
HOME_FRONT = 0.25     # 상자가 인물보다 이만큼(미터) 넘게 카메라 쪽이면 「가림」
HOME_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "art", "배치_살림"))

def home_spec(list_path, path=None):
    """배치 목록 파일 이름 「<화>_<장소>.json」 → (장소, 살림 사전) 또는 (None, None). path 를 주면 그 파일."""
    nm = os.path.splitext(os.path.basename(list_path or ""))[0]
    ep, _, place = nm.partition("_")
    p = path or os.path.join(HOME_DIR, ep + ".json")
    if not (place and os.path.exists(p)): return None, None
    try:
        with open(p, encoding="utf-8") as f: d = json.load(f)
    except Exception as e: log("  살림 파일 읽기 실패", p, repr(e)); return None, None
    sp = (d.get("장소") or {}).get(place)
    return (place, sp) if sp else (None, None)

def _box_z(fu, cam):
    """상자 하나만의 카메라 깊이(미터, 안 맞으면 inf)."""
    dirs = S._rays(cam); C = cam.C; H, W = dirs.shape[:2]
    ctr, ex, ey, ez, (sx, sy, sz) = _box_frame(fu)
    o = C - ctr; lo_ = np.array([-sx / 2, -sy / 2, -sz / 2]); hi_ = -lo_
    ol = np.array([o @ ex, o @ ey, o @ ez]); dl = np.stack([dirs @ ex, dirs @ ey, dirs @ ez], -1)
    with np.errstate(divide="ignore", invalid="ignore"): t1 = (lo_ - ol) / dl; t2 = (hi_ - ol) / dl
    tn = np.nanmax(np.minimum(t1, t2), -1); tf = np.nanmin(np.maximum(t1, t2), -1)
    return np.where((tn <= tf) & (tn > S.NEAR), tn, np.inf)

def _rect_gap(fu, xy):
    """바닥 위 점 xy 에서 상자 바닥 사각형까지 거리(안이면 0)."""
    a = math.radians(float(fu.get("방향", 0))); dx, dy = xy[0] - fu["자리"][0], xy[1] - fu["자리"][1]
    lx, ly = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
    sx, sy = (list(fu.get("크기", [1, 1])) + [1])[:2]
    return math.hypot(max(0.0, abs(lx) - sx / 2), max(0.0, abs(ly) - sy / 2))

def _boxes_overlap(a, b, pad=0.01):
    (ca, *_r, sa), (cb, *_q, sb) = _box_frame(a), _box_frame(b)
    return all(abs(ca[i] - cb[i]) < (sa[i] + sb[i]) / 2 - pad for i in range(3))

def home_props(scene, cam, spec, prop_names=()):
    """살림 상자 → (넣을 상자 목록, 기록). 인물 자리·시선 가림·잘린 벽·천장 위 카메라·기존 가구와 겹침을 뺌."""
    if not spec: return [], None
    room = scene["방"]; RW, RD, RH = room["가로"], room["세로"], room["높이"]; C = cam.C
    persons = [p for p in scene.get("인물") or [] if hasattr(p, "J") and p.J]
    hips = [np.asarray(p.J.get("hipm", np.mean([np.asarray(v, float) for v in p.J.values()], 0)), float) for p in persons]
    _o, _d, _v, _h, ID = S.render(dict(scene, 가구=[]), cam, persons)   # 인물만 — 사람별 실루엣
    sil = {}
    for i, p in enumerate(persons):
        m = (ID >= 1000 + i * 20) & (ID < 1000 + (i + 1) * 20)
        if m.any(): sil[i] = (m, float(np.linalg.norm(hips[i] - C)))
    cut_wall = {"서": C[0] < 0.0, "동": C[0] > RW, "남": C[1] < 0.0, "북": C[1] > RD, "천장": C[2] > RH - 0.02, "바닥": False}
    have = [fu for fu in scene.get("가구") or [] if not is_prop(fu, prop_names)]
    keep, drop = [], []
    base_ok = True
    for it in spec.get("가구") or []:
        fu = {k: v for k, v in it.items() if k not in ("벽", "얹음")}; fu["_살림"] = True; nm = it.get("종류")
        why = None
        if it.get("얹음") and not base_ok: why = "받침 상자를 뺌"
        elif cut_wall.get(it.get("벽", "바닥")): why = f"카메라가 {it.get('벽')} 밖(그 면이 잘림)"
        else:
            ctr, ex, ey, ez, sz3 = _box_frame(fu)
            q = C - ctr; lq = np.abs([q @ ex, q @ ey, q @ ez])
            if all(lq[i] < sz3[i] / 2 + 0.25 for i in range(3)): why = "카메라가 상자 속·바로 옆"
        if why is None and not it.get("얹음") and min((list(fu.get("크기", [1, 1, 1])) + [1])[:3]) > 0.05:   # 얇은 벽 붙이(몰딩·문틀·콘센트)는 겹쳐도 됨
            hit = [h.get("종류") for h in have if _boxes_overlap(fu, h)]
            if hit: why = f"이미 있는 가구와 겹침({hit[0]})"
        if why is None and it.get("벽", "바닥") in ("바닥",):
            for i, h in enumerate(hips):
                if float(getattr(persons[i], "base", 0.0) or 0.0) > 0.2: continue   # 가구 위 인형(책상 위 통장)은 바닥 상자와 안 견줌 — 가림은 아래에서 봄
                if _rect_gap(fu, h[:2]) < HOME_CLEAR: why = f"인물 자리({persons[i].id}) {HOME_CLEAR}m 안"; break
        if why is None and sil:
            Zb = _box_z(fu, cam)
            for i, (m, dp) in sil.items():
                n = int((m & (Zb < dp - HOME_FRONT)).sum())
                if n > 0: why = f"{persons[i].id} 를 가림({n}픽셀)"; break
        if why: drop.append([nm, why])
        else: keep.append(fu)
        if not it.get("얹음"): base_ok = why is None
    rec = {"넣음": [k.get("종류") for k in keep], "뺌": drop}
    return keep, rec

def recolor(furn, table):
    """배경 출력용 가구 색 덮기(「색덮기」: 종류 → 색). 원래 목록은 그대로."""
    if not table: return list(furn)
    return [dict(fu, 색=list(table[fu.get("종류")])) if fu.get("종류") in table and not fu.get("_살림") else fu for fu in furn]

# ───────────────────────── 인쇄물 붙일 면(2026-12-01 본편 1차 k03a 간판 가짜 글자) ─────────────────────────
# 원인: 간판 글자를 그림 모델에 맡김 → 뭉개진 가짜 글자. 배경판에는 빈 간판판만 그리게 하고(빼는 말에 글자), 인쇄물 조판 그림(art/인쇄물/<화>/*.png)을
# 이 면의 네 꼭짓점(화면 좌표)에 원근 맞춰 painter 마무리에서 붙인다. 보이는 화소는 <id>_붙임_<인쇄물>.png(흰색 = 그 면이 보이는 자리).
PRINT_KIND = {"간판": "간판_부동산", "돌출간판": "돌출간판_부동산", "준공표지": "준공표지_아파트"}

def print_faces(furn, cam, ID, sid, out_dir):
    """가구 중 인쇄물이 붙는 상자(「인쇄물」 칸 또는 PRINT_KIND)의 카메라 쪽 넓은 면 → 기록 목록. 마스크 그림도 저장."""
    out = []; H, W = ID.shape
    for fi, fu in enumerate(furn):
        pid = fu.get("인쇄물") or PRINT_KIND.get(str(fu.get("종류") or ""))
        if not pid: continue
        ctr, ex, ey, ez, (sx, sy, sz) = _box_frame(fu)
        if sx <= sy: n, half, wv, rax, face = ex, sx / 2, sy, ey, 0   # 얇은 쪽이 x → 면은 ±ex, 너비는 y 쪽
        else: n, half, wv, rax, face = ey, sy / 2, sx, ex, 1
        if (cam.C - ctr) @ n < 0: n = -n
        fc = ctr + n * half
        r = np.cross(-n, ez); r = r / (np.linalg.norm(r) + 1e-9)
        pts = [fc - r * wv / 2 + ez * sz / 2, fc + r * wv / 2 + ez * sz / 2, fc + r * wv / 2 - ez * sz / 2, fc - r * wv / 2 - ez * sz / 2]
        uv = [cam.proj(p) for p in pts]
        if not all(np.isfinite(u) and z > S.NEAR for u, v, z in uv): continue
        m = ID == 100 + fi * 3 + face; npx = int(m.sum())
        if npx < 40: continue
        poly = Image.new("L", (W, H), 0)
        from PIL import ImageDraw
        ImageDraw.Draw(poly).polygon([(u, v) for u, v, z in uv], fill=255); area = max(1, int((np.asarray(poly) > 0).sum()))
        fn = f"{sid}_붙임_{pid}.png"; Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).save(os.path.join(out_dir, fn))
        out.append({"인쇄물": pid, "종류": fu.get("종류"), "네꼭짓점": [[round(float(u), 2), round(float(v), 2)] for u, v, z in uv],
                    "차례": "왼위·오른위·오른아래·왼아래(인쇄물 그림 기준)", "마스크": fn, "보임": round(npx / area, 3), "화소": npx,
                    "실물크기m": [round(float(wv), 3), round(float(sz), 3)]})
    return out

def apply_paint(img, paint):
    out = img.astype(np.float32).copy()
    for c, m in paint: out[m] = c[m]
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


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
        deco = shot.get("거리꾸밈", True) and od   # 2026-12-01: 바깥 장 거리 꾸밈(주차된 차·화단 상자, 건물 창 줄, 차선)
        street = street_props(scene, cam, shot) if deco else []
        hspec = HOME.get("spec") if shot.get("살림", True) else None   # 2026-12-01 살림 뼈대(배경만)
        home, hrec = home_props(scene, cam, hspec, pn) if (hspec and not od) else ([], None)
        base_f = recolor(scene.get("가구") or [], (hspec or {}).get("색덮기")) if hspec else list(scene.get("가구") or [])
        scene_bg = dict(scene, 가구=base_f + chairs + street + home)   # 배경만: 앉은 인물 밑 의자·거리 소품·살림 포함
        dep, edge, _ID, _Z = bg_render_z(scene_bg, cam, od, pn)
        det = street_detail(scene_bg, cam, _ID, _Z, list(_LAST_FURN), od) if deco else None
        if det is not None:
            valid = (_ID >= 0) & np.isfinite(det["Z"])
            inv = np.where(valid, 1.0 / np.maximum(np.where(valid, det["Z"], 1.0), S.NEAR), 0.0)
            dep = _depth(valid, inv, OUT_GAMMA if od else 1.0)
            ee = det["선"].copy(); ee[:, 1:] |= det["선"][:, :-1]
            edge = np.maximum(edge, np.where(ee, 255, 0).astype(np.uint8))
        pcol = HELD_COL if (scene.get("인물") and shot.get("든소품회색", True)) else PROP_COL
        rgba, vis, sil, front, full = doll_layers(scene, cam, pn, pcol)
        sid = str(shot.get("id") or "장"); pre = os.path.join(out_dir, sid)
        signs = print_faces(list(_LAST_FURN), cam, _ID, sid, out_dir)   # 2026-12-01 간판: 인쇄물 붙일 면
        cpl = color_plate(_ID, list(_LAST_FURN), shot.get("재질"), od)
        if det is not None: cpl = apply_paint(cpl, det["칠"])
        Image.fromarray(cpl).save(pre + "_배경색.png")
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
                "앉은자리": seat_points(scene, cam, chairs), "자동의자": [{k: v for k, v in c.items()} for c in chairs],
                "살림": (dict(hrec, 장소=HOME.get("place"), 지시어=(hspec or {}).get("지시어")) if hrec else None), "붙일면": signs,
                "거리꾸밈": (dict(det["기록"], 거리소품=sorted(set(o["종류"] for o in street)), 차=sum(1 for o in street if o["종류"] == "주차된차" and o["크기"][2] > 0.7))
                             if det is not None else None)}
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
        if hrec: log(f"  {sid}: 살림 {len(hrec['넣음'])}개 넣음 · 뺌 {len(hrec['뺌'])}개 " + "; ".join(f"{a} — {b}" for a, b in hrec["뺌"][:6]))
        if signs: log(f"  {sid}: 붙일 면 " + ", ".join(f"{x['인쇄물']} {x['화소']}픽셀(보임 {x['보임']})" for x in signs))
        log(f"  {sid}: 야외 {od} · 같은 카메라 {same} · 배경 {info['배경면적']:.2f} · 바닥 {info['바닥면적']:.2f} · 인형 {info['인형면적']:.3f} · 앞가림 {info['앞가림면적']:.3f} · 발 {'통과' if not feet_fail else '걸림 ' + ' / '.join(feet_fail)}")
        return info
    finally: S.set_screen(prev)

HOME = {}   # 이번 실행의 살림 뼈대 {"place": 장소, "spec": 사전}(run 이 채움)

def run(list_path, out_dir, ids=None, outdoor=None, prop_names=(), home=None):
    """home: 살림 파일 경로(없으면 art/배치_살림/<화>.json 를 목록 파일 이름으로 찾음), False 면 끔."""
    global _LOG
    os.makedirs(out_dir, exist_ok=True); _LOG = os.path.join(out_dir, "배경출력_기록.txt")
    HOME.clear()
    if home is not False:
        pl, sp = home_spec(list_path, home if isinstance(home, str) else None)
        if sp: HOME.update(place=pl, spec=sp)
    try:
        with Lock(out_dir):
            shots = S.load_shots(list_path)
            if ids: shots = [s for s in shots if s.get("id") in ids]
            log("배경 전용 출력 시작", list_path, f"{len(shots)}장" + (f" · 살림 뼈대 「{HOME['place']}」 {len(HOME['spec'].get('가구') or [])}개" if HOME else ""))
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
    # 거리 꾸밈(2026-12-01 0300 대원경 판정: 뒤 건물 회색 민무늬 상자·길 한 장)
    st = {"id": "거리", "화면": F, "방": {"가로": 12.0, "세로": 14.0, "높이": 8.0, "야외": True},
          "가구": [{"종류": "부동산건물", "자리": [4.0, 13.0], "크기": [6.0, 1.6, 6.0], "색": [226, 214, 190]}, {"종류": "부동산문", "자리": [2.4, 12.17], "크기": [0.9, 0.04, 2.1]},
                   {"종류": "인도", "자리": [6.0, 10.4], "크기": [40.0, 3.6, 0.15], "색": [206, 200, 190], "바닥면": True},
                   {"종류": "먼건물", "자리": [4.0, 22.0], "크기": [24.0, 8.0, 14.0], "색": [212, 212, 216]}],
          "인물": [{"누구": "sae", "자리": [5.0, 6.0], "몸방향": 0, "자세": "서기"}, {"누구": "sin", "자리": [6.0, 6.0], "몸방향": 0, "자세": "서기"}],
          "카메라": {"크기": "원경", "각도": "눈높이", "보는대상": ["sae", "sin"], "방위": 180}}
    p2 = os.path.join(out_dir, "거리.json"); json.dump([st], open(p2, "w", encoding="utf-8"), ensure_ascii=False)
    run(p2, out_dir)
    cs = json.load(open(os.path.join(out_dir, "거리_배경카메라.json"), encoding="utf-8"))["거리꾸밈"]
    must(cs and cs["꾸민건물"] == 1 and cs["창줄면적"] > 0.02 and cs["길"] and cs["땅표시면적"] > 0.005, f"거리: 먼 건물 창 줄·차로 표시가 들어감 {cs}")
    S.set_screen(F); sc, cam, *_ = S.build(st)
    props = street_props(sc, cam, st); persons = _persons_xy(sc)
    cars = [o for o in props if o["종류"] == "주차된차" and o["크기"][2] > 0.7]
    must(cars and all(min(float(np.linalg.norm(np.asarray(o["자리"]) - p_)) for p_ in persons) >= 3.5 for o in cars) and not any(_blocks_view(o["자리"], 2.2, cam, persons) for o in cars),
         f"거리: 주차된 차는 인물 3.5m 밖·시선 앞 아님 {[o['자리'] for o in cars]}")
    must(abs(_cross_at(road_plan(sc), sc, sc["방"]) - 5.5) < 0.01, "거리: 차로 위에 선 두 사람 자리에 횡단보도")
    cpx = np.asarray(Image.open(os.path.join(out_dir, "거리_배경색.png")).convert("RGB")).astype(int)
    must((np.abs(cpx - np.array(GLASS) * 0.74).sum(-1) < 12).mean() + (np.abs(cpx - np.array(GLASS) * 0.86).sum(-1) < 12).mean() > 0.003, "거리: 색 밑그림에 유리 색 창")
    S.set_screen(S.DEFAULT_SCREEN)
    st2 = dict(st, 거리꾸밈=False, id="거리끔"); p3 = os.path.join(out_dir, "거리끔.json"); json.dump([st2], open(p3, "w", encoding="utf-8"), ensure_ascii=False); run(p3, out_dir)
    must(json.load(open(os.path.join(out_dir, "거리끔_배경카메라.json"), encoding="utf-8"))["거리꾸밈"] is None, "거리꾸밈 false 면 끔")
    # 2026-12-01 살림 뼈대: 배경에만 더하고(인형층 그대로) 인물 자리·가림·잘린 벽 상자는 뺌 · 간판 면 네 꼭짓점
    hs = dict(inner, id="살림", 가구=list(inner["가구"]) + [{"종류": "간판", "자리": [2.5, 3.97], "크기": [1.2, 0.04, 0.4], "바닥": 1.8, "인쇄물": "간판_시험"}])
    lp = os.path.join(out_dir, "시험_방.json"); json.dump([hs], open(lp, "w", encoding="utf-8"), ensure_ascii=False)
    hp = os.path.join(out_dir, "살림.json")
    json.dump({"장소": {"방": {"가구": [{"종류": "이삿짐상자", "자리": [4.5, 3.6], "크기": [0.5, 0.4, 0.4], "벽": "바닥"},
                                     {"종류": "가리는상자", "자리": [1.8, 1.0], "크기": [0.4, 0.4, 1.2], "벽": "바닥"},
                                     {"종류": "발밑상자", "자리": [1.8, 1.7], "크기": [0.3, 0.3, 0.2], "벽": "바닥"},
                                     {"종류": "천장등", "자리": [2.5, 2.0], "크기": [1.0, 0.2, 0.06], "바닥": 2.34, "벽": "천장"}],
                               "색덮기": {"식탁": [10, 20, 30]}, "지시어": "Moving boxes."}}}, open(hp, "w", encoding="utf-8"), ensure_ascii=False)
    run(lp, out_dir + "_살림", home=hp); run(lp, out_dir + "_살림끔", home=False)
    hc = json.load(open(os.path.join(out_dir + "_살림", "살림_배경카메라.json"), encoding="utf-8"))
    dr = {a: b for a, b in hc["살림"]["뺌"]}
    must("이삿짐상자" in hc["살림"]["넣음"] and "발밑상자" in dr and ("가리는상자" in dr) and "천장등" in hc["살림"]["넣음"], f"살림: 넣음 {hc['살림']['넣음']} · 뺌 {hc['살림']['뺌']}")
    same_l = np.array_equal(np.asarray(Image.open(os.path.join(out_dir + "_살림", "살림_인형층.png"))), np.asarray(Image.open(os.path.join(out_dir + "_살림끔", "살림_인형층.png"))))
    diff_c = not np.array_equal(np.asarray(Image.open(os.path.join(out_dir + "_살림", "살림_배경색.png"))), np.asarray(Image.open(os.path.join(out_dir + "_살림끔", "살림_배경색.png"))))
    must(same_l and diff_c, "살림: 인형층은 그대로(흰 바탕 인물 다시 씀), 배경 색 밑그림은 바뀜")
    sg = hc.get("붙일면") or []
    must(sg and sg[0]["인쇄물"] == "간판_시험" and sg[0]["네꼭짓점"][0][0] < sg[0]["네꼭짓점"][1][0] and sg[0]["네꼭짓점"][0][1] < sg[0]["네꼭짓점"][3][1]
         and os.path.exists(os.path.join(out_dir + "_살림", sg[0]["마스크"])), f"간판 면: 네 꼭짓점(왼위가 오른위보다 왼쪽, 위가 아래보다 위) · 마스크 {sg[:1]}")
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
    home = None
    if "--살림" in a: home = a[a.index("--살림") + 1]
    if "--살림끔" in a: home = False
    if "--모음표만" in a:   # 이미 뽑은 폴더에 모음표·검수_전체만 다시
        contact_sheet(S.load_shots(a[0]), a[1]); sys.exit(0)
    r = run(a[0], a[1], ids, od, props, home)
    sys.exit(0 if r else 1)
