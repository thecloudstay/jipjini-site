# -*- coding: utf-8 -*-
r"""평면.json(plan_read.py 결과) → 스케치업 파일. 사람 손 없이, 스케치업 프로그램·로그인 없이(공개 꾸러미 openskp, MIT).
  python plan_skp.py <평면도 그림> <결과.skp> --단지 이름 --평형 110 --전용 84.82      한 번에(읽기 → 만들기 → 검사)
  python plan_skp.py <평면.json> <결과.skp>        읽어 둔 자료로 만들기만. 같은 자리에 <결과>_빈집.skp · <결과>_검사.json (그림에서 시작하면 <결과>_겹침.png · <결과>_평면.json 도)
필요: pip install openskp==1.11.0 shapely numpy (따로 둔 폴더에 깔았으면 환경값 JJ_SKP_LIB)
구조: 벽체(한 덩어리, 문·창 자리만 뚫림) / 방마다 그룹(바닥·벽 마감·천장) / 막힌 칸 / 세대 밖(참고, 숨김) — 여기까지가 「빈집」.
  문·창·붙박이장·신발장·조리대·개수대·가열대·욕실 기구는 그룹이 아니라 컴포넌트로 뿌리에 하나씩 놓음 → 한 번 눌러 지우면 벽에는 깔끔한 구멍만 남음.
기준점: 문·창 = 개구부 바닥의 안쪽 왼쪽 모서리(안쪽에서 벽을 볼 때), 가로 +x = 폭, +y = 벽 두께(바깥으로), +z = 높이. 가구·기구 = 바닥에 닿는 뒤쪽 왼쪽 모서리(앞에서 볼 때), 몸통은 앞으로(-y).
태그: 물체 하나에 태그 하나만 붙는 규칙이라 겹쳐 씀 → 놓인 컴포넌트 「교체 가능_…」, 안쪽 조각 공종, 방 그룹 「세대 안」, 바깥 그룹 「세대 밖(참고)」.
"""
import json, math, os, sys
from collections import Counter, defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skp
from shapely import set_precision
from shapely.geometry import Polygon, LineString, box
from shapely.ops import unary_union
I = 1/25.4; H = 2300      # 천장 높이 기본값(평면도에 없음)
HIGH = {'현관문': (0, 2100), '방문': (0, 2100), '욕실문': (0, 2100), '발코니문': (0, 2100), '수납문': (0, 2100), '분합문': (0, 2100), '외부문': (0, 2100), '창': (900, 2100)}
SWAP = ['교체 가능_문', '교체 가능_창', '교체 가능_가구', '교체 가능_욕실 기구', '교체 가능_조명']; IN, OUT, SHUT = '세대 안', '세대 밖(참고)', '막힌 칸'
WORK = {'벽체': (190, 188, 184), '바닥': (201, 170, 128), '도배': (238, 235, 226), '도배_천장': (238, 235, 226), '타일': (170, 190, 200), '타일_바닥': (150, 175, 190), '목공_문': (196, 164, 126), '샷시': (150, 160, 170), '가구': (214, 205, 190), '주방 가구': (120, 140, 122), '위생 기구': (245, 245, 245)}
COL = {'벽': (240, 238, 232), '벽체': (196, 194, 190), '마루': (205, 172, 128), '장판': (224, 208, 176), '현관타일': (176, 174, 170), '욕실타일': (188, 206, 214), '발코니타일': (222, 210, 190), '천장': (250, 250, 248), '문짝': (222, 206, 182), '문틀': (190, 168, 138), '현관문': (92, 96, 100), '손잡이': (60, 60, 60), '창틀': (246, 246, 246), '유리': (170, 205, 220), '장': (232, 226, 214), '장문': (246, 243, 236), '싱크': (120, 140, 122), '상판': (236, 234, 230), '스텐': (190, 194, 198), '화구': (40, 40, 44), '도기': (250, 250, 250), '막힘': (214, 150, 140), '딸림': (206, 206, 200), '바깥': (150, 150, 150), '여는선': (90, 90, 90)}
FLOOR = {'마루': ('마루', '바닥'), '침실': ('장판', '바닥'), '현관': ('현관타일', '타일_바닥'), '욕실': ('욕실타일', '타일_바닥'), '발코니': ('발코니타일', '타일_바닥')}
polys = lambda g: [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 100]
R0 = lambda c: (round(c[0]), round(c[1]))
def ring(r): return [R0(c) for c in r.coords[:-1]]
# ── 개구부: 폭 50밀리, 두께는 비슷한 것끼리 묶음 → 같은 크기는 같은 컴포넌트
def openings(P):
    O = []; px = P['_변환']['mm']; T = []
    for o in P['개구부']:
        g = next((t for t in T if abs(t[0]-o['두께']) <= px*1.05), None)
        if g: g.append(o['두께'])
        else: T.append([o['두께'], o['두께']])
    for o in P['개구부']:
        W = max(300, round(o['폭']/50)*50); D = int(round(sum(z := next(t for t in T if o['두께'] in t)[1:])/len(z)/10)*10); x0, y0, x1, y1 = o['자리']; n = o['안쪽']; cx, cy = (x0+x1)/2, (y0+y1)/2; d = o['두께']; lo, hi = HIGH[o['종류']]
        # y축 = 안쪽의 반대, x축 = y×z
        Y = (-n[0], -n[1]); X = (Y[1], -Y[0]); org = (round(cx-X[0]*W/2-Y[0]*d/2), round(cy-X[1]*W/2-Y[1]*d/2)); q = lambda a, b: (org[0]+X[0]*a+Y[0]*b, org[1]+X[1]*a+Y[1]*b); R = lambda a0, b0, a1, b1: Polygon([q(a0, b0), q(a1, b0), q(a1, b1), q(a0, b1)])
        nm = f"{o['종류']}_{W}×{hi-lo}_{o['방식']}"+(f"{o['짝']}짝" if o['방식'] in ('미닫이', '접이') else '')+(f"_{o['경첩']}경첩_{o['열림']}열림" if o['방식'] == '여닫이' else '')+f'_벽{D}'
        O.append({**o, 'W': W, 'D': D, 'lo': lo, 'hi': hi, '원점': org, 'X': X, 'Y': Y, '구멍': R(0, -40, W, d+40), '속': R(0, 0, W, d), '문바닥': R(0, -45, W, d), '문밖': R(0, d, W, d+45), '옛': box(x0, y0, x1, y1), '이름': nm})
    return O
