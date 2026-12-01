# -*- coding: utf-8 -*-
r"""제작 중 점검기 — 모델을 부르지 않고 파이썬(넘파이·필로우)만으로 잰다(2026-12-01 작업방식 표준 2절).

  python 중간점검.py 첫장 <요청파일.json>
      묶음 요청에서 첫 한 건만 떼어 요청\<이름>_첫장.json 으로 두고, 나머지는 보류\<이름>_나머지.json, 원본은 보류\원본\.
  python 중간점검.py 풀기 <이름> [--판정 <중간_회차.json>]
      첫 장이 합격하면 보류\<이름>_나머지.json 을 요청\ 으로 옮김. 판정 파일을 주면 「통과」일 때만 옮김.
  python 중간점검.py 재기 <그림 또는 폴더> --종류 세트|인물|배경 [--회차 이름] [--출력 파일]
      세트: <id>_부위.png(검은 바탕 부위색). 같은 폴더(또는 --자료 <폴더>)의 <id>_부위.json 이 있으면 배우별로 잼.
            배우 높이 비율 · 가장자리 잘림(얼굴 부위는 0) · 바닥 닿음(발 닿는 점과 몸 아래 끝 차) · 발 가림.
      인물: --장면 <색대본 장면 열쇠> [--마스크 <흰=인물>] (투명 바탕 그림이면 알파를 마스크로 씀)
      배경: --장면 <열쇠> [--마스크 <흰=인물>] [--얼굴컷] [--세트 <찍은 폴더> --각도 <각도id>](선 따름, 같은카메라검사.py 값)
  python 중간점검.py 표본 <결과 폴더> [--간격 10] [--종류 인물] [--장면 열쇠]
      새로 생긴 그림을 간격마다 하나씩 잼. 같은 결함이 연속 3장이면 요청\ 의 같은 회차 남은 요청을 보류\ 로 옮기고
      보류\멈춤_<회차>.json(결함·수치·그림 경로)을 남김. 그림 옆 <그림이름>.json(장면·종류·마스크·세트·각도)이 있으면 그 값을 씀.

합격선은 art/점검/합격선.json(배포 묶음에서는 이 파일 옆 합격선.json) 하나에서 읽는다. 코드에 숫자를 박지 않는다.
폴더는 이 파일 옆 옮길곳.json 에서 읽는다(없으면 D:\art_train 기본값).
화면에는 한 줄 요약만 찍고 자세한 값은 JSON 파일로 남긴다. 기록: <기록>\중간점검.txt 한 줄씩. 잠금: <기록>\중간점검.lock.
창 없이: pythonw.exe 로 부르거나 창 없는 플래그(0x08000000)로 띄운다. 이 프로그램은 다른 프로그램을 띄우지 않는다.
"""
import glob, json, os, shutil, sys, tempfile, time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


# ───────────────────────── 설정 ─────────────────────────
def _load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _dump(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1, default=_num)
    os.replace(tmp, p)


