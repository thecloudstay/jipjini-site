# -*- coding: utf-8 -*-
r"""거실과 주방을 가르는 줄 다시 잡기 (2026-12-28, 「주방 과대」로 막힌 주택형을 원본대로 바로잡는 일).
   원인: 거실과 주방이 벽 없이 이어진 평면에서 방 읽기가 두 이름 글자의 가운데쯤을 갈랐다. 그래서 현관 앞 통로와 거실 일부가 주방에 들어가
         원본에 11.6㎡ 로 적힌 주방이 17.0㎡ 가 되었다.
   고침: 넓이 숫자는 보지 않는다. 원본에 그려진 것만 본다.
     ① 근거 = 원본의 주방 글자, 원본의 개수대·가스대(흰·갈색 띠 안에 작은 기호가 둘 이상). 거실 글자도 있어야 한다. 근거가 없으면 손대지 않는다
     ② 거실+주방 바닥의 꺾인 모서리(벽 끝·방 모서리)에서 마주 보는 벽까지 그은 줄 가운데, 주방 글자·개수대와 거실 글자를 갈라놓는 줄만 고른다.
        여럿이면 주방 글자가 토막의 한가운데에 가장 가까운 줄(원본은 방 이름을 방 가운데에 적는다)
     ③ 그런 모서리가 없으면 개수대 띠가 끝나는 자리에서 가른다. 그것도 두 글자 사이가 아니면 손대지 않는다
     ④ 주방 쪽에 남은 통로(글자·개수대가 없고 현관에 닿거나 다른 방 문이 둘 이상 달린 토막)를 같은 방법으로 뗀다. 거실과 2m 넘게 트였으면 거실, 아니면 복도
   원본에 주방 넓이가 적힌 47개로 견준 오차(가운데값): 고치기 전 61%, 고친 뒤 12%. 여러 줄 가운데 고르는 잣대도 이 그림들로 정했다
   날마다 올리기(publish_pc.py)는 이 파일을 부르지 않는다. 이미 열린 주택형에는 쓰지 않는다.
   split(im, d, 글자) → (새 도면 자료 또는 None, 한 일이나 까닭)   d 는 room_fix.fix 를 거친 자료"""
import copy, os, sys
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import room_fix as rf, window_cause as wc
MIN_K, MIN_L, MIN_W = 3.0, 6.0, 1.8      # 갈라진 주방·거실이 이보다 작거나(㎡) 주방 토막의 폭이 이보다 좁으면(m, 싱크대와 설 자리) 가른 자리가 잘못된 것이다


