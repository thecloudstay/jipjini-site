# -*- coding: utf-8 -*-
"""도면·그림 표식(파이썬 쪽, 2026-12-28 대표 「워터마크 항상 박도록 할 것」). 이름·번호 규칙·각도·간격·짙기는 누리집 쪽 assets/watermark.js 의 SPEC 한 줄을 읽어 쓴다(여기 따로 적지 않는다).
  python watermark.py <그림> [그림…] [--번호 Q-20261228-101500] [--칸 왼,위,오른,아래]      그 자리에 구워 넣는다(이미 들어 있으면 건너뜀)
번호는 콘솔이 매긴 것(Q-·R-·PL-·WO-·DO- 와 정해진 자릿수)만. --번호 또는 환경값 JJ_MARK_ID. 이름·전화·동호수처럼 모양이 다르면 --번호 는 멈추고, 환경값은 버린다.
쓰는 곳: stamp.py(완성 그림 고객용 판) · page.py(시안 쪽 표지) · plan_skp.py, skp.py(스케치업 파일) · plan_glb.py(입체 파일) · tools/plan_img.py(단지 쪽·카탈로그 평면도)"""
import datetime, glob, json, math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
SPEC = json.loads(re.search(r'/\*SPEC\*/(\{.*?\})/\*SPEC\*/', open(os.path.join(ROOT, 'assets', 'watermark.js'), encoding='utf-8').read())[1]); NAME = SPEC['name']; TAG = 'jjwm'      # TAG: 그림 파일에 남기는 꼬리표(두 번 굽지 않게, 시험이 이것으로 확인)
FONTS = [os.path.join(ROOT, 'art', '글꼴', 'IBMPlexSansKR-Bold.ttf'), os.path.join(ROOT, 'tools', 'fonts', 'IBMPlexSansKR-SemiBold-한글.ttf'), r'C:\Windows\Fonts\malgunbd.ttf', r'C:\Windows\Fonts\malgun.ttf']
def clean(v): v = '' if v is None else str(v); return v if re.fullmatch(SPEC['rule'].strip('^$'), v) else ''
def parts(no=None, date=None):
    no = clean(no if no is not None else os.environ.get('JJ_MARK_ID')); d = date or (datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(hours=9)).strftime('%Y-%m-%d'); return [no, f'{NAME} · {d}'] if no else [NAME]
def text(no=None, date=None): p = parts(no, date); return f'{NAME} · {p[0]}{p[1][len(NAME):]}' if len(p) > 1 else NAME
def take(a):
    """명령줄의 --번호 를 빼내 이 프로그램이 만드는 모든 그림·파일에 쓰게 한다. 모양이 다르면 멈춘다"""
    if '--번호' not in a: return a
    i = a.index('--번호'); v = a[i+1] if i+1 < len(a) else ''
    if not clean(v): sys.exit('콘솔이 매긴 번호(Q-·R-·PL-·WO-·DO-)만 넣습니다. 이름·전화·동호수는 넣지 않습니다')
    os.environ['JJ_MARK_ID'] = v; return a[:i]+a[i+2:]
def font(size):
    from PIL import ImageFont
    f = next((f for f in FONTS+sorted(glob.glob('/usr/share/fonts/**/NotoSansCJK*Bold*.ttc', recursive=True))+sorted(glob.glob('/usr/share/fonts/**/Nanum*.ttf', recursive=True)) if os.path.exists(f)), None)
    if not f: raise SystemExit('한글 글꼴 없음')
    return ImageFont.truetype(f, size)
