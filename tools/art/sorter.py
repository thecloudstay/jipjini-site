# -*- coding: utf-8 -*-
r"""분류원·뼈대 뽑기.

  python sorter.py 꼬리표 [장수=300]      ← 그래픽카드 없이도 됨(중앙처리장치). 모은 재료에 꼬리표를 단다
  python sorter.py 뼈대 [장수=200]        ← 그래픽카드 필요. 갈래에 맞춰 자세선·깊이 지도를 뽑는다
  python sorter.py 결과자세 <회차> <단계>  ← 그래픽카드 필요. 그린 그림의 자세 뼈대(채점원이 등신·손가락 볼 때 씀)

꼬리표: D:\art_train\data\꼬리표.csv (키, 등급, 꼬리표). 성인 등급으로 나온 재료는 목록에서 「제외」로 돌리고 파일을 지운다.
뼈대 : D:\art_train\뼈대\자세\<키>.json·.png, 뼈대\깊이\<키>.png
"""
import csv, glob, hashlib, json, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ART = r"D:\art_train"
DATA = os.path.join(ART, "data")
IDX = os.path.join(DATA, "목록.csv")
TAGS = os.path.join(DATA, "꼬리표.csv")
LOCK = os.path.join(DATA, "수집중.txt")
POSE_G = {"몸짓", "움직임", "표정", "구도", "소품"}

def _lock():
    if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 3600: return False
    open(LOCK, "w").write("sorter"); return True

def _unlock():
    try: os.remove(LOCK)
    except Exception: pass

def rows():
    with open(IDX, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f); return rd.fieldnames, list(rd)

def tag_all(n=300):
    import tagger
    done = set()
    if os.path.exists(TAGS):
        with open(TAGS, encoding="utf-8-sig") as f: done = {r["키"] for r in csv.DictReader(f)}
    t = time.time()
    while not _lock():                      # 수집기가 같은 시각에 돌면 끝날 때까지 기다린다(최대 40분)
        if time.time() - t > 2400: print("수집 중이라 다음 회차에"); return
        time.sleep(60)
    try:
        head, rs = rows()
        new = not os.path.exists(TAGS)
        f = open(TAGS, "a", newline="", encoding="utf-8-sig"); w = csv.writer(f)
        if new: w.writerow(["키", "등급", "꼬리표"])
        k, drop = 0, 0
        for r in rs:
            if k >= n: break
            if r.get("상태") != "사용" or r["키"] in done or not r.get("파일"): continue
            p = os.path.join(DATA, r["수집처"], r["파일"])
            if not os.path.exists(p): continue
            try: tg, rate = tagger.tags(p)
            except Exception as e: print("  꼬리표 실패", r["키"], e); continue
            w.writerow([r["키"], rate, " ".join(t.replace(" ", "_") for t in tg)]); k += 1
            if rate in ("questionable", "explicit"):
                r["상태"], r["제외사유"] = "제외", f"꼬리표 등급 {rate}"; drop += 1
                try: os.remove(p)
                except Exception: pass
        f.close()
        if drop:
            with open(IDX, "w", newline="", encoding="utf-8-sig") as g:
                cw = csv.DictWriter(g, fieldnames=head); cw.writeheader(); cw.writerows(rs)
        print(f"꼬리표 {k}장 · 성인 등급 제외 {drop}장")
    finally:
        _unlock()

def _pose_wf(img_name, prefix):
    return {"1": {"class_type": "LoadImage", "inputs": {"image": img_name}},
            "2": {"class_type": "DWPreprocessor", "inputs": {"image": ["1", 0], "detect_hand": "enable", "detect_body": "enable",
                  "detect_face": "enable", "resolution": 768}},
            "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0], "filename_prefix": prefix}},
            "4": {"class_type": "SavePoseKpsAsJsonFile", "inputs": {"pose_kps": ["2", 1], "filename_prefix": prefix}}}

def _depth_wf(img_name, prefix):
    return {"1": {"class_type": "LoadImage", "inputs": {"image": img_name}},
            "2": {"class_type": "DepthAnythingV2Preprocessor", "inputs": {"image": ["1", 0], "ckpt_name": "depth_anything_v2_vits.pth", "resolution": 768}},
            "3": {"class_type": "SaveImage", "inputs": {"images": ["2", 0], "filename_prefix": prefix}}}

def _run_one(comfy, wf_fn, src, dst_png, dst_json=None):
    pref = "jjbone/" + hashlib.md5(src.encode()).hexdigest()[:12]
    res = comfy.run(wf_fn(comfy.to_input(src), pref))
    imgs = [x for n in res.values() for x in (n.get("images") or [])]
    if imgs: shutil.move(comfy.out_path(imgs[0]), dst_png)
    if dst_json:
        js = sorted(glob.glob(os.path.join(comfy.COMFY, "output", pref + "*.json")))
        if js: shutil.move(js[-1], dst_json)

def bones(n=200):
    import comfy
    if comfy.gpu_mem_gb() < 8 or not comfy.start(): print("그래픽카드가 준비되지 않아 뼈대는 건너뜀"); return
    if not (comfy.has_node("DWPreprocessor") and comfy.has_node("DepthAnythingV2Preprocessor")):
        print("자세·깊이 도구가 설치되지 않음(8번 설치 파일)"); return
    pd, dd = os.path.join(ART, "뼈대", "자세"), os.path.join(ART, "뼈대", "깊이")
    os.makedirs(pd, exist_ok=True); os.makedirs(dd, exist_ok=True)
    _, rs = rows(); k = 0
    for r in rs:
        if k >= n: break
        if r.get("상태") != "사용" or not r.get("파일"): continue
        gal = set((r.get("갈래") or "").split("|")); src = os.path.join(DATA, r["수집처"], r["파일"])
        if not os.path.exists(src): continue
        name = hashlib.md5(r["키"].encode()).hexdigest()[:16]
        try:
            if gal & POSE_G and not os.path.exists(os.path.join(pd, name + ".json")):
                _run_one(comfy, _pose_wf, src, os.path.join(pd, name + ".png"), os.path.join(pd, name + ".json")); k += 1
            if "배경" in gal and not os.path.exists(os.path.join(dd, name + ".png")):
                _run_one(comfy, _depth_wf, src, os.path.join(dd, name + ".png")); k += 1
        except Exception as e:
            print("  뼈대 실패", r["키"], str(e)[:160])
    print(f"뼈대 {k}건")

def result_poses(round_name, stage):
    import comfy
    if not comfy.start(): return
    d = os.path.join(ART, "결과", round_name, stage)
    for png in sorted(glob.glob(os.path.join(d, "*.png"))):
        if png.endswith(("_pose.png", "_depth.png")) or os.path.exists(png[:-4] + "_pose.json"): continue
        try: _run_one(comfy, _pose_wf, png, png[:-4] + "_pose.png", png[:-4] + "_pose.json")
        except Exception as e: print("  자세 실패", os.path.basename(png), str(e)[:160])

if __name__ == "__main__":
    job = sys.argv[1] if len(sys.argv) > 1 else "꼬리표"
    if job == "꼬리표": tag_all(int(sys.argv[2]) if len(sys.argv) > 2 else 300)
    elif job == "뼈대": bones(int(sys.argv[2]) if len(sys.argv) > 2 else 200)
    elif job == "자동":                     # 통합 자동 실행이 매시간 부름: 꼬리표(항상) → 뼈대(그래픽카드 있을 때만)
        tag_all(300)
        try: bones(200)
        except Exception as e: print("뼈대 건너뜀", type(e).__name__)
    elif job == "결과자세": result_poses(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "초안")
