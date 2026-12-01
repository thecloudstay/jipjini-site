# -*- coding: utf-8 -*-
r"""입층·눈층 만들기 — 컷 그림 1장에서 원래 입을 지우고 입모양 6종(A~F)·눈 3종(뜸·반쯤·감음) 층을 만든다.
(2026-12-01 기술 감독. 눈입합성.py(촬영·편집)가 받는 「입층·눈층·눈박스·입위치」 설정 JSON 까지 써 준다)

공개 도구로 대신 못 하는 부분만 직접 만든 것이다.
  - 입모양 시간: 루바브(공개, 엠아이티) → 입모양시간표.py
  - 층 바꿔 끼우기·깜빡임 시간: 눈입합성.py(우리 것) 또는 블렌더 그림 면
  - 이 파일: 「우리 그림체에 맞는 입 그림·눈 그림」 만들기. 공개 도구는 모두 「입 그림을 사람이 미리 그려 둔다」를 전제로 함.

미술팀 요청 처리기 「실행」으로 창 없이 돈다(인자는 글자·숫자만).
  {"작업": "실행", "파일": "입층만들기", "인자": ["자체검사"]}
  {"작업": "실행", "파일": "입층만들기", "인자": ["첫장", "k05a"]}   ← 컷 하나: 층 + 모음판 + 기계 검사
  {"작업": "실행", "파일": "입층만들기", "인자": ["돌기", "s01L"]}   ← 첫장 통과 뒤, 검수표 「통과」「조정」 컷 전부
명령 줄:  python 입층만들기.py 하나 <그림.png> <내놓을 폴더> [입x,y,w,h] [왼눈x,y,w,h] [오른눈x,y,w,h]

자리 찾기: ① 얼굴표 D:\art_train\눈입\얼굴표.json 에 컷별 상자가 있으면 그것 ② 없으면 흰자위 덩어리 둘 → 그 아래 피부가 아닌 덩어리를 입으로.
  찾기 실패·믿음 낮음이면 층을 만들지 않고 「상자 필요」로 남긴다(엉뚱한 곳을 지우지 않게).
내놓는 것: D:\art_train\눈입\<컷>\입_A.png … 입_F.png, 눈_뜸/반쯤/감음.png, <컷>_설정.json(눈입합성 형식), <컷>_모음판.png
  기록 D:\art_train\기록\입층만들기.txt · 잠금 D:\art_train\기록\입층만들기.lock
"""
import json, os, sys, tempfile, time, traceback
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ART = os.environ.get("JJ_ART", r"D:\art_train")
SHAPES6 = "ABCDEF"
# 모양별 (너비 비, 높이 비) — 기준 너비 = 원래 입 너비. 루바브 설명: A 닫음(ㅁㅂㅍ), B 살짝(이 보임), C 벌림, D 크게, E 둥글게, F 오므림
GEOM = {"A": (.55, 0), "B": (.62, .16), "C": (.70, .36), "D": (.86, .58), "E": (.50, .46), "F": (.30, .30)}
LOCK_STALE = 3600


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def log(*a):
    s = f"[{_now()}] " + " ".join(str(x) for x in a)
    try:
        p = os.path.join(ART, "기록", "입층만들기.txt"); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "a", encoding="utf-8").write(s + "\n")
    except Exception: pass
    try: print(s, flush=True)
    except Exception: pass


def _lock(p):
    import 입모양시간표 as T   # 같은 폴더 — 잠금 함수 같이 씀
    return T.lock(p)


def _unlock(p):
    import 입모양시간표 as T
    T.unlock(p)


# ── 색 ─────────────────────────────────────────────────────────
def _sat(a):
    mx = a.max(-1).astype(int); mn = a.min(-1).astype(int)
    return (mx - mn) / np.maximum(mx, 1)


