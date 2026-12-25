# -*- coding: utf-8 -*-
"""자체 검사: 뼈대(빛 계산 그림)와 완성 그림을 견주어 숫자로 낸다. 처리 장치만.
  python check.py <작업 폴더> <방> <완성 그림>
어긋남 = 창·문·싱크대·욕조 모서리(기준점.json) 둘레 무늬를 완성 그림에서 찾아 옮겨 간 화소. 창·문 = 모서리가 제자리(±허용)에서 찾아진 것의 수. 반전 = 그대로 겹칠 때와 좌우를 뒤집어 겹칠 때의 닮음.
못 잡는 것: 없던 창·문이 새로 생긴 것, 재질·색이 견적과 다른 것 → 사람이 눈으로 본다.
"""
import json, os, sys
import cv2, numpy as np
LIMIT = {'평균어긋남': 6., '최대어긋남': 15., '찾은비율': .7}      # 화소(가로 1152 기준). 넘으면 탈락
def grad(p):
    g = cv2.imdecode(np.fromfile(p, np.uint8), 0)
    if g is None: raise ValueError('그림을 못 읽음: '+p)
    g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.2); return np.log1p(cv2.magnitude(cv2.Sobel(g, 5, 1, 0), cv2.Sobel(g, 5, 0, 1)))
def find(A, B, x, y, h=44, R=80):
    H, W = A.shape; x, y = int(round(x)), int(round(y)); l, r, t, b = min(h, x), min(h, W-x), min(h, y), min(h, H-y)      # 화면 끝에 걸리면 조각을 줄임
    if min(l+r, t+b) < 40: return None
    T = A[y-t:y+b, x-l:x+r]; x0, y0 = max(0, x-l-R), max(0, y-t-R); S = B[y0:y+b+R, x0:x+r+R]
    if T.std() < .15: return None
    m = cv2.matchTemplate(S, T, cv2.TM_CCOEFF_NORMED); k = (T.shape[1], T.shape[0]); mu = cv2.boxFilter(S, -1, k, anchor=(0, 0)); sd = np.sqrt(np.maximum(cv2.boxFilter(S*S, -1, k, anchor=(0, 0))-mu*mu, 0))[:m.shape[0], :m.shape[1]]; m[~np.isfinite(m) | (sd < .3*T.std())] = -1      # 매끈한 벽에서는 닮음 값이 엉터리로 1 이 나오므로 뺌
    _, v, _, q = cv2.minMaxLoc(m); return x0+q[0]-(x-l), y0+q[1]-(y-t), v
def check(work, room, img, base=None):
    ref = json.load(open(os.path.join(work, '기준점.json'), encoding='utf-8')); A = grad(base or os.path.join(work, room+'_빛계산_블렌더.png')); B = grad(img); s = ref['화면'][0]/1152
    if A.shape != B.shape: return {'방': room, '판정': '탈락', '까닭': [f'그림 크기 다름 {A.shape[::-1]} {B.shape[::-1]}']}
    D, n, op = [], 0, []
    for m in ref['방'][room]:
        k = []
        for x, y, vis in m['점']:
            q = find(A, B, x, y) if vis else None
            if q is None: continue
            n += 1
            if q[2] > .4: D.append((q[0], q[1])); k.append(np.hypot(*q[:2]) <= LIMIT['최대어긋남']*s)
        if m['종류'] in ('창', '문') and sum(p[2] for p in m['점']) >= 2: op.append((m['종류'], m['이름'], bool(k and np.mean(k) >= .5)))
    d = np.array(D) if D else np.zeros((0, 2)); e = np.hypot(d[:, 0], d[:, 1]); a = cv2.GaussianBlur(A, (0, 0), 6); b = cv2.GaussianBlur(B, (0, 0), 6); c = lambda p, q: float(np.corrcoef(p.ravel(), q.ravel())[0, 1]); same, flip = c(a, b), c(a, b[:, ::-1])
    r = {'방': room, '기준점': n, '찾음': len(D), '평균어긋남': round(float(e.mean()), 1) if len(e) else None, '최대어긋남': round(float(e.max()), 1) if len(e) else None, '가로쏠림': round(float(np.median(d[:, 0])), 1) if len(e) else None, '세로쏠림': round(float(np.median(d[:, 1])), 1) if len(e) else None}
    for k in ('창', '문'): L = [o for o in op if o[0] == k]; r[k] = f"{sum(o[2] for o in L)}/{len(L)}"
    r.update(닮음_그대로=round(same, 2), 닮음_뒤집음=round(flip, 2), 반전='의심' if flip > same+.05 else '없음' if same > flip+.05 else '없음(방이 거의 대칭이라 창 자리로 판단)' if len(e) and e.mean() <= LIMIT['평균어긋남']*s else '판별 못 함(거의 대칭)'); why = []
    if n < 4 or len(D) < LIMIT['찾은비율']*n: why.append(f'기준점을 {len(D)}/{n} 만 찾음')
    if len(e) and e.mean() > LIMIT['평균어긋남']*s: why.append(f"평균 어긋남 {r['평균어긋남']}화소(기준 {LIMIT['평균어긋남']*s:.1f})")
    if len(e) and e.max() > LIMIT['최대어긋남']*s: why.append(f"최대 어긋남 {r['최대어긋남']}화소(기준 {LIMIT['최대어긋남']*s:.1f})")
    why += [f'{o[0]} 「{o[1]}」 제자리에 없음' for o in op if not o[2]]
    if not r['반전'].startswith('없음'): why.append('좌우 반전 '+r['반전'])
    r.update(판정='탈락' if why else '통과', 까닭=why); return r
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); r = check(*sys.argv[1:4], *(sys.argv[4:5])); print(json.dumps(r, ensure_ascii=False)); sys.exit(r['판정'] != '통과')
