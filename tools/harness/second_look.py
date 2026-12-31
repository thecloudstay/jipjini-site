# -*- coding: utf-8 -*-
r"""규칙에 막힌 평형을 한 번 더 본다 (2026-12-29). 옛 방 칸으로 막힌 것을, 칸을 먼저 바로잡고(room_fix) 규칙을 다시 잰 뒤 원본과 대조해 연다.
   차례: 칸 바로잡기 → 보류(room_apply.why) → 규칙(plan_check.rules) → 정확한 규칙으로 다시 거름(clear) → 원본 바닥색·방 이름 대조 → 칸 갈림(torn)
   plan_check.py 를 고치면 판 지문이 바뀌어 모든 도면을 다시 변환해야 하므로, 정확히 고친 규칙은 여기 둔다. 다음 판을 바꿀 때 plan_check.py 로 옮긴다.
   look(...) → (등급, 새 도면, 막는 까닭, 남은 점검)   등급: '' 정식 · '검수 전' · None 막힘"""
import copy, json, os, re
import cv2, numpy as np
import kitchen_cause, plan_check, room_apply, room_fix, room_text, window_cause as wc
VER = '2'      # 판정이 달라지게 고치면 올린다(안 올리면 저장된 옛 판정을 쓴다)
SAFETY = ('R1', 'R5', 'R10', 'R11', 'R16'); BLOCK = ('R16', 'R17', 'R18', 'R8')
KIN = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'room_kinds.json'), encoding='utf-8'))['종류']
STORE = re.compile('창고|수납')
FLOOR = re.compile(r'^[12]층$|복층|상층|하층|다락')
ok = lambda r: len(r.get('pts') or []) >= 3
fl = lambda r: np.array(r['pts'], np.float32).reshape(-1, 1, 2)
ar = lambda r, mm: abs(cv2.contourArea(np.array(r['pts'], np.float32))) * mm * mm / 1e6


def stamp(v): return '%s·%s·%s·%s·%s' % (VER, v.get('판'), room_fix.VER, wc.VER, kitchen_cause.VER)
def blocking(chk): return sorted({x[0] for x in chk if x and (x[0] in SAFETY or x[0] in BLOCK)})


def old_kinds(p):
    """규칙(plan_check)은 옛 종류만 안다. 바꾼 사본을 주고 원래 종류는 「새종류」에 둔다"""
    q = copy.deepcopy(p)
    for r in q['rooms']: r['새종류'] = r.get('kind'); r['kind'] = KIN.get(r.get('kind'), {}).get('옛종류', r.get('kind'))
    return q


def outside_of(q):
    mm, H, W = q['mmpp'], q['H'], q['W']; m = cv2.dilate(plan_check._struct(q['그림'], mm, H, W), np.ones((3, 3), np.uint8))
    ff = m * 255; cv2.floodFill(ff, np.zeros((H + 2, W + 2), np.uint8), (0, 0), 128); return ff == 128


def r5_bad(q, im):
    """문 안전: 문 양쪽 300·400·500·600mm 네 점 가운데 하나라도 방 안이면 그쪽은 안이다. 한쪽만 바깥인 문은 현관 칸이 0.9m 안에 있어야 한다(옛 규칙은 600mm 한 점의 칸 종류만 봄)"""
    G, mm, H, W = q['그림'], q['mmpp'], q['H'], q['W']; R = [r for r in q['rooms'] if ok(r)]; out = outside_of(q); hv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); hall = [r for r in R if r.get('kind') == '현관']; n = 0
    room = lambda x, y: any(cv2.pointPolygonTest(fl(r), (float(x), float(y)), False) > 0 for r in R)
    for d in G['문']:
        L = np.hypot(d['x2'] - d['x1'], d['y2'] - d['y1']) or 1; ux, uy = (d['x2'] - d['x1']) / L, (d['y2'] - d['y1']) / L; mx, my = (d['x1'] + d['x2']) / 2, (d['y1'] + d['y2']) / 2; ins = []
        for sg in (1, -1):
            inn = False
            for f in (300, 400, 500, 600):
                x, y = mx - sg * uy * f / mm, my + sg * ux * f / mm
                if not (0 <= int(x) < W and 0 <= int(y) < H): continue
                if room(x, y): inn = True; break
                if f == 600:
                    b = hv[max(0, int(y) - 3):int(y) + 4, max(0, int(x) - 3):int(x) + 4].reshape(-1, 3)
                    inn = not out[int(y), int(x)] or bool(((b[:, 2] >= 195) & (b[:, 2] <= 238) & (b[:, 1] < 20)).mean() > .8)      # 회색으로 칠한 칸(실외기실)은 바깥이 아니다
            ins.append(inn)
        near = min([-cv2.pointPolygonTest(fl(r), (float(mx), float(my)), True) for r in hall] or [1e9]) * mm
        if (not ins[0] and not ins[1] and near > 400) or (ins[0] != ins[1] and near > 900): n += 1
    return n


