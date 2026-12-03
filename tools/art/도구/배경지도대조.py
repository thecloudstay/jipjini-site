# -*- coding: utf-8 -*-
r"""배경지도대조 — 배경 층 그림을 「그 컷 자기 3D 지도(셀)」와 견줘, Claude 눈검수가 배경을 떨어뜨린 버릇을 숫자로 잰다.
(2026-12-03 검수기 1단계, SDK 에이전트 B. 그림결함검사.py 는 고치지 않고 옆에 새로 둔다. 모델·그래픽 장치를 쓰지 않음 — 넘파이·필로우만.)

노하우 원천: 결과\큐원_전면\결함_목록.txt(Claude 가 탈락시킨 그림과 까닭) · 기록\이슈대장.md(10·14·15·21·22·29~67).
가장 흔한 탈락 = 지도의 빈 면(민 벽·바닥)에 문·식탁·가구를 지어 넣음 / 구도가 넓어짐 / 붉은 도장 / 지도 덩어리를 칠만 함.

항목(수치 — 모두 「클수록 나쁨」으로 맞춤, 구도_* 만 「작을수록 나쁨」)
  빈면_새면적_<T>     지도에서 결 없는 넓은 면(민 벽·바닥 — 지도 셀이 한 색으로 2% 넘게 이어진 곳) 안에서, 그림 색이 그 면의
                      평면 맞춤(빛 기울기는 허용)에서 T 넘게 벗어난 두께 있는 덩어리의 면적 ÷ 화면. 벽지 무늬·가는 선은 열기(open)로 뺌.
  빈면_최대덩어리_<T> 그 가운데 가장 큰 덩어리 ÷ 화면 — 문·식탁·냉장고 하나를 지어 넣으면 커짐.
  빈면색_새면적·최대덩어리_<T>  같은 것을 밝기를 뺀 색도(색÷밝기)로 — 셀 그림자·햇빛 자국은 빠지고 「다른 색 물건」만 남음.
  빈면_새선밀도       넓은 민 면 안(가장자리 3화소 뺌)의 굵은 경계(흐린 그림 기준) 밀도 — 새 물건의 윤곽선.
  도장_수 · 도장_최대 지도에 붉은 것이 없는 자리의 채도 높은 붉은 작은 덩어리(긴변 1024 기준 화소 12~0.35%, 다부진 꼴, 둘레보다 확 붉음).
                      도장_최대 = 둘레보다 붉은 정도(붉기 차)의 최댓값. 주황·갈색(G−B 큼)은 뺌. 진한 붉은색(이슈 32)도 잡게 붉기 문턱 둘(강·약).
  구도_명암상관       그림과 지도를 32×24 로 줄인 명암의 상관 — 구도가 넓어지거나 바뀌면 낮음.
  구도_윤곽상관       지도 윤곽선 밀도와 그림 경계 밀도(32×24)의 상관.
  구도_윤곽따름       지도 윤곽선 가운데 그림 경계가 4화소(긴변 512) 안에 있는 비율.
  비율어긋남          |log(그림 가로세로비 ÷ 지도 가로세로비)| — 세로 832×1248 캔버스(지도 없이 그림)면 0.69.
  셀그대로비          그림 색이 지도 셀 색과 거의 같고(흐린 뒤 차 < 14) 안쪽 결도 없는(5×5 표준편차 < 1.5) 화면 비 — 덩어리를 칠만 함.
  셀그대로_최대덩어리 그 가운데 가장 큰 한 덩어리 ÷ 화면.
  결거칠기            넓은 민 면 안 3×3 표준편차의 중앙값 — 돌·얼룩 질감(덧칠 탓, 이슈 16).
  사람후보_최대       지도엔 없는 살색 덩어리(가장 큰 것 ÷ 화면) — 배경 층에 사람이 새어 듦(참고).
  (+ 그림결함검사.check_bg 의 뭉갬면적·뭉갬_최대덩어리·엄격선따름·새선비 — 지도를 밑그림으로 넘겨 잰 것, 부른 쪽이 붙임)

판정(문턱은 검수맞추기.py 가 장부로 잡아 검수기\맞추기_결과.json 「문턱」에 적음 — 코드에 박지 않음)
  항목마다 「걸림선」(합격본이 한 장도 안 넘는 값 바깥) · 「통과선」(그 항목이 겨냥한 탈락 분류가 한 장도 안 들어온 값 안쪽).
  하나라도 걸림선을 넘으면 「걸림」, 모든 쓰는 항목이 통과선 안이면 「통과」, 그 밖은 「모름」(Claude 눈검수 몫).

쓰는 법(창 없이 · 한 줄 JSON)
  python 배경지도대조.py 재기 <그림.png> <지도_셀.png> [--윤곽 <_윤곽.png>]
  python 배경지도대조.py 판정 <그림.png> <지도_셀.png> [--윤곽 …] [--문턱 <맞추기_결과.json>]
  python 배경지도대조.py 자체검사
다른 도구에서: measure(그림, 지도, 윤곽) → dict · judge(수치, 문턱) → (판정, 근거 목록) · find_map(그림) → (지도, 윤곽, 가림)
"""
import glob, json, math, os, re, sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ART = os.environ.get("JJ_ART") or r"D:\art_train"
DEFAULT_TH = os.path.join(ART, "검수기", "맞추기_결과.json")

