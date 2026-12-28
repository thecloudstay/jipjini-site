# -*- coding: utf-8 -*-
r"""평면.json → 고객 화면용 입체 파일(.glb 하나). 스케치업 변환(plan_skp.py)의 build() 를 그대로 돌리고 면만 받아 적으므로 두 파일의 모양이 같다.
  python plan_glb.py <평면.json> <결과.glb> [--번호 PL-… 또는 Q-…] [--대조 <같은 자료로 만든 .skp>]
필요: pip install shapely numpy (대조할 때만 openskp==1.11.0). 꾸미개·압축을 쓰지 않아 브라우저의 기본 읽개로 열린다.
마디 이름: 벽체 / 바닥 / 마감 / 칸 / 천장 / 문 / 창 / 가구 / 기구 / 여는선. 바닥 마디의 extras 에 방 이름·넓이(㎡)·이름표 자리. 천장은 들어 있고, 화면이 걷기에서만 켠다.
단지·고객·호수는 넣지 않는다. 파일 머리에 「집지니 jipjini.com · 번호 · 날짜」만 적는다. 단위 미터, y 가 위, 평면 가운데가 원점.
"""
import json, os, re, struct, sys, datetime
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, shapely
from shapely.geometry import Polygon
import plan_skp as K
MM = 25.4
class Box:
    """openskp 문서 흉내. build() 가 부르는 것만 받아 적음"""
    def __init__(s, name='', layer=None, attrs=None): s.name, s.layer, s.attrs = name, layer, attrs or {}; s.faces, s.lines, s.kids, s.put = [], [], [], []
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def add_layer(s, name, color=None, hidden=False): return name
    def add_material(s, name, color, opacity=None): s.mats[name] = (color, opacity); return name
    def add_group(s, name='', layer=None, attributes=None, **k): g = Box(name, layer, attributes); s.kids.append(g); return g
    def add_component_definition(s, name): return Box(name)
    def add_face(s, pts, material=None, layer=None, holes=None, **k): s.faces.append((pts, holes or [], material))
    def add_polyline(s, pts, **k): s.lines.append(pts)
    def add_instance(s, D, name='', translation=(0, 0, 0), matrix3x3=None, layer=None, attributes=None, **k): s.put.append((D, name, translation, matrix3x3, layer, attributes or {}))
    def __getattr__(s, k):
        if k in ('set_camera', 'add_scene', 'set_model_attributes', 'save', 'add_text'): return lambda *a, **q: None
        raise AttributeError(k)      # 변환이 새 기능을 쓰면 조용히 빠지지 않고 여기서 멈춤
def record(P, full=True):
    m = Box('뿌리'); m.mats = {}; old, K.skp.blank = K.skp.blank, lambda: m
    try: return m, K.build(P, '', full)
    finally: K.skp.blank = old
def tri(pts, holes):
    """구멍 난 평면 다각형 → 세모들(원래 도는 방향)"""
    p = np.asarray(pts, float)*MM; n = np.zeros(3)
    for a, b in zip(p, np.roll(p, -1, 0)): n += np.cross(a, b)
    if np.linalg.norm(n) < 1e-6: return []
    if len(p) == 4 and not holes and all(np.dot(np.cross(p[(i+1) % 4]-p[i], p[(i+2) % 4]-p[(i+1) % 4]), n) > 0 for i in range(4)): return [p[[0, 1, 2]], p[[0, 2, 3]]]
    ax = int(np.argmax(abs(n))); uv = [i for i in range(3) if i != ax]; H = [np.asarray(h, float)*MM for h in holes]; at = {tuple(np.round(q[uv], 3)): q for r in (p, *H) for q in r}
    g = Polygon(p[:, uv], [h[:, uv] for h in H]); g = g if g.is_valid else g.buffer(0); out = []
    for t in shapely.constrained_delaunay_triangles(g).geoms:
        c = [at.get(tuple(np.round(q, 3))) for q in list(t.exterior.coords)[:3]]
        if any(q is None for q in c): raise ValueError('세모 나누기에서 없던 점이 생김')
        out.append(np.array(c if np.dot(np.cross(c[1]-c[0], c[2]-c[0]), n) > 0 else c[::-1]))
    return out
