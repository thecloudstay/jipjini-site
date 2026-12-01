# -*- coding: utf-8 -*-
r"""둘째 줄(1050) 작은 모델 받기 — 둘째 줄 「모델받기」. 이미 있으면 건너뜀. 인증 키 없이 받는 공개 파일만.

  Depth Anything V2 Small ONNX(onnx-community/depth-anything-v2-small, 「License: apache-2.0」, 약 99MB)
    → D:\art_train\모델\depth-anything-v2-small\model.onnx
  Real-ESRGAN x4plus 애니 6B(xinntao/Real-ESRGAN v0.2.2.4 배포 파일, 저장소 「BSD 3-Clause License」, 약 18MB)
    → D:\art_train\모델\확대\RealESRGAN_x4plus_anime_6B.pth  (+ 같은 폴더 출처.txt 에 저작권 표시)
"""
import os, sys, time, urllib.request
ART = os.environ.get("JJ_ART", r"D:\art_train")
FILES = [
    ("https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx",
     os.path.join(ART, "모델", "depth-anything-v2-small", "model.onnx"), 50_000_000,
     "Depth Anything V2 Small (onnx-community 변환판) — License: apache-2.0"),
    ("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth",
     os.path.join(ART, "모델", "확대", "RealESRGAN_x4plus_anime_6B.pth"), 10_000_000,
     "Real-ESRGAN — BSD 3-Clause License, Copyright (c) 2021, Xintao Wang"),
]


def main():
    bad = 0
    for url, dst, least, note in FILES:
        if os.path.exists(dst) and os.path.getsize(dst) >= least: print("있음", dst); continue
        os.makedirs(os.path.dirname(dst), exist_ok=True); tmp = dst + ".받는중"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "art-lane/1"})
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    f.write(b)
            if os.path.getsize(tmp) < least: raise RuntimeError(f"크기 {os.path.getsize(tmp)} 가 너무 작음")
            os.replace(tmp, dst)
            open(os.path.join(os.path.dirname(dst), "출처.txt"), "a", encoding="utf-8").write(f"{time.strftime('%Y-%m-%d')} {os.path.basename(dst)} ← {url}\n  {note}\n")
            print("받음", dst, os.path.getsize(dst))
        except Exception as e:
            bad += 1; print("실패", url, type(e).__name__, str(e)[:150])
            try: os.remove(tmp)
            except Exception: pass
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
