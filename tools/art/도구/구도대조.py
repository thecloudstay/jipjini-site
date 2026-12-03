# -*- coding: utf-8 -*-
r"""구도대조 — 배경 그림이 입체 배치(결과 json 「배치」 칸의 _셀.png)와 구도가 맞는지 처리 장치로 자동 채점한다.
(2026-12-03 구도자동대조 일꾼. 넘파이·필로우만 — cv2·scipy 없음, 설치 안 함. 3060·그림 서버 안 건드림. 창 없음.)

방법(조사 근거: 기록\SDK작업\구도자동대조\조사.json)
  1) 윤곽 뽑기: 배치 셀 = 색 경계(평칠이라 깨끗함) · 그림 = 흐린 뒤 기울기 상위 몇 % (붓결·질감은 흐림으로 뺌).
  2) 윤곽 겹침(chamfer): 그림 윤곽의 거리변환(넘파이 반복 팽창, 상한 τ)을 만들고, 배치 윤곽 점들이 그 위에서 평균 몇 화소 떨어졌는지.
  3) 정합: 확대 s(0.70~1.45) × 이동(tx,ty 전부)을 FFT 상관으로 한 번에 훑어 가장 잘 맞는 닮은꼴 변환을 찾음
     (ECC·특징점은 평칠 배치 ↔ 채색 그림처럼 모양새가 다른 두 그림에서 잘 안 맞음 — 조사.json).
     → 변환으로 배치 네 변이 그림 어디로 가는지 = 위·아래·좌·우 넓어짐/좁아짐.
  4) 큰 물체: 배치 셀의 큰 색 덩어리(화면 1.5% 이상)마다 그 테두리 중 그림 윤곽이 r 화소 안에 있는 비율(제자리 기준).
     낮으면 「큰 물체 사라짐/바뀜」.
  5) 판정: 문턱은 맞춤.json(기록\SDK작업\구도자동대조\맞춤.json 「문턱」)에서 읽음. 없으면 코드의 기본값.
     맞음 / 조건부(살짝 어긋남·물체 하나 바뀜) / 어긋남.

쓰는 법
  python 구도대조.py <결과폴더>            → <결과폴더>\..\구도대조.json (그림마다 점수·어긋난 자리·판정)
  python 구도대조.py 한장 <그림.png> <배치_셀.png>
  python 구도대조.py 한바퀴               → 결과\ 아래 「배치」 칸 있는 새·바뀐 배경 그림의 폴더만 다시 채점(옮기지·지우지 않음)
                                           자원순찰 감시(코드\도구\자원순찰.py)가 5분마다 부름. 지난 상태: 기록\SDK작업\구도자동대조\감시_상태.json
  python 구도대조.py 감시 [초]            → 혼자 도는 감시(보통은 안 씀 — 자원순찰이 부름)
다른 도구에서: measure(그림, 배치) → dict · judge(수치, 문턱) → (판정, 까닭 목록)
"""
import glob, json, os, sys, time

import numpy as np
from PIL import Image, ImageFilter

ART = os.environ.get("JJ_ART") or r"D:\art_train"
MATCH = os.path.join(ART, "기록", "SDK작업", "구도자동대조", "맞춤.json")

P = {"폭": 256, "높": 192, "τ": 10.0, "r": 4, "그림윤곽비": 0.10, "흐림": 1.6,
     "확대": [round(0.70 + 0.025 * i, 3) for i in range(31)], "덩어리최소": 0.015, "밖벌점": 0.6}

DEFAULT_TH = {  # 맞춤.json 이 없을 때만 씀(2026-12-03 맞춘 값과 같음)
    "따름_어긋남": 0.54, "따름_조건부": 0.60, "개선_믿음": 0.3, "변_어긋남": 0.12, "변_조건부": 0.05, "물체_지지": 0.0,
    "물체_참고지지": 0.12, "물체_최소비": 0.04,
}
DEFAULT_BASE = {"왼쪽": -0.0254, "오른쪽": 0.0411, "위": 0.0052, "아래": 0.0156}  # 큐원 편집 화면 밀림(맞는 그림 42장 중앙값)


