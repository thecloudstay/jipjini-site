# -*- coding: utf-8 -*-
r"""방 칸 바로잡기 — 원본 바닥 무늬·벽·글자로 칸의 자리와 종류를 다시 맞춘다 (2026-12-27 마루 견적 실사 지적).
   원인 넷:
     ① 방 읽기가 세대 밖(계단실·승강기 앞·공용 복도)을 닫힌 칸이라는 까닭만으로 방·욕실·기타로 셌다
     ② 방 다각형이 벽·바닥 무늬를 넘어 옆 공간까지 먹거나(현관이 복도·욕실까지), 두 다각형이 같은 바닥을 나눠 가졌다(겹침)
     ③ 글자가 두 줄(드레/스룸, 다용/도실)이면 이름을 못 읽어 「기타」로 남았다
     ④ 마루 바닥의 좁은 칸(복도)을 방·기타로 셌다
   고침: 화소마다 주인 칸을 하나만 두는 판을 만들고(겹침이 생길 수 없다), 벽으로 닫힌 칸과 원본 바닥 무늬가 어긋난 자리만 주인을 바꾼 뒤,
         바뀐 칸만 다각형을 다시 딴다. 어긋나지 않은 칸은 꼭짓점을 그대로 둔다. 방 목록의 차례는 바꾸지 않는다(그림 자료의 「칸」이 차례로 가리킨다) — 새 칸은 끝에 붙인다.
   fix(im, d, words) → (새 도면 자료, 한 일 목록)   words = [[글자, 믿음, [x0,y0,x1,y1]] …] (없으면 무늬만으로)"""
import copy, json, os, re, sys
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.dirname(HERE)]
import window_cause as wc
VER = '2'
KINDS = json.load(open(os.path.join(HERE, 'room_kinds.json'), encoding='utf-8'))      # 종류 → {마루, 합, 옛종류}
OUTSIDE = '세대 밖'
NONE, WOOD, BED, CREAM, BLUE, CHECK, NEU = range(7)
CLS_KIND = {CREAM: '발코니', BLUE: '욕실', CHECK: '현관'}
FLOOR_OK = {'거실': {WOOD, BED}, '주방': {WOOD, BED}, '복도': {WOOD, BED}, '방': {BED, WOOD}, '드레스룸': {BED, NEU, WOOD}, '알파룸': {BED, WOOD, NEU}, '수납': {NEU, BED, WOOD},
            '발코니': {CREAM, NEU}, '욕실': {BLUE, NEU}, '현관': {CHECK, NEU}, '피트': {NEU}, '실외기실': {NEU, CREAM}, '대피공간': {NEU, CREAM}, '다용도실': {NEU, CREAM}, '기타': {NEU, BED, WOOD}, OUTSIDE: {NEU}}
WORD = [(re.compile(p), n, k) for p, n, k in (
    ('보조', '보조주방', '다용도실'),
    ('대피', '대피공간', '대피공간'), ('실외|외기', '실외기실', '실외기실'), ('다용|도실$', '다용도실', '다용도실'), ('보일러|보일', '보일러실', '다용도실'), ('세탁', '세탁실', '다용도실'),
    ('드레|드렉|드렐|스룸|옷방', '드레스룸', '드레스룸'), ('파우|더룸|우더', '파우더룸', '드레스룸'), ('팬트|펜트|트리$', '팬트리', '수납'), ('현관창|창고|수납', '창고', '수납'),
    ('알파|^파룸', '알파룸', '알파룸'), ('가족|멀티|취미|작업|놀이|서재', '알파룸', '알파룸'), ('계단|승강|엘리|ELEV|EV홀|공용|^홀$|^ELE', '공용', OUTSIDE), ('^전실', '전실', '현관'), ('^복도', '복도', '복도'),
    ('테라', '테라스', '발코니'), ('발코|발콘|베란|콘니|박코|^니$', '발코니', '발코니'), ('욕실|화장|샤워', '욕실', '욕실'), ('현관', '현관', '현관'),
    ('거실', '거실', '거실'), ('주방|식당|부엌', '주방', '주방'), ('침실|안방|^방$|침설', '방', '방'))]


def words_of(T):
    o = []
    for t, s, b in T or []:
        t = re.sub(r'\s', '', t)
        if s < .5 or not t: continue
        hit = [(n, k) for p, n, k in WORD if p.search(t)]
        if hit: o.append(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, hit))
    return o


K3 = (np.ones((3, 3), np.uint8), np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], np.uint8))
def comp(m, n4=4): return cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=n4)
def box(m, k): return cv2.boxFilter(m.astype(np.float32), -1, (k, k))
def dil(m, k): return cv2.dilate(m.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
def ero(m, k): return cv2.erode(m.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
def opn(m, k): return cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((k, k), np.uint8)) > 0
def fill(P, H, W): return cv2.fillPoly(np.zeros((H, W), np.uint8), [np.array(P, np.int32)], 1) > 0


def checker(im):
    """현관 바둑판: 흰·회색 네모가 가로·세로 두 방향으로 모두 바뀌는 자리"""
    g = im.max(2).astype(int); n = (im.max(2).astype(int) - im.min(2) <= 12) & (g >= 222)
    dx = np.zeros_like(n); dy = np.zeros_like(n)
    dx[:, 2:-2] = np.abs(g[:, 4:] - g[:, :-4]) >= 11; dy[2:-2] = np.abs(g[4:] - g[:-4]) >= 11
    a = box(dx & n, 21); b = box(dy & n, 21); c = box(n, 21)
    return (a > .17) & (b > .17) & (c > .7) & n


def combs(im, wall):
    """계단: 같은 길이의 짧은 가는 선이 일정한 간격으로 여럿 나란한 자리 → [(x0,y0,x1,y1)]"""
    v = im.max(2); th = ((v < 150) & ~dil(wall, 3)).astype(np.uint8); out = []
    for t in (0, 1):
        a = th if t == 0 else th.T.copy()
        s = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((1, 11), np.uint8)); n, l, st, _ = comp(s, 8); L = [tuple(int(z) for z in q) for q in st[1:] if q[3] <= 3 and 11 <= q[2] <= 80]
        used = set()
        for i, q in enumerate(sorted(L, key=lambda q: q[1])):
            if q in used: continue
            run = [q]
            for r in sorted(L, key=lambda q: q[1]):
                p = run[-1]
                if 3 <= r[1] - p[1] <= 16 and abs(r[0] - p[0]) <= 4 and abs(r[2] - p[2]) <= 7: run.append(r)
            if len(run) < 7: continue
            gp = np.diff([r[1] for r in run])
            if gp.max() - gp.min() > 4: continue
            used.update(run); x0 = min(r[0] for r in run); x1 = max(r[0] + r[2] for r in run); y0, y1 = run[0][1], run[-1][1] + 1
            out.append((x0, y0, x1, y1) if t == 0 else (y0, x0, y1, x1))
    return out


def crosses(im, wall):
    """가위표 네모(승강기·피트): 두 대각선이 가운데서 만나는 네모 → [(x0,y0,x1,y1)]"""
    v = im.max(2); th = ((v < 170)).astype(np.uint8) * 255; H, W = v.shape
    L = cv2.HoughLinesP(th & (~dil(opn(v < 100, 4), 3)).astype(np.uint8) * 255, 1, np.pi / 180, 18, minLineLength=16, maxLineGap=3); A = []; B = []
    for x1, y1, x2, y2 in (L.reshape(-1, 4) if L is not None else []):
        if x1 > x2: x1, y1, x2, y2 = x2, y2, x1, y1
        dx, dy = x2 - x1, y2 - y1
        if dx < 8 or abs(dy) < 8: continue
        (A if dy > 0 else B).append((int(x1), int(min(y1, y2)), int(x2), int(max(y1, y2))))
    o = []
    for a in A:
        for b in B:
            w = max(a[2] - a[0], b[2] - b[0]); h = max(a[3] - a[1], b[3] - b[1])
            if abs((a[0] + a[2]) - (b[0] + b[2])) > .3 * w + 4 or abs((a[1] + a[3]) - (b[1] + b[3])) > .3 * h + 4: continue
            if min(a[2] - a[0], b[2] - b[0]) < .6 * w or min(a[3] - a[1], b[3] - b[1]) < .6 * h: continue
            q = (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))
            if not any(abs(q[0] - z[0]) + abs(q[1] - z[1]) + abs(q[2] - z[2]) + abs(q[3] - z[3]) < 24 for z in o): o.append(q)
    return o, [(int(x1), int(y1), int(x2), int(y2)) for x1, y1, x2, y2 in (L.reshape(-1, 4) if L is not None else []) if np.hypot(x2 - x1, y2 - y1) > 40 and min(abs(x2 - x1), abs(y2 - y1)) > 12]