def floor_share(C, r, H, W):
    m = cv2.fillPoly(np.zeros((H, W), np.uint8), [np.array(r['pts'], np.int32)], 1); e = cv2.erode(m, np.ones((5, 5), np.uint8)); e = e if e.sum() > 30 else m; n = max(1, int(e.sum()))
    return [float((C[e > 0] == c).sum()) / n for c in range(9)]


def r18_bad(q, im, fixed):
    """둘째 욕실: 칸을 바로잡은 뒤에는 이름을 못 찾은 칸(새종류 기타)만 의심한다. 바로잡지 않은 도면은 원본 바닥이 욕실이 아님이 분명한 칸(마루·방바닥·회색·크림)을 뺀다"""
    mm = q['mmpp']; S = [r for r in q['rooms'] if ok(r) and r.get('kind') == '기타' and 2.0 <= ar(r, mm) <= 6.5]
    if fixed: return any(r.get('새종류') == '기타' for r in S)
    C = wc.floor(im); H, W = q['H'], q['W']
    if not any(floor_share(C, r, H, W)[wc.WOOD] > .3 for r in q['rooms'] if ok(r) and r.get('kind') in ('거실', '주방')): return True      # 흑백 그림은 색으로 가를 수 없다
    return not all(f[wc.WOOD] + f[wc.BEIGE] >= .5 or f[wc.GRAY] >= .6 or f[wc.CREAM] >= .4 for f in (floor_share(C, r, H, W) for r in S))


def r1_bad(q, chk):
    """외벽: 걸린 칸이 모두 피트(설비 통로)뿐이면 집 안이 뚫린 것이 아니다. 그 밖에는 풀지 않는다"""
    return not all(all(r.get('kind') == '피트' for r in q['rooms'] if r.get('name') == x[1]) for x in chk if x[0] == 'R1')


def r10_bad(q, im, chk):
    """현관문: 이름이 창고·수납인 칸은 현관이 아니다. 나머지는 막는다(현관문이 창으로 그려진 도면이 그대로 나가지 않게)"""
    return any(x[0] == 'R10' and not STORE.search(str(x[1])) for x in chk)


def clear(q, im, chk, area, fixed, only=None):
    """막는 규칙 가운데 정확히 다시 재서 풀리는 것을 뺀다 → (남은 막는 규칙, 거실·주방 트임 m). only: 시험 때 이 규칙들만 다시 잰다"""
    B = blocking(chk); op = 0; use = lambda r: r in B and (only is None or r in only)
    if use('R17'):
        w, op = kitchen_cause.look(q, im, area)
        if not w: B.remove('R17')
    if use('R5') and not r5_bad(q, im): B.remove('R5')
    if use('R18') and not r18_bad(q, im, fixed): B.remove('R18')
    if use('R1') and not r1_bad(q, chk): B.remove('R1')
    if use('R10') and not r10_bad(q, im, chk): B.remove('R10')
    return B, op


def two_floors(q, area, words=()):
    """두 층을 한 장에 그린 복층: 원본 글자에 층 표시가 있거나, 거실이 둘이고 전용 150㎡ 이상"""
    if any(FLOOR.search(re.sub(r'\s', '', str(w[0]))) for w in words if w[1] >= .5): return True
    return area >= 150 and sum(1 for r in q['rooms'] if ok(r) and r.get('kind') == '거실') >= 2


def contrast(q, new, im, words, chk, area, kind):
    """원본 대조: 최소 구조 → 바닥색 → 방 이름 글자. 창 없는 방 길(publish_pc.Pending.why)과 같은 셈"""
    w = wc.shape(q, area, kind) or wc.reasons(q, im, [x[1] for x in chk if x[0] == 'R8'], area)
    return w + room_text.check(words, new['rooms'])


def longest(v):
    """가장 길게 이어진 참의 수. 두 칸까지 끊긴 것은 이어진 것으로 본다"""
    best = n = gap = 0
    for x in v:
        if x: n += gap + 1; gap = 0; best = max(best, n)
        elif n and gap < 2: gap += 1
        else: n = gap = 0
    return best


