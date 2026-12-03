# -*- coding: utf-8 -*-
r"""깊이 사전 검사 (2026-12-03 추가개선진단 「라」) — 깊이 제어로 그리기 전에 「인물만 깊이 지도」의 인형 윤곽을 재서 틀린 인형을 줄 앞에서 떨군다.

까닭: 깊이 제어(블렌더 세트·인형 → 깊이 지도 → Qwen-Image-2.1 Controlnet 깊이)는 인형 윤곽을 그대로 따른다. 인형이 틀리면 그림도 틀린다.

재는 것(사람마다)
  등신      = 키(머리 꼭대기 ~ 발 아래 끝) ÷ 머리 높이(머리 꼭대기 ~ 턱=목 잘록한 곳). 온몸일 때만 판정(4.0~5.0).
             온몸 아님(위·아래 변에 닿음 = 허리 위 컷 등)은 「온몸 아님」으로 적고 탈락시키지 않음.
             참고값 「턱아래보임_머리배」(턱 ~ 보이는 아래 끝 ÷ 머리 높이)를 적음 — 허리 위 1.8배 규칙(CLAUDE.md 16:05)은 허리 자리를
             윤곽만으로 못 찾으므로 자동 판정하지 않음(눈검사 몫).
  어깨비    = 어깨 폭(턱 밑 0.1~0.5 머리 높이 띠의 몸 줄 폭 최대) ÷ 머리 폭. 1.4 넘으면 탈락(등신선별.py 「어깨탈락」과 같은 문턱).
  잘림      = 사람 화소가 화면 변에 닿는지(위·아래·왼·오른), 닿은 길이(화소)와 그 변 길이 대비 비율. 머리가 닿으면 「머리 잘림」.
  발        = 발 아래 끝 y, 화면 아래 끝까지 남은 화소, 화면 밖(아래 변에 닿음)이면 「발 화면 밖」.
             세트만 깊이(16비트)가 옆에 있으면 발 바로 밑 세트 거리와 발 거리 차(뜸 의심 참고값).
판정: 합격 = 탈락 까닭 없음. 경고(머리 잘림·앉음 의심·머리 못 찾음 등)는 까닭과 따로 「경고」에 적음.

머리 찾기(깊이 윤곽만 씀 — 그림 모델·onnx 없음)
  ① 인물 화소(깊이>0)를 깊이 끊김(16비트면 이웃 화소 거리 차 0.12 m, 8비트면 8단계)으로 잘라 덩어리로 나누고,
     다른 덩어리에 붙은 작은 덩어리(가장 큰 이웃의 20% 미만 — 몸 앞의 팔·머리카락 공 등)는 그 이웃에 붙여 사람 하나로 만든다.
  ② 사람 덩어리의 거리 변환(침식 횟수 = 안쪽 원 반지름)이 최대의 45% 넘는 곳 중 가장 위쪽 → 그 둘레 국소 최대 = 머리 가운데
     (정면 컷은 몸통+붙은 팔이 머리보다 굵게 잡혀 전체 최대를 바로 쓰지 않음. 든 팔·손은 보통 최대의 25% 안).
  ③ 머리 가운데 세로줄을 따라 위로 끊길 때까지 = 머리 꼭대기. 아래로 줄마다 몸 줄(앞 줄 가운데와 겹치는 연속 구간)을
     따라가며 폭(5줄 가운데값)을 재고, 머리 가운데 밑 0.4~2.0 머리반지름 안의 가장 좁은 곳(머리 폭 85% 미만이고 그 밑에서
     4% 넘게 다시 넓어짐) = 목. 턱 = 가장 좁은 구간(최소의 1.03배 안)의 가운데 줄
     (인형 목은 0.088 머리로 짧고 얼굴 공이 목 위쪽을 덮어, 정답 턱(부위 그림의 얼굴 아래 끝)이 이 줄 둘레에 옴).
  정답 대조(블렌더 부위.png 머리카락·얼굴 화소, 2026-12-03 38명): 머리 높이 오차 가운데 0.0% · 절대 가운데 1.5% · 90분위 9.6%,
     온몸 등신 오차 5명 최대 0.15. 어깨 폭은 몸에 붙은 팔(소매)까지 들어감 — 인형 기본 정면이 1.40~1.43 로 문턱 1.4 바로 위.
  한계: 머리 위로 든 팔이 머리 바로 위에 붙으면 꼭대기가 팔 끝으로 감(드뭄 — 팔은 머리 옆), 옆모습에서 목이 몸통에 묻히면 턱이
       아래로 감, 사람끼리 같은 깊이로 붙으면 하나로 잼, 남에게 반쯤 가린 사람은 둘로 갈릴 수 있음, 원근(내려다봄·올려다봄)이
       등신에 그대로 들어감(그림도 그 윤곽을 따르므로 의도된 값), 통장 같은 물건 인물은 목이 없어 「머리 못 찾음」(등신 검사 뺌).

쓰기
  python 깊이사전검사.py <폴더|파일> [...] [-o 결과.jsonl]     폴더면 안의 *_배우깊이8.png · *_배우깊이.png(16비트, 8비트 짝이 있으면 그쪽 하나만)
                                                              · *_인물.png · *_배우_깊이8.png
  python 깊이사전검사.py 자체검사                               가짜 깊이 지도로 등신·잘림·나누기 must 검사
불러 쓰기
  import 깊이사전검사 as Q;  Q.검사(경로) → {"합격": bool|None, "까닭": [...], "경고": [...], "사람": [...], ...}
처리 장치만(numpy·PIL). 3060 안 씀. 우선순위 「보통보다 낮음」으로 스스로 내림. 파일을 고치거나 지우지 않음.
"""
import glob
import json
import os
import sys
import time
from collections import deque