def skin_color(rgb, box):
    """상자 둘레 띠에서 가장 흔한 밝은 색(피부)."""
    x, y, w, h = box; H, W = rgb.shape[:2]; p = max(6, h // 3)
    r = rgb[max(0, y - p):min(H, y + h + p), max(0, x - p):min(W, x + w + p)].reshape(-1, 3)
    lum = r.mean(1); r = r[(lum > np.percentile(lum, 40))]
    q = (r // 8).astype(int); k = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
    v, c = np.unique(k, return_counts=True); top = v[c.argmax()]
    return tuple(int(t) for t in r[k == top].mean(0))


def _dist(rgb, col): return np.sqrt(((rgb.astype(float) - np.array(col, float)) ** 2).sum(-1))


# ── 자리 찾기 ───────────────────────────────────────────────────
_CASC = {}


def _faces(rgb):
    r"""애니 얼굴 상자들. 틀 파일은 painter.py 와 같은 자리(D:\art_train\학습\lbpcascade_animeface.xml). 없거나 실패하면 []."""
    try:
        import cv2
        if "c" not in _CASC:
            x = os.environ.get("JJ_ANIMEFACE") or os.path.join(ART, "학습", "lbpcascade_animeface.xml")
            _CASC["c"] = cv2.CascadeClassifier(x) if os.path.exists(x) else None
        if _CASC["c"] is None: return []
        g = cv2.equalizeHist(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY))
        return [tuple(int(v) for v in f) for f in _CASC["c"].detectMultiScale(g, 1.05, 3, minSize=(32, 32))]
    except Exception:
        return []

def _components(mask, min_area):
    import cv2
    n, lab, st, cen = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    return [(st[i], cen[i], lab == i) for i in range(1, n) if st[i][4] >= min_area]


def find_parts(rgb):
    """흰자위 둘 → 눈 상자, 그 아래 피부 아닌 덩어리 → 입 상자. 돌려주는 값: dict 또는 None(믿음 낮음)."""
    import cv2
    H, W = rgb.shape[:2]
    white = (rgb[..., 0] > 230) & (rgb[..., 1] > 220) & (rgb[..., 2] > 190) & (_sat(rgb) < .20)   # 흰자위는 순백이 아니라 크림색인 판이 있음(k05a 255,237,211)
    white = cv2.morphologyEx(white.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    comps = []
    for c in _components(white, max(30, H * W // 20000)):
        st = c[0]
        if st[4] > H * W // 40 or st[3] > H / 3 or st[3] < st[2] * 0.6 or st[3] > st[2] * 2.6: continue   # 눈은 세로가 가로의 0.6~2.6배
        ring = cv2.dilate(c[2].astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool) & ~cv2.dilate(c[2].astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        rp = rgb[ring].astype(int)
        skinish = ((rp[:, 0] - rp[:, 2] > 35) & (rp[:, 0] > 180)).mean() if len(rp) else 0
        dark = (rp.mean(1) < 90).mean() if len(rp) else 0
        if skinish + dark > .5 and skinish > .1: comps.append(c)   # 흰자위는 피부·속눈썹에 둘러싸임(흰 바탕·옷 무늬 제외)
    best = None; _pairs = []
    for i in range(len(comps)):
        for j in range(i + 1, len(comps)):
            a, b = comps[i][0], comps[j][0]
            if abs(a[1] + a[3] / 2 - b[1] - b[3] / 2) > max(a[3], b[3]) * .5: continue
            ra = a[4] / max(1, b[4])
            if not .4 < ra < 2.5: continue
            gap = abs(a[0] + a[2] / 2 - b[0] - b[2] / 2)
            if not 1.2 * max(a[2], b[2]) < gap < 5 * max(a[2], b[2]): continue
            sc = a[4] + b[4]; _pairs.append((sc, a, b))
            if not best or sc > best[0]: best = (sc, a, b)
    if not best: return None
    faces = _faces(rgb)
    if faces:   # 얼굴 찾기(공개 lbpcascade_animeface, 엠아이티)가 얼굴을 잡으면 그 안의 짝만 — 옷 무늬·흰 바탕 짝을 거름
        def inside(a, b):
            ax, ay = a[0] + a[2] / 2, a[1] + a[3] / 2; bx_, by_ = b[0] + b[2] / 2, b[1] + b[3] / 2
            return any(fx <= ax <= fx + fw and fx <= bx_ <= fx + fw and fy <= ay <= fy + fh * 1.0 and fy <= by_ <= fy + fh for fx, fy, fw, fh in faces)
        pairs = [p for p in _pairs if inside(p[1], p[2])]
        if pairs: best = max(pairs, key=lambda p: p[0])
    _, a, b = best
    l, r = sorted([a, b], key=lambda s: s[0])
    eyes, masks = [], []
    for s in (l, r):   # 속눈썹(위 굵은 선)까지 들게 위로, 아래로 조금 넓힘
        x, y, w, h = [int(v) for v in s[:4]]; px, pt, pb = max(3, w // 6), max(6, h // 4), max(3, h // 10)
        eyes.append([x - px, y - pt, w + 2 * px, h + pt + pb])
        m = np.zeros(white.shape, np.uint8); m[y:y + h, x:x + w] = white[y:y + h, x:x + w]   # 눈동자로 갈라진 흰자위 조각을 모두 모음
        hull = cv2.convexHull(cv2.findNonZero(m)); hm = np.zeros_like(m); cv2.fillConvexPoly(hm, hull, 1)
        k = max(3, h // 12)   # 지울 곳 = 흰자위 껍질 + 둘레 몇 화소(속눈썹 선). 안경테처럼 떨어진 선은 남김
        hm = cv2.dilate(hm, np.ones((2 * k + 1, 2 * k + 1), np.uint8)); hm[max(0, y - pt):y, :] |= cv2.dilate(hm, np.ones((2 * k + 1, 1), np.uint8))[max(0, y - pt):y, :]
        masks.append(hm[y - pt:y + h + pb, x - px:x + w + px].astype(bool))
    ex0 = l[0]; ex1 = r[0] + r[2]; ey = max(l[1] + l[3], r[1] + r[3]); eh = max(l[3], r[3]); cx = (ex0 + ex1) / 2; span = ex1 - ex0
    # 입 찾을 곳: 눈 아래 0.35~1.6 눈높이, 가운데 ± 0.45 폭
    y0, y1 = int(ey + .25 * eh), int(min(H, ey + 1.9 * eh)); x0, x1 = int(max(0, cx - .45 * span)), int(min(W, cx + .45 * span))
    reg = rgb[y0:y1, x0:x1]
    sk = skin_color(rgb, (x0, y0, x1 - x0, y1 - y0))
    far = (_dist(reg, sk) > 60) & (reg.mean(-1) < 200)
    far = cv2.morphologyEx(far.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0
    cs = _components(far, 15)
    # 얼굴 윤곽(가장자리에 닿는 긴 선)은 뺌: 상자 양옆에 닿는 덩어리 제외
    cs = [c for c in cs if c[0][0] > 1 and c[0][0] + c[0][2] < (x1 - x0) - 1 and c[0][2] < .6 * span]
    if not cs: return {"눈": eyes, "눈지움": masks, "입": None, "피부": sk}
    c = min(cs, key=lambda c: abs(c[1][0] - (cx - x0)) * 2 + abs(c[1][1]))
    mx, my, mw, mh = [int(v) for v in c[0][:4]]
    mm = np.zeros((H, W), np.uint8); mm[y0:y1, x0:x1] = c[2].astype(np.uint8)
    hull = cv2.convexHull(cv2.findNonZero(mm)); cv2.fillConvexPoly(mm, hull, 1)   # 입 속(혀·이)까지 채움
    return {"눈": eyes, "눈지움": masks, "입": [x0 + mx, y0 + my, mw, mh], "입지움": mm.astype(bool), "피부": sk}


# ── 그리기 ──────────────────────────────────────────────────────
def _palette(rgb, mbox, sk):
    x, y, w, h = mbox; r = rgb[y:y + h, x:x + w].reshape(-1, 3).astype(int)
    lum = r.mean(1)
    line = tuple(int(v) for v in r[lum <= np.percentile(lum, 8)].mean(0)) if len(r) else (40, 25, 25)
    red = r[(r[:, 0] > r[:, 1] + 30) & (lum < 170)]
    inside = tuple(int(v) for v in np.median(red[red.mean(1) <= np.percentile(red.mean(1), 50)], 0)) if len(red) > 20 else \
        (max(60, sk[0] // 2), sk[1] // 5, sk[2] // 5)
    tongue = tuple(int(v) for v in np.median(red[red.mean(1) >= np.percentile(red.mean(1), 50)], 0)) if len(red) > 20 else \
        (min(255, inside[0] + 80), inside[1] + 40, inside[2] + 40)
    return {"선": line, "속": inside, "혀": tongue, "이": (250, 250, 246)}


def _line_w(rgb, box):
    """원그림 선 두께(어두운 화소 줄의 세로 길이 중앙값)."""
    x, y, w, h = box; g = rgb[y:y + h, x:x + w].mean(-1) < 90
    runs = []
    for col in g.T:
        n = 0
        for v in col:
            if v: n += 1
            elif n: runs.append(n); n = 0
    return int(np.clip(np.median(runs) if runs else 3, 2, 8))


def draw_mouth(shape, W, Hh, base_w, pal, lw, S=4):
    """투명 바탕 위에 입 하나. 위는 평평한 곡선, 아래는 둥근 곡선(셀 그림 관습)."""
    im = Image.new("RGBA", (W * S, Hh * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cx, cy = W * S / 2, Hh * S * .42
    wr, hr = GEOM[shape]; w = base_w * wr * S; h = base_w * hr * S; L = lw * S
    if shape == "A":
        pts = [(cx - w / 2 + i * w / 20, cy + (abs(i - 10) / 10) ** 2 * -.06 * w + .03 * w) for i in range(21)]
        d.line(pts, fill=pal["선"], width=int(L), joint="curve")
        return im.resize((W, Hh), Image.LANCZOS)
    if shape in "EF":   # 둥근 입: 세로로 약간 긴 타원
        box = [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]
        d.ellipse(box, fill=pal["선"]); i = L
        d.ellipse([box[0] + i, box[1] + i, box[2] - i, box[3] - i], fill=pal["속"])
        if shape == "E":
            d.chord([box[0] + i, cy, box[2] - i, box[3] - i], 20, 160, fill=pal["혀"])
        return im.resize((W, Hh), Image.LANCZOS)
    top = cy - h * .25; bot = cy + h * .75
    pts = [(cx - w / 2 + w * t, top + (h * .08) * np.sin(np.pi * t)) for t in np.linspace(0, 1, 24)]   # 위: 살짝 아래로 휜 선
    pts += [(cx + w / 2 * np.cos(np.pi * t), top + (bot - top) * np.sin(np.pi * t)) for t in np.linspace(0, 1, 32)]   # 아래: 반원꼴
    d.polygon(pts, fill=pal["선"])
    sh = [((p[0] - cx) * (1 - 2 * L / max(w, 1)) + cx, (p[1] - top) * (1 - 2 * L / max(bot - top, 1)) + top + L * .8) for p in pts]
    d.polygon(sh, fill=pal["속"])
    if shape == "B":   # 위 이가 대부분
        mask = Image.new("L", im.size, 0); ImageDraw.Draw(mask).polygon(sh, fill=255)
        teeth = Image.new("RGBA", im.size, (0, 0, 0, 0)); ImageDraw.Draw(teeth).rectangle([0, 0, im.width, top + (bot - top) * .65], fill=pal["이"])
        im.paste(teeth, (0, 0), Image.fromarray(np.minimum(np.array(mask), np.array(teeth.split()[3]))))
    else:   # C·D: 위 이 띠 + 아래 혀
        mask = Image.new("L", im.size, 0); ImageDraw.Draw(mask).polygon(sh, fill=255)
        lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
        dl.rectangle([0, 0, im.width, top + (bot - top) * (.18 if shape == "D" else .22)], fill=pal["이"])
        dl.ellipse([cx - w * .32, top + (bot - top) * .55, cx + w * .32, bot + (bot - top) * .4], fill=pal["혀"])
        im.paste(lay, (0, 0), Image.fromarray(np.minimum(np.array(mask), np.array(lay.split()[3]))))
    return im.resize((W, Hh), Image.LANCZOS)


def erase(rgb, box, sk, thr=55, only=None):
    """상자 안 피부가 아닌 화소(원래 입·눈)를 지우고 둘레 피부로 메움. only 가 있으면 그 안만 지움(안경테 보호)."""
    import cv2
    x, y, w, h = box; sub = rgb[y:y + h, x:x + w]
    m = (_dist(sub, sk) > thr).astype(np.uint8)
    if only is not None and only.shape == m.shape: m = (m.astype(bool) & only).astype(np.uint8)
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    big = rgb.copy(); M = np.zeros(rgb.shape[:2], np.uint8); M[y:y + h, x:x + w] = m
    out = cv2.inpaint(np.ascontiguousarray(big[:, :, ::-1]), M * 255, 5, cv2.INPAINT_TELEA)[:, :, ::-1]
    flat = out[y:y + h, x:x + w].copy(); fm = m.astype(bool)
    flat[fm] = (flat[fm] * .4 + np.array(sk) * .6).astype(np.uint8)   # 셀 그림은 평평하게
    return flat


def make_layers(rgb, parts):
    """입 6종(불투명 피부 바탕 + 새 입), 눈 3종(눈 상자 크기)."""
    mx, my, mw, mh = parts["입"]; sk = parts.get("피부") or skin_color(rgb, parts["입"])
    lw = _line_w(rgb, [parts["눈"][0][0], parts["눈"][0][1], parts["눈"][0][2], parts["눈"][0][3]])
    base_w = max(mw, 24)
    pad_x, pad_y = int(base_w * .25), int(base_w * .35)
    bw = mw + 2 * pad_x; bh = max(mh, int(base_w * .62)) + 2 * pad_y
    bx, by = mx + mw // 2 - bw // 2, my - pad_y
    H, W = rgb.shape[:2]; bx = max(0, min(W - bw, bx)); by = max(0, min(H - bh, by))
    box = [bx, by, bw, bh]
    pal = _palette(rgb, parts["입"], sk)
    only = None
    if parts.get("입지움") is not None:   # 원래 입 덩어리 + 선 두께만큼만 지움(턱선·옷은 남김)
        import cv2
        k = 2 * lw + 1
        mm = cv2.dilate(parts["입지움"].astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)
        only = mm[by:by + bh, bx:bx + bw]
    blank = erase(rgb, box, sk, only=only)
    # 상자 가장자리를 부드럽게 이어 붙이도록 바깥 4화소는 원그림과 섞음
    feather = np.ones((bh, bw), float); f = 4
    for i in range(f): feather[i, :] = feather[-1 - i, :] = np.minimum(feather[i, :], (i + 1) / (f + 1)); feather[:, i] = feather[:, -1 - i] = np.minimum(feather[:, i], (i + 1) / (f + 1))
    orig = rgb[by:by + bh, bx:bx + bw].astype(float)
    mouths = {}
    for s in SHAPES6:
        lay = Image.fromarray(blank).convert("RGBA")
        m = draw_mouth(s, bw, bh, base_w, pal, lw)
        oy = (my + mh * .35) - (by + bh * .42)   # 원래 입 윗선 근처에 새 입의 위 선이 오게
        lay.alpha_composite(m, (0, int(round(oy))))
        a = np.array(lay).astype(float)
        a[..., :3] = a[..., :3] * feather[..., None] + orig * (1 - feather[..., None]); a[..., 3] = 255
        mouths[s] = Image.fromarray(a.astype(np.uint8), "RGBA")
    eyes = {}
    for k in ("뜸", "반쯤", "감음"):
        eyes[k] = []
    for i, eb in enumerate(parts["눈"]):
        x, y, w, h = eb; crop = rgb[y:y + h, x:x + w].copy()
        esk = skin_color(rgb, eb)
        eyes["뜸"].append(Image.fromarray(crop).convert("RGBA"))
        only = (parts.get("눈지움") or [None, None])[i]
        shut = erase(rgb, eb, esk, thr=50, only=only)
        for k, frac in (("반쯤", .5), ("감음", None)):
            im = Image.fromarray(crop.copy()).convert("RGBA")
            if frac:   # 눈꺼풀이 반쯤 내려옴: 위 속눈썹 띠를 그대로 떠서 아래로 옮기고, 그 위는 눈 지운 그림(피부)
                band = max(lw * 3, int(h * .22)); cut = int(h * frac)
                lash = Image.fromarray(crop[:band]).convert("RGBA")
                lm = (_dist(crop[:band], esk) > 50) & (crop[:band].mean(-1) < 110)   # 띠 안의 어두운 선만
                la = np.array(lash); la[..., 3] = (lm * 255).astype(np.uint8); lash = Image.fromarray(la)
                im = Image.fromarray(np.concatenate([shut[:cut], crop[cut:]], 0)).convert("RGBA")
                im.alpha_composite(lash, (0, max(0, cut - band // 2)))
            else:
                im = Image.fromarray(shut).convert("RGBA"); d = ImageDraw.Draw(im)
                pts = [(w * .1 + w * .8 * t, h * .62 + h * .12 * np.sin(np.pi * t)) for t in np.linspace(0, 1, 20)]   # 아래로 볼록한 감은 눈 선
                d.line(pts, fill=pal["선"], width=lw + 1, joint="curve")
            eyes[k].append(im)
    return {"입상자": box, "입": mouths, "눈": eyes, "팔레트": pal, "선두께": lw}


def check_layers(rgb, L):
    """넘기기 전 검사: 상자 크기·바깥 띠 색 차이·모양끼리 열림 차이."""
    bad = []
    x, y, w, h = L["입상자"]
    if w < 20 or h < 12: bad.append("입 상자가 너무 작음")
    edge = []
    for s, im in L["입"].items():
        a = np.array(im)[..., :3].astype(float); o = rgb[y:y + h, x:x + w].astype(float)
        e = np.concatenate([np.abs(a[:2] - o[:2]).ravel(), np.abs(a[-2:] - o[-2:]).ravel(), np.abs(a[:, :2] - o[:, :2]).ravel(), np.abs(a[:, -2:] - o[:, -2:]).ravel()])
        edge.append(float(e.mean()))
    if max(edge) > 12: bad.append(f"가장자리 이음 차이 큼({max(edge):.1f})")
    dark = {s: float((np.array(im)[..., :3].mean(-1) < 120).mean()) for s, im in L["입"].items()}
    if not dark["D"] > dark["C"] > dark["B"] or not dark["D"] > dark["A"]: bad.append("열림 순서가 안 맞음(D>C>B, D>A)")
    return bad, {"가장자리차": round(max(edge), 2), "어두운비": {k: round(v, 3) for k, v in dark.items()}}


def save(rgb, L, out, name, src):
    os.makedirs(out, exist_ok=True)
    for s, im in L["입"].items(): im.save(os.path.join(out, f"입_{s}.png"))
    # 눈입합성은 눈 상자 하나를 받음 → 두 눈을 감싸는 상자로 합쳐 저장
    xs = [b[0] for b in L["눈상자"]] + [b[0] + b[2] for b in L["눈상자"]]; ys = [b[1] for b in L["눈상자"]] + [b[1] + b[3] for b in L["눈상자"]]
    ub = [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]
    for k, ims in L["눈"].items():
        base = Image.fromarray(rgb[ub[1]:ub[1] + ub[3], ub[0]:ub[0] + ub[2]]).convert("RGBA")
        for b, im in zip(L["눈상자"], ims): base.paste(im, (b[0] - ub[0], b[1] - ub[1]))
        base.save(os.path.join(out, f"눈_{k}.png"))
    x, y, w, h = L["입상자"]; sub = os.path.basename(os.path.normpath(out))
    # 눈입합성.py 는 D:\art_train\눈입\<이름>_설정.json 을 읽고 상대 경로는 그 파일 기준 → 설정은 층 폴더의 한 단계 위에 둠
    cfg = {"그림": os.path.abspath(src), "길이초": 4.0, "씨앗": 7, "성격": "대사", "입칸": 3,
           "눈마스크": {"박스": ub}, "눈층": {k: f"{sub}/눈_{k}.png" for k in L["눈"]},
           "입위치": {"중심": [x + w // 2, y + h // 2], "배율": 1.0}, "입층": {s: f"{sub}/입_{s}.png" for s in SHAPES6},
           "입시간표": f"{sub}/입시간표.json", "_만든도구": "입층만들기.py", "_입상자": L["입상자"], "_눈상자": L["눈상자"],
           "_안내": "입시간표.json 은 입모양시간표.py 결과를 이 자리에 복사(「입」 행이 들어 있음). 길이초는 대사 길이로 고칠 것"}
    p = os.path.join(os.path.dirname(os.path.normpath(out)), f"{name}_설정.json"); json.dump(cfg, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return p


def _font(sz):
    for f in (r"C:\Windows\Fonts\malgun.ttf", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
        if os.path.exists(f): return ImageFont.truetype(f, sz)
    return ImageFont.load_default()


def sheet(rgb, L, dst, title=""):
    """모음판: 원래 얼굴 | 입 6종 | 눈 3종 (한 줄씩), 얼굴 부분 확대."""
    x, y, w, h = L["입상자"]; eb = L["눈상자"]
    fx0 = max(0, min(b[0] for b in eb) - 20); fx1 = max(b[0] + b[2] for b in eb) + 20
    fy0 = max(0, min(b[1] for b in eb) - 20); fy1 = min(rgb.shape[0], y + h + 20)
    def face(m=None, e=None):
        im = Image.fromarray(rgb).convert("RGBA")
        if m: im.paste(L["입"][m], (x, y))
        if e:
            for b, li in zip(eb, L["눈"][e]): im.paste(li, (b[0], b[1]))
        c = im.crop((fx0, fy0, fx1, fy1)).convert("RGB"); s = 260 / c.height
        return c.resize((int(c.width * s), 260), Image.LANCZOS)
    cells = [("원래", face())] + [(f"입 {s}", face(m=s)) for s in SHAPES6] + [(f"눈 {k}", face(e=k)) for k in ("반쯤", "감음")]
    cw = cells[0][1].width; cols = 5; rows = (len(cells) + cols - 1) // cols
    S = Image.new("RGB", (cols * (cw + 10) + 10, rows * 300 + 50), "white"); d = ImageDraw.Draw(S); F = _font(20)
    d.text((10, 10), title, fill=(28, 31, 27), font=F)
    for i, (t, im) in enumerate(cells):
        cx, cy = 10 + (i % cols) * (cw + 10), 45 + (i // cols) * 300
        S.paste(im, (cx, cy)); d.text((cx, cy + 264), t, fill=(28, 31, 27), font=F)
    S.save(dst); return dst


def boxes_from(name):
    p = os.path.join(ART, "눈입", "얼굴표.json")
    try: return (json.load(open(p, encoding="utf-8")) or {}).get(name)
    except Exception: return None


def one(src, out, name, given=None):
    rgb = np.array(Image.open(src).convert("RGB"))
    parts = None
    if given and given.get("입") and given.get("눈"):
        parts = {"입": given["입"], "눈": given["눈"], "피부": skin_color(rgb, given["입"])}; how = "얼굴표"
    else:
        parts = find_parts(rgb); how = "자동"
    if parts and parts.get("입") and parts.get("눈") and how == "자동":   # 믿음 검사: 입 폭이 눈 사이의 12% 미만이면 엉뚱한 조각으로 봄
        e = parts["눈"]; span = (e[1][0] + e[1][2]) - e[0][0]
        if parts["입"][2] < .12 * span or parts["입"][3] < 6: parts["입"] = None
    if not parts or not parts.get("입") or len(parts.get("눈") or []) != 2:
        log(name, "자리 찾기 실패 — 얼굴표.json 에 상자 필요"); return None, ["상자 필요"], {}
    L = make_layers(rgb, parts); L["눈상자"] = parts["눈"]
    bad, num = check_layers(rgb, L); num["찾은법"] = how; num["입원래상자"] = parts["입"]; num["눈상자"] = parts["눈"]
    cfg = save(rgb, L, out, name, src)
    sheet(rgb, L, os.path.join(out, f"{name}_모음판.png"), f"{name} · 입 6종·눈 2종 · 찾은법 {how} · " + ("통과" if not bad else "걸림: " + ", ".join(bad)))
    log(name, how, "통과" if not bad else bad, json.dumps(num, ensure_ascii=False))
    return cfg, bad, num


def _find_src(cut):
    import glob
    for pat in (os.path.join(ART, "결과", "s01L본편3_화그림_평가용", "완성", cut + ".png"), os.path.join(ART, "결과", "*", "완성", cut + ".png")):
        g = sorted(glob.glob(pat), key=os.path.getmtime, reverse=True)
        if g: return g[0]
    return None


def selftest():
    ok = True
    im = Image.new("RGB", (400, 300), (245, 205, 175)); d = ImageDraw.Draw(im)
    for cx in (150, 250):
        d.ellipse([cx - 22, 90, cx + 22, 150], fill=(255, 255, 255), outline=(30, 20, 20), width=3); d.ellipse([cx - 9, 105, cx + 9, 140], fill=(60, 40, 30))
    d.chord([170, 190, 230, 230], 0, 180, fill=(140, 50, 50), outline=(30, 20, 20), width=3)
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "t.png"); im.save(p)
        cfg, bad, num = one(p, td, "시험")
        ok &= bool(cfg) and not bad
        log("자체검사", "통과" if ok else f"실패 {bad} {num}")
    return 0 if ok else 1


def main(a):
    cmd = a[0] if a else "자체검사"
    if cmd == "하나" and len(a) >= 3:
        g = None
        if len(a) >= 6:
            f = lambda s: [int(v) for v in s.split(",")]
            g = {"입": f(a[3]), "눈": [f(a[4]), f(a[5])]}
        cfg, bad, _ = one(a[1], a[2], os.path.splitext(os.path.basename(a[1]))[0], g); return 0 if cfg and not bad else 2
    lk = os.path.join(ART, "기록", "입층만들기.lock")
    if not _lock(lk): log("이미 도는 중 — 끝냄"); return 0
    try:
        if cmd == "자체검사": return selftest()
        if cmd == "첫장" and len(a) >= 2:
            src = _find_src(a[1])
            if not src: log("그림 없음:", a[1]); return 1
            cfg, bad, _ = one(src, os.path.join(ART, "눈입", a[1]), a[1], boxes_from(a[1]))
            return 0 if cfg and not bad else 2
        if cmd == "돌기" and len(a) >= 2:
            j = json.load(open(os.path.join(ART, "점검", f"검수_{a[1]}_컷별.json"), encoding="utf-8"))
            cuts = [k for k, v in j["컷"].items() if v.get("등급") in ("통과", "조정")]
            fails = 0
            for c in cuts:
                src = _find_src(c)
                if not src: continue
                cfg, bad, _ = one(src, os.path.join(ART, "눈입", c), c, boxes_from(c))
                fails = fails + 1 if bad else 0
                if fails >= 3: log("3장 연속 걸림 — 멈춤"); return 2
            return 0
        log("모르는 명령:", a); return 1
    except Exception:
        log("오류:", traceback.format_exc()[-800:]); return 1
    finally:
        _unlock(lk)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
