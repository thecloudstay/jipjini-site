# -*- coding: utf-8 -*-
r"""소품·동물 학습 자료 자동 고르기 + 꼬리표 달기 — 사람 손 없이(2026-11-30 대표 「벌크로, 하나씩 말고」).

  python 소품고르기.py <회차>        (예: 소품자료_화그림 → 결과\소품자료_화그림_평가용\완성\)
  {"작업": "실행", "파일": "소품고르기", "인자": ["소품자료_화그림"]}

거르기(하나라도 걸리면 버림): 사람 꼬리표 · 글자 꼬리표 · 성인 등급 · 가장자리가 흰 바탕 아님 · 그림이 거의 없음/꽉 참 · 거의 같은 그림
점수(남은 것 순서): 기대 사물 꼬리표가 잡힘 +2 · 색이 너무 쨍함(클립아트 느낌) 감점 · 회색·탁함 감점
설명 글: 「jjprop, <사물 이름>, object focus|animal focus, <각도>, no humans, white background, simple background, <그림 꼬리표 중 내용만>」
        그림체 낱말(1990s·셀·선·평평한 색 등)은 빼서 부름말 jjprop 한 낱말에 그림체가 배게 함(업계 기본: 내용은 적고 그림체는 적지 않음)
결과: D:\art_train\학습자료_소품\<판>\1_jjprop_gen\ (그림 + .txt) · 고른묶음.png · 버린묶음.png · 고르기_기록.csv
"""
import csv, json, os, shutil, sys, time
CODE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE)
ART = r"D:\art_train"
TRIG = "jjprop"
PERSON = {"1girl", "1boy", "2girls", "2boys", "multiple girls", "multiple boys", "male focus", "female focus", "hetero", "child", "loli", "shota",
          "hand", "hands", "holding"}
TEXT = {"text", "english text", "japanese text", "korean text", "chinese text", "speech bubble", "watermark", "signature", "logo", "artist name",
        "copyright name", "web address", "dated", "character name", "page number", "border", "frame", "sticker"}
STYLE = {"retro artstyle", "1980s (style)", "1990s (style)", "2000s (style)", "flat color", "cel shading", "anime coloring", "outline", "black outline",
         "white outline", "thick outlines", "lineart", "colored lineart", "line art", "no lineart", "pastel colors", "muted color", "limited palette",
         "traditional media", "faux traditional media", "official art", "anime screencap", "anime screenshot", "monochrome", "greyscale", "sketch",
         "simple shading", "shadow", "highres", "absurdres", "masterpiece", "chibi", "still life", "simple background", "white background",
         "no humans", "object focus", "animal focus", "solo", "realistic", "photo (medium)", "3d", "gradient", "gradient background"}

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

def content_tags(tg, n=28):
    """그림 꼬리표에서 내용만(그림체·품질·글자 낱말 빼고), 점수 순."""
    return [t for t, _ in sorted(tg.items(), key=lambda kv: -kv[1]) if t not in STYLE and t not in TEXT and "(style)" not in t
            and "(medium)" not in t][:n]

def white_edge(im, band=10):
    """가장자리 띠의 평균 밝기와 흰 비율."""
    import numpy as np
    a = np.asarray(im.convert("L")).astype(float)
    e = np.concatenate([a[:band].ravel(), a[-band:].ravel(), a[:, :band].ravel(), a[:, -band:].ravel()])
    return float(e.mean()), float((e > 235).mean())

def fill_ratio(im):
    import numpy as np
    a = np.asarray(im.convert("RGB")).astype(int)
    return float((a.min(2) < 235).mean())

def chroma(im):
    """흰 바탕·검은 선을 뺀 칠한 면의 평균 진하기(Lab 채도)와 밝기."""
    import numpy as np, painter
    a = np.asarray(im.convert("RGB").resize((256, 256))).reshape(-1, 3).astype(float)
    a = a[(a.mean(1) > 60) & (a.min(1) < 235)]
    if len(a) < 50: return 0.0, 0.0
    L = painter._lab(a[::2]); return float(np.hypot(L[:, 1], L[:, 2]).mean()), float(L[:, 0].mean())

def dhash(im, n=8):
    import numpy as np
    a = np.asarray(im.convert("L").resize((n + 1, n))).astype(int)
    return int("".join("1" if x else "0" for x in (a[:, 1:] > a[:, :-1]).ravel()), 2)