def faces(b, into):
    for p, h, m in b.faces: into[m].extend(tri(p, h))
    for l in b.lines: into['선'].append(np.asarray(l, float)*MM)
    for k in b.kids: faces(k, into)
    return into
class Glb:
    def __init__(s): s.b = bytearray(); s.J = {'accessors': [], 'bufferViews': [], 'meshes': [], 'nodes': [], 'materials': []}; s.M = {}
    def data(s, a, target, typ):
        while len(s.b) % 4: s.b += b'\0'
        s.J['bufferViews'].append({'buffer': 0, 'byteOffset': len(s.b), 'byteLength': a.nbytes, 'target': target}); s.b += a.tobytes(); d = {'bufferView': len(s.J['bufferViews'])-1, 'componentType': {'f': 5126, 'H': 5123, 'I': 5125}[a.dtype.char], 'count': len(a), 'type': typ}
        if typ == 'VEC3': d['min'], d['max'] = a.min(0).tolist(), a.max(0).tolist()
        s.J['accessors'].append(d); return len(s.J['accessors'])-1
    def mat(s, k, mats):
        if k not in s.M:
            c, o = mats.get(k, ((90, 90, 90), None)); f = [round((v/255)**2.2, 4) for v in c[:3]]; d = {'name': k.replace('집지니_', ''), 'doubleSided': True, 'pbrMetallicRoughness': {'baseColorFactor': f+[o or 1], 'metallicFactor': 0, 'roughnessFactor': .9}}
            if o: d['alphaMode'] = 'BLEND'
            s.M[k] = len(s.J['materials']); s.J['materials'].append(d)
        return s.M[k]
    def mesh(s, F, mats, shift):
        pr = []
        for k, T in F.items():
            if not T: continue
            if k == '선':
                for l in T: pr.append({'attributes': {'POSITION': s.data(up(l-shift), 34962, 'VEC3')}, 'mode': 3, 'material': s.mat(k, mats)})
                continue
            v, ix = np.unique(up(np.concatenate(T)-shift), axis=0, return_inverse=True); ix = ix.ravel().astype('H' if len(v) < 65535 else 'I'); pr.append({'attributes': {'POSITION': s.data(v, 34962, 'VEC3')}, 'indices': s.data(ix, 34963, 'SCALAR'), 'material': s.mat(k, mats)})      # 법선은 읽개가 면마다 셈
        if not pr: return None      # 벽이 모두 트인 방의 벽 마감처럼 면이 없는 묶음
        s.J['meshes'].append({'primitives': pr}); return len(s.J['meshes'])-1
    def node(s, name, mesh, **k):
        if mesh is not None: s.J['nodes'].append({'name': name, 'mesh': mesh, **k})
    def save(s, f, note):
        while len(s.b) % 4: s.b += b'\0'
        s.J.update(asset={'version': '2.0', 'generator': '집지니', 'copyright': note}, scene=0, scenes=[{'nodes': list(range(len(s.J['nodes'])))}], buffers=[{'byteLength': len(s.b)}]); j = json.dumps(s.J, ensure_ascii=False, separators=(',', ':')).encode(); j += b' '*(-len(j) % 4)
        with open(f, 'wb') as o: o.write(struct.pack('<4sII', b'glTF', 2, 28+len(j)+len(s.b))+struct.pack('<I4s', len(j), b'JSON')+j+struct.pack('<I4s', len(s.b), b'BIN\0')+bytes(s.b))