import numpy as np
from PIL import Image

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

문턱 = {
    "등신": (4.0, 5.0),        # 대표 15:39 · 노하우\인물_규칙.md
    "어깨탈락": 1.4,           # 등신선별.py 문턱["어깨탈락"] 과 같음
    "어깨띠": (0.1, 0.5),      # 턱 밑 머리 높이 배수
    "끊김_m": 0.12,            # 16비트: 이웃 화소 거리 차(미터)
    "끊김_8": 8,               # 8비트: 이웃 화소 값 차
    "작은덩이": 0.20,          # 이웃 큰 덩어리 대비 이보다 작으면 붙임
    "최소화소": 150,           # 이보다 작은 외딴 덩어리는 버림(티끌)
    "끝여유": 1,               # 변에서 이 화소 안이면 닿음
    "목좁음": 0.85,            # 목 폭 < 머리 폭 × 이것
    "앉음가로비": 0.40,        # 덩어리 가로 ÷ 키 > 이것이면 앉음 의심(등신선별.py 와 같음)
    "허리위_턱아래": 1.8,      # 참고(CLAUDE.md 16:05) — 자동 판정 안 함
    "뜸_m": 0.30,              # 발 밑 세트가 발보다 이만큼 멀면 뜸 의심(참고)
    "작은조각화소": 2000,      # 이보다 작은 사람 덩어리는 판정 안 함(경고만)
    "최소머리": 20,            # 머리 높이(화소)가 이보다 작으면 판정 안 함
    "어깨넓어짐": 1.04,        # 목 밑에서 목 폭보다 이만큼 넓어져야 목으로 봄
}


def 낮은우선순위():
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)   # BELOW_NORMAL_PRIORITY_CLASS
        return True
    except Exception:
        return False


# ---------------- 읽기 ----------------
def _짝16(경로):
    """8비트 인물 깊이의 16비트 짝(같은 장면) 경로 — 없으면 None."""
    d, b = os.path.split(경로)
    후보 = []
    if b.endswith("_배우깊이8.png"):
        후보.append(os.path.join(d, b.replace("_배우깊이8.png", "_배우깊이.png")))
    if b.endswith("_인물.png"):
        후보.append(os.path.join(d, "원본16", b))
    for p in 후보:
        if os.path.exists(p):
            return p
    return None


def _세트짝16(경로16):
    """인물만 16비트 → 같은 카메라 세트만 16비트(발 밑 바닥 비교용)."""
    if not 경로16:
        return None
    d, b = os.path.split(경로16)
    for 원, 새 in (("_배우깊이.png", "_깊이.png"), ("_인물.png", ".png")):
        if b.endswith(원):
            p = os.path.join(d, b[: -len(원)] + 새)
            if os.path.exists(p):
                return p
    return None


def 읽기(경로):
    """→ (값 배열 float, 미터인가, 16비트 경로). 미터면 값 = 카메라 거리(m), 바탕 0. 아니면 8비트 값(가까울수록 큼)."""
    p16 = 경로 if _16비트인가(경로) else _짝16(경로)
    if p16:
        v = np.asarray(Image.open(p16)).astype(np.float64)
        if v.ndim == 3:
            v = v[..., 0]
        d = np.where(v > 0, 0.5 / np.maximum(v / 65535.0, 1e-9), 0.0)
        return d, True, p16
    a = np.asarray(Image.open(경로).convert("L")).astype(np.float64)
    return a, False, None


def _16비트인가(경로):
    try:
        im = Image.open(경로)
        return im.mode in ("I;16", "I;16B", "I;16L", "I")
    except Exception:
        return False