# ── 벽체: 높이 띠마다 단면을 구하고 겉면만 만듦(개구부 문턱 위·상인방까지 한 덩어리)
def shell(sec, zs):
    """sec[k] = zs[k]~zs[k+1] 높이의 단면. → [(바깥 고리, [구멍…])] 3차원 점(밀리미터)"""
    out = []; V = set(); S = [set_precision(s, 1) for s in sec]
    for s in S:
        for p in polys(s):
            for r in (p.exterior, *p.interiors): V |= set(ring(r))
    seg = defaultdict(list); L = sorted(V)
    for k, s in enumerate(S):
        for p in polys(s):
            for r, ccw in [(p.exterior, True)]+[(r, False) for r in p.interiors]:
                c = ring(r); a_ = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(c, c[1:]+c[:1])); c = c if (a_ > 0) == ccw else c[::-1]
                for a, b in zip(c, c[1:]+c[:1]):
                    d2 = (b[0]-a[0])**2+(b[1]-a[1])**2; m = []
                    for v in L:
                        if v in (a, b) or not (min(a[0], b[0])-1 <= v[0] <= max(a[0], b[0])+1 and min(a[1], b[1])-1 <= v[1] <= max(a[1], b[1])+1): continue
                        t = ((v[0]-a[0])*(b[0]-a[0])+(v[1]-a[1])*(b[1]-a[1]))/d2; e = abs((v[0]-a[0])*(b[1]-a[1])-(v[1]-a[1])*(b[0]-a[0]))/math.sqrt(d2)
                        if 0 < t < 1 and e < .01: m.append((t, v))
                    q = [a]+[v for _, v in sorted(m)]+[b]
                    for u, v in zip(q, q[1:]): seg[(u, v)].append(k)
    run = defaultdict(set)
    for e, ks in seg.items():
        ks.sort(); i = 0
        while i < len(ks):
            j = i
            while j+1 < len(ks) and ks[j+1] == ks[j]+1: j += 1
            run[(zs[ks[i]], zs[ks[j]+1])].add(e); i = j+1
    for (z0, z1), E in run.items():      # 한 줄로 이어진 같은 높이의 조각은 한 면으로
        nx = {}; pv = {}
        for a, b in E: nx.setdefault(a, []).append(b); pv.setdefault(b, []).append(a)
        st = lambda a, b, c: abs((b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0])) < 1e-6*max(1, math.dist(a, b)*math.dist(b, c)) and (b[0]-a[0])*(c[0]-b[0])+(b[1]-a[1])*(c[1]-b[1]) > 0; done = set()
        for a, b in sorted(E):
            if (a, b) in done: continue
            while True:
                p = [q for q in pv.get(a, []) if (q, a) not in done and st(q, a, b)]
                if not p: break
                a, b = p[0], a
            s0 = a; done.add((a, b))
            while True:
                q = [c for c in nx.get(b, []) if (b, c) not in done and st(a, b, c)]
                if not q: break
                a, b = b, q[0]; done.add((a, b))
            out.append(([(*s0, z0), (*b, z0), (*b, z1), (*s0, z1)], []))
    lv = [Polygon()]+S+[Polygon()]
    for k in range(len(zs)):
        for g, up in ((lv[k+1].difference(lv[k]), False), (lv[k].difference(lv[k+1]), True)):
            for p in polys(set_precision(g, 1)):
                o = ring(p.exterior); a_ = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(o, o[1:]+o[:1])); o = o if (a_ > 0) == up else o[::-1]; out.append(([(*c, zs[k]) for c in o], [[(*c, zs[k]) for c in ring(r)] for r in p.interiors]))
    return out
def clean(r):      # 겹친 점·한 줄 위의 점 정리
    q = [p for i, p in enumerate(r) if p != r[i-1]]; return q
# ── 컴포넌트 모양(밀리미터, 자기 축)
class Kit:
    def __init__(s, m, L, M): s.m, s.L, s.M, s.D, s.n = m, L, M, {}, Counter(); s.bb = {}
    def get(s, name, draw):
        if name not in s.D:
            s.b = [1e9]*3+[-1e9]*3
            with s.m.add_component_definition(name) as D: s.c = D; draw(s)
            s.D[name] = D; s.bb[name] = [round(v, 1) for v in s.b]
        return s.D[name]
    def face(s, P, mt, tag, g=None, **k):
        for p in P:
            for i in range(3): s.b[i] = min(s.b[i], p[i]); s.b[i+3] = max(s.b[i+3], p[i])
        (g or s.c).add_face([tuple(c*I for c in p) for p in P], s.M[mt], s.L[tag], back_material=s.M[mt], **k)
    def box(s, nm, x0, y0, z0, x1, y1, z1, mt, tag):
        with s.c.add_group(nm) as g:
            a = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; s.face([(*p, z0) for p in a[::-1]], mt, tag, g); s.face([(*p, z1) for p in a], mt, tag, g)
            for p, q in zip(a, a[1:]+a[:1]): s.face([(*p, z0), (*q, z0), (*q, z1), (*p, z1)], mt, tag, g)
    def prism(s, nm, P, z0, z1, mt, tag, top=1.):      # 둥근 물체: 다각형 기둥(위쪽 크기 비율)
        with s.c.add_group(nm) as g:
            cx, cy = sum(p[0] for p in P)/len(P), sum(p[1] for p in P)/len(P); T = [(cx+(p[0]-cx)*top, cy+(p[1]-cy)*top) for p in P]; s.face([(*p, z0) for p in P[::-1]], mt, tag, g); s.face([(*p, z1) for p in T], mt, tag, g); r = len(P) > 8
            for i in range(len(P)): j = (i+1) % len(P); s.face([(*P[i], z0), (*P[j], z0), (*T[j], z1), (*T[i], z1)], mt, tag, g, soft_edges=r, smooth_edges=r)
