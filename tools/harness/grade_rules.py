# -*- coding: utf-8 -*-
"""방 구성이 덜 나뉜 주택형을 「검수 전」으로 두는 규칙 (2026-12-27 바깥 감사). publish_pc.py 가 도면을 올릴 때마다 전체에 다시 적용한다.
   원인: 공개 기준은 원본과 닮은 점수만 보아, 거실 하나로 뭉친 평면이나 방 전체가 욕실로 읽힌 평면도 「정식」으로 열렸다.
   사람이 확인해 정식으로 올릴 때는 그 주택형에 "확인": "날짜" 를 적으면 이 규칙이 건너뛴다.
   2026-12-27 바깥 감사 뒤 더함: 계단실·승강기 앞이 집 안 방으로 들어간 주택형은 pending_outside.json(단지 → 주택형 이름) 목록으로 둔다.
     축척까지 다시 잡아 바로잡은 주택형은 그 목록에서 이름을 지우고 등급도 함께 뗀다.
   2026-12-28 더함: 방 넓이 합이 전용면적과 크게 어긋난 주택형은 pending_area.json(단지 → {주택형 이름: 사유}) 목록으로 둔다. 바로잡으면 위와 같이 이름과 등급을 함께 지운다.
   쓰는 법: python3 tools/harness/grade_rules.py   → data/plans 전체에 적용하고 바뀐 주택형을 찍는다"""
import glob, json, os
PENDING = '검수 전'
OUTSIDE = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pending_outside.json'), encoding='utf-8'))
AREA = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pending_area.json'), encoding='utf-8'))
AREA_WORD = {'축척 다시 잡을 것(작음)': '방 넓이 합이 전용면적에 견줘 작아 축척을 다시 맞추는 중', '방 합 과대': '방 넓이 합이 전용면적보다 많이 커 확인하는 중', '축척 보정 다시 볼 것(기본형인데 확장형 보정)': '기본형 도면에 확장형 축척 보정이 들어 있어 방 넓이를 다시 맞추는 중'}


def why(rooms, area):
    S = [r for r in rooms or [] if r.get('kind') != '피트']; K = {r.get('kind') for r in S}; o = []
    if float(area or 0) > 60 and len(S) <= 3: o.append('전용 60㎡가 넘는데 나뉜 공간이 3개 이하')
    if len(S) <= 3 and not K & {'거실', '방'}: o.append('거실과 방이 나뉘지 않음')
    if any(r.get('kind') == '욕실' and (r.get('area') or 0) > 12 for r in S): o.append('12㎡가 넘는 욕실이 있음')
    return o


def mark(P, code=None):
    """단지 자료 하나에 적용. 새로 「검수 전」이 된 주택형 이름을 돌려준다"""
    new = []
    for t in P.get('평형') or []:
        if t.get('등급') or t.get('확인'): continue
        w = why(t['plan'].get('rooms'), t.get('전용'))
        if t['이름'] in OUTSIDE.get(code, ()): w.append('계단실·승강기 앞이 집 안 공간에 들어 있어 넓이를 다시 맞추는 중')
        if t['이름'] in AREA.get(code, {}): w.append(AREA_WORD[AREA[code][t['이름']]])
        if w: t.update(등급=PENDING, 등급사유='방 구성 확인 필요: ' + ', '.join(w)); new.append(t['이름'])
    return new


def sweep(PL):
    out = []
    for f in sorted(glob.glob(os.path.join(PL, 'A*.json'))):
        P = json.load(open(f, encoding='utf-8')); n = mark(P, os.path.basename(f)[:-5])
        if n: json.dump(P, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); out += [os.path.basename(f)[:-5] + ' ' + x for x in n]
    return out


if __name__ == '__main__':
    R = sweep(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'plans')); print(len(R), '개'); print('\n'.join(R))
