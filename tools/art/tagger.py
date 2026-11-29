# -*- coding: utf-8 -*-
r"""그림 꼬리표 모델(더블유디 꼬리표 3판 비트, 아파치 2.0) — 그래픽카드 없이 중앙처리장치로도 돈다.
모델 파일: D:\art_train\모델\wd-vit-tagger-v3\model.onnx, selected_tags.csv (8번 설치 파일이 받음)
"""
import csv, os
import numpy as np
from PIL import Image

MDIR = r"D:\art_train\모델\wd-vit-tagger-v3"
_s = None

def _load():
    global _s
    if _s: return _s
    import onnxruntime as ort
    prov = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
    sess = ort.InferenceSession(os.path.join(MDIR, "model.onnx"), providers=prov)
    names, cats = [], []
    with open(os.path.join(MDIR, "selected_tags.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            names.append(r["name"].replace("_", " ")); cats.append(int(r["category"]))
    inp = sess.get_inputs()[0]
    _s = (sess, inp.name, int(inp.shape[1]), names, np.array(cats))
    return _s

def tags(path, gen=0.35, char=0.85):
    """그림 → ({꼬리표: 점수}, 등급). 등급은 general/sensitive/questionable/explicit 중 가장 높은 것."""
    sess, iname, size, names, cats = _load()
    im = Image.open(path).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255)); bg.alpha_composite(im); im = bg.convert("RGB")
    w, h = im.size; s = max(w, h)
    sq = Image.new("RGB", (s, s), (255, 255, 255)); sq.paste(im, ((s - w) // 2, (s - h) // 2))
    x = np.asarray(sq.resize((size, size), Image.BICUBIC), dtype=np.float32)[:, :, ::-1]
    p = sess.run(None, {iname: np.ascontiguousarray(x[None])})[0][0]
    out = {}
    for i, v in enumerate(p):
        c = cats[i]
        if (c == 0 and v >= gen) or (c == 4 and v >= char): out[names[i]] = round(float(v), 3)
    rate = {names[i]: float(p[i]) for i in range(len(p)) if cats[i] == 9}
    return out, (max(rate, key=rate.get) if rate else "")