P = {  # 재는 방식의 고정 값(문턱 아님 — 문턱은 맞추기 결과에서 읽음)
    "긴변": 512, "도장_긴변": 1024, "격자": (32, 24),
    "민면_표준편차": 1.5, "민면_최소비": 0.02, "흐림": 5, "열기": 2, "덩어리_최소비": 0.002,
    "빈면_T": (25, 40, 60), "빈면_색T": (8, 14, 22), "새선_문턱": 30,
    "구도_윤곽최소비": 0.004, "구도_명암최소": 6.0,
    "도장_붉기": (50, 30), "도장_R최소": 110, "도장_최소화소": 40, "도장_최대비": 0.004, "도장_다부짐": 0.45, "도장_둘레차": 20, "도장_GB차": 40,
    "셀같음": 14, "셀결없음": 1.5,
}


# ───────── 그림 연산(넘파이) ─────────
def _wh(W, H, n):
    s = min(1.0, float(n) / max(W, H)); return max(8, int(round(W * s))), max(8, int(round(H * s)))


def _rgb(p, wh): return np.asarray(Image.open(p).convert("RGB").resize(wh, Image.BILINEAR)).astype(np.float32)


def _gray(a): return a @ np.array([0.299, 0.587, 0.114], np.float32)


def grow(m, n):
    m = m.copy()
    for _ in range(int(n)):
        g = m.copy(); g[1:, :] |= m[:-1, :]; g[:-1, :] |= m[1:, :]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; m = g
    return m


def shrink(m, n): return ~grow(~m, n)


def box(a, k):
    """k×k 상자 평균(가장자리 복제). a: (H,W) 또는 (H,W,C)."""
    r = k // 2
    pad = [(r + 1, r), (r + 1, r)] + ([(0, 0)] if a.ndim == 3 else [])
    p = np.pad(a.astype(np.float64), pad, mode="edge")
    c = p.cumsum(0).cumsum(1); H, W = a.shape[:2]
    return ((c[k:k + H, k:k + W] - c[0:H, k:k + W] - c[k:k + H, 0:W] + c[0:H, 0:W]) / (k * k)).astype(np.float32)


def lstd(g, k):
    m = box(g, k); m2 = box(g * g, k); return np.sqrt(np.maximum(m2 - m * m, 0))


def edges(g, thr):
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1, :] = g[2:, :] - g[:-2, :]
    return np.hypot(gx, gy) > thr


def label(m):
    m = np.ascontiguousarray(m.astype(bool))
    try:
        import cv2
        n, lab = cv2.connectedComponents(m.astype(np.uint8), connectivity=8); return lab.astype(np.int64), n - 1
    except Exception: pass
    try:
        from scipy import ndimage
        lab, n = ndimage.label(m, structure=np.ones((3, 3), int)); return lab.astype(np.int64), int(n)
    except Exception: pass
    sys.path.insert(0, HERE)
    import 그림결함검사 as K   # 넘파이만으로 나누는 길(읽기만 — 고치지 않음)
    return K.label(m)


