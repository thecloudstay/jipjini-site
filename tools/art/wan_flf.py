# -*- coding: utf-8 -*-
r"""열쇠 그림을 차례로 이어 한 번에 찍은 듯한 영상 — 완 2.2 그림→영상 A14B(아파치 2.0), 첫 그림 + 끝 그림 사이 채우기.

2026-11-30. 컷 이어 붙이기가 아니라, 구간마다 「앞 열쇠 그림 → 다음 열쇠 그림」을 채워 하나로 잇는다(앞 구간 끝 그림 = 다음 구간 첫 그림).
작업 흐름은 그림 프로그램 공식 예제(video_wan2_2_14B_flf2v)의 4걸음 묶음 그대로:
  본체 둘(높은 잡음·낮은 잡음, GGUF 줄인 판) → 4걸음 학습 파일 → ModelSamplingSD3(이동 5) → KSamplerAdvanced 4걸음 중 0~2 / 2~끝, 안내 1, euler/simple
준비: {"작업":"영상모델받기"} (art_setup.py 영상모델)
주문 D:\art_train\주문\<회차>.json
  {"그림": [열쇠 그림 경로 …], "지시문": [구간별 영어 움직임 글 …] (구간 수 = 그림 수 - 1, 하나만 주면 모두 같은 글),
   "너비": 480, "높이": 832, "프레임": 49, "초당": 16, "씨앗": 20003, "빼는말": ""}
  그림이 1장이면 끝 그림 없이 그림→영상(WanImageToVideo) 한 구간.
결과 D:\art_train\결과\<회차>_평가용\영상\구간NN\0001.png … · 이은 영상 영상\<회차>.mp4 · 기록 영상\기록.json
  python wan_flf.py <회차>     python wan_flf.py 점검   (그림 프로그램 없이 조립·계획·주문 검증)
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
    for s in segs:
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
    print(json.dumps(wf, ensure_ascii=False, indent=1))
    print("영상 점검 통과 — 주문 검증 9가지, 구간 계획(여러 장·1장), 작업 흐름 2가지(첫·끝 / 첫만), 다시 시도 사다리, 이음매 빼기")
    return True

if __name__ == "__main__":
    _rn = sys.argv[1] if len(sys.argv) > 1 else ""
    if _rn == "점검": sys.exit(0 if selfcheck() else 1)
    if not _rn: print("회차 이름이 필요함"); sys.exit(1)
    sys.exit(0 if main(_rn) else 1)
