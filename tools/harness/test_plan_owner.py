# -*- coding: utf-8 -*-
"""python3 tools/harness/test_plan_owner.py — 12-28 전수조사에서 나온 실제 사례"""
import plan_owner as po
NO = {'세븐빌': '22916', '우리빌': '13840', '임대': '846', '분양': '846', '주인': '10001', '낙원': '11828', '상봉': '125971', '골든': '15219', '은하': '13968'}
Y, N = (lambda c: '있음'), (lambda c: '없는 넓이')
P = 'https://x/photoinfra_1.jpg'
T = [
    ('주소 번호가 다르면 막음', po.why('세븐빌', '105A', 'https://x/411_12864_1_109A_1.jpg', {'세븐빌'}, NO, Y, {}), True),
    ('주소 번호가 맞으면 같이 써도 통과', po.why('주인', '34', 'https://x/111_10001_3_66.jpg', {'주인', '낙원'}, NO, Y, {}), False),
    ('다른 번호와 같은 그림·넓이로 못 가림', po.why('세븐빌', '79', P, {'세븐빌', '우리빌'}, NO, Y, {}), True),
    ('상대에 없는 넓이면 주인', po.why('우리빌', '79', P, {'세븐빌', '우리빌'}, NO, lambda c: '없는 넓이' if c == '세븐빌' else '있음', {}), False),
    ('상대가 보류면 통과', po.why('골든', '80', P, {'골든', '은하'}, NO, Y, {'은하': {'평형': ['80']}}), False),
    ('상대의 다른 평형만 보류면 막음', po.why('골든', '80', P, {'골든', '은하'}, NO, Y, {'은하': {'평형': ['107']}}), True),
    ('번호를 같이 쓰는 임대·분양은 여기서 막지 않음', po.why('임대', '79', P, {'임대', '분양'}, NO, Y, {}), False),
    ('섞인 단지의 없는 넓이는 혼자 써도 막음', po.why('상봉', '95A', P, {'상봉'}, NO, N, {'상봉': {'평형': ['85B']}}), True),
    ('섞임이 확인 안 된 단지는 넓이만으로 막지 않음', po.why('상봉', '95A', P, {'상봉'}, NO, N, {}), False),
    ('번호를 모르면 막지 않음', po.why('x', '1', 'https://x/411_1_1_1.jpg', {'x', 'y'}, {}, Y, {}), False),
]
T += [('원룸 단지의 59㎡', po.too_big([[249, 0, 0, 0], 249, 249 * 14.9], 57.63), True), ('임대 단지의 84㎡', po.too_big([[2034, 0, 0, 0], 2034, 2034 * 32.8], 84.88), True),
      ('여러 넓이가 섞인 단지는 판단 안 함', po.too_big([[383, 463, 154, 28], 1028, 1028 * 75], 134), False), ('평균과 비슷하면 통과', po.too_big([[495, 0, 0, 0], 495, 495 * 44.3], 59.9), False)]
import json, os, tempfile
d = tempfile.mkdtemp()
for c in 'XYZ': json.dump({'평형': [{'이름': '1'}, {'이름': '2'}]}, open(os.path.join(d, c + '.json'), 'w'))
g = po.sweep(d, {'X': {}, 'Y': {'평형': ['1']}})
T.append(('보류된 평형만 내림', g == ['X_1', 'X_2', 'Y_1'] and sorted(os.listdir(d)) == ['Y.json', 'Z.json'], True))
bad = [n for n, got, want in T if bool(got) != want]
print('통과 %d/%d' % (len(T) - len(bad), len(T)), bad or '')
raise SystemExit(bool(bad))
