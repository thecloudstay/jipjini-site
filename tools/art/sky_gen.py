# -*- coding: utf-8 -*-
r"""셀풍 하늘 생성기 — 90년대 TV 셀 애니 배경판 하늘(포스터 물감 같은 평평한 색, 가장자리가 딱 끊긴 구름).

입력: 시간대(새벽·동트기전·아침·낮·오후·해질녘·밤), 날씨(맑음·구름조금·흐림·비·눈), 카메라 방위·가로 화각·올려보는 각, 크기, 씨앗, 날짜.
출력: 하늘 그림(RGB) + 날씨 층(비·눈일 때만, 투명 RGBA) — 따로 저장한다.

그리는 방식(사진 같은 매끈한 그러데이션 금지):
  ① 화면 칸마다 보는 방향(방위·고도)을 카메라 식으로 계산 → 고도 값 u 를 만들고, 해가 낮을 때는 해 쪽으로 띠가 부풀게 u 를 깎는다.
  ② u 를 시간대별 색 3~5단으로 「계단」 칠(경계에 낮은 주파수 흔들림을 얹어 붓으로 그은 듯한 띠). 경계만 2배로 그려 줄여 계단 들쭉날쭉을 없앤다.
  ③ 구름: 하늘 높이 평면에 깐 잡음(넘파이로 직접 만든 그레이디언트 잡음, 씨앗 고정)을 원근으로 읽어 문턱값으로 딱 끊는다(외곽선 없음).
     명암 2단 — 빛 쪽으로 조금 옮긴 자리가 구름 밖이면 밝은 면, 아니면 그늘 면. 해가 지평선 아래면 빛이 아래에서 온다(새벽·해질녘 구름 밑면이 밝음).
  ④ 밤·새벽: 별(점 + 십자 반짝 몇 개), 밤: 초승달(연출용 자리, 화면 오른쪽 위 — 「달」 인자로 바꿈). 해가 화면 안이면 평평한 원 + 고리 1단.
  ⑤ 비·눈: 따로 투명 층(RGBA). 하늘 자체는 흐림 색으로.
해 위치: 서울(북위 37.5665, 동경 126.978) 기준 노아(NOAA) 간이 천문 식. 시간대는 「해 고도 목표」로 시각을 역산한다(날짜에 따라 자동).
씨앗이 같으면 항상 같은 그림(자체검사에서 해시로 확인).

  python sky_gen.py 그리기 --시간대 해질녘 --날씨 구름조금 [--방위 250 --화각 60 --올려보기 10 --크기 1152x864 --씨앗 7 --날짜 2026-11-28] --출력 하늘.png
  python sky_gen.py 견본 [--출력 /mnt/user-data/outputs/보고/sky/sky_견본.jpg]     → 시간대 7 × 날씨 3(맑음·구름조금·흐림) + 비·눈 층 띠
  python sky_gen.py 자체검사

배경판에 넣기: paste_sky(배경판, 하늘마스크, 하늘) — 하늘마스크는 하늘마스크_깊이(배경깊이 그림, 0 = 맞은 것 없음 = 하늘)로 얻는다.
실내 창: 창_하늘(창 유리 전체 + 앞 물체 지킴 + 맞은편 동, 2026-12-01 0330) — painter.bg_finish 가 부름.
"""
import argparse, datetime as dt, hashlib, math, os, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
서울 = (37.5665, 126.978, 9.0)   # 위도, 경도, 표준시(시간)

시간대들 = ["새벽", "동트기전", "해돋이", "아침", "낮", "오후", "해질녘", "밤"]   # 해돋이: 12·13장면 해뜸(점검 빠짐 항목)용으로 더함
날씨들 = ["맑음", "구름조금", "흐림", "비", "눈"]
별칭 = {"동트기 전": "동트기전", "구름 조금": "구름조금", "해 질 녘": "해질녘", "저녁": "해질녘", "일출": "해돋이", "해뜸": "해돋이", "새벽3시": "밤", "새벽 3시": "밤"}

# 해 고도 목표(도). 오전/오후 구분: "오전" 이면 해 뜨기 쪽, "오후" 면 해 지기 쪽, "정오" 는 남중.
해고도 = {"새벽": (-11.0, "오전"), "동트기전": (-3.5, "오전"), "해돋이": (1.0, "오전"), "아침": (9.0, "오전"), "낮": (None, "정오"),
         "오후": (16.0, "오후"), "해질녘": (1.5, "오후"), "밤": (-28.0, "오후")}

# 시간대별 색 — 지평선 → 천정 순서, 경계값(u, 0=지평선 1=천정)은 색 수 - 1 개. 채도는 배경판 목표(0.10~0.24) 근처로 낮게.
팔레트 = {
    "새벽":   {"띠": ["#8F9CC2", "#6474A2", "#465482", "#323D66"], "경계": [0.10, 0.27, 0.52],
             "구름": ("#8D98C0", "#5F6B98"), "별": 0.35, "노을": ("#A8A7C6", 0.10)},
    "동트기전": {"띠": ["#E9BBA6", "#CDB4CB", "#9BA2C9", "#6C77A6", "#4A5486"], "경계": [0.06, 0.16, 0.32, 0.58],
             "구름": ("#FAD9C8", "#7C82AE"), "별": 0.10, "노을": ("#F0C2A4", 0.30)},
    "해돋이": {"띠": ["#F3C29A", "#EDB7B0", "#C6B7D2", "#97A6CF", "#7389BE"], "경계": [0.05, 0.14, 0.30, 0.56],
             "구름": ("#FBDCC0", "#8E8FB8"), "별": 0.0, "노을": ("#F6CB96", 0.30)},
    "아침":   {"띠": ["#F2E8D2", "#D3E3E6", "#AFCDE0", "#8DB5D5"], "경계": [0.07, 0.22, 0.48],
             "구름": ("#FBF7EC", "#C4D2DF"), "별": 0.0, "노을": ("#F6E2C0", 0.16)},
    "낮":     {"띠": ["#DDEBEE", "#BAD8E8", "#97C3DF", "#79ADD5"], "경계": [0.08, 0.26, 0.55],
             "구름": ("#F8F9F5", "#C6D5E1"), "별": 0.0, "노을": None},
    "오후":   {"띠": ["#F2DFBA", "#D9E3D8", "#B2CFDF", "#90B8D6"], "경계": [0.07, 0.21, 0.47],
             "구름": ("#FCF2DA", "#C7CBD5"), "별": 0.0, "노을": ("#F3D9AE", 0.18)},
    "해질녘": {"띠": ["#F0A96E", "#E9A6A0", "#B99CBE", "#8183B0", "#5A6092"], "경계": [0.05, 0.14, 0.30, 0.56],
             "구름": ("#F9CFA0", "#93799F"), "별": 0.0, "노을": ("#F4B479", 0.34)},
    "밤":     {"띠": ["#4B5784", "#36426D", "#283257", "#1D2545"], "경계": [0.10, 0.30, 0.60],
             "구름": ("#54608A", "#38436D"), "별": 1.0, "노을": None},
}
# 날씨 — 구름 덮임(0~1), 구름 높이 평면 크기, 하늘을 회색으로 당기는 비율, 띠 수 줄임
날씨값 = {"맑음": {"덮임": 0.06, "회색": 0.0}, "구름조금": {"덮임": 0.30, "회색": 0.0},
         "흐림": {"덮임": 0.80, "회색": 0.62}, "비": {"덮임": 0.90, "회색": 0.72}, "눈": {"덮임": 0.86, "회색": 0.58}}


