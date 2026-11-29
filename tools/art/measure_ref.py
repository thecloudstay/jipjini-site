# -*- coding: utf-8 -*-
r"""화풍 폴더의 참고 그림에서 선 굵기·색 수·채도를 재어 채점 기준(채점기준.json)을 만든다.
그림은 어디에도 옮기지 않는다. 수치만 남긴다. 재는 방법은 scorer.py 의 ref_measure 와 같다.

  python measure_ref.py <화풍 폴더\dataset_raw> [기준 묶음 이름 ...]
  예) python measure_ref.py "D:\바탕화면\화풍학습\dataset_raw" sample toriyama_artbook_2
내놓는 것: D:\art_train\규격서\채점기준.json (없으면 이 파일 옆에 저장)
"""
import glob, json, os, sys, datetime
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
Image.MAX_IMAGE_PIXELS = None

def measure(im):
    """한 장 → {선굵기, 선편차, 단색면, 채도} 또는 None. 종이 바탕색은 빼고 잰다."""
    import cv2
    im = im.convert("RGB")
    if max(im.size) > 1600: im.thumbnail((1600, 1600))
    a = np.asarray(im); g = np.asarray(im.convert("L"))
    small = np.asarray(im.resize((256, max(1, int(256 * im.height / im.width)))))
    q = np.asarray(Image.fromarray(small).quantize(colors=32, method=Image.Quantize.MEDIANCUT).convert("RGB")).reshape(-1, 3).astype(int)
    vals, cnt = np.unique(q, axis=0, return_counts=True)
    bg = vals[cnt.argmax()]                                   # 가장 넓은 색 = 종이·바탕
    rgb = small.reshape(-1, 3).astype(int)
    far = np.abs(rgb - bg).max(1) > 28
    body = far & (rgb.max(1) > 70) & (rgb.min(1) < 240)       # 바탕·검은 선·흰 여백을 뺀 칠한 면
    if body.sum() < 600: return None
    hsv = np.asarray(Image.fromarray(small).convert("HSV")).reshape(-1, 3) / 255.0
    qi = np.asarray(Image.fromarray(small).quantize(colors=32, method=Image.Quantize.MEDIANCUT)).reshape(-1)[body]
    c = np.sort(np.bincount(qi, minlength=32))[::-1]
    flat = float(c[:12].sum() / c.sum()); sat = float(hsv[body, 1].mean())
    # 그림이 차지한 높이(내용 높이)로 선 굵기를 환산: 완성 그림(세로 1216)에 맞춘 값
    ys = np.where((np.abs(a.astype(int) - bg).max(2) > 28).any(1))[0]
    ch = (ys.max() - ys.min() + 1) if ys.size else g.shape[0]
    m = (g < 70).astype(np.uint8)
    if m.sum() < 500 or ch < 100: return None
    d = cv2.distanceTransform(m, cv2.DIST_L2, 3)
    ridge = (d >= cv2.dilate(d, np.ones((3, 3), np.uint8))) & (d > 0.5)
    wd = 2 * d[ridge] * (1216 / ch)
    if wd.size < 50: return None
    return {"선굵기": float(np.median(wd)), "선편차": float(np.std(wd) / (np.mean(wd) + 1e-6)), "단색면": flat, "채도": sat}

def main():
    root = sys.argv[1]; packs = sys.argv[2:] or ["sample", "toriyama_artbook_2"]
    rows = []
    for p in packs:
        for f in sorted(glob.glob(os.path.join(root, p, "*.png")) + glob.glob(os.path.join(root, p, "*.jpg"))):
            try: r = measure(Image.open(f))
            except Exception: r = None
            if r: rows.append(r)
    if len(rows) < 20: print(f"잰 그림이 {len(rows)}장뿐이라 기준을 만들지 않습니다."); return 1
    out = {"판": 1, "잰날": datetime.date.today().isoformat(), "기준묶음": packs, "장수": len(rows), "항목": {}}
    for k in ("선굵기", "선편차", "단색면", "채도"):
        v = np.array([r[k] for r in rows])
        out["항목"][k] = {"아래": round(float(np.percentile(v, 10)), 3), "가운데": round(float(np.median(v)), 3), "위": round(float(np.percentile(v, 90)), 3)}
    d = r"D:\art_train\규격서"
    path = os.path.join(d if os.path.isdir(d) else os.path.dirname(os.path.abspath(__file__)), "채점기준.json")
    if os.environ.get("JJ_REF_OUT"): path = os.environ["JJ_REF_OUT"]   # 시험용 저장 위치
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1)); print("저장:", path)

if __name__ == "__main__":
    sys.exit(main())
