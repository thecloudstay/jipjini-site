# -*- coding: utf-8 -*-
r"""학습 자료 만들기 — 대표가 고른 그림만 우리 그림체 학습 자료로 옮긴다.

  python make_dataset.py

D:\art_train\고르기\<회차>\고름.txt 의 번호 → 고른것\ 에 모으고,
D:\art_train\학습자료\10_jjstyle\ 에 그림 + 설명 글(.txt: 「jjstyle, 꼬리표…」)을 만든다.
외부 재료(옛 그림·사진)는 여기 들어오지 않는다(규격서: 그림체 학습은 우리가 뽑고 대표가 고른 그림으로만).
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

if __name__ == "__main__":
    main()
