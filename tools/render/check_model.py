# -*- coding: utf-8 -*-
"""내보낸 입체 모형 검사: 크기가 평면도와 같은지, 재질 그림이 함께 있는지, 스케치업이 읽는 단위·위쪽 축인지.  python check_model.py <폴더> <세트.json>"""
import json, os, re, struct, sys, urllib.parse, xml.etree.ElementTree as E
d, s = sys.argv[1:3]; S = json.load(open(s, encoding='utf-8')); K = S['미터_화소']; X = [v for w in S['벽'] for v in w[:2]]; Y = [v for w in S['벽'] for v in w[2:]]; want = ((max(X)-min(X))*K, (max(Y)-min(Y))*K, S['천장고']); near = lambda a, b, t=.15: abs(a-b) <= t
b = open(os.path.join(d, '집전체.glb'), 'rb').read(); assert b[:4] == b'glTF'; j = json.loads(b[20:20+struct.unpack('<I', b[12:16])[0]]); names = [n['name'] for n in j['nodes']]; assert '천장' not in names and '벽지' in names, names
box = {n['name']: [j['accessors'][p['attributes']['POSITION']] for p in j['meshes'][n['mesh']]['primitives']] for n in j['nodes'] if 'mesh' in n}['벽지']; lo = [min(a['min'][i] for a in box) for i in range(3)]; hi = [max(a['max'][i] for a in box) for i in range(3)]; got = (hi[0]-lo[0], hi[2]-lo[2], hi[1]-lo[1]); assert all(near(a, c) for a, c in zip(got, want)), (got, want)
print('[모형] 웹용 .glb', f'{len(b)/1e6:.1f}메가', '벽 크기(m)', [round(v, 2) for v in got], '재질', len(j['materials']), '재질 그림', len(j.get('images', [])))
p = os.path.join(d, '집전체.dae'); r = E.parse(p).getroot(); q = {'c': r.tag[1:].split('}')[0]}; unit = float(r.find('.//c:unit', q).get('meter')); up = r.find('.//c:up_axis', q).text; assert unit == 1 and up == 'Z_UP', (unit, up)
im = [urllib.parse.unquote(e.text).replace('file://', '') for e in r.findall('.//c:image/c:init_from', q)]; bad = [i for i in im if not os.path.exists(os.path.join(d, i))]; assert im and not bad, ('재질 그림 없음', bad)
g = {n.get('name') for n in r.findall('.//c:visual_scene/c:node', q)}; assert {'벽지', '천장', '바닥'} <= g, g; print('[모형] 스케치업용 .dae', f'{os.path.getsize(p)/1e6:.1f}메가', '덩어리', len(g), '재질 그림', im)