def mark(im, no=None, box=None, alpha=None, size=None, small=True):
    """그림에 표식을 구운 새 그림. 밝은 바탕에는 어둡게, 어두운 벽에는 밝게. box 를 주면 그 칸 안에만, size 는 글자 크기(화소), small 은 빈자리의 작은 번호(번호가 있을 때만)"""
    import numpy as np; from PIL import Image, ImageDraw
    im = im.convert('RGB'); x0, y0, x1, y1 = box or (0, 0, *im.size); w, h = x1-x0, y1-y0; T = parts(no); n = len(T); fs = size or min(math.sqrt(w*h)/SPEC['div'], min(w, h)/SPEC['edge'])*(1 if n > 1 else 1.25); q = math.radians(SPEC['angle']); c, s = math.cos(q), math.sin(q); f = font(max(8, round(fs*2)))
    tile = []      # 두 배로 그려 돌린 뒤 줄인다
    for t in T:
        l, u, r, b = f.getbbox(t, anchor='mm'); m = Image.new('L', (r-l+8, b-u+8)); ImageDraw.Draw(m).text((4-l, 4-u), t, font=f, anchor='mm', fill=255); m = m.rotate(-SPEC['angle'], Image.Resampling.BICUBIC, expand=True); tile.append((m.resize((max(1, m.width//2), max(1, m.height//2)), Image.Resampling.BOX), (r-l)/2+fs*SPEC['gap']))
    M = Image.new('L', (w, h)); dy = fs*SPEC['row']; R = math.hypot(w, h)/2; J = math.ceil(R/dy)
    for j in range(-J, J+1):
        m, L = tile[j % n]; K = math.ceil(R/L)+1
        for i in range(-K, K+1):
            p, v = (i+abs((j//n) % 2)*.5)*L, j*dy; x, y = w/2+p*c-v*s, h/2+p*s+v*c
            if -m.width/2 < x < w+m.width/2 and -m.height/2 < y < h+m.height/2: M.paste(255, (round(x-m.width/2), round(y-m.height/2)), m)
    d = np.asarray(im.crop((x0, y0, x1, y1)), np.float32).copy(); a = np.asarray(M, np.float32)[..., None]/255; g = (d@np.array([.3, .59, .11], np.float32))[..., None] > 110; P = blanks(d, T[0], fs) if small and n > 1 else None
    d = np.where(g, d+(SPEC['ink']-d)*a*(alpha or SPEC['dark']), d+(255-d)*a*SPEC['light'])
    if P: d += (SPEC['ink']-d)*(np.asarray(P, np.float32)[..., None]/255*SPEC['smallDark'])
    im.paste(Image.fromarray(d.round().clip(0, 255).astype(np.uint8)), (x0, y0)); return im
def blanks(d, t, fs):
    """작은 번호를 놓을 빈자리(고르게 밝은 칸)에만 글을 쓴 판. 도면 선·글자·사진 위에는 놓지 않는다"""
    from PIL import Image, ImageDraw
    h, w = d.shape[:2]; F = font(max(9, round(fs*SPEC['small']))); l, u, r, b = F.getbbox(t, anchor='mm'); bw, bh = r-l+round(fs*.5), round((b-u)*1.8); out = Image.new('L', (w, h)); D = ImageDraw.Draw(out); N = 6; k = 0
    for j in range(N):
        for i in range(N):
            for q in range(40):
                x = round(w*i/N+max(1, w/N-bw)*((q*.618+.45) % 1)); y = round(h*j/N+max(1, h/N-bh)*((q*.383+.5) % 1)); z = d[y:y+bh:2, x:x+bw:2]
                if x+bw >= w or y+bh >= h or z[0, 0].sum() < 540 or abs(z-z[0, 0]).max() > 5: continue
                D.text((x+bw/2, y+bh/2), t, font=F, anchor='mm', fill=255); k += 1; break
    return out if k else None
def tagged(p):
    from PIL import Image
    i = Image.open(p).info; return TAG in str(i.get('xmp', b'')) or TAG in str(i.get('comment', b'')) or TAG in i
def save(im, p, **k):
    """표식을 구운 그림을 꼬리표와 함께 저장"""
    e = os.path.splitext(p)[1].lower()
    if e == '.png':
        from PIL.PngImagePlugin import PngInfo
        n = PngInfo(); n.add_text(TAG, '1'); im.save(p, pnginfo=n)
    elif e == '.webp': im.save(p, 'WEBP', **{'quality': 86, 'method': 6, **k}, xmp=TAG.encode())
    else: im.save(p, 'JPEG', **{'quality': 90, **k}, comment=TAG.encode())
    return p
def skp(m, no, at, layer):
    """스케치업 파일: 집 앞 바닥에 글 하나 + 파일 정보에 출처. 글은 「집지니 표식」 태그에 두어 도면을 고칠 때 가려지지 않게 끌 수 있고, 파일 정보는 남는다. at: 인치 좌표"""
    t = text(no); m.add_text(t, at, layer=layer, display_leader=False); m.set_model_attributes({'출처': t}, '집지니 표식'); return t
def glb(p, no=None, alpha=.16):
    """입체 파일(.glb): 출처 줄을 적고, 집 자리 바닥 바로 위에 글이 든 투명한 판을 한 장 깐다. 이미 있으면 멈춘다"""
    import io, struct; import numpy as np; from PIL import Image, ImageDraw
    b = open(p, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; J = json.loads(b[20:20+n]); D = bytearray(b[28+n:]); t = text(no); J['asset']['copyright'] = t
    if any(m.get('name') == '집지니 표식' for m in J.get('materials', [])): raise ValueError('이미 표식이 든 입체 파일')
    lo, hi = np.full(3, 1e9), np.full(3, -1e9); W = {}
    def mat(d):
        if 'matrix' in d: return np.array(d['matrix'], float).reshape(4, 4).T
        M = np.eye(4); x, y, z, w = d.get('rotation', [0, 0, 0, 1]); M[:3, :3] = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])@np.diag(d.get('scale', [1, 1, 1])); M[:3, 3] = d.get('translation', [0, 0, 0]); return M
    def go(i, M):
        nonlocal lo, hi; d = J['nodes'][i]; M = M@mat(d)
        for q in (J['meshes'][d['mesh']]['primitives'] if 'mesh' in d else []):
            a = J['accessors'][q['attributes']['POSITION']]
            for k in range(8): v = (M@[*[(a['min'], a['max'])[k >> i & 1][i] for i in range(3)], 1])[:3]; lo, hi = np.minimum(lo, v), np.maximum(hi, v)
        for c in d.get('children', []): go(c, M)
    for i in J['scenes'][J.get('scene', 0)]['nodes']: go(i, np.eye(4))
    w, h = hi[0]-lo[0], hi[2]-lo[2]; S = 1024/max(w, h); im = Image.new('L', (max(8, round(w*S)), max(8, round(h*S)))); im = mark(Image.new('RGB', im.size, 'white'), no, alpha=1, small=False).convert('L').point(lambda v: 255-v); im = im.point(lambda v: round(v*255/(255-SPEC['ink'])*alpha)); g = Image.new('RGBA', im.size, (SPEC['ink'],)*3); g.putalpha(im); o = io.BytesIO(); g.save(o, 'PNG')
    def put(x, **k):
        while len(D) % 4: D.append(0)
        J.setdefault('bufferViews', []).append({'buffer': 0, 'byteOffset': len(D), 'byteLength': len(x), **k}); D.extend(x); return len(J['bufferViews'])-1
    def acc(a, typ, ct, tg, **k): J['accessors'].append({'bufferView': put(a.tobytes(), target=tg), 'componentType': ct, 'count': len(a), 'type': typ, **k}); return len(J['accessors'])-1
    y = lo[1]+(.012 if lo[1] > -.05 else .012-lo[1]); P = np.array([[lo[0], y, lo[2]], [hi[0], y, lo[2]], [hi[0], y, hi[2]], [lo[0], y, hi[2]]], 'f'); U = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], 'f'); add = lambda k, v: (J.setdefault(k, []).append(v), len(J[k])-1)[1]
    tx = add('textures', {'source': add('images', {'bufferView': put(o.getvalue()), 'mimeType': 'image/png'})}); mt = add('materials', {'name': '집지니 표식', 'doubleSided': True, 'alphaMode': 'BLEND', 'pbrMetallicRoughness': {'baseColorTexture': {'index': tx}, 'metallicFactor': 0, 'roughnessFactor': 1}})
    ms = add('meshes', {'name': '집지니 표식', 'primitives': [{'attributes': {'POSITION': acc(P, 'VEC3', 5126, 34962, min=P.min(0).tolist(), max=P.max(0).tolist()), 'NORMAL': acc(np.tile(np.array([0, 1, 0], 'f'), (4, 1)), 'VEC3', 5126, 34962), 'TEXCOORD_0': acc(U, 'VEC2', 5126, 34962)}, 'indices': acc(np.array([[0], [2], [1], [0], [3], [2]], 'H'), 'SCALAR', 5123, 34963), 'material': mt}]})
    J['scenes'][J.get('scene', 0)]['nodes'].append(add('nodes', {'name': '표식', 'mesh': ms}))
    while len(D) % 4: D.append(0)
    J['buffers'][0]['byteLength'] = len(D); j = json.dumps(J, ensure_ascii=False, separators=(',', ':')).encode(); j += b' '*(-len(j) % 4)
    with open(p, 'wb') as f: f.write(struct.pack('<4sII', b'glTF', 2, 28+len(j)+len(D))+struct.pack('<I4s', len(j), b'JSON')+j+struct.pack('<I4s', len(D), b'BIN\0')+bytes(D))
    return t
def in_skp(M): return any(NAME in x.text for x in M.root.texts) and NAME in str(M.attribute_dictionaries.get('집지니 표식'))      # 다시 읽은 파일에 글과 출처가 둘 다 있나
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); a = take(sys.argv[1:]); opt = {}
    for k in ('--칸',):
        if k in a: i = a.index(k); opt[k] = a[i+1]; del a[i:i+2]
    if not a: print(__doc__); sys.exit(1)
    from PIL import Image
    for p in a:
        if p.lower().endswith('.glb'): print('[표식]', p, glb(p)); continue
        if tagged(p): print('[표식] 이미 있음', p); continue
        save(mark(Image.open(p), None, tuple(map(int, opt['--칸'].split(','))) if '--칸' in opt else None), p); print('[표식]', p)
