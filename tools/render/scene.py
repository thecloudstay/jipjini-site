# -*- coding: utf-8 -*-
"""세트 파일 하나 → 방별 빛 계산 그림 · 깊이 그림 · 검사 기준점 · 집 전체 입체 모형(블렌더 4.2 이상, 처리 장치만)
  blender -b --factory-startup -P tools/render/scene.py -- <세트.json> <출력 폴더> [--표본 110] [--비율 100] [--방 거실,주방] [--모형] [--그림없이] [--장치 처리|옵틱스|쿠다]
내놓는 것: <방>_빛계산_블렌더.png · <방>_깊이_블렌더.png · 기준점.json(방마다 창·문·싱크대 모서리의 화면 자리) · --모형 이면 집전체.glb(천장 뺌)·집전체.dae(천장 넣음, 블렌더 5 에서는 못 만듦) · --조각 이면 조각.json(스케치업 파일용: 이름·공종·재질이 붙은 묶음, 어긋냄·모깎기 없음)만 만들고 끝냄
--장치: 그래픽 카드로 빛 계산(기본은 처리 장치). 카드 고르기는 환경값 CUDA_VISIBLE_DEVICES. 못 쓰면 처리 장치로 몰래 바꾸지 않고 멈춘다
좌표: 세트의 화소(평면도) × 미터_화소. 평면도 오른쪽 = +x, 아래쪽 = -y. 좌우를 뒤집지 않는다.
"""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector
A = sys.argv[sys.argv.index('--')+1:]
def arg(k, d=None): return A[A.index(k)+1] if k in A else d
SET, OUT = A[0], os.path.abspath(A[1]); SPP = int(arg('--표본', 110)); PCT = int(arg('--비율', 100)); os.makedirs(OUT, exist_ok=True)
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
S = json.load(open(SET, encoding='utf-8')); K = S['미터_화소']; OX, OY = S['기준점_화소']; H = S['천장고']; WH = [v*PCT//100 for v in S['화면']]; FN = S['마감']
X = lambda x: (x-OX)*K
Y = lambda y: (OY-y)*K
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
MAT, UVS, MARK, HIDE, LAMPS = {}, {}, [], {}, []
PIECE = '--조각' in A      # 스케치업용은 치수가 딱 맞아야 하므로 어긋냄·모깎기를 끄고 둥근 것의 면 수를 줄임
TAG = {'묶음': '건물', '이름': '바닥', '공종': '바닥'}
def grp(a, b, c): TAG.update(묶음=a, 이름=b, 공종=c)
NOW = {'방': None}; FLIP = {'c': None, 'y': None}      # FLIP: 욕실 기구가 오른쪽 벽에 붙을 때 x 를 그 축으로 접음

# ── 재질 (타일도 그림으로 만들어 웹·스케치업 모형에서도 그대로 보이게)
def save_img(name, a):
    h, w = a.shape[:2]; im = bpy.data.images.new(name, w, h); im.pixels = np.dstack([a, np.ones((h, w), np.float32)])[::-1].astype(np.float32).ravel().tolist(); p = os.path.join(OUT, '재질_'+name+'.png'); im.filepath_raw = p; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im); return p
def srgb(c): c = np.asarray(c, float); return np.where(c <= .0031308, c*12.92, 1.055*np.clip(c, 0, None)**(1/2.4)-.055)
def tile_img(name, col, w, h, joint=.0028):
    px = 512/max(w, h); W, Hh = int(round(w*px)), int(round(h*px)); a = np.ones((Hh, W, 3))*srgb(col); j = max(1, int(round(joint*px/2))); g = srgb([c*.6 for c in col]); a[:j] = a[-j:] = g; a[:, :j] = a[:, -j:] = g; return save_img(name, a)
def floor_img(f):
    im = bpy.data.images.load(os.path.join(ROOT, f['결사진'])); w, h = im.size; a = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[::-1]; P = np.array(f['결사진_네점'], float); N = 1024; Q = np.array([(0,0),(N,0),(N,N),(0,N)], float); M = []
    for (x, y), (u, v) in zip(Q, P): M += [[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]]
    g = np.append(np.linalg.solve(np.array(M), P.ravel()), 1).reshape(3, 3); yy, xx = np.mgrid[0:N, 0:N]; d = g@np.stack([xx.ravel(), yy.ravel(), np.ones(N*N)]); u = np.clip(d[0]/d[2], 0, w-2); v = np.clip(d[1]/d[2], 0, h-2); i, j = u.astype(int), v.astype(int); fu, fv = (u-i)[:, None], (v-j)[:, None]
    s = ((a[j,i]*(1-fu)+a[j,i+1]*fu)*(1-fv)+(a[j+1,i]*(1-fu)+a[j+1,i+1]*fu)*fv).reshape(N, N, 4)[..., :3]; low = np.kron(s.reshape(16,64,16,64,3).mean((1,3)), np.ones((64,64,1)))
    for _ in range(3): low = (np.roll(low,40,0)+np.roll(low,-40,0)+np.roll(low,40,1)+np.roll(low,-40,1))/4
    return save_img('바닥', np.clip(s-low+np.array(f['색값']), 0, 1)[90:-90, 90:-90])      # 사진의 조명 얼룩을 빼고 정한 색으로. 가장자리는 잘라 이음 띠가 안 생기게
