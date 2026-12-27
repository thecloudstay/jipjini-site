# -*- coding: utf-8 -*-
r"""축척 보정을 공개 자료에 넣는 단 하나의 길.
   승인된 보정은 장부(tools/harness/scale_ledger.json: {열쇠: {배수, 원래축척, 믿음, 원래값(있으면)}})에만 있고, 넣는 일은 put() 만 한다.
   한꺼번에 넣기(apply_scale.py)와 날마다 올리기(publish_pc.py)가 모두 put() 을 부른다. 그래서
     · 보정 안 한 도면에는 「보정」을 적지 않는다(1.0 을 적어 다음 적용을 막는 일이 없다)
     · 새 판을 올려도 축척이 장부의 원래 축척과 같으면 같은 보정이 다시 들어간다(올리기 때문에 사라지지 않는다)
     · 새 판의 축척이 달라졌으면 넣지 않고 까닭을 돌려준다(다시 재서 장부를 고쳐야 한다)"""
import json, os
import cv2, numpy as np
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scale_ledger.json')
KINDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'room_kinds.json'), encoding='utf-8'))['종류']
inner = lambda r: r.get('kind') not in ('발코니', '공용', '피트') if not r.get('근거') else KINDS.get(r.get('kind'), {}).get('합', True)      # 「근거」가 적힌 방은 칸을 바로잡은 새 자료라 새 셈법(대피공간·실외기실도 뺌)
SAME = 1e-6      # 원래 축척이 같다고 보는 차이(비율)
SQ = ('바닥', '천장', '전용추정'); LN = ('벽', '걸레받이')      # 옛 변환 22개에만 있는 합계. 벽 = 둘레 x 높이라 길이로 늘린다


def load(f=FILE):
    try: return json.load(open(f, encoding='utf-8'))
    except FileNotFoundError: return {}


def put(t, e):
    """평형 t 에 장부 줄 e 를 넣고 결과 말을 돌려준다: 넣음 | 이미 들어 있음 | 장부에 없음 | 치수선 방식 | 축척이 장부와 다름"""
    if not e: return '장부에 없음'
    p = t['plan']; s = dict(p.get('척도') or {}); k = float(e['배수']); m0 = float(e['원래축척'])
    if '보정' in s: return '이미 들어 있음' if abs(s['보정'] - k) < 1e-9 and abs(s.get('원래축척', 0) / m0 - 1) < SAME else '다른 보정이 들어 있음'
    if s.get('방식') != '면적': return '치수선 방식'
    if abs(p['mmpp'] / m0 - 1) > SAME: return '축척이 장부와 다름'
    q = k ** .5; p['mmpp'] = m0 * q; s.update(보정=k, 원래축척=m0, **({'믿음': '낮음'} if e.get('믿음') == '낮음' else {})); p['척도'] = s
    for r in p['rooms']:
        r['area'] = round(r['area'] * k, 2)
        for n in ('w', 'd'):
            if isinstance(r.get(n), (int, float)): r[n] = round(r[n] * q, 1)      # 도면에 넓이 밑에 함께 적힌다
    for w in p.get('창') or []:
        if isinstance(w.get('w_m'), (int, float)): w['w_m'] = round(w['w_m'] * q, 2)
    S = p['sum']; S['전용합'] = round(sum(r['area'] for r in p['rooms'] if inner(r)), 1)
    for n in SQ + LN:
        if isinstance(S.get(n), (int, float)): S[n] = round(S[n] * (k if n in SQ else q), 1)
    return '넣음'


def numbers(p):
    """보정이 바꾸는 값만 모은 것(걷어낸 뒤 처음과 같은지 견줄 때도 쓴다)"""
    return {'mmpp': p['mmpp'], '방': [[r['area'], r.get('w'), r.get('d')] for r in p['rooms']], '창': [w.get('w_m') for w in p.get('창') or []], '합': {n: p['sum'].get(n) for n in ('전용합',) + SQ + LN}}


def lift(t, e=None):
    """넣은 보정만 걷어낸다. 그 사이 다른 까닭으로 고친 이름·벽·창·문은 그대로 남는다. 넓이는 원래 축척으로 다시 잰다"""
    p = t['plan']; s = dict(p.get('척도') or {})
    if '보정' not in s: return '보정 없음'
    k = float(s.pop('보정')); m0 = float(s.pop('원래축척')); s.pop('믿음', None); q = k ** .5; p['척도'] = s; p['mmpp'] = m0
    old = (e or {}).get('원래값'); same = old and len(old['방']) == len(p['rooms']) and len(old['창']) == len(p.get('창') or [])
    for i, r in enumerate(p['rooms']):
        if same: r['area'] = old['방'][i][0]
        else: r['area'] = round(abs(cv2.contourArea(np.array(r['pts'], np.float32))) * m0 * m0 / 1e6, 2) if len(r.get('pts') or []) >= 3 else round(r['area'] / k, 2)
        for j, n in ((1, 'w'), (2, 'd')):
            if isinstance(r.get(n), (int, float)): r[n] = old['방'][i][j] if same else round(r[n] / q, 1)
    for i, w in enumerate(p.get('창') or []):
        if isinstance(w.get('w_m'), (int, float)): w['w_m'] = old['창'][i] if same else round(w['w_m'] / q, 2)
    S = p['sum']; S['전용합'] = old['합']['전용합'] if same else round(sum(r['area'] for r in p['rooms'] if inner(r)), 1)
    for n in SQ + LN:
        if isinstance(S.get(n), (int, float)): S[n] = old['합'][n] if same else round(S[n] / (k if n in SQ else q), 1)
    return '걷어냄'