def up(p): p = np.asarray(p, float); return np.round(np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)/1000, 4).astype('f')      # 밀리·z 위 → 미터·y 위
KIND = {K.SWAP[0]: '문', K.SWAP[1]: '창', K.SWAP[2]: '가구', K.SWAP[3]: '기구'}
def spot(p):
    """이름표 자리: 방 안에서 벽과 가장 먼 점"""
    q = Polygon(p.exterior, p.interiors); c = shapely.maximum_inscribed_circle(q, tolerance=50).coords[0]; return c
def note(no): return '집지니 jipjini.com'+(f' · {no}' if no else '')+' · '+datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d')
def make(P, out, no=''):
    if no and not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{2,31}', no): raise ValueError('번호는 견적·의뢰·도면 번호만')
    m, B = record(P); G = Glb(); x0, y0, x1, y1 = shapely.union_all([p for _, p in B['방']]+[B['벽']]).bounds; C = np.array([(x0+x1)/2, (y0+y1)/2, 0]); room = {r['이름']: (r, p) for r, p in B['방']}
    for g in m.kids:
        if g.layer == K.OUT: continue
        if g.name in room and g.layer == K.IN:
            r, p = room[g.name]; c = spot(p); at = up([[c[0], c[1], 0]]-C)[0].tolist()
            for k in g.kids: G.node({'벽 마감': '마감'}.get(k.name, k.name), G.mesh(faces(k, defaultdict(list)), m.mats, C), **({'extras': {'방': r['이름'], '넓이': r['넓이'], '자리': [round(v, 3) for v in at], '갈래': r['갈래'], **({'천장': r['높이']} if '높이' in r else {})}} if k.name == '바닥' else {}))
        else: G.node('벽체' if g.name == '벽체' else '천장' if g.layer == '천장' else '칸', G.mesh(faces(g, defaultdict(list)), m.mats, C))
    D = {}
    for d, name, t, R, tag, _ in m.put:
        if id(d) not in D: D[id(d)] = G.mesh(faces(d, defaultdict(list)), m.mats, np.zeros(3))
        X, Y = (R[0], R[3]), (R[1], R[4]); T = up([np.array(t, float)*MM-C])[0].tolist()      # 놓인 물체는 위로 선 채 돌기만 함. 열 순서 4×4
        G.node(KIND[tag], D[id(d)], matrix=[X[0], 0, -X[1], 0, 0, 1, 0, 0, -Y[0], 0, Y[1], 0, *T, 1])
    G.save(out, note(no)); return m, B, G
def read(f):
    """만든 파일을 다시 읽어 [(마디 이름, extras, 세계 좌표 세모 점들)]"""
    b = open(f, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20+n]); D = b[28+n:]; out = []
    def acc(i): a = J['accessors'][i]; v = J['bufferViews'][a['bufferView']]; w = {'VEC3': 3, 'SCALAR': 1}[a['type']]; return np.frombuffer(D, {5126: 'f', 5123: 'H', 5125: 'I'}[a['componentType']], a['count']*w, v['byteOffset']).reshape(-1, w)
    for d in J['nodes']:
        V = [acc(p['attributes']['POSITION'])[acc(p['indices']).ravel()] for p in J['meshes'][d['mesh']]['primitives'] if 'indices' in p]; V = np.concatenate(V).astype(float); M = np.array(d.get('matrix', np.eye(4).ravel()), float).reshape(4, 4).T; out.append((d['name'], d.get('extras'), V@M[:3, :3].T+M[:3, 3]))
    return J, out