def corr(a, b):
    a = a.ravel().astype(np.float64); b = b.ravel().astype(np.float64)
    a = a - a.mean(); b = b - b.mean(); d = math.sqrt(float((a * a).sum() * (b * b).sum()))
    return None if d < 1e-9 else float((a * b).sum() / d)


def pool(a, gw, gh):
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((gw, gh), Image.BOX))


def _r(v, n=4): return None if v is None else round(float(v), n)


# ───────── 지도 찾기 ─────────
def _ap(p):
    if not p: return None
    p = p.replace("/", "\\") if os.name == "nt" else p.replace("\\", "/")
    return p if os.path.isabs(p) else os.path.join(ART, p)


def find_map(png):
    """그림 → (지도 셀, 윤곽, 가림). 그림 옆 기록 json(배치 · 주문.색밑그림 · _컷) → 없으면 None."""
    def load(p):
        try:
            with open(p, encoding="utf-8") as f: return json.load(f)
        except Exception: return {}
    s = load(os.path.splitext(png)[0] + ".json") or {}
    m = s.get("배치") or s.get("3D배경")
    o = s.get("주문") if isinstance(s.get("주문"), dict) else {}
    if not m and isinstance(o.get("색밑그림"), dict): m = o["색밑그림"].get("그림")
    if not m and isinstance(o.get("_컷"), dict):
        g = o["_컷"]; m = os.path.join(g["폴더"], g["각도"] + "_셀.png")
    m = _ap(m)
    if not (m and os.path.exists(m)): return None, None, None
    ol = hole = None
    for a, b in (("_배경_셀.png", "_배경_윤곽.png"), ("_셀.png", "_윤곽.png")):
        if m.endswith(a): ol = m[:-len(a)] + b; break
    if m.endswith("_배경_셀.png"): hole = m[:-len("_배경_셀.png")] + "_배우_가림.png"
    return m, (ol if ol and os.path.exists(ol) else None), (hole if hole and os.path.exists(hole) else None)


# ───────── 재기 ─────────
def _flat_regions(mp, ol):
    """지도에서 결 없는 넓은 면 → 덩어리 번호 목록(면적 큰 것만)."""
    H, W = mp.shape[:2]
    flat = lstd(_gray(mp), 5) < P["민면_표준편차"]
    if ol is not None: flat &= ~grow(ol, 1)
    lab, n = label(flat)
    if n == 0: return lab, [], flat
    area = np.bincount(lab.ravel(), minlength=n + 1); area[0] = 0
    big = [i for i in range(1, n + 1) if area[i] >= P["민면_최소비"] * H * W]
    return lab, big, flat


def _plane_resid(img, m, yy, xx):
    """면 m 안 그림 색을 (x, y, 1) 평면으로 두 번 맞춘 뒤(벗어난 화소 빼고 다시) 남는 차의 크기."""
    X = np.stack([xx[m], yy[m], np.ones(int(m.sum()), np.float32)], 1).astype(np.float64)
    Y = img[m].astype(np.float64); keep = np.ones(len(Y), bool)
    for _ in range(2):
        coef, *_ = np.linalg.lstsq(X[keep], Y[keep], rcond=None)
        res = np.sqrt(((Y - X @ coef) ** 2).sum(1))
        keep = res <= max(8.0, 2.5 * float(np.median(res)))
    out = np.zeros(m.shape, np.float32); out[m] = res; return out