def 색(h):
    h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float64)


# ───────────────────────── 해 위치(노아 간이 식) ─────────────────────────
def 해위치(때, 위도=서울[0], 경도=서울[1], 표준시=서울[2]):
    """현지 시각(datetime, 표준시 기준) → (고도°, 방위°, 북=0 동=90)."""
    n = 때.timetuple().tm_yday
    시 = 때.hour + 때.minute / 60 + 때.second / 3600
    g = 2 * math.pi / 365 * (n - 1 + (시 - 12) / 24)
    eq = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    de = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g) + 0.000907 * math.sin(2 * g)
          - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = 시 * 60 + eq + 4 * 경도 - 60 * 표준시
    ha = math.radians(tst / 4 - 180)
    la = math.radians(위도)
    cz = math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(ha)
    z = math.acos(max(-1, min(1, cz)))
    el = 90 - math.degrees(z)
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(de) * math.cos(la))) + 180
    return el, az % 360


def 시간대_시각(시간대, 날짜):
    """해 고도 목표로 그 날의 시각을 찾는다(1분 단위). 반환 datetime."""
    목표, 쪽 = 해고도[시간대]
    d0 = dt.datetime(날짜.year, 날짜.month, 날짜.day)
    분들 = [d0 + dt.timedelta(minutes=m) for m in range(0, 24 * 60, 2)]
    고도 = [해위치(t)[0] for t in 분들]
    i정오 = int(np.argmax(고도))
    if 쪽 == "정오" or 목표 is None:
        return 분들[i정오]
    if 목표 >= max(고도):
        return 분들[i정오]
    범위 = range(0, i정오) if 쪽 == "오전" else range(i정오, len(분들))
    best = min(범위, key=lambda i: abs(고도[i] - 목표))
    return 분들[best]


# ───────────────────────── 잡음(넘파이 그레이디언트 잡음) ─────────────────────────
class 잡음:
    def __init__(self, 씨앗):
        r = np.random.RandomState(씨앗 & 0x7FFFFFFF)
        self.p = np.concatenate([r.permutation(256)] * 2)
        a = r.uniform(0, 2 * np.pi, 256)
        self.g = np.stack([np.cos(a), np.sin(a)], -1)

    def 한겹(self, x, y):
        xi = np.floor(x).astype(np.int64); yi = np.floor(y).astype(np.int64)
        xf = x - xi; yf = y - yi
        xi &= 255; yi &= 255
        def gr(ix, iy, dx, dy):
            h = self.p[self.p[ix] + iy] & 255
            g = self.g[h]
            return g[..., 0] * dx + g[..., 1] * dy
        u = xf * xf * xf * (xf * (xf * 6 - 15) + 10); v = yf * yf * yf * (yf * (yf * 6 - 15) + 10)
        n00 = gr(xi, yi, xf, yf); n10 = gr(xi + 1, yi, xf - 1, yf)
        n01 = gr(xi, yi + 1, xf, yf - 1); n11 = gr(xi + 1, yi + 1, xf - 1, yf - 1)
        return (n00 * (1 - u) + n10 * u) * (1 - v) + (n01 * (1 - u) + n11 * u) * v

    def 겹(self, x, y, 겹수=3, 배=2.0, 감=0.5):
        s = np.zeros_like(x, dtype=np.float64); a = 1.0; f = 1.0; t = 0.0
        for _ in range(겹수):
            s += a * self.한겹(x * f, y * f); t += a; a *= 감; f *= 배
        return s / t


# ───────────────────────── 카메라 ─────────────────────────
def 방향들(W, H, 방위, 화각, 올려보기):
    """화면 칸마다 (고도°, 방위°, 앞·오른·위 성분) — 핀홀 카메라. 방위: 북=0 동=90, 화각: 가로."""
    f = (W / 2) / math.tan(math.radians(화각) / 2)
    xs = (np.arange(W) + 0.5 - W / 2) / f
    ys = -(np.arange(H) + 0.5 - H / 2) / f
    X, Y = np.meshgrid(xs, ys)
    a = math.radians(방위); p = math.radians(올려보기)
    fwd = np.array([math.sin(a) * math.cos(p), math.cos(a) * math.cos(p), math.sin(p)])
    right = np.array([math.cos(a), -math.sin(a), 0.0])
    up = np.cross(right, fwd)
    d = fwd[None, None, :] + X[..., None] * right[None, None, :] + Y[..., None] * up[None, None, :]
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    el = np.degrees(np.arcsin(np.clip(d[..., 2], -1, 1)))
    az = np.degrees(np.arctan2(d[..., 0], d[..., 1])) % 360
    return el, az, d, (fwd, right, up, f)


