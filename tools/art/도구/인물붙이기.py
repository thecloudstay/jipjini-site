# -*- coding: utf-8 -*-
r"""인물 붙이기(2026-12-03 인물붙이기 SDK 작업, 대표 15:32 「덧칠 0 · 크기 조절만 잘하면 된다」).

덧칠 없는 흰 바탕 인물 층에서 사람을 사람마다 따로 오려, 그 컷 3D 인형(새 뼈대 지도 배우B)의
  · 머리 크기·머리 자리(얼굴·허리 위 컷 — 인형 발이 화면 밖이거나 그린 사람이 아래 끝에서 잘린 경우) 또는
  · 발 닿는 점과 키(전신 컷 — 인형 발이 보이고 그린 사람도 발까지 있음)
에 맞춰 키우거나 줄이고 옮긴 뒤 합격 배경 위에 붙인다. 화면 밖으로 나가는 부분은 잘린다(정상).

기존 함수는 불러 쓰기만 한다(qwen_edit: _alpha_of · _white_fringe · ep_people_parts · ep_skin_attach · _ellipse · _shadow_ratio · _grow,
bg_orders: grade_arr). qwen_edit._head_fit·ep_whitecomp 는 배율 한도(0.8~1.25 · 0.75~1.33)가 있어 큐원이 멀리서 그린 컷(k10a·k05e)을
못 맞추고, 옛 검수 json(머리가운데·발)을 읽어 새 뼈대 지도에는 못 씀 → 배율·자리 계산만 이 파일에서 새로 한다.

장치: 처리 장치만(CUDA_VISIBLE_DEVICES 를 비워 그림 프로그램·3060 을 건드리지 않음). 얼굴 찾기는 face_yolov8m(얼굴찾기.py 와 같은 모델).

쓰는 법:
  python 인물붙이기.py 한컷 <컷> <흰바탕 png> <배경 png> [사람,사람] [출력폴더]
  python 인물붙이기.py 목록 <목록.json> [출력폴더] [컷,컷…]
    목록.json: {"<컷>": {"흰": 경로, "배경": 경로, "누구": ["sae", …](없으면 지도에 있는 사람 모두), "고침": {사람: {"배율곱":1.1, "옮김":[dx,dy], "방식":"발|머리"}}}}
내놓는 것: <출력>\<컷>.png · <컷>.json(쓴 인물 층·배경·사람별 방식·배율·옮긴 값·경고) · <컷>_비교.jpg(인형 지도 | 붙인 결과, 긴 변 1600 안)
"""
import glob, io, json, math, os, sys, time
os.environ["CUDA_VISIBLE_DEVICES"] = ""          # 처리 장치만(3060 그림 줄을 건드리지 않음)
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(1, CODE)
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import qwen_edit as Q

ART = r"D:\art_train"
MAPS = os.path.join(ART, "입체", "뼈대시험")
OUT = os.path.join(ART, "결과", "s01L합성_1203")
FACE_PT = r"C:\comfy\ComfyUI_windows_portable\ComfyUI\models\ultralytics\bbox\face_yolov8m.pt"
# 배우B 초록 = 부위 번호(부위.json 화소 수로 맞춤, k03a): 1 몸통 · 2 목 · 3 오른팔(+손) · 4 왼팔(+손) · 5 다리 · 6 발 · 7 얼굴 · 8 머리카락 · 9 눈 · 10 코 · 11 가슴표
G_FACE, G_HAIR, G_EYE, G_NOSE, G_FOOT = 7, 8, 9, 10, 6
HEAD_G = (G_FACE, G_HAIR, G_EYE, G_NOSE)
FACE_BOX_HEAD = 1.03      # 얼굴 찾기 상자 높이 ≈ 그린 머리(정수리~턱) 높이(k10a·k05e 로 맞춤)
FACE_BOX_UP = 0.14        # 상자 가운데보다 상자 높이 × 이 값만큼 위가 머리 가운데(상자가 목 쪽으로 처짐)
CHIN_UP = 0.13            # 턱 = 상자 아래 − 상자 높이 × 이 값(k10a·k05e 로 맞춤)
GRAY_PEEL = (105, 32)     # 회색 테 깎기: 가장 어두운 채널 ≥ 150 이고 채널 차 ≤ 14 인 화소(큐원이 사람 옆에 그린 회색 그림자 띠, 1차 k03f)
SNAP_GROW = 0.045         # 가림 물건 맞추기: 지도 물건 자리를 화면 높이 × 이 값만큼 넓힌 안에서 배경 그림 색이 그 물건 색인 곳(1차 k01c 들보 35px 어긋남)
SNAP_TOL = 42
EDGE_GROW_MAX = 1.3       # 아래 끝에서 잘린 사람: 잘린 끝이 화면 안으로 올라오면 이 배까지 더 키워 끝에 닿게(넘으면 내려 붙임)
SHADE = Q.COMP_SHADE      # 발밑 그림자 = 배경 × 0.8 (ep_whitecomp 와 같음)