def sheet(paths, dst, labels=None, side=192, cols=12):
    from PIL import Image, ImageDraw
    if not paths: return
    rows = (len(paths) + cols - 1) // cols
    S = Image.new("RGB", (side * cols, (side + 18) * rows), "white"); d = ImageDraw.Draw(S)
    for i, p in enumerate(paths):
        try:
            im = Image.open(p).convert("RGB"); im.thumbnail((side, side))
            x, y = (i % cols) * side, (i // cols) * (side + 18)
            S.paste(im, (x + (side - im.width) // 2, y + (side - im.height) // 2))
            d.text((x + 3, y + side + 2), (labels[i] if labels else os.path.basename(p))[:30], fill=(60, 60, 60))
        except Exception: pass
    S.save(dst)

def pick(rn, ver=None, per_subject=3, ref_chroma=None):
    """회차 결과를 걸러 학습 폴더에 넣는다. 돌려줌: (고른 수, 버린 수, 폴더)."""
    import tagger
    from PIL import Image
    order = json.load(open(os.path.join(ART, "주문", rn + ".json"), encoding="utf-8"))
    src = os.path.join(ART, "결과", rn + "_평가용", "완성")
    ver = ver or ("판" + time.strftime("%Y%m%d"))
    root = os.path.join(ART, "학습자료_소품", ver); dst = os.path.join(root, "1_jjprop_gen"); os.makedirs(dst, exist_ok=True)
    if ref_chroma is None:   # 우리 그림체 기준(새댁 기준 그림)의 진하기 — 이보다 크게 쨍하면 클립아트 쪽
        rp = os.path.join(ART, "규격서", "인물", "sae_기준.png")
        ref_chroma = chroma(Image.open(rp))[0] if os.path.exists(rp) else 30.0
    rows, kept, dropped, seen = [], [], [], []
    by = {}
    for g in order.get("그림") or []:
        p = os.path.join(src, g["id"] + ".png")
        why, score, tg, rate = [], 0.0, {}, ""
        if not os.path.exists(p): rows.append([g["id"], "없음", "", "", ""]); continue
        try:
            im = Image.open(p).convert("RGB"); tg, rate = tagger.tags(p)
        except Exception as e:
            rows.append([g["id"], "읽기 실패 " + str(e)[:60], "", "", ""]); continue
        tl = set(tg)
        if tl & PERSON: why.append("사람 " + ",".join(sorted(tl & PERSON)))
        if tl & TEXT: why.append("글자 " + ",".join(sorted(tl & TEXT)))
        if rate not in ("general", ""): why.append("등급 " + rate)
        m, wr = white_edge(im)
        if wr < 0.85: why.append(f"가장자리 흰 바탕 아님 {wr:.2f}")
        fr = fill_ratio(im)
        if fr < 0.04 or fr > 0.85: why.append(f"그림 면적 {fr:.2f}")
        h = dhash(im)
        if any(bin(h ^ x).count("1") <= 4 for x in seen): why.append("거의 같은 그림")
        c, L = chroma(im)
        want = [t.strip() for t in (g.get("꼬리표") or "").split(",") if t.strip()]
        hit = any(any(w in t for t in tl) for w in want)
        score = (2 if hit else 0) - max(0.0, c - ref_chroma * 1.3) / 5 - max(0.0, 55 - L) / 10
        if why: dropped.append(p); rows.append([g["id"], "버림: " + "; ".join(why), round(score, 2), round(c, 1), " ".join(list(tg)[:12])]); continue
        seen.append(h)
        by.setdefault(g.get("키") or g["id"], []).append((score, g, p, tg))
        rows.append([g["id"], "통과", round(score, 2), round(c, 1), " ".join(list(tg)[:12])])
    for key, lst in by.items():
        lst.sort(key=lambda r: -r[0])
        for score, g, p, tg in lst[:per_subject]:
            name = g["id"]; shutil.copyfile(p, os.path.join(dst, name + ".png"))
            focus = "animal focus" if g.get("동물") else "object focus"
            cap = [TRIG] + [t.strip() for t in (g.get("꼬리표") or "").split(",") if t.strip()] + [focus, g.get("각도태그") or "", "no humans",
                   "white background", "simple background"]
            cap += [t for t in content_tags(tg) if t not in cap]
            open(os.path.join(dst, name + ".txt"), "w", encoding="utf-8").write(", ".join(x for x in cap if x))
            kept.append(os.path.join(dst, name + ".png"))
    with open(os.path.join(root, "고르기_기록.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["id", "판정", "점수", "진하기", "꼬리표 앞 12개"]); w.writerows(rows)
    sheet(kept, os.path.join(root, "고른묶음.png")); sheet(dropped, os.path.join(root, "버린묶음.png"))
    log(f"고르기 {rn}: 고름 {len(kept)} · 버림 {len(dropped)} · 기준 진하기 {ref_chroma:.1f} → {dst}")
    return len(kept), len(dropped), root

if __name__ == "__main__":
    rn = sys.argv[1] if len(sys.argv) > 1 else "소품자료_화그림"
    pick(rn, sys.argv[2] if len(sys.argv) > 2 else None)
