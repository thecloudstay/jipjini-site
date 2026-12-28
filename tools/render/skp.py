# -*- coding: utf-8 -*-
r"""scene.py --조각 이 만든 조각.json → 스케치업 파일(.skp). 스케치업 프로그램·로그인이 필요 없다(공개 꾸러미 openskp, MIT).
  python skp.py <세트.json> <조각.json 이 든 폴더> <결과.skp> [--스타일 styles/jipjini_basic.json] [--작은그림 그림.png]
필요: pip install openskp==1.11.0 pillow (따로 둔 폴더에 깔았으면 환경값 JJ_SKP_LIB 로 알려 줌)
구조: 건물(벽·천장·바닥·발코니·몰딩) / 창 / 문 / 주방 / 욕실 2곳 / 붙박이장 / 조명 — 모두 이름 붙은 그룹. 태그 = 공종. 재질 이름 = 자재 이름(색상 미정 표시).
  벽은 상자 여러 개가 아니라 창·문 자리가 뚫린 한 덩어리로 합쳐 넣는다. 매입등은 컴포넌트 하나를 자리마다 놓는다.
  여는 순간 천장·조명 태그가 꺼져 안이 들여다보이고, 거실·주방·욕실 장면에서는 켜진다. 단위는 밀리미터.
끝에 파일을 다시 읽어 그룹·태그·장면·크기를 세트와 대조하고 <결과>_검사.json 을 남긴다. 다르면 끝난 번호 2.
"""
import io, json, math, os, sys
from collections import Counter, defaultdict
if os.environ.get('JJ_SKP_LIB'): sys.path.insert(0, os.environ['JJ_SKP_LIB'])
HERE = os.path.dirname(os.path.abspath(__file__)); I = 1/.0254; sys.path.insert(0, HERE); import watermark
TAGS = {'철거': (150, 90, 70), '바닥': (201, 170, 128), '도배': (225, 220, 205), '도배_천장': (225, 220, 205), '필름': (190, 190, 180), '목공': (170, 130, 90), '목공_욕실문': (170, 130, 90), '타일': (150, 165, 175), '욕실': (120, 160, 180), '욕실_천장': (120, 160, 180), '조명': (240, 200, 90), '가구': (120, 140, 110)}
ROOF = ('도배_천장', '욕실_천장', '조명'); FIN = {'주방타일': '주방벽'}
PART = {('문', '필름'): '문틀', ('문', '문'): '문짝', ('문', '알루미늄'): '손잡이', ('창', '필름'): '창틀', ('창', '유리'): '유리', ('하부장', '필름'): '몸통과 문짝', ('상부장', '필름'): '몸통과 문짝', ('하부장', '싱크대걸레받이'): '걸레받이'}
def name(k, F):
    f = F.get(FIN.get(k, k))
    return ' · '.join([k] + ([f['제품'], '색상 미정 ('+f['색상']+')' if f.get('색상미정') else f['색상']] if f and f.get('제품') else []))
def union(B):
    """상자들을 합친 겉면 → [(바깥 고리, [구멍 고리]…)] 단위 m, 1mm 로 맞춤. 맞닿은 모서리에는 서로 점을 넣어 틈이 없게 한다."""
    import numpy as np; from shapely.geometry import box; from shapely.ops import unary_union
    B = [[round(v, 3) for v in b] for b in B]; C = [sorted({b[i] for b in B} | {b[i+3] for b in B}) for i in range(3)]; ix = [{v: i for i, v in enumerate(c)} for c in C]; O = np.zeros([len(c)+1 for c in C], bool)      # 둘레에 빈 칸 하나씩
    for b in B: O[tuple(slice(ix[i][b[i]]+1, ix[i][b[i+3]]+1) for i in range(3))] = True
    out = []
    for ax in range(3):
        u, v = [i for i in range(3) if i != ax]; M = np.moveaxis(O, ax, 0)
        for k in range(1, M.shape[0]):
            for sg, m in ((-1, M[k] & ~M[k-1]), (1, M[k-1] & ~M[k])):
                cells = [box(C[u][i-1], C[v][j-1], C[u][i], C[v][j]) for i, j in zip(*np.nonzero(m))]
                if not cells: continue
                g = unary_union(cells); w = C[ax][k-1]
                for p in getattr(g, 'geoms', [g]):
                    p = p.simplify(0); R = []
                    for q in (p.exterior, *p.interiors):
                        q = [tuple(round(a, 3) for a in c) for c in list(q.coords)[:-1]]; r = []
                        for c in q: t = [0, 0, 0]; t[u], t[v], t[ax] = c[0], c[1], w; r.append(tuple(t))
                        R.append(r)
                    a = sum(x[u]*y[v]-y[u]*x[v] for x, y in zip(R[0], R[0][1:]+R[0][:1])); out.append([R[0] if (a > 0) == ((sg > 0) == (ax != 1)) else R[0][::-1], R[1:]])
    P = {c for o, h in out for r in (o, *h) for c in r}; line = defaultdict(list)
    for c in P:
        for i in range(3): line[(i, *[c[j] for j in range(3) if j != i])].append(c[i])
    def fine(r):
        n = []
        for a, b in zip(r, r[1:]+r[:1]):
            i = next(i for i in range(3) if a[i] != b[i]); lo, hi = sorted((a[i], b[i])); m = sorted(t for t in line[(i, *[a[j] for j in range(3) if j != i])] if lo < t < hi); n.append(a)
            for t in (m if a[i] < b[i] else m[::-1]): c = list(a); c[i] = t; n.append(tuple(c))
        return n
    return [(fine(o), [fine(h) for h in hs]) for o, hs in out]