def mat(name, col, rough=.5, metal=0, spec=.5, img=None, size=None, emit=0, coat=0, bump=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; MAT[name] = m; UVS[name] = size or (1, 1)
    for k, v in (('Base Color', (*col, 1)), ('Roughness', rough), ('Metallic', metal), ('Specular IOR Level', spec), ('Coat Weight', coat)): b.inputs[k].default_value = v
    m.diffuse_color = (*col, 1)
    if emit: b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = emit
    if img:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(img); t.extension = 'MIRROR' if name == '바닥' else 'REPEAT'; nt.links.new(t.outputs[0], b.inputs['Base Color'])
        if bump: bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .35; bp.inputs['Distance'].default_value = bump; nt.links.new(t.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
def tiles(name, key, rough):
    f = FN[key]; w, h = f['규격']; mat(name, f['색값'], rough, img=tile_img(name, f['색값'], w, h), size=(w, h), bump=.002)
f = FN['바닥']; mat('바닥', f['색값'], .38, spec=.4, img=floor_img(f) if f.get('결사진') else None, size=f.get('결크기'))
mat('벽지', FN['벽지']['색값'], .85, spec=.25); mat('천장', FN['천장']['색값'], .9, spec=.2); mat('필름', FN['필름']['색값'], .42); mat('문', FN['문']['색값'], .4); mat('몰딩', (.86,.855,.84), .4)
tiles('발코니타일', '발코니타일', .25); tiles('욕실벽', '욕실벽', .3); tiles('욕실바닥', '욕실바닥', .5); tiles('주방타일', '주방벽', .07)
mat('욕실천장', (.86,.86,.86), .35); mat('상판', (.80,.79,.76), .2); mat('도기', (.88,.88,.875), .07, coat=.5); mat('크롬', (.75,.75,.77), .08, 1); mat('알루미늄', (.62,.62,.63), .32, 1); mat('스테인리스', (.55,.55,.56), .25, 1)
mat('가열대', (.012,.012,.014), .06); mat('싱크대걸레받이', (.28,.28,.28), .5); mat('거울', (.92,.93,.93), .01, 1); mat('유리', (.80,.88,.90), .05); mat('등', (1,.97,.93), emit=9); mat('등테', (.85,.85,.85), .4); mat('하늘', (.62,.79,1), emit=1)

# ── 모양
def T(p):
    c, y = FLIP['c'], FLIP['y']; return (p[0] if c is None else 2*c-p[0], p[1] if y is None else 2*y-p[1], p[2])
def add(o, m):
    sc.collection.objects.link(o); o.data.materials.append(MAT[m]); o['재질'] = m; [o.__setitem__(k, v) for k, v in TAG.items()]
    if NOW['방'] and NOW.get('뺌'): [HIDE.setdefault(r, []).append(o) for r in NOW['뺌']]
    return o
def mesh(m, V, Fc, uv=None, smooth=False, bevel=0):
    if FLIP['c'] is not None or FLIP['y'] is not None: V = [T(v) for v in V]
    if (FLIP['c'] is None) != (FLIP['y'] is None): Fc = [tuple(reversed(f)) for f in Fc]; uv = [q for f, i in zip(Fc, range(0, len(uv or []), 4)) for q in reversed(uv[i:i+4])] if uv else None
    me = bpy.data.meshes.new(m); me.from_pydata(V, [], Fc); me.update(); o = add(bpy.data.objects.new(m, me), m)
    if uv:
        l = me.uv_layers.new(name='UVMap'); su, sv = UVS[m]
        for i, q in enumerate(uv): l.data[i].uv = (q[0]/su, q[1]/sv)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    if bevel and not PIECE: b = o.modifiers.new('b', 'BEVEL'); b.width = bevel; b.segments = 3
    return o
CNT = [0]
def box(m, x0, x1, y0, y1, z0, z1, bevel=0, uo=(0,0,0)):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); CNT[0] += 1; j = 0 if PIECE else (CNT[0]*7 % 23)*4e-5; x0 += j; x1 -= j; y0 += j; y1 -= j; z0 += j; z1 -= j     # 겹친 면이 검게 나오지 않게 아주 조금씩 어긋냄
    V = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]; Fc = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(2,3,7,6),(1,2,6,5),(3,0,4,7)]; ax = [(0,1),(0,1),(0,2),(0,2),(1,2),(1,2)]
    return mesh(m, V, Fc, [(V[i][a]-uo[a], V[i][b]-uo[b]) for q, (a, b) in zip(Fc, ax) for i in q], bevel=bevel)
def loft(m, R, cap0=True, cap1=True, n=48):      # (z, 중심x, 중심y, 반폭x, 반폭y, 모남) 고리를 쌓음
    V, Fc = [], []; n = min(n, 24) if PIECE else n
    for z, cx, cy, rx, ry, e in R:
        for i in range(n): t = 2*math.pi*i/n; c, s = math.cos(t), math.sin(t); V.append((cx+rx*math.copysign(abs(c)**(2/e), c), cy+ry*math.copysign(abs(s)**(2/e), s), z))
    for r in range(len(R)-1): Fc += [(r*n+i, r*n+(i+1)%n, (r+1)*n+(i+1)%n, (r+1)*n+i) for i in range(n)]
    if cap0: Fc.append(tuple(range(n))[::-1])
    if cap1: Fc.append(tuple((len(R)-1)*n+i for i in range(n)))
    return mesh(m, V, Fc, smooth=True)