def measure(painted, mapp, outline=None):
    """그림 vs 자기 지도 → {"수치": {...}, "상자": {...}, "메모": [...]}."""
    W0, H0 = Image.open(painted).size; mW, mH = Image.open(mapp).size
    wh = _wh(W0, H0, P["긴변"]); W, H = wh; tot = float(W * H)
    pi = _rgb(painted, wh); mp = _rgb(mapp, wh)                       # 지도는 그림 크기로 맞춤(비율이 다르면 늘어남 — 비율어긋남으로 따로 셈)
    pg = _gray(pi); mg = _gray(mp)
    ol = (np.asarray(Image.open(outline).convert("L").resize(wh, Image.NEAREST)) > 0) if outline and os.path.exists(outline) else edges(mg, 12)
    v, box_, memo = {}, {}, []
    v["비율어긋남"] = abs(math.log((W0 / H0) / (mW / mH)))
    sc = W0 / float(W)

    # 구도
    gw, gh = P["격자"]
    pb = box(pi, 3); pe = edges(_gray(pb), P["새선_문턱"])
    rich = float(ol.mean()) >= P["구도_윤곽최소비"]                     # 지도에 구조가 거의 없으면(민 벽 한 면) 상관은 흔들림 → 못 잼
    v["구도_명암상관"] = corr(pool(pg, gw, gh), pool(mg, gw, gh)) if float(pool(mg, gw, gh).std()) >= P["구도_명암최소"] else None
    v["구도_윤곽상관"] = corr(pool(pe.astype(np.float32), gw, gh), pool(ol.astype(np.float32), gw, gh)) if rich else None
    v["구도_윤곽따름"] = float((ol & grow(pe, 4)).sum()) / float(ol.sum()) if rich else None
    if not rich: memo.append("지도 윤곽이 적음 — 구도 상관 못 잼")

    # 빈면 지어넣음
    lab, big, flat = _flat_regions(mp, ol)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); yy /= H; xx /= W
    pbl = box(pi, P["흐림"])
    bigm = np.isin(lab, big) if big else np.zeros((H, W), bool)
    v["민면비"] = float(bigm.mean())
    if big:
        res = np.zeros((H, W), np.float32)
        for i in big:
            m = lab == i; inner = shrink(m, 2)
            if inner.sum() < 50: continue
            res = np.maximum(res, _plane_resid(pbl, inner, yy, xx))
        inner_all = shrink(bigm, 2)
        # 색 갈래: 밝기를 뺀 색도(색/밝기)로 같은 평면 맞춤 — 셀 그림자·햇빛 자국(밝기만 바뀜)은 빠지고 다른 색 물건만 남음
        lum = pbl.mean(-1, keepdims=True) + 1.0; chrom = pbl / lum * 100.0
        cres = np.zeros((H, W), np.float32)
        for i in big:
            m = lab == i; inner = shrink(m, 2)
            if inner.sum() < 50: continue
            cres = np.maximum(cres, _plane_resid(chrom, inner, yy, xx))
        for T in P["빈면_색T"]:
            new = (cres > T) & inner_all
            new = grow(shrink(new, P["열기"]), P["열기"]) & inner_all
            l2, n2 = label(new); a2 = np.bincount(l2.ravel(), minlength=n2 + 1); a2[0] = 0
            keep = a2 >= P["덩어리_최소비"] * tot
            v[f"빈면색_새면적_{T}"] = float(a2[keep].sum()) / tot
            v[f"빈면색_최대덩어리_{T}"] = float(a2.max()) / tot if n2 and keep.any() else 0.0
            if n2 and keep.any() and T == P["빈면_색T"][1]:
                j = int(np.argmax(a2)); ys, xs = np.nonzero(l2 == j)
                box_["빈면색"] = [int(xs.min() * sc), int(ys.min() * sc), int(xs.max() * sc), int(ys.max() * sc)]
        for T in P["빈면_T"]:
            new = (res > T) & inner_all
            new = grow(shrink(new, P["열기"]), P["열기"]) & inner_all
            l2, n2 = label(new); a2 = np.bincount(l2.ravel(), minlength=n2 + 1); a2[0] = 0
            keep = a2 >= P["덩어리_최소비"] * tot
            v[f"빈면_새면적_{T}"] = float(a2[keep].sum()) / tot
            v[f"빈면_최대덩어리_{T}"] = float(a2.max()) / tot if n2 and keep.any() else 0.0
            if n2 and keep.any() and T == P["빈면_T"][1]:
                j = int(np.argmax(a2)); ys, xs = np.nonzero(l2 == j)
                box_["빈면"] = [int(xs.min() * sc), int(ys.min() * sc), int(xs.max() * sc), int(ys.max() * sc)]
        in3 = shrink(bigm, 3)
        v["빈면_새선밀도"] = float((pe & in3).sum()) / max(1.0, float(in3.sum()))
        v["결거칠기"] = float(np.median(lstd(pg, 3)[in3])) if in3.sum() > 100 else None
    else:
        memo.append("지도에 넓은 민 면 없음 — 빈면 항목 0")
        for T in P["빈면_T"]: v[f"빈면_새면적_{T}"] = 0.0; v[f"빈면_최대덩어리_{T}"] = 0.0
        for T in P["빈면_색T"]: v[f"빈면색_새면적_{T}"] = 0.0; v[f"빈면색_최대덩어리_{T}"] = 0.0
        v["빈면_새선밀도"] = 0.0; v["결거칠기"] = None

    # 덩어리 그대로(셀 색을 칠만 함)
    same = (np.abs(pbl - box(mp, P["흐림"])).max(-1) < P["셀같음"]) & (lstd(pg, 5) < P["셀결없음"])
    same = grow(shrink(same, 1), 1)
    v["셀그대로비"] = float(same.mean())
    obj = same
    l3, n3 = label(obj); a3 = np.bincount(l3.ravel(), minlength=n3 + 1); a3[0] = 0
    v["셀그대로_최대덩어리"] = float(a3.max()) / tot if n3 else 0.0
    if n3 and a3.max() > 0:
        j = int(np.argmax(a3)); ys, xs = np.nonzero(l3 == j)
        box_["셀그대로"] = [int(xs.min() * sc), int(ys.min() * sc), int(xs.max() * sc), int(ys.max() * sc)]

    # 사람 후보(살색 덩어리, 지도엔 없음) — 참고
    R, G, B = pbl[..., 0], pbl[..., 1], pbl[..., 2]
    skin = (R > 150) & (R > G + 12) & (G > B + 8) & (R - B > 35) & (R - B < 120)
    mR, mG, mB = mp[..., 0], mp[..., 1], mp[..., 2]
    mskin = (mR > 150) & (mR > mG + 12) & (mG > mB + 8) & (mR - mB > 35)
    sk = grow(shrink(skin & ~grow(mskin, 3), 2), 2)
    l4, n4 = label(sk); a4 = np.bincount(l4.ravel(), minlength=n4 + 1); a4[0] = 0
    v["사람후보_최대"] = float(a4.max()) / tot if n4 else 0.0

    # 붉은 도장(긴변 1024)
    wh2 = _wh(W0, H0, P["도장_긴변"]); W2, H2 = wh2; tot2 = float(W2 * H2); sc2 = W0 / float(W2)
    q = _rgb(painted, wh2); mq = _rgb(mapp, wh2)
    red = q[..., 0] - np.maximum(q[..., 1], q[..., 2]); mred = mq[..., 0] - np.maximum(mq[..., 1], mq[..., 2])
    near_map_red = grow(mred > 25, 6)
    for name, thr in zip(("강", "약"), P["도장_붉기"]):
        cand = (red > thr) & (q[..., 0] > (P["도장_R최소"] if name == "강" else 80)) & ~near_map_red
        l5, n5 = label(cand); a5 = np.bincount(l5.ravel(), minlength=n5 + 1); a5[0] = 0
        cnt, best, bb = 0, 0.0, None
        ids = [i for i in range(1, n5 + 1) if P["도장_최소화소"] <= a5[i] <= P["도장_최대비"] * tot2]
        if ids:
            objs = _bboxes(l5, ids)
            for i in ids:
                y0, y1, x0, x1 = objs[i]; h, w = y1 - y0 + 1, x1 - x0 + 1
                ys0, ys1, xs0, xs1 = max(0, y0 - 8), min(H2, y1 + 9), max(0, x0 - 8), min(W2, x1 + 9)
                sub = l5[ys0:ys1, xs0:xs1] == i; fill = shrink(grow(sub, 2), 2)
                if fill.sum() / float(h * w) < P["도장_다부짐"] or max(h, w) > 4 * min(h, w): continue
                qq = q[ys0:ys1, xs0:xs1]
                if abs(float((qq[..., 1] - qq[..., 2])[sub].mean())) > P["도장_GB차"]: continue    # 주황·갈색(G≫B) 빼기
                ring = grow(sub, 6) & ~grow(sub, 2)
                rr = red[ys0:ys1, xs0:xs1]
                diff = float(rr[sub].mean() - (rr[ring].mean() if ring.any() else 0))
                if diff < P["도장_둘레차"]: continue
                cnt += 1; s = diff
                if s > best: best, bb = s, [int(x0 * sc2), int(y0 * sc2), int(x1 * sc2), int(y1 * sc2)]
        v[f"도장_수_{name}"] = cnt; v[f"도장_최대_{name}"] = best
        if bb and name == "약": box_["도장"] = bb
    return {"수치": {k: _r(x) for k, x in v.items()}, "상자": box_, "메모": memo, "크기": [W0, H0], "지도크기": [mW, mH]}