def blank():
    """빈 문서의 기본 단위를 밀리미터로 (꾸러미에 단위 설정이 아직 없어 기본값 표만 바꿈 — 판이 바뀌면 검사의 「단위」 줄이 잡아냄)"""
    import openskp, openskp._blank_document_vff as b
    mm = {'LengthPrecision': 0, 'LengthUnit': 2, 'LengthSnapLength': 1/25.4, 'AreaUnit': 4, 'VolumeUnit': 4, 'AreaPrecision': 2, 'VolumePrecision': 2}
    b._DEFAULT_OPTIONS_PROVIDERS = tuple((n, tuple((k, t, mm.get(k, v)) for k, t, v in e) if n == 'UnitsOptions' else e) for n, e in b._DEFAULT_OPTIONS_PROVIDERS)
    b._DEFAULT_UNITS_NAME = 'Millimeter'; return openskp.create_vff()
def build(S, d, out, style, thumb=None):
    import numpy as np; from PIL import Image
    J = json.load(open(os.path.join(d, '조각.json'), encoding='utf-8')); F = style['마감']; m = blank(); L = {t: m.add_layer(t, c, hidden=t in ROOF) for t, c in TAGS.items()}; MT, SZ = {}, {}
    used = {p['재질'] for p in J['조각']} | {'벽지'}
    for k, v in J['재질'].items():
        if k not in used: continue
        c = [round(q*255) for q in v['색값']]; w, h = v['크기']
        if v['그림']:
            im = Image.open(os.path.join(d, v['그림'])).convert('RGB')
            if k == '바닥':      # 결 사진은 거울처럼 이어야 이음새가 안 보임 → 네 장을 붙여 한 장으로
                a = Image.new('RGB', (im.width*2, im.height*2)); X = Image.FLIP_LEFT_RIGHT; Y = Image.FLIP_TOP_BOTTOM; a.paste(im.transpose(Y), (0, 0)); a.paste(im.transpose(X).transpose(Y), (im.width, 0)); a.paste(im, (0, im.height)); a.paste(im.transpose(X), (im.width, im.height)); im = a.resize((1024, 1024)); g = F['바닥'].get('화면색')
                if g: q = np.asarray(im, np.float32); im = Image.fromarray(np.clip(q-q.mean((0, 1))+np.array(g)*255, 0, 255).astype(np.uint8)); c = [round(x*255) for x in g]      # 스케치업에는 빛 계산이 없어 완성 그림의 바닥 밝기로 맞춤
                w, h = w*2, h*2
            b = io.BytesIO(); im.save(b, 'JPEG', quality=88) if k == '바닥' else im.save(b, 'PNG'); MT[k] = m.add_texture_material_bytes(name(k, F), b.getvalue(), w*I, h*I, image_name=f'tex{len(MT)}.'+('jpg' if k == '바닥' else 'png'), average_color=c)
        else: MT[k] = m.add_material(name(k, F), c, opacity=.35 if k == '유리' else None)
        SZ[k] = (w, h) if v['그림'] else None
    pt = lambda p: tuple(c*I for c in p)
    def uv(k, P, U):
        if not SZ[k]: return None
        i = max(range(3), key=lambda a: max(p[a] for p in P)-min(p[a] for p in P)); a = P[0]; b = max(P, key=lambda p: math.dist(p, a)); q = max(range(len(P)), key=lambda t: abs(math.dist(P[t], a)+math.dist(P[t], b)-math.dist(a, b))); ids = [0, P.index(b), q]; sc = J['재질'][k]['크기']      # 세트의 무늬 자리(크기로 나눈 값) → 지금 그림 크기 기준
        return [(pt(P[t]), (U[t][0]*sc[0]/SZ[k][0], U[t][1]*sc[1]/SZ[k][1])) for t in ids]
    def solid(g, k, B):
        for o, hs in union(B):
            fl = o[0][2] == o[1][2] == o[2][2] and len({p[2] for p in o}) == 1; g.add_face([pt(p) for p in o], MT[k], L0, back_material=MT[k], holes=[[pt(p) for p in h] for h in hs], front_uv=uv(k, o, [(p[0], p[1]) if fl else (p[0]+p[1], p[2]) for p in o]) if not SZ[k] else uv(k, o, [((p[0] if fl else p[0]+p[1])/J['재질'][k]['크기'][0], (p[1] if fl else p[2])/J['재질'][k]['크기'][1]) for p in o]))
    def piece(g, p):
        k = p['재질']
        for i, f in enumerate(p['면']):
            P = [p['점'][j] for j in f]; r = p['둥글게']; g.add_face([pt(q) for q in P], MT[k], L0, back_material=MT[k], soft_edges=r, smooth_edges=r, auto_triangulate=r, front_uv=uv(k, P, p['무늬'][i]) if p['무늬'] and SZ[k] else None)
    L0 = None; T = defaultdict(lambda: defaultdict(list)); lamp = {}; n = Counter()
    for p in J['조각']: T[p['묶음']][(p['이름'], p['공종'])].append(p)
    bb = lambda p: [min(v[i] for v in p['점']) for i in range(3)]+[max(v[i] for v in p['점']) for i in range(3)]
    for top in ['건물', '창', '문', '주방', *[c['이름'] for c in S['욕실']], '붙박이장', '조명']:
        with m.add_group(top) as G:
            if top == '건물':
                with G.add_group('벽', layer=L['도배']) as g: solid(g, '벽지', J['벽상자'])
                n['벽'] += 1
            for (nm, tag), ps in T[top].items():
                with G.add_group(nm, layer=L[tag]) as g:
                    n[top] += 1
                    if top == '조명':      # 등테·등 두 조각이 한 벌
                        for a, b in zip(ps[::2], ps[1::2]):
                            q = bb(a); c = ((q[0]+q[3])/2, (q[1]+q[4])/2, q[5]); kind = '방습등' if '욕실' in nm else '매입등'
                            if kind not in lamp:
                                with m.add_component_definition(kind) as D:
                                    for p in (a, b): piece(D, {**p, '점': [[v[0]-c[0], v[1]-c[1], v[2]-c[2]] for v in p['점']]})
                                lamp[kind] = D
                            g.add_instance(lamp[kind], translation=pt(c)); n[kind] += 1
                    elif nm in ('바닥', '발코니 바닥', '상판'): solid(g, ps[0]['재질'], [bb(p) for p in ps])
                    elif len(ps) == 1: piece(g, ps[0])
                    else:
                        for p in ps:
                            with g.add_group(PART.get((top, p['재질'])) or PART.get((nm, p['재질'])) or p['재질']) as q: piece(q, p)
    v = J['장면']; xs = [b[i] for b in J['벽상자'] for i in (0, 3)]; ys = [b[i] for b in J['벽상자'] for i in (1, 4)]; cx, cy = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2; W, D = max(xs)-min(xs), max(ys)-min(ys); hid = [L[t] for t in ROOF]
    eye, tgt = pt((cx-W*.35, cy-D*1.35, 13)), pt((cx, cy-.4, 0)); m.set_camera(eye, tgt, fov=35); m.add_scene('집 전체', eye, tgt, fov=35, hidden_layers=hid)
    m.add_scene('위에서 본 평면', pt((cx, cy, 30)), pt((cx, cy, 0)), up=(0, 1, 0), perspective=False, ortho_height=(D+1.2)*I, hidden_layers=hid)
    for c in v: m.add_scene(c['이름'], pt(c['눈']), pt(c['보는곳']), fov=math.degrees(2*math.atan(math.tan(math.radians(c['화각']/2))*S['화면'][1]/S['화면'][0])), hidden_layers=[L['목공_욕실문']] if c['이름'] == '욕실' else [])
    watermark.skp(m, None, pt((min(xs), min(ys)-.6, 0)), m.add_layer('집지니 표식', (180, 184, 176)))
    m.set_model_attributes({'단지': S['단지'], '평형': S['평형'], '스타일': style['이름'], '가정': ' / '.join(S.get('가정', [])), '안내': '같은 평형의 표준 구조 기준. 실측 전. 철거 태그는 범위를 정하면 쓰도록 비워 둠'}, '집지니')
    title = f"{S['단지']} {S['평형']} · 집지니 시안"; m.set_model_attributes({'Name': title, 'Description': '같은 평형의 표준 구조 기준. 치수는 실측 전 값', 'Tags': '', 'IsDynamic': False, 'IsLive': False}, 'ModelProperties')
    if thumb and os.path.exists(thumb):      # 파일 탐색기에 보이는 작은 그림
        for e in m._template.entries:
            if e.name.startswith('meta/') and e.name.endswith('.png'): b = io.BytesIO(); im = Image.open(thumb).convert('RGB'); k = min(im.size); im.crop(((im.width-k)//2, (im.height-k)//2, (im.width+k)//2, (im.height+k)//2)).resize((256, 256)).save(b, 'PNG'); e.data = b.getvalue()
    m.save(out); return dict(n), (W, D, max(b[5] for b in J['벽상자']))
def check(S, out, n, dim):
    import openskp; M = openskp.SkpFile.open(out).parse(); R = {'파일메가': round(os.path.getsize(out)/1e6, 2)}; lay = [l.name for l in M.layers]; tags = Counter(); names = []; pts = []; F = [0]
    def walk(d, path):
        F[0] += len(d.faces)
        if path == ['건물', '벽']: pts.extend((v.x, v.y, v.z) for v in d.vertices.values())
        for i in d.instances:
            c = M.definitions.get(i.ref_idx); nm = i.name or (c.name if c else ''); names.append((*path, nm)); tags[i.layer or '-'] += 1
            if c: walk(c, path+[nm])
    walk(M.root, []); top = [x[0] for x in names if len(x) == 1]; two = [x for x in names if len(x) == 2]
    size = [round((max(p[i] for p in pts)-min(p[i] for p in pts))*25.4) for i in range(3)]; rows = []
    def row(k, a, b): rows.append({'항목': k, '세트': a, '파일': b, '맞음': a == b})
    row('큰 묶음', 5+len(S['욕실'])+1, len(top)); row('창', sum(o['종류'] == '창' for o in S['개구부']), sum(x[0] == '창' for x in two)); row('문', sum(o['종류'] == '문' for o in S['개구부']), sum(x[0] == '문' for x in two)); row('붙박이장', len(S['장']), sum(x[0] == '붙박이장' for x in two))
    row('매입등', sum('욕실' not in q[0] for q in S['조명']), sum(x[-1] == '매입등' for x in names)); row('방습등', sum('욕실' in q[0] for q in S['조명']), sum(x[-1] == '방습등' for x in names)); row('장면', ['집 전체', '위에서 본 평면']+[c['방'] for c in S['촬영']], [p.name for p in M.pages]); row('표식(글과 출처)', True, watermark.in_skp(M)); row('공종 태그', sorted(TAGS), sorted(l for l in lay if l in TAGS)); row('단위', 'Millimeter', M.units); row('벽 바깥 크기 mm', [round(v*1000) for v in dim], size)
    R.update(대조=rows, 이름붙은_묶음=len(names), 면=F[0], 재질=[x.name for x in M.materials], 태그별_묶음=dict(tags), 판정='통과' if all(r['맞음'] for r in rows) else '다름'); return R
def main(a):
    a = watermark.take(a)
    def opt(k, d=None): return a[a.index(k)+1] if k in a else d
    S = json.load(open(a[0], encoding='utf-8')); style = json.load(open(opt('--스타일', os.path.join(HERE, 'styles', 'jipjini_basic.json')), encoding='utf-8')); n, dim = build(S, a[1], a[2], style, opt('--작은그림')); R = check(S, a[2], n, dim); json.dump(R, open(os.path.splitext(a[2])[0]+'_검사.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for r in R['대조']: print('[스케치업]', '맞음' if r['맞음'] else '다름', r['항목'], '세트', r['세트'], '파일', r['파일'])
    print('[스케치업]', R['판정'], R['파일메가'], '메가 · 묶음', R['이름붙은_묶음'], '· 면', R['면']); return 0 if R['판정'] == '통과' else 2
if __name__ == '__main__':
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    if len(sys.argv) < 4: print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1:]))
