# -*- coding: utf-8 -*-
r"""영상째 변환 컷에 90년대 레트로 그림체 입히기 — 감독 지시 기록\레트로입히기_지시.md (2026-12-02 08:12).
기존 도구(시험_영상변환*·painter·시사조립)는 고치지 않고 가져다 부르기만 한다. 원본 컷 영상은 사본으로만 다룬다.

  카드 안 쓰는 일(직접):  py 레트로입히기.py 준비 <컷>      ← 원본 사본 → 24칸 낱장 · 3칸마다 열쇠칸 · 윤곽(캐니)
                          py 레트로입히기.py 마감 <컷>      ← (나) 겉마감 · (가)+(나) · 영상들
                          py 레트로입히기.py 비교 <컷>      ← 다섯 판 나란히 비교 영상 + 떨림 재기
  카드(요청 줄로만, 새치기):
    {"작업":"실행","파일":"레트로입히기","인자":["그리기","03-5"],"새치기":true,"먼저":true}
      ← (가) 덧칠 한 겹: 그림 모델 + 우리 그림체 0.5 + 90년대레트로 0.85, img2img 세기 0.25·0.35, 같은 씨앗, 윤곽 조건
내는 것: D:\art_train\결과\레트로입히기\<컷>\ (낱장·판별 영상·잰값) · <컷>_비교.mp4 · 진행.txt
"""
import glob, json, os, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, HERE); sys.path.insert(0, CODE)
import numpy as np
from PIL import Image, ImageDraw

B = r"D:\art_train"
SRC = os.path.join(B, "결과", "영상째_11컷")
OUT = os.path.join(B, "결과", "레트로입히기")
DESK = r"C:\Users\thecl\Desktop\움직임시험"
LOG = os.path.join(OUT, "진행.txt")
OFPS = 24; HOLD = 3                         # 초당 8장 그려 3칸씩 유지
GW, GH = 1024, 768                          # 그림 모델 크기(4:3, 8 배수)
VW, VH = 1440, 1080
STRENGTHS = (0.25,)                         # 08:15 대표 추가 지시: 0.25 한 판만(0.35·단독판·나란히 비교 안 만듦)
SEED = 1203
LORA_OURS = r"D:\art_train\학습\우리그림체_판20261130-000002.safetensors"
RETRO_KOHYA = r"D:\comfy_models\loras\open_90s_retro_kohya.safetensors"   # 공개 90년대레트로의 열쇠 이름만 바꾼 사본(원본은 디퓨저스 꼴이라 그림 프로그램이 1120개 열쇠를 모두 버림)
LORAS = [(LORA_OURS, 0.5), (RETRO_KOHYA, 0.85)]   # 판11 「우리+공개」 조합(우리 판 0.5) + painter.OPEN 권장 세기 0.85
STEPS = 12
CTRL = (0.6, 0.8)                            # 윤곽 조건 세기·끝
NOWIN = 0x08000000 if os.name == "nt" else 0
# 컷별 인물(규격서 인물 id)·장면 글
CUTS = {"03-5": {"인물": ["rang"], "뺌": ["hands in pockets"], "장면": "waist-up, waving arm, shouting happily, street in front of a small shop, daylight"},
        "03-8": {"인물": ["sae", "rang"], "뺌": [], "장면": "1boy, 1girl, couple standing on a street, looking at each other, from above, daylight"}}
DROP_COMMON = {"solo", "full body", "standing", "front view", "white background", "simple background"}   # 낱장 인물 시트용 낱말(컷 화면과 싸움)
DROP_NEG2 = {"2girls", "2boys", "multiple girls", "multiple boys"}
DROP_NEG = {"gradient background", "colored background"}   # 낱장 인물 시트용(컷은 배경이 있음)