DBG = os.environ.get('RF_DBG')
def outline(m, mm):
    """칸 화소 → 다각형. 안에 뚫린 구멍(승강기·기둥)은 한 화소 틈으로 바깥과 이어 넓이에서 뺀다. 계단처럼 흔들린 변은 곧게 편다"""
    import plan_trace
    n, l, s, _ = comp(m)
    if n < 2: return None
    m = (l == 1 + int(np.argmax(s[1:, 4]))).astype(np.uint8); inv = cv2.copyMakeBorder(1 - m, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=1); n, l, s, _ = comp(inv)
    for j in range(1, n):
        if l[0, 0] == j: continue
        x, y, w, h, a = s[j]
        if a * mm * mm / 1e6 < .25: m[(l == j)[1:-1, 1:-1]] = 1; continue      # 글자·작은 기호 자리는 메운다
        cy = y - 1 + h // 2; r = np.where(m[cy, :max(0, x - 1)] == 0)[0]; m[cy, (r[-1] if len(r) else 0):x + w // 2] = 0      # 왼쪽 바깥까지 틈
    n, l, s, _ = comp(m)
    if n > 2: m = (l == 1 + int(np.argmax(s[1:, 4]))).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs: return None
    c = cv2.approxPolyDP(max(cs, key=cv2.contourArea), 1.5, True).reshape(-1, 2)
    if len(c) < 3: return None
    r = {'pts': [[int(x), int(y)] for x, y in c], 'kind': '', 'name': ''}
    try: r = plan_trace.square_rooms([r], mm)[0]
    except Exception: pass
    return r['pts'] if len(r['pts']) >= 3 else None


def area(P, mm): return round(abs(cv2.contourArea(np.array(P, np.float32))) * mm * mm / 1e6, 2)


