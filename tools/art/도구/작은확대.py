# -*- coding: utf-8 -*-
r"""작은 확대 모델 — 둘째 줄 「확대」(GTX 1050, 모자라면 처리 장치).

  python 작은확대.py <입력 폴더> <출력 폴더> [배=2]
모델: Real-ESRGAN x4plus 애니 6B(RealESRGAN_x4plus_anime_6B.pth, 저장소 BSD 3조항 — 상업 사용 가능, 저작권 표시 유지)
      D:\art_train\모델\확대\RealESRGAN_x4plus_anime_6B.pth (둘째 줄 「모델받기」가 받음). 그림 프로그램 파이썬에 이미 있는 spandrel·torch 로 불러옴.
4배로 키운 뒤 「배」에 맞게 줄임(2배면 1152×864 → 2304×1728). 256 조각으로 나눠 돌려 2GB 카드에도 들어가게.
그래픽 카드(파스칼 1050)를 torch 가 지원하지 않으면 처리 장치로 내려 돎(느림 — 장당 수 분). 이미 키운 그림은 건너뜀.
"""
import glob, os, sys, time
import numpy as np
from PIL import Image
ART = os.environ.get("JJ_ART", r"D:\art_train")
MODEL = os.path.join(ART, "모델", "확대", "RealESRGAN_x4plus_anime_6B.pth")
TILE, PAD = 256, 16


def device():
    import torch
    torch.set_num_threads(int(os.environ.get("JJ_THREADS", "2")))
    if os.environ.get("JJ_DEVICE") == "cuda" and torch.cuda.is_available():
        try: (torch.ones(8, device="cuda") * 2).sum().item(); return torch.device("cuda")
        except Exception as e: print("그래픽 카드 계산 안 됨 → 처리 장치", str(e)[:120], flush=True)
    return torch.device("cpu")


def up4(model, a, dev):
    import torch
    H, W = a.shape[:2]; out = np.zeros((H * 4, W * 4, 3), np.float32)
    x = torch.from_numpy(a.transpose(2, 0, 1)).float().div(255)[None]
    for y0 in range(0, H, TILE):
        for x0 in range(0, W, TILE):
            ya, xa, yb, xb = max(0, y0 - PAD), max(0, x0 - PAD), min(H, y0 + TILE + PAD), min(W, x0 + TILE + PAD)
            with torch.no_grad(): t = model(x[:, :, ya:yb, xa:xb].to(dev)).clamp(0, 1).cpu()[0].numpy().transpose(1, 2, 0)
            ty, tx = (y0 - ya) * 4, (x0 - xa) * 4; hh, ww = min(TILE, H - y0) * 4, min(TILE, W - x0) * 4
            out[y0 * 4:y0 * 4 + hh, x0 * 4:x0 * 4 + ww] = t[ty:ty + hh, tx:tx + ww]
    return (out * 255).round().astype(np.uint8)


def main(src, dst, k=2):
    if not os.path.exists(MODEL): print("모델 없음:", MODEL, "— 둘째 줄 「모델받기」 먼저"); sys.exit(2)
    import spandrel
    dev = device(); model = spandrel.ModelLoader().load_from_file(MODEL).model.eval().to(dev)
    os.makedirs(dst, exist_ok=True); n = 0; t0 = time.time()
    for p in sorted(glob.glob(os.path.join(src, "*.png"))):
        b = os.path.basename(p)
        if any(s in b for s in ("_원본", "_인물자리", "_깊이", "_윤곽", "_마스크")): continue
        o = os.path.join(dst, b[:-4] + f"_확대{k}.png")
        if os.path.exists(o): continue
        im = Image.open(p).convert("RGB"); W, H = im.size
        r = Image.fromarray(up4(model, np.asarray(im), dev))
        if k != 4: r = r.resize((W * k, H * k), Image.LANCZOS)
        r.save(o); n += 1; print(f"  {b} → {r.size} ({time.time() - t0:.0f}초)", flush=True)
    print("확대", n, "장 ·", dev)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 2)