def tube(m, P, r):
    c = bpy.data.curves.new('t', 'CURVE'); c.dimensions = '3D'; s = c.splines.new('POLY'); s.points.add(len(P)-1); s.use_smooth = True
    for i, p in enumerate(P): s.points[i].co = (*T(p), 1)
    c.bevel_depth = r; c.bevel_resolution = 1 if PIECE else 5; c.use_fill_caps = True; return add(bpy.data.objects.new('t', c), m)
def arc(c, r, a0, a1, ax, n=10): return [tuple(Vector(c)+Vector(ax[0])*r*math.cos(a0+(a1-a0)*i/n)+Vector(ax[1])*r*math.sin(a0+(a1-a0)*i/n)) for i in range(n+1)]
def px(m, x0, x1, y0, y1, z0, z1, **k): return box(m, X(x0), X(x1), Y(y0), Y(y1), z0, z1, **k)
def mark(kind, name, pts): MARK.append({'종류': kind, '이름': name, '점': [T(p) for p in pts]})

# ── 벽·바닥·천장·창·문
grp('건물', '벽', '도배')
for w in S['벽']: px('벽지', *w, 0, H)
for i, (m, *q) in enumerate(S['바닥칠']): grp('건물', '바닥' if m == '바닥' else '욕실 바탕' if m == '욕실바닥' else '발코니 바닥', '바닥' if m == '바닥' else '타일'); px(m, *q, -.1, 0 if m == '바닥' else .002)
xs = [v for w in S['벽'] for v in w[:2]]; ys = [v for w in S['벽'] for v in w[2:]]; grp('건물', '천장', '도배_천장'); px('천장', min(xs)-7, max(xs)+8, min(ys)-8, max(ys), H, H+.1)
def put(d): return px if d == 'h' else (lambda m, u0, u1, v0, v1, s, e, **k: px(m, v0, v1, u0, u1, s, e, **k))
for o in S['개구부']:
    a, b = o['구간']; c0, c1 = o['두께']; z0, z1 = o['높이']; n = o['안쪽']; g = put(o['벽']); NOW.update(방='x', 뺌=o.get('촬영때뺌'))
    grp('건물', '벽', '도배')
    if z1 < H: g('벽지', a, b, c0, c1, z1, H)
    if z0 > 0: g('벽지', a, b, c0, c1, 0, z0)
    fc = c1 if n > 0 else c0; P = (lambda u, z: (X(u), Y(fc), z)) if o['벽'] == 'h' else (lambda u, z: (X(fc), Y(u), z)); mark(o['종류'], o['이름'], [P(a, z0), P(b, z0), P(a, z1), P(b, z1)]); t = .045/K
    if o['종류'] == '트임': MARK[-1]['종류'] = '벽'
    grp('창', o['이름'], '필름') if o['종류'] == '창' else grp('문', o['이름'], '목공_욕실문' if o.get('촬영때뺌') else '목공')
    if o['종류'] == '트임': continue
    if o['종류'] == '창':      # 두 짝 미닫이(앞뒤로 겹침)
        m, cc, w = (a+b)/2, (c0+c1)/2, .055/K
        for s in (a, b-t): g('필름', s, s+t, c0-.6, c1+.6, z0, z1, bevel=.003)
        g('필름', a, b, c0-.6, c1+.6, z1-.045, z1, bevel=.003); g('필름', a, b, c0-.6, c1+.6, z0, z0+.04, bevel=.003)
        for p, q, k in ((a+t, m+w/2, .9*n), (m-w/2, b-t, -.9*n)):
            for s in (p, q-w): g('필름', s, s+w, cc+k-.7, cc+k+.7, z0+.04, z1-.045, bevel=.003)
            g('필름', p, q, cc+k-.7, cc+k+.7, z1-.1, z1-.045, bevel=.003); g('필름', p, q, cc+k-.7, cc+k+.7, z0+.04, z0+.105, bevel=.003)
            if PIECE: g('유리', p+w, q-w, cc+k-.1, cc+k+.1, z0+.105, z1-.1)
    else:
        e = .02/K
        for s in (a, b-t): g('필름', s, s+t, c0-e, c1+e, 0, z1, bevel=.002)
        g('필름', a, b, c0-e, c1+e, z1-.045, z1, bevel=.002); cc = (c1-.02/K-.4) if n > 0 else (c0+.02/K+.4); g('문', a+t, b-t, cc-.02/K, cc+.02/K, .004, z1-.05, bevel=.002)
        q = (b-t-.06/K) if o.get('경첩') == '왼쪽' else (a+t+.06/K); k = -1 if o.get('경첩') == '왼쪽' else 1       # 손잡이는 경첩 반대쪽
        for sd in (1, -1):
            f = cc+sd*.02/K; Q = (lambda du, dv, z: (X(q)+du, Y(f)-sd*dv, z)) if o['벽'] == 'h' else (lambda du, dv, z: (X(f)+sd*dv, Y(q)-du, z)); tube('알루미늄', [Q(0,0,1), Q(0,.05,1), Q(k*.12,.05,1)], .009); tube('알루미늄', [Q(0,-.001,1), Q(0,.008,1)], .026)
