# -*- coding: utf-8 -*-
"""평면도 그림 한 장 → 평면.json (세대 경계·방·벽·창·문·고정 기구). 사람 손 없이. 처리 장치만.
  python plan_read.py <평면도 그림> <평면.json> [--단지 이름] [--평형 110] [--전용 84.82] [--겹침 확인.png]
네이버 양식의 색 규칙(집지니가 5만 장 분류로 확인): 마루색=거실·주방, 베이지=침실·드레스룸, 하늘색=욕실, 크림 격자=발코니, 바둑판=현관, 회색=수납·설비, 가위표=설비 통로, 흰색=전실·계단실.
원칙: ① 세대 안 = 색 있는 바닥으로 이어진 곳(현관문 안쪽). 전실·복도·승강기·계단실·가위표 칸은 방으로 세지 않음 ② 벽은 그림의 검은 화소 그대로 ③ 그림에 없는 것은 지어내지 않고 「미확인」·「없음」에 적음
좌표: 그림 화소(오른쪽 +x, 아래 +y). 축척은 치수 글자 → 방 넓이 글자 → 전용면적 차례로 정하고 서로 견줌.
"""
import json, math, os, re, sys
import cv2, numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
KIND = {1: '마루', 2: '침실', 3: '발코니', 4: '욕실', 5: '현관'}; TILE = {'발코니', '욕실', '현관'}
el = lambda a, b=None: np.ones((a, b or a), np.uint8)
def cc(m, c=4): return cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=c)
def fill(m):
    g = np.zeros(m.shape, np.uint8); cs = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]; cv2.drawContours(g, cs, -1, 1, -1); return g > 0
# ── 색
def colours(b):
    q = cv2.cvtColor(b, cv2.COLOR_BGR2HSV).astype(int); h, s, v = q[..., 0], q[..., 1], q[..., 2]; c = np.zeros(v.shape, np.uint8)
    c[(s > 25) & (s <= 112) & (h >= 14) & (h <= 34) & (v > 140)] = 2; c[(s > 85) & (h >= 7) & (h <= 24) & (v > 110)] = np.where(((s > 112) | (h < 16))[(s > 85) & (h >= 7) & (h <= 24) & (v > 110)], 1, 2)
    c[(s <= 32) & (s >= 7) & (h <= 26) & (v > 232)] = 3; c[(s >= 8) & (s < 70) & (h >= 82) & (h <= 118) & (v > 215)] = 4; c[(s < 8) & (v >= 200) & (v < 243)] = 7; c[(s < 8) & (v >= 243)] = 8; return c, h, s, v
def walls(b, h, s, v):
    green = (h > 35) & (h < 90) & (s > 170) & (v < 160) & (v > 50); g = cv2.morphologyEx(green.astype(np.uint8), cv2.MORPH_OPEN, el(9)) > 0; core = cv2.morphologyEx(((v < 90) & ~green).astype(np.uint8), cv2.MORPH_OPEN, el(4)) > 0
    mid = cv2.morphologyEx((((v < 60) | (v < 178) & (s < 45) | (v < 135) & (s < 150)) & ~green).astype(np.uint8), cv2.MORPH_OPEN, el(4)) > 0      # 물자국이 지나가 회색으로 뜬 벽
    shade = cv2.morphologyEx(((v >= 90) & (v < 165) & (s < 14)).astype(np.uint8), cv2.MORPH_OPEN, el(6)) > 0      # 새 양식의 회색 음영 벽
    n, l, st, _ = cc(core, 8); keep = np.zeros(n, bool)
    for i in range(1, n): x, y, w, hh, a = st[i]; keep[i] = max(w, hh) >= 14 and a >= 60
    w = keep[l]; n, l, st, _ = cc(mid, 8); hit = np.unique(l[cv2.dilate(w.astype(np.uint8), el(3)) > 0]); hit2 = set(np.unique(l[cv2.dilate(w.astype(np.uint8), el(11)) > 0])); ok = np.zeros(n, bool); ok[hit] = True
    blk = np.bincount(l.ravel(), weights=(v < 60).ravel(), minlength=n)
    for i in range(1, n): ok[i] |= blk[i] >= .2*st[i][4] and (max(st[i][2], st[i][3]) >= 20 and st[i][4] >= 100 or i in hit2 and max(st[i][2], st[i][3]) >= 10 and st[i][4] >= 40)      # 창·문 사이에 홀로 선 벽 토막
    ok[0] = False
    w |= ok[l]; sh = np.zeros_like(w); n, l, st, _ = cc(shade, 8)
    for i in range(1, n):
        m = l == i
        if st[i][4] >= 60 and max(st[i][2], st[i][3]) >= 20 and (cv2.dilate(m.astype(np.uint8), el(5)) > 0)[w].any(): sh |= m
    w |= sh; edge = (v < 128) & ~green & (cv2.dilate(w.astype(np.uint8), el(3)) > 0); return w | edge, g, sh
def thick(w):
    n = []
    for a in (w, w.T):
        d = np.diff(np.pad(a.astype(np.int8), ((0, 0), (1, 1))), axis=1); p, q = np.where(d == 1), np.where(d == -1); n.append(q[1]-p[1])
    n = np.concatenate(n); n = n[(n >= 3) & (n <= 16)]; return float(np.median(n)) if len(n) else 6.
# ── 축척
def scale(T, v):
    A = [scale_(T, v, q) for q in (170, 200)]; return max(A, key=lambda a: (a[0] is not None, int(a[1].split()[2].split('/')[0]) if a[1] else 0))
def scale_(T, v, lim):
    """치수 글자마다 바로 옆 치수선의 눈금 사이 화소를 재어 mm/화소 를 냄. 돌려줌: 값, 근거"""
    dk = v < lim; H, W = v.shape; R = []
    for t, c, x, y, w, h, up in T:
        k = re.sub(r'[,. ]', '', t)
        if not re.fullmatch(r'\d{3,5}', k) or '.' in t: continue
        N = int(k); D = dk.T if up else dk; a, b, L = (y, x, h) if up else (x, y, w); best = None
        for o in range(4, 24):
            for s in ((1, -1)):
                r = int(round(b+s*o))
                if not 2 <= r < D.shape[0]-2: continue
                row = D[r]; i = int(round(a))
                if not 0 < i < len(row) or not row[max(0, i-3):i+4].all(): continue
                p = i
                while p > 1 and (row[p-1] or row[p-2]): p -= 1
                q = i
                while q < len(row)-2 and (row[q+1] or row[q+2]): q += 1
                if q-p < 18: continue
                tick = [j for j in range(max(1, p-2), min(len(row)-1, q+3)) if D[max(0, r-4):r-1, j].sum()+D[r+2:r+5, j].sum() >= 3 or D[max(0, r-2):r+3, j].all()]; g = []
                for j in tick:
                    if g and j-g[-1][-1] <= 2: g[-1].append(j)
                    else: g.append([j])
                g = [np.mean(z) for z in g]; lo = [z for z in g if z < i-3]; hi = [z for z in g if z > i+3]
                if lo and hi: best = (min(hi)-max(lo)); break
            if best: break
        if best and best > 12: R.append((N/best, N, best, up))
    if len(R) >= 2: top = np.percentile([r[0] for r in R], 85); R = [r for r in R if .65*top < r[0] < 1.5*top]      # 눈금을 놓치면 이웃 칸까지 재어 값이 몇 배로 작아짐
    if len(R) >= 2:
        z = np.array([r[0] for r in R]); z0 = np.median(np.repeat(z, [max(1, int(r[2]/10)) for r in R])); m = max(z, key=lambda q: (abs(z/q-1) < .035).sum()*1000-abs(np.log(q/z0))); g = [r for r in R if abs(r[0]/m-1) < .035]
        if len(g) < .5*len(R): g = [r for r in R if abs(r[0]/z0-1) < .08]      # 치수끼리 어긋난 그림(축척 없이 그린 평면도)은 가운뎃값
        k = sum(r[1] for r in g)/sum(r[2] for r in g); near = [abs(r[0]/k-1) for r in R if abs(r[0]/k-1) < .3]
        if len(g) >= 2: return k, f'치수 글자 {len(g)}/{len(R)}개', [round(100*float(np.mean(near)), 1), [(r[1], round(r[0], 2)) for r in R]]
    return None, None, []
# ── 다각형
def poly(m, eps=1.1, up=4):
    """마스크 → 화소 모서리에 맞춘 다각형(구멍 포함). 거의 가로·세로인 변은 곧게"""
    m = np.pad(m.astype(np.uint8), 2); g = cv2.resize(m, None, fx=up, fy=up, interpolation=cv2.INTER_NEAREST); cs, hi = cv2.findContours(g, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); out = []
    if hi is None: return None
    def ring(c):
        p = cv2.approxPolyDP(c, eps*up, True).reshape(-1, 2).astype(float)
        if len(p) < 3: return None
        n = len(p)
        for _ in range(2):
            for i in range(n):
                a, b = p[i], p[(i+1) % n]; dx, dy = abs(a-b)
                if dx and (dx <= 1.6*up and dy > 3*dx or dx <= 3*up and dy > 14*dx): a[0] = b[0] = (a[0]+b[0])/2
                elif dy and (dy <= 1.6*up and dx > 3*dy or dy <= 3*up and dx > 14*dy): a[1] = b[1] = (a[1]+b[1])/2
        return p
    hole = {}
    for i, c in enumerate(cs):
        if hi[0][i][3] >= 0: hole.setdefault(hi[0][i][3], []).append(c)
    for i, c in enumerate(cs):
        if hi[0][i][3] >= 0: continue
        p = ring(c)
        if p is None: continue
        q = Polygon(p).buffer(0)
        for h_ in hole.get(i, []):
            r = ring(h_)
            if r is not None and len(h_) > 8: q = q.difference(Polygon(r).buffer(0))
        out.append(q)
    q = unary_union(out).buffer(0) if out else None
    if q is None or q.is_empty: return None
    from shapely.affinity import affine_transform
    return affine_transform(q, [1/up, 0, 0, 1/up, -2+.5/up, -2+.5/up])