def _bboxes(lab, ids):
    out = {}
    try:
        from scipy import ndimage
        sl = ndimage.find_objects(lab)
        for i in ids:
            s = sl[i - 1]; out[i] = (s[0].start, s[0].stop - 1, s[1].start, s[1].stop - 1)
        return out
    except Exception: pass
    ys, xs = np.nonzero(lab)
    L = lab[ys, xs]
    for i in ids:
        k = L == i; out[i] = (int(ys[k].min()), int(ys[k].max()), int(xs[k].min()), int(xs[k].max()))
    return out


def with_check_bg(painted, mapp, outline, hole=None, r=None):
    """그림결함검사.check_bg 의 잴 수 있는 수치를 붙임(지도를 밑그림으로). 그 파일은 읽기만 함."""
    r = r or {"수치": {}, "메모": []}
    try:
        sys.path.insert(0, HERE); import 그림결함검사 as K
        if outline and os.path.exists(outline):
            b = K.check_bg(painted, mapp, outline, hole, None)
            for k in ("뭉갬면적", "뭉갬_최대덩어리", "엄격선따름", "새선비", "구멍_결무늬비", "테두리선비", "테두리_선끊김비"):
                if b["수치"].get(k) is not None: r["수치"]["기존_" + k] = b["수치"][k]
    except SystemExit as e: r["메모"].append(f"check_bg 못 함: {e}")
    except Exception as e: r["메모"].append(f"check_bg 못 함: {type(e).__name__} {e}")
    return r