NOW.update(방=None, 뺌=None); grp('건물', '몰딩과 걸레받이', '목공')
if PIECE: S['하늘판'] = []
px('하늘', min(xs)-60, max(xs)+60, max(ys)+40, max(ys)+41, -1, 5); px('하늘', min(xs)-60, max(xs)+60, min(ys)-41, min(ys)-40, -1, 5)
if any(o.get('낮빛') and o['벽'] == 'v' for o in S['개구부']): [px('하늘', x, x+1, min(ys)-60, max(ys)+60, -1, 5) for x in (min(xs)-41, max(xs)+40)]
for q in S.get('하늘판', []): px('하늘', *q)      # 창 밖이 어둡지 않게(모형에는 안 넣음)
for k in ('걸레받이몰딩', '몰딩만'):
    for d, *q in S[k]:
        s = .012/K; r = {'x+': lambda x, a, b: (x, x+s, a, b), 'x-': lambda x, a, b: (x-s, x, a, b), 'y+': lambda a, b, y: (a, b, y, y+s), 'y-': lambda a, b, y: (a, b, y-s, y)}[d](*q)
        if k == '걸레받이몰딩': px('몰딩', *r, 0, .095)
        px('몰딩', *r, H-.035, H)
for i, (x, y) in enumerate(S.get('모서리', [])): mark('벽', f'벽 모서리 {i+1}', [(X(x), Y(y), 0), (X(x), Y(y), H)])
for n, *q in S['장']: grp('붙박이장', n, '가구'); px('필름', *q, .01, 2.25, bevel=.004)

def kitchen(c):
    xw, yn, ye, xe = X(c['왼벽']), Y(c['윗벽']), Y(c['왼줄끝']), X(c['윗줄끝']); D, Dn, hb = c['깊이_왼줄'], c['깊이_윗줄'], c['상판높이']; G = .003; u = c['상부장']; z0, z1, ud, ux = u['아래'], u['위'], u['깊이'], X(u['윗줄끝']); nw, nn = c['하부문짝수']; a1, a2, a3, a4 = c['상부문짝수']; cy = Y(c['가열대중심']); hw = c['후드폭']/2
    if c.get('뒤집기') == '상하': FLIP['y'] = yn; ye, cy = 2*yn-ye, 2*yn-cy      # 싱크대 모서리가 아래쪽 벽에 있는 집: 위쪽 벽에 있는 것처럼 짓고 그 벽을 축으로 접음
    def doors(axis, p0, p1, n, a, b, f, up):
        w = (p1-p0)/n
        for i in range(n):
            s, e = p0+w*i+G/2, p0+w*(i+1)-G/2; q = (e-.05) if i % 2 == 0 else (s+.05); z = (a+.06) if up else (b-.22); B = (lambda m, s, e, d0, d1, z0, z1, bv: box(m, f+d0, f+d1, s, e, z0, z1, bevel=bv)) if axis == 'y' else (lambda m, s, e, d0, d1, z0, z1, bv: box(m, s, e, f-d1, f-d0, z0, z1, bevel=bv))
            B('필름', s, e, -.018, 0, a, b, .0015); B('알루미늄', q-.006, q+.006, .018, .026, z, z+.16, .002)
            for r in (z+.01, z+.142): B('알루미늄', q-.004, q+.004, 0, .02, r, r+.008, 0)
    grp('주방', '하부장', '가구'); box('싱크대걸레받이', xw, xw+D-.07, ye+.004, yn, 0, .1); box('싱크대걸레받이', xw, xe, yn-Dn+.07, yn, 0, .1); box('필름', xw, xw+D-.02, ye, yn, .1, hb-.03); box('필름', xw, xe, yn-Dn+.02, yn, .1, hb-.03)
    doors('y', ye, yn-Dn, nw, .102, hb-.034, xw+D, False); doors('x', xw+D, xe, nn, .102, hb-.034, yn-Dn, False)
    sx = X(c['개수대중심']); xa, xb, sy0, sy1 = sx-.28, sx+.28, yn-.46, yn-.06; grp('주방', '상판', '가구'); box('상판', xw, xw+D+.015, ye-.01, yn-Dn-.015, hb-.03, hb, bevel=.003)
    for q in ((xw,xa,yn-Dn-.015,yn),(xb,xe,yn-Dn-.015,yn),(xa,xb,yn-Dn-.015,sy0),(xa,xb,sy1,yn)): box('상판', *q, hb-.03, hb)
    grp('주방', '개수대와 수전', '가구'); box('스테인리스', xa, xb, sy0, sy1, hb-.19, hb-.185)
    for q in ((xa,xa+.006,sy0,sy1),(xb-.006,xb,sy0,sy1),(xa,xb,sy0,sy0+.006),(xa,xb,sy1-.006,sy1)): box('스테인리스', *q, hb-.19, hb+.002)
    f = (sx, yn-.032); tube('크롬', [(*f,hb),(*f,hb+.26)]+arc((f[0],f[1]-.09,hb+.26),.09,0,math.pi,((0,1,0),(0,0,1)))[1:]+[(f[0],f[1]-.18,hb+.21)], .011); tube('크롬', [(*f,hb),(*f,hb+.05)], .022); tube('크롬', [(f[0]+.02,f[1],hb+.045),(f[0]+.08,f[1],hb+.075)], .006)
    grp('주방', '가열대', '가구'); box('가열대', xw+.06, xw+.56, cy-.29, cy+.29, hb+.001, hb+.009, bevel=.002); w0, w1 = map(X, c['창_구간']) if c.get('창_구간') else (xe, xe); zt = z0+.02
    grp('주방', '주방 벽타일', '타일'); box('주방타일', xw, xw+.008, ye, yn, hb, zt, uo=(0,yn,hb))
    for p, q, z in ((xw,w0,zt),(w0,w1,c['창_아래'] or zt),(w1,xe,zt)):
        if q-p > .001: box('주방타일', p, q, yn-.008, yn, hb, z, uo=(xw,0,hb))
    grp('주방', '상부장', '가구'); box('필름', xw, xw+ud-.02, ye, cy-hw, z0, z1); box('필름', xw, xw+ud-.02, cy-hw, cy+hw, z0+.14, z1); box('필름', xw, xw+ud-.02, cy+hw, yn, z0, z1); box('필름', xw, ux, yn-ud+.02, yn, z0, z1); box('필름', xw, xw+ud-.02, ye, yn, z1, H); box('필름', xw, ux, yn-ud+.02, yn, z1, H)
    doors('y', ye, cy-hw, a1, z0, z1, xw+ud, True); doors('y', cy-hw, cy+hw, a2, z0+.14, z1, xw+ud, True); doors('y', cy+hw, yn-ud, a3, z0, z1, xw+ud, True); doors('x', xw+ud, ux, a4, z0, z1, yn-ud, True)
    grp('주방', '후드', '가구'); box('스테인리스', xw+.01, xw+.5, cy-hw+.002, cy+hw-.002, z0+.06, z0+.1, bevel=.003); box('스테인리스', xw+.01, xw+.31, cy-hw+.01, cy+hw-.01, z0+.1, z0+.14)
    mark('싱크대', '왼줄 끝 모서리', [(xw+D+.015,ye-.01,hb),(xw+D,ye,.1)]); mark('싱크대', '상부장', [(xw+ud,ye,z0),(xw+ud,ye,z1),(ux,yn-ud,z0),(ux,yn-ud,z1)]); mark('싱크대', '안쪽 모서리', [(xw+D+.015,yn-Dn-.015,hb)]); mark('싱크대', '가열대', [(xw+.56,cy-.29,hb+.009),(xw+.56,cy+.29,hb+.009)]); FLIP['y'] = None

