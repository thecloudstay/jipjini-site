# -*- coding: utf-8 -*-
r"""「창 없는 방(R8)」이 왜 걸렸는지 원본 평면도와 대조해 가른다 (2026-12-26 대표 승인 — 85점 넘고 R8 에만 걸린 평형을 골라 열기).
   눈으로 본 100개: 걸린 까닭의 74%는 원본 그림에 그 방 창이 아예 그려져 있지 않은 것(복도 쪽 침실 등)이라 변환이 틀린 게 아니다.
   나머지는 진짜 창을 놓쳤거나, 방에 발코니가 붙어 버렸거나, 계단실 같은 세대 밖 칸이 방으로 들어온 것이다.
   통과 조건 = 원본에도 창이 없음(방이 벽 없이 발코니로 뚫려 있지 않음) + 칸마다 이름과 원본 바닥색이 맞음.
     바닥색: 방 베이지 · 거실·주방 마루 · 욕실 하늘 · 발코니 크림 타일 · 세대 밖 흰색/회색. 색이 다른 칸은 잘못 읽은 칸이다.
   고른 뒤 새로 뽑은 100개 눈검사: 큰 틀림 4개(4%). 그 4개의 까닭도 아래에 더했다. 고르기 전 100개는 34개(34%)였다.
   2026-12-26 독립 감사 뒤 더한 것: 침실 칸이 3.5㎡보다 작으면 붙박이장·싱크대·글자 조각이거나 쪼개진 방이다(감사가 짚은 10개가 원본 대조에서 모두 틀림)
   2026-12-29 지나친 두 곳을 품: 이름이 다용도실·실외기실 따위인 발코니의 바닥색, 칸 바로잡기가 원본 글자로 이름을 붙인 칸의 「세대 밖」(눈검사 16개 중 도면이 맞은 것 12개)
   reasons(d, img, r8, area) → 막는 까닭 목록([] 이면 열어도 됨)"""
import re
import cv2, numpy as np
VER = '4'      # 규칙을 바꾸면 올린다(저장해 둔 판정을 다시 한다)
UTIL = re.compile('다용도실|실외기실|대피공간|테라스|세탁실|보일러실')      # 발코니로 세지만 바닥이 크림 타일이 아닌 칸
MIN_BED = 3.5  # 침실로 볼 수 있는 가장 작은 칸(㎡)
WHITE, GRAY, BLUE, CREAM, BEIGE, WOOD, BROWN, DARK, ETC = range(9)


def floor(im):
    """화소마다 원본 바닥색 종류"""
    m = cv2.medianBlur(im, 3).astype(int); b, g, r = m[..., 0], m[..., 1], m[..., 2]; mx, mn, ch = m.max(2), m.min(2), r - b
    ra = (g - b) / np.maximum(1, ch); o = np.full(im.shape[:2], ETC, np.uint8)
    o[(ch > 14) & (ch <= 110) & (mx > 150)] = BEIGE
    o[(ch >= 16) & (ch <= 38) & (mx > 205) & (ra <= .66)] = CREAM      # 크림 타일은 붉은 쪽(비 .62), 방 바닥은 노란 쪽(.71~.80)
    o[(ch > 110) & (mx > 120)] = WOOD
    o[(ch > 25) & (mx <= 175) & (mx > 90) & (ch <= 80)] = BROWN
    o[(b - r >= 5) & (mn > 170)] = BLUE
    ne = (np.abs(r - b) <= 6) & (mx - mn <= 8)
    o[ne & (mx >= 247)] = WHITE; o[ne & (mx < 247) & (mx >= 120)] = GRAY; o[mx < 90] = DARK
    return o


def walls(G, mm, H, W):
    m = np.zeros((H, W), np.uint8)
    for ax, a, b, c, t in G['벽선']:
        h = max(1.5, t / mm / 2)
        cv2.rectangle(m, *(((int(a) - 1, int(c - h)), (int(b) + 1, int(c + h))) if ax == 'h' else ((int(c - h), int(a) - 1), (int(c + h), int(b) + 1))), 1, -1)
    for ax, x0, y0, x1, y1 in G['샷시']: cv2.rectangle(m, (x0, y0), (x1, y1), 1, -1)
    for q in G['문']: cv2.line(m, (int(q['x1']), int(q['y1'])), (int(q['x2']), int(q['y2'])), 1, 5)
    for k in ('사선벽', '사선창'):
        for x1, y1, x2, y2, t in G.get(k) or []: cv2.line(m, (int(x1), int(y1)), (int(x2), int(y2)), 1, max(3, int(round(t / mm))))
    for P in G.get('벽윤곽') or []: cv2.fillPoly(m, [np.array(P, np.int32)], 1)
    return m