def log(*a): print(*a, flush=True)


def _j(p, d=None):
    try:
        with io.open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


# ───────────────────────── 인형(3D 지도) ─────────────────────────
_DL = None
def doll_list():
    """인형층 목록(입체/D배우층·F배우층 목록.json, 뒤의 것이 이김) → {컷: {"장소", "출연", …}}."""
    global _DL
    if _DL is None:
        _DL = {}
        for d in ("D배우층", "F배우층"): _DL.update(_j(os.path.join(ART, "입체", d, "목록.json"), {}) or {})
    return _DL


def map_prefix(cut):
    """컷 → 새 뼈대 지도 앞이름(…/전체/<장소>_컷<컷>), 장소_시간."""
    fs = glob.glob(os.path.join(MAPS, "*", "전체", f"*_컷{cut}_배우B.png"))
    if not fs: return None, None
    plc = (doll_list().get(cut) or {}).get("장소")   # 같은 컷 번호가 두 장소에 있음(k04a 아파트앞 새벽·오후) → 인형층을 만든 장소를 따름
    pick = [f for f in fs if plc and os.path.basename(os.path.dirname(os.path.dirname(f))) == plc]
    f = (pick or sorted(fs))[0]
    return f[:-len("_배우B.png")], os.path.basename(os.path.dirname(os.path.dirname(f)))


def dolls(pre, W, H):
    """배우B(빨강 = 사람 번호+1, 초록 = 부위) → {이름: 인형 정보}. 가림(인형 중 세트에 가린 곳)도 붙임."""
    ppl = (_j(pre + "_배우뼈대.json", {}) or {}).get("사람") or []
    num = {int(p.get("번호", i)): p.get("누구") for i, p in enumerate(ppl)}
    b = np.asarray(Image.open(pre + "_배우B.png").convert("RGB").resize((W, H), Image.NEAREST)).astype(int)
    hid = np.asarray(Image.open(pre + "_가림.png").convert("L").resize((W, H), Image.NEAREST)) > 0 if os.path.exists(pre + "_가림.png") else np.zeros((H, W), bool)
    ad = np.asarray(Image.open(pre + "_배우깊이8.png").convert("L").resize((W, H), Image.NEAREST)).astype(int) if os.path.exists(pre + "_배우깊이8.png") else None
    out = {}
    m_all = b.sum(2) > 0
    for r in np.unique(b[..., 0][m_all]):
        who = num.get(int(r) - 1) or f"사람{int(r) - 1}"
        m = m_all & (b[..., 0] == r)
        if m.sum() < 30: continue
        g = b[..., 1]
        head = m & np.isin(g, HEAD_G); face = m & np.isin(g, (G_FACE, G_EYE, G_NOSE)); foot = m & (g == G_FOOT)
        ys, xs = np.nonzero(m)
        d = {"이름": who, "마스크": m, "가림": m & hid, "상자": [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())], "면적": float(m.mean()),
             "아래닿음": bool(ys.max() >= H - 3), "왼닿음": bool(xs.min() <= 2), "오른닿음": bool(xs.max() >= W - 3), "위닿음": bool(ys.min() <= 2)}
        if head.any():
            hy, hx = np.nonzero(head)
            d["머리위"] = int(hy.min()); d["머리위잘림"] = bool(hy.min() <= 1)
            if face.any():
                fy, fx = np.nonzero(face); d["턱"] = int(fy.max()); d["얼굴x"] = float((fx.min() + fx.max()) / 2)
                ey = np.nonzero(m & (g == G_EYE))[0]; d["눈y"] = float(ey.mean()) if len(ey) else None
            else: d["턱"] = int(hy.max()); d["얼굴x"] = float(hx.mean()); d["눈y"] = None   # 뒷모습: 얼굴이 안 보임 → 머리카락 덩어리
            d["머리x"] = float((hx.min() + hx.max()) / 2)
            d["머리높이"] = d["턱"] - d["머리위"]
        vis_foot = foot & ~hid
        if vis_foot.sum() >= 20 and not d["아래닿음"]:
            fy, fx = np.nonzero(foot)
            yb = int(fy.max()); band = foot[max(0, yb - 6):yb + 1]
            d["발"] = (float(np.nonzero(band)[1].mean()), float(yb)); d["발보임비"] = round(float(vis_foot.sum() / max(1, foot.sum())), 2)
        if ad is not None and m.any(): d["깊이"] = float(np.median(ad[m]))
        out[who] = d
    return out