def bath(c):
    x0p, x1p, y0p, y1p = c['안쪽']; xw, xe, yn, ys = X(x0p), X(x1p), Y(y0p), Y(y1p); right = c['기구벽'] == '오른쪽'; e = .008; tub = c.get('욕조'); tl, td, th = tub or (0, .9, 0); door = c.get('문구간'); poly = c.get('꺾임')
    if poly:      # 꺾인 욕실: 변마다 타일 벽, 문 자리는 비움. 바닥·천장은 가로줄로 나눈 네모들
        N = c['이름']; grp(N, '벽타일', '타일'); q = [(X(a), Y(b)) for a, b in poly]; ar = sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(q, q[1:]+q[:1])); O = [((X(o['구간'][0]), X(o['구간'][1]), Y(o['두께'][0]), Y(o['두께'][1])) if o['벽'] == 'h' else (X(o['두께'][0]), X(o['두께'][1]), Y(o['구간'][0]), Y(o['구간'][1])), o['높이'][1]) for o in S['개구부'] if o['종류'] == '문']
        for (ax, ay), (bx, by) in zip(q, q[1:]+q[:1]):
            hz = abs(ay-by) < 1e-6; L = math.hypot(bx-ax, by-ay); nx, ny = ((-(by-ay), bx-ax) if ar > 0 else (by-ay, -(bx-ax))); nx, ny = nx/L*e, ny/L*e; u0, u1 = sorted((ax, bx) if hz else (ay, by)); cut = [(u0, u1, 0)]
            for (x0, x1, y0, y1), h in O:
                y0, y1 = sorted((y0, y1)); g0, g1 = (x0, x1) if hz else (y0, y1); on = (y0-.03 < ay < y1+.03) if hz else (x0-.03 < ax < x1+.03)
                if on and g0 < u1 and g1 > u0: cut = [(u0, g0, 0), (g0, g1, h), (g1, u1, 0)]
            for g0, g1, h in cut:
                if g1-g0 > .005: box('욕실벽', *((g0, g1, ay, ay+ny) if hz else (ax, ax+nx, g0, g1)), h, H, uo=(xw,yn,0))
        yy = sorted({p[1] for p in poly})
        for a, b in zip(yy, yy[1:]):
            hit = sorted(p[0] for p, r_ in zip(poly, poly[1:]+poly[:1]) if p[0] == r_[0] and min(p[1], r_[1]) <= a and max(p[1], r_[1]) >= b); grp(N, '바닥타일', '타일'); px('욕실바닥', hit[0], hit[-1], a, b, 0, .005, uo=(xw,ys,0)); grp(N, '천장', '욕실_천장'); px('욕실천장', hit[0], hit[-1], a, b, H-.02, H)
    FLIP['c'] = (xw+xe)/2 if right else None
    if not poly:
        N = c['이름']; grp(N, '벽타일', '타일'); box('욕실벽', xw, xw+e, ys, yn, 0, H, uo=(0,yn,0)); box('욕실벽', xw, xe, yn-e, yn, 0, H, uo=(xw,0,0))
        if door: box('욕실벽', xw, xe, ys, ys+e, 0, H, uo=(xw,0,0)); [box('욕실벽', xe-e, xe, p, q, 0, H, uo=(0,yn,0)) for p, q in ((Y(door[0]),yn),(ys,Y(door[1])))]
        else: box('욕실벽', xe-e, xe, ys, yn, 0, H, uo=(0,yn,0))
        grp(N, '바닥타일', '타일'); box('욕실바닥', xw, xe, ys, yn, 0, .005, uo=(xw,ys,0)); grp(N, '천장', '욕실_천장'); box('욕실천장', xw, xe, ys, yn, H-.02, H)
    xw += e; yn -= e; xe -= e; x0 = max(xw, xe-tl); cx, cy, r = (x0+xe)/2, yn-td/2, (xe-x0)/2
    grp(N, '욕조 턱 타일', '타일')
    if tub and x0-xw > .02: box('욕실벽', xw, x0, yn-td, yn, 0, th, uo=(xw,0,0))
    if tub:
        box('욕실벽', x0, xe, yn-td, yn-td+.05, 0, th-.035, uo=(xw,0,0)); k = td/2
        grp(N, '욕조', '욕실'); loft('도기', [(th-.035,cx,cy,r,k,60),(th-.006,cx,cy,r,k,60),(th,cx,cy,r-.004,k-.004,40),(th,cx+.01,cy,r-.07,k-.07,8),(th-.012,cx+.01,cy,r-.085,k-.083,7),(th-.25,cx+.01,cy,r-.12,k-.11,6),(.16,cx+.01,cy,r-.17,k-.15,5),(.13,cx+.01,cy,r-.25,k-.205,4)], cap0=False, n=128); tube('크롬', [(x0+.075,cy,.36),(x0+.088,cy,.36)], .03)
    b = min(Y(c['세면대중심']), yn-td-.27) if tub else Y(c['세면대중심']); w = xw       # 세면대: 도면 중심에서 욕조 폭에 밀린 만큼만 내림
    grp(N, '세면대와 수전', '욕실'); loft('도기', [(.66,w+.19,b,.13,.15,4),(.72,w+.205,b,.185,.225,5),(.835,w+.215,b,.215,.25,7),(.845,w+.215,b,.212,.247,7),(.845,w+.235,b,.155,.205,4),(.83,w+.235,b,.145,.195,4),(.74,w+.235,b,.09,.13,3),(.735,w+.235,b,.03,.03,2)], n=96); loft('도기', [(0,w+.13,b,.095,.095,4),(.05,w+.13,b,.085,.085,4),(.67,w+.13,b,.08,.09,4)])
    tube('크롬', [(w+.05,b,.845),(w+.05,b,.95)], .02); tube('크롬', [(w+.05,b,.93),(w+.16,b,.945),(w+.165,b,.93)], .011); tube('크롬', [(w+.05,b,.95),(w+.045,b,.985),(w+.1,b,1.)], .007)
    grp(N, '거울장', '욕실'); box('필름', w, w+.13, b-.3, b+.3, 1.15, 1.95); box('거울', w+.13, w+.134, b-.299, b-.001, 1.151, 1.949); box('거울', w+.13, w+.134, b+.001, b+.299, 1.151, 1.949)
    grp(N, '변기', '욕실'); t = Y(c['변기중심']); box('도기', w+.01, w+.19, t-.185, t+.185, .33, .7, bevel=.025); box('도기', w+.005, w+.195, t-.19, t+.19, .7, .73, bevel=.012)
    loft('도기', [(0,w+.33,t,.26,.115,4),(.12,w+.32,t,.24,.11,3.5),(.28,w+.36,t,.29,.16,3),(.38,w+.39,t,.3,.185,2.6),(.395,w+.39,t,.298,.183,2.6)]); loft('도기', [(.398,w+.41,t,.285,.187,2.5),(.42,w+.41,t,.287,.19,2.5),(.435,w+.41,t,.275,.18,2.5)]); tube('크롬', [(w+.1,t,.73),(w+.1,t,.737)], .022)
    if c.get('샤워', True):
        grp(N, '샤워 수전', '욕실'); c_ = cy; tube('크롬', [(w,c_-.075,.76),(w+.055,c_-.075,.76),(w+.055,c_+.075,.76),(w,c_+.075,.76)], .013); tube('크롬', [(w+.055,c_-.03,.76),(w+.055,c_+.03,.76)], .024); tube('크롬', [(w+.055,c_,.76),(w+.13,c_,.735)], .013); tube('크롬', [(w+.055,c_,.785),(w+.12,c_,.82)], .008); tube('크롬', [(w+.05,c_,1.05),(w+.05,c_,1.8)], .01)
        for z in (1.07, 1.78): tube('크롬', [(w,c_,z),(w+.05,c_,z)], .012)
        tube('크롬', [(w+.05,c_,1.62),(w+.09,c_,1.63)], .016); tube('크롬', [(w+.07,c_,1.53),(w+.115,c_,1.72)], .011); h = Vector((w+.125,c_,1.74)); tube('크롬', [tuple(h), tuple(h+Vector((.55,0,-.83))*.022)], .05); tube('알루미늄', [(w+.07,c_,1.53),(w+.09,c_+.02,1.3),(w+.13,c_+.05,.98),(w+.12,c_+.05,.72),(w+.075,c_+.02,.68),(w+.055,c_,.745)], .007)
    mark('욕실', c['이름']+' 거울장', [(w+.134,b-.3,1.15),(w+.134,b+.3,1.15),(w+.134,b-.3,1.95),(w+.134,b+.3,1.95)]); mark('욕실', c['이름']+' 욕조' if tub else c['이름']+' 안쪽 모서리', [(x0,yn-td,th),(xw,yn,H-.02),(xw,yn,th)] if tub else [(xw,yn,H-.02),(xw,yn,.005)]); mark('욕실', c['이름']+' 변기 물통', [(w+.195,t-.19,.73),(w+.195,t+.19,.73)]); FLIP['c'] = None
