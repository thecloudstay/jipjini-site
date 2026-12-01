# -*- coding: utf-8 -*-
r"""깊이·윤곽 뽑기 — 둘째 줄 「깊이」(GTX 1050, 모자라면 처리 장치) · 「윤곽」(처리 장치).

  python 깊이윤곽.py 깊이 <입력 폴더> <출력 폴더>   Depth Anything V2 Small(아파치 2.0, 허가대장 8번) 의 ONNX 판(onnx-community, 아파치 2.0)
  python 깊이윤곽.py 윤곽 <입력 폴더> <출력 폴더>   오픈씨브이 캐니 윤곽(중앙값 기준 자동 문턱) — 검은 바탕 흰 선(그림 프로그램 윤곽 조건 형식)
모델: D:\art_train\모델\depth-anything-v2-small\model.onnx (둘째 줄 「모델받기」가 받음)
장치: 둘째 줄이 CUDA_VISIBLE_DEVICES 로 1050 만 보이게 해 둠(안쪽 번호 0). 그래픽 카드 계산이 안 되면(파스칼 지원 빠진 판 등) 처리 장치로 내려 돎.
이미 뽑은 그림은 건너뜀. 내놓는 것: <출력>\<이름>_깊이.png(가까울수록 밝음, 입력과 같은 크기) · <이름>_윤곽.png · 장치.txt
"""
import glob, os, sys, time
import numpy as np
from PIL import Image
ART = os.environ.get("JJ_ART", r"D:\art_train")
MODEL = os.path.join(ART, "모델", "depth-anything-v2-small", "model.onnx")
SKIP = ("_깊이", "_윤곽", "_원본", "_인물자리", "_pose", "_depth", "_마스크")


def inputs(d): return [p for p in sorted(glob.glob(os.path.join(d, "*.png")) + glob.glob(os.path.join(d, "*.jpg"))) if not any(s in os.path.basename(p) for s in SKIP)]


def _sess(cpu=False):
    import onnxruntime as ort
    th = int(os.environ.get("JJ_THREADS", "2")); so = ort.SessionOptions(); so.intra_op_num_threads = th
    prov = ["CPUExecutionProvider"]
    if not cpu and os.environ.get("JJ_DEVICE") == "cuda" and "CUDAExecutionProvider" in ort.get_available_providers():
        try: ort.preload_dlls()
        except Exception: pass
        prov = [("CUDAExecutionProvider", {"device_id": 0}), "CPUExecutionProvider"]
    return ort.InferenceSession(MODEL, so, providers=prov)


def depth(src, dst):
    if not os.path.exists(MODEL): print("모델 없음:", MODEL, "— 둘째 줄 「모델받기」 먼저"); sys.exit(2)
    s = _sess(); dev = s.get_providers()[0]; name = s.get_inputs()[0].name
    mean, std = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)
    n = 0
    for p in inputs(src):
        o = os.path.join(dst, os.path.splitext(os.path.basename(p))[0] + "_깊이.png")
        if os.path.exists(o): continue
        im = Image.open(p).convert("RGB"); W, H = im.size
        k = 518 / min(W, H); w, h = max(14, round(W * k / 14) * 14), max(14, round(H * k / 14) * 14)
        x = ((np.asarray(im.resize((w, h), Image.BICUBIC), np.float32) / 255 - mean) / std).transpose(2, 0, 1)[None]
        try: y = s.run(None, {name: x})[0]
        except Exception as e:
            print("그래픽 카드 계산 실패 → 처리 장치로", type(e).__name__, str(e)[:120], flush=True)
            s = _sess(cpu=True); dev = "CPUExecutionProvider"; y = s.run(None, {name: x})[0]
        y = np.squeeze(y).astype(np.float32); y = (y - y.min()) / max(1e-6, y.max() - y.min())
        Image.fromarray((y * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC).save(o); n += 1
    open(os.path.join(dst, "장치.txt"), "w", encoding="utf-8").write(f"{time.strftime('%Y-%m-%d %H:%M')} 깊이 {n}장 {dev}\n")
    print("깊이", n, "장 ·", dev)


def edges(src, dst):
    import cv2
    cv2.setNumThreads(int(os.environ.get("JJ_THREADS", "2"))); n = 0
    for p in inputs(src):
        o = os.path.join(dst, os.path.splitext(os.path.basename(p))[0] + "_윤곽.png")
        if os.path.exists(o): continue
        g = np.asarray(Image.open(p).convert("L")); m = float(np.median(g))
        e = cv2.Canny(cv2.GaussianBlur(g, (3, 3), 0), int(max(0, 0.66 * m)), int(min(255, 1.33 * m)))
        Image.fromarray(e).save(o); n += 1
    print("윤곽", n, "장")


if __name__ == "__main__":
    mode, src, dst = sys.argv[1:4]; os.makedirs(dst, exist_ok=True)
    depth(src, dst) if mode == "깊이" else edges(src, dst)