def rings(g): return [{'밖': [[round(a, 2), round(b, 2)] for a, b in p.exterior.coords[:-1]], '구멍': [[[round(a, 2), round(b, 2)] for a, b in r.coords[:-1]] for r in p.interiors]} for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 1]
# ── 읽기
def read(b, name='', py='', area=None, texts=None):
    import plan_ocr
    c, h, s, v = colours(b); W, green, shade = walls(b, h, s, v); T = texts if texts is not None else plan_ocr.read(b); th = thick(W & ~shade); H_, W_ = v.shape; R = {'단지': name, '평형': py, '전용': area, '그림': [W_, H_], '벽두께_화소': round(th, 1), '미확인': [], '없음': []}; un = R['미확인'].append
    free = (s < 15) & (v >= 208) & ~W; n, lab, st, _ = cc(free)      # 무채색 밝은 화소끼리(옅게 번진 문틀 선에서도 갈라짐)
    area_ = st[:, 4]; mode = np.zeros(n, int)
    cnt = np.zeros((n, 9), int); np.add.at(cnt, (lab.ravel(), c.ravel()), 1); mode = cnt.argmax(1); tint = cnt[:, 1]+cnt[:, 2]+cnt[:, 3]+cnt[:, 4]; white = (cnt[:, 8]+cnt[:, 7]*.4+cnt[:, 0]*.5) > .75*np.maximum(area_, 1)
    top = np.zeros(n); np.maximum.at(top, lab.ravel(), np.where(s < 14, v, 0).ravel()); slim = np.minimum(st[:, 2], st[:, 3]) <= 7; white |= slim & (top >= 236) & (tint < .35*np.maximum(area_, 1))      # 얇은 창틀 칸은 가장자리 번짐이 대부분이라 가장 밝은 화소로 봄
    wd = cv2.dilate(W.astype(np.uint8), el(5)) > 0
    # 벽 사이 틈의 납작한 흰 칸 = 창짝·문틀, 문이 쓸고 가는 부채꼴 = 문. 옅게 번진 선에서도 갈라지게 순백 화소만으로 따로 가름
    lim = max(th*1.35, th+2.5); slab, arcs, SW = [], [], []; nw, lw, sw, _ = cc((s < 18) & (v >= 236) & ~W)
    for i in range(1, nw):
        x, y, w, hh, a = sw[i]; t, L = min(w, hh), max(w, hh)
        if 1 <= t <= lim and L >= 6 and L >= 1.6*t and a >= .62*w*hh and L < .6*W_: SW.append(['h' if w >= hh else 'v', x, y, x+w, y+hh, 1]); slab.append((x, y, w, hh)); continue
        if not (14 <= w <= 60 and 14 <= hh <= 60 and abs(w-hh) <= .36*max(w, hh)): continue
        f = a/(w*hh); m = lw[y:y+hh, x:x+w] == i; q = max(2, int(min(w, hh)*.18))
        if not .56 <= f <= .92: continue
        cor = [m[:q, :q].mean(), m[:q, -q:].mean(), m[-q:, -q:].mean(), m[-q:, :q].mean()]; e = int(np.argmin(cor)); rest = [cor[k] for k in range(4) if k != e]
        if cor[e] > .3 or sum(rest)/3 < .6: continue
        yy, xx = np.mgrid[0:hh, 0:w]; ox, oy = [(w, hh), (0, hh), (0, 0), (w, 0)][e]; rr = np.hypot((xx+.5-ox)/w, (yy+.5-oy)/hh)
        if (m == (rr <= 1.0)).mean() >= .86: arcs.append((i, e, (int(x), int(y), int(w), int(hh))))
    # 납작한 칸을 한 줄로 이어 개구부로. 양 끝이 벽(또는 문틀)에 닿아야 함
    def beside(q):      # 벽이 끊긴 자리에 있어야 개구부. 벽 옆에 나란히 붙은 조각(타일 격자 따위)은 뺌
        k, x0, y0, x1, y1, _ = q; a, b_ = (W[max(0, y0-3):y0, x0:x1].any(0), W[y1:y1+3, x0:x1].any(0)) if k == 'h' else (W[y0:y1, max(0, x0-3):x0].any(1), W[y0:y1, x1:x1+3].any(1)); return max(a.mean() if a.size else 0, b_.mean() if b_.size else 0) > .5
    B = [q for q in SW if not beside(q)]; slab = [(q[1], q[2], q[3]-q[1], q[4]-q[2]) for q in B]; ch = True
    while ch:
        ch = False
        for i in range(len(B)):
            for j in range(i+1, len(B)):
                p, q = B[i], B[j]
                if p[0] != q[0]: continue
                u = [p[0], min(p[1], q[1]), min(p[2], q[2]), max(p[3], q[3]), max(p[4], q[4]), 0]; H1 = p[0] == 'h'; gl = max(p[1], q[1])-min(p[3], q[3]) if H1 else max(p[2], q[2])-min(p[4], q[4]); gt = max(p[2], q[2])-min(p[4], q[4]) if H1 else max(p[1], q[1])-min(p[3], q[3])
                if gl <= 4 and gt <= 3 and (u[4]-u[2] if H1 else u[3]-u[1]) <= th*1.5+1: u[5] = p[5]+q[5] if gt < 0 else max(p[5], q[5]); B[i] = u; del B[j]; ch = True; break      # 나란한 두 줄(이중창)은 창짝 수를 더하지 않음
            if ch: break
    def endwall(o):
        k, x0, y0, x1, y1, _ = o; r = 5
        return (W[max(0, y0-1):y1+1, max(0, x0-r):x0].any(), W[max(0, y0-1):y1+1, x1:x1+r].any()) if k == 'h' else (W[max(0, y0-r):y0, max(0, x0-1):x1+1].any(), W[y1:y1+r, max(0, x0-1):x1+1].any())
    O = [o for o in B if all(endwall(o)) and (o[3]-o[1] if o[0] == 'h' else o[4]-o[2]) >= 14]
    def covered(k, x0, y0, x1, y1): return any(o[0] == k and min(x1, o[3])-max(x0, o[1]) > .4*(x1-x0) and min(y1, o[4])-max(y0, o[2]) > .4*(y1-y0) for o in O)
    t_ = int(round(th))
    for i, e, (x, y, w, hh) in arcs:      # 부채꼴은 있는데 문틀이 안 잡힌 자리: 경첩 모서리에 붙은 두 변 바깥이 벽 사이 흰 틈인지
        hc = (e+2) % 4; cand = [('h', x, y-t_-1, x+w, y-1) if hc in (0, 1) else ('h', x, y+hh+1, x+w, y+hh+t_+1), ('v', x-t_-1, y, x-1, y+hh) if hc in (0, 3) else ('v', x+w+1, y, x+w+t_+1, y+hh)]; best = None
        for q in cand:
            k, x0, y0, x1, y1 = q
            if covered(*q): best = None; break
            z = v[max(0, y0):y1, max(0, x0):x1]; sz = s[max(0, y0):y1, max(0, x0):x1]
            if not z.size: continue
            f = ((z > 200) & (sz < 20)).mean(); g = [k, x0, y0, x1, y1, 1]
            for _ in range(8):
                L, R_ = endwall(g)
                if L and R_: break
                if not L: g[1 if k == 'h' else 2] -= 1
                if not R_: g[3 if k == 'h' else 4] += 1
            if f > .55 and all(endwall(g)) and (best is None or f > best[0]): best = (f, g)
        if best: O.append(best[1])
    # 개구부를 벽 두께까지 넓힘(테두리 선 포함)
    block = W.copy(); ops = []
    for k, x0, y0, x1, y1, m in O:
        def grow(lo, hi, A, B_):      # 두께 방향: 양 끝에 닿은 벽 토막의 두께에 맞춤(길게 이어진 옆 벽은 뺌)
            G_ = []
            for line in (A, B_):
                c0 = [q for q in range(max(0, lo-1), min(len(line), hi+1)) if line[q]]
                if not c0: continue
                p_, q_ = c0[0], c0[-1]
                while p_ > 0 and line[p_-1]: p_ -= 1
                while q_ < len(line)-1 and line[q_+1]: q_ += 1
                if q_+1-p_ <= th*1.6: G_.append((p_, q_+1))
            if not G_: return lo-1, hi+1
            a_, b_ = min(q[0] for q in G_), max(q[1] for q in G_); return (min(lo, a_), max(hi, b_)) if b_-a_ <= th*1.8 else (lo-1, hi+1)
        if k == 'h':
            y0, y1 = grow(y0, y1, W[:, max(0, x0-5):x0].any(1), W[:, x1:x1+5].any(1)); f = lambda x: W[y0:y1, x].mean() > .34
            for _ in range(6): x0 -= x0 > 0 and not f(x0-1); x1 += x1 < W_ and not f(x1)
        else:
            x0, x1 = grow(x0, x1, W[max(0, y0-5):y0].any(0), W[y1:y1+5].any(0)); f = lambda y: W[y, x0:x1].mean() > .34
            for _ in range(6): y0 -= y0 > 0 and not f(y0-1); y1 += y1 < H_ and not f(y1)
        e0, e1 = (W[y0:y1, max(0, x0-4):x0], W[y0:y1, x1:x1+4]) if k == 'h' else (W[max(0, y0-4):y0, x0:x1], W[y1:y1+4, x0:x1]); side = (W[max(0, y0-4):y0-1, x0:x1], W[y1+1:y1+4, x0:x1]) if k == 'h' else (W[y0:y1, max(0, x0-4):x0-1], W[y0:y1, x1+1:x1+4])
        if not (e0.size and e1.size and e0.any(1 if k == 'h' else 0).mean() > .3 and e1.any(1 if k == 'h' else 0).mean() > .3) or max(z.mean() if z.size else 0 for z in side) > .6: continue      # 양 끝이 벽 두께로 이어지고 옆이 벽이 아니어야 함
        if (x1-x0 if k == 'h' else y1-y0) > .7*W_ or (y1-y0 if k == 'h' else x1-x0) > th*2.4: continue
        zs = [c[z].ravel() for z in ((slice(max(0, y0-9), max(0, y0-3)), slice(x0, x1)), (slice(y1+3, y1+9), slice(x0, x1)))] if k == 'h' else [c[z].ravel() for z in ((slice(y0, y1), slice(max(0, x0-9), max(0, x0-3))), (slice(y0, y1), slice(x1+3, x1+9)))]
        if not any(min(x1, a[2][0]+a[2][2])-max(x0, a[2][0]) > -4 and min(y1, a[2][1]+a[2][3])-max(y0, a[2][1]) > -4 for a in arcs) and all(z.size and (z == 4).mean() > .25 for z in zs): continue      # 욕실 안 칸막이 틈
        block[y0:y1, x0:x1] = True; ops.append({'벽': k, '자리': [x0, y0, x1, y1], '창짝': m})
    # 벽으로 둘러싸인 곳
    sn, sl, ss, _ = cc(~block); outer = set(np.unique(np.concatenate([sl[0], sl[-1], sl[:, 0], sl[:, -1]])))-{0}
    for o in list(ops):
        x0, y0, x1, y1 = o['자리']; m_ = max(4, int(th)); z = [sl[max(0, y0-m_):y0, x0:x1], sl[y1:y1+m_, x0:x1]] if o['벽'] == 'h' else [sl[y0:y1, max(0, x0-m_):x0], sl[y0:y1, x1:x1+m_]]; z = [np.bincount(a[a > 0]).argmax() if (a > 0).any() else 0 for a in z]
        if (z[0] in outer) != (z[1] in outer):
            i = z[0] if z[1] in outer else z[1]; w_, h_, a_ = ss[i][2], ss[i][3], ss[i][4]
            if i and min(w_, h_) < 3.5*th and ((c[sl == i] == 8).mean() > .8): block[y0:y1, x0:x1] = W[y0:y1, x0:x1]; ops.remove(o)
    sn, sl, ss, _ = cc(~block); outer = set(np.unique(np.concatenate([sl[0], sl[-1], sl[:, 0], sl[:, -1]])))-{0}
    # 바닥 색 씨앗: 바둑판은 작은 회색 네모가 모인 곳
    g7 = c == 7; m7, l7, s7, _ = cc(cv2.morphologyEx(g7.astype(np.uint8), cv2.MORPH_OPEN, el(3))); sq = np.zeros(v.shape, np.uint8)
    for i in range(1, m7):
        x, y, w, hh, a = s7[i]
        if 5 <= w <= 19 and 5 <= hh <= 19 and a > .6*w*hh: sq[l7 == i] = 1
    chk = cv2.morphologyEx(sq, cv2.MORPH_CLOSE, el(17)); chk = cv2.morphologyEx(chk, cv2.MORPH_OPEN, el(22)) > 0
    seed = np.zeros(v.shape, np.uint8)
    for k in (1, 2, 3, 4):
        m = cv2.morphologyEx((c == k).astype(np.uint8), cv2.MORPH_CLOSE, el(3)); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, el(5)) > 0; seed[m & ~block & (seed == 0)] = k
    seed[chk & ~block] = 5
    for i in range(1, sn):      # 작은 얼룩(마루 위 물자국의 베이지 따위)은 둘레 색으로
        pass
    for k in (1, 2, 3, 4):
        n1, l1, s1, _ = cc((seed == k)); 
        for i in range(1, n1):
            if s1[i][4] < 260:
                x, y, w, hh, a = s1[i]; sub = seed[max(0, y-6):y+hh+6, max(0, x-6):x+w+6]; m = l1[max(0, y-6):y+hh+6, max(0, x-6):x+w+6] == i; ot = np.bincount(sub[~m], minlength=6); ot[0] = 0; ot[k] = 0; sub[m] = ot.argmax() if ot.max() > 3 else 0
    M1 = fill(cv2.morphologyEx((seed == 1).astype(np.uint8), cv2.MORPH_CLOSE, el(9)) > 0) & (seed == 2)
    n1, l1, s1, _ = cc(M1); seed[M1] = np.where(np.array([z[4] < 2500 for z in s1])[l1][M1], 1, 2)
    # 흰 칸·회색 칸(선으로 둘러싸임): 삼각형 둘 = 수납장, 넷 = 가위표
    obj = []; used = {i for i in range(1, n) if any(min(st[i][0]+st[i][2], x+w)-max(st[i][0], x) > .7*st[i][2] and min(st[i][1]+st[i][3], y+hh)-max(st[i][1], y) > .7*st[i][3] for x, y, w, hh in slab+[a[2] for a in arcs])}; tri = []; minA = 90
    for i in range(1, n):
        if i in used or area_[i] < 25 or mode[i] not in (0, 7, 8) or seed[lab == i].any() and (seed[lab == i] > 0).mean() > .4: continue
        x, y, w, hh, a = st[i]
        if sl[y:y+hh, x:x+w][lab[y:y+hh, x:x+w] == i][0] in outer and a > 3000: continue
        m = (lab[y:y+hh, x:x+w] == i); p = cv2.approxPolyDP(max(cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea), max(1.6, .06*max(w, hh)), True)
        if len(p) == 3 and .3 < a/(w*hh) < .72 and min(w, hh) >= 5: tri.append(i)
    par = {i: i for i in tri}
    def root(i):
        while par[i] != i: i = par[i]
        return i
    for a_, i in enumerate(tri):
        for j in tri[a_+1:]:
            p, q = st[i], st[j]
            if p[0] <= q[0]+q[2]+3 and q[0] <= p[0]+p[2]+3 and p[1] <= q[1]+q[3]+3 and q[1] <= p[1]+p[3]+3:
                x0, y0, x1, y1 = min(p[0], q[0]), min(p[1], q[1]), max(p[0]+p[2], q[0]+q[2]), max(p[1]+p[3], q[1]+q[3])
                if not block[y0+1:y1-1, x0+1:x1-1].any(): par[root(i)] = root(j)
    G = {}
    for i in tri: G.setdefault(root(i), []).append(i)
    for L in G.values():
        x0, y0 = min(st[i][0] for i in L), min(st[i][1] for i in L); x1, y1 = max(st[i][0]+st[i][2] for i in L), max(st[i][1]+st[i][3] for i in L); fr = sum(area_[i] for i in L)/((x1-x0)*(y1-y0))
        if fr < .6 or min(x1-x0, y1-y0) < 7: continue
        obj.append({'무엇': '가위표' if len(L) >= 4 else '빗금' if len(L) == 2 else '빗금?', '자리': [int(x0), int(y0), int(x1), int(y1)], 'ids': L}); used |= set(L)
    spc = {}
    for i in range(1, sn):
        if i in outer: continue
        q = np.bincount(seed[sl == i], minlength=6)[1:]; spc[i] = int(q.argmax())+1 if q.max() > 120 else 0
    # 방 이름표: 색 씨앗을 벽 안에서 가장 가까운 곳으로 퍼뜨림. 흰·회색 칸(수납·설비·기구)은 따로
    hold = np.zeros(v.shape, np.int32)
    for k, o in enumerate(obj, 1): x0, y0, x1, y1 = o['자리']; z = hold[max(0, y0-1):y1+1, max(0, x0-1):x1+1]; z[~block[max(0, y0-1):y1+1, max(0, x0-1):x1+1]] = k
    for i in range(1, n):
        if i in used or area_[i] < minA: continue
        x, y, w, hh, a = st[i]; m = lab[y:y+hh, x:x+w] == i; sp = sl[y:y+hh, x:x+w][m][0]
        if sp in outer or not spc.get(sp) or (seed[y:y+hh, x:x+w][m] > 0).mean() > .25: continue
        if mode[i] in (7, 8) or white[i]: obj.append({'무엇': '회색 칸' if mode[i] == 7 else '흰 칸', '자리': [int(x), int(y), int(x+w), int(y+hh)], 'ids': [i]}); z = hold[y:y+hh, x:x+w]; z[m & (z == 0)] = len(obj)
    label = np.zeros(v.shape, np.int32); rooms = []; ins = np.isin(sl, [i for i, k in spc.items() if k])
    sd = np.zeros(v.shape, np.int32)
    for k in (1, 2, 3, 4, 5):
        m = cv2.morphologyEx((seed == k).astype(np.uint8), cv2.MORPH_CLOSE, el(9)).astype(bool) & ins & ~((seed > 0) & (seed != k)); n1, l1, s1, _ = cc(m)
        for i in range(1, n1):
            if (seed[l1 == i] == k).sum() < (260 if k != 4 else 120): continue
            rooms.append({'색': KIND[k]}); sd[l1 == i] = len(rooms)
    R['색'] = np.dstack([h, s, v])
    if not rooms: return {**R, '오류': '색 있는 바닥을 찾지 못함(양식이 다름)'}
    # 같은 둘러싸인 곳 안에서만 퍼뜨림
    dist, idx = cv2.distanceTransformWithLabels((sd == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); ys, xs = np.where(sd > 0); lut = np.zeros(idx.max()+1, np.int32); lut[idx[ys, xs]] = sd[ys, xs]; near = lut[idx]
    todo = ins & (hold == 0); label[todo] = near[todo]
    for i, k in spc.items():      # 벽 너머 색으로 잘못 퍼진 곳은 그 칸의 색으로
        if not k: continue
        m = (sl == i); own = np.unique(sd[m]); own = own[own > 0]; bad = m & (label > 0) & ~np.isin(label, own)
        if bad.any() and len(own): label[bad] = max(own, key=lambda q: ((sd == q) & m).sum())
    # 작은 흰 칸이 욕실이면 기구, 마루면 싱크대
    mm, why, used_n = scale(T, v); inside = label > 0
    for k, o in enumerate(obj, 1): o['화소'] = int((hold == k).sum())
    num = [(float(t), x, y) for t, q, x, y, w, hh, u in T if re.fullmatch(r'\d{1,2}\.\d{1,2}', t)]
    R['_'] = dict(W=W, green=green, shade=shade, ops=ops, arcs=arcs, label=label, rooms=rooms, obj=obj, hold=hold, sl=sl, spc=spc, outer=outer, block=block, T=T, num=num, th=th, v=v, c=c, lab=lab, st=st, seed=seed, mm=(mm, why, used_n), n=n, white=white, mode=mode); return R
# ── 정리: 세대 경계, 방 이름, 문·창 종류, 기구, 넓이 대조
def finish(R):
    from shapely.affinity import affine_transform
    q = R.pop('_'); W, block, sl, label, hold, v, c, T, th, green = [q[k] for k in ('W', 'block', 'sl', 'label', 'hold', 'v', 'c', 'T', 'th', 'green')]; ops, rooms, obj, spc, outer, st, lab = [q[k] for k in ('ops', 'rooms', 'obj', 'spc', 'outer', 'st', 'lab')]; H, X = v.shape; un, no = R['미확인'], R['없음']
    mm, why, info = q['mm']; b0 = R.pop('색') ; h_, s_ = b0[..., 0], b0[..., 1]
    names = [(re.sub(r"[^가-힣]", '', t), x, y) for t, p, x, y, w, h, u in T if re.search('[가-힣]', t)]; at = lambda m, x, y: m[min(H-1, max(0, int(y))), min(X-1, max(0, int(x)))]
    # 같은 둘러싸인 곳의 같은 색은 한 방
    lead, par = {}, list(range(len(rooms)+1)); sp = [0]*(len(rooms)+1)
    for i, r in enumerate(rooms, 1):
        z = sl[(label == i)]; z = z[z > 0]; sp[i] = int(np.bincount(z).argmax()) if z.size else 0; k = (sp[i], r['색']); par[i] = lead.setdefault(k, i)
    big = lambda k: (label == k).sum()
    par = np.array(par); label = par[label]; ids = [i for i in np.unique(label) if i]
    floor = [i for i in ids if rooms[i-1]['색'] == '마루']; main = max(floor or ids, key=big); ms = sp[main]
    # 바둑판이 마루와 떨어진 작은 칸이면 현관이 아님. 마루 안의 작은 베이지 얼룩은 갈색 조리대
    for i in list(ids):
        r = rooms[i-1]
        if r['색'] == '현관' and sp[i] != ms and big(i) < 1500: ids.remove(i); spc[sp[i]] = 0; label[label == i] = 0
        elif r['색'] == '침실' and sp[i] in [sp[f] for f in floor] and big(i) < 3500: ids.remove(i); label[label == i] = next(f for f in floor if sp[f] == sp[i])
    # 갈색 조리대(흰 조리대 대신 그린 양식)
    br = cv2.morphologyEx(((h_ >= 5) & (h_ <= 22) & (s_ >= 55) & (s_ < 118) & (v >= 95) & (v < 172)).astype(np.uint8), cv2.MORPH_OPEN, el(7)); br = cv2.morphologyEx(cv2.morphologyEx(br, cv2.MORPH_CLOSE, el(1, 41)) | cv2.morphologyEx(br, cv2.MORPH_CLOSE, el(41, 1)), cv2.MORPH_OPEN, el(13)); br = (cv2.morphologyEx(br, cv2.MORPH_OPEN, el(13)) > 0) & ~block & np.isin(label, floor) | (cv2.morphologyEx(br, cv2.MORPH_OPEN, el(13)) > 0) & ~block & (hold > 0) & np.isin(sl, [sp[f] for f in floor]); n, l, z, _ = cc(br)
    for i in range(1, n):
        x, y, w, h, a = z[i]
        if a >= 700: obj.append({'무엇': '갈색 조리대', '자리': [int(x), int(y), int(x+w), int(y+h)], 'ids': []}); hold[l == i] = len(obj)
    # 칸(hold)의 화소를 둘레에서 가장 가까운 방에 붙여 방 바닥을 채움
    rm = label.copy(); d, ix = cv2.distanceTransformWithLabels((label == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); ys, xs = np.where(label > 0); lut = np.zeros(ix.max()+1, np.int32); lut[ix[ys, xs]] = label[ys, xs]; near = lut[ix]
    for i in ids: own = np.isin(near, [j for j in ids if sp[j] == sp[i]]); m = (sl == sp[i]) & (label == 0); rm[m & own] = near[m & own]; rm[m & ~own] = i
    for i in [i for i in ids if rooms[i-1]['색'] == '현관']:      # 현관 바닥 = 바둑판과 거기 붙은 신발장을 함께 싸는 네모
        m = label == i; ys, xs = np.where(m); bx = [xs.min(), ys.min(), xs.max()+1, ys.max()+1]
        for k, o in enumerate(obj, 1):
            x0, y0, x1, y1 = o['자리']; z = hold == k
            if o['무엇'] in ('가위표', '갈색 조리대') or not z.any() or not np.isin(sl[z], sp[i]).any(): continue
            if x0 <= bx[2]+4 and x1 >= bx[0]-4 and y0 <= bx[3]+4 and y1 >= bx[1]-4 and (min(y1, bx[3])-max(y0, bx[1]) > .6*(y1-y0) or min(x1, bx[2])-max(x0, bx[0]) > .6*(x1-x0)) and (x1-x0)*(y1-y0) < 1.2*(bx[2]-bx[0])*(bx[3]-bx[1]): o['현관'] = i; bx = [min(bx[0], x0), min(bx[1], y0), max(bx[2], x1), max(bx[3], y1)]
        g = int(th); x0, y0, x1, y1 = bx; f = lambda a: a.size and a.any(0).mean() > .55
        if f(block[max(0, y0-g):y0, x0:x1]): y0 -= g
        if f(block[y1:y1+g, x0:x1]): y1 += g
        if f(block[y0:y1, max(0, x0-g):x0].T): x0 -= g
        if f(block[y0:y1, x1:x1+g].T): x1 += g
        z = np.zeros(m.shape, bool); z[max(0, y0):y1, max(0, x0):x1] = True; z &= sl == sp[i]; own = [j for j in ids if sp[j] == sp[i] and j != i]
        lost_ = (rm == i) & ~z; rm[z] = i
        if own and lost_.any(): m2 = np.isin(label, own); d2, ix2 = cv2.distanceTransformWithLabels((~m2).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); ys, xs = np.where(m2); lut = np.zeros(ix2.max()+1, np.int32); lut[ix2[ys, xs]] = label[ys, xs]; rm[lost_] = lut[ix2][lost_]
    # 개구부 양쪽
    def side(o):
        x0, y0, x1, y1 = o['자리']; r = max(3, int(th*.6)); out = []
        for z in ((slice(max(0, y0-r), y0), slice(x0, x1)), (slice(y1, y1+r), slice(x0, x1))) if o['벽'] == 'h' else ((slice(y0, y1), slice(max(0, x0-r), x0)), (slice(y0, y1), slice(x1, x1+r))):
            a, b = sl[z].ravel(), rm[z].ravel(); a = a[a > 0]; b = b[b > 0]; out.append((int(np.bincount(a).argmax()) if a.size else 0, int(np.bincount(b).argmax()) if b.size else 0))
        return out
    for o in ops:
        x0, y0, x1, y1 = o['자리']; z = v[y0:y1, x0:x1].astype(int); z = z if o['벽'] == 'h' else z.T; z = z[1:-1] if z.shape[0] > 4 else z; t = np.where((z < 190).mean(0) > .6)[0]; t = [q_ for q_ in t if 5 < q_ < z.shape[1]-6]; o['창짝'] = 1+sum(1 for a, q_ in enumerate(t) if a == 0 or q_-t[a-1] > 4)
        o['옆'] = side(o); x0, y0, x1, y1 = o['자리']; o['호'] = None
        for i, e, (x, y, w, h) in q['arcs']:
            hx, hy = [(x, y), (x+w, y), (x+w, y+h), (x, y+h)][(e+2) % 4]; g = 6
            if o['벽'] == 'h' and min(x+w, x1)-max(x, x0) > .6*w and (abs(y-y1) <= g or abs(y+h-y0) <= g): o['호'] = (0 if y+h <= (y0+y1)/2+g else 1, 'L' if abs(hx-x0) < abs(hx-x1) else 'R', w)
            if o['벽'] == 'v' and min(y+h, y1)-max(y, y0) > .6*h and (abs(x-x1) <= g or abs(x+w-x0) <= g): o['호'] = (0 if x+w <= (x0+x1)/2+g else 1, 'L' if abs(hy-y0) < abs(hy-y1) else 'R', h)
    ent = [i for i in ids if rooms[i-1]['색'] == '현관' and sp[i] == ms]; unit0 = {sp[i] for i in ids}; front = None
    dry = {sp[i] for i in ids if rooms[i-1]['색'] in ('마루', '현관', '침실')}
    cand = [o for o in ops if o['호'] and any(a[0] in dry and b[0] not in unit0 and (a[1] in ent or not ent) and not green[sl == b[0]].mean() > .3 for a, b in (o['옆'], o['옆'][::-1]))]
    if cand: front = max(cand, key=lambda o: o['호'][2]); front['현관문'] = True
    else: un.append('현관문 자리(그림에서 찾지 못함)')
    # 세대 안: 마루에서 개구부로 이어진 곳(현관문은 넘지 않음)
    seen, go = {ms}, [ms]; via = {}
    while go:
        a = go.pop()
        for o in ops:
            if o is front: continue
            for p, r in (o['옆'], o['옆'][::-1]):
                if p[0] == a and r[0] and r[0] not in seen and r[0] not in outer: seen.add(r[0]); via[r[0]] = o; (go.append(r[0]) if r[0] in unit0 else None)
    lost = [i for i in ids if sp[i] not in seen]
    for i in lost: un.append(f"{rooms[i-1]['색']} 한 곳: 세대와 이어진 문을 그림에서 찾지 못함"); seen.add(sp[i])
    inn = {i: rooms[i-1]['색'] for i in ids}; body = np.isin(sl, [sp[i] for i in ids]); nb = cv2.dilate(body.astype(np.uint8), el(int(th*2+3))) > 0
    # 축척: 치수 글자 → 방 넓이 숫자 → 전용면적
    k3 = el(int(th*2)+3); dryb = np.isin(rm, [i for i in ids if inn[i] != '발코니']); cl = cv2.morphologyEx(np.pad(dryb, 40).astype(np.uint8), cv2.MORPH_CLOSE, k3)[40:-40, 40:-40] > 0; cl &= ~np.isin(sl, [i for i in range(1, sl.max()+1) if i not in {sp[j] for j in ids}]) & ~np.isin(rm, [i for i in ids if inn[i] == '발코니']); netpx = int(cl.sum()); hit = {}
    for t, x, y in q['num']:
        i = at(rm, x, y)
        if i in inn: hit.setdefault(int(i), []).append(t)
    for i, L in hit.items(): rooms[i-1]['표기'] = round(sum(L), 2)
    pure = [i for i in hit if inn[i] == '침실']; rp = [math.sqrt(sum(hit[i])*1e6/(rm == i).sum()) for i in pure]; ar = float(np.median(rp)) if rp else None; ne = math.sqrt(R['전용']*1e6/netpx) if R['전용'] else None
    R['축척'] = {'치수글자': mm and round(mm, 3), '치수근거': why, '치수끼리_어긋남%': info[0] if info else None, '방넓이': ar and round(ar, 3), '전용면적': ne and round(ne, 3)}
    if not mm: mm, why = (ar, '방 넓이 숫자') if ar else (ne, '전용면적(치수·방 넓이 숫자 없음)')
    if not mm: return {**R, '오류': '축척을 정할 근거가 없음'}
    R['축척'].update({'쓴값': round(mm, 3), '쓴근거': why}); A = lambda px: px*mm*mm/1e6
    if info and info[0] > 4.5: un.append(f"치수 글자끼리 평균 {info[0]}% 어긋남(원본 그림이 치수대로 그려지지 않음)")
    def crossed(i):
        m = fill(sl == i); k_ = max(cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea); x, y, w, h = cv2.boundingRect(k_); dk = cv2.dilate(((v < 200) & m & ~W).astype(np.uint8), el(5 if min(w, h) > 14 else 3)) > 0
        for e_ in np.arange(1.5, 12, .5):
            cs = cv2.approxPolyDP(k_, e_, True).reshape(-1, 2)
            if len(cs) <= 4: break
        if len(cs) != 3 and m.sum() > .9*w*h: cs = np.array([(x, y), (x+w-1, y), (x+w-1, y+h-1), (x, y+h-1)])
        n_, L = len(cs), 0
        for a in range(n_):
            for b_ in range(a+2, n_):
                if (b_+1) % n_ == a: continue
                t = np.linspace(.12, .88, 60)[:, None]; p_ = (cs[a]*(1-t)+cs[b_]*t).round().astype(int); L += dk[p_[:, 1], p_[:, 0]].mean() > .7
        return L >= 2 or (n_ == 3 and dk.sum() > .1*m.sum())
    # 나머지 둘러싸인 칸
    cells = []; cross = {}
    for k, o in enumerate(obj, 1):
        if o['무엇'] == '가위표': x0, y0, x1, y1 = o['자리']; z = sl[y0:y1, x0:x1].ravel(); z = z[z > 0]; o['칸'] = int(np.bincount(z).argmax()) if z.size else 0; cross[o['칸']] = cross.get(o['칸'], 0)+(x1-x0)*(y1-y0)
    for i in range(1, sl.max()+1):
        if i in {sp[j] for j in ids} or i in outer: continue
        m = sl == i; a = int(m.sum())
        if A(a) < .03: continue
        t = [n_ for n_, x, y in names if at(sl, x, y) == i]; gray = np.isin(c[m], (7,)).mean() > .4; X_ = cross.get(i, 0) > .5*a or A(a) < 6 and crossed(i); near_ = (nb & m).any(); kind = '세대밖'
        if i in seen:
            fr = via[i]['옆']; f = next((p[1] for p in fr if p[0] != i), 0); fk = inn.get(f)
            if gray or t and t[0] not in ('전실', '계단실', '복도'): kind, use = '세대안', t[0] if t else ('수납 칸' if fk in ('침실', '마루') and not (via[i]['호'] and A(a) > 1.2) else '부속 칸(용도 미확인)')
            else: use = '창 너머 흰 칸(용도 미확인)'
        elif X_ and (near_ or (cv2.dilate(m.astype(np.uint8), el(int(th*2+3))) > 0)[np.isin(sl, [z['곳'] for z in cells if z['갈래'] == '막힌칸'])].any()): kind, use = '막힌칸', '가위표(설비 통로)'
        elif t: use = t[0]
        elif near_ and A(a) < 3 and front and i in [p[0] for p in front['옆']]: use = '현관문 바깥(전실·복도)'
        elif near_ and A(a) < 3: kind, use = '막힌칸', '이어진 문 없음(용도 미확인)'
        else: use = '현관문 바깥(전실·복도)' if front and i in [p[0] for p in front['옆']] else '계단실·승강기·복도'
        if green[m].mean() > .5: kind, use = '세대밖', '화단'
        cells.append({'곳': i, '갈래': kind, '용도': use, 'px': a})
    kd = {z['곳']: z for z in cells}
    for o in ops:
        for p, u in (o['옆'], o['옆'][::-1]):
            if p[0] in kd and kd[p[0]]['갈래'] == '막힌칸' and u[0] in kd and kd[u[0]]['갈래'] == '세대밖' and '가위표' not in kd[p[0]]['용도']: kd[p[0]].update({'갈래': '세대밖', '용도': '전실·복도에 딸린 칸'})
    for k, o in enumerate(obj, 1):      # 방 안에 벽 없이 선 가위표 칸
        if o['무엇'] == '가위표' and o['칸'] in {sp[j] for j in ids}: cells.append({'곳': -k, '갈래': '막힌칸', '용도': '가위표(설비 통로)', 'px': int((hold == k).sum())}); rm[hold == k] = 0
    # 방 이름
    def named(i): return [n_ for n_, x, y in names if at(rm, x, y) == i]
    order = {'마루': 0, '침실': 1, '욕실': 3, '현관': 4, '발코니': 5}; cnt = {}; RS = []
    outside = lambda i: any(p[1] == i and (r[0] in outer or r[0] == 0 or inn.get(r[1]) == '발코니') for o in ops if not o.get('현관문') for p, r in (o['옆'], o['옆'][::-1]))
    for i in sorted(ids, key=lambda i: (order[inn[i]], -(rm == i).sum())):
        a = A((rm == i).sum()); N = ''.join(named(i)); k = inn[i]
        if k == '마루': has = ('거실' in N or not N and i == main, '주방' in N or '식당' in N); nm = '거실·주방' if all(has) or i == main and has[0] and not any('주방' in n_ or '식당' in n_ for n_, _, _ in names) else '주방·식당' if has[1] else '거실'
        elif k == '침실': nm = '드레스룸' if ('드레' in N or '스룸' in N) and '침실' not in N or '침실' not in N and not outside(i) and (a < 4.2 or a < 6 and any('침실' in n_ for n_, _, _ in names)) else '침실'
        else: nm = k
        cnt[nm] = cnt.get(nm, 0)+1; RS.append([i, nm, cnt[nm]])
    for z in RS: rooms[z[0]-1]['이름'] = z[1]+(f' {z[2]}' if cnt[z[1]] > 1 else '')
    if any(n_ in ('드레스룸',) or '드레' in n_ for n_, _, _ in names) and '드레스룸' not in cnt: un.append('드레스룸 경계(침실과 벽·문 없이 트여 침실에 합쳐 둠)')
    # ── 벡터로: 벽 = 그림의 검은 화소 다각형. 개구부 자리는 네모로 정확히 파냄
    x_, y_ = np.where(body.any(0))[0][0]-th, np.where(body.any(1))[0][-1]+1+th; t_ = [mm, 0, 0, -mm, -x_*mm, y_*mm]; V = lambda g: affine_transform(g, t_); r10 = lambda a: round(a/10)*10
    P = V(poly(block)); keep = body | np.isin(sl, [z['곳'] for z in cells if z['갈래'] != '세대밖' and z['곳'] > 0]) ; zone = cv2.dilate(keep.astype(np.uint8), el(int(round(th*2.2))|1)) > 0; frame = box(0, -H*mm, 0, 0)
    OPS = []; cut = []; shut = {z['곳'] for z in cells if z['갈래'] == '막힌칸'}
    for o in ops:
        s = [p[0] for p in o['옆']]; r = [p[1] for p in o['옆']]
        if not any(z in seen or z in shut for z in s): continue
        x0, y0, x1, y1 = o['자리']; g = V(box(x0, y0, x1, y1)).bounds; g = [round(z, 1) for z in g]; hz = o['벽'] == 'h'; L, D = (g[2]-g[0], g[3]-g[1]) if hz else (g[3]-g[1], g[2]-g[0]); L2, D2 = r10(L), max(30, r10(D)); m0, m1 = (g[0]+g[2])/2, (g[1]+g[3])/2
        if L2 < 250: un.append(f'{L2}밀리 틈(문·창 여부)'); continue
        g = [m0-L2/2, m1-D2/2, m0+L2/2, m1+D2/2] if hz else [m0-D2/2, m1-L2/2, m0+D2/2, m1+L2/2]; nm = [rooms[k-1].get('이름') if k else None for k in r]; ck = [next((z['용도'] for z in cells if z['곳'] == a), '바깥') for a in s]; nm = [a or b for a, b in zip(nm, ck)]; kin = [inn.get(k) for k in r]
        # 화면 위쪽(또는 왼쪽)이 옆[0]. 안쪽 = 현관문은 집 안, 창은 방 쪽, 그 밖은 문이 열려 들어가는 쪽
        inside = 0 if r[0] and not r[1] else 1 if r[1] and not r[0] else (0 if kin[1] == '발코니' else 1 if kin[0] == '발코니' else None); hinge = swing = None
        if o['호']:
            typ, way = '문', '여닫이'; sw = o['호'][0]; inside = inside if inside is not None else sw; swing = '안쪽' if sw == inside else '바깥쪽'; e = o['호'][1]
            # 안쪽에서 바라볼 때 왼쪽·오른쪽. 가로벽: 아래쪽(1)에서 위를 보면 왼쪽=L. 세로벽: 왼쪽(0)에서 오른쪽을 보면 왼쪽=위(L)
            same = (inside == 1) if hz else (inside == 0); hinge = {'L': '왼', 'R': '오른'}[e] if same else {'L': '오른', 'R': '왼'}[e]
        else:
            fold = sum(1 for k, w in enumerate(obj, 1) if w['무엇'] in ('빗금?', '흰 칸') and w.get('화소', 0)*mm*mm < 250000 and w['자리'][0] <= x1+8 and w['자리'][2] >= x0-8 and w['자리'][1] <= y1+8 and w['자리'][3] >= y0-8) if '수납 칸' in nm else 0
            if fold >= 2: typ, way = '문', '접이'
            elif '수납 칸' in nm: typ, way = '문', '미닫이' if o['창짝'] > 1 else '방식미확인'
            elif all(kin) and '발코니' not in kin: typ, way = '문', '미닫이' if o['창짝'] > 1 else '방식미확인'
            elif '발코니' in kin and any(k and k != '발코니' for k in kin): typ, way = ('분합문', '미닫이') if o['창짝'] > 1 and L2 >= 1500 else ('창', '미닫이') if o['창짝'] > 1 else ('창', '방식미확인')
            else: typ, way = '창', '미닫이' if o['창짝'] > 1 else '방식미확인'
            inside = inside if inside is not None else (0 if kin[1] is None else 1)
        if o.get('현관문'): typ = '현관문'
        elif typ == '문' and '욕실' in kin: typ = '욕실문'
        elif typ == '문' and '수납 칸' in nm: typ = '수납문'
        elif typ == '문' and '발코니' in kin: typ = '발코니문'
        elif typ == '문': typ = '방문'
        if way == '방식미확인' and L2 >= 1500 and typ == '창': way = '미닫이'; o['창짝'] = 2; typ = '분합문' if '발코니' in kin and any(k and k != '발코니' for k in kin) else typ; un.append(f'{nm[0]}–{nm[1]} {typ} 짝 수(눈금이 흐려 2짝으로 둠)')
        if way == '방식미확인': un.append(f"{nm[0]}–{nm[1]} {typ} 여는 방식")
        dir_ = ([(0, 1), (0, -1)] if hz else [(-1, 0), (1, 0)])[inside]      # 안쪽을 가리키는 방향(위가 +y)
        cut.append(box(*g)); OPS.append({'종류': typ, '방식': way, '경첩': hinge, '열림': swing, '폭': L2, '두께': D2, '자리': [round(z, 1) for z in g], '벽': '가로' if hz else '세로', '안쪽': list(dir_), '짝': max(1, min(6, o['창짝'])) if way == '미닫이' else (2 if way == '접이' and L2 < 1000 else 4 if way == '접이' else 1), '잇는곳': nm, '안방': nm[inside], '밖방': nm[1-inside]})
    cutu = unary_union(cut) if cut else Polygon(); ring_ = cutu.buffer(mm*1.2, join_style=2); P = P.union(ring_.intersection(P.buffer(mm*2.2, join_style=2))).difference(cutu) if cut else P      # 개구부 둘레를 벽에 딱 붙임
    Z = V(poly(zone)); P = P.buffer(0); inW = P.intersection(Z).buffer(0); outW = P.difference(Z).buffer(0); thin = [g for g in getattr(outW, 'geoms', [outW]) if not g.is_empty and g.buffer(-th*mm*.3).is_empty]; inW = unary_union([inW, *[g.buffer(.5, join_style=2) for g in thin]]).buffer(0) if thin else inW; outW = outW.difference(inW); solid_ = P.union(cutu)
    free = V(box(0, 0, X, H)).difference(solid_); fp = [g for g in getattr(free, 'geoms', [free])]; from shapely.geometry import Point
    def space(i):
        m = sl == i; dt = cv2.distanceTransform(np.pad(m, 1).astype(np.uint8), cv2.DIST_L2, 5); y, x = np.unravel_index(dt.argmax(), dt.shape); p = V(Point(x-.5, y-.5)); return next((g for g in fp if g.contains(p)), None)
    out = []
    for s in sorted({sp[i] for i in ids}):
        g = space(s); L = [i for i in ids if sp[i] == s]
        if g is None: un.append('방 바깥 테두리 하나를 만들지 못함'); continue
        for k, o in enumerate(obj, 1):
            if o['무엇'] == '가위표' and o.get('칸') == s: g = g.difference(V(box(*o['자리'])))
        L.sort(key=lambda i: (rm == i).sum())
        for n_, i in enumerate(L):
            p = g if n_ == len(L)-1 else (lambda z: z.intersection(g) if z is not None else Polygon())(V(poly(cv2.morphologyEx((rm == i).astype(np.uint8), cv2.MORPH_CLOSE, el(5)), 2.)))
            p = p.buffer(0); g = g.difference(p) if n_ < len(L)-1 else g; p = max(getattr(p, 'geoms', [p]), key=lambda z: z.area)
            out.append({'이름': rooms[i-1]['이름'], '갈래': inn[i], '다각형': [list(map(lambda c_: [round(c_[0], 1), round(c_[1], 1)], r.coords[:-1])) for r in (p.exterior, *p.interiors)], '넓이': round(p.area/1e6, 2), '표기': rooms[i-1].get('표기'), '_g': p})
    seq = {z[0]: k for k, z in enumerate(RS)}; nmk = {rooms[i-1]['이름']: seq[i] for i in seq}; out.sort(key=lambda r: nmk[r['이름']])
    CE = []
    for z in cells:
        g = space(z['곳']) if z['곳'] > 0 else V(box(*obj[-z['곳']-1]['자리']))
        if g is None: continue
        CE.append({'갈래': z['갈래'], '용도': z['용도'], '넓이': round(g.area/1e6, 2), '다각형': [[[round(a, 1), round(b, 1)] for a, b in g.exterior.coords[:-1]]]})
    R['방'] = out; R['칸'] = CE; R['개구부'] = OPS; R['벽'] = rings(inW); R['세대밖_벽'] = rings(outW)
    # ── 고정 기구
    fx = []; G = {r['이름']: r['_g'] for r in out}; idn = {i: rooms[i-1]['이름'] for i in ids}
    def put(kind, room, bx, **k): g = V(box(*bx)).bounds; fx.append({'종류': kind, '방': room, '자리': [round(z, 1) for z in g], **k})
    def rects(m, lo=300, hi=1000):      # 조리대·장을 벽 따라 놓인 네모들로 나눔
        m = m.copy().astype(np.uint8); got = []; a0 = m.sum()
        while m.sum() > .06*a0 and len(got) < 6:
            best = (0, None); hgt = np.zeros(m.shape[1], int)
            for y in range(m.shape[0]):
                hgt = (hgt+1)*(m[y] > 0); stk = []
                for x in range(m.shape[1]+1):
                    hh = hgt[x] if x < m.shape[1] else 0; s0 = x
                    while stk and stk[-1][1] >= hh:
                        s0, h0 = stk.pop(); a = h0*(x-s0)
                        if a > best[0]: best = (a, (s0, y-h0+1, x, y+1))
                    stk.append((s0, hh))
            if best[1] is None: break
            x0, y0, x1, y1 = best[1]; m[y0:y1, x0:x1] = 0
            if min(x1-x0, y1-y0)*mm >= lo*.8: got.append(best[1])
        return got
    groups = {}
    for k, o in enumerate(obj, 1):
        m = hold == k; a = m.sum()
        if o['무엇'] == '가위표' or not a: continue
        i = int(np.bincount(near[m]).argmax())
        if i not in inn or not np.isin(sl[m], sp[i]).any(): continue
        rk = inn[i]
        if o['무엇'].startswith('빗금') or rk != '욕실': 
            e = cv2.dilate(m.astype(np.uint8), el(7)) > 0; e = e & ~m & (label > 0); w = np.bincount(label[e], minlength=len(rooms)+1) if e.any() else np.zeros(len(rooms)+1, int); ent_ = sum(w[j] for j in ent)
            if (o.get('현관') or ent_ > .25*max(1, w.sum())) and o['무엇'] != '갈색 조리대': g_ = ('신발장', ent[0])
            elif o['무엇'] == '빗금?' and a*mm*mm < 250000: continue
            elif o['무엇'] == '빗금': g_ = ('붙박이장' if rk == '침실' else '수납장', i)
            elif rk == '마루': g_ = ('조리대', i)
            elif rk == '침실': g_ = ('붙박이장', i) if A(a) > .3 else None
            else: g_ = None
            if g_: groups.setdefault(g_, np.zeros(m.shape, bool)); groups[g_] |= m if o['무엇'] != '빗금' else (lambda z: (z.__setitem__((slice(o['자리'][1], o['자리'][3]), slice(o['자리'][0], o['자리'][2])), True), z)[1])(np.zeros(m.shape, bool))
    for (kd, i), m in groups.items():
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, el(13)) > 0; m &= ~block; n, l, z, _ = cc(m)
        for k in range(1, n):
            x, y, w, h, a = z[k]
            if A(a) < (.45 if kd == '조리대' else .12): continue
            f = fill(l[y:y+h, x:x+w] == k)
            f = cv2.morphologyEx(f.astype(np.uint8), cv2.MORPH_OPEN, el(max(3, int(250/mm)))) > 0; RR = rects(f)
            for r in RR: put('하부장' if kd == '조리대' else kd, idn[i], (x+r[0], y+r[1], x+r[2], y+r[3]))
            if kd == '조리대':      # 개수대·가열대 그림: 조리대 안의 선 뭉치
                dk = (v[y:y+h, x:x+w] < 175) & (cv2.erode(np.pad(f, 1).astype(np.uint8), el(7))[1:-1, 1:-1] > 0) if not (hold[y:y+h, x:x+w][f] > 0).mean() < .1 else None
                if any(o['무엇'] == '갈색 조리대' and o['자리'][0] < x+w and o['자리'][2] > x and o['자리'][1] < y+h and o['자리'][3] > y for o in obj): dk = (np.abs(v[y:y+h, x:x+w].astype(int)-int(np.median(v[y:y+h, x:x+w][f]))) > 40) & (cv2.erode(np.pad(f, 1).astype(np.uint8), el(5))[1:-1, 1:-1] > 0)
                dk = dk.astype(np.uint8); dk &= ~(cv2.morphologyEx(dk, cv2.MORPH_OPEN, el(1, 40)) | cv2.morphologyEx(dk, cv2.MORPH_OPEN, el(40, 1)))      # 조리대 테두리 줄은 뺌
                n2, l2, z2, _ = cc(cv2.morphologyEx(dk.astype(np.uint8), cv2.MORPH_CLOSE, el(7)), 8)
                for j in range(1, n2):
                    a0, b0_, w2, h2, a2 = z2[j]
                    if min(w2, h2)*mm < 170 or max(w2, h2)*mm > 1300: continue
                    cr = v[y+b0_:y+b0_+h2, x+a0:x+a0+w2].astype(np.uint8); big_ = cv2.resize(cv2.copyMakeBorder(cr, 6, 6, 6, 6, cv2.BORDER_REPLICATE), None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC); S_ = min(w2, h2)*4; ci = cv2.HoughCircles(big_, cv2.HOUGH_GRADIENT, 1, S_*.6, param1=120, param2=20, minRadius=int(S_*.24), maxRadius=int(S_*.5)); nc = 0 if ci is None else len(ci[0]); asp = max(w2, h2)/min(w2, h2)
                    # 화구 둘은 나란한 같은 무늬 → 반쪽끼리 닮음
                    A_, B2 = (cr[:, :w2//2], cr[:, w2-w2//2:]) if w2 >= h2 else (cr[:h2//2], cr[h2-h2//2:]); B2 = B2[:, ::-1] if w2 >= h2 else B2[::-1]; sim = float(np.corrcoef(cv2.GaussianBlur(A_, (3, 3), 0).ravel().astype(float), cv2.GaussianBlur(B2, (3, 3), 0).ravel().astype(float))[0, 1]) if A_.size > 20 else 0
                    ink = float((cr[int(h2*.22):h2-int(h2*.22), int(w2*.22):w2-int(w2*.22)] < 175).mean()); put('가열대' if ink > .22 and sim > .3 and 1.2 < asp < 2.8 else '개수대', idn[i], (x+a0, y+b0_, x+a0+w2, y+b0_+h2), 닮음=[round(sim, 2), round(ink, 2), round(asp, 2)])
    # 욕실 기구: 흰 칸 조각의 크기·모양
    for i in [j for j in ids if inn[j] == '욕실']:
        m = sl == sp[i]; L = []; arcb = [a[2] for a in q['arcs']]
        nw, lw, sw, _ = cc((s_ < 20) & (v >= 205) & m & (c != 4))
        for k in range(1, nw):
            x, y, w, h, a = sw[k]; lo, hi = sorted((w*mm, h*mm)); f = a/(w*h)
            if any(min(x+w, X0+W0)-max(x, X0) > .8*w and min(y+h, Y0+H0)-max(y, Y0) > .8*h for X0, Y0, W0, H0 in arcb): continue
            L.append((x, y, w, h, a, lo, hi, f))
        px = lambda z: (min(z[2], z[3]), max(z[2], z[3])); tubs = [z for z in L if 12 <= px(z)[0] <= 30 and 42 <= px(z)[1] <= 85 and px(z)[1]/px(z)[0] > 1.9 and z[7] > .87]; tub = None
        for z in tubs:      # 안쪽 물통 → 그것을 품은 바깥 테두리
            o = [w for w in L if w is not z and w[0] <= z[0] and w[1] <= z[1] and w[0]+w[2] >= z[0]+z[2] and w[1]+w[3] >= z[1]+z[3] and px(w)[0] < 2.3*px(z)[0]]; bx = min(o, key=lambda w: w[2]*w[3]) if o else z; tub = bx; put('욕조', idn[i], (bx[0], bx[1], bx[0]+bx[2], bx[1]+bx[3])); break
        L = [z for z in L if not tub or not (z[0] >= tub[0]-1 and z[1] >= tub[1]-1 and z[0]+z[2] <= tub[0]+tub[2]+1 and z[1]+z[3] <= tub[1]+tub[3]+1)]
        tank = [z for z in L if 3 <= px(z)[0] <= 7 and 6 <= px(z)[1] <= 15 and 1.3 < px(z)[1]/px(z)[0] < 3 and z[7] >= .85 and 18 <= z[4] <= 100]
        egg = [z for z in L if 10 <= px(z)[0] and 13 <= px(z)[1] <= 26 and 118 <= z[4] <= 420 and px(z)[1]/px(z)[0] < 1.65]
        bowl = [z for z in egg if .64 <= z[7] < .79]; oval = [z for z in egg if .79 <= z[7] < .93]; B = max(bowl, key=lambda z: z[4]) if bowl else None
        if B: put('세면대', idn[i], (B[0], B[1], B[0]+B[2], B[1]+B[3]))
        Tn = max(oval, key=lambda z: z[4]) if oval else max(tank, key=lambda z: z[4]) if tank else None
        if Tn: put('변기', idn[i], (Tn[0], Tn[1], Tn[0]+Tn[2], Tn[1]+Tn[3]))
        for nm_, ok in (('세면대', B), ('변기', Tn), ('욕조', tub)):
            if not ok: no.append(f'{idn[i]} {nm_}(그림에 없거나 알아보지 못함)')
    # 뒷면(벽 쪽) 방향과 기준점
    for f in fx:
        x0, y0, x1, y1 = f['자리']; cx, cy = (x0+x1)/2, (y0+y1)/2; D = {'왼': 0, '오른': 0, '아래': 0, '위': 0}; g = G[f['방']]; w = x1-x0; h = y1-y0; P_ = inW.union(cutu)
        from shapely.geometry import LineString
        dist = {}
        for d_, (ux, uy, half) in {'왼': (-1, 0, w/2), '오른': (1, 0, w/2), '아래': (0, -1, h/2), '위': (0, 1, h/2)}.items():
            ry = LineString([(cx, cy), (cx+ux*4000, cy+uy*4000)]).intersection(P_); dist[d_] = max(0, (0 if ry.is_empty else ry.distance(Point(cx, cy)))-half) if not ry.is_empty else 4000
        f['벽까지'] = {k: round(z) for k, z in dist.items()}; lg = ('아래', '위') if w >= h else ('왼', '오른')
        if f['종류'] in ('하부장', '신발장', '붙박이장', '수납장', '욕조'): c_ = lg if max(w, h) > 1.15*min(w, h) or min(dist[k] for k in lg) < 60 else tuple(dist); f['뒤'] = min(c_, key=lambda k: dist[k])
        else: f['뒤'] = min(dist, key=lambda k: dist[k])
    for f in fx:      # 개수대·가열대는 얹힌 조리대의 뒤쪽을 따름
        if f['종류'] in ('개수대', '가열대'):
            b_ = box(*f['자리']); u = [k for k in fx if k['종류'] == '하부장' and box(*k['자리']).intersects(b_)]
            if u: f['뒤'] = max(u, key=lambda k: box(*k['자리']).intersection(b_).area)['뒤']
    STD = {'변기': (380, 700), '세면대': (500, 450), '개수대': (800, 460), '가열대': (590, 500)}
    for f in fx:      # 평면도 기호는 위치만 뜻이 있고 크기는 실제가 아님 → 표준 크기로 벽(또는 조리대 뒤)에 맞춤
        if f['종류'] not in STD: continue
        W_, D_ = STD[f['종류']]; x0, y0, x1, y1 = f['자리']; cx, cy = (x0+x1)/2, (y0+y1)/2; k = f['뒤']; gap = f['벽까지'][k]; lim = None
        if f['종류'] in ('개수대', '가열대'):
            b_ = box(*f['자리']); u = [z for z in fx if z['종류'] == '하부장' and box(*z['자리']).intersects(b_)]
            if not u: continue
            lim = max(u, key=lambda z: box(*z['자리']).intersection(b_).area)['자리']; dep = (lim[3]-lim[1]) if k in ('위', '아래') else (lim[2]-lim[0]); run = (lim[2]-lim[0]) if k in ('위', '아래') else (lim[3]-lim[1]); D_ = min(D_, dep-60); W_ = min(W_, run-40); w_ = 30
        if k in ('위', '아래'):
            yb = (lim[3]-(dep-D_)/2 if k == '위' else lim[1]+(dep-D_)/2) if lim else (y1+gap if k == '위' else y0-gap); cx = min(max(cx, lim[0]+20+W_/2), lim[2]-20-W_/2) if lim else cx; f['자리'] = [cx-W_/2, yb-D_, cx+W_/2, yb] if k == '위' else [cx-W_/2, yb, cx+W_/2, yb+D_]
        else:
            xb = (lim[2]-(dep-D_)/2 if k == '오른' else lim[0]+(dep-D_)/2) if lim else (x1+gap if k == '오른' else x0-gap); cy = min(max(cy, lim[1]+20+W_/2), lim[3]-20-W_/2) if lim else cy; f['자리'] = [xb-D_, cy-W_/2, xb, cy+W_/2] if k == '오른' else [xb, cy-W_/2, xb+D_, cy+W_/2]
        f['자리'] = [round(z, 1) for z in f['자리']]; f['크기'] = '표준'
    R['기구'] = fx
    for k in ('개수대', '가열대'):
        if not any(f['종류'] == k for f in fx): no.append(f'{k}(그림에서 알아보지 못함)')
    if not any(f['종류'] == '하부장' for f in fx): no.append('싱크대(그림에서 알아보지 못함)')
    no += ['상부장(평면도에 표시 없음)', '후드(평면도에 표시 없음)', '조명(평면도에 표시 없음)', '중문(평면도에 표시 없음)']; un += ['문·창 높이와 창턱 높이(평면도에 없어 기본값)', '천장 높이(평면도에 없어 기본값 2300)']
    net = sum(r['_g'].area for r in out if r['갈래'] != '발코니')/1e6; dr = [r for r in out if r['표기'] and r['갈래'] == '침실'] or [r for r in out if r['표기']]; hf = th*mm/2; ctr = lambda r: r['_g'].buffer(hf, join_style=2).area/1e6
    E1, E2 = [r['넓이']/r['표기']-1 for r in dr], [ctr(r)/r['표기']-1 for r in dr]; base = '벽 중심선' if E1 and abs(np.median(E2)) < abs(np.median(E1)) else '벽 안쪽'
    ex, exc = netpx*mm*mm/1e6, V(poly(cl)).buffer(hf, join_style=2).area/1e6; pc = lambda a: round(a/R['전용']*100-100, 1) if R['전용'] else None
    R['검사'] = {'방수': len(out), '세대안_바닥_㎡': round(net, 2), '세대안_벽포함_㎡': round(ex, 2), '전용대비%_안목': pc(ex), '전용대비%_중심선': pc(exc), '방넓이_기준': base if dr else None, '방별오차%': {r['이름']: round((ctr(r) if base == '벽 중심선' else r['넓이'])/r['표기']*100-100, 1) for r in out if r['표기']}, '개구부': {k: sum(1 for o in OPS if o['종류'] == k) for k in sorted({o['종류'] for o in OPS})}}
    for r in out: r.pop('_g')
    R['_변환'] = {'x0': float(x_), 'y1': float(y_), 'mm': mm}; R['미확인'] = list(dict.fromkeys(un)); R['없음'] = list(dict.fromkeys(no)); return R
def overlay(b, R, out):
    """원본 그림 위에 읽은 벽·방·문·기구를 겹친 확인 그림"""
    from PIL import Image, ImageDraw, ImageFont
    t = R['_변환']; F = lambda p: (p[0]/t['mm']+t['x0'], t['y1']-p[1]/t['mm']); S = 2; im = Image.fromarray(cv2.cvtColor(b, cv2.COLOR_BGR2RGB)).convert('RGB'); im = im.resize((im.width*S, im.height*S)); im = Image.blend(im, Image.new('RGB', im.size, 'white'), .35); L = Image.new('RGBA', im.size); d = ImageDraw.Draw(L); K = lambda r: [tuple(z*S for z in F(p)) for p in r]
    ft = None
    for p in ('/usr/share/fonts/truetype/nanum/NanumGothic.ttf', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 'C:/Windows/Fonts/malgun.ttf'):
        if os.path.exists(p): ft = ImageFont.truetype(p, 20); break
    col = {'마루': (230, 160, 60, 70), '침실': (240, 220, 120, 80), '발코니': (120, 200, 120, 80), '욕실': (90, 170, 240, 80), '현관': (170, 120, 220, 90)}
    for r in R['방']: d.polygon(K(r['다각형'][0]), fill=col[r['갈래']], outline=(60, 60, 60, 200))
    for z in R['칸']: d.polygon(K(z['다각형'][0]), fill={'세대밖': (120, 120, 120, 60), '막힌칸': (230, 60, 60, 90), '세대안': (150, 220, 220, 110)}[z['갈래']])
    for w in R['벽']:
        for r in [w['밖'], *w['구멍']]: d.line(K(r)+K(r[:1]), fill=(220, 0, 0, 255), width=2)
    for o in R['개구부']: x0, y0, x1, y1 = o['자리']; d.polygon(K([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), fill=(0, 90, 255, 150) if o['종류'] in ('창', '분합문') else (0, 150, 60, 170) if o['종류'] != '현관문' else (255, 0, 200, 200))
    for o in R['기구']: x0, y0, x1, y1 = o['자리']; d.polygon(K([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), outline=(200, 0, 200, 255), width=3); (d.text(K([((x0+x1)/2, (y0+y1)/2)])[0], o['종류'], fill=(160, 0, 160, 255), font=ft, anchor='mm') if ft else 0)
    im = Image.alpha_composite(im.convert('RGBA'), L); d = ImageDraw.Draw(im)
    if ft:
        for r in R['방']: p = max((Polygon(r['다각형'][0], r['다각형'][1:]).buffer(0),), key=lambda z: z.area).representative_point(); d.text(K([(p.x, p.y)])[0], f"{r['이름']} {r['넓이']}㎡", fill=(0, 0, 160), font=ft, anchor='mm', stroke_width=3, stroke_fill='white')
        for z in R['칸']: p = Polygon(z['다각형'][0]).buffer(0).representative_point(); d.text(K([(p.x, p.y)])[0], f"{z['용도'][:9]} {z['넓이']}", fill=(150, 0, 0), font=ft, anchor='mm', stroke_width=3, stroke_fill='white')
    im.convert('RGB').save(out)
def main():
    import argparse, time; a = argparse.ArgumentParser(); a.add_argument('그림'); a.add_argument('결과'); a.add_argument('--단지', default=''); a.add_argument('--평형', default=''); a.add_argument('--전용', type=float); a.add_argument('--출처', default='네이버 부동산 평면도'); a.add_argument('--겹침'); a = a.parse_args(); t = time.time()
    b = cv2.imdecode(np.fromfile(a.그림, np.uint8), cv2.IMREAD_COLOR); R = finish(read(b, a.단지, a.평형, a.전용)) if b is not None else {'오류': '그림을 열지 못함'}
    if '오류' in R: print('못 함:', R['오류']); return 2
    R['출처'] = a.출처; R['걸린초'] = round(time.time()-t, 2); json.dump(R, open(a.결과, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if a.겹침: overlay(b, R, a.겹침)
    print(json.dumps({'축척': R['축척'], '검사': R['검사'], '칸': [(z['갈래'], z['용도'], z['넓이']) for z in R['칸']], '미확인': R['미확인'], '초': R['걸린초']}, ensure_ascii=False)); return 0
if __name__ == '__main__': sys.exit(main())
