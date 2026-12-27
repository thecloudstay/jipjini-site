# -*- coding: utf-8 -*-
"""평면도 그림 한 장 → 평면.json (세대 경계·방·벽·창·문·고정 기구). 사람 손 없이. 처리 장치만.
  python plan_read.py <평면도 그림> <평면.json> [--단지 이름] [--평형 110] [--전용 84.82] [--겹침 확인.png]
평면도 그림의 색 규칙(집지니가 5만 장 분류로 확인): 마루색=거실·주방, 베이지=침실·드레스룸, 하늘색=욕실, 크림 격자=발코니, 바둑판=현관, 회색=수납·설비, 가위표=설비 통로, 흰색=전실·계단실.
원칙: ① 세대 안 = 색 있는 바닥으로 이어진 곳(현관문 안쪽). 전실·복도·승강기·계단실·가위표 칸은 방으로 세지 않음 ② 벽 자리는 그림의 검은 화소, 벽 두께는 표기 넓이에서 역산(근거가 없으면 그림 선 굵기로 두고 「미확인」) ③ 그림에 없는 것은 지어내지 않고 「미확인」·「없음」에 적음
좌표: 그림 화소(오른쪽 +x, 아래 +y). 축척은 치수선 구간마다 숫자에 맞춤(없으면 방 넓이 글자 → 전용면적).
"""
import json, math, os, re, sys
import cv2, numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plan_wall
KIND = {1: '마루', 2: '침실', 3: '발코니', 4: '욕실', 5: '현관'}; TILE = {'발코니', '욕실', '현관'}
el = lambda a, b=None: np.ones((a, b or a), np.uint8)
def cc(m, c=4): return cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=c)
def fill(m):
    g = np.zeros(m.shape, np.uint8); cs = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]; cv2.drawContours(g, cs, -1, 1, -1); return g > 0
# ── 색
def colours(b):
    q = cv2.cvtColor(b, cv2.COLOR_BGR2HSV).astype(int); h, s, v = q[..., 0], q[..., 1], q[..., 2]; c = np.zeros(v.shape, np.uint8)
    c[(s > 25) & (s <= 112) & (h >= 14) & (h <= 34) & (v > 140)] = 2; c[(s > 85) & (h >= 7) & (h <= 24) & (v > 110)] = np.where(((s > 112) | (h < 16))[(s > 85) & (h >= 7) & (h <= 24) & (v > 110)], 1, 2)
    c[(s <= 32) & (s >= 7) & (h <= 26) & (v > 232)] = 3; c[(s >= 8) & (s < 70) & (h >= 82) & (h <= 118) & (v > 215)] = 4; c[(s < 8) & (v >= 200) & (v < 243)] = 7; c[(s < 8) & (v >= 243)] = 8; return c, h, s, v
def walls(b, h, s, v):
    green = (h > 35) & (h < 90) & (s > 170) & (v < 160) & (v > 50); g = cv2.morphologyEx(green.astype(np.uint8), cv2.MORPH_OPEN, el(9)) > 0; core = cv2.morphologyEx(((v < 90) & ~green).astype(np.uint8), cv2.MORPH_OPEN, el(4)) > 0
    mid = cv2.morphologyEx((((v < 60) | (v < 178) & (s < 45) | (v < 135) & (s < 150)) & ~green).astype(np.uint8), cv2.MORPH_OPEN, el(4)) > 0      # 물자국이 지나가 회색으로 뜬 벽
    shade = cv2.morphologyEx(((v >= 90) & (v < 165) & (s < 14)).astype(np.uint8), cv2.MORPH_OPEN, el(6)) > 0      # 새 양식의 회색 음영 벽
    n, l, st, _ = cc(core, 8); keep = np.zeros(n, bool)
    for i in range(1, n): x, y, w, hh, a = st[i]; keep[i] = max(w, hh) >= 14 and a >= 60
    w = keep[l]; n, l, st, _ = cc(mid, 8); hit = np.unique(l[cv2.dilate(w.astype(np.uint8), el(3)) > 0]); hit2 = set(np.unique(l[cv2.dilate(w.astype(np.uint8), el(11)) > 0])); ok = np.zeros(n, bool); ok[hit] = True
    blk = np.bincount(l.ravel(), weights=(v < 60).ravel(), minlength=n)
    for i in range(1, n): ok[i] |= blk[i] >= .2*st[i][4] and (max(st[i][2], st[i][3]) >= 20 and st[i][4] >= 100 or i in hit2 and max(st[i][2], st[i][3]) >= 10 and st[i][4] >= 40)      # 창·문 사이에 홀로 선 벽 토막
    ok[0] = False; core_ = w.copy(); w |= ok[l]; t0 = thick(core_); fat = cv2.morphologyEx(w.astype(np.uint8), cv2.MORPH_OPEN, el(int(round(t0*1.55)))) > 0; near_sh = cv2.dilate(shade.astype(np.uint8), el(9)) > 0; grey_ = cv2.morphologyEx(((v < 128) & (s < 22) & ~green).astype(np.uint8), cv2.MORPH_OPEN, el(5)) > 0; w &= ~(fat & ~core_ & ~near_sh & ~grey_) | core_      # 벽 옆 조리대에 물자국이 겹쳐 회색이 된 곳은 벽이 아님
    add = w & ~core_ & ~near_sh & ~grey_; na, la, za, _ = cc(add)
    for i in range(1, na):      # 벽에 길게 붙은 얇은 띠: 그 벽의 위아래(좌우) 두께보다 불룩하면 벽이 아님
        x, y, ww, hh, a = za[i]
        if min(ww, hh) > 7 or max(ww, hh) < 10: continue
        C, x, y, ww, hh = (core_, x, y, ww, hh) if hh >= ww else (core_.T, y, x, hh, ww); T_ = lambda r: next((q-p for p, q in runs(C[r]) if p <= x+ww+1 and q >= x-1), 0) if 0 <= r < C.shape[0] else 0; out_ = [t for t in [T_(r) for r in (y-8, y-6, y-4, y+hh+3, y+hh+5, y+hh+7)] if t]; in_ = [t for t in [T_(r) for r in range(y+1, y+hh-1, 3)] if t]
        if out_ and in_ and np.median(in_) >= np.median(out_)-1 and ww >= 2: w[la == i] = False      # 벽이 이미 제 두께로 온전한데 옆에 덧붙은 것만
    n, l, st, _ = cc(grey_, 8); ok = np.zeros(n, bool); ok[np.unique(l[cv2.dilate(w.astype(np.uint8), el(3)) > 0])] = True; ok[0] = False; w |= ok[l]      # 벽과 이어진 진회색 띠(음영 외벽)
    sh = np.zeros_like(w); n, l, st, _ = cc(shade, 8)
    for i in range(1, n):
        m = l == i
        if st[i][4] >= 60 and max(st[i][2], st[i][3]) >= 20 and (cv2.dilate(m.astype(np.uint8), el(5)) > 0)[w].any(): sh |= m
    if sh.any(): sh = (cv2.morphologyEx(sh.astype(np.uint8), cv2.MORPH_CLOSE, el(15)) > 0) & (v < 180) & (v >= 60) & (s < 60) | sh      # 음영 띠의 얼룩 구멍
    w |= sh; edge = (v < 128) & ~green & (cv2.dilate(w.astype(np.uint8), el(3)) > 0); return w | edge, g, sh
def runs(r): d = np.diff(np.pad(r.astype(np.int8), 1)); return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))
def thick(w):
    n = []
    for a in (w, w.T):
        d = np.diff(np.pad(a.astype(np.int8), ((0, 0), (1, 1))), axis=1); p, q = np.where(d == 1), np.where(d == -1); n.append(q[1]-p[1])
    n = np.concatenate(n); n = n[(n >= 3) & (n <= 16)]; return float(np.median(n)) if len(n) else 6.
# ── 주방 기호: 어느 평면도든 같은 그림을 배율만 바꿔 씀(가열대 = 가위표 든 화구 둘, 개수대 = 배수구 있는 흰 네모 + 나란한 물받이 줄). 본은 여기서 직접 그림
_TM = {}
def _burner(w, h, sq):
    if (w, h, sq) in _TM: return _TM[w, h, sq]
    k = 8; g = np.full(((h+4)*k, (w+4)*k), 255, np.uint8); cx, cy, rx, ry = (w+4)*k//2, (h+4)*k//2, w*k//2, h*k//2; a = (.35, .95) if sq else (0, .7)
    if sq: cv2.rectangle(g, (cx-rx, cy-ry), (cx+rx, cy+ry), 0, 11); cv2.rectangle(g, (cx-int(rx*.35), cy-int(ry*.35)), (cx+int(rx*.35), cy+int(ry*.35)), 0, k)
    else: cv2.ellipse(g, (cx, cy), (rx, ry), 0, 0, 360, 0, 10)
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)): cv2.line(g, (int(cx+x*rx*a[0]), int(cy+y*ry*a[0])), (int(cx+x*rx*a[1]), int(cy+y*ry*a[1])), 0, 9)
    _TM[w, h, sq] = cv2.resize(g, (w+4, h+4), interpolation=cv2.INTER_AREA); return _TM[w, h, sq]
def hobs(v, s_, m, S, bad=None):
    """가열대 자리 [(x0, y0, x1, y1)]. 같은 크기 화구 둘이 나란히 있어야 함"""
    ys, xs = np.where(m)
    if not len(ys): return []
    y0, x0 = max(0, ys.min()-6), max(0, xs.min()-6); Z = (slice(y0, ys.max()+7), slice(x0, xs.max()+7)); M = cv2.dilate(m[Z].astype(np.uint8), el(5)) > 0; I = np.where(M, v[Z], 255).astype(np.uint8); tot = lambda q: cv2.integral(q.astype(np.float32)); sm = lambda Q, y, x, h, w: Q[y+h, x+w]-Q[y, x+w]-Q[y+h, x]+Q[y, x]; WH, DK = tot((v[Z] > 222) & (s_[Z] < 18) & M), tot((v[Z] < 150) & M); best = []
    for sq, asp in ((0, 1.), (1, 1.), (0, .78), (0, 1.28)):
        for d in range(max(7, int(4.3*S)), int(16*S)+2):
            w, h = int(round(d*asp**.5)), int(round(d/asp**.5)); w4, h4 = w+4, h+4
            if I.shape[0] <= h4+1 or I.shape[1] <= w4+1: continue
            r = cv2.matchTemplate(I, _burner(w, h, sq), cv2.TM_CCOEFF_NORMED); pk = [(y, x) for y, x in np.argwhere((r > .45) & (r == cv2.dilate(r, el(5)))).tolist() if sm(WH, y, x, h4, w4) > .25*w4*h4 and .1*w4*h4 < sm(DK, y, x, h4, w4) < .6*w4*h4]; pk = sorted(pk, key=lambda q: -r[q])[:40]
            for i, a in enumerate(pk):
                for b in pk[i+1:]:
                    dy, dx = abs(a[0]-b[0]), abs(a[1]-b[1])
                    if dy <= 2 and .95*w <= dx <= 1.75*w or dx <= 2 and .95*h <= dy <= 1.75*h: best.append((float(min(r[a], r[b])), (min(a[1], b[1])+x0, min(a[0], b[0])+y0, max(a[1], b[1])+x0+w4, max(a[0], b[0])+y0+h4)))
    out = []
    for _, z in sorted(best, key=lambda z: -z[0]):
        if bad is not None and bad[z[1]:z[3], z[0]:z[2]].mean() > .08: continue      # 현관 바둑판 위 글자
        if not any(min(z[2], o[2]) > max(z[0], o[0]) and min(z[3], o[3]) > max(z[1], o[1]) for o in out): out.append(z)
    return out
