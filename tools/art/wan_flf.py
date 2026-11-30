# -*- coding: utf-8 -*-
r"""열쇠 그림을 차례로 이어 한 번에 찍은 듯한 영상 — 완 2.2 그림→영상 A14B(아파치 2.0), 첫 그림 + 끝 그림 사이 채우기.

2026-11-30. 컷 이어 붙이기가 아니라, 구간마다 「앞 열쇠 그림 → 다음 열쇠 그림」을 채워 하나로 잇는다(앞 구간 끝 그림 = 다음 구간 첫 그림).
작업 흐름은 그림 프로그램 공식 예제(video_wan2_2_14B_flf2v)의 4걸음 묶음 그대로:
  본체 둘(높은 잡음·낮은 잡음, GGUF 줄인 판) → 4걸음 학습 파일 → ModelSamplingSD3(이동 5) → KSamplerAdvanced 4걸음 중 0~2 / 2~끝, 안내 1, euler/simple
준비: {"작업":"영상모델받기"} (art_setup.py 영상모델)
주문 D:\art_train\주문\<회차>.json
  {"그림": [열쇠 그림 경로 …], "지시문": [구간별 영어 움직임 글 …] (구간 수 = 그림 수 - 1, 하나만 주면 모두 같은 글),
   "너비": 480, "높이": 832, "프레임": 49, "초당": 16, "씨앗": 20003, "빼는말": "", "묶음처리": true}
  묶음처리(기본 true, 구간 2개 이상일 때만): 구간마다 모델 넷을 갈아 끼우던 것을 단계마다 한 번만 올림
    ① 글 읽기 전부 → ② 시작 조건(압축기) 전부 → ③ 높은 잡음 앞 2걸음 전부 → ④ 낮은 잡음 뒤 2걸음 전부 → ⑤ 풀기 전부.
    단계 사이 파일은 그림 프로그램 output\jj_cond\ (보관 노드 규칙) + 사본 영상\중간\ (지우지 않음). 단계별 초는 기록.txt·기록.json 「단계」.
  그림이 1장이면 끝 그림 없이 그림→영상(WanImageToVideo) 한 구간.
결과 D:\art_train\결과\<회차>_평가용\영상\구간NN\0001.png … · 이은 영상 영상\<회차>.mp4 · 기록 영상\기록.json
  python wan_flf.py <회차>     python wan_flf.py 점검(=자체검사)   (그림 프로그램 없이 조립·계획·주문·단계 나누기 검증)
"""
import json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy

ART = r"D:\art_train"
MODELS = r"D:\comfy_models"
HIGH = "Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf"; LOW = "Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf"
TE = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"; VAE = "wan_2.1_vae.safetensors"
L_HIGH = "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"; L_LOW = "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors"
NEED = [("unet", HIGH), ("unet", LOW), ("text_encoders", TE), ("vae", VAE), ("loras", L_HIGH), ("loras", L_LOW)]
SHIFT, STEPS, SPLIT, CFG = 5.0, 4, 2, 1.0          # 공식 예제 4걸음 묶음 값
SEED = 20003
LIC = "Wan2.2-I2V-A14B 아파치 2.0 · GGUF QuantStack 아파치 2.0 · 4걸음 lightx2v 아파치 2.0"
NOWIN = 0x08000000 if os.name == "nt" else 0
LOCK = os.path.join(ART, "영상중.lock")

# ── 주문 검증·구간 계획(파일을 만들지 않음) ──
def check_order(o, exists=os.path.exists):
    """잘못이 있으면 [이유 …], 없으면 []."""
    bad = []; g = o.get("그림")
    if not isinstance(g, list) or not g: return ["「그림」이 비었음(열쇠 그림 경로 목록)"]
    bad += [f"그림 없음: {p}" for p in g if not exists(p)]
    t = o.get("지시문")
    t = [t] if isinstance(t, str) else t
    need = max(1, len(g) - 1)
    if not isinstance(t, list) or not t or not all(isinstance(x, str) and x.strip() for x in t): bad.append("「지시문」이 비었음")
    elif len(t) not in (1, need): bad.append(f"지시문 {len(t)}개 — 구간 {need}개와 안 맞음(1개 또는 {need}개)")
    for k, lo, hi, step in (("너비", 256, 1280, 16), ("높이", 256, 1280, 16)):
        v = o.get(k, 480 if k == "너비" else 832)
        if not isinstance(v, int) or not lo <= v <= hi or v % step: bad.append(f"{k} {v} — {lo}~{hi}, {step}의 배수")
    f = o.get("프레임", 49)
    if not isinstance(f, int) or f < 5 or f > 121 or (f - 1) % 4: bad.append(f"프레임 {f} — 4의 배수 + 1 (5~121)")
    fps = o.get("초당", 16)
    if not isinstance(fps, int) or not 1 <= fps <= 60: bad.append(f"초당 {fps} — 1~60")
    if "묶음처리" in o and not isinstance(o["묶음처리"], bool): bad.append("묶음처리 — true 또는 false")
    return bad

def plan(o, rn, art=ART):
    """[{번호, 첫, 끝(없으면 None), 지시문, 씨앗, 폴더}] 와 영상 폴더."""
    g = o["그림"]; t = o["지시문"]; t = [t] if isinstance(t, str) else t
    out = os.path.join(art, "결과", rn + "_평가용", "영상")
    seed = int(o.get("씨앗") or SEED)
    if len(g) == 1:
        return out, [{"번호": 1, "첫": g[0], "끝": None, "지시문": t[0], "씨앗": seed, "폴더": os.path.join(out, "구간01")}]
    return out, [{"번호": i + 1, "첫": g[i], "끝": g[i + 1], "지시문": t[i] if len(t) > 1 else t[0], "씨앗": seed + i,
                  "폴더": os.path.join(out, f"구간{i + 1:02d}")} for i in range(len(g) - 1)]