def occluder(pre, W, H, dl):
    """인형을 가리는 세트 물건 자리(bool): 가림 자리에 걸린 물건(식별 색, 바닥 제외) 중 그 인형보다 가까운(깊이 밝음) 화소. 인형별로 다름."""
    g = dl.get("가림")
    if g is None or not g.any() or not os.path.exists(pre + "_식별.png"): return None
    ids = np.asarray(Image.open(pre + "_식별.png").convert("RGB").resize((W, H), Image.NEAREST)).astype(np.int32)
    key = ids[..., 0] * 65536 + ids[..., 1] * 256 + ids[..., 2]
    floor = set()
    for e in _j(pre + "_식별표.json", []) or []:
        if e.get("종류") == "바닥" or e.get("묶음") == "바닥": c = e["색"]; floor.add(c[0] * 65536 + c[1] * 256 + c[2])
    ks = [k for k in np.unique(key[dl["가림"]]) if k not in floor]
    if not ks: return None
    m = np.isin(key, ks)
    sd = np.asarray(Image.open(pre + "_깊이8.png").convert("L").resize((W, H), Image.NEAREST)).astype(int) if os.path.exists(pre + "_깊이8.png") else None
    if sd is not None and dl.get("깊이") is not None: m &= sd > dl["깊이"] + 2
    return m


def snap_occluder(oc, P, all_dolls):
    """지도 기준 가림 물건 자리(oc)를 배경 그림에 맞춤: 큐원 배경은 지도와 몇 십 px 어긋날 수 있음(1차 k01c 들보 35px).
    물건 자리 중 인형 밖 화소의 배경 색 중앙값 → 넓힌 자리(화면 높이 × SNAP_GROW) 안에서 그 색에 가까운 곳 + 열마다 위·아래 끝 사이 채움.
    색 표본이 모자라거나 맞춘 자리가 원래의 1/3 보다 작으면 지도 자리 그대로. → (자리, 방법)."""
    H, W = oc.shape
    smp = oc & ~all_dolls
    if smp.sum() < 200: return oc, "지도"
    c = np.median(P[smp], 0)
    near = np.abs(P - c).max(-1) <= SNAP_TOL
    zone = Q._grow(oc, max(6, int(SNAP_GROW * H)))
    s = zone & near
    if s.sum() < oc.sum() / 3: return oc, "지도(색 맞춤 실패)"
    # 2차(k11a·k12b·k01c): 열마다 위~아래를 채우면 바닥·벽까지 가림이 되어 몸이 엉뚱하게 잘림 → 작은 구멍만 메우고(닫기 3px), 지도 자리에 닿는 덩어리만
    s = Q._grow(s, 3); s = ~Q._grow(~s, 3)
    lab, n = Q._label(s)
    keep = [i for i in np.unique(lab[oc & s]) if i]
    g = np.isin(lab, keep) if keep else s
    return g, "배경 색 맞춤"


def floor_mask(pre, W, H):
    if not os.path.exists(pre + "_식별.png"): return None
    ids = np.asarray(Image.open(pre + "_식별.png").convert("RGB").resize((W, H), Image.NEAREST)).astype(np.int32)
    key = ids[..., 0] * 65536 + ids[..., 1] * 256 + ids[..., 2]
    ks = [e["색"][0] * 65536 + e["색"][1] * 256 + e["색"][2] for e in (_j(pre + "_식별표.json", []) or []) if e.get("종류") == "바닥" or e.get("묶음") == "바닥"]
    return np.isin(key, ks) if ks else None


def cam_pitch(pre):
    """카메라.json 자리·보는점 → 숙임각(도, 아래로 +) · 세로화각 · 기울기(_shadow_ratio 가 읽는 꼴)."""
    c = _j(pre + "_카메라.json", {}) or {}
    p, t = c.get("자리"), c.get("보는점")
    pit = 0.0
    if p and t:
        dx, dy, dz = t[0] - p[0], t[1] - p[1], t[2] - p[2]
        pit = math.degrees(math.atan2(-dz, math.hypot(dx, dy)))
    return {"세로화각": c.get("세로화각", 40.0), "숙임각": pit, "기울기": c.get("기울기", 0.0)}


# ───────────────────────── 그린 사람 ─────────────────────────
_yolo = None
def faces(png):
    """face_yolov8m(처리 장치) → [(x0,y0,x1,y1,믿음)]."""
    global _yolo
    try:
        if _yolo is None:
            import torch
            from ultralytics import YOLO
            torch.set_num_threads(4); _yolo = YOLO(FACE_PT)
        r = _yolo.predict(png, device="cpu", conf=0.3, verbose=False)[0]
        return [tuple([float(v) for v in b.xyxy[0].tolist()] + [float(b.conf[0])]) for b in r.boxes]
    except Exception as e:
        log("  얼굴 찾기 실패", str(e)[:150]); return []