oval = lambda cx, cy, a, b, n=20: [(cx+a*math.cos(2*math.pi*i/n), cy+b*math.sin(2*math.pi*i/n)) for i in range(n)]
def door(o):
    W, D, h = o['W'], o['D'], o['hi']-o['lo']; mt = '현관문' if o['종류'] == '현관문' else '문짝'; tag = '목공_문'; fm = '현관문' if mt == '현관문' else '문틀'
    def draw(k):
        f = 35; k.box('문틀 왼쪽', 1, 1, 1, f, D-1, h-1, fm, tag); k.box('문틀 오른쪽', W-f, 1, 1, W-1, D-1, h-1, fm, tag); k.box('문틀 위', f, 1, h-f, W-f, D-1, h-1, fm, tag); a, b = f+3, W-f-3; way = o['방식']; out = o['열림'] == '바깥쪽'
        if way in ('미닫이', '접이') and o['짝'] > 1:
            n = o['짝']; w = (b-a)/n; t = min(35, (D-20)/2)
            for i in range(n): y = D/2-t-1 if way == '미닫이' and i % 2 else D/2+1 if way == '미닫이' else D/2-t/2; k.box(f'문짝 {i+1}', a+w*i-(15 if i and way == '미닫이' else -1), y, 8, a+w*(i+1), y+t, h-f-3, mt, tag)
        else:
            t = 40; y = D-t-6 if out else 6; k.box('문짝', a, y, 8, b, y+t, h-f-3, mt, tag)
            if way == '여닫이':
                hl = o['경첩'] == '왼'; hx = b-70 if hl else a+70; hx = hx if hl else a+10; k.box('손잡이', hx, y-40 if not out else y+t+2, 960, hx+60, y-6 if not out else y+t+36, 985, '손잡이', tag)
                # 열리는 자리(바닥 위 가는 선): 경첩에서 문짝 폭만큼 부채꼴
                cx = a if hl else b; r = b-a; sy = -1 if not out else 1; y0 = 0 if not out else D; pt = [(cx+(1 if hl else -1)*r*math.cos(t_), y0+sy*r*math.sin(t_), 5) for t_ in [math.pi/2*i/12 for i in range(13)]]+[(cx, y0, 5)]; k.c.add_polyline([tuple(c*I for c in p) for p in pt], layer=k.L['여는 방향 선'])
    return draw
def window(o):
    W, D, h = o['W'], o['D'], o['hi']-o['lo']; n = max(1, o['짝'])
    def draw(k):
        f, g = 45, 45; t = min(40, (D-12)/2); tg = '샷시'; k.box('틀 아래', 1, 1, 1, W-1, D-1, f, '창틀', tg); k.box('틀 위', 1, 1, h-f, W-1, D-1, h-1, '창틀', tg); k.box('틀 왼쪽', 1, 1, f, f, D-1, h-f, '창틀', tg); k.box('틀 오른쪽', W-f, 1, f, W-1, D-1, h-f, '창틀', tg); w = (W-2*f)/n
        for i in range(n):
            a, b = f+w*i-(20 if i else 0), f+w*(i+1)+(20 if i < n-1 else 0); y = D/2-t-1 if n > 1 and i % 2 == 0 else D/2+1 if n > 1 else D/2-t/2; z0, z1 = f+2, h-f-2
            for nm, q in (('아래', (a, y, z0, b, y+t, z0+g)), ('위', (a, y, z1-g, b, y+t, z1)), ('왼쪽', (a, y, z0+g, a+g, y+t, z1-g)), ('오른쪽', (b-g, y, z0+g, b, y+t, z1-g))): k.box(f'창짝 {i+1} {nm}', *q, '창틀', tg)
            k.box(f'유리 {i+1}', a+g, y+t/2-3, z0+g, b-g, y+t/2+3, z1-g, '유리', tg)
    return draw
def cabinet(W, D, h, kitchen=False):
    def draw(k):
        tg = '주방 가구' if kitchen else '가구'; toe = 100 if kitchen else 60; top = 30 if kitchen else 0; n = max(1, round(W/(500 if kitchen else 450))); w = (W-2)/n; c, d = ('싱크', '싱크') if kitchen else ('장', '장문')
        k.box('걸레받이', 1, -D+50, 1, W-1, -1, toe, '손잡이' if kitchen else c, tg); k.box('몸통', 1, -D+22, toe, W-1, -1, h-top, c, tg)
        for i in range(n): k.box(f'문짝 {i+1}', 1+w*i+1.5, -D+1, toe+2, 1+w*(i+1)-1.5, -D+20, h-top-3, d, tg)
        if top: k.box('상판', 0, -D, h-top, W, -1, h, '상판', tg)
    return draw
