# -*- coding: utf-8 -*-
r"""그림 결함 검사 — 선따름(같은카메라검사)이 못 잡는 결함을 숫자로 잰다(2026-12-01 기술 감독, 대표 지적: 03-4·03-5·03-6).

모델을 부르지 않는다. 넘파이·필로우만 쓰고, 오픈씨브이(Apache-2.0)나 사이파이(BSD-3)가 깔려 있으면 덩어리 나누기만 그쪽을 빌려 빠르게 한다.
선따름은 「세트 선이 그림에 있나」(재현율)만 보고, 거리 6화소·상위 12% 경계라 뭉갠 덩어리도 통과한다. 이 도구는 그 반대편을 본다.

  배경 층(메움 흔적·뭉갬·선 끊김)
    구멍_결무늬비     가림(인형 자리) 안 경계 밀도 ÷ 가림 둘레 띠의 경계 밀도 — 둘레 색으로 메운 자리가 민짜로 뭉개졌나
    구멍_세트선따름   (뼈대 컷 원지도가 있을 때) 인형 뒤 세트 선이 그 자리 그림에 2~3화소 안으로 있나 — 건물·가로수가 덩어리가 됐나
    테두리선비        가림 윤곽선(±2화소) 위 경계 밀도 ÷ 둘레 띠 경계 밀도(세트 선과 겹치는 곳 뺌) — 인형 모양 자국이 남았나
    테두리_선끊김비   가림 둘레 띠 안 세트 선의 엄격 따름(2화소) ÷ 나머지 화면의 엄격 따름 — 모서리가 뜯겼나
    뭉갬면적·뭉갬_최대덩어리  가림 밖에서 밑그림(셀)엔 결이 있는데 그림은 민짜인 면적(전체 비)과 가장 큰 덩어리
    엄격선따름·새선비 (참고) 2화소 따름 · 세트 선 6화소 밖에 새로 생긴 경계 비율
  배우 층(흰 바탕 또는 투명 바탕)
    인물수            흰 바탕·알파로 몸을 떼어 연결 덩어리를 세고, 인형과 안 겹치는 큰 덩어리를 「더 나온 사람」으로 셈 → 기대 인원보다 많으면 걸림
    밖덩어리_최대비   인형(가림) 윤곽을 여유만큼 넓힌 밖의 새 덩어리 가운데 가장 큰 것 ÷ 인형 면적 — 사이에 낀 작은 형체
    인형채움·윤곽안비 인형 자리를 그림이 채운 비 · 그린 몸 가운데 인형 윤곽 안 비율
    팔채움            (배우A 부위 지도가 있을 때) 인형 오른팔·왼팔 자리를 그림이 덮은 비율의 작은 값 — 팔 모양 어긋남(보조, 본 검사는 DWPose 팔 각)

판정: 항목마다 「통과」 「경계」 「걸림」(합격선 결함.<층>.<항목> = {"통과": x, "걸림": y, "큰게좋음": 참/거짓}).
      하나라도 걸림 → 걸림, 걸림 없이 경계가 있으면 → 경계(눈 검수 요청을 만듦), 나머지 → 통과.
      「못 잼」 항목은 걸림·경계 어느 쪽에도 세지 않는다. 다만 잰 항목이 하나도 없으면(항목 0개이거나 전부 「못 잼」) 통과가 아니라 「경계」(눈 검수).
      파일이 모자라 검사 자체를 못 하면(check_order 의 예외)도 「경계」. 어느 경우에도 「아무것도 못 쟀는데 통과」는 없다.

쓰는 법(창 없이 · 다른 프로그램을 띄우지 않음 · 한 줄 JSON 출력 · 기록 <기록>\그림결함검사.txt · 잠금 <기록>\그림결함검사.lock)
  python 그림결함검사.py 배경 <칠한.png> --폴더 <입체\컷그리기\…> --각도 <컷id_배경> [--원지도 <뼈대시험\…\전체\컷id>]
  python 그림결함검사.py 배우 <그린.png> --폴더 <입체\컷그리기\…> --각도 <컷id_배우> [--기대 2] [--원지도 …]
  python 그림결함검사.py 맞추기 <회차> [--나쁨 k03d-k03e-k03f]   ← 결과\<회차>\완성 전 장을 재서 표(회차_결함표.json·.md)와 문턱 제안을 남김(합격선은 안 고침)
  python 그림결함검사.py 밑그림확인 <뼈대시험\…\전체\컷id>       ← 뼈대 컷 셀이 이미 인형 없는 세트인지(메우기가 필요 없는지) 잰다
  python 그림결함검사.py 자체검사
  미술팀 요청 처리기: {"작업": "실행", "파일": "그림결함검사", "인자": ["맞추기", "s01L_컷그리기1201_223558", "--나쁨", "k03d-k03e-k03f"]}
다른 도구에서 부를 때: check_order(o, png) — 컷그리기요청 주문 한 장(o["_컷"] 의 폴더·각도·층·장소·시간, o["인물"])으로 잰 결과(dict).
눈 검수 요청: eye_request(결과, 묶음) → <기록>\눈검수대기\<id>.json + 비교판 jpg. 답은 그림 옆 <id>_눈검수.json(eye_answer 로 읽음).
인증 키·비밀값은 다루지 않는다. 작가·작품·캐릭터 이름을 쓰지 않는다.
"""
import glob, json, os, sys, tempfile, time

import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FACE_PART = 6
ARM_PARTS = (2, 3)   # set_rig_core.PID 「오른팔」·「왼팔」 — 배우A 의 G 값은 부위 번호 + 1


# ───────────────────────── 공통 ─────────────────────────
def _load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _dump(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True); tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1, default=_num)
    os.replace(tmp, p)


def _num(o):
    if isinstance(o, np.integer): return int(o)
    if isinstance(o, np.floating): return float(o)
    if isinstance(o, np.bool_): return bool(o)
    return str(o)


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def art():
    e = os.environ.get("JJ_ART")
    if e: return e
    return (_load(os.path.join(HERE, "옮길곳.json"), {}) or {}).get("작업폴더") or r"D:\art_train"


def rec_dir():
    r = os.path.join(art(), "기록")
    if os.name != "nt" and "\\" in r: r = os.path.join(tempfile.gettempdir(), "그림결함검사_기록")
    return r


def log(msg):
    try:
        p = os.path.join(rec_dir(), "그림결함검사.txt"); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception: pass


class Lock:
    STALE = 1800

    def __init__(self): self.p = os.path.join(rec_dir(), "그림결함검사.lock")

    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        if os.path.exists(self.p) and time.time() - os.path.getmtime(self.p) > self.STALE: os.remove(self.p)
        try: fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError: raise SystemExit("이미 도는 중(잠금) — 이번은 건너뜀")
        os.write(fd, str(os.getpid()).encode()); os.close(fd); return self

    def __exit__(self, *e):
        try: os.remove(self.p)
        except OSError: pass


