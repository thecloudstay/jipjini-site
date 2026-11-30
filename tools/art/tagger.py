# -*- coding: utf-8 -*-
r"""그림 꼬리표 모델(더블유디 꼬리표 3판 비트, 아파치 2.0) — 그래픽카드 없이 중앙처리장치로도 돈다.
모델 파일: D:\art_train\모델\wd-vit-tagger-v3\model.onnx, selected_tags.csv (8번 설치 파일이 받음)
"""
import csv, os
import numpy as np
from PIL import Image

MDIR = r"D:\art_train\모델\wd-vit-tagger-v3"
_s = None

def _small_card():
    """카드가 둘 이상이면 메모리가 가장 작은 카드(학습에 안 쓰는 쪽) 번호. JJ_TAGGER_GPU 로 바꿀 수 있음."""
    if os.environ.get("JJ_TAGGER_GPU"): return int(os.environ["JJ_TAGGER_GPU"])
    try:
        import subprocess
        o = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.total", "--format=csv,noheader,nounits"], capture_output=True,
                           text=True, timeout=20, creationflags=0x08000000 if os.name == "nt" else 0).stdout
        g = sorted((int(m), int(i)) for i, m in (l.split(",") for l in o.strip().splitlines() if "," in l))
        return g[0][1] if len(g) > 1 else 0
    except Exception:
        return 0

def _load():
    global _s
    if _s: return _s
    os.environ.setdefault("CUDA_DEVICE_ORDER", "PCI_BUS_ID")
    import onnxruntime as ort
    # 2026-11-30: 그래픽카드 계산 부품(CUDA·cuDNN 라이브러리)을 못 찾아 중앙처리장치로만 돌았음(학습 자료 만들기 30분).
    # 그림생성 프로그램 쪽 torch 가 가진 라이브러리를 먼저 불러온 뒤, 놀고 있는 작은 카드(GTX 1050)에서 돌린다.
    try: ort.preload_dlls()
    except Exception:
        try: import torch  # noqa: F401
        except Exception: pass
    sess = None
    if "CUDAExecutionProvider" in ort.get_available_providers():
        try:
            sess = ort.InferenceSession(os.path.join(MDIR, "model.onnx"),
                                        providers=[("CUDAExecutionProvider", {"device_id": _small_card()}), "CPUExecutionProvider"])
        except Exception as e:
            print("꼬리표: 그래픽카드 실패, 중앙처리장치로", type(e).__name__)
    if sess is None:
        sess = ort.InferenceSession(os.path.join(MDIR, "model.onnx"), providers=["CPUExecutionProvider"])
    print("꼬리표 계산:", sess.get_providers()[0])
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