def profile_head(m):
    """마스크 하나의 머리(정수리~목) 어림: 위에서 내려가며 줄 너비를 재고, 머리 최대 너비의 1.5배를 넘는 줄(어깨)에서 멈춤.
    → (위, 아래, 가운데x) 또는 None. 얼굴이 안 보이는 뒷모습에서 인형·그린 사람 모두 같은 방법으로 잰다."""
    rows = np.nonzero(m.any(1))[0]
    if not len(rows): return None
    t = int(rows[0]); mx = 0; end = None
    for y in range(t, int(rows[-1]) + 1):
        xs = np.nonzero(m[y])[0]
        if not len(xs): continue
        w = xs.max() - xs.min() + 1
        if y - t > 6 and mx > 4 and w > 1.5 * mx: end = y; break
        mx = max(mx, w)
    if end is None: return None
    band = m[t:end]; xs = np.nonzero(band)[1]
    return t, end, float(xs.mean())


def drawn_head(m, fs, H):
    """사람 마스크 m 안의 얼굴 상자(가장 큰 것) → {"크기","x","y","근거"} 또는 None."""
    best = None
    g = Q._grow(m, 6)
    for x0, y0, x1, y1, c in fs:
        cx, cy = int((x0 + x1) / 2), int((y0 + y1) / 2)
        if 0 <= cy < g.shape[0] and 0 <= cx < g.shape[1] and g[cy, cx]:
            if best is None or (y1 - y0) > best[3] - best[1]: best = (x0, y0, x1, y1, c)
    if best is None: return None
    x0, y0, x1, y1, c = best; h = y1 - y0
    # 1차(전 컷 비교 머리재기.jsonl): 상자 높이로 재면 32컷 중 대부분 머리가 인형보다 10~20% 크게 붙음 →
    # 머리 = 마스크 꼭대기(상자 가로 범위 안 머리카락 끝) ~ 턱(상자 아래 − 상자 높이 × CHIN_UP). 그린 머리가 화면 위로 잘렸으면 상자 높이로.
    cols = m[:, max(0, int(x0)):int(x1) + 1]; tops = np.nonzero(cols.any(1))[0]
    top = int(tops[0]) if len(tops) else None
    chin = y1 - CHIN_UP * h
    if top is not None and top > 2 and chin - top > 0.6 * h:
        return {"크기": chin - top, "x": (x0 + x1) / 2, "y": (top + chin) / 2, "상자": [round(v) for v in (x0, y0, x1, y1)], "믿음": round(c, 2), "근거": "얼굴 찾기 + 마스크 꼭대기"}
    return {"크기": FACE_BOX_HEAD * h, "x": (x0 + x1) / 2, "y": (y0 + y1) / 2 - FACE_BOX_UP * h, "상자": [round(v) for v in (x0, y0, x1, y1)], "믿음": round(c, 2), "근거": "얼굴 찾기(위 잘림 — 상자 높이)"}


def gray_peel(a, im):
    """사람 바깥(투명)에서 시작해 옅은 무채색 화소만 따라 안쪽으로 깎음(Q._white_fringe 와 같은 꼴, 흰색 대신 옅은 회색).
    검은 외곽선에서 멈추고, 덩어리 아래 6%(신발·발밑)는 건너뜀. → (새 투명도, 깎은 화소 수)."""
    rgb = np.asarray(im.convert("RGB")).astype(np.int16); H, W = a.shape
    m = a > 0.5
    if not m.any(): return a, 0
    gray = (rgb.min(-1) >= GRAY_PEEL[0]) & ((rgb.max(-1) - rgb.min(-1)) <= GRAY_PEEL[1])
    guard = np.zeros((H, W), bool)
    lab, n = Q._label(m)
    if n:
        ys, xs = np.nonzero(lab); lv = lab[ys, xs]; top = np.full(n + 1, H); bot = np.full(n + 1, -1)
        np.minimum.at(top, lv, ys); np.maximum.at(bot, lv, ys)
        guard[ys, xs] = ys >= (bot - Q.FRINGE_KEEP_FEET * (bot - top + 1))[lv]
    reach = ~m; peel = np.zeros((H, W), bool)
    for _ in range(max(10, int(round(Q.FRINGE_DEPTH * W)))):
        g = reach.copy(); g[1:] |= reach[:-1]; g[:-1] |= reach[1:]; g[:, 1:] |= reach[:, :-1]; g[:, :-1] |= reach[:, 1:]
        new = g & m & gray & ~guard & ~peel
        if not new.any(): break
        peel |= new; reach |= new
    return np.where(peel, 0.0, a).astype(np.float32), int(peel.sum())