def limits(path=None):
    """합격선.json 의 「결함」 → (설정, 읽은 곳). 없으면 (None, 까닭) — 숫자를 코드에 박지 않는다."""
    for p in ([path] if path else []) + [os.path.join(HERE, "합격선.json"), os.path.join(REPO, "art", "점검", "합격선.json")]:
        d = _load(p) if p else None
        if d and d.get("결함"): return d["결함"], p
    return None, "합격선.json 에 「결함」 항목 없음"


# ───────────────────────── 그림 연산 ─────────────────────────
def _size(W, H, n):
    s = min(1.0, float(n) / max(W, H)); return max(8, int(round(W * s))), max(8, int(round(H * s)))


def _rgb(p, wh): return np.asarray(Image.open(p).convert("RGB").resize(wh, Image.BILINEAR)).astype(np.float32)


def _gray(p, wh): return np.asarray(Image.open(p).convert("L").resize(wh, Image.BILINEAR)).astype(np.float32)


def _mask(p, wh, thr=0): return np.asarray(Image.open(p).convert("L").resize(wh, Image.NEAREST)) > thr


def grow(m, n):
    m = m.copy()
    for _ in range(int(n)):
        g = m.copy(); g[1:, :] |= m[:-1, :]; g[:-1, :] |= m[1:, :]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; m = g
    return m


def shrink(m, n): return ~grow(~m, n)


def edges(g, thr):
    gx = np.zeros_like(g); gy = np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1, :] = g[2:, :] - g[:-2, :]
    return np.hypot(gx, gy) > thr


def local_std(g, k):
    """k×k 상자 안 표준편차(적분 그림)."""
    r = k // 2; p = np.pad(g, r + 1, mode="edge").astype(np.float64)
    def box(a):
        c = a.cumsum(0).cumsum(1); H, W = g.shape
        return (c[k:k + H, k:k + W] - c[0:H, k:k + W] - c[k:k + H, 0:W] + c[0:H, 0:W]) / (k * k)
    m = box(p); m2 = box(p * p)
    return np.sqrt(np.maximum(m2 - m * m, 0)).astype(np.float32)


def label(m):
    """연결 덩어리 번호(8이웃). 오픈씨브이 → 사이파이 → 넘파이(이웃 최솟값 + 건너뛰기) 차례로."""
    m = np.ascontiguousarray(m.astype(bool))
    try:
        import cv2
        n, lab = cv2.connectedComponents(m.astype(np.uint8), connectivity=8); return lab.astype(np.int64), n - 1
    except Exception: pass
    try:
        from scipy import ndimage
        lab, n = ndimage.label(m, structure=np.ones((3, 3), int)); return lab.astype(np.int64), int(n)
    except Exception: pass
    H, W = m.shape; big = H * W + 1
    idx = np.arange(1, H * W + 1, dtype=np.int64).reshape(H, W); lab = np.where(m, idx, 0)
    for _ in range(H * W):
        l2 = np.where(m, lab, big); n = l2.copy()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            ys = slice(max(dy, 0), H + min(dy, 0)); yd = slice(max(-dy, 0), H + min(-dy, 0))
            xs = slice(max(dx, 0), W + min(dx, 0)); xd = slice(max(-dx, 0), W + min(-dx, 0))
            n[ys, xs] = np.minimum(n[ys, xs], l2[yd, xd])
        n = np.where(m, n, 0); flat = n.ravel()
        for _j in range(4): n = np.where(m, flat[np.maximum(n, 1) - 1], 0); flat = n.ravel()   # 건너뛰기(번호가 가리키는 화소의 번호)
        if np.array_equal(n, lab): break
        lab = n
    u, inv = np.unique(lab, return_inverse=True); inv = inv.reshape(H, W)
    if u[0] == 0: return inv.astype(np.int64), len(u) - 1
    return (inv + 1).astype(np.int64), len(u)


def comp_areas(lab, n): return np.bincount(lab.ravel(), minlength=n + 1)


def fill_holes(m):
    lab, n = label(~m)
    if n == 0: return m
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])).tolist()) - {0}
    keep = np.isin(lab, list(border)) | (lab == 0)
    return m | ~keep


def follow(lines, pe, d):
    """lines 화소 가운데 그림 경계 pe 가 d 화소 안에 있는 비율(None = 선 없음)."""
    n = int(lines.sum())
    return None if n == 0 else float((lines & grow(pe, d)).sum()) / n


def grade(v, th):
    if v is None or th is None: return "못 잼"
    good = th.get("큰게좋음", True); p, f = th.get("통과"), th.get("걸림")
    if good:
        if f is not None and v < f: return "걸림"
        return "통과" if (p is None or v >= p) else "경계"
    if f is not None and v > f: return "걸림"
    return "통과" if (p is None or v <= p) else "경계"


def _finish(r, T):
    r["항목"] = []
    for k, v in r["수치"].items():
        th = T.get(k) if isinstance(T.get(k), dict) else None
        if th is None: continue
        g = grade(v, th); r["항목"].append({"항목": k, "값": v, "판정": g, "통과": th.get("통과"), "걸림": th.get("걸림"), "큰게좋음": th.get("큰게좋음", True)})
    r["걸림"] = [f"{x['항목']} {x['값']}" for x in r["항목"] if x["판정"] == "걸림"]
    r["경계"] = [f"{x['항목']} {x['값']}" for x in r["항목"] if x["판정"] == "경계"]
    if not any(x["판정"] != "못 잼" for x in r["항목"]):   # 2026-12-01 전수 점검: 잰 항목이 0 이거나 전부 못 잼이면 통과가 아님 → 눈 검수
        r["경계"].append(f"잰 항목 없음(못 잼 {sum(1 for x in r['항목'] if x['판정'] == '못 잼')}개) — 숫자로 가를 수 없어 눈 검수")
    r["판정"] = "걸림" if r["걸림"] else ("경계" if r["경계"] else "통과"); r["통과"] = r["판정"] == "통과"
    return r


def _r(v, n=4): return None if v is None else round(float(v), n)