def ladder(w, h, f):
    """메모리 모자람 때 다시 시도할 차례: 원래 → 프레임 33 + 나눠 풀기 → 해상도 3/4. [(너비, 높이, 프레임, 나눠풀기)]"""
    r16 = lambda v: max(256, int(v * 0.75) // 16 * 16)
    a = [(w, h, f, False)]
    a.append((w, h, min(f, 33), True))
    a.append((r16(w), r16(h), min(f, 33), True))
    return [x for i, x in enumerate(a) if x not in a[:i]]

def is_oom(msg):
    m = str(msg).lower()
    return any(k in m for k in ("out of memory", "outofmemory", "allocation on device", "cuda error: out", "not enough memory"))

# ── 작업 흐름(그림 프로그램 API 형식) ──
def wf_flf(first, last, prompt, neg, w, h, f, seed, tiled=False, key="s01"):
    """first/last: 그림 프로그램 입력 이름(comfy.to_input). last 가 None 이면 WanImageToVideo(끝 그림 없음)."""
    wf = {"1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": HIGH}},
          "2": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": LOW}},
          "3": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": L_HIGH, "strength_model": 1.0}},
          "4": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["2", 0], "lora_name": L_LOW, "strength_model": 1.0}},
          "5": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["3", 0], "shift": SHIFT}},
          "6": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["4", 0], "shift": SHIFT}},
          "7": {"class_type": "CLIPLoader", "inputs": {"clip_name": TE, "type": "wan", "device": "default"}},
          "8": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["7", 0]}},
          "9": {"class_type": "CLIPTextEncode", "inputs": {"text": neg or "", "clip": ["7", 0]}},
          "10": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
          "11": {"class_type": "LoadImage", "inputs": {"image": first}}}
    base = {"positive": ["8", 0], "negative": ["9", 0], "vae": ["10", 0], "width": int(w), "height": int(h), "length": int(f),
            "batch_size": 1, "start_image": ["11", 0]}
    if last:
        wf["12"] = {"class_type": "LoadImage", "inputs": {"image": last}}
        wf["13"] = {"class_type": "WanFirstLastFrameToVideo", "inputs": dict(base, end_image=["12", 0])}
    else:
        wf["13"] = {"class_type": "WanImageToVideo", "inputs": base}
    common = {"cfg": CFG, "sampler_name": "euler", "scheduler": "simple", "steps": STEPS, "positive": ["13", 0], "negative": ["13", 1]}
    wf["14"] = {"class_type": "KSamplerAdvanced", "inputs": dict(common, model=["5", 0], latent_image=["13", 2], add_noise="enable",
                noise_seed=int(seed), start_at_step=0, end_at_step=SPLIT, return_with_leftover_noise="enable")}
    wf["15"] = {"class_type": "KSamplerAdvanced", "inputs": dict(common, model=["6", 0], latent_image=["14", 0], add_noise="disable",
                noise_seed=0, start_at_step=SPLIT, end_at_step=10000, return_with_leftover_noise="disable")}
    wf["16"] = ({"class_type": "VAEDecodeTiled", "inputs": {"samples": ["15", 0], "vae": ["10", 0], "tile_size": 256, "overlap": 64,
                 "temporal_size": 32, "temporal_overlap": 8}} if tiled else
                {"class_type": "VAEDecode", "inputs": {"samples": ["15", 0], "vae": ["10", 0]}})
    wf["17"] = {"class_type": "SaveImage", "inputs": {"images": ["16", 0], "filename_prefix": f"jj_wan/{key}"}}
    return wf

# ── 단계별 묶음 처리용 작업 흐름(2026-11-30) ──
# 한 구간 작업 안에서 글 읽는 모델 → 압축기 → 높은 잡음 → 낮은 잡음 → 압축기를 번갈아 올리던 것을, 단계마다 한 번만 올리게 쪼갠다.
# 단계 사이는 집지니 보관 노드(jj_cond_node.py: JJSaveCond/JJLoadCond/JJSaveLatent/JJLoadLatent)로 파일을 주고받는다.
# 같은 단계의 작업들은 모델 로더 노드 번호·입력을 똑같이 두어, 그림 프로그램이 앞 작업의 로더 결과를 그대로 다시 쓰게 한다(올린 모델이 메모리에 남음).
# 노드 번호는 wf_flf 와 같은 번호를 그대로 쓴다(1·3·5 높은, 2·4·6 낮은, 7·8 글, 10 압축기, 11·12 그림, 13 시작 조건, 14·15 그리기, 16·17 풀기·저장).
STAGES = ("글읽기", "시작조건", "높은", "낮은", "풀기")

def wf_text(text, name):
    """① 글만 읽어 조건을 파일로(글 읽는 모델만)."""
    return {"7": {"class_type": "CLIPLoader", "inputs": {"clip_name": TE, "type": "wan", "device": "default"}},
            "8": {"class_type": "CLIPTextEncode", "inputs": {"text": text, "clip": ["7", 0]}},
            "30": {"class_type": "JJSaveCond", "inputs": {"conditioning": ["8", 0], "name": name}}}

def wf_start(first, last, pos_name, neg_name, w, h, f, key):
    """② 읽어 둔 글 조건 + 첫·끝 그림 → 압축기로 시작 조건(조건 2개 + 빈 잠재값)을 파일로(압축기만)."""
    wf = {"10": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
          "11": {"class_type": "LoadImage", "inputs": {"image": first}},
          "31": {"class_type": "JJLoadCond", "inputs": {"name": pos_name}},
          "32": {"class_type": "JJLoadCond", "inputs": {"name": neg_name}}}
    base = {"positive": ["31", 0], "negative": ["32", 0], "vae": ["10", 0], "width": int(w), "height": int(h), "length": int(f),
            "batch_size": 1, "start_image": ["11", 0]}
    if last:
        wf["12"] = {"class_type": "LoadImage", "inputs": {"image": last}}
        wf["13"] = {"class_type": "WanFirstLastFrameToVideo", "inputs": dict(base, end_image=["12", 0])}
    else:
        wf["13"] = {"class_type": "WanImageToVideo", "inputs": base}
    wf["33"] = {"class_type": "JJSaveCond", "inputs": {"conditioning": ["13", 0], "name": key + "_p"}}
    wf["34"] = {"class_type": "JJSaveCond", "inputs": {"conditioning": ["13", 1], "name": key + "_n"}}
    wf["35"] = {"class_type": "JJSaveLatent", "inputs": {"latent": ["13", 2], "name": key}}
    return wf

def _sampler_common():
    return {"cfg": CFG, "sampler_name": "euler", "scheduler": "simple", "steps": STEPS, "positive": ["36", 0], "negative": ["37", 0]}

def wf_high(key, seed):
    """③ 높은 잡음 모델로 앞 2걸음 → 남은 잡음째 잠재값을 파일로(높은 모델만)."""
    return {"1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": HIGH}},
            "3": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": L_HIGH, "strength_model": 1.0}},
            "5": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["3", 0], "shift": SHIFT}},
            "36": {"class_type": "JJLoadCond", "inputs": {"name": key + "_p"}},
            "37": {"class_type": "JJLoadCond", "inputs": {"name": key + "_n"}},
            "38": {"class_type": "JJLoadLatent", "inputs": {"name": key}},
            "14": {"class_type": "KSamplerAdvanced", "inputs": dict(_sampler_common(), model=["5", 0], latent_image=["38", 0], add_noise="enable",
                   noise_seed=int(seed), start_at_step=0, end_at_step=SPLIT, return_with_leftover_noise="enable")},
            "39": {"class_type": "JJSaveLatent", "inputs": {"latent": ["14", 0], "name": key + "_h"}}}

