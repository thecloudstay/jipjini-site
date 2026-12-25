# -*- coding: utf-8 -*-
"""스스로 점검(그래픽 카드·블렌더 없이): 세트 파일 꼴, 견적 연결, 검사기, 작업도 연결, 큐원 되돌림 보장."""
import copy, glob, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import cv2, numpy as np, check, draw, finish, run
def eq(a, b, m): assert a == b, f'{m}: {a!r} != {b!r}'
for p in glob.glob(os.path.join(HERE, 'sets', '*.json')):
    S = json.load(open(p, encoding='utf-8')); eq(S['세트'], os.path.basename(p)[:-5], '세트 이름'); assert S['가정'] and S['손으로_읽은_값']
    for w in S['벽']: assert w[0] < w[1] and w[2] < w[3], w
    for o in S['개구부']: assert o['종류'] in ('창', '문') and o['구간'][0] < o['구간'][1] and o['높이'][1] <= S['천장고'], o
    c = S['주방']; k = S['미터_화소']      # 평면도의 주방 넓이(11.64㎡)와 벽 좌표가 맞는지 — 110형 본보기
    if S['세트'] == 'A42983402_110': a = ((520-375)*(305-147)-(520-471.5)*(182-147))*k*k; assert abs(a-11.64) < .25, a
S = json.load(open(os.path.join(HERE, 'sets', 'A42983402_110.json'), encoding='utf-8'))
rows = [{'공종': '바닥공사', '자재': '바닥재 시험 시트 5T', '규격': ''}, {'공종': '도배공사', '자재': '실크벽지 크림화이트', '규격': ''}, {'data': {'공종': '타일공사', '자재': '거실 욕실 벽타일 포세린 300×600', '규격': ''}}, {'공종': '조명공사', '자재': 'LED 매입등', '규격': '근거 — 거실·복도 10 + 주방·식당 6 + 안방 6 + 침실 4 + 침실 4 + 드레스룸 2 = 32개', '수량': 32}]
F = finish.fill(copy.deepcopy(S), rows); eq(F['마감']['바닥']['색상미정'], True, '색 없는 바닥'); eq(F['마감']['벽지']['색상미정'], False, '색 있는 벽지'); eq(F['마감']['욕실벽']['규격'], [.6, .3], '타일 규격'); assert any('방별로 같음' in x for x in F['견적연결']), F['견적연결']
F = finish.fill(copy.deepcopy(S), [dict(rows[3], 수량=30, 규격='거실·복도 8 + 주방·식당 6 = 14개')]); assert any('다름' in x for x in F['견적연결'])
C = json.load(open(os.path.join(HERE, 'draw_config.json'), encoding='utf-8')); w = draw.graph(C, '주방', draw.prompt(S, '주방'), 'a', 'b', lambda p: p)
for n in w.values():
    for v in n['inputs'].values(): assert not isinstance(v, list) or v[0] in w, n
with tempfile.TemporaryDirectory() as d:      # 검사기: 제자리 통과 · 밀리면 탈락 · 뒤집으면 탈락
    g = np.full((864, 1152, 3), 230, np.uint8); P = [(300, 250), (520, 250), (300, 600), (520, 600)]; cv2.rectangle(g, P[0], P[3], (90, 90, 90), 6); cv2.rectangle(g, (760, 420), (980, 700), (150, 120, 90), -1); cv2.imencode('.png', g)[1].tofile(os.path.join(d, '방_빛계산_블렌더.png'))
    json.dump({'화면': [1152, 864], '방': {'방': [{'종류': '창', '이름': '창', '점': [[*p, True] for p in P]}]}}, open(os.path.join(d, '기준점.json'), 'w', encoding='utf-8')); q = os.path.join(d, 'q.png')
    for im, want in ((g, '통과'), (np.roll(g, -40, 1), '탈락'), (g[:, ::-1], '탈락')): cv2.imencode('.png', im)[1].tofile(q); eq(check.check(d, '방', q)['판정'], want, '검사기')
    cv2.imencode('.png', np.roll(g, -40, 1))[1].tofile(q); eq(check.check(d, '방', q)['평균어긋남'], 40.0, '밀림 화소')
    # 큐원 되돌림: 그림 단계가 터져도 되돌림이 불리는지
    calls = []; b = os.path.join(d, 'bl'); open(b, 'w').close(); o = os.path.join(d, 'o'); os.makedirs(o); real = run.subprocess.run
    class Done: returncode = 0; stdout = b''
    def fake(cmd, **k):
        if cmd[0] == b:
            for r in ('거실', '주방', '욕실'): cv2.imencode('.png', g)[1].tofile(os.path.join(o, r+'_빛계산_블렌더.png'))
            json.dump({'화면': [1152, 864], '방': {}}, open(os.path.join(o, '기준점.json'), 'w'))
        return Done()
    run.subprocess.run = fake; run.subprocess.Popen = lambda *a, **k: None; run.busy = lambda: None; run.restore = lambda: calls.append(1) or True; run.MARK = os.path.join(d, 'mark.json'); draw.draw = lambda *a, **k: 1/0
    eq(run.main(['A42983402_110', '--출력', o, '--블렌더', b]), 1, '그림 오류 때 끝난 번호'); eq(len(calls), 1, '되돌림'); run.busy = lambda: '바쁨'; eq(run.main(['A42983402_110', '--출력', o, '--블렌더', b]), 3, '미룸'); eq(len(calls), 1, '미룰 때는 안 건드림'); run.subprocess.run = real
try: import shapely, skp      # 스케치업 벽 합치기: 겉면이 모두 바깥을 보고 부피가 맞는지(구멍 뚫린 벽 포함)
except ImportError: skp = None
if skp:
    def vol(fs):
        t = 0
        for o, hs in fs:
            nrm = lambda r: np.sum([np.cross(a, b) for a, b in zip(r, r[1:]+r[:1])], 0); n = nrm(o); t += np.dot(o[0], n)/6 - sum(np.dot(h[0], nrm(h)*np.sign(np.dot(nrm(h), n)))/6 for h in hs)
        return round(float(t), 6)
    eq(vol(skp.union([[0, 0, 0, 1, 2, 3]])), 6.0, '상자 부피'); eq(vol(skp.union([[0, 0, 0, 1, .1, 2], [2, 0, 0, 3, .1, 2], [1, 0, 1.5, 2, .1, 2], [1, 0, 0, 2, .1, .5]])), .5, '창 뚫린 벽 부피'); eq(len(skp.union([[0, 0, 0, 1, 1, 1], [1, 0, 0, 2, 1, 1]])), 6, '이어 붙인 벽은 면 여섯')
print('점검 통과')