# ───────────────────────── 배경 층 ─────────────────────────
def check_bg(painted, base_cel, outline, hole=None, rig=None, L=None):
    r"""painted: 칠한 배경 층 · base_cel: 그 주문의 색 밑그림(<컷id>_배경_셀.png) · outline: <컷id>_배경_윤곽.png
    hole: 인형 자리(<컷id>_배우_가림.png, 메움 자리 + 1화소) · rig: 뼈대 컷 원지도 접두(…\전체\<컷id>, _윤곽·_셀 을 읽음)."""
    if L is None: L, _ = limits()
    if L is None: raise SystemExit("합격선.json 에 「결함」 없음")
    T = L["배경"]; G = L["공통"]
    W0, H0 = Image.open(painted).size; wh = _size(W0, H0, G["긴변"]); W, H = wh; short = min(W, H)
    g = _gray(painted, wh); b = _gray(base_cel, wh)
    pe = edges(g, G["경계_문턱"]); be = edges(b, G["경계_문턱"])
    sl = _mask(outline, wh)                                   # 배경 층 조건 선(메움 자리는 이미 지워짐)
    M = _mask(hole, wh) if hole and os.path.exists(hole) else np.zeros((H, W), bool)
    rl = _mask(rig + "_윤곽.png", wh) if rig and os.path.exists(rig + "_윤곽.png") else None
    r = {"층": "배경", "그림": painted, "크기": [W0, H0], "잰크기": [W, H], "수치": {}, "메모": []}
    lines = sl | (rl if rl is not None else False)
    # ── 가림(메움) 자리
    if M.mean() > G["가림_최소비"]:
        ringw = max(G["띠_최소"], int(round(short * G["띠_비"])))
        ring = grow(M, ringw) & ~M
        de_in = float(pe[M].mean()); de_ring = float(pe[ring].mean()) if ring.any() else 0.0
        r["수치"]["구멍_결무늬비"] = _r(de_in / de_ring) if de_ring >= G["띠_경계밀도_최소"] else None
        if r["수치"]["구멍_결무늬비"] is None: r["메모"].append(f"둘레 띠 경계 밀도 {round(de_ring, 4)} 가 낮아 결무늬비 못 잼(민짜 벽·하늘 둘레)")
        if rl is not None:
            r["수치"]["구멍_세트선따름"] = _r(follow(rl & shrink(M, 1), pe, G["엄격_거리"] + 1))
        cont = grow(M, 2) & ~shrink(M, 2)
        cont_free = cont & ~grow(lines, G["엄격_거리"] + 1)
        r["수치"]["테두리선비"] = _r(float(pe[cont_free].mean()) / de_ring) if (cont_free.sum() > 20 and de_ring >= G["띠_경계밀도_최소"]) else None
        rest = ~grow(M, ringw)
        fr = follow(sl & ring, pe, G["엄격_거리"]); fo = follow(sl & rest, pe, G["엄격_거리"])
        r["수치"]["테두리_선끊김비"] = _r(fr / fo) if (fr is not None and fo and (sl & ring).sum() > 20) else None
        r["가림비"] = _r(M.mean())
    else:
        r["메모"].append("가림(메움) 자리 없음 — 세트만 찍은 밑그림이거나 인형이 안 보임")
        ring = np.zeros_like(M); ringw = 0
    # ── 가림 밖 뭉갬(밑그림엔 결이 있는데 그림은 민짜)
    k = G["결_창"]; ps = local_std(g, k); bs = local_std(b, k)
    outside = ~grow(M, 2)
    lost = (ps < G["민짜_표준편차"]) & (bs > G["밑결_표준편차"]) & outside
    lost = shrink(grow(lost, 1), 1)
    r["수치"]["뭉갬면적"] = _r(lost.mean())
    lab, n = label(lost); a = comp_areas(lab, n)
    r["수치"]["뭉갬_최대덩어리"] = _r((a[1:].max() if n else 0) / float(W * H))
    if n:
        i = int(np.argmax(a[1:])) + 1; ys, xs = np.nonzero(lab == i)
        s = W0 / float(W); r["뭉갬_상자"] = [int(xs.min() * s), int(ys.min() * s), int(xs.max() * s), int(ys.max() * s)]
    # ── 참고: 엄격 선따름 · 새 선
    r["수치"]["엄격선따름"] = _r(follow(sl & ~M, pe, G["엄격_거리"]))
    far = pe & ~grow(lines | be, G["새선_거리"]) & ~M
    r["수치"]["새선비"] = _r(far.sum() / max(1.0, float((pe & ~M).sum())))
    if M.any() and rl is None: r["메모"].append("뼈대 컷 원지도(_윤곽) 못 찾음 — 구멍_세트선따름 못 잼")
    return _finish(r, T)


# ───────────────────────── 배우 층 ─────────────────────────
def body_mask(p, wh, G):
    im = Image.open(p)
    if im.mode in ("RGBA", "LA") or "transparency" in im.info:
        a = np.asarray(im.convert("RGBA").resize(wh, Image.BILINEAR))[..., 3]
        if a.min() < 250: return a > 16, "알파"
    rgb = _rgb(p, wh); m = (255.0 - rgb.min(-1)) > G["흰바탕_차"]
    return m, "흰 바탕"


