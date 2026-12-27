# -*- coding: utf-8 -*-
"""벽 두께와 축척의 근거. 평면도의 벽은 정해진 굵기의 선이라 두께로 읽지 않는다. 벽 중심선은 그대로 두고 두께만 표준값(plan_std.json)으로 바꾼다.
spaces(): 벽으로 둘러싸인 칸마다 테두리 변을 하나씩 밀어 새 칸을 냄 · scale(): 방 넓이 표기와 전용면적으로 축척을 품"""
import json, math, os
import numpy as np
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
STD = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'plan_std.json'), encoding='utf-8'))
def by_year(rows, y): return next(r for r in rows if (y or 1995) <= r[0])      # 준공을 모르면 1995년으로 봄
def pair(a, b, year):
    """맞닿은 두 칸의 갈래 → (벽 종류, 두께)"""
    W = STD['벽']; s = {a, b}
    if '바깥' in s and s & {'발코니'}: k = '발코니바깥벽'
    elif '바깥' in s and '공용' not in s: k = '외벽'
    elif '공용' in s: k = '경계벽'
    elif '발코니' in s and len(s) > 1: k = '외벽'
    elif '욕실' in s: k = '욕실벽'
    else: k = '안벽'
    return k, by_year(W['외벽']['준공별'], year)[1] if k == '외벽' else W[k]['값']
def spaces(S, kind, solid, w0, year, centre=False, side=None):
    """S = 칸 다각형들(밀리), kind = 칸마다 갈래, w0 = 그림 벽 굵기. centre=True 면 벽 중심선까지 넓힌 칸. side(가운데, 바깥 방향) = 바깥 벽 토막의 종류. → (새 칸들, 벽 기록)"""
    from shapely import STRtree
    tree = STRtree(S); far = 450.; log = {}
    def ray(p, n, me):
        ln = LineString([(p[0]+n[0]*.5, p[1]+n[1]*.5), (p[0]+n[0]*far, p[1]+n[1]*far)]); best = None
        for j in tree.query(ln):
            if j == me: continue
            z = ln.intersection(S[j])
            if not z.is_empty:
                d = z.distance(Point(p))
                if best is None or d < best[0]: best = (d, int(j))
        return best
    def ring(r, me):
        c = list(r.coords[:-1]); m = len(c); E = []
        for i in range(m):
            a, b = np.array(c[i]), np.array(c[(i+1) % m]); L = float(np.hypot(*(b-a)))
            if L < 1e-6: continue
            t = (b-a)/L; n = np.array([t[1], -t[0]]); mid = (a+b)/2
            if S[me].contains(Point(*(mid+n*1.))): n = -n
            hit = [ray(a+(b-a)*f, n, me) for f in np.linspace(.08, .92, max(3, min(15, int(L/150))))]; hit = [h for h in hit if h]; off = (w0/2 if centre else 0.)
            if hit:
                g = {}
                for d, j in hit: g.setdefault(pair(kind[me], kind[j], year), []).append(d)
                (k, w), ds = max(g.items(), key=lambda z: len(z[1])); d = float(np.median(ds))
                if k == '외벽' and side: k = side(mid+n*d/2, n); w = STD['벽'][k]['값'] if k != '외벽' else w
                if k in ('안벽', '욕실벽') and d < .68*w0: k, w = '가벽', STD['벽']['가벽']['값']
                off = d/2 if centre else (d-w)/2; off = max(-120., min(130., off))
                if not centre: q = log.setdefault(k, {'길이': 0., '그림': [], '적용': w}); q['길이'] += L; q['그림'].append((L, d))
            E.append((a+n*off, t, a, b, n*off))
        out = []
        for i in range(len(E)):
            p, t, a, b, o = E[i-1]; p2, t2, a2, b2, o2 = E[i]; cr = t[0]*t2[1]-t[1]*t2[0]
            if abs(cr) < .17: out += [tuple(b+o), tuple(a2+o2)] if np.hypot(*(o-o2)) > .5 else [tuple(a2+o2)]
            else: d = p2-p; u = (d[0]*t2[1]-d[1]*t2[0])/cr; out.append(tuple(p+t*u))
        return out
    N = []
    for i, s in enumerate(S):
        try: q = Polygon(ring(s.exterior, i) if kind[i] != '바깥' else list(s.exterior.coords), [ring(h, i) for h in s.interiors]).buffer(0); q = max(getattr(q, 'geoms', [q]), key=lambda z: z.area) if not q.is_empty else s
        except Exception: q = s
        N.append(q if q.area > .5*s.area and q.area < 2.5*s.area+2e5 else s)
    if not centre:      # 두 칸이 서로 넘거나 벽이 60밀리보다 얇아지면 그 둘은 그림대로 되돌림
        for _ in range(3):
            t2 = STRtree(N); bad = {k for i in range(len(N)) for j in t2.query(N[i].buffer(60)) if j != i and N[i].distance(N[int(j)]) < 58 for k in (i, int(j)) if N[k] is not S[k]}
            if not bad: break
            for k in bad:
                if kind[k] != '바깥' or len(bad) == 1: N[k] = S[k]
        log['되돌린 칸'] = sum(a is b for a, b in zip(N, S))
    else:
        for i in range(len(N)): N[i] = N[i].buffer(0)
    for k, q in log.items():
        if isinstance(q, dict): q['그림'] = round(float(np.average([z[1] for z in q['그림']], weights=[z[0] for z in q['그림']]))); q['길이'] = round(q['길이']/1000, 1)
    return N, log
def basis(year): return '중심선' if year and year <= STD['전용면적_기준']['중심선_입주까지'] else '안쪽'
def scale(NETc, area, year, rooms):
    """벽 중심선까지의 집 넓이(밀리², 어림 축척)와 방들 [(중심선 넓이, 표기)] → 어림 축척에 곱할 비율들"""
    out = {}
    if area and NETc is not None and not NETc.is_empty:
        if basis(year) == '중심선' : out['전용면적'] = (math.sqrt(area*1e6/NETc.area), 1.7)
        else:
            t = (by_year(STD['벽']['외벽']['준공별'], year)[1]+STD['벽']['경계벽']['값'])/2; f = 1.
            for _ in range(30): f = f*math.sqrt(area*1e6/(NETc.buffer(-t/2/f, join_style=2).area*f*f))
            out['전용면적'] = (f, 2.7)
    v = [math.sqrt(b*1e6/a) for a, b in rooms if a > 1e5 and b > 1]
    if v:
        m = float(np.median(v)); s = float(np.median(np.abs(np.array(v)-m)))*148/m if len(v) > 1 else 0
        out['방 넓이'] = (m, max({1: 3., 2: 2.}.get(len(v), 1.6), s/math.sqrt(len(v))))
    return out
def mix(d):
    """두 근거의 무게 평균 → (비율, 95% 오차 %, 두 근거의 차이 %)"""
    if not d: return None
    w = {k: 1/s**2 for k, (_, s) in d.items()}; f = sum(d[k][0]*w[k] for k in d)/sum(w.values()); gap = 100*(max(z[0] for z in d.values())/min(z[0] for z in d.values())-1) if len(d) > 1 else None
    return f, 1.96/math.sqrt(sum(w.values())), gap
