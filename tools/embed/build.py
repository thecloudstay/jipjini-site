# -*- coding: utf-8 -*-
"""끼워 넣기 화면용 자료 만들기. data/plans/A*.json → 도면 그림(방 좌표 없음) + 거친 누름 격자 + 방 넓이표.
   python3 tools/embed/build.py <나올 폴더> [시군구 이름] [단지 기본자료.csv]      예) python3 tools/embed/build.py ~/embed_work/묶음 남양주시 ~/03_단지기본자료_전체.csv
   단지 기본자료(「단지 번호」·「도로명 주소」 칸)는 저장소 자료에 도로명 주소가 빈 단지를 채운다. 없으면 그 단지는 이름과 동으로만 찾힌다.
   나올 폴더는 저장소 밖에 둔다(이 저장소는 공개라 여기에 넣으면 그대로 공개된다).
   주택형마다: 단지번호_순번.png(벽·창·문만, 바닥은 투명) 과 단지번호.json(이름·전용·등급·방 넓이·격자). 찾기.json 은 서버만 읽는 단지 찾기 목록.
   격자: 도면 긴 변을 144칸으로 나누고 칸마다 방 번호만 적는다. 척도는 넣지 않는다. 벽 밑으로 한두 칸 번져 있어 방 경계와 정확히 맞지 않는다."""
import base64, csv, glob, io, json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from shapely.geometry import Polygon
import numpy as np
from PIL import Image, ImageDraw
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); J = lambda *p: json.load(open(os.path.join(ROOT, 'data', *p), encoding='utf-8'))
N, PX, WALL = 144, 1080, '#33363a'
OUTSIDE = ('발코니', '실외기실', '피트'); FLOOR = ('거실', '방', '주방', '드레스룸'); NEAR = FLOOR + ('현관',)


def supply(name, m2):
    """공급면적 어림: 이름의 숫자가 전용보다 크고 1.7배 안이면 그 숫자, 아니면 전용의 1.32배(assets/home/first.js 와 같은 규칙)"""
    g = re.match(r'[0-9.]+', name); n = float(g.group()) if g and g.group().count('.') < 2 and g.group() != '.' else 0
    return n if n and m2 < n < m2 * 1.7 else m2 * 1.32


def floor_ids(t):
    """마루 까는 곳. 판매용 면적표의 「마루 대상 넓이 합: 복도·알파룸 넣음」과 같은 규칙:
       거실·방·주방·드레스룸 + 이름이 복도·알파룸인 칸 + 이름 없는 칸 가운데 2㎡ 이상, 폭 0.8m 이상, 방·거실 쪽에 붙은 것(방 넓이 합이 전용면적을 넘으면 이름 없는 칸은 뺀다)"""
    p = t['plan']; m = p['mmpp'] / 1000; rs = p['rooms']; ins = round(sum(r['area'] for r in rs if r['kind'] not in OUTSIDE), 2); L = {i for i, r in enumerate(rs) if r['kind'] in FLOOR}
    for i, r in enumerate(rs):
        if r['kind'] != '기타': continue
        if re.match('복도|알파룸', r['name']): L.add(i); continue
        if not re.fullmatch(r'기타\d*', r['name']) or r['area'] < 2 or ins > t['전용']: continue
        a = Polygon(r['pts']).buffer(0)
        if a.buffer(-.4 / m).is_empty: continue
        if any(q['kind'] in NEAR and len(q['pts']) > 2 and Polygon(q['pts']).distance(a) <= .3 / m for q in rs): L.add(i)
    return L


def frame(p):
    """보일 자리: 피트를 뺀 방들 + 벽 두께만큼"""
    Q = [q for r in p['rooms'] if r['kind'] != '피트' for q in r['pts']]; g = 330 / p['mmpp']
    return min(q[0] for q in Q) - g, min(q[1] for q in Q) - g, max(q[0] for q in Q) + g, max(q[1] for q in Q) + g