def sinks(v, s_, W, m, S, hob):
    n, l, st, _ = cc((s_ < 18) & (v >= 228) & ~W & m); out = []
    for i in range(1, n):
        x, y, w, h, a = [int(z) for z in st[i]]; lo, hi = min(w, h)/S, max(w, h)/S
        if not (8 <= lo and 9 <= hi <= 42 and hi/lo < 2.6 and a > .6*w*h) or any(min(x+w, o[2]) > max(x, o[0]) and min(y+h, o[3]) > max(y, o[1]) for o in hob): continue
        g = (l[y:y+h, x:x+w] == i).astype(np.uint8); c = max(cv2.findContours(g, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea); H = np.zeros_like(g); cv2.drawContours(H, [cv2.convexHull(c)], -1, 1, -1); e = cv2.erode(np.pad(H, 1), el(3))[1:-1, 1:-1] > 0; dk = float((v[y:y+h, x:x+w][e] < 170).mean()) if e.any() else 0
        if H.mean() < .84 or dk < .01 and H.mean() > .97: continue      # 점도 둥근 모서리도 없으면 냉장고 자리 따위
        r = int(1.3*max(w, h)); best = 0
        for z in (v[max(0, y-2):y+h+2, x+w:x+w+r], v[max(0, y-2):y+h+2, max(0, x-r):x], v[y+h:y+h+r, max(0, x-2):x+w+2].T, v[max(0, y-r):y, max(0, x-2):x+w+2].T):
            if min(z.shape) < 8: continue
            for c0 in range(2, z.shape[1]-6, 3):
                pr = z[:, c0:c0+6].max(1).astype(int); rr = [t for t in runs(pr < np.median(np.sort(pr)[-max(3, len(pr)//3):])-18) if t[1]-t[0] <= 3]
                if len(rr) >= 4: gp = np.diff([sum(t)/2 for t in rr]); best = max(best, int(sum(abs(gp-np.median(gp)) <= 1.1)+1) if 1.8 < np.median(gp) < 6*S else 0)
        if best >= 4: out.append((x, y, x+w, y+h))
    return out
# ── 축척
def dims(T, v, lost=None, extra=None, hint=None):
    """치수 글자 → [(밀리, 시작 화소, 끝 화소, 세로?, 치수선 자리)]. 글자는 두 치수선 사이에 놓이기도 하므로 위아래 후보를 모두 모은 뒤 서로 가장 잘 맞는 축척에 가까운 쪽을 고름.
    붙어 읽힌 숫자(4501400 = 450·1400)는 나눈 자리마다 눈금과 맞는지 봄. lost 를 주면 눈금은 있는데 숫자를 못 읽은 구간을 (세로?, 치수선 자리, 시작, 끝)으로 담음"""
    U = []      # (글자 번호, 나눈 방법, 조각 번호, 숫자, 가운데 x, y, 세로?)
    for n_, (t, c, x, y, w, h, up) in enumerate(T):
        t = re.sub(r'^(\d{1,2})\.(\d{3})$', r'\1\2', t); ps_ = [re.sub(r'[, ]', '', z) for z in re.split(r"['’`·|]|(?<=\d{3}) (?=\d{3})", t) if z.strip()]
        if len(ps_) > 1 and all(re.fullmatch(r'\d{3,5}', z) for z in ps_):      # 한 줄에 붙어 읽힌 여러 숫자(350'800'950): 글자 수만큼 나눠 앉힘
            L_ = h if up else w; tot = sum(map(len, ps_))+len(ps_)-1; at_ = 0
            for z, num in enumerate(ps_): f = (at_+len(num)/2)/tot-.5; at_ += len(num)+1; U.append((n_, -len(ps_), z, int(num), x if up else x+f*L_, y-f*L_ if up else y, bool(up), L_*len(num)/tot))
            continue
        k = re.sub(r'[,. ]', '', t)
        if not re.fullmatch(r'\d{3,8}', k) or '.' in t: continue
        if len(k) <= 5: U.append((n_, 0, 0, int(k), x, y, bool(up), h if up else w))
        if len(k) >= 6 or len(k) == 5 and (h if up else w) > 60:
            for q in (3, 4):
                a, b = k[:q], k[q:]
                if len(b) not in (3, 4) or b[0] == '0': continue
                f1, f2 = q/2/len(k)-.5, (q+len(k))/2/len(k)-.5; L_ = h if up else w
                for z, (num, f) in enumerate(((a, f1), (b, f2))): U.append((n_, q, z, int(num), x if up else x+f*L_, y-f*L_ if up else y, bool(up), L_*len(str(num))/len(k)))      # 세로 글자는 아래에서 위로 읽음
    C = []; X_ = []; lines = {}
    for lim in (170, 200):
        dk = v < lim
        for (n_, sp_, pc_, N, x, y, up, tl) in U:
            D = dk.T if up else dk; a, b = (y, x) if up else (x, y); seen = []
            for o in range(4, 24):
                for s in (1, -1):
                    r = int(round(b))+s*o; i = int(round(a)); row = D[r] if 2 <= r < D.shape[0]-2 else None
                    if row is None or not 0 < i < len(row) or not row[max(0, i-3):i+4].all() or any(abs(r-z) <= 2 for z in seen): continue
                    p = q = i
                    while p > 1 and (row[p-1] or row[p-2]): p -= 1
                    while q < len(row)-2 and (row[q+1] or row[q+2]): q += 1
                    if q-p < 18: continue
                    seen.append(r); g = []
                    for j in range(max(1, p-2), min(len(row)-1, q+3)):
                        if D[max(0, r-4):r-1, j].sum()+D[r+2:r+5, j].sum() >= 3 or D[max(0, r-2):r+3, j].all():
                            if g and j-g[-1][-1] <= 2: g[-1].append(j)
                            else: g.append([j])
                    g = [float(np.mean(z)) for z in g]; lo = [z for z in g if z < i-3]; hi = [z for z in g if z > i+3]
                    if lo and hi and min(hi)-max(lo) > 12: C.append(((n_, sp_, pc_), N, max(lo), min(hi), up, r)); lines.setdefault((up, r), (g, s*o))
                    lo2, hi2 = [z for z in lo if z < i-tl*.36], [z for z in hi if z > i+tl*.36]      # 치수선에 닿은 쉼표·글자 획은 눈금이 아님: 글자 너비 밖의 눈금도 후보로
                    if lo2 and hi2 and (max(lo2), min(hi2)) != (max(lo), min(hi)): C.append(((n_, sp_, pc_), N, max(lo2), min(hi2), up, r)); lines[(up, r)] = ([z for z in lines[(up, r)][0] if not i-tl*.36 <= z <= i+tl*.36], s*o)
                    for a_ in sorted(lo)[-6:]:      # 치수선에 붙은 글자 획이 눈금으로 잡히면 한 칸 더 바깥 눈금까지 봄
                        for b_ in sorted(hi)[:6]:
                            if (a_, b_) != (max(lo or [0]), min(hi or [0])) and b_-a_ > 12: X_.append(((n_, sp_, pc_), N, a_, b_, up, r))
    if len({c[0] for c in C}) < (1 if hint else 2): return []
    z = np.array([c[1]/(c[3]-c[2]) for c in C]); wt = [len({c[0] for c, q in zip(C, z) if abs(q/m-1) < .06}) for m in z]; m = hint or float(np.median(z[[i for i, w in enumerate(wt) if w == max(wt)]])); out = {}
    for c, q in zip(C, z):
        if abs(q/m-1) < .25 and (c[0] not in out or abs(q/m-1) < abs(out[c[0]][1]/out[c[0]][0]-1)): out[c[0]] = (m, q, c)
    for c in X_:
        q = c[1]/(c[3]-c[2])
        if abs(q/m-1) < .1 and (c[0] not in out or abs(q/m-1) < abs(out[c[0]][1]/m-1)-.12): out[c[0]] = (m, q, c)
    keep = []
    for n_ in {k[0] for k in out}:      # 붙은 숫자는 두 조각이 모두 눈금과 맞는 나눔만
        W_ = {}
        for k, val in out.items():
            if k[0] == n_: W_.setdefault(k[1], []).append(val)
        c_ = [(max(abs(a[1]/a[0]-1) for a in L_), L_) for sp_, L_ in W_.items() if len(L_) == (1 if sp_ == 0 else 2 if sp_ > 0 else -sp_)]
        if c_: keep += [a[2][1:] for a in min(c_, key=lambda z: z[0])[1]]
    done = {}
    for N, a, b, up, r in keep: done.setdefault(next((q for q in done if q[0] == up and abs(q[1]-r) <= 2), (up, r)), []).append((a, b))
    for key, L_ in done.items():      # 같은 치수선에 눈금만 남은 구간: 그 자리를 잘라 다시 읽음
        g, off = lines[key]; up, r = key
        for a, b in zip(g, g[1:]):
            if b-a < 9 or any(p < b-2 and q > a+2 for p, q in L_): continue
            M_ = v.T if up else v; c0, cy = (a+b)/2, r-off; num = None
            try:
                import plan_ocr
                cr = M_[max(0, int(cy-13)):int(cy+13), max(0, int(c0-24)):int(c0+24)].astype(np.uint8); cr = cv2.flip(cr, 1) if up else cr      # 세로 글자를 눕힘
                t_, pr = plan_ocr.rec(cv2.cvtColor(cv2.resize(cr, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC), cv2.COLOR_GRAY2BGR)); t_ = re.sub(r'\D', '', t_); num = next((int(t_[x:x+n]) for n in (4, 3) for x in range(len(t_)-n+1) if t_[x] != '0' and abs(int(t_[x:x+n])/(b-a)/m-1) < .2), None)
            except Exception: pass
            if num: keep.append((num, a, b, up, r))
            elif lost is not None: lost.append((up, r, a, b, round((b-a)*m)))
    if extra is not None:      # 읽었는데 다른 숫자들과 맞지 않아 쓰지 못한 숫자
        ok_ = {k[0] for k in out}; extra += [(N, x, y, up) for n_, sp_, pc_, N, x, y, up, tl in U if sp_ == 0 and n_ not in ok_ and N >= 300]
    return keep
def scale(T, v):
    lost, ex = [], []; D = dims(T, v, lost, ex)
    if len(D) < 2: return None, None, [], [(int(re.sub(r'[,. ]', '', t[0])), t[2], t[3], bool(t[6])) for t in T if re.fullmatch(r'\d{3,5}|\d{1,2}[,.]\d{3}', t[0]) and int(re.sub(r'[,. ]', '', t[0])) >= 300]
    k = float(np.median([d[0]/(d[2]-d[1]) for d in D])); return k, f'치수 숫자 {len(D)}/{len(D)+len(lost)}개', [round(100*float(np.mean([abs(d[0]/(d[2]-d[1])/k-1) for d in D])), 1), D, lost], ex
def axis(D, up, k, lines):
    """한 방향의 화소 → 밀리 자리(구간마다 곧은 식). 눈금은 가까운 벽의 중심선에 붙이고, 치수 숫자를 모두 가장 잘 만족하는 자리를 최소 제곱으로 구함. 숫자가 없는 구간은 평균 축척"""
    E = [d for d in D if d[3] == up]; k = float(np.median([d[0]/(d[2]-d[1]) for d in E])) if len(E) > 2 else k
    if not E: return lambda p: np.asarray(p, float)*k, []
    G_ = []      # 이웃한 중심선은 하나로
    for l in sorted(lines):
        if G_ and l-G_[-1][-1] <= 2: G_[-1].append(l)
        else: G_.append([l])
    G_ = [float(np.mean(g)) for g in G_]; ch = {}; S = []; RW = []
    for d in E: ch.setdefault(next((q for q in ch if abs(q-d[4]) <= 2), d[4]), []).append(d)
    for L in ch.values():      # 눈금은 벽에서 몇 화소씩 비껴 그려짐 → 치수선 한 줄 전체의 숫자가 가장 고르게 맞는 벽 중심선들을 함께 고름
        tk_ = []
        for p in sorted(q for d in L for q in d[1:3]):
            if not tk_ or p-tk_[-1] > 3: tk_.append(p)
        nr = lambda p: min(range(len(tk_)), key=lambda i: abs(tk_[i]-p)); sg = {(nr(d[1]), nr(d[2])): d[0] for d in L}; cd = [[(l, .08*(l-p)**2) for l in G_ if abs(l-p) <= 7]+([] if any(abs(l-p) <= 6 for l in G_) else [(p, 12.)]) for p in tk_]; best = [[(c, None) for _, c in cd[0]]]
        for i in range(1, len(tk_)):
            N = sg.get((i-1, i)); best.append([min(((best[i-1][a][0]+c+(min(30., (N/k-(q-p))**2) if N else 0), a) for a, (p, _) in enumerate(cd[i-1])), key=lambda z: z[0]) for q, c in cd[i]])
        a = min(range(len(cd[-1])), key=lambda z: best[-1][z][0]); pk = [0]*len(tk_)
        for i in range(len(tk_)-1, -1, -1): pk[i] = cd[i][a][0]; a = best[i][a][1]
        S += [(N, pk[a_], pk[b_]) for (a_, b_), N in sg.items()]; RW += [(tk_[a_], tk_[b_]) for (a_, b_), N in sg.items()]
    def twin(i):      # 이 치수가 든 줄과, 양 끝 눈금이 6화소 안으로 같은 다른 줄: (이 줄의 합, 다른 줄의 합, 화소 길이 차이를 뺀 뒤에도 남는 차이, 양 끝 눈금들)
        best = None
        for a0 in [None, *[j for j in range(len(S)) if abs(RW[j][1]-RW[i][0]) <= 2]]:
            for b0 in [None, *[j for j in range(len(S)) if abs(RW[j][0]-RW[i][1]) <= 2]]:
                own = {i, a0, b0}-{None}; A0, B0 = min(RW[j][0] for j in own), max(RW[j][1] for j in own); t = sum(S[j][0] for j in own); st_ = [(j, S[j][0], (j,)) for j in range(len(S)) if j not in own and abs(RW[j][0]-A0) <= 5.5]
                while st_:
                    j, u, w = st_.pop()
                    if abs(RW[j][1]-B0) <= 5.5: d = (t-u)-k*((B0-A0)-(RW[j][1]-RW[w[0]][0])); best = (t, u, d, (A0, RW[w[0]][0]), (B0, RW[j][1]), len(own)) if best is None or (len(own), -abs(d)) < (best[5], -abs(best[2])) else best; continue
                    if len(w) < 9: st_ += [(q, u+S[q][0], (*w, q)) for q in range(len(S)) if q not in own and q not in w and abs(RW[q][0]-RW[j][1]) <= 2 and RW[q][1] <= B0+5.5]
        return best
    free_ = []
    for i in range(len(S)):      # 숫자가 60밀리 넘게 다른 까닭이 눈금 자리의 화소 차이로 풀리면, 두 눈금은 벽의 서로 다른 면을 가리킴 → 원래 자리로 풀어 줌
        z = twin(i)
        if z and abs(z[0]-z[1]) > 60 and abs(z[2]) < 60: free_ += [q for e in (z[3], z[4]) if abs(e[0]-e[1]) >= 2.5 for q in e]
    S = [(N, *(rw if any(abs(rw-q) <= .6 for q in free_) else x for x, rw in zip((p, q_), RW[i]))) for i, (N, p, q_) in enumerate(S)]
    fix_ = []
    for a, (N, p, q) in enumerate(S):
        cov = sum(z[0] for b, z in enumerate(S) if b != a and z[1] >= p-3 and z[2] <= q+3 and not any(c != b and c != a and y[1] <= z[1]+3 and y[2] >= z[2]-3 and y[2]-y[1] > z[2]-z[1]+6 for c, y in enumerate(S)))
        if abs(cov-N) < 60 or abs((q-p)*k-N) < 250: continue
        seg_ = sorted({z for b, z in enumerate(S) if b != a and z[1] >= p-3 and z[2] <= q+3}, key=lambda z: z[1])
        for u in seg_:      # 이어진 구간들의 합
            t, e = u[0], u[2]
            while abs(t-N) > 12:
                nx = next((z for z in seg_ if abs(z[1]-e) <= 3), None)
                if nx is None or t > N: break
                t += nx[0]; e = nx[2]
            if abs(t-N) <= 12: fix_.append((a, (N, u[1], e))); break
    for a, z in fix_: S[a] = z
    X = []
    for p in sorted(q for s in S for q in s[1:]):
        if not X or p-X[-1][-1] > 2.5: X.append([p])
        else: X[-1].append(p)
    X = [float(np.mean(g)) for g in X]; ix = lambda p: min(range(len(X)), key=lambda i: abs(X[i]-p)); A, b = [], []
    for N, p, q in S: r = np.zeros(len(X)); r[ix(q)] += 1; r[ix(p)] -= 1; A.append(r/10); b.append(N/10)      # 숫자는 10밀리까지 믿음
    for i in range(len(X)-1): r = np.zeros(len(X)); r[i+1], r[i] = 1, -1; g = (X[i+1]-X[i])*k; w = 1500+2.*g if X[i+1]-X[i] > 9 else 30; A.append(r/w); b.append(g/w)
    r = np.zeros(len(X)); r[0] = 1; A.append(r); b.append(X[0]*k); A, b = np.array(A), np.array(b); X_ = np.array(X); Y = X_*k
    for _ in range(25): e = np.abs(A@Y-b); w = np.where(e > 3, 3/np.maximum(e, 1e-9), 1.); w[len(S):] = 1; Y = np.linalg.lstsq(A*w[:, None], b*w, rcond=None)[0]
    for _ in range(6):
        rt = np.diff(Y)/np.maximum(np.diff(X_)*k, 1e-6); bad_ = [i for i in range(len(rt)) if (X_[i+1]-X_[i]) > 4 and not .4 < rt[i] < 2.5]
        if not bad_: break
        for i in bad_: A[len(S)+i] *= 6; b[len(S)+i] *= 6
        for _ in range(25): e = np.abs(A@Y-b); w = np.where(e > 3, 3/np.maximum(e, 1e-9), 1.); w[len(S):] = 1; Y = np.linalg.lstsq(A*w[:, None], b*w, rcond=None)[0]
    f = lambda p: np.where(np.asarray(p, float) < X_[0], Y[0]+(np.asarray(p, float)-X_[0])*k, np.where(np.asarray(p, float) > X_[-1], Y[-1]+(np.asarray(p, float)-X_[-1])*k, np.interp(np.asarray(p, float), X_, Y)))
    def other(i):      # 원본 모순: 같은 두 눈금 사이를 다르게 적었고, 화소 길이 차이로도 설명되지 않을 때만
        z = twin(i); return (z[0], z[1], round(abs(z[2]))) if z and abs(z[2]) > 120 else None
    def without(i):      # 이 숫자를 빼고 나머지만으로 자리를 정했을 때 이 구간의 길이
        A2, b2 = np.delete(A, i, 0), np.delete(b, i); Z = X_*k; n0 = len(S)-1
        for _ in range(25): e = np.abs(A2@Z-b2); w = np.where(e > 3, 3/np.maximum(e, 1e-9), 1.); w[n0:] = 1; Z = np.linalg.lstsq(A2*w[:, None], b2*w, rcond=None)[0]
        N, p, q = S[i]; return float(Z[ix(q)]-Z[ix(p)])
    hw = lambda p: any(abs(l-p) < 5.5 for l in G_)
    return f, [(N, float(f(p)), float(f(q)), round((q-p)*k), other(i), hw(p) and hw(q), without(i), min([l-p for l in G_] or [0.], key=abs)*k, min([l-q for l in G_] or [0.], key=abs)*k) for i, (N, p, q) in enumerate(S)]
# ── 다각형
def poly(m, eps=1.1, up=4):
    """마스크 → 화소 모서리에 맞춘 다각형(구멍 포함). 거의 가로·세로인 변은 곧게"""
    m = np.pad(m.astype(np.uint8), 2); g = cv2.resize(m, None, fx=up, fy=up, interpolation=cv2.INTER_NEAREST); cs, hi = cv2.findContours(g, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE); out = []
    if hi is None: return None
    def ring(c):
        p = cv2.approxPolyDP(c, eps*up, True).reshape(-1, 2).astype(float)
        if len(p) < 3: return None
        n = len(p)
        for _ in range(2):
            for i in range(n):
                a, b = p[i], p[(i+1) % n]; dx, dy = abs(a-b)
                if dx and (dx <= 1.6*up and dy > 3*dx or dx <= 3*up and dy > 14*dx): a[0] = b[0] = (a[0]+b[0])/2
                elif dy and (dy <= 1.6*up and dx > 3*dy or dy <= 3*up and dx > 14*dy): a[1] = b[1] = (a[1]+b[1])/2
        n = len(p); ax = [abs(p[i]-p[(i+1) % n]).min() < .5 and abs(p[i]-p[(i+1) % n]).max() > 9*up for i in range(n)]      # 축에 나란하고 긴 변
        if not any(ax) or n < 6: return p
        s0 = ax.index(True); out_, i = [], 0
        while i < n:
            k = (s0+i) % n
            if ax[k]: out_.append(p[k]); i += 1; continue
            j_ = i
            while j_ < n and not ax[(s0+j_) % n]: j_ += 1
            run = np.array([p[(s0+q) % n] for q in range(i, j_+1)]); d_ = run[-1]-run[0]
            if len(run) >= 6 and min(abs(d_)) > 12*up: run = cv2.approxPolyDP(run.astype(np.float32).reshape(-1, 1, 2), 1.9*up, False).reshape(-1, 2)
            out_ += list(run[:-1]); i = j_
        return np.array(out_, float)
    hole = {}
    for i, c in enumerate(cs):
        if hi[0][i][3] >= 0: hole.setdefault(hi[0][i][3], []).append(c)
    for i, c in enumerate(cs):
        if hi[0][i][3] >= 0: continue
        p = ring(c)
        if p is None: continue
        q = Polygon(p).buffer(0)
        for h_ in hole.get(i, []):
            r = ring(h_)
            if r is not None and len(h_) > 8: q = q.difference(Polygon(r).buffer(0))
        out.append(q)
    q = unary_union(out).buffer(0) if out else None
    if q is None or q.is_empty: return None
    from shapely.affinity import affine_transform
    return affine_transform(q, [1/up, 0, 0, 1/up, -2+.5/up, -2+.5/up])
def rings(g): return [{'밖': [[round(a, 2), round(b, 2)] for a, b in p.exterior.coords[:-1]], '구멍': [[[round(a, 2), round(b, 2)] for a, b in r.coords[:-1]] for r in p.interiors]} for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 1]
def flood(lab, free, n=400):
    """이름표를 막힌 곳을 넘지 않고 한 화소씩 번지게 함"""
    g = lab.astype(np.float32)
    for k in range(n):
        z = (g == 0) & free; d = cv2.dilate(g, el(3) if k % 2 else cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3)))
        if not (d[z] > 0).any(): break
        g[z] = d[z]
    return g.astype(np.int32)
# ── 이름 글자
WORDS = ('침실', '안방', '거실', '주방', '식당', '주방및', '욕실', '화장실', '현관', '발코니', '드레스룸', '드레', '스룸', '레스', '다용도실', '다용', '도실', '파우더룸', '파우', '더룸', '서재', '알파룸', '가족실', '보일러실', '실외기실', '실외', '기실', '창고', '팬트리', '전실', '복도', '테라스', '계단실', '세탁실', '작업실', '취미실', '신발장', '대피소', '화단')
def jamo(t): return [q for ch in t for q in ((ord(ch)-44032)//588, 100+(ord(ch)-44032)%588//28, 200+(ord(ch)-44032)%28) if q != 200]
def fixword(t):      # 「닫용」→다용, 「듯렐」→드레: 자모 하나 차이(글자마다)까지 이름표 낱말로 바로잡음
    if not 2 <= len(t) <= 4 or t in WORDS or not all('가' <= ch <= '힣' for ch in t): return t
    c = [(sum(len(set(jamo(a)) ^ set(jamo(b))) for a, b in zip(t, w)), w) for w in WORDS if len(w) == len(t)]; c = [z for z in c if z[0] <= len(t) and all(len(set(jamo(a)) ^ set(jamo(b))) <= 2 for a, b in zip(t, z[1]))]
    return min(c)[1] if c else t
def moretext(b, T):
    """처음에 놓친 한글 이름표를 다른 배율로 한 번 더 찾음(숫자는 건드리지 않음)"""
    import plan_ocr; out = list(T)
    for t in plan_ocr.read(b, 3):
        if re.search('[가-힣]{2}', t[0]) and not any(abs(t[2]-u[2]) < (t[4]+u[4])/2 and abs(t[3]-u[3]) < (t[5]+u[5])/2 for u in T): out.append(t)
    return out
# ── 읽기
def read(b, name='', py='', area=None, texts=None, year=None):
    import plan_ocr
    c, h, s, v = colours(b); W, green, shade = walls(b, h, s, v); W |= cv2.morphologyEx((((cv2.morphologyEx(W.astype(np.uint8), cv2.MORPH_CLOSE, el(15, 1)) | cv2.morphologyEx(W.astype(np.uint8), cv2.MORPH_CLOSE, el(1, 15))) > 0) & (v < 120) & ~green | W).astype(np.uint8), cv2.MORPH_OPEN, el(3)) > 0;      # 물자국 줄이 가로질러 끊긴 벽(검은 화소가 남은 곳만)
    T = texts if texts is not None else moretext(b, plan_ocr.read(b)); th = thick(W & ~shade); H_, W_ = v.shape; R = {'단지': name, '평형': py, '전용': area, '준공': year, '그림': [W_, H_], '벽두께_화소': round(th, 1), '미확인': [], '없음': []}; un = R['미확인'].append
    free = (s < 15) & (v >= 208) & ~W; n, lab, st, _ = cc(free)      # 무채색 밝은 화소끼리(옅게 번진 문틀 선에서도 갈라짐)
    area_ = st[:, 4]; mode = np.zeros(n, int)
    cnt = np.zeros((n, 9), int); np.add.at(cnt, (lab.ravel(), c.ravel()), 1); mode = cnt.argmax(1); tint = cnt[:, 1]+cnt[:, 2]+cnt[:, 3]+cnt[:, 4]; white = (cnt[:, 8]+cnt[:, 7]*.4+cnt[:, 0]*.5) > .75*np.maximum(area_, 1)
    top = np.zeros(n); np.maximum.at(top, lab.ravel(), np.where(s < 14, v, 0).ravel()); slim = np.minimum(st[:, 2], st[:, 3]) <= 7; white |= slim & (top >= 236) & (tint < .35*np.maximum(area_, 1))      # 얇은 창틀 칸은 가장자리 번짐이 대부분이라 가장 밝은 화소로 봄
    wd = cv2.dilate(W.astype(np.uint8), el(5)) > 0
    # 벽 사이 틈의 납작한 흰 칸 = 창짝·문틀, 문이 쓸고 가는 부채꼴 = 문. 옅게 번진 선에서도 갈라지게 순백 화소만으로 따로 가름
    lim = max(th*1.35, th+2.5); slab, arcs, SW = [], [], []; nw, lw, sw, _ = cc((s < 18) & (v >= 236) & ~W)
    for i in range(1, nw):
        x, y, w, hh, a = sw[i]; t, L = min(w, hh), max(w, hh)
        if 1 <= t <= lim and L >= 6 and L >= 1.6*t and a >= .62*w*hh and L < .6*W_: SW.append(['h' if w >= hh else 'v', x, y, x+w, y+hh, 1]); slab.append((x, y, w, hh)); continue
        if not (14 <= min(w, hh) and max(w, hh) <= .13*max(W_, H_) and abs(w-hh) <= .36*max(w, hh)): continue
        f = a/(w*hh); m = lw[y:y+hh, x:x+w] == i; q = max(2, int(min(w, hh)*.18))
        if not .56 <= f <= .92: continue
        cor = [m[:q, :q].mean(), m[:q, -q:].mean(), m[-q:, -q:].mean(), m[-q:, :q].mean()]; e = int(np.argmin(cor)); rest = [cor[k] for k in range(4) if k != e]
        if cor[e] > .3 or sum(rest)/3 < .6: continue
        yy, xx = np.mgrid[0:hh, 0:w]; ox, oy = [(w, hh), (0, hh), (0, 0), (w, 0)][e]; rr = np.hypot((xx+.5-ox)/w, (yy+.5-oy)/hh)
        if (m == (rr <= 1.0)).mean() >= .86: arcs.append((i, e, (int(x), int(y), int(w), int(hh))))
    if len(arcs) >= 3: m_ = float(np.median([max(a[2][2:]) for a in arcs])); arcs = [a for a in arcs if max(a[2][2:]) < 1.7*m_]      # 문 부채꼴은 한 그림 안에서 크기가 같음. 모서리 욕조 따위를 뺌
    # 납작한 칸을 한 줄로 이어 개구부로. 양 끝이 벽(또는 문틀)에 닿아야 함
    def beside(q):      # 벽이 끊긴 자리에 있어야 개구부. 벽 옆에 나란히 붙은 조각(타일 격자 따위)은 뺌
        k, x0, y0, x1, y1, _ = q; a, b_ = (W[max(0, y0-3):y0, x0:x1].any(0), W[y1:y1+3, x0:x1].any(0)) if k == 'h' else (W[y0:y1, max(0, x0-3):x0].any(1), W[y0:y1, x1:x1+3].any(1)); return max(a.mean() if a.size else 0, b_.mean() if b_.size else 0) > .5
    B = [q for q in SW if not beside(q)]; slab = [(q[1], q[2], q[3]-q[1], q[4]-q[2]) for q in B]; ch = True
    while ch:
        ch = False
        for i in range(len(B)):
            for j in range(i+1, len(B)):
                p, q = B[i], B[j]
                if p[0] != q[0]: continue
                u = [p[0], min(p[1], q[1]), min(p[2], q[2]), max(p[3], q[3]), max(p[4], q[4]), 0]; H1 = p[0] == 'h'; gl = max(p[1], q[1])-min(p[3], q[3]) if H1 else max(p[2], q[2])-min(p[4], q[4]); gt = max(p[2], q[2])-min(p[4], q[4]) if H1 else max(p[1], q[1])-min(p[3], q[3])
                if gl <= 4 and gt <= 3 and (u[4]-u[2] if H1 else u[3]-u[1]) <= th*1.5+1: u[5] = p[5]+q[5] if gt < 0 else max(p[5], q[5]); B[i] = u; del B[j]; ch = True; break      # 나란한 두 줄(이중창)은 창짝 수를 더하지 않음
            if ch: break
    def endwall(o):
        k, x0, y0, x1, y1, _ = o; r = 5
        return (W[max(0, y0-1):y1+1, max(0, x0-r):x0].any(), W[max(0, y0-1):y1+1, x1:x1+r].any()) if k == 'h' else (W[max(0, y0-r):y0, max(0, x0-1):x1+1].any(), W[y1:y1+r, max(0, x0-1):x1+1].any())
    O = [o for o in B if all(endwall(o)) and (o[3]-o[1] if o[0] == 'h' else o[4]-o[2]) >= 14]
    def covered(k, x0, y0, x1, y1): return any(o[0] == k and min(x1, o[3])-max(x0, o[1]) > .4*(x1-x0) and min(y1, o[4])-max(y0, o[2]) > .4*(y1-y0) for o in O)
    t_ = int(round(th)); cutin = []; fills = []
    for i, e, (x, y, w, hh) in arcs:      # 부채꼴은 있는데 문틀이 안 잡힌 자리: 경첩 모서리에 붙은 두 변 바깥이 벽 사이 흰 틈인지
        hc = (e+2) % 4; cand = [('h', x, y-t_-1, x+w, y-1) if hc in (0, 1) else ('h', x, y+hh+1, x+w, y+hh+t_+1), ('v', x-t_-1, y, x-1, y+hh) if hc in (0, 3) else ('v', x+w+1, y, x+w+t_+1, y+hh)]; best = None; solid_ = []; dup = False
        for q in cand:
            k, x0, y0, x1, y1 = q
            if covered(*q):
                if any(o[0] == q[0] and (min(q[3], o[3])-max(q[1], o[1]) > .8*w if q[0] == 'h' else min(q[4], o[4])-max(q[2], o[2]) > .8*hh) for o in O): best = None; dup = True; break
                continue      # 옆 창과 조금 겹칠 뿐이면 다른 변을 봄
            z = v[max(0, y0):y1, max(0, x0):x1]; sz = s[max(0, y0):y1, max(0, x0):x1]
            if not z.size: continue
            f = ((z > 200) & (sz < 20)).mean(); g = [k, x0, y0, x1, y1, 1]; far = {('h', True): W[max(0, y0-4):max(1, y0-1), x0:x1], ('h', False): W[y1+1:y1+4, x0:x1], ('v', True): W[y0:y1, max(0, x0-4):max(1, x0-1)], ('v', False): W[y0:y1, x1+1:x1+4]}[k, (y0 < y) if k == 'h' else (x0 < x)]
            if far.size and far.mean() > .6: continue      # 문짝과 옆 벽 사이의 빈 띠는 벽 틈이 아님
            dkw = W[max(0, y0):y1, max(0, x0):x1].mean()
            if dkw > .5 and f < .45: solid_.append((dkw, g)); continue      # 문은 그렸는데 벽을 끊지 않은 자리
            for _ in range(8):
                L, R_ = endwall(g)
                if L and R_: break
                if not L: g[1 if k == 'h' else 2] -= 1
                if not R_: g[3 if k == 'h' else 4] += 1
            if f > .45 and all(endwall(g)) and (best is None or f > best[0]): best = (f, g)
        if best:
            k, x0, y0, x1, y1, _ = best[1]; g_ = (x1-x0-w) if k == 'h' else (y1-y0-hh)
            if g_ <= 6: O.append(best[1])
            else: fills.append((x0, y0, x1, y1)); cutin.append([k, max(x0, x-3), y0, min(x1, x+w+3), y1, 1] if k == 'h' else [k, x0, max(y0, y-3), x1, min(y1, y+hh+3), 1])      # 문틀 옆 짧은 벽 토막이 옅어 끊긴 자리: 문은 부채꼴 너비만큼, 나머지는 벽
        elif solid_ and not dup: cutin.append(max(solid_, key=lambda z: z[0])[1])
    # 개구부를 벽 두께까지 넓힘(테두리 선 포함)
    block = W.copy(); ops = []
    for k, x0, y0, x1, y1, m in O:
        def grow(lo, hi, A, B_):      # 두께 방향: 양 끝에 닿은 벽 토막의 두께에 맞춤(길게 이어진 옆 벽은 뺌)
            G_ = []
            for line in (A, B_):
                c0 = [q for q in range(max(0, lo-1), min(len(line), hi+1)) if line[q]]
                if not c0: continue
                p_, q_ = c0[0], c0[-1]
                while p_ > 0 and line[p_-1]: p_ -= 1
                while q_ < len(line)-1 and line[q_+1]: q_ += 1
                if q_+1-p_ <= th*1.6: G_.append((p_, q_+1))
            if not G_: return lo-1, hi+1
            a_, b_ = min(q[0] for q in G_), max(q[1] for q in G_); return (min(lo, a_), max(hi, b_)) if b_-a_ <= th*1.8 else (lo-1, hi+1)
        if k == 'h':
            y0, y1 = grow(y0, y1, W[:, max(0, x0-5):x0].any(1), W[:, x1:x1+5].any(1)); f = lambda x: W[y0:y1, x].mean() > .34
            for _ in range(6): x0 -= x0 > 0 and not f(x0-1); x1 += x1 < W_ and not f(x1)
        else:
            x0, x1 = grow(x0, x1, W[max(0, y0-5):y0].any(0), W[y1:y1+5].any(0)); f = lambda y: W[y, x0:x1].mean() > .34
            for _ in range(6): y0 -= y0 > 0 and not f(y0-1); y1 += y1 < H_ and not f(y1)
        e0, e1 = (W[y0:y1, max(0, x0-4):x0], W[y0:y1, x1:x1+4]) if k == 'h' else (W[max(0, y0-4):y0, x0:x1], W[y1:y1+4, x0:x1]); side = (W[max(0, y0-4):y0-1, x0:x1], W[y1+1:y1+4, x0:x1]) if k == 'h' else (W[y0:y1, max(0, x0-4):x0-1], W[y0:y1, x1+1:x1+4])
        if not (e0.size and e1.size and e0.any(1 if k == 'h' else 0).mean() > .3 and e1.any(1 if k == 'h' else 0).mean() > .3) or max(z.mean() if z.size else 0 for z in side) > .6: continue      # 양 끝이 벽 두께로 이어지고 옆이 벽이 아니어야 함
        if (x1-x0 if k == 'h' else y1-y0) > .7*W_ or (y1-y0 if k == 'h' else x1-x0) > th*2.4: continue
        zs = [c[z].ravel() for z in ((slice(max(0, y0-9), max(0, y0-3)), slice(x0, x1)), (slice(y1+3, y1+9), slice(x0, x1)))] if k == 'h' else [c[z].ravel() for z in ((slice(y0, y1), slice(max(0, x0-9), max(0, x0-3))), (slice(y0, y1), slice(x1+3, x1+9)))]
        if not any(min(x1, a[2][0]+a[2][2])-max(x0, a[2][0]) > -4 and min(y1, a[2][1]+a[2][3])-max(y0, a[2][1]) > -4 for a in arcs) and all(z.size and (z == 4).mean() > .25 for z in zs): continue      # 욕실 안 칸막이 틈
        block[y0:y1, x0:x1] = True
        if any(o['벽'] == k and (min(x1, o['자리'][2])-max(x0, o['자리'][0]) > .6*(x1-x0) and min(y1, o['자리'][3])-max(y0, o['자리'][1]) > 0 if k == 'h' else min(y1, o['자리'][3])-max(y0, o['자리'][1]) > .6*(y1-y0) and min(x1, o['자리'][2])-max(x0, o['자리'][0]) > 0) for o in ops): continue      # 같은 자리를 두 번 읽음
        ops.append({'벽': k, '자리': [x0, y0, x1, y1], '창짝': m})
    for x0, y0, x1, y1 in fills: block[y0:y1, x0:x1] = True
    for k, x0, y0, x1, y1, m in cutin:
        block[y0:y1, x0:x1] = True; block[(slice(y0, y1), slice(max(0, x0-5), x1+5)) if k == 'h' else (slice(max(0, y0-5), y1+5), slice(x0, x1))] = True
        if any(o['벽'] == k and min(x1, o['자리'][2])-max(x0, o['자리'][0]) > .4*(x1-x0) and min(y1, o['자리'][3])-max(y0, o['자리'][1]) > .4*(y1-y0) for o in ops): continue
        ops.append({'벽': k, '자리': [int(x0), int(y0), int(x1), int(y1)], '창짝': 1, '틈없음': True})
    asz_ = sorted(max(a[2][2:]) for a in arcs); am = asz_[len(asz_)//2] if asz_ else 0
    for i in range(1, nw):      # 벽을 끊지 않고 벽에 붙여 그린 접이문(반쯤 접힌 문짝): 벽 너머가 회색 칸이고 그 칸에 다른 문이 없을 때만
        x, y, w, hh, a = sw[i]; hz = w >= hh; L, S_ = max(w, hh), min(w, hh)
        if not am or not (.7*am <= L <= 1.7*am and .25*L <= S_ <= .62*L and .4 <= a/(w*hh) <= .85) or any(min(x+w, q[0]+q[2]) > max(x, q[0]) and min(y+hh, q[1]+q[3]) > max(y, q[1]) for q in slab+[z[2] for z in arcs]): continue
        zc = c[max(0, y-5):y+hh+5, max(0, x-5):x+w+5][cv2.dilate((lw[max(0, y-5):y+hh+5, max(0, x-5):x+w+5] == i).astype(np.uint8), el(9)) > 0]
        if np.isin(zc, (1, 2, 3, 5)).sum() < .12*a: continue      # 방바닥 위에 놓인 문짝만(설비 칸 가위표의 삼각형을 뺌)
        t = int(round(th))
        for up_ in (True, False):
            q = (x, y-t-2, x+w, y-1) if hz and up_ else (x, y+hh+1, x+w, y+hh+t+2) if hz else (x-t-2, y, x-1, y+hh) if up_ else (x+w+1, y, x+w+t+2, y+hh); x0, y0, x1, y1 = [max(0, int(z)) for z in q]; far = c[max(0, y0-9):max(0, y0-2), x0:x1] if hz and up_ else c[y1+2:y1+9, x0:x1] if hz else c[y0:y1, max(0, x0-9):max(0, x0-2)] if up_ else c[y0:y1, x1+2:x1+9]; edge = (lw[y, x:x+w] if up_ else lw[y+hh-1, x:x+w]) if hz else (lw[y:y+hh, x] if up_ else lw[y:y+hh, x+w-1])
            if W[y0:y1, x0:x1].size and W[y0:y1, x0:x1].mean() > .7 and far.size and (far == 7).mean() > .6 and (edge == i).mean() > .5 and not any(o['벽'] == ('h' if hz else 'v') and min(x1, o['자리'][2]) > max(x0, o['자리'][0])-2 and min(y1, o['자리'][3]) > max(y0, o['자리'][1])-2 for o in ops):
                ops.append({'벽': 'h' if hz else 'v', '자리': [x0, y0, x1, y1], '창짝': 1, '틈없음': True, '접이문': True}); block[y0:y1, x0:x1] = True; break
    # 벽으로 둘러싸인 곳
    sn, sl, ss, _ = cc(~block); outer = set(np.unique(np.concatenate([sl[0], sl[-1], sl[:, 0], sl[:, -1]])))-{0}
    for o in list(ops):
        x0, y0, x1, y1 = o['자리']; m_ = max(4, int(th)); z = [sl[max(0, y0-m_):y0, x0:x1], sl[y1:y1+m_, x0:x1]] if o['벽'] == 'h' else [sl[y0:y1, max(0, x0-m_):x0], sl[y0:y1, x1:x1+m_]]; z = [np.bincount(a[a > 0]).argmax() if (a > 0).any() else 0 for a in z]
        if (z[0] in outer) != (z[1] in outer):
            i = z[0] if z[1] in outer else z[1]; w_, h_, a_ = ss[i][2], ss[i][3], ss[i][4]
            if i and min(w_, h_) < 3.5*th and ((c[sl == i] == 8).mean() > .8): block[y0:y1, x0:x1] = W[y0:y1, x0:x1]; ops.remove(o)
    sn, sl, ss, _ = cc(~block); outer = set(np.unique(np.concatenate([sl[0], sl[-1], sl[:, 0], sl[:, -1]])))-{0}
    # 바닥 색 씨앗: 바둑판은 작은 회색 네모가 모인 곳
    g7 = c == 7; m7, l7, s7, _ = cc(cv2.morphologyEx(g7.astype(np.uint8), cv2.MORPH_OPEN, el(3))); sq = np.zeros(v.shape, np.uint8)
    for i in range(1, m7):
        x, y, w, hh, a = s7[i]
        if 5 <= w <= 19 and 5 <= hh <= 19 and a > .6*w*hh: sq[l7 == i] = 1
    chk = cv2.morphologyEx(sq, cv2.MORPH_CLOSE, el(17)); chk = cv2.morphologyEx(chk, cv2.MORPH_OPEN, el(22)) > 0; nk, lk, zk, _ = cc(chk)
    for i in range(1, nk):      # 바둑판은 흰 칸과 회색 칸이 반반. 온통 회색인 계단실 바닥은 아님
        m = lk == i
        if (c[m] == 8).mean() < .2 or (c[m] == 7).mean() < .12: chk[m] = False
    for t, *z_ in T:      # 「현관」 글자가 바둑판을 가린 작은 현관
        if '현관' in t and not chk[max(0, int(z_[2])-9):int(z_[2])+9, max(0, int(z_[1])-14):int(z_[1])+14].any():
            x, y = int(z_[1]), int(z_[2]); w0_ = cv2.morphologyEx(sq, cv2.MORPH_CLOSE, el(25)) > 0; r_ = 30; sub = (slice(max(0, y-r_), y+r_), slice(max(0, x-r_), x+r_)); n_, l_, zz, _ = cc(w0_ & ~block)
            j = np.bincount(l_[sub].ravel(), minlength=n_); j[0] = 0
            if n_ > 1 and j.max() > 300 and .1 < (c[l_ == j.argmax()] == 7).mean() < .75: chk |= l_ == j.argmax()
    seed = np.zeros(v.shape, np.uint8)
    for k in (1, 2, 3, 4):
        m = cv2.morphologyEx((c == k).astype(np.uint8), cv2.MORPH_CLOSE, el(3)); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, el(5)) > 0; seed[m & ~block & (seed == 0)] = k
    seed[chk & ~block] = 5
    # 색 바닥이 바깥과 이어진 곳(가는 선·곡선으로만 둘린 발코니·테라스): 가는 선을 테두리로 보아 막음
    om = np.isin(sl, list(outer)); F_ = cv2.morphologyEx((om & (seed > 0) & (seed < 5)).astype(np.uint8), cv2.MORPH_CLOSE, el(9)) & om.astype(np.uint8); nf, lf, zf, _ = cc(F_); big_f = [i for i in range(1, nf) if zf[i][4] > 900 and min(zf[i][2], zf[i][3]) > 2.5*th]
    if big_f:
        F_ = np.isin(lf, big_f); ln_ = cv2.morphologyEx(((v < 225) | block).astype(np.uint8), cv2.MORPH_CLOSE, el(3)) > 0; n_, l_, _, _ = cc(~ln_); bd = set(np.unique(np.concatenate([l_[0], l_[-1], l_[:, 0], l_[:, -1]]))); inc = ~np.isin(l_, list(bd)) & om & ~ln_; n_, l_, zz, _ = cc(inc); hit = np.bincount(l_[F_], minlength=n_); keep_ = [i for i in range(1, n_) if hit[i] > .25*zz[i][4] or hit[i] > 60]
        L_ = np.isin(l_, keep_) | F_; L_ = cv2.morphologyEx(cv2.morphologyEx(L_.astype(np.uint8), cv2.MORPH_CLOSE, el(5)), cv2.MORPH_OPEN, el(max(5, int(th)))) > 0; n_, l_, zz, _ = cc(~L_); L_ |= np.isin(l_, [i for i in range(1, n_) if zz[i][4] < 900]) & ~block; L_ &= om & ~green; n_, l_, zz, _ = cc(~L_ & ~block & ~green); bd = set(np.unique(np.concatenate([l_[0], l_[-1], l_[:, 0], l_[:, -1]]))); L_ |= np.isin(l_, [i for i in range(1, n_) if i not in bd and zz[i][4] < .25*L_.sum()]) & om; ring = (cv2.dilate(L_.astype(np.uint8), el(2*int(th)-1)) > 0) & ~L_ & om; block |= ring; R['가는선테두리'] = True
        sn, sl, ss, _ = cc(~block); outer = set(np.unique(np.concatenate([sl[0], sl[-1], sl[:, 0], sl[:, -1]])))-{0}; seed[block] = 0
    for i in range(1, sn):      # 작은 얼룩(마루 위 물자국의 베이지 따위)은 둘레 색으로
        pass
    for k in (1, 2, 3, 4):
        n1, l1, s1, _ = cc((seed == k)); 
        for i in range(1, n1):
            if s1[i][4] < 260:
                x, y, w, hh, a = s1[i]; sub = seed[max(0, y-6):y+hh+6, max(0, x-6):x+w+6]; m = l1[max(0, y-6):y+hh+6, max(0, x-6):x+w+6] == i; ot = np.bincount(sub[~m], minlength=6); ot[0] = 0; ot[k] = 0; sub[m] = ot.argmax() if ot.max() > 3 else 0
    M1 = fill(cv2.morphologyEx((seed == 1).astype(np.uint8), cv2.MORPH_CLOSE, el(9)) > 0) & (seed == 2)
    n1, l1, s1, _ = cc(M1); seed[M1] = np.where(np.array([z[4] < 2500 for z in s1])[l1][M1], 1, 2)
    asz = sorted(max(a[2][2:]) for a in arcs); arc_ = asz[len(asz)//2] if asz else 32
    def part(i, A_, B_):      # 칸 i 를 A_ 와 B_ 로 가르는 문 크기 벽 틈
        x, y, w, h, _ = ss[i]; Z = (slice(max(0, y-9), y+h+9), slice(max(0, x-9), x+w+9)); m = sl[Z] == i; bk = block[Z]; best = None
        for K in (1.3, 1.7, 2.1):
            for hz in (True, False):
                g = (cv2.morphologyEx(np.pad(bk, 60).astype(np.uint8), cv2.MORPH_CLOSE, el(1, int(K*arc_)) if hz else el(int(K*arc_), 1))[60:-60, 60:-60] > 0) & m; n_, l_, z_, _ = cc(g)
                for j in range(1, n_):
                    x0, y0, w_, h_, a_ = z_[j]; L_, t2 = (w_, h_) if hz else (h_, w_)
                    if not (.6*arc_ <= L_ and th*.5 <= t2 <= th*1.8 and a_ > .8*w_*h_): continue
                    n3, l3, _, _ = cc(m & (l_ != j)); a1, b1 = [np.bincount(l3[q[Z] & m & (l3 > 0)], minlength=n3) for q in (A_, B_)]
                    if a1.sum() and b1.sum() and a1.argmax() != b1.argmax() and a1.max() > .9*a1.sum() and b1.max() > .9*b1.sum() and (best is None or L_ < best[0]): best = (L_, ['h' if hz else 'v', int(x0+Z[1].start), int(y0+Z[0].start), int(x0+w_+Z[1].start), int(y0+h_+Z[0].start)])
            if best: return best[1]
        return None
    GAP = []; dot = lambda x, y: cv2.circle(np.zeros(v.shape, np.uint8), (int(x), int(y)), 4, 1, -1) > 0
    beds = [(z_[1], z_[2]) for t, *z_ in T if re.search('침실|안방', t)]
    for _ in range(8):
        got = None
        for i in range(1, sn):
            if i in outer or ss[i][4] < 1500: continue
            m = sl == i; k_ = np.bincount(seed[m], minlength=6); k_[0] = 0; big_ = int(k_.argmax()); pairs = [(seed == a, seed == b) for a, b in ((4, 1), (4, 2), (4, 3), (4, 5), (3, 1), (3, 2), (3, 5)) if min(k_[a], k_[b]) > (300 if 4 in (a, b) else 900)]
            if big_ == 2: q_ = [(x, y) for x, y in beds if m[min(H_-1, int(y)), min(W_-1, int(x))] or m[max(0, int(y)-12):int(y)+12, max(0, int(x)-12):int(x)+12].any()]; pairs += [(dot(*a), dot(*b)) for n_, a in enumerate(q_) for b in q_[n_+1:]]
            for A_, B_ in pairs:
                got = part(i, A_, B_)
                if got: break
            if got: break
        if not got: break
        k, x0, y0, x1, y1 = got; block[y0:y1, x0:x1] = True; old_ = any(o['벽'] == k and min(x1, o['자리'][2])-max(x0, o['자리'][0]) > (.4*(x1-x0) if k == 'h' else -3) and min(y1, o['자리'][3])-max(y0, o['자리'][1]) > (.4*(y1-y0) if k == 'v' else -3) for o in ops)
        if not old_: ops.append({'벽': k, '자리': [x0, y0, x1, y1], '창짝': 1, '틈추정': True}); GAP.append(1)
        sn, sl, ss, _ = cc(~block); outer = set(np.unique(np.concatenate([sl[0], sl[-1], sl[:, 0], sl[:, -1]])))-{0}; seed[block] = 0
    for i in range(1, sn):      # 벽 없이 섞인 작은 발코니·욕실 색은 방 가운데의 옅은 음영이나 글자 자국
        if i in outer: continue
        m = sl == i; k_ = np.bincount(seed[m], minlength=6); k_[0] = 0; big_ = int(k_.argmax())
        for a in (3, 4):
            if a != big_ and 0 < k_[a] < .3*k_[big_]: seed[m & (seed == a)] = big_ if big_ != 5 else 0
    # 흰 칸·회색 칸(선으로 둘러싸임): 삼각형 둘 = 수납장, 넷 = 가위표
    asz = sorted(max(a[2][2:]) for a in arcs); sym = max(.5, asz[len(asz)//2]/32) if asz else 1.      # 기호 배율: 문 부채꼴이 32화소면 1. 그림의 기호는 모두 같은 배율로 커지고 작아짐
    obj = []; used = {i for i in range(1, n) if any(min(st[i][0]+st[i][2], x+w)-max(st[i][0], x) > .7*st[i][2] and min(st[i][1]+st[i][3], y+hh)-max(st[i][1], y) > .7*st[i][3] for x, y, w, hh in slab+[a[2] for a in arcs])}; tri = []; minA = 90
    for i in range(1, n):
        if i in used or area_[i] < 25 or mode[i] not in (0, 7, 8) or seed[lab == i].any() and (seed[lab == i] > 0).mean() > .4: continue
        x, y, w, hh, a = st[i]
        if sl[y:y+hh, x:x+w][lab[y:y+hh, x:x+w] == i][0] in outer and a > 3000: continue
        m = (lab[y:y+hh, x:x+w] == i); p = cv2.approxPolyDP(max(cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea), max(1.6, .06*max(w, hh)), True)
        if len(p) == 3 and .3 < a/(w*hh) < .72 and min(w, hh) >= 5: tri.append(i)
    par = {i: i for i in tri}
    def root(i):
        while par[i] != i: i = par[i]
        return i
    for a_, i in enumerate(tri):
        for j in tri[a_+1:]:
            p, q = st[i], st[j]
            if p[0] <= q[0]+q[2]+3 and q[0] <= p[0]+p[2]+3 and p[1] <= q[1]+q[3]+3 and q[1] <= p[1]+p[3]+3:
                x0, y0, x1, y1 = min(p[0], q[0]), min(p[1], q[1]), max(p[0]+p[2], q[0]+q[2]), max(p[1]+p[3], q[1]+q[3])
                if not block[y0+1:y1-1, x0+1:x1-1].any(): par[root(i)] = root(j)
    G = {}
    for i in tri: G.setdefault(root(i), []).append(i)
    for L in G.values():
        x0, y0 = min(st[i][0] for i in L), min(st[i][1] for i in L); x1, y1 = max(st[i][0]+st[i][2] for i in L), max(st[i][1]+st[i][3] for i in L); fr = sum(area_[i] for i in L)/((x1-x0)*(y1-y0))
        if fr < .6 or min(x1-x0, y1-y0) < 7: continue
        obj.append({'무엇': '가위표' if len(L) >= 4 else '빗금' if len(L) == 2 else '빗금?', '자리': [int(x0), int(y0), int(x1), int(y1)], 'ids': L}); used |= set(L)
    nb_ = cv2.dilate(np.isin(sl, [i for i in range(1, sn) if i not in outer]).astype(np.uint8), el(int(th*2+5))) > 0; new_ = False
    for o in obj:      # 가위표 칸이 바깥과 가는 선으로만 막혀 있으면(두 변 넘게 벽에 닿음) 그 선도 벽
        x0, y0, x1, y1 = o['자리']
        if o['무엇'] != '가위표' or sl[(y0+y1)//2-1:(y0+y1)//2+2, x0+(x1-x0)//4] .max() not in outer: continue
        g = int(th)+3; sd = [block[max(0, y0-g):y0+1, x0:x1].any(0).mean(), block[y1-1:y1+g, x0:x1].any(0).mean(), block[y0:y1, max(0, x0-g):x0+1].any(1).mean(), block[y0:y1, x1-1:x1+g].any(1).mean()]
        if sum(z > .8 for z in sd) >= 2 and nb_[y0:y1, x0:x1].any() and max(x1-x0, y1-y0) < 8*arc_:
            t = max(2, int(round(th))); a0, b0, a1, b1 = max(0, x0-t), max(0, y0-t), min(W_, x1+t), min(H_, y1+t); in_ = np.zeros(v.shape, bool); in_[b0:b1, a0:a1] = True; in_[y0:y1, x0:x1] = False; block |= in_ & np.isin(sl, list(outer)); W |= in_ & np.isin(sl, list(outer)); new_ = True
    if new_: sn, sl, ss, _ = cc(~block); outer = set(np.unique(np.concatenate([sl[0], sl[-1], sl[:, 0], sl[:, -1]])))-{0}; seed[block] = 0
    spc = {}
    for i in range(1, sn):
        if i in outer: continue
        q = np.bincount(seed[sl == i], minlength=6)[1:]; spc[i] = int(q.argmax())+1 if q.max() > 120 else 0
    # 방 이름표: 색 씨앗을 벽 안에서 가장 가까운 곳으로 퍼뜨림. 흰·회색 칸(수납·설비·기구)은 따로
    hold = np.zeros(v.shape, np.int32)
    for k, o in enumerate(obj, 1): x0, y0, x1, y1 = o['자리']; z = hold[max(0, y0-1):y1+1, max(0, x0-1):x1+1]; z[~block[max(0, y0-1):y1+1, max(0, x0-1):x1+1]] = k
    for i in range(1, n):
        if i in used or area_[i] < minA: continue
        x, y, w, hh, a = st[i]; m = lab[y:y+hh, x:x+w] == i; sp = sl[y:y+hh, x:x+w][m][0]
        if sp in outer or not spc.get(sp) or (seed[y:y+hh, x:x+w][m] > 0).mean() > .25: continue
        if sq[y:y+hh, x:x+w].mean() > .18 and min(w, hh) > 24: z = seed[y:y+hh, x:x+w]; z[~block[y:y+hh, x:x+w] & (z == 0)] = 5; continue      # 흰 네모끼리 이어진 바둑판은 장이 아니라 현관 바닥
        if mode[i] in (7, 8) or white[i]: obj.append({'무엇': '회색 칸' if mode[i] == 7 else '흰 칸', '자리': [int(x), int(y), int(x+w), int(y+hh)], 'ids': [i]}); z = hold[y:y+hh, x:x+w]; z[m & (z == 0)] = len(obj)
    label = np.zeros(v.shape, np.int32); rooms = []; ins = np.isin(sl, [i for i, k in spc.items() if k])
    sd = np.zeros(v.shape, np.int32)
    for k in (1, 2, 3, 4, 5):
        m = cv2.morphologyEx((seed == k).astype(np.uint8), cv2.MORPH_CLOSE, el(9)).astype(bool) & ins & ~((seed > 0) & (seed != k)); n1, l1, s1, _ = cc(m)
        for i in range(1, n1):
            if (seed[l1 == i] == k).sum() < (260 if k != 4 else 120): continue
            rooms.append({'색': KIND[k]}); sd[l1 == i] = len(rooms)
    R['색'] = np.dstack([h, s, v])
    if not rooms: return {**R, '오류': '색 있는 바닥을 찾지 못함(양식이 다름)'}
    # 같은 둘러싸인 곳 안에서만 퍼뜨림
    dist, idx = cv2.distanceTransformWithLabels((sd == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); ys, xs = np.where(sd > 0); lut = np.zeros(idx.max()+1, np.int32); lut[idx[ys, xs]] = sd[ys, xs]; near = lut[idx]
    todo = ins & (hold == 0); geo = flood(sd, ins & ~block); near = np.where(geo > 0, geo, near); label[todo] = near[todo]
    for i, k in spc.items():      # 벽 너머 색으로 잘못 퍼진 곳은 그 칸의 색으로
        if not k: continue
        m = (sl == i); own = np.unique(sd[m]); own = own[own > 0]; bad = m & (label > 0) & ~np.isin(label, own)
        if bad.any() and len(own): label[bad] = max(own, key=lambda q: ((sd == q) & m).sum())
    if texts is None or len(texts) > 6:      # 이름표를 못 읽은 둘러싸인 칸은 그 칸만 크게 잘라 다시 읽음
        for i in range(1, sn):
            x, y, w, h_2, a = ss[i]
            if i in outer or spc.get(i) in (1, 4) or a < 900 or min(w, h_2) < 26 or any(re.search('[가-힣]{2}', t[0]) and sl[min(H_-1, max(0, int(t[3]))), min(W_-1, max(0, int(t[2])))] == i for t in T): continue
            ink = (v[y:y+h_2, x:x+w] < 110) & (sl[y:y+h_2, x:x+w] == i)
            if not 25 <= ink.sum() <= .25*a: continue
            cr = b[y:y+h_2, x:x+w].copy(); cr[sl[y:y+h_2, x:x+w] != i] = np.median(b[sl == i], 0)
            for t in plan_ocr.read(cv2.copyMakeBorder(cr, 12, 12, 12, 12, cv2.BORDER_REPLICATE), 4):
                n2 = fixword(re.sub('[^가-힣]', '', t[0]))
                if n2 in WORDS: T.append((n2, t[1], t[2]-12+x, t[3]-12+y, t[4], t[5], t[6]))
    # 작은 흰 칸이 욕실이면 기구, 마루면 싱크대
    mm, why, used_n, exn = scale(T, v); inside = label > 0
    for k, o in enumerate(obj, 1): o['화소'] = int((hold == k).sum())
    num = [(float(t), x, y) for t, q, x, y, w, hh, u in T if re.fullmatch(r'\d{1,2}\.\d{1,2}', t)]
    R['_'] = dict(W=W, green=green, shade=shade, ops=ops, arcs=arcs, label=label, rooms=rooms, obj=obj, hold=hold, sl=sl, spc=spc, outer=outer, block=block, T=T, num=num, th=th, v=v, c=c, lab=lab, st=st, seed=seed, mm=(mm, why, used_n), 안맞는숫자=[z for z in exn if sl[min(H_-1, max(0, int(z[2]))), min(W_-1, max(0, int(z[1])))] in outer], n=n, white=white, mode=mode, sym=sym, 추정문=len(GAP), 글자다시=texts is None or len(texts) > 6); return R
# ── 정리: 세대 경계, 방 이름, 문·창 종류, 기구, 넓이 대조
def finish(R, t=None, known=None):
    """치수 숫자를 믿을 만하면 그 숫자로(전용면적과 달라도 숫자가 먼저), 아니면 어림으로 풀어 본 뒤 방 넓이 표기와 전용면적(벽 중심선 기준)으로 축척을 다시 잡아 한 번 더 풂.
    known = (방 이름, '폭'·'가로'·'세로', 밀리): 고객이 잰 벽 안쪽 길이 하나로 축척을 잡음"""
    import copy
    if '오류' in R: return R
    if R.get('전용') is not None and not 5 < R['전용'] < 600: R['전용'] = None
    keep_ = copy.deepcopy(R); m_ = keep_['_']['mm']; n_m = re.search(r'(\d+)/(\d+)개', m_[1] or ''); sure_ = bool(m_[0] and n_m and int(n_m[1]) >= 4 and int(n_m[1]) >= .8*int(n_m[2]) and m_[2][0] <= 9); R['_']['치수믿음'] = keep_['_']['치수믿음'] = sure_      # 치수 숫자를 대부분 읽었고 서로 맞음
    O_ = finish_(R, None)
    if '오류' in O_: return O_
    if known:
        nm, way, want = known; mm = mm0 = O_['축척']['쓴값']; k_ = None; at = None
        for n_ in range(5):      # 만든 모형에서 같은 자리를 재고 그 비로 축척을 고침(벽 두께는 비례하지 않아 되풀이)
            got = inner(O_, nm, way, at)
            if not got: O_.update(실측못함=f'{nm} {way}를 잴 자리를 찾지 못함'); break
            way, at = got[1], got[2]
            if k_ and abs(got[0]-want) <= 3: break
            mm *= 1+(want-got[0])/(got[0]+200); k2 = copy.deepcopy(keep_); k2['_']['mm'] = (None, None, []); k2['_']['실측축척'] = (mm, f'잰 값({nm} {got[1]} {want})'); k_ = mm; O2 = finish_(k2, None)
            if '오류' in O2: break
            O_ = O2
        if k_ and not .8 < k_/mm0 < 1.25:
            t_ = f'잰 값 {want}이 평면도로 어림한 크기와 {round((k_/mm0-1)*100):+}% 달라 다시 재야 함'; J = O_['판정']; J['탈락'].append(t_); J['치수 탈락 사유'].append(t_); J.update({'판매 등급': '제공 불가', '치수 등급': '제공 불가', '납품 치수': '제공 불가'})
        if k_ and got: O_['실측'] = {'방': nm, '방향': got[1], '넣은값': want, '모형에서_잰값': round(inner(O_, nm, way, at)[0]), '치수선_축척과_차이%': round((k_/m_[0]-1)*100, 1) if sure_ else None}
        for k in ('_두께', '_척'): O_.pop(k, None)
        return O_
    drop = False; a_ = O_['검사'].get('전용대비%')
    if m_[0] and not sure_ and a_ is not None and abs(a_) > 15: drop = True      # 숫자를 제대로 읽지 못했고 결과도 전용면적과 크게 어긋날 때만 치수선을 버림
    if not m_[0] or drop:
        q_ = keep_['_']
        if not m_[0] and q_.get('안맞는숫자'): mm_ = O_['축척']['쓴값']; q_['낱숫자'] = [d for d in dims(q_['T'], q_['v'], None, None, mm_) if abs(d[0]/((d[2]-d[1])*mm_)-1) < .1]      # 숫자가 한둘뿐인 그림: 그 구간은 숫자대로, 나머지는 넓이로
        for n_ in range(5 if q_.get('낱숫자') else 2):
            z = plan_wall.mix(O_['_척']) if not (drop and not n_) else None; k2 = copy.deepcopy(keep_); k2['_']['mm'] = (None, None, []); k2['_']['치수버림'] = drop
            if z: k2['_']['넓이축척'] = (O_['축척']['쓴값']*z[0], z, O_['_척'])
            elif n_: break
            O2 = finish_(k2, None)
            if '오류' in O2: break
            O_ = O2
    for k in ('_두께', '_척'): O_.pop(k, None)
    return O_
def inner(P, nm, way, at=None):
    """만든 모형에서 방의 벽 안쪽 길이: (밀리, 가로·세로, 잰 자리). '폭' = 그 방에서 가장 넓은 창(1.5미터 넘는 것)과 나란한 쪽, 창에서 1~1.5미터 들어온 자리. at = 앞서 잰 자리(방 안에서의 비율)를 그대로 다시 잼"""
    from shapely.geometry import LineString
    R_ = [r for r in P['방'] if nm in r['이름']] or [r for r in P['방'] if nm == '거실' and r['갈래'] == '마루'] or [r for r in P['방'] if nm == '거실' and r['갈래'] == '침실']
    if not R_: return None
    r = max(R_, key=lambda r: r['넓이']); g = Polygon(r['다각형'][0], r['다각형'][1:]).buffer(0); x0, y0, x1, y1 = g.bounds; L = []; far = 30000
    if at is None:
        w = max((o for o in P['개구부'] if o['종류'] in ('창', '분합문') and r['이름'] in o['잇는곳'] and o['폭'] >= 1500), key=lambda o: o['폭'], default=None)
        if way == '폭': way = w['벽'] if w else '가로'
        w = w if w and w['벽'] == way else None; c = ((w['자리'][0]+w['자리'][2])/2, (w['자리'][1]+w['자리'][3])/2) if w else g.representative_point().coords[0]
        pts = [((c[0], c[1]+d) if way == '가로' else (c[0]+d, c[1])) for d in ((1000, 1250, 1500, -1000, -1250, -1500) if w else (-200, 0, 200))]; from shapely.geometry import Point; at = [((p[0]-x0)/(x1-x0), (p[1]-y0)/(y1-y0)) for p in pts if g.contains(Point(p))]
    i = 0 if way == '가로' else 1
    for u, v_ in at:
        p = (x0+u*(x1-x0), y0+v_*(y1-y0)); ln = LineString([(p[0]-far, p[1]), (p[0]+far, p[1])] if way == '가로' else [(p[0], p[1]-far), (p[0], p[1]+far)]); z = ln.intersection(g)
        L += [q.length for q in getattr(z, 'geoms', [z]) if q.length > 500 and q.bounds[i]-1 <= p[i] <= q.bounds[i+2]+1]
    return (float(np.median(L)), way, at) if L else None
def finish_(R, tk):
    from shapely.affinity import affine_transform
    q = R.pop('_'); W, block, sl, label, hold, v, c, T, th, green = [q[k] for k in ('W', 'block', 'sl', 'label', 'hold', 'v', 'c', 'T', 'th', 'green')]; ops, rooms, obj, spc, outer, st, lab = [q[k] for k in ('ops', 'rooms', 'obj', 'spc', 'outer', 'st', 'lab')]; H, X = v.shape; un, no = R['미확인'], R['없음']
    mm, why, info = q['mm']; b0 = R.pop('색') ; h_, s_ = b0[..., 0], b0[..., 1]
    names = [(fixword(re.sub(r"[^가-힣]", '', t)), x, y) for t, p, x, y, w, h, u in T if re.search('[가-힣]', t)]; at = lambda m, x, y: m[min(H-1, max(0, int(y))), min(X-1, max(0, int(x)))]
    # 같은 둘러싸인 곳의 같은 색은 한 방
    lead, par = {}, list(range(len(rooms)+1)); sp = [0]*(len(rooms)+1)
    for i, r in enumerate(rooms, 1):
        z = sl[(label == i)]; z = z[z > 0]; sp[i] = int(np.bincount(z).argmax()) if z.size else 0; k = (sp[i], r['색']); par[i] = lead.setdefault(k, i)
    big = lambda k: (label == k).sum()
    par = np.array(par); label = par[label]; ids = [i for i in np.unique(label) if i]
    floor = [i for i in ids if rooms[i-1]['색'] == '마루']; main = max(floor or ids, key=big); ms = sp[main]
    # 바둑판이 마루와 떨어진 작은 칸이면 현관이 아님. 마루 안의 작은 베이지 얼룩은 갈색 조리대
    for i in list(ids):
        r = rooms[i-1]
        if r['색'] == '현관' and sp[i] != ms and big(i) < 1500: ids.remove(i); spc[sp[i]] = 0; label[label == i] = 0
        elif r['색'] == '침실' and sp[i] in [sp[f] for f in floor] and big(i) < 3500: ids.remove(i); label[label == i] = next(f for f in floor if sp[f] == sp[i])
    # 갈색 조리대(흰 조리대 대신 그린 양식)
    br = cv2.morphologyEx(((h_ >= 5) & (h_ <= 22) & (s_ >= 55) & (s_ < 118) & (v >= 95) & (v < 172)).astype(np.uint8), cv2.MORPH_OPEN, el(7)); ins_ = np.isin(sl, [sp[f] for f in floor]) & ~block; ln = cv2.morphologyEx(((v < 118) & ins_).astype(np.uint8), cv2.MORPH_CLOSE, el(3)); ln = cv2.morphologyEx(ln, cv2.MORPH_CLOSE, el(1, 11)) | cv2.morphologyEx(ln, cv2.MORPH_CLOSE, el(11, 1)); nl, ll, zl, _ = cc(ins_ & (ln == 0)); zone_ = np.zeros(ins_.shape, bool)
    if nl > 1 and br.sum() > 400:      # 가장 넓은 바닥을 뺀 나머지 가운데 갈색이 든 구역
        big_ = ll == 1+int(np.argmax(zl[1:, 4])); rest = cv2.morphologyEx((ins_ & ~big_).astype(np.uint8), cv2.MORPH_OPEN, el(13)); nr, lr, zr, _ = cc(rest); hb = np.bincount(lr[br > 0], minlength=nr)
        for i in range(1, nr):
            if hb[i] > .2*zr[i][4]: zone_ |= lr == i
    br = np.maximum(cv2.morphologyEx(cv2.morphologyEx(br, cv2.MORPH_CLOSE, el(1, 41)) | cv2.morphologyEx(br, cv2.MORPH_CLOSE, el(41, 1)), cv2.MORPH_OPEN, el(13)), zone_.astype(np.uint8)).astype(np.uint8); br = (cv2.morphologyEx(br, cv2.MORPH_OPEN, el(13)) > 0) & ~block & np.isin(label, floor) | (cv2.morphologyEx(br, cv2.MORPH_OPEN, el(13)) > 0) & ~block & (hold > 0) & np.isin(sl, [sp[f] for f in floor]); br = (br > 0) & ~np.isin(hold, [k for k, o in enumerate(obj, 1) if o['무엇'] == '가위표']); n, l, z, _ = cc(br)
    for i in range(1, n):
        x, y, w, h, a = z[i]
        if a >= 700: obj.append({'무엇': '갈색 조리대', '자리': [int(x), int(y), int(x+w), int(y+h)], 'ids': []}); hold[l == i] = len(obj)
    # 칸(hold)의 화소를 둘레에서 가장 가까운 방에 붙여 방 바닥을 채움
    rm = label.copy(); d, ix = cv2.distanceTransformWithLabels((label == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); ys, xs = np.where(label > 0); lut = np.zeros(ix.max()+1, np.int32); lut[ix[ys, xs]] = label[ys, xs]; near = lut[ix]
    for i in ids: m = (sl == sp[i]) & (label == 0); rm[m] = 0
    fr_ = np.isin(sl, [sp[i] for i in ids]) & ~block; rm = np.where(fr_, flood(rm, fr_), rm)      # 벽 너머 방이 더 가까워도 넘어가지 않게
    for i in ids: rm[(sl == sp[i]) & (rm == 0)] = i
    m0 = mm or math.sqrt((R['전용'] or 85)*1e6/max(1, np.isin(rm, [i for i in ids if rooms[i-1]['색'] != '발코니']).sum()*1.06))
    for i in [i for i in ids if rooms[i-1]['색'] == '침실']:
        m = rm == i; k_ = el(int(round(1200/m0))); core = cv2.erode(np.pad(m, 2).astype(np.uint8), k_)[2:-2, 2:-2]; n_, l_, z_, _ = cc(core, 8)
        if n_ < 3: continue
        big_ = 1+int(np.argmax(z_[1:, 4]))
        for j in range(1, n_):
            if j == big_: continue
            c2 = (cv2.dilate((l_ == j).astype(np.uint8), k_) > 0) & m; a2 = c2.sum()*m0*m0/1e6
            if not 1.3 <= a2 <= min(10, .5*m.sum()*m0*m0/1e6) or any('침실' in n2 and c2[min(H-1, int(y2)), min(X-1, int(x2))] for n2, x2, y2 in names) or not any(re.search('드레|스룸|레스|파우|더룸|알파|서재', n2) and c2[min(H-1, int(y2)), min(X-1, int(x2))] for n2, x2, y2 in names): continue
            rooms.append({'색': '침실', '드레스룸': True}); sp.append(sp[i]); q_ = len(rooms); ids.append(q_); n3, l3, _, _ = cc(m & ~c2); main_ = np.bincount(l3[(l_ == big_)]).argmax(); c2 |= m & ~c2 & (l3 != main_); rm[c2] = q_; label[c2 & (label == i)] = q_
    def split(i, c2): rooms.append({'색': '침실', '드레스룸': True}); sp.append(sp[i]); q_ = len(rooms); ids.append(q_); rm[c2] = q_; label[c2 & (label == i)] = q_
    for i in [i for i in ids if rooms[i-1]['색'] == '침실']:
        m = rm == i; K = int(round(1500/m0)); done = False
        for hz_ in (True, False):
            c_ = (cv2.morphologyEx(block.astype(np.uint8), cv2.MORPH_CLOSE, el(1, K) if hz_ else el(K, 1)) > 0) & m; c_ &= ~(cv2.morphologyEx(c_.astype(np.uint8), cv2.MORPH_OPEN, el(int(th*1.7))) > 0); n_, l_, z_, _ = cc(c_)
            for j in range(1, n_):
                x, y, w, h, a = z_[j]; L_, t2 = (w, h) if hz_ else (h, w)
                if done or L_*m0 < 550 or not th*.55 <= t2 <= th*1.7 or a < .8*w*h: continue
                e1, e2 = (block[y:y+h, max(0, x-2):x], block[y:y+h, x+w:x+w+2]) if hz_ else (block[max(0, y-2):y, x:x+w].T, block[y+h:y+h+2, x:x+w].T)
                if not (e1.size and e2.size and e1.any(1).mean() > .8 and e2.any(1).mean() > .8): continue
                n3, l3, z3, _ = cc(m & (l_ != j)); k3_ = [q for q in range(1, n3) if z3[q][4]*m0*m0/1e6 >= 1.3]
                if len(k3_) != 2: continue
                a_, b_ = sorted(k3_, key=lambda q: z3[q][4]); 
                if z3[a_][4] > .5*m.sum() or z3[a_][4]*m0*m0/1e6 > 10 or any('침실' in n2 and l3[min(H-1, int(y2)), min(X-1, int(x2))] == a_ for n2, x2, y2 in names) or not any(re.search('드레|스룸|레스|파우|더룸|알파|서재', n2) and l3[min(H-1, int(y2)), min(X-1, int(x2))] == a_ for n2, x2, y2 in names): continue
                split(i, l3 == a_); done = True
    sym = q['sym']; mar_ = np.isin(sl, [sp[i] for i in ids if rooms[i-1]['색'] in ('마루', '현관')]); no_ent = ~np.isin(rm, [i for i in ids if rooms[i-1]['색'] == '현관']); inr = lambda z: no_ent[(z[1]+z[3])//2, (z[0]+z[2])//2]
    HOB = [z for z in hobs(v, s_, mar_, sym, q['seed'] == 5) if inr(z)]; SNK = [z for z in sinks(v, s_, W, mar_ & (q['seed'] != 4), sym, HOB) if inr(z)] or [z for z in sinks(v, s_, W, mar_ & (q['seed'] != 4), sym*1.6, HOB) if inr(z)]
    KP = [((z[0]+z[2])//2, (z[1]+z[3])//2) for z in HOB+SNK]
    for i in [i for i in ids if rooms[i-1]['색'] == '마루']:
        kt = [(x, y) for n_, x, y in names if ('주방' in n_ or '식당' in n_) and at(rm, x, y) == i]; lv = [(x, y) for n_, x, y in names if '거실' in n_ and at(rm, x, y) == i]
        if not kt or not lv: continue
        rooms[i-1]['못나눔'] = True      # 벽이 없으면 경계를 짐작하지 않고 한 칸으로 둠
    floor = [i for i in ids if rooms[i-1]['색'] == '마루']
    for i in [i for i in ids if rooms[i-1]['색'] == '현관']:      # 현관 바닥 = 바둑판과 거기 붙은 신발장을 함께 싸는 네모
        m = label == i; ys, xs = np.where(m); bx = [xs.min(), ys.min(), xs.max()+1, ys.max()+1]
        for k, o in enumerate(obj, 1):
            x0, y0, x1, y1 = o['자리']; z = hold == k
            if o['무엇'] in ('가위표', '갈색 조리대') or not z.any() or not np.isin(sl[z], sp[i]).any(): continue
            if x0 <= bx[2]+4 and x1 >= bx[0]-4 and y0 <= bx[3]+4 and y1 >= bx[1]-4 and (min(y1, bx[3])-max(y0, bx[1]) > .6*(y1-y0) or min(x1, bx[2])-max(x0, bx[0]) > .6*(x1-x0)) and (x1-x0)*(y1-y0) < 1.2*(bx[2]-bx[0])*(bx[3]-bx[1]): o['현관'] = i; bx = [min(bx[0], x0), bx[1], max(bx[2], x1), bx[3]] if x1 <= bx[0]+6 or x0 >= bx[2]-6 else [bx[0], min(bx[1], y0), bx[2], max(bx[3], y1)]
        g = int(th); x0, y0, x1, y1 = bx; f = lambda a: a.size and a.any(0).mean() > .55
        if f(block[max(0, y0-g):y0, x0:x1]): y0 -= g
        if f(block[y1:y1+g, x0:x1]): y1 += g
        if f(block[y0:y1, max(0, x0-g):x0].T): x0 -= g
        if f(block[y0:y1, x1:x1+g].T): x1 += g
        z = np.zeros(m.shape, bool); z[max(0, y0):y1, max(0, x0):x1] = True; z &= sl == sp[i]; lz = cc(z)[1]; z = np.isin(lz, [q_ for q_ in np.unique(lz[m]) if q_]); own = [j for j in ids if sp[j] == sp[i] and j != i]
        lost_ = (rm == i) & ~z; rm[z] = i
        if own and lost_.any(): m2 = np.isin(label, own); d2, ix2 = cv2.distanceTransformWithLabels((~m2).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); ys, xs = np.where(m2); lut = np.zeros(ix2.max()+1, np.int32); lut[ix2[ys, xs]] = label[ys, xs]; rm[lost_] = lut[ix2][lost_]
    # 개구부 양쪽
    def side(o):
        x0, y0, x1, y1 = o['자리']; r = max(3, int(th*.6)); out = []
        for z in ((slice(max(0, y0-r), y0), slice(x0, x1)), (slice(y1, y1+r), slice(x0, x1))) if o['벽'] == 'h' else ((slice(y0, y1), slice(max(0, x0-r), x0)), (slice(y0, y1), slice(x1, x1+r))):
            a, b = sl[z].ravel(), rm[z].ravel(); a = a[a > 0]; b = b[b > 0]; out.append((int(np.bincount(a).argmax()) if a.size else 0, int(np.bincount(b).argmax()) if b.size else 0))
        return out
    for o in ops:
        x0, y0, x1, y1 = o['자리']; z = v[y0:y1, x0:x1].astype(int); z = z if o['벽'] == 'h' else z.T; z = z[1:-1] if z.shape[0] > 4 else z; t = np.where((z < 190).mean(0) > .6)[0]; t = [q_ for q_ in t if 5 < q_ < z.shape[1]-6]; o['창짝'] = 1+sum(1 for a, q_ in enumerate(t) if a == 0 or q_-t[a-1] > 4)
        o['옆'] = side(o); x0, y0, x1, y1 = o['자리']; o['호'] = None
    # 부채꼴 하나는 길이가 가장 비슷하고 가장 가까운 개구부 하나에만 붙임(옆 창을 문으로 바꾸지 않게)
    ARC = []
    for i, e, (x, y, w, h) in q['arcs']:
        hx, hy = [(x, y), (x+w, y), (x+w, y+h), (x, y+h)][(e+2) % 4]; g = 6; C_ = []
        for n_, o in enumerate(ops):
            x0, y0, x1, y1 = o['자리']; L_ = x1-x0 if o['벽'] == 'h' else y1-y0; r_ = w if o['벽'] == 'h' else h
            if o['벽'] == 'h' and min(x+w, x1)-max(x, x0) > .78*w and (abs(y-y1) <= g or abs(y+h-y0) <= g): d_ = min(abs(y-y1), abs(y+h-y0)); z = (0 if y+h <= (y0+y1)/2+g else 1, 'L' if abs(hx-x0) < abs(hx-x1) else 'R', w)
            elif o['벽'] == 'v' and min(y+h, y1)-max(y, y0) > .78*h and (abs(x-x1) <= g or abs(x+w-x0) <= g): d_ = min(abs(x-x1), abs(x+w-x0)); z = (0 if x+w <= (x0+x1)/2+g else 1, 'L' if abs(hy-y0) < abs(hy-y1) else 'R', h)
            else: continue
            # 창(짝이 둘 이상이고 부채꼴보다 훨씬 긴 것)은 문이 아님
            if L_ > 2.5*r_ or o['창짝'] >= 2 and L_ > 1.5*r_ and not any(k_[1] == n_ for k_ in ARC): C_.append((9+d_, n_, z)); continue
            C_.append((abs(L_/r_-1.15)*8+d_, n_, z))
        if C_ and min(C_)[0] < 9: _, n_, z = min(C_); ARC.append((z, n_)); ops[n_]['호'] = z if not ops[n_]['호'] or z[2] > ops[n_]['호'][2] else ops[n_]['호']; ops[n_]['호수'] = ops[n_].get('호수', 0)+1
        elif C_: _, n_, z = min(C_); ops[n_]['버린호'] = z
        else: q.setdefault('남은호', []).append((x, y, w, h))
    for o in ops:      # 두 짝 여닫이: 나란한 부채꼴 둘의 너비를 더하면 개구부 길이
        if o['호']: continue
        x0, y0, x1, y1 = o['자리']; L_ = x1-x0 if o['벽'] == 'h' else y1-y0; near2 = []
        for i, e, (x, y, w, h) in q['arcs']:
            if o['벽'] == 'h' and x >= x0-5 and x+w <= x1+5 and min(abs(y-y1), abs(y+h-y0)) <= 6: near2.append((w, 0 if y+h <= (y0+y1)/2+6 else 1))
            if o['벽'] == 'v' and y >= y0-5 and y+h <= y1+5 and min(abs(x-x1), abs(x+w-x0)) <= 6: near2.append((h, 0 if x+w <= (x0+x1)/2+6 else 1))
        for sd_ in (0, 1):
            r2 = [r for r, z in near2 if z == sd_]
            if len(r2) == 2 and .7*L_ < sum(r2) < 1.15*L_: o['호'] = (sd_, 'L', max(r2)); o['두짝문'] = True
    ent = [i for i in ids if rooms[i-1]['색'] == '현관' and sp[i] == ms]; unit0 = {sp[i] for i in ids}; front = None
    dry = {sp[i] for i in ids if rooms[i-1]['색'] in ('마루', '현관', '침실')}; ent_a = [i for i in ids if rooms[i-1]['색'] == '현관']; ent_s = {sp[i] for i in ent_a}; unitpx = max(1, sum(int((sl == a).sum()) for a in unit0)); cpx = np.bincount(sl.ravel()); INN = re.compile('다용|용도|창고|펜트|팬트|드레|스룸|레스|실외기|보일러|세탁|수납|파우더|알파|서재|신발'); OUTN = re.compile('전실|계단|복도|승강|엘리|홀|EV|E/V'); nm_of = {}
    for n_, x, y in names: nm_of.setdefault(int(at(sl, x, y)), []).append(n_)
    gray_ = lambda a: (c[sl == a] == 7).mean() > .4
    def hall(a):      # 세대 밖(그림 바깥·계단실·복도)인가: 이름이 먼저, 다음은 크기와 바닥색
        if a in outer or a == 0: return True
        t = ' '.join(nm_of.get(a, []))
        if OUTN.search(t): return True
        if INN.search(t) or a in unit0: return False
        return a in GATE or cpx[a] > (.16 if gray_(a) else .05)*unitpx
    GATE = set()
    for _ in range(2):      # 전실: 집이 아닌 다른 쪽(계단실·복도)으로도 문이 난 이름 없는 칸
        for o in ops:
            for a, b in (o['옆'], o['옆'][::-1]):
                if o['호'] and a[0] and a[0] not in unit0 and a[0] not in outer and not INN.search(' '.join(nm_of.get(a[0], []))) and b[0] not in unit0 and hall(b[0]): GATE.add(a[0])
    def rank(o):      # 현관 바닥과 바깥 사이의 문이 으뜸. 회색 창고·다용도실로 가는 문은 현관문이 아님
        best = 0
        for a, b in (o['옆'], o['옆'][::-1]):
            if b[0] in unit0 or green[sl == b[0]].mean() > .3 if b[0] else False: continue
            far_ = 2 if hall(b[0]) else 1 if not gray_(b[0]) and not INN.search(' '.join(nm_of.get(b[0], []))) else 0
            if not far_: continue
            near_e = 3 if a[1] in ent_a else 2 if a[0] in ent_s else 1 if a[0] in dry and not ent_a else 0
            if near_e: best = max(best, near_e*10+far_)
        return best
    cand = [(rank(o), o['호'][2] if o['호'] else 0, -n_) for n_, o in enumerate(ops) if o['호'] or o.get('틈없음')]; cand = [z for z in cand if z[0]]
    if not cand:      # 크기가 다른 두 짝 현관문은 창처럼 보여 버려졌을 수 있음
        cand = [(rank(o), o['버린호'][2], -n_) for n_, o in enumerate(ops) if o.get('버린호') and rank(o) >= 30]
        if cand: o = ops[-max(cand)[2]]; o['호'] = o['버린호']; o['두짝문'] = True
    if not cand: cand = [(rank(o), 0, -n_) for n_, o in enumerate(ops) if rank(o) >= 32 and o['창짝'] <= 1 and .7*32*q['sym'] < max(o['자리'][2]-o['자리'][0], o['자리'][3]-o['자리'][1]) < 2.2*32*q['sym']]
    if cand: front = ops[-max(cand)[2]]; front['현관문'] = True
    else: un.append('현관문 자리(그림에서 찾지 못함)')
    # 세대 안: 마루에서 개구부로 이어진 곳(현관문은 넘지 않음)
    # 미닫이 문과 창은 기호가 같음 → 드나드는 길로 가름: 여닫이와 방 사이 개구부로 닿는 곳을 먼저 잇고, 그래도 못 간 칸은 처음 닿는 미닫이가 그 칸의 문. 나머지는 창
    seen = {ms}; via = {}; A0 = lambda a: cpx[a]*m0*m0/1e6
    def reach(ok):
        go = list(seen)
        while go:
            a = go.pop()
            for o in ops:
                if o is front: continue
                for p, r in (o['옆'], o['옆'][::-1]):
                    if p[0] == a and r[0] and r[0] not in seen and r[0] not in outer and (r[0] in unit0 or not hall(r[0])) and ok(a, r[0], o): seen.add(r[0]); via[r[0]] = o; go.append(r[0])
    reach(lambda a, r, o: o['호'] or a in unit0 and r in unit0)
    for turn in (0, 1):
        while True:
            n0 = len(seen); reach(lambda a, r, o: len(seen) == n0 and (a in unit0 or r in unit0 or gray_(r) or r not in unit0 and A0(r) < 8))
            if len(seen) == n0: break
            reach(lambda a, r, o: o['호'] or a in unit0 and r in unit0)
        if not turn: LOST = [i for i in ids if sp[i] not in seen]; seen |= {sp[i] for i in LOST}      # 원본에 드나드는 문이 없는 방에서도 이어 감
    for a, o in via.items():
        if not o['호'] and not all(p[0] in unit0 for p in o['옆']): o['칸문'] = True
    for o in ops:      # 같은 방과 같은 칸 사이에 나란한 미닫이는 모두 문
        if not o['호'] and o is not front and any(k is not o and k.get('칸문') and {k['옆'][0][0], k['옆'][1][0]} == {o['옆'][0][0], o['옆'][1][0]} for k in ops): o['칸문'] = True
    for o in ops:      # 거실·주방·현관에서 회색 칸(다용도실·창고)으로 바로 난 미닫이는 다른 문이 있어도 문
        if not o['호'] and o is not front and any(p[1] and rooms[p[1]-1]['색'] in ('마루', '현관') and r[0] in seen and r[0] not in unit0 for p, r in (o['옆'], o['옆'][::-1])): o['칸문'] = True
    lost = LOST; SHW = set()
    for i in lost: un.append(f"{rooms[i-1]['색']} 한 곳: 세대와 이어진 문을 그림에서 찾지 못함"); seen.add(sp[i])
    inn = {i: rooms[i-1]['색'] for i in ids}; body = np.isin(sl, [sp[i] for i in ids]); nb = cv2.dilate(body.astype(np.uint8), el(int(th*2+3))) > 0
    for i in list(ids):      # 문 표시 없이 욕실 곁에 붙은 하늘색 칸은 또 다른 욕실이 아니라 샤워 칸
        if rooms[i-1]['색'] == '욕실' and not any(sp[i] in (o['옆'][0][0], o['옆'][1][0]) for o in ops) and sum(rooms[j-1]['색'] == '욕실' for j in ids) > 1 and big(i) < .6*max(big(j) for j in ids if j != i and rooms[j-1]['색'] == '욕실'): ids.remove(i); nm_of[sp[i]] = ['샤워']; SHW.add(sp[i])
    inn = {i: rooms[i-1]['색'] for i in ids}
    # 축척: 치수 글자 → 방 넓이 숫자 → 전용면적
    k3 = el(int(th*2)+3); dryb = np.isin(rm, [i for i in ids if inn[i] != '발코니']); cl = cv2.morphologyEx(np.pad(dryb, 40).astype(np.uint8), cv2.MORPH_CLOSE, k3)[40:-40, 40:-40] > 0; cl &= ~np.isin(sl, [i for i in range(1, sl.max()+1) if i not in {sp[j] for j in ids}]) & ~np.isin(rm, [i for i in ids if inn[i] == '발코니']); netpx = int(cl.sum()); hit = {}
    for t, x, y in q['num']:
        i = at(rm, x, y)
        if i in inn: hit.setdefault(int(i), []).append(t)
    for i in [i for i in hit if inn[i] == '마루' and (rooms[i-1].get('못나눔') or any(rm[y, x] == i for x, y in KP) and any('거실' in n_ and at(rm, x, y) == i for n_, x, y in names))]: rooms[i-1]['표기_견주지않음'] = hit.pop(i)      # 거실과 주방이 트인 칸: 표기가 어디까지 잰 값인지 그림에 없음
    for i, L in hit.items(): rooms[i-1]['표기'] = round(sum(L), 2)
    pure = [i for i in hit if inn[i] == '침실']; rp = [math.sqrt(sum(hit[i])*1e6/(rm == i).sum()) for i in pure]; ar = float(np.median(rp)) if rp else None; ne = math.sqrt(R['전용']*1e6/netpx) if R['전용'] else None
    R['축척'] = {'치수글자': mm and round(mm, 3), '치수근거': why, '치수끼리_어긋남%': info[0] if info else None,  '방넓이': ar and round(ar, 3), '전용면적': ne and round(ne, 3)}
    if q.get('실측축척'): mm, why = q['실측축척']
    if not mm and q.get('넓이축척'): mm, why = q['넓이축척'][0], '·'.join(q['넓이축척'][2])+(' 표기' if '방 넓이' in q['넓이축척'][2] else '')+(f"·치수 숫자 {len(q['낱숫자'])}개" if q.get('낱숫자') else '')
    if not mm: mm, why = (ar, '방 넓이 숫자') if ar and (not ne or abs(ar/ne-1) < .2) else (ne, '전용면적(치수·방 넓이 숫자 없음)')
    if not mm: return {**R, '오류': '축척을 정할 근거가 없음'}
    # 벽 중심선 자리(눈금을 붙일 곳)
    def mids(a):
        d = np.diff(np.pad(a.astype(np.int8), ((0, 0), (1, 1))), axis=1); p_, q_ = np.where(d == 1), np.where(d == -1); L_ = q_[1]-p_[1]; ok = (L_ >= th*.6) & (L_ <= th*1.9); c_ = np.bincount((p_[1]+q_[1]-1)[ok], minlength=2*a.shape[1]+2).astype(float); c_ = np.convolve(c_, [1, 1, 1], 'same'); return [i/2 for i in range(1, len(c_)-1) if c_[i] >= 24 and c_[i] == c_[max(0, i-5):i+6].max()]
    solid = W & ~q['shade']; D_ = info[1] if info else q.get('낱숫자') or []; fx_, RX = axis(D_, False, mm, mids(solid)); fy_, RY = axis(D_, True, mm, mids(solid.T))
    R['축척'].update({'쓴값': round(mm, 3), '쓴근거': why, '넓이근거': {k: {'축척': round(mm*z[0]/q['넓이축척'][1][0], 3)} for k, z in q['넓이축척'][2].items()} if q.get('넓이축척') else None, '두근거차이%': q['넓이축척'][1][2] and round(q['넓이축척'][1][2], 1) if q.get('넓이축척') else None}); A = lambda px: px*mm*mm/1e6
    ew = []; iw = []; bo = np.isin(sl, list(outer)+[0]) & ~block; bo = cv2.dilate((bo | np.isin(sl, [q for q in range(1, sl.max()+1) if q not in {sp[j] for j in ids} and (sl == q).sum()*mm*mm > 3e6])).astype(np.uint8), el(3)) > 0; un_ = cv2.dilate(body.astype(np.uint8), el(3)) > 0
    for a_, u_, o_ in ((solid, un_, bo), (solid.T, un_.T, bo.T)):
        d = np.diff(np.pad(a_.astype(np.int8), ((0, 0), (1, 1))), axis=1); p_, q_ = np.where(d == 1), np.where(d == -1)
        for y, a, b in zip(p_[0], p_[1], q_[1]):
            if 3 <= b-a <= 18 and 1 < a and b < a_.shape[1]-2: l_, r_ = (u_[y, a-1], o_[y, a-1]), (u_[y, b], o_[y, b]); (iw if l_[0] and r_[0] and not l_[1] and not r_[1] else ew if (l_[0] and r_[1]) or (r_[0] and l_[1]) else []).append(b-a)
    WT = {'안벽_화소': float(np.median(iw)) if iw else None, '외벽_화소': float(np.median(ew)) if ew else None}
    def crossed(i):
        m = fill(sl == i); k_ = max(cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea); x, y, w, h = cv2.boundingRect(k_); dk = cv2.dilate(((v < 200) & m & ~W).astype(np.uint8), el(5 if min(w, h) > 14 else 3)) > 0
        for e_ in np.arange(1.5, 12, .5):
            cs = cv2.approxPolyDP(k_, e_, True).reshape(-1, 2)
            if len(cs) <= 4: break
        if len(cs) != 3 and m.sum() > .9*w*h: cs = np.array([(x, y), (x+w-1, y), (x+w-1, y+h-1), (x, y+h-1)])
        n_, L = len(cs), 0
        for a in range(n_):
            for b_ in range(a+2, n_):
                if (b_+1) % n_ == a: continue
                t = np.linspace(.12, .88, 60)[:, None]; p_ = (cs[a]*(1-t)+cs[b_]*t).round().astype(int); L += dk[p_[:, 1], p_[:, 0]].mean() > .7
        return L >= 2 or (n_ == 3 and dk.sum() > .1*m.sum())
    halls = [a for a in range(1, sl.max()+1) if a not in outer and a not in unit0 and hall(a)]; hm_ = np.isin(sl, halls)
    def hallside(m, i):      # 벽 너머가 계단실 쪽이 더 많은 흰 칸
        d_ = (cv2.dilate(m.astype(np.uint8), el(int(th*2+3))) > 0) & ~m; return (d_ & hm_).sum() > .3*max(1, (d_ & body).sum()+(d_ & hm_).sum())
    # 나머지 둘러싸인 칸
    if q.get('글자다시'):      # 글자 획 같은 검은 점이 있는데 이름을 못 읽은 칸: 그 칸만 잘라 크게 다시 읽음
        import plan_ocr
        for i in range(1, sl.max()+1):
            m = sl == i
            if i in outer or i in unit0 or i in nm_of or A(m.sum()) < .8 or hall(i): continue
            ys_, xs_ = np.where(m); y0, y1, x0, x1 = ys_.min(), ys_.max()+1, xs_.min(), xs_.max()+1; e_ = cv2.erode(np.pad(m[y0:y1, x0:x1], 1).astype(np.uint8), el(5))[1:-1, 1:-1] > 0
            if (v[y0:y1, x0:x1][e_] < 100).sum() < 40: continue
            cr = np.full((y1-y0+40, x1-x0+40), 235, np.uint8); cr[20:-20, 20:-20] = np.where(e_, v[y0:y1, x0:x1], 235); tx_ = ''.join(fixword(re.sub('[^가-힣]', '', t[0])) for t in sorted(plan_ocr.read(cv2.cvtColor(cr, cv2.COLOR_GRAY2BGR), 4), key=lambda t: t[3]))
            if re.search('다용|도실|드레|스룸|파우|더룸|창고|실외|기실|보일|팬트|세탁|서재|알파|대피', tx_): names.append((tx_, (xs_ if m[(y0+y1)//2, (x0+x1)//2] else xs_[len(xs_)//2:len(xs_)//2+1]).mean(), (ys_ if m[(y0+y1)//2, (x0+x1)//2] else ys_[len(ys_)//2:len(ys_)//2+1]).mean()))
    cells = []; cross = {}
    for k, o in enumerate(obj, 1):
        if o['무엇'] == '가위표': x0, y0, x1, y1 = o['자리']; z = sl[y0:y1, x0:x1].ravel(); z = z[z > 0]; o['칸'] = int(np.bincount(z).argmax()) if z.size else 0; cross[o['칸']] = cross.get(o['칸'], 0)+(x1-x0)*(y1-y0)
    for i in range(1, sl.max()+1):
        if i in {sp[j] for j in ids} or i in outer: continue
        m = sl == i; a = int(m.sum())
        if A(a) < .03: continue
        t = [n_ for n_, x, y in names if at(sl, x, y) == i]; J_ = ''.join(t); t = [next((w_ for k_, w_ in (('드레|스룸|레스', '드레스룸'), ('다용|용도|도실', '다용도실'), ('펜트|팬트', '펜트리'), ('실외기|외기', '실외기실'), ('파우|더룸', '파우더룸'), ('창고', '창고'), ('보일', '보일러실'), ('세탁', '세탁실'), ('전실', '전실'), ('계단', '계단실'), ('복도', '복도'), ('수납', '수납'), ('신발', '신발장'), ('화단', '화단')) if re.search(k_, J_)), '이름 읽기 불확실('+J_[:6]+')')] if J_ else []; gray = np.isin(c[m], (7,)).mean() > .4; X_ = cross.get(i, 0) > .5*a or A(a) < 6 and crossed(i); near_ = (nb & m).any(); kind = '세대밖'
        if i in SHW: kind, use = '세대안', '샤워 칸(문 표시 없음)'
        elif i in seen and i in via:
            fr = via[i]['옆']; f = next((p[1] for p in fr if p[0] != i), 0); fk = inn.get(f)
            wout = any(i in (o['옆'][0][0], o['옆'][1][0]) and {o['옆'][0][0], o['옆'][1][0]} & (outer | {0}) for o in ops if not o['호']); arc_ = bool(via[i]['호'])
            if t and t[0] not in ('전실', '계단실', '복도'): kind, use = '세대안', t[0]
            else: kind, use = '세대안', '지나가는 칸(용도 미확인)' if sum(1 for o in ops if o['호'] and i in (o['옆'][0][0], o['옆'][1][0]) and {o['옆'][0][0], o['옆'][1][0]} & unit0) > 1 else '다용도실(추정)' if fk == '마루' and (arc_ or wout) and A(a) > 1.2 else '발코니에 딸린 칸(용도 미확인)' if fk == '발코니' else '바깥 창 있는 칸(용도 미확인)' if wout else '수납 칸' if A(a) < 4 else '부속 칸(용도 미확인)'
        elif X_ and (near_ or (cv2.dilate(m.astype(np.uint8), el(int(th*2+3))) > 0)[np.isin(sl, [z['곳'] for z in cells if z['갈래'] == '막힌칸'])].any()): kind, use = '막힌칸', '가위표(설비 통로)'
        elif t: use = t[0]
        elif near_ and A(a) < 3 and front and i in [p[0] for p in front['옆']]: use = '현관문 바깥(전실·복도)'
        elif near_ and A(a) < 3 and any(o['옆'][0][0] == i and o['옆'][1][0] in outer|{0} or o['옆'][1][0] == i and o['옆'][0][0] in outer|{0} for o in ops): kind, use = '딸린칸', '바깥 창만 있는 칸(용도 미확인)'
        elif near_ and not gray and hallside(m, i): use = '계단실·복도에 딸린 칸'
        elif near_ and A(a) < 3: kind, use = '막힌칸', '이어진 문 없음(용도 미확인)'
        else: use = '현관문 바깥(전실·복도)' if front and i in [p[0] for p in front['옆']] else '계단실·승강기·복도'
        if green[m].mean() > .5: kind, use = '세대밖', '화단'
        cells.append({'곳': i, '갈래': kind, '용도': use, 'px': a})
    LEDGE, VAGUE = set(), []; G9 = plan_wall.STD['판매등급']['집밖_턱']
    for z in cells:      # 집 밖 턱(난간·화단 자리, 빈 곳): 드나드는 길이 창 띠 하나뿐이고, 문 부채꼴이 없고, 바탕이 희거나 가위표가 있고, 둘레가 집 밖에 닿은 칸은 칸이 아니라 창 바깥
        i = z['곳']; tt = [o for o in ops if i in (o['옆'][0][0], o['옆'][1][0])]
        if z['갈래'] != '세대안' or len(tt) != 1 or tt[0]['호'] or tt[0].get('접이문') or tt[0].get('버린호') or any(at(sl, x, y) == i for _, x, y in names): continue
        m = sl == i; w_, g_ = (c[m] == 8).mean(), (c[m] == 7).mean(); d_ = (cv2.dilate(m.astype(np.uint8), el(int(th*2+3))) > 0) & ~m & ~block; e_ = np.isin(sl[d_], list(outer)).mean() if d_.any() else 1.
        if not (w_ >= G9['흰_바탕'] and g_ < .1 or crossed(i)) or e_ < G9['못_가름']: continue
        if e_ < G9['집밖에_닿음']: VAGUE.append(f"{z['용도']} {A(m.sum()):.1f}㎡"); continue
        z.update({'갈래': '세대밖', '용도': '난간·화단 자리(집 밖)'}); LEDGE.add(i); seen.discard(i); tt[0].pop('칸문', None)
    kd = {z['곳']: z for z in cells if z['곳'] not in LEDGE}
    for o in ops:
        for p, u in (o['옆'], o['옆'][::-1]):
            if p[0] in kd and kd[p[0]]['갈래'] in ('막힌칸', '딸린칸') and u[0] in kd and kd[u[0]]['갈래'] == '세대밖' and '가위표' not in kd[p[0]]['용도']: kd[p[0]].update({'갈래': '세대밖', '용도': '전실·복도에 딸린 칸'})
    for k, o in enumerate(obj, 1):      # 방 안에 벽 없이 가는 선으로 그린 가위표: 벽 칸이 아니라 놓인 물건 자리. 바닥은 그대로 둠
        if o['무엇'] == '가위표' and o['칸'] in {sp[j] for j in ids}: a_ = A((hold == k).sum()); fk = inn.get(int(np.bincount(rm[hold == k]).argmax())); un.append(f"가는 선 가위표 자리 {a_:.2f}㎡({'주방 옆이라 냉장고 자리로 추정' if fk == '마루' else '용도'})")
    if any(r_.get('못나눔') for r_ in rooms): un.append('거실과 주방의 경계(벽이 없어 나누지 못함)')
    # 방 이름
    def named(i): return [n_ for n_, x, y in names if at(rm, x, y) == i]
    order = {'마루': 0, '침실': 1, '욕실': 3, '현관': 4, '발코니': 5}; cnt = {}; RS = []
    outside = lambda i: any(p[1] == i and (r[0] in outer or r[0] == 0 or inn.get(r[1]) == '발코니') for o in ops if not o.get('현관문') for p, r in (o['옆'], o['옆'][::-1]))
    for i in sorted(ids, key=lambda i: (order[inn[i]], -(rm == i).sum())):
        a = A((rm == i).sum()); N = ''.join(named(i)); k = inn[i]
        if k == '마루':
            kit = any(rm[y, x] == i for x, y in KP); kother = any(rm[y, x] != i for x, y in KP); has = ('거실' in N or '가족' in N or not N and i == main and not (kit and any('거실' in n_ for n_, _, _ in names)), '주방' in N or '식당' in N or kit)
            nm = '거실/침실' if '거실' in N and '침실' in N and not has[1] else '거실·주방' if all(has) or i == main and has[0] and not kother and not any('주방' in n_ or '식당' in n_ for n_, _, _ in names) else '주방·식당' if has[1] else '거실'
        elif k == '침실':
            wd_ = next((w_ for k_, w_ in (('침실|안방', None), ('서재', '서재'), ('알파', '알파룸'), ('가족', '가족실'), ('파우|더룸', '파우더룸'), ('드레|스룸|레스', '드레스룸')) if re.search(k_, N)), '') if N else ''
            nm = '거실/침실' if '거실' in N and '침실' in N else '드레스룸' if rooms[i-1].get('드레스룸') and not wd_ else wd_ if wd_ else '작은 방' if '침실' not in N and '안방' not in N and not outside(i) and (a < 4.2 or a < 8 and any('침실' in n_ for n_, _, _ in names)) else '침실'
        elif k == '발코니': nm = next((w_ for k_, w_ in (('다용|도실', '다용도실'), ('실외|기실', '실외기실'), ('세탁', '세탁실'), ('테라', '테라스')) if re.search(k_, N)), k) if '발코' not in N else k
        else: nm = k
        cnt[nm] = cnt.get(nm, 0)+1; RS.append([i, nm, cnt[nm]])
    idk = {}
    for z in RS: rooms[z[0]-1]['이름'] = z[1]+(f' {z[2]}' if cnt[z[1]] > 1 else '')
    if any(r_.get('드레스룸') for r_ in rooms): un.append('드레스룸 경계(벽·문 없이 트인 곳을 벽 사이 좁은 목에서 나눔 — 추정)')
    idk = {rooms[z[0]-1]['이름']: z[0] for z in RS}
    # ── 벡터로: 벽 = 그림의 검은 화소 다각형. 개구부 자리는 네모로 정확히 파냄
    x_, y_ = np.where(body.any(0))[0][0]-th, np.where(body.any(1))[0][-1]+1+th; w0 = th*mm; dl = 0.; ox, oy = float(fx_(x_)), float(fy_(y_)); from shapely import transform as tq_
    V = lambda g: tq_(g, lambda c_: np.c_[fx_(c_[:, 0])-ox, oy-fy_(c_[:, 1])]); r10 = lambda a: round(a/10)*10
    P = V(poly(block)).buffer(0); keep = body | np.isin(sl, [z['곳'] for z in cells if z['갈래'] != '세대밖' and z['곳'] > 0]) 
    n_s, l_s, z_s, _ = cc(cv2.morphologyEx(q['shade'].astype(np.uint8), cv2.MORPH_OPEN, el(5))); nb_ = cv2.dilate(body.astype(np.uint8), el(int(th*2.5)|1)) > 0
    for k in range(1, n_s):      # 집에 붙은 회색 기둥은 통째로 벽(방에서 멀어도 자르지 않음). 넓은 회색 면은 기둥이 아님
        if z_s[k][4]*mm*mm < 3e6 and max(z_s[k][2:4])*mm < 3000 and (l_s == k)[nb_].any(): keep |= l_s == k
    zone = cv2.dilate(keep.astype(np.uint8), el(int(round(th*2.2+240/mm))|1)) > 0
    # 벽 두께: 중심선은 그대로 두고 칸마다 테두리를 밀어 표준 두께로. 그림의 굵기는 두께가 아님
    from shapely.geometry import Point
    FR = V(box(0, 0, X, H)); fs_ = [g for g in getattr(FR.difference(P), 'geoms', [FR.difference(P)]) if g.area > 1]; of_ = [None]*len(fs_); kc_ = {z['곳']: z for z in cells}
    for i in range(1, sl.max()+1):
        if i in outer: continue
        m = sl == i
        if not m.any(): continue
        dt = cv2.distanceTransform(np.pad(m, 1).astype(np.uint8), cv2.DIST_L2, 5); y, x = np.unravel_index(dt.argmax(), dt.shape); pt = V(Point(x-.5, y-.5)); j = next((j for j, g in enumerate(fs_) if g.contains(pt)), None)
        if j is not None: of_[j] = i
    def kind_(i):
        if i is None: return '바깥'
        co = {inn[k] for k in ids if sp[k] == i}
        if co: return '발코니' if co == {'발코니'} else '욕실' if co == {'욕실'} else '방'
        z = kc_.get(i); return '공용' if z is None or z['갈래'] == '세대밖' and z['용도'] != '화단' and i not in LEDGE else '바깥' if z['갈래'] == '세대밖' else '칸'
    kd_ = [kind_(i) for i in of_]; FAC = []
    for o in ops:      # 바깥으로 난 창과 현관문이 있는 벽 줄. 같은 줄의 벽은 같은 종류로 봄
        so_ = [p_[0] for p_ in o['옆']]
        if any(a in outer or a == 0 or kc_.get(a, {}).get('갈래') == '세대밖' for a in so_): x0, y0, x1, y1 = o['자리']; p_ = V(Point((x0+x1)/2, (y0+y1)/2)); FAC.append((o['벽'], p_.y if o['벽'] == 'h' else p_.x, bool(o.get('현관문'))))
    small_ = (R['전용'] or 999) <= plan_wall.STD['벽']['경계벽']['창없는_바깥벽_전용까지']
    def side_(m_, n_):      # 바깥 벽 한 토막 → 외벽인지 옆집·복도와 맞닿은 벽인지
        k_ = 'h' if abs(n_[1]) > .98 else 'v' if abs(n_[0]) > .98 else None
        if not k_: return '외벽'
        z = [f for f in FAC if f[0] == k_ and abs(f[1]-(m_[1] if k_ == 'h' else m_[0])) < 420]
        return '외벽' if any(not f[2] for f in z) else '경계벽' if z or small_ else '외벽'
    NEW, WLOG = plan_wall.spaces(fs_, kd_, P, w0, R.get('준공'), side=side_); CEN, _ = plan_wall.spaces(fs_, kd_, P, w0, R.get('준공'), True); CENS = {i: g for i, g in zip(of_, CEN) if i}; P = FR.difference(unary_union(NEW)).buffer(0)
    def depth(cx, cy, hz):      # 개구부 가운데에서 벽 두께 방향으로 양쪽 칸까지
        from shapely.geometry import LineString
        r = []
        for sg in (-1, 1):
            ln = LineString([(cx, cy), (cx, cy+sg*500) if hz else (cx+sg*500, cy)]); d = min((ln.intersection(g).distance(Point(cx, cy)) for g in NEW if ln.intersects(g)), default=None)
            if d is None or d < 5: return None
            r.append((cy if hz else cx)+sg*d)
        return r
    incell = {z['곳'] for z in cells if z['갈래'] == '세대안'}; OPS = []; cut = []; ends = []; shut = {z['곳'] for z in cells if z['갈래'] in ('막힌칸', '딸린칸')}
    for o in ops:
        s = [p[0] for p in o['옆']]; r = [p[1] for p in o['옆']]
        if not any(z in seen or z in shut for z in s): continue
        x0, y0, x1, y1 = o['자리']; g = V(box(x0, y0, x1, y1)).bounds; g = [round(z, 1) for z in g]; hz = o['벽'] == 'h'; L, D = (g[2]-g[0], g[3]-g[1]) if hz else (g[3]-g[1], g[2]-g[0]); m0, m1 = (g[0]+g[2])/2, (g[1]+g[3])/2; dz = depth(m0, m1, hz)
        if dz: D = dz[1]-dz[0]; m0, m1 = (m0, sum(dz)/2) if hz else (sum(dz)/2, m1)
        L2, D2 = r10(L), max(30, r10(D))
        if L2 < 250: un.append(f'{L2}밀리 틈(문·창 여부)'); continue
        g = [m0-L2/2, m1-D2/2, m0+L2/2, m1+D2/2] if hz else [m0-D2/2, m1-L2/2, m0+D2/2, m1+L2/2]; nm = [rooms[k-1].get('이름') if k else None for k in r]; ck = [next((z['용도'] for z in cells if z['곳'] == a and a not in LEDGE), '바깥') for a in s]; nm = [a or b for a, b in zip(nm, ck)]; kin = [inn.get(k) for k in r]
        # 화면 위쪽(또는 왼쪽)이 옆[0]. 안쪽 = 현관문은 집 안, 창은 방 쪽, 그 밖은 문이 열려 들어가는 쪽
        inside = 0 if r[0] and not r[1] else 1 if r[1] and not r[0] else (0 if kin[1] == '발코니' else 1 if kin[0] == '발코니' else None); hinge = swing = None
        if o['호']:
            typ, way = '문', '여닫이'; sw = o['호'][0]; inside = inside if inside is not None else sw; swing = '안쪽' if sw == inside else '바깥쪽'; e = o['호'][1]
            # 안쪽에서 바라볼 때 왼쪽·오른쪽. 가로벽: 아래쪽(1)에서 위를 보면 왼쪽=L. 세로벽: 왼쪽(0)에서 오른쪽을 보면 왼쪽=위(L)
            same = (inside == 1) if hz else (inside == 0); hinge = {'L': '왼', 'R': '오른'}[e] if same else {'L': '오른', 'R': '왼'}[e]
        else:
            fold = 2 if o.get('접이문') else 0
            if o.get('칸문') or '수납 칸' in nm:
                for q_ in range(1, len(st)):
                    x, y, w, h, a = st[q_]
                    if 14 <= a <= 420 and min(w, h) >= 3 and max(w, h) <= 45 and .3 < a/(w*h) < .72 and x <= x1+12 and x+w >= x0-12 and y <= y1+12 and y+h >= y0-12 and not (x >= x0-1 and x+w <= x1+1 and y >= y0-1 and y+h <= y1+1): fold += 1
            if fold >= 2: typ, way = '문', '접이'
            elif o.get('칸문'): typ, way = '문', '미닫이' if o['창짝'] > 1 or L2 > 900 else '방식미확인'; o['창짝'] = max(o['창짝'], 2 if way == '미닫이' else 1); un.append(f'{nm[0]}–{nm[1]} 미닫이(기호가 창과 같아 드나드는 길로 보고 문으로 둠)')
            elif any(a in incell for a in s): typ, way = '창', '미닫이' if o['창짝'] > 1 else '방식미확인'
            elif all(kin) and '발코니' not in kin: typ, way = '문', '미닫이' if o['창짝'] > 1 else '방식미확인'
            elif '발코니' in kin and any(k and k != '발코니' for k in kin): typ, way = ('분합문', '미닫이') if o['창짝'] > 1 and L2 >= 1500 else ('창', '미닫이') if o['창짝'] > 1 else ('창', '방식미확인')
            else: typ, way = '창', '미닫이' if o['창짝'] > 1 else '방식미확인'
            inside = inside if inside is not None else (0 if kin[1] is None else 1)
        if o.get('현관문'): typ = '현관문'
        elif typ == '문' and '욕실' in kin: typ = '욕실문'
        elif typ == '문' and (o.get('칸문') and any(a in incell for a in s) or '수납 칸' in nm): typ = '수납문'
        elif typ == '문' and '발코니' in kin: typ = '발코니문'
        elif typ == '문' and any(green[sl == a].mean() > .3 for a in s if a and a not in unit0): typ = '외부문'
        elif typ == '문': typ = '방문'
        if way == '방식미확인' and L2 >= 1500 and typ == '창': way = '미닫이'; o['창짝'] = 2; typ = '분합문' if '발코니' in kin and any(k and k != '발코니' for k in kin) else typ; un.append(f'{nm[0]}–{nm[1]} {typ} 짝 수(눈금이 흐려 2짝으로 둠)')
        if way == '방식미확인': un.append(f"{nm[0]}–{nm[1]} {typ} 여는 방식")
        gp = (x1-x0) if hz else (y1-y0); rd = r10(gp*mm); wd = '표준' if way == '여닫이' else '그림'
        dir_ = ([(0, 1), (0, -1)] if hz else [(-1, 0), (1, 0)])[inside]      # 안쪽을 가리키는 방향(위가 +y)
        e_ = 3*mm+dl; ends.append(box(g[0]-e_, g[1], g[2]+e_, g[3]) if hz else box(g[0], g[1]-e_, g[2], g[3]+e_)); cut.append(box(*g)); OPS.append({'읽은폭': rd, '틈_화소': int(gp), '폭기준': wd, '적용근거': f'축척으로 환산(벽 틈 {int(gp)}화소)', '두짝문': bool(o.get('두짝문')), '종류': typ, '방식': way, '경첩': hinge, '열림': swing, '폭': L2, '두께': D2, '자리': [round(z, 1) for z in g], '벽': '가로' if hz else '세로', '안쪽': list(dir_), '짝': max(1, min(6, o['창짝'])) if way == '미닫이' else (2 if way == '접이' and L2 < 1000 else 4 if way == '접이' else 1), '_곳': s, '_칸': s, '잇는곳': nm, '안방': nm[inside], '밖방': nm[1-inside]})
    # 표준 폭으로 넓힐 때: 경첩 쪽을 두고 손잡이 쪽으로, 자리가 없으면 반대쪽으로. 벽이 이어지고 양옆에 다른 벽·개구부가 없는 만큼만
    WALL0 = P.union(unary_union(ends).buffer(1) if ends else Polygon())
    for n_, o in enumerate(OPS):
        if o['방식'] != '여닫이': continue
        x0, y0, x1, y1 = o['자리']; hz = o['벽'] == '가로'; a0, a1 = (x0, x1) if hz else (y0, y1); b0, b1 = (y0, y1) if hz else (x0, x1); std_w = plan_wall.STD['문'][o['종류']]['폭']; std_w = max(std_w, round(o['읽은폭']/50)*50, 1200) if o['두짝문'] else std_w; two_ = o['두짝문']; oth = unary_union([c_ for m_, c_ in enumerate(cut) if m_ != n_]+[Polygon()]); mk_ = lambda u, w, lo, hi: box(u, lo, w, hi) if hz else box(lo, u, hi, w)
        def free_(u, w):
            g = mk_(u, w, b0, b1); base_ = WALL0.union(cut[n_]).buffer(2, join_style=2); t2 = (b1-b0)*.3; g2 = mk_(u, w, b0+t2, b1-t2); return u < w and g2.difference(base_).area < .02*g2.area and g.buffer(60).intersection(oth).area < 1 and mk_(u+15, w-15, b0-300, b0-140).intersection(WALL0).area < 1500 and mk_(u+15, w-15, b1+140, b1+300).intersection(WALL0).area < 1500
        best = None
        for want in range(std_w, max(550, std_w-300)-1, -50):      # 자리가 모자라면 50씩 줄임
            grow_ = want-(a1-a0)
            for q_ in sorted(range(0, 21), key=lambda q: abs(q-10)):      # 가운데에서 먼저, 안 되면 한쪽으로
                u, w = a0-grow_*q_/20, a1+grow_*(1-q_/20)
                if free_(u, w): best = (u, w); break
            if best: break
        if best: o['자리'] = [round(z, 1) for z in (mk_(*best, b0, b1)).bounds]; o['폭'] = want; cut[n_] = box(*o['자리']); o['적용근거'] = f"표준값 {std_w}"+('(두 짝 문이라 읽은 값과 견줌)' if two_ else '') if want == std_w else f"표준값 {std_w} 자리가 모자라 {want}"
        else: o['적용근거'] = f"표준값 {std_w} 자리가 없어 그림대로 {o['폭']}"
    for n_ in {rooms[i-1]['이름'] for i in ids if inn[i] == '발코니'}:      # 드나드는 문이 따로 없는 발코니: 방 쪽 가장 넓은 미닫이가 드나드는 문
        mine = [o for o in OPS if n_ in o['잇는곳']]
        if not any(o['종류'] in ('분합문', '발코니문') for o in mine):
            c_ = [o for o in mine if o['종류'] == '창' and o['방식'] == '미닫이' and all(any(a == rooms[i-1]['이름'] for i in ids) for a in o['잇는곳'])]
            if c_: b_ = max(c_, key=lambda o: o['폭']); b_['종류'] = '분합문'; un.append(f"{n_} 드나드는 문({b_['폭']}밀리 미닫이로 추정)")
    cutu = unary_union(cut) if cut else Polygon(); wl_ = P.buffer(e_ if cut else 0, join_style=2); P = P.union(unary_union(ends).intersection(wl_)).difference(cutu) if cut else P      # 개구부 양 끝을 벽에 붙임(벽 두께 안에서만)
    Z = V(poly(zone)); P = P.buffer(0); inW = P.intersection(Z).buffer(0); outW = P.difference(Z).buffer(0); thin = [g for g in getattr(outW, 'geoms', [outW]) if not g.is_empty and g.buffer(-(w0-2*dl)*.3).is_empty]; inW = unary_union([inW, *[g.buffer(.5, join_style=2) for g in thin]]).buffer(0) if thin else inW; outW = outW.difference(inW); sm = inW.buffer(-24, join_style=2).buffer(48, join_style=2).buffer(-24, join_style=2).difference(cutu).buffer(0); sm = unary_union([g for g in getattr(sm, 'geoms', [sm]) if g.area > 3000]); big_n = lambda w_: sum(1 for g in getattr(box(*V(box(0, 0, X, H)).bounds).difference(unary_union([w_, outW, cutu])), 'geoms', []) if g.area > 3e4); inW = sm if big_n(sm) == big_n(inW) else inW; P = unary_union([inW, outW]); solid_ = P.union(cutu); solid_ = P.union(cutu)
    free = V(box(0, 0, X, H)).difference(solid_); fp = [g for g in getattr(free, 'geoms', [free])]; from shapely.geometry import Point
    def space(i):
        m = sl == i; dt = cv2.distanceTransform(np.pad(m, 1).astype(np.uint8), cv2.DIST_L2, 5); y, x = np.unravel_index(dt.argmax(), dt.shape); p = V(Point(x-.5, y-.5)); return next((g for g in fp if g.contains(p)), None)
    out = []; LOSTR = []
    for s in sorted({sp[i] for i in ids}):
        g = space(s); L = [i for i in ids if sp[i] == s]
        if g is None: un.append('방 바깥 테두리 하나를 만들지 못함'); LOSTR += [rooms[i-1]['이름'] for i in L]; continue
        L.sort(key=lambda i: (rm == i).sum())
        for n_, i in enumerate(L):
            p = g if n_ == len(L)-1 else (lambda z: z.intersection(g) if z is not None else Polygon())(V(poly(cv2.morphologyEx((rm == i).astype(np.uint8), cv2.MORPH_CLOSE, el(5)), 2.)))
            p = p.buffer(0)
            if p.is_empty or p.area < 1e4: un.append(f"{rooms[i-1]['이름']} 테두리를 만들지 못함"); LOSTR.append(rooms[i-1]['이름']); continue
            g = g.difference(p) if n_ < len(L)-1 else g; p = max(getattr(p, 'geoms', [p]), key=lambda z: z.area)
            out.append({'이름': rooms[i-1]['이름'], '갈래': inn[i], '다각형': [list(map(lambda c_: [round(c_[0], 1), round(c_[1], 1)], r.coords[:-1])) for r in (p.exterior, *p.interiors)], '넓이': round(p.area/1e6, 2), '표기': rooms[i-1].get('표기'), '_g': p})
    seq = {z[0]: k for k, z in enumerate(RS)}; nmk = {rooms[i-1]['이름']: seq[i] for i in seq}; out.sort(key=lambda r: nmk[r['이름']])
    CE = []
    for z in cells:
        g = space(z['곳']) if z['곳'] > 0 else V(box(*obj[-z['곳']-1]['자리']))
        if g is None: continue
        CE.append({'갈래': z['갈래'], '용도': z['용도'], '발코니쪽': any(p_[0] == z['곳'] and inn.get(u_[1]) == '발코니' for o in ops for p_, u_ in (o['옆'], o['옆'][::-1])), '넓이': round(g.area/1e6, 2), '다각형': [[[round(a, 1), round(b, 1)] for a, b in g.exterior.coords[:-1]]]})
    R['방'] = out; R['칸'] = CE; R['개구부'] = OPS; R['벽'] = rings(inW); R['세대밖_벽'] = rings(outW)
    # ── 고정 기구
    fx = []; G = {r['이름']: r['_g'] for r in out}; idn = {i: rooms[i-1]['이름'] for i in ids}
    def put(kind, room, bx, **k): g = V(box(*bx)).bounds; fx.append({'종류': kind, '방': room, '자리': [round(z, 1) for z in g], **k})
    def rects(m, lo=300, hi=1000):      # 조리대·장을 벽 따라 놓인 네모들로 나눔
        m = m.copy().astype(np.uint8); got = []; a0 = m.sum()
        while m.sum() > .06*a0 and len(got) < 6:
            best = (0, None); hgt = np.zeros(m.shape[1], int)
            for y in range(m.shape[0]):
                hgt = (hgt+1)*(m[y] > 0); stk = []
                for x in range(m.shape[1]+1):
                    hh = hgt[x] if x < m.shape[1] else 0; s0 = x
                    while stk and stk[-1][1] >= hh:
                        s0, h0 = stk.pop(); a = h0*(x-s0)
                        if a > best[0]: best = (a, (s0, y-h0+1, x, y+1))
                    stk.append((s0, hh))
            if best[1] is None: break
            x0, y0, x1, y1 = best[1]; m[y0:y1, x0:x1] = 0
            if min(x1-x0, y1-y0)*mm >= lo*.8: got.append(best[1])
        return got
    groups = {}
    for k, o in enumerate(obj, 1):
        m = hold == k; a = m.sum()
        if o['무엇'] == '가위표' or not a: continue
        i = int(np.bincount(rm[m]).argmax())
        if i not in inn or not np.isin(sl[m], sp[i]).any(): continue
        rk = inn[i]
        if o['무엇'].startswith('빗금') or rk != '욕실': 
            if any(m[z[1]:z[3], z[0]:z[2]].mean() > .3 for z in HOB+SNK): groups.setdefault(('조리대', i), np.zeros(m.shape, bool)); groups[('조리대', i)] |= m; continue
            e = cv2.dilate(m.astype(np.uint8), el(7)) > 0; e = e & ~m & (label > 0); w = np.bincount(label[e], minlength=len(rooms)+1) if e.any() else np.zeros(len(rooms)+1, int); ent_ = sum(w[j] for j in ent)
            if (o.get('현관') or ent and ent_ > .25*max(1, w.sum())) and o['무엇'] != '갈색 조리대': g_ = ('신발장', ent[0] if ent else o['현관'])
            elif o['무엇'] == '빗금?' and a*mm*mm < 250000: continue
            elif o['무엇'] == '빗금': g_ = ('붙박이장' if rk == '침실' else '수납장', i)
            elif rk == '마루': g_ = ('조리대', i)
            elif rk == '침실': g_ = ('붙박이장', i) if A(a) > .3 else None
            else: g_ = None
            if g_: groups.setdefault(g_, np.zeros(m.shape, bool)); groups[g_] |= m if o['무엇'] != '빗금' else (lambda z: (z.__setitem__((slice(o['자리'][1], o['자리'][3]), slice(o['자리'][0], o['자리'][2])), True), z)[1])(np.zeros(m.shape, bool))
    for (kd, i), m in groups.items():
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, el(13)) > 0; m &= ~block; n, l, z, _ = cc(m)
        for k in range(1, n):
            x, y, w, h, a = z[k]
            if A(a) < (.45 if kd == '조리대' else .12): continue
            f = fill(l[y:y+h, x:x+w] == k)
            f = cv2.morphologyEx(f.astype(np.uint8), cv2.MORPH_OPEN, el(max(3, int(250/mm)))) > 0; RR = rects(f)
            for r in RR:
                nm_ = kd
                if kd == '조리대':
                    z_ = v[y+r[1]:y+r[3], x+r[0]:x+r[2]]; z_ = z_ if z_.shape[0] >= z_.shape[1] else z_.T; ln_ = np.where((z_[:, 3:-3] < 190).mean(1) > .9)[0]; ln_ = [q for q in ln_ if 8 < q < z_.shape[0]-8]; nl_ = sum(1 for a, q in enumerate(ln_) if a == 0 or q-ln_[a-1] > 5); nm_ = '주방장' if nl_ >= 2 else '하부장'
                    if nm_ == '주방장': nl_msg = f'{idn[i]} 칸 나뉜 긴 장의 종류({nl_+1}칸 — 싱크대인지 냉장고장·키큰장인지 알 수 없음)'
                put(nm_, idn[i], (x+r[0], y+r[1], x+r[2], y+r[3]), **({'메모': nl_msg} if nm_ == '주방장' else {}))
    # 개수대·가열대는 기호로 직접 찾은 자리. 조리대를 못 찾았으면 기호에서 벽까지를 조리대로 봄
    cn = lambda f: box(*f['자리']); KS = [('개수대', z) for z in SNK]+[('가열대', z) for z in HOB]
    for kd, z in KS:
        i = int(np.bincount(rm[z[1]:z[3], z[0]:z[2]].ravel()).argmax())
        if i not in inn: continue
        g = box(*V(box(*z)).bounds); hit_ = [f for f in fx if f['종류'] in ('하부장', '주방장', '신발장', '수납장', '붙박이장') and cn(f).intersection(g).area > .35*g.area]
        for f in hit_: f['종류'] = '하부장'
        if not hit_:
            x0, y0, x1, y1 = z; gp_ = {}
            for nm_, (dx, dy) in {'왼': (-1, 0), '오른': (1, 0), '위': (0, -1), '아래': (0, 1)}.items():
                x, y, c_ = (x0+x1)//2+dx*(x1-x0)//2, (y0+y1)//2+dy*(y1-y0)//2, 0
                while 0 <= x < X and 0 <= y < H and not block[y, x] and c_ < 60*sym: x += dx; y += dy; c_ += 1
                gp_[nm_] = c_
            ok_ = ('위', '아래') if (x1-x0) > (y1-y0) else ('왼', '오른') if (y1-y0) > (x1-x0) else tuple(gp_); w_ = min(ok_, key=lambda q_: gp_[q_]); e1 = 5*sym; q_ = gp_[w_]
            bx = (x0-8*sym, y0-q_, x1+8*sym, y1+e1) if w_ == '위' else (x0-8*sym, y0-e1, x1+8*sym, y1+q_) if w_ == '아래' else (x0-q_, y0-8*sym, x1+e1, y1+8*sym) if w_ == '왼' else (x0-e1, y0-8*sym, x1+q_, y1+8*sym)
            put('하부장', idn[i], bx, 추정=True); un.append(f'{idn[i]} 조리대 길이({kd} 자리만 보이고 조리대 테두리를 찾지 못함)')
        put(kd, idn[i], z)
    ct = [f for f in fx if f['종류'] in ('하부장', '신발장', '수납장') and inn.get({v_: k_ for k_, v_ in idn.items()}.get(f['방'])) in ('마루', '현관')]; ok_ = [f for f in ct if any(k['종류'] in ('개수대', '가열대') and cn(k).intersection(cn(f)).area > .3*cn(k).area for k in fx)]; go_ = list(ok_)
    while go_:      # 싱크대와 맞닿아 이어진 장은 싱크대
        a_ = go_.pop()
        for f in ct:
            if not any(f is z for z in ok_) and f['종류'] != '신발장' and cn(f).distance(cn(a_)) < 60: ok_.append(f); go_.append(f)
    for f in ct:
        if any(f is z for z in ok_): f['종류'] = '하부장'
        elif f['종류'] == '하부장': f['종류'] = '수납장'; un.append(f"{f['방']} 붙박이 장의 종류(싱크대와 떨어져 있어 수납장으로 둠)")
    ODD = []
    # 욕실 기구: 흰 칸 조각의 크기·모양(문 부채꼴로 잰 기호 배율로 나눈 값)
    sym = q['sym']
    for i in [j for j in ids if inn[j] == '욕실']:
        m = sl == sp[i]; L = []; arcb = [a[2] for a in q['arcs']]
        nw, lw, sw, _ = cc((s_ < 20) & (v >= 205) & m & (c != 4))
        for k in range(1, nw):
            x, y, w, h, a = sw[k]; lo, hi = sorted((w*mm, h*mm)); f = a/(w*h)
            if any(min(x+w, X0+W0)-max(x, X0) > .8*w and min(y+h, Y0+H0)-max(y, Y0) > .8*h for X0, Y0, W0, H0 in arcb): continue
            L.append((x, y, w, h, a, lo, hi, f, k))
        inb = lambda a, b: b[0] <= a[0] and b[1] <= a[1] and b[0]+b[2] >= a[0]+a[2] and b[1]+b[3] >= a[1]+a[3]; ys_, xs_ = np.where(m); rw, rh = np.ptp(xs_)+1, np.ptp(ys_)+1; tub = None; g_ = int(th*.8)+2
        for z in sorted(L, key=lambda z: -z[4]):      # 욕조: 벽에 두 면 넘게 닿은 흰 테두리와 그 안의 긴 물통. 크기는 방과 기호 배율에 견줌
            lo_, hi_ = sorted(z[2:4])
            if tub or not (z[7] > .78 and hi_ >= 22 and (1.08 < hi_/lo_ < 4.6 or hi_ >= 50*sym and hi_/lo_ < 4.6) and (hi_ >= 36*sym or hi_ >= .5*min(rw, rh)) and lo_ >= .14*min(rw, rh)): continue
            for w in L:
                if w is z or not inb(z, w) or w[2]*w[3] < 1.12*z[2]*z[3] or max(w[2]/z[2], w[3]/z[3]) > 2.6: continue
                x, y, a_, b_ = w[:4]; f = lambda q_: q_.size and q_.mean() > .45; sd = [f(block[y:y+b_, max(0, x-g_):x].any(1)), f(block[y:y+b_, x+a_:x+a_+g_].any(1)), f(block[max(0, y-g_):y, x:x+a_].any(0)), f(block[y+b_:y+b_+g_, x:x+a_].any(0))]
                if sum(map(bool, sd)) >= (1 if 1.8 < hi_/lo_ < 4.2 and hi_ >= 44*sym else 2): tub = w; put('욕조', idn[i], (x, y, x+a_, y+b_)); break
        L = [z for z in L if not tub or not (z[0] >= tub[0]-1 and z[1] >= tub[1]-1 and z[0]+z[2] <= tub[0]+tub[2]+1 and z[1]+z[3] <= tub[1]+tub[3]+1)]
        # 변기·세면대: 크기가 아니라 생김새로 가름. 변기(가) = 흰 몸통 안에 작은 네모(물내림), 세면대 = 둥근 칸 안에 배수구 점·꼭지, 변기(나) = 속이 빈 타원 + 벽 쪽 물통
        def basin(sy):
            px = lambda z: (min(z[2], z[3])/sy, max(z[2], z[3])/sy); ar_ = lambda z: z[4]/sy/sy; hz_ = False
            btn = [z for z in L if 1.9 <= px(z)[0] <= 10 and 4.5 <= px(z)[1] <= 19 and 1.2 < px(z)[1]/px(z)[0] < 4.2 and z[7] >= .74 and ar_(z) >= 9 and min(z[2], z[3]) >= 2 and any(w is not z and w[0] < z[0] and w[1] < z[1] and w[0]+w[2] > z[0]+z[2] and w[1]+w[3] > z[1]+z[3] for w in L)]
            round_ = []
            for z in L:
                if not (8 <= px(z)[0] and 11 <= px(z)[1] <= 34 and px(z)[1]/px(z)[0] < 1.9 and z[7] > .45): continue
                hm = np.zeros((z[3], z[2]), np.uint8); cs = max(cv2.findContours((lw[z[1]:z[1]+z[3], z[0]:z[0]+z[2]] == z[8]).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea); cv2.drawContours(hm, [cv2.convexHull(cs)], -1, 1, -1); hf = hm.sum()/(z[2]*z[3]); e_ = cv2.erode(np.pad(hm, 1), el(3 if min(z[2], z[3]) < 14 else 5))[1:-1, 1:-1] > 0; dk_ = float((v[z[1]:z[1]+z[3], z[0]:z[0]+z[2]][e_] < 170).mean()) if e_.any() else 0
                if .66 < hf < .95: round_.append((*z, hf, dk_))
            B = Tn = None; has = [z for z in btn if not any(inb(z, r) and px(r)[1] > 36 and r[7] > .8 for r in L)]; bowl_ = [z for z in round_ if any(inb(b_, z) and .03*z[4] < b_[4] for b_ in has)]
            rs_ = [z for z in round_ if z not in bowl_]; dot = [z for z in rs_ if z[10] >= .013 and .7 < z[9]]; clean = [z for z in rs_ if z[10] < .013 and z[7] > .7 and z[9] > .72]; oval = [z for z in clean if px(z)[1] >= 1.12*px(z)[0]]
            basin.dots = dot
            if dot: B = max(dot, key=lambda z: z[4])
            if oval and B: Tn = max(oval, key=lambda z: z[4]); hz_ = Tn[2] > Tn[3]      # 속이 빈 타원이 따로 있으면 변기(나). 세면대 꼭지 조각을 물내림으로 보지 않음
            else:
                has = [z for z in has if not any(min(z[0]+z[2], r[0]+r[2]) > max(z[0], r[0])-1 and min(z[1]+z[3], r[1]+r[3]) > max(z[1], r[1])-1 for r in dot)]
                if has: Tn = max(has, key=lambda z: z[4]); hz_ = Tn[2] < Tn[3]
                elif oval: Tn = max(oval, key=lambda z: z[4]); hz_ = Tn[2] > Tn[3]
                if not B: c_ = [z for z in clean if z is not Tn]; B = max(c_, key=lambda z: z[4]) if c_ else None
            return B, Tn, hz_
        B, Tn, hz_ = basin(sym); ovl = lambda a, b: a is not None and b is not None and min(a[0]+a[2], b[0]+b[2]) > max(a[0], b[0]) and min(a[1]+a[3], b[1]+b[3]) > max(a[1], b[1])
        BB = [basin.dots[k] for k in range(len(basin.dots))] if hasattr(basin, 'dots') else []
        for f_ in (1.5, .72):      # 하나라도 못 찾으면 한 단계 크거나 작은 기호로 다시 봄
            if B is not None and Tn is not None: break
            B2, T2, h2_ = basin(sym*f_)
            if B is None and Tn is None: B, Tn, hz_ = B2, T2, h2_
            elif B is None and B2 is not None and T2 is not None and not ovl(B2, Tn): B = B2
            elif Tn is None and T2 is not None and B2 is not None and not ovl(T2, B): Tn, hz_ = T2, h2_
        near4 = lambda z, k: k is not None and min(z[0]+z[2], k[0]+k[2])-max(z[0], k[0]) > -4 and min(z[1]+z[3], k[1]+k[3])-max(z[1], k[1]) > -4
        if any(z[4] > .05*m.sum() and not near4(z, B) and not near4(z, Tn) for z in L): ODD.append(idn[i])
        if B: put('세면대', idn[i], (B[0], B[1], B[0]+B[2], B[1]+B[3]), 원래=[int(a) for a in (B[0], B[1], B[0]+B[2], B[1]+B[3])])
        for z in BB if B else []:      # 나란한 두 번째 세면대
            if z[8] != B[8] and not ovl(z, B) and not ovl(z, Tn) and .7 < z[4]/B[4] < 1.4 and .8 < max(z[2:4])/max(B[2:4]) < 1.25: put('세면대', idn[i], (z[0], z[1], z[0]+z[2], z[1]+z[3]), 원래=[int(a) for a in (z[0], z[1], z[0]+z[2], z[1]+z[3])], 둘째=True); break
        if Tn: put('변기', idn[i], (Tn[0], Tn[1], Tn[0]+Tn[2], Tn[1]+Tn[3]), 축='가로' if hz_ else '세로', 원래=[int(a) for a in (Tn[0], Tn[1], Tn[0]+Tn[2], Tn[1]+Tn[3])])
        ys_, xs_ = np.where(m); X0, X1, Y0, Y1 = xs_.min(), xs_.max(), ys_.min(), ys_.max(); got_ = False
        for ver in (True, False):
            A2 = v if ver else v.T; C2 = (c == 4) if ver else (c == 4).T; M2 = m if ver else m.T; lo_, hi_, a0, a1 = (X0, X1, Y0, Y1) if ver else (Y0, Y1, X0, X1)
            for q_ in range(lo_+8, hi_-8):
                col = np.where(M2[a0:a1+1, q_])[0]
                if got_ or len(col) < 20: continue
                g0, g1 = a0+col[0], a0+col[-1]+1; dk_ = A2[g0:g1, q_-1:q_+2].min(1) < 190
                if dk_.mean() < .93 or C2[g0:g1, q_-7:q_-3].mean() < .45 or C2[g0:g1, q_+4:q_+8].mean() < .45: continue
                got_ = True; put('샤워 칸막이', idn[i], (q_-.4, g0, q_+.4, g1) if ver else (g0, q_-.4, g1, q_+.4)); un.append(f'{idn[i]} 샤워 칸막이의 문 위치와 여는 방식')
        for nm_, ok in (('세면대', B), ('변기', Tn), ('욕조', tub)):
            if not ok: no.append(f'{idn[i]} {nm_}(그림에 없거나 알아보지 못함)')
    for f in fx:      # 개수대·가열대가 얹힌 장은 싱크대. 아무것도 얹히지 않은 칸 나뉜 장만 종류 미확인
        if f['종류'] != '주방장': continue
        memo_ = f.pop('메모', None)
        if any(k['종류'] in ('개수대', '가열대') and box(*k['자리']).intersection(box(*f['자리'])).area > .5*box(*k['자리']).area for k in fx): f['종류'] = '하부장'
        elif memo_: un.append(memo_)
    # 뒷면(벽 쪽) 방향과 기준점
    for f in fx:
        x0, y0, x1, y1 = f['자리']; cx, cy = (x0+x1)/2, (y0+y1)/2; g = G[f['방']]; w = x1-x0; h = y1-y0; P_ = inW.union(outW).union(cutu); g_in = g.buffer(-60)
        if not g.contains(Point(cx, cy)) and not g_in.is_empty and f['종류'] in ('변기', '세면대', '욕조'):      # 벽을 표준 두께로 넓히며 기호 중심이 벽 속에 들어간 것: 방 안 가장 가까운 자리로 옮김
            from shapely.ops import nearest_points
            n_ = nearest_points(g_in, Point(cx, cy))[0]; dx, dy = n_.x-cx, n_.y-cy; x0, x1, y0, y1 = x0+dx, x1+dx, y0+dy, y1+dy; cx, cy = n_.x, n_.y; f['자리'] = [round(z, 1) for z in (x0, y0, x1, y1)]
        from shapely.geometry import LineString
        dist = {}
        for d_, (ux, uy, half) in {'왼': (-1, 0, w/2), '오른': (1, 0, w/2), '아래': (0, -1, h/2), '위': (0, 1, h/2)}.items():
            ry = LineString([(cx, cy), (cx+ux*4000, cy+uy*4000)]).intersection(P_); dist[d_] = max(0, (0 if ry.is_empty else ry.distance(Point(cx, cy)))-half) if not ry.is_empty else 4000
        f['벽까지'] = {k: round(z) for k, z in dist.items()}; lg = ('아래', '위') if w >= h else ('왼', '오른')
        if f['종류'] in ('하부장', '주방장', '신발장', '붙박이장', '수납장', '욕조'): c_ = lg if max(w, h) > 1.15*min(w, h) or min(dist[k] for k in lg) < 60 else tuple(dist); f['뒤'] = min(c_, key=lambda k: dist[k])
        else: c_ = {'가로': ('왼', '오른'), '세로': ('아래', '위')}.get(f.get('축'), tuple(dist)); f['뒤'] = min(c_, key=lambda k: dist[k])
    for f in fx:      # 개수대·가열대는 얹힌 조리대의 뒤쪽을 따름
        if f['종류'] in ('개수대', '가열대'):
            b_ = box(*f['자리']); u = [k for k in fx if k['종류'] == '하부장' and box(*k['자리']).intersects(b_)]
            if u: f['뒤'] = max(u, key=lambda k: box(*k['자리']).intersection(b_).area)['뒤']
    K_ = plan_wall.STD['기구']; STD = {k: (K_[k]['폭'], K_[k]['깊이']) for k in ('변기', '세면대', '개수대', '가열대')}
    for f in fx:      # 욕조·조리대: 그림에서 잰 값이 규격 범위면 그 값, 아니면 가까운 규격(뒤쪽 벽과 가까운 옆벽을 붙잡고 줄이거나 늘림)
        if f['종류'] not in ('욕조', '하부장'): continue
        x0, y0, x1, y1 = f['자리']; k = f['뒤']; ho = k in ('위', '아래'); g = f['벽까지']; L_, D_ = (x1-x0, y1-y0) if ho else (y1-y0, x1-x0); a0, a1, ga, gb = (x0, x1, g['왼'], g['오른']) if ho else (y0, y1, g['아래'], g['위']); note = []
        if f['종류'] == '욕조':
            lo, hi = K_['욕조']['길이']; tot = L_+(ga if ga < 150 else 0)+(gb if gb < 150 else 0); a0 -= ga if ga < 150 else 0; a1 += gb if gb < 150 else 0; want = min(max(tot, lo), hi)
            if lo-50 <= tot <= hi+50: note.append(f'길이 그림 {round(tot)}')
            elif tot > hi: note.append(f'길이 그림 {round(tot)}, 규격 {hi} 넘어 규격으로'); (a0, a1) = (a0, a0+hi) if ga <= gb else (a1-hi, a1)
            else: note.append(f'길이 그림 {round(tot)}, 규격 {lo}보다 짧지만 자리에 맞춰 그림대로')
            dw = K_['욕조']['폭']; dw = D_ if 650 <= D_ <= 850 else dw; note.append(f'폭 그림 {round(D_)}'+('' if dw == D_ else f', 규격 {dw}으로'))
        else: dw = D_ if 550 <= D_ <= 700 or not 350 < D_ < 1100 else K_['하부장']['깊이']; note.append(f'길이 그림 {round(L_)} · 깊이 그림 {round(D_)}'+('' if dw == D_ else f', 규격 {dw}으로'))
        gk = g[k] if g[k] < 160 else 0; yb = {'위': y1+gk, '아래': y0-gk, '오른': x1+gk, '왼': x0-gk}[k]
        f['자리'] = [round(z, 1) for z in ([a0, yb-dw, a1, yb] if k == '위' else [a0, yb, a1, yb+dw] if k == '아래' else [yb-dw, a0, yb, a1] if k == '오른' else [yb, a0, yb+dw, a1])]; f['크기근거'] = ' · '.join(note)
    WL_ = inW.union(outW).union(cutu)
    for f in fx:      # 벽을 표준 두께로 넓혀 장·욕조가 벽에 파묻힌 만큼: 뒤쪽은 몸통째 밀어 내고 양 끝은 자름
        if f['종류'] not in ('하부장', '주방장', '신발장', '붙박이장', '수납장', '욕조'): continue
        b_ = list(f['자리']); k = f['뒤']; bi = {'왼': 0, '아래': 1, '오른': 2, '위': 3}[k]
        def sunk(i):      # 그 변이 벽 속으로 들어간 깊이(변 길이의 60%가 벽에 닿는 동안)
            sg = 1 if i < 2 else -1; n_ = 0
            while n_ < 260:
                c_ = b_[i]+sg*n_; st_ = [b_[0]+30, b_[1]+30, b_[2]-30, b_[3]-30]; st_[i % 2], st_[i % 2+2] = sorted((c_, c_+sg*10)); g = box(*st_)
                if g.area < 1 or g.intersection(WL_).area < .6*g.area: break
                n_ += 10
            return sg*n_ if n_ < 260 else 0
        d = sunk(bi); b_[bi % 2] += d; b_[bi % 2+2] += d
        for i in {0, 1, 2, 3}-{bi, (bi+2) % 4}: b_[i] += sunk(i)
        if min(b_[2]-b_[0], b_[3]-b_[1]) >= 200: f['자리'] = [round(z, 1) for z in b_]
    for f in fx:      # 평면도 기호는 위치만 뜻이 있고 크기는 실제가 아님 → 표준 크기로 벽(또는 조리대 뒤)에 맞춤
        if f['종류'] not in STD: continue
        W_, D_ = STD[f['종류']]; x0, y0, x1, y1 = f['자리']; cx, cy = (x0+x1)/2, (y0+y1)/2; k = f['뒤']; gap = f['벽까지'][k]; lim = None
        if f['종류'] in ('개수대', '가열대'):
            b_ = box(*f['자리']); u = [z for z in fx if z['종류'] == '하부장' and box(*z['자리']).intersects(b_)]
            if not u: continue
            lim = max(u, key=lambda z: box(*z['자리']).intersection(b_).area)['자리']; dep = (lim[3]-lim[1]) if k in ('위', '아래') else (lim[2]-lim[0]); run = (lim[2]-lim[0]) if k in ('위', '아래') else (lim[3]-lim[1]); D_ = min(D_, dep-60); W_ = min(W_, run-40); w_ = 30
        if k in ('위', '아래'):
            yb = (lim[3]-(dep-D_)/2 if k == '위' else lim[1]+(dep-D_)/2) if lim else (y1+gap if k == '위' else y0-gap); cx = min(max(cx, lim[0]+20+W_/2), lim[2]-20-W_/2) if lim else cx; f['자리'] = [cx-W_/2, yb-D_, cx+W_/2, yb] if k == '위' else [cx-W_/2, yb, cx+W_/2, yb+D_]
        else:
            xb = (lim[2]-(dep-D_)/2 if k == '오른' else lim[0]+(dep-D_)/2) if lim else (x1+gap if k == '오른' else x0-gap); cy = min(max(cy, lim[1]+20+W_/2), lim[3]-20-W_/2) if lim else cy; f['자리'] = [xb-D_, cy-W_/2, xb, cy+W_/2] if k == '오른' else [xb, cy-W_/2, xb+D_, cy+W_/2]
        f['자리'] = [round(z, 1) for z in f['자리']]; f['크기'] = '표준'; f['크기근거'] = f'표준값 {W_}×{D_}'
    from itertools import product
    for nm_ in {f['방'] for f in fx if f['종류'] in ('변기', '세면대')}:      # 욕실 기구끼리 겹치면 변기·세면대를 저마다 벽을 따라 비켜 놓음(욕조는 그대로). 가장 조금 움직이는 자리. 자리가 없으면 그대로 두고 알림
        mv = [f for f in fx if f['방'] == nm_ and f['종류'] in ('변기', '세면대')][:3]; fixd = [box(*f['자리']) for f in fx if f['방'] == nm_ and f['종류'] == '욕조']; hit = lambda A_: any(a.intersection(b_).area > 1500 for i, a in enumerate(A_) for b_ in A_[i+1:]+fixd); R_g = G[nm_].buffer(12, join_style=2) if nm_ in G else None
        if R_g is None or not hit([box(*f['자리']) for f in mv]): continue
        opt = []
        for f in mv:
            ux, uy = (1, 0) if f['뒤'] in ('위', '아래') else (0, 1); z_ = []
            for d in range(-800, 801, 40): g = [f['자리'][0]+ux*d, f['자리'][1]+uy*d, f['자리'][2]+ux*d, f['자리'][3]+uy*d]; g_ = box(*g); z_ += [(abs(d), g, g_)] if (d == 0 or g_.difference(R_g).area < .03*g_.area and not any(g_.intersection(b_).area > 1500 for b_ in fixd)) else []
            opt.append(z_)
        best = min((c_ for c_ in product(*opt) if not hit([z[2] for z in c_])), key=lambda c_: sum(z[0] for z in c_), default=None)
        if best:
            for f, z in zip(mv, best):
                if z[0]: f['자리'] = [round(a, 1) for a in z[1]]; f['옮김_mm'] = z[0]
            un.append(f'{nm_} 기구 자리(표준 크기로 넣으면 겹쳐 최대 {max(z[0] for z in best)}밀리 옮김)')
    keep_f = []      # 같은 기구가 겹쳐 두 번 놓인 것은 하나로. 기구의 「방」은 실제 놓인 자리에서 다시 정함
    for f in fx:
        g = box(*f['자리'])
        if f['종류'] in STD and any(k['종류'] == f['종류'] and box(*k['자리']).intersection(g).area > .3*g.area for k in keep_f): continue
        in_ = max(G, key=lambda n_: G[n_].intersection(g).area) if G else None
        if in_ and G[in_].intersection(g).area > .3*g.area and G[in_].intersection(g).area > 1.5*(G[f['방']].intersection(g).area if f['방'] in G else 0): f['방'] = in_
        keep_f.append(f)
    fx = keep_f; R['기구'] = fx
    for k in ('개수대', '가열대'):
        if not any(f['종류'] == k for f in fx): no.append(f'{k}(그림에서 알아보지 못함)')
    if not any(f['종류'] == '하부장' for f in fx): no.append('싱크대(그림에서 알아보지 못함)')
    no += ['상부장(평면도에 표시 없음)', '후드(평면도에 표시 없음)', '조명(평면도에 표시 없음)', '중문(평면도에 표시 없음)']; h_c = plan_wall.by_year(plan_wall.STD['높이']['천장']['준공별'], R.get('준공')); R['높이'] = {'천장': h_c[1], '천장_범위': h_c[2], '문': plan_wall.STD['높이']['문']['값'], '창턱': plan_wall.STD['높이']['창턱']['값'], '창_윗선': plan_wall.STD['높이']['창_윗선']['값'], '근거': '표준값'+('' if R.get('준공') else '(준공 연도를 몰라 2000년 이전 값)')}; un += ['문·창 높이와 창턱 높이(평면도에 없어 표준값: 문 2100, 창 900~2100)', f'천장 높이(평면도에 없어 표준값 {h_c[1]})']
    # ── 원본 대조. 기준은 평형마다 하나: 표기 = 벽 안쪽 넓이, 접이문 붙박이장(방 한쪽 벽 전체)은 방에 넣고 따로 문이 난 수납 칸은 뺌
    w1 = w0; lb = [r for r in out if r['표기']]; clo = {}; cir = not info and '방 넓이' in why; soft = {r['이름'] for r in lb if rooms[idk[r['이름']]-1].get('주방') or rooms[idk[r['이름']]-1].get('거실') or rooms[idk[r['이름']]-1].get('못나눔') or rooms[idk[r['이름']]-1].get('드레스룸') or r['이름'].startswith('거실·주방')}      # soft = 벽 없이 나눈 방: 경계가 추정이라 넓이로 치수를 따지지 않음
    for o in OPS:
        if '수납 칸' in o['잇는곳'] and o['방식'] == '접이':
            n_ = next((a for a in o['잇는곳'] if a != '수납 칸'), None); c_ = next((Polygon(z['다각형'][0]) for z in CE if z['용도'] == '수납 칸' and Polygon(z['다각형'][0]).intersects(box(*o['자리']).buffer(120, join_style=2))), None)
            if n_ and c_ is not None: clo.setdefault(n_, []).append((c_, box(*o['자리'])))
    def cen(r, more=True):      # 벽 중심선까지의 방
        i = idk[r['이름']]; g = r['_g'].buffer(260, join_style=2).intersection(CENS.get(sp[i], r['_g'].buffer(w1/2, join_style=2))) if sp[i] in CENS else r['_g'].buffer(w1/2, join_style=2)
        for k in ids:      # 벽 없이 맞닿은 옆방 몫은 뺌
            if k != i and sp[k] == sp[i]: g = g.difference(next((u['_g'] for u in out if u['이름'] == rooms[k-1]['이름']), Polygon()))
        if more:
            for c_, o_ in clo.get(r['이름'], []): g = g.union(c_.buffer(w1/2, join_style=2)).union(o_.buffer(1))
        return g
    EV = {}
    for r in lb:      # 표기는 벽 중심선 기준(plan_std.json). 붙박이장이 든 값과 안 든 값 가운데 가까운 쪽을 고르고 어느 쪽인지 적음
        c2 = [(cen(r, m_).area/1e6, m_) for m_ in ((True, False) if r['이름'] in clo else (False,))]; a, m_ = min(c2, key=lambda z: abs(z[0]-r['표기'])); EV[r['이름']] = {'변환': round(a, 2), '표기': r['표기'], '오차%': round(a/r['표기']*100-100, 1), '오차㎡': round(a-r['표기'], 2), '붙박이장 포함': m_, '경계 추정': r['이름'] in soft}
    SUMT = None; ld = [r for r in lb if r['갈래'] == '마루']
    if len(ld) > 1: a, b_ = sum(EV[r['이름']]['변환'] for r in ld), sum(r['표기'] for r in ld); SUMT = {'변환': round(a, 2), '표기': round(b_, 2), '오차%': round(a/b_*100-100, 1)}
    for r in out: r['표기기준_넓이'] = EV[r['이름']]['변환'] if r['이름'] in EV else None
    dm = []; seg_ = [(a, b) for w in rings(unary_union([inW, outW, cutu])) for q_ in [w['밖'], *w['구멍']] for a, b in zip(q_, q_[1:]+q_[:1])]; allw = unary_union([inW, outW, cutu])
    def wallat(pos, i):      # 그 자리 벽의 양면을 최종 도형에서 찾아 가운데를 냄. 두꺼운 벽 안이면 벽이 있는 것만 확인
        L_ = [(a[i], abs(a[1-i]-b[1-i])) for a, b in seg_ if abs(a[i]-b[i]) < 5 and abs(a[1-i]-b[1-i]) > 250 and abs(a[i]-pos) < 200]; lo, hi = [z for z in L_ if z[0] < pos], [z for z in L_ if z[0] > pos]
        if lo and hi: return (max(lo, key=lambda z: z[1])[0]+max(hi, key=lambda z: z[1])[0])/2
        c_ = allw.bounds; ln = box(pos-5, c_[1], pos+5, c_[3]) if i == 0 else box(c_[0], pos-5, c_[2], pos+5); return pos if allw.intersection(ln).area/10 > 700 else None
    for d_, L_, i, g0 in (('가로', RX, 0, lambda a: a-ox), ('세로', RY, 1, lambda a: oy-a)):
        sg_ = 1 if i == 0 else -1
        for N, a, b, e0, alt, wl2, wo, oa, ob in L_:      # 눈금이 가리키는 면과 벽 중심선의 차이(oa, ob)를 넣어 최종 벽에서 잼
            u, w = [None if abs(o_) > 5.5*mm else (lambda z: None if z is None else z-sg_*o_)(wallat(g0(q)+sg_*o_, i)) for q, o_ in ((a, oa), (b, ob))]; e = {'방향': d_, '치수': N, '벽 사이': None, '오차mm': None, '빼고 잰 값': round(wo), '빼고 잰 오차mm': round(wo-N)}
            if u is not None and w is not None: e.update({'벽 사이': round(abs(w-u)), '오차mm': round(abs(w-u))-N})
            e['까닭'] = '맞음' if e['오차mm'] is not None and abs(e['오차mm']) <= 80 else f'원본 모순(같은 자리를 한쪽 치수선은 {alt[0]}, 다른 쪽은 {alt[1]}로 적음. 눈금 차이를 빼도 {alt[2]}밀리 남음)' if alt and e['오차mm'] is not None else '대조 안 됨(벽 사이와 어긋남)' if e['오차mm'] is not None else '대조 안 됨(눈금 자리에 벽이 없음)'; dm.append(e)
    dv = [abs(d['오차mm']) for d in dm if d['오차mm'] is not None]; hv = [abs(d['빼고 잰 오차mm']) for d in dm]; lost_ = [f"{'세로' if z[0] else '가로'} 약 {z[4]}" for z in (info[2] if info else [])]
    if lost_: un.append('읽지 못한 치수 숫자: '+', '.join(lost_))
    yr = R.get('준공'); bs_ = plan_wall.basis(yr); innc = {z['곳'] for z in cells if z['갈래'] == '세대안' and not any(p_[0] == z['곳'] and inn.get(u_[1]) == '발코니' for o in ops for p_, u_ in (o['옆'], o['옆'][::-1]))}; dryk = {sp[i] for i in ids if inn[i] != '발코니'} | innc
    NETc = unary_union([CENS[k].buffer(.5, join_style=2) for k in dryk if k in CENS]+[Polygon()]); to_ = (plan_wall.by_year(plan_wall.STD['벽']['외벽']['준공별'], yr)[1]+plan_wall.STD['벽']['경계벽']['값'])/2; dry_ = unary_union([r['_g'] for r in out if r['갈래'] != '발코니']); pc = lambda a: round(a/R['전용']*100-100, 1) if R['전용'] else None; exc = NETc.area/1e6; ex = NETc.buffer(-to_/2, join_style=2).area/1e6; exb = exc if bs_ == '중심선' else ex
    R['_척'] = plan_wall.scale(NETc, R['전용'], yr, [(cen(r, EV[r['이름']]['붙박이장 포함']).area, r['표기']) for r in lb if r['갈래'] == '침실' and r['이름'] not in soft])
    R['벽두께'] = {**WT, '안벽_그림대로_mm': WT['안벽_화소'] and round(WT['안벽_화소']*mm), '외벽_그림대로_mm': WT['외벽_화소'] and round(WT['외벽_화소']*mm), '그림이_안벽외벽을_구분함': bool(WT['안벽_화소'] and WT['외벽_화소'] and WT['외벽_화소']-WT['안벽_화소'] >= 2), '적용': {k: z for k, z in WLOG.items() if isinstance(z, dict)}, '그림대로_둔_칸': WLOG.get('되돌린 칸', 0), '근거': '표준값(벽 종류와 준공 연도). 벽 중심선은 그림 그대로'}
    un.append('벽 두께(그림의 벽은 정해진 굵기의 선이라 벽 종류와 준공 연도별 표준값을 넣음)')
    # 방마다 문·창
    NOWIN, NODOOR = [], []; jn = {r['이름'] for r in out if rooms[idk[r['이름']]-1].get('드레스룸') or rooms[idk[r['이름']]-1].get('주방') or rooms[idk[r['이름']]-1].get('거실')}
    for r in out:
        mine = [o for o in OPS if r['이름'] in o['잇는곳']]
        if r['갈래'] in ('침실', '마루') and not re.match('드레스룸|파우더룸|작은 방', r['이름']) and not any(o['종류'] in ('창', '분합문') for o in mine): NOWIN.append(r['이름'])
        if r['갈래'] == '발코니' and not any(o['종류'] == '창' and '바깥' in o['잇는곳'] for o in mine): NOWIN.append(r['이름'])
        if r['갈래'] == '발코니' and not any(o['종류'] not in ('창',) for o in mine): NODOOR.append(r['이름'])
    kc2 = {z['곳']: z for z in cells}; through = lambda a: a and a not in outer and (any(sp[i] == a and inn[i] != '발코니' for i in ids) or a in kc2 and kc2[a]['갈래'] == '세대안' and '발코니' not in kc2[a]['용도'] and not (kc2[a]['용도'] == '수납 칸' and A(kc2[a]['px']) < 1.3))
    got_ = {ms}; go_ = [ms]      # 발코니와 작은 수납 칸은 지나가는 길로 치지 않음
    while go_:
        a = go_.pop()
        for o in OPS:
            if o['종류'] == '창' or a not in o['_곳']: continue
            b_ = o['_곳'][1] if o['_곳'][0] == a else o['_곳'][0]
            if b_ not in got_ and through(b_): got_.add(b_); go_.append(b_)
    NODOOR += [r['이름'] for r in out if r['갈래'] != '발코니' and sp[idk[r['이름']]] not in got_]
    for o in OPS: o.pop('_곳', None)
    un.extend(f'{n_} 창(원본에 그려져 있지 않음)' for n_ in NOWIN); DW = [o for o in OPS if o['방식'] == '여닫이']; badw = [f"{o['종류']} {o['잇는곳'][0]}–{o['잇는곳'][1]}: 읽은 값 {o['읽은폭']}, 적용 값 {o['폭']}, {o['적용근거']}" for o in DW]; gs = sorted({o['틈_화소'] for o in DW})
    if DW: un.append(f"문 폭 전부(여닫이 {len(DW)}곳의 벽 틈이 {gs[0]}~{gs[-1]}화소인 고정 크기 기호라 종류별 표준값을 넣음)")
    std_ = sorted({f['종류'] for f in fx if f.get('크기') == '표준'})
    if std_: un.append('기구 크기: '+'·'.join(std_)+'(그림에서는 자리와 방향만 읽고 크기는 표준값)')
    # ── 판정. 문 폭·높이·기구 크기는 어느 평면도로도 알 수 없어 모든 평형의 공통 미확인으로 두고, 탈락은 변환 잘못과 축척 근거 없음에만 씀
    V_ = {'탈락': [], '주의': []}; SF, SC, F_, C_ = [], [], V_['탈락'].append, V_['주의'].append
    if not any(o['종류'] == '현관문' for o in OPS): SF.append('현관문을 찾지 못함')
    if DW and any(o['종류'] == '현관문' and o['폭'] < max([q['폭'] for q in DW if q['종류'] == '방문'], default=0) for o in OPS): C_('현관문이 방문보다 좁음')
    # 치수 근거: 원본 치수 반영 = 원본 치수 숫자와 견줌, 배치 시안 = 방 넓이 표기·전용면적으로 잡은 축척
    cp = [d for d in dm if d['오차mm'] is not None]; e_ = [abs(d['오차mm']) for d in cp]; n50 = sum(z <= 50 for z in e_); exp_ = pc(exb); D1, D2_ = [], []      # D1 = 원본 치수 반영이 못 되는 까닭, D2_ = 배치 시안도 못 되는 까닭
    hard = {n_: e for n_, e in EV.items() if not e['경계 추정']}
    bad_n = q.get('안맞는숫자') or []; sure_ = q.get('치수믿음'); meas = q.get('실측축척'); Y1 = 2006
    if not info: D1.append('치수선 숫자를 제대로 읽지 못함' if q.get('치수버림') else '재서 넣은 길이 하나로 크기를 잡음' if meas else '치수선이 없음')
    else:
        if len(cp) < 4: D1.append(f'견줄 수 있는 치수 숫자가 {len(cp)}개뿐')
        elif n50 < .9*len(cp): D1.append(f'치수 숫자 {len(cp)}개 가운데 {n50}개만 50밀리 안')
        if e_ and max(e_) > 150: D1.append(f'벽 사이가 치수와 {max(e_)}밀리 다른 곳이 있음')
        if len(cp) < .6*(len(dm)+len(lost_)): D1.append(f'원본 숫자 {len(dm)+len(lost_)}개 가운데 {len(cp)}개만 견줌')
    # 원본에 보이는 치수 숫자를 얼마나 썼나
    ys_, xs_ = np.where(body); BX = (xs_.min()-2*th, xs_.max()+2*th, ys_.min()-2*th, ys_.max()+2*th); ins2 = lambda p, up: BX[2] <= p <= BX[3] if up else BX[0] <= p <= BX[1]      # 숫자가 가리키는 구간의 가운데가 집(발코니까지)의 폭 안인가. 복도·계단실 폭은 세대 밖 숫자
    b_in = [z for z in bad_n if ins2(z[2] if z[3] else z[1], z[3])]; b_out = [z for z in bad_n if not any(z is y for y in b_in)]
    if info: use_ = sum(ins2((d[1]+d[2])/2, d[3]) for d in info[1]); see_ = use_+max(sum(ins2((z[2]+z[3])/2, z[0]) for z in info[2]), len(b_in))
    elif q.get('치수버림'): use_, see_ = 0, 1
    else: see_ = len(b_in); use_ = min(see_, len(q.get('낱숫자') or []))      # 숫자가 한둘뿐이라 축척으로 못 쓴 그림: 잡은 축척과 맞는지만 봄
    use_, see_ = int(use_), int(see_)
    R['치수숫자'] = {'원본에_보임': see_, '씀': use_, '안_맞는_숫자': [z[0] for z in b_in][:12], '세대_밖_숫자': [z[0] for z in b_out][:12]}
    if see_ and use_ < .9*see_: D2_.append(f'원본에 적힌 치수 숫자 {see_}개(세대 밖 숫자는 뺌) 가운데 {see_-use_}개를 읽지 못했거나 그림과 맞지 않음'+(f"({', '.join(str(z[0]) for z in b_in[:4])})" if b_in else ''))
    if info and len({d['방향'] for d in dm}) == 1: R['숫자없는방향'] = '세로' if dm[0]['방향'] == '가로' else '가로'
    kx_, ky_ = (float(fx_(xs_.max())-fx_(xs_.min()))/max(1, xs_.max()-xs_.min()), float(fy_(ys_.max())-fy_(ys_.min()))/max(1, ys_.max()-ys_.min())); R['가로세로_비율차%'] = round((kx_/ky_-1)*100, 1)
    zz_ = q.get('넓이축척')
    if not info and not meas:
        if zz_ is None: D2_.append('축척을 잡을 넓이 근거가 없음')
        elif zz_[1][2] is None and '방 넓이' not in zz_[2] and not plan_wall.STD['판매등급']['넓이만으로_잡는_준공'][0] <= (R.get('준공') or 0) <= plan_wall.STD['판매등급']['넓이만으로_잡는_준공'][1]: D2_.append(f"크기 근거가 전용면적 하나뿐인데 준공({R.get('준공') or '모름'})이 그 방법으로 맞는 때가 아님")
        elif zz_[1][2] is not None and zz_[1][2] > 6: D2_.append(f"방 넓이로 잡은 축척과 전용면적으로 잡은 축척이 {zz_[1][2]:.1f}% 다름")
    elif info and len(cp) >= 4 and sum(abs(d['오차mm']) <= max(150, .05*d['치수']) for d in cp) < .9*len(cp): D2_.append('치수 숫자 열에 하나 넘게 5%보다 크게 다름(원본 숫자끼리 어긋난 것도 셈)')
    WC = [z['곳'] for z in cells if z['갈래'] == '세대안' and any(o['종류'] == '창' and z['곳'] in o['_칸'] and '바깥' in o['잇는곳'] for o in OPS)]; NET2 = unary_union([CENS[k].buffer(.5, join_style=2) for k in dryk if k in CENS and k not in WC]+[Polygon()]); exp2 = pc((NET2 if bs_ == '중심선' else NET2.buffer(-to_/2, join_style=2)).area/1e6)      # 트지 않은 발코니로 볼 칸(바깥 창이 있는 방 아닌 칸)을 뺀 넓이
    for o in OPS: o.pop('_칸', None)
    R['전용대비_발코니칸_빼고%'] = exp2; nb_r = sum(r['갈래'] == '침실' and not re.match('드레스룸|파우더룸|작은 방', r['이름']) for r in out); lo_, hi_ = next(z[1] for z in plan_wall.STD['판매등급']['전용별_침실수'] if (R['전용'] or 84) <= z[0])
    if R['전용'] and not lo_ <= nb_r <= hi_: D2_.append(f"침실 {nb_r}개는 전용 {R['전용']}㎡에서 드묾(보통 {lo_}~{hi_}개): 다른 평형의 그림일 수 있음")
    if exp_ is not None and abs(exp_) > 5:      # 숫자나 잰 값이 전용면적보다 먼저. 다만 실내가 전용면적보다 훨씬 작으면 다른 평형의 그림이거나 방을 빠뜨린 것일 수 있음
        big_ok = (R.get('준공') or 0) >= Y1 and (0 < exp2 <= plan_wall.STD['판매등급']['튼집_초과_한도%'] or abs(exp2) <= 5); t_ = f'세대 안 넓이가 전용면적과 {exp2 if big_ok else exp_:+}% 다름({bs_} 기준)'
        if (info and sure_ or meas) and big_ok: C_(t_+' · 발코니를 튼 집은 실내가 전용면적보다 넓은 것이 보통')
        elif meas and abs(exp_) <= 40: C_(t_+' · 잰 값을 먼저 씀')
        else:
            D1.append(t_)
            if abs(exp_) > 10: D2_.append(t_)
    if exp_ is None: C_('전용면적을 몰라 전체 넓이를 대조하지 못함')
    for n_, e in EV.items():
        t_ = f"{n_} 넓이 {e['변환']} 대 표기 {e['표기']}({e['오차%']}%, {e['오차㎡']}㎡)"
        if e['경계 추정']: (C_ if abs(e['오차%']) > 5 else (lambda z: 0))(t_+' · 벽 없이 나눈 경계라 치수 판단에는 쓰지 않음')
        else:
            if abs(e['오차%']) > 5 and abs(e['오차㎡']) > .3: D1.append(t_)
            if abs(e['오차%']) > 10 and abs(e['오차㎡']) > .5: D2_.append(t_)
    if not lb: C_('방 넓이 표기가 없어 방마다의 넓이는 견주지 못함')
    for d in dm:
        if d['까닭'] != '맞음': C_(f"{d['방향']} 치수 {d['치수']}: 벽 사이 {d['벽 사이']} · {d['까닭']}")
    if lost_: C_('읽지 못한 치수 숫자가 있음: '+', '.join(lost_))
    rank_ = 3 if D2_ else 2 if D1 else 1; F_(D2_[0]) if D2_ else 0; [F_(z) for z in D2_[1:]]
    for f in fx:
        if f['종류'] in ('변기', '세면대', '욕조', '개수대', '가열대') and f['방'] in G and box(*f['자리']).intersection(G[f['방']]).area < .5*box(*f['자리']).area: SF.append(f"기구: {f['종류']}가 {f['방']} 밖에 놓임")
    bt_ = [f for f in fx if f['종류'] in ('변기', '세면대', '욕조')]
    for a_, f in enumerate(bt_):
        for k in bt_[:a_]:
            if k['방'] == f['방'] and k['종류'] != f['종류'] and box(*k['자리']).intersection(box(*f['자리'])).area > 5000: SC.append(f"{f['방']} {k['종류']}와 {f['종류']}가 겹침(표준 크기를 넣을 자리가 모자람)")
    if VAGUE: SF.append('집 안 칸인지 집 밖 턱인지 가르지 못한 자리: '+', '.join(VAGUE))
    if NODOOR: SF.append('드나드는 문이 없는 방: '+', '.join(NODOOR))
    SN = ['원본에 창이 그려져 있지 않은 방: '+', '.join(NOWIN)] if NOWIN else []
    big_c = [f"{z['용도']} {z['넓이']}㎡" for z in CE if z['갈래'] in ('딸린칸', '막힌칸') and z['넓이'] >= .5 and '가위표' not in z['용도']]
    if big_c: SC.append('드나드는 문을 찾지 못한 칸: '+', '.join(big_c))
    # 구조 검사: 원본의 글자·바닥색·문 기호를 세어 결과와 견줌(변환이 스스로 만든 값끼리 견주지 않음)
    byk = lambda k_: [r for r in out if r['갈래'] == k_]; has_ = lambda r: {f['종류'] for f in fx if f['방'] == r['이름']}
    for r in byk('욕실'):
        h_2 = has_(r) & {'변기', '세면대'}
        if not h_2: SF.append(f"기구: {r['이름']}에 변기와 세면대가 모두 없음")
        elif len(h_2) < 2: SC.append(f"기구: {r['이름']} {'·'.join(sorted({'변기', '세면대'}-h_2))}를 찾지 못함")
    kk = {f['종류'] for f in fx}
    if not kk & {'개수대', '가열대'}: SF.append('기구: 주방에 개수대와 가열대가 모두 없음')
    elif len(kk & {'개수대', '가열대'}) < 2: SC.append('기구: '+('개수대' if '개수대' not in kk else '가열대')+'를 찾지 못함')
    if not byk('현관'): SF.append('현관 바닥을 찾지 못함')
    if not byk('마루'): SF.append('거실·주방 바닥을 찾지 못함')
    kr = {r['이름']: r['갈래'] for r in out}
    for f in fx:      # 기구가 제 방에 놓였는지
        k_ = kr.get(f['방'])
        if f['종류'] in ('개수대', '가열대') and k_ not in ('마루', None) or f['종류'] in ('변기', '세면대', '욕조') and k_ not in ('욕실', None): SF.append(f"기구: {f['종류']}가 {f['방']}에 놓임")
    for k_ in ('개수대', '가열대'):
        if sum(f['종류'] == k_ for f in fx) > 1: SC.append(f'기구: {k_}가 둘 이상(원본에도 둘인지 확인 필요)')
    if ODD: SC.append('기구: 알아보지 못한 그림이 있는 욕실: '+', '.join(ODD))
    for o in OPS:
        if o['방식'] == '여닫이' and o['종류'] not in ('현관문', '외부문') and any(n_ == '바깥' for n_ in o['잇는곳']): SF.append(f"{next(n_ for n_ in o['잇는곳'] if n_ != '바깥') if set(o['잇는곳']) != {'바깥'} else '바깥'}에서 집 밖으로 나가는 문이 섬(현관문 아님)")
        if o['방식'] == '여닫이' and o['폭']:      # 문이 쓸고 가는 자리에 놓인 장
            x0, y0, x1, y1 = o['자리']; nx, ny = o['안쪽'] if o['열림'] == '안쪽' else [-a for a in o['안쪽']]; w_ = o['폭']*.75; sw_ = box(x0+min(0, nx)*w_, y0+min(0, ny)*w_, x1+max(0, nx)*w_, y1+max(0, ny)*w_)
            hit_ = [f['종류'] for f in fx if f['종류'] in ('하부장', '주방장', '수납장', '신발장', '붙박이장') and box(*f['자리']).intersection(sw_).area > .12*sw_.area]
            if hit_: SC.append(f"{o['종류']}({'–'.join(o['잇는곳'])}) 여는 자리에 {hit_[0]}이 놓임")
        if o['종류'] == '수납문' and o['방식'] != '여닫이' and o['방식'] != '접이' and any(kr.get(n_) == '발코니' for n_ in o['잇는곳']): SC.append(f"{'–'.join(o['잇는곳'])} 미닫이가 문인지 창인지 확실하지 않음")
    for r in byk('발코니'):      # 회색 칸이 벽 없이 발코니에 합쳐짐
        gm = cv2.morphologyEx(((c == 7) & (rm == idk[r['이름']])).astype(np.uint8), cv2.MORPH_OPEN, el(9)); n_, _, zz, _ = cc(gm); a_ = [A(zz[i][4]) for i in range(1, n_) if A(zz[i][4]) > .35]
        if a_: SF.append(f"{r['이름']}에 회색 칸 {max(a_):.1f}㎡가 벽 없이 합쳐짐")
    if R.get('가는선테두리'): SC.append('가는 선으로만 둘린 발코니·테라스가 있어 그 바깥 창 자리는 알 수 없음')
    tl = ol = 0.
    for w in R['벽']:
        for r_ in [w['밖'], *w['구멍']]:
            for a, b in zip(r_, r_[1:]+r_[:1]):
                l_ = math.hypot(a[0]-b[0], a[1]-b[1]); an = math.degrees(math.atan2(abs(a[1]-b[1]), abs(a[0]-b[0]))); tl += l_; ol += l_ if l_ > 250 and 4 < an < 86 else 0
    if tl and ol/tl > .12: SF.append(f'비스듬한 평면: 벽 길이의 {ol/tl*100:.0f}%가 사선이라 자동 변환 대상이 아님')
    if sum(o['종류'] == '현관문' for o in OPS) > 1: SF.append('현관문이 둘 이상')
    if front is not None and not any(hall(p_[0]) or not gray_(p_[0]) for p_ in front['옆'] if p_[0] not in unit0): SC.append('현관문 바깥이 계단실·복도인지 확실하지 않음')
    WORD = (('발코니', '발코|베란|테라'), ('침실', '침실|안방'), ('욕실', '욕실|화장'), ('마루', '거실|주방|식당'), ('현관', '현관')); lab_ = {}
    for n_, x, y in names:
        k_ = next((a for a, w_ in WORD if re.search(w_, n_)), None)
        if not k_ or len(n_) > 8 or re.search('전용|공용|분양|서비스', n_): continue
        z = rm[max(0, int(y)-10):int(y)+11, max(0, int(x)-10):int(x)+11].ravel(); z = z[z > 0]; r_ = int(np.bincount(z).argmax()) if z.size else 0
        if r_ not in inn: (SF if np.isin(c[max(0, int(y)-22):int(y)+23, max(0, int(x)-34):int(x)+35], (1, 2, 3, 4)).mean() > .25 else SC).append(f'「{n_[:6]}」 글자 자리가 결과에 없음(바닥색 없는 바깥 칸이면 난간 밖 발코니)')
        elif inn[r_] != k_ and not (k_ in ('침실', '마루') and inn[r_] in ('침실', '마루')) and not (k_ == '현관' and inn[r_] == '마루'): SF.append(f"「{n_[:6]}」 글자 자리가 {inn[r_]}로 읽힘")
        elif k_ == '현관' and inn[r_] == '마루': SC.append('「현관」 글자가 거실 쪽에 놓임')
        else: lab_.setdefault((k_, r_), []).append((x, y))
    for (k_, r_), L_ in lab_.items():
        far2 = [1 for a_, z_ in enumerate(L_) for u_ in L_[a_+1:] if math.hypot(z_[0]-u_[0], z_[1]-u_[1]) > 45*sym]
        if k_ == '침실' and far2: SF.append(f"침실 {len(L_)}개가 {rooms[r_-1]['이름']} 하나로 합쳐짐")
    fl = np.isin(c, (1, 2, 3, 4)) & ~green; fl = cv2.morphologyEx(fl.astype(np.uint8), cv2.MORPH_OPEN, el(9)) > 0; miss = fl & ~np.isin(rm, ids) & ~block & ~np.isin(sl, list(SHW)); n_, l_, zz, _ = cc(miss); big_m = [zz[i][4] for i in range(1, n_) if A(zz[i][4]) > 1 or zz[i][4] > 1500]
    if big_m: SF.append(f"색 바닥 {len(big_m)}곳({', '.join(f'{A(a):.1f}㎡' for a in big_m[:3])})이 결과에서 빠짐")
    if LOSTR: SF.append('테두리를 만들지 못한 방: '+', '.join(LOSTR))
    for r in out:
        if r['넓이'] < .4: SF.append(f"{r['이름']} {r['넓이']}㎡: 방이 아닌 조각")
    for z in cells:      # 세대 밖으로 뺀 칸에 집 안쪽 문이 있음(현관문 말고)
        if z['갈래'] == '세대밖' and z['곳'] > 0 and not hall(z['곳']) and any(o['호'] and o is not front and {o['옆'][0][0], o['옆'][1][0]} & unit0 and z['곳'] in (o['옆'][0][0], o['옆'][1][0]) for o in ops): SF.append(f"세대 밖으로 뺀 칸({z['용도']}, {A(z['px']):.1f}㎡)에 집 안쪽 문이 있음")
    for o in ops:
        if o['호'] and o['창짝'] >= 2 and not o.get('두짝문') and max(o['자리'][2]-o['자리'][0], o['자리'][3]-o['자리'][1]) > 1.6*o['호'][2]: SF.append('창 기호 자리에 여닫이문이 섬')
    lone = [z for z in q.get('남은호', []) if (body[z[1]:z[1]+z[3], z[0]:z[0]+z[2]]).mean() > .5]
    if lone: SF.append(f'문 부채꼴 {len(lone)}개가 개구부에 붙지 않음(문 빠짐)')
    if q.get('추정문'): SC.append(f"벽 틈으로만 짐작한 문 {q['추정문']}곳")
    clu = cv2.dilate(np.isin(sl, [sp[i] for i in ids]).astype(np.uint8), el(int(th*2+7))); n_, l_, zz, _ = cc(clu); big_k = [i for i in range(1, n_) if zz[i][4] > .12*clu.sum()]; tx_ = ' '.join(t[0] for t in T)
    if len(big_k) > 1 or re.search(r'다락|복층|상층|하층|(?<!\d)[12]\s*(F|층)(?![가-힣])', tx_): SF.append('복층·다락: 두 층이 한 장에 그려져 있어 한 층짜리 모형으로 낼 수 없음')
    SF[:] = list(dict.fromkeys(SF)); SC[:] = list(dict.fromkeys(SC)); dimF, dimC = list(V_['탈락']), list(V_['주의'])
    g1 = '탈락' if SF else '주의' if SC else '통과'; g2 = {1: '원본 치수 반영', 2: '배치 시안', 3: '제공 불가'}[rank_]; dimF, dimC = [z for z in dimF if z not in D2_]+D2_, dimC+[z for z in D1 if z not in D2_]
    V_['탈락'][:] = SF+dimF; V_['주의'][:] = SC+dimC
    far_ = exp_ is not None and abs(exp_) > plan_wall.STD['판매등급']['사람이_볼_전용차이%']; only_ = all('세대 안 넓이가 전용면적과' in z for z in D2_)
    GR = '사람이 볼 것' if far_ and not SF and only_ else '제공 불가' if SF or rank_ == 3 else {1: '원본 치수 반영', 2: '배치 시안'}[rank_]
    if GR == '원본 치수 반영' and GR not in plan_wall.STD['판매등급']['열린_등급']: GR = '배치 시안'      # 아직 열지 않은 등급: 조건을 채워도 배치 시안으로만 냄
    R['판정'] = {'결과': '탈락' if SF else '형태 참고용(크기 근거 부족)' if g2 == '제공 불가' else '주의' if V_['주의'] else '통과', '판매 등급': GR, '원본 치수 반영 조건': rank_ == 1 and not SF, '구조 등급': g1, '치수 등급': g2, '납품 구조': {'통과': '구조 확인', '주의': '구조 주의', '탈락': '자동 변환 대상 아님'}[g1], '납품 치수': {1: '원본 치수 반영', 2: '배치 시안', 3: '제공 불가'}[rank_], '참고': SN, '구조 탈락 사유': SF, '치수 탈락 사유': D2_, '원본 치수 반영이 아닌 까닭': D1, '공통 미확인': ['문 폭', '문·창·천장 높이', '벽 두께', '기구 크기'], **V_}
    R['검사'] = {'방수': len(out), '세대안_바닥_㎡': round(dry_.area/1e6, 2), '세대안_벽포함_㎡': round(exb, 2), '전용대비%': pc(exb), '전용기준': bs_, '전용대비%_안목': pc(ex), '전용대비%_중심선': pc(exc), '거실주방_합': SUMT, '표기_기준': '벽 중심선' if lb else '표기 없음', '방별': EV, '방별오차%': {k_: e['오차%'] for k_, e in EV.items()}, '치수대조': dm, '치수_잰개수': [len(dv), len(dm)], '치수_가장큰오차mm': max(dv, default=None), '치수_가운데오차mm': float(np.median(dv)) if dv else None, '빼고잰_가운데오차mm': float(np.median(hv)) if hv else None, '빼고잰_가장큰오차mm': max(hv, default=None), '못읽은치수': lost_, '문폭_읽은값과_적용값': badw, '창없는방': NOWIN, '문없는방': NODOOR, '개구부': {k: sum(1 for o in OPS if o['종류'] == k) for k in sorted({o['종류'] for o in OPS})}}
    for r in out: r.pop('_g')
    kn = lambda f, n_, o_, sg: [[a, round(float(sg*(f(a)-o_)), 1)] for a in range(0, n_+1, 4)]; R['_변환'] = {'x': kn(fx_, X+4, ox, 1), 'y': kn(fy_, H+4, oy, -1), 'mm': mm}; R['미확인'] = list(dict.fromkeys(un)); R['없음'] = list(dict.fromkeys(no)); return R
def overlay(b, R, out):
    """원본 그림 위에 읽은 벽·방·문·기구를 겹친 확인 그림"""
    from PIL import Image, ImageDraw, ImageFont
    t = R['_변환']; tx, ty = np.array(t['x']), np.array(t['y'])[::-1]; F = lambda p: (float(np.interp(p[0], tx[:, 1], tx[:, 0])), float(np.interp(p[1], ty[:, 1], ty[:, 0]))); S = 2; im = Image.fromarray(cv2.cvtColor(b, cv2.COLOR_BGR2RGB)).convert('RGB'); im = im.resize((im.width*S, im.height*S)); im = Image.blend(im, Image.new('RGB', im.size, 'white'), .35); L = Image.new('RGBA', im.size); d = ImageDraw.Draw(L); K = lambda r: [tuple(z*S for z in F(p)) for p in r]
    ft = None
    for p in ('/usr/share/fonts/truetype/nanum/NanumGothic.ttf', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', 'C:/Windows/Fonts/malgun.ttf'):
        if os.path.exists(p): ft = ImageFont.truetype(p, 20); break
    col = {'마루': (230, 160, 60, 70), '침실': (240, 220, 120, 80), '발코니': (120, 200, 120, 80), '욕실': (90, 170, 240, 80), '현관': (170, 120, 220, 90)}
    for r in R['방']: d.polygon(K(r['다각형'][0]), fill=col[r['갈래']], outline=(60, 60, 60, 200))
    for z in R['칸']: d.polygon(K(z['다각형'][0]), fill={'세대밖': (120, 120, 120, 60), '막힌칸': (230, 60, 60, 90), '딸린칸': (250, 170, 60, 110), '세대안': (150, 220, 220, 110)}[z['갈래']])
    for w in R['벽']:
        for r in [w['밖'], *w['구멍']]: d.line(K(r)+K(r[:1]), fill=(220, 0, 0, 255), width=2)
    for o in R['개구부']: x0, y0, x1, y1 = o['자리']; d.polygon(K([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), fill=(0, 90, 255, 150) if o['종류'] in ('창', '분합문') else (0, 150, 60, 170) if o['종류'] != '현관문' else (255, 0, 200, 200))
    for o in R['개구부']:
        if o['방식'] != '여닫이': continue
        x0, y0, x1, y1 = o['자리']; n = o['안쪽']; Yv = (-n[0], -n[1]); Xv = (Yv[1], -Yv[0]); inn_ = o['열림'] == '안쪽'; dv_ = (n if inn_ else Yv); mx, my = (x0+x1)/2, (y0+y1)/2; D_ = (y1-y0 if o['벽'] == '가로' else x1-x0)/2; sg = -1 if o['경첩'] == '왼' else 1; h = (mx+Xv[0]*sg*o['폭']/2+dv_[0]*D_, my+Xv[1]*sg*o['폭']/2+dv_[1]*D_); ar = [(h[0]-Xv[0]*sg*o['폭']*math.cos(t_)+dv_[0]*o['폭']*math.sin(t_), h[1]-Xv[1]*sg*o['폭']*math.cos(t_)+dv_[1]*o['폭']*math.sin(t_)) for t_ in np.linspace(0, math.pi/2, 14)]; d.line(K([*ar, h, ar[0]]), fill=(0, 120, 40, 255), width=3)
    for o in R['기구']: x0, y0, x1, y1 = o['자리']; d.polygon(K([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), outline=(200, 0, 200, 255), width=3); (d.text(K([((x0+x1)/2, (y0+y1)/2)])[0], o['종류'], fill=(160, 0, 160, 255), font=ft, anchor='mm') if ft else 0)
    im = Image.alpha_composite(im.convert('RGBA'), L); d = ImageDraw.Draw(im)
    if ft:
        for r in R['방']: p = max((Polygon(r['다각형'][0], r['다각형'][1:]).buffer(0),), key=lambda z: z.area).representative_point(); d.text(K([(p.x, p.y)])[0], f"{r['이름']} {r['넓이']}㎡", fill=(0, 0, 160), font=ft, anchor='mm', stroke_width=3, stroke_fill='white')
        for z in R['칸']: p = Polygon(z['다각형'][0]).buffer(0).representative_point(); d.text(K([(p.x, p.y)])[0], f"{z['용도'][:9]} {z['넓이']}", fill=(150, 0, 0), font=ft, anchor='mm', stroke_width=3, stroke_fill='white')
    im.convert('RGB').save(out)
def main():
    import argparse, time; a = argparse.ArgumentParser(); a.add_argument('--실측', help="고객이 잰 벽 안쪽 길이 하나. 예: '거실 폭 4200' (폭 = 큰 창과 나란한 쪽, 또는 가로·세로)"); a.add_argument('그림'); a.add_argument('결과'); a.add_argument('--단지', default=''); a.add_argument('--평형', default=''); a.add_argument('--전용', type=float); a.add_argument('--준공', type=int); a.add_argument('--겹침'); a = a.parse_args(); t = time.time()
    b = cv2.imdecode(np.fromfile(a.그림, np.uint8), cv2.IMREAD_COLOR); kn_ = re.fullmatch(r'\s*(.+?)\s+(폭|가로|세로)\s+([\d,]+)\s*', a.실측) if a.실측 else None
    if a.실측 and not kn_: print("못 함: --실측 은 '거실 폭 4200' 꼴로"); return 2
    R = finish(read(b, a.단지, a.평형, a.전용, None, a.준공), None, (kn_[1], kn_[2], int(kn_[3].replace(',', ''))) if kn_ else None) if b is not None else {'오류': '그림을 열지 못함'}
    if '오류' in R: print('못 함:', R['오류']); return 2
    R['걸린초'] = round(time.time()-t, 2); json.dump(R, open(a.결과, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if a.겹침: overlay(b, R, a.겹침)
    print(json.dumps({'축척': R['축척'], '판정': R['판정'], '칸': [(z['갈래'], z['용도'], z['넓이']) for z in R['칸']], '미확인': R['미확인'], '초': R['걸린초']}, ensure_ascii=False)); return 0
if __name__ == '__main__': sys.exit(main())