def wf_low(key):
    """④ 낮은 잡음 모델로 뒤 걸음 → 다 그린 잠재값을 파일로(낮은 모델만)."""
    return {"2": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": LOW}},
            "4": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["2", 0], "lora_name": L_LOW, "strength_model": 1.0}},
            "6": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["4", 0], "shift": SHIFT}},
            "36": {"class_type": "JJLoadCond", "inputs": {"name": key + "_p"}},
            "37": {"class_type": "JJLoadCond", "inputs": {"name": key + "_n"}},
            "40": {"class_type": "JJLoadLatent", "inputs": {"name": key + "_h"}},
            "15": {"class_type": "KSamplerAdvanced", "inputs": dict(_sampler_common(), model=["6", 0], latent_image=["40", 0], add_noise="disable",
                   noise_seed=0, start_at_step=SPLIT, end_at_step=10000, return_with_leftover_noise="disable")},
            "41": {"class_type": "JJSaveLatent", "inputs": {"latent": ["15", 0], "name": key + "_l"}}}

def wf_decode(key, tiled, prefix):
    """⑤ 압축기로 풀어 그림으로(압축기만). 풀기 노드·저장 노드는 wf_flf 와 같은 값."""
    wf = {"10": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
          "42": {"class_type": "JJLoadLatent", "inputs": {"name": key + "_l"}}}
    wf["16"] = ({"class_type": "VAEDecodeTiled", "inputs": {"samples": ["42", 0], "vae": ["10", 0], "tile_size": 256, "overlap": 64,
                 "temporal_size": 32, "temporal_overlap": 8}} if tiled else
                {"class_type": "VAEDecode", "inputs": {"samples": ["42", 0], "vae": ["10", 0]}})
    wf["17"] = {"class_type": "SaveImage", "inputs": {"images": ["16", 0], "filename_prefix": f"jj_wan/{prefix}"}}
    return wf

def _h(*parts):
    import hashlib
    x = hashlib.sha1()
    for p in parts: x.update(str(p).encode("utf-8")); x.update(b"\0")
    return x.hexdigest()[:16]

def _fid(p):
    """그림 파일 정체(경로·크기·고친 때) — 같은 이름에 다른 그림이 들어오면 다시 만들게."""
    try: st = os.stat(p); return f"{p}|{st.st_size}|{int(st.st_mtime)}"
    except Exception: return str(p)

def text_name(text): return "wt_" + _h(TE, text)

def seg_key(seg, neg, w, h, f):
    """구간 시작 조건 이름. 그림·글·크기·칸 수·씨앗이 같으면 같은 이름(중간에 멈췄다 다시 돌 때 끝난 단계는 건너뜀)."""
    return "wf_" + _h(VAE, TE, _fid(seg["첫"]), _fid(seg["끝"]) if seg["끝"] else "-", seg["지시문"], neg or "", w, h, f, seg["씨앗"], SHIFT, STEPS, SPLIT, CFG)

def batch_jobs(segs, neg, w, h, f, tiled, names=None):
    """여러 구간 → 단계별 작업 목록 {단계: [(구간번호 또는 글이름, 작업흐름) …]}. names: 구간번호 → (첫, 끝) 그림 프로그램 입력 이름."""
    names = names or {s["번호"]: (s["첫"], s["끝"]) for s in segs}
    texts = []
    for t in [s["지시문"] for s in segs] + [neg or ""]:
        if t not in texts: texts.append(t)
    jobs = {k: [] for k in STAGES}
    jobs["글읽기"] = [(text_name(t), wf_text(t, text_name(t))) for t in texts]
    for s in segs:
        k = seg_key(s, neg, w, h, f); a, b = names[s["번호"]]
        jobs["시작조건"].append((s["번호"], wf_start(a, b, text_name(s["지시문"]), text_name(neg or ""), w, h, f, k)))
        jobs["높은"].append((s["번호"], wf_high(k, s["씨앗"])))
        jobs["낮은"].append((s["번호"], wf_low(k)))
        jobs["풀기"].append((s["번호"], wf_decode(k, tiled, f"s{s['번호']:02d}")))
    return jobs

def joined(seg_frames):
    """구간별 프레임 목록 → 이은 목록. 둘째 구간부터 첫 장(앞 구간 끝 장과 같은 열쇠 그림)을 뺀다. 그림이 1장(한 구간)이면 그대로."""
    out = []
    for i, fr in enumerate(seg_frames): out += list(fr if i == 0 else fr[1:])
    return out

# ── 실행 ──
def _say(logf, *a):
    s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    try: open(logf, "a", encoding="utf-8").write(s + "\n")
    except Exception: pass

def missing_models(root=MODELS):
    r = root if os.path.isdir(root) else os.path.join(comfy.COMFY, "models")
    return [f"{s}\\{n}" for s, n in NEED if not os.path.exists(os.path.join(r, s, n))]

def ffmpeg_exe(logf):
    """ffmpeg: 길에 있으면 그것, 없으면 휴대용 파이썬에 imageio-ffmpeg 를 깔아 그 안의 것(창 없이)."""
    p = shutil.which("ffmpeg")
    if p: return p
    get = [comfy.PY, "-s", "-c", "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"]
    r = subprocess.run(get, capture_output=True, text=True, timeout=120, creationflags=NOWIN)
    if r.returncode != 0:
        _say(logf, "  ffmpeg 없음 — imageio-ffmpeg 설치")
        subprocess.run([comfy.PY, "-s", "-m", "pip", "install", "-q", "imageio-ffmpeg"], capture_output=True, text=True, timeout=1200, creationflags=NOWIN)
        r = subprocess.run(get, capture_output=True, text=True, timeout=120, creationflags=NOWIN)
    return r.stdout.strip().splitlines()[-1] if r.returncode == 0 and r.stdout.strip() else None

def make_mp4(frames, out_dir, name, fps, logf):
    """이은 프레임을 영상\\이음\\ 에 차례 번호로 모은 뒤(크기가 다른 구간은 마지막 구간 크기로 맞춤) mp4 로."""
    from PIL import Image
    seq = os.path.join(out_dir, "이음"); os.makedirs(seq, exist_ok=True)
    size = Image.open(frames[-1]).size
    for i, p in enumerate(frames):
        dst = os.path.join(seq, f"{i + 1:05d}.png")
        im = Image.open(p)
        if im.size != size: im.convert("RGB").resize(size, Image.LANCZOS).save(dst)
        else: shutil.copyfile(p, dst)
    exe = ffmpeg_exe(logf)
    if not exe: _say(logf, "  ffmpeg 을 못 구해 영상 파일은 못 만듦(프레임은 남음)"); return None
    mp4 = os.path.join(out_dir, name + ".mp4")
    cmd = [exe, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(seq, "%05d.png"),
           "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", mp4]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=1800, creationflags=NOWIN)
    if r.returncode != 0: _say(logf, "  영상 묶기 실패", r.stderr[-300:]); return None
    return mp4