def area(v): v = np.concatenate(v).reshape(-1, 3, 3); return round(float(np.linalg.norm(np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0]), axis=1).sum()/2), 2)
def compare(glb, skpf):
    """같은 자료로 만든 스케치업 파일과 대조: 방·놓인 물체 수, 바깥 크기, 벽체·바닥·물체 겉넓이. 스케치업 쪽은 파일을 다시 읽어 셈"""
    import openskp; S = openskp.SkpFile.open(skpf).parse(); J, N = read(glb); by = defaultdict(list); us = defaultdict(list); sq = defaultdict(float)
    for k, _, v in N: by[k].append(v)
    def mat(i): g = list(i.matrix); M = np.eye(4); M[0, :3], M[1, :3], M[2, :3], M[:3, 3] = g[0:3], g[3:6], g[6:9], g[9:12]; return M
    def walk(d, M, P_):
        for f in d.faces.values():
            n = []
            for lp in f.loops:
                q = [d.vertices[d.edges[e].v1_id if way == 1 else d.edges[e].v2_id] for e, way in lp]; q = np.array([(M@[v.x, v.y, v.z, 1])[:3]*MM/1000 for v in q]); n.append(np.linalg.norm(sum(np.cross(u-q[0], w-q[0]) for u, w in zip(q[1:], q[2:])))/2); P_[0].extend(q)
            P_[1] += n[0]-sum(n[1:])
        for i in d.instances: walk(S.definitions[i.ref_idx], M@mat(i), P_)
    rooms = {x['방'] for k, x, _ in N if x and '방' in x}
    for i in S.root.instances:
        nm = i.name or S.definitions[i.ref_idx].name; d = S.definitions[i.ref_idx]
        if i.layer in KIND: k = KIND[i.layer]
        elif i.layer == '벽체': k = '벽체'
        elif i.layer == K.IN and nm in rooms: k = '방'
        else: continue
        p = [[], 0.]; walk(d, mat(i), p); us[k].append(np.array(p[0])); sq[k] += p[1]
    rows = [('방', len(us['방']), len(rooms))]+[(k, len(us[k]), len(by[k])) for k in ('문', '창', '가구', '기구')]
    b = lambda v: [round(float(x)*1000) for x in np.concatenate(v).max(0)-np.concatenate(v).min(0)]; a = b(us['벽체']); g = b(by['벽체']); rows.append(('벽체 바깥 크기(가로·세로·높이 mm)', a, [g[0], g[2], g[1]]))
    a = b([v for k in ('문', '창', '가구', '기구') for v in us[k]]); g = b([v for k in ('문', '창', '가구', '기구') for v in by[k]]); rows.append(('놓인 물체 전체 자리(mm)', a, [g[0], g[2], g[1]]))
    for k in ('벽체', '문', '창', '가구', '기구'):
        if by[k]: rows.append((f'{k} 겉넓이(㎡)', round(sq[k], 2), area(by[k])))
    in_ = [v for k, x, v in N if k in ('바닥', '마감')]+[v for k, x, v in N if k == '천장'][:len(rooms)]; rows.append(('방 바닥·벽 마감·천장 겉넓이(㎡)', round(sq['방'], 2), area(in_)))
    ok = lambda a, c: all(abs(x-y) <= 1 for x, y in zip(a, c)) if isinstance(a, list) else a == c if isinstance(a, int) else abs(a-c) <= .02+.0005*a
    return [{'항목': n, '스케치업': a, '화면': c, '맞음': ok(a, c)} for n, a, c in rows]
def main(a):
    P = json.load(open(a[0], encoding='utf-8')); o = lambda k: a[a.index(k)+1] if k in a else ''; make(P, a[1], o('--번호')); J, N = read(a[1]); n = os.path.getsize(a[1]); print(f"[평면→입체 화면] {n/1024:.0f}KB · 마디 {len(N)} · 방 {sum(bool(x) for _, x, _ in N)} · 세모 {sum(len(v)//3 for *_, v in N)}")
    if o('--대조'):
        R = compare(a[1], o('--대조')); [print(' ', '맞음' if r['맞음'] else '다름', r['항목'], r['스케치업'], r['화면']) for r in R]; return 0 if all(r['맞음'] for r in R) else 2
    return 0
if __name__ == '__main__':
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf-8', errors='replace')
    if len(sys.argv) < 3: print(__doc__); sys.exit(1)
    sys.exit(main(sys.argv[1:]))
