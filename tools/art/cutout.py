# -*- coding: utf-8 -*-
r"""배경 지우기 — 애니 인물 분리 모델(skytnt/anime-seg isnetis, 아파치 2.0). 중앙처리장치로도 돈다.
모델: D:\art_train\모델\anime-seg\isnetis.onnx (art_setup.py 가 받음)

  python cutout.py <그림> <저장할 png>
"""
import os, sys
import numpy as np
from PIL import Image

MODEL = r"D:\art_train\모델\anime-seg\isnetis.onnx"
_s = None

def _sess():
    global _s
    if _s is None:
        import onnxruntime as ort
        prov = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
        s = ort.InferenceSession(MODEL, providers=prov); _s = (s, s.get_inputs()[0].name)
    return _s

def mask(im, s=1024):
    sess, name = _sess()
    a = np.asarray(im.convert("RGB"), dtype=np.float32) / 255.0
    h0, w0 = a.shape[:2]
    h, w = (s, int(s * w0 / h0)) if h0 > w0 else (int(s * h0 / w0), s)
    ph, pw = s - h, s - w
    x = np.zeros((s, s, 3), np.float32)
    x[ph // 2:ph // 2 + h, pw // 2:pw // 2 + w] = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR), np.float32) / 255.0
    m = sess.run(None, {name: x.transpose(2, 0, 1)[None]})[0][0][0]
    m = m[ph // 2:ph // 2 + h, pw // 2:pw // 2 + w]
    return Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).resize((w0, h0), Image.BILINEAR)

def cut(src, dst, crop=True):
    """배경을 투명하게 하고(가장자리 부드럽게), 인물 둘레만 남기고 잘라 저장. 남은 인물 면적 비율을 돌려준다."""
    im = Image.open(src).convert("RGB"); m = mask(im)
    out = im.convert("RGBA"); out.putalpha(m)
    box = m.point(lambda v: 255 if v > 40 else 0).getbbox()
    if crop and box:
        pad = 12; box = (max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad))
        out = out.crop(box)
    os.makedirs(os.path.dirname(dst) or ".", exist_ok=True); out.save(dst)
    return float((np.asarray(m) > 128).mean())

if __name__ == "__main__":
    print("인물 면적", round(cut(sys.argv[1], sys.argv[2]), 3))