def run_segment(seg, o, step, logf):
    """한 구간: 메모리 모자람이면 사다리 다음 칸으로 한 번씩 다시. 돌려주는 값 (프레임 경로 목록, 쓴 설정, 걸린 초)."""
    os.makedirs(seg["폴더"], exist_ok=True)
    have = sorted(x for x in os.listdir(seg["폴더"]) if x.endswith(".png"))
    if have and os.path.exists(os.path.join(seg["폴더"], "구간.json")):
        _say(logf, f"  구간{seg['번호']:02d} 이미 있음 — 건너뜀"); return [os.path.join(seg["폴더"], x) for x in have], None, 0, step
    first = comfy.to_input(seg["첫"]); last = comfy.to_input(seg["끝"]) if seg["끝"] else None
    lad = ladder(int(o.get("너비", 480)), int(o.get("높이", 832)), int(o.get("프레임", 49)))
    t0 = time.time()
    while step < len(lad):
        w, h, f, tiled = lad[step]
        t = time.time()
        try:
            res = comfy.run(wf_flf(first, last, seg["지시문"], o.get("빼는말", ""), w, h, f, seg["씨앗"], tiled, f"s{seg['번호']:02d}"), timeout=3600)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs: raise RuntimeError("결과 그림 없음")
            out = []
            for i, it in enumerate(imgs):
                dst = os.path.join(seg["폴더"], f"{i + 1:04d}.png"); shutil.move(comfy.out_path(it), dst); out.append(dst)
            used = {"너비": w, "높이": h, "프레임": f, "나눠풀기": tiled, "다시시도": step}
            json.dump(dict(seg, 쓴설정=used, 장수=len(out), 걸린초=round(time.time() - t, 1)),
                      open(os.path.join(seg["폴더"], "구간.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            return out, used, time.time() - t0, step
        except Exception as e:
            if is_oom(e) and step + 1 < len(lad):
                step += 1; nw, nh, nf, _ = lad[step]
                _say(logf, f"  구간{seg['번호']:02d} 메모리 모자람({time.time() - t:.0f}초) → 다시: {nw}x{nh}, {nf}프레임, 나눠 풀기")
                comfy.free(); time.sleep(5); continue
            _say(logf, f"  구간{seg['번호']:02d} 실패", str(e)[:400]); _say(logf, "  [그림 프로그램 기록 끝]\n" + comfy.log_tail())
            return None, None, time.time() - t0, step
    return None, None, time.time() - t0, step

# ── 단계별 묶음 실행 ──
def _cdir(): return os.path.join(comfy.COMFY, "output", "jj_cond")

def stage_files(stage, name):
    """단계가 남기는 파일 이름(보관 노드 규칙: 조건 <이름>.pt, 잠재값 <이름>.lat.pt)."""
    return {"글읽기": [name + ".pt"], "시작조건": [name + "_p.pt", name + "_n.pt", name + ".lat.pt"],
            "높은": [name + "_h.lat.pt"], "낮은": [name + "_l.lat.pt"], "풀기": []}[stage]

def load_guess(secs):
    """단계 첫 작업 초 - 나머지 작업 초의 가운데 값 = 모델 올리는 데 든 초(추정). 작업이 2개 미만이면 None."""
    if len(secs) < 2: return None
    rest = sorted(secs[1:]); mid = rest[len(rest) // 2] if len(rest) % 2 else (rest[len(rest) // 2 - 1] + rest[len(rest) // 2]) / 2
    return round(max(0.0, secs[0] - mid), 1)

def _ensure_jj_nodes(logf):
    """보관 노드(jj_cond_node.py)를 그림 프로그램에 넣는다. 파일이 다를 때만 넣고 껐다 켬. 다른 작업 대기열은 건드리지 않음."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jj_cond_node.py")
    dst = os.path.join(comfy.COMFY, "custom_nodes", "jj_cond_node.py")
    try:
        if not os.path.exists(dst) or open(src, "rb").read() != open(dst, "rb").read():
            shutil.copyfile(src, dst); _say(logf, "  보관 노드를 넣고 그림 프로그램을 다시 켬")
            import painter; painter.restart_comfy(); time.sleep(5); comfy._info.clear()
            if not comfy.start(): return False
    except Exception as e:
        _say(logf, "  보관 노드 넣기 실패", str(e)[:200]); return False
    return all(comfy.has_node(n) for n in ("JJSaveCond", "JJLoadCond", "JJSaveLatent", "JJLoadLatent"))

def _seg_done(seg):
    have = sorted(x for x in os.listdir(seg["폴더"]) if x.endswith(".png")) if os.path.isdir(seg["폴더"]) else []
    if have and os.path.exists(os.path.join(seg["폴더"], "구간.json")): return [os.path.join(seg["폴더"], x) for x in have]
    return None

def use_batch(o, segs):
    """주문 「묶음처리」(기본 true) 이고 구간이 2개 이상일 때만 단계별 묶음. 구간 1개는 늘 옛 한 작업 흐름(wf_flf) 그대로."""
    return bool(o.get("묶음처리", True)) and len(segs) >= 2

def run_batch(segs, o, logf, run=None, cdir=None, keep=None, free=None, to_input=None, take=None, pause=5):
    """구간 여러 개를 단계별로: ① 글 읽기 전부 → ② 시작 조건 전부 → ③ 높은 전부 → ④ 낮은 전부 → ⑤ 풀기 전부.
    단계 사이에만 모델을 내리고, 한 단계 안에서는 같은 로더를 연달아 보내 올린 모델을 그대로 쓴다.
    메모리 모자람: 풀기는 먼저 같은 설정으로 나눠 풀기를 한 번, 그 밖(또는 나눠 풀기도 모자람)은 그 구간부터 뒤 구간 전부를
    사다리 다음 칸(칸 줄이기+나눠 풀기 → 해상도 3/4)으로 넘겨 ②부터 다시. 한 번 내린 칸은 뒤 구간에도 그대로(옛 방식과 같음).
    돌려주는 값 (구간별 프레임 목록 또는 None, 구간 기록 목록, 단계 기록).
    run/cdir/keep/free/to_input/take 는 점검 때 바꿔 끼우는 자리(기본은 그림 프로그램)."""
    run = run or (lambda wf: comfy.run(wf, timeout=3600))
    cdir = cdir or _cdir(); free = free or comfy.free; to_input = to_input or comfy.to_input
    keep = keep if keep is not None else os.path.join(os.path.dirname(segs[0]["폴더"]), "중간")   # 결과 폴더 아래 임시 폴더(지우지 않음)
    def take_default(res, seg):
        imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
        if not imgs: raise RuntimeError("결과 그림 없음")
        out = []
        for i, it in enumerate(imgs):
            dst = os.path.join(seg["폴더"], f"{i + 1:04d}.png"); shutil.move(comfy.out_path(it), dst); out.append(dst)
        return out
    take = take or take_default
    neg = o.get("빼는말", "") or ""
    lad = ladder(int(o.get("너비", 480)), int(o.get("높이", 832)), int(o.get("프레임", 49)))
    st = {k: {"작업": []} for k in STAGES}
    have = lambda files: all(os.path.exists(os.path.join(cdir, x)) for x in files)
    def keep_copy(files):
        try:
            os.makedirs(keep, exist_ok=True)
            for x in files:
                p = os.path.join(cdir, x)
                if os.path.exists(p): shutil.copyfile(p, os.path.join(keep, x))
        except Exception as e: _say(logf, "  중간 파일 사본 못 남김", str(e)[:150])
    def note(stage, who, sec, step=None, skip=False, extra=None):
        st[stage]["작업"].append(dict({"대상": who, "초": round(sec, 1), "있던것": skip, "사다리": step}, **(extra or {})))
    by_no = {s["번호"]: s for s in segs}
    seg_sec = {s["번호"]: {} for s in segs}
    frames, used_by = {}, {}
    for s in segs:
        os.makedirs(s["폴더"], exist_ok=True)
        fr = _seg_done(s)
        if fr: frames[s["번호"]] = fr; _say(logf, f"  구간{s['번호']:02d} 이미 있음 — 건너뜀")
    todo = [s for s in segs if s["번호"] not in frames]
    names = {s["번호"]: (to_input(s["첫"]), to_input(s["끝"]) if s["끝"] else None) for s in todo}
    fail = None
    # ① 글 읽기(사다리와 무관 — 한 번만)
    if todo:
        w, h, f, tiled = lad[0]
        t_stage = time.time()
        for name, wf in batch_jobs(todo, neg, w, h, f, tiled, names)["글읽기"]:
            if have(stage_files("글읽기", name)): note("글읽기", name, 0, skip=True); continue
            t = time.time()
            try: run(wf)
            except Exception as e:
                fail = f"글 읽기 실패: {str(e)[:300]}"; break
            note("글읽기", name, time.time() - t); keep_copy(stage_files("글읽기", name))
        st["글읽기"]["단계초"] = round(time.time() - t_stage, 1)
        _say(logf, f"  ① 글 읽기 {len(st['글읽기']['작업'])}개 {st['글읽기']['단계초']:.0f}초")
        free()
    step = 0
    while todo and not fail:
        w, h, f, tiled = lad[step]
        jobs = batch_jobs(todo, neg, w, h, f, tiled, names)
        keys = {s["번호"]: seg_key(s, neg, w, h, f) for s in todo}
        alive = [s["번호"] for s in todo]; carry = []
        _say(logf, f"  ── 사다리 {step}칸: {w}x{h}, {f}프레임{', 나눠 풀기' if tiled else ''} · 구간 {alive}")
        for stage in STAGES[1:]:
            t_stage = time.time(); ran = 0
            for no, wf in jobs[stage]:
                if no not in alive or fail: continue
                k = keys[no]; files = stage_files(stage, k)
                if stage != "풀기" and have(files): note(stage, no, 0, step, True); continue
                t = time.time(); dec_tiled = tiled
                try:
                    try: res = run(wf)
                    except Exception as e:
                        if not (stage == "풀기" and not tiled and is_oom(e)): raise
                        _say(logf, f"  ⑤ 구간{no:02d} 풀기 메모리 모자람 → 같은 설정으로 나눠 풀기"); free(); time.sleep(pause)
                        dec_tiled = True; res = run(wf_decode(k, True, f"s{no:02d}"))
                    sec = time.time() - t; ran += 1
                    note(stage, no, sec, step, extra={"나눠풀기": dec_tiled} if stage == "풀기" else None)
                    seg_sec[no][stage] = round(seg_sec[no].get(stage, 0) + sec, 1)
                    if stage == "풀기":
                        s = by_no[no]; out = take(res, s)
                        used = {"너비": w, "높이": h, "프레임": f, "나눠풀기": dec_tiled, "다시시도": step}
                        frames[no] = out; used_by[no] = used
                        try:
                            json.dump(dict(s, 쓴설정=used, 장수=len(out), 단계별초=seg_sec[no], 걸린초=round(sum(seg_sec[no].values()), 1), 조건이름=k),
                                      open(os.path.join(s["폴더"], "구간.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                        except Exception: pass
                    else:
                        keep_copy(files)
                    _say(logf, f"  {stage} 구간{no:02d} {sec:.0f}초")
                except Exception as e:
                    seg_sec[no][stage] = round(seg_sec[no].get(stage, 0) + time.time() - t, 1)
                    if is_oom(e) and step + 1 < len(lad):
                        i = alive.index(no); carry += alive[i:]; alive = alive[:i]
                        _say(logf, f"  {stage} 구간{no:02d} 메모리 모자람({time.time() - t:.0f}초) → 구간 {carry} 를 사다리 다음 칸으로")
                        free(); time.sleep(pause)
                    else:
                        fail = f"{stage} 구간{no:02d} 실패: {str(e)[:300]}"
            st[stage]["단계초"] = round(st[stage].get("단계초", 0) + time.time() - t_stage, 1)
            if ran: _say(logf, f"  {stage} 단계 {ran}개 {time.time() - t_stage:.0f}초")
            free()   # 단계 사이에만 내림
            if fail: break
        todo = [s for s in todo if s["번호"] in carry]
        if todo:
            # 그리기에서 모자랐는데 다음 칸이 크기·칸 수가 같으면(예: 25칸은 「33칸으로 줄이기」가 그대로) 같은 모자람이 되풀이되니 건너뜀.
            # 풀기 모자람은 이미 같은 설정으로 나눠 풀기를 해 봤으므로 마찬가지.
            nxt = step + 1
            while nxt + 1 < len(lad) and lad[nxt][:3] == (w, h, f): nxt += 1
            step = nxt
    if fail:
        _say(logf, "  " + fail)
        try: _say(logf, "  [그림 프로그램 기록 끝]\n" + comfy.log_tail())
        except Exception: pass
    for k in STAGES:
        secs = [j["초"] for j in st[k]["작업"] if not j["있던것"]]
        st[k]["모델올림추정초"] = load_guess(secs)
    segrec = [{"번호": s["번호"], "장수": len(frames[s["번호"]]), "쓴설정": used_by.get(s["번호"]), "단계별초": seg_sec[s["번호"]],
               "걸린초": round(sum(seg_sec[s["번호"]].values()), 1)} if s["번호"] in frames else
              {"번호": s["번호"], "결과": "실패", "단계별초": seg_sec[s["번호"]]} for s in segs]
    if fail or len(frames) != len(segs): return None, segrec, st
    return [frames[s["번호"]] for s in segs], segrec, st

def main(rn):
    path = os.path.join(ART, "주문", rn + ".json")
    if not os.path.exists(path): print("  주문 파일 없음:", path, flush=True); return False
    o = json.load(open(path, encoding="utf-8"))
    bad = check_order(o)
    if bad: print("  주문 잘못:", "; ".join(bad), flush=True); return False
    out, segs = plan(o, rn); os.makedirs(out, exist_ok=True); logf = os.path.join(out, "기록.txt")
    if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 6 * 3600:
        _say(logf, "다른 영상 작업이 도는 중이라 멈춤", LOCK); return False
    open(LOCK, "w").write(f"{os.getpid()} {rn}")
    try: return _main(rn, o, out, segs, logf)
    finally:
        try: os.remove(LOCK)   # 우리가 만든 잠금 표시만
        except Exception: pass

def _main(rn, o, out, segs, logf):
    miss = missing_models()
    if miss: _say(logf, "모델이 없음 — 먼저 {\"작업\":\"영상모델받기\"}:", miss); return False
    if not comfy.start(): return False
    if not comfy.has_node("UnetLoaderGGUF"):   # 확장을 막 깐 뒤면 껐다 켜야 읽힘
        _say(logf, "  GGUF 노드가 안 보여 그림 프로그램을 껐다 켬")
        import painter; painter.restart_comfy(); time.sleep(5); comfy._info.clear()
        if not comfy.start() or not comfy.has_node("UnetLoaderGGUF"): _say(logf, "GGUF 노드 없음 — 영상모델받기를 다시 확인"); return False
    _say(logf, f"=== {rn} 시작 — 구간 {len(segs)}개 · {o.get('너비', 480)}x{o.get('높이', 832)} · {o.get('프레임', 49)}프레임 · 초당 {o.get('초당', 16)} "
               f"· 걸음 {STEPS}(높은 {SPLIT}+낮은 {STEPS - SPLIT}) · 이동 {SHIFT} · 안내 {CFG}")
    comfy.free()
    rec = {"회차": rn, "주문": o, "모델": {"높은": HIGH, "낮은": LOW, "글읽기": TE, "압축": VAE, "4걸음": [L_HIGH, L_LOW]}, "허가": LIC, "구간": []}
    frames, step, t_all = [], 0, time.time()
    batch = use_batch(o, segs)
    if batch and not _ensure_jj_nodes(logf):
        _say(logf, "  보관 노드가 안 보여 구간별 방식으로 돌림"); batch = False
    rec["방식"] = "단계별 묶음" if batch else "구간별"
    _say(logf, "  방식: " + rec["방식"])
    if batch:
        fr_all, rec["구간"], rec["단계"] = run_batch(segs, o, logf)
        frames = fr_all or []
        for k in STAGES:
            d = rec["단계"][k]
            _say(logf, f"  [단계] {k}: {d.get('단계초', 0):.0f}초 · 작업 " +
                 ", ".join(f"{j['대상'] if isinstance(j['대상'], int) else j['대상'][:9]}={j['초']:.0f}" + ("(있던것)" if j["있던것"] else "") for j in d["작업"]) +
                 (f" · 모델 올림 추정 {d['모델올림추정초']:.0f}초" if d.get("모델올림추정초") is not None else ""))
        draw = sum(j["초"] for k in ("높은", "낮은") for j in rec["단계"][k]["작업"])
        rec["그리기합초"] = round(draw, 1)
        rec["모델올림추정합초"] = round(sum(rec["단계"][k]["모델올림추정초"] or 0 for k in STAGES), 1)
        _say(logf, f"  [단계] 높은+낮은 합 {draw:.0f}초 · 모델 올림 추정 합 {rec['모델올림추정합초']:.0f}초")
    for s in ([] if batch else segs):
        fr, used, sec, step = run_segment(s, o, step, logf)   # 한 번 내린 설정은 뒤 구간에도 그대로(이음 크기가 덜 흔들리게)
        if not fr: rec["구간"].append({"번호": s["번호"], "결과": "실패", "걸린초": round(sec, 1)}); break
        frames.append(fr)
        rec["구간"].append({"번호": s["번호"], "장수": len(fr), "쓴설정": used, "걸린초": round(sec, 1)})
        _say(logf, f"  구간{s['번호']:02d} {len(fr)}장 {sec:.0f}초" + (f" (다시 시도 {used['다시시도']}회째 설정)" if used and used["다시시도"] else ""))
    if frames and len(frames) == len(segs):
        allf = joined(frames)
        mp4 = make_mp4(allf, out, rn, int(o.get("초당", 16)), logf)
        rec["영상"] = mp4; rec["전체장수"] = len(allf); rec["길이초"] = round(len(allf) / int(o.get("초당", 16)), 2)
        _say(logf, f"  이음 {len(allf)}장(이음매 {len(frames) - 1}장 뺌) → {mp4}")
    rec["전체걸린초"] = round(time.time() - t_all, 1)
    json.dump(rec, open(os.path.join(out, "기록.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _say(logf, f"=== 끝 {rec['전체걸린초']:.0f}초 → {out}")
    return bool(rec.get("영상"))

# ── 그림 프로그램 없이 도는 점검 ──
def selfcheck():
    ok_files = {"a.png", "b.png", "c.png"}
    ex = lambda p: p in ok_files
    good = {"그림": ["a.png", "b.png", "c.png"], "지시문": ["she turns her head", "she waves"], "너비": 480, "높이": 832, "프레임": 49, "초당": 16, "씨앗": 7}
    assert check_order(good, ex) == [], check_order(good, ex)
    assert check_order(dict(good, 지시문="walks forward"), ex) == []
    assert any("구간" in x for x in check_order(dict(good, 지시문=["a", "b", "c"]), ex))
    assert any("그림 없음" in x for x in check_order(dict(good, 그림=["a.png", "z.png"]), ex))
    assert any("프레임" in x for x in check_order(dict(good, 프레임=50), ex))
    assert any("너비" in x for x in check_order(dict(good, 너비=481), ex))
    assert check_order({"그림": []}, ex) and check_order(dict(good, 지시문=[""]), ex)
    # 4:3 본편(2026-11-30 대표 결정): 640×480 가로 주문이 그대로 통과하고, 메모리 사다리도 4:3·16의 배수를 지킴
    g43 = dict(good, 너비=640, 높이=480)
    assert check_order(g43, ex) == [], check_order(g43, ex)
    assert ladder(640, 480, 49) == [(640, 480, 49, False), (640, 480, 33, True), (480, 352, 33, True)], ladder(640, 480, 49)
    assert all(w % 16 == 0 and h % 16 == 0 and abs(w / h - 4 / 3) < 0.05 for w, h, _, _ in ladder(640, 480, 49))
    assert any("높이" in x for x in check_order(dict(g43, 높이=486), ex))   # 9:16 띠 너비 같은 16 배수 아닌 값은 막음
    w43 = wf_flf("jj/a.png", "jj/b.png", "she turns", "", 640, 480, 49, 7)
    assert any(isinstance(n.get("inputs"), dict) and n["inputs"].get("width") == 640 and n["inputs"].get("height") == 480 for n in w43.values()), "4:3 크기가 조립에 안 들어감"
    out, segs = plan(good, "시험", art="A")
    assert [(s["첫"], s["끝"], s["씨앗"]) for s in segs] == [("a.png", "b.png", 7), ("b.png", "c.png", 8)]
    assert segs[1]["첫"] == segs[0]["끝"] and segs[1]["폴더"].endswith("구간02") and out.endswith(os.path.join("시험_평가용", "영상"))
    _, one = plan(dict(good, 그림=["a.png"], 지시문=["blink"]), "시험", art="A")
    assert len(one) == 1 and one[0]["끝"] is None
    assert check_order(dict(good, 그림=["a.png"], 지시문=["blink"]), ex) == []
    wf = wf_flf("jj/a.png", "jj/b.png", "she turns", "", 480, 832, 49, 7)
    assert wf["13"]["class_type"] == "WanFirstLastFrameToVideo" and wf["13"]["inputs"]["end_image"] == ["12", 0]
    k1, k2 = wf["14"]["inputs"], wf["15"]["inputs"]
    assert (k1["start_at_step"], k1["end_at_step"], k1["add_noise"], k1["return_with_leftover_noise"]) == (0, 2, "enable", "enable")
    assert (k2["start_at_step"], k2["end_at_step"], k2["add_noise"], k2["return_with_leftover_noise"]) == (2, 10000, "disable", "disable")
    assert k1["model"] == ["5", 0] and k2["model"] == ["6", 0] and k2["latent_image"] == ["14", 0] and k1["cfg"] == 1.0 and k1["steps"] == 4
    assert wf["5"]["inputs"]["model"] == ["3", 0] and wf["3"]["inputs"]["lora_name"] == L_HIGH and wf["4"]["inputs"]["lora_name"] == L_LOW
    assert wf["7"]["inputs"]["type"] == "wan" and wf["16"]["class_type"] == "VAEDecode"
    for n in wf.values():   # 연결이 모두 있는 노드를 가리키는지
        for v in n["inputs"].values():
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str): assert v[0] in wf, v
    wi = wf_flf("jj/a.png", None, "blink", "", 480, 832, 33, 7, tiled=True)
    assert wi["13"]["class_type"] == "WanImageToVideo" and "12" not in wi and "end_image" not in wi["13"]["inputs"]
    assert wi["16"]["class_type"] == "VAEDecodeTiled" and wi["13"]["inputs"]["length"] == 33
    assert ladder(480, 832, 49) == [(480, 832, 49, False), (480, 832, 33, True), (352, 624, 33, True)], ladder(480, 832, 49)
    assert ladder(480, 832, 33)[1] == (480, 832, 33, True) and len(ladder(480, 832, 33)) == 3
    assert is_oom("torch.OutOfMemoryError: Allocation on device") and is_oom("CUDA out of memory") and not is_oom("노드 없음")
    j = joined([[1, 2, 3], [3, 4, 5], [5, 6]])
    assert j == [1, 2, 3, 4, 5, 6], j
    assert joined([[1, 2, 3]]) == [1, 2, 3]
    assert len(joined([list(range(49))] * 3)) == 49 * 3 - 2
    n_batch = check_batch()
    print(json.dumps(wf, ensure_ascii=False, indent=1))
    print("영상 점검 통과 — 주문 검증 10가지, 구간 계획(여러 장·1장), 작업 흐름 2가지(첫·끝 / 첫만), 다시 시도 사다리, 이음매 빼기")
    print(f"묶음 점검 통과 — {n_batch}")
    return True

# 옛 조립(묶음 처리 전 wf_flf) 결과의 지문. 구간 1개·묶음 끔은 이 조립 그대로여야 한다.
OLD_WF_SHA = {"첫끝": "cebb6c99b141ff03f5adc5f712d130981b9a9b79", "첫만": "abae2a146c53ed1523a664a8ce6af3c2936e7137"}
_LOADERS = {"UnetLoaderGGUF", "CLIPLoader", "VAELoader", "LoraLoaderModelOnly"}

def _links_ok(wf):
    for nid, n in wf.items():
        for k, v in n["inputs"].items():
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str):
                assert v[0] in wf, (nid, k, v)
                assert isinstance(v[1], int) and v[1] >= 0, (nid, k, v)

def _stitch_canon(stage_wfs, target):
    """단계별 작업들을 보관·불러오기 이름으로 이어 붙여, target(마지막 작업의 노드 번호)이 실제로 무엇을 계산하는지 펼친다.
    보관/불러오기 노드는 투명하게 지나가므로, 결과가 옛 한 작업 흐름의 같은 노드와 같으면 계산이 같다."""
    cond, lat = {}, {}
    for wf in stage_wfs:   # 앞 단계부터: 이름 → (그 작업, 보관한 입력 연결)
        for n in wf.values():
            if n["class_type"] == "JJSaveCond": cond[n["inputs"]["name"]] = (wf, n["inputs"]["conditioning"])
            if n["class_type"] == "JJSaveLatent": lat[n["inputs"]["name"]] = (wf, n["inputs"]["latent"])
    def link(wf, v):
        n = wf[v[0]]
        if n["class_type"] == "JJLoadCond": w2, l2 = cond[n["inputs"]["name"]]; return link(w2, l2)
        if n["class_type"] == "JJLoadLatent": w2, l2 = lat[n["inputs"]["name"]]; return link(w2, l2)
        return (node(wf, v[0]), v[1])
    def node(wf, nid):
        n = wf[nid]
        return (n["class_type"], tuple(sorted((k, link(wf, v) if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str) else json.dumps(v))
                                              for k, v in n["inputs"].items())))
    return node(stage_wfs[-1], target)

def check_batch():
    import hashlib, tempfile
    sha = lambda w: hashlib.sha1(json.dumps(w, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    assert sha(wf_flf("jj/a.png", "jj/b.png", "she turns", "", 480, 832, 49, 7)) == OLD_WF_SHA["첫끝"], "옛 조립(첫·끝)이 바뀜"
    assert sha(wf_flf("jj/a.png", None, "blink", "", 480, 832, 33, 7, tiled=True)) == OLD_WF_SHA["첫만"], "옛 조립(첫만)이 바뀜"
    o3 = {"그림": ["a.png", "b.png", "c.png", "d.png"], "지시문": ["she turns", "she waves", "she turns"], "빼는말": "blurry", "씨앗": 7}
    _, s3 = plan(o3, "시험", art="A")
    _, s1 = plan(dict(o3, 그림=["a.png", "b.png"], 지시문="she turns"), "시험", art="A")
    assert use_batch(o3, s3) and not use_batch(dict(o3, 묶음처리=False), s3) and not use_batch(o3, s1), "묶음 켜짐 조건"
    assert any("묶음처리" in x for x in check_order(dict(o3, 묶음처리="yes"), lambda p: True))
    jobs = batch_jobs(s3, o3["빼는말"], 480, 832, 25, False)
    assert [len(jobs[k]) for k in STAGES] == [3, 3, 3, 3, 3], [len(jobs[k]) for k in STAGES]   # 글: 지시문 2가지 + 빼는말 1 (같은 글은 한 번)
    def loaders(w): return {(n["class_type"], n["inputs"].get("unet_name") or n["inputs"].get("clip_name") or n["inputs"].get("vae_name") or n["inputs"].get("lora_name")) for n in w.values() if n["class_type"] in _LOADERS}
    want = {"글읽기": {("CLIPLoader", TE)}, "시작조건": {("VAELoader", VAE)}, "풀기": {("VAELoader", VAE)},
            "높은": {("UnetLoaderGGUF", HIGH), ("LoraLoaderModelOnly", L_HIGH)}, "낮은": {("UnetLoaderGGUF", LOW), ("LoraLoaderModelOnly", L_LOW)}}
    n_wf = 0
    for k in STAGES:
        first = None
        for who, w in jobs[k]:
            _links_ok(w); n_wf += 1
            assert loaders(w) == want[k], (k, who, loaders(w))   # 높은 단계에 낮은 로더 없음, 낮은 단계에 높은 로더 없음 등
            lw = {i: n for i, n in w.items() if n["class_type"] in _LOADERS or n["class_type"] == "ModelSamplingSD3"}
            if first is None: first = lw
            assert lw == first, (k, who)   # 같은 단계 작업끼리 로더 노드 번호·입력이 같아야 그림 프로그램이 다시 안 올림
    # 이어 붙이면 옛 한 작업 흐름과 같은 계산인가(구간마다)
    neg = o3["빼는말"]
    for s in s3:
        k = seg_key(s, neg, 480, 832, 25)
        texts = [w for nm, w in jobs["글읽기"]]
        chain = texts + [w for st in STAGES[1:] for no, w in jobs[st] if no == s["번호"]]
        new = _stitch_canon(chain, "17")
        old = wf_flf(s["첫"], s["끝"], s["지시문"], neg, 480, 832, 25, s["씨앗"], False, f"s{s['번호']:02d}")
        assert new == _stitch_canon([old], "17"), f"구간{s['번호']} 이어 붙인 계산이 옛 조립과 다름"
        assert len({seg_key(x, neg, 480, 832, 25) for x in s3}) == 3 and k.startswith("wf_")
    # 나눠 풀기 판도 같은지
    s = s3[0]; k = seg_key(s, neg, 480, 832, 33)
    jt = batch_jobs([s], neg, 480, 832, 33, True)
    chain = [w for nm, w in jt["글읽기"]] + [w for st in STAGES[1:] for no, w in jt[st]]
    assert _stitch_canon(chain, "17") == _stitch_canon([wf_flf(s["첫"], s["끝"], s["지시문"], neg, 480, 832, 33, s["씨앗"], True, "s01")], "17")
    assert load_guess([100, 20, 22, 24]) == 78.0 and load_guess([5]) is None and load_guess([10, 30]) == 0.0
    # 가짜 그림 프로그램으로 실행 차례·메모리 사다리 흉내(구간 3개, 25칸): 구간1 풀기 모자람 → 같은 설정 나눠 풀기, 구간2 높은 단계 모자람 → 구간 2·3 사다리 다음 칸
    tmp = tempfile.mkdtemp(prefix="wan_chk_"); cdir = os.path.join(tmp, "jj_cond"); os.makedirs(cdir)
    o = dict(o3, 프레임=25)
    _, segs = plan(o, "시험", art=tmp)
    k1 = seg_key(segs[0], neg, 480, 832, 25); k2 = seg_key(segs[1], neg, 480, 832, 25)
    seq = []
    def fake(w):
        tag = ("TE" if any(n["class_type"] == "CLIPLoader" for n in w.values()) else
               "H" if any(n["inputs"].get("unet_name") == HIGH for n in w.values()) else
               "L" if any(n["inputs"].get("unet_name") == LOW for n in w.values()) else "V")
        seq.append(tag)
        for n in w.values():
            if n["class_type"] == "JJLoadLatent" and n["inputs"]["name"] == k2 and tag == "H": raise RuntimeError("torch.OutOfMemoryError: Allocation on device")
            if n["class_type"] == "JJLoadLatent" and n["inputs"]["name"] == k1 + "_l" and "VAEDecode" in [m["class_type"] for m in w.values()]:
                raise RuntimeError("CUDA out of memory")
        for n in w.values():   # 보관 노드가 파일을 만든 셈
            if n["class_type"] == "JJSaveCond": open(os.path.join(cdir, n["inputs"]["name"] + ".pt"), "w").close()
            if n["class_type"] == "JJSaveLatent": open(os.path.join(cdir, n["inputs"]["name"] + ".lat.pt"), "w").close()
            if n["class_type"] == "JJLoadCond": assert os.path.exists(os.path.join(cdir, n["inputs"]["name"] + ".pt")), "앞 단계 조건 없음"
            if n["class_type"] == "JJLoadLatent": assert os.path.exists(os.path.join(cdir, n["inputs"]["name"] + ".lat.pt")), "앞 단계 잠재값 없음"
        return {"17": {"images": [{"filename": "x"}]}}
    def take(res, seg):
        p = os.path.join(seg["폴더"], "0001.png"); open(p, "w").close(); return [p]
    logf = os.path.join(tmp, "기록.txt")
    fr, segrec, st = run_batch(segs, o, logf, run=fake, cdir=cdir, free=lambda: True, to_input=lambda p: "jj/" + p.split(os.sep)[-1], take=take, pause=0)
    comp = [x for i, x in enumerate(seq) if i == 0 or seq[i - 1] != x]
    assert comp == ["TE", "V", "H", "L", "V", "H", "L", "V"], comp   # 한 단계 안에서 높은·낮은을 오가지 않음
    assert seq.count("TE") == 3 and fr and len(fr) == 3, (seq, fr)
    u = [r["쓴설정"] for r in segrec]
    assert u[0] == {"너비": 480, "높이": 832, "프레임": 25, "나눠풀기": True, "다시시도": 0}, u[0]
    assert u[1] == u[2] == {"너비": 352, "높이": 624, "프레임": 25, "나눠풀기": True, "다시시도": 2}, u[1:]   # 25칸은 「칸 줄이기」 칸이 같아 건너뛰고 해상도 3/4
    assert all(set(st[k]) >= {"작업", "단계초", "모델올림추정초"} for k in STAGES)
    assert os.path.exists(os.path.join(os.path.dirname(segs[0]["폴더"]), "중간", k1 + "_h.lat.pt"))   # 중간 파일 사본(지우지 않음)
    # 다시 돌리면 끝난 구간은 건너뛰고 아무 작업도 안 보냄
    seq.clear(); fr2, _, _ = run_batch(segs, o, logf, run=fake, cdir=cdir, free=lambda: True, to_input=lambda p: p, take=take, pause=0)
    assert fr2 and seq == [], seq
    return f"구간 3개 단계별 작업 {n_wf}개(높은 단계에 낮은 로더 0·낮은 단계에 높은 로더 0·끊긴 연결 0·단계 안 로더 동일), 이어 붙인 계산=옛 조립(구간 3개+나눠 풀기), 구간 1개=옛 조립 지문 일치, 실행 차례 {'→'.join(comp)}, 메모리 사다리·다시 돌리기 건너뜀"

if __name__ == "__main__":
    _rn = sys.argv[1] if len(sys.argv) > 1 else ""
    if _rn in ("점검", "자체검사"): sys.exit(0 if selfcheck() else 1)
    if not _rn: print("회차 이름이 필요함"); sys.exit(1)
    sys.exit(0 if main(_rn) else 1)