# ───────── 기본 연산 ─────────
def _gray(p, wh, blur=0.0):
    im = Image.open(p).convert("RGB").resize(wh, Image.BILINEAR)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(im).astype(np.float32)


def _grad(a):
    g = a.mean(axis=2) if a.ndim == 3 else a
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1, :] = g[2:, :] - g[:-2, :]
    m = np.hypot(gx, gy)
    if a.ndim == 3:  # 색 차도 경계로(밝기가 같은 두 면)
        c = np.abs(np.diff(a, axis=1)).sum(2); d = np.abs(np.diff(a, axis=0)).sum(2)
        cm = np.zeros_like(g); cm[:, 1:] = np.maximum(cm[:, 1:], c); cm[:, :-1] = np.maximum(cm[:, :-1], c)
        cm[1:, :] = np.maximum(cm[1:, :], d); cm[:-1, :] = np.maximum(cm[:-1, :], d)
        m = np.maximum(m, cm / 2.0)
    m[:2, :] = m[-2:, :] = 0; m[:, :2] = m[:, -2:] = 0
    return m


def _dt(mask, tau):
    """참인 화소까지의 거리(근사, 8이웃 반복 팽창, 상한 tau)."""
    INF = float(tau)
    d = np.where(mask, 0.0, INF).astype(np.float32)
    s2 = 1.41421356
    for _ in range(int(tau) + 1):
        p = np.pad(d, 1, constant_values=INF)
        n = np.minimum.reduce([p[1:-1, 1:-1], p[:-2, 1:-1] + 1, p[2:, 1:-1] + 1, p[1:-1, :-2] + 1, p[1:-1, 2:] + 1,
                               p[:-2, :-2] + s2, p[:-2, 2:] + s2, p[2:, :-2] + s2, p[2:, 2:] + s2])
        n = np.minimum(n, INF)
        if np.array_equal(n, d):
            break
        d = n
    return d


def map_edges(cell, wh):
    a = np.asarray(Image.open(cell).convert("RGB").resize(wh, Image.NEAREST)).astype(np.float32)
    e = _grad(a) > 24
    return e, a


def img_edges(img, wh, frac):
    a = _gray(img, wh, P["흐림"])
    m = _grad(a)
    # 가는 선만: 가로·세로 국소 최대(얇게)
    thin = np.zeros_like(m, bool)
    thin[1:-1, 1:-1] = ((m[1:-1, 1:-1] >= m[1:-1, :-2]) & (m[1:-1, 1:-1] >= m[1:-1, 2:])) | \
                       ((m[1:-1, 1:-1] >= m[:-2, 1:-1]) & (m[1:-1, 1:-1] >= m[2:, 1:-1]))
    v = m[thin]
    th = max(float(np.quantile(v, 1 - frac * m.size / max(1, v.size))) if v.size else 1e9, 6.0)
    return thin & (m >= th)


def _corr_all(dtp, tmpl):
    """dtp(H',W') 위에서 tmpl(h,w) 를 모든 자리로 옮겨 Σ tmpl·dt — FFT."""
    H, W = dtp.shape
    F = np.fft.rfft2(dtp)
    T = np.zeros((H, W), np.float32); T[:tmpl.shape[0], :tmpl.shape[1]] = tmpl
    return np.fft.irfft2(F * np.conj(np.fft.rfft2(T)), s=(H, W))