def bath_kit(kind, W, D):
    tg = '위생 기구'
    def draw(k):
        if kind == '욕조':
            h, t = 550, 70
            with k.c.add_group('욕조 몸통') as g:
                a = [(1, -D+1), (W-1, -D+1), (W-1, -1), (1, -1)]; b = [(t, -D+t), (W-t, -D+t), (W-t, -t), (t, -t)]; c = [(t+60, -D+t+50), (W-t-60, -D+t+50), (W-t-60, -t-50), (t+60, -t-50)]
                for p, q in zip(a, a[1:]+a[:1]): k.face([(*p, 1), (*q, 1), (*q, h), (*p, h)], '도기', tg, g)
                k.face([(*p, h) for p in a], '도기', tg, g, holes=[[tuple(v*I for v in (*p, h)) for p in b]])
                for i in range(4): j = (i+1) % 4; k.face([(*b[j], h), (*b[i], h), (*c[i], 130), (*c[j], 130)], '도기', tg, g)
                k.face([(*p, 130) for p in c], '도기', tg, g)
        elif kind == '변기': k.box('물통', 15, -190, 380, W-15, -2, 780, '도기', tg); k.prism('몸통', oval(W/2, -D/2-40, W/2-60, D/2-110), 1, 380, '도기', tg, 1.18); k.prism('덮개', oval(W/2, -D/2-90, W/2-12, D/2-94), 385, 415, '도기', tg)
        elif kind == '세면대': k.prism('다리', oval(W/2, -150, 90, 110), 1, 660, '도기', tg); k.prism('몸통', oval(W/2, -D/2, W/2-70, D/2-70), 660, 800, '도기', tg, 1.35); k.box('뒤 선반', 40, -110, 790, W-40, -2, 830, '도기', tg); k.box('수전', W/2-18, -90, 830, W/2+18, -20, 940, '스텐', tg)
        elif kind == '샤워 칸막이': k.box('유리', 1, -19, 1, W-1, -11, 1950, '유리', tg); k.box('위 틀', 1, -25, 1950, W-1, -5, 1980, '스텐', tg)
        elif kind == '개수대': k.box('테두리', 1, -D+1, 1, W-1, -1, 8, '스텐', '주방 가구'); k.box('물통', W*.05, -D+40, 9, W*.62, -90, 11, '손잡이', '주방 가구'); k.box('수전', W*.33-15, -70, 9, W*.33+15, -30, 280, '스텐', '주방 가구')
        elif kind == '가열대':
            k.box('판', 1, -D+1, 1, W-1, -1, 10, '화구', '주방 가구')
            for i, x in enumerate((W*.27, W*.73)): k.prism(f'화구 {i+1}', oval(x, -D/2, min(W*.19, D*.36), min(W*.19, D*.36)), 11, 16, '스텐', '주방 가구')
    return draw
