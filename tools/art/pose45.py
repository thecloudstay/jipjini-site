# -*- coding: utf-8 -*-
r"""4.5등신 자세 뼈대 그림 만들기 — 자세 제어(오픈포즈)에 넣는 뼈대를 규격서 비율 그대로 여러 자세로 만든다.

2026-11-30 대표 「갑자기 성인·실사가 돼서 귀여운 느낌이 사라짐, 성장해 버림」(판13).
원인: 앉기·옆걸음처럼 서기 뼈대(서기_45.png)가 없는 자세는 뼈대를 빼고 그렸더니, 그림 모델 기본 비율(7~8등신 어른)로 돌아갔다.
고침: 서기_45.png 의 마디 길이(머리·몸통·팔·다리)를 그대로 써서 자세만 바꾼 뼈대를 만든다. 모든 인물 그림에 뼈대를 건다.

  python pose45.py            → D:\art_train\자세\ 에 앉기_45.png · 차마시기_45.png · 옆걷기_45.png · 달리기_45.png · 손흔들기_45.png
"""
import math, os, sys
from PIL import Image, ImageDraw

W, H = 832, 1216
OUT = r"D:\art_train\자세" if os.name == "nt" else os.path.join(os.path.dirname(os.path.abspath(__file__)), "자세_시험")
# 오픈포즈 표준 그리기(controlnet_aux 와 같은 마디 순서·색)
LIMBS = [(1, 2), (1, 5), (2, 3), (3, 4), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (14, 16), (0, 15), (15, 17)]
COLORS = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85), (0, 255, 170),
          (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]
# 서기_45.png 에서 잰 마디 길이(픽셀)
NECK_NOSE, SHO, UARM, FARM, TORSO, HIP, THIGH, SHIN = 113, 112, 145, 133, 295, 58, 220, 225

def P(x, y): return (float(x), float(y))
def go(a, deg, ln):   # deg: 아래쪽이 0, 시계 반대(화면 오른쪽)로 +
    r = math.radians(deg); return P(a[0] + ln * math.sin(r), a[1] + ln * math.cos(r))

def head(neck, side=0, dx=0):
    nose = P(neck[0] + dx, neck[1] - NECK_NOSE)
    k = {0: nose}
    if side >= 0: k[15] = P(nose[0] + 38, nose[1] - 27); k[17] = P(nose[0] + 88, nose[1] - 14)
    if side <= 0: k[14] = P(nose[0] - 38, nose[1] - 27); k[16] = P(nose[0] - 88, nose[1] - 14)
    if side == 1: k[15] = P(nose[0] - 20, nose[1] - 27); k[17] = P(nose[0] - 70, nose[1] - 10)   # 오른쪽을 보는 옆모습: 보이는 눈·귀 하나
    return k

def front(neck, hipy, arms, legs):
    k = {1: neck, 2: P(neck[0] - SHO, neck[1] + 27), 5: P(neck[0] + SHO, neck[1] + 27), 8: P(neck[0] - HIP, hipy), 11: P(neck[0] + HIP, hipy)}
    k.update(head(neck))
    (ra, rf), (la, lf) = arms
    k[3] = go(k[2], ra, UARM); k[4] = go(k[3], rf, FARM); k[6] = go(k[5], la, UARM); k[7] = go(k[6], lf, FARM)
    (rt, rs), (lt, ls) = legs
    k[9] = go(k[8], rt[0], rt[1]); k[10] = go(k[9], rs, SHIN); k[12] = go(k[11], lt[0], lt[1]); k[13] = go(k[12], ls, SHIN)
    return k

def side(neck, arms, legs):
    """오른쪽을 보는 옆모습. 어깨·엉덩이가 겹친다."""
    k = {1: neck, 2: P(neck[0] - 6, neck[1] + 27), 5: P(neck[0] + 6, neck[1] + 27)}
    hip = P(neck[0] - 8, neck[1] + TORSO); k[8] = P(hip[0] - 5, hip[1]); k[11] = P(hip[0] + 5, hip[1])
    k.update(head(neck, side=1, dx=28))
    (ra, rf), (la, lf) = arms
    k[3] = go(k[2], ra, UARM); k[4] = go(k[3], rf, FARM); k[6] = go(k[5], la, UARM); k[7] = go(k[6], lf, FARM)
    (rt, rs), (lt, ls) = legs
    k[9] = go(k[8], rt, THIGH); k[10] = go(k[9], rs, SHIN); k[12] = go(k[11], lt, THIGH); k[13] = go(k[12], ls, SHIN)
    return k

def fit(k):
    """발끝이 아래 여백 위에 오도록, 몸 가운데가 화면 가운데에 오도록 옮긴다."""
    xs = [p[0] for p in k.values()]; ys = [p[1] for p in k.values()]
    dx = W / 2 - (min(xs) + max(xs)) / 2; dy = 1090 - max(ys)
    return {i: P(p[0] + dx, p[1] + dy) for i, p in k.items()}

def draw(k, path):
    im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
    for i, (a, b) in enumerate(LIMBS):
        if a in k and b in k:
            c = tuple(int(v * 0.6) for v in COLORS[i])
            d.line([k[a], k[b]], fill=c, width=8)
    for i in range(18):
        if i in k: x, y = k[i]; d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=COLORS[i])
    im.save(path)