def check_actor(painted, doll, expect=None, actorA=None, L=None, keep=None):
    r"""painted: 배우 층(흰 바탕 원본 또는 투명 층) · doll: 인형 자리(<컷id>_배우_가림.png = 보이는 인형 + 4화소)
    expect: 기대 인원 — 차례: 콘티·주문 인원(부른 쪽이 줌) → 배우A 사람 수 → 가림 덩어리 수(마지막, 고침 2026-12-02)
    actorA: 뼈대 컷 <컷id>_배우A.png(R = 사람+1, G = 부위+1) · keep: 이 층의 사람 R 값 목록(콘티 밖·먼 인형은 배우A 에서 지우고 셈).
    03-6: 콘티 밖 broker 인형이 가림·배우A 에 남아 세 번째 형체가 「인형 안」으로 통과했다 — keep 으로 배우A 를 거르고, 그림이 덮은 인형 수가 기대보다 많으면 걸림."""
    if L is None: L, _ = limits()
    if L is None: raise SystemExit("합격선.json 에 「결함」 없음")
    T = L["배우"]; G = L["공통"]
    W0, H0 = Image.open(painted).size; wh = _size(W0, H0, G["긴변"]); W, H = wh; short = min(W, H)
    fg, how = body_mask(painted, wh, G)
    fg = grow(shrink(fg, 1), 1)                                 # 점 소음 빼기
    fg = fill_holes(shrink(grow(fg, G["닫기"]), G["닫기"]))      # 흰 옷·눈 흰자 구멍 메움
    D = _mask(doll, wh) if doll and os.path.exists(doll) else None
    A = np.asarray(Image.open(actorA).convert("RGB").resize(wh, Image.NEAREST)).astype(int) if actorA and os.path.exists(actorA) else None
    if A is not None and keep is not None:
        A = A.copy(); A[~np.isin(A[..., 0], list(keep))] = 0
        if D is not None: D = D & grow(A[..., 0] >= 1, 6)   # 옛 가림(콘티 밖 인형이 섞인 것)도 이 층 사람 자리로만 좁힘
    if D is None and A is not None: D = grow(A[..., 0] >= 1, 4)
    r = {"층": "배우", "그림": painted, "몸떼기": how, "크기": [W0, H0], "잰크기": [W, H], "수치": {}, "메모": []}
    if D is None or not D.any():
        r["메모"].append("인형 자리(가림) 없음 — 인물수만 어림"); D = np.zeros((H, W), bool)
    vis = shrink(D, 4) if D.any() else D
    src = "콘티·주문" if expect is not None else None
    if expect is None and A is not None: expect = len([v for v in np.unique(A[..., 0]) if v >= 1]); src = "배우A 사람 수"
    if expect is None and D.any():
        dl, dn = label(D); da = comp_areas(dl, dn); expect = int((da[1:] >= 0.1 * da[1:].max()).sum()) if dn else 0; src = "가림 덩어리 수(마지막 수단)"
    r["기대인원"] = expect; r["기대출처"] = src
    if src and src != "콘티·주문": r["메모"].append(f"기대 인원을 {src}로 잡음 — 주문에 「인원」·「인물」이 없음")
    lab, n = label(fg); area = comp_areas(lab, n); tot = float(W * H)
    dollA = float(max(1, vis.sum()))
    sig = [i for i in range(1, n + 1) if area[i] >= max(G["덩어리_최소비"] * tot, T["사람_최소비"] * dollA / max(1, expect or 1))]
    margin = max(G["띠_최소"], int(round(short * T["인형_여유비"])))
    Dm = grow(D, margin) if D.any() else D
    extra, boxes, extra_ids = 0, [], set()
    for i in sig:
        c = lab == i; inside = float((c & Dm).sum()) / area[i] if D.any() else 1.0
        if inside < T["겹침_사람인정"]:
            extra += 1; extra_ids.add(i); ys, xs = np.nonzero(c); s = W0 / float(W); boxes.append([int(xs.min() * s), int(ys.min() * s), int(xs.max() * s), int(ys.max() * s)])
    matched = expect or 0
    if A is not None:   # 사람마다 그림 덩어리가 덮었나(두 사람이 한 덩어리로 붙어도 됨)
        matched = sum(1 for v in np.unique(A[..., 0]) if v >= 1 and (fg & (A[..., 0] == v)).sum() >= 0.3 * max(1, (A[..., 0] == v).sum()))
    if D.any():
        out = grow(shrink(fg & ~Dm, 2), 2) & fg & ~Dm          # 윤곽을 따라 붙은 얇은 띠(머리칼·옷자락)는 빼고 두께 있는 덩어리만
        ol, on = label(out); oa = comp_areas(ol, on)
        big = [i for i in range(1, on + 1) if oa[i] >= T["밖_최소비"] * dollA]
        person = dollA / max(1, expect or 1)
        for i in big:   # 인형 밖으로 사람 몫의 일정 비율 넘게 나온 덩어리 = 더 나온 형체(위에서 이미 센 덩어리의 일부면 빼고)
            if oa[i] >= T["사람_최소비"] * person:
                owner = np.bincount(lab[ol == i]).argmax()
                if owner in extra_ids: continue
                extra += 1; ys, xs = np.nonzero(ol == i); s = W0 / float(W); boxes.append([int(xs.min() * s), int(ys.min() * s), int(xs.max() * s), int(ys.max() * s)])
        r["수치"]["밖덩어리_최대비"] = _r((max(oa[i] for i in big) if big else 0) / dollA)
        r["밖덩어리수"] = len(big)
        if big:
            i = max(big, key=lambda j: oa[j]); ys, xs = np.nonzero(ol == i); s = W0 / float(W)
            r["밖_상자"] = [int(xs.min() * s), int(ys.min() * s), int(xs.max() * s), int(ys.max() * s)]
        r["수치"]["인형채움"] = _r((fg & vis).sum() / dollA)
        r["수치"]["윤곽안비"] = _r((fg & Dm).sum() / max(1.0, float(fg.sum())))
    if A is not None:
        arm = []
        for pn in [v for v in np.unique(A[..., 0]) if v >= 1]:
            for part in ARM_PARTS:
                am = (A[..., 0] == pn) & (A[..., 1] == part + 1)
                if am.sum() >= T["팔_최소화소"]: arm.append(float((grow(fg, 2) & am).sum()) / am.sum())
        r["수치"]["팔채움"] = _r(min(arm)) if arm else None
    else: r["메모"].append("배우A 부위 지도 없음 — 팔채움 못 잼")
    if A is not None and expect is not None and matched > expect:   # 고침 2026-12-02: 그림이 덮은 인형이 기대보다 많음(조건 그림에 콘티 밖 인형이 남은 경우)
        extra += matched - expect; r["메모"].append(f"그림이 덮은 인형 {matched} > 기대 {expect}")
    if D.any() or A is not None: r["수치"]["인물수초과"] = int(extra)
    else: r["수치"]["인물수초과"] = int(max(0, len(sig) - (expect or 1)))   # 인형 자리가 없으면 덩어리 수 − 기대 인원
    r["덩어리수"] = len(sig); r["더나온덩어리"] = extra; r["더나온상자"] = boxes
    r["사람수"] = {"기대": expect, "덮은인형": matched, "더나옴": extra}
    return _finish(r, T)


# ───────────────────────── 컷그리기요청 주문 한 장 ─────────────────────────
def rig_prefix(g, ART=None):
    r"""주문 _컷(장소·시간·각도) → 뼈대 컷 원지도 접두(입체\뼈대시험\<장소>_<시간>\전체\<컷id>). 없으면 None."""
    ART = ART or art(); cid = g["각도"].rsplit("_", 1)[0]
    cands = glob.glob(os.path.join(ART, "입체", "뼈대시험", f"{g.get('장소')}_{g.get('시간')}", "전체", cid + "_윤곽.png"))
    cands += glob.glob(os.path.join(ART, "입체", "뼈대시험", f"{g.get('장소')}_*", "전체", cid + "_윤곽.png"))
    return max(cands, key=os.path.getmtime)[:-len("_윤곽.png")] if cands else None


def check_order(o, png, ART=None, L=None):
    """컷그리기요청 주문 한 장 → 결과 dict(판정·걸림·경계·수치). 검사 자체를 못 하면(파일 모자람 등 예외) 판정 「경계」.
    잰 항목이 하나도 없을 때도 _finish 가 「경계」로 둔다(머리말 판정 규칙과 같음). 합격선에 「결함」이 없으면 SystemExit — 부른 쪽이 보류."""
    ART = ART or art(); g = o["_컷"]; folder = os.path.join(ART, g["폴더"].replace("/", os.sep))
    cid = g["각도"].rsplit("_", 1)[0]; pre = os.path.join(folder, cid); rig = rig_prefix(g, ART)
    try:
        if g["층"] == "배경":
            r = check_bg(png, pre + "_배경_셀.png", pre + "_배경_윤곽.png", pre + "_배우_가림.png", rig, L)
        else:
            exp = o.get("인원") or len(o.get("인물") or []) or None   # 기대 인원 1순위 = 주문 「인원」(콘티 인물 수) → 주문 인물 수
            doll = os.path.join(folder, g["각도"] + "_가림.png")      # 배우 층 = <컷id>_배우_가림 · 먼배우 층 = <컷id>_먼배우_가림
            r = check_actor(png, doll, exp, (rig + "_배우A.png") if rig else None, L, g.get("배우번호"))
    except SystemExit: raise
    except Exception as e:
        r = {"층": g["층"], "그림": png, "수치": {}, "항목": [], "걸림": [], "경계": [f"결함검사 못 함 {type(e).__name__} {e}"], "판정": "경계", "통과": False}
    r.update(id=o.get("id"), 컷=g.get("컷"), 그림번호=g.get("그림"), 원지도=rig)
    return r