TALL = {'붙박이장': 2200, '신발장': 2200, '수납장': 2200}
def fixtures(P, walls):
    """기구 → 컴포넌트 이름·크기·원점. 벽과의 그림 틈(1~3화소)은 뒤쪽을 벽까지 늘려 붙임"""
    out = []; px = P['_변환']['mm']; F = {'위': (0, -1), '아래': (0, 1), '왼': (1, 0), '오른': (-1, 0)}
    for f in P['기구']:
        x0, y0, x1, y1 = f['자리']; k = f['뒤']
        if f.get('크기') != '표준':      # 벽에 거의 닿은 쪽은 벽에 붙임
            g = f['벽까지']; e = px*3.2; x0 -= g['왼'] if g['왼'] < e else 0; x1 += g['오른'] if g['오른'] < e else 0; y0 -= g['아래'] if g['아래'] < e else 0; y1 += g['위'] if g['위'] < e else 0
        f['_네모'] = [x0, y0, x1, y1]
    B = [f for f in P['기구'] if f['종류'] in ('하부장', '주방장', '붙박이장', '신발장', '수납장')]
    for a in B:      # 서로 맞닿은 장의 그림 틈·겹침 정리: 짧은 쪽을 이웃 장 옆면에 맞춤
        for b in B:
            if a is b: continue
            A, C = a['_네모'], b['_네모']
            for i, j in ((0, 2), (2, 0), (1, 3), (3, 1)):
                o = 1-(i % 2); lap = min(A[o+2], C[o+2])-max(A[o], C[o])
                if lap > 200 and 0 < abs(A[i]-C[j]) < px*3 and (A[2]-A[0])*(A[3]-A[1]) <= (C[2]-C[0])*(C[3]-C[1]): A[i] = C[j]
    for f in P['기구']:
        if f['종류'] == '샤워 칸막이':
            x0, y0, x1, y1 = f['_네모']; c_ = ((x0+x1)/2, (y0+y1)/2); k = f['뒤'] = '왼' if y1-y0 > x1-x0 else '위'; f['_네모'] = [c_[0]-15, y0, c_[0]+15, y1] if k == '왼' else [x0, c_[1]-15, x1, c_[1]+15]
        x0, y0, x1, y1 = f['_네모']; k = f['뒤']; W, D = (x1-x0, y1-y0) if k in ('위', '아래') else (y1-y0, x1-x0); q = 1 if f.get('크기') == '표준' else 10; W, D = int(W//q*q), int(D//q*q); n = F[k]; Y = (-n[0], -n[1]); X = (Y[1], -Y[0]); back = {'위': y1, '아래': y0, '왼': x0, '오른': x1}[k]; mid = (x0+x1)/2 if k in ('위', '아래') else (y0+y1)/2
        c = (mid, back) if k in ('위', '아래') else (back, mid); org = [c[0]-X[0]*W/2, c[1]-X[1]*W/2]; h = 850 if f['종류'] in ('하부장', '주방장') else TALL.get(f['종류']); z = 850 if f['종류'] in ('개수대', '가열대') else 0; tag = '교체 가능_욕실 기구' if f['종류'] in ('변기', '세면대', '욕조', '샤워 칸막이') else '교체 가능_가구'
        out.append({'종류': f['종류'], '방': f['방'], 'W': W, 'D': D, '이름': f"{f['종류']}{'(종류 미확인)' if f['종류'] == '주방장' else ''}_{W}×{D}"+(f'×{h}' if h else ''), '원점': (round(org[0]), round(org[1]), z), 'X': X, 'Y': Y, '태그': tag, '그림': cabinet(W, D, h, f['종류'] in ('하부장', '주방장')) if h else bath_kit(f['종류'], W, D)})
    return out
# ── 한 채 만들기
def build(P, out, full=True):
    m = skp.blank(); L = {t: m.add_layer(t, c) for t, c in WORK.items()}
    for t in SWAP: L[t] = m.add_layer(t, (90, 160, 90))
    L[IN] = m.add_layer(IN, (120, 160, 220)); L[SHUT] = m.add_layer(SHUT, (210, 120, 110)); L[OUT] = m.add_layer(OUT, (140, 140, 140), hidden=True); L['여는 방향 선'] = m.add_layer('여는 방향 선', (90, 90, 90)); L['천장'] = m.add_layer('천장', (230, 230, 230), hidden=True)
    M = {k: m.add_material(f'집지니_{k}', c, opacity=.35 if k == '유리' else None) for k, c in COL.items()}; O = openings(P); mk = lambda rs: unary_union([Polygon(w['밖'], w['구멍']).buffer(0) for w in rs]) if rs else Polygon()
    old = unary_union([o['옛'] for o in O]) if O else Polygon(); hole = unary_union([o['구멍'] for o in O]) if O else Polygon(); base = set_precision(mk(P['벽']).union(old), 1); W = set_precision(base.difference(hole), 1); zs = sorted({0, H} | {o['lo'] for o in O} | {o['hi'] for o in O})
    sec = [W.union(unary_union([o['속'].intersection(base.buffer(3)) for o in O if not o['lo'] <= z0 < o['hi']] or [Polygon()])) for z0 in zs[:-1]]; sec = [set_precision(unary_union(polys(s)), 1) for s in sec]
    def put(g, F, mt, tag):
        for o, hs in F: g.add_face([tuple(c*I for c in p) for p in clean(o)], M[mt], L[tag] if tag else None, back_material=M[mt], holes=[[tuple(c*I for c in p) for p in clean(h)] for h in hs])
    flat = lambda p, z, up=True: [([(*c, z) for c in (ring(p.exterior) if up else ring(p.exterior)[::-1])], [[(*c, z) for c in ring(r)] for r in p.interiors])]
    with m.add_group('벽체', layer=L['벽체']) as g: put(g, shell(sec, zs), '벽체', None)
    solid = sec[0].union(old).union(hole.intersection(base.buffer(5))).buffer(20, join_style=2); rooms = []
    for r in P['방']:
        p = set_precision(Polygon(r['다각형'][0], r['다각형'][1:]).buffer(0), 1); p = max(polys(p), key=lambda z: z.area); rooms.append((r, p)); fl, ft = FLOOR[r['갈래']]; wet = r['갈래'] in ('욕실', '발코니')
        with m.add_group(r['이름'], layer=L[IN], attributes={'이름': r['이름'], '넓이_㎡': r['넓이'], '평면도_표기_㎡': r['표기'] or '없음', '세대': '안'}, attribute_dict_name='집지니') as G:
            pf = set_precision(unary_union([p]+[o['문바닥'] for o in O if o['lo'] == 0 and o['안방'] == r['이름'] and o['종류'] != '창']+[o['문밖'] for o in O if o['lo'] == 0 and o['밖방'] == r['이름']]), 1); pf = max(polys(pf), key=lambda z: z.area)      # 문을 지워도 바닥이 비지 않게 문 자리까지
            with G.add_group('바닥', layer=L[ft]) as g: put(g, flat(pf, 1), fl, None)
            with G.add_group('천장', layer=L['천장']) as g: put(g, flat(p, H-1, False), '천장', None)
            q = p.buffer(-3, join_style=2)      # 마감면은 벽체에서 3밀리 안쪽(면을 나눠 쓰지 않게)
            with G.add_group('벽 마감', layer=L['타일' if wet else '도배']) as g:
                for u in polys(q):
                    for rr in (u.exterior, *u.interiors):
                        c = list(rr.coords[:-1])
                        for a, b in zip(c, c[1:]+c[:1]):
                            ln = LineString([a, b]); t = ln.intersection(solid)
                            for s in [s for s in getattr(t, 'geoms', [t]) if s.geom_type == 'LineString' and s.length > 25]:
                                A, B = s.coords[0], s.coords[-1]; le = s.length
                                if (B[0]-A[0])*(b[0]-a[0])+(B[1]-A[1])*(b[1]-a[1]) < 0: A, B = B, A
                                f = box(0, 2, le, H-2)
                                for o in O:
                                    x = s.intersection(o['구멍'])
                                    if x.is_empty or x.length < 5: continue
                                    d = sorted(math.dist(A, z) for z in (x.coords[0], x.coords[-1])); f = f.difference(box(d[0], o['lo'] if o['lo'] else -5, d[1], o['hi']))
                                for z in polys(f): P3 = lambda w: (A[0]+(B[0]-A[0])*w[0]/le, A[1]+(B[1]-A[1])*w[0]/le, w[1]); put(g, [([P3(w) for w in list(z.exterior.coords)[:-1]], [[P3(w) for w in list(h_.coords)[:-1]] for h_ in z.interiors])], '욕실타일' if r['갈래'] == '욕실' else '벽', None)
    for k, z in enumerate(P['칸'], 1):
        p = polys(set_precision(Polygon(z['다각형'][0]).buffer(0), 1))
        if not p or z['갈래'] == '세대밖': continue
        lay_ = SHUT if z['갈래'] == '막힌칸' else IN
        with m.add_group(f"{z['용도']} {k}", layer=L[lay_]) as G: put(G, flat(max(p, key=lambda a: a.area), 1), '막힘' if z['갈래'] == '막힌칸' else '딸림' if z['갈래'] == '딸린칸' else '장판', None)
        with m.add_group(f"{z['용도']} {k} 천장", layer=L['천장']) as G: put(G, flat(max(p, key=lambda a: a.area), H-1, False), '천장', None)
    ow = set_precision(mk(P['세대밖_벽']).difference(base), 1)
    with m.add_group('세대 밖(참고)', layer=L[OUT]) as g:
        if polys(ow): put(g, shell([unary_union(polys(ow))], [0, H]), '바깥', None)
        for z in P['칸']:
            p = polys(set_precision(Polygon(z['다각형'][0]).buffer(0), 1))
            if z['갈래'] == '세대밖' and p: put(g, flat(max(p, key=lambda a: a.area), 1), '바깥', None)
    kit = Kit(m, L, M); FX = fixtures(P, base); placed = []
    if full:
        for o in O:
            win = o['종류'] in ('창', '분합문'); D = kit.get(o['이름'], window(o) if win else door(o)); tag = '교체 가능_창' if win else '교체 가능_문'; T = (*o['원점'], o['lo']); placed.append((o['이름'], tag, T, o['X'], o['Y'])); X, Y = o['X'], o['Y']
            m.add_instance(D, name=o['이름'], translation=tuple(c*I for c in T), matrix3x3=skpm(X, Y), layer=L[tag], attributes={'종류': o['종류'], '여는 방식': o['방식'], '폭_mm': o['W'], '그림에서 읽은 폭_mm': o['읽은폭'], '폭 근거': o['적용근거'], '두께_mm': o['D'], '높이_mm': o['hi']-o['lo'], '높이 근거': '미확인(기본값)', '잇는 곳': '–'.join(o['잇는곳'])}, attribute_dict_name='집지니')
        for f in FX:
            D = kit.get(f['이름'], f['그림']); placed.append((f['이름'], f['태그'], f['원점'], f['X'], f['Y'])); m.add_instance(D, name=f['이름'], translation=tuple(c*I for c in f['원점']), matrix3x3=skpm(f['X'], f['Y']), layer=L[f['태그']], attributes={'종류': f['종류'], '방': f['방'], '높이 근거': '미확인(기본값)'}, attribute_dict_name='집지니')
    # 장면
    al = unary_union([p for _, p in rooms]+[base]); x0, y0, x1, y1 = al.bounds; cx, cy, w, d = (x0+x1)/2, (y0+y1)/2, x1-x0, y1-y0; hid = [L['천장'], L[OUT]]; s3 = lambda *p: tuple(c*I for c in p); R_ = max(w, d); eye, tg = s3(cx-R_*.45, cy-R_*1.25, R_*1.45), s3(cx, cy, 300); m.set_camera(eye, tg, fov=35)
    m.add_scene('집 전체', eye, tg, fov=35, hidden_layers=hid); m.add_scene('위에서 본 평면', s3(cx, cy, 30000), s3(cx, cy, 0), up=(0, 1, 0), perspective=False, ortho_height=(max(d, w*.75)+900)*I, hidden_layers=hid)
    for r, p in rooms:
        q = p.buffer(-250)
        for f in FX:      # 가구와 기구를 비켜섬
            o, X, Y = f['원점'], f['X'], f['Y']; z_ = lambda a, b: (o[0]+X[0]*a+Y[0]*b, o[1]+X[1]*a+Y[1]*b); q2 = q.difference(Polygon([z_(0, 0), z_(f['W'], 0), z_(f['W'], -f['D']), z_(0, -f['D'])]).buffer(200)); q = q2 if polys(q2) else q
        q = max(polys(q), key=lambda z: z.area) if polys(q) else p; c = q.representative_point() if not q.contains(q.centroid) else q.centroid; V = [v for v in q.exterior.coords]; vis = [v for v in V if q.buffer(30).contains(LineString([v, (c.x, c.y)]))] or V; e = max(vis, key=lambda v: math.dist(v, (c.x, c.y))); far = max(V, key=lambda v: math.dist(v, e)+(0 if q.buffer(30).contains(LineString([v, e])) else -5000)); m.add_scene(r['이름'], s3(e[0], e[1], 1500), s3(far[0], far[1], 900), fov=62, hidden_layers=[L[OUT]])
    title = f"{P['단지']} {P['평형']}"+('' if full else ' 빈집')+(' 형태 참고용' if P['판정']['결과'].startswith('형태') else ''); m.set_model_attributes({'만든 곳': '집지니', '단지': P['단지'], '평형': P['평형'], '전용_㎡': P['전용'] or '모름', '기준 평면 출처': P.get('출처', ''), '축척 근거': str(P['축척']['쓴근거']), '안내': '같은 평형 표준 구조 기준. '+' '.join(GRADE(P['판정'])), '판정': P['판정']['결과'], '구조 등급': P['판정'].get('구조 등급', ''), '치수 등급': P['판정'].get('치수 등급', ''), '먼저 읽어 주세요': '\n'.join(notice(P)), '미확인': ' / '.join(P['미확인']), '없음': ' / '.join(P['없음'])}, '집지니'); m.set_model_attributes({'Name': title, 'Description': '집지니 · 같은 평형 표준 구조 기준. '+' '.join(GRADE(P['판정']))+' 문 폭·벽 두께·높이·기구 크기는 미확인', 'Tags': '', 'IsDynamic': False, 'IsLive': False}, 'ModelProperties'); m.save(out)
    return {'놓음': placed, '정의': kit.bb, '개구부': O, '기구': FX, '벽': base, '방': rooms}
def skpm(X, Y): return (X[0], Y[0], 0, X[1], Y[1], 0, 0, 0, 1)      # 가로축, 두께축, 높이축
GRADES = {'구조 확인': '방, 문, 창의 자리를 원본과 견주어 어긋난 곳을 찾지 못했습니다.', '구조 주의': '방 배치는 원본과 맞지만 기구나 칸 이름, 작은 문이 다를 수 있습니다. 아래 「주의」를 보세요.', '자동 변환 대상 아님': '두 층을 한 장에 그렸거나, 비스듬하거나, 원본과 다르게 읽힌 곳이 있습니다.', '치수 확인': '원본 치수 숫자와 맞습니다.', '치수 확인(일부 대조 안 됨)': '원본 치수 숫자로 맞췄고, 견주지 못한 숫자가 있습니다.', '치수 사용 불가': '치수선이 없거나 숫자와 어긋나 치수로 쓸 수 없습니다.'}
def GRADE(J): return [f"{J[k]}. {GRADES[J[k]]}" for n, k in (('구조', '납품 구조'), ('치수', '납품 치수')) if J.get(k)]
def notice(P):
    """평형마다 붙이는 「먼저 읽어 주세요」. 모형 정보에도 같은 글을 넣음"""
    q, J, w = P['검사'], P['판정'], P['벽두께']; dm = q['치수대조']; ok = sum(d['까닭'] == '맞음' for d in dm); ref = J.get('치수 등급') == '사용 불가' or J['결과'].startswith('형태'); nod = not dm; T = [f"{P['단지']} {P['평형']}형", '', *GRADE(J), '' , '내보내지 않는 파일입니다. 까닭은 맨 아래 검사 결과에 있습니다.' if J.get('구조 등급') == '탈락' else '방 배치만 보세요. 발주와 시공 치수로 쓰지 마세요.' if ref else '실측 전 검토용 도면입니다. 발주와 시공 치수로 쓰지 마세요.', '']
    T += ['1. 축척', ('치수선 숫자가 넓이와 맞지 않아 쓰지 않았습니다. ' if any('버리고' in x for x in J['탈락']) else '치수선이 없는 평면도입니다. ')+P['축척']['쓴근거']+'로 크기를 짐작했습니다.' if nod else ('치수가 어긋나는 곳이 있어 치수로 쓸 수 없습니다. ' if ref else '')+ f"원본 치수 숫자 {P['축척']['치수근거'].split()[-1]}를 읽어 구간마다 맞췄습니다. 만든 벽에서 다시 재니 {len(dm)}개 중 {ok}개가 80밀리 안입니다. 숫자를 하나씩 빼고 재면 가운데 오차 {round(q['빼고잰_가운데오차mm'])}밀리, 가장 큰 오차 {q['빼고잰_가장큰오차mm']}밀리입니다.", '']
    T += ['2. 문 폭 (전부 미확인)', '그림의 문은 종류와 관계없이 크기가 거의 같습니다. 벽 틈이 상식 범위 안이면 그 값을, 아니면 표준값을 넣었습니다.', *['  '+x for x in q['문폭_읽은값과_적용값']], '']
    T += ['3. 벽 두께', w['적용']+(f". 안벽 {w['안벽_그림대로_mm']}, 외벽 {w['외벽_그림대로_mm']}밀리로 그려져 있습니다." if w['안벽_그림대로_mm'] and w['외벽_그림대로_mm'] else '.')+' 실제 두께가 아닐 수 있습니다.', '', '4. 높이', '평면도에 없습니다. 천장 2300, 문 2100, 창 900~2100으로 넣었습니다.', '', '5. 기구 크기', '변기, 세면대, 개수대, 가열대는 자리와 방향만 그림에서 읽고 크기는 표준값입니다.', '']
    T += ['6. 창이 그려져 있지 않은 방', ', '.join(q['창없는방']) or '없음', '', '7. 용도를 알 수 없는 칸', *([f"  {z['용도']} {z['넓이']}㎡" for z in P['칸'] if z['갈래'] in ('딸린칸', '막힌칸') or z['갈래'] == '세대안' and ('미확인' in z['용도'] or '추정' in z['용도'])] or ['없음']), '']
    T += ['8. 방 넓이 (안쪽 / 평면도 표기와 같은 기준 / 표기 / 차이)', *[f"  {r['이름']}: {r['넓이']}㎡ / "+(f"{q['방별'][r['이름']]['변환']}㎡ / {r['표기']}㎡ / {q['방별'][r['이름']]['오차%']}%"+(' (표기는 붙박이장 포함)' if q['방별'][r['이름']]['붙박이장 포함'] else '') if r['이름'] in q['방별'] else '– / 표기 없음') for r in P['방']], '', f"검사 결과: {J['결과']} (구조 {J.get('구조 등급', '-')}, 치수 {J.get('치수 등급', '-')})", *['  탈락 사유: '+x for x in J['탈락']], *['  주의: '+x for x in J['주의']], *['  참고: '+x for x in J.get('참고', [])], '', '그 밖에 확인하지 못한 것', *['  '+x for x in P['미확인']]]
    return T
# ── 검사: 저장한 파일을 다시 읽어 대조
def load(f):
    import openskp; M = openskp.SkpFile.open(f).parse(); top = [(i.name or M.definitions[i.ref_idx].name, i.layer, i) for i in M.root.instances]; return M, top
def shape(M, d, F):
    for f in d.faces: F.append(1)
    for i in d.instances:
        if M.definitions.get(i.ref_idx): shape(M, M.definitions[i.ref_idx], F)
def check(P, out, empty, B):
    M, top = load(out); E, etop = load(empty); C = [t for t in top if t[1] in SWAP]; S = [t for t in top if t[1] not in SWAP]; bad = []; rows = []
    def row(k, a, b): rows.append({'항목': k, '자료': a, '파일': b, '맞음': a == b})
    for (nm, tag, T, X, Y), (n2, l2, i) in zip(B['놓음'], C):
        g = list(i.matrix); tr = [round(v*25.4) for v in g[9:12]]; ax = [g[0], g[3], g[1], g[4]]
        if max(abs(a-b) for a, b in zip(ax, (*X, *Y))) > 1e-6 or abs(g[8]-1) > 1e-6: bad.append(f'{n2}: 축이 틀어짐 {ax}')
        if nm != n2 or tag != l2 or tr != list(T): bad.append(f'{n2}: 원점 {tr} ≠ {list(T)}')
    lim = {}
    for o in B['개구부']: lim[o['이름']] = (0, 0, 0, o['W'], o['D'], o['hi']-o['lo'])
    for f in B['기구']: lim[f['이름']] = (0, -f['D'], 0, f['W'], 0, 2300)
    for n, b in B['정의'].items():
        l = lim[n]; ok = all(b[i] >= l[i]-.6 for i in range(3)) and all(b[i] <= l[i]+.6 for i in range(3, 6)) if n in lim else False
        if not ok and not (n.startswith(('현관문', '방문', '욕실문', '발코니문', '수납문', '외부문')) and b[0] >= -.6 and b[3] <= l[3]+.6 and b[2] >= -.6 and b[5] <= l[5]+.6 and b[1] > -45 and b[4] < l[4]+45): bad.append(f'{n}: 자기 칸을 벗어남 {b}')
    fa, fb = [], []
    for t in S: shape(M, M.definitions[t[2].ref_idx], fa)
    for t in etop: shape(E, E.definitions[t[2].ref_idx], fb)
    cl = 0      # 가구가 벽·개구부를 침범하는지
    wl = B['벽'].buffer(-12); W_ = []; N_ = []
    for f in B['기구']:
        o, X, Y = f['원점'], f['X'], f['Y']; q = lambda a, b: (o[0]+X[0]*a+Y[0]*b, o[1]+X[1]*a+Y[1]*b); g = Polygon([q(0, 0), q(f['W'], 0), q(f['W'], -f['D']), q(0, -f['D'])])
        if g.intersection(wl).area > 2000: b_ = g.bounds; dp = g.intersection(wl).area/max(b_[2]-b_[0], b_[3]-b_[1]); (W_ if dp > 20 else N_).append(f"{f['이름']}({f['방']}) 벽과 {dp:.0f}밀리 겹침")      # 넓이를 긴 변으로 나눈 깊이. 20밀리까지는 스친 것
        for o_ in B['개구부']:
            if o_['종류'] != '창' and g.intersection(o_['속'].buffer(60)).area > 20000: W_.append(f"{f['이름']}({f['방']}) {o_['종류']} 앞")
    row('방 그룹', [r['이름'] for r in P['방']], [t[0] for t in S if t[1] == IN and t[0] in {r['이름'] for r in P['방']}]); row('놓인 컴포넌트', len(B['놓음']), len(C)); row('컴포넌트 정의', len(B['정의']), len({t[2].ref_idx for t in C})); row('문·창', len(P['개구부']), sum(t[1] in SWAP[:2] for t in C)); row('장면', 2+len(P['방']), len(M.pages)); row('단위', 'Millimeter', M.units); row('빈집에 남은 컴포넌트', 0, sum(t[1] in SWAP for t in etop)); row('컴포넌트를 뺀 나머지 = 빈집(면 수)', len(fb), len(fa)); row('원점·축 규칙 위반', 0, len(bad))
    k = Counter(t[0].split('_')[0] for t in C); return {'대조': rows, '위반': bad, '확인할 자리': W_, '스친 자리': N_, '종류별_개수': dict(k), '종류별_정의': dict(Counter(n.split('_')[0] for n in B['정의'])), '목록': dict(Counter(t[0] for t in C)), '파일메가': [round(os.path.getsize(f)/1e6, 2) for f in (out, empty)], '판정': '통과' if all(r['맞음'] for r in rows) else '다름'}
def main(a):
    import time; out = a[1]; stem = os.path.splitext(out)[0]
    if not a[0].lower().endswith('.json'):
        import plan_read; j = stem+'_평면.json'; argv, sys.argv = sys.argv, ['plan_read', a[0], j, *a[2:], '--겹침', stem+'_겹침.png']; c = plan_read.main(); sys.argv = argv
        if c: return c
        a = [j, out]
    t = time.time(); P = json.load(open(a[0], encoding='utf-8')); emp = os.path.splitext(out)[0]+'_빈집.skp'; B = build(P, out); build(P, emp, False); R = check(P, out, emp, B); q = P['검사']
    R['평면검사'] = q; J = P['판정']
    if R['스친 자리']: J.setdefault('참고', []).append('가구가 벽에 20밀리 안으로 스침: '+', '.join(R['스친 자리']))
    if R['확인할 자리']: J['주의'].append('가구가 벽이나 문과 겹침: '+', '.join(R['확인할 자리'])); J['결과'] = '주의' if J['결과'] == '통과' else J['결과']; J['구조 등급'], J['납품 구조'] = ('주의', '구조 주의') if J['구조 등급'] == '통과' else (J['구조 등급'], J['납품 구조'])
    if R['판정'] != '통과': J['탈락'].append('만든 파일이 자료와 다름'); J['결과'] = J['구조 등급'] = '탈락'; J['납품 구조'] = '자동 변환 대상 아님'
    R = {'원본대조_판정': J, '파일_자기대조': R.pop('판정'), **R, '벽두께': P['벽두께']}; R['칸'] = [[z['갈래'], z['용도'], z['넓이']] for z in P['칸']]; R['미확인'] = P['미확인']; R['없음'] = P['없음']; R['걸린초'] = {'읽기': P.get('걸린초'), '스케치업': round(time.time()-t, 2)}
    json.dump(R, open(os.path.splitext(out)[0]+'_검사.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    open(os.path.splitext(out)[0]+'_먼저_읽어주세요.txt', 'w', encoding='utf-8-sig').write('\n'.join(notice(P))+'\n')
    for r in R['대조']:
        if not r['맞음']: print('[다름]', r)
    print('[평면→스케치업]', P['단지'], P['평형'], '· 원본 대조', J['결과'], f"(탈락 {len(J['탈락'])} 주의 {len(J['주의'])})", '· 파일', R['파일_자기대조'], '· 컴포넌트', len(B['놓음']), '개/정의', len(B['정의']), '·', R['종류별_개수'], '· 위반', R['위반'][:4], '· 확인할 자리', R['확인할 자리'], '·', R['걸린초']); return 0 if R['파일_자기대조'] == '통과' else 2
if __name__ == '__main__':
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    if len(sys.argv) < 3: print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1:]))