def _num(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return float(o)
    if isinstance(o, np.bool_): return bool(o)
    return str(o)


def _arg(a, k, d=None):
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def limits():
    for p in (os.path.join(HERE, "합격선.json"), os.path.join(REPO, "art", "점검", "합격선.json")):
        d = _load(p)
        if d: return d, p
    raise SystemExit("합격선.json 없음")


def places(a=None):
    p = _arg(a or [], "--옮길곳") or os.path.join(HERE, "옮길곳.json")
    d = _load(p, {}) or {}
    art = d.get("작업폴더", r"D:\art_train")
    P = {"요청": d.get("요청", os.path.join(art, "요청")), "결과": d.get("결과", os.path.join(art, "결과")),
         "보류": d.get("보류", os.path.join(art, "보류")), "기록": d.get("기록", os.path.join(art, "기록"))}
    P["감시잠금"] = d.get("감시잠금", os.path.join(P["요청"], "기록", "잠금.lock"))
    if os.name != "nt" and "\\" in P["기록"]: P["기록"] = os.path.join(tempfile.gettempdir(), "중간점검_기록")
    return P


def log(P, msg):
    try:
        os.makedirs(P["기록"], exist_ok=True)
        with open(os.path.join(P["기록"], "중간점검.txt"), "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception: pass


class Lock:
    STALE = 1800

    def __init__(self, P): self.p = os.path.join(P["기록"], "중간점검.lock")

    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        if os.path.exists(self.p) and time.time() - os.path.getmtime(self.p) > self.STALE: os.remove(self.p)
        try: fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError: raise SystemExit("이미 도는 중(잠금) — 이번은 건너뜀")
        os.write(fd, str(os.getpid()).encode()); os.close(fd); return self

    def __exit__(self, *e):
        try: os.remove(self.p)
        except OSError: pass


# ───────────────────────── 색 (sRGB → Lab D65, CIEDE2000) ─────────────────────────
def rgb2lab(rgb):
    c = np.asarray(rgb, np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750], [0.0193339, 0.1191920, 0.9503041]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def de00(a, b):
    a = np.asarray(a, np.float64); b = np.asarray(b, np.float64)
    L1, a1, b1 = a[..., 0], a[..., 1], a[..., 2]; L2, a2, b2 = b[..., 0], b[..., 1], b[..., 2]
    C1 = np.hypot(a1, b1); C2 = np.hypot(a2, b2); Cm = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cm ** 7 / (Cm ** 7 + 25.0 ** 7)))
    a1p, a2p = a1 * (1 + G), a2 * (1 + G)
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360; h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dL = L2 - L1; dC = C2p - C1p
    dh = h2p - h1p; dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh)); dh = np.where(C1p * C2p == 0, 0, dh)
    dH = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh / 2))
    Lm = (L1 + L2) / 2; Cmp = (C1p + C2p) / 2
    hs = h1p + h2p; hm = np.where(np.abs(h1p - h2p) > 180, np.where(hs < 360, hs + 360, hs - 360), hs) / 2
    hm = np.where(C1p * C2p == 0, hs, hm)
    T = 1 - 0.17 * np.cos(np.radians(hm - 30)) + 0.24 * np.cos(np.radians(2 * hm)) + 0.32 * np.cos(np.radians(3 * hm + 6)) - 0.20 * np.cos(np.radians(4 * hm - 63))
    dT = 30 * np.exp(-((hm - 275) / 25) ** 2); Rc = 2 * np.sqrt(Cmp ** 7 / (Cmp ** 7 + 25.0 ** 7))
    SL = 1 + 0.015 * (Lm - 50) ** 2 / np.sqrt(20 + (Lm - 50) ** 2); SC = 1 + 0.045 * Cmp; SH = 1 + 0.015 * Cmp * T
    RT = -np.sin(np.radians(2 * dT)) * Rc
    return np.sqrt((dL / SL) ** 2 + (dC / SC) ** 2 + (dH / SH) ** 2 + RT * (dC / SC) * (dH / SH))


def hex2lab(h):
    h = h.lstrip("#"); return rgb2lab(np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float64))


def grade(v, th, more_is_bad=True):
    if v is None: return "못 잼"
    if more_is_bad: return "통과" if v <= th["통과"] else ("걸림" if v > th["걸림"] else "주의")
    return "통과" if v >= th["통과"] else ("걸림" if v < th["걸림"] else "주의")


def scene_of(L, key, script=None):
    p = script or os.path.join(REPO, L["색"]["대본"])
    if not os.path.exists(p): p = os.path.join(HERE, os.path.basename(L["색"]["대본"]))
    d = _load(p, {}) or {}
    for s in d.get("장면") or []:
        if s.get("열쇠") == key: return s
    return None


def _small(im, n):
    w, h = im.size; k = max(w, h) / float(n)
    return im if k <= 1 else im.resize((max(1, int(w / k)), max(1, int(h / k))), Image.NEAREST)


def _rgb_mask(path, mask_path, n):
    im = _small(Image.open(path), n); rgba = np.asarray(im.convert("RGBA"))
    if mask_path: m = np.asarray(Image.open(mask_path).convert("L").resize(im.size, Image.NEAREST)) > 127
    elif im.mode in ("RGBA", "LA", "P") and (rgba[..., 3] < 250).any(): m = rgba[..., 3] > 16
    else: m = None
    return rgba[..., :3], m


