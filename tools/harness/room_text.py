# -*- coding: utf-8 -*-
r"""방 수 대조 — 원본 평면도에 적힌 방 이름 글자(「침실」 등)와 우리 방 칸을 맞춰 본다 (2026-12-26 독립 감사:
   미닫이로 나뉜 침실 두 개가 안방 하나로 합쳐진 평형이 점수·바닥색 검사를 모두 지나 공개됐다. 바닥색이 같아서 색으로는 못 잡는다).
   check(글자, 방 칸, 축척) → 막는 까닭 목록
     · 한 칸에 침실 글자가 둘 → 침실 합쳐짐   · 침실 글자가 방 아닌 칸에 있음 → 침실을 다른 칸으로   · 글자 없는 방 칸 → 이름 없는 방
     · 방 이름을 하나도 못 읽은 그림 → 대조 못 함(열지 않는다)
   글자 읽기는 한국어 글자 인식(PP-OCRv5, rapidocr)이 깔린 학습 환경 파이썬에서 따로 돈다(누리집 올리기 파이썬에는 없음):
     python room_text.py <할일.json: [[키, 그림, 도면.json]…]> <저장.json>   한 번 읽은 것은 다시 읽지 않는다"""
import json, os, re, sys, time
BED = re.compile('침[실설살싣]|[칩첨짐]실|안방|중방|작은방|큰방|^방\\d?$'); MIX = re.compile('거실|겸|주방|식당|및|/')
OTHER = re.compile('서재|알파|드레|스룸|파우더|팬트리|창고|다용|도실|거실|주방|식당|욕실|현관|발코니|멀티|가족|작업|취미|놀이|다락|룸|실$')


def inside(P, x, y):
    c = False
    for (x1, y1), (x2, y2) in zip(P, P[1:] + P[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


def labels(T):
    """[글자, 믿음, [x0,y0,x1,y1]] → [(가운데 x, y, '침실'|'겸용'|'다른 방')]. 두 줄로 적힌 「거실겸 / 침실」은 겸용으로 본다"""
    T = [(re.sub(r'\s', '', t), b) for t, s, b in T if s >= .5]; o = []
    for t, b in T:
        x, y, h = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2, b[3] - b[1]
        if not BED.search(t):
            if OTHER.search(t): o.append((x, y, '다른 방'))
            continue
        near = [u for u, c in T if u != t and MIX.search(u) and abs((c[0] + c[2]) / 2 - x) < 1.5 * h and .3 * h < abs((c[1] + c[3]) / 2 - y) < 1.6 * h]
        o.append((x, y, '겸용' if MIX.search(t) or near else '침실'))
    return o


def check(T, rooms):
    if not isinstance(T, list): return ['방 이름 글자를 못 읽음']
    L = labels(T); beds = [l for l in L if l[2] != '다른 방']; o = []
    if not beds: return ['방 이름 글자를 못 읽음']
    hit = {}
    for x, y, k in L:
        for i, q in enumerate(rooms):
            if len(q.get('pts') or []) >= 3 and inside(q['pts'], x, y): hit.setdefault(i, []).append(k)
    for i, q in enumerate(rooms):
        k = hit.get(i, [])
        if q.get('kind') == '방':
            if sum(1 for v in k if v != '다른 방') > 1: o.append('침실 합쳐짐(%s)' % q.get('name'))
            elif not k: o.append('이름 없는 방(%s)' % q.get('name'))
        elif '침실' in k: o.append('침실을 다른 칸으로(%s)' % q.get('name'))
    got = sum(1 for x, y, k in beds if any(len(q.get('pts') or []) >= 3 and inside(q['pts'], x, y) for q in rooms))
    if got < len(beds): o.append('침실 누락')
    return o


def read(ocr, im, rooms, np, cv2):
    """그림 전체를 한 번, 글자가 안 잡힌 방 칸은 그 칸만 두 배로 키워 한 번 더"""
    def one(a, ox=0, oy=0, s=1.0):
        r, _ = ocr(a); return [[x[1], round(float(x[2]), 2), [int(f(p[j] for p in x[0]) / s + (ox, oy)[j]) for f, j in ((min, 0), (min, 1), (max, 0), (max, 1))]] for x in r or []]
    T = one(im); L = labels(T); H, W = im.shape[:2]
    for q in rooms:
        P = q.get('pts') or []
        if q.get('kind') != '방' or len(P) < 3 or any(inside(P, x, y) for x, y, k in L): continue
        x0, y0, x1, y1 = (int(v) for v in (max(0, min(p[0] for p in P)), max(0, min(p[1] for p in P)), min(W, max(p[0] for p in P)), min(H, max(p[1] for p in P))))
        if x1 - x0 < 20 or y1 - y0 < 20: continue
        T += one(cv2.resize(im[y0:y1, x0:x1], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC), x0, y0, 2.0)
    return T


def main(todo, out):
    os.environ.setdefault('OMP_NUM_THREADS', '4')
    import numpy as np, cv2
    from huggingface_hub import hf_hub_download as get
    from rapidocr_onnxruntime import RapidOCR
    m = lambda f: get('monkt/paddleocr-onnx', f)
    # 가벼운 모델로 먼저 읽고(한 장 0.5초), 방 칸과 안 맞는 그림만 큰 모델로 다시 읽어 그 결과를 쓴다(글자를 놓친 것과 진짜 틀림을 가른다)
    K = dict(rec_model_path=m('languages/korean/rec.onnx'), rec_keys_path=m('languages/korean/dict.txt'), intra_op_num_threads=4, inter_op_num_threads=1); ocr = RapidOCR(**K); big = None
    try: R = json.load(open(out, encoding='utf-8'))
    except Exception: R = {}
    save = lambda: (json.dump(R, open(out + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False), os.replace(out + '.tmp', out)); t0 = time.time(); n = 0
    for k, img, plan in json.load(open(todo, encoding='utf-8')):
        if k in R: continue
        try:
            im = cv2.imdecode(np.fromfile(img, np.uint8), 1); q = json.load(open(plan, encoding='utf-8'))['rooms']; T = read(ocr, im, q, np, cv2)
            if check(T, q):
                big = big or RapidOCR(det_model_path=m('detection/v5/det.onnx'), **K); T = read(big, im, q, np, cv2)
            R[k] = T
        except Exception as e: R[k] = '오류 ' + str(e)[:80]
        n += 1
        if n % 25 == 0: save(); print(n, round(time.time() - t0), flush=True)
    save(); print('읽음', n, round(time.time() - t0))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
