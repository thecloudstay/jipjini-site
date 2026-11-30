# -*- coding: utf-8 -*-
r"""학습 자료 만들기 — 대표가 고른 그림만 우리 그림체 학습 자료로 옮긴다.

  python make_dataset.py

D:\art_train\고르기\<회차>\고름.txt 의 번호 → 고른것\ 에 모으고,
D:\art_train\학습자료\10_jjstyle\ 에 그림 + 설명 글(.txt: 「jjstyle, 꼬리표…」)을 만든다.
규격서 판 2(2026-11-30 대표 결정): 기존 방식 + 대표가 모아 분류한 화풍 폴더 자료 학습 = 새 창작물.
화풍 폴더(D:\바탕화면\화풍학습\dataset_raw)의 분류표.csv 에서 「핵심」「보조」 묶음만 읽어, 쪽에서 그림 부분만 잘라
D:\art_train\학습자료\<되풀이>_jjstyle_ref\ 에 넣는다. 설명 글에는 작가·작품·인물 이름을 넣지 않는다(일반 꼬리표만).
"""
import csv, glob, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ART = r"D:\art_train"
PICK = os.path.join(ART, "고른것")
DS = os.path.join(ART, "학습자료", "10_jjstyle")
DROP = {"simple background", "white background", "masterpiece", "absurdres", "highres", "monochrome", "greyscale"}

def main():
    import tagger
    os.makedirs(PICK, exist_ok=True); os.makedirs(DS, exist_ok=True)
    n = 0
    for gf in glob.glob(os.path.join(ART, "고르기", "*", "고름.txt")):
        rn = os.path.basename(os.path.dirname(gf))
        nums = [int(x) for x in open(gf, encoding="utf-8").read().replace(",", " ").split() if x.isdigit()]
        idmap = {}
        try:
            with open(os.path.join(os.path.dirname(gf), "번호표.csv"), encoding="utf-8-sig") as f:
                idmap = {int(r["번호"]): r["id"] for r in csv.DictReader(f)}
        except Exception: pass
        for k in nums:
            src = os.path.join(os.path.dirname(gf), f"{k:02d}.png")
            name = f"{rn}_{idmap.get(k, k)}"
            dst = os.path.join(DS, name + ".png")
            if not os.path.exists(src) or os.path.exists(dst): continue
            shutil.copyfile(src, os.path.join(PICK, name + ".png")); shutil.copyfile(src, dst)
            tg, _ = tagger.tags(src)
            words = ["jjstyle"] + [t for t in tg if t not in DROP][:40]
            open(dst[:-4] + ".txt", "w", encoding="utf-8").write(", ".join(words)); n += 1
    total = len(glob.glob(os.path.join(DS, "*.png")))
    print(f"학습 자료 새로 {n}장 · 모두 {total}장 (30장부터 학습 권장)")
    return total

REF = r"D:\바탕화면\화풍학습\dataset_raw"
REF_DROP = DROP | {"text focus", "english text", "japanese text", "copyright name", "character name", "artist name", "signature",
                   "watermark", "logo", "page number", "cover", "cover page", "border", "scan", "traditional media"}

BAD_REF = {"text focus", "photo (medium)", "photo background", "realistic", "text-only page", "logo", "cover page", "english text", "japanese text"}

def _cuts(m, axis, gap):
    """한 방향으로 빈 띠(gap 이상)를 찾아 내용 구간들을 돌려준다."""
    import numpy as np
    on = m.mean(axis=1 - axis) > 0.01
    seg, st, blank = [], None, 0
    for i, v in enumerate(on):
        if v:
            if st is None: st = i
            blank = 0
        elif st is not None:
            blank += 1
            if blank >= gap: seg.append((st, i - blank + 1)); st = None; blank = 0
    if st is not None: seg.append((st, len(on)))
    return seg