# ───────── 판정 ─────────
def load_th(p=None):
    try:
        with open(p or DEFAULT_TH, encoding="utf-8") as f: return json.load(f).get("문턱") or {}
    except Exception: return {}


def judge(v, TH):
    """수치 + 문턱 → (판정, 근거). TH[항목] = {"방향": "큰게나쁨"|"작은게나쁨", "걸림선": x|None, "통과선": y|None, "쓰기": 참}."""
    hit, unsure, ok = [], [], []
    used = [k for k, t in TH.items() if t.get("쓰기")]
    if not used: return "모름", ["문턱 없음(검수맞추기 먼저)"]
    for k in used:
        t = TH[k]; x = v.get(k)
        if x is None: unsure.append(f"{k} 못 잼"); continue
        bad_up = t.get("방향") != "작은게나쁨"
        f, p = t.get("걸림선"), t.get("통과선")
        if f is not None and ((x > f) if bad_up else (x < f)):
            hit.append(f"{k} {x} ({'>' if bad_up else '<'} 걸림선 {f}, 겨냥 {t.get('겨냥')})"); continue
        if p is not None and ((x < p) if bad_up else (x > p)): ok.append(k); continue
        unsure.append(f"{k} {x} (통과선 {p} · 걸림선 {f} 사이)")
    if hit: return "걸림", hit
    if not unsure: return "통과", [f"쓰는 항목 {len(ok)}개 모두 통과선 안"]
    return "모름", unsure