# ───────────────────────── 눈 검수(숫자로 못 잡는 것) ─────────────────────────
QUESTIONS = {
    "배경": ["인물이 섰던 자리에 둘레 색으로 메운 듯한 민짜 덩어리나 사람 모양 자국이 보이는가",
             "건물·나무·가구가 형태를 잃고 덩어리로 뭉개진 곳이 있는가",
             "모서리·선이 뜯기거나 중간에 끊긴 곳이 있는가",
             "세트에 없는 새 물건·글자·사람이 생겼는가"],
    "배우": ["기대 인원보다 사람(또는 사람 비슷한 형체·인형·작은 나무 인형)이 더 있는가",
             "팔·손·다리 모양이 꺾이거나 늘어나 어색한 곳이 있는가(몇 번째 사람의 어느 쪽인지)",
             "손가락 수·얼굴 부위 수가 이상한가",
             "두 사람이 서로 녹아 붙거나 몸이 잘린 곳이 있는가"]}
AGENT = {"배경": "ani-inspect", "배우": "ani-inspect"}   # 2026-12-03 검수 9자리를 ani-inspect 하나로 합침


def compare_sheet(r, out, base=None, doll=None, n=768):
    """비교판 한 장(그림 | 밑그림·인형 자리) — 긴변 n 으로 줄여 토큰을 아낌. 걸린 상자는 빨간 네모."""
    a = Image.open(r["그림"]).convert("RGB"); W, H = a.size; s = min(1.0, (n / 2.0) / max(W, H)); wh = (max(1, int(W * s)), max(1, int(H * s)))
    left = a.resize(wh, Image.BILINEAR); d = ImageDraw.Draw(left)
    for k in ("뭉갬_상자", "밖_상자"):
        if r.get(k): d.rectangle([v * s for v in r[k]], outline=(230, 30, 30), width=2)
    for bx in r.get("더나온상자") or []: d.rectangle([v * s for v in bx], outline=(230, 30, 30), width=2)
    right = Image.open(base).convert("RGB").resize(wh, Image.BILINEAR) if base and os.path.exists(base) else Image.new("RGB", wh, (255, 255, 255))
    if doll and os.path.exists(doll):
        m = np.asarray(Image.open(doll).convert("L").resize(wh, Image.NEAREST)) > 0; e = grow(m, 1) & ~m
        ra = np.asarray(right).copy(); ra[e] = (230, 30, 30); right = Image.fromarray(ra)
    sheet = Image.new("RGB", (wh[0] * 2 + 6, wh[1]), (255, 255, 255)); sheet.paste(left, (0, 0)); sheet.paste(right, (wh[0] + 6, 0))
    os.makedirs(os.path.dirname(out), exist_ok=True); sheet.save(out, quality=85); return out


def eye_request(r, batch, base=None, doll=None, folder=None):
    r"""경계 그림만 눈 검수 요원에게 → <기록>\눈검수대기\<id>.json(요청서) + 같은 이름 .jpg(비교판). 요원은 오퍼스 이상."""
    q = folder or os.path.join(rec_dir(), "눈검수대기"); os.makedirs(q, exist_ok=True)
    rid = r.get("id") or os.path.splitext(os.path.basename(r["그림"]))[0]
    cap = int(((limits()[0] or {}).get("눈검수") or {}).get("묶음당_최대", 8))
    mine = [x for x in glob.glob(os.path.join(q, "*.json")) if (_load(x, {}) or {}).get("묶음") == batch and os.path.basename(x) != rid + ".json"]
    if len(mine) >= cap:   # 토큰 아끼기: 묶음당 상한 — 넘으면 요원을 더 부르지 않고 원인부터(감독)
        log(f"눈검수 상한 {cap} 넘음 — {rid} 요청 안 함(묶음 {batch})"); return None
    sheet = compare_sheet(r, os.path.join(q, rid + ".jpg"), base, doll)
    req = {"형식": "눈검수요청 1", "요원": AGENT[r["층"]], "모델": "오퍼스 이상", "묶음": batch, "id": rid, "층": r["층"], "컷": r.get("컷"),
           "그림": r["그림"], "비교판": sheet, "기대인원": r.get("기대인원"),
           "왜": [f"{x['항목']} {x['값']} (통과 {'≥' if x['큰게좋음'] else '≤'} {x['통과']}, 걸림 {'<' if x['큰게좋음'] else '>'} {x['걸림']})" for x in r.get("항목", []) if x["판정"] == "경계"] or r.get("경계"),
           "물음": QUESTIONS[r["층"]],
           "규칙": ["비교판 한 장만 본다(왼쪽 = 그린 그림, 오른쪽 = 밑그림, 빨간 선 = 인형 자리, 빨간 네모 = 숫자가 의심한 자리)",
                  "물음마다 예·아니오, 예이면 자리(왼쪽 그림 기준 화소 상자)를 적는다", "물음 밖 의견·칭찬·설명을 쓰지 않는다", "답은 JSON 한 개"],
           "답자리": os.path.splitext(r["그림"])[0] + "_눈검수.json",
           "답형식": {"판정": "통과 또는 걸림", "결함": [{"물음": 1, "종류": "메움 자국", "상자": [0, 0, 0, 0], "확신": 0.8}], "한줄": "20자 안"},
           "만든때": time.strftime("%Y-%m-%d %H:%M:%S")}
    p = os.path.join(q, rid + ".json"); _dump(p, req); log(f"눈검수 요청 {rid} ({AGENT[r['층']]}) — {', '.join(req['왜'] or [])}"); return p


def eye_answer(png):
    """요원 답(<그림>_눈검수.json) → 「통과」·「걸림」·None(아직)."""
    a = _load(os.path.splitext(png)[0] + "_눈검수.json")
    return a.get("판정") if isinstance(a, dict) and a.get("판정") in ("통과", "걸림") else None