def log(m):
    os.makedirs(OUT, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(time.strftime("%H:%M ") + m + "\n")
    print(m, flush=True)


def ff():
    import 시사조립 as SJ
    return SJ.ffmpeg()


def cdir(cut, *a): return os.path.join(OUT, cut, *a)


def frames(cut, sub): return sorted(glob.glob(cdir(cut, sub, "f*.png")))


# ---------- 준비 ----------
def prepare(cut):
    import cv2
    t0 = time.time()
    src = os.path.join(SRC, cut + ".mp4"); cp = cdir(cut, "원본_" + cut + ".mp4")
    os.makedirs(cdir(cut), exist_ok=True); shutil.copyfile(src, cp)                       # 원본은 손대지 않고 사본으로
    od = cdir(cut, "원칸"); shutil.rmtree(od, ignore_errors=True); os.makedirs(od)
    subprocess.run([ff(), "-y", "-loglevel", "error", "-i", cp, os.path.join(od, "f%04d.png")], check=True, creationflags=NOWIN)
    fr = frames(cut, "원칸"); keys = list(range(0, len(fr), HOLD))
    kd = cdir(cut, "열쇠"); shutil.rmtree(kd, ignore_errors=True); os.makedirs(kd)
    for i, k in enumerate(keys):
        im = Image.open(fr[k]).convert("RGB").resize((GW, GH), Image.LANCZOS); im.save(os.path.join(kd, "k%03d.png" % i))
        g = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2GRAY); g = cv2.GaussianBlur(g, (3, 3), 0)
        e = cv2.Canny(g, 60, 140); Image.fromarray(np.dstack([e] * 3)).save(os.path.join(kd, "e%03d.png" % i))
    json.dump({"컷": cut, "칸": len(fr), "열쇠칸": keys, "준비초": round(time.time() - t0, 1)},
              open(cdir(cut, "준비.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 준비 — 원본 사본 %d칸 · 열쇠칸 %d장(3칸마다) · 윤곽(캐니 60/140) · %.0f초" % (cut, len(fr), len(keys), time.time() - t0))
    return 0


# ---------- (가) 덧칠 한 겹(카드) ----------
def prompt(cut):
    import painter as P
    R = P.rules(); c = CUTS[cut]; drop = {x.lower() for x in c["뺌"]}
    parts = []
    for pid in c["인물"]:
        parts.append(", ".join(x for x in P.person(pid).get("지시어", "").split(", ") if x.strip().lower() not in drop))
    parts.append(", ".join(t for t in R.get("공통", "").split(", ") if t.strip() not in DROP_COMMON))
    parts.append(c["장면"])
    parts.append((R.get("그림자") or {}).get(R.get("그림자_기본") or "없음", ""))
    parts.append(R.get("공통_뒤", ""))
    neg = ", ".join(t for t in R.get("빼는말", "").split(", ") if t.strip() not in DROP_NEG)
    if len(c["인물"]) > 1: neg = ", ".join(t for t in neg.split(", ") if t.strip() not in DROP_NEG2)
    return ", ".join(x.strip(" ,") for x in parts if x), neg, R


def workflow(cut, img, edge, s, pos, neg, R, loras, k, tag):
    import comfy
    trig = ", ".join(dict.fromkeys(P_trig(n) for n, _ in loras))
    wf = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": comfy.CKPT}}}
    m, c = ["1", 0], ["1", 1]
    for i, (n, w) in enumerate(loras):
        key = str(20 + i)
        wf[key] = {"class_type": "LoraLoader", "inputs": {"model": m, "clip": c, "lora_name": n, "strength_model": w, "strength_clip": w}}
        m, c = [key, 0], [key, 1]
    wf["2"] = {"class_type": "CLIPTextEncode", "inputs": {"text": trig + ", " + pos, "clip": c}}
    wf["3"] = {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": c}}
    wf["4"] = {"class_type": "LoadImage", "inputs": {"image": img}}
    wf["6"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["4", 0], "vae": ["1", 2]}}
    wf["10"] = {"class_type": "LoadImage", "inputs": {"image": edge}}
    wf["11"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": comfy.UNION}}
    cn = ["11", 0]
    if comfy.has_node("SetUnionControlNetType"):
        wf["12"] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["11", 0], "type": "canny/lineart/anime_lineart/mlsd"}}; cn = ["12", 0]
    wf["13"] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["2", 0], "negative": ["3", 0], "control_net": cn, "image": ["10", 0],
                "strength": CTRL[0], "start_percent": 0.0, "end_percent": CTRL[1], "vae": ["1", 2]}}
    wf["5"] = {"class_type": "KSampler", "inputs": {"model": m, "positive": ["13", 0], "negative": ["13", 1], "latent_image": ["6", 0], "seed": SEED,
               "steps": STEPS, "cfg": float((R.get("단계") or {}).get("완성", {}).get("cfg", 5.0)), "sampler_name": "euler", "scheduler": R.get("일정", "normal"), "denoise": s}}
    wf["7"] = {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}}
    wf["8"] = {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": "retro/%s_k%03d" % (tag, k)}}
    return wf


def P_trig(n):
    import painter as P
    return P.trig_of(n)


def paint(cut):
    import comfy, painter as P
    kd = cdir(cut, "열쇠"); keys = sorted(glob.glob(os.path.join(kd, "k*.png")))
    if not keys: log("[%s] 그리기: 열쇠칸 없음(준비 먼저)" % cut); return 3
    if not comfy.start(): log("[%s] 그림 프로그램이 안 켜짐" % cut); return 2
    comfy.free(); time.sleep(2)
    pos, neg, R = prompt(cut); w0 = _warn_count()
    loras = []
    for a, w in LORAS:
        n = P.lora_name(a)
        if not n: log("[%s] 학습 파일 없음: %s" % (cut, a)); return 4
        loras.append((n, w))
    rec = {"컷": cut, "지시어": ", ".join(dict.fromkeys(P_trig(n) for n, _ in loras)) + ", " + pos, "빼는말": neg, "학습파일": loras, "씨앗": SEED,
           "크기": [GW, GH], "걸음": STEPS, "표본기": "euler(칸 사이 흔들림 줄이려 조상형 대신)", "윤곽조건": {"종류": "캐니 60/140 → 유니온 canny/lineart", "세기": CTRL[0], "끝": CTRL[1]}, "판": {}}
    for s in STRENGTHS:
        tag = "%s_%03d" % (cut.replace("-", ""), int(round(s * 100)))
        od = cdir(cut, "가%03d_열쇠" % int(round(s * 100))); shutil.rmtree(od, ignore_errors=True); os.makedirs(od)
        t0 = time.time(); per = []
        log("[%s] (가) 세기 %.2f 그리기 시작 — %d장" % (cut, s, len(keys)))
        for i, kp in enumerate(keys):
            ep = os.path.join(kd, "e%03d.png" % i); t1 = time.time()
            wf = workflow(cut, _inp(kp, cut), _inp(ep, cut), s, pos, neg, R, loras, i, tag)
            outs = comfy.run(wf, timeout=900)
            f = [comfy.out_path(it) for v in outs.values() for it in (v.get("images") or []) if it.get("type", "output") == "output"]
            shutil.copyfile(sorted(f)[-1], os.path.join(od, "k%03d.png" % i)); per.append(round(time.time() - t1, 2))
            if i == 0:
                miss = _warn_count() - w0; rec["학습파일_안걸린열쇠_첫장"] = miss
                log("[%s] 첫 장 %.0f초 · 그림 프로그램 「lora key not loaded」 %d개(0 이어야 학습 파일이 다 걸림)" % (cut, per[0], miss))
        rec["판"]["%.2f" % s] = {"걸린초": round(time.time() - t0, 1), "장수": len(keys), "장당초_평균": round(float(np.mean(per)), 2), "장당초_첫장": per[0]}
        log("[%s] (가) 세기 %.2f 끝 — %d장 %.0f초(장당 %.1f초)" % (cut, s, len(keys), time.time() - t0, float(np.mean(per))))
    comfy.free()
    json.dump(rec, open(cdir(cut, "잰값_그리기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    open(cdir(cut, "그리기끝.txt"), "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M:%S"))
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "내기", cut], creationflags=NOWIN, cwd=HERE)   # 카드 없이 마감·내기(줄을 붙잡지 않게 따로)
    return 0


def _warn_count():
    import comfy
    try: return open(os.path.join(comfy.APP, "자동실행_기록.txt"), "rb").read().count(b"lora key not loaded")
    except Exception: return -1


def _inp(p, cut):
    """그림 프로그램 입력 폴더로(컷·이름이 겹치지 않게)."""
    import comfy
    d = os.path.join(comfy.COMFY, "input", "retro", cut); os.makedirs(d, exist_ok=True)
    shutil.copyfile(p, os.path.join(d, os.path.basename(p))); return "retro/%s/%s" % (cut, os.path.basename(p))


# ---------- (나) 겉마감(카드 안 씀) ----------
def palette(cut, paths, k=28):
    import cv2
    smp = []
    rng = np.random.default_rng(7)
    for p in paths[::max(1, len(paths) // 12)]:
        a = np.asarray(Image.open(p).convert("RGB").resize((480, 360)), dtype=np.float32).reshape(-1, 3)
        smp.append(a[rng.choice(len(a), 6000, replace=False)])
    smp = np.concatenate(smp).astype(np.float32)
    lab = cv2.cvtColor(smp.reshape(-1, 1, 3) / 255.0, cv2.COLOR_RGB2Lab).reshape(-1, 3)
    cv2.setRNGSeed(7)
    _, _, cen = cv2.kmeans(lab, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.2), 3, cv2.KMEANS_PP_CENTERS)
    return cen.astype(np.float32)   # Lab 중심(컷 전체 한 벌 고정 → 칸마다 색이 안 바뀜)


def finish_frame(rgb, pal, idx, grain=True):
    """90년대 TV 셀 마감: ① 색 평평(가장자리 지키는 흐림 → 고정 팔레트 셀 색) ② 선 진하게 ③ 바랜 색감 ④ 색 번짐 ⑤ 약한 필름 결."""
    import cv2
    a = np.asarray(rgb, dtype=np.uint8); H, W = a.shape[:2]
    sm = cv2.bilateralFilter(a, 7, 40, 7)
    lab = cv2.cvtColor(sm.astype(np.float32) / 255.0, cv2.COLOR_RGB2Lab)
    # 고정 팔레트에 붙임 — 다만 밝기는 원래 값 30% 남겨 큰 계단(띠)을 막음
    flat = lab.reshape(-1, 3); out = np.empty_like(flat)
    for s in range(0, len(flat), 200000):
        blk = flat[s:s + 200000]; d = ((blk[:, None, :] - pal[None]) ** 2).sum(-1); out[s:s + 200000] = pal[d.argmin(1)]
    q = out.reshape(H, W, 3); q[..., 0] = q[..., 0] * 0.7 + lab[..., 0] * 0.3
    q = cv2.cvtColor(q, cv2.COLOR_Lab2RGB) * 255.0
    q = cv2.medianBlur(np.clip(q, 0, 255).astype(np.uint8), 3).astype(np.float32)
    # 선: 원본의 어두운 가는 선(주변보다 어두움) + 경계 → 진한 밤색 먹선, 1화소 굵힘
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY).astype(np.float32)
    bh = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    line = np.clip((bh - 18) / 30.0, 0, 1)
    line = np.maximum(line, cv2.dilate(line, np.ones((2, 2), np.uint8)) * 0.8)
    ink = np.array([28, 20, 26], np.float32)
    q = q * (1 - line[..., None]) + ink * line[..., None]
    # 바랜 색감: 채도 -18%, 검정 들어올림, 살짝 누런 기, 대비 약간 낮춤
    hsv = cv2.cvtColor(np.clip(q, 0, 255).astype(np.uint8), cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 1] *= 0.82; q = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB).astype(np.float32)
    q = 14 + q * (236 - 14) / 255.0
    q *= np.array([1.03, 1.0, 0.92], np.float32)
    # 색 번짐: 색 성분만 가로로 번지고 2화소 밀림(밝기는 그대로)
    ycc = cv2.cvtColor(np.clip(q, 0, 255).astype(np.uint8), cv2.COLOR_RGB2YCrCb).astype(np.float32)
    for ch in (1, 2):
        c = cv2.blur(ycc[..., ch], (7, 1)); ycc[..., ch] = np.roll(c, 2, axis=1)
    q = cv2.cvtColor(np.clip(ycc, 0, 255).astype(np.uint8), cv2.COLOR_YCrCb2RGB).astype(np.float32)
    # 약한 필름 결(칸마다 다른 잔결, 표준편차 2.2) + 가장자리 살짝 어둡게
    if grain:
        rng = np.random.default_rng(1000 + idx)
        n = cv2.GaussianBlur(rng.normal(0, 2.6, (H, W)).astype(np.float32), (3, 3), 0.6)
        q += n[..., None]
    yy, xx = np.mgrid[0:H, 0:W]; r = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2
    q *= (1 - 0.07 * np.clip(r - 0.35, 0, None))[..., None]
    return Image.fromarray(np.clip(q, 0, 255).astype(np.uint8))


def write_mp4(imgs, dst, fps=OFPS):
    tmp = dst + ".tmp.mp4"
    cmd = [ff(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (VW, VH), "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium", "-movflags", "+faststart", tmp]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN); k = 0
    for im in imgs:
        if im.size != (VW, VH): im = im.resize((VW, VH), Image.LANCZOS)
        pr.stdin.write(np.asarray(im.convert("RGB"), dtype=np.uint8).tobytes()); k += 1
    pr.stdin.close(); err = pr.stderr.read().decode("utf-8", "replace"); rc = pr.wait()
    if rc: raise RuntimeError("ffmpeg 실패: " + err[-300:])
    os.replace(tmp, dst); return k


def ga_frames(cut, s):
    """(가) 판 24칸: 열쇠칸(초당 8)을 3칸씩 유지, 1440×1080 으로."""
    n = len(frames(cut, "원칸")); kd = cdir(cut, "가%03d_열쇠" % int(round(s * 100)))
    ks = sorted(glob.glob(os.path.join(kd, "k*.png"))); cache = {}
    for i in range(n):
        j = min(len(ks) - 1, i // HOLD)
        if j not in cache: cache.clear(); cache[j] = Image.open(ks[j]).convert("RGB").resize((VW, VH), Image.LANCZOS)
        yield cache[j]


def finish(cut, mix_s=None):
    t0 = time.time(); src = frames(cut, "원칸"); rec = json.load(open(cdir(cut, "잰값_마감.json"), encoding="utf-8")) if os.path.exists(cdir(cut, "잰값_마감.json")) else {}
    pal = palette(cut, src)
    # (나) 원본 위 겉마감
    od = cdir(cut, "나_칸"); shutil.rmtree(od, ignore_errors=True); os.makedirs(od); t1 = time.time()
    for i, p in enumerate(src): finish_frame(Image.open(p).convert("RGB"), pal, i).save(os.path.join(od, "f%04d.png" % i))
    rec["나_초"] = round(time.time() - t1, 1); rec["나_칸당초"] = round((time.time() - t1) / len(src), 3)
    write_mp4((Image.open(p) for p in frames(cut, "나_칸")), cdir(cut, "%s_나_겉마감.mp4" % cut))
    log("[%s] (나) 겉마감 %d칸 %.0f초(칸당 %.2f초)" % (cut, len(src), rec["나_초"], rec["나_칸당초"]))
    # (가) 판 영상 + (가)+(나)
    for s in STRENGTHS:
        if not os.path.isdir(cdir(cut, "가%03d_열쇠" % int(round(s * 100)))): continue
        write_mp4(ga_frames(cut, s), cdir(cut, "%s_가%03d.mp4" % (cut, int(round(s * 100)))))
    s = mix_s or STRENGTHS[-1]
    if os.path.isdir(cdir(cut, "가%03d_열쇠" % int(round(s * 100)))):
        od = cdir(cut, "가나_칸"); shutil.rmtree(od, ignore_errors=True); os.makedirs(od); t1 = time.time()
        kd = cdir(cut, "가%03d_열쇠" % int(round(s * 100))); ks = sorted(glob.glob(os.path.join(kd, "k*.png")))
        pal2 = palette(cut, ks); fin = {}
        for i in range(len(src)):
            j = min(len(ks) - 1, i // HOLD)
            if j not in fin: fin = {j: Image.open(ks[j]).convert("RGB").resize((VW, VH), Image.LANCZOS)}
            finish_frame(fin[j], pal2, i).save(os.path.join(od, "f%04d.png" % i))   # 결은 칸마다(필름처럼), 그림은 3칸 유지
        rec["가나_초"] = round(time.time() - t1, 1); rec["가나_세기"] = s
        write_mp4((Image.open(p) for p in frames(cut, "가나_칸")), cdir(cut, "%s_가나_합침.mp4" % cut))
        log("[%s] (가 %.2f)+(나) 합친 판 %.0f초" % (cut, s, rec["가나_초"]))
    rec["마감전체초"] = round(time.time() - t0, 1)
    json.dump(rec, open(cdir(cut, "잰값_마감.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


# ---------- 비교 영상 · 떨림 ----------
MW, MH = 640, 480


def grow(m, n):
    import cv2
    return cv2.dilate(m.astype(np.uint8), np.ones((2 * n + 1, 2 * n + 1), np.uint8)) > 0 if n > 0 else m


def versions(cut):
    n = len(frames(cut, "원칸")); v = [("원본", lambda: (Image.open(p).convert("RGB") for p in frames(cut, "원칸")))]
    for s in STRENGTHS:
        if os.path.isdir(cdir(cut, "가%03d_열쇠" % int(round(s * 100)))): v.append(("(가) %.2f" % s, (lambda s=s: ga_frames(cut, s))))
    if len(frames(cut, "나_칸")) == n: v.append(("(나) 겉마감", lambda: (Image.open(p).convert("RGB") for p in frames(cut, "나_칸"))))
    if len(frames(cut, "가나_칸")) == n: v.append(("(가)+(나)", lambda: (Image.open(p).convert("RGB") for p in frames(cut, "가나_칸"))))
    return v


def bg_mask(cut):
    """배경 자리: 원본 열쇠칸들에서 밝기 변화(최대-최소)가 6 이하인 곳, 둘레 7화소 넓혀 뺌(시험_영상변환2 static_mask 와 같은 생각, 깊이 대신 원본 칸)."""
    g = np.stack([np.asarray(Image.open(p).convert("L").resize((MW, MH), Image.BILINEAR), dtype=np.int16) for p in frames(cut, "원칸")[::HOLD]])
    mv = (g.max(0) - g.min(0)) > 6
    return ~grow(mv, 7)


def jitter(gen, sm):
    """시험_영상변환2.jitter 와 같은 셈: 배경 자리 회색 앞뒤 칸 절대차 평균(0~255). 칸은 3칸마다(그린 칸 자리)."""
    g = [np.asarray(im.convert("L").resize((MW, MH), Image.BILINEAR), dtype=np.float32) for i, im in enumerate(gen) if i % HOLD == 0]
    d = [float(np.abs(g[i + 1] - g[i])[sm].mean()) for i in range(len(g) - 1)]
    return round(float(np.mean(d)), 2), round(float(np.max(d)), 2)


def compare(cut):
    from PIL import ImageFont
    import 시사조립 as SJ
    v = versions(cut); n = len(frames(cut, "원칸")); sm = bg_mask(cut)
    tbl = {"_방법": {"떨림": "배경 자리(원본에서 안 움직이는 곳, 화면의 %.1f%%) 회색 앞뒤 칸 절대차 평균, 3칸마다(그린 칸 자리), 640×480, 0~255" % (sm.mean() * 100)}}
    for nm, g in v:
        j, jm = jitter(g(), sm); tbl[nm] = {"떨림": j, "떨림_최대": jm}
    # 원본 대비 모양 유지(윤곽 겹침): 원본 선 중 결과 선이 3화소 안에 있는 비율
    def edges(im):
        a = np.asarray(im.convert("L").resize((MW, MH), Image.BILINEAR), dtype=np.float32)
        gx = np.zeros_like(a); gy = np.zeros_like(a); gx[:, 1:-1] = a[:, 2:] - a[:, :-2]; gy[1:-1, :] = a[2:, :] - a[:-2, :]
        return np.hypot(gx, gy) > 24
    org = [edges(Image.open(p)) for p in frames(cut, "원칸")[::HOLD * 3]]
    for nm, g in v[1:]:
        res = [edges(im) for i, im in enumerate(g()) if i % (HOLD * 3) == 0]
        tbl[nm]["윤곽겹침_원본대비"] = round(float(np.mean([(grow(r, 3) & o).sum() / max(1, o.sum()) for r, o in zip(res, org)])), 3)
        a = [np.asarray(im.resize((MW, MH)), dtype=np.float32) for i, im in enumerate(g()) if i % (HOLD * 3) == 0]
        b = [np.asarray(Image.open(p).convert("RGB").resize((MW, MH)), dtype=np.float32) for p in frames(cut, "원칸")[::HOLD * 3]]
        tbl[nm]["색차_원본대비"] = round(float(np.mean([np.abs(x - y).mean() for x, y in zip(a, b)])), 1)
    json.dump(tbl, open(cdir(cut, "잰값_떨림.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 떨림 — " % cut + " · ".join("%s %s" % (k, t["떨림"]) for k, t in tbl.items() if not k.startswith("_")))
    # 비교 화면: 3×2 칸(각 640×480) = 1920×960, 여섯째 칸은 잰값 글
    TW, TH = 640, 480; font = SJ.font(26); small = SJ.font(20)
    info = Image.new("RGB", (TW, TH), (24, 24, 28)); d = ImageDraw.Draw(info)
    d.text((20, 18), "컷 %s — 레트로 입히기 비교" % cut, font=font, fill=(255, 230, 120)); y = 70
    for nm, _ in v:
        t = tbl[nm]; d.text((20, y), "%s  떨림 %.2f%s" % (nm, t["떨림"], ("  윤곽유지 %.2f" % t["윤곽겹침_원본대비"]) if "윤곽겹침_원본대비" in t else ""), font=small, fill=(230, 230, 230)); y += 36
    d.text((20, y + 10), "떨림 = 배경 자리 앞뒤 칸 차(0~255)", font=small, fill=(160, 160, 170))
    gens = [g() for _, g in v]; labels = [nm for nm, _ in v]
    def gen():
        for i in range(n):
            S = Image.new("RGB", (TW * 3, TH * 2), (0, 0, 0))
            for k, gg in enumerate(gens):
                im = next(gg).resize((TW, TH), Image.LANCZOS); dr = ImageDraw.Draw(im)
                dr.rectangle((0, 0, 230, 36), fill=(0, 0, 0)); dr.text((8, 4), labels[k], font=font, fill=(255, 255, 0))
                S.paste(im, ((k % 3) * TW, (k // 3) * TH))
            if len(gens) < 6: S.paste(info, (2 * TW, TH))
            yield S
    dst = os.path.join(OUT, "%s_비교.mp4" % cut)
    global VW, VH
    ow, oh = VW, VH; VW, VH = TW * 3, TH * 2
    try: write_mp4(gen(), dst)
    finally: VW, VH = ow, oh
    # 한 장 모음(가운데 칸)
    gens = [g() for _, g in v]; mid = n // 2
    S = Image.new("RGB", (TW * 3, TH * 2))
    for k, gg in enumerate(gens):
        for i, im in enumerate(gg):
            if i == mid: im = im.resize((TW, TH), Image.LANCZOS); ImageDraw.Draw(im).text((8, 4), labels[k], font=font, fill=(255, 255, 0)); S.paste(im, ((k % 3) * TW, (k // 3) * TH)); break
    S.paste(info, (2 * TW, TH)); S.save(os.path.join(OUT, "%s_비교_가운데칸.jpg" % cut), quality=92)
    os.makedirs(DESK, exist_ok=True); shutil.copyfile(dst, os.path.join(DESK, "레트로입히기_%s_비교.mp4" % cut))
    log("[%s] 비교 영상 → %s (+바탕화면 복사)" % (cut, dst))
    return 0


def deliver(cut):
    """08:15 대표 추가 지시: 판은 (가) 0.25 + (나) 겹친 하나만 → 레트로입히기 <컷>_레트로.mp4 + 바탕화면 레트로_<컷>.mp4, 떨림 한 줄."""
    t0 = time.time(); s = STRENGTHS[0]; src = frames(cut, "원칸")
    kd = cdir(cut, "가%03d_열쇠" % int(round(s * 100))); ks = sorted(glob.glob(os.path.join(kd, "k*.png")))
    if not ks: log("[%s] 내기: (가) 칸 없음" % cut); return 3
    pal = palette(cut, ks); od = cdir(cut, "가나_칸"); shutil.rmtree(od, ignore_errors=True); os.makedirs(od); fin = {}
    for i in range(len(src)):
        j = min(len(ks) - 1, i // HOLD)
        if j not in fin: fin = {j: Image.open(ks[j]).convert("RGB").resize((VW, VH), Image.LANCZOS)}
        finish_frame(fin[j], pal, i).save(os.path.join(od, "f%04d.png" % i))
    t_fin = time.time() - t0
    dst = os.path.join(OUT, "%s_레트로.mp4" % cut); write_mp4((Image.open(p) for p in frames(cut, "가나_칸")), dst)
    os.makedirs(DESK, exist_ok=True); shutil.copyfile(dst, os.path.join(DESK, "레트로_%s.mp4" % cut))
    sm = bg_mask(cut)
    j0, m0 = jitter((Image.open(p) for p in src), sm); j1, m1 = jitter((Image.open(p) for p in frames(cut, "가나_칸")), sm)
    rg = json.load(open(cdir(cut, "잰값_그리기.json"), encoding="utf-8")) if os.path.exists(cdir(cut, "잰값_그리기.json")) else {}
    rec = {"컷": cut, "칸": len(src), "그린장수": len(ks), "그리기초": (rg.get("판") or {}).get("%.2f" % s, {}).get("걸린초"), "마감초": round(t_fin, 1),
           "내기전체초": round(time.time() - t0, 1), "떨림_원본": j0, "떨림_레트로": j1, "떨림최대_원본": m0, "떨림최대_레트로": m1,
           "배경자리_비율": round(float(sm.mean()), 3), "떨림_방법": "배경 자리(원본 열쇠칸 밝기 변화 6 이하, 7화소 넓혀 뺌) 회색 앞뒤 칸 절대차 평균, 3칸마다, 640×480"}
    json.dump(rec, open(cdir(cut, "잰값_내기.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("[%s] 냄 — 레트로_%s.mp4(바탕화면) · 그리기 %s초 · 마감 %.0f초 · 떨림 원본 %.2f → 레트로 %.2f(배경 자리 %.0f%%)" % (cut, cut, rec["그리기초"], t_fin, j0, j1, sm.mean() * 100))
    open(cdir(cut, "내기끝.txt"), "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M:%S"))
    return 0


def main(a):
    if not a: print(__doc__); return 1
    try:
        if a[0] == "준비": return prepare(a[1])
        if a[0] == "그리기": return paint(a[1])
        if a[0] == "마감": return finish(a[1], float(a[2]) if len(a) > 2 else None)
        if a[0] == "비교": return compare(a[1])
        if a[0] == "내기": return deliver(a[1])
    except Exception as e:
        import traceback; log("오류(%s): %s" % (" ".join(a[:3]), str(e)[:300]))
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "오류_%s.txt" % "_".join(a[:3])), "w", encoding="utf-8").write(traceback.format_exc()); return 9
    print(__doc__); return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