def gather(lab, sel, targets, C, kind_of):
    """대본 목표색마다 반경 안 화소를 모아 중앙값 → ΔE00. 모인 화소가 영역의 못잼_비율 밑이면 못 잼."""
    out = []; n = int(sel.sum())
    px = lab[sel]
    for name, hx in targets.items():
        if not isinstance(hx, str) or not hx.startswith("#"): continue
        t = hex2lab(hx); near = de00(px, t[None, :]) <= C["모음_반경"]
        k = kind_of(name); r = {"항목": name, "목표": hx, "기준종류": k, "모인비율": round(float(near.sum()) / max(1, n), 4)}
        if n == 0 or near.sum() < C["못잼_비율"] * n: r.update(값=None, 판정="못 잼")
        else:
            med = np.median(px[near], axis=0); r["값"] = round(float(de00(med, t)), 2); r["판정"] = grade(r["값"], C[k])
        out.append(r)
    return out


def measure_color(path, kind, a, L):
    C = L["색"]; key = _arg(a, "--장면"); r = {"그림": path, "종류": kind, "장면": key, "항목": []}
    S = scene_of(L, key, _arg(a, "--대본")) if key else None
    if not S: r["메모"] = "장면 열쇠가 없거나 대본에 없음 — 색 안 잼"; r["통과"] = True; r["걸림"] = []; return r
    rgb, m = _rgb_mask(path, _arg(a, "--마스크"), C["긴변_줄임"]); lab = rgb2lab(rgb); ink = lab[..., 0] >= C["먹선_L"]
    if kind == "인물":
        sel = ink & (m if m is not None else np.ones(ink.shape, bool))
        r["항목"] = gather(lab, sel, S.get("인물_목표") or {}, C, lambda n: "살" if "살" in n else "옷")
    else:
        bg = ink & (~m if m is not None else np.ones(ink.shape, bool))
        face = "--얼굴컷" in a or (_arg(a, "--컷") in (S.get("얼굴컷") or []))
        if face and S.get("얼굴배경"):
            t = hex2lab(S["얼굴배경"]); med = np.median(lab[bg], axis=0) if bg.any() else None
            v = None if med is None else round(float(de00(med, t)), 2)
            r["항목"].append({"항목": "얼굴배경", "목표": S["얼굴배경"], "값": v, "판정": grade(v, C["얼굴배경"])})
            H = bg.shape[0]; meds = [np.median(lab[i * H // 3:(i + 1) * H // 3][bg[i * H // 3:(i + 1) * H // 3]], axis=0) for i in range(3) if bg[i * H // 3:(i + 1) * H // 3].any()]
            if len(meds) == 3:
                v = round(float(max(de00(meds[i], meds[j]) for i, j in ((0, 1), (1, 2), (0, 2)))), 2)
                r["항목"].append({"항목": "얼굴배경_띠", "값": v, "판정": grade(v, C["얼굴배경_띠"])})
        else:
            r["항목"] = gather(lab, bg, S.get("배경") or {}, C, lambda n: "벽")
        if _arg(a, "--세트") and _arg(a, "--각도"):
            sys.path.insert(0, HERE); import 같은카메라검사 as G
            B = L["배경"]; g = G.background(_arg(a, "--세트"), _arg(a, "--각도"), path, B["선따름_거리"], B["선따름_최소"])
            r["항목"].append({"항목": "선따름", "값": g["세트선따름"], "기준": B["선따름_최소"], "판정": "통과" if g["통과"] else "걸림"})
    r["걸림"] = [f"{x['항목']} {x['값']}" for x in r["항목"] if x["판정"] == "걸림"]
    색항목 = [x for x in r["항목"] if x["항목"] != "선따름"]
    r["못잼"] = [x["항목"] for x in 색항목 if x["판정"] == "못 잼"]
    # 목표색이 화면에 하나도 없으면(전부 못 잼) 크게 망친 그림이다 — 통과로 치지 않는다.
    if 색항목 and len(r["못잼"]) == len(색항목): r["걸림"].append("목표색 전부 없음(색 전부 못 잼)")
    r["통과"] = not r["걸림"]; return r


# ───────────────────────── 세트(배우 부위 지도) ─────────────────────────
def _components(mask):
    """검은 바탕 위 덩어리 나누기(오픈씨브이 있으면 씀, 없으면 넘파이로 줄여서 채우기)."""
    try:
        import cv2
        k = np.ones((9, 9), np.uint8); d = cv2.dilate(mask.astype(np.uint8), k)
        n, lab = cv2.connectedComponents(d, connectivity=8); return [(lab == i) & mask for i in range(1, n)]
    except ImportError:
        s = 4; H, W = mask.shape; sm = mask[:H - H % s, :W - W % s].reshape(H // s, s, W // s, s).any((1, 3))
        lab = np.zeros(sm.shape, int); cur = 0
        for y0, x0 in zip(*np.nonzero(sm)):
            if lab[y0, x0]: continue
            cur += 1; st = [(y0, x0)]; lab[y0, x0] = cur
            while st:
                y, x = st.pop()
                for yy in range(max(0, y - 2), min(sm.shape[0], y + 3)):
                    for xx in range(max(0, x - 2), min(sm.shape[1], x + 3)):
                        if sm[yy, xx] and not lab[yy, xx]: lab[yy, xx] = cur; st.append((yy, xx))
        big = np.kron(lab, np.ones((s, s), int)); full = np.zeros((H, W), int); full[:big.shape[0], :big.shape[1]] = big
        return [(full == i) & mask for i in range(1, cur + 1)]


def measure_set(path, a, L):
    T = L["세트"]; sid = os.path.basename(path)[:-len("_부위.png")] if path.endswith("_부위.png") else os.path.splitext(os.path.basename(path))[0]
    ang = sid.rsplit("_", 1)[-1]
    im = np.asarray(Image.open(path).convert("RGB")); H, W = im.shape[:2]
    jp = os.path.join(_arg(a, "--자료") or os.path.dirname(path), sid + "_부위.json"); J = _load(jp)
    band = max(1, int(round(min(W, H) * T["잘림_띠"])))
    edge_band = np.zeros((H, W), bool); edge_band[:band] = edge_band[-band:] = True; edge_band[:, :band] = edge_band[:, -band:] = True
    # 고침 2026-12-01(카메라 원인 ④, 합격선 판 2): 몸을 일부러 자르는 각도(중간·가까이·낮은앙각)는 아래 변 띠만으로 0.010~0.027 이 나와 0.02 에서 붙었다 떨어졌다 → 아래 변(두 귀 빼고) 제외
    if ang in (T.get("잘림_아래변_빼는각도") or []): edge_band[-band:, band:W - band] = False
    edge1 = np.zeros((H, W), bool); edge1[0] = edge1[-1] = True; edge1[:, 0] = edge1[:, -1] = True
    actors = []
    if J and J.get("배우"):
        col = J.get("부위색") or {}
        for who, d in J["배우"].items():
            P = d.get("부위") or {}
            if not P: continue
            vis = np.zeros((H, W), bool); faces = np.zeros((H, W), bool); feet = np.zeros((H, W), bool)
            for nm, p in P.items():
                c = col.get("손" if nm.endswith("손") else nm)
                if c is None: continue
                x0, y0, x1, y1 = p["상자"]; sub = (im[y0:y1 + 1, x0:x1 + 1] == np.array(c, np.uint8)).all(-1)
                vis[y0:y1 + 1, x0:x1 + 1] |= sub
                if nm in T["얼굴_부위"]: faces[y0:y1 + 1, x0:x1 + 1] |= sub
                if nm in ("발", "발끝"): feet[y0:y1 + 1, x0:x1 + 1] |= sub
            bx = [p["상자"] for p in P.values()]
            seen = lambda k: (sum(P[x]["보임"] for x in k if x in P), sum(P[x]["전체"] for x in k if x in P))
            fv, ft = seen(("발", "발끝")); lv, lt = seen(("다리",))
            fp = [v for v in (d.get("발닿는점") or {}).values() if 0 <= v[0] < W and 0 <= v[1] < H]
            actors.append({"누구": who, "주인공": who in T["주인공"], "앉음": bool(d.get("앉음")), "가림": d.get("전체가림비율", 0.0),
                           "보임": vis, "얼굴": faces, "발": feet, "위": min(b[1] for b in bx), "아래": max(b[3] for b in bx),
                           "발보임": (fv / ft) if ft else None, "다리보임": (lv / lt) if lt else None,
                           "발점y": max(v[1] for v in fp) if fp else None})
        src = "부위.json"
    else:
        m = (im > T["검은바탕_문턱"]).any(-1); comps = sorted(_components(m), key=lambda c: -int(c.sum()))
        fc = [np.array(v, np.uint8) for k, v in {"얼굴": (255, 214, 170), "눈": (20, 20, 20), "코": (230, 150, 120)}.items() if k in T["얼굴_부위"]]
        for i, c in enumerate(comps):
            if c.sum() < 30: continue
            ys = np.nonzero(c)[0]; faces = c & np.any([(im == f).all(-1) for f in fc], axis=0)
            actors.append({"누구": f"배우{i + 1}", "주인공": i < T["주인공_수_자료없을때"], "앉음": False, "가림": 0.0, "보임": c, "얼굴": faces,
                           "발": np.zeros_like(c), "위": int(ys.min()), "아래": int(ys.max()), "발보임": None, "다리보임": None, "발점y": None})
        src = "그림만(부위.json 없음 — 바닥 닿음 못 잼)"
    out = {"그림": path, "종류": "세트", "각도": ang, "id": sid, "화면": [W, H], "자료": src, "배우": [], "걸림": []}
    for A in actors:
        n = int(A["보임"].sum()); r = {"누구": A["누구"], "주인공": A["주인공"], "보임화소": n}
        if n == 0 or A["가림"] >= T["안보임_가림비율"]: r["판정"] = "안 보임(안 잼)"; out["배우"].append(r); continue
        r["높이비"] = round((A["아래"] - A["위"] + 1) / H, 3)
        r["잘림"] = round(float((A["보임"] & edge_band).sum()) / n, 4); r["얼굴잘림화소"] = int((A["얼굴"] & edge1).sum())
        f = []
        if A["주인공"]:
            if ang not in T["높이_빼는각도"] and r["높이비"] < T["높이_최소"]: f.append(f"배우 작음 {A['누구']} 높이 {r['높이비']} < {T['높이_최소']}")
            if r["잘림"] > T["잘림_최대"]: f.append(f"가장자리 잘림 {A['누구']} {r['잘림']} > {T['잘림_최대']}")
            if r["얼굴잘림화소"] > T["얼굴_잘림_최대화소"]: f.append(f"얼굴 잘림 {A['누구']} {r['얼굴잘림화소']}화소")
        hidden = A["발보임"] is not None and A["발보임"] < T["발보임_최소"] and (A["다리보임"] or 0) < T["다리보임_발가림판정"]
        if not A["앉음"] and A["발점y"] is not None and hidden: r["바닥차"] = "다리·발이 앞 물건에 가림(안 잼)"
        elif not A["앉음"] and A["발점y"] is not None:
            # 고침 2026-12-01(카메라 원인 ①): 맨 아래 = 보이는 몸 전체(합격선 「보이는 몸 아래 끝」과 같게). 발 화소만 쓰면 등 돌린 몸에서 뒤꿈치가 종아리에 가려 +0.014~0.029 가 생겼다
            low = np.nonzero(A["보임"])[0].max()
            r["바닥차"] = round((A["발점y"] - low) / H, 4)
            if abs(r["바닥차"]) > T["바닥차_최대"]: f.append(f"바닥 닿음 {A['누구']} 차 {r['바닥차']} > {T['바닥차_최대']}")
            if A["발보임"] is not None and A["다리보임"] is not None:
                r["발보임"] = round(A["발보임"], 3)
                if A["발보임"] < T["발보임_최소"] and A["다리보임"] >= T["다리보임_발가림판정"]: f.append(f"발 가림(뜬 듯 보임) {A['누구']} 발 보임 {r['발보임']}")
        elif not A["앉음"] and src == "부위.json": r["바닥차"] = "발 화면 밖"
        r["걸림"] = f; r["판정"] = "걸림" if f else "통과"; out["배우"].append(r); out["걸림"] += f
    # 고침 2026-12-01(카메라 원인 덤2, 합격선 판 2): 주인공이 하나도 안 보여도(방 전경 세 명 모두 「안 보임」) 통과하던 구멍 — 세운 주인공 중 보이는 수가 최소 미만이면 걸림
    leads = [r for r in out["배우"] if r["주인공"]]; need = int(T.get("주인공_보임_최소", 0) or 0)
    seen_n = sum(1 for r in leads if not str(r.get("판정", "")).startswith("안 보임"))
    if leads and seen_n < min(need, len(leads)): out["걸림"].append(f"주인공 안 보임 {seen_n}/{len(leads)}명 보임 < {min(need, len(leads))}")
    out["통과"] = not out["걸림"]; return out


# ───────────────────────── 명령 ─────────────────────────
def measure(path, kind, a, L):
    return measure_set(path, a, L) if kind == "세트" else measure_color(path, kind, a, L)


def _imgs(target, kind):
    if os.path.isdir(target):
        pat = "*_부위.png" if kind == "세트" else "*"
        return sorted(p for p in glob.glob(os.path.join(target, pat)) if p.lower().endswith(IMG_EXT))
    return [target]


def _out_path(a, P, target, ep):
    o = _arg(a, "--출력")
    if o: return o
    t = os.path.abspath(target)
    if os.path.abspath(P["결과"]) in t: return os.path.join(t if os.path.isdir(t) else os.path.dirname(t), f"중간_{ep}.json")
    if os.path.isdir(os.path.join(REPO, "art", "점검")): return os.path.join(REPO, "art", "점검", f"중간_{ep}.json")
    return os.path.join(t if os.path.isdir(t) else os.path.dirname(t), f"중간_{ep}.json")


def cmd_measure(a, P, L):
    target = a[1]; kind = _arg(a, "--종류", "인물")
    files = _imgs(target, kind)
    ep = _arg(a, "--회차") or (os.path.basename(files[0]).split("_")[0] if files else "모름")
    res = [measure(p, kind, a, L) for p in files]
    bad = [r for r in res if not r["통과"]]
    rep = {"회차": ep, "종류": kind, "잰날": time.strftime("%Y-%m-%d %H:%M:%S"), "합격선판": L.get("판"), "장수": len(res), "탈락": len(bad), "결과": res}
    op = _out_path(a, P, target, ep); _dump(op, rep)
    line = f"재기 {ep} {kind} {len(res)}장 중 탈락 {len(bad)} → {op}"
    print(line); log(P, line); return 0 if not bad else 1


def _split_batch(d):
    if isinstance(d, list): return d[:1], d[1:], None
    if isinstance(d, dict):
        keys = [k for k in ("주문", "컷", "칸", "목록", "항목") if isinstance(d.get(k), list)] + [k for k, v in d.items() if isinstance(v, list) and len(v) > 1]
        for k in keys:
            if len(d[k]) > 1: return dict(d, **{k: d[k][:1]}), dict(d, **{k: d[k][1:]}), k
        if isinstance(d.get("요청"), dict):
            f, r, k = _split_batch(d["요청"])
            if k: return dict(d, 요청=f), dict(d, 요청=r), "요청." + k
    return None, None, None


def _watcher_busy(P):
    p = P["감시잠금"]; return os.path.exists(p) and time.time() - os.path.getmtime(p) < 120


def cmd_first(a, P, L):
    src = a[1]; d = _load(src)
    if d is None: print("요청 파일을 못 읽음"); return 2
    first, rest, key = _split_batch(d)
    if key is None: print("묶음이 아님(나눌 목록 없음) — 그대로 둠"); return 2
    if _watcher_busy(P): print("감시 프로그램이 요청을 집는 중 — 다음에"); return 3
    name = os.path.splitext(os.path.basename(src))[0]
    os.makedirs(os.path.join(P["보류"], "원본"), exist_ok=True)
    _dump(os.path.join(P["보류"], f"{name}_나머지.json"), rest)
    _move(src, os.path.join(P["보류"], "원본"))
    _dump(os.path.join(P["요청"], f"{name}_첫장.json"), first)
    n = len(rest[key.split(".")[-1]]) if "." not in key else len(rest["요청"][key.split(".")[-1]])
    line = f"첫장 {name}: 「{key}」 첫 1건 → 요청, 나머지 {n}건 → 보류"; print(line); log(P, line); return 0


def cmd_release(a, P, L):
    name = a[1]; src = os.path.join(P["보류"], f"{name}_나머지.json")
    if not os.path.exists(src): print(f"보류에 {name}_나머지.json 없음"); return 2
    jp = _arg(a, "--판정")
    if jp:
        j = _load(jp, {}) or {}
        if j.get("탈락", 1) != 0: print(f"첫 장 탈락 {j.get('탈락')} — 풀지 않음"); return 1
    if _watcher_busy(P): print("감시 프로그램이 요청을 집는 중 — 다음에"); return 3
    shutil.move(src, os.path.join(P["요청"], f"{name}_나머지.json"))
    line = f"풀기 {name}: 나머지 → 요청"; print(line); log(P, line); return 0


def _req_episode(p):
    d = _load(p, {}) or {}
    return d.get("회차") or ((d.get("요청") or {}).get("회차") if isinstance(d.get("요청"), dict) else None)


def defect_key(x):
    """걸림 글에서 수치를 뺀 이름(같은 결함 판단용). 「배우 작음 sae 높이 0.22 < 0.35」 → 「배우 작음 sae 높이」."""
    return " ".join(t for t in x.split(" ") if not any(ch.isdigit() for ch in t) and t not in ("<", ">"))


def _move(src, dst_dir):
    b = os.path.basename(src); dst = os.path.join(dst_dir, b)
    if os.path.exists(dst): dst = os.path.join(dst_dir, f"{os.path.splitext(b)[0]}_{time.strftime('%m%d%H%M%S')}{os.path.splitext(b)[1]}")
    shutil.move(src, dst); return os.path.basename(dst)


def cmd_sample(a, P, L):
    folder = os.path.abspath(a[1]); S = L["표본"]; step = int(_arg(a, "--간격", S["간격"])); kind = _arg(a, "--종류", "인물")
    ep = os.path.basename(os.path.dirname(folder)) if os.path.basename(folder) == "완성" else os.path.basename(folder)
    stp = os.path.join(folder, "_중간점검_상태.json"); st = _load(stp, {}) or {}
    seen = set(st.get("본것", [])); cnt = int(st.get("셈", 0)); streak = st.get("연속", {}); hist = st.get("표본", [])
    new = sorted((p for p in glob.glob(os.path.join(folder, "*")) if p.lower().endswith(IMG_EXT) and os.path.basename(p) not in seen), key=os.path.getmtime)
    stop = None
    for p in new:
        seen.add(os.path.basename(p)); cnt += 1
        if cnt % step: continue
        side = _load(os.path.splitext(p)[0] + ".json", {}) or {}
        aa = list(a)
        for k in ("장면", "마스크", "세트", "각도", "컷", "자료"):
            if side.get(k) and f"--{k}" not in aa: aa += [f"--{k}", str(side[k])]
        r = measure(p, side.get("종류") or kind, aa, L)
        keys = {defect_key(x) for x in r["걸림"]}
        streak = {k: (streak.get(k, 0) + 1) for k in keys}
        hist.append({"그림": p, "통과": r["통과"], "걸림": r["걸림"]}); hist = hist[-30:]
        hit = [k for k, v in streak.items() if v >= S["연속_멈춤"]]
        if hit:
            stop = {"회차": ep, "결함": hit, "멈춘때": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "그림": [h["그림"] for h in hist if hit[0] in {defect_key(x) for x in h["걸림"]}][-S["연속_멈춤"]:],
                    "수치": [h for h in hist if not h["통과"]][-S["연속_멈춤"]:]}
            break
    st.update(본것=sorted(seen), 셈=cnt, 연속=streak, 표본=hist); _dump(stp, st)
    if not stop:
        line = f"표본 {ep}: 새 그림 {len(new)}장, 표본 누적 {len(hist)}, 멈춤 없음"; print(line); log(P, line); return 0
    if _watcher_busy(P): time.sleep(5)
    moved = []
    os.makedirs(P["보류"], exist_ok=True)
    for q in glob.glob(os.path.join(P["요청"], "*.json")):
        b = os.path.basename(q)
        if b == "진행중.json": continue
        if _req_episode(q) == ep or b.startswith(ep + "_") or b.startswith(ep + "."):
            moved.append(_move(q, P["보류"]))
    stop["보류로옮긴요청"] = moved
    _dump(os.path.join(P["보류"], f"멈춤_{ep}.json"), stop)
    line = f"표본 {ep}: 멈춤 — {', '.join(stop['결함'])} 연속 {S['연속_멈춤']}장, 요청 {len(moved)}건 보류"; print(line); log(P, line); return 1


def main(a):
    if len(a) < 2 or a[0] not in ("첫장", "풀기", "재기", "표본"): print(__doc__); return 2
    L, _ = limits(); P = places(a)
    try:
        with Lock(P):
            return {"첫장": cmd_first, "풀기": cmd_release, "재기": cmd_measure, "표본": cmd_sample}[a[0]](a, P, L)
    except SystemExit as e:
        print(e); log(P, f"{a[0]} 멈춤: {e}"); return 3
    except Exception as e:
        print(f"{a[0]} 실패: {type(e).__name__} {e}"); log(P, f"{a[0]} 실패: {type(e).__name__} {e}"); return 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