# ───────────────────────── 밑그림 확인(메우기가 필요한가) ─────────────────────────
def base_is_set_only(rig, L=None):
    r"""뼈대 컷 셀(<컷id>_셀.png)의 인형 자리(배우A)가 인형 부위 색(배우B)과 얼마나 같은지 → 같은 비율이 낮으면 셀은 이미 인형 없는 세트.
    set_blender.main 은 색·깊이·식별을 찍은 다음에 doll_passes 에서 인형을 세웠다 지우므로 코드상 셀에는 인형이 없다 — 그것을 그림으로 확인."""
    if L is None: L, _ = limits()
    th = (L or {}).get("공통", {}).get("밑그림_인형색_같음_최대", 0.2)
    A = np.asarray(Image.open(rig + "_배우A.png").convert("RGB")).astype(int); vis = A[..., 0] >= 1
    cel = np.asarray(Image.open(rig + "_셀.png").convert("RGB").resize((A.shape[1], A.shape[0]))).astype(int)
    out = {"원지도": rig, "인형화소": int(vis.sum())}
    if not vis.any(): out.update(판정="인형 없음", 세트만=True); return out
    same = None
    if os.path.exists(rig + "_배우B.png"):
        B = np.asarray(Image.open(rig + "_배우B.png").convert("RGB").resize((A.shape[1], A.shape[0]), Image.NEAREST)).astype(int)
        same = float((np.abs(cel - B).max(-1)[vis] <= 12).mean())
    ring = grow(vis, 6) & ~vis
    jump = float(np.abs(cel[grow(vis, 1) & ~vis].mean(0) - cel[vis].mean(0)).max()) if ring.any() else None
    out.update(인형색같음=_r(same), 경계색차=_r(jump, 1))
    out["세트만"] = bool(same is not None and same <= th)
    out["판정"] = "셀에 인형 없음 — 둘레 색 메우기 불필요(원지도를 그대로 배경 밑그림으로)" if out["세트만"] else "셀에 인형이 찍혀 있을 수 있음 — 세트찍기 컷 카메라 지도가 필요"
    return out


# ───────────────────────── 맞추기(실제 사례로 문턱 잡기) ─────────────────────────
def calibrate(rn, bad=(), ART=None, L=None):
    ART = ART or art(); L = L or limits()[0]; res = []
    orders = []
    for p in sorted(glob.glob(os.path.join(ART, "주문", rn + ".json")) + glob.glob(os.path.join(ART, "주문", rn + "_다시*.json"))):
        d = _load(p, {}) or {}; orders += [(o, os.path.join(ART, "결과", os.path.basename(p)[:-5], "완성", o["id"] + ".png")) for o in (d.get("주문") or []) if "_컷" in o]
    for o, png in orders:
        if not os.path.exists(png): continue
        r = check_order(o, png, ART, L); r["나쁨표시"] = o["_컷"].get("그림") in bad; res.append(r)
    prop = {}
    for layer in ("배경", "배우"):
        rows = [r for r in res if r.get("층") == layer]
        for k in sorted({k for r in rows for k in r.get("수치", {})}):
            th = (L.get(layer) or {}).get(k) or {}; up = th.get("큰게좋음", True)
            gv = [r["수치"][k] for r in rows if not r["나쁨표시"] and r["수치"].get(k) is not None]
            bv = [r["수치"][k] for r in rows if r["나쁨표시"] and r["수치"].get(k) is not None]
            if not gv or not bv: prop[f"{layer}.{k}"] = {"좋은장": gv[:8], "나쁜장": bv, "제안": "표본 모자람"}; continue
            gw, bw = (min(gv), max(bv)) if up else (max(gv), min(bv))   # 좋은 것 중 가장 나쁜 값 · 나쁜 것 중 가장 좋은 값
            sep = (gw > bw) if up else (gw < bw)
            prop[f"{layer}.{k}"] = {"좋은장_최악": gw, "나쁜장_최선": bw, "가름": sep,
                                    "제안": {"통과": _r(gw), "걸림": _r((gw + bw) / 2)} if sep else "이 항목으로는 못 가름(눈 검수 몫)"}
    out = {"회차": rn, "잰날": time.strftime("%Y-%m-%d %H:%M:%S"), "나쁨표시": list(bad), "장수": len(res), "문턱제안": prop,
           "결과": [{k: r.get(k) for k in ("id", "층", "컷", "그림번호", "판정", "수치", "걸림", "경계", "나쁨표시", "메모")} for r in res]}
    base = os.path.join(rec_dir(), "그림결함검사", rn + "_결함표"); _dump(base + ".json", out)
    lines = [f"# {rn} 결함표 ({out['잰날']})", "", f"나쁨 표시 {', '.join(bad) or '-'} · {len(res)}장", "",
             "| 그림 | 층 | 판정 | 나쁨표시 | 걸림·경계 |", "|---|---|---|---|---|"]
    for r in res: lines.append(f"| {r.get('그림번호')} | {r.get('층')} | {r.get('판정')} | {'예' if r['나쁨표시'] else ''} | {'; '.join(r.get('걸림', []) + r.get('경계', [])) or '-'} |")
    lines += ["", "## 문턱 제안(합격선은 고치지 않음 — 감독이 보고 판을 올림)", ""] + [f"- {k}: {json.dumps(v, ensure_ascii=False)}" for k, v in prop.items()]
    with open(base + ".md", "w", encoding="utf-8") as f: f.write("\n".join(lines) + "\n")
    return out, base