def measure(d, im, r8):
    H, W = im.shape[:2]; G = d['그림']; mm = d['mmpp']; C = floor(im); R = []; ok = lambda q: len(q.get('pts') or []) >= 3
    fill = lambda q: cv2.fillPoly(np.zeros((H, W), np.uint8), [np.array(q['pts'], np.int32)], 1)
    cov, lab, bal = (np.zeros((H, W), np.uint8) for _ in range(3))
    for i, q in enumerate(d['rooms']):
        if not ok(q): continue
        m = fill(q); cov |= m; lab[m > 0] = i + 1
        if q.get('kind') == '발코니': bal |= m
        e = cv2.erode(m, np.ones((5, 5), np.uint8)); e = e if e.sum() > 30 else m; n = max(1, int(e.sum()))
        R.append((q.get('name'), q.get('kind'), float(m.sum()) * mm * mm / 1e6, [float((C[e > 0] == k).sum()) / n for k in range(9)]))
    free = cv2.dilate(cov, np.ones((7, 7), np.uint8)) == 0; miss = {}      # 어느 칸에도 안 든 바닥(종류마다 가장 큰 덩어리 ㎡)
    for k in (CREAM, BLUE, BEIGE, WOOD):
        x = ((C == k) & free).astype(np.uint8)
        for op in (cv2.MORPH_CLOSE, cv2.MORPH_OPEN): x = cv2.morphologyEx(x, op, np.ones((5, 5), np.uint8))
        miss[k] = max([int(s[4]) for s in cv2.connectedComponentsWithStats(x)[2][1:]] or [0]) * mm * mm / 1e6
    wall = cv2.dilate(walls(G, mm, H, W), np.ones((3, 3), np.uint8)); g = max(3, int(500 / mm)); gap = 0      # 창 없는 방이 벽 없이 발코니로 뚫린 길이(m)
    for i, q in enumerate(d['rooms']):
        if q.get('name') not in r8 or not ok(q): continue
        P = q['pts']; L = 0
        for (x1, y1), (x2, y2) in zip(P, P[1:] + P[:1]):
            n = int(max(abs(x2 - x1), abs(y2 - y1)))
            if n < 2: continue
            h = np.hypot(x2 - x1, y2 - y1); nx, ny = (y2 - y1) / h, -(x2 - x1) / h
            for t in range(n):
                x, y = x1 + (x2 - x1) * t / n, y1 + (y2 - y1) * t / n
                for sg in (1, -1):
                    hit = False
                    for o in range(2, g + 1):
                        X, Y = int(round(x + nx * o * sg)), int(round(y + ny * o * sg))
                        if not (0 <= X < W and 0 <= Y < H) or (o <= 4 and lab[Y, X] == i + 1) or wall[Y, X]: break
                        if bal[Y, X] or (C[Y, X] == CREAM and not cov[Y, X]): hit = True; break
                    if hit: L += 1; break
        gap = max(gap, L * mm / 1000)
    dg = sum(np.hypot(x2 - x1, y2 - y1) for x1, y1, x2, y2, t in G.get('사선벽') or []) * mm / 1000
    return R, miss, gap, float(dg)


def reasons(d, im, r8, area):
    if im is None or im.shape[:2] != (d['H'], d['W']): return ['원본 그림 크기 다름']
    R, miss, gap, dg = measure(d, im, set(r8)); o = []; kitchen = 0; read = {q.get('name') for q in d['rooms'] if q.get('근거') == '글자'}      # 원본에 적힌 글자로 이름을 붙인 칸
    for nm, kd, a, c in R:
        f = lambda why: o.append('%s(%s)' % (why, nm)); big = a >= 1
        if kd == '주방': kitchen += a
        if kd == '방' and a < MIN_BED: f('조각 방')
        if kd == '방' and big:
            if c[CREAM] * a > .6 and c[CREAM] > .05: f('발코니 합쳐짐')
            if c[BEIGE] + c[CREAM] + c[BROWN] < .5: f('방 바닥 아님')
        elif kd == '거실' and big:
            if c[WOOD] < .35 and c[BEIGE] <= .6: f('거실 바닥 아님')
            if c[CREAM] * a > 1 and c[CREAM] > .12: f('발코니 합쳐짐')
        elif kd == '주방' and big:
            if c[WOOD] < .25: f('주방 바닥 아님')
            if c[CREAM] * a > .4: f('발코니 합쳐짐')
        elif kd == '욕실':
            if a >= .8 and c[BLUE] < .2: f('욕실 바닥 아님')
        elif kd == '발코니' and big:
            if c[CREAM] < .4 and not UTIL.search(str(nm)): f('발코니 바닥 아님')
            if c[WOOD] * a > .6: f('실내를 발코니로')
        elif kd == '피트':
            if a >= .5 and c[CREAM] * a > .2: f('발코니 누락')
            elif a >= .6 and c[BLUE] > .3: f('욕실 누락')
        elif kd not in ('방', '거실', '주방', '발코니', '공용'):
            if kd == '현관' and c[WOOD] * a > 4: f('마루를 현관으로')
            if c[BLUE] * a > .35 and c[BLUE] > .15: f('욕실 누락')
            if c[CREAM] * a > 1: f('발코니 누락')
            if kd != '현관' and a >= 3 and c[WHITE] + c[GRAY] > .6 and nm not in read: f('세대 밖일 수 있는 칸')
    if kitchen < min(4, .1 * area): o.append('주방 없음')
    for k, lim, why in ((CREAM, 1.0, '발코니 누락'), (BLUE, .6, '욕실 누락'), (BEIGE, 1.5, '방 누락'), (WOOD, 2.5, '마루 누락')):
        if miss[k] > lim: o.append(why)
    if dg > 4: o.append('사선 벽')
    if gap > .5: o.append('창 놓침')
    return o


def shape(d, area, kind):
    """바닥색을 보기 전에 갖춰야 할 최소 구조. 모자란 것 목록"""
    G = d.get('그림') or {}; mm = d.get('mmpp') or 0; K = [q.get('kind') for q in d.get('rooms') or []]; o = []
    if not mm or len(G.get('벽선') or []) < 10: o.append('벽선 모자람')
    if not G.get('샷시') or not G.get('문'): o.append('창·문 없음')
    if '욕실' not in K or '방' not in K or not {'거실', '주방'} & set(K): o.append('방·욕실·거실 모자람')
    s = sum(abs(cv2.contourArea(np.array(q['pts'], np.float32))) for q in d.get('rooms') or [] if len(q.get('pts') or []) >= 3 and q.get('kind') not in ('발코니', '공용', '피트')) * mm * mm / 1e6
    if not area or not .8 <= s / area <= 1.25: o.append('넓이 합')
    if kind != '평면': o.append('평면 그림 아님')
    return o