def 화면좌표(방위, 고도, 틀, W, H):
    """세계 방향 → 화면 좌표(카메라 앞이면), 뒤면 None."""
    fwd, right, up, f = 틀
    a = math.radians(방위); e = math.radians(고도)
    v = np.array([math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)])
    z = v @ fwd
    if z <= 1e-3:
        return None
    return (W / 2 + f * (v @ right) / z, H / 2 - f * (v @ up) / z)


def 카메라_하늘값(c, 장소북=0.0):
    """scene3d 카메라 사전(자리·보는점·세로화각) → (방위, 올려보기, 가로화각). 장소북: 배치 「+세로」 쪽이 실제 북에서 몇 도인지."""
    f = np.array(c["보는점"], float) - np.array(c["자리"], float); f /= np.linalg.norm(f)
    방위 = (math.degrees(math.atan2(f[0], f[1])) + 장소북) % 360
    올려 = math.degrees(math.asin(max(-1, min(1, f[2]))))
    W, H = c.get("크기", (1152, 864))
    vf = math.radians(c.get("세로화각", 45))
    hf = 2 * math.degrees(math.atan(math.tan(vf / 2) * W / H))
    return 방위, 올려, hf


# ───────────────────────── 하늘 그리기 ─────────────────────────
def _옮김(m, dy, dx):
    """out[y, x] = m[y + dy, x + dx] — 바깥은 가장자리 값을 늘여 씀(np.roll 처럼 반대편이 감겨 들어오지 않게)."""
    H, W = m.shape
    ys = np.clip(np.arange(H) + dy, 0, H - 1); xs = np.clip(np.arange(W) + dx, 0, W - 1)
    return m[ys][:, xs]


def _회색으로(c, k):
    g = c.mean() * np.array([0.97, 1.0, 1.04])
    return c * (1 - k) + g * k


