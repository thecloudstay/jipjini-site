# -*- coding: utf-8 -*-
r"""한 회차 돌리기 — 초안 → 자세 뼈대 → 채점 → 상위만 완성 → 채점 → 상위 16장 고르기 판.

  python loop.py <회차=고정시험> [상위비율=0.3] [고르기장수=16]

내놓는 것: D:\art_train\고르기\<회차>\01.png … 16.png, 모아보기.jpg(번호 붙은 한 장), 요약.txt
대표가 고른 번호는 D:\art_train\고르기\<회차>\고름.txt 에 「3 7 12」처럼 적힌다(총감독이 넣음) → make_dataset.py 가 학습 자료로 옮긴다.
"""
import csv, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import painter, scorer, sorter, comfy
from PIL import Image, ImageDraw

ART = r"D:\art_train"

def ranked(round_name, stage):
    p = os.path.join(ART, "결과", round_name, f"{stage}_채점.csv")
    with open(p, encoding="utf-8-sig") as f: rs = list(csv.DictReader(f))
    return sorted((r for r in rs if r["판정"] != "탈락"), key=lambda r: -float(r["합계"])), rs

def sheet(files, out, cols=4, w=300):
    if not files: return
    ims = [Image.open(f).convert("RGB") for f in files]
    h = int(w * ims[0].height / ims[0].width)
    S = Image.new("RGB", (cols * w, ((len(ims) + cols - 1) // cols) * (h + 28)), "white"); d = ImageDraw.Draw(S)
    for i, im in enumerate(ims):
        x, y = (i % cols) * w, (i // cols) * (h + 28)
        S.paste(im.resize((w, h)), (x, y + 28)); d.text((x + 8, y + 6), f"{i + 1:02d}", fill="black")
    S.save(out, quality=88)

def main(rn="고정시험", top=0.3, pick=16):
    t0 = time.time()
    if comfy.gpu_mem_gb() < 8: print("그래픽카드(8GB 이상)가 보이지 않아 회차를 돌리지 않습니다."); return
    painter.paint(rn, "초안")
    sorter.result_poses(rn, "초안")
    scorer.score(rn, "초안")
    good, allr = ranked(rn, "초안")
    keep = good[:max(pick, int(len(allr) * top))]
    ids = os.path.join(ART, "결과", rn, "완성할것.txt"); open(ids, "w", encoding="utf-8").write("\n".join(r["id"] for r in keep))
    painter.paint(rn, "완성", {r["id"] for r in keep})
    sorter.result_poses(rn, "완성")
    scorer.score(rn, "완성")
    best, allf = ranked(rn, "완성")
    gd = os.path.join(ART, "고르기", rn); os.makedirs(gd, exist_ok=True)
    files = []
    with open(os.path.join(gd, "번호표.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["번호", "id", "합계", "탈락사유"])
        for i, r in enumerate(best[:pick]):
            src = os.path.join(ART, "결과", rn, "완성", r["파일"]); dst = os.path.join(gd, f"{i + 1:02d}.png")
            shutil.copyfile(src, dst); files.append(dst); w.writerow([i + 1, r["id"], r["합계"], r["탈락사유"]])
    sheet(files, os.path.join(gd, "모아보기.jpg"))
    reasons = {}
    for r in allr:
        for x in (r["탈락사유"] or "").split(" / "):
            k = x.split(" ")[0] if x else ""
            if k and r["판정"] == "탈락": reasons[k] = reasons.get(k, 0) + 1
    s = (f"{time.strftime('%Y-%m-%d %H:%M')} 회차 {rn}\n초안 {len(allr)}장 → 완성 {len(keep)}장 → 고르기 {len(files)}장\n"
         f"초안 통과·경계 {len(good)} / 탈락 {len(allr) - len(good)}\n탈락 사유 {reasons}\n걸린 시간 {(time.time() - t0) / 60:.0f}분\n")
    open(os.path.join(gd, "요약.txt"), "w", encoding="utf-8").write(s); print(s)

if __name__ == "__main__":
    a = sys.argv
    main(a[1] if len(a) > 1 else "고정시험", float(a[2]) if len(a) > 2 else 0.3, int(a[3]) if len(a) > 3 else 16)