# ───────────────────────── 자체검사 ─────────────────────────
def selftest():
    bad = []

    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    L = _load(os.path.join(REPO, "art", "점검", "합격선.json"), {}).get("결함") or _load(os.path.join(HERE, "합격선.json"), {}).get("결함")
    if not L:
        for p in (os.path.join(HERE, "..", "..", "..", "art", "점검", "합격선.json"),):
            L = (_load(p, {}) or {}).get("결함")
    must(bool(L), "합격선.json 에 「결함」 항목 있음")
    if not L: print("시험 실패"); return 1
    d = tempfile.mkdtemp(prefix="결함검사_"); W, H = 512, 384; rng = np.random.default_rng(3)
    t0 = time.time()
    # ── 세트: 건물 여러 채(창문 격자) + 나무 · 인형 자리 가운데
    cel = np.full((H, W, 3), (200, 215, 230), np.uint8); line = np.zeros((H, W), bool)
    for x0 in range(20, W - 60, 90):
        cel[120:330, x0:x0 + 70] = (180, 150, 120); line[120, x0:x0 + 70] = line[329, x0:x0 + 70] = True; line[120:330, x0] = line[120:330, x0 + 69] = True
        for wy in range(135, 320, 22):
            for wx in range(x0 + 8, x0 + 62, 16): cel[wy:wy + 10, wx:wx + 9] = (90, 110, 140); line[wy, wx:wx + 9] = line[wy + 9, wx:wx + 9] = True; line[wy:wy + 10, wx] = line[wy:wy + 10, wx + 8] = True
    line = grow(line, 0); cel[line] = (40, 40, 40); cel[330:] = (150, 150, 145); line[330, :] = True
    vis = np.zeros((H, W), bool); vis[150:360, 200:250] = True; vis[150:360, 290:340] = True     # 두 사람
    A = np.zeros((H, W, 3), np.uint8); A[150:360, 200:250, 0] = 1; A[150:360, 290:340, 0] = 2; A[vis, 1] = 1
    A[200:260, 200:212, 1] = 3; A[200:260, 238:250, 1] = 4; A[200:260, 290:302, 1] = 3; A[200:260, 328:340, 1] = 4
    hole = grow(vis, 3); gm = grow(vis, 4)
    rig = os.path.join(d, "전체", "곳_컷k1"); os.makedirs(os.path.dirname(rig))
    Image.fromarray(cel).save(rig + "_셀.png"); Image.fromarray((line * 255).astype(np.uint8)).save(rig + "_윤곽.png"); Image.fromarray(A).save(rig + "_배우A.png")
    B = np.zeros((H, W, 3), np.uint8); B[vis] = (255, 0, 255); Image.fromarray(B).save(rig + "_배우B.png")
    # 메운 밑그림(컷그리기요청.fill_holes 와 같은 뜻: 둘레 평균 색) · 조건 선은 메움 자리 + 2 지움
    filled = cel.copy(); filled[hole] = cel[grow(hole, 8) & ~hole].mean(0).astype(np.uint8)
    cf = os.path.join(d, "판"); os.makedirs(cf); pre = os.path.join(cf, "곳_컷k1")
    Image.fromarray(filled).save(pre + "_배경_셀.png"); ol = line.copy(); ol[grow(hole, 2)] = False
    Image.fromarray((ol * 255).astype(np.uint8)).save(pre + "_배경_윤곽.png"); Image.fromarray((gm * 255).astype(np.uint8)).save(pre + "_배우_가림.png")

    def noisy(a, s=3.0): return np.clip(a.astype(np.float32) + rng.normal(0, s, a.shape), 0, 255).astype(np.uint8)
    good = os.path.join(d, "좋은배경.png"); Image.fromarray(noisy(cel)).save(good)                     # 인형 뒤 세트를 제대로 그림
    smear = os.path.join(d, "메운배경.png"); sm = noisy(filled)                                         # 메운 자리 그대로 + 오른쪽 건물 뭉갬
    sm[120:330, 380:450] = (178, 150, 122); Image.fromarray(sm).save(smear)
    rg = check_bg(good, pre + "_배경_셀.png", pre + "_배경_윤곽.png", pre + "_배우_가림.png", rig, L)
    rs = check_bg(smear, pre + "_배경_셀.png", pre + "_배경_윤곽.png", pre + "_배우_가림.png", rig, L)
    must(rg["판정"] == "통과", f"제대로 그린 배경 → 통과 ({rg['판정']} {rg['걸림'] + rg['경계']} {rg['수치']})")
    must(rs["판정"] == "걸림" and any(x.startswith("구멍_") for x in rs["걸림"]), f"메운 자리 민짜 → 걸림 ({rs['걸림']})")
    must(any(x.startswith("뭉갬") for x in rs["걸림"] + rs["경계"]), f"오른쪽 건물 뭉갬 → 뭉갬 항목 잡힘 ({rs['수치'].get('뭉갬면적')} · {rs['수치'].get('뭉갬_최대덩어리')})")
    # 선따름(같은카메라검사)은 같은 그림을 통과시킴 — 구멍 재현
    try:
        sys.path.insert(0, HERE); import 같은카메라검사 as C
        Image.fromarray((ol * 255).astype(np.uint8)).save(os.path.join(cf, "곳_컷k1_배경_윤곽.png"))
        b = C.background(cf, "곳_컷k1_배경", smear, 6, 0.7)
        must(b["통과"], f"재현: 같은카메라검사 선따름은 메운 그림도 통과 ({b['세트선따름']}) — 이 도구가 필요한 까닭")
    except ImportError: print("참고 같은카메라검사 없음 — 재현 건너뜀")
    # ── 배우 층: 흰 바탕 두 사람 / 사이에 작은 세 번째 형체 / 팔이 딴 데로
    def actor(extra=False, arm=False):
        a = np.full((H, W, 3), 255, np.uint8)
        for x0 in (202, 292):
            a[155:355, x0:x0 + 46] = (230, 180, 150); a[150:175, x0 + 8:x0 + 38] = (60, 40, 30)
        if arm: a[200:262, 290:302] = 255; a[200:212, 250:290] = (230, 180, 150)
        if extra: a[290:345, 262:282] = (140, 100, 60); a[280:292, 266:278] = (120, 90, 50)
        return a
    pa, pb, pc = (os.path.join(d, n) for n in ("배우_좋음.png", "배우_셋째.png", "배우_팔.png"))
    Image.fromarray(actor()).save(pa); Image.fromarray(actor(extra=True)).save(pb); Image.fromarray(actor(arm=True)).save(pc)
    ra = check_actor(pa, pre + "_배우_가림.png", 2, rig + "_배우A.png", L)
    rb = check_actor(pb, pre + "_배우_가림.png", 2, rig + "_배우A.png", L)
    rc = check_actor(pc, pre + "_배우_가림.png", 2, rig + "_배우A.png", L)
    must(ra["판정"] == "통과", f"두 사람 바르게 → 통과 ({ra['판정']} {ra['걸림'] + ra['경계']} {ra['수치']})")
    must(rb["판정"] == "걸림" and rb["사람수"]["더나옴"] >= 1, f"사이에 작은 형체 → 걸림 ({rb['걸림']} · 사람수 {rb['사람수']})")
    must(rc["판정"] in ("걸림", "경계") and rc["수치"].get("팔채움") is not None and rc["수치"]["팔채움"] < 0.7, f"팔이 인형 팔 자리를 벗어남 → 잡힘 ({rc['판정']} 팔채움 {rc['수치'].get('팔채움')})")
    # 03-6 재현(2026-12-02): 조건 그림에 콘티 밖 인형(사이 먼 곳 작은 인형, R=4)이 남고 그림도 그 자리에 형체를 그림
    A6 = A.copy(); A6[285:350, 262:282, 0] = 4; A6[285:350, 262:282, 1] = 1; rig6 = rig + "6"; Image.fromarray(A6).save(rig6 + "_배우A.png")
    g6 = pre + "6_배우_가림.png"; Image.fromarray((grow(A6[..., 0] >= 1, 4) * 255).astype(np.uint8)).save(g6)
    r_old = check_actor(pb, g6, 2, rig6 + "_배우A.png", L)              # 예전: 기대 2 를 줘도 형체가 인형(가림) 안이라 더나옴 0 → 덮은인형 3 으로 잡혀야 함
    r_keep = check_actor(pb, g6, 2, rig6 + "_배우A.png", L, keep=[1, 2])  # 주문의 배우번호로 거르면 형체가 인형 밖
    r_none = check_actor(pb, g6, None, rig6 + "_배우A.png", L)           # 기대를 안 주면 배우A 사람 수(3) — 출처를 남김
    must(r_old["판정"] == "걸림" and r_old["사람수"]["덮은인형"] == 3, f"03-6 재현: 콘티 밖 인형 자리에 그린 형체 → 덮은인형 3 > 기대 2 로 걸림 ({r_old['걸림']} {r_old['사람수']})")
    must(r_keep["판정"] == "걸림" and r_keep["사람수"]["더나옴"] >= 1, f"03-6 재현: 배우번호로 거르면 형체가 인형 밖 → 걸림 ({r_keep['걸림']} {r_keep['사람수']})")
    must(r_none["기대인원"] == 3 and r_none["기대출처"] == "배우A 사람 수" and any("기대 인원을" in m for m in r_none["메모"]), f"기대 인원 차례: 주문이 없을 때만 배우A·가림 — 출처 메모 ({r_none['기대출처']})")
    ra2 = check_actor(pa, g6, 2, rig6 + "_배우A.png", L, keep=[1, 2])
    must(ra2["판정"] == "통과", f"03-6 바른 그림(두 사람만)은 거른 뒤에도 통과 ({ra2['판정']} {ra2['걸림'] + ra2['경계']})")
    ta = Image.fromarray(actor(extra=True)).convert("RGBA"); arr = np.asarray(ta).copy(); arr[..., 3] = np.where((255 - arr[..., :3].min(-1)) > 20, 255, 0); pt = os.path.join(d, "배우_투명.png")
    Image.fromarray(arr).save(pt); rt = check_actor(pt, pre + "_배우_가림.png", 2, None, L)
    must(rt["몸떼기"] == "알파" and rt["판정"] == "걸림", f"투명 층도 알파로 떼서 같은 결함 잡음 ({rt['몸떼기']} {rt['걸림']})")
    # ── 판정 등급 · 눈 검수 요청
    must(_finish({"수치": {}}, L["배경"])["판정"] == "경계" and _finish({"수치": {"구멍_결무늬비": None, "뭉갬면적": None}}, L["배경"])["판정"] == "경계",
         "잰 항목이 0 이거나 전부 못 잼이면 통과가 아니라 경계(눈 검수)")
    must(_finish({"수치": {"구멍_결무늬비": None, "뭉갬면적": 0.01}}, L["배경"])["판정"] == "통과", "못 잼이 섞여도 잰 항목이 통과면 통과")
    must(grade(0.3, {"통과": 0.5, "걸림": 0.25}) == "경계" and grade(0.2, {"통과": 0.5, "걸림": 0.25}) == "걸림" and grade(0.04, {"통과": 0.03, "걸림": 0.07, "큰게좋음": False}) == "경계", "통과·경계·걸림 세 단계")
    rq = eye_request(dict(rs, id="시험-배경", 판정="경계"), "시험묶음", pre + "_배경_셀.png", pre + "_배우_가림.png", os.path.join(d, "눈검수대기"))
    j = _load(rq, {}); must(j.get("요원") == "ani-inspect" and j.get("모델") == "오퍼스 이상" and os.path.exists(j.get("비교판", "")) and Image.open(j["비교판"]).size[0] <= 774, f"눈 검수 요청서 + 비교판(긴변 768 안) ({os.path.basename(rq)})")
    must(eye_answer(smear) is None, "답이 없으면 None(기다림)")
    _dump(os.path.splitext(smear)[0] + "_눈검수.json", {"판정": "걸림", "결함": []}); must(eye_answer(smear) == "걸림", "답 파일 읽기")
    # ── 밑그림 확인: 셀에 인형 없음
    bo = base_is_set_only(rig, L); must(bo["세트만"], f"인형 없는 셀 → 메우기 불필요 판정 ({bo['인형색같음']})")
    cel2 = cel.copy(); cel2[vis] = (255, 0, 255); rig2 = os.path.join(d, "전체", "곳_컷k2"); Image.fromarray(cel2).save(rig2 + "_셀.png")
    Image.fromarray(A).save(rig2 + "_배우A.png"); Image.fromarray(B).save(rig2 + "_배우B.png")
    must(not base_is_set_only(rig2, L)["세트만"], "인형 색이 찍힌 셀 → 세트 지도 필요 판정")
    # ── 덩어리 나누기(넘파이 길)
    m = np.zeros((60, 80), bool); m[5:20, 5:30] = True; m[30:55, 40:42] = True; m[30, 40:79] = True; m[50:58, 2:6] = True
    lab, n = label(m); must(n == 3, f"덩어리 나누기 3개 ({n})")
    sec = round(time.time() - t0, 1); must(sec < 60, f"전체 시험 {sec}초(모델 없이 빠르게)")
    import shutil; shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}: {bad}"); return 1 if bad else 0