def split_people(a, ds, W, H, bottom_ok, fs):
    """흰 바탕 알파 → [(인형, 마스크)] (왼쪽부터 짝). 기존 ep_people_parts(사람 덩어리 고르기·짝짓기·신발 채움) → 못 가르면
    한 사람 컷은 큰 덩어리 모두, 두 사람이 붙은 덩어리는 얼굴 찾기 상자 가운데 사이 세로선에서 나눔(경고)."""
    persons = [{"id": k, "cx": (d["상자"][0] + d["상자"][2]) / 2, "x0": float(d["상자"][0]), "x1": float(d["상자"][2]),
                "머리폭": 100.0, "꼭대기": d["상자"][1], "발y": d["상자"][3]} for k, d in ds.items()]
    parts = Q.ep_people_parts(a, persons, W, H, bottom_ok=bottom_ok, people=None)
    if parts: return [(p["id"], m) for p, m in parts], None
    lab, n = Q._label(a > 0.5)
    if not n: return [], "그린 사람 없음"
    areas = np.bincount(lab.ravel(), minlength=n + 1); areas[0] = 0
    big = [i for i in range(1, n + 1) if areas[i] >= Q.PART_MIN * W * H]
    if len(persons) == 1:
        m = np.isin(lab, big) if big else lab == int(areas.argmax())
        return [(persons[0]["id"], Q._fill_feet(m))], "기존 사람 가르기 못 함 — 큰 덩어리 모두를 한 사람으로"
    if len(persons) == 2 and len(fs) >= 2:
        m = np.isin(lab, big)
        f2 = sorted(sorted(fs, key=lambda f: -(f[3] - f[1]))[:2], key=lambda f: f[0])
        xcut = int(((f2[0][0] + f2[0][2]) / 2 + (f2[1][0] + f2[1][2]) / 2) / 2)
        L = m.copy(); L[:, xcut:] = False; R = m.copy(); R[:, :xcut] = False
        ps = sorted(persons, key=lambda p: p["cx"])
        return [(ps[0]["id"], L), (ps[1]["id"], R)], f"두 사람이 붙어 얼굴 사이 세로선 x={xcut} 에서 나눔(이음선 확인)"
    return [], f"사람별로 못 가름(그린 덩어리 ≠ 인형 {len(persons)})"