kitchen(S['주방'])
for c in S['욕실']: bath(c)
for room, x, y in S['조명']:
    grp('조명', room, '조명'); x, y = X(x), Y(y); wet = '욕실' in room; z = H-.02 if wet else H; loft('등테', [(z-.003,x,y,.062,.062,2),(z,x,y,.062,.062,2)], n=40); loft('등', [(z-.0045,x,y,.05,.05,2),(z-.003,x,y,.05,.05,2)], n=40)
    l = bpy.data.lights.new('l', 'AREA'); l.shape = 'DISK'; l.size = .09; l.energy = 9 if wet else 11; l.color = (1,.985,.955); l.spread = math.radians(125); o = bpy.data.objects.new('l', l); o.location = (x, y, z-.012); sc.collection.objects.link(o); LAMPS.append((room, o))
for o in S['개구부']:       # 옆벽의 바깥 창
    if o['종류'] == '창' and o['벽'] == 'v' and o.get('낮빛'):
        a, b = o['구간']; e = o['두께'][1] > sum(xs)/len(xs); l = bpy.data.lights.new('day', 'AREA'); l.shape = 'RECTANGLE'; l.size = (b-a)*K; l.size_y = o['높이'][1]-o['높이'][0]; l.energy = 110; l.color = (.86,.93,1); q = bpy.data.objects.new('day', l); q.location = (X(max(xs)+3 if e else min(xs)-3), Y((a+b)/2), sum(o['높이'])/2); q.rotation_euler = (math.radians(90), 0, math.radians(90 if e else -90)); q.visible_camera = False; sc.collection.objects.link(q)
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.8,.88,1,1); w.node_tree.nodes['Background'].inputs[1].default_value = .4
for o in S['개구부']:       # 바깥 창마다 낮 빛
    if o['종류'] == '창' and o['벽'] == 'h' and o['두께'][1] >= max(ys)-1:
        a, b = o['구간']; l = bpy.data.lights.new('day', 'AREA'); l.shape = 'RECTANGLE'; l.size = (b-a)*K; l.size_y = 1.2; l.energy = 110; l.color = (.86,.93,1); q = bpy.data.objects.new('day', l); q.location = (X((a+b)/2), Y(max(ys)+3), 1.55); q.rotation_euler = (math.radians(90), 0, 0); q.visible_camera = False; sc.collection.objects.link(q)