# ───────────────────────── 명령 ─────────────────────────
def main(a):
    if not a: print(__doc__); return 2
    c = a[0]
    if c == "자체검사": return selftest()
    if c not in ("배경", "배우", "맞추기", "밑그림확인") or len(a) < 2: print(__doc__); return 2
    with Lock():
        L, src = limits(_arg(a, "--합격선"))
        if L is None: print(src); log(src); return 2
        if c == "맞추기":
            bad = tuple(x for x in str(_arg(a, "--나쁨", "")).replace(",", "-").split("-") if x)
            out, base = calibrate(a[1], bad, L=L)
            line = f"맞추기 {a[1]}: {out['장수']}장 · 걸림 {sum(1 for r in out['결과'] if r['판정'] == '걸림')} · 경계 {sum(1 for r in out['결과'] if r['판정'] == '경계')} → {base}.md"
            print(line); log(line); return 0
        if c == "밑그림확인":
            r = base_is_set_only(a[1], L); print(json.dumps(r, ensure_ascii=False, default=_num)); log(f"밑그림확인 {a[1]} {r.get('판정')}"); return 0
        folder, ang = _arg(a, "--폴더"), _arg(a, "--각도"); rig = _arg(a, "--원지도")
        if not (folder and ang): print("--폴더 · --각도 가 필요"); return 2
        pre = os.path.join(folder, ang.rsplit("_", 1)[0])
        if c == "배경": r = check_bg(a[1], pre + "_배경_셀.png", pre + "_배경_윤곽.png", pre + "_배우_가림.png", rig, L)
        else:
            e = _arg(a, "--기대"); r = check_actor(a[1], pre + "_배우_가림.png", int(e) if e else None, (rig + "_배우A.png") if rig else None, L)
        r["기준출처"] = src; print(json.dumps({k: v for k, v in r.items() if k != "항목"}, ensure_ascii=False, default=_num))
        log(f"{c} {os.path.basename(a[1])} {r['판정']} 걸림 {r['걸림']} 경계 {r['경계']}")
        return 0 if r["판정"] == "통과" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
