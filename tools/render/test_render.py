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
# 평면도 읽기 → 스케치업: 평면도 색으로 그린 가짜 평면도(그림은 저장소에 두지 않으므로)
if skp:
    import check_set, plan_read, plan_skp
    eq(check_set.check(S)['판정'], '통과', '세대 안팎 검사')
    b = np.full((620, 900, 3), 255, np.uint8); wood, bed, bath, bal, K = (90, 160, 225), (165, 215, 240), (246, 240, 226), (226, 240, 252), (0, 0, 0)      # BGR
    def room(x0, y0, x1, y1, c): cv2.rectangle(b, (x0, y0), (x1-1, y1-1), c, -1)
    def wall(x0, y0, x1, y1): cv2.rectangle(b, (x0, y0), (x1-1, y1-1), K, -1)
    def gap(x0, y0, x1, y1, n):      # 벽을 비우고 문틀·창짝 선
        cv2.rectangle(b, (x0, y0), (x1-1, y1-1), (255,)*3, -1); cv2.rectangle(b, (x0, y0), (x1-1, y1-1), K, 1); h = x1-x0 > y1-y0
        for i in range(1, n): q = (x0+(x1-x0)*i//n) if h else (y0+(y1-y0)*i//n); cv2.line(b, (q, y0) if h else (x0, q), (q, y1-1) if h else (x1-1, q), K, 1)
    def leaf(cx, cy, sx, sy, r_=30): cv2.ellipse(b, (cx, cy), (r_, r_), 0, *{(1, 1): (0, 90), (-1, 1): (90, 180), (-1, -1): (180, 270), (1, -1): (270, 360)}[(sx, sy)], (255,)*3, -1); cv2.ellipse(b, (cx, cy), (r_, r_), 0, *{(1, 1): (0, 90), (-1, 1): (90, 180), (-1, -1): (180, 270), (1, -1): (270, 360)}[(sx, sy)], K, 1); cv2.line(b, (cx, cy), (cx+sx*r_, cy), K, 1); cv2.line(b, (cx, cy), (cx, cy+sy*r_), K, 1)
    room(200, 100, 500, 400, wood); room(508, 100, 700, 300, bed); room(508, 308, 620, 400, bath); room(200, 408, 700, 470, bal); room(100, 200, 192, 300, (255,)*3)
    for q in ((192, 92, 708, 100), (192, 92, 200, 478), (500, 92, 508, 408), (700, 92, 708, 478), (508, 300, 708, 308), (620, 300, 628, 408), (192, 400, 708, 408), (192, 470, 708, 478), (92, 192, 200, 200), (92, 192, 100, 308), (92, 300, 200, 308)): wall(*q)
    for y in range(215, 285, 10):
        for x in range(202, 260, 10): cv2.rectangle(b, (x, y), (x+9, y+9), (222,)*3 if (x//10+y//10) % 2 else (255,)*3, -1)
    for y, x in ((308, 628), (400, 700)): cv2.line(b, (628, 308), (699, 399), K, 1); cv2.line(b, (699, 308), (628, 399), K, 1)      # 막힌 칸 가위표
    gap(192, 230, 200, 262, 1); leaf(191, 262, -1, -1); gap(500, 150, 508, 182, 1); leaf(508, 150, 1, 1); gap(500, 330, 508, 362, 1); leaf(508, 330, 1, 1); gap(250, 400, 430, 408, 2); gap(300, 470, 600, 478, 2)
    # 기구 기호: 조리대 위 가열대(가위표 든 화구 둘)·개수대(배수구와 물받이 줄), 욕실의 변기(물내림 네모)·세면대(배수구 점)
    cv2.rectangle(b, (340, 100), (498, 130), (255,)*3, -1); cv2.rectangle(b, (340, 100), (499, 130), K, 1); t_ = plan_read._burner(11, 11, 0)
    for x in (455, 470): b[106:121, x:x+15] = np.minimum(b[106:121, x:x+15], t_[..., None])
    cv2.rectangle(b, (400, 106), (422, 122), K, 1); cv2.circle(b, (411, 109), 2, K, -1)
    for y in range(107, 122, 3): cv2.line(b, (426, y), (440, y), (90,)*3, 1)
    cv2.rectangle(b, (560, 308), (619, 318), (255,)*3, -1); cv2.line(b, (560, 318), (619, 318), K, 1); cv2.line(b, (560, 308), (560, 318), K, 1); cv2.ellipse(b, (575, 318), (8, 15), 0, 0, 180, (255,)*3, -1); cv2.ellipse(b, (575, 318), (8, 15), 0, 0, 180, K, 1); cv2.line(b, (568, 318), (582, 318), (255,)*3, 1); cv2.rectangle(b, (569, 310), (581, 315), K, 1)
    cv2.circle(b, (604, 326), 9, (255,)*3, -1); cv2.circle(b, (604, 326), 9, K, 1); cv2.circle(b, (604, 321), 2, K, -1)
    P = plan_read.finish(plan_read.read(b, '시험', '60', None, [('8.70', 1., 604., 200., 40., 20., False)])); eq(sorted(r['갈래'] for r in P['방']), ['마루', '발코니', '욕실', '침실', '현관'], '가짜 평면도의 방'); k = P['검사']['개구부']; eq((k.get('현관문'), k.get('방문'), k.get('욕실문'), k.get('분합문'), k.get('창')), (1, 1, 1, 1, 1), '문·창'); eq([z['갈래'] for z in P['칸'] if '가위표' in z['용도']], ['막힌칸'], '가위표 칸'); eq([z['갈래'] for z in P['칸'] if '현관문 바깥' in z['용도']], ['세대밖'], '전실'); assert all(abs(v) < 5 for v in P['검사']['방별오차%'].values()), P['검사']
    J = P['판정']; eq(J['판매 등급'], '배치 시안', '방 넓이 표기로 크기를 잡은 평면도의 등급'); kk = [f['종류'] for f in P['기구']]; eq([kk.count(k) for k in ('가열대', '개수대', '변기', '세면대')], [1, 1, 1, 1], '기구 기호'); assert J['구조 등급'] != '탈락' and J['치수 등급'] == '배치 시안', J; assert any('문 폭 전부' in x for x in P['미확인']), J; assert all('읽은 값' in x and '적용 값' in x for x in P['검사']['문폭_읽은값과_적용값']), P['검사']['문폭_읽은값과_적용값']
    # 구조 검사: 기구가 없거나, 두 층을 한 장에 그린 그림은 탈락. 가는 선으로만 둘린 발코니도 잃지 않음
    TX = [('8.70', 1., 604., 200., 40., 20., False)]; b2 = b.copy(); cv2.rectangle(b2, (401, 107), (497, 129), (255,)*3, -1); J2 = plan_read.finish(plan_read.read(b2, '시험', '60', None, TX))['판정']; assert J2['결과'] == '탈락' and any('개수대와 가열대가 모두 없음' in x for x in J2['구조 탈락 사유']), J2
    J2 = plan_read.finish(plan_read.read(b, '시험', '60', None, TX+[('2F', 1., 60., 40., 20., 14., False)]))['판정']; assert any('복층' in x for x in J2['구조 탈락 사유']), J2
    b2 = b.copy(); cv2.rectangle(b2, (201, 470), (699, 480), (255,)*3, -1); cv2.rectangle(b2, (199, 471), (700, 473), (120,)*3, 1); P2 = plan_read.finish(plan_read.read(b2, '시험', '60', None, TX)); eq(sum(r['갈래'] == '발코니' for r in P2['방']), 1, '가는 선 발코니')
    eq([plan_read.fixword(t) for t in ('닫용', '듯렐', '칭실', '침실', '거실')], ['다용', '드레', '침실', '침실', '거실'], '이름표 바로잡기'); assert J['납품 구조'] in ('구조 확인', '구조 주의') and J['납품 치수'] == '배치 시안', J
    # 등급: 크기 근거가 전용면적 하나면 1986~2011년 준공만 배치 시안. 전용면적 기준은 입주 2000년까지 중심선, 그 뒤 안쪽
    import plan_wall; eq((plan_wall.basis(1999), plan_wall.basis(2000), plan_wall.basis(2001), plan_wall.basis(None)), ('중심선', '중심선', '안쪽', '안쪽'), '전용면적 기준')
    for y_, w_ in ((2005, '배치 시안'), (2018, '제공 불가'), (1980, '제공 불가'), (None, '제공 불가')): J2 = plan_read.finish(plan_read.read(b, '시험', '60', 40., [], y_)); eq(J2['판정']['판매 등급'], w_, f'전용면적만 있는 {y_}년 평면도'); eq({o['폭'] for o in J2['개구부'] if o['종류'] == '욕실문'} <= {800, 750, 700}, True, '욕실문 표준 폭')
    # 등급이 생기기 전의 옛 자료(plans/): 벽 두께 적용이 글 한 줄이어도 안내 글과 치수표가 나옴
    import glob, plan_note
    for f_ in glob.glob(os.path.join(os.path.dirname(os.path.abspath(plan_note.__file__)), 'plans', '*.json')):
        O_ = json.load(open(f_, encoding='utf-8')); assert '등급 없음' in '\n'.join(plan_note.notice(O_)), f_; assert any(r[0] == '벽 두께' for r in plan_note.table(O_, {'개구부': [], '기구': []})), f_
    # 집 밖 턱: 발코니 창 밖에 흰 칸을 두른 그림은 칸을 만들지 않고 창으로. 같은 자리가 회색이면 집 안 수납 칸 그대로
    def ledge_(col_, t_): b2 = b.copy(); cv2.rectangle(b2, (302-t_, 478), (598+t_, 502+t_), K, -1); cv2.rectangle(b2, (302, 480), (598, 502), (col_,)*3, -1); P2 = plan_read.finish(plan_read.read(b2, '시험', '60', None, TX)); return [z['용도'][:2] for z in P2['칸'] if '난간' in z['용도'] or '딸린' in z['용도']], sum(o['종류'] == '창' and '바깥' in o['잇는곳'] for o in P2['개구부']), P2['판정']
    z_ = ledge_(255, 5); eq((z_[0], z_[1]), (['난간'], 1), '발코니 밖 흰 턱은 창'); z_ = ledge_(228, 5); eq((z_[0], z_[1]), (['발코'], 0), '회색 수납 칸은 그대로')
    z_ = ledge_(255, 8); assert z_[2]['판매 등급'] == '제공 불가' and any('가르지 못한' in x for x in z_[2]['탈락']), z_[2]      # 벽이 두꺼워 집 밖에 닿았는지 흐릿하면 제공하지 않음
    # 고객이 잰 길이 하나로 축척: 모형에서 같은 자리를 재면 넣은 값과 같고, 크기 근거가 없던 그림이 배치 시안이 됨. 터무니없는 값은 막음
    Q = plan_read.finish(plan_read.read(b, '시험', '60', 40., [], 2018)); w0 = plan_read.inner(Q, '거실', '폭')[0]; J2 = plan_read.finish(plan_read.read(b, '시험', '60', 40., [], 2018), None, ('거실', '폭', round(w0*1.05))); assert abs(J2['실측']['모형에서_잰값']-w0*1.05) < 8 and J2['판정']['판매 등급'] == '배치 시안', (J2['실측'], J2['판정'])
    J2 = plan_read.finish(plan_read.read(b, '시험', '60', 40., [], 2018), None, ('거실', '폭', round(w0*1.6))); assert J2['판정']['판매 등급'] == '제공 불가' and any('다시 재야' in x for x in J2['판정']['탈락']), J2['판정']
    # 보이는 치수 숫자를 다 쓰지 못하면 제공 불가. 쉼표 숫자와 붙은 숫자도 읽음
    J2 = plan_read.finish(plan_read.read(b, '시험', '60', None, TX+[('3000', 1., 350., 60., 40., 20., False)])); assert J2['판정']['판매 등급'] == '제공 불가' and J2['치수숫자']['원본에_보임'] == 1, (J2['판정'], J2['치수숫자'])
    import plan_note, re; N_ = '\n'.join(plan_note.notice(P)); assert N_.startswith(plan_note.HEAD) and not re.search('None|화소|가위표|이어진 문 없음|눈금|미확인', N_), N_
    # 주방에서 미닫이로만 닿는 회색 칸: 기호가 창과 같아도 드나드는 길이라 문. 바깥벽 미닫이는 그대로 창
    b2 = b.copy(); cv2.rectangle(b2, (630, 310), (699, 399), (228,)*3, -1); cv2.rectangle(b2, (508, 300), (700, 307), K, -1); cv2.rectangle(b2, (600, 300), (660, 307), K, -1); X2 = (640, 300, 690, 308); cv2.rectangle(b2, (X2[0], X2[1]), (X2[2]-1, X2[3]-1), (255,)*3, -1); cv2.rectangle(b2, (X2[0], X2[1]), (X2[2]-1, X2[3]-1), K, 1); cv2.line(b2, (665, 300), (665, 307), K, 1)
    P2 = plan_read.finish(plan_read.read(b2, '시험', '60', None, TX)); k2 = [o['종류'] for o in P2['개구부']]; assert '수납문' in k2 and k2.count('창') == 1 and any(z['갈래'] == '세대안' and '수납' in z['용도'] for z in P2['칸']), (k2, P2['칸'])
    # 비스듬한 평면은 대상 아님
    M2 = cv2.getRotationMatrix2D((400, 280), 30, .8); b2 = cv2.warpAffine(b, M2, (900, 620), flags=cv2.INTER_NEAREST, borderValue=(255,)*3); P2 = plan_read.finish(plan_read.read(b2, '시험', '60', 60., None if False else [])); assert '오류' in P2 or P2['판정']['납품 구조'] == '자동 변환 대상 아님', P2['판정']
    # 치수선 맞춤: 구간마다 다른 축척, 다른 줄 일부의 합인 숫자, 같은 두 벽을 다르게 적은 모순
    f, X = plan_read.axis([(1000, 0., 50., False, 5), (3000, 50., 150., False, 5), (2000, 150., 250., False, 5)], False, 25., [0., 50., 150., 250.]); assert all(abs(b-a-N) < 25 for N, a, b, *_ in X), X
    f, X = plan_read.axis([(1500, 0., 60., False, 5), (3800, 60., 212., False, 5), (6050, 212., 454., False, 5), (9850, 0., 454., False, 20)], False, 25., [0., 60., 212., 454.]); assert abs(X[3][2]-X[3][1]-9850) < 60, X
    f, X = plan_read.axis([(2000, 0., 80., False, 5), (2000, 80., 160., False, 5), (4200, 0., 160., False, 20)], False, 25., [0., 80., 160.]); assert X[2][4] and set(X[2][4][:2]) == {4200, 4000}, X
    # 고객 화면용 입체(.glb): 스케치업과 같은 변환을 받아 적은 것. 견본 평면(실측 값이 든 자료)과 넓이가 다른 평면 셋 — 방·문·창·기구 수, 파일 크기, 실측 천장 높이
    import plan_glb
    for f_ in [os.path.join(HERE, '..', '..', 'demo', 'plan-sample.json')]+[os.path.join(HERE, 'plans', n+'.json') for n in ('A44598820_55', 'A42983402_110', 'A10024815_146')]:
        with tempfile.TemporaryDirectory() as d:
            G_ = json.load(open(f_, encoding='utf-8')); g_ = os.path.join(d, 'a.glb'); plan_glb.make(copy.deepcopy(G_), g_, 'PL-261228-101500-AB'); J_, N_g = plan_glb.read(g_); k_ = [n for n, *_ in N_g]; eq(k_.count('표식'), 1, '입체 바닥 글')
            eq(sum(bool(x) for _, x, _ in N_g), len(G_['방']), '입체 방 수'); eq(k_.count('문')+k_.count('창'), len(G_['개구부']), '입체 문·창 수'); eq(k_.count('가구')+k_.count('기구'), len(G_['기구']), '입체 가구·기구 수'); assert os.path.getsize(g_) < 1e6; assert G_['단지'] not in json.dumps(J_, ensure_ascii=False) and 'PL-261228-101500-AB' in J_['asset']['copyright']
            if 'plan-sample' in f_: c_ = sorted(round(float(v[:, 1].max())*1000) for n, x, v in N_g if n == '천장'); eq((c_[0], c_[-1]), (2149, 2299), '방마다 다른 천장 높이')
    try: import openskp
    except ImportError: openskp = None
    if openskp:
        with tempfile.TemporaryDirectory() as d: j = os.path.join(d, 'a.json'); json.dump(P, open(j, 'w', encoding='utf-8'), ensure_ascii=False); eq(plan_skp.main([j, os.path.join(d, 'a.skp')]), 0, '스케치업 컴포넌트·빈집')
print('점검 통과')