def crops(im, min_side=400):
    """쪽 한 장 → 그림 덩어리 상자들. 바탕색을 뺀 내용을 가로·세로 빈 띠로 번갈아 나눈다(추가 도구 없이 넘파이만)."""
    import numpy as np
    from PIL import Image
    a = np.asarray(im.convert("RGB")).astype(int)
    small = np.asarray(im.convert("RGB").resize((128, max(1, 128 * im.height // im.width))))
    q = np.asarray(Image.fromarray(small).quantize(colors=16, method=Image.Quantize.MEDIANCUT).convert("RGB")).reshape(-1, 3)
    vals, cnt = np.unique(q, axis=0, return_counts=True)
    bg = vals[cnt.argmax()].astype(int)
    m = np.abs(a - bg).max(2) > 30
    out = []
    def rec(x0, y0, x1, y1, depth):
        sub = m[y0:y1, x0:x1]
        if sub.size == 0: return
        rows = _cuts(sub, 0, max(8, int(0.02 * im.height))); cols = _cuts(sub, 1, max(8, int(0.02 * im.width)))
        if depth < 4 and (len(rows) > 1 or len(cols) > 1):
            if len(rows) > 1:
                for r0, r1 in rows: rec(x0, y0 + r0, x1, y0 + r1, depth + 1)
            else:
                for c0, c1 in cols: rec(x0 + c0, y0, x0 + c1, y1, depth + 1)
            return
        if rows and cols:
            y0, y1 = y0 + rows[0][0], y0 + rows[-1][1]; x0, x1 = x0 + cols[0][0], x0 + cols[-1][1]
        w, h = x1 - x0, y1 - y0
        if min(w, h) < min_side or m[y0:y1, x0:x1].mean() < 0.25: return      # 작은 조각·글줄은 버림
        out.append((x0, y0, x1, y1))
    rec(0, 0, im.width, im.height, 0)
    return out

def ref_set(target_steps=2000, epochs=12):
    """화풍 폴더의 핵심·보조 묶음 → 학습 자료. 돌려주는 값: 장수."""
    import tagger
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    try:
        with open(os.path.join(REF, "분류표.csv"), encoding="utf-8-sig") as f:
            packs = [r["폴더"] for r in csv.DictReader(f) if r.get("화풍 학습", r.get("주 화풍 학습", "")) in ("핵심", "보조")]
    except Exception as e:
        print("분류표를 읽지 못했습니다:", e); return 0
    tmp = os.path.join(ART, "학습자료", "_ref_tmp")
    if os.path.isdir(tmp): shutil.rmtree(tmp)
    os.makedirs(tmp)
    _, _, _, names, cats = tagger._load()
    general = {n for n, c in zip(names, cats) if c == 0}                    # 일반 꼬리표만(인물·작품 이름 갈래는 뺌)
    n = skipped = 0
    for pk in packs:
        for f in sorted(glob.glob(os.path.join(REF, pk, "*.png")) + glob.glob(os.path.join(REF, pk, "*.jpg"))):
            try: im = Image.open(f).convert("RGB")
            except Exception: continue
            for k, (x0, y0, x1, y1) in enumerate(crops(im), 1):
                c = im.crop((x0, y0, x1, y1))
                if max(c.size) > 1536: c.thumbnail((1536, 1536), Image.LANCZOS)
                dst = os.path.join(tmp, f"{pk}_{os.path.basename(f)[:-4]}_{k}.png"); c.save(dst)
                tg, rate = tagger.tags(dst)
                # 옆으로 누운 쪽 바로잡기: 돌려 본 것이 꼬리표 확신이 뚜렷이 높으면 그 방향으로 저장
                best, bs = None, sum(tg.values())
                for ang in (90, 270):
                    r = c.rotate(ang, expand=True); r.save(dst[:-4] + "_r.png")
                    t2, r2 = tagger.tags(dst[:-4] + "_r.png")
                    if sum(t2.values()) > bs * 1.15: best, bs, tg, rate = r, sum(t2.values()), t2, r2
                    os.remove(dst[:-4] + "_r.png")
                if best is not None: best.save(dst)
                bad = (rate in ("questionable", "explicit") or len(tg) < 6 or BAD_REF & set(tg)
                       or ("no humans" in tg and ("monochrome" in tg or "greyscale" in tg)))
                if bad:                                            # 글·사진·빈 쪽·제목 글자는 버림
                    os.remove(dst); skipped += 1; continue
                words = ["jjstyle"] + [t for t in tg if t in general and t not in REF_DROP][:40]
                open(dst[:-4] + ".txt", "w", encoding="utf-8").write(", ".join(words)); n += 1
    for old in glob.glob(os.path.join(ART, "학습자료", "*_jjstyle_ref")): shutil.rmtree(old)
    rep = max(1, round(target_steps / (epochs * max(n, 1))))
    final = os.path.join(ART, "학습자료", f"{rep}_jjstyle_ref")
    if n: os.rename(tmp, final)
    else: shutil.rmtree(tmp)
    print(f"참고 묶음 {packs} → 학습 자료 {n}장 (버림 {skipped}) · 되풀이 {rep} · 예상 걸음 {n * rep * epochs} → {final}")
    return n

if __name__ == "__main__":
    main()
    ref_set()