# ───────── 자체검사(가짜 그림) ─────────
def selftest():
    import tempfile, shutil
    d = tempfile.mkdtemp(prefix="지도대조_"); bad = []

    def must(c, m): print(("통과 " if c else "실패 ") + m); c or bad.append(m)
    W, H = 576, 432; rng = np.random.default_rng(1)
    mp = np.zeros((H, W, 3), np.uint8); mp[:] = (225, 215, 180); mp[330:] = (170, 150, 110)          # 민 벽 + 바닥
    mp[200:330, 60:200] = (120, 90, 60)                                                                # 서랍장 덩어리
    ol = np.zeros((H, W), bool); ol[330, :] = True; ol[200, 60:200] = ol[329, 60:200] = True; ol[200:330, 60] = ol[200:330, 199] = True
    M = os.path.join(d, "곳_컷k1_셀.png"); Image.fromarray(mp).save(M); O = os.path.join(d, "곳_컷k1_윤곽.png"); Image.fromarray((ol * 255).astype(np.uint8)).save(O)

    def paint(a):
        a = a.astype(np.float32).copy(); yy = np.linspace(0, 1, H)[:, None, None]; a += 12 * yy           # 빛 기울기
        a[200:330, 60:200] += rng.normal(0, 6, (130, 140, 3)); a[205:215, 70:190] = (60, 45, 30)          # 서랍 결
        return np.clip(a + rng.normal(0, 4, a.shape), 0, 255).astype(np.uint8)   # 종이·붓 결
    good = paint(mp); pg = os.path.join(d, "좋음.png"); Image.fromarray(good).save(pg)
    door = paint(mp); door[60:330, 420:520] = (110, 75, 45); door[190:200, 430:440] = (230, 200, 90); pd = os.path.join(d, "문.png"); Image.fromarray(door).save(pd)
    stamp = paint(mp); stamp[150:162, 300:312] = (200, 40, 40); ps = os.path.join(d, "도장.png"); Image.fromarray(stamp).save(ps)
    wide = paint(mp)[::2, ::2].repeat(2, 0).repeat(2, 1); wide = np.roll(wide, 140, 1); wide[:, :140] = (90, 120, 160); pw = os.path.join(d, "넓음.png"); Image.fromarray(wide).save(pw)
    flat = mp.copy(); pf = os.path.join(d, "칠만.png"); Image.fromarray(flat).save(pf)
    rg, rd, rs, rw, rf = (measure(p, M, O)["수치"] for p in (pg, pd, ps, pw, pf))
    must(rd["빈면_최대덩어리_40"] > 0.05 > rg["빈면_최대덩어리_40"], f"민 벽에 지어 넣은 문 → 빈면 덩어리 큼 ({rg['빈면_최대덩어리_40']} → {rd['빈면_최대덩어리_40']})")
    must(rs["도장_수_강"] >= 1 and rg["도장_수_강"] == 0, f"붉은 도장 → 잡힘 ({rg['도장_수_강']} → {rs['도장_수_강']})")
    must(rw["구도_명암상관"] < rg["구도_명암상관"], f"구도 바뀜 → 상관 낮아짐 ({rg['구도_명암상관']} → {rw['구도_명암상관']})")
    must(rf["셀그대로_최대덩어리"] > rg["셀그대로_최대덩어리"], f"지도 색을 칠만 함 → 셀그대로 큼 ({rg['셀그대로_최대덩어리']} → {rf['셀그대로_최대덩어리']})")
    TH = {"빈면_최대덩어리_40": {"방향": "큰게나쁨", "걸림선": 0.03, "통과선": 0.01, "쓰기": True, "겨냥": "지어넣음"}}
    must(judge(rd, TH)[0] == "걸림" and judge(rg, TH)[0] == "통과" and judge({}, TH)[0] == "모름", "판정 세 갈래(걸림·통과·모름)")
    shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}"); return 1 if bad else 0


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def main(a):
    if not a: print(__doc__); return 2
    if a[0] == "자체검사": return selftest()
    if a[0] in ("재기", "판정") and len(a) >= 3:
        r = measure(a[1], a[2], _arg(a, "--윤곽")); r = with_check_bg(a[1], a[2], _arg(a, "--윤곽"), None, r)
        if a[0] == "판정": r["판정"], r["근거"] = judge(r["수치"], load_th(_arg(a, "--문턱")))
        print(json.dumps(r, ensure_ascii=False)); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