def counters(im, U, mm, T):
    """개수대·가스대 띠: 바닥이 아닌 흰·갈색 띠 안에 작은 기호(0.12~0.75m)가 둘 이상 → [칸 화소]"""
    C = wc.floor(im); H, W = U.shape; v = im.max(2).astype(int); txt = np.zeros((H, W), bool)
    for t, s, b in T or []: txt[max(0, b[1] - 2):b[3] + 3, max(0, b[0] - 2):b[2] + 3] = True
    m = U & ~np.isin(C, (wc.WOOD, wc.BEIGE, wc.CREAM, wc.BLUE)) & ~txt; k = max(3, int(220 / mm)) | 1
    m = cv2.morphologyEx(cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)), cv2.MORPH_OPEN, np.ones((k, k), np.uint8)) > 0; o = []
    g = cv2.morphologyEx(im.min(2), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)); bg = cv2.medianBlur(im.min(2), 15).astype(int); ink = (bg - im.min(2).astype(int) > 40) & ~txt
    for z, a in rf.pieces(m, .45e6 / mm / mm):
        q = ink & (cv2.erode(z.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0); n, l, st, _ = rf.comp(q, 8)
        hit = [j for j in range(1, n) if 120 <= max(st[j, 2], st[j, 3]) * mm <= 750 and min(st[j, 2], st[j, 3]) * mm >= 60 and st[j, 4] >= 5]
        if len(hit) >= 2: o.append(z)
    return o


def corners(U, mm):
    """바닥 칸의 안으로 꺾인 모서리마다 두 변을 늘인 줄 → [(길이, (x0,y0,x1,y1))]"""
    H, W = U.shape; o = []; e = max(2.0, 130 / mm); cs, hi = cv2.findContours(U.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    for c, h in zip(cs, hi[0] if hi is not None else []):
        if cv2.contourArea(c) < .15e6 / mm / mm: continue
        P = cv2.approxPolyDP(c, e, True).reshape(-1, 2).astype(int)
        for x, y in P:
            r = max(4, int(180 / mm)); z = U[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1]
            if z.size == 0 or z.mean() < .62: continue      # 안으로 꺾인 모서리는 둘레의 3/4 가 바닥이다
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                # 모서리에서 바로 바닥으로 나가는 쪽, 그 반대쪽은 벽이라야 변을 늘인 줄이다
                bx, by = x - dx * r, y - dy * r; f = [(x + dx * t, y + dy * t) for t in (r, 2 * r)]
                if not all(0 <= a < W and 0 <= b < H and U[b, a] for a, b in f): continue
                side = [U[min(H - 1, max(0, by + dx * s)), min(W - 1, max(0, bx + dy * s))] for s in (-r // 2, r // 2)]
                if all(side): continue
                X, Y = x + dx * r, y + dy * r
                while 0 <= X < W and 0 <= Y < H and U[Y, X]: X += dx; Y += dy
                L = abs(X - x) + abs(Y - y)
                if L * mm >= 700: o.append((L, (x - dx * 3, y - dy * 3, X + dx * 2, Y + dy * 2)))
    return sorted(o)


def cut(U, q):
    m = U.astype(np.uint8).copy(); cv2.line(m, q[:2], q[2:], 0, 2); return rf.comp(m, 4)


def split(im, d, T):
    if not isinstance(T, list): return None, '글자 없음'
    mm = d['mmpp']; H, W = im.shape[:2]; px = 1e6 / mm / mm; R = d['rooms']; ok = lambda q: len(q.get('pts') or []) >= 3; M = {i: rf.fill(q['pts'], H, W) for i, q in enumerate(R) if ok(q)}
    words = rf.words_of(T); ks = lambda h: {k for _, k in h}; KW = [(x, y) for x, y, h in words if '주방' in ks(h) and '거실' not in ks(h)]; LW = [(x, y) for x, y, h in words if '거실' in ks(h)]
    base = [i for i in M if R[i]['kind'] in ('거실', '주방')]
    if not base: return None, '거실·주방 칸 없음'
    near = lambda m, p: m[max(0, int(p[1]) - 9):int(p[1]) + 10, max(0, int(p[0]) - 9):int(p[0]) + 10].mean() > .3
    hallm = [i for i in M if R[i]['kind'] == '복도']; use = base + hallm      # 복도도 같은 바닥이라 함께 놓고 모서리를 찾은 뒤 그대로 돌려놓는다
    V = np.zeros((H, W), bool)
    for i in use: V |= M[i]
    others = np.zeros((H, W), bool)
    for i in M:
        if i not in use: others |= M[i]
    wall = rf.opn(im.max(2) < 100, 4) | (wc.walls(dict(d['그림'], 문=[]), mm, H, W) > 0)
    U = (cv2.morphologyEx(V.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)) > 0) & ~others & ~wall; k = max(3, int(200 / mm)) | 1; U = rf.opn(U, k)
    n, l, st, _ = rf.comp(U)
    if n < 2: return None, '바닥 칸 없음'
    KW = [p for p in KW if near(U, p)]; LW = [p for p in LW if near(U, p)]
    if not LW: return None, '거실 글자 없음'
    b = np.bincount(np.concatenate([l[max(0, int(y) - 9):int(y) + 10, max(0, int(x) - 9):int(x) + 10].ravel() for x, y in LW]), minlength=n); b[0] = 0; U = l == int(b.argmax())
    KW = [p for p in KW if near(U, p)]; S = [z & U for z in counters(im, U, mm, T) if (z & U).sum() > .3 * px]
    if not KW and not S: return None, '주방 글자와 개수대가 거실과 이어진 바닥에 없음'
    if KW and S: S2 = [z for z in S if min(np.hypot(*(np.argwhere(z)[:, ::-1] - np.array(p)).T).min() for p in KW) * mm < 2600]; S = S2 or S
    if not KW and len(S) > 1: return None, '개수대로 보이는 띠가 여럿'
    def seat(l, n, p): q = l[max(0, int(p[1]) - 9):int(p[1]) + 10, max(0, int(p[0]) - 9):int(p[0]) + 10].ravel(); b = np.bincount(q, minlength=n); b[0] = 0; return int(b.argmax()) if b.any() else 0
    def judge(l, n, st):
        """주방 근거가 모두 한 토막에, 거실 글자가 모두 다른 토막에 있으면 (주방 토막, 거실 토막)"""
        a = {seat(l, n, p) for p in KW}
        for z in S:
            b = np.bincount(l[z], minlength=n); b[0] = 0; j = int(b.argmax())
            if b[j] < .85 * max(1, b.sum()): return None
            a.add(j)
        c = {seat(l, n, p) for p in LW}
        return (a.pop(), c.pop()) if len(a) == 1 and len(c) == 1 and a != c and 0 not in a | c else None
    how = ''; K = None; door = [((q['x1'] + q['x2']) / 2, (q['y1'] + q['y2']) / 2) for q in d['그림'].get('문') or [] if isinstance(q, dict)]; ent = np.zeros((H, W), bool); g = 2 * int(330 / mm) + 1; halls = []
    for i in M:
        if R[i]['kind'] == '현관': ent |= M[i]
    def passage(z):
        q = rf.dil(z, g); return (q & ent).sum() > .05 * px or sum(q[min(H - 1, max(0, int(y))), min(W - 1, max(0, int(x)))] for x, y in door) >= 2
    def off(z):
        """원본은 방 이름을 방 한가운데 적는다: 주방 글자가 이 토막의 가운데에서 벗어난 정도(가로·세로 크기로 나눔)"""
        if not KW: return z.sum() / px / 100
        ys, xs = np.where(z & ~cnt); x0, x1 = np.percentile(xs, (2, 98)); y0, y1 = np.percentile(ys, (2, 98)); x, y = np.mean(KW, 0); return abs(x - (x0 + x1) / 2) / (x1 - x0 + 1) + abs(y - (y0 + y1) / 2) / (y1 - y0 + 1)
    def slim(z):
        ys, xs = np.where(z); return z.sum() / (max(np.ptp(xs), np.ptp(ys)) + 1) * mm < MIN_W * 1000
    cnt = np.any(S, 0) if S else np.zeros((H, W), bool); cand = []; seen = set()
    for L, q in corners(U, mm):
        n, l, st, _ = cut(U, q); r = judge(l, n, st)
        if not r or st[r[0], 4] < MIN_K * px or st[r[1], 4] < MIN_L * px or int(st[r[0], 4]) in seen: continue
        z = l == r[0]; seen.add(int(z.sum()))
        if not slim(z): cand.append((z, L, []))
        for L2, q2 in corners(z, mm):
            n, l2, st2, _ = cut(z, q2); a = {seat(l2, n, p) for p in KW}
            for y in S: b = np.bincount(l2[y & z], minlength=n); b[0] = 0; a |= {j for j in range(1, n) if b[j] > .1 * max(1, b.sum())}
            if len(a) != 1 or 0 in a: continue
            j = a.pop(); rest = [i for i in range(1, n) if i != j and st2[i, 4] > .8 * px]
            if st2[j, 4] >= MIN_K * px and rest and all(passage(l2 == i) for i in rest) and int(st2[j, 4]) not in seen and not slim(l2 == j): seen.add(int(st2[j, 4])); cand.append((l2 == j, L, [l2 == i for i in rest]))
    if cand:
        SC = lambda c: off(c[0]) + .1 * len(c[2])      # 원본에 넓이가 적힌 그림으로 견줌: 가장 짧은 줄·가장 작은 토막보다 이 잣대가 덜 틀렸다
        K, L, halls = min(cand, key=SC); how = '모서리 %.1fm' % (L * mm / 1000)
    if K is None:
        if not S or not KW: return None, '가를 모서리가 없고 개수대로도 못 가름'
        z = np.any(S, 0); ys, xs = np.where(z); kx, ky = np.mean(KW, 0); lx, ly = np.mean(LW, 0); best = None
        for ax, a, b, lo, hi in ((0, kx, lx, xs.min(), xs.max()), (1, ky, ly, ys.min(), ys.max())):
            if abs(a - b) * mm < 1500: continue
            c = hi + 2 if b > a else lo - 2; t = (c - a) / (b - a)
            if .1 <= t <= .85 and (best is None or abs(a - b) > best[0]): best = (abs(a - b), ax, int(c))
        if best is None: return None, '개수대 끝이 두 글자 사이가 아님'
        _, ax, c = best; line = (c, 0, c, H) if ax == 0 else (0, c, W, c); n, l, st, _ = cut(U, line); r = judge(l, n, st)
        if not r or st[r[0], 4] < MIN_K * px or st[r[1], 4] < MIN_L * px: return None, '개수대 끝에서 갈리지 않음'
        K = l == r[0]; how = '개수대 끝'
    # 자료에 적기
    Lm = U & ~rf.dil(K, 3); own = {}; hm = np.zeros((H, W), bool)
    for z in halls: hm |= z
    kept = []
    for i in hallm:
        if any(near(M[i], p) for p in KW + LW): continue
        for z, a in rf.pieces(rf.opn(M[i] & Lm & ~hm, 5), .5 * px): kept.append(z); hm |= z
    Lp = sorted(rf.pieces(Lm & ~hm, .3 * px), key=lambda q: -q[1]); live = [z for z, a in Lp if any(near(z, p) for p in LW)]
    if len(live) != 1: return None, '거실이 갈라짐'
    live = live[0]; rest = [z for z, a in Lp if z is not live] + halls
    changed = True
    while changed:      # 거실과 폭 넓게(2m 넘게) 이어진 통로는 거실에 둔다(원본도 거실 넓이에 넣는다). 좁게 이어졌거나 떨어진 것만 복도
        changed = False
        for z in list(rest):
            t = (rf.dil(z, 9) & live).sum() / 4
            if t * mm >= 2000: live = live | z; rest = [y for y in rest if y is not z]; changed = True
    live = cv2.morphologyEx(live.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)) > 0; live &= ~rf.dil(K, 1) & ~others
    for z in kept:      # 원래 「복도」였어도 거실과 2m 넘게 트여 있으면 거실이다
        if (rf.dil(z, 9) & live).sum() / 4 * mm >= 2000: live = cv2.morphologyEx((live | z).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)) > 0; live &= ~rf.dil(K, 1) & ~others
        else: rest.append(z)
    for z in rest: live &= ~z
    e = copy.deepcopy(d); G = e['그림']; cells = {c.get('i'): c for c in G.get('칸') or []}; path = lambda P: 'M' + 'L'.join('%.1f %.1f' % tuple(p) for p in P) + 'Z'; new = []; nc = []
    def row(z, k, nm, src):
        P = rf.outline(z, mm)
        if not P: return
        q = {a: b for a, b in (R[src] if src is not None else {}).items() if a not in ('w', 'd')}; X = np.array(P); q.update(name=nm, kind=k, pts=P, area=rf.area(P, mm)); q['근거'] = '글자' if k != '복도' and any(near(z, p) for p in (KW if k == '주방' else LW)) else '기호' if k == '주방' else '바닥 무늬'
        if src is not None and 'w' in R[src]: q.update(w=round(float(np.ptp(X[:, 0])) * mm / 1000, 1), d=round(float(np.ptp(X[:, 1])) * mm / 1000, 1))
        q['경계'] = '임의'; new.append((q, src, True))
    ki = next((i for i in base if R[i]['kind'] == '주방'), None); li = next((i for i in base if R[i]['kind'] == '거실'), None)
    for i, q in enumerate(R):
        if i in use:
            if i == li or (li is None and i == use[0]): row(live, '거실', '거실', li)
            if i == ki or (ki is None and i == use[0]): row(K, '주방', '주방', ki)
            left = M[i] & ~U & ~wall
            for z, a in rf.pieces(rf.opn(left, k), .5 * px): return None, '거실·주방 칸이 떨어진 두 곳에 있음'
        else: new.append((q, i, False))
    names = {q['name'] for q, _, _ in new}
    for z in rest:
        if z.sum() < .5 * px: continue
        nm = '복도'; t = 2
        while nm in names: nm = '복도%d' % t; t += 1
        names.add(nm); row(z, '복도', nm, None)
    e['rooms'] = [q for q, _, _ in new]
    for j, (q, i, ch) in enumerate(new):
        c = dict(cells.get(i) or {}, i=j)
        if ch or not c.get('d'): c['d'] = path(q['pts']) if len(q.get('pts') or []) >= 3 else None
        if c.get('d'): nc.append(c)
    if G.get('칸') is not None: G['칸'] = nc
    rf.tally(e); return e, how + ('' if S else ' · 개수대 못 봄') + (' · 통로 %d곳 뗌' % len(halls) if halls else '')


HOME = {'드레스룸', '수납', '대피공간', '실외기실', '다용도실', '발코니', '알파룸', '현관', '욕실', '방', '거실', '주방', '복도'}


def indoor(im, d, T, q):
    """「세대 밖일 수 있는 칸」이 집 안이라는 증거(없으면 ''). 원본 글자가 먼저, 글자가 없으면 집 안쪽 방에서 이 칸으로 난 문·미닫이.
       계단·승강기 기호가 있거나 원본에 공용 글자가 있으면 문이 있어도 집 안으로 보지 않는다"""
    mm = d['mmpp']; H, W = im.shape[:2]; m = rf.fill(q['pts'], H, W)
    if q['kind'] in (rf.OUTSIDE, '공용'): return ''
    ks = {k for x, y, h in rf.words_of(T if isinstance(T, list) else []) for _, k in h if m[max(0, int(y) - 5):int(y) + 6, max(0, int(x) - 5):int(x) + 6].mean() > .4}
    if rf.OUTSIDE in ks: return ''
    if ks & HOME: return '글자'
    wall = rf.opn(im.max(2) < 100, 4); X, _ = rf.crosses(im, wall); near = rf.dil(m, 2 * int(250 / mm) + 1)
    if any(m[a[1]:a[3], a[0]:a[2]].mean() > .3 for a in rf.combs(im, wall)): return ''
    if any(900 <= min(a[2] - a[0], a[3] - a[1]) * mm and near[a[1]:a[3], a[0]:a[2]].mean() > .25 for a in X): return ''
    g = max(9, int(330 / mm)); ring = rf.dil(m, 2 * g + 1); inn = np.zeros((H, W), bool); ent = np.zeros((H, W), bool)
    for r in d['rooms']:
        if r is q or len(r.get('pts') or []) < 3: continue
        if r['kind'] in ('방', '거실', '주방', '복도', '드레스룸', '욕실', '알파룸', '발코니'): inn |= rf.fill(r['pts'], H, W)
        elif r['kind'] in ('현관', rf.OUTSIDE, '공용'): ent |= rf.fill(r['pts'], H, W)
    G = d['그림']; P = [((a['x1'] + a['x2']) / 2, (a['y1'] + a['y2']) / 2) for a in G.get('문') or [] if isinstance(a, dict)] + [((a[1] + a[3]) / 2, (a[2] + a[4]) / 2) for a in G.get('샷시') or []]
    for x, y in P:
        x, y = int(x), int(y)
        if not (0 <= x < W and 0 <= y < H and ring[y, x]): continue
        s = np.s_[max(0, y - g):y + g + 1, max(0, x - g):x + g + 1]
        if inn[s].mean() > .12 and ent[s].mean() < .05: return '안쪽 문'
    return ''