# ── 스케치업용 조각: 이름·공종·재질이 붙은 묶음을 글 파일로 (이것만 만들고 끝냄)
if PIECE:
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); L = []; W = []
    for o in list(sc.objects):
        if o.type not in ('MESH', 'CURVE') or o.get('재질') in (None, '하늘'): continue
        e = o.evaluated_get(dg); me = e.to_mesh(); V = [[round(c, 5) for c in o.matrix_world@v.co] for v in me.vertices]; u = me.uv_layers.active if o.type == 'MESH' else None
        d = {'묶음': o['묶음'], '이름': o['이름'], '공종': o['공종'], '재질': o['재질'], '점': V, '면': [list(p.vertices) for p in me.polygons], '둥글게': bool(me.polygons and me.polygons[0].use_smooth) or o.type == 'CURVE', '무늬': [[[round(c, 5) for c in u.data[i].uv] for i in p.loop_indices] for p in me.polygons] if u else None}
        (W if o['이름'] == '벽' else L).append(d); e.to_mesh_clear()
    IMG = {m.name: os.path.basename(bpy.path.abspath(n.image.filepath)) for m in MAT.values() for n in m.node_tree.nodes if n.type == 'TEX_IMAGE'}
    json.dump({'천장고': H, '벽상자': [[min(v[i] for v in d['점']) for i in range(3)]+[max(v[i] for v in d['점']) for i in range(3)] for d in W], '조각': L, '재질': {k: {'색값': [round(float(q), 4) for q in srgb(m.diffuse_color[:3])], '그림': IMG.get(k), '크기': UVS[k]} for k, m in MAT.items()},
        '장면': [{'이름': v['방'], '눈': [X(v['눈'][0]), Y(v['눈'][1]), v['눈'][2]], '보는곳': [X(v['보는곳'][0]), Y(v['보는곳'][1]), v['보는곳'][2]], '화각': v['화각']} for v in S['촬영']]}, open(os.path.join(OUT, '조각.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    print('[입체] 조각.json', len(L), '벽 조각', len(W), flush=True); sys.stdout.flush(); os._exit(0)

# ── 찍기
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; DEV = arg('--장치', '처리'); cy.samples = SPP; cy.use_denoising = True; cy.max_bounces = 8; cy.sample_clamp_indirect = 4; cy.use_adaptive_sampling = True
if DEV != '처리':
    pf = bpy.context.preferences.addons['cycles'].preferences; ty = {'옵틱스': 'OPTIX', '쿠다': 'CUDA'}[DEV]; pf.compute_device_type = ty; pf.get_devices_for_type(ty) if hasattr(pf, 'get_devices_for_type') else pf.get_devices(); on = [d for d in pf.devices if d.type == ty]
    for d in pf.devices: d.use = d.type == ty
    if not on: print('[입체] 그래픽 카드 없음:', DEV, flush=True); sys.stdout.flush(); os._exit(7)
    cy.device = 'GPU'; print('[입체] 빛 계산 장치', DEV, [d.name for d in on], flush=True)
    if hasattr(cy, 'denoising_use_gpu'): cy.denoising_use_gpu = True
sc.render.resolution_x, sc.render.resolution_y = WH; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - High Contrast'
dm = bpy.data.materials.new('깊이'); dm.use_nodes = True; nt = dm.node_tree; nt.nodes.clear(); cd = nt.nodes.new('ShaderNodeCameraData'); mt = nt.nodes.new('ShaderNodeMath'); mt.operation = 'DIVIDE'; mt.inputs[0].default_value = 1; em = nt.nodes.new('ShaderNodeEmission'); ou = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(cd.outputs['View Z Depth'], mt.inputs[1]); nt.links.new(mt.outputs[0], em.inputs['Color']); nt.links.new(em.outputs[0], ou.inputs[0])
import time; want = arg('--방'); want = want.split(',') if want else None; REF = {'화면': WH, '방': {}}; dg = bpy.context.evaluated_depsgraph_get
for v in S['촬영']:
    r = v['방']
    if want and r not in want: continue
    c = bpy.data.cameras.new('c'); c.sensor_fit = 'HORIZONTAL'; c.angle = math.radians(v['화각']); c.clip_start = .02; o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); sc.camera = o; e, t = v['눈'], v['보는곳']
    o.location = (X(e[0]), Y(e[1]), e[2]); o.rotation_euler = (Vector((X(t[0]), Y(t[1]), t[2]))-o.location).to_track_quat('-Z', 'Y').to_euler(); sc.view_settings.exposure = v['노출']
    for n, l in LAMPS: l.hide_render = n not in v['켤등']
    for q in HIDE.get(r, []): q.hide_render = q.hide_viewport = True
    bpy.context.view_layer.update(); from bpy_extras.object_utils import world_to_camera_view as w2c; g = []
    for m in MARK:
        P = []
        for p in m['점']:
            p = Vector(p); u = w2c(sc, o, p); d = p-o.location; hit, loc, *_ = sc.ray_cast(dg(), o.location, d.normalized()); vis = bool(u.z > 0 and .02 < u.x < .98 and .02 < u.y < .98 and (not hit or (loc-o.location).length > d.length-.09)); P.append([round(u.x*WH[0], 1), round((1-u.y)*WH[1], 1), vis])
        if any(q[2] for q in P): g.append({'종류': m['종류'], '이름': m['이름'], '점': P})
    REF['방'][r] = g
    t0 = time.time()
    if '--그림없이' not in A:
        im = sc.render.image_settings; im.file_format = 'PNG'; im.color_mode = 'RGB'; im.color_depth = '8'; sc.render.filepath = os.path.join(OUT, r+'_빛계산_블렌더.png'); bpy.ops.render.render(write_still=True)
        vl = sc.view_layers[0]; vl.material_override = dm; cy.samples = 1; cy.use_denoising = False; im.file_format = 'OPEN_EXR'; im.color_depth = '32'; p = os.path.join(OUT, r+'_깊이.exr'); sc.render.filepath = p; bpy.ops.render.render(write_still=True); vl.material_override = None; cy.samples = SPP; cy.use_denoising = True
        im = bpy.data.images.load(p); a = np.array(im.pixels[:], np.float32).reshape(WH[1], WH[0], -1)[..., 0]; lo, hi = np.percentile(a, 1), a.max(); d = (20+235*np.clip((a-lo)/(hi-lo), 0, 1))/255; n = bpy.data.images.new('d', *WH); n.colorspace_settings.name = 'Non-Color'; n.pixels = np.dstack([d, d, d, np.ones_like(d)]).astype(np.float32).ravel().tolist(); n.filepath_raw = os.path.join(OUT, r+'_깊이_블렌더.png'); n.file_format = 'PNG'; n.save(); os.remove(p)
    for q in HIDE.get(r, []): q.hide_render = q.hide_viewport = False
    print('[입체] 방', r, '초', round(time.time()-t0, 1), '기준점', sum(q[2] for m in g for q in m['점']), flush=True)
json.dump(REF, open(os.path.join(OUT, '기준점.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ── 집 전체 모형: 재질마다 한 덩어리로 묶어 내보냄
if '--모형' in A:
    bpy.ops.object.select_all(action='DESELECT'); by = {}
    for o in list(sc.objects):
        if o.type not in ('MESH', 'CURVE') or o.get('재질') == '하늘': bpy.data.objects.remove(o)
        else: by.setdefault(o['재질'], []).append(o)
    for m, L in by.items():
        bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]; bpy.ops.object.convert(target='MESH'); L = list(bpy.context.selected_objects); bpy.context.view_layer.objects.active = L[0]
        if len(L) > 1: bpy.ops.object.join()
        bpy.context.view_layer.objects.active.name = m
    def pick(skip): bpy.ops.object.select_all(action='DESELECT'); [o.select_set(o.name not in skip) for o in sc.objects]
    pick(('천장', '욕실천장', '등', '등테')); p = os.path.join(OUT, '집전체'); bpy.ops.export_scene.gltf(filepath=p+'.glb', export_format='GLB', use_selection=True, export_apply=True, export_copyright='집지니 jipjini.com'); print('[입체] 집전체.glb', os.path.getsize(p+'.glb'), flush=True)
    if hasattr(bpy.ops.wm, 'collada_export') and bpy.app.version < (5, 0, 0): pick(()); bpy.ops.wm.collada_export(filepath=p+'.dae', selected=True, apply_modifiers=True, triangulate=False, use_texture_copies=True); print('[입체] 집전체.dae', os.path.getsize(p+'.dae'), flush=True)
    else: print('[입체] 이 블렌더에는 스케치업용(.dae) 내보내기가 없음 — 4.2~4.5 를 쓸 것', flush=True)
print('[입체] 끝', flush=True)