class Plan:
    def __init__(s, im, d, T):
        s.im = im; s.d = d; s.mm = mm = d['mmpp']; s.H, s.W = H, W = im.shape[:2]; G = d['그림']; s.px = 1e6 / mm / mm      # 1㎡ 가 몇 화소인지
        s.C = C = wc.floor(im); v = im.max(2)
        # 벽: 원본의 굵은 검정선 + 우리 도면의 벽·창·문 줄
        s.thick = opn(v < 100, 4); s.wall = s.thick | (wc.walls(G, mm, H, W) > 0)
        n, s.cell, s.cst, _ = comp(~s.wall)
        rim = set(np.unique(np.r_[s.cell[0], s.cell[-1], s.cell[:, 0], s.cell[:, -1]])) - {0}; s.outcell = np.isin(s.cell, list(rim))
        ck = checker(im) & ~s.wall; s.X, s.D = crosses(im, s.wall); s.S = combs(im, s.thick)
        big = lambda m, k, a: s.keep(opn(m & ~s.wall, k), a)
        s.F = F = np.zeros((H, W), np.uint8)
        for c, m in ((WOOD, C == wc.WOOD), (BED, (C == wc.BEIGE) & (v > 190)), (CREAM, C == wc.CREAM), (BLUE, C == wc.BLUE)): F[big(m, 5, .12 if c == BLUE else .3) & (F == 0)] = c
        F[big(ck, 7, .3)] = CHECK
        s.neu = neu = np.isin(C, (wc.WHITE, wc.GRAY)) & ~ck
        gray = big(C == wc.GRAY, 9, .5) & ~ck; k = max(9, int(1150 / mm)) | 1; white = big(cv2.morphologyEx(neu.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0, k, 1.6)
        F[(gray | white) & (F == 0)] = NEU
        s.wide = white
        s.words = words_of(T); s.grow()

    def keep(s, m, a):
        n, l, st, _ = comp(m); k = st[:, 4] >= a * s.px; k[0] = False
        return k[l]

    def grow(s):
        """닫힌 칸 안에서 무늬가 없는 화소(붙박이장·싱크대·글자·문 자리)를 가장 가까운 바닥 무늬에 붙인다. 무늬가 하나도 없는 칸은 흰·회색(NEU)"""
        H, W = s.H, s.W; s.R = R = np.zeros((H, W), np.uint8); s.reach = np.zeros((H, W), bool); F = s.F
        for j in range(1, len(s.cst)):
            x, y, w, h, a = s.cst[j]
            if a < 40: continue
            sl = (slice(y, y + h), slice(x, x + w)); c = s.cell[sl] == j; f = np.where(c, F[sl], 0)
            if not (f > 0).any():
                if not s.outcell[sl][c].any(): R[sl][c] = NEU
                continue
            d, lb = cv2.distanceTransformWithLabels((f == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
            lim = 10 ** 6 if not s.outcell[sl][c].any() else int(250 / s.mm)      # 바깥으로 새는 칸은 무늬에서 0.25m 까지만
            g = f.astype(np.uint8); shoe = c & s.neu[sl]
            if (g == CHECK).any():      # 신발장(흰·회색)은 마루보다 현관 쪽에 먼저 붙인다(0.8m 까지)
                q = (g == CHECK).astype(np.uint8)
                for t in range(int(800 / s.mm)):
                    q2 = cv2.dilate(q, K3[t % 2]); q2[(q == 0) & ~(shoe & (g == 0))] = 0
                    if (q2 == q).all(): break
                    q = q2
                g[(q > 0) & (g == 0)] = CHECK
            for t in range(lim):      # 벽을 넘지 않고 한 화소씩 번진다
                q = cv2.dilate(g, K3[t % 2]); q = np.where((g == 0) & c, q, g)
                if (q == g).all(): break
                g = q
            R[sl][c] = g[c]
        # 바둑판과 흰 벽장이 붙은 현관: NEU 로 잡힌 좁은 띠는 그대로 옆 무늬가 되도록 grow 가 이미 처리


def fix(im, d, T=None, keep=None):
    """집이 그려진 자리만 잘라 돌린다(빈 바탕까지 셈하지 않게)"""
    if im is None or not d.get('mmpp') or im.shape[:2] != (d['H'], d['W']): return copy.deepcopy(d), ['원본 그림 크기 다름 — 손대지 않음']
    P = [p for q in d['rooms'] for p in q.get('pts') or []]; B = (d['그림'].get('틀') or [0, 0, 0, 0]); X = [p[0] for p in P] + [B[0], B[2]] * (B[2] > 0); Y = [p[1] for p in P] + [B[1], B[3]] * (B[3] > 0); g = 26
    x0, y0, x1, y1 = max(0, int(min(X)) - g), max(0, int(min(Y)) - g), min(d['W'], int(max(X)) + g), min(d['H'], int(max(Y)) + g)
    e = move(dict(d, W=x1 - x0, H=y1 - y0), -x0, -y0); T = [[t, s, [b[0] - x0, b[1] - y0, b[2] - x0, b[3] - y0]] for t, s, b in T or []]
    n, log = fix_(im[y0:y1, x0:x1], e, T, keep)
    o = copy.deepcopy(d); o['sum'] = n['sum']; o['rooms'] = [dict(q, pts=[[x + x0, y + y0] for x, y in q['pts']]) if q.get('pts') else q for q in n['rooms']]
    if n['그림'].get('칸') is not None:
        o['그림']['칸'] = [dict(c, d=shift(c['d'], x0, y0)) for c in n['그림']['칸']]
    if keep is not None: keep.append((x0, y0, x1, y1))
    return o, log


def shift(p, x, y): return re.sub(r'(-?[\d.]+)[ ,](-?[\d.]+)', lambda m: '%.1f %.1f' % (float(m[1]) + x, float(m[2]) + y), p)


def move(d, x, y):
    """도면 자료에서 이 규칙이 쓰는 좌표만 옮긴 사본"""
    G = d['그림']; H = dict(G)
    H['벽선'] = [[a, p + (x if a == 'h' else y), q + (x if a == 'h' else y), c + (y if a == 'h' else x), t] for a, p, q, c, t in G.get('벽선') or []]
    H['샷시'] = [[a, x0 + x, y0 + y, x1 + x, y1 + y] for a, x0, y0, x1, y1 in G.get('샷시') or []]
    H['문'] = [dict(q, x1=q['x1'] + x, x2=q['x2'] + x, y1=q['y1'] + y, y2=q['y2'] + y) for q in G.get('문') or [] if isinstance(q, dict)]
    for k in ('사선벽', '사선창'): H[k] = [[a + x, b + y, c + x, e + y, t] for a, b, c, e, t in G.get(k) or []]
    H['벽윤곽'] = [[[a + x, b + y] for a, b in P] for P in G.get('벽윤곽') or []]
    if G.get('칸') is not None: H['칸'] = [dict(c, d=shift(c['d'], x, y)) for c in G['칸'] if c.get('d')]
    return dict(d, 그림=H, rooms=[dict(q, pts=[[a + x, b + y] for a, b in q.get('pts') or []]) for q in d['rooms']])


def fix_(im, d, T=None, keep=None):
    d = copy.deepcopy(d); mm = d.get('mmpp') or 0; log = []
    s = Plan(im, d, T); H, W = s.H, s.W; px = s.px
    if keep is not None: keep.append(s)
    rooms = d['rooms']; ok = lambda q: len(q.get('pts') or []) >= 3
    M = {i: fill(q['pts'], H, W) for i, q in enumerate(rooms) if ok(q)}; old = {i: (q['kind'], q['name'], area(q['pts'], mm)) for i, q in enumerate(rooms) if ok(q)}
    kind = {i: rooms[i]['kind'] for i in M}; name = {i: rooms[i]['name'] for i in M}; A = {i: float(m.sum()) / px for i, m in M.items()}
    comp_ = {}
    for i, m in M.items():
        e = m & ~s.wall; n = max(1, int(e.sum())); comp_[i] = np.bincount(s.R[e], minlength=7) / n
    at = lambda m: [(x, y, h) for x, y, h in s.words if 5 <= y < H - 5 and 5 <= x < W - 5 and m[int(y) - 5:int(y) + 6, int(x) - 5:int(x) + 6].mean() > .4]
    frac = lambda m, c: float(np.isin(s.C[m], c).mean()) if m.any() else 0

    # ── 1. 세대 밖: 흰·회색 바닥이면서 계단·승강기 기호가 있거나, 그런 칸과 문으로 이어졌거나, 현관문이 열리는 바깥쪽 큰 칸
    # 판정은 원래 다각형이 아니라 벽으로 닫힌 칸(NEU 덩어리)마다 한다
    n, reg, st, _ = comp(s.R == NEU); info = {}
    ck = s.R == CHECK; floorish = np.isin(s.F, (WOOD, BED, CREAM, BLUE))
    for j in range(1, n):
        x, y, w, h, a = st[j]
        if a < 1.0 * px: continue
        m = reg == j; full = fill(cv2.convexHull(np.argwhere(m)[:, ::-1].astype(np.int32)).reshape(-1, 2), H, W); W_ = at(m)
        stair = [q for q in s.S if m[(q[1] + q[3]) // 2, min(W - 1, q[0] + 2)] or m[q[1]:q[3], q[0]:q[2]].mean() > .4]
        evs = []
        for q in s.X:
            qa = (q[2] - q[0]) * (q[3] - q[1]); r0 = m[max(0, q[1] - 14):q[3] + 15, max(0, q[0] - 14):q[2] + 15]
            inside = m[q[1]:q[3], q[0]:q[2]].mean() if qa else 0
            thickbox = s.thick[max(0, q[1] - 11):q[3] + 12, max(0, q[0] - 11):q[2] + 12].mean()
            sq = .6 <= (q[2] - q[0]) / max(1, q[3] - q[1]) <= 1.7
            if sq and inside < .3 and thickbox > .12 and (r0.mean() > .12) and full[(q[1] + q[3]) // 2, (q[0] + q[2]) // 2] and 700 <= (q[2] - q[0]) * mm <= 3200: evs.append(q)
        selfx = any(m[q[1]:q[3], q[0]:q[2]].mean() > .5 and (q[2] - q[0]) * (q[3] - q[1]) > .4 * a for q in s.X) or any(np.hypot(q[2] - q[0], q[3] - q[1]) > .5 * np.hypot(w, h) and dil(m[y:y + h, x:x + w], 5)[np.clip(np.linspace(q[1], q[3], 20).astype(int) - y, 0, h - 1), np.clip(np.linspace(q[0], q[2], 20).astype(int) - x, 0, w - 1)].mean() > .8 for q in s.D if x - 6 <= min(q[0], q[2]) and max(q[0], q[2]) <= x + w + 6 and y - 6 <= min(q[1], q[3]) and max(q[1], q[3]) <= y + h + 6)
        info[j] = dict(m=m, a=a / px, stair=bool(stair), ev=bool(evs), x=selfx, w=[k for _, _, hh in W_ for _, k in hh], names=[z for _, _, hh in W_ for z in hh])
    outreg = {j for j, q in info.items() if (q['stair'] or (q['ev'] and q['a'] > 2.5) or (OUTSIDE in q['w'])) and not set(q['w']) & {'발코니', '방', '거실', '주방', '드레스룸', '욕실'}}
    # 문으로 이어진 큰 칸: 문 줄 양쪽 0.5m 를 본다
    doors = [q for q in d['그림'].get('문') or [] if isinstance(q, dict)]; link = {}; entry = set()
    def sides(q):
        mx, my = (q['x1'] + q['x2']) / 2, (q['y1'] + q['y2']) / 2; L = np.hypot(q['x2'] - q['x1'], q['y2'] - q['y1']) or 1; nx, ny = -(q['y2'] - q['y1']) / L, (q['x2'] - q['x1']) / L; o = []
        for sg in (1, -1):
            r = 0; c = 0
            for t in range(6, max(12, int(600 / mm)) + 1, 2):
                X, Y = int(mx + sg * nx * t), int(my + sg * ny * t)
                if 0 <= X < W and 0 <= Y < H and s.R[Y, X]: c = int(s.R[Y, X]); r = int(reg[Y, X]); break
            o.append((c, r))
        return o
    SD = [sides(q) for q in doors]
    for (c1, r1), (c2, r2) in SD:
        if r1 and r2 and r1 != r2: link.setdefault(r1, set()).add(r2); link.setdefault(r2, set()).add(r1)
        for (c, r), (c_, r_) in (((c1, r1), (c2, r2)), ((c2, r2), (c1, r1))):
            if c == CHECK and r_ in info: entry.add(r_)
    ndoor = {j: sum(1 for (a1, r1), (a2, r2) in SD if j in (r1, r2)) for j in info}
    todo = list(outreg)
    while todo:
        for k in link.get(todo.pop(), ()):
            if k in info and k not in outreg and info[k]['a'] >= 1.5 and not info[k]['w'] and not info[k]['x']: outreg.add(k); todo.append(k)
    core = np.zeros((H, W), bool)
    for q in s.X:
        w_, h_ = (q[2] - q[0]) * mm, (q[3] - q[1]) * mm
        if 1100 <= min(w_, h_) and max(w_, h_) <= 3200 and .6 <= w_ / h_ <= 1.7: core[q[1]:q[3], q[0]:q[2]] = True
    for q in s.S: core[q[1]:q[3], q[0]:q[2]] = True
    for j in entry:
        q = info[j]
        if j not in outreg and not q['w'] and not q['x'] and q['a'] >= 2 and core.any() and (dil(q['m'], 2 * int(700 / mm) + 1) & core).sum() > .15 * px: outreg.add(j)
    for j in entry:      # 현관문 바깥의 이름 없는 큰 흰·회색 칸(문이 둘 이상이거나 7㎡ 이상)
        q = info[j]
        if j not in outreg and not q['w'] and not q['x'] and (q['a'] >= 7 or (q['a'] >= 4 and ndoor[j] >= 2)): outreg.add(j)
    outm = np.isin(reg, list(outreg)) if outreg else np.zeros((H, W), bool)
    xm = np.zeros((H, W), bool)
    for j, q in info.items():
        if q['x'] and j not in outreg: xm |= q['m']

    # ── 2. 화소마다 주인 하나
    own = np.full((H, W), -1, np.int32); order = {'피트': 0, '실외기실': 1, '현관': 2, '욕실': 2}
    main = {}
    for i, m in M.items():
        c = np.bincount(s.cell[m & ~s.wall], minlength=1); c[0] = 0; main[i] = int(c.argmax()) if c.any() else 0
    for i in M: name[i] = str(name[i] or kind[i])
    fit = {i: max(comp_[i][list(FLOOR_OK.get(kind[i], {NEU}))].sum(), 0) for i in M}
    unnamed = lambda i: bool(re.fullmatch(r'기타\d*', name[i]))

    # 종류 다시 매기기: 칸의 실제 바닥 무늬와 글자
    def label(i, m, cur):
        W_ = [z for _, _, h in at(m) for z in h]; ks = [k for _, k in W_]; return W_, ks
    def settle(i):
        """바닥 무늬로 본 칸의 종류"""
        c = comp_[i]; k = kind[i]; W_, ks = label(i, M[i], k); a = A[i]; main_c = int(np.argmax(c[1:]) + 1) if c[1:].any() else 0
        nm = lambda kk: next((n_ for n_, q in W_ if q == kk), None)
        o = float((M[i] & outm).sum()) / max(1, int((M[i] & ~s.wall).sum()))
        if o > .5: return OUTSIDE, '공용(계단실·승강기 앞)'
        if k in ('거실', '주방') and c[WOOD] + c[BED] > .3: return k, name[i]
        if k == '피트' and a >= .8 and not ks and c[BED] > .5 and frac(M[i] & ~s.wall, [wc.BEIGE]) > .4 and width(M[i]) * mm > 700 and (s.wall | s.thick)[dil(M[i], 9) & ~M[i]].mean() > .55: return '알파룸', '작은 방(추정)'      # 둘레가 벽인 베이지 칸은 옆방의 일부가 아니다
        if k == '피트' and a < 1.5 and not ks: return k, name[i]
        if k == '현관' and a < 2.5 and '현관' in ks: return k, name[i]      # 물든 바둑판을 못 읽은 작은 현관은 그대로
        if main_c == WOOD and c[WOOD] > .5:
            if k == '방' and '방' in ks: return k, name[i]
            for kk in ('거실', '주방'):
                if kk in ks: return kk, kk
            if '복도' in name[i] or k in ('기타', '방', '현관', '욕실', '드레스룸', '피트', '발코니', '실외기실'):
                for kk in ('알파룸', '드레스룸', '수납'):
                    if kk in ks: return kk, nm(kk)
                return '복도', '복도'
        if main_c == BED and c[BED] > .5:
            if '방' in ks and k != '드레스룸': return '방', name[i] if k == '방' else '방'
            for kk in ('알파룸', '드레스룸', '수납', '거실'):
                if kk in ks: return kk, nm(kk)
            if k in ('방', '드레스룸', '알파룸'): return k, name[i]
            if '알파룸' in name[i]: return '알파룸', '알파룸'
            return ('방', '방') if a >= 5 else ('알파룸', '작은 방(추정)')
        if main_c == CREAM and c[CREAM] > .5:
            for kk in ('대피공간', '실외기실', '다용도실'):
                if kk in ks and '발코니' not in ks: return kk, nm(kk)
            return '발코니', name[i] if k == '발코니' else '발코니'
        if c[BLUE] > .3 and main_c in (BLUE, NEU): return '욕실', name[i] if k == '욕실' else '욕실'
        if main_c == CHECK or (k == '현관' and c[CHECK] > .25): return '현관', name[i] if k == '현관' else '현관'
        if main_c == NEU:
            if float((M[i] & xm).sum()) / max(1, M[i].sum()) > .5 and not ks: return '피트', name[i] if k == '피트' else '피트'
            if a >= 3 and not ks and .2 < (M[i] & core).sum() / max(1, M[i].sum()) < .85: return OUTSIDE, '공용(계단실·승강기 앞)'      # 벽 안에 승강기 네모가 따로 앉은 칸
            if k == '주방' and not ks and c[NEU] > .6 and any(kind[j] == '주방' and j != i and comp_[j][WOOD] > .3 for j in M): return '다용도실', '보조주방(추정)'
            if k == '방' and '방' in ks: return k, name[i]
            for kk in ('드레스룸', '수납', '대피공간', '실외기실', '다용도실', '알파룸', '발코니', '욕실', '현관'):
                if kk in ks: return kk, nm(kk)
            for w_ in ('대피공간', '팬트리', '창고', '보일러실', '세탁실', '알파룸'):
                if w_ in name[i]: return next(q for _, n_, q in WORD if n_ == w_), w_
            if k == '발코니' and a < 5 and slash(M[i]) and c[CREAM] < .1: return '피트', '피트'
            if k in ('방', '기타', '욕실', '피트', '드레스룸') and (k != '욕실' or a > 0) and not (k == '피트' and a < 1.5):
                if k == '드레스룸' or k == '욕실': return k, name[i]
                return neutral(i)
        return k, name[i]
    def cross(m):
        """두 빗금이 엇갈린 칸(피트)"""
        ys, xs = np.where(m)
        if not len(ys): return False
        L = .45 * np.hypot(np.ptp(xs), np.ptp(ys)); g = set()
        for x1, y1, x2, y2 in s.D:
            if np.hypot(x2 - x1, y2 - y1) < L: continue
            X = np.linspace(x1, x2, 15).astype(int).clip(0, W - 1); Y = np.linspace(y1, y2, 15).astype(int).clip(0, H - 1)
            if m[Y, X].mean() > .75: g.add((x2 - x1) * (y2 - y1) > 0)
        return len(g) == 2
    def open_to(m):
        """원본의 굵은 벽을 넘지 않고 0.6m 안에서 맞닿는 바닥 무늬(문 줄을 못 읽은 칸)"""
        q = m.astype(np.uint8); fr = ~s.thick
        for t in range(int(600 / mm)): q = cv2.dilate(q, K3[t % 2]) & fr
        b = np.bincount(s.R[(q > 0) & ~m], minlength=7); return {c for c in (WOOD, BED, CREAM, BLUE, CHECK) if b[c] > .04 * px}
    def window_out(m):
        r_ = int(max(9, 330 / mm)); ring = dil(m, 2 * r_ + 1)
        for q in d['그림'].get('샷시') or []:
            mx, my = (q[1] + q[3]) // 2, (q[2] + q[4]) // 2
            if 0 <= mx < W and 0 <= my < H and ring[my, mx]:
                z = np.s_[max(0, my - r_ - 6):my + r_ + 7, max(0, mx - r_ - 6):mx + r_ + 7]
                if s.outcell[z].mean() > .2: return True
        return False
    def slash(m):
        """칸을 가로지르는 긴 빗금(피트 표시)이 있나"""
        ys, xs = np.where(m)
        if not len(ys): return False
        L = .55 * np.hypot(np.ptp(xs), np.ptp(ys))
        for x1, y1, x2, y2 in s.D:
            if np.hypot(x2 - x1, y2 - y1) < min(L, 1200 / mm): continue
            X = np.linspace(x1, x2, 15).astype(int).clip(0, W - 1); Y = np.linspace(y1, y2, 15).astype(int).clip(0, H - 1)
            if m[Y, X].mean() > .75: return True
        return False
    def steps(m):
        """집 안 계단(복층): 나란한 짧은 선이 다섯 줄 넘게 일정하게 놓인 칸"""
        x, y, w, h = cv2.boundingRect(m.astype(np.uint8)); v = (im[y:y + h, x:x + w].max(2) < 150) & m[y:y + h, x:x + w] & ~dil(s.thick, 3)[y:y + h, x:x + w]
        for t in (0, 1):
            a = (v if t == 0 else v.T).astype(np.uint8); L_ = max(9, int(450 / mm)); q = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((1, L_), np.uint8)); n, l, st, _ = comp(q, 8)
            ys = sorted((int(z[1]), int(z[0])) for z in st[1:] if z[3] <= 3 and z[2] * mm <= 1500)
            best = run = 1
            for (y0, x0), (y1, x1) in zip(ys, ys[1:]):
                run = run + 1 if 170 <= (y1 - y0) * mm <= 420 and abs(x1 - x0) <= 5 else 1; best = max(best, run)
            if best >= 5: return True
        return False
    src = {}
    def neutral(i):
        """이름 없는 흰·회색 칸: 무엇과 문으로 이어졌는지와 선반(흰 테두리) 유무로"""
        m = M[i]; ring = dil(m, 2 * int(max(9, 330 / mm)) + 1) & ~m; g = frac(m & ~s.wall, [wc.GRAY]); w = frac(m & ~s.wall, [wc.WHITE]); near = set()
        for q, sd in zip(doors, SD):
            mx, my = int((q['x1'] + q['x2']) / 2), int((q['y1'] + q['y2']) / 2)
            if 0 <= mx < W and 0 <= my < H and (ring | m)[my, mx]: near |= {c for c, _ in sd}
        for q in d['그림'].get('샷시') or []:
            mx, my = (q[1] + q[3]) // 2, (q[2] + q[4]) // 2
            if 0 <= mx < W and 0 <= my < H and (ring | m)[my, mx]:
                r = int(max(9, 330 / mm)); near |= {-int(z) for z in np.unique(s.R[max(0, my - r):my + r, max(0, mx - r):mx + r]) if z}      # 미닫이·창 너머
        shelf = w > .2 and g > .1; a = A[i]
        if steps(m): return '기타', '계단'
        color = frac(m & ~s.wall, [wc.BEIGE, wc.WOOD]); dress = ('드레스룸', '드레스룸(추정)') if color > max(.15, g) else ('수납', '수납(추정)')      # 원본 바닥이 흰·회색이면 마루를 까는 곳으로 보지 않는다
        if a >= 2.5 and (outreg or s.S) and any(900 <= min(q[2] - q[0], q[3] - q[1]) * mm and max(q[2] - q[0], q[3] - q[1]) * mm <= 3200 and .6 <= (q[2] - q[0]) / max(1, q[3] - q[1]) <= 1.7 and dil(m, 2 * int(400 / mm) + 1)[q[1]:q[3], q[0]:q[2]].mean() > .25 and m[q[1]:q[3], q[0]:q[2]].mean() < .3 for q in s.X): return OUTSIDE, '공용(계단실·승강기 앞)'      # 승강기 네모를 두른 고리
        if a < 5 and cross(m): return '피트', name[i] if kind[i] == '피트' else '피트'
        ab = {abs(z) for z in near} - {NEU, 0}
        guess = not ab and kind[i] != '피트' and not slash(m)
        if guess: ab = open_to(m)
        if CREAM in ab and not ab & {WOOD, BED}: return ('대피공간', '대피공간(추정)') if a <= 4.5 else ('기타', name[i])
        if CREAM in ab and not WOOD in ab and (a <= 2.5 or not shelf and a <= 4.5): return '대피공간', '대피공간(추정)'
        if CHECK in ab and not ab & {WOOD, BED} and a > 4 and i not in src: return OUTSIDE, '공용(계단실·승강기 앞)'      # 현관문 바깥의 4㎡ 넘는 칸은 수납이 아니라 승강기 앞이다
        if CHECK in ab and not ab & {WOOD, BED}: return '수납', '현관 수납(추정)'
        if guess and src.get(i) == '방' and a < 2.5: return '수납', '붙박이 수납(추정)'      # 방에서 떼어 낸, 문 줄 없는 작은 회색 칸 = 붙박이장
        if BED in ab and not ab & {BLUE, WOOD} and a <= 2.6 and g > .5 and w < .25 and window_out(m): return '대피공간', '대피공간(추정)'      # 방에서 여닫이로 들어가고 바깥 창이 있는 작은 회색 칸
        if BED in ab and (BLUE in ab or shelf or not WOOD in ab): return dress
        if WOOD in ab: return ('수납', '수납(추정)') if shelf else ('다용도실', '다용도실(추정)')
        if ab == {BLUE}: return ('피트', '피트') if kind[i] == '피트' else ('기타', name[i] if kind[i] == '기타' else '기타')      # 욕실과만 맞닿은 칸은 무엇인지 모른다
        if src.get(i) in ('방', '드레스룸') and not WOOD in ab and a < 4: return '수납', '붙박이 수납(추정)'
        if not ab and a < 5 and (kind[i] == '피트' or slash(m)): return '피트', name[i] if kind[i] == '피트' else '피트'
        if not ab and kind[i] != '방': return ('피트', name[i] if kind[i] == '피트' else '피트') if a < 1.2 else ('다용도실', '설비·다용도 공간(추정)') if a < 5 else (OUTSIDE, '공용(계단실·승강기 앞)') if (outreg or s.S) and i not in src and not color > .15 else ('기타', name[i])
        return '기타', name[i] if kind[i] == '기타' else '기타'
    new = {i: settle(i) for i in M}
    for i in M: kind[i], name[i] = (kind[i], name[i]) if new[i][0] == '기타' and kind[i] == '피트' else new[i]      # 이름을 못 찾은 피트는 피트로 둔다

    # 그리는 차례: 무늬가 맞는 칸이 먼저 가져간다. 겹친 화소는 그 화소의 무늬에 맞는 칸 → 자기 벽 칸 안인 칸 → 작은 칸
    KO = np.zeros((len(rooms) + 1, 7), bool)
    for i in M: KO[i, list(FLOOR_OK.get(kind[i], {NEU}))] = True
    # 두 번 잡힌 칸(거의 같은 자리): 뒤엣것을 지운다(넓이 0 대신 목록에서 「중복」으로 뺌)
    score = np.full((H, W), -1.0, np.float32)
    for i in sorted(M, key=lambda i: -A[i]):
        m = M[i] & ~s.thick; sc = np.zeros((H, W), np.float32)
        sc[m] = 4 * KO[i][s.R[m]] + 2 * (s.cell[m] == main[i]) + 1.0 / (1 + A[i] / 10)
        if kind[i] == '피트': sc[m] += 1.5 * (s.R[m] == NEU)
        up = m & (sc > score); own[up] = i; score[up] = sc[up]
    # 집 바깥 빈 바탕: 벽과 색 있는 바닥을 1.5m 틈까지 메운 덩어리 밖. 다각형이 거기까지 나간 것은 자른다(테라스는 흰 바탕이라 둔다)
    k_ = int(1500 / mm) | 1; pad = k_ + 2; hs = cv2.copyMakeBorder((s.thick | np.isin(s.F, (WOOD, BED, CREAM, BLUE, CHECK)) | opn(s.C == wc.GRAY, 9)).astype(np.uint8), pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    hs = cv2.morphologyEx(hs, cv2.MORPH_CLOSE, np.ones((k_, k_), np.uint8))[pad:-pad, pad:-pad]; n, l, st_, _ = comp(cv2.copyMakeBorder(1 - hs, 1, 1, 1, 1, cv2.BORDER_CONSTANT, value=1)); void = (l == l[0, 0])[1:-1, 1:-1]      # 우리 도면의 벽은 잘못 그린 칸에도 둘러쳐 있어 원본의 굵은 벽만 믿는다
    for i in M:
        if '테라' in name[i] or kind[i] == OUTSIDE or any(n_ == '테라스' for _, _, h in at(M[i]) for n_, _ in h): continue
        z = opn((own == i) & void, int(900 / mm) | 1)      # 폭 0.9m 넘게 나간 것만(창 앞 좁은 띠는 둔다)
        if .3 * px < z.sum() < .9 * (own == i).sum():
            own[z] = -1
            if '추정' in name[i] and (own == i).sum() < z.sum(): own[own == i] = -1      # 절반 넘게 바탕(복층 트임)인 칸은 남기지 않는다
    inside = np.zeros((H, W), bool)
    for m in M.values(): inside |= m
    inside &= ~void
    # ── 3. 무늬가 어긋난 자리 떼어 내기: 칸 안에 자기 종류와 다른 무늬가 0.5㎡ 넘게 뭉쳐 있거나 다른 벽 칸이면 임자 없음으로
    bit = np.zeros((H, W), bool); was = np.full((H, W), -1, np.int32)
    def foreign(i):
        """드레스룸·알파룸·수납 다각형이 옆 주방·거실 마루까지 먹었나: 제 이름 글자 자리의 바닥이 흰·회색이거나, 글자 없는 수납에 마루가 섞였다"""
        if kind[i] not in ('드레스룸', '알파룸', '수납'): return False
        for x, y, h in at(M[i]):
            if any(k == kind[i] for _, k in h):
                r = s.R[max(0, int(y) - 12):int(y) + 13, max(0, int(x) - 22):int(x) + 23]; return bool((r == NEU).sum() > (r == WOOD).sum())
        return kind[i] == '수납'
    for i in M:
        m = own == i
        if not m.any(): continue
        want = {WOOD: {'거실', '주방', '복도'}, BED: {'방', '드레스룸', '알파룸', '수납'}, CREAM: {'발코니', '실외기실', '대피공간', '다용도실'}, BLUE: {'욕실'}, CHECK: {'현관'}}
        dom = [c for c in range(1, 7) if comp_[i][c] > .35 and KO[i][c]]
        for c in range(1, 7):
            if c in dom and c != NEU and not (c == WOOD and foreign(i)): continue
            b = m & (s.R == c)
            if not b.any(): continue
            for z, za in pieces(b, .3 * px):
                bad = (c != NEU and kind[i] not in want.get(c, ()) and not (kind[i] in ('방', '드레스룸', '알파룸') and c == WOOD and comp_[i][BED] < .35 and '방' in label(i, M[i], 0)[1])) \
                      or (c == NEU and kind[i] not in (OUTSIDE, '피트') and ((z & (s.cell != main[i])).sum() > .7 * za or (za > px and c not in dom and kind[i] in ('거실', '주방', '복도', '방') and frac(z, [wc.GRAY]) > .6))) or (c != NEU and (z & (s.cell != main[i])).sum() > .7 * za and kind[i] not in ('거실', '주방', '발코니'))
                if kind[i] == OUTSIDE: bad = c != NEU
                if bad and c != NEU and (z & (s.cell == main[i])).sum() > .3 * za:      # 같은 벽 칸 안이면 무늬가 뚜렷하고(씨 30%↑) 폭이 있어야 한다(그늘·모서리 색 번짐을 거른다)
                    bad = (float((s.F[z] == c).mean()) > (.04 if c == BLUE else .3) or (c == CREAM and frac(z, [wc.CREAM]) > .5)) and width(z) * mm > (1000 if kind[i] == '발코니' else 500)
                if bad: own[z] = -1; bit |= z; was[z] = i
    if outm.any(): own[outm & (own >= 0) & ~np.isin(own, [i for i in M if kind[i] == OUTSIDE])] = -1
    # ── 4. 임자 없는 바닥 주인 찾기
    alive = {i: int((own == i).sum()) for i in M}
    def nearest(z, kinds, c, gapmm=60):
        """같은 벽 칸·같은 무늬로 맞닿은 칸 가운데 닿은 길이가 가장 긴 것"""
        ys = np.where(z.any(1))[0]; xs = np.where(z.any(0))[0]; g = max(1, int(gapmm / mm)) + 2; sl = (slice(max(0, ys[0] - g), ys[-1] + g + 1), slice(max(0, xs[0] - g), xs[-1] + g + 1))
        q = z[sl].astype(np.uint8); fr = ~s.thick[sl]      # 원본의 굵은 벽은 넘지 않는다
        for t in range(g - 1): q = cv2.dilate(q, K3[t % 2]) & fr
        r = (q > 0) & ~z[sl]; o = own[sl][r]; o = o[o >= 0]
        if not len(o): return None
        b = np.bincount(o); best = None
        for i in np.argsort(-b):
            if b[i] < 4: break
            if kind[int(i)] in kinds: return int(i)
        return best
    added = []; loose = set()
    def add(z, k, nm):
        i = len(rooms); rooms.append({'name': nm, 'kind': k, 'pts': [], 'area': 0}); own[z] = i; kind[i], name[i] = k, nm; M[i] = z; A[i] = float(z.sum()) / px; main[i] = 0; added.append(i); return i
    free = (own < 0) & ~s.wall & (s.R > 0) & ~outm & ~xm & ~void
    hall = lambda z: width(z) * mm < 1900
    for c in (WOOD, BED, CREAM, BLUE, CHECK, NEU):
        for z, za in pieces(free & (s.R == c), .04 * px):
            if (z & (s.outcell | void)).sum() > .5 * za and (z & inside).sum() < .3 * za and c in (CHECK, NEU): continue      # 집 밖(옆 세대·빈 바탕)
            a = za / px
            if c != NEU and float((s.F[z] == c).mean()) < (.04 if c == BLUE else .25) and not (c == CREAM and frac(z, [wc.CREAM]) > .5): continue
            W_ = [q for _, _, h in at(z) for q in h]; ks = [k for _, k in W_]
            if c == NEU:
                if s.outcell[z].any(): continue
                i = nearest(z, {'욕실', '드레스룸', '수납', '현관', '방', '알파룸', '다용도실', '대피공간', '기타', '발코니', '실외기실', '피트', '복도'}, c)
                if i is not None and a < 1.0 or a < .8: 
                    if i is not None: own[z] = i
                    continue
                if not ks and a < 2.5 and (z & bit).any() and '현관' in {old.get(int(q), ('',))[0] for q in np.unique(was[z & bit])}:
                    e = nearest(z, ('현관',), c)
                    if e is not None: own[z] = e; continue
                kk = next(((n_, k) for n_, k in W_ if k in ('드레스룸', '수납', '대피공간', '실외기실', '다용도실', '발코니', '알파룸', '현관', '욕실')), None)
                if kk: add(z, kk[1], kk[0])
                elif a >= 1 and (z & bit).sum() > .7 * za: i = add(z, '기타', '기타'); w0 = int(np.bincount(was[z & bit]).argmax()); src[i] = kind[w0]; kind[i], name[i] = neutral(i)
                continue
            if DBG: print('빈 바닥', c, round(a, 2), [int(q) for q in cv2.boundingRect(z.astype(np.uint8))], W_, round(width(z) * mm))
            kinds = {WOOD: ('거실', '주방', '복도'), BED: ('방', '드레스룸', '알파룸'), CREAM: ('발코니', '다용도실', '대피공간', '실외기실'), BLUE: ('욕실',), CHECK: ('현관',)}[c]
            i = nearest(z, kinds, c)
            if c == CREAM and i is not None and kind[i] != '발코니' and a >= .8: i = nearest(z, ('발코니',), c)      # 발코니 바닥을 옆 대피공간에 붙이지 않는다
            elif i is None: i = nearest(z, ('발코니',) if c == CREAM and a >= .8 else kinds, c, 260)
            if c == WOOD:
                has = {kind[j] for j in alive if alive[j] > .5 * px}
                if '거실' in ks and '거실' not in has and a > 4: add(z, '거실', '거실'); alive[len(rooms) - 1] = za; continue
                if '주방' in ks and '주방' not in has and a > 2: add(z, '주방', '주방'); alive[len(rooms) - 1] = za; continue
                if a >= 1.5 and hall(z) and (i is None or kind[i] != '복도'):
                    j = add(z, '복도', '복도')
                    if i is not None: loose |= {i, j}
                    continue
            if c == BED and a >= 1.2 and ks and (i is None or not any(k == kind[i] for k in ks)):
                k = next((q for q in W_ if q[1] in ('드레스룸', '알파룸', '방', '수납', '거실')), None)
                if k: add(z, k[1], k[0]); continue
            if c == BED and i is not None and a >= .8 and (z & (s.cell == main[i])).sum() < .3 * za and any(old[int(q)][0] == '피트' and A[int(q)] >= .8 for q in {j for j in old if j in M and (M[j] & z).sum() > .6 * za}): i = add(z, '알파룸', '작은 방(추정)'); continue      # 벽으로 막힌 칸을 문틈으로 이어진 방에 붙이지 않는다
            if i is not None: own[z] = i; continue
            if a < (1.5 if c == BED else .4 if c == CHECK else .8) or width(z) * mm < (450 if c == CHECK else 700): continue
            if c == WOOD: add(z, '복도' if hall(z) else '거실', '복도' if hall(z) else '거실')
            elif c == BED: add(z, *(('방', '방') if a >= 5 else ('알파룸', '작은 방(추정)')))
            else: add(z, CLS_KIND[c], CLS_KIND[c])
    # 세대 밖 칸 가운데 다각형이 없던 것은 새로 만들지 않는다. 있던 것은 그 칸 전체가 아니라 원래 다각형을 그대로 둔다(그림이 달라지지 않게)

    # 같은 벽 칸 안의 토막 욕실·현관은 큰 쪽에 합친다(하나를 둘로 세지 않게)
    for i in list(M):
        if kind[i] not in ('욕실', '현관') or not .02 * px < (own == i).sum() < 1.3 * px: continue
        c = np.bincount(s.cell[(own == i) & ~s.wall], minlength=1); c[0] = 0; cc = int(c.argmax())
        L = [j for j in M if j != i and kind[j] == kind[i] and cc and ((own == j) & (s.cell == cc)).sum() > .5 * (own == j).sum() > .5 * (own == i).sum()]
        if L:
            j = max(L, key=lambda j: (own == j).sum()); u = (own == i) | (own == j) | ((own < 0) & (s.cell == cc))
            if len(pieces(cv2.morphologyEx(u.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)) > 0, .3 * px)) == 1: own[u & ~s.wall] = j
    for i in M:      # 하늘색 바닥의 작은 토막(배관실)은 욕실이 아니다
        if kind[i] == '욕실' and (i in added or old[i][0] != '욕실') and (own == i).sum() < 1.0 * px: kind[i], name[i] = '피트', '피트'
    for i in M:      # 떼어 내고 남은 것이 가위표 칸이면 피트
        m = own == i
        if kind[i] in ('기타', '다용도실', '수납', '대피공간') and m.any() and (m & xm).sum() > .5 * m.sum(): kind[i], name[i] = '피트', '피트'
    # ── 5. 거실·주방 이름: 마루 칸인데 거실(주방) 글자가 다른 이름 칸에 있으면
    ex = lambda k: [i for i in M if kind[i] == k and (own == i).sum() > .5 * px]
    for k, other in (('거실', '주방'), ('주방', '거실')):
        if ex(k): continue
        for i in list(M):
            W_ = [q for _, _, h in at(own == i) for q in h]; ks = [q for _, q in W_]
            if k in ks and kind[i] in ('복도', '방', '알파룸', '기타', other):
                if kind[i] == other:
                    if k == '거실' and '주방' not in ks: kind[i], name[i] = '거실', '거실'; break
                    if halve(s, own, i, k, other, add, ck, loose): break
                elif not (kind[i] == '방' and '방' in ks and k == '거실'): kind[i], name[i] = k, k; break

    # 주방·거실에 둘레의 4할쯤 벽 없이 붙은 작은 「복도」는 그 방의 일부다(싱크대 자리·비스듬한 조각)
    for i in list(M):
        m = own == i
        if kind[i] != '복도' or not 0 < m.sum() < 3.2 * px or (i in old and ('복도' in old[i][1] or old[i][0] == '현관')): continue
        rim = dil(m, 7) & ~m; o = own[rim]; n_ = max(1, len(o))
        for j in np.unique(o[o >= 0]):
            if kind[int(j)] in ('주방', '거실') and (o == j).sum() > .38 * n_: own[m] = j; break
        else:
            K_ = [int(j) for j in np.unique(o[o >= 0]) if kind[int(j)] in ('주방', '거실')]
            if K_ and sum((o == j).sum() for j in K_) > .38 * n_: own[m] = max(K_, key=lambda j: (o == j).sum())

    # 벽 없이 이어진 주방 둘(원래 토막 주방 + 새로 이름 찾은 주방)은 하나로
    L = ex('주방')
    for i in L:
        if A.get(i, 9) < 3 and len(L) > 1:
            j = nearest(own == i, ('주방',), 0)
            if j is not None and j != i: own[own == i] = j
    # 한 칸이 두 토막으로 떨어졌으면(가운데를 다른 칸이 차지함) 큰 쪽만 남기고, 나머지는 복도로 세우거나 맞닿은 칸에 붙인다
    for i in list(M):
        if kind[i] in (OUTSIDE, '피트'): continue
        m = clean(own, i); L = sorted(pieces(m, .15 * px), key=lambda q: -q[1])
        for z, za in L[1:]:
            z = z & (own == i); a = za / px; own[z] = -1; wood = kind[i] in ('거실', '주방', '복도')
            j = nearest(z, ('거실', '주방', '복도') if wood else ('방', '드레스룸', '알파룸') if kind[i] in ('방', '드레스룸', '알파룸') else (kind[i],), 0)
            if wood and a >= 1.2 and hall(z): loose |= {i, add(z, '복도', '복도')}
            elif j == i:      # 제 몸과 몇 화소 틈으로 떨어진 조각: 틈을 메워 잇고, 이어지지 않으면 새 칸으로 세운다(그냥 두면 다각형을 딸 때 버려진다)
                rest = own == i; gap = dil(z, 13) & dil(rest, 13) & (own < 0) & ~s.thick; own[z] = i; own[gap] = i
                if len(pieces(clean(own, i), .15 * px)) > len(L) - 1 and a >= .8: own[gap & (own == i)] = -1; add(z, *(('알파룸', '작은 방(추정)') if kind[i] == '방' and a < 3.5 else (kind[i], re.sub(r'\d+$', '', name[i]))))
            elif j is not None: own[z] = j
            elif a >= (.5 if kind[i] == '욕실' else 1.0): add(z, *(('알파룸', '작은 방(추정)') if kind[i] == '방' and a < 3.5 else (kind[i], re.sub(r'\d+$', '', name[i]))))
    blue = [i for i in M if kind[i] == '욕실' and (own == i).any() and (s.R[own == i] == BLUE).mean() > .3] if any(kind[i] == '욕실' for i in M) else []
    for i in M:      # 하늘색 욕실이 따로 있는데 하늘색이 없는 「욕실」은 회색 드레스룸·창고다
        if blue and kind[i] == '욕실' and i not in blue and (own == i).any() and (s.R[own == i] == BLUE).mean() < .05 and not any(k == '욕실' for _, _, h in at(own == i) for _, k in h):
            M[i] = own == i; kind[i], name[i] = neutral(i)
    L = sorted((i for i in M if name[i] == '대피공간(추정)' and (own == i).any()), key=lambda i: -(own == i).sum())
    if len(L) > 2 or L and any(kind[i] == '대피공간' and '추정' not in name[i] and (own == i).any() for i in M) and len(L) > 1:
        for i in L[0 if any(kind[j] == '대피공간' and '추정' not in name[j] and (own == j).any() for j in M) else 1:]: kind[i], name[i] = '다용도실', '설비·다용도 공간(추정)'
    # ── 6. 바뀐 칸만 다각형을 다시 딴다
    changed = set(added); final = {}
    for i in M:
        if i in added: continue
        m = own == i; dif = float(((M[i] & ~s.wall) ^ m)[~s.wall].sum()) / px
        if kind[i] == OUTSIDE: final[i] = rooms[i]['pts']; continue
        if dif >= max(.12, .012 * A[i]): changed.add(i)
        else: final[i] = rooms[i]['pts']
    for i in changed:
        m = clean(own, i)
        P = outline(m, mm) if m.sum() >= .1 * px else None; final[i] = P
    # 남은 겹침(그대로 둔 칸끼리·곧게 편 변): 겹친 화소를 주인 아닌 쪽에서 뺀다. 두 번 돌아도 남으면 곧게 펴지 않은 윤곽을 쓴다
    for turn in range(3):
        ms = {i: fill(P, H, W) for i, P in final.items() if P}; cnt = np.zeros((H, W), np.uint8)
        for i, m in ms.items(): cnt += ero(m, 3)
        if (cnt > 1).sum() < .05 * px: break
        hot = cnt > 1
        for i in sorted(ms, key=lambda i: ms[i].sum()):
            o = ms[i] & hot
            if o.sum() < .02 * px: continue
            own_ = own == i; lose = o & ~own_
            if lose.sum() < .02 * px: continue
            m = ms[i] & ~dil(lose, 3) | (ms[i] & own_)
            P = outline(opn(m, 3), mm) if turn == 0 else raw(opn(m, 3)); final[i] = P; changed.add(i)
    # ── 7. 자료에 적기
    G = d['그림']; cells = {q.get('i'): q for q in G.get('칸') or []}; keepi = []
    num = {}
    for i, q in enumerate(rooms):
        if i not in M: keepi.append(i); continue
        P = final.get(i); k0 = old.get(i)
        if not P or area(P, mm) < (.1 if i not in added else .35):
            log.append('뺌 %s %.1f' % (k0[1] if k0 else name[i], k0[2] if k0 else 0)); continue
        keepi.append(i); q['pts'] = P; q['kind'] = kind[i]; est = '(추정)' in name[i]; q['name'] = name[i].replace('(추정)', ''); q['area'] = area(P, mm)
        if i in changed or i in added:
            for n_ in ('w', 'd'):
                if n_ in q: q[n_] = round(float(np.ptp(np.array(P)[:, 0 if n_ == 'w' else 1])) * mm / 1000, 1)
        z = fill(P, H, W); f_ = np.bincount(s.R[z & ~s.wall], minlength=7); f_ = f_ / max(1, f_.sum()); q['근거'] = '추정' if est else '글자' if any(k_ == kind[i] for _, _, h in at(z) for _, k_ in h) else \
            '바닥 무늬' if f_[list({'거실': (WOOD,), '주방': (WOOD,), '복도': (WOOD,), '방': (BED,), '드레스룸': (BED,), '알파룸': (BED,), '발코니': (CREAM,), '욕실': (BLUE,), '현관': (CHECK,)}.get(kind[i], ()))].sum() > .3 else \
            '기호' if kind[i] == OUTSIDE or name[i] == '계단' or kind[i] == '피트' and (cross(z) or slash(z) or (z & xm).any()) else '추정'
        if i in loose and kind[i] in ('거실', '주방', '복도'): q['경계'] = '임의'
    # 이름 번호: 같은 이름이 여럿이면 번호. 원래 이름이 그대로인 칸은 손대지 않는다
    used = {rooms[i]['name'] for i in keepi if i in old and rooms[i]['name'] == old[i][1]}
    for i in keepi:
        if i in old and rooms[i]['name'] == old[i][1]: continue
        b = rooms[i]['name']; nm = b; t = 2
        while nm in used: nm = '%s%d' % (b, t); t += 1
        rooms[i]['name'] = nm; used.add(nm)
    for i in keepi:
        if i in old:
            k0 = old[i]
            if (rooms[i]['kind'], rooms[i]['name']) != k0[:2] or abs(rooms[i]['area'] - k0[2]) >= .1: log.append('%s(%s) %.1f → %s(%s) %.1f' % (k0[1], k0[0], k0[2], rooms[i]['name'], rooms[i]['kind'], rooms[i]['area']))
        elif i in M: log.append('새로 %s(%s) %.1f' % (rooms[i]['name'], rooms[i]['kind'], rooms[i]['area']))
    path = lambda P: 'M' + 'L'.join('%.1f %.1f' % tuple(p) for p in P) + 'Z'; nc = []
    for j, i in enumerate(keepi):
        c = dict(cells.get(i) or {}, i=j)
        if i in changed or not c.get('d'):
            if i in M: c['d'] = path(rooms[i]['pts'])
        if c.get('d'): nc.append(c)
    if G.get('칸') is not None: G['칸'] = nc
    d['rooms'] = [rooms[i] for i in keepi]; tally(d); return d, log


def clean(own, i):
    """칸 화소를 매끈하게: 작은 틈은 메우고 가는 돌기는 깎는다"""
    k = np.ones((5, 5), np.uint8); m = own == i
    return cv2.morphologyEx(cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, k) & (m | (own < 0)), cv2.MORPH_OPEN, k) > 0


def raw(m):
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs: return None
    c = max(cs, key=cv2.contourArea).reshape(-1, 2); return [[int(x), int(y)] for x, y in c] if len(c) >= 3 else None


def width(z):
    ys = np.where(z.any(1))[0]; xs = np.where(z.any(0))[0]; q = z[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1].astype(np.uint8)
    return float(cv2.distanceTransform(cv2.copyMakeBorder(q, 1, 1, 1, 1, cv2.BORDER_CONSTANT), cv2.DIST_L2, 5).max()) * 2


def pieces(m, a):
    x, y, w, h = cv2.boundingRect(m.astype(np.uint8))
    if w * h < a: return []
    n, l, st, _ = comp(m[y:y + h, x:x + w]); o = []
    for j in range(1, n):
        if st[j, 4] >= a: z = np.zeros(m.shape, bool); z[y:y + h, x:x + w] = l == j; o.append((z, int(st[j, 4])))
    return o


def halve(s, own, i, k, other, add, ck, loose):
    """거실·주방이 벽 없이 한 칸이고 글자가 둘 다 있을 때: 두 글자의 가운데 줄에서 가른다(가로·세로 가운데 더 멀리 떨어진 쪽)"""
    m = own == i; p = {}
    for x, y, h in s.words:
        if m[max(0, int(y) - 5):int(y) + 6, max(0, int(x) - 5):int(x) + 6].mean() > .4:
            for _, q in h: p.setdefault(q, (x, y))
    if k not in p or other not in p: return False
    (x0, y0), (x1, y1) = p[k], p[other]
    if max(abs(x0 - x1), abs(y0 - y1)) * s.mm < 1500: return False
    g = np.arange(s.W)[None, :].repeat(s.H, 0) if abs(x0 - x1) >= abs(y0 - y1) else np.arange(s.H)[:, None].repeat(s.W, 1)
    a, b = (x0, x1) if abs(x0 - x1) >= abs(y0 - y1) else (y0, y1); c = (a + b) / 2; z = m & ((g < c) if a < b else (g >= c))
    L = pieces(z, 2 * s.px)
    if not L: return False
    z = max(L, key=lambda q: q[1])[0]
    # 주방 쪽이 현관 앞 통로까지 들어가면(글자에서 직각으로 2.4m 넘게 떨어지고 현관 바둑판에 닿은 토막) 통로는 거실에 남긴다
    kx, ky = p['주방']; v = np.arange(s.H)[:, None].repeat(s.W, 1) if abs(x0 - x1) >= abs(y0 - y1) else np.arange(s.W)[None, :].repeat(s.H, 0); kc = ky if abs(x0 - x1) >= abs(y0 - y1) else kx; side = z if k == '주방' else (m & ~z); door = dil(ck, 2 * int(350 / s.mm) + 1)
    for sg in (1, -1):
        for t, ta in pieces(side & ((v - kc) * sg * s.mm > 2400), .8 * s.px):
            rest = side & ~t
            if (t & door).any() and rest.sum() > 3 * s.px and len(pieces(rest, .3 * s.px)) == 1: side = rest
    z = side if k == '주방' else m & ~side
    loose |= {i, add(z, k, k)}; return True


def tally(d):
    R = d['rooms']; n = lambda k: sum(1 for q in R if q.get('kind') == k)
    d['sum'] = dict(d.get('sum') or {}, 방=n('방'), 욕실=n('욕실'), 발코니=n('발코니'), 전용합=round(sum(q['area'] for q in R if KINDS['종류'].get(q.get('kind'), {}).get('합')), 1),
                    마루합=round(sum(q['area'] for q in R if KINDS['종류'].get(q.get('kind'), {}).get('마루')), 1), 마루합_추정뺌=round(sum(q['area'] for q in R if KINDS['종류'].get(q.get('kind'), {}).get('마루') and q.get('근거') != '추정'), 1))


def measure(im, d, s=None, at=None):
    """평형 하나의 잣대(고치기 전후를 같은 자로 잰다): 겹침·이름 없는 칸·합 비율·마루 넓이·원본 바닥 무늬와 어긋난 마루 넓이(㎡)"""
    mm = d['mmpp']; H, W = im.shape[:2]; R = [q for q in d['rooms'] if len(q.get('pts') or []) >= 3]; K = KINDS['종류']; f = lambda q: fill(q['pts'], H, W); k = mm * mm / 1e6
    ins = [q for q in R if K.get(q['kind'], {}).get('합')]; cnt = np.zeros((H, W), np.uint8); allc = np.zeros((H, W), np.uint8); maru = np.zeros((H, W), bool)
    for q in R:
        m = f(q); e = ero(m, 3); allc += e
        if q in ins: cnt += e
        if K.get(q['kind'], {}).get('마루'): maru |= m
    o = {'겹침': round(float(np.maximum(cnt.astype(int) - 1, 0).sum()) * k, 2), '겹침_모두': round(float(np.maximum(allc.astype(int) - 1, 0).sum()) * k, 2), '이름없음': round(sum(q['area'] for q in ins if re.fullmatch(r'기타\d*', str(q['name']))), 2),
         '합': round(sum(q['area'] for q in ins), 2), '마루': round(sum(q['area'] for q in R if K.get(q['kind'], {}).get('마루')), 2), '세대밖': sum(q['kind'] == OUTSIDE for q in R),
         '합_옛': round(sum(q['area'] for q in R if q['kind'] not in ('발코니', '공용', '피트', OUTSIDE)), 2), '마루_추정뺌': round(sum(q['area'] for q in R if K.get(q['kind'], {}).get('마루') and q.get('근거') != '추정'), 2)}
    for kk in ('거실', '주방', '현관', '방', '욕실', '기타'): o[kk] = sum(q['kind'] == kk for q in R)
    if s is not None:
        x0, y0, x1, y1 = at; maru = maru[y0:y1, x0:x1]
        w = np.isin(s.R, (WOOD, BED)) & ~s.outcell; o['무늬빠짐'] = round(float((w & ~dil(maru, 5)).sum()) * k, 2); o['무늬넘침'] = round(float((ero(maru, 5) & ~s.wall & np.isin(s.R, (CREAM, BLUE, CHECK, NEU))).sum()) * k, 2)
    return o
