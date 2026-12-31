# -*- coding: utf-8 -*-
r"""「주방 과대(R17)」가 왜 걸렸는지 원본 평면도와 대조해 가른다 (2026-12-29 못 올린 85점 이상 10,883개 분석).
   눈으로 본 24개 가운데 18개는 도면이 맞았다: 작은 집은 원본부터 주방·식당이 거실보다 넓고, 벽 없이 트인 거실·주방은 가른 줄이 가상선이라 낱개 넓이에 뜻이 없다.
   진짜 틀린 것(침실이 주방에 먹힘 · 발코니가 붙음)은 주방 칸의 원본 바닥색으로 가린다.
   문턱은 공개된 1,492개 표본의 분포에서 왔다: 주방 마루비 5% 0.50 · 방바닥 덩어리 99% 0.7㎡ · 크림 99% 0.89㎡ · 하늘 99% 0.10㎡ · (거실+주방)/전용 95% 0.505
   look(d, im, area) → (막는 까닭 목록, 거실과 트인 길이 m)      reasons(d, im, area) → 막는 까닭 목록([] 이면 R17 을 풀어도 됨)
   이것만 통과했다고 열지 않는다. 칸마다의 바닥색 대조(window_cause)와 방 이름 대조(room_text)도 같이 통과해야 한다."""
import cv2, numpy as np
import window_cause as wc
from plan_check import _struct
VER = '1'      # 규칙을 바꾸면 올린다


def look(d, im, area):
    if im is None or im.shape[:2] != (d['H'], d['W']): return ['원본 그림 크기 다름'], 0
    mm = d['mmpp']; H, W = d['H'], d['W']; sq = mm * mm / 1e6; R = [q for q in d['rooms'] if len(q.get('pts') or []) >= 3]
    ar = lambda q: abs(cv2.contourArea(np.array(q['pts'], np.float32))) * sq
    fill = lambda q: cv2.fillPoly(np.zeros((H, W), np.uint8), [np.array(q['pts'], np.int32)], 1)
    K = [q for q in R if q.get('kind') == '주방']; L = [q for q in R if q.get('kind') == '거실']
    if len(K) != 1: return ['주방 칸이 하나가 아님'], 0
    if not area: return ['전용면적 모름'], 0
    k = ar(K[0]); l = sum(map(ar, L)); C = wc.floor(im); km = fill(K[0]); e = cv2.erode(km, np.ones((5, 5), np.uint8)) > 0; n = max(1, int(e.sum())); o = []
    share = lambda c: float((C[e] == c).sum()) / n
    x = cv2.morphologyEx(((C == wc.BEIGE) & e).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    blob = max([int(s[4]) for s in cv2.connectedComponentsWithStats(x)[2][1:]] or [0]) * sq
    if share(wc.WOOD) < .5: o.append('주방 바닥이 마루가 아님')
    if blob > 1.5: o.append('주방 칸 안에 방바닥')
    if share(wc.CREAM) * k > .8: o.append('주방 칸 안에 발코니 바닥')
    if share(wc.BLUE) * k > .6: o.append('주방 칸 안에 욕실 바닥')
    if not L:
        if k > .35 * area: o.append('거실 없이 주방이 큼')
        return o, 0
    if (k + l) / area > .50: o.append('거실+주방 합이 큼')
    lm = np.zeros((H, W), np.uint8)
    for q in L: lm |= fill(q)
    S = cv2.dilate(_struct(d['그림'], mm, H, W), np.ones((3, 3), np.uint8)) > 0; r = int(np.ceil(200 / mm)) + 2; ke = np.ones((2 * r + 1, 2 * r + 1), np.uint8)
    band = (cv2.dilate(km, ke) > 0) & (cv2.dilate(lm, ke) > 0); op = float((band & ~S).sum()) / (2 * r + 1) * mm / 1000
    if op < 1.0 and k > max(20, .20 * area): o.append('벽으로 나뉜 주방이 큼')
    return o, op


def reasons(d, im, area): return look(d, im, area)[0]


def loose(rooms, op):
    """거실과 1m 넘게 벽 없이 트인 주방: 두 칸을 가른 줄은 임의라고 적는다(낱개 넓이를 따로 쓰지 말 것 — room_apply.py 머리말)"""
    if op >= 1.0:
        for q in rooms:
            if q.get('kind') in ('주방', '거실'): q['경계'] = '임의'