def facing(a, b, S, r):
    """두 칸 사이를 화소 줄마다 가로·세로로 가로질러 본다 → [벽·창·문이 하나도 없이 이어진 줄 수, r 화소 안에서 마주 보는 줄 수]"""
    o = [0, 0]
    for X, Y, Z in ((a, b, S), (a.T, b.T, S.T)):
        best = touch = 0
        for P, Q in ((X, Y), (Y, X)):
            free, near = np.zeros(len(P), bool), np.zeros(len(P), bool)
            for y, x in zip(*np.nonzero(P & ~np.pad(P, ((0, 0), (0, 1)))[:, 1:])):
                hit = np.nonzero(Q[y, x + 1:x + 1 + r])[0]
                if len(hit):
                    near[y] = True
                    if not Z[y, max(0, x - 2):x + 2 + int(hit[0])].any(): free[y] = True
            best = max(best, longest(free)); touch = max(touch, int(near.sum()))
        if best > o[0]: o = [best, touch]
    return o


def torn(new, words):
    """칸 갈림(2026-12-30 외부 감사): 칸막이가 통째로 없는 침실 · 둘로 갈린 욕실 · 원본 글자와 다른 자리의 주방·거실.
       문턱은 감사가 눈으로 확인한 값: 침실-침실 6/6, 침실-거실 8/8, 욕실 5/6 이 정말 틀린 도면이었다.
       글자 자리는 주방 글자가 거실 칸에, 거실 글자가 복도 칸에 있을 때만 본다(거실 글자는 트인 주방 쪽에 적히는 일이 있어 헛걸림이 많다)"""
    mm, H, W = new['mmpp'], new['H'], new['W']; r = int(600 / mm); R = [q for q in new['rooms'] if ok(q)]; o = []; M = {}
    S = cv2.dilate(plan_check._struct(new['그림'], mm, H, W), np.ones((3, 3), np.uint8)) > 0
    def fill(i):
        if i not in M: M[i] = cv2.fillPoly(np.zeros((H, W), np.uint8), [np.array(R[i]['pts'], np.int32)], 1) > 0
        return M[i]
    B = [(min(x) - r, min(y) - r, max(x) + r, max(y) + r) for x, y in (zip(*[p[:2] for p in q['pts']]) for q in R)]
    for i in range(len(R)):
        for j in range(i + 1, len(R)):
            s = {R[i].get('kind'), R[j].get('kind')}
            if s != {'방'} and s != {'욕실'} and not ('방' in s and s & {'거실', '주방', '복도', '현관'}): continue
            if B[i][0] > B[j][2] or B[j][0] > B[i][2] or B[i][1] > B[j][3] or B[j][1] > B[i][3]: continue
            n, t = facing(fill(i), fill(j), S, r); n, t = n * mm / 1000, t * mm / 1000; nm = '%s-%s %.1fm' % (R[i].get('name'), R[j].get('name'), n)
            if s == {'욕실'}:
                if n > .8: o.append('욕실이 둘로 갈림 ' + nm)
            elif s == {'방'}:
                if n > 1.5 and n >= .7 * t: o.append('침실 사이 칸막이 없음 ' + nm)
            elif n > 2.2 and n >= .7 * t or n > 1.8 and n >= .85 * t: o.append('침실 칸막이 없음 ' + nm)
    T = [(re.sub(r'\s', '', str(w[0])), (w[2][0] + w[2][2]) / 2, (w[2][1] + w[2][3]) / 2) for w in words if w[1] >= .5]
    at = lambda x, y: next((q.get('kind') for q in R if cv2.pointPolygonTest(fl(q), (float(x), float(y)), False) >= 0), None)
    for nm, wrong in (('주방', '거실'), ('거실', '복도')):
        K = [at(x, y) for w, x, y in T if nm in w and not re.search('침실|겸|현관', w)]
        if K and nm not in K and wrong in K and any(q.get('kind') == nm for q in R): o.append('%s 글자가 %s 칸에 있음' % (nm, wrong))
    return o


def look(k, v, area, d, im, words, kind):
    if im is None or im.shape[:2] != (d['H'], d['W']): return None, None, ['원본 그림 크기 다름'], []
    if not isinstance(words, list): return None, None, ['글자를 못 읽음'], []
    code, name = k.split('_', 1); d = dict(d, 전용=area); new, _ = room_fix.fix(im, d, words); hold = room_apply.why(code, name, area, d, new)
    if hold: return None, None, ['칸 바로잡기 보류: ' + x for x in hold], []
    q = old_kinds(new); chk = plan_check.rules(im, q); B, op = clear(q, im, chk, area, True)
    if B and not (B == ['R8'] and round(v.get('점수') or 0) >= 90): return None, None, ['규칙 ' + '·'.join(B)], chk
    if two_floors(q, area, words): return None, None, ['두 층을 한 장에 그린 그림'], chk
    w = contrast(q, new, im, words, chk, area, kind) or torn(new, words)
    if w: return None, None, w, chk
    kitchen_cause.loose(new['rooms'], op); return ('검수 전' if B else ''), new, [], chk