# ───────────────────────── 맞추기 ─────────────────────────
def fit_one(who, m, d, fs, W, H, fix):
    """한 사람: 방식(발·머리)·배율 s·옮김(dx,dy)(새 좌표 = 옛 좌표 × s + (dx,dy)) → 기록."""
    ys, xs = np.nonzero(m); top, bot, lef, rig = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    r = {"인물": who, "그린상자": [lef, top, rig, bot], "인형상자": d["상자"]}
    dr_bot_cut = bot >= H - 3
    mode = fix.get("방식") or ("발" if (d.get("발") and not dr_bot_cut) else "머리")
    warn = []
    if mode == "발" and d.get("발") and not dr_bot_cut:
        fy = bot; band = m[max(top, bot - max(3, int(0.02 * (bot - top)))):bot + 1]; fx = float(np.nonzero(band)[1].mean())
        tx, ty = d["발"]
        dh = d["발"][1] - (d.get("머리위") if d.get("머리위") is not None else d["상자"][1])
        s = dh / max(8, bot - top)
        r.update({"방식": "발 닿는 점·키", "인형키px": round(dh, 1), "그린키px": bot - top, "그린발": [round(fx, 1), fy], "인형발": [round(tx, 1), round(ty, 1)]})
        ax, ay = fx, fy
    else:
        mode = "머리"
        h = drawn_head(m, fs, H)
        dh_d = d.get("머리높이")
        if d.get("머리위잘림") and d.get("눈y") is not None:   # 인형 머리 꼭대기가 화면 위로 잘림 → 눈~턱 길이로 머리 높이 어림(만화 인형 눈~턱 ≈ 머리 높이의 0.42)
            dh_d = max(dh_d or 0, (d["턱"] - d["눈y"]) / 0.42)
        if h and dh_d:
            s = dh_d / h["크기"]; ax, ay = h["x"], h["y"]
            tx = d["얼굴x"] * 0.5 + d["머리x"] * 0.5 if d.get("눈y") is not None else d["머리x"]
            ty = d["턱"] - dh_d / 2
            r.update({"방식": "머리 크기·자리", "그린머리": h, "인형머리높이": round(dh_d, 1), "인형머리가운데": [round(tx, 1), round(ty, 1)]})
        else:   # 얼굴을 못 찾음(뒷모습 등) → 인형·그린 사람 모두 줄 너비 윤곽으로 머리(정수리~목)를 잼
            pd_, pm = profile_head(d["마스크"]), profile_head(m)
            if pd_ and pm and not d.get("머리위잘림"):
                s = (pd_[1] - pd_[0]) / max(4, pm[1] - pm[0]); ax, ay = pm[2], (pm[0] + pm[1]) / 2; tx, ty = pd_[2], (pd_[0] + pd_[1]) / 2
                r.update({"방식": "머리 윤곽(얼굴 못 찾음)", "그린머리": [pm[0], pm[1]], "인형머리": [pd_[0], pd_[1]]})
            else:
                s = (d["상자"][2] - d["상자"][0]) / max(8, rig - lef); ax, ay = (lef + rig) / 2, top; tx, ty = (d["상자"][0] + d["상자"][2]) / 2, d["상자"][1]
                r.update({"방식": "너비·꼭대기(머리 못 잼)"}); warn.append(f"{who}: 머리를 못 재 너비로 맞춤")
    s *= float(fix.get("배율곱", 1.0))
    dx, dy = tx - ax * s, ty - ay * s
    # 그린 사람이 아래 끝에서 잘렸는데(허리 위 컷) 옮긴 뒤 잘린 끝이 화면 안으로 올라오면: 조금 더 키워(한도 EDGE_GROW_MAX) 끝에 닿게, 그래도 모자라면 내려 붙임
    if dr_bot_cut:
        nb = bot * s + dy
        if nb < H - 1:
            need = ((H - 1) - ty) / max(1e-6, (bot - ay) * s)   # 머리 자리를 지키며 키울 몫
            if 1 < need <= EDGE_GROW_MAX: s *= need; r["끝맞춤키움"] = round(need, 3)
            dx, dy = tx - ax * s, ty - ay * s
            nb = bot * s + dy
            if nb < H - 1: dy += (H - 1) - nb; r["끝맞춤내림px"] = round((H - 1) - nb, 1); warn.append(f"{who}: 잘린 아래 끝이 떠 {r['끝맞춤내림px']}px 내려 붙임")
    for side, at, edge, sign in (("왼", lef <= 2, 0, -1), ("오른", rig >= W - 3, W - 1, 1)):
        if at:   # 그린 사람이 옆 끝에서 잘림 → 옮긴 뒤 그 끝이 화면 안으로 들어오면 경고(빈틈)
            ne = (lef if sign < 0 else rig) * s + dx
            if (sign < 0 and ne > 1) or (sign > 0 and ne < W - 2): warn.append(f"{who}: {side}쪽에서 잘린 끝이 화면 안으로 들어옴({ne:.0f})")
    if fix.get("옮김"): dx += fix["옮김"][0]; dy += fix["옮김"][1]
    r.update({"배율": round(s, 3), "옮김": [round(dx, 1), round(dy, 1)], "앵커": [round(ax, 1), round(ay, 1)], "목표": [round(tx, 1), round(ty, 1)]})
    if not 0.3 <= s <= 4: warn.append(f"{who}: 배율 {s:.2f} 가 아주 큼/작음 — 짝을 잘못 지었을 수 있음")
    return r, s, dx, dy, warn


def place(im, alpha, s, dx, dy, W, H):
    """미리 곱한 투명도로 배율·옮김 → RGBA float(W×H). 줄일 때는 란초스, 키울 때는 바이큐빅."""
    rgba = np.dstack([np.asarray(im).astype(np.float32), alpha * 255.0])
    L = Image.fromarray(np.clip(rgba + 0.5, 0, 255).astype(np.uint8), "RGBA").convert("RGBa")
    nw, nh = max(1, int(round(L.width * s))), max(1, int(round(L.height * s)))
    sc = L.resize((nw, nh), Image.LANCZOS if s < 1 else Image.BICUBIC)
    canvas = Image.new("RGBa", (W, H), (0, 0, 0, 0))
    canvas.paste(sc, (int(round(dx)), int(round(dy))))
    return np.asarray(canvas.convert("RGBA")).astype(np.float32)


def time_of(place_):
    t = (place_ or "").split("_")[-1]
    return {"낮": "낮", "오후": "오후", "밤": "밤", "아침": "아침", "새벽": "새벽"}.get(t, t)


