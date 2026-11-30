# -*- coding: utf-8 -*-
r"""공개 자세 그림 모음 → 4.5등신 자세 뼈대.

2026-11-30 대표 「허깅페이스 자세 그림 모음 이것도 적용」.
출처: 허깅페이스 Birdfingers/XenodimensionalPoseotron (CC0 — 완전 자유). 극적인 춤·연기 자세 약 300장(사람 모양 그림).
방식: 그림 → 그림 프로그램의 자세 뽑기(오픈포즈)로 뼈대 그림 → 마디 점(표준 색)을 찾아 각도만 꺼냄 →
      서기_45 의 4.5등신 마디 길이를 입힘(앞뒤로 기운 뼈는 짧아진 비율만큼 짧게).
      그대로 쓰면 어른 7~8등신 비율이라 판13처럼 인물이 자라므로 반드시 다시 입힌다.

  python pose_import.py [최대 장수]   → D:\art_train\자세\모음\NNN.png + 모음_한눈에.png
"""
import json, os, sys, time, urllib.parse, urllib.request
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pose45 as P

ART = r"D:\art_train"
REPO = "Birdfingers/XenodimensionalPoseotron"
SRC = os.path.join(ART, "자세", "모음_원본"); OUT = os.path.join(ART, "자세", "모음")
# 어른 몸 기준 마디 비율(몸통=1) — 앞뒤로 기운 정도를 재는 데만 씀
ADULT = {"sho": 0.36, "uarm": 0.55, "farm": 0.5, "thigh": 0.85, "shin": 0.8, "hip": 0.2, "head": 0.35}

def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)

def fetch_list():
    d = "Dramatic Dance & Theatrical Poses"
    url = f"https://huggingface.co/api/datasets/{REPO}/tree/main/" + urllib.parse.quote(d)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "jj-art/1.0"}), timeout=60) as r:
        items = json.loads(r.read())
    return [(it["path"], f"https://huggingface.co/datasets/{REPO}/resolve/main/" + urllib.parse.quote(it["path"]))
            for it in items if it.get("type") == "file" and it["path"].lower().endswith(".png")]

def download(n):
    os.makedirs(SRC, exist_ok=True); got = []
    for path, url in fetch_list()[:n]:
        dst = os.path.join(SRC, os.path.basename(path))
        if not os.path.exists(dst):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "jj-art/1.0"}), timeout=120) as r, open(dst, "wb") as f: f.write(r.read())
            except Exception as e: log("받기 실패", path, str(e)[:80]); continue
        got.append(dst)
    return got

def skeleton_image(src):
    """그림 프로그램의 자세 뽑기로 오픈포즈 뼈대 그림을 얻는다."""
    import comfy, shutil
    wf = {"1": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(src)}},
          "2": {"class_type": "OpenposePreprocessor", "inputs": {"image": ["1", 0], "detect_hand": "disable", "detect_body": "enable",
                "detect_face": "disable", "resolution": 768}},
          "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0], "filename_prefix": "jj/pose_import"}}}
    res = comfy.run(wf)
    imgs = [x for n in res.values() for x in (n.get("images") or [])]
    return comfy.out_path(imgs[0]) if imgs else None

def joints(img):
    a = np.asarray(Image.open(img).convert("RGB")).astype(int); k = {}
    for i, c in enumerate(P.COLORS):
        m = (np.abs(a - np.array(c)).sum(2) <= 12)
        if m.sum() >= 6:
            ys, xs = np.nonzero(m); k[i] = (xs.mean(), ys.mean())
    return k

def retarget(k):
    """각도는 원본, 길이는 4.5등신. 몸통 길이 대비 짧아 보이는 뼈는 앞뒤로 기운 것으로 보고 그만큼 줄임."""
    need = (1, 2, 5, 8, 11)
    if not all(i in k for i in need): return None
    v = lambda a, b: np.array(k[b]) - np.array(k[a])
    hipm = (np.array(k[8]) + np.array(k[11])) / 2; torso = np.linalg.norm(hipm - np.array(k[1])) + 1e-6
    def seg(a, b, ln, kind):
        d = v(a, b); L = np.linalg.norm(d) + 1e-6
        f = min(1.0, L / (ADULT[kind] * torso)); return d / L * ln * f
    o = {1: np.array([0.0, 0.0])}
    o[2] = o[1] + seg(1, 2, P.SHO, "sho"); o[5] = o[1] + seg(1, 5, P.SHO, "sho")
    th = (hipm - np.array(k[1])) / torso * P.TORSO
    hs = v(8, 11); hs = hs / (np.linalg.norm(hs) + 1e-6) * P.HIP
    o[8] = o[1] + th - hs; o[11] = o[1] + th + hs
    for a, b, ln, kind in ((2, 3, P.UARM, "uarm"), (3, 4, P.FARM, "farm"), (5, 6, P.UARM, "uarm"), (6, 7, P.FARM, "farm"),
                           (8, 9, P.THIGH, "thigh"), (9, 10, P.SHIN, "shin"), (11, 12, P.THIGH, "thigh"), (12, 13, P.SHIN, "shin")):
        if a in k and b in k and a in o: o[b] = o[a] + seg(a, b, ln, kind)
    if 0 in k:
        o[0] = o[1] + seg(1, 0, P.NECK_NOSE, "head")
        for e in (14, 15, 16, 17):   # 눈·귀는 원본 코와의 상대 위치를 머리 크기에 맞춰 옮김
            if e in k: o[e] = o[0] + (np.array(k[e]) - np.array(k[0])) / (ADULT["head"] * torso) * P.NECK_NOSE
    return {i: (float(p[0]), float(p[1])) for i, p in o.items()}

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    # 동작 기록(카네기멜런대) → 4.5등신 동작 뼈대 칸 그림(그림 프로그램 없이 계산만)
    try:
        import mocap45
        mocap45.run(os.path.join(ART, "자세", "동작_원본"), os.path.join(ART, "자세", "동작"))
    except Exception as e: log("동작 기록 변환 실패", str(e)[:200])
    import comfy
    if not comfy.start(): sys.exit(1)
    os.makedirs(OUT, exist_ok=True)
    files = download(n); log("받음", len(files)); ok = 0; thumbs = []
    for f in files:
        if f.endswith("_깊이.png"): continue
        try:
            sk = skeleton_image(f)
            o = retarget(joints(sk)) if sk else None
            if not o: continue
            ok += 1; dst = os.path.join(OUT, f"{ok:03d}.png"); P.draw_both(P.fit(o), dst)
            thumbs.append(Image.open(dst).resize((104, 152)))
        except Exception as e: log("변환 실패", os.path.basename(f), str(e)[:100])
    cols = 20; sheet = Image.new("RGB", (104 * cols, 152 * ((len(thumbs) + cols - 1) // cols or 1)))
    for i, t in enumerate(thumbs): sheet.paste(t, ((i % cols) * 104, (i // cols) * 152))
    sheet.save(os.path.join(ART, "자세", "모음_한눈에.png"))
    log("4.5등신 뼈대로 바꿈", ok, "/", len(files))
