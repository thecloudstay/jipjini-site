# -*- coding: utf-8 -*-
"""칸 바로잡기(room_fix.py) 결과를 공개 자료에 넣을지 정하고 넣는 한 곳 (2026-12-27 바깥 감사 뒤).
   한꺼번에 넣기(python3 tools/harness/room_apply.py <결과 폴더>)와 날마다 올리기(publish_pc.py)가 같은 기준을 쓴다.
   보류 = 고치기 전 값 그대로 둔다: 세대 밖 칸이 있음(축척을 다시 잡아야 함) · 방·거실·주방·현관·욕실이 없어짐 · 방 개수가 늘어남 · 욕실이 3개 이상으로 늘어남 ·
         방 넓이 합이 전용면적에 견주어 너무 작거나 큼 · 이름 없는 칸이 5㎡ 넘게 남음
   방마다 더한 칸: 근거(글자 / 바닥 무늬 / 기호 / 추정), 경계(「임의」 = 벽 없이 이어진 거실·주방·복도를 갈라 낱개 넓이를 따로 쓰면 안 됨)
   sum 에 더한 값: 마루합(마루를 까는 방 넓이 합), 마루합_추정뺌(근거가 추정인 방을 뺀 합)"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = json.load(open(os.path.join(HERE, 'room_kinds.json'), encoding='utf-8'))['종류']
OUTSIDE = json.load(open(os.path.join(HERE, 'pending_outside.json'), encoding='utf-8'))
LOW, HIGH = 0.74, 1.08      # 새 셈법(대피공간·실외기실·세대 밖·발코니·피트를 뺀 합)의 문턱


def why(code, name, area, old, new):
    """보류하는 까닭 목록. 비었으면 넣는다"""
    n = lambda p, k: sum(1 for r in p['rooms'] if r.get('kind') == k); w = []
    if n(new, '세대 밖') or name in OUTSIDE.get(code, ()): w.append('세대 밖 칸이 있어 축척을 다시 잡아야 함')
    w += [k + '이 없어짐' for k in ('방', '거실', '주방', '현관', '욕실') if n(old, k) and not n(new, k)]
    if n(new, '방') > n(old, '방'): w.append('방 개수가 늘어남')
    if n(new, '욕실') >= 3 and n(new, '욕실') > n(old, '욕실'): w.append('욕실이 3개 이상으로 늘어남')
    base = float(area or 0) * float((new.get('척도') or {}).get('보정') or 1); s = sum(r['area'] for r in new['rooms'] if KINDS.get(r.get('kind'), {}).get('합'))
    if base and s / base < LOW: w.append('방 넓이 합이 작음')
    if base and s / base > HIGH: w.append('방 넓이 합이 큼')
    if sum(r['area'] for r in new['rooms'] if re.fullmatch(r'기타\d*', str(r['name']))) > 5: w.append('이름 없는 칸이 남음')
    return w


def put(plan, rooms, total, cells):
    """도면 자료 하나에 넣는다. 벽·창·문·축척은 건드리지 않는다"""
    plan['rooms'] = rooms; plan['sum'] = total
    if cells is not None and plan.get('그림'): plan['그림']['칸'] = cells


def fresh(k, name, area, plan, img, words):
    """날마다 올리기에서 새 판 하나: 글자를 읽어 둔 그림이고 보류에 안 걸리면 바로잡은 자료로 바꾼다. 결과 말을 돌려준다"""
    if not isinstance(words, list) or img is None: return '글자를 아직 안 읽음'
    import room_fix
    new, _ = room_fix.fix(img, plan, words); w = why(k.split('_', 1)[0], name, area, plan, new)
    if w: return '보류: ' + ', '.join(w)
    put(plan, new['rooms'], new['sum'], new['그림'].get('칸')); return '바로잡음'


def main(src):
    """결과 조각(*.pkl: 열쇠 → {rooms, sum, 칸})을 data/plans 에 넣는다. 한 단지씩 읽고 쓴다"""
    import glob, pickle
    PL = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'data', 'plans'); held = []; done = []; touched = []
    tmp = os.path.join(src, '_단지'); os.makedirs(tmp, exist_ok=True)
    for f in sorted(glob.glob(os.path.join(src, '*.pkl'))):      # 조각을 단지별로 다시 나눈다
        for k, v in pickle.load(open(f, 'rb')).items():
            with open(os.path.join(tmp, k.split('_', 1)[0]), 'ab') as h: pickle.dump((k, v.get('rooms'), v.get('sum'), v.get('칸')), h)
    for c in sorted(os.listdir(tmp)):
        p = os.path.join(PL, c + '.json'); P = json.load(open(p, encoding='utf-8')); T = {t['이름']: t for t in P['평형']}; hit = 0
        with open(os.path.join(tmp, c), 'rb') as h:
            while True:
                try: k, rooms, total, cells = pickle.load(h)
                except EOFError: break
                t = T.get(k.split('_', 1)[1])
                if not t or not rooms: held.append((k, '자료 없음')); continue
                new = dict(t['plan'], rooms=rooms); w = why(c, t['이름'], t.get('전용'), t['plan'], new)
                if w: held.append((k, ' · '.join(w))); continue
                put(t['plan'], rooms, total, cells); hit += 1; done.append(k)
        os.remove(os.path.join(tmp, c))
        if hit: json.dump(P, open(p, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); touched.append(c)
    os.rmdir(tmp); print('넣음', len(done), '보류', len(held), '단지', len(touched)); return done, held, touched


if __name__ == '__main__':
    import sys; main(sys.argv[1])