def _segments(a, min_frac):
    """배치 셀의 큰 평칠 덩어리(같은 색 이어진 곳) — 테두리 마스크 목록."""
    H, W = a.shape[:2]
    q = (a // 6).astype(np.int32)
    key = q[..., 0] * 4096 + q[..., 1] * 64 + q[..., 2]
    lab = -np.ones((H, W), np.int32); out = []
    vals, cnt = np.unique(key, return_counts=True)
    for v, c in zip(vals, cnt):
        if c < min_frac * H * W:
            continue
        m = key == v
        # 이어진 조각으로 나눔(4이웃, 넘파이 반복 — 작은 판이라 충분)
        rest = m.copy()
        while rest.any():
            ys, xs = np.nonzero(rest); comp = np.zeros_like(m); comp[ys[0], xs[0]] = True
            while True:
                g = comp.copy()
                g[1:] |= comp[:-1]; g[:-1] |= comp[1:]; g[:, 1:] |= comp[:, :-1]; g[:, :-1] |= comp[:, 1:]
                g &= m
                if g.sum() == comp.sum():
                    break
                comp = g
            rest &= ~comp
            if comp.sum() >= min_frac * H * W:
                er = comp.copy()
                er[1:] &= comp[:-1]; er[:-1] &= comp[1:]; er[:, 1:] &= comp[:, :-1]; er[:, :-1] &= comp[:, 1:]
                bd = comp & ~er
                bd[:1, :] = bd[-1:, :] = False; bd[:, :1] = bd[:, -1:] = False  # 화면 끝은 테두리 아님
                out.append((comp, bd, a[m][0].tolist()))
    return out


def _where(cy, cx, H, W):
    v = "위" if cy < H / 3 else ("아래" if cy > 2 * H / 3 else "가운데")
    h = "왼쪽" if cx < W / 3 else ("오른쪽" if cx > 2 * W / 3 else "가운데")
    return v + "·" + h if v != h else "가운데"


# ───────── 재기 ─────────
def measure(img, cell):
    W, H = P["폭"], P["높"]
    iw, ih = Image.open(img).size; mw, mh = Image.open(cell).size
    me, ma = map_edges(cell, (W, H))
    ie = img_edges(img, (W, H), P["그림윤곽비"])
    tau, r = P["τ"], P["r"]
    out = {"비율어긋남": round(abs(np.log((iw / ih) / (mw / mh))), 4), "배치윤곽비": round(float(me.mean()), 4)}
    if me.mean() < 0.004:
        out["못잼"] = "배치 윤곽이 너무 적음"; return out
    dti = _dt(ie, tau); dtm = _dt(me, tau)
    # 제자리 겹침
    near_m = (dti[me] <= r).mean(); near_i = (dtm[ie] <= r).mean() if ie.any() else 0.0
    out["겹침_배치따름"] = round(float(near_m), 4); out["겹침_그림따름"] = round(float(near_i), 4)
    out["겹침"] = round(float(2 * near_m * near_i / max(1e-6, near_m + near_i)), 4)
    out["거리_제자리"] = round(float(dti[me].mean()), 3)
    # 정합: 배치 윤곽을 s 배 → 모든 이동
    pad = int(0.35 * W)
    dtp = np.pad(dti, pad, constant_values=tau * P["밖벌점"])
    best = None; table = []
    for s in P["확대"]:
        w, h = max(8, int(round(W * s))), max(8, int(round(H * s)))
        t = np.asarray(Image.fromarray(me.astype(np.uint8) * 255).resize((w, h), Image.BILINEAR)) > 64
        n = t.sum()
        if n < 20:
            continue
        C = _corr_all(dtp, t.astype(np.float32)) / n  # C[y0,x0] = 배치 왼위가 dtp 의 (y0,x0)에 올 때 평균거리
        # 배치 가운데가 그림 가운데 ± pad 안에 오도록만
        cy0 = pad + H / 2 - h / 2; cx0 = pad + W / 2 - w / 2
        ys = np.arange(C.shape[0]); xs = np.arange(C.shape[1])
        okY = (np.abs(ys - cy0) <= pad - 1) & (ys + h <= C.shape[0]); okX = (np.abs(xs - cx0) <= pad - 1) & (xs + w <= C.shape[1])
        sub = np.where(okY[:, None] & okX[None, :], C, np.inf)
        k = np.unravel_index(np.argmin(sub), sub.shape)
        v = float(sub[k]); table.append((s, v))
        if best is None or v < best[0]:
            best = (v, s, k[0] - pad, k[1] - pad, w, h)
    v, s, y0, x0, w, h = best
    # 배치 네 변이 그림 좌표 어디로(그림 폭·높이 비)
    L, R, T, B = x0 / W, (x0 + w) / W, y0 / H, (y0 + h) / H
    out.update({"정합_확대": s, "정합_이동x": round((x0 + w / 2 - W / 2) / W, 4), "정합_이동y": round((y0 + h / 2 - H / 2) / H, 4),
                "정합_거리": round(v, 3), "정합_개선": round(float(dti[me].mean()) - v, 3)})
    # 변 어긋남: + = 그 변 쪽이 배치보다 넓게(더 보임), − = 좁게(배치 것이 잘림)
    out["변"] = {"왼쪽": round(L, 4), "오른쪽": round(1 - R, 4), "위": round(T, 4), "아래": round(1 - B, 4)}
    # 확대 곡선의 뾰족함(정합 믿음): 가장 좋은 값과 s=1 값 차
    s1 = [c for ss, c in table if abs(ss - 1.0) < 1e-6]
    out["정합_s1거리"] = round(s1[0], 3) if s1 else None
    # 큰 물체: 제자리 테두리 지지율
    objs = []
    for comp, bd, col in _segments(ma, P["덩어리최소"]):
        if bd.sum() < 30:
            continue
        sup = float((dti[bd] <= r).mean())
        ys, xs = np.nonzero(comp)
        objs.append({"자리": _where(ys.mean(), xs.mean(), H, W), "면적비": round(float(comp.mean()), 4),
                     "테두리지지": round(sup, 3), "색": [int(c) for c in col]})
    objs.sort(key=lambda o: -o["면적비"])
    out["큰물체"] = objs
    return out


def load_th():
    """(문턱, 기준치우침) — 맞춤.json 에서. 없으면 기본값."""
    try:
        d = json.load(open(MATCH, encoding="utf-8"))
        return {**DEFAULT_TH, **d.get("문턱", {})}, {**DEFAULT_BASE, **d.get("기준치우침", {})}
    except Exception:
        return dict(DEFAULT_TH), dict(DEFAULT_BASE)


def judge(m, th=None, base=None):
    """→ (판정, 까닭 목록, 어긋난자리 목록). 판정 = 맞음 / 조건부 / 어긋남 / 모름."""
    if th is None or base is None:
        t0, b0 = load_th(); th = th or t0; base = base or b0
    if m.get("못잼"):
        return "모름", [m["못잼"]], []
    why, where = [], []; bad = warn = 0
    if m.get("비율어긋남", 0) > 0.03:
        why.append("화면 비율이 배치와 다름"); bad += 1
    f = m["겹침_배치따름"]
    if f < th["따름_어긋남"]:
        why.append(f"배치 윤곽 겹침 {f:.0%} — 크게 어긋남"); bad += 1
    elif f < th["따름_조건부"]:
        why.append(f"배치 윤곽 겹침 {f:.0%} — 조금 어긋남"); warn += 1
    trust = m["거리_제자리"] - m["정합_거리"]
    for k, v in m.get("변", {}).items():
        d = v - base.get(k, 0.0)
        if abs(d) >= th["변_조건부"]:
            word = "넓어짐(배치보다 더 보임)" if d > 0 else "좁아짐(배치 것이 잘림)"
            where.append({"자리": k, "어긋남": word, "크기": round(d, 3), "정합믿음": trust >= th["개선_믿음"]})
            if trust >= th["개선_믿음"]:
                why.append(f"{k} {word} {d:+.0%}")
                if abs(d) >= th["변_어긋남"]:
                    bad += 1
                else:
                    warn += 1
    for o in m.get("큰물체", []):
        if o["면적비"] >= th["물체_최소비"] and o["테두리지지"] < th["물체_참고지지"]:
            where.append({"자리": o["자리"], "어긋남": "큰 물체 사라짐/바뀜", "면적비": o["면적비"], "테두리맞음": o["테두리지지"]})
            if o["테두리지지"] < th["물체_지지"]:
                why.append(f"큰 물체 사라짐/바뀜: {o['자리']}"); warn += 1
    if bad:
        return "어긋남", why, where
    if warn:
        return "조건부", why, where
    return "맞음", why or ["배치와 구도 맞음"], where


# ───────── 폴더 ─────────
def _pairs(folder):
    for js in sorted(glob.glob(os.path.join(folder, "**", "*.json"), recursive=True)):
        try:
            d = json.load(open(js, encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(d, dict) or not d.get("배치"):
            continue
        png = js[:-5] + ".png"
        cell = d["배치"].replace("/", "\\")
        if os.path.exists(png) and os.path.exists(cell):
            yield png, cell


def run_folder(folder):
    folder = os.path.abspath(folder)
    th, base = load_th()
    outp = os.path.join(os.path.dirname(folder), "구도대조.json")
    old = {}
    try:
        old = {r["그림"]: r for r in json.load(open(outp, encoding="utf-8")).get("그림들", [])}
    except Exception:
        pass
    rows = []
    for png, cell in _pairs(folder):
        st = os.path.getmtime(png)
        o = old.get(png)
        if o and o.get("그림때") == st and o.get("배치") == cell:
            m = o["수치"]
        else:
            m = measure(png, cell)
        j, why, where = judge(m, th, base)
        rows.append({"그림": png, "배치": cell, "그림때": st, "판정": j, "까닭": why, "어긋난자리": where,
                     "겹침점수": m.get("겹침_배치따름"), "수치": m})
    res = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "결과폴더": folder, "문턱": th, "기준치우침": base,
           "셈": {k: sum(r["판정"] == k for r in rows) for k in ("맞음", "조건부", "어긋남", "모름")}, "그림들": rows}
    tmp = outp + ".tmp"
    json.dump(res, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, outp)
    return outp, res


STATE = os.path.join(ART, "기록", "SDK작업", "구도자동대조", "감시_상태.json")


def once(budget=150):
    r"""감시 한 바퀴: 결과\ 아래 「배치」 칸이 있는 배경 그림(json 짝)이 새로 생기거나 바뀐 폴더만 다시 채점.
    옮기거나 지우지 않음. 자원순찰 감시가 5분마다 부름. 겹쳐 돌지 않게 잠금 파일(10분 지나면 낡은 것으로 봄)."""
    lock = STATE + ".lock"
    if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 600:
        return {"건너뜀": "다른 한 바퀴가 도는 중"}
    open(lock, "w").write(str(os.getpid()))
    try:
        try:
            seen = json.load(open(STATE, encoding="utf-8"))
        except Exception:
            seen = {}
        t0 = time.time(); done = []; dirty = {}
        for js in glob.glob(os.path.join(ART, "결과", "**", "*배경*.json"), recursive=True):
            png = js[:-5] + ".png"
            if not os.path.exists(png):
                continue
            st = os.path.getmtime(png)
            if seen.get(png) != st:
                dirty.setdefault(os.path.dirname(js), []).append((png, st))
        for d, items in sorted(dirty.items()):
            if time.time() - t0 > budget:
                break  # 남은 폴더는 다음 바퀴
            if any(True for _ in _pairs(d)):
                try:
                    outp, res = run_folder(d); done.append({"폴더": d, "셈": res["셈"]})
                except Exception as e:
                    with open(os.path.join(os.path.dirname(STATE), "감시_오류.txt"), "a", encoding="utf-8") as f:
                        f.write(f"{time.strftime('%m-%d %H:%M:%S')} {d} {e!r}" + chr(10))
                    continue
            for png, st in items:
                seen[png] = st
        tmp = STATE + ".tmp"
        json.dump(seen, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(tmp, STATE)
        return {"채점폴더": done, "남은폴더": max(0, len(dirty) - len(done))}
    finally:
        try:
            os.remove(lock)
        except Exception:
            pass


def watch(interval=300):
    while True:
        once(); time.sleep(interval)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__); sys.exit(0)
    if a[0] == "한장":
        m = measure(a[1], a[2]); j = judge(m); print(json.dumps({"판정": j[0], "까닭": j[1], "어긋난자리": j[2], "수치": m}, ensure_ascii=False))
    elif a[0] == "한바퀴":
        print(json.dumps(once(), ensure_ascii=False))
    elif a[0] == "감시":
        watch(int(a[1]) if len(a) > 1 else 300)
    else:
        p, r = run_folder(a[0]); print(p, json.dumps(r["셈"], ensure_ascii=False))
