# -*- coding: utf-8 -*-
r"""눈금자 등신재기 — 배우 층 판정 돕기 공용 도구 (2026-12-03 줄진행기: 눈검수전수\스크립트\자붙이기.py 복사본의 박힌 경로를 인자로).

그림(흰 바탕 배우 층) 사본에 가로 눈금(20px마다, 100px마다 숫자)과 흰 바탕이 아닌 덩어리(사람)의 상자·위아래 끝 y 를 그려
<출력>\<그림이름>_자.png 로 남긴다. 인형층을 주면 같은 눈금을 그린 사본 <출력>\<그림이름>_인형_자.png 도 만든다. 원본은 건드리지 않는다.

쓰기
  python 눈금자_등신재기.py --그림 <png> [--그림 <png> …] [--인형층 <png>] --출력 <폴더> [--긴변 1600] [--json]
  python 눈금자_등신재기.py --목록 <대상목록.json> --출력 <폴더>      (옛 눈검수전수 방식: 「층」=배우 항목의 「경로」·「인형층사본」)
불러 쓰기
  import 눈금자_등신재기 as R;  R.ruler(그림, 출력폴더, 인형층=None, 긴변=1600) → {"자사본", "인형자사본", "덩어리": [(x0,y0,x1,y1,화소)], "배율"}
「덩어리」 좌표는 원본 그림 화소 기준(긴변으로 줄였으면 사본 위 숫자는 원본 y 로 적음).
"""
import argparse, json, os, sys
import numpy as np
from PIL import Image, ImageDraw

try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass


def blobs_of(a, white=225, col_min=3, gap=12, min_px=3000):
    """흰 바탕이 아닌 세로 덩어리(사람 하나 ≈ 덩어리 하나) → [(x0, y0, x1, y1, 화소)]."""
    fg = a.min(axis=2) < white
    cols = fg.sum(axis=0) > col_min
    out, x, W = [], 0, fg.shape[1]
    while x < W:
        if cols[x]:
            x0 = x
            while x < W and (cols[x] or cols[x:x + gap].any()): x += 1
            sub = fg[:, x0:x]; rows = np.where(sub.sum(axis=1) > 2)[0]
            if len(rows) and sub.sum() > min_px: out.append((int(x0), int(rows[0]), int(x), int(rows[-1]), int(sub.sum())))
        x += 1
    return out


def _draw(im, blobs, k):
    """im(이미 줄인 사본)에 눈금·덩어리 상자. 숫자는 원본 y(= 사본 y ÷ k)."""
    d = ImageDraw.Draw(im); W, H = im.size
    step = 20 * k
    y = 0.0; i = 0
    while y < H:
        big = i % 5 == 0
        d.line([(0, y), (40 if big else 14, y)], fill=(255, 0, 0), width=1)
        d.line([(W - (40 if big else 14), y), (W, y)], fill=(255, 0, 0), width=1)
        if big:
            d.text((42, y - 5), str(i * 20), fill=(255, 0, 0)); d.text((W - 70, y - 5), str(i * 20), fill=(255, 0, 0))
        y += step; i += 1
    for (x0, y0, x1, y1, s) in blobs:
        d.rectangle([x0 * k, y0 * k, x1 * k, y1 * k], outline=(0, 160, 255))
        d.text((x0 * k + 2, y1 * k + 2), f"y{y0}-{y1} 키{y1 - y0}", fill=(0, 120, 255))
    return im


def ruler(src, out_dir, 인형층=None, 긴변=1600, stem=None):
    os.makedirs(out_dir, exist_ok=True)
    stem = stem or os.path.splitext(os.path.basename(src))[0]
    im = Image.open(src).convert("RGB")
    blobs = blobs_of(np.asarray(im).astype(int))
    k = min(1.0, float(긴변) / max(im.size)) if 긴변 else 1.0
    if k < 1.0: im = im.resize((round(im.size[0] * k), round(im.size[1] * k)), Image.LANCZOS)
    dst = os.path.join(out_dir, stem + "_자.png"); _draw(im, blobs, k).save(dst)
    rec = {"그림": src, "자사본": dst, "덩어리": blobs, "배율": round(k, 4), "크기": list(Image.open(src).size)}
    if 인형층 and os.path.isfile(인형층):
        dm = Image.open(인형층).convert("RGBA")
        bg = Image.new("RGBA", dm.size, (255, 255, 255, 255)); bg.alpha_composite(dm); dm = bg.convert("RGB")
        db = blobs_of(np.asarray(dm).astype(int))
        kd = min(1.0, float(긴변) / max(dm.size)) if 긴변 else 1.0
        if kd < 1.0: dm = dm.resize((round(dm.size[0] * kd), round(dm.size[1] * kd)), Image.LANCZOS)
        dd = os.path.join(out_dir, stem + "_인형_자.png"); _draw(dm, db, kd).save(dd)
        rec.update(인형층=인형층, 인형자사본=dd, 인형덩어리=db)
    return rec


def _old_list(path, out_dir):
    """옛 눈검수전수 방식: 대상목록.json 의 배우 항목마다 자 사본(인형층은 항목의 「인형층사본」이 있으면 그것)."""
    items = json.load(open(path, encoding="utf-8"))
    for it in items:
        if it.get("층") != "배우": continue
        stem = f"{it.get('번호', 0):03d}_{it.get('컷', '')}_배우" if "번호" in it else None
        r = ruler(it["경로"], out_dir, it.get("인형층사본"), 긴변=0, stem=stem)
        it["자사본"] = r["자사본"]; it["덩어리"] = r["덩어리"]
        print(it.get("번호"), it.get("컷"), os.path.basename(it["경로"]), "덩어리:", [(b[1], b[3], b[0], b[2]) for b in r["덩어리"]])
    json.dump(items, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def main(argv=None):
    ap = argparse.ArgumentParser(description="배우 층 눈금 사본 만들기")
    ap.add_argument("--그림", action="append", default=[])
    ap.add_argument("--인형층")
    ap.add_argument("--출력", required=True)
    ap.add_argument("--긴변", type=int, default=1600)
    ap.add_argument("--목록")
    ap.add_argument("--json", action="store_true", help="결과를 한 줄 JSON 으로")
    a = ap.parse_args(argv)
    if a.목록: _old_list(a.목록, a.출력); return 0
    if not a.그림: ap.error("--그림 또는 --목록 이 필요")
    for g in a.그림:
        r = ruler(g, a.출력, a.인형층, a.긴변)
        print(json.dumps(r, ensure_ascii=False) if a.json else f"{os.path.basename(g)} → {r['자사본']} · 덩어리 {[(b[1], b[3], b[0], b[2]) for b in r['덩어리']]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