def mannequin(k, path):
    """4.5등신 마네킹 깊이 그림 — 뼈대(관절 자리)만으로는 머리 크기·몸 두께를 그림 모델이 정해 등신이 무너짐.
    머리(뼈대 마디 길이로 잰 4.5등신 머리 크기)·몸통·팔다리 두께를 덩어리로 그려 깊이 제어로 함께 건다(2026-11-30 대표 「등신 배율이 무너진다, 고정」)."""
    im = Image.new("RGB", (W, H), (0, 0, 0)); d = ImageDraw.Draw(im)
    g = lambda i: k.get(i)
    def limb(a, b, w, c=170):
        if g(a) and g(b): d.line([g(a), g(b)], fill=(c, c, c), width=w); r = w // 2; [d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=(c, c, c)) for p in (g(a), g(b))]
    if all(g(i) for i in (2, 5, 8, 11)):
        d.polygon([g(2), g(5), g(11), g(8)], fill=(185, 185, 185))
    if g(1) and g(8) and g(11):   # 옆모습에서도 몸통이 보이게 목→엉덩이 가운데 굵은 덩어리
        hm = ((g(8)[0] + g(11)[0]) / 2, (g(8)[1] + g(11)[1]) / 2); d.line([g(1), hm], fill=(185, 185, 185), width=105)
        d.ellipse([hm[0] - 52, hm[1] - 52, hm[0] + 52, hm[1] + 52], fill=(185, 185, 185))
    limb(1, 2, 60, 185); limb(1, 5, 60, 185)
    for a, b, w in ((2, 3, 44), (3, 4, 38), (5, 6, 44), (6, 7, 38), (8, 9, 66), (9, 10, 52), (11, 12, 66), (12, 13, 52)): limb(a, b, w)
    for wr in (4, 7):
        if g(wr): x, y = g(wr); d.ellipse([x - 24, y - 24, x + 24, y + 24], fill=(170, 170, 170))
    nose = g(0) or (g(1) and (g(1)[0], g(1)[1] - NECK_NOSE))
    if nose:   # 머리: 서기_45 에서 잰 4.5등신 머리 높이 216 → 반지름 세로 108·가로 95, 중심은 코보다 조금 위
        x, y = nose; d.ellipse([x - 95, y - 10 - 108, x + 95, y - 10 + 108], fill=(215, 215, 215))
        if g(1): limb(1, 0, 46, 195)
    im.save(path)

def draw_both(k, path):
    draw(k, path); mannequin(k, path[:-4] + "_깊이.png")

POSES = {
    # 서기_45 와 같은 마디로 자세만 바꿈
    "앉기_45": front(P(416, 485), 780, ((10, -5), (-10, 5)), (((8, 75), 0), ((-8, 75), 0))),
    "차마시기_45": front(P(416, 485), 780, ((15, 115), (-15, -115)), (((8, 75), 0), ((-8, 75), 0))),
    "손흔들기_45": front(P(416, 345), 640, ((10, -5), (140, 175)), (((3, THIGH), 0), ((-3, THIGH), 0))),
    # 감정 연기 자세(2026-11-30 대표 「신체와 얼굴 감정이 부조화」) — 애니메이션 연기 원칙: 감정은 팔·어깨·무게중심으로 먼저 보인다
    "화남_45": front(P(430, 360), 655, ((-30, 55), (30, -55)), (((-14, THIGH), 4), ((14, THIGH), -4))),          # 주먹 쥐고 팔꿈치 벌림, 다리 벌려 버팀, 앞으로 숙임
    "놀람_45": front(P(405, 345), 640, ((-60, -150), (60, 150)), (((-6, THIGH), 0), ((10, THIGH), -6))),          # 두 손 들어 올림, 몸 뒤로 젖힘, 한 발 물러섬
    "당황_45": front(P(416, 350), 640, ((10, 175), (-10, -175)), (((4, THIGH), -6), ((-4, THIGH), 6))),           # 두 손 볼에, 무릎 안쪽으로 모음
    "기쁨_45": front(P(416, 345), 640, ((-12, -170), (50, -40)), (((-5, THIGH), 0), ((12, THIGH), -8))),          # 한 손 얼굴 옆(브이), 한 손 허리, 짝다리
    "슬픔_45": front(P(416, 375), 650, ((18, 160), (-18, -160)), (((2, THIGH), 0), ((-2, THIGH), 0))),            # 두 손 눈가로, 어깨·고개 숙임
    "졸림_45": front(P(416, 345), 640, ((-5, 0), (165, 178)), (((3, THIGH), 0), ((-3, THIGH), 0))),               # 한 팔 위로 기지개
    "옆걷기_45": side(P(416, 345), ((-20, -10), (20, 35)), ((20, 0), (-18, -25))),
    "달리기_45": side(P(430, 345), ((-45, 30), (45, 150)), ((55, 10), (-30, -100))),
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, k in POSES.items():
        draw_both(fit(k), os.path.join(OUT, name + ".png")); print("만듦", name)