# ───────────────────────── 한 컷 ─────────────────────────
def one(cut, white, plate, who=None, out_dir=OUT, fix=None, grade=True):
    fix = fix or {}
    t0 = time.time()
    pre, plc = map_prefix(cut)
    if not pre: raise RuntimeError(f"{cut}: 새 뼈대 지도(배우B) 없음")
    im = Image.open(white).convert("RGB"); W, H = im.size
    ds = dolls(pre, W, H)
    if not who: who = (doll_list().get(cut) or {}).get("출연")   # 기본 = 인형층에 그린 사람(지도의 이름 없는 먼 사람·통장 빼고)
    if who: ds = {k: v for k, v in ds.items() if k in who}
    if not ds: raise RuntimeError(f"{cut}: 인형 없음(누구 {who})")
    P = np.asarray(Image.open(plate).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)
    a, how = Q._alpha_of(im)
    a, im, peeled = Q._white_fringe(a, im)
    gpeel = 0
    if fix.get("회색테깎기", True): a, gpeel = gray_peel(a, im)
    fs = faces(white)
    all_dolls = np.zeros((H, W), bool)
    for d in ds.values(): all_dolls |= d["마스크"]
    bottom_ok = any(d["아래닿음"] for d in ds.values()) or bool((a > 0.5)[-3:].any())
    parts, pw = split_people(a, ds, W, H, bottom_ok, fs)
    warn = [pw] if pw else []
    skin = 0
    if parts:
        tp = [(None, m) for _, m in parts]
        a, skin = Q.ep_skin_attach(im, a, tp, W)
        parts = [(w, tp[i][1]) for i, (w, _) in enumerate(parts)]
    used = np.zeros((H, W), bool)
    for _, m in parts: used |= m
    dropped = float(((a > 0.5) & ~used).mean())
    if dropped > 0.005: warn.append(f"사람이 아닌 덩어리 {dropped * 100:.1f}% 버림")
    rec_p, layers = {}, []
    floor = floor_mask(pre, W, H); cam = cam_pitch(pre)
    shadow = np.zeros((H, W), bool); occ_all = np.zeros((H, W), bool)
    for w, m in parts:
        d = ds[w]
        r, s, dx, dy, wn = fit_one(w, m, d, fs, W, H, fix.get(w) or {})
        warn += wn
        ab = np.maximum(a * m, (m & (a <= 0.5)).astype(np.float32))   # 채운 신발 안쪽은 불투명(ep_whitecomp 와 같음)
        L = place(im, ab, s, dx, dy, W, H)
        oc = None if fix.get("가림끔") else occluder(pre, W, H, d)
        if oc is not None and oc.any():
            oc, r["가림맞춤"] = snap_occluder(oc, P, all_dolls)
            L[..., 3] *= ~oc; occ_all |= oc; r["가림물건px"] = int(oc.sum())
        if r["방식"].startswith("발"):
            cx, cy = d["발"]
            band = m[max(0, int(r["그린상자"][3]) - 6):int(r["그린상자"][3]) + 1]
            fw = (np.ptp(np.nonzero(band)[1]) if band.any() else 0) * s
            hw = (d["상자"][2] - d["상자"][0]) * 0.35
            rw = max(0.75 * fw, hw, 4); rh = rw * Q._shadow_ratio(cy, None, cam, H)
            e = Q._ellipse(W, H, cx, cy - 0.15 * rh, rw, rh, float(cam.get("기울기") or 0.0))
            if floor is not None: e &= floor
            if oc is not None: e &= ~oc
            shadow |= e; r["그림자"] = {"가로반지름": round(rw, 1), "세로반지름": round(rh, 1)}
        ys_, xs_ = np.nonzero(L[..., 3] > 127)
        if len(ys_): r["붙인상자"] = [int(xs_.min()), int(ys_.min()), int(xs_.max()), int(ys_.max())]
        r["깊이"] = d.get("깊이")
        rec_p[w] = r; layers.append((d.get("깊이") or 0, L))
    lay = np.zeros((H, W, 4), np.float32)
    for _, L in sorted(layers, key=lambda t: t[0]):   # 먼(깊이 어두운) 사람부터
        al = L[..., 3:4] / 255.0
        lay[..., :3] = L[..., :3] * al + lay[..., :3] * (1 - al); lay[..., 3:4] = al + lay[..., 3:4] * (1 - al)
    tg = None
    if grade:
        try:
            import bg_orders
            t = time_of(plc)
            if bg_orders.TIME_GRADE.get(bg_orders.TIME_ALIAS.get(t, t)): lay[..., :3] = bg_orders.grade_arr(lay[..., :3], t); tg = t
        except Exception as e: warn.append("색 기울임 실패 " + str(e)[:80])
    A = lay[..., 3]   # 이미 0~1(합칠 때 al = 알파/255)
    B = P.copy(); B[shadow & (A < 0.5)] *= SHADE
    outp = lay[..., :3] * A[..., None] + B * (1 - A[..., None])
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, cut + ".png")
    Image.fromarray(np.clip(outp + 0.5, 0, 255).astype(np.uint8)).save(dst)
    rec = {"컷": cut, "때": time.strftime("%Y-%m-%d %H:%M:%S"), "인물층": white, "배경": plate, "지도": pre + "_배우B.png", "장소": plc,
           "오리기": how, "흰테깎음px": peeled, "회색테깎음px": gpeel, "손붙임px": skin, "버린면적": round(dropped, 4), "얼굴찾기": [[round(v) for v in f[:4]] + [round(f[4], 2)] for f in fs],
           "인물": rec_p, "그림자면적": round(float(shadow.mean()), 4), "색기울임": tg, "고침": fix, "경고": warn, "초": round(time.time() - t0, 1)}
    json.dump(rec, io.open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    board(cut, pre, ds, plate, dst, white, rec, W, H)
    return rec


def _font(n):
    for f in (r"C:\Windows\Fonts\malgun.ttf", r"C:\Windows\Fonts\gulim.ttc"):
        if os.path.exists(f): return ImageFont.truetype(f, n)
    return ImageFont.load_default()


def board(cut, pre, ds, plate, dst, white, rec, W, H):
    """비교판(긴 변 1600 안): 인형 지도(배경 위 인형 반투명) | 흰 바탕 인물 층 | 붙인 결과. 결과 위에 인형 머리·발 자리 표시."""
    P = Image.open(plate).convert("RGB").resize((W, H))
    b = np.asarray(Image.open(pre + "_배우B.png").convert("RGB").resize((W, H), Image.NEAREST)).astype(int)
    m = b.sum(2) > 0
    dm = np.asarray(P).astype(np.float32).copy()
    col = np.array([232, 92, 64], np.float32)
    dm[m] = dm[m] * 0.35 + col * 0.65
    left = Image.fromarray(dm.astype(np.uint8))
    res = Image.open(dst).convert("RGB")
    mid = Image.open(white).convert("RGB").resize((W, H))
    dr = ImageDraw.Draw(res)
    for w, d in ds.items():
        if d.get("머리높이"):
            y0 = d["턱"] - (rec["인물"].get(w, {}).get("인형머리높이") or d["머리높이"]); dr.rectangle([d["상자"][0], y0, d["상자"][2], d["턱"]], outline=(0, 255, 255), width=2)
        if d.get("발"): dr.ellipse([d["발"][0] - 6, d["발"][1] - 6, d["발"][0] + 6, d["발"][1] + 6], outline=(0, 255, 0), width=3)
    pad = 8; Bw = W * 3 + pad * 2; Bh = H + 40
    B = Image.new("RGB", (Bw, Bh), (30, 30, 30)); B.paste(left, (0, 40)); B.paste(mid, (W + pad, 40)); B.paste(res, (2 * (W + pad), 40))
    dd = ImageDraw.Draw(B); F = _font(26)
    s = " · ".join(f"{w} {v.get('방식', '')[:6]} ×{v.get('배율')}" for w, v in rec["인물"].items())
    dd.text((8, 6), f"{cut}  인형 지도 | 흰 바탕 층 | 붙인 결과(하늘색 = 인형 머리, 초록 = 인형 발)   {s}", fill=(255, 255, 0), font=F)
    sc = 1600 / max(B.size)
    if sc < 1: B = B.resize((int(B.width * sc), int(B.height * sc)), Image.LANCZOS)
    B.save(dst[:-4] + "_비교.jpg", quality=90)


def main(argv):
    if not argv: print(__doc__); return
    if argv[0] == "한컷":
        cut, white, plate = argv[1:4]; who = argv[4].split(",") if len(argv) > 4 and argv[4] else None
        od = argv[5] if len(argv) > 5 else OUT
        r = one(cut, white, plate, who, od); log(json.dumps({k: r[k] for k in ("컷", "인물", "경고")}, ensure_ascii=False, default=str)[:1500])
    elif argv[0] == "목록":
        L = _j(argv[1], {}); od = argv[2] if len(argv) > 2 else OUT
        only = argv[3].split(",") if len(argv) > 3 and argv[3] else None
        for cut, e in L.items():
            if only and cut not in only: continue
            try:
                r = one(cut, e["흰"], e["배경"], e.get("누구"), od, e.get("고침"))
                log(cut, " · ".join(f"{w} {v['방식']} ×{v['배율']} 옮김 {v['옮김']}" for w, v in r["인물"].items()), "| 경고", r["경고"], f"{r['초']}초")
            except Exception as ex:
                import traceback; log(cut, "실패", type(ex).__name__, str(ex)[:300]); traceback.print_exc()


if __name__ == "__main__":
    main(sys.argv[1:])
