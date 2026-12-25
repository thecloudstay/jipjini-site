# -*- coding: utf-8 -*-
"""평면도 글자 읽기 — 저장소의 한국어 모델(assets/ocr, PP-OCRv5, Apache-2.0)을 onnxruntime 으로. 돌려줌: [(글, 믿음, 가운데x, 가운데y, 폭, 높이, 세로글자?)] 원본 화소"""
import os
import cv2, numpy as np
D = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets', 'ocr')); M = {}
def ses(n):
    import onnxruntime as o
    if n not in M: s = o.SessionOptions(); s.log_severity_level = 3; M[n] = o.InferenceSession(os.path.join(D, n), s, providers=['CPUExecutionProvider'])
    return M[n]
def rec(c):
    if 'd' not in M: M['d'] = open(os.path.join(D, 'dict.txt'), encoding='utf-8').read().split('\n')
    h, w = c.shape[:2]; W = max(48, min(640, int(np.ceil(48*w/h)))); x = cv2.resize(c, (W, 48), interpolation=cv2.INTER_CUBIC).astype(np.float32)/255; x = np.pad((x-.5)/.5, ((0, 0), (0, max(0, 160-W)), (0, 0)))[None].transpose(0, 3, 1, 2); s = ses('rec.onnx'); p = s.run(None, {s.get_inputs()[0].name: x})[0][0]; k = p.argmax(1); q = p.max(1); t, v, last = '', [], 0
    for i, a in enumerate(k):
        if a and a != last: t += M['d'][a] if a < len(M['d']) else ' '; v.append(q[i])
        last = a
    return t.strip(), float(np.mean(v)) if v else 0.
def read(img, up=2):
    b = cv2.resize(img, None, fx=up, fy=up, interpolation=cv2.INTER_CUBIC); H, W = b.shape[:2]; h, w = H//32*32, W//32*32; x = (cv2.resize(b, (w, h)).astype(np.float32)/255-[.485, .456, .406])/[.229, .224, .225]; s = ses('det.onnx'); p = s.run(None, {s.get_inputs()[0].name: x.astype(np.float32)[None].transpose(0, 3, 1, 2)})[0][0, 0]; out = []
    for c in cv2.findContours((p > .3).astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x0, y0, a, d = cv2.boundingRect(c)
        if a < 6 or d < 6 or p[y0:y0+d, x0:x0+a].max() < .5: continue
        e = int(min(a, d)*.55)+2; x0, y0, x1, y1 = [int(v) for v in (max(0, x0-e)*W/w, max(0, y0-e)*H/h, min(w, x0+a+e)*W/w, min(h, y0+d+e)*H/h)]; q = b[y0:y1, x0:x1]; up_ = (y1-y0) > 1.4*(x1-x0); t, v = rec(cv2.rotate(q, cv2.ROTATE_90_CLOCKWISE) if up_ else q)
        if t and v > .5: out.append((t, round(v, 2), (x0+x1)/2/up, (y0+y1)/2/up, (x1-x0)/up, (y1-y0)/up, up_))
    return out
if __name__ == '__main__':
    import sys
    for t in read(cv2.imdecode(np.fromfile(sys.argv[1], np.uint8), 1)): print(t)
