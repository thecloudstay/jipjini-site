# -*- coding: utf-8 -*-
r"""가) 화풍 폴더(대표가 모은 90년대 만화·애니 자료)에서 소품·동물·살림살이가 나온 부분을 자동으로 오려 낸다.

  python 소품오려내기.py [판]          {"작업": "실행", "파일": "소품오려내기"}

순서: 분류표.csv 에서 「핵심·보조·검수 후 일부」 묶음 → 쪽마다 그림 덩어리 자르기(make_dataset.crops, 인물 그림체 학습과 같은 방법)
      → 덩어리 안을 두 크기 창(짧은 변의 55%·35%, 반씩 겹침)으로 훑으며 그림 꼬리표(작은 카드 1050) →
      ① 사람 꼬리표 없음 ② 사물·동물 꼬리표가 하나 이상 ③ 글자 꼬리표 없음 ④ 애니 인물 분리 모델로 본 사람 면적 5% 미만
      → 겹치는 창은 점수 높은 하나만 → 짧은 변 320 화소 미만 버림, 768 미만은 키움(키운 것은 이름에 _up)
결과: D:\art_train\학습자료_소품\<판>\N_jjprop_ref\ (그림 + .txt, N 은 소품벌크가 정함 — 여기서는 _ref_tmp 에 모음) · 오려낸묶음.png · 오려내기_기록.csv
흑백 그림·글자 쪽·기계 연필 설정화(분류표 「기계」)는 넣지 않는다.
"""
import csv, glob, json, os, sys, time
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ART = r"D:\art_train"
REF = r"D:\바탕화면\화풍학습\dataset_raw"
USE = ("핵심", "보조", "검수 후 일부")
THING = {"dog", "cat", "bird", "animal", "fish", "horse", "rabbit", "plant", "potted plant", "flower", "tree", "cup", "teacup", "mug", "kettle", "teapot",
         "pot", "bowl", "plate", "food", "fruit", "bottle", "box", "chair", "table", "desk", "bed", "couch", "lamp", "clock", "book", "bag", "basket",
         "umbrella", "television", "phone", "radio", "barrel", "crate", "bucket", "shelf", "bookshelf", "window", "door", "vase", "candle", "hat",
         "sword", "shield", "car", "motorcycle", "bicycle", "vehicle focus", "ground vehicle", "tools", "hammer", "ladder", "rope", "sack", "jar",
         "drinking glass", "can", "pillow", "blanket", "cushion", "stool", "cabinet", "drawer", "refrigerator", "stove", "pan", "frying pan",
         "chopsticks", "spoon", "fork", "knife", "toy", "stuffed toy", "ball", "egg", "bread", "meat", "rice", "cake"}

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

def packs():
    with open(os.path.join(REF, "분류표.csv"), encoding="utf-8-sig") as f:
        return [r["폴더"] for r in csv.DictReader(f)
                if r.get("화풍 학습", r.get("주 화풍 학습", "")) in USE and "기계" not in (r.get("분류", "") + r.get("화풍 학습", ""))]

def windows(w, h):
    s = min(w, h); out = []
    for k in (0.55, 0.35):
        z = int(s * k)
        if z < 320: continue
        st = max(1, z // 2)
        for y in range(0, max(1, h - z + 1), st):
            for x in range(0, max(1, w - z + 1), st): out.append((x, y, x + z, y + z))
    return out[:60]   # 한 덩어리에서 너무 많이 보지 않게

def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy; u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u else 0

def run(ver=None, limit=400):
    import numpy as np, tagger, make_dataset, cutout
    from PIL import Image
    import 소품고르기 as P
    Image.MAX_IMAGE_PIXELS = None
    ver = ver or ("판" + time.strftime("%Y%m%d"))
    root = os.path.join(ART, "학습자료_소품", ver); tmp = os.path.join(root, "_ref_tmp"); os.makedirs(tmp, exist_ok=True)
    rows, got, seen = [], [], []
    try: pk = packs()
    except Exception as e: log("분류표를 못 읽음:", e); return 0, root
    log("묶음:", pk)
    for pkn in pk:
        files = sorted(glob.glob(os.path.join(REF, pkn, "*.png")) + glob.glob(os.path.join(REF, pkn, "*.jpg")))
        for f in files:
            if len(got) >= limit: break
            try: page = Image.open(f).convert("RGB")
            except Exception: continue
            for bi, (x0, y0, x1, y1) in enumerate(make_dataset.crops(page, min_side=320), 1):
                blk = page.crop((x0, y0, x1, y1))
                try: pm = np.asarray(cutout.mask(blk)) > 128          # 사람(애니 인물) 자리
                except Exception: pm = None
                cand = []
                for wb in windows(*blk.size):
                    c = blk.crop(wb); tp = os.path.join(tmp, "_win.png"); c.save(tp)
                    try: tg, rate = tagger.tags(tp)
                    except Exception: continue
                    tl = set(tg)
                    if tl & P.PERSON or tl & P.TEXT or rate not in ("general", "") or {"monochrome", "greyscale", "comic"} & tl: continue
                    th = tl & THING
                    if not th: continue
                    if pm is not None and pm[wb[1]:wb[3], wb[0]:wb[2]].mean() > 0.05: continue
                    cand.append((sum(tg[t] for t in th), wb, tg))
                cand.sort(key=lambda r: -r[0]); keep = []
                for sc, wb, tg in cand:
                    if all(iou(wb, k[1]) < 0.3 for k in keep): keep.append((sc, wb, tg))
                for k, (sc, wb, tg) in enumerate(keep[:4], 1):
                    c = blk.crop(wb); h = P.dhash(c)
                    if any(bin(h ^ s).count("1") <= 4 for s in seen): continue
                    seen.append(h); up = min(c.size) < 768
                    if up: c = c.resize((max(768, c.width * 768 // min(c.size)), max(768, c.height * 768 // min(c.size))), Image.LANCZOS)
                    nm = f"{pkn}_{os.path.splitext(os.path.basename(f))[0]}_{bi}_{k}{'_up' if up else ''}"
                    c.save(os.path.join(tmp, nm + ".png"))
                    cap = [P.TRIG] + P.content_tags(tg)
                    if "no humans" not in cap: cap.insert(1, "no humans")
                    open(os.path.join(tmp, nm + ".txt"), "w", encoding="utf-8").write(", ".join(cap))
                    got.append(os.path.join(tmp, nm + ".png")); rows.append([nm, round(sc, 2), up, " ".join(sorted(set(tg) & THING))])
        log(f"  {pkn}: 지금까지 {len(got)}장")
    try: os.remove(os.path.join(tmp, "_win.png"))
    except Exception: pass
    with open(os.path.join(root, "오려내기_기록.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["이름", "사물 점수", "키움", "잡힌 사물"]); w.writerows(rows)
    P.sheet(got, os.path.join(root, "오려낸묶음.png"))
    log(f"오려내기 끝: {len(got)}장 → {tmp}")
    return len(got), root

if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else None)