# ---------------- 덩어리 ----------------
def _이름붙이기(m):
    """4이웃 연결 덩어리 번호(scipy 없이 BFS)."""
    h, w = m.shape
    lab = np.zeros((h, w), np.int32)
    n = 0
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if lab[y0, x0]:
            continue
        n += 1
        lab[y0, x0] = n
        q = deque([(y0, x0)])
        while q:
            y, x = q.popleft()
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and m[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n
                    q.append((yy, xx))
    return lab, n


def _팽창(m, k=1):
    o = m.copy()
    for _ in range(k):
        t = o.copy()
        t[1:] |= o[:-1]; t[:-1] |= o[1:]; t[:, 1:] |= o[:, :-1]; t[:, :-1] |= o[:, 1:]
        o = t
    return o


def 사람나누기(값, 미터):
    """→ 사람 마스크 목록(원래 크기 bool). 2배 줄여 나눈 뒤 되돌림."""
    m = 값 > 0
    if not m.any():
        return []
    s = 2
    H, W = m.shape
    h2, w2 = H // s, W // s
    v = 값[: h2 * s: s, : w2 * s: s]
    ms = v > 0
    t = 문턱["끊김_m"] if 미터 else 문턱["끊김_8"]
    cut = np.zeros_like(ms)
    dy = (np.abs(v[1:] - v[:-1]) > t) & ms[1:] & ms[:-1]
    dx = (np.abs(v[:, 1:] - v[:, :-1]) > t) & ms[:, 1:] & ms[:, :-1]
    # 끊김 양쪽 중 먼 쪽 화소를 칼금으로(가까운 쪽 윤곽은 살림)
    far_y = v[1:] > v[:-1] if 미터 else v[1:] < v[:-1]
    far_x = v[:, 1:] > v[:, :-1] if 미터 else v[:, 1:] < v[:, :-1]
    cut[1:] |= dy & far_y; cut[:-1] |= dy & ~far_y
    cut[:, 1:] |= dx & far_x; cut[:, :-1] |= dx & ~far_x
    lab, n = _이름붙이기(ms & ~cut)
    if n == 0:
        lab, n = _이름붙이기(ms)
    넓이 = np.bincount(lab.ravel(), minlength=n + 1)
    # 작은 덩어리 → 붙은 큰 이웃에 붙임(큰 것부터 차례로)
    부모 = list(range(n + 1))

    def 뿌리(i):
        while 부모[i] != i:
            부모[i] = 부모[부모[i]]; i = 부모[i]
        return i
    for i in sorted(range(1, n + 1), key=lambda k: 넓이[k]):
        mi = lab == i
        if not mi.any():
            continue
        링 = _팽창(mi, 2) & ~mi & ms
        이웃 = lab[링]
        이웃 = 이웃[(이웃 > 0) & (이웃 != i)]
        if not len(이웃):
            continue
        cand = {}
        for j in np.unique(이웃).tolist():
            r = 뿌리(j)
            if r != 뿌리(i):
                cand[r] = cand.get(r, 0) + int(넓이[j])
        if not cand:
            continue
        r = max(cand, key=lambda k: sum(int(넓이[q]) for q in range(1, n + 1) if 뿌리(q) == k))
        크기_r = sum(int(넓이[q]) for q in range(1, n + 1) if 뿌리(q) == r)
        크기_i = sum(int(넓이[q]) for q in range(1, n + 1) if 뿌리(q) == 뿌리(i))
        if 크기_i < 문턱["작은덩이"] * 크기_r:
            부모[뿌리(i)] = r
    rl = np.array([뿌리(i) for i in range(n + 1)], np.int32)
    rl[0] = 0
    lab = rl[lab]
    # 칼금 화소 → 가장 가까운 덩어리(팽창 몇 번)
    for _ in range(6):
        빈 = ms & (lab == 0)
        if not 빈.any():
            break
        for sh in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = np.roll(lab, sh, (0, 1))
            put = 빈 & (nb > 0) & (lab == 0)
            lab[put] = nb[put]
    out = []
    for r in np.unique(lab).tolist():
        if r == 0:
            continue
        small = lab == r
        big = np.zeros((H, W), bool)
        big[: h2 * s, : w2 * s] = np.repeat(np.repeat(small, s, 0), s, 1)
        # 줄인 판 밖 끝 줄·칸은 이웃 값으로
        if H > h2 * s:
            big[h2 * s:] = big[h2 * s - 1]
        if W > w2 * s:
            big[:, w2 * s:] = big[:, [w2 * s - 1]]
        big &= m
        if big.sum() >= 문턱["최소화소"]:
            out.append(big)
    # 원래 크기 화소 중 어느 사람에도 안 든 것(경계) → 가장 가까운 사람
    if out:
        lb = np.zeros((H, W), np.int32)
        for i, b in enumerate(out):
            lb[b] = i + 1
        for _ in range(4):
            빈 = m & (lb == 0)
            if not 빈.any():
                break
            for sh in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nb = np.roll(lb, sh, (0, 1))
                put = 빈 & (nb > 0) & (lb == 0)
                lb[put] = nb[put]
        out = [lb == i + 1 for i in range(len(out))]
    out.sort(key=lambda b: float(np.nonzero(b.any(0))[0].mean()))   # 왼쪽부터
    return out


# ---------------- 사람 재기 ----------------
def _거리변환(m):
    """침식 횟수(8이웃) = 안쪽 원 반지름 근사. 2배 줄여 셈 → 원래 화소 단위로 ×2."""
    s = 2
    a = m[::s, ::s].copy()
    dt = np.zeros(a.shape, np.int32)
    k = 0
    while a.any():
        k += 1
        dt[a] = k
        t = a.copy()
        t[1:] &= a[:-1]; t[:-1] &= a[1:]; t[:, 1:] &= a[:, :-1]; t[:, :-1] &= a[:, 1:]
        t[1:, 1:] &= a[:-1, :-1]; t[:-1, :-1] &= a[1:, 1:]; t[1:, :-1] &= a[:-1, 1:]; t[:-1, 1:] &= a[1:, :-1]
        t[0, :] = False; t[-1, :] = False; t[:, 0] = False; t[:, -1] = False
        a = t
    return dt, s


def _줄구간(row, cx):
    """한 줄에서 cx 와 겹치거나 가장 가까운 연속 구간 (x0, x1) — 없으면 None."""
    xs = np.nonzero(row)[0]
    if not len(xs):
        return None
    br = np.nonzero(np.diff(xs) > 1)[0]
    st = np.concatenate([[0], br + 1]); en = np.concatenate([br, [len(xs) - 1]])
    best, bd = None, 1e9
    for a, b in zip(st, en):
        x0, x1 = int(xs[a]), int(xs[b])
        d = 0 if x0 <= cx <= x1 else min(abs(cx - x0), abs(cx - x1))
        if d < bd:
            best, bd = (x0, x1), d
    return best


def 사람재기(b, 값=None, 미터=False, 세트=None):
    H, W = b.shape
    e = 문턱["끝여유"]
    ys, xs = np.nonzero(b)
    위, 아래, 왼, 오른 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    r = {"상자": [왼, 위, 오른, 아래], "화소": int(b.sum())}
    if 값 is not None and 미터:
        r["가운데거리_m"] = round(float(np.median(값[b])), 3)
    # 잘림
    변 = {"위": b[: e + 1].any(0), "아래": b[H - 1 - e:].any(0), "왼": b[:, : e + 1].any(1), "오른": b[:, W - 1 - e:].any(1)}
    잘림 = {}
    for k, v in 변.items():
        n = int(v.sum())
        if n:
            잘림[k] = {"닿은화소": n, "변대비": round(n / len(v), 3)}
    r["잘림"] = 잘림
    # 발
    r["발"] = {"아래끝y": 아래, "화면아래까지": H - 1 - 아래, "화면밖": "아래" in 잘림}
    if 미터 and 세트 is not None and 값 is not None and "아래" not in 잘림:
        bx = np.nonzero(b[아래])[0]
        fx = int(np.median(bx))
        발거리 = float(np.median(값[max(0, 아래 - 2): 아래 + 1, max(0, fx - 3): fx + 4][b[max(0, 아래 - 2): 아래 + 1, max(0, fx - 3): fx + 4]]))
        yy = min(H - 1, 아래 + 3)
        sv = 세트[yy, max(0, fx - 3): fx + 4]
        sv = sv[sv > 0]
        if len(sv):
            r["발"]["발밑세트차_m"] = round(float(np.median(sv)) - 발거리, 3)
            r["발"]["뜸의심"] = bool(float(np.median(sv)) - 발거리 > 문턱["뜸_m"])
    # 머리
    dt, s = _거리변환(b)
    mx = dt.max()
    if mx < 2:
        r["머리"] = None; r["머리못찾음"] = "너무 작음"
        return r
    # 가장 위쪽의 「굵은」 곳(최대의 45% 이상 — 든 팔·손은 보통 25% 안) → 그 둘레에서 국소 최대 = 머리 가운데
    #  (몸통+붙은 팔이 머리보다 넓게 잡히는 정면 컷이 있어 전체 최대를 바로 쓰지 않음)
    cand = np.argwhere(dt >= 0.45 * mx)
    y0, x0 = cand[np.argmin(cand[:, 0])]
    r0 = int(dt[y0, x0])
    a0, a1 = y0, min(dt.shape[0], y0 + r0 + 1)
    b0, b1 = max(0, x0 - r0), min(dt.shape[1], x0 + r0 + 1)
    win = dt[a0:a1, b0:b1]
    iy, ix = np.unravel_index(int(np.argmax(win)), win.shape)
    y0, x0 = a0 + iy, b0 + ix
    cy, cx = int(y0 * s), int(x0 * s)
    rad = float(dt[y0, x0] * s)
    # 꼭대기
    y = cy
    while y - 1 >= 0 and b[y - 1, max(0, cx - 1): cx + 2].any():
        y -= 1
    꼭대기 = y
    # 아래로 몸 줄 따라가며 폭
    폭 = []
    c = cx
    lim = min(H - 1, int(cy + 5 * rad))
    for yy in range(cy, lim + 1):
        g = _줄구간(b[yy], c)
        if g is None:
            break
        폭.append((yy, g[1] - g[0] + 1))
        c = (g[0] + g[1]) // 2
    머리폭 = 0
    for yy in range(꼭대기, cy + 1):
        g = _줄구간(b[yy], cx)
        if g:
            머리폭 = max(머리폭, g[1] - g[0] + 1)
    머리폭 = max(머리폭, max((w for _, w in 폭[: int(rad)]), default=0))
    턱 = None
    if len(폭) > 3:
        ws = np.array([w for _, w in 폭], float)
        ysr = np.array([q for q, _ in 폭])
        # 줄 폭 잡음(±1~2 화소)을 5줄 가운데값으로 고름
        n = len(ws)
        wsm = np.array([np.median(ws[max(0, i - 2): i + 3]) for i in range(n)])
        # 목 = 머리 가운데 밑 0.5~1.9 반지름 안의 가장 좁은 줄(머리 폭 85% 미만) + 그 밑 1.5 반지름 안에서 12% 넘게 다시 넓어짐(어깨)
        #  (거리 변환 반지름은 머리카락 공·코 때문에 머리 폭의 절반보다 작게 나오기도 해 둘 중 큰 것을 씀.
        #   옆모습·작은 사람은 목 밑 몸통이 목보다 조금만 넓어 「다시 넓어짐」 문턱은 4%)
        re_ = max(rad, 0.5 * 머리폭)
        a, z = int(0.4 * re_), min(n, int(2.0 * re_) + 1)
        if z - a >= 2:
            j = a + int(np.argmin(wsm[a:z]))
            뒤 = wsm[j: j + int(1.5 * re_) + 1]
            if wsm[j] < 문턱["목좁음"] * 머리폭 and len(뒤) > 1 and 뒤.max() > wsm[j] * 문턱["어깨넓어짐"]:
                # 턱 = 가장 좁은 구간(최소의 1.03배 안) 가운데 줄
                k0 = j
                while k0 - 1 >= a and wsm[k0 - 1] <= wsm[j] * 1.03:
                    k0 -= 1
                k1 = j
                while k1 + 1 < n and wsm[k1 + 1] <= wsm[j] * 1.03:
                    k1 += 1
                턱 = int(ysr[(k0 + k1) // 2])
    if 턱 is None:
        r["머리"] = {"가운데": [cx, cy], "반지름": round(rad, 1), "꼭대기y": 꼭대기, "폭": int(머리폭)}
        r["머리못찾음"] = "목(잘록한 곳)을 못 찾음 — 물건 인물(통장)·몸이 화면 아래로 잘림·옆모습 등"
        머리닿음 = 꼭대기 <= e or (cx - rad) <= e or (cx + rad) >= W - 1 - e
        r["머리잘림"] = bool(머리닿음)
        r["온몸"] = False
        return r
    hh = 턱 - 꼭대기 + 1
    r["머리"] = {"가운데": [cx, cy], "반지름": round(rad, 1), "꼭대기y": 꼭대기, "턱y": 턱, "높이": int(hh), "폭": int(머리폭)}
    hb = b[꼭대기: 턱 + 1]
    hx = np.nonzero(hb.any(0))[0]
    r["머리잘림"] = bool(꼭대기 <= e or (len(hx) and (hx[0] <= e or hx[-1] >= W - 1 - e)))
    # 어깨: 턱 밑 띠의 몸 줄 폭 최대
    a0, a1 = 턱 + int(문턱["어깨띠"][0] * hh), 턱 + int(문턱["어깨띠"][1] * hh)
    c = (r["머리"]["가운데"][0])
    ws = []
    for yy in range(턱, min(H, a1 + 1)):
        g = _줄구간(b[yy], c)
        if g is None:
            break
        c = (g[0] + g[1]) // 2
        if yy >= a0:
            ws.append((g[1] - g[0] + 1, g))
    if ws and a1 < H:
        w, g = max(ws, key=lambda t: t[0])
        r["어깨폭"] = int(w)
        r["어깨비"] = round(w / max(머리폭, 1), 3)
        r["어깨잘림"] = bool(g[0] <= e or g[1] >= W - 1 - e)
    else:
        r["어깨폭"] = None; r["어깨비"] = None; r["어깨잘림"] = None
    키 = 아래 - 꼭대기 + 1
    r["키"] = int(키)
    r["턱아래보임_머리배"] = round((아래 - 턱) / hh, 3)
    온몸 = ("위" not in 잘림) and ("아래" not in 잘림) and not r["머리잘림"]
    r["온몸"] = bool(온몸)
    r["등신"] = round(키 / hh, 3)
    r["앉음의심"] = bool((오른 - 왼 + 1) / 키 > 문턱["앉음가로비"]) if 키 > 0 else False
    return r


# ---------------- 판정 ----------------
def 사람판정(p):
    까닭, 경고 = [], []
    lo, hi = 문턱["등신"]
    if p["화소"] < 문턱["작은조각화소"]:
        경고.append(f"작은 조각({p['화소']}화소) — 먼 사람·손소품·나뉜 팔다리일 수 있어 재지 않음")
        return 까닭, 경고, "작은 조각"
    if p.get("머리") and p["머리"].get("높이") is not None and p["머리"]["높이"] < 문턱["최소머리"]:
        경고.append(f"머리 높이 {p['머리']['높이']}화소 — 너무 작아 등신·어깨 판정 뺌")
        return 까닭, 경고, "너무 작음"
    if p.get("머리") is None or p.get("머리못찾음"):
        경고.append(f"머리 못 찾음({p.get('머리못찾음')}) — 등신·어깨 검사 뺌")
        if p.get("머리잘림"):
            경고.append("머리가 화면 변에 닿음")
        return 까닭, 경고, "모름"
    if p["머리잘림"]:
        경고.append("머리가 화면 밖으로 잘림(" + ",".join(k for k in p["잘림"]) + ")")
    if p["온몸"]:
        g = p["등신"]
        if p["앉음의심"]:
            경고.append(f"앉음 의심(가로÷키 > {문턱['앉음가로비']}) — 등신 {g} 판정 뺌")
            상태 = "앉음"
        elif not (lo <= g <= hi):
            까닭.append(f"온몸인데 등신 {g} 이 {lo}~{hi} 밖")
            상태 = "온몸"
        else:
            상태 = "온몸"
    else:
        상태 = "온몸 아님"
        if not p["머리잘림"] and "아래" in p["잘림"] and p.get("턱아래보임_머리배") is not None:
            경고.append(f"온몸 아님(아래 잘림) — 턱~화면아래 {p['턱아래보임_머리배']} 머리(허리 위 1.8배 규칙은 허리 자리를 윤곽으로 못 찾아 눈검사)")
    if p.get("어깨비") is not None and not p.get("어깨잘림") and p["어깨비"] > 문턱["어깨탈락"]:
        까닭.append(f"어깨 폭이 머리 폭의 {p['어깨비']}배(> {문턱['어깨탈락']})")
    if p["발"].get("뜸의심"):
        경고.append(f"발 밑 세트가 {p['발']['발밑세트차_m']} m 멀음 — 발이 바닥에서 뜸 의심")
    if p["발"]["화면밖"] and p["온몸"] is False and not p["머리잘림"]:
        경고.append("발이 화면 아래 밖")
    return 까닭, 경고, 상태


def 검사(경로):
    t0 = time.time()
    값, 미터, p16 = 읽기(경로)
    H, W = 값.shape
    세트 = None
    sp = _세트짝16(p16)
    if sp:
        try:
            v = np.asarray(Image.open(sp)).astype(np.float64)
            세트 = np.where(v > 0, 0.5 / np.maximum(v / 65535.0, 1e-9), 0.0)
        except Exception:
            세트 = None
    사람 = []
    for i, b in enumerate(사람나누기(값, 미터)):
        p = 사람재기(b, 값, 미터, 세트)
        까, 경, 상태 = 사람판정(p)
        p.update(번호=i, 상태=상태, 까닭=까, 경고=경)
        사람.append(p)
    out = {"경로": 경로, "16비트": p16, "크기": [W, H], "미터": 미터, "사람수": len(사람),
           "인물화소비": round(float((값 > 0).mean()), 4), "사람": 사람}
    if not 사람:
        out.update(합격=None, 까닭=["인물 화소 없음 — 검사 대상 아님"], 경고=[])
    else:
        까닭 = [f"사람{p['번호']}: {c}" for p in 사람 for c in p["까닭"]]
        경고 = [f"사람{p['번호']}: {c}" for p in 사람 for c in p["경고"]]
        out.update(합격=not 까닭, 까닭=까닭, 경고=경고)
    out["초"] = round(time.time() - t0, 2)
    return out


def _대상(인자):
    fs = []
    for a in 인자:
        if os.path.isdir(a):
            for pat in ("*_배우깊이8.png", "*_배우깊이.png", "*_인물.png", "*_배우_깊이8.png"):
                fs += glob.glob(os.path.join(a, "**", pat), recursive=True)
        elif os.path.isfile(a):
            fs.append(a)
    fs = sorted(set(os.path.normpath(f) for f in fs))
    s = set(fs)
    # 16비트와 8비트 짝이 둘 다 있으면 8비트 쪽 하나만(읽기가 16비트 짝을 씀)
    return [f for f in fs if not (f.endswith("_배우깊이.png") and f[:-4] + "8.png" in s)]


# ---------------- 자체검사 ----------------
def _가짜인형(H, W, 머리, 등신, cx, 발y, 거리=3.0, 어깨배=1.0, 앉음=False):
    """정면 덩어리 인형 하나의 16비트 깊이(0.5/거리) — 머리 타원 + 목 + 몸통 + 다리 + 팔. 머리 높이 = 머리."""
    m = np.zeros((H, W), bool)
    yy, xx = np.mgrid[0:H, 0:W]
    키 = 머리 * 등신
    top = 발y - 키
    hc = top + 머리 / 2
    m |= ((xx - cx) / (0.45 * 머리)) ** 2 + ((yy - hc) / (0.5 * 머리)) ** 2 <= 1      # 머리 폭 0.9
    턱 = top + 머리
    # 목: 인형 치수 「목」 0.088 머리 — 얼굴 공이 목 위쪽을 덮어 윤곽의 잘록한 곳이 턱 둘레(위아래 0.044)에 생김
    m |= (np.abs(xx - cx) <= 0.15 * 머리) & (yy >= 턱 - 0.044 * 머리) & (yy <= 턱 + 0.044 * 머리)
    몸위 = 턱 + 0.044 * 머리
    몸아래 = 몸위 + 1.3 * 머리
    반폭 = 0.45 * 머리 * 어깨배
    m |= (np.abs(xx - cx) <= 반폭) & (yy >= 몸위) & (yy <= 몸아래)                  # 몸통(어깨 = 머리 폭 × 어깨배)
    m |= (np.abs(xx - cx) - 반폭 >= 0) & (np.abs(xx - cx) - 반폭 <= 0.12 * 머리) & (yy >= 몸위 + 0.05 * 머리) & (yy <= 몸위 + 1.2 * 머리)  # 팔(몸에 붙음)
    m |= (np.abs(np.abs(xx - cx) - 0.18 * 머리) <= 0.12 * 머리) & (yy >= 몸아래) & (yy <= 발y)                       # 다리
    v = np.zeros((H, W), np.float64)
    v[m] = 거리 - 0.05 * np.cos(np.clip((xx[m] - cx) / (0.5 * 머리), -1.5, 1.5))
    return v


def _16저장(dist, 경로):
    v = np.where(dist > 0, np.clip(0.5 / np.maximum(dist, 1e-6), 0, 1) * 65535, 0).astype(np.uint16)
    Image.fromarray(v).save(경로)


def 자체검사():
    import tempfile
    d = tempfile.mkdtemp(prefix="깊이사전검사_")
    H, W = 864, 1152
    결과 = []

    def must(이름, 조건, 값):
        결과.append({"검사": 이름, "통과": bool(조건), "값": 값})

    def 하나(이름, dist):
        p = os.path.join(d, 이름 + "_배우깊이.png"); _16저장(dist, p); return 검사(p)

    # 1) 4.5등신 온몸 → 합격, 등신 ±0.15
    r = 하나("a45", _가짜인형(H, W, 120, 4.5, 400, 700))
    g = r["사람"][0].get("등신") if r["사람"] else None
    must("4.5등신 온몸 합격·등신 맞음", r["합격"] is True and g and abs(g - 4.5) <= 0.15, g)
    # 2) 6.0등신 → 탈락(등신 까닭)
    r = 하나("a60", _가짜인형(H, W, 100, 6.0, 500, 760))
    g = r["사람"][0].get("등신") if r["사람"] else None
    must("6.0등신 탈락·등신 맞음", r["합격"] is False and g and abs(g - 6.0) <= 0.15 and any("등신" in c for c in r["까닭"]), [g, r["까닭"]])
    # 3) 3.5등신 → 탈락
    r = 하나("a35", _가짜인형(H, W, 140, 3.5, 600, 650))
    g = r["사람"][0].get("등신") if r["사람"] else None
    must("3.5등신 탈락·등신 맞음", r["합격"] is False and g and abs(g - 3.5) <= 0.15, [g, r["까닭"]])
    # 4) 아래 잘림(허리 위 컷) → 온몸 아님, 탈락 아님, 잘림 「아래」
    r = 하나("cut_dn", _가짜인형(H, W, 260, 4.5, 576, 1200))
    p = r["사람"][0] if r["사람"] else {}
    must("아래 잘림 → 온몸 아님·합격·잘림 아래", r["합격"] is True and p.get("상태") == "온몸 아님" and "아래" in p.get("잘림", {}), [p.get("상태"), p.get("잘림")])
    # 5) 왼쪽 잘림(팔·몸 일부가 왼 변 밖) — 잘림 「왼」 + 닿은 길이
    r = 하나("cut_l", _가짜인형(H, W, 120, 4.5, 30, 700))
    p = r["사람"][0] if r["사람"] else {}
    must("왼 변 잘림 잡음", "왼" in p.get("잘림", {}) and p["잘림"]["왼"]["닿은화소"] > 100, p.get("잘림"))
    # 6) 위 잘림(머리 꼭대기 밖) → 머리 잘림 경고·온몸 아님
    r = 하나("cut_up", _가짜인형(H, W, 120, 4.5, 576, 500))
    p = r["사람"][0] if r["사람"] else {}
    must("위 변 잘림 → 머리 잘림", "위" in p.get("잘림", {}) and p.get("머리잘림") is True and p.get("온몸") is False, [p.get("잘림"), p.get("머리잘림")])
    # 7) 두 사람(깊이 다르게 일부 겹침) → 둘로 나누고 둘 다 등신 맞음
    a = _가짜인형(H, W, 120, 4.5, 450, 700, 거리=3.0)
    b = _가짜인형(H, W, 100, 4.5, 560, 640, 거리=4.2)
    dist = np.where(a > 0, a, b)
    r = 하나("two", dist)
    gs = [q.get("등신") for q in r["사람"]]
    must("겹친 두 사람 나눔·등신 맞음", len(gs) == 2 and all(x and abs(x - 4.5) <= 0.2 for x in gs), gs)
    # 8) 어깨 넓음(어깨 = 머리 폭 1.8배) → 어깨 탈락
    r = 하나("sh", _가짜인형(H, W, 120, 4.5, 576, 700, 어깨배=1.8))
    p = r["사람"][0] if r["사람"] else {}
    must("어깨 1.8배 → 어깨 탈락", r["합격"] is False and any("어깨" in c for c in r["까닭"]), [p.get("어깨비"), r["까닭"]])
    # 9) 빈 지도 → 대상 아님
    r = 하나("empty", np.zeros((H, W)))
    must("빈 지도 → 대상 아님(합격 None)", r["합격"] is None, r["까닭"])
    # 10) 네모(통장) → 머리 못 찾음, 탈락 아님
    dist = np.zeros((H, W)); dist[300:600, 500:700] = 3.0
    r = 하나("box", dist)
    must("네모 물건 인물 → 탈락 아님", r["합격"] is True and r["사람"] and r["사람"][0]["상태"] == "모름", [r["합격"], r["경고"]])
    # 11) 8비트만(16비트 짝 없음)도 됨
    v8 = np.where(_가짜인형(H, W, 120, 4.5, 400, 700) > 0, 200, 0).astype(np.uint8)
    p8 = os.path.join(d, "only8_인물.png"); Image.fromarray(v8).save(p8)
    r = 검사(p8); g = r["사람"][0].get("등신") if r["사람"] else None
    must("8비트만 → 등신 맞음", g and abs(g - 4.5) <= 0.15, g)
    ok = all(x["통과"] for x in 결과)
    for f in glob.glob(os.path.join(d, "*.png")):
        try: os.remove(f)          # 스스로 만든 임시 그림만 치움
        except Exception: pass
    try: os.rmdir(d)
    except Exception: pass
    return {"통과": ok, "수": len(결과), "통과수": sum(x["통과"] for x in 결과), "항목": 결과}


def main(argv):
    낮은우선순위()
    if argv and argv[0] == "자체검사":
        r = 자체검사()
        print(json.dumps(r, ensure_ascii=False, indent=1, default=str))
        return 0 if r["통과"] else 1
    out = None
    if "-o" in argv:
        i = argv.index("-o"); out = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    fs = _대상(argv)
    rows = []
    for f in fs:
        try:
            r = 검사(f)
        except Exception as ex:
            r = {"경로": f, "합격": None, "까닭": [f"검사 오류: {ex}"]}
        rows.append(r)
        print(json.dumps({"경로": f, "합격": r.get("합격"), "까닭": r.get("까닭"),
                          "등신": [p.get("등신") for p in r.get("사람", [])]}, ensure_ascii=False))
    if out:
        with open(out, "w", encoding="utf-8") as fp:
            for r in rows:
                fp.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