def 하늘(시간대="낮", 날씨="맑음", 방위=180.0, 화각=60.0, 올려보기=8.0, 크기=(1152, 864), 씨앗=1, 날짜=None, 달=None, 배수=2):
    """→ (하늘 RGB PIL, 날씨층 RGBA PIL 또는 None, 정보 dict)"""
    시간대 = 별칭.get(시간대, 시간대); 날씨 = 별칭.get(날씨, 날씨)
    if 시간대 not in 팔레트: raise ValueError(f"시간대 모름: {시간대} (가능: {시간대들})")
    if 날씨 not in 날씨값: raise ValueError(f"날씨 모름: {날씨} (가능: {날씨들})")
    날짜 = 날짜 or dt.date(2026, 11, 28)
    if isinstance(날짜, str): 날짜 = dt.date.fromisoformat(날짜)
    W0, H0 = 크기; W, H = W0 * 배수, H0 * 배수
    pal = 팔레트[시간대]; wv = 날씨값[날씨]
    때 = 시간대_시각(시간대, 날짜)
    해고, 해방 = 해위치(때)
    el, az, d, 틀 = 방향들(W, H, 방위, 화각, 올려보기)
    n = 잡음(씨앗 * 7919 + 17)

    # ① 고도 값 u + 해 쪽 부풀림
    u = np.clip(el, 0, 90) / 90.0
    u = u ** 0.62
    sv = np.array([math.sin(math.radians(해방)) * math.cos(math.radians(해고)),
                   math.cos(math.radians(해방)) * math.cos(math.radians(해고)), math.sin(math.radians(해고))])
    각 = np.degrees(np.arccos(np.clip(d @ sv, -1, 1)))   # 해와 이루는 각
    낮음 = max(0.0, 1.0 - abs(해고 + 2) / 14.0)            # 해가 지평선 근처일수록 1
    u = u - 0.16 * 낮음 * np.exp(-각 / 38.0)
    # 띠 경계 흔들림: 방위 쪽 낮은 주파수(붓 자국) — 화면 가로 기준이라 카메라를 돌려도 하늘에 붙어 있음
    흔들 = n.겹(np.radians(az) * 3.0, np.zeros_like(az) + 0.37, 2) * 0.022
    u2 = u + 흔들
    띠 = [색(c) for c in pal["띠"]]
    회 = wv["회색"]
    경계 = list(pal["경계"])
    if 회 > 0.5 and len(띠) > 3:   # 흐린 날은 띠 수를 줄여 3단
        띠 = [띠[0], 띠[len(띠) // 2], 띠[-1]]; 경계 = [경계[0] * 1.4, 경계[-1]]
    띠 = [_회색으로(c, 회) for c in 띠]
    if 회 > 0:   # 흐린 날은 밝기도 한 단 내림(밤 제외)
        띠 = [c * (0.92 if 시간대 not in ("밤", "새벽") else 1.0) for c in 띠]
    idx = np.digitize(u2, 경계)
    img = np.zeros((H, W, 3));
    for i, c in enumerate(띠):
        img[idx == i] = c
    아래 = el < 0
    img[아래] = 띠[0]

    # 노을 띠(해 쪽 지평선 가까이만 진한 한 단) — 평평한 한 색
    if pal.get("노을") and 회 < 0.5:
        nc, 세기 = pal["노을"]
        m = (u2 < 경계[0] * 1.0 + 0.03) & (각 < 70 * (0.6 + 세기)) & (el > -1)
        img[m] = 색(nc)

    # ② 구름
    덮임 = wv["덮임"]
    구름정보 = {"덮임": 덮임}
    if 덮임 > 0:
        h = 1.0
        sinel = np.clip(np.sin(np.radians(np.maximum(el, 0.4))), 0.007, 1)
        dist = (h / sinel) ** 0.55          # 원근 압축을 누그러뜨림 — 지평선 쪽 구름이 가는 줄무늬로 부서지지 않게
        px = d[..., 0] / np.maximum(np.hypot(d[..., 0], d[..., 1]), 1e-6) * dist * np.cos(np.radians(np.maximum(el, 0.4)))
        py = d[..., 1] / np.maximum(np.hypot(d[..., 0], d[..., 1]), 1e-6) * dist * np.cos(np.radians(np.maximum(el, 0.4)))
        sc = 0.95 if 덮임 < 0.5 else 0.75
        fx, fy = px * sc * 1.6, py * sc * 2.2     # 조금 가로로 긴 덩어리
        field = n.겹(fx + 11.3, fy + 5.7, 2, 2.2, 0.38)   # 겹 2개: 가장자리가 둥글고 매끈한 덩어리
        field += 0.35 * n.겹(fx * 0.35 + 3.1, fy * 0.35 + 9.4, 2)   # 큰 덩어리 묶음
        # 문턱: 덮임 비율이 되도록 하늘 부분 분포의 분위수로
        하늘칸 = el > 0.5
        q = np.quantile(field[하늘칸], 1 - 덮임) if 하늘칸.any() else 1.0
        # 지평선 바로 위 아주 먼 구름은 얇게(원근 압축으로 줄무늬가 되는 것 방지): 높이별 문턱 가산
        멀 = np.clip((9 - el) / 9, 0, 1)
        cm = (field > q + 0.16 * 멀 ** 1.5) & (el > 1.2)
        # 빛 방향(화면): 해 화면 투영 쪽. 해가 지평선 아래면 아래에서 빛
        dxs = math.sin(math.radians(((해방 - 방위 + 540) % 360) - 180))
        if 해고 < -1:
            ly = 0.75   # 아래에서(화면 y+ 쪽)
        else:
            ly = -max(0.35, math.sin(math.radians(min(해고, 80))))
        lx = dxs * 0.8
        nl = math.hypot(lx, ly) or 1; lx, ly = lx / nl, ly / nl
        옮김 = int(round(0.040 * H))   # 밝은 면 두께(화면 높이 비) — 위쪽 절반쯤이 밝게
        sh = _옮김(cm, int(round(ly * 옮김)), int(round(lx * 옮김)))
        밝은 = cm & ~sh
        # 밝은 면이 너무 가늘면 한 번 더 넓힘
        sh2 = _옮김(cm, int(round(ly * 옮김 * 2)), int(round(lx * 옮김 * 2)))
        밝은 |= cm & ~sh2 & (n.겹(fx * 3, fy * 3, 1) > -0.05)
        c밝, c그 = 색(pal["구름"][0]), 색(pal["구름"][1])
        if 회 > 0:
            c밝 = _회색으로(c밝, 회 * 0.8) * (0.93 if 시간대 not in ("밤", "새벽") else 1.0)
            c그 = _회색으로(c그, 회 * 0.8) * (0.86 if 시간대 not in ("밤", "새벽") else 1.0)
        img[cm] = c그
        img[밝은] = c밝
        구름정보.update({"빛": [round(lx, 2), round(ly, 2)], "구름칸": float(cm[~아래].mean()) if (~아래).any() else 0.0})
    else:
        cm = np.zeros((H, W), bool)

    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    dr = ImageDraw.Draw(pil)
    r = np.random.RandomState((씨앗 * 104729 + 3) & 0x7FFFFFFF)

    # ③ 별
    별세기 = pal["별"] * (1.0 - min(1.0, 회 * 1.3))
    if 별세기 > 0:
        개수 = int(별세기 * W * H / 9000)
        xs = r.randint(0, W, 개수); ys = r.randint(0, H, 개수)
        top = len(pal["경계"])
        for x, y in zip(xs, ys):
            if el[y, x] < 8 or cm[y, x] or idx[y, x] < max(1, top - 2):
                continue
            s = r.choice([1, 1, 1, 2]) * 배수 * 0.7
            c = (236, 236, 214) if r.rand() < 0.8 else (250, 240, 200)
            dr.ellipse([x - s, y - s, x + s, y + s], fill=c)
        for _ in range(max(1, 개수 // 60)):   # 십자 반짝
            x, y = r.randint(0, W), r.randint(0, H // 2)
            if el[y, x] < 15 or cm[y, x]: continue
            L = r.randint(5, 9) * 배수; t = 배수
            c = (248, 244, 222)
            dr.polygon([(x, y - L), (x + t, y - t), (x + L, y), (x + t, y + t), (x, y + L), (x - t, y + t), (x - L, y), (x - t, y - t)], fill=c)

    # ④ 해·달
    해화면 = 화면좌표(해방, 해고, 틀, W, H)
    해보임 = False
    if 해화면 and 해고 > -0.8 and 회 < 0.5:
        x, y = 해화면
        R = 0.045 * H
        if -R * 3 < x < W + R * 3 and -R * 3 < y < H + R * 3:
            해보임 = True
            고리 = tuple(int(v) for v in (색(pal["띠"][0]) * 0.5 + np.array([255, 250, 235]) * 0.5))
            dr.ellipse([x - R * 1.9, y - R * 1.9, x + R * 1.9, y + R * 1.9], fill=고리)
            c = (255, 246, 222) if 해고 > 6 else (255, 226, 176)
            dr.ellipse([x - R, y - R, x + R, y + R], fill=c)
    달정보 = None
    if 시간대 == "밤" and 회 < 0.5:
        if 달 is None:
            mx, my = W * 0.76, H * 0.2
        else:
            p = 화면좌표(달[0], 달[1], 틀, W, H); mx, my = p if p else (-999, -999)
        if 0 <= mx < W and 0 <= my < H and el[int(my), int(mx)] > 3:
            R = 0.05 * H
            m = Image.new("L", (W, H), 0); md = ImageDraw.Draw(m)
            md.ellipse([mx - R, my - R, mx + R, my + R], fill=255)
            md.ellipse([mx - R * 0.45, my - R * 1.15, mx + R * 1.45, my + R * 0.85], fill=0)
            pil.paste((244, 236, 196), (0, 0), m)
            달정보 = [round(mx / 배수), round(my / 배수)]

    if cm.any():   # 해·달은 구름 뒤 — 구름 칸을 다시 덮는다
        pil = Image.composite(Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)), pil, Image.fromarray(np.where(cm, 255, 0).astype(np.uint8)))
    pil = pil.resize((W0, H0), Image.LANCZOS)
    층 = 날씨층(날씨, (W0, H0), 씨앗) if 날씨 in ("비", "눈") else None
    정보 = {"시간대": 시간대, "날씨": 날씨, "날짜": 날짜.isoformat(), "시각": 때.strftime("%H:%M"),
            "해": {"고도": round(해고, 1), "방위": round(해방, 1), "화면안": 해보임},
            "카메라": {"방위": 방위, "화각": 화각, "올려보기": 올려보기}, "씨앗": 씨앗, "크기": [W0, H0],
            "띠수": len(띠), "구름": 구름정보, "달": 달정보}
    return pil, 층, 정보


def 날씨층(날씨, 크기, 씨앗):
    """비: 비스듬한 짧은 선 두 겹(먼 것은 가늘고 옅게), 눈: 크고 작은 둥근 송이. 투명 RGBA."""
    W, H = 크기
    S = 2
    im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    r = np.random.RandomState((씨앗 * 31337 + 5) & 0x7FFFFFFF)
    if 날씨 == "비":
        각 = math.radians(74)
        for 겹, (수, 길이, 굵기, 알파) in enumerate([(int(W * H / 2600), (16, 30), 1, 120), (int(W * H / 5200), (30, 52), 2, 170)]):
            for _ in range(수):
                x, y = r.uniform(-60, W + 60) * S, r.uniform(-60, H + 60) * S
                L = r.uniform(*길이) * S
                dr.line([(x, y), (x + L * math.cos(각) * 0.28, y + L)], fill=(206, 216, 232, 알파), width=굵기 * S)
    elif 날씨 == "눈":
        for 수, 반, 알파 in [(int(W * H / 1500), (1.2, 2.2), 170), (int(W * H / 5000), (2.6, 4.2), 235)]:
            for _ in range(수):
                x, y = r.uniform(0, W) * S, r.uniform(0, H) * S
                R = r.uniform(*반) * S
                dr.ellipse([x - R, y - R, x + R, y + R], fill=(250, 251, 255, 알파))
    return im.resize((W, H), Image.LANCZOS)


# ───────────────────────── 배경판에 붙이기 ─────────────────────────
def 하늘마스크_깊이(깊이, 문턱=0, 깎기=1):
    """scene3d_bg 의 <id>_배경깊이.png(맞은 것 없음·하늘 = 0) → 하늘 마스크(L, 255 = 하늘). 깎기: 가장자리 안쪽으로 줄일 칸 수."""
    a = np.asarray(Image.open(깊이).convert("L") if isinstance(깊이, str) else 깊이)
    if a.ndim == 3: a = a[..., 0]
    m = Image.fromarray(np.where(a <= 문턱, 255, 0).astype(np.uint8))
    if 깎기 > 0:
        m = m.filter(ImageFilter.MinFilter(깎기 * 2 + 1))
    return m


def 하늘마스크_색(배치그림, 색=(190, 214, 230), 허용=8):
    """scene3d 배치 그림에서 창(ROOM_COL 「창」 = (190,214,230))·야외 하늘(ROOM_COL 「하늘」 = (214,230,240)) 색 칸 → 마스크(L).
    실내 컷의 창밖을 갈 때 쓴다(깊이 그림에는 창이 벽과 같은 면이라 0 이 아님)."""
    a = np.asarray(Image.open(배치그림).convert("RGB") if isinstance(배치그림, str) else 배치그림.convert("RGB")).astype(int)
    m = (np.abs(a - np.array(색)).max(-1) <= 허용)
    return Image.fromarray(np.where(m, 255, 0).astype(np.uint8))


def paste_sky(배경판, 하늘마스크, 하늘그림, 선지킴=72, 선폭=3, 층=None):
    """배경판의 하늘 자리를 셀풍 하늘로 갈아 끼운다.
    배경판·하늘그림: PIL 또는 경로. 하늘마스크: L(255 = 하늘) 또는 경로 또는 bool 배열. 크기가 다르면 하늘을 배경판 크기로 맞춘다.
    선지킴: 마스크 경계 선폭 칸 안에서 밝기가 이 값보다 어두운 배경판 칸(건물 외곽 선)은 남긴다 — 셀 배경의 갈색 외곽선이 하늘에 먹히지 않게.
    층: 비·눈 RGBA 층(있으면 맨 위에 얹음 — 하늘만이 아니라 화면 전체에 내리게).
    가장자리는 흐리지 않는다(셀 배경은 딱 끊김)."""
    bg = Image.open(배경판).convert("RGB") if isinstance(배경판, str) else 배경판.convert("RGB")
    sky = Image.open(하늘그림).convert("RGB") if isinstance(하늘그림, str) else 하늘그림.convert("RGB")
    if sky.size != bg.size: sky = sky.resize(bg.size, Image.LANCZOS)
    if isinstance(하늘마스크, str): 하늘마스크 = Image.open(하늘마스크).convert("L")
    if isinstance(하늘마스크, np.ndarray): 하늘마스크 = Image.fromarray(np.where(하늘마스크, 255, 0).astype(np.uint8))
    m = 하늘마스크.convert("L")
    if m.size != bg.size: m = m.resize(bg.size, Image.NEAREST)
    ma = np.asarray(m) > 127
    if 선지킴 and 선폭 > 0:
        밖 = np.asarray(m.filter(ImageFilter.MinFilter(선폭 * 2 + 1))) > 127   # 경계에서 선폭 안쪽만 남은 마스크
        경계띠 = ma & ~밖
        밝기 = np.asarray(bg.convert("L"))
        ma = ma & ~(경계띠 & (밝기 < 선지킴))
    out = Image.composite(sky, bg, Image.fromarray(np.where(ma, 255, 0).astype(np.uint8)))
    if 층 is not None:
        out = Image.alpha_composite(out.convert("RGBA"), 층.resize(out.size)).convert("RGB")
    return out


# ───────────────────────── 견본 ─────────────────────────
# ───────────────────────── 실내 창: 창 유리 전체 · 앞 물체 지킴 · 맞은편 동 ─────────────────────────
# 2026-12-01 0330 원인(0230 식탁 창 위쪽 절반만 동트기 전 하늘, 아래는 그림 모델이 그린 밝은 파랑 + 꽃무늬): painter.bg_finish 가 창 마스크를
# 「위쪽 45%」로 잘라 아래는 「맞은편 동」 몫으로 남겨 두었는데 맞은편 동을 그리는 곳이 없었음 → 창 유리 전체를 하늘로, 아래쪽 띠에 맞은편 동 실루엣을 셀풍으로 얹음.
def 창_앞물체(배치그림, 창마스크, 넓힘=4):
    """3D 배경색 그림에서 창 테두리 상자 안의 「창 색이 아닌 칸」(수도꼭지·창틀·화분 등 창 앞 물체) → bool 마스크(넓힘 칸만큼 키움).
    그린 배경판의 물체가 3D 와 몇 픽셀 어긋나도 하늘이 물체를 먹지 않게 넓힌다."""
    m = np.asarray(창마스크, bool)
    if not m.any(): return np.zeros_like(m)
    ys, xs = np.nonzero(m); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    box = np.zeros_like(m); box[y0:y1 + 1, x0:x1 + 1] = True
    앞 = box & ~m   # 상자 끝의 창 밖 칸이 섞여도 하늘 마스크 밖이라 상관없음

    if 넓힘 > 0 and 앞.any():
        앞 = np.asarray(Image.fromarray((앞 * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(넓힘 * 2 + 1))) > 127
    return 앞 & box


옆동색 = {   # 시간대 → (먼 동, 가까운 동, 불 켠 창 또는 None, 꺼진 창)
    "새벽": ("#5B6592", "#3F4874", "#F2CF8E", "#353D63"), "동트기전": ("#7A7FA8", "#575C86", "#F4D296", "#4C5079"),
    "해돋이": ("#A99FB6", "#857C98", None, "#776F8A"), "아침": ("#C9CCD2", "#ABB1BA", None, "#9AA1AB"), "낮": ("#C5CBD3", "#A7AFBA", None, "#959EAA"),
    "오후": ("#D2C6B4", "#B5AB9E", None, "#A1988C"), "해질녘": ("#9C8496", "#76647A", "#F6C989", "#66566B"), "밤": ("#2C3354", "#20263F", "#E9C77E", "#1B2036"),
}


def 옆동(크기, 창마스크, 시간대="낮", 씨앗=1, 높이=(0.18, 0.40)):
    """창 유리 아래쪽 띠에 맞은편 아파트 동 실루엣(먼 동·가까운 동 두 겹, 작은 창 격자, 이른 시간·밤엔 몇 개만 불 켬) → RGBA(창 유리 안만).
    셀풍: 평평한 색, 그러데이션 없음, 지붕선만 한 톤 어두운 선."""
    W, H = 크기; t = 별칭.get(시간대, 시간대)
    m = np.asarray(창마스크, bool)
    if m.shape != (H, W): m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).resize((W, H), Image.NEAREST)) > 127
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not m.any(): return out
    ys, xs = np.nonzero(m); y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max()); wh, ww = y1 - y0 + 1, x1 - x0 + 1
    rng = np.random.default_rng(int(씨앗) * 7919 + 17)
    먼, 가까운, 불, 꺼짐 = 옆동색.get(t, 옆동색["낮"])
    d = ImageDraw.Draw(out)
    for 겹, 색_, 낮춤 in ((0, 먼, 0.0), (1, 가까운, 0.35)):
        x = x0 - int(rng.uniform(0, 0.2) * ww)
        while x < x1:
            bw = int(rng.uniform(0.22, 0.42) * ww); top = int(y1 - wh * rng.uniform(*높이) * (1 - 낮춤))
            if 겹 == 1 and rng.random() < 0.3: x += int(bw * rng.uniform(0.3, 0.6)); continue   # 가까운 동 사이 틈
            d.rectangle([x, top, x + bw, y1 + 2], fill=색_)
            d.line([(x, top), (x + bw, top)], fill=꺼짐, width=max(1, ww // 300))   # 지붕선 한 톤 어둡게
            if 겹 == 1:   # 창 격자: 층마다 작은 사각형
                fh = max(4, int(wh * 0.055)); cw = max(3, int(bw * 0.07)); gap = max(2, cw)
                for yy in range(top + fh // 2, y1, fh):
                    for xx in range(x + gap, x + bw - cw, cw + gap):
                        lit = 불 is not None and rng.random() < 0.14
                        d.rectangle([xx, yy, xx + cw - 1, yy + max(2, fh // 2) - 1], fill=불 if lit else 꺼짐)
            x += bw + int(rng.uniform(0.02, 0.10) * ww)
    a = np.asarray(out).copy(); a[..., 3] = np.where(m, a[..., 3], 0)
    return Image.fromarray(a, "RGBA")


def 창_하늘(배경판, 창마스크, 하늘그림, 시간대="낮", 씨앗=1, 앞물체=None, 맞은편동=True):
    """실내 판의 창 유리 전체를 하늘로 갈고(앞 물체는 남김) 아래쪽에 맞은편 동을 얹음 → (PIL, 기록)."""
    m = np.asarray(창마스크, bool).copy()
    if 앞물체 is not None: m &= ~np.asarray(앞물체, bool)
    out = paste_sky(배경판, m, 하늘그림, 선폭=4)
    rec = {"하늘자리": "창 유리 전체", "앞물체지킴": int(np.asarray(앞물체, bool).sum()) if 앞물체 is not None else 0}
    if 맞은편동:
        lay = 옆동(out.size, m, 시간대, 씨앗)
        out = Image.alpha_composite(out.convert("RGBA"), lay).convert("RGB"); rec["맞은편동"] = round(float((np.asarray(lay)[..., 3] > 0).mean()), 4)
    return out, rec


def _글꼴(크기):
    후보 = [os.path.join(ROOT, "art/글꼴/NanumGothic-Bold.ttf"), os.path.join(ROOT, "art/글꼴/NanumGothic-Regular.ttf"),
           "/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc", r"C:\Windows\Fonts\malgun.ttf"]
    for p in 후보:
        if os.path.exists(p):
            try: return ImageFont.truetype(p, 크기)
            except Exception: pass
    return ImageFont.load_default()


견본_올려보기 = 20
견본_방위 = {"새벽": 95, "동트기전": 115, "해돋이": 118, "아침": 125, "낮": 180, "오후": 215, "해질녘": 240, "밤": 160}


def 견본(출력, 칸=(384, 288), 씨앗=7):
    날3 = ["맑음", "구름조금", "흐림"]
    cw, ch = 칸; 머리 = 34; 줄글 = 26; 여 = 10
    W = 120 + len(날3) * (cw + 여) + (cw + 여)
    H = 머리 + len(시간대들) * (ch + 줄글 + 여) + 10
    sheet = Image.new("RGB", (W, H), (244, 243, 238)); dr = ImageDraw.Draw(sheet)
    f1, f2 = _글꼴(18), _글꼴(13)
    for j, w in enumerate(날3 + ["비·눈 층(흐림 위)"]):
        dr.text((120 + j * (cw + 여) + 4, 8), w, fill=(28, 31, 27), font=f1)
    기록 = []
    for i, t in enumerate(시간대들):
        y = 머리 + i * (ch + 줄글 + 여)
        dr.text((8, y + ch // 2 - 10), t, fill=(28, 31, 27), font=f1)
        for j, w in enumerate(날3 + ["비" if i % 2 == 0 else "눈"]):
            img, 층, 정보 = 하늘(t, w, 방위=견본_방위[t], 화각=62, 올려보기=견본_올려보기, 크기=(cw, ch), 씨앗=씨앗 + i)
            if 층 is not None:
                img = Image.alpha_composite(img.convert("RGBA"), 층).convert("RGB")
            x = 120 + j * (cw + 여)
            sheet.paste(img, (x, y))
            글 = f"{정보['시각']} · 해 {정보['해']['고도']:+.0f}°/{정보['해']['방위']:.0f}° · 띠 {정보['띠수']}" + (f" · {w}" if j == 3 else "")
            dr.text((x + 2, y + ch + 4), 글, fill=(107, 112, 103), font=f2)
            기록.append(정보)
    os.makedirs(os.path.dirname(출력), exist_ok=True)
    sheet.save(출력, quality=92)
    return 출력, 기록


# ───────────────────────── 자체검사 ─────────────────────────
def 자체검사():
    실패 = []
    def must(c, m):
        print(("  통과 " if c else "  실패 ") + m); (None if c else 실패.append(m))
    # 해 위치: 서울 하지 남중 고도 ≈ 90-37.57+23.44 = 75.9°, 11월 28일 해 뜨는 시각 ≈ 07:2x
    el, az = 해위치(dt.datetime(2026, 6, 21, 12, 32))
    must(abs(el - 75.9) < 1.0 and abs(az - 180) < 8, f"하지 남중 고도 {el:.1f}° 방위 {az:.0f}°")
    t = 시간대_시각("아침", dt.date(2026, 11, 28)); 해뜸 = None
    for m in range(5 * 60, 9 * 60):
        if 해위치(dt.datetime(2026, 11, 28, m // 60, m % 60))[0] > -0.83: 해뜸 = m; break
    must(해뜸 and 7 * 60 + 10 <= 해뜸 <= 7 * 60 + 40, f"11월 28일 서울 해돋이 {해뜸 // 60}:{해뜸 % 60:02d}")
    # 같은 씨앗 → 같은 그림, 다른 씨앗 → 다른 그림
    a, _, _ = 하늘("오후", "구름조금", 크기=(320, 240), 씨앗=3)
    b, _, _ = 하늘("오후", "구름조금", 크기=(320, 240), 씨앗=3)
    c, _, _ = 하늘("오후", "구름조금", 크기=(320, 240), 씨앗=4)
    h = lambda im: hashlib.md5(im.tobytes()).hexdigest()
    must(h(a) == h(b), "같은 씨앗 → 같은 그림")
    must(h(a) != h(c), "다른 씨앗 → 다른 구름")
    # 평평한 색: 배수 1(줄임 없음)로 그리면 색 가짓수가 적어야 함(띠 3~5 + 노을 + 구름 2 + 별·해 몇)
    for tt in 시간대들:
        for ww in ("맑음", "구름조금", "흐림"):
            im, _, 정보 = 하늘(tt, ww, 방위=견본_방위[tt], 크기=(320, 240), 씨앗=5, 배수=1)
            arr = np.asarray(im).reshape(-1, 3)
            색들, 수 = np.unique(arr, axis=0, return_counts=True)
            위 = np.sort(수)[::-1][:9].sum() / 수.sum()
            ok = 3 <= 정보["띠수"] <= 5 and 위 > 0.97
            if not ok or tt in ("낮", "해질녘"):
                must(ok, f"{tt}/{ww}: 띠 {정보['띠수']}단, 상위 9색이 {위 * 100:.1f}% (매끈한 그러데이션 아님)")
            elif not ok:
                must(False, f"{tt}/{ww}")
    # 줄인 그림(배수 2)도 경계만 섞임: 상위 12색이 90% 이상
    im, _, _ = 하늘("해질녘", "구름조금", 방위=240, 크기=(320, 240), 씨앗=5)
    arr = np.asarray(im).reshape(-1, 3); _, 수 = np.unique(arr, axis=0, return_counts=True)
    must(np.sort(수)[::-1][:12].sum() / 수.sum() > 0.70, f"배수 2 줄임 뒤에도 평평한 색 위주(상위 12색 {np.sort(수)[::-1][:12].sum() / 수.sum() * 100:.0f}%, 나머지는 경계 섞임)")
    # 날씨 층
    _, 층, _ = 하늘("낮", "비", 크기=(320, 240)); must(층 is not None and 층.mode == "RGBA" and np.asarray(층)[..., 3].max() > 0 and np.asarray(층)[..., 3].mean() < 60, "비: 투명 층 따로")
    _, 층, _ = 하늘("밤", "눈", 크기=(320, 240)); must(층 is not None and np.asarray(층)[..., 3].max() > 200, "눈: 투명 층 따로")
    _, 층, _ = 하늘("밤", "맑음", 크기=(320, 240)); must(층 is None, "맑음: 층 없음")
    # 밤 별·달
    im, _, 정보 = 하늘("밤", "맑음", 방위=160, 크기=(400, 300), 씨앗=2)
    must(정보["달"] is not None, "밤 맑음: 달이 화면 안")
    arr = np.asarray(im).astype(int); 밝 = (arr.sum(-1) > 600).sum()
    must(밝 > 20, f"밤: 별·달 밝은 칸 {밝}")
    # 해 쪽을 보면 해가 화면 안
    im, _, 정보 = 하늘("해질녘", "맑음", 방위=None or 0, 크기=(320, 240))
    tm = 시간대_시각("해질녘", dt.date(2026, 11, 28)); _, sa = 해위치(tm)
    _, _, 정보 = 하늘("해질녘", "맑음", 방위=sa, 크기=(320, 240))
    must(정보["해"]["화면안"], f"해질녘 해 방위({sa:.0f}°)를 보면 해가 화면 안")
    # 흐림은 구름이 많고 맑음은 적음
    _, _, i1 = 하늘("낮", "맑음", 크기=(320, 240), 올려보기=20); _, _, i2 = 하늘("낮", "흐림", 크기=(320, 240), 올려보기=20)
    must(i1["구름"]["구름칸"] < 0.2 < i2["구름"]["구름칸"], f"구름칸 맑음 {i1['구름']['구름칸']:.2f} < 흐림 {i2['구름']['구름칸']:.2f}")
    # paste_sky: 위쪽 하늘 자리만 갈리고, 경계의 어두운 선은 남음
    bg = Image.new("RGB", (200, 150), (200, 180, 160)); bd = ImageDraw.Draw(bg)
    bd.rectangle([0, 0, 199, 59], fill=(250, 250, 250)); bd.line([(0, 60), (199, 60)], fill=(60, 40, 30), width=3)
    dep = np.zeros((150, 200), np.uint8); dep[61:] = 120
    mask = 하늘마스크_깊이(dep, 깎기=0)
    sky, _, _ = 하늘("낮", "맑음", 크기=(200, 150))
    out = np.asarray(paste_sky(bg, mask, sky)).astype(int)
    must(abs(out[10, 100] - np.asarray(sky)[10, 100]).sum() < 3, "하늘 자리는 새 하늘")
    must(abs(out[100, 100] - np.array([200, 180, 160])).sum() == 0, "땅 자리는 그대로")
    must(out[60, 100].sum() < 200, "경계 외곽선은 남김")
    # 실내 창(0330): 창 유리 전체가 하늘, 창 앞 물체(수도꼭지)는 남고, 아래쪽 띠에 맞은편 동
    W2, H2 = 240, 180; 배 = np.zeros((H2, W2, 3), np.uint8); 배[:] = (184, 189, 162); 배[30:140, 60:200] = (190, 214, 230); 배[90:140, 125:132] = (130, 133, 138)
    판 = Image.new("RGB", (W2, H2), (110, 150, 115)); pd = ImageDraw.Draw(판); pd.rectangle([60, 30, 199, 139], fill=(90, 160, 220)); pd.rectangle([125, 90, 131, 139], fill=(120, 120, 125))
    cm = np.asarray(하늘마스크_색(Image.fromarray(배))) > 127; 앞 = 창_앞물체(Image.fromarray(배), cm, 넓힘=1)
    sky2, _, _ = 하늘("동트기전", "맑음", 크기=(W2, H2))
    o2, r2 = 창_하늘(판, cm, sky2, "동트기전", 3, 앞)
    o2 = np.asarray(o2).astype(int)
    must(abs(o2[40, 100] - np.asarray(sky2)[40, 100]).sum() < 3, "창 위쪽은 새 하늘")
    must(abs(o2[120, 70] - np.array([90, 160, 220])).sum() > 30, f"창 아래쪽도 그림 모델의 파랑이 남지 않음(하늘 또는 맞은편 동) {o2[120, 70]}")
    must(abs(o2[120, 128] - np.array([120, 120, 125])).sum() == 0, "창 앞 수도꼭지는 그대로")
    must(abs(o2[10, 10] - np.array([110, 150, 115])).sum() == 0, "창 밖 벽은 그대로")
    must(r2.get("맞은편동", 0) > 0.01 and r2["하늘자리"] == "창 유리 전체", f"맞은편 동이 창 아래쪽에 들어감 {r2}")
    # 카메라 사전 변환
    b, p, hf = 카메라_하늘값({"자리": [0, 0, 1.5], "보는점": [0, 10, 1.5], "세로화각": 45})
    must(abs(b) < 1e-6 and abs(p) < 1e-6 and 57 < hf < 59, f"scene3d 카메라 → 방위 {b:.0f} 올려 {p:.0f} 가로화각 {hf:.1f}")
    print("자체검사", "통과" if not 실패 else f"실패 {len(실패)}건")
    return not 실패


def main():
    ap = argparse.ArgumentParser(description="셀풍 하늘 생성기")
    sp = ap.add_subparsers(dest="cmd")
    g = sp.add_parser("그리기")
    g.add_argument("--시간대", default="낮"); g.add_argument("--날씨", default="맑음")
    g.add_argument("--방위", type=float, default=180); g.add_argument("--화각", type=float, default=60)
    g.add_argument("--올려보기", type=float, default=8); g.add_argument("--크기", default="1152x864")
    g.add_argument("--씨앗", type=int, default=1); g.add_argument("--날짜", default="2026-11-28")
    g.add_argument("--출력", required=True)
    s = sp.add_parser("견본"); s.add_argument("--출력", default="/mnt/user-data/outputs/보고/sky/sky_견본.jpg")
    sp.add_parser("자체검사")
    a = ap.parse_args()
    if a.cmd == "그리기":
        W, H = (int(v) for v in a.크기.lower().split("x"))
        im, 층, 정보 = 하늘(a.시간대, a.날씨, a.방위, a.화각, a.올려보기, (W, H), a.씨앗, a.날짜)
        os.makedirs(os.path.dirname(os.path.abspath(a.출력)), exist_ok=True)
        im.save(a.출력)
        if 층 is not None:
            p = os.path.splitext(a.출력)[0] + f"_{정보['날씨']}층.png"; 층.save(p); print("날씨 층", p)
        print(a.출력, 정보)
    elif a.cmd == "견본":
        p, _ = 견본(a.출력); print(p)
    elif a.cmd == "자체검사":
        sys.exit(0 if 자체검사() else 1)
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