def walls_svg(p, f):
    G = p.get('그림') or {}; m = p['mmpp']; w, h = f[2] - f[0], f[3] - f[1]; k = PX / max(w, h); th = 14 / m
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{f[0]:.1f} {f[1]:.1f} {w:.1f} {h:.1f}" width="{round(w * k)}" height="{round(h * k)}">']
    if G.get('벽'): s.append(f'<path d="{G["벽"]}" fill="{WALL}" fill-rule="{G.get("벽채움") or "nonzero"}"/>')
    for a in G.get('샷시') or []:
        x0, x1, y0, y1 = min(a[1], a[3]), max(a[1], a[3]), min(a[2], a[4]), max(a[2], a[4]); c = (y0 + y1) / 2 if a[0] == 'h' else (x0 + x1) / 2
        s.append(f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="#fff" stroke="{WALL}" stroke-width="{th:.2f}"/><path d="{f"M{x0} {c}H{x1}" if a[0] == "h" else f"M{c} {y0}V{y1}"}" stroke="{WALL}" stroke-width="{th:.2f}"/>')
    for q in G.get('문') or []:   # 문짝과 여는 자리
        R = ((q['x2'] - q['x1']) ** 2 + (q['y2'] - q['y1']) ** 2) ** .5; lx, ly = q['cx'] - q['x1'], q['cy'] - q['y1']; L = (lx * lx + ly * ly) ** .5
        if R < 4 or not L: continue
        ex, ey = q['x1'] + lx / L * R, q['y1'] + ly / L * R; cr = (q['x2'] - q['x1']) * ly - (q['y2'] - q['y1']) * lx
        if not (f[0] < ex < f[2] and f[1] < ey < f[3]): continue
        s.append(f'<path d="M{q["x1"]} {q["y1"]}L{ex:.1f} {ey:.1f}A{R:.1f} {R:.1f} 0 0 {0 if cr > 0 else 1} {q["x2"]} {q["y2"]}" fill="none" stroke="#8a8f94" stroke-width="{th:.2f}"/>')
    return '\n'.join(s + ['</svg>'])


def png(svg):
    im = Image.open(io.BytesIO(subprocess.run(['rsvg-convert', '-f', 'png'], input=svg.encode(), capture_output=True, check=True).stdout)).convert('RGBA')
    o = io.BytesIO(); im.quantize(32, method=Image.Quantize.FASTOCTREE).save(o, 'PNG'); return im, o.getvalue()


def grid(p, f, im):
    w, h = f[2] - f[0], f[3] - f[1]; c = max(w, h) / N; nx, ny = round(w / c), round(h / c); S = 4; Z = np.zeros((ny, nx), np.uint8); pit = np.zeros((ny, nx), bool)
    order = sorted(range(len(p['rooms'])), key=lambda i: -p['rooms'][i]['area'])   # 겹치면 작은 방이 위
    for i in order:
        r = p['rooms'][i]
        if len(r['pts']) < 3 or r['area'] <= 0: continue
        d = Image.new('L', (nx * S, ny * S)); ImageDraw.Draw(d).polygon([((x - f[0]) / w * nx * S, (y - f[1]) / h * ny * S) for x, y in r['pts']], fill=1)
        k = np.asarray(d).reshape(ny, S, nx, S).sum((1, 3)); hit = k >= S * S / 2
        if r['kind'] == '피트': pit |= hit; continue
        if not hit.any(): hit = k == k.max()
        Z[hit] = i + 1; pit &= ~hit
    cover = np.asarray(im.getchannel('A').resize((nx, ny), Image.BOX)); wall = cover > 215; raw = np.where(cover > 110, 0, Z)   # 이름표는 번지기 전 자리로 잡는다
    for step in range(3):   # 벽 밑으로 번지게 한다. 첫 칸은 어디로든, 다음 칸부터는 벽이 있는 곳으로만
        O = Z.copy()
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            V = np.zeros_like(Z); V[max(0, dy):ny + min(0, dy), max(0, dx):nx + min(0, dx)] = O[max(0, -dy):ny + min(0, -dy), max(0, -dx):nx + min(0, -dx)]
            fit = (Z == 0) & (V > 0) & ~pit & (wall | (step == 0)); Z[fit] = V[fit]
    flat = Z.ravel(); cut = np.flatnonzero(np.diff(flat)) + 1; st = np.r_[0, cut]; ln = np.diff(np.r_[st, flat.size]); b = bytearray()
    for v, n in zip(flat[st], ln):
        while n > 0: b += bytes((int(v), int(min(n, 255)))); n -= 255
    return {'가': int(nx), '세': int(ny), '값': base64.b64encode(bytes(b)).decode()}, raw


def label(Z, i):
    """이름표 자리: 글 상자가 벽과 다른 방에 걸치지 않고 통째로 들어가는 가장 큰 자리. 두 줄(2:1), 한 줄(4:1), 세로(1:4) 세 가지를 [가운데 가로%, 세로%, 너비칸, 높이칸] 으로"""
    A = Z == i + 1; h, w = A.shape; S = np.pad(A.astype(int).cumsum(0).cumsum(1), ((1, 0), (1, 0))); cy, cx = (v.mean() for v in np.nonzero(A)); out = []
    for p, q in ((2, 1), (4, 1), (1, 4)):
        best = [0, 0, 0, 0]
        for k in range(1, max(h, w)):
            bh, bw = max(1, round(k * q / 2)), max(1, round(k * p / 2))
            if bh > h or bw > w: break
            hit = np.argwhere(S[bh:, bw:] - S[:-bh, bw:] - S[bh:, :-bw] + S[:-bh, :-bw] == bh * bw)
            if not len(hit): break
            y, x = hit[np.argmin((hit[:, 0] + bh / 2 - cy) ** 2 + (hit[:, 1] + bw / 2 - cx) ** 2)]; best = [round((x + bw / 2) / w * 100, 1), round((y + bh / 2) / h * 100, 1), bw, bh]
        out.append(best)
    return out


def one(out, c, i, t):
    p = t['plan']; f = frame(p); im, b = png(walls_svg(p, f)); g, Z = grid(p, f, im); fl = floor_ids(t); R = []
    open(os.path.join(out, f'{c}_{i}.png'), 'wb').write(b)
    for k, r in enumerate(p['rooms']):
        if r['kind'] == '피트' or r['area'] <= 0: continue   # 넓이 0 인 찌꺼기 칸은 보이지 않는다. 번호는 원본 차례 그대로
        o = {'번호': k + 1, '이름': r['name'], '종류': r['kind'], '넓이': r['area']}
        if k in fl: o['마루'] = 1
        if (Z == k + 1).any(): o['표'] = label(Z, k)
        if r.get('붙은방'): o['붙은방'] = r['붙은방']   # 발코니가 어느 방에 붙었는지(방 번호). 원본에 이 값이 생기면 저절로 따라간다
        R.append(o)
    return {'이름': t['이름'], '전용': t['전용'], '평': round(supply(t['이름'], t['전용']) / 3.3058), '등급': t.get('등급') or '정식', '방': R, '격자': g, '그림': [im.width, im.height]}


def main():
    out = os.path.abspath(sys.argv[1]); only = sys.argv[2] if len(sys.argv) > 2 else ''
    if out.startswith(ROOT + os.sep): sys.exit('나올 폴더가 저장소 안입니다. 이 저장소는 공개라 밖에 두십시오.')
    os.makedirs(out, exist_ok=True); A = {x['c']: x for f in glob.glob(os.path.join(ROOT, 'data', 'apt', '[0-9]*.json')) for x in json.load(open(f, encoding='utf-8'))}
    more = {r['단지 번호']: r['도로명 주소'] for r in csv.DictReader(open(sys.argv[3], encoding='utf-8-sig'))} if len(sys.argv) > 3 else {}
    find = []; jobs = []
    for row in J('plans', 'open.json')['목록']:
        x = A.get(row[0], {}); g = x.get('g') or (row[2] or '').partition(' ')[2]
        if only and g != only: continue
        d = J('plans', row[0] + '.json')['평형']; find.append({'c': row[0], '이름': row[1], '시군구': g, '동': row[3] or '', '주소': x.get('a') or more.get(row[0]) or '', '주택형': len(d)}); jobs.append((row[0], d))
    def work(j): json.dump([one(out, j[0], i, t) for i, t in enumerate(j[1])], open(os.path.join(out, j[0] + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    with ThreadPoolExecutor(8) as ex: list(ex.map(work, jobs))
    json.dump(find, open(os.path.join(out, '찾기.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    pn = glob.glob(os.path.join(out, 'A*.png')); print('단지', len(find), '주소 없음', sum(not r['주소'] for r in find), '주택형', len(pn), '그림 평균', round(sum(map(os.path.getsize, pn)) / len(pn) / 1024, 1), '천바이트')


if __name__ == '__main__': main()
