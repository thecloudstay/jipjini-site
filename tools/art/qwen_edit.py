# -*- coding: utf-8 -*-
r"""큐원 그림 2.1 — 기준 그림 한 장을 놓고 「자세·표정만 바꿔」 그리기(같은 인물 유지). ★ 평가용

2026-11-30 대표 「그냥 적용해 2.1」.
이용 허가 주의: Qwen-Image-2.1 은 큐원 연구 허가(연구·평가 목적만). 판매·광고 등 상업 쓰임은 알리바바에 따로 상업 허가를 받아야 함.
→ 결과는 D:\art_train\결과\<회차>_평가용\ 에만 두고, 상업 결과물 파이프라인(painter.py)과 섞지 않는다.
   상업 쓰임이 필요하면 같은 방식을 아파치 2.0 인 큐원 그림 고치기 2511 로 돌리거나 상업 허가를 받는다.
애니 일관성 학습 파일(WarmBloodAban/Qwen-Image-2.1-LoRAs, 아파치 2.0)을 겹쳐 씀.

  python qwen_edit.py [회차]      → 기준 그림(규격서\인물\sae_기준.png) × 4.5등신 뼈대 자세들
"""
import json, math, os, re, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy

ART = r"D:\art_train"
DIFF = "qwen_image_2.1_int8_convrot.safetensors"; TE = "qwen3vl_8b_int8_convrot.safetensors"; VAE = "qwen_image_2.1_vae_bf16.safetensors"
LORA = "qwen21_anime_consistency_comfy.safetensors"

def wf_edit(ref, pose, prompt, seed, lora=1.0, steps=25, res=1024):
    wf = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": DIFF, "weight_dtype": "default"}},
          "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": TE, "type": "qwen_image", "device": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}},
          "7": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["6", 0], "negative": ["6", 1], "latent_image": ["6", 2],
                "seed": seed, "steps": steps, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
          "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
          "9": {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "jj/qwen21"}}}
    enc = {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, "negative_prompt": "", "resolution": res, "images.image_1": ["4", 0]}
    if pose:
        wf["5"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(pose)}}; enc["images.image_2"] = ["5", 0]
    wf["6"] = {"class_type": "TextEncodeQwenImage21", "inputs": enc}
    if lora and os.path.exists(os.path.join(comfy.COMFY, "models", "loras", LORA)):
        wf["10"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": LORA, "strength_model": lora}}
        wf["7"]["inputs"]["model"] = ["10", 0]
    return wf

# ── 캔버스 크기(2026-11-30 4:3 시험 전 점검) ─────────────────────────────────────────────
# 원인: 「100만 화소로 다시 맞추기」(ImageScaleToTotalPixels, 화소 단위 반올림)는 1152×864(99.5만 화소)를 1182×887 로 바꾸고,
# 이어지는 VAE 가 8 배수로 잘라 1176×880 이 됨 — 4:3 도, 32 배수도 아님. 2.1 읽기 노드(TextEncodeQwenImage21)도 읽기크기 1024 면
# 첫째 그림을 1184×896 으로 바꿈(ComfyUI comfy_extras/nodes_qwen.py: round(sqrt(res²·비율)/32)*32). 읽기크기 0 이면 제 크기(32 배수 반올림).
# → 그림 크기를 파이썬에서 먼저 정해, 이미 32 배수이고 약 100만 화소(0.75~1.25)면 그대로 두고, 아니면 32 배수로 정확히 맞춘다.
def fit_1mp(w, h, mp=1.0):
    """(가로, 세로) → 캔버스로 쓸 (가로, 세로). 32 배수이고 화소 수가 mp 의 0.75~1.25 배면 그대로."""
    if w % 32 == 0 and h % 32 == 0 and 0.75 <= (w * h) / (mp * 1024 * 1024) <= 1.25: return w, h
    k = math.sqrt(mp * 1024 * 1024 / (w * h))
    return max(32, round(w * k / 32) * 32), max(32, round(h * k / 32) * 32)

def node21_size(w, h, res):
    """2.1 읽기 노드가 그림 한 장을 바꾸는 크기(ComfyUI 원본 계산을 그대로 옮김). 첫째 그림의 이 크기가 곧 그릴 캔버스."""
    if res > 0:
        r = w / h; w2, h2 = round(math.sqrt(res * res * r) / 32) * 32, round(math.sqrt(res * res / r) / 32) * 32
    else: w2, h2 = round(w / 32) * 32, round(h / 32) * 32
    return max(32, w2), max(32, h2)

def _img_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im: return im.size
    except Exception: return None

def _scale_node(wf, src_path, node="14", inp=("4", 0)):
    """그림 맞추기 노드를 넣고 이어 쓸 출력 자리를 돌려줌. 크기를 못 읽으면 옛 방식(100만 화소 노드)."""
    sz = _img_size(src_path)
    if sz:
        tw, th = fit_1mp(*sz)
        if (tw, th) == tuple(sz): return list(inp)   # 그대로 캔버스(맞추기 노드 없음)
        wf[node] = {"class_type": "ImageScale", "inputs": {"image": list(inp), "upscale_method": "lanczos", "width": tw, "height": th, "crop": "disabled"}}
        return [node, 0]
    if comfy.has_node("ImageScaleToTotalPixels") is False: return list(inp)
    wf[node] = {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": list(inp), "upscale_method": "lanczos", "megapixels": 1.0}}
    return [node, 0]

def wf_edit2511(ref, pose, prompt, seed, diff, fast=True, res=1024, extra=()):
    """큐원 그림 고치기 2511(아파치 2.0, 상업 가능). 기준 그림(1번)과 뼈대(2번)를 함께 넣고 글로 바꿀 것을 말한다."""
    LT = "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors"
    fast = fast and os.path.exists(os.path.join(comfy.COMFY, "models", "loras", LT))
    wf = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": diff, "weight_dtype": "default"}},
          "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image", "device": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}}}
    s = _scale_node(wf, ref)
    wf["15"] = {"class_type": "VAEEncode", "inputs": {"pixels": s, "vae": ["3", 0]}}
    img = {"image1": s}
    if pose:
        wf["5"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(pose)}}; img["image2"] = ["5", 0]
    wf["6"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": dict(img, clip=["2", 0], vae=["3", 0], prompt=prompt)}
    wf["16"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": dict(img, clip=["2", 0], vae=["3", 0], prompt="")}
    pos, neg, model = ["6", 0], ["16", 0], ["1", 0]
    if comfy.has_node("FluxKontextMultiReferenceLatentMethod"):   # 2511 권장: 참고 그림들을 시간 0 기준으로 묶음
        wf["17"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": pos, "reference_latents_method": "index_timestep_zero"}}
        wf["18"] = {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": neg, "reference_latents_method": "index_timestep_zero"}}
        pos, neg = ["17", 0], ["18", 0]
    if fast:
        wf["10"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model, "lora_name": LT, "strength_model": 1.0}}; model = ["10", 0]
    for i, (ln, lw) in enumerate(extra):   # 각도·자세 학습 파일 겹치기
        wf[str(30 + i)] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model, "lora_name": ln.replace("/", os.sep), "strength_model": lw}}; model = [str(30 + i), 0]
    if comfy.has_node("ModelSamplingAuraFlow"):
        wf["11"] = {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": model, "shift": 3.1}}; model = ["11", 0]
    if comfy.has_node("CFGNorm"):
        wf["12"] = {"class_type": "CFGNorm", "inputs": {"model": model, "strength": 1.0}}; model = ["12", 0]
    wf["7"] = {"class_type": "KSampler", "inputs": {"model": model, "positive": pos, "negative": neg, "latent_image": ["15", 0], "seed": seed,
               "steps": 4 if fast else 30, "cfg": 1.0 if fast else 4.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}}
    wf["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}}
    wf["9"] = {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "jj/qwen2511"}}
    return wf

def main2511(rn):
    """상업 가능 경로 — 결과는 보통 회차 폴더(결과\\<회차>\\완성)에 둔다."""
    import art_setup
    if not os.path.exists(art_setup.Q25DONE):
        if not art_setup.step_qwen2511(): return
    diff = open(art_setup.Q25DONE, encoding="utf-8").read().strip()
    if not comfy.start(): return
    ref = os.path.join(ART, "규격서", "인물", "sae_기준.png")
    out = os.path.join(ART, "결과", rn, "완성"); os.makedirs(out, exist_ok=True)
    K = KEEP.replace("<image1>", "image 1")
    for name, pose, what in TESTS:
        for tag, fast in (("4걸음", True), ("30걸음", False)) if name in ("화남", "달리기") else (("4걸음", True),):
            dst = os.path.join(out, f"{rn}-새댁-{name}-{tag}.png")
            if os.path.exists(dst): continue
            pp = os.path.join(ART, pose); has = os.path.exists(pp)
            prompt = f"{what}, matching the stick-figure pose in image 2. Do not draw the stick figure. {K}" if has else f"{what}. {K}"
            t = time.time()
            try:
                res = comfy.run(wf_edit2511(ref, pp if has else None, prompt, 20003, diff, fast), timeout=3600)
                imgs = [x for n in res.values() for x in (n.get("images") or [])]
                if not imgs: print("  결과 없음", name); continue
                shutil.move(comfy.out_path(imgs[0]), dst)
                json.dump({"지시어": prompt, "뼈대": pose, "본체": diff, "걸음": 4 if fast else 30, "걸린초": round(time.time() - t, 1), "허가": "Apache 2.0 — 상업 가능"},
                          open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print(f"  {name}-{tag} {time.time() - t:.0f}초", flush=True)
            except Exception as e: print("  실패", name, str(e)[:400], flush=True)
    try: extra2511(rn, diff, ref, out)
    except Exception as e: print("  각도·자세 시험 실패", str(e)[:300], flush=True)

FIX_SAY = ("Redraw the girl in image 2 so that she is exactly the character from image 1: same face, same hairstyle and hair color, same sweater, "
           "same pants, same slippers, same body proportions and the same art style and line weight as image 1. "
           "Keep the pose, gesture, facial expression, props and composition of image 2. Plain white background.")
FIX_SRC = [("화남", r"결과\판25_연한그림체\완성\판25-화남-기본.png"), ("달리기", r"결과\판16_감정상황\완성\판16-새댁-달리기.png"),
           ("짐들기", r"결과\판16_감정상황\완성\판16-새댁-짐들기.png"), ("우산", r"결과\판16_감정상황\완성\판16-새댁-비.png"),
           ("놀람", r"결과\판16_감정상황\완성\판16-새댁-놀람.png"), ("앉아차", r"결과\판20_원인가르기\완성\판23-앉아차-끔.png")]

def main_fix(rn):
    """2026-11-30 대표 「큐원이 검수만 하게 하면 어때?」 — 우리 모델이 그린 컷을 2511이 기준 그림대로 고쳐 그리는 마무리 단계 시험.
    자세·구도·소품은 우리 그림(2번)을 따르고 인물 생김새·그림체는 기준 그림(1번)을 따르게 한다."""
    import art_setup
    if not os.path.exists(art_setup.Q25DONE):
        if not art_setup.step_qwen2511(): return
    diff = open(art_setup.Q25DONE, encoding="utf-8").read().strip()
    if not comfy.start(): return
    ref = os.path.join(ART, "규격서", "인물", "sae_기준.png")
    out = os.path.join(ART, "결과", rn, "완성"); os.makedirs(out, exist_ok=True)
    for name, src in FIX_SRC:
        sp = os.path.join(ART, src); dst = os.path.join(out, f"{rn}-새댁-{name}-고침.png")
        if not os.path.exists(sp) or os.path.exists(dst): continue
        shutil.copyfile(sp, os.path.join(out, f"{rn}-새댁-{name}-원본.png"))
        t = time.time()
        try:
            res = comfy.run(wf_edit2511(ref, sp, FIX_SAY, 20003, diff, True), timeout=3600)
            imgs = [x for n in res.values() for x in (n.get("images") or [])]
            if not imgs: print("  결과 없음", name); continue
            shutil.move(comfy.out_path(imgs[0]), dst)
            json.dump({"지시어": FIX_SAY, "원본": src, "걸린초": round(time.time() - t, 1), "허가": "Apache 2.0 — 상업 가능"}, open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"  {name}-고침 {time.time() - t:.0f}초", flush=True)
        except Exception as e: print("  실패", name, str(e)[:400], flush=True)

ANGLES = [("오른쪽옆", "right side view"), ("뒤", "back view"), ("왼쪽앞", "front-left quarter view"), ("오른쪽뒤", "back-right quarter view")]
POSE_SAY = ("Make the person in image 1 do the exact same pose of the person in image 2. "
            "Changing the style and background of the image of the person in image 1 is undesirable, so don't do it.")

def extra2511(rn, diff, ref, out):
    """각도 바꾸기 4장 + 자세 옮기기 4장. 허가 꼬리표가 상업 가능(apache-2.0·mit)이 아니면 결과를 평가용 폴더로 보낸다."""
    import art_setup
    rec = art_setup.step_qwen2511_extra()
    def where(kind):
        ok = any(x in ("apache-2.0", "mit") for x in rec[kind]["허가"])
        d = out if ok else os.path.join(ART, "결과", rn + "_평가용", "완성"); os.makedirs(d, exist_ok=True); return d, ok
    jobs = []
    if rec["각도"]["파일"]:
        d, ok = where("각도")
        for name, az in ANGLES:
            jobs.append((os.path.join(d, f"{rn}-새댁-각도-{name}.png"), None, f"<sks> {az} eye-level shot medium shot", [(rec["각도"]["파일"][0], 1.0)], ok, rec["각도"]["허가"]))
    if rec["자세"]["파일"]:
        d, ok = where("자세")
        for name, pose in (("화남", "자세/화남_45.png"), ("달리기", "자세/달리기_45.png"), ("놀람", "자세/놀람_45.png"), ("앉기", "자세/차마시기_45.png")):
            jobs.append((os.path.join(d, f"{rn}-새댁-자세옮김-{name}.png"), os.path.join(ART, pose), POSE_SAY, [(f, 0.7) for f in rec["자세"]["파일"][:2]], ok, rec["자세"]["허가"]))
    for dst, pose, prompt, ex, ok, lic in jobs:
        if os.path.exists(dst): continue
        t = time.time()
        try:
            res = comfy.run(wf_edit2511(ref, pose if (pose and os.path.exists(pose)) else None, prompt, 20003, diff, True, extra=ex), timeout=3600)
            imgs = [x for n in res.values() for x in (n.get("images") or [])]
            if not imgs: print("  결과 없음", dst); continue
            shutil.move(comfy.out_path(imgs[0]), dst)
            json.dump({"지시어": prompt, "덧붙임": ex, "덧붙임허가": lic, "상업가능": ok, "걸린초": round(time.time() - t, 1)}, open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"  {os.path.basename(dst)} {time.time() - t:.0f}초", flush=True)
        except Exception as e: print("  실패", os.path.basename(dst), str(e)[:400], flush=True)

KEEP = ("Keep the character from <image1> exactly the same: same face, same bob haircut and brown hair, same thick black eyebrows, "
        "same cream cable-knit sweater, same mint green pants, same pink slippers, same proportions (4.5 heads tall), "
        "same 1990s cel-animation art style with thick black outlines and flat colors, light single-tone shading, plain white background, full body.")
TESTS = [  # (이름, 뼈대, 바꿀 것)
    ("화남", "자세/화남_45.png", "Make her angry: furrowed brows, clenched fists, leaning forward, stomping"),
    ("놀람", "자세/놀람_45.png", "Make her surprised: wide eyes, open mouth, both hands raised, leaning back"),
    ("당황", "자세/당황_45.png", "Make her embarrassed: blushing, both hands on her cheeks, knees together"),
    ("기쁨", "자세/기쁨_45.png", "Make her happy: big smile, one hand making a V sign near her face, other hand on hip"),
    ("슬픔", "자세/슬픔_45.png", "Make her sad: crying, hands covering her eyes, shoulders slumped, head down"),
    ("달리기", "자세/달리기_45.png", "Make her run to the right seen from the side, determined face, mouth open, panting"),
    ("앉아차", "자세/차마시기_45.png", "Make her sit on a wooden chair holding a teacup with both hands, gentle smile"),
    ("옆걷기", "자세/옆걷기_45.png", "Make her walk to the right seen from the side, relaxed face"),
]

# ── 몰아서 처리(2026-11-30 대표 「당장 끊고 다시해」) ─────────────────────────────────────────────
# 글 읽는 모델과 본체를 장마다 번갈아 올리지 않게, ① 읽기를 전부 먼저 끝내 파일로 두고 ② 본체만 올린 채 전부 그린다.
KEEP2 = ("Keep the character from image 1 exactly the same: same face, same hairstyle and hair color, same sweater, same pants, same slippers, "
         "same body proportions, and the same art style, line weight and coloring as image 1. Plain white background, full body.")
TE25 = "qwen_2.5_vl_7b_fp8_scaled.safetensors"

def _key(*parts):
    import hashlib
    h = hashlib.sha1()
    for x in parts:
        if x and os.path.exists(str(x)): x = f"{x}|{os.path.getsize(x)}|{int(os.path.getmtime(x))}"
        h.update(str(x).encode("utf-8")); h.update(b"\0")
    return "c" + h.hexdigest()[:20]

def _cond_dir(): return os.path.join(comfy.COMFY, "output", "jj_cond")

def wf_read(ref, pose, prompt, key, te=TE25):
    """읽기만: 글 읽는 모델 + 기준 그림(+둘째 그림) → 읽은 결과를 파일로."""
    wf = {"2": {"class_type": "CLIPLoader", "inputs": {"clip_name": te, "type": "qwen_image", "device": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}}}
    img = {"image1": _scale_node(wf, ref)}   # 그리기(wf_draw)와 같은 계산 → 읽은 결과와 캔버스 크기가 늘 같음
    if pose:
        wf["5"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(pose)}}; img["image2"] = ["5", 0]
    wf["6"] = {"class_type": "TextEncodeQwenImageEditPlus", "inputs": dict(img, clip=["2", 0], vae=["3", 0], prompt=prompt)}
    wf["20"] = {"class_type": "JJSaveCond", "inputs": {"conditioning": ["6", 0], "name": key}}
    return wf

def wf_draw(ref, key, seed, diff, extra=()):
    """그리기만: 본체 + 4걸음 학습 파일 + 읽어 둔 결과. 글 읽는 모델은 올리지 않는다(4걸음은 빼는 말을 안 씀)."""
    LT = "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors"
    wf = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": diff, "weight_dtype": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}},
          "21": {"class_type": "JJLoadCond", "inputs": {"name": key}},
          "17": {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["21", 0], "reference_latents_method": "index_timestep_zero"}},
          "10": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": LT, "strength_model": 1.0}}}
    wf["15"] = {"class_type": "VAEEncode", "inputs": {"pixels": _scale_node(wf, ref), "vae": ["3", 0]}}
    model = ["10", 0]
    for i, (ln, lw) in enumerate(extra):
        wf[str(30 + i)] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model, "lora_name": ln.replace("/", os.sep), "strength_model": lw}}; model = [str(30 + i), 0]
    wf["11"] = {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": model, "shift": 3.1}}
    wf["12"] = {"class_type": "CFGNorm", "inputs": {"model": ["11", 0], "strength": 1.0}}
    wf["7"] = {"class_type": "KSampler", "inputs": {"model": ["12", 0], "positive": ["17", 0], "negative": ["17", 0], "latent_image": ["15", 0], "seed": seed,
               "steps": 4, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}}
    wf["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}}
    wf["9"] = {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "jj/qwen2511"}}
    return wf

def _put_node():
    """읽은 결과 보관 노드를 그림 프로그램에 넣는다(바뀌었으면 껐다 켬). 켜져 있던 옛 작업은 멈추고 비운다."""
    import painter
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jj_cond_node.py"); dst = os.path.join(comfy.COMFY, "custom_nodes", "jj_cond_node.py")
    if not os.path.exists(dst) or open(src, "rb").read() != open(dst, "rb").read():
        shutil.copyfile(src, dst); painter.restart_comfy(); time.sleep(5); print("  읽은 결과 보관 노드를 넣고 그림 프로그램을 다시 켬", flush=True)
    elif comfy.alive():
        for path, data in (("/interrupt", {}), ("/queue", {"clear": True})):
            try: comfy._req(path, data)
            except Exception: pass

def run_batch(jobs, diff, te=TE25):
    """jobs: [{이름, dst, ref, pose(없으면 None), prompt, extra, 기록}] → 읽기 전부 → 그리기 전부. 시간은 읽기·그리기로 나눠 적는다."""
    t0 = time.time(); n_read = 0
    for j in jobs:
        j["key"] = _key(j["prompt"], j["ref"], j.get("pose"), te)
        if os.path.exists(j["dst"]): continue
        if os.path.exists(os.path.join(_cond_dir(), j["key"] + ".pt")): j["읽기초"] = 0.0; continue   # 같은 지시문·같은 그림은 다시 안 읽음
        t = time.time()
        try: comfy.run(wf_read(j["ref"], j.get("pose"), j["prompt"], j["key"], te), timeout=3600); n_read += 1
        except Exception as e: print("  읽기 실패", j["이름"], str(e)[:400], flush=True); j["실패"] = True; continue
        j["읽기초"] = round(time.time() - t, 1); print(f"  읽기 {j['이름']} {j['읽기초']:.0f}초", flush=True)
    print(f"  ── 읽기 끝: 새로 읽은 것 {n_read}개, {time.time() - t0:.0f}초", flush=True)
    t1 = time.time(); n = 0
    for j in jobs:
        if os.path.exists(j["dst"]) or j.get("실패"): continue
        t = time.time()
        try:
            res = comfy.run(wf_draw(j["ref"], j["key"], 20003, diff, j.get("extra") or ()), timeout=3600)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs: print("  결과 없음", j["이름"]); continue
            shutil.move(comfy.out_path(imgs[0]), j["dst"]); n += 1
            rec = dict(j.get("기록") or {}, 지시어=j["prompt"], 본체=diff, 글읽는모델=te, 걸음=4, 읽기초=j.get("읽기초"), 그리기초=round(time.time() - t, 1), 방식="몰아서")
            json.dump(rec, open(j["dst"][:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"  그리기 {j['이름']} {time.time() - t:.0f}초", flush=True)
        except Exception as e: print("  그리기 실패", j["이름"], str(e)[:400], flush=True)
    print(f"  ── 그리기 끝: {n}장, {time.time() - t1:.0f}초 / 전체 {time.time() - t0:.0f}초", flush=True)

def main_batch(rn):
    """판27: 판22(감정·자세 8장)와 판26(우리 그림 고치기 6장)을 몰아서 처리로 다시. 지시문은 새 기준 그림(판20-2)을 그대로 따르게 고침."""
    import art_setup
    if not os.path.exists(art_setup.Q25DONE):
        if not art_setup.step_qwen2511(): return
    diff = open(art_setup.Q25DONE, encoding="utf-8").read().strip()
    _put_node()
    if not comfy.start(): return
    ref = os.path.join(ART, "규격서", "인물", "sae_기준.png")
    out = os.path.join(ART, "결과", rn, "완성"); os.makedirs(out, exist_ok=True)
    lic = {"허가": "Apache 2.0 — 상업 가능"}
    jobs = []
    for name, pose, what in TESTS:
        pp = os.path.join(ART, pose); has = os.path.exists(pp)
        prompt = f"{what}, matching the stick-figure pose in image 2. Do not draw the stick figure. {KEEP2}" if has else f"{what}. {KEEP2}"
        jobs.append({"이름": name, "dst": os.path.join(out, f"{rn}-새댁-{name}.png"), "ref": ref, "pose": pp if has else None, "prompt": prompt, "기록": dict(lic, 뼈대=pose)})
    for name, src in FIX_SRC:
        sp = os.path.join(ART, src)
        if not os.path.exists(sp): continue
        shutil.copyfile(sp, os.path.join(out, f"{rn}-새댁-{name}-원본.png"))
        jobs.append({"이름": name + "-고침", "dst": os.path.join(out, f"{rn}-새댁-{name}-고침.png"), "ref": ref, "pose": sp, "prompt": FIX_SAY, "기록": dict(lic, 원본=src)})
    run_batch(jobs, diff)


# ── 2.1 몰아서 처리(2026-11-30 대표 「2.1을 기본으로」 「2511은 아예 배제」) ─ 결과는 평가용 폴더 ─────────────
KEEP21 = ("Keep the character from <image1> exactly the same: same face, same hairstyle and hair color, same sweater, same pants, same slippers, "
          "same body proportions, and the same art style, line weight and coloring as <image1>. Plain white background, full body.")
FIX21 = ("Redraw the girl in <image2> so that she is exactly the character from <image1>: same face, same hairstyle and hair color, same sweater, "
         "same pants, same slippers, same body proportions and the same art style and line weight as <image1>. "
         "Keep the pose, gesture, facial expression, props and composition of <image2>. Plain white background.")

def wf_read21(ref, pose, prompt, key, res=1024, te=None, layout=None, extra=()):
    wf = {"2": {"class_type": "CLIPLoader", "inputs": {"clip_name": te or TE, "type": "qwen_image", "device": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}}}
    enc = {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, "negative_prompt": "", "resolution": res, "images.image_1": ["4", 0]}
    if pose:
        wf["5"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(pose)}}; enc["images.image_2"] = ["5", 0]
    if layout:   # scene3d.py 배치 안내 그림(입체 배치 → 2D 씌우기)
        wf["7"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(layout)}}; enc[f"images.image_{3 if pose else 2}"] = ["7", 0]
    n = 1 + bool(pose) + bool(layout)
    for i, x in enumerate(extra or ()):   # 덧붙임 참고 그림(배경판 참고 방식 B: <image4>). 읽기 노드는 16장까지 받음(nodes_qwen.py Autogrow image_1~16)
        wf[str(40 + i)] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(x)}}; enc[f"images.image_{n + 1 + i}"] = [str(40 + i), 0]
    if comfy.has_node("JJTextEncodeQwenImage21Once"):   # 부정 쪽 읽기를 건너뛰어 읽기 시간 절반(2026-12-02 감독)
        enc = {("image_" + k.split("image_")[1] if k.startswith("images.image_") else k): v for k, v in enc.items() if k != "negative_prompt"}
        wf["6"] = {"class_type": "JJTextEncodeQwenImage21Once", "inputs": enc}
    else:
        wf["6"] = {"class_type": "TextEncodeQwenImage21", "inputs": enc}
    wf["20"] = {"class_type": "JJSaveCond", "inputs": {"conditioning": ["6", 0], "name": key}}
    wf["22"] = {"class_type": "JJSaveLatent", "inputs": {"latent": ["6", 2], "name": key}}
    return wf

def wf_draw21(key, seed, lora=1.0, steps=25, fast=None, shift=None, fast_w=1.0, fast_steps=4):
    """fast: 4걸음 학습 파일 이름(있으면 걸음 4, 안내 세기 1). shift: 숫자를 주면 잡음 일정표를 그 값으로(1.0 = 곧은 일정 1.0·0.75·0.5·0.25)."""
    wf = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": DIFF, "weight_dtype": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
          "21": {"class_type": "JJLoadCond", "inputs": {"name": key}},
          "23": {"class_type": "JJLoadLatent", "inputs": {"name": key}}}
    model = ["1", 0]
    if lora and os.path.exists(os.path.join(comfy.COMFY, "models", "loras", LORA)):
        wf["10"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model, "lora_name": LORA, "strength_model": lora}}; model = ["10", 0]
    if fast:
        wf["11"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": model, "lora_name": fast, "strength_model": fast_w}}; model = ["11", 0]
    if shift is not None and comfy.has_node("ModelSamplingAuraFlow"):
        wf["12"] = {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": model, "shift": shift}}; model = ["12", 0]
    wf["7"] = {"class_type": "KSampler", "inputs": {"model": model, "positive": ["21", 0], "negative": ["21", 0], "latent_image": ["23", 0],
               "seed": seed, "steps": fast_steps if fast else steps, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}}
    wf["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}}
    wf["9"] = {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": "jj/qwen21"}}
    return wf

def main_steps21(rn):
    """판31: 걸음 수 비교(2026-11-30 대표 「6걸음 8걸음 12걸음 등 조절 가능하냐」). 화남·놀람 두 장을 같은 읽은 결과로,
    4걸음 학습 파일 온전히(4·6·8) / 절반 세기(8·12) / 없이(12·16) 로 그려 시간과 화질을 본다. 25걸음은 판30 것을 쓴다."""
    import art_setup
    ex = art_setup.step_qwen21_fast(); fast = ex.get("4걸음")
    _put_node()
    if not comfy.start(): return
    ref = os.path.join(ART, "규격서", "인물", "sae_기준.png")
    out = os.path.join(ART, "결과", rn + "_평가용", "완성"); os.makedirs(out, exist_ok=True)
    var = [("없이-12걸음", {"steps": 12}), ("없이-16걸음", {"steps": 16})]
    if fast:
        var += [(f"온전히-{n}걸음", {"fast": fast, "fast_steps": n}) for n in (4, 6, 8)]
        var += [(f"절반-{n}걸음", {"fast": fast, "fast_w": 0.5, "fast_steps": n}) for n in (8, 12)]
    t0 = time.time()
    for name, pose, what in TESTS:
        if name not in ("화남", "놀람"): continue
        pp = os.path.join(ART, pose); has = os.path.exists(pp)
        prompt = f"{what}, matching the stick-figure pose in <image2>. Do not draw the stick figure. {KEEP21}" if has else f"{what}. {KEEP21}"
        key = _key(prompt, ref, pp if has else None, TE, "21")
        if not (os.path.exists(os.path.join(_cond_dir(), key + ".pt")) and os.path.exists(os.path.join(_cond_dir(), key + ".lat.pt"))):
            comfy.run(wf_read21(ref, pp if has else None, prompt, key), timeout=3600); comfy.free()
        for tag, opt in var:
            dst = os.path.join(out, f"{rn}-새댁-{name}-{tag}.png")
            if os.path.exists(dst): continue
            t = time.time()
            try:
                res = comfy.run(wf_draw21(key, 20003, **opt), timeout=3600)
                imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
                if not imgs: print("  결과 없음", name, tag); continue
                shutil.move(comfy.out_path(imgs[0]), dst)
                json.dump({"허가": "Qwen Research License — 평가용", "방식": tag, "그리기초": round(time.time() - t, 1)}, open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print(f"  그리기 {name} [{tag}] {time.time() - t:.0f}초", flush=True)
            except Exception as e:
                print("  그리기 실패", name, tag, str(e)[:400], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
    print(f"  ── 끝 {time.time() - t0:.0f}초", flush=True)

def main_speed21(rn):
    """판30: 속도 손잡이 비교(메모리 40GB 뒤). 같은 지시문 8개로 ① 25걸음(읽은 결과 재사용 — 메모리 추가 전 123초/70초와 비교) ② 4걸음 학습 파일
    ③ 4걸음 + 곧은 일정(2장) ④ 가벼운 글 읽는 모델로 다시 읽고 4걸음(3장). 결과는 평가용 폴더."""
    import art_setup
    ex = art_setup.step_qwen21_fast()
    _put_node()
    if not comfy.start(): return
    ref = os.path.join(ART, "규격서", "인물", "sae_기준.png")
    out = os.path.join(ART, "결과", rn + "_평가용", "완성"); os.makedirs(out, exist_ok=True)
    base = []
    for name, pose, what in TESTS:
        pp = os.path.join(ART, pose); has = os.path.exists(pp)
        prompt = f"{what}, matching the stick-figure pose in <image2>. Do not draw the stick figure. {KEEP21}" if has else f"{what}. {KEEP21}"
        base.append({"이름": name, "ref": ref, "pose": pp if has else None, "prompt": prompt})
    def read(j, te):
        key = _key(j["prompt"], j["ref"], j.get("pose"), te, "21")
        if os.path.exists(os.path.join(_cond_dir(), key + ".pt")) and os.path.exists(os.path.join(_cond_dir(), key + ".lat.pt")): return key, 0.0
        t = time.time(); comfy.run(wf_read21(j["ref"], j.get("pose"), j["prompt"], key, te=te), timeout=3600); return key, round(time.time() - t, 1)
    plan = []   # (꼬리표, 그림 정보, 글 읽는 모델, 그리기 설정)
    if ex.get("가벼운읽기"):
        for j in base:
            if j["이름"] in ("화남", "놀람", "앉아차"): plan.append(("가벼운읽기-4걸음", j, ex["가벼운읽기"], {"fast": ex.get("4걸음")}))
    for j in base: plan.append(("25걸음", j, TE, {}))
    if ex.get("4걸음"):
        for j in base: plan.append(("4걸음", j, TE, {"fast": ex["4걸음"]}))
        for j in base:
            if j["이름"] in ("화남", "달리기"): plan.append(("4걸음곧은", j, TE, {"fast": ex["4걸음"], "shift": 1.0}))
    plan.sort(key=lambda x: 0 if x[2] != TE else 1)   # 글 읽는 모델별로 묶어 읽기(가벼운 것 먼저)
    t0 = time.time(); todo = []
    for tag, j, te, opt in plan:
        dst = os.path.join(out, f"{rn}-새댁-{j['이름']}-{tag}.png")
        if os.path.exists(dst): continue
        try: key, sec = read(j, te)
        except Exception as e:
            print("  읽기 실패", j["이름"], tag, str(e)[:400], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
            if not comfy.wait_alive(120):
                import painter; painter.restart_comfy(); time.sleep(5); comfy.start()
            continue
        if sec: print(f"  읽기 {j['이름']} [{os.path.basename(te)[:22]}] {sec:.0f}초", flush=True)
        todo.append((tag, j, te, opt, dst, key, sec))
    comfy.free(); t1 = time.time(); print(f"  ── 읽기 끝 {t1 - t0:.0f}초", flush=True)
    order = {"25걸음": 0, "4걸음": 1, "4걸음곧은": 2, "가벼운읽기-4걸음": 3}
    for tag, j, te, opt, dst, key, sec in sorted(todo, key=lambda x: order.get(x[0], 9)):
        t = time.time()
        try:
            res = comfy.run(wf_draw21(key, 20003, **opt), timeout=3600)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs: print("  결과 없음", j["이름"], tag); continue
            shutil.move(comfy.out_path(imgs[0]), dst)
            json.dump({"허가": "Qwen Research License — 평가용", "덧붙임허가": ex.get("허가"), "지시어": j["prompt"], "방식": tag, "글읽는모델": te, "읽기초": sec, "그리기초": round(time.time() - t, 1)},
                      open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"  그리기 {j['이름']} [{tag}] {time.time() - t:.0f}초", flush=True)
        except Exception as e:
            print("  그리기 실패", j["이름"], tag, str(e)[:400], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
            if not comfy.wait_alive(120):
                import painter; painter.restart_comfy(); time.sleep(5); comfy.start()
    print(f"  ── 그리기 끝 {time.time() - t1:.0f}초 / 전체 {time.time() - t0:.0f}초", flush=True)

def main_batch21(rn):
    """판28: 2.1 로 감정·자세 8장 + 우리 그림 고치기 6장. 읽기 전부 → 그리기 전부. 시간은 읽기·그리기로 나눠 적는다."""
    _put_node()
    if not comfy.start(): return
    ref = os.path.join(ART, "규격서", "인물", "sae_기준.png")
    out = os.path.join(ART, "결과", rn + "_평가용", "완성"); os.makedirs(out, exist_ok=True)
    lic = {"허가": "Qwen Research License — 평가용"}
    jobs = []
    for name, pose, what in TESTS:
        pp = os.path.join(ART, pose); has = os.path.exists(pp)
        prompt = f"{what}, matching the stick-figure pose in <image2>. Do not draw the stick figure. {KEEP21}" if has else f"{what}. {KEEP21}"
        jobs.append({"이름": name, "dst": os.path.join(out, f"{rn}-새댁-{name}.png"), "ref": ref, "pose": pp if has else None, "prompt": prompt, "기록": dict(lic, 뼈대=pose)})
    for name, src in FIX_SRC:
        sp = os.path.join(ART, src)
        if not os.path.exists(sp): continue
        shutil.copyfile(sp, os.path.join(out, f"{rn}-새댁-{name}-원본.png"))
        jobs.append({"이름": name + "-고침", "dst": os.path.join(out, f"{rn}-새댁-{name}-고침.png"), "ref": ref, "pose": sp, "prompt": FIX21, "기록": dict(lic, 원본=src)})
    t0 = time.time(); n_read = 0
    for j in jobs:
        j["key"] = _key(j["prompt"], j["ref"], j.get("pose"), TE, "21")
        if os.path.exists(j["dst"]): continue
        if os.path.exists(os.path.join(_cond_dir(), j["key"] + ".pt")) and os.path.exists(os.path.join(_cond_dir(), j["key"] + ".lat.pt")): j["읽기초"] = 0.0; continue
        t = time.time()
        try: comfy.run(wf_read21(j["ref"], j.get("pose"), j["prompt"], j["key"]), timeout=3600); n_read += 1
        except Exception as e:
            print("  읽기 실패", j["이름"], str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True); j["실패"] = True
            if not comfy.wait_alive(120):   # 굳었으면 껐다 켜고 다음으로
                import painter; painter.restart_comfy(); time.sleep(5); comfy.start()
            continue
        j["읽기초"] = round(time.time() - t, 1); print(f"  읽기 {j['이름']} {j['읽기초']:.0f}초", flush=True)
    comfy.free()   # 글 읽는 모델을 내리고 본체 자리를 비움
    t1 = time.time(); print(f"  ── 읽기 끝: 새로 읽은 것 {n_read}개, {t1 - t0:.0f}초", flush=True); n = 0
    for j in jobs:
        if os.path.exists(j["dst"]) or j.get("실패"): continue
        t = time.time()
        try:
            res = comfy.run(wf_draw21(j["key"], 20003), timeout=3600)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs: print("  결과 없음", j["이름"]); continue
            shutil.move(comfy.out_path(imgs[0]), j["dst"]); n += 1
            json.dump(dict(j["기록"], 지시어=j["prompt"], 본체=DIFF, 글읽는모델=TE, 걸음=25, 읽기초=j.get("읽기초"), 그리기초=round(time.time() - t, 1), 방식="몰아서"),
                      open(j["dst"][:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"  그리기 {j['이름']} {time.time() - t:.0f}초", flush=True)
        except Exception as e:
            print("  그리기 실패", j["이름"], str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
            if not comfy.wait_alive(120):
                import painter; painter.restart_comfy(); time.sleep(5); comfy.start()
    print(f"  ── 그리기 끝: {n}장, {time.time() - t1:.0f}초 / 전체 {time.time() - t0:.0f}초", flush=True)


# ── 한 화 통째로 그리기(2026-11-30) ─ 주문 D:\art_train\주문\<회차>.json 의 「그림」 목록 → 평가용 폴더 ─────────────
EP_LIC = "Qwen Research License — 평가용"
EP_SEED = 20003
EP_SHOT = {"전신": " Full body shot, the whole figure from head to feet visible.",
           "상반신": " Upper body shot from the waist up, centered.",
           "얼굴": " Close-up of the face and shoulders, centered."}
EP_KEEP = (" Keep the character from <image1> exactly the same: same face, same hairstyle and hair color, same clothes and colors, "
           "same body proportions, and the same art style, line weight and coloring as <image1>. Plain white background.")
EP_POSE = ", matching the stick-figure pose in <image2>. Do not draw the stick figure."
EP_SCENE = (" Keep the character from <image1> exactly the same: same face, same hairstyle and hair color, same clothes and colors, same short stylized body proportions "
            "(about 4.5 heads tall), and draw the whole picture, background included, in the same art style, line weight and flat cel coloring as <image1>. One character only, no text.")
EP_TOGETHER = (" Keep both characters exactly the same as in their reference images: the first character is the one in <image1> and the second character is the one in <image2> — "
               "same faces, same hairstyles and hair colors, same clothes and colors, same short stylized body proportions (about 4.5 heads tall), the man slightly taller than the woman. "
               "Draw both of them together in one single picture, in the same art style, line weight and coloring as <image1>. Exactly two people, no extra people, no text.")
# 90년대 마감(2026-11-30 대표 「레트로풍이 사라지고 현대화」): 장면 문장에는 「cel anime frame」「same art style」뿐이라 배경·마감이 요즘 디지털 애니풍으로 갔음.
# 낱말은 규격서 시대감(1990년대 모험 만화·만화영화)·규격서_지시어 공통(retro artstyle, 1990s (style), cel animation, thick black outlines, flat color)·RT_STYLE 에서 가져옴.
# 장면 그림(EP_SCENE·EP_TOGETHER·배치캔버스) 끝에 붙임. 주문서 머리에 "레트로끔": true 일 때만 뺌.
EP_RETRO = (" Finish it as one frame of a hand-drawn 1990s TV cel animation in 1990s retro anime style, not modern digital anime: "
            "thick bold black hand-inked outlines that are slightly uneven, the characters painted in clean flat cel colors with a single hard-edged shadow tone, "
            "no gradients, no soft airbrushed shading and no paint texture on the characters, no glossy digital shine except the big white highlights in the large eyes. "
            "The background is a hand-painted poster-color background board like a painted 1990s cel animation background: "
            "simplified shapes, large flat color areas with only a few soft brush strokes, simple hand-drawn perspective, softer and less detailed than the characters. "
            "The background must not look like a photograph or a 3D render: no photographic detail, no realistic concrete, stone, brick or stain textures, "
            "no lens blur, no depth of field, no bokeh, no realistic lighting. "
            "Keep the whole picture bright and airy with pale, slightly faded pastel colors and light skin tones, never dark or muddy.")
# 2026-11-30 4:3 시험 c03b: 한 사람 가까운 컷의 바깥 배경(낡은 아파트 벽)이 사진처럼 나옴. 원인 ① 옛 꼬리 문장이 「Only the background is a soft …」
# 한 줄뿐이라 약했고 ② 지시문 배경 글의 「stained wall」「softly blurred」「concrete」 같은 낱말이 사진의 얼룩 질감·렌즈 흐림을 불렀음.
# → 꼬리 문장을 「사진·입체 렌더 금지」까지 강하게, 배경 글의 사진 낱말은 아래 표로 그린 그림 낱말로 바꿔 넣는다(주문서 원문은 그대로 두고 조립 때).
EP_UNPHOTO = [
    (r"\bBackground softly blurred:", "Background, simpler and paler than the characters:"),
    (r"\bsoft(ly)? blurred\b", "simplified painted"),
    (r"\bblurred\b", "simplified painted"),
    (r"\bstained cracked walls\b", "walls with a few simple drawn cracks and flat stain shapes"),
    (r"\bthe stained wall of\b", "the flat painted wall, with a few simple stain shapes, of"),
    (r"\bcracked gray concrete\b", "a flat gray wall with a few simple drawn cracks"),
    (r"\bbrown water stains\b", "a few flat brown stain shapes"),
    (r"\bgray concrete\b", "flat gray painted"),
    (r"\bconcrete\b", "flat painted"),
    (r"\bpeeling paint\b", "a few simple paint flakes"),
]
def ep_unphoto(say):
    """배경 글에서 사진을 떠올리게 하는 낱말을 그린 그림 낱말로(「blurry … label」처럼 글자를 못 읽게 하는 흐림은 그대로)."""
    for a, b in EP_UNPHOTO: say = re.sub(a, b, say)
    return say
def ep_retro(g): return "" if g.get("_레트로끔") else EP_RETRO

# 인물 고정 설정(2026-11-30 4:3 시험: 새신랑 안경이 둥글게 나옴). 원인: 새신랑 기준 그림(규격서\인물\sin_기준.png)을 뽑은 s01 기준지시문이
# 「round glasses」였고, 지시문은 「same face … as <image>」로 기준 그림을 그대로 베끼게 함 → 지시문의 「square horn-rimmed」 한 낱말이 기준 그림에 짐.
# 설정표(art/인물/rang.md·rang.json: 사각 뿔테, 둥근 안경 금지)를 「기준 그림보다 앞서는 설정」 문장으로 매 장 붙인다.
# 대표 컴퓨터 규격서\인물\<id>.json(또는 별칭 파일)에 「그림고정」이 있으면 그것을, 없으면 아래 표를 쓴다. 근본 해결은 기준 그림 안경 고치기(주문 sin기준_안경고침).
# 2026-11-30 23:23 대표 정정: 「설정이 둥근 테고 뿔테는 아니지!」 → 새신랑 안경은 기준 그림 그대로 둥근 테. 사각 뿔테 문장을 걷어 내고 「항상 씀」만 고정한다.
EP_LOOK = {"sin": "the man always wears his round thin-rimmed glasses exactly like in the reference image, clearly visible in every picture, never square or rectangular glasses, never without glasses",
           # 2026-12-01 0110 k12e 합성 1: 턱 괸 오른팔 소매가 인형 색(주황빨강)으로 남음 → 의상 색을 고정 문장에(양 소매 포함)
           "sae": "the woman always wears her cream cable-knit sweater exactly like in the reference image, the whole sweater including both sleeves and cuffs is cream, never red or orange, with mint green pants; "
                  "her eyes are always warm brown, never grey, never blue",   # 2026-12-01 조감독 검수: 눈 색이 갈색·회색·파랑으로 섞임(k04b k05d k08d k10d k11c) — 설정 파일 지시어에 눈 색이 없음
           # 2026-12-01 엄마 설정(art/인물/eomma.json 「그림고정」과 같은 글 — 규격서에 파일이 없을 때만 씀)
           "엄마": "the mother never wears glasses, her hair is jet black (never grey, never white) pulled back tightly into one neat round bun at the back of the head, "
                   "never curly or permed; she wears a lavender jacket and a black skirt"}
EP_LOOK_FILE = {"sin": ("sin", "rang"), "엄마": ("eomma", "엄마")}   # 그림 id → 규격서 인물 파일 이름 후보(저장소 art/인물/rang.json = 새신랑, eomma.json = 엄마)
def ep_look(w, art=None):
    for nm in EP_LOOK_FILE.get(w, (w,)):
        p = os.path.join(art or ART, "규격서", "인물", nm + ".json")
        try:
            with open(p, encoding="utf-8") as f: v = json.load(f).get("그림고정")
            if v: return " ".join(v) if isinstance(v, list) else str(v)
        except Exception: pass
    return EP_LOOK.get(w, "")
def ep_looks(g):
    t = [x.strip().rstrip(".") for x in (ep_look(w) for w in ep_who(g)) if x]
    return (" Fixed character design that overrides the reference images: " + "; ".join(t) + ".") if t else ""

EP_CAND = "Draw a completely different character in exactly the same art style, line weight and coloring as <image1>. Do not draw the girl from <image1>. "
EP_CAND2 = ("Keep the drawing in <image1> exactly as it is: the same thick bold black outlines of the same width, the same head shape and head size, "
            "the same very large glossy eyes with the same big highlights and thick upper eyelid line, the same tiny nose and mouth, the same hands, "
            "the same body size and short legs, the same flat cel coloring. Do not redraw it in another style and do not make the lines thinner. "
            "Only replace these things so it becomes another person: ")   # 4차 「다른 사람으로 다시 디자인」은 선이 가늘어짐 → 「그대로 두고 이것만 바꿔라」
EP_RATIO = (" Very important: use exactly the same head-to-body ratio as the girl in <image1> — a stylized character about 4.5 heads tall, "
            "with a large head that is nearly one quarter of the total height, a short torso and short legs. "
            "Do not draw realistic tall adult proportions; an adult is shown by face, hair and clothes, not by a taller body.")   # 원인: 「30대 남자」 같은 말이 등신을 6~7로 끌어올림
EP_BLINK = ("Keep everything in <image1> exactly the same: same pose, same clothes, same framing, same art style. "
            "Only close the eyes, drawn as simple curved closed-eye lines. Plain white background.")
EP_OPEN = ("Keep everything in <image1> exactly the same: same pose, same clothes, same framing, same art style. "
           "Only change the mouth: open the mouth as if speaking in the middle of a word. Plain white background.")
EP_NOPERSON = ("소품", "배경")
EP_THING = ("통장",)   # 사람이 아닌 인물(기준 후보 지시문을 「가운데·정면」으로)

# 2026-12-01 본편 4차(엄마 설정 신설): 주문·각본·3D 배치는 「엄마」라는 이름을 쓰고 설정 파일은 art/인물/eomma.json(그림id 「엄마」) — 새신랑(rang → sin)과 같은 방식.
# 옛 규격서\인물\엄마_기준.png 는 설정이 없을 때 기준 후보에서 뽑은 그림(회색 머리·둥근 안경)이라 쓰지 않는다. 차례: 대표가 승인한 eomma_기준.png → 설정표 앞모습 가안(엄마_가안.png).
# 승인 뒤에는 고른 그림을 규격서\인물\eomma_기준.png 로 넣으면 가안 대신 그것을 씀(코드·주문은 그대로).
EP_REF_FILES = {"엄마": ("eomma_기준.png", "엄마_가안.png")}
EP_NO_CAND = ("엄마",)   # 설정표(painter)가 기준을 만드는 인물 — 기준이 없으면 큐원 기준 후보를 뽑지 않고 그 장을 건너뜀(옛 회색 머리 후보가 다시 나오지 않게)
def _ep_ref(who, art=ART):
    # 2026-12-02 절대 규칙(대표 09:47): 큐원 인물표에서 올린 규격서\인물\<인물>_큐원기준.png 가 있으면 그것만 기준으로 씀(도구\큐원허용목록.py 기준).
    q = os.path.join(art, "규격서", "인물", f"{who}_큐원기준.png")
    if os.path.exists(q): return q
    names = EP_REF_FILES.get(who)
    if names:
        ps = [os.path.join(art, "규격서", "인물", n) for n in names]
        return next((p for p in ps if os.path.exists(p)), ps[-1])
    return os.path.join(art, "규격서", "인물", f"{who}_기준.png")

def ep_import_refs(order, art=ART):
    """주문 「기준가져오기」 [{"그림": 결과 그림(art_train 기준), "이름": 규격서\\인물\\ 아래 파일 이름}] → 옮긴 목록.
    (본편 4차: 설정표 「설정-eomma-01」 앞모습 전신 → 엄마_가안.png.) 원본이 더 새것일 때만 덮음 — 승인본 eomma_기준.png 는 이름이 달라 건드리지 않음."""
    done = []
    for it in order.get("기준가져오기") or []:
        src = it.get("그림"); src = (src if _isabs(src) else os.path.join(art, src.replace("/", os.sep))) if src else None
        dst = os.path.join(art, "규격서", "인물", it.get("이름") or "")
        if not src or not it.get("이름"): continue
        if not os.path.exists(src): print(f"  기준 가져오기: 원본 없음 — {src} (설정표 그리기가 먼저 돌아야 함)", flush=True); continue
        if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src): continue
        os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copyfile(src, dst); done.append(it["이름"])
        print(f"  기준 가져오기: {os.path.basename(src)} → 규격서\\인물\\{it['이름']}", flush=True)
    return done
def _ep_pose(name, art=ART): return os.path.join(art, "자세", f"{name}_45.png") if name else None
def _ep_fix(s): return (s or "").strip().replace("the reference image", "<image1>").replace("The reference image", "<image1>")

EP_LAYOUT = (" Follow the layout in {t} exactly: put each character at the same position and size, with the same body direction, head direction and pose "
             "as the flat colored figure in {t}{who}, and use the same camera angle, camera height, framing and perspective as {t}. "
             "Put the floor, walls, door, window and furniture where the grid and the boxes are in {t}, with the feet standing on the floor. "
             "Do not draw the flat colored shapes, the grid lines or the boxes themselves.")

def ep_layout(g, has_pose):
    t = "<image3>" if has_pose else "<image2>"
    who = " (the orange-red figure is the first character, the blue figure is the second character)" if g.get("함께") else ""
    return EP_LAYOUT.format(t=t, who=who)

EP_CANVAS1 = (" Redraw the picture in <image1> as a finished 2D cel anime frame. <image1> is a rough 3D layout: keep its composition exactly — the same camera angle and height, "
              "the same framing and crop, every figure at the same position and the same size in the frame with the same body direction, head direction and pose. "
              "Replace the flat {first} figure with the character from <image2>{second}: same face, hairstyle, clothes and colors, same art style, line weight and flat cel coloring as <image2>. "
              "Turn the plain boxes, walls and floor grid into the place described above (indoors or outdoors as written). Do not zoom out, do not show more of the body than <image1> shows, "
              "do not leave any flat colored shapes or grid lines, no extra people, no text.")
# 인형 색 이름(scene3d.PALETTE 와 같은 값). scene3d 는 인물별로 칠함: KEY(sae 주황빨강·sin 파랑) → 인물 설정 「색」 → 아래 고정표 → 순서대로 PALETTE
EP_DOLL_RGB = {(232, 92, 64): "orange-red", (52, 104, 214): "blue", (52, 168, 92): "green", (150, 78, 200): "purple",
               (232, 168, 36): "yellow-orange", (30, 170, 180): "teal"}
EP_DOLL_FIX = {"sae": (232, 92, 64), "sin": (52, 104, 214), "통장": (52, 168, 92), "엄마": (150, 78, 200)}

def ep_doll_color(w, g=None):
    """인물 w 의 인형 색 이름. 2026-11-30: 「주황빨강 = 첫째, 파랑 = 둘째」 고정이라 신랑 혼자·통장·엄마 장면에서 틀렸음 → 인물별로 찾음."""
    rgb, specs = None, ((g or {}).get("입체") or {}).get("인물") or []
    c = (g or {}).get("배치검수")   # 2026-11-30 눈검수: 엄마 인형이 장마다 주황빨강·파랑으로 칠해짐 → 지시문 「보라 인형」과 어긋남. 실제 칠한 색(검수 관절 색)이 먼저
    if c:
        try:
            with open(c if _isabs(c) else os.path.join(ART, c), encoding="utf-8") as f: col = ((json.load(f).get("관절") or {}).get(w) or {}).get("색")
            if col: rgb = tuple(col)
        except Exception: pass
    if rgb is None:
      try:
        import scene3d; c = (scene3d.KEY.get(w) or {}).get("색"); rgb = tuple(c) if c else None
      except Exception: pass
    for i, sp in enumerate(specs):
        if rgb is None and sp.get("누구") == w and sp.get("색"): rgb = tuple(sp["색"])
    if rgb is None: rgb = EP_DOLL_FIX.get(w)
    if rgb is None:
        for i, sp in enumerate(specs):
            if sp.get("누구") == w: rgb = list(EP_DOLL_RGB)[i % len(EP_DOLL_RGB)]
    if rgb is None: return "colored"
    best = min(EP_DOLL_RGB, key=lambda c: sum((a - b) ** 2 for a, b in zip(c, rgb)))
    return EP_DOLL_RGB[best]

def _isabs(p):
    """절대 경로인가. 2026-12-01 일 2: 대표 컴퓨터의 내장 파이썬(3.13)은 윈도에서 「/x/…」처럼 드라이브 없이 / 로 시작하는 경로를 절대 경로로 안 봄
    (3.13 변경) → D:\\art_train 과 이어 붙여 「D:/x/…」가 되어 자체 검사 「화그림 일감에 배치검수·인물들·배경 표시」만 대표 컴퓨터에서 실패했다.
    / 또는 \\ 로 시작하면 그대로 둔다(윈도에서는 지금 드라이브의 맨 위 — 뜻은 같음)."""
    return bool(p) and (os.path.isabs(p) or str(p)[:1] in ("/", "\\"))

def ep_who(g):
    """한 장에 나오는 인물(인물 + 함께). 함께는 글 하나 또는 목록."""
    f = g.get("함께"); f = [f] if isinstance(f, str) else list(f or [])
    return [w for w in [g.get("인물")] + f if w and w not in EP_NOPERSON]

EP_FRAMING_RE = re.compile(r"\s*Framing rule:[^.]*\.")
EP_FEET_MIN_AREA = 0.0005   # 0.006→0.0005(2026-12-01 대원경 k03a: 사람마다 화면 0.1%).  2026-12-01: 0.02 였더니 원경(k04a 0110, 사람마다 화면의 1.7~2%)에서 「발 안 보임」으로 판정돼 신발 규칙이 빠짐. 화면 끝에 걸린 조각만 거름

def ep_feet_in_frame(g):
    """배치 검수 수치로 본다: 화면에 발이 실제로 잡히는 인물이 있는가. 수치를 못 읽으면 None."""
    c = g.get("배치검수")
    if not c: return None
    try:
        with open(c if _isabs(c) else os.path.join(ART, c), encoding="utf-8") as f: ppl = json.load(f).get("인물") or {}
        # 2026-12-01 본편 4차(k02e): 사람이 아닌 인물(통장)의 발이 보인다고 「발 보임」으로 치면 허리 컷의 「아래는 안 보임」 화면 규칙이 빠지고 신발 문장이 붙음 → 사람만 셈
        #    (통장만 나오는 컷 k06e 는 통장 발로 정함)
        hum = {pid: v for pid, v in ppl.items() if pid not in EP_THING and (v.get("화면점유") or 0) > EP_FEET_MIN_AREA}
        return any(bool(v.get("발화면안")) and (v.get("화면점유") or 0) > EP_FEET_MIN_AREA for v in (hum or ppl).values())
    except Exception: return None

EP_LIFE_PLACES = ("집안", "현관", "집밖", "가게·사무실")
# 2026-12-01 0330 의상 대장 5절 「안팎」: 주문 「안팎」(bg_orders 가 장면별의상표에서 넣음)이 가장 먼저. 인물 설정 파일(대표 승인본)의 실내화 꼬리표는 고치지 않고 이 문장이 덮어씀.
# 「현관(신발 신은 채)」 = 막 들어선 현관 — 생활규칙 「현관」(집 안쪽 사람은 양말)과 달리 바깥 신발을 신은 채(1화 5장면).
EP_ENTRANCE_SHOD = "현관신발"
EP_ENTRANCE_SAY = ("at the home entrance, just arrived and still standing on the entrance step: everyone still wears their outdoor shoes such as sneakers, "
                   "never indoor slippers, socks only or bare feet")

def ep_side_place(v):
    """주문 「안팎」 글 → 생활 규칙 장소(집밖·현관신발·현관·집안) 또는 None."""
    v = str(v or "").strip()
    if not v or v.startswith("해당"): return None
    if v.startswith(("바깥", "밖", "집밖")): return "집밖"
    if v.startswith("현관"): return EP_ENTRANCE_SHOD if ("신은" in v or "신발" in v) else "현관"
    if v.startswith(("실내", "안", "집안")): return "집안"
    return None

def ep_life_place(g, text=""):
    """생활 규칙(신발)의 장소. 2026-12-01 고침(k04a 새댁이 바깥에서 분홍 실내화): 흰 바탕 단계는 지시문의 장소 낱말을 먼저 지우는데(ep_strip_place)
    신발 규칙은 지운 뒤의 글로 장소를 찾아 장소 없음 → 신발 문장이 안 붙고 기준 그림의 실내화가 그대로 나왔음.
    차례: 주문 「안팎」(의상 대장 5절, 0330) → 주문 「생활장소」(bg_orders 가 넣음) → 배경카메라.json 「야외」(참이면 집밖) → 지우기 전 지시문 낱말."""
    sp = ep_side_place((g or {}).get("안팎"))
    if sp: return sp
    v = (g or {}).get("생활장소")
    if v in EP_LIFE_PLACES: return v
    bc = (g or {}).get("배경카메라")
    if not bc and isinstance((g or {}).get("배경판"), dict): bc = g["배경판"].get("배경카메라")
    if bc:
        try:
            with open(bc if _isabs(bc) else os.path.join(ART, bc), encoding="utf-8") as f:
                if json.load(f).get("야외"): return "집밖"
        except Exception: pass
    try:
        import scene_rules; return scene_rules.place_of(text)
    except Exception: return None

def ep_canvas_feet(say, g, place=None):
    """배치캔버스: 발이 화면에 잡히는지는 낱말이 아니라 배치 검수 수치로 정한다.
    2026-11-30 원인: 「배치 방식이면 신발 글을 항상」으로 했더니 모델이 신발을 보여 주려고 다시 전신으로 물러남(같은 잘못 두 번째).
    발이 잡히면 신발 규칙, 안 잡히면 신발 글을 떼고 「이 화면 크기를 지켜라」만 붙인다. place: 생활 규칙 장소(ep_life_place — 장소 낱말을 지우기 전에 정함)."""
    feet = ep_feet_in_frame(g)
    try: import scene_rules
    except Exception as e: print("  생활 규칙 불러오기 실패", str(e)[:200], flush=True); return say
    m = EP_FRAMING_RE.search(say)
    if feet:
        if m and "must not be shown" in m.group(0): say = (say[:m.start()] + say[m.end():]).strip()
        if "Footwear rule" in say: return say
        if place == EP_ENTRANCE_SHOD:   # 현관(신발 신은 채): 바깥 신발 문장에서 장소 말만 현관으로
            add, _p, _c = scene_rules.rule("Full body shot. " + say, ep_who(g), "집밖", shoes=g.get("신발"))
            add = add.replace(scene_rules.R["장소"]["집밖"]["신발"], EP_ENTRANCE_SAY)
        else: add, _p, _c = scene_rules.rule("Full body shot. " + say, ep_who(g), place, shoes=g.get("신발"))   # 본편 4차: 사람별 신발 낱말은 주문 「신발」(의상 대장 벌의 지시어_신발)이 먼저
        return say.rstrip() + ("" if "Framing rule" in add else add)
    i = say.find(" Footwear rule")
    if i < 0: i = say.find("Footwear rule")
    if i >= 0:   # 신발 글은 문장 끝까지 뗀다
        j = say.find(".", i); say = (say[:i] + (say[j + 1:] if j >= 0 else "")).strip()
    return say if "Framing rule" in say else say.rstrip() + scene_rules.CROP

def ep_with(g):
    """「함께」 첫 인물(글 하나 또는 목록). 2026-11-30: 목록(["통장"])이면 기준 그림 경로가 「['통장']_기준.png」가 되어 둘째 인물 기준이 빠졌음."""
    f = g.get("함께"); f = [f] if isinstance(f, str) else list(f or [])
    f = [w for w in f if w and w not in EP_NOPERSON]
    return f[0] if f else None

# ── 본편 4차(2026-12-01) 근본 고침 세 가지 ─────────────────────────────────────────────────────────────
# ① 그림 번호 뒤바뀜(k03f 원인 확정): 지시문은 「the man from <image2> … the woman from <image1>」인데 주문은 인물 sin · 함께 sae
#    → 그림에 들어가는 차례는 1번 = 인물(sin), 2번 = 함께(sae)라 글은 「남자 = 새댁 기준」「여자 = 새신랑 기준」을 말함.
#    큐원이 새댁 인형(주황빨강) 자리에 파란 옷 남자를 그림. 지시문의 「<명사> from <imageN>」을 읽어 인물 차례와 어긋나면 번호를 고쳐 씀.
EP_NOUN_WHO = {"man": "sin", "husband": "sin", "woman": "sae", "wife": "sae", "daughter": "sae", "mother": "엄마", "passbook": "통장"}
_EP_REF_PAIR = re.compile(r"\b(man|husband|woman|wife|daughter|mother|passbook)\b[^.<;]{0,60}?\b(?:from|in)\s+<image(\d)>", re.I)

def ep_fix_refs(say, who):
    """→ (고친 지시문, 바꾼 표 또는 None). who: [인물, 함께…] — 그림 번호 차례."""
    got = {}
    for n, i in _EP_REF_PAIR.findall(say or ""):
        w = EP_NOUN_WHO[n.lower()]; i = int(i)
        if got.get(i, w) != w: return say, None   # 한 번호에 두 사람 — 읽을 수 없으면 손대지 않음
        got[i] = w
    if not got or len(set(got.values())) != len(got) or any(w not in who for w in got.values()): return say, None
    want = {i: who.index(w) + 1 for i, w in got.items()}
    if all(i == j for i, j in want.items()): return say, None
    out = re.sub(r"<image(\d)>", lambda m: f"<image{want.get(int(m.group(1)), int(m.group(1)))}>", say)
    return out, {f"<image{i}>": f"<image{j}>" for i, j in want.items() if i != j}

# ② 인형층에 서 있는데 주문의 인물·함께에 없는 사람(k01b 새댁, k03c 새신랑 발, k06d 새신랑, k06g 통장 — 원인 확정):
#    흰 바탕 캔버스는 인형층을 통째로 얹고(ep_compose), 지시문은 인물·함께 인형만 바꾸라고 함 → 나머지 인형은 큐원이 민무늬 인형으로 그대로 두거나 엉뚱한 사람으로 그림.
#    오릴 때도 사람 수를 배치 검수의 모든 인물로 세어(_doll_persons) 그 인형 덩어리를 「사람」으로 골라 합성함.
#    규칙: 화면에 보이는 인형은 모두 그림. 주문에 없으면 (지시문에 나오거나 화면 점유가 EP_CAST_MIN 이상이고 기준 그림 자리(둘)가 남으면) 「함께」에 넣고,
#    아니면(화면에 조금만 걸친 사람 등) 「안그림」 — 인형층·인형 마스크·배치 검수·배경카메라에서 그 사람을 지운 사본을 임시\인형지움\ 에 만들어 씀.
EP_CAST_MIN = 0.06       # 화면 점유(배치 검수 「화면점유」) — 이보다 크면 지시문에 없어도 그림(k06d 새신랑 0.108), 작으면 지움(k01b 새댁 0.047, k03c 새신랑 발 0.036)
EP_CAST_SEEN = 0.0002    # 이보다 작으면 화면에 없는 것으로 봄(_doll_persons 와 같은 값)
EP_REF_MAX = 2           # 큐원 그림 넣는 자리: 1번 캔버스 + 기준 그림 둘
_EP_OUT_OF_FRAME = re.compile(r"[^,.;:]*\bout of (?:the )?frame\b[^,.;:]*", re.I)

def ep_mentions(say, w):
    """지시문(화면 밖이라고 적은 조각은 빼고)에 인물 w 가 나오는가."""
    t = _EP_OUT_OF_FRAME.sub("", say or "")
    return any(re.search(r"\b" + n + r"s?\b", t, re.I) for n, v in EP_NOUN_WHO.items() if v == w)

def ep_cast(g, chk):
    """→ {"함께": 새 함께 목록, "안그림": [인물], "기록": [글]} — 바꿀 것이 없으면 기록이 빈 목록. chk: 배치 검수 사전."""
    who = ep_who(g); keep_out = list(g.get("안그림") or [])
    f = g.get("함께"); f = [f] if isinstance(f, str) else list(f or [])
    seen = {p: v for p, v in ((chk or {}).get("인물") or {}).items()
            if (v.get("화면점유") or 0) >= EP_CAST_SEEN and (v.get("보이는비율") is None or v.get("보이는비율") > 0)}
    rec = []
    for p, v in sorted(seen.items(), key=lambda t: -(t[1].get("화면점유") or 0)):
        if p in who or p in keep_out: continue
        a = round(float(v.get("화면점유") or 0), 3); said = ep_mentions(g.get("지시문"), p)
        if g.get("인물") in EP_NOPERSON or not (said or a >= EP_CAST_MIN):
            keep_out.append(p); rec.append(f"{p}: 인형층에 있으나 주문에 없음(화면 {a * 100:.1f}%" + (", 지시문에 나옴" if said else "") + ") → 안그림(인형층에서 지움)")
        elif len(who) >= EP_REF_MAX:
            keep_out.append(p); rec.append(f"{p}: 인형층에 있으나 기준 그림 자리(둘)가 참(화면 {a * 100:.1f}%) → 안그림(인형층에서 지움)")
        else:
            f.append(p); who.append(p); rec.append(f"{p}: 인형층에 있으나 주문에 없음(화면 {a * 100:.1f}%" + (", 지시문에 나옴" if said else "") + ") → 함께에 넣음")
    return {"함께": f, "안그림": keep_out, "기록": rec}

def _ep_owner(mask, chk, drop, W, H):
    """mask(bool) 화소 중 drop 인물 것(bool). 덩어리마다: 지울 사람 관절만 가까우면 통째로, 섞이면 화소마다 가장 가까운 뼈대(관절 선분)의 사람."""
    import numpy as np
    sw, sh = ((chk or {}).get("화면") or [W, H])[:2]; kx, ky = W / sw, H / sh
    segs = {}
    for pid, v in ((chk or {}).get("관절") or {}).items():
        P = {int(k): (float(p[0]) * kx, float(p[1]) * ky) for k, p in (v.get("점") or {}).items()}
        s = [(P[i], P[j]) for i, j in SKEL_LIMBS if i in P and j in P] or [(p, p) for p in P.values()]
        if s: segs[pid] = s
    out = np.zeros(mask.shape, bool)
    if not segs or not mask.any(): return out
    lab, n = _label(mask)
    ids = list(segs)
    for c in range(1, n + 1):
        ys, xs = np.nonzero(lab == c)
        if not len(ys): continue
        st = max(1, len(ys) // 4000)   # 넓은 덩어리는 성기게 재고(누가 가까운지만 보면 됨) 섞인 덩어리만 화소마다
        X, Y = xs.astype(np.float32), ys.astype(np.float32)
        D = np.full((len(ids), len(xs)), np.inf, np.float32)
        for k, pid in enumerate(ids):
            for (ax, ay), (bx, by) in segs[pid]:
                dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
                t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1) if L2 > 1e-6 else np.zeros_like(X)
                D[k] = np.minimum(D[k], (X - ax - t * dx) ** 2 + (Y - ay - t * dy) ** 2)
        own = np.array(ids, dtype=object)[D.argmin(0)]
        hit = np.array([o in drop for o in own])
        share = float(hit[::st].mean())
        if share >= 0.9: out[ys, xs] = True
        elif share > 0: out[ys[hit], xs[hit]] = True
    return out

def ep_erase_cast(g, gid, drop, art=ART):
    """「안그림」 인물을 지운 사본: 인형층·인형마스크·인형전체마스크(그 사람 화소를 투명·검정으로), 배치검수·배경카메라(그 사람 항목을 뺌).
    → {키: 새 경로} (원본이 없으면 빈 사전). 사본 자리: <art>\\임시\\인형지움\\<id>_*. 인형층 색이 그 사람 인형 색인 화소는 뼈대와 상관없이 지움."""
    import numpy as np
    from PIL import Image
    ap = lambda q: (q if _isabs(q) else os.path.join(art, q.replace("/", os.sep))) if q else None
    src = {k: ap(g.get(k)) for k in ("인형층", "인형마스크", "인형전체마스크", "배치검수", "배경카메라")}
    lay = src["인형층"]
    if lay and not src["인형전체마스크"] and lay.endswith("_인형층.png"): src["인형전체마스크"] = lay[:-len("_인형층.png")] + "_인형전체마스크.png"
    if lay and not src["배경카메라"] and lay.endswith("_인형층.png"): src["배경카메라"] = lay[:-len("_인형층.png")] + "_배경카메라.json"
    chk = _load_json(src["배치검수"]) if src["배치검수"] and os.path.exists(src["배치검수"]) else None
    if not (lay and os.path.exists(lay) and chk): return {}
    d = os.path.join(art, "임시", "인형지움"); os.makedirs(d, exist_ok=True)
    out = {}
    L = np.asarray(Image.open(lay).convert("RGBA")).copy(); H, W = L.shape[:2]
    al = L[..., 3] > 0
    gone = _ep_owner(al, chk, set(drop), W, H)
    for p in drop:   # 그 사람 인형 몸 색은 무조건 지움(관절이 화면 밖이라 뼈대가 성겨도)
        col = ((chk.get("관절") or {}).get(p) or {}).get("색")
        if col:
            c = np.array(col, np.int16)
            for k_ in (1.0, 0.86, 0.72):
                gone |= al & (np.abs(L[..., :3].astype(np.int16) - (c * k_).astype(np.int16)).max(-1) <= 20)
    gone = _grow(gone, 1) & al
    L[gone] = 0
    out["인형층"] = os.path.join(d, f"{gid}_인형층.png"); Image.fromarray(L, "RGBA").save(out["인형층"])
    for k in ("인형마스크", "인형전체마스크"):
        p_ = src.get(k)
        if not (p_ and os.path.exists(p_)): continue
        M = np.asarray(Image.open(p_).convert("L")).copy(); m = M > 127
        g2 = _ep_owner(m, chk, set(drop), M.shape[1], M.shape[0])
        if M.shape == gone.shape: g2 |= gone & m
        M[g2] = 0; out[k] = os.path.join(d, f"{gid}_{k}.png"); Image.fromarray(M).save(out[k])
    c2 = json.loads(json.dumps(chk))
    for key in ("인물", "관절", "발닿는점", "발검사", "인물방향"):
        if isinstance(c2.get(key), dict):
            for p in drop: c2[key].pop(p, None)
    if isinstance(c2.get("시선"), dict): c2["시선"] = {k: v for k, v in c2["시선"].items() if not any(p in k.split("→") for p in drop)}
    c2["안그림"] = list(drop)
    out["배치검수"] = os.path.join(d, f"{gid}_검수.json"); json.dump(c2, open(out["배치검수"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cam = _load_json(src["배경카메라"]) if src.get("배경카메라") and os.path.exists(src["배경카메라"]) else None
    if cam is not None:
        for key in ("발닿는점", "발검사", "인물방향", "앉은자리"):
            if isinstance(cam.get(key), dict):
                for p in drop: cam[key].pop(p, None)
        out["배경카메라"] = os.path.join(d, f"{gid}_배경카메라.json"); json.dump(cam, open(out["배경카메라"], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for k in ("바닥마스크", "앞가림"):   # 지운 사본 옆에는 없으므로 원래 자리를 그대로 가리킴
        if not g.get(k) and lay.endswith("_인형층.png") and os.path.exists(lay[:-len("_인형층.png")] + "_" + k + ".png"): out[k] = lay[:-len("_인형층.png")] + "_" + k + ".png"
    out["지운화소"] = int(gone.sum())
    return out

# ③ 「인형 색 남음」 검사(k05d·k02e 원인 가르기): 인형이 주문에 있어도 큐원이 인형을 민무늬 인형으로 남기고 사람을 옆에 따로 그린 장이 있음.
#    옛 「인형 색 묻음」은 인형 본색 ±26 만 세어, 파스텔·시간대 기울임으로 밝아진 남은 인형(k05d (243,150,109) ← 인형 (232,92,64))을 못 잡았음.
#    색상(도)·채도·밝기로 인형 색 계열을 찾고, 가장 큰 덩어리가 화면의 EP_REMAIN_BLOB 이상이면 걸림. 흰 바탕 단계(다시 그림)와 최종 합성(기록·요약) 두 곳.
EP_REMAIN_HUE = 10.0
EP_REMAIN_S = (0.6, 0.33)   # 채도 ≥ max(인형 채도 × 0.6, 0.33)
EP_REMAIN_V = 0.45          # 밝기 ≥ 인형 밝기 × 0.45(밤 색 기울임 ×0.74 에 그늘까지 — k01b 남은 새댁 인형 (132,72,64))
EP_REMAIN_BLOB = 0.01       # 가장 큰 덩어리 ≥ 화면의 1%(얼굴 근접 컷에서 벌린 입 속 빨강이 약 0.5% — 그보다 크게. 남은 인형은 2~7%)
EP_REMAIN_WHO = ("sae", "sin", "엄마")   # 사람 인형 색만(통장 인형 색은 통장 그림 색과 같은 계열)

def _hsv(a):
    import numpy as np
    a = np.asarray(a)[..., :3].astype(np.float32) / 255.0
    mx, mn = a.max(-1), a.min(-1); d = mx - mn
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.zeros_like(mx); dd = np.where(d > 1e-6, d, 1)
    h = np.where(mx == r, (g - b) / dd % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60.0
    h = np.where(d > 1e-6, h, 0.0)
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0)
    return h, s, mx

def _remain_hit(hsv, rgb, s_floor=None):
    import numpy as np
    h, s, v = hsv; h0, s0, v0 = (float(np.asarray(x).ravel()[0]) for x in _hsv(np.array([[rgb]], np.uint8)))
    dh = np.abs((h - h0 + 180.0) % 360.0 - 180.0)
    return (dh <= EP_REMAIN_HUE) & (s >= max(EP_REMAIN_S[0] * s0, EP_REMAIN_S[1], s_floor or 0)) & (v >= EP_REMAIN_V * v0)

def ep_doll_rgbs_all(chk=None):
    """검사할 사람 인형 색: 배치 검수 관절 색(사람만) + 고정표(새댁·새신랑·엄마)."""
    out = {}
    for w in EP_REMAIN_WHO: out[w] = tuple(EP_DOLL_FIX[w])
    for p, v in ((chk or {}).get("관절") or {}).items():
        if p in EP_THING or not v.get("색"): continue
        out[p] = tuple(v["색"])
    return out

_REMAIN_REF = {}
def _remain_ref_floor(who, rgb):
    """기준 그림에 같은 색 계열 덩어리가 이미 있으면(엄마 연보라 재킷 ↔ 보라 인형) 그 채도 위로만 셈 → 채도 바닥 또는 None."""
    import numpy as np
    from PIL import Image
    key = (who, rgb)
    if key not in _REMAIN_REF:
        v = None
        try:
            a = np.asarray(Image.open(_ep_ref(who)).convert("RGB")); hsv = _hsv(a); hit = _remain_hit(hsv, rgb) & (a.min(-1) < 238)
            if hit.mean() >= EP_REMAIN_BLOB: v = float(np.percentile(hsv[1][hit], 97)) + 0.04
        except Exception: pass
        _REMAIN_REF[key] = v
    return _REMAIN_REF[key]

def ep_doll_remain(img, region=None, chk=None, who=()):
    """→ {"걸림": bool, "최대덩어리": 화면 비율, "색": 인물, "색별": {인물: 비율}, "기준그림같은색": [..]}. img: 경로 또는 배열. region: 셀 자리(bool)."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(img).convert("RGB")) if isinstance(img, str) else np.asarray(img)[..., :3]
    H, W = a.shape[:2]; hsv = _hsv(a)
    reg = (a.min(-1) < 235) if region is None else region
    r = {"걸림": False, "최대덩어리": 0.0, "색": None, "색별": {}, "기준그림같은색": []}
    for p, rgb in ep_doll_rgbs_all(chk).items():
        floor = None
        for w in who or ():
            f = _remain_ref_floor(w, rgb)
            if f is not None: floor = max(floor or 0, f); r["기준그림같은색"].append(f"{w}↔{p}")
        hit = _remain_hit(hsv, rgb, floor) & reg
        if not hit.any(): continue
        lab, n = _label(hit)
        big = float(np.bincount(lab.ravel())[1:].max() / (W * H)) if n else 0.0
        r["색별"][p] = round(big, 4)
        if big > r["최대덩어리"]: r["최대덩어리"], r["색"] = round(big, 4), p
    r["걸림"] = r["최대덩어리"] >= EP_REMAIN_BLOB
    return r

# ── 배경판 2단계(2026-11-30 대표 「가」 선택, art/배경/_s01L_연결설계.md 3·4항) ───────────────────────────
# 주문 항목 「배경판방식」: "합성"(A 권고: 배경판 + 인형층 합성 캔버스 → 인형만 인물로 → 인형 마스크 밖을 배경판으로 되돌림)
#                       "참고"(B: 기존 회색 배치캔버스 + 배경판을 덧붙임 참고 그림으로) · "흰바탕"(C: 흰 바탕 + 인형층 → 인물만 그려 오려 배경판 위에 합성)
# 배경판이 있는 장은 지시문의 「Background: …」 문장을 뺀다(배경은 배경판이 정함. k12e 는 식탁인데 「dim living room」이라 적혀 있던 것도 함께 사라짐).
EP_BG_DROP = re.compile(r"\s*(Background[^:.]{0,30}:[^.]*\.|Keep the painted background[^.]*\.|Only replace the flat colored figures[^.]*\.|<image\d> is the finished[^.]*\.)")
EP_CANVAS_BG = (" <image1> is a finished hand-painted background board with flat colored placeholder figures placed on it. "
                "Keep the background of <image1> exactly as it is: the same place, furniture, window, walls, colors, light and brush style — do not redraw, move, restyle, recolor or add anything in it. "
                "Only replace the flat {first} figure with the character from <image2>{second}: same face, hairstyle, clothes and colors, same art style, line weight and flat cel coloring as <image2>, "
                "each at the same position and size with the same body direction, head direction and pose as the figure it replaces. "
                "Keep the same camera and framing, do not zoom out. A character may cast one small hard-edged shadow on the floor right under the feet. "
                "Do not leave any flat colored shapes, no extra people, no text.")
# 2026-12-01 고침(k04a: 흰 바탕 단계에서 큐원이 낡은 건물·땅바닥까지 그려 배경판을 통째로 덮음). 원인: 지시문의 장소 묘사(「on a pavement … looking up at
# a very old gray four-story apartment building with stained walls …」)가 흰 바탕 단계에 그대로 남았고, 끝의 「Everything else stays pure white」 한 줄이 이를 못 이김.
# → 흰 바탕 단계는 장소 낱말을 지운 지시문(ep_strip_place) + 「이 그림에는 장소가 없다」를 앞뒤로 강제. 오려 낼 때도 인형 둘레 밖은 버림(ep_keep_region).
EP_CANVAS_WHITE = (" <image1> shows flat colored placeholder figures on a pure white background. "
                   "Replace the flat {first} figure with the character from <image2>{second}: same face, hairstyle, clothes and colors, same art style, line weight and flat cel coloring as <image2>, "
                   "each at the same position and size with the same body direction, head direction and pose as the figure it replaces. Keep the same framing, do not zoom out. "
                   "Draw only the characters{things}. This picture has no place at all: the background stays pure white everywhere, edge to edge — "
                   "no ground, no floor, no pavement, no road, no building, no wall, no window, no door, no furniture, no table, no chair, no sky, no trees, no cast shadow, "
                   "no flat colored shapes, no extra people, no text. A seated character keeps the sitting pose, but the seat is not drawn."
                   # 2026-12-01 본편 4차(k05d·k02e): 큐원이 인형을 민무늬 인형으로 남기고 사람을 옆에 따로 그림 → 「인형은 하나도 남지 않는다」를 못 박음
                   " Each flat colored figure turns into its character in place; no mannequin, doll, faceless figure or plain colored body is left anywhere in the picture.")
EP_CANVAS_WHITE_PROPS = (" <image1> shows small flat yellow boxes on a pure white background. Turn each yellow box into the object described above, "
                         "at the same position and size, drawn in the same thick-outline flat cel style, line weight and coloring as <image2>. "
                         "<image2> is only a style reference: do not draw the person from <image2>, no people at all. "
                         "Draw only the small objects themselves, with nothing under them. Everything else stays pure white edge to edge: no background, no table, no desk, no floor, no wall, no shadow, no yellow shapes, no text.")
# 2026-12-01 k04a 씨앗 1: 새댁 왼팔 소매가 인형 색(주황빨강)으로 남음 → 인형 색은 「표시일 뿐」을 장마다 못 박고, 그린 뒤 사람 몸 안의 인형 색 화소를 잰다(ep_doll_leak).
EP_DOLL_ONLY = (" The {cols} colors in <image1> are only position markers: no part of any character — sleeves, arms, hands, clothes, hair or skin — keeps a {cols} placeholder color; "
                "every piece of clothing uses only the colors of that character's reference image.")
# 흰 바탕 단계에서 지울 장소 낱말(지시문 안 「전치사 + … + 장소 명사」 묶음과 그 뒤 「with …」 꾸밈). 사람·시선 낱말이 든 조각은 남긴다.
EP_PLACE_NOUN = (r"(?:apartment buildings?|apartments?|buildings?|blocks?|houses?|streets?|roads?|pavements?|sidewalks?|alleys?|yards?|parking lots?|courtyards?|"
                 r"walls?|windows?|doorways?|doors?|entrances?|halls?|balcon(?:y|ies)|railings?|rooms?|kitchens?|offices?|shops?|stores?|stairs?|staircases?|corridors?|hallways?|"
                 r"floors?|ceilings?|tables?|desks?|sofas?|couch(?:es)?|chairs?|beds?|counters?|sky|trees?|street ?lamps?|lamps?|plaques?|signs?|fences?|gates?|"
                 r"top floors?|rooftops?|neighbou?rhood|background|scenery|platforms?|stage)")
EP_PREP = r"(?:in front of|next to|on top of|of|on|in|at|inside|outside|behind|beside|near|by|toward|towards|under|against|across|along|through|into|onto|over|from)"
EP_PERSON_W = re.compile(r"\b(man|woman|men|women|he|she|his|her|him|they|their|them|both|nobody|gaze|look|looks|looking|eyes?|hands?|face|head|heads|smil\w*|grin\w*|arms?|holding|holds)\b", re.I)
_EP_PLACE_PP = re.compile(r"\s*,?\s*\b" + EP_PREP + r"\s+(?:(?:the|a|an|their|his|her|some|this|that)\s+)?(?:(?!(?:on|in|at|of|with|under|by|from|to|and|or)\b)[\w\-']+\s+){0,6}?" + EP_PLACE_NOUN +
                          r"\b(?:\s+" + EP_PLACE_NOUN + r"\b)*(?:\s+(?:of|with)\s+[^.;:]*)?", re.I)
EP_PERSON_SUBJ = re.compile(r"\b(man|woman|men|women|he|she|they|both|nobody|mother|father|couple|character|gaze|eyes?|hands?|face)\b", re.I)   # 장소가 주어인 문장을 남길지 볼 때(「behind them」의 them 은 안 셈)
_EP_PLACE_SENT = re.compile(r"(?:(?<=^)|(?<=[.!?]\s))(?:The|A|An)\s+(?:[\w\-']+\s+){0,3}?" + EP_PLACE_NOUN + r"\b[^.!?]*[.!?]\s*", re.I)
_EP_KEEP_SENT = ("Framing rule", "Footwear rule")

def ep_strip_place(say):
    """흰 바탕 단계용: 지시문에서 장소·배경 묘사를 지운다(인물·동작·시선·화면 크기 문장은 남김).
    「on a pavement」「looking up at a very old … building with stained walls, …」「at the top floors of the building」 → 지움."""
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", (say or "").strip()):
        if not sent or sent.startswith(_EP_KEEP_SENT): out.append(sent); continue
        if _EP_PLACE_SENT.fullmatch(sent.strip() + ("" if sent.strip()[-1:] in ".!?" else ".")) and not EP_PERSON_SUBJ.search(sent): continue
        def cut(m):   # 쉼표 조각 단위: 앞에서부터 사람·시선 낱말이 없는 조각은 지우고, 사람 낱말이 든 조각부터는 남김
            ps = m.group(0).split(",")   # (「at the top floors of the building, nobody looks at the camera」 → 「, nobody looks at the camera」)
            for i, piece in enumerate(ps):
                if EP_PERSON_W.search(piece): return ("," + ",".join(ps[i:])) if i else m.group(0)   # 첫 조각(전치사 묶음)에 사람 낱말이 있으면 통째로 둠
            return ""
        t = _EP_PLACE_PP.sub(cut, sent)
        t = re.sub(r"\s+,", ",", re.sub(r"\s{2,}", " ", t)).replace(" .", ".").replace(",.", ".").strip()
        if t and t not in (".",): out.append(t)
    return " ".join(out)

def ep_strip_props(sp):
    """소품 문장에서 받침 가구(「on the table」 등)를 지움 — 식탁·의자는 배경판에 있고, 손에 든 것·탁자 위 작은 물건만 인물과 함께 그린다."""
    return re.sub(r"\s*\b(?:on|at|beside|next to|under)\s+(?:the|a|an|her|his|their)\s+(?:[\w\-]+\s+){0,2}?(?:table|desk|counter|floor|sofa|couch|bed|shelf|chair)s?\b", "", sp or "").strip()
# 2026-11-30 따름 0/10 원인: 뒤로 선 인형(k04a)이 앞 인형과 똑같은 색 덩어리라 앞·뒤 정보가 그림으로 안 넘어감 → 가·나·다 모두 새신랑을 정면으로.
# 배치 검수의 「카메라와시선각」(0 = 카메라를 봄, 180 = 등을 보임)으로 인형마다 방향 문장을 붙인다. 주문 「방향문장끔」이면 뺌(확인 시험의 한 가지 변수).
EP_FACING = ((125, "is seen from directly behind: draw the back of the head and the back of the body, the face is not visible at all"),
             (95, "is turned away from the viewer in a three-quarter back view, the face mostly hidden"),
             (65, "is seen in side profile"))
def ep_facing(g):
    """배치 검수 → 「The flat blue figure is seen from behind …」 문장들. 배치 자체 검사에 걸린 인물은 빼고 알림(배치 탓은 3D 쪽에서 고침)."""
    c = g.get("배치검수")
    if not c or g.get("_방향문장끔"): return ""
    try:
        with open(c if _isabs(c) else os.path.join(ART, c), encoding="utf-8") as f: ck = json.load(f)
    except Exception: return ""
    bad = " ".join((ck.get("검사") or {}).get("걸림") or []) if (ck.get("검사") or {}).get("통과") is False else ""
    out = []
    for w in ep_who(g):
        v = (ck.get("인물") or {}).get(w) or {}; a = v.get("카메라와시선각")
        if a is None or (v.get("화면점유") or 0) < 0.0005: continue   # 점경 인물(대원경 0.1%)도 방향 문장
        if bad and w in bad: print(f"  {g.get('id')}: {w} 는 배치 자체 검사에 걸림({bad[:80]}) — 방향 문장 안 붙임", flush=True); continue
        say = next((t for lim, t in EP_FACING if float(a) >= lim), None)
        if say: out.append(f"The flat {ep_doll_color(w, g)} figure {say}.")
    return (" Body direction from the layout: " + " ".join(out)) if out else ""

EP_BG_REF = (" {t} is the finished hand-painted background board of this exact place and camera: draw the place with the same furniture, window, walls, colors, light, "
             "brush style and line style as {t}.")
EP_PROPS = " Turn the small flat yellow boxes into the props described above, drawn in the same thick-outline flat cel style."
EP_RETRO_FIG = EP_RETRO[:EP_RETRO.index(" The background is")] + " Keep the whole picture bright and airy with pale, slightly faded pastel colors and light skin tones."   # 인물 쪽 마감만(배경은 배경판)

# 2026-12-01 조감독 검수(삽입 컷 6컷 글자 뭉개짐 k04d k04f k08c k12a k13c k14a): 글자는 그림 모델에 맡기지 않는다 — 종이·화면·간판은 빈 면으로 그리고
# 글자는 편집에서 인쇄물 조판(print_gen·painter 원근 붙이기)을 얹는다. 붉은 도장 같은 무늬 모양은 그려도 됨.
EP_NO_TEXT = (" Any paper, document, sign, label or screen is drawn as a clean blank surface: no letters, no numbers, no handwriting, no logos, no fake text"
              " (a simple red stamp shape is fine) — printed text is added later in editing.")
EP_BG_ALIAS = {"가": "합성", "나": "참고", "다": "흰바탕"}
EP_BG_DEFAULT = "흰바탕"   # 2026-11-30 대표 결정 「다」: 배경판이 있는 장은 주문에서 고르지 않으면 흰 바탕 인물 → 오려 합성. 가·나는 「배경판방식」으로 고를 때만
def ep_bg_mode(g):
    m = g.get("배경판방식"); m = EP_BG_ALIAS.get(m, m)
    if m in ("합성", "참고", "흰바탕"): return m
    if m in ("끔", "없음"): return None
    return EP_BG_DEFAULT if g.get("배경판") else None

EP_SIN_GLASSES = re.compile(r"\bsquare horn-rimmed glasses\b|\bsquare glasses\b|\bhorn-rimmed glasses\b", re.I)   # 2026-11-30 23:23 대표 정정: 새신랑 안경은 둥근 테

def ep_doll_only(g, who):
    """인형 색이 옷으로 새지 않게 하는 문장(이 장에 나오는 인형 색 이름들)."""
    cols = []
    for w in who:
        c = ep_doll_color(w, g)
        if c and c != "colored" and c not in cols: cols.append(c)
    return EP_DOLL_ONLY.format(cols=" and ".join(cols)) if cols else ""

# 2026-12-01 k12e: 「sparkles around him」 같은 화면 효과를 흰 바탕 단계에서 그리면 인형 둘레 밖 그림으로 잡혀(배경 그려짐) 다시 그리기에 걸리고,
# 오릴 때 반쯤 잘려 남음 → 흰 바탕 단계에서는 효과 낱말을 빼고 기록(효과는 이펙트 층에서 따로 얹음).
EP_FX_RE = re.compile(r"\s*(?:,\s*|\s+and\s+|\s+with\s+)?(?:(?:little|small|tiny|bright|shiny)\s+)?(?:sparkles?|twinkles?|glitter|speed lines|motion lines|floating hearts?|hearts? floating)"
                      r"(?:\s+(?:around|above|near|over|behind)\s+(?:him|her|them|his head|her head|their heads))?", re.I)

def ep_strip_fx(say):
    """→ (효과 뺀 지시문, 뺀 낱말 목록)."""
    got = [m.group(0).strip(" ,") for m in EP_FX_RE.finditer(say or "")]
    t = EP_FX_RE.sub("", say or "")
    t = re.sub(r"\s+([,.])", r"\1", re.sub(r"\s{2,}", " ", t)).strip()
    return t, got

def ep_canvas(g, two):
    mode = ep_bg_mode(g)
    say = EP_SIN_GLASSES.sub("round thin-rimmed glasses", (g.get("지시문") or "").strip())
    if mode: say = EP_BG_DROP.sub("", say).strip()
    place = ep_life_place(g, say) if ep_who(g) else None   # 신발 규칙 장소는 장소 낱말을 지우기 전에(k04a 바깥 실내화)
    if mode == "흰바탕" and ep_who(g):
        say = ep_strip_place(say)   # 사람 없는 소품 컷은 물건 묘사가 곧 장소 낱말과 섞여 있어 그대로(받침 가구만 소품 문장에서 뺌)
        say, _fx = ep_strip_fx(say)
    say = ep_unphoto(ep_canvas_feet(say, g, place)) if (ep_who(g) or mode) else ep_unphoto(say)   # 소품 설정표: 사람 발·화면 크기 규칙 없음
    say = say.replace("<image2>", "<image3>").replace("<image1>", "<image2>").replace("the reference images", "<image2> and <image3>" if two else "<image2>").replace("the reference image", "<image2>")
    who = ep_who(g)
    first = ep_doll_color(who[0], g) if who else "colored"
    second = f" and the flat {ep_doll_color(who[1], g)} figure with the character from <image3>" if (two and len(who) > 1) else ""
    sp = g.get("소품상자")   # true 또는 소품 이름 글(예: "a laptop on the table, a smartphone")
    if mode == "흰바탕" and isinstance(sp, str): sp = ep_strip_props(sp)   # 2026-12-01 k12e: 「on the table」 때문에 큐원이 탁자를 씨앗마다 새로 그림 → 식탁은 배경판, 큐원은 물건만
    bx = g.get("소품상자색") or "yellow"   # 2026-12-01 0230: 사람이 든 소품은 회색 상자(노랑이면 노란 휴대폰이 나옴) — 색은 소품 문장이 정함
    props = (f" Turn the small flat {bx} boxes into {sp.strip().rstrip('.')}, drawn in the same thick-outline flat cel style, with their own natural colors, not {bx}." if isinstance(sp, str) and sp.strip() else EP_PROPS if sp else "")
    if mode == "흰바탕" and props: props += f" Draw only these small objects themselves at the {bx} boxes, with nothing under them: no table, no desk, no tablecloth."
    things = " and the small objects named here" if (mode == "흰바탕" and props) else ""
    doll = ep_doll_only(g, who)
    if mode == "합성": return say.rstrip() + EP_CANVAS_BG.format(first=first, second=second) + props + doll + ep_facing(g) + ep_looks(g) + ("" if g.get("_레트로끔") else EP_RETRO_FIG)
    if mode == "흰바탕" and not who:   # 사람 없는 소품 컷: 노랑 상자만 소품으로
        return say.rstrip() + EP_CANVAS_WHITE_PROPS + EP_NO_TEXT + ("" if g.get("_레트로끔") else EP_RETRO_FIG)
    if mode == "흰바탕": return say.rstrip() + EP_CANVAS_WHITE.format(first=first, second=second, things=things) + props + EP_NO_TEXT + doll + ep_facing(g) + ep_looks(g) + ("" if g.get("_레트로끔") else EP_RETRO_FIG)
    if not who and not mode and g.get("인물") == "배경":   # 2026-12-02 배경판(1화 재제작 5단계): 세트 3D 셀 지도를 사람 없는 배경 그림으로
        try: import 배경이름 as BN; names = BN.say(g)   # 2026-12-02 19:50 지도 식별표 → 보이는 물건 이름(왼쪽부터)
        except Exception: names = ""
        return say.rstrip() + names + EP_CANVAS_PLACE + EP_NO_TEXT + ("" if g.get("_레트로끔") else EP_RETRO_FIG)
    if not who and not mode:   # 2026-12-02 소품 설정표(1화 재제작 4단계): 물건 하나의 3D 렌더(회색 셀 음영 + 윤곽)를 그대로 셀 그림으로
        return say.rstrip() + EP_CANVAS_PROP + EP_NO_TEXT + ("" if g.get("_레트로끔") else EP_RETRO_FIG)
    tail = EP_BG_REF.format(t="<image4>" if two else "<image3>") if mode == "참고" else ""
    return say.rstrip() + EP_CANVAS1.format(first=first, second=second) + tail + doll + ep_looks(g) + ep_retro(g)

EP_CANVAS_PLACE = (" Redraw the picture in <image1> as a finished background painting for a hand-painted 1990s TV cel animation. <image1> is a rough 3D layout of this empty place "
                   "made of flat colored shapes: keep its composition exactly — the same camera angle, height, perspective and framing, every wall, door, window, piece of furniture and object "
                   "at the same position and size. Turn the flat shapes into the real things described above with their natural colors and simple honest details, "
                   "in the same thick outline, line color and flat cel coloring as <image2>, with soft painted light for the time of day. "
                   "Do not draw any person and do not draw the girl from <image2>: use <image2> only as the reference for the art style. No people, no animals.")
EP_CANVAS_PROP = (" Redraw the object in <image1> as a finished prop drawing for a hand-painted 1990s TV cel animation. <image1> is a plain gray 3D render of the object: "
                  "keep its shape, proportions, parts, viewing angle and its position and size in the frame exactly. Give it the natural colors described above, "
                  "with the same thick outline, line color, flat cel coloring and single hard-edged shadow tone as <image2>. "
                  "Do not draw any person and do not draw the girl from <image2>: use <image2> only as the reference for the art style. "
                  "Plain white background, no floor, no ground shadow, nothing else in the picture.")

def ep_prompt(g, has_pose, has_layout=False):
    """본 그림 한 장의 지시문(그림 프로그램 없이 조립만). has_layout: 「배치」(scene3d 안내 그림)가 붙음 — 구도 글(EP_SHOT)은 빼고 배치를 따름."""
    if has_layout: return ep_prompt(dict(g, 구도=None), has_pose).replace(" Plain white background.", "") + ep_layout(g, has_pose)
    who = g.get("인물"); say = _ep_fix(g.get("지시문"))
    if who in EP_NOPERSON:
        tail = " Plain white background, the object centered." if who == "소품" else " Fill the whole frame, no people."
        return "Do not draw any person. In exactly the same art style, line weight and coloring as <image1>: " + say + tail
    if g.get("옷"):   # 옷만 갈아입히기: 얼굴·머리·몸·자세·그림체는 그대로, 옷만 바꿈
        return ("Keep the character from <image1> exactly the same: same face, same hairstyle and hair color, same body proportions, same pose, "
                "and the same art style, line weight and coloring as <image1>. Only change the clothes to: " + g["옷"].strip().rstrip(".") +
                ". Draw the new clothes in the same thick-outline flat cel style. Full body, plain white background.")
    if g.get("고침"):   # 기준 그림 한 군데만 고치기(예: 새신랑 안경을 사각 뿔테로) — 나머지는 그대로
        return ("Keep everything in <image1> exactly the same: same face, hairstyle, clothes, colors, pose, framing, body proportions, line weight and art style. "
                "Only change this one thing: " + g["고침"].strip().rstrip(".") + ". Plain white background.")
    if g.get("장면") and not ep_with(g):   # 한 인물을 배경까지 한 장면으로(영상용 열쇠 그림): 흰 바탕 지시를 붙이지 않는다
        return ep_unphoto(say) + EP_SCENE + ep_looks(g) + ep_retro(g)
    if ep_with(g):   # 두 인물을 한 그림에: 1번 그림 = 이 항목의 인물 기준, 2번 그림 = 「함께」 인물 기준(뼈대 자리를 씀). 지시문에서 <image1>·<image2> 로 부른다
        return ep_unphoto(say) + EP_SHOT.get(g.get("구도") or "", "") + EP_TOGETHER + ep_looks(g) + ep_retro(g)
    if has_pose: say = say.rstrip().rstrip(".") + EP_POSE
    return say + EP_SHOT.get(g.get("구도") or "", "") + EP_KEEP

def ep_cand_prompt(g):
    """기준 없는 인물의 기준 후보 지시문(1번 = 새댁 기준, 그림체 참고)."""
    pose = "centered, facing the viewer" if g.get("인물") in EP_THING else "standing straight, facing the viewer, neutral relaxed pose"
    ratio = "" if g.get("인물") in EP_THING else EP_RATIO
    if ratio: ratio += (" Follow the stick figure in <image2> exactly for the body: the head is as large as the stick figure's head circle and "
                        "the shoulders, hips, knees and feet sit at the same heights as in <image2>. Do not draw the stick figure.")   # 글만으로는 6등신으로 끌려감 → 4.5등신 뼈대를 같이 줌
    say = _ep_fix(g.get("기준지시문") or g.get("지시문"))
    if ratio: say = say.replace(", soft pastel colors", "").replace("Draw a ", "a ", 1)
    return (EP_CAND2 if ratio else EP_CAND) + say + ratio + f" Full body, {pose}, plain white background."   # 기준지시문: 표정 없는 생김새 묘사(기준 그림은 무표정이 좋음)

def ep_has_bg(prompt):
    """배경이 있는 장면 그림인가(지시문에 흰 바탕 지시가 없음). 덧칠 때 흰 배경 꼬리표를 뺄지 정하는 데 씀."""
    t = (prompt or "").lower()
    return not any(k in t for k in ("plain white background", "white background", "the object centered"))

def ep_plan(order, rn, art=ART, exists=os.path.exists):
    """주문 → (기준 후보 일감, 본 그림 일감, 변형 일감 만들 정보, 건너뛴 것, 기준 없는 인물). 파일은 만들지 않는다."""
    root = os.path.join(art, "결과", rn + "_평가용"); out = os.path.join(root, "완성"); cand = os.path.join(root, "기준후보")
    items = order.get("그림") or []; sae = _ep_ref("sae", art)
    # 2026-12-02 배경판: 빈 장소 지도(무대처럼 벽·바닥뿐)에 새댁 그림체 참고를 주면 그 인물이 새어 들어옴 → 주문 「그림체참고」(큐원 배경판 등)가 있으면 사람 없는 장의 둘째 그림으로
    style = order.get("그림체참고"); style = (style if _isabs(style) else os.path.join(art, style)) if style else None
    style = style if (style and exists(style)) else sae
    first = {}
    for g in items:
        w = g.get("인물")
        if g.get("흰캔버스"): continue   # 흰 캔버스 그림(꼬마 등)은 기준이 있어야만 그림 — 이 지시문으로 기준 후보를 뽑지 않음
        if w and w not in EP_NOPERSON and w not in first: first[w] = g
    redo = set(order.get("기준다시") or [])   # 기준이 있어도 후보를 다시 뽑을 인물(본 그림은 건너뜀)
    missing = [w for w in first if w in redo or not exists(_ep_ref(w, art))]
    cjobs = []
    for w in missing:
        if w in EP_NO_CAND and w not in redo:   # 설정표가 기준을 만드는 인물(엄마) — 큐원 후보를 뽑지 않음
            print(f"  {w}: 기준 그림 없음({_ep_ref(w, art)}) — 설정표 그리기·기준 가져오기가 먼저 돌아야 함. 이 인물 장은 건너뜀", flush=True); continue
        p = ep_cand_prompt(first[w])
        for i in range(1, int(order.get("장수") or 3) + 1):
            nm = f"{w}_{'바꿈' if w in redo else ''}후보{i}"; stand = _ep_pose("서기", art); stand = stand if (w not in EP_THING and exists(stand)) else None   # 다시 뽑는 인물은 이름을 달리해 옛 후보를 덮지 않고, 「이미 있음」으로 건너뛰지도 않게
            cjobs.append({"이름": nm, "dst": os.path.join(cand, nm + ".png"), "ref": sae, "pose": stand, "prompt": p,
                          "seed": EP_SEED + i, "기록": {"인물": w, "종류": "기준후보", "원래항목": first[w].get("id")}})
    mjobs, skipped = [], []
    off = bool(order.get("레트로끔")); nofa = bool(order.get("방향문장끔"))
    for g in items:
        w = g.get("인물"); gid = g.get("id")
        if not gid: continue
        g = dict(g, _레트로끔=off, _방향문장끔=nofa or bool(g.get("방향문장끔")))
        if g.get("흰캔버스"):   # 2026-11-30 꼬마 걷기: 빈 흰 캔버스를 첫째(=캔버스 크기), 인물 기준 그림을 둘째 자리로. 배치 없이 크기만 정하는 배치캔버스의 친척
            cw, chh = (list(g["흰캔버스"]) + [None])[:2]; cw = int(cw); chh = int(chh or cw)
            ref = sae if w in EP_NOPERSON else _ep_ref(w, art)
            if not exists(ref): skipped.append(gid); print(f"  {gid}: 기준 그림 없음 — 건너뜀 {ref}", flush=True); continue
            mjobs.append({"이름": gid, "dst": os.path.join(out, gid + ".png"), "ref": blank_canvas(cw, chh, art, make=False), "pose": ref, "layout": None,
                          "prompt": _ep_fix(g.get("지시문")).rstrip() + EP_BLANK, "seed": int(g.get("씨앗") or EP_SEED), "인물항목": False, "입벌림": False, "배경": False,
                          "인물들": ep_who(g), "배치검수": None, "흰캔버스": [cw, chh], "기록": {"인물": w, "방식": "흰캔버스", "캔버스": [cw, chh]}})
            continue
        # 본편 4차: ① 그림 번호를 인물 차례에 맞춤(k03f) ② 인형층에 있는데 주문에 없는 사람 → 함께 또는 안그림(지운 사본)
        fx, chg = ep_fix_refs(g.get("지시문") or "", ep_who(g))
        if chg: g = dict(g, 지시문=fx); print(f"  {gid}: 지시문 그림 번호를 인물 차례에 맞춤 {chg}", flush=True)
        cast_rec, erased = [], {}
        if g.get("인형층") and g.get("배치검수") and not g.get("흰캔버스"):
            cpath = g["배치검수"]; cpath = cpath if _isabs(cpath) else os.path.join(art, cpath)
            ck0 = _load_json(cpath) if exists(cpath) else None
            if ck0:
                cs = ep_cast(g, ck0); cast_rec = cs["기록"]
                if cs["함께"] != (lambda f: [f] if isinstance(f, str) else list(f or []))(g.get("함께")): g = dict(g, 함께=cs["함께"])
                if cs["안그림"]:
                    g = dict(g, 안그림=cs["안그림"])
                    erased = ep_erase_cast(g, gid, cs["안그림"], art) if exists is os.path.exists else {}
                    if erased: g = dict(g, **{k: v for k, v in erased.items() if k != "지운화소"})
                for t in cast_rec: print(f"  {gid}: {t}", flush=True)
        if any(p in EP_NO_CAND and not exists(_ep_ref(p, art)) for p in ep_who(g)[:EP_REF_MAX]):
            skipped.append(gid); print(f"  {gid}: {[p for p in ep_who(g) if p in EP_NO_CAND]} 기준 그림 없음 — 건너뜀(설정표·기준 가져오기 먼저)", flush=True); continue
        if w in EP_NOPERSON:   # 2026-12-02 18:58 감독: 그림체 참고의 내용(거실 소파 등)이 다른 장소로 새어 듦 → 장마다 같은 장소의 합격 배경을 참고로(뱅크 재사용과 같은 뜻)
            gs = g.get("그림체참고"); gs = (gs if _isabs(gs) else os.path.join(art, gs)) if gs else None
            ref, pose = (gs if (gs and exists(gs)) else style), None
        else:
            if w in missing: skipped.append(gid); continue
            ref = _ep_ref(w, art); pp = _ep_ref(ep_with(g), art) if ep_with(g) else _ep_pose(g.get("자세"), art); pose = pp if (pp and exists(pp)) else None
        lay = g.get("배치"); lay = (lay if _isabs(lay) else os.path.join(art, lay)) if lay else None; lay = lay if (lay and exists(lay)) else None
        chk = g.get("배치검수"); chk = (chk if _isabs(chk) else os.path.join(art, chk)) if chk else None   # 있으면 그린 직후 화면 맞춤·따름 검사(framefit)
        extra = {"인물들": ep_who(g), "배치검수": chk}
        mode = ep_bg_mode(g)
        if mode in ("합성", "흰바탕"):   # 캔버스는 그리기 직전에 만든다(배경판이 앞 작업에서 그려지므로) — 여기서는 경로만
            ap = lambda q: (q if _isabs(q) else os.path.join(art, q)) if q else None
            plate, layer = ap(g.get("배경판")), ap(g.get("인형층"))
            if not layer or not exists(layer): skipped.append(gid); print(f"  {gid}: 인형층 없음 — 건너뜀 {layer}", flush=True); continue
            lay = os.path.join(art, "임시", "배경판합성", f"{gid}_{'합성' if mode == '합성' else '흰바탕'}캔버스.png")
            g = dict(g, 배치캔버스=True)
            sib = lambda suf: (layer[:-len("_인형층.png")] + suf) if layer.endswith("_인형층.png") else None   # 같은 폴더의 3D 출력(주문에 없으면 이름으로 찾음)
            share = dict(g.get("배경판공유") or {})
            if share.get("원판카메라"): share["원판카메라"] = ap(share["원판카메라"])
            extra["배경판"] = {"방식": mode, "배경판": plate, "인형층": layer, "인형마스크": ap(g.get("인형마스크")), "앞가림": ap(g.get("앞가림")),
                             "되돌리기": g.get("되돌리기") or {}, "캔버스": lay,
                             "인형전체마스크": ap(g.get("인형전체마스크")) or sib("_인형전체마스크.png"), "바닥마스크": ap(g.get("바닥마스크")) or sib("_바닥마스크.png"),
                             "배경카메라": ap(g.get("배경카메라")) or sib("_배경카메라.json"), "공유": share or None, "소품만": not ep_who(g)}
        if mode == "참고":
            ap = lambda q: (q if _isabs(q) else os.path.join(art, q)) if q else None
            extra["덧참고"] = [ap(g.get("배경판"))]; extra["배경판"] = {"방식": mode, "배경판": ap(g.get("배경판"))}
        if lay and not ep_with(g): pose = None   # 몸·자세는 배치 그림 안에 이미 있음(2D 뼈대와 겹치면 서로 다툼)
        if lay and g.get("배치캔버스"):   # 배치 그림을 「고칠 그림」(첫째 자리)으로, 인물 기준 그림은 둘째·셋째 자리로(2026-11-30: 셋째 참고 자리로 넣었더니 구도를 안 따름)
            two = bool(ep_with(g)) and bool(pose)
            p = ep_canvas(g, two)
            mjobs.append(dict(extra, **{"이름": gid, "dst": os.path.join(out, gid + ".png"), "ref": lay, "pose": ref, "layout": pose if two else None, "prompt": p,
                          "seed": int(g.get("씨앗") or EP_SEED), "인물항목": w not in EP_NOPERSON, "입벌림": bool(g.get("입벌림변형")), "배경": ep_has_bg(p),
                          "기록": {"인물": w, "배치": lay, "방식": "배치캔버스", "배경판방식": mode, "출연고침": cast_rec or None, "안그림": g.get("안그림"), "번호고침": chg}}))
            continue
        p = ep_prompt(g, bool(pose), bool(lay))
        mjobs.append(dict(extra, **{"이름": gid, "dst": os.path.join(out, gid + ".png"), "ref": ref, "pose": pose, "layout": lay, "prompt": p,
                      "seed": int(g.get("씨앗") or EP_SEED), "인물항목": w not in EP_NOPERSON, "입벌림": bool(g.get("입벌림변형")), "배경": ep_has_bg(p),
                      "기록": {"인물": w, "뼈대": pose, "배치": lay}}))
    return {"out": out, "cand": cand, "후보": cjobs, "본": mjobs, "건너뜀": skipped, "기준없음": missing}

EP_BLANK = (" <image1> is only an empty pure white canvas that sets the picture size and shape: draw the new picture on it, "
            "keep everything outside the drawn figure pure white, no floor, no ground shadow, no frame, no text.")

def blank_canvas(w, h, art=ART, make=True):
    """흰캔버스 주문의 첫째 그림(빈 흰 그림, 32 배수). make=False 면 경로만(일감 조립 때 파일을 만들지 않게)."""
    w, h = max(32, round(w / 32) * 32), max(32, round(h / 32) * 32)
    p = os.path.join(art, "임시", "흰캔버스", f"흰_{w}x{h}.png")
    if make and not os.path.exists(p):
        from PIL import Image
        os.makedirs(os.path.dirname(p), exist_ok=True); Image.new("RGB", (w, h), (255, 255, 255)).save(p)
    return p

BG_REF_SIDE = 768   # 배경판 참고(B) 그림을 읽기 전에 줄일 긴 변(인물 기준 512 보다 크게 — 가구·창 모양을 읽게)

POINT_MAX = 0.30      # 인형 무리 키가 화면 높이의 이 비율보다 작으면 「점경 캔버스」
POINT_TARGET = 0.62   # 점경 캔버스에서 인형 무리 키(화면 높이 비율)

def ep_point_canvas(layer, out, target=POINT_TARGET, lim=POINT_MAX):
    """(2026-12-01 점경 단계) 원경·대원경처럼 인형이 작은 컷: 흰 바탕 캔버스의 인형층을 무리째 키워(목표 화면 높이 62%, 가로 가운데·발 90% 줄) 큐원이 크게 그리게 한다.
    작게 그리면 얼굴이 뭉개지고, 큐원은 어차피 인형보다 크게 그림(0110 k04a: 인형 20% → 그림 70%). 합성(ep_whitecomp 사람별 길)이 인형 키·발 닿는 점으로 줄여 붙인다.
    → 키운 배율(키우지 않으면 None)."""
    import numpy as np
    from PIL import Image
    L = Image.open(layer).convert("RGBA"); W, H = L.size; al = np.asarray(L)[..., 3] > 0
    if not al.any(): return None
    ys, xs = np.nonzero(al); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    if (y1 - y0) >= lim * H: return None
    k = min(target * H / (y1 - y0), 0.92 * W / max(1, x1 - x0))
    if k <= 1.05: return None
    sm = L.crop((x0, y0, x1, y1)).convert("RGBa").resize((max(1, round((x1 - x0) * k)), max(1, round((y1 - y0) * k))), Image.BICUBIC).convert("RGBA")   # 계단 없는 매끈한 가장자리(가까이 당긴 인형으로 보이게)
    sa = np.asarray(sm).copy(); sa[..., 3] = np.where(sa[..., 3] > 127, 255, 0); sm = Image.fromarray(sa, "RGBA")
    cx = (x0 + x1) / 2; nx = int(round(min(max(cx - sm.size[0] / 2, 0.04 * W), W - 0.04 * W - sm.size[0]))); ny = int(round(0.9 * H - sm.size[1]))
    base = Image.new("RGB", (W, H), (255, 255, 255)); base.paste(sm, (nx, max(0, ny)), sm)
    os.makedirs(os.path.dirname(out), exist_ok=True); base.save(out)
    return round(k, 2)

def ep_compose(plate, layer, out, size=None):
    """배경판(없으면 흰 바탕) 위에 인형층(RGBA)을 얹은 캔버스. 배경판 크기가 다르면 인형층 크기로 맞춤."""
    from PIL import Image
    L = Image.open(layer).convert("RGBA"); W, H = size or L.size
    base = Image.open(plate).convert("RGB").resize((W, H), Image.LANCZOS) if plate else Image.new("RGB", (W, H), (255, 255, 255))
    if L.size != (W, H): L = L.resize((W, H), Image.NEAREST)
    base.paste(L, (0, 0), L); os.makedirs(os.path.dirname(out), exist_ok=True); base.save(out)
    return out

def _grow(m, r):
    """흑백 마스크(bool)를 r 픽셀 넓힘(넘파이만 — 그림 프로그램 밖 꾸러미 없이). 네모·십자를 번갈아 팔각형 꼴."""
    import numpy as np
    m = m.copy()
    for i in range(int(r)):
        n = m.copy()
        n[1:] |= m[:-1]; n[:-1] |= m[1:]; n[:, 1:] |= m[:, :-1]; n[:, :-1] |= m[:, 1:]
        if i % 2:
            n[1:, 1:] |= m[:-1, :-1]; n[:-1, :-1] |= m[1:, 1:]; n[1:, :-1] |= m[:-1, 1:]; n[:-1, 1:] |= m[1:, :-1]
        m = n
    return m

def ep_keep_alpha(mask_path, W, H, grow=0.03, feather=6, down=0.05):
    """되돌리기 가중치(0 = 배경판, 1 = 큐원 결과). 인형 마스크를 아래로 down(화면 높이 비율)만큼 늘여 발밑 그림자 자리를 남기고,
    짧은 변 × grow(최소 16픽셀) 넓힌 뒤 가장자리 feather 픽셀을 부드럽게."""
    import numpy as np
    from PIL import Image, ImageFilter
    m = np.asarray(Image.open(mask_path).convert("L").resize((W, H), Image.NEAREST)) > 127
    d = int(round(down * H)); md = m.copy()
    for s_ in range(1, d + 1): md[s_:] |= m[:-s_]
    r = max(16, int(round(grow * min(W, H))))
    g = _grow(md, r)
    a = Image.fromarray(np.where(g, 255, 0).astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(0.5, feather / 2)))
    return np.asarray(a).astype(np.float32) / 255.0

def ep_revert(dst, plate, mask_path, grow=0.03, feather=6, down=0.05, warn=0.015, warn_diff=8 / 255):
    """A 방식 마무리: 큐원 결과에서 인형 마스크(넓힘) 밖을 배경판 원본으로 되돌림. 되돌리기 전 그림은 <id>_되돌리기전.png.
    기록: 밖평균색차(0~1, 기준 8/255 이하) · 밖변화면적(화면 대비, 기준 1.5% 이하 — 인물이 마스크 밖으로 삐져나간 정도) · 경고."""
    import numpy as np
    from PIL import Image
    pre = dst[:-4] + "_되돌리기전.png"
    src = pre if os.path.exists(pre) else dst   # 다시 돌 때는 되돌리기 전 그림에서(두 번 덮지 않게)
    R = Image.open(src).convert("RGB"); W, H = R.size
    if src == dst: R.save(pre)
    P = np.asarray(Image.open(plate).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)
    A = np.asarray(R).astype(np.float32)
    a = ep_keep_alpha(mask_path, W, H, grow, feather, down)
    out_ = a < 0.01
    diff = np.abs(A - P).mean(-1) / 255.0
    md = float(diff[out_].mean()) if out_.any() else 0.0
    spill = float(((diff > 0.16) & out_).sum() / (W * H))
    res = A * a[..., None] + P * (1 - a[..., None])
    Image.fromarray(np.clip(res + 0.5, 0, 255).astype(np.uint8)).save(dst)
    rec = {"밖평균색차": round(md, 4), "밖평균색차_255": round(md * 255, 1), "밖변화면적": round(spill, 4), "되돌린면적": round(float(out_.mean()), 3),
           "넓힘비율": grow, "가장자리": feather, "아래여유": down, "경고": bool(md > warn_diff or spill > warn)}
    _ep_mark(dst, "되돌리기", rec)
    return rec

def _alpha_of(im, white_only=False):
    """C 방식: 흰 바탕 인물 그림의 투명도. 1순위 애니 인물 분리(cutout.py, 아파치 2.0), 없으면 흰색이 아닌 곳. 소품만 있는 장은 흰색 기준(인물 분리는 사람만 잡음)."""
    import numpy as np
    from PIL import Image, ImageFilter
    if not white_only:
        try:
            import cutout
            if os.path.exists(cutout.MODEL): return np.asarray(cutout.mask(im)).astype(np.float32) / 255.0, "인물분리"
        except Exception as e: print("  인물 분리 실패 — 흰색 기준으로", str(e)[:150], flush=True)
    a = np.asarray(im.convert("RGB")).astype(int); m = (a.min(-1) < 238)
    # 2026-12-01: 먼저 닫기(넓혔다 줄임)로 가는 외곽선을 잇는다 — 중앙값 거르기가 흰 운동화의 가는 선을 지워 신발 안쪽이 바탕으로 빠지던 것
    m = np.asarray(Image.fromarray(np.where(m, 255, 0).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
                   .filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1)))   # 한 픽셀 줄여 흰 테두리 안 남게
    return m.astype(np.float32) / 255.0, "흰색기준"

FRINGE_DEPTH = 0.012   # 흰 테 깎기: 사람 덩어리 바깥에서 안쪽으로 흰 화소를 따라 들어가는 최대 깊이(화면 가로 대비, 1152 에서 약 14픽셀)
FRINGE_WHITE = (228, 16)   # 흰 화소: 가장 어두운 채널 ≥ 228 이고 채널 차 ≤ 16(크림 스웨터 235·225·205 는 채널 차 30 이라 안 깎임)
FRINGE_KEEP_FEET = 0.06    # 덩어리 아래 이 비율은 깎지 않음(흰 운동화 — 외곽선이 끊겨도 신발을 지킴)

def _white_fringe(a, im):
    """(2026-12-01 0330 합성 1: 휴대폰 가장자리에 흰 조각이 남음) 오려 낸 사람 가장자리의 흰 테를 깎는다 → (새 투명도, 새 그림, 깎은 화소 수).
    원인: 인물 분리 모델의 마스크가 휴대폰 모서리 옆 흰 바탕 몇 십 픽셀을 사람으로 잡았고(가는 틈·뾰족한 모서리), 반투명 가장자리 화소의 색에는
    흰 바탕이 섞여 있다(배경판 위에 얹으면 밝은 테). ① 덩어리 바깥(투명)에서 시작해 「흰 화소」만 따라 안쪽으로 FRINGE_DEPTH 까지 들어가며 투명으로
    — 외곽선(어두운 선)에서 멈추므로 선 안쪽의 흰 옷·흰 신발은 안 깎임, 덩어리 아래 6%(신발)는 건너뜀 ② 반투명 가장자리는 흰 바탕을 빼 원래 색으로 되돌림
    (색 = (보이는 색 − (1 − 투명도) × 흰색) ÷ 투명도)."""
    import numpy as np
    from PIL import Image
    rgb = np.asarray(im.convert("RGB")).astype(np.float32); H, W = a.shape
    m = a > 0.5
    if not m.any(): return a, im, 0
    white = (rgb.min(-1) >= FRINGE_WHITE[0]) & ((rgb.max(-1) - rgb.min(-1)) <= FRINGE_WHITE[1])
    guard = np.zeros((H, W), bool)
    lab, n = _label(m)
    if n:
        ys, xs = np.nonzero(lab)
        lv = lab[ys, xs]; top = np.full(n + 1, H); bot = np.full(n + 1, -1)
        np.minimum.at(top, lv, ys); np.maximum.at(bot, lv, ys)
        cut = bot - FRINGE_KEEP_FEET * (bot - top + 1)
        guard[ys, xs] = ys >= cut[lv]
    reach = ~m
    peel = np.zeros((H, W), bool)
    for _ in range(max(12, int(round(FRINGE_DEPTH * W)))):
        g = reach.copy(); g[1:] |= reach[:-1]; g[:-1] |= reach[1:]; g[:, 1:] |= reach[:, :-1]; g[:, :-1] |= reach[:, 1:]
        new = g & m & white & ~guard & ~peel
        if not new.any(): break
        peel |= new; reach |= new
    a2 = np.where(peel, 0.0, a).astype(np.float32)
    soft = (a2 > 0.12) & (a2 < 0.985)
    if soft.any():
        al = a2[soft][:, None]
        rgb[soft] = np.clip((rgb[soft] - (1 - al) * 255.0) / al, 0, 255)
    return a2, Image.fromarray((rgb + 0.5).astype(np.uint8)), int(peel.sum())

SKEL_LIMBS = ((1, 2), (2, 3), (3, 4), (1, 5), (5, 6), (6, 7), (1, 8), (8, 9), (9, 10), (1, 11), (11, 12), (12, 13), (1, 0), (0, 14), (0, 15), (14, 16), (15, 17))

def _skel_split(c, people, k):
    """(2026-12-01 0330) 붙은 두 사람 덩어리를 자세 인식 뼈대에 가까운 쪽으로 나눔 → 마스크 k 개 또는 None.
    옛 길(가운데 기둥 세로줄에서 자름)은 내민 팔·휴대폰처럼 가장 가는 곳을 잘라 휴대폰 끝이 다른 사람 층으로 넘어가 따로 옮겨졌음."""
    import numpy as np
    H, W = c.shape
    sk = []
    for pp in people or []:
        P = {int(kk): v for kk, v in (pp.get("점") or {}).items()}
        segs = [(P[i], P[j]) for i, j in SKEL_LIMBS if i in P and j in P]
        if len(segs) < 3: continue
        inside = sum(1 for v in P.values() if 0 <= int(v[1]) < H and 0 <= int(v[0]) < W and c[int(v[1]), int(v[0])])
        if inside >= 3: sk.append(segs)
    if len(sk) < k: return None
    sk = sorted(sk, key=lambda sg: -len(sg))[:k]
    ys, xs = np.nonzero(c); X, Y = xs.astype(np.float32), ys.astype(np.float32)
    D = np.full((len(sk), len(xs)), np.inf, np.float32)
    for pi, segs in enumerate(sk):
        for a_, b_ in segs:
            ax, ay, bx, by = float(a_[0]), float(a_[1]), float(b_[0]), float(b_[1]); dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy
            t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1) if L2 > 1e-6 else np.zeros_like(X)
            D[pi] = np.minimum(D[pi], (X - ax - t * dx) ** 2 + (Y - ay - t * dy) ** 2)
    own = D.argmin(0)
    out = []
    for pi in range(len(sk)):
        m = np.zeros(c.shape, bool); m[ys[own == pi], xs[own == pi]] = True
        if m.sum() < 0.05 * c.sum(): return None
        out.append(m)
    return out

# ── 「다」 확정판(2026-11-30 대표 「벽과 바닥을 구분한 뒤, 인물은 바닥에 서 있어야 함」) ──────────────────────────
# 인물마다: 오린 인물의 발바닥(가장 아래 불투명 줄)을 3D 가 준 발 닿는 점에 맞추고, 키는 인형 전체 마스크 높이에 맞춤.
# 3D 출력(scene3d_bg.py, 3D 감독): <컷>_바닥마스크.png(흰 = 바닥) · <컷>_배경카메라.json 「발닿는점」{인물: {오른발·왼발: {점, 판정}} 또는 {가운데}}·「바닥경계y」·「재질」.
# 없으면 건너뛰고 알림: 발 닿는 점은 검수 JSON 「발」로, 그림자 제한은 하지 않음.
COMP_SCALE = (0.75, 1.33)   # 키 맞춤 배율 한도(넘으면 한도로 자르고 경고 — 그린 사람을 잘못 찾았을 수 있음)
COMP_SHADE = 0.8            # 그림자 칸 밝기(배경판 × 이 값, 한 단계 셀 그림자)
# 2026-12-01 「다」 고침: 오린 인물은 3D 인형 둘레(인형 전체 마스크 ∪ 인형 마스크 ∪ 인형층의 소품 상자)를 넉넉히 넓힌 영역 안에서만 남긴다 — 밖은 무조건 배경판.
# (k04a: 큐원이 흰 바탕 단계에서 그린 건물·땅이 오리기에 함께 잡혀 배경판을 통째로 덮었음)
COMP_KEEP_GROW = 0.07       # 넓힘(짧은 변 대비, 1152×864 에서 약 60픽셀)
COMP_BG_MAX = 0.03          # 흰 바탕 단계: 남길 영역 밖 비흰색 면적(화면 대비)이 이보다 크면 「배경 그려짐」 → 씨앗 바꿔 다시
COMP_LEAK_MIN = 0.004       # 사람 몸 안 인형 색 화소 비율 하한(기준 그림 비율 × 2.5 + 0.002 와 큰 쪽)
COMP_PLATE_SAME = 0.97      # 최종 그림: 남길 영역 밖이 배경판(또는 그 그림자)과 같은 비율 하한
EP_DOLL_NAME_RGB = {v: k for k, v in EP_DOLL_RGB.items()}

def ep_keep_region(bp, W, H, grow=COMP_KEEP_GROW):
    """오린 인물을 남길 영역(bool H×W). 인형 전체 마스크 ∪ 인형 마스크 ∪ 인형층(소품 노랑 상자 포함)을 짧은 변 × grow 만큼 넓힘. 하나도 없으면 None."""
    import numpy as np
    from PIL import Image
    m = None
    for k in ("인형전체마스크", "인형마스크"):
        x = _mask_of((bp or {}).get(k), W, H)
        if x is not None: m = x if m is None else (m | x)
    lp = (bp or {}).get("인형층")
    if lp and os.path.exists(lp):
        L = np.asarray(Image.open(lp).convert("RGBA").resize((W, H), Image.NEAREST))[..., 3] > 0
        m = L if m is None else (m | L)
    if m is None or not m.any(): return None
    return _grow(m, max(8, int(round(grow * min(W, H)))))

def _doll_rgbs(who, chk):
    out = []
    for w in who or []:
        rgb = EP_DOLL_NAME_RGB.get(ep_doll_color(w, {"배치검수": chk} if chk else None))
        if rgb and rgb not in out: out.append(rgb)
    return out

def ep_doll_hits(arr, mask, rgbs, tol=26):
    """mask 안에서 인형 색(본색·한 단계 그늘)에 가까운 화소 비율."""
    import numpy as np
    if mask is None or not mask.any() or not rgbs: return 0.0
    a = np.asarray(arr).astype(np.int16)[..., :3]; hit = np.zeros(mask.shape, bool)
    for c in rgbs:
        for k in (1.0, 0.86):
            hit |= (np.abs(a - (np.array(c) * k).astype(np.int16)).max(-1) <= tol)
    return float((hit & mask).sum() / mask.sum())

_REF_LEAK = {}
def _ref_doll_ratio(who_one, rgbs):
    """기준 그림에 원래 있는 인형 비슷한 색 비율(머리색·옷 무늬가 우연히 비슷한 만큼은 묻은 것으로 치지 않으려고)."""
    import numpy as np
    from PIL import Image
    key = (who_one, tuple(rgbs))
    if key not in _REF_LEAK:
        p = _ep_ref(who_one); v = 0.0
        try:
            a = np.asarray(Image.open(p).convert("RGB")); v = ep_doll_hits(a, a.min(-1) < 238, rgbs)
        except Exception: pass
        _REF_LEAK[key] = v
    return _REF_LEAK[key]

def ep_white_audit(src, bp, who=(), chk=None, save=None):
    """흰 바탕 단계 그림 검사(합성 전). → {"배경그려짐": 남길 영역 밖 비흰색 면적, "인형색묻음": 사람 몸 안 인형 색 비율, "걸림": [...]}.
    걸림이 있으면 따름 검사와 같이 씨앗을 바꿔 다시 그린다.
    save(2026-12-01, 원인 가르기용): 경로를 주면 걸린 장의 「어디가」 그림을 남김 — 빨강 = 인형 색 화소, 파랑 = 인형 둘레 밖에 그려진 것.
    기록 「인형색자리」: 인형 색 화소 덩어리가 인형 마스크 안(인형이 덜 바뀜)인지 밖(옷·소품에 묻음)인지 비율."""
    import numpy as np
    from PIL import Image
    im = Image.open(src).convert("RGB"); W, H = im.size; a = np.asarray(im)
    keep = ep_keep_region(bp, W, H)
    r = {"배경그려짐": None, "인형색묻음": None, "걸림": []}
    if keep is not None:
        nonwhite = a.min(-1) < 235
        people = np.zeros(nonwhite.shape, bool)
        try:   # 2026-12-01: 인형보다 크게 그린 사람(원경)은 배경이 아님 — 사람별 덩어리는 빼고 잰다(합성도 그 덩어리를 통째로 씀)
            ck_ = _load_json(chk if (not chk or _isabs(chk)) else os.path.join(ART, chk)) if chk else None
            pp = ep_people_parts(nonwhite.astype(np.float32), _doll_persons(ck_, W, H), W, H, bottom_ok=not ep_feet_in_frame({"배치검수": chk})) if ck_ else None
            for _p, m_ in (pp or []): people |= m_
            if pp: r["사람덩어리"] = len(pp)
        except Exception as e: r["사람덩어리실패"] = str(e)[:100]
        r["배경그려짐"] = round(float((nonwhite & ~keep & ~people).mean()), 4)
        if r["배경그려짐"] > COMP_BG_MAX: r["걸림"].append(f"배경 그려짐(인형 둘레 밖 비흰색 {r['배경그려짐'] * 100:.1f}% > {COMP_BG_MAX * 100:.0f}%)")
    rgbs = _doll_rgbs(who, chk)
    if rgbs and not bp.get("소품만"):
        body = (a.min(-1) < 235) & (keep if keep is not None else True)
        v = ep_doll_hits(a, body, rgbs); base = max([_ref_doll_ratio(w, rgbs) for w in who] or [0.0])
        lim = max(COMP_LEAK_MIN, 2.5 * base + 0.002)
        r["인형색묻음"] = round(v, 4); r["인형색한도"] = round(lim, 4)
        if v > lim: r["걸림"].append(f"인형 색 묻음(사람 몸의 {v * 100:.1f}% 가 인형 색 > {lim * 100:.1f}%)")
    if not bp.get("소품만") and bp.get("인물수검사", True) and chk:   # 2026-12-01 본편 4차: 두 사람 컷에서 한 사람만 그림(k01b·k05d) — 자세 인식 사람 수 < 인형 수
        try:
            ck_ = _load_json(chk if _isabs(chk) else os.path.join(ART, chk))
            cn = ep_count_people(src, ck_)
            if cn is not None:
                r["인물수"] = cn
                if cn["걸림"]: r["걸림"].append(f"인물 수 모자람(그린 사람 {cn['그림']} < 인형 {cn['인형']})")
        except Exception as e: r["인물수실패"] = str(e)[:120]
    if not bp.get("소품만"):   # 2026-12-01 본편 4차: 민무늬 인형이 통째로 남음(색상·채도·밝기 계열, 파스텔로 밝아져도 잡음)
        try:
            ck_ = _load_json(chk if (not chk or _isabs(chk)) else os.path.join(ART, chk)) if chk else None
            rm = ep_doll_remain(a, None, ck_, who); r["인형색남음"] = rm
            if rm["걸림"]: r["걸림"].append(f"인형 색 남음({rm['색']} 인형 색 덩어리 화면의 {rm['최대덩어리'] * 100:.1f}% ≥ {EP_REMAIN_BLOB * 100:.1f}%)")
        except Exception as e: r["인형색남음실패"] = str(e)[:120]
    if save and r["걸림"]:
        try:
            import numpy as np
            hit = np.zeros(a.shape[:2], bool)
            for c in rgbs or []:
                for k in (1.0, 0.86): hit |= (np.abs(a.astype(np.int16) - (np.array(c) * k).astype(np.int16)).max(-1) <= 26)
            dm = _mask_of((bp or {}).get("인형마스크"), W, H)
            if dm is not None and hit.any(): r["인형색자리"] = {"인형마스크안": round(float((hit & dm).sum() / hit.sum()), 3), "밖": round(float((hit & ~dm).sum() / hit.sum()), 3)}
            out = (a.astype(np.float32) * 0.35 + 165).astype(np.uint8)
            if keep is not None: out[(a.min(-1) < 235) & ~keep] = (40, 90, 230)
            out[hit] = (230, 30, 30)
            Image.fromarray(out).save(save); r["자리그림"] = os.path.basename(save)
        except Exception as e: r["자리그림실패"] = str(e)[:120]
    return r

def ep_plate_match(dst, plate, bp, shade=COMP_SHADE, tol=8):
    """최종 그림 검사: 남길 영역 밖이 배경판(또는 배경판 × 그림자 밝기)과 같은 비율 · 흰 빈 자리. 남길 영역을 못 만들면 밖같음 None."""
    import numpy as np
    from PIL import Image
    im = np.asarray(Image.open(dst).convert("RGB")).astype(np.int16); H, W = im.shape[:2]
    P = np.asarray(Image.open(plate).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)
    keep = ep_keep_region(bp, W, H)
    r = {"밖같음": None, "통과": None}
    pm = _mask_of(dst[:-4] + "_인물자리.png", W, H)   # 0330: 사람별 길은 인형 둘레 밖으로 나간 사람 몸을 자르지 않음 — 합성한 인물 자리는 대조에서 뺌
    if keep is not None and pm is not None: keep = keep | pm; r["인물자리뺌"] = True
    if keep is not None and (~keep).any():
        d1 = np.abs(im - P.astype(np.int16)).max(-1) <= tol
        d2 = np.abs(im - (P * shade).astype(np.int16)).max(-1) <= tol
        same = float((d1 | d2)[~keep].mean()); r.update({"밖같음": round(same, 4), "통과": same >= COMP_PLATE_SAME})
    try:
        import bg_orders; r["흰빈자리"] = round(bg_orders.blank_ratio(im.astype(np.uint8)), 4)
    except Exception: pass
    return r

def _load_json(p):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return None

def _mask_of(p, W, H):
    import numpy as np
    from PIL import Image
    if not p or not os.path.exists(p): return None
    return np.asarray(Image.open(p).convert("L").resize((W, H), Image.NEAREST)) > 127

def ep_contacts(chk, cam, W, H):
    """인물별 {"점": (x, y) 또는 None, "화면안", "판정": 바닥 위/바닥 밖/모름, "앉음", "근거"}. 3D 발닿는점(배경카메라) → 없으면 검수 「발」."""
    sw, sh = ((cam or {}).get("화면") or (chk or {}).get("화면") or [W, H])[:2]; kx, ky = W / sw, H / sh
    out = {}
    feet3 = (cam or {}).get("발닿는점") or {}
    J = (chk or {}).get("관절") or {}
    for pid, v in ((chk or {}).get("인물") or {}).items():
        d = feet3.get(pid) if isinstance(feet3, dict) else None
        sit = bool((J.get(pid) or {}).get("앉음")) or bool((d or {}).get("앉음"))
        if d:
            pts, why = [], []
            for nm, e in d.items():
                if not isinstance(e, dict) or not e.get("점"): continue
                if str(e.get("판정", "")).startswith("화면 밖"): continue
                pts.append((e["점"][0] * kx, e["점"][1] * ky)); why.append(str(e.get("판정", "")))
            if pts:
                x, y = sum(p[0] for p in pts) / len(pts), max(p[1] for p in pts)   # 두 발 가운데, 앞 발(아래쪽) 줄
                out[pid] = {"점": (x, y), "화면안": True, "판정": "바닥 밖" if any(w == "바닥 밖" for w in why) else ("바닥 위" if why else "모름"), "앉음": sit, "근거": "3D 발닿는점"}
            else: out[pid] = {"점": None, "화면안": False, "판정": "화면 밖", "앉음": sit, "근거": "3D 발닿는점"}
            continue
        f = v.get("발")
        if f and v.get("발화면안"):
            out[pid] = {"점": (f[0] * kx, f[1] * ky), "화면안": True, "판정": "모름", "앉음": sit, "근거": "검수 발(바닥마스크 없음)"}
        else: out[pid] = {"점": None, "화면안": False, "판정": "화면 밖", "앉음": sit, "근거": "검수 발"}
    return out

def _bands(persons, W):
    """인물을 가로 띠로 나눔(머리·발 가운데 x 순). 인형 가로 범위가 많이 겹치면 한 띠로 묶음 → [(인물 목록, x0, x1)]."""
    ps = sorted(persons, key=lambda p: p["cx"])
    groups = []
    for p in ps:
        if groups:
            g = groups[-1]; a0, a1 = max(min(q["x0"] for q in g), p["x0"]), min(max(q["x1"] for q in g), p["x1"])
            nar = min(p["x1"] - p["x0"], max(q["x1"] for q in g) - min(q["x0"] for q in g))
            if a1 - a0 > 0.3 * max(nar, 1): g.append(p); continue
        groups.append([p])
    out = []
    for i, g in enumerate(groups):
        c = sum(q["cx"] for q in g) / len(g)
        x0 = 0 if i == 0 else int(round((sum(q["cx"] for q in groups[i - 1]) / len(groups[i - 1]) + c) / 2))
        x1 = W if i == len(groups) - 1 else int(round((c + sum(q["cx"] for q in groups[i + 1]) / len(groups[i + 1])) / 2))
        out.append((g, x0, x1))
    return out

def _shadow_ratio(cy, chk, cam, H):
    """발밑 타원의 세로 ÷ 가로 = 바닥을 내려다보는 각의 사인(카메라 높이·지평선에서). 0.08~0.5."""
    vh = ((chk or {}).get("지평선") or {}).get("화면y")
    sh = ((chk or {}).get("화면") or [None, H])[1] or H
    vf = (cam or {}).get("세로화각") or ((chk or {}).get("카메라") or {}).get("세로화각") or 40.0
    fp = (H / 2) / math.tan(math.radians(float(vf)) / 2)
    if vh is None:
        pit = (cam or {}).get("숙임각") or ((chk or {}).get("카메라") or {}).get("숙임각") or 0.0
        vh = H / 2 - fp * math.tan(math.radians(float(pit)))
    else: vh = vh * H / sh
    return max(0.08, min(0.5, math.sin(max(0.0, math.atan((cy - vh) / fp)))))

def _ellipse(W, H, cx, cy, rw, rh, deg):
    import numpy as np
    m = np.zeros((H, W), bool); R = int(rw + 2)
    x0, x1, y0, y1 = max(0, int(cx - R)), min(W, int(cx + R + 1)), max(0, int(cy - R)), min(H, int(cy + R + 1))
    if x0 >= x1 or y0 >= y1: return m
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); dx, dy = xx - cx, yy - cy
    a = math.radians(deg); u = dx * math.cos(a) + dy * math.sin(a); v = -dx * math.sin(a) + dy * math.cos(a)
    m[y0:y1, x0:x1] = (u / max(rw, 1)) ** 2 + (v / max(rh, 1)) ** 2 <= 1.0
    return m

def _front_fill(f):
    """앞가림(실루엣 중 가구가 앞인 곳)을 열마다 위·아래 끝 사이로 채우고 3픽셀 넓힘 — 그린 인물이 인형보다 조금 넓어도 가구 뒤로 들어가게."""
    import numpy as np
    if f is None or not f.any(): return f
    g = f.copy(); cols = np.nonzero(f.any(0))[0]
    top = f.argmax(0); bot = f.shape[0] - 1 - f[::-1].argmax(0)
    for x in cols: g[top[x]:bot[x] + 1, x] = True
    return _grow(g, 3)

def _label(m):
    """이어진 덩어리 번호 매기기(8방향) → (번호 그림, 개수). 사이파이가 있으면 그것, 없으면 3배 줄여 넓이 우선 찾기(그림 프로그램 밖 꾸러미 없이)."""
    import numpy as np
    try:
        from scipy import ndimage
        return ndimage.label(m, structure=np.ones((3, 3), int))
    except Exception: pass
    k = 3; H, W = m.shape; h, w = (H + k - 1) // k, (W + k - 1) // k
    pad = np.zeros((h * k, w * k), bool); pad[:H, :W] = m
    sm = pad.reshape(h, k, w, k).any((1, 3)); lab = np.zeros((h, w), np.int32); n = 0
    for y0, x0 in zip(*np.nonzero(sm)):
        if lab[y0, x0]: continue
        n += 1; st = [(y0, x0)]; lab[y0, x0] = n
        while st:
            y, x = st.pop()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w and sm[yy, xx] and not lab[yy, xx]: lab[yy, xx] = n; st.append((yy, xx))
    full = np.repeat(np.repeat(lab, k, 0), k, 1)[:H, :W]
    return np.where(m, full, 0), n

def _doll_persons(chk, W, H):
    """검수 → 인형별 가로 범위·머리폭·꼭대기·발 y(화면 크기 W×H 로 맞춤)."""
    sw, sh = ((chk or {}).get("화면") or [W, H])[:2]; kx, ky = W / sw, H / sh
    persons, J = [], (chk or {}).get("관절") or {}
    for pid, v in ((chk or {}).get("인물") or {}).items():
        if v.get("화면점유") is not None and v["화면점유"] < 0.0002: continue   # 점경 인물(0.1%)도 짝짓기 대상
        xs = [p[0] * kx for p in ((J.get(pid) or {}).get("점") or {}).values()]
        hc = v.get("머리가운데"); hw = (v.get("머리폭px") or 100) * kx
        if hc: xs += [hc[0] * kx - hw / 2, hc[0] * kx + hw / 2]
        f = v.get("발")
        if f: xs.append(f[0] * kx)
        if not xs: continue
        x0, x1 = max(0.0, min(xs) - 0.25 * hw), min(float(W), max(xs) + 0.25 * hw)
        if x1 <= x0: continue
        persons.append({"id": pid, "cx": (x0 + x1) / 2, "x0": x0, "x1": x1, "머리폭": hw, "꼭대기": (v.get("머리꼭대기") or [0, None])[1], "발y": (f or [0, None])[1]})
    return persons

PART_MIN = 0.002   # 사람 덩어리 최소 면적(화면 대비) — 이보다 작은 조각은 잡물
FEET_BAND = 0.14   # 사람 덩어리 아래 이 비율 안의 닫힌 흰 구멍(흰 운동화 안쪽)은 사람으로 채움

def _fill_feet(c):
    """(2026-12-01 0110 실제 그림 시험: 흰 운동화 안쪽이 흰 바탕과 같은 색이라 흰색 기준 오리기에서 빠져 신발이 사라지고 발 끝 줄이 바짓단으로 올라감)
    덩어리 아래 FEET_BAND 안에서 바깥과 이어지지 않은 구멍만 채운다(팔과 몸 사이 같은 위쪽 틈은 그대로)."""
    import numpy as np
    from PIL import Image, ImageDraw
    ys, xs = np.nonzero(c)
    if not len(ys): return c
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    sub = np.pad(c[y0:y1 + 1, x0:x1 + 1], 1)
    im = Image.fromarray(np.where(sub, 255, 0).astype(np.uint8)).copy(); ImageDraw.floodfill(im, (0, 0), 128)   # copy: fromarray 판은 floodfill 이 안 먹힘
    holes = np.asarray(im) == 0
    band = int(round((1 - FEET_BAND) * (y1 - y0 + 1))) + 1; holes[:band] = False
    out = c.copy(); out[y0:y1 + 1, x0:x1 + 1] |= holes[1:-1, 1:-1]
    # 외곽선이 끊긴 흰 신발: 발 띠 안의 조각(신발 한 짝씩)마다 줄별로 왼쪽 끝~오른쪽 끝을 채움(두 발 사이 틈은 조각이 달라 그대로)
    by0 = y0 + band - 1
    if by0 <= y1:
        fb = out[by0:y1 + 1]; lab_, n_ = _label(fb)
        for i in range(1, n_ + 1):
            sm = lab_ == i
            for r_ in np.nonzero(sm.any(1))[0]:
                xx = np.nonzero(sm[r_])[0]; fb[r_, xx.min():xx.max() + 1] = True
        out[by0:y1 + 1] = fb
    return out

def ep_people_parts(a, persons, W, H, bottom_ok=False, people=None):
    """(2026-12-01 0110 k04a 원인 확정: 큐원이 인형(화면 20%)을 따르지 않고 사람을 70% 크기로 온전히 그렸는데, 인형 둘레로 오려 허리 아래·등만 남김)
    흰 바탕 그림에서 실제로 그려진 사람을 사람별로 가른다: 흰색이 아닌 덩어리 중 사람다운 큰 것(화면 세 변 이상에 닿지 않고 화면 60% 미만)을
    인물 수만큼 고르고, 붙어 있으면 가운데 기둥(가장 덜 칠해진 세로줄)에서 나눈 뒤, 좌우 순서로 인형과 짝짓는다. → [(인형, 마스크)] 또는 None.
    bottom_ok(2026-12-01 0330, 허리 컷): 발이 화면 밖인 컷은 사람이 화면 아래 끝에 걸치는 것이 정상 — 아래 끝 닿음은 모서리로 세지 않음."""
    import numpy as np
    m = a > 0.5
    if not persons or not m.any(): return None
    lab, n = _label(m)
    if not n: return None
    areas = np.bincount(lab.ravel(), minlength=n + 1)
    strict, loose = [], []
    for i in range(1, n + 1):
        if areas[i] < PART_MIN * W * H or areas[i] > 0.6 * W * H: continue
        ys, xs = np.nonzero(lab == i)
        edges = int(ys.min() <= 1) + int(ys.max() >= H - 2 and not bottom_ok) + int(xs.min() <= 1) + int(xs.max() >= W - 2)
        if edges >= 2: continue   # 땅·벽·건물처럼 화면 모서리에 걸친 것
        hh, ww = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
        if hh >= 1.1 * ww: strict.append((int(areas[i]), lab == i))   # 사람 한 명은 세로로 긺
        elif hh >= 0.55 * ww: loose.append((int(areas[i]), lab == i))   # 붙은 두 사람일 수 있음 — 모자랄 때만
    comps = [c for _, c in sorted(strict, key=lambda t: -t[0])[:len(persons)]]
    if len(comps) < len(persons) and loose: comps += [c for _, c in sorted(loose, key=lambda t: -t[0])[:1]]
    if not comps: return None
    while len(comps) < len(persons):   # 두 사람이 붙어 한 덩어리 → 가장 넓은 덩어리를 뼈대 가까운 쪽으로(뼈대가 없으면 가운데 기둥에서) 나눔
        wi = max(range(len(comps)), key=lambda i: np.ptp(np.nonzero(comps[i].any(0))[0]))
        if callable(people):   # 붙은 덩어리가 있을 때만 자세 인식을 돌림(발 단계 — 머리 단계는 이미 찾은 사람을 받음)
            try: people = people()
            except Exception as e: print("  뼈대 나눔용 자세 인식 실패", str(e)[:150], flush=True); people = None
        sp = _skel_split(comps[wi], people, min(2, len(persons) - len(comps) + 1)) if people else None
        if sp: comps.pop(wi); comps += sp; continue
        # 2026-12-01 본편 4차(k06d 원인 확정: 가로 0.34 세로줄이 얼굴을 지나고 잘린 반쪽이 다른 인형 머리 자리로 옮겨 붙음): 뼈대로 못 나누면
        # 가운데 기둥에서 세로로 자르지 않는다 — 사람 몸을 가르는 세로 이음선이 됨. None → 부른 쪽이 한 덩어리 그대로 붙이고 「인물 수 모자람」으로 다시 그림.
        return None
    # 떨어진 조각 붙이기(0110 실제 그림: 새댁 흰 운동화가 발목에서 끊겨 작은 조각으로 떨어져 버려짐) — 사람 덩어리 상자(아래로 키의 10%·옆으로 폭의 10% 넓힘) 안에 든 작은 조각은 그 사람 것
    chosen = np.zeros(m.shape, bool)
    for c in comps: chosen |= c
    rest = lab * (~chosen)
    for i in np.unique(rest):
        if i == 0: continue
        ys, xs = np.nonzero(rest == i); cy_, cx_ = ys.mean(), xs.mean()
        for c in comps:
            cy0, cx0 = np.nonzero(c.any(1))[0], np.nonzero(c.any(0))[0]
            hh, ww = cy0[-1] - cy0[0], cx0[-1] - cx0[0]
            if cy0[0] <= cy_ <= cy0[-1] + 0.1 * hh and cx0[0] - 0.1 * ww <= cx_ <= cx0[-1] + 0.1 * ww and len(ys) < 0.2 * c.sum():
                c |= (rest == i); break
    comps = [_fill_feet(c) for c in comps]
    comps.sort(key=lambda c: float(np.nonzero(c)[1].mean()))
    ps = sorted(persons, key=lambda p: p["cx"])
    if len(comps) != len(ps): return None
    return list(zip(ps, comps))

# ── 본편 4차 자동 검사(조감독 검수 2026-12-01: 손 없는 소매 k03b·k12b·k09e, 세로줄 k06d·k12c, 인물 수 k01b·k05d) ─────────
EP_SKIN = ((5.0, 40.0), (0.08, 0.5), 0.72)   # 살색: 색상 5~40도, 채도 0.08~0.5, 밝기 0.72 이상
SKIN_NEAR = 0.06    # 사람 덩어리에서 이 거리(화면 가로 대비) 안의 살색 조각은 그 사람 손으로 붙임
SEAM_RUN = 0.12     # 인물 자리 가장자리가 같은 세로줄에 화면 높이의 12% 넘게 이어지면 「세로 이음선」
HAND_R = 0.06       # 인형 손목에서 이 반지름(화면 높이 대비) 안에 살색이 없으면 「손 없음」

def _skin(a):
    import numpy as np
    h, s_, v = _hsv(a)
    return (h >= EP_SKIN[0][0]) & (h <= EP_SKIN[0][1]) & (s_ >= EP_SKIN[1][0]) & (s_ <= EP_SKIN[1][1]) & (v >= EP_SKIN[2])

def ep_skin_attach(im, a, parts, W):
    """오린 사람 덩어리 곁의 떨어진 살색 조각(손)을 그 사람 덩어리에 붙임 → (새 투명도, 붙인 화소 수).
    원인(k03b·k12b): 인물 분리 마스크가 흰 바탕 가까운 밝은 손을 바탕으로 버려 소매가 자로 자른 듯 끝남."""
    import numpy as np
    if not parts: return a, 0
    arr = np.asarray(im.convert("RGB")); nonw = arr.min(-1) < 238
    used = np.zeros(a.shape, bool)
    for t in parts: used |= t[1]
    cand = nonw & ~used & _skin(arr)
    if not cand.any(): return a, 0
    lab, n = _label(cand); added = 0; r = max(4, int(SKIN_NEAR * W))
    grown = [(_grow(t[1], r), t) for t in parts]
    for i in range(1, n + 1):
        c = lab == i; k = int(c.sum())
        if k < 30 or k > 0.02 * a.size: continue   # 손 크기 조각만
        for g_, t in grown:
            if (g_ & c).any():
                t[1][c] = True; a = np.where(c, 1.0, a).astype(np.float32); added += k; break
    return a, added

def ep_seam_check(mask):
    """인물 자리(bool)의 가장자리 중 같은 x 에 길게 이어진 세로 직선 → {"걸림", "최대줄px", "x"}. 화면 끝(양옆 3px)은 뺌."""
    import numpy as np
    H, W = mask.shape
    edge = np.zeros((H, W), bool); edge[:, 1:] = mask[:, 1:] != mask[:, :-1]
    edge[:, :3] = False; edge[:, W - 3:] = False
    best, bx = 0, None
    for x in np.nonzero(edge.sum(0) >= SEAM_RUN * H)[0]:
        col = edge[:, x].astype(np.int8); d = np.diff(np.concatenate(([0], col, [0])))
        st, en = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
        run = int((en - st).max()) if len(st) else 0
        if run > best: best, bx = run, int(x)
    return {"걸림": best >= SEAM_RUN * H, "최대줄px": best, "x": bx}

def ep_hand_check(img, chk, front=None):
    """인형 손목(관절 4·7)이 화면 안이고 가구에 안 가렸는데 그 둘레에 살색이 없으면 「손 없음」 → {"걸림", "없음": [..], "봄": n}."""
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(img).convert("RGB")) if isinstance(img, str) else np.asarray(img)[..., :3]
    H, W = a.shape[:2]; sk = _skin(a); fr = _mask_of(front, W, H) if front else None
    sw, sh = ((chk or {}).get("화면") or [W, H])[:2]; kx, ky = W / sw, H / sh; r = max(6, int(HAND_R * H))
    miss, seen = [], 0
    for pid, v in ((chk or {}).get("관절") or {}).items():
        if pid in EP_THING: continue
        if (((chk or {}).get("인물") or {}).get(pid) or {}).get("화면점유", 1) < 0.01: continue
        for j in ("4", "7"):
            pt = (v.get("점") or {}).get(j)
            if not pt: continue
            x, y = int(pt[0] * kx), int(pt[1] * ky)
            if not (r <= x < W - r and r <= y < H - r): continue
            if fr is not None and fr[y, x]: continue
            seen += 1
            if not sk[y - r:y + r, x - r:x + r].any(): miss.append(f"{pid} {'오른' if j == '4' else '왼'}손")
    return {"걸림": bool(miss), "없음": miss, "봄": seen}

def ep_count_people(img, chk):
    """흰 바탕 그림에서 그린 사람 수(자세 인식 몸 점 5개 이상) vs 사람 인형 수(화면 1% 이상) → {"그림", "인형", "걸림"}. 자세 인식이 안 되면 None."""
    try:
        import framefit
        ppl = framefit.find_people(img)[0] or []
    except Exception: return None
    n = sum(1 for p in ppl if len(p.get("점") or {}) >= 5)
    if n == 0: return None   # 0명은 자세 인식이 못 돈 것으로 봄(그림 프로그램 없음·실패) — 판단 못 함
    dolls = [pid for pid, v in ((chk or {}).get("인물") or {}).items() if pid not in EP_THING and (v.get("화면점유") or 0) >= 0.01]
    return {"그림": n, "인형": len(dolls), "걸림": n < len(dolls)}

EP_SAFE = 0.05      # 얼굴 안전 여백(화면 가로 대비)
HEAD_FIT_SCALE = (0.8, 1.25)   # 머리 맞춤 배율 한도(머리 크기 비로 키우고 줄이는 몫 — 넘으면 한도로)
HEAD_FIT_MAX = 0.3             # 그린 머리와 인형 머리가 화면 높이의 이 비율보다 멀면 옮기지 않음(사람을 잘못 짝지었을 수 있음)

def _drawn_head(m, people, W, H, hw_doll):
    """덩어리 m 안에 머리 점이 든 사람(framefit) → {"x","y","크기","근거"}. 없으면 덩어리 꼭대기에서 머리 폭만큼 내려온 띠의 가운데(크기 없음)."""
    import numpy as np
    best = None
    try:
        import framefit
        if callable(people): people = people()
        mg = _grow(m, max(4, int(0.01 * W)))
        for pp in people or []:
            h = framefit.head_of(pp)
            if not h: continue
            xi, yi = int(round(h["x"])), int(round(h["y"]))
            if 0 <= xi < W and 0 <= yi < H and mg[yi, xi] and (best is None or h["크기"] > best["크기"]): best = dict(h, 근거="자세 인식 머리")
    except Exception: pass
    if best: return best
    rows = np.nonzero(m.any(1))[0]
    if not len(rows): return None
    t0 = int(rows[0]); band = m[t0:t0 + max(4, int(0.6 * hw_doll))]
    xs = np.nonzero(band)[1]
    return {"x": float(xs.mean()), "y": t0 + 0.5 * hw_doll, "크기": None, "근거": "덩어리 꼭대기(머리 못 찾음)"} if len(xs) else None

def _head_fit(im, a, m, p, chk, people, W, H, kx, ky, warn):
    """발이 화면 밖인 사람 한 명: 그린 머리를 인형 머리 가운데·크기에 맞춰 옮김 → (기록, RGBA 층 float)."""
    import numpy as np
    from PIL import Image
    v = ((chk or {}).get("인물") or {}).get(p["id"]) or {}
    hc = v.get("머리가운데"); hw = float(v.get("머리폭px") or p.get("머리폭") or 100) * kx
    ab = a * m
    L = np.dstack([np.asarray(im).astype(np.float32), ab * 255.0])
    r = {"인물": [p["id"]], "맞춤": "머리 자리 · 사람별", "배율": 1.0, "옮김px": [0, 0]}
    dh = _drawn_head(m, people, W, H, hw)
    if not hc or dh is None:
        r["맞춤"] = "그대로(머리 자리 모름) · 사람별"; return r, L
    tx, ty = float(hc[0]) * kx, float(hc[1]) * ky
    # 2026-12-01 조감독 검수(k05b k09f k10g 얼굴이 틀에 걸림): 얼굴이 보이는 사람(카메라와시선각 < 125도)의 머리가 화면 안에 가운데를 두고
    # 가장자리에 걸리면 머리 상자가 화면 가로 5% 안쪽에 들게 옮김(배치 「가장자리에 작게」를 화면 끝 걸침으로 푼 것 — 근본은 3D 배치 안전 여백)
    tx0 = tx
    if 0 <= tx <= W and float(v.get("카메라와시선각") or 0) < 125:
        mg = EP_SAFE * W
        tx = min(max(tx, mg + hw / 2), W - mg - hw / 2) if W - 2 * mg > hw else tx
    s = 1.0
    if dh.get("크기"): s = min(max(hw / float(dh["크기"]), HEAD_FIT_SCALE[0]), HEAD_FIT_SCALE[1])
    ys, xs = np.nonzero(m); bot, top, lef, rig = int(ys.max()), int(ys.min()), int(xs.min()), int(xs.max())
    at_b, at_l, at_r = bot >= H - 3, lef <= 2, rig >= W - 3
    if at_b or at_l or at_r: s = max(s, 1.0)   # 화면 끝에 걸친 사람은 줄이면 끝에서 떨어져 빈틈이 남음 — 키우기만
    dx, dy = tx - dh["x"] * s, ty - dh["y"] * s   # 새 좌표 = 옛 좌표 × s + (dx, dy)
    if at_b: dy = max(dy, (H - 1) - bot * s)      # 아래 끝에 걸친 사람은 위로 떠오르지 않게
    if at_l: dx = min(dx, -lef * s)
    if at_r: dx = max(dx, (W - 1) - rig * s)
    off = math.hypot(dh["x"] - tx, dh["y"] - ty) / H
    r.update({"그린머리": [round(dh["x"], 1), round(dh["y"], 1)], "인형머리": [round(tx, 1), round(ty, 1)], "머리근거": dh["근거"], "머리어긋남%": round(100 * off, 1)})
    if abs(tx - tx0) > 0.5: r["안전여백옮김px"] = round(tx - tx0, 1)
    if off > HEAD_FIT_MAX:
        warn.append(f"{p['id']}: 그린 머리가 인형 머리에서 화면 높이의 {off * 100:.0f}% 떨어짐 — 짝을 잘못 지었을 수 있어 옮기지 않음")
        r["맞춤"] = "그대로(머리가 너무 멂) · 사람별"; return r, L
    if abs(s - 1) < 1e-3 and abs(dx) < 0.5 and abs(dy) < 0.5: return r, L
    Li = Image.fromarray(np.clip(L, 0, 255).astype(np.uint8), "RGBA").transform((W, H), Image.AFFINE, (1 / s, 0, -dx / s, 0, 1 / s, -dy / s), resample=Image.BICUBIC)
    r.update({"배율": round(s, 3), "옮김px": [round(tx - dh["x"], 1), round(ty - dh["y"], 1)], "끝걸침": [k for k, b in (("아래", at_b), ("왼쪽", at_l), ("오른쪽", at_r)) if b]})
    return r, np.asarray(Li).astype(np.float32)

def _people_grade(lay, plate, bp, W, H):
    """인물 층(lay RGBA float, 제자리 수정)에 배경판과 같은 시간대 색 기울임. 시간대는 배경판 이름(s01L-배경-<장소>-<시간대>-<컷>)에서,
    창빛 지도는 같은 컷 3D 배경색 그림(배경카메라.json 옆)에서. 주문 「인물색보정」이 거짓이면 끔. → 건 시간대 또는 None."""
    import numpy as np
    if (bp or {}).get("인물색보정") is False: return None
    try:
        import bg_orders
        t = bg_orders.time_of({"id": os.path.splitext(os.path.basename(plate or ""))[0]})
        if not bg_orders.TIME_GRADE.get(bg_orders.TIME_ALIAS.get(t, t)): return None
        glow = None; cp = (bp or {}).get("배경카메라")
        if cp and cp.endswith("_배경카메라.json") and os.path.exists(cp[:-len("_배경카메라.json")] + "_배경색.png"):
            from PIL import Image
            import sky_gen
            ci = Image.open(cp[:-len("_배경카메라.json")] + "_배경색.png").convert("RGB").resize((W, H), Image.NEAREST)
            cam = _load_json(cp) or {}
            wm = np.asarray(sky_gen.하늘마스크_색(ci)) > 127
            if not cam.get("야외") and wm.any(): glow = bg_orders.window_glow(wm)
        lay[..., :3] = bg_orders.grade_arr(lay[..., :3], t, glow)
        return t + (" · 창빛" if glow is not None else "")
    except Exception as e:
        print("  인물 층 색 기울임 실패", str(e)[:150], flush=True); return None

def ep_whitecomp(dst, plate, front_path, chk_path, bp=None, shade=COMP_SHADE, people=None):
    """「다」 마무리: 흰 바탕 인물 그림을 오려, 인물마다 발 닿는 점·인형 키에 맞춰 옮기고 키운 뒤 배경판 위에 합성.
    앞가림 자리는 배경판(가구)이 이김. 발밑 그림자는 바닥 면 안에서만(바닥마스크), 바닥을 내려다보는 각에 맞춘 납작한 타원.
    원래 그림은 <id>_흰바탕.png(다시 돌면 늘 이것에서 다시 만듦). 기록은 <id>.json 「흰바탕합성」.
    people(2026-12-01 0330): 흰 바탕 그림에서 찾은 사람(framefit.fit 「사람」) — 발이 화면 밖인 컷에서 머리 자리·크기 맞춤에 씀.
    합성한 인물 자리는 <id>_인물자리.png 로 남김(배경판 대조가 인형 둘레 밖으로 나간 사람 몸을 배경판 어긋남으로 세지 않게)."""
    import numpy as np
    from PIL import Image
    bp = bp or {}
    pre = dst[:-4] + "_흰바탕.png"
    src = pre if os.path.exists(pre) else dst
    im = Image.open(src).convert("RGB"); W, H = im.size
    if src == dst: im.save(pre)
    P = np.asarray(Image.open(plate).convert("RGB").resize((W, H), Image.LANCZOS)).astype(np.float32)
    a, how = _alpha_of(im, white_only=bool(bp.get("소품만")))
    peeled = 0
    if bp.get("흰테깎기", True):   # 2026-12-01 0330: 사람 가장자리 흰 테·흰 조각 깎기(합성 1 휴대폰 옆 흰 조각)
        a, im, peeled = _white_fringe(a, im)
    keep = ep_keep_region(bp, W, H)
    if people is None and os.path.exists(pre):
        import functools
        @functools.lru_cache(None)
        def people():   # 붙은 두 사람을 나눌 때·머리를 못 받았을 때만 부름(한 번만 돌림)
            import framefit
            return framefit.find_people(pre)[0]
    cut_px = 0.0
    chk = _load_json(chk_path) if chk_path else None
    cam = _load_json(bp.get("배경카메라")) if bp.get("배경카메라") else None
    floor = _mask_of(bp.get("바닥마스크"), W, H)
    full = _mask_of(bp.get("인형전체마스크"), W, H)
    warn, rec_p = [], {}
    if cam is None: warn.append("배경카메라.json 없음 — 발 닿는 점은 검수 「발」로")
    if floor is None: warn.append("바닥마스크 없음 — 그림자를 바닥으로 제한 못 함·발 바닥 판정 못 함")
    sw, sh = ((chk or {}).get("화면") or [W, H])[:2]; kx, ky = W / sw, H / sh
    cont = ep_contacts(chk, cam, W, H) if chk else {}
    persons = _doll_persons(chk, W, H)
    lay = np.zeros((H, W, 4), np.float32)   # 옮긴 인물들(색 + 투명도), 먼 사람부터 덮음
    shadow = np.zeros((H, W), bool)
    order = []
    # 2026-12-01 정식 길(점경 단계): 모든 인물의 발이 화면 안이면 흰 바탕에서 실제로 그린 사람을 사람별 덩어리로 통째로 오려, 인형 키에 맞춰 배율 제한 없이 줄이고 늘려
    # 발 닿는 점에 붙인다. 인형 둘레 밖 버림은 고르지 않은 덩어리(다른 것·잡물)를 버리는 것으로 대신하고 사람 몸은 자르지 않는다. 원경은 크게 그려 줄이는 것이 정상.
    parts = None
    feet_all = bool(persons) and all((cont.get(p["id"]) or {}).get("화면안") and (cont.get(p["id"]) or {}).get("점") for p in persons)
    if persons and cam is not None and not bp.get("소품만") and feet_all:
        parts = ep_people_parts(a, persons, W, H, people=people)
    elif persons and chk and not bp.get("소품만") and not feet_all and not bp.get("옛오리기"):
        # 2026-12-01 0330 정식 길(머리 단계): 발이 화면 밖인 컷(허리·가슴 컷). 원인(0230 k12e): 큐원이 두 사람을 인형보다 70~100픽셀 왼쪽 위에 그렸고,
        # 옛 길은 그대로 두고 인형 둘레(+60픽셀) 밖을 버려 신랑·새댁 등이 세로로 잘림 + 흰 바탕 검사 「배경 그려짐 8~11%」 + 따름 「머리자리 11~15%」로 3번 모두 다시 그림.
        # → 사람별 덩어리를 통째로 오려 그린 머리를 인형 머리 자리·크기에 맞춰 옮긴다(아래·옆 끝에 걸친 사람은 끝에서 떨어지지 않게).
        parts = ep_people_parts(a, persons, W, H, bottom_ok=True, people=people)
        if parts: parts = [(p, m, "머리") for p, m in parts]
    if parts and len(parts[0]) == 2: parts = [(p, m, "발") for p, m in parts]
    skin_px = 0
    if parts and bp.get("손붙이기", True):   # 2026-12-01 본편 4차: 떨어진 살색 손 조각을 사람 덩어리에 붙임(손 없는 소매)
        a, skin_px = ep_skin_attach(im, a, parts, W)
    if parts:
        how += "·사람별 덩어리"
        used = np.zeros((H, W), bool)
        for p, m, _k in parts: used |= m
        cut_px = float(((a > 0.5) & ~used).mean())
        if cut_px > 0.005: warn.append(f"사람이 아닌 덩어리 {cut_px * 100:.1f}% 를 버림(흰 바탕 단계에서 그린 잡물)")
        for p, m, kind in parts:
            if kind == "머리":
                r, L = _head_fit(im, a, m, p, chk, people, W, H, kx, ky, warn)
                order.append((p.get("발y") or H, L, r)); rec_p[p["id"]] = r; continue
            c = cont[p["id"]]; cx, cy = c["점"]; ab = np.maximum(a * m, m & (a <= 0.5))   # 채운 신발 안쪽은 불투명
            rows = np.nonzero(m.any(1))[0]; top_p, bot_p = int(rows[0]), int(rows[-1])
            top_d = None
            if full is not None:
                fb = full[:, max(0, int(p["x0"])):max(int(p["x0"]) + 1, int(p["x1"]))]; fr = np.nonzero(fb.any(1))[0]
                if len(fr): top_d = float(fr[0])
            if top_d is None and p.get("꼭대기") is not None: top_d = p["꼭대기"] * ky
            s = (cy - top_d) / (bot_p - top_p) if (top_d is not None and bot_p - top_p > 8 and cy > top_d) else 1.0
            if not COMP_SCALE[0] <= s <= COMP_SCALE[1]:
                warn.append(f"{p['id']}: 키 배율 {s:.2f} — 인형보다 {'크게' if s < 1 else '작게'} 그려 통째로 {'줄여' if s < 1 else '키워'} 붙임(경고만)")
            foot = m[max(top_p, bot_p - max(3, int(0.02 * (bot_p - top_p)))):bot_p + 1]
            xs_ = np.nonzero(foot)[1]; fx = float(xs_.mean()) if len(xs_) else float(np.nonzero(m)[1].mean()); fy = float(bot_p)
            r = {"인물": [p["id"]], "맞춤": "발 닿는 점 · 사람별" + (" · 앉음" if c.get("앉음") else ""), "배율": round(s, 3), "옮김px": [round(cx - fx, 1), round(cy - fy, 1)],
                 "닿는점": [round(cx, 1), round(cy, 1)], "바닥판정": c.get("판정"), "근거": c.get("근거"), "그린키px": bot_p - top_p}
            if floor is not None:
                yi, xi = int(min(max(cy, 0), H - 1)), int(min(max(cx, 0), W - 1))
                r["바닥판정"] = "바닥 위" if bool(floor[max(0, yi - 4):yi + 5, max(0, xi - 4):xi + 5].any()) else "바닥 밖"
            if r["바닥판정"] == "바닥 밖": warn.append(f"{p['id']}: 발 닿는 점({cx:.0f},{cy:.0f})이 바닥마스크 밖 — 3D 배치 확인")
            L = Image.fromarray(np.dstack([np.asarray(im).astype(np.float32), ab * 255.0]).astype(np.uint8), "RGBA")
            if s < 0.8:   # 크게 줄일 때는 미리 곱한 투명도로 란초스 축소(옮기기 변환만 쓰면 선이 계단지고 흰 테가 남음)
                bx = m.any(0).nonzero()[0]; by = rows; x0_, y0_, x1_, y1_ = int(bx[0]), int(by[0]), int(bx[-1]) + 1, int(by[-1]) + 1
                cr = L.crop((x0_, y0_, x1_, y1_)).convert("RGBa")
                sm = cr.resize((max(1, round((x1_ - x0_) * s)), max(1, round((y1_ - y0_) * s))), Image.LANCZOS).convert("RGBA")
                L2 = Image.new("RGBA", (W, H), (0, 0, 0, 0)); L2.paste(sm, (int(round(cx + (x0_ - fx) * s)), int(round(cy + (y0_ - fy) * s))))
                L = L2
            else: L = L.transform((W, H), Image.AFFINE, (1 / s, 0, fx - cx / s, 0, 1 / s, fy - cy / s), resample=Image.BICUBIC)
            order.append((cy, np.asarray(L).astype(np.float32), r))
            fw = float(xs_.max() - xs_.min()) * s if len(xs_) else 0.0
            rw = max(0.75 * fw, 0.5 * p["머리폭"]); rh = rw * _shadow_ratio(cy, chk, cam, H)
            shadow |= _ellipse(W, H, cx, cy - 0.15 * rh, rw, rh, float((cam or (chk or {}).get("카메라") or {}).get("기울기") or 0.0))
            r["그림자"] = {"가로반지름": round(rw, 1), "세로반지름": round(rh, 1)}
            rec_p[p["id"]] = r
        bands = []
    else:
        if keep is not None:   # 옛 길(발이 화면 밖인 컷 등): 인형 둘레 밖은 버림(오리기 모델이 건물·땅을 사람과 한 덩어리로 잡아도)
            cut_px = float(((a > 0.5) & ~keep).mean()); a = a * keep
        if keep is None: warn.append("인형 마스크·인형층 없음 — 인형 둘레 밖을 버리지 못함(큐원이 그린 배경이 남을 수 있음)")
        elif cut_px > 0.02: warn.append(f"오린 그림에서 인형 둘레 밖 {cut_px * 100:.1f}% 를 버림(흰 바탕 단계에서 배경을 그렸음)")
        # 2026-12-01 본편 4차: 사람별로 못 가른 장을 사람 사이 세로 띠로 자르면 몸이 토막 나고 세로 이음선이 생김(k13e·k11a·k06d) → 화면 한 띠로 통째로
        bands = [(persons, 0, W)] if persons else [([], 0, W)]
        if len(persons or []) > 1: warn.append(f"사람별로 못 가름(그린 사람 덩어리 수 ≠ 인형 {len(persons)}) — 자르지 않고 통째로 붙임 · 다시 그릴 대상")
    for grp, x0, x1 in bands:
        band = np.zeros((H, W), bool); band[:, x0:x1] = True
        ab = a * band
        rows = np.nonzero((ab > 0.5).any(1))[0]
        if not len(rows): continue
        top_p, bot_p = int(rows[0]), int(rows[-1])
        cs = [cont.get(p["id"]) or {} for p in grp]
        vis = [(p, c) for p, c in zip(grp, cs) if c.get("화면안") and c.get("점")]
        r = {"인물": [p["id"] for p in grp], "맞춤": "그대로", "배율": 1.0, "옮김px": [0, 0]}
        s, fx, fy, cx, cy = 1.0, 0.0, 0.0, 0.0, 0.0
        if vis and bot_p < H - 3:
            p, c = max(vis, key=lambda t: t[1]["점"][1])   # 앞(화면 아래) 사람의 발 기준
            cx, cy = c["점"]; fy = float(bot_p)
            if floor is None and full is not None and c.get("근거") != "3D 발닿는점":   # 지시: 바닥마스크가 없으면 인형 전체 마스크의 가장 아래 줄을 발 닿는 점으로
                fb0 = full & band; fr0 = np.nonzero(fb0.any(1))[0]
                if len(fr0) and fr0[-1] < H - 3:
                    yb = int(fr0[-1]); xb = np.nonzero(fb0[max(0, yb - 3):yb + 1].any(0))[0]
                    cx, cy = float(xb.mean()), float(yb); c = dict(c, 근거="인형전체마스크 맨 아래 줄(바닥마스크 없음)")
                    warn.append(f"{'·'.join(p_['id'] for p_ in grp)}: 바닥마스크 없음 — 인형 전체 마스크 맨 아래 줄({cx:.0f},{cy:.0f})을 발 닿는 점으로 씀")
            foot = ab[max(top_p, bot_p - max(3, int(0.02 * (bot_p - top_p)))):bot_p + 1]
            xs_ = np.nonzero(foot > 0.5)[1]; fx = float(xs_.mean()) if len(xs_) else float((x0 + x1) / 2)
            if full is not None:
                fb = full & band; fr = np.nonzero(fb.any(1))[0]
                top_d, bot_d = (int(fr[0]), int(fr[-1])) if len(fr) else (None, None)
            else:
                top_d = (p["꼭대기"] * ky) if p.get("꼭대기") is not None else None; bot_d = (p["발y"] * ky) if p.get("발y") is not None else None
            if top_d is not None and bot_d is not None and top_d > 2 and top_p > 2 and bot_d < H - 3 and bot_p - top_p > 8:
                s = (bot_d - top_d) / (bot_p - top_p)
                if not COMP_SCALE[0] <= s <= COMP_SCALE[1]:
                    warn.append(f"{'·'.join(r['인물'])}: 키 배율 {s:.2f} 가 한도 밖 — {min(max(s, COMP_SCALE[0]), COMP_SCALE[1]):.2f} 로 자름(그린 사람 크기가 인형과 많이 다름)")
                    s = min(max(s, COMP_SCALE[0]), COMP_SCALE[1])
            r.update({"맞춤": "발 닿는 점" + (" · 앉음" if c.get("앉음") else ""), "배율": round(s, 3), "옮김px": [round(cx - fx, 1), round(cy - fy, 1)],
                      "닿는점": [round(cx, 1), round(cy, 1)], "바닥판정": c.get("판정"), "근거": c.get("근거")})
            if floor is not None:
                yi, xi = int(min(max(cy, 0), H - 1)), int(min(max(cx, 0), W - 1))
                on = bool(floor[max(0, yi - 4):yi + 5, max(0, xi - 4):xi + 5].any())
                r["바닥판정"] = "바닥 위" if on else "바닥 밖"
            if r["바닥판정"] == "바닥 밖": warn.append(f"{'·'.join(r['인물'])}: 발 닿는 점({cx:.0f},{cy:.0f})이 바닥마스크 밖 — 3D 배치 확인")
            if abs(cy - fy) > 0.15 * H or abs(cx - fx) > 0.15 * W: warn.append(f"{'·'.join(r['인물'])}: 크게 옮김 {r['옮김px']}px — 그린 자리가 배치와 많이 다름")
        elif vis: r["맞춤"] = "그린 발이 화면 아래 끝에 닿음 — 그대로"
        else: r["맞춤"] = "발이 화면 밖 — 그대로(화면 맞춤은 머리 크기로)"
        rgba = np.dstack([np.asarray(im).astype(np.float32), ab * 255.0]).astype(np.uint8)
        L = Image.fromarray(rgba, "RGBA")
        if r["맞춤"].startswith("발 닿는 점") and (abs(s - 1) > 1e-3 or abs(cx - fx) > 0.5 or abs(cy - fy) > 0.5):
            L = L.transform((W, H), Image.AFFINE, (1 / s, 0, fx - cx / s, 0, 1 / s, fy - cy / s), resample=Image.BICUBIC)
        La = np.asarray(L).astype(np.float32)
        order.append((cy if r["맞춤"].startswith("발 닿는 점") else bot_p, La, r))
        if r["맞춤"].startswith("발 닿는 점"):   # 그림자: 발 폭(옮긴 뒤) × 0.75, 머리 폭 × 0.5 보다 작지 않게
            fw = (float(xs_.max() - xs_.min()) * s if len(xs_) else 0.0)
            rw = max(0.75 * fw, 0.5 * max(q["머리폭"] for q in grp)) / 1.0
            rh = rw * _shadow_ratio(cy, chk, cam, H)
            e = _ellipse(W, H, cx, cy - 0.15 * rh, rw, rh, float((cam or (chk or {}).get("카메라") or {}).get("기울기") or 0.0))
            r["그림자"] = {"가로반지름": round(rw, 1), "세로반지름": round(rh, 1)}
            shadow |= e
        rec_p["·".join(r["인물"]) or "전체"] = r
    for _, La, _r in sorted(order, key=lambda t: t[0]):   # 먼(화면 위) 사람부터
        al = La[..., 3:4] / 255.0
        lay[..., :3] = La[..., :3] * al + lay[..., :3] * (1 - al); lay[..., 3:4] = al + lay[..., 3:4] * (1 - al)
    tg = _people_grade(lay, plate, bp, W, H)   # 2026-12-01 0330: 배경판과 같은 시간대 색 기울임을 인물 층에도(인물이 배경보다 떠 보이지 않게)
    fa = _front_fill(_mask_of(front_path, W, H)) if front_path else None
    A = lay[..., 3]
    if keep is not None and not parts: A = A * keep   # 옛 길: 옮긴 뒤에도 인형 둘레 밖은 배경판(사람별 길은 사람 몸을 자르지 않음)
    if fa is not None: A = A * (~fa)
    if floor is not None: shadow &= floor   # 벽으로 번지지 않게 바닥 면에서만
    if fa is not None: shadow &= ~fa
    B = P.copy(); B[shadow] *= shade
    out = lay[..., :3] * A[..., None] + B * (1 - A[..., None])
    Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8)).save(dst)
    try: Image.fromarray(np.where(_grow(A > 0.5, 3), 255, 0).astype(np.uint8)).save(dst[:-4] + "_인물자리.png")
    except Exception as e: warn.append("인물자리 저장 실패 " + str(e)[:80])
    rec = {"오리기": how, "인물면적": round(float((A > 0.5).mean()), 3), "그림자": int(sum(1 for r in rec_p.values() if r.get("그림자"))),
           "그림자면적": round(float(shadow.mean()), 4), "인물": rec_p, "경고": warn, "배경판": plate, "바닥마스크": bool(floor is not None), "배경카메라": bool(cam is not None),
           "남길영역": keep is not None, "버린면적": round(cut_px, 4), "인물색보정": tg, "흰테깎음px": peeled, "손붙임px": skin_px}
    _ep_mark(dst, "흰바탕합성", rec)
    return rec

def ep_comp_line(r):
    """오려 합성 기록 한 줄(실행 기록용)."""
    ps = "; ".join(f"{k} {v.get('맞춤')} 배율 {v.get('배율')} 옮김 {v.get('옮김px')}" + (f" {v.get('바닥판정')}" if v.get("바닥판정") else "") for k, v in (r.get("인물") or {}).items())
    return f"{r.get('오리기')} · {ps or '인물 없음'} · 그림자 {r.get('그림자')}" + (f" · 경고 {r['경고']}" if r.get("경고") else "")

def ep_plate_for(j):
    """이 장의 배경판 경로. 「배경판공유」면 원판을 이 컷 카메라로 비튼 사본(임시\\배경판공유\\<id>.png)."""
    bp = j.get("배경판") or {}; plate = bp.get("배경판"); sh = bp.get("공유") or {}
    if not (sh and sh.get("원판카메라") and bp.get("배경카메라")): return plate
    out = os.path.join(ART, "임시", "배경판공유", j["이름"] + ".png")
    if not (os.path.exists(sh["원판카메라"]) and os.path.exists(bp["배경카메라"])):
        print(f"  {j['이름']}: 공유 판 카메라 파일 없음 — 원판을 그대로 씀", flush=True); return plate
    import bg_orders
    cv = bg_orders.warp_plate(plate, sh["원판카메라"], bp["배경카메라"], out)
    if cv < bg_orders.SHARE_COVER: print(f"  {j['이름']}: 공유 판이 화면의 {cv * 100:.1f}% 만 덮음 — 가장자리 늘어남", flush=True)
    return out

def ep_bg_finish(mjobs, order, out_dir):
    """배경판 방식 장의 마무리(되돌리기·오려 합성)와 방식별 비교표. 따름 검사 때 이미 합성한 「다」 장은 건너뜀.
    「다」 장은 끝에 배경판 대조(인형 둘레 밖 = 배경판?)를 하고 완성 폴더에 배경판대조_요약.json 을 남긴다."""
    done = []; match = []
    for j in mjobs:
        bp = j.get("배경판") or {}
        if not bp or not os.path.exists(j["dst"]): continue
        try:
            if bp["방식"] == "합성" and bp.get("인형마스크") and os.path.exists(bp["인형마스크"]):
                rv = bp.get("되돌리기") or {}
                r = ep_revert(j["dst"], bp["배경판"], bp["인형마스크"], float(rv.get("넓힘비율", 0.03)), float(rv.get("가장자리", 6)),
                              float(rv.get("아래여유", 0.05)), float(rv.get("밖변화경고", 0.015)))
                print(f"  되돌리기 {j['이름']}: 밖 평균 색차 {r['밖평균색차_255']}/255 · 밖 변화 면적 {r['밖변화면적'] * 100:.2f}%{' · 경고' if r['경고'] else ''}", flush=True)
            elif bp["방식"] == "흰바탕":
                rec = _load_json(j["dst"][:-4] + ".json") or {}
                if not (bp.get("배경판") and os.path.exists(bp["배경판"])):
                    print(f"  {j['이름']}: 배경판 없음 — 흰 바탕 그대로 둠(배경판 그리기가 먼저 돌아야 함) {bp.get('배경판')}", flush=True)
                    match.append({"id": j["이름"], "통과": False, "까닭": "배경판 없음"}); continue
                plate = ep_plate_for(j)
                if not rec.get("흰바탕합성"):
                    r = ep_whitecomp(j["dst"], plate, bp.get("앞가림"), j.get("배치검수"), bp)
                    print(f"  오려 합성 {j['이름']}: {ep_comp_line(r)}", flush=True)
                # 2026-12-01: 최종 그림의 인형 둘레 밖이 배경판과 같은지 화소로 대조(k04a 처럼 합성이 빠지거나 덮인 장을 잡음) — 어긋나면 흰바탕 원본에서 한 번 다시 합성
                mt = ep_plate_match(j["dst"], plate, bp)
                if mt.get("통과") is False:
                    print(f"  배경판 대조 {j['이름']}: 밖 같음 {mt['밖같음']} < {COMP_PLATE_SAME} — 흰 바탕 원본에서 다시 합성", flush=True)
                    r = ep_whitecomp(j["dst"], plate, bp.get("앞가림"), j.get("배치검수"), bp); mt = dict(ep_plate_match(j["dst"], plate, bp), 다시합성=True)
                # 2026-12-01 본편 4차: 최종 그림의 인물 자리에 인형 색 덩어리가 남았는가(「인형 색 남음」) — 걸리면 요약 「걸림」에 올림
                if not bp.get("소품만"):
                  try:
                    W_, H_ = _img_size(j["dst"]); reg = _mask_of(j["dst"][:-4] + "_인물자리.png", W_, H_)
                    rm = ep_doll_remain(j["dst"], reg if reg is not None else ep_keep_region(bp, W_, H_), _load_json(j.get("배치검수")) if j.get("배치검수") else None, j.get("인물들") or [])
                    mt["인형색남음"] = rm
                    if rm["걸림"]: mt["통과"] = False; mt["까닭"] = f"인형 색 남음({rm['색']} {rm['최대덩어리'] * 100:.1f}%)"; print(f"  인형 색 남음 {j['이름']}: {rm['색']} 인형 색 덩어리 {rm['최대덩어리'] * 100:.1f}% — 다시 그릴 대상", flush=True)
                  except Exception as e: mt["인형색남음실패"] = str(e)[:120]
                  try:   # 본편 4차: 세로 이음선(사람 몸을 가르는 곧은 세로 가장자리)·손 없음(인형 손목 둘레에 살색 없음)
                    if reg is not None:
                        sm = ep_seam_check(reg); mt["세로이음선"] = sm
                        if sm["걸림"]: mt["통과"] = False; mt["까닭"] = (mt.get("까닭", "") + f" 세로 이음선(x={sm['x']}, {sm['최대줄px']}px)").strip()
                    hc = ep_hand_check(j["dst"], _load_json(j.get("배치검수")) if j.get("배치검수") else None, bp.get("앞가림")); mt["손"] = hc
                    if hc["걸림"]: mt["손경고"] = hc["없음"]
                  except Exception as e: mt["이음선손실패"] = str(e)[:120]
                _ep_mark(j["dst"], "배경판대조", mt)
                match.append(dict(mt, id=j["이름"]))
                print(f"  배경판 대조 {j['이름']}: 밖 같음 {mt.get('밖같음')} · 흰 빈 자리 {mt.get('흰빈자리')} · {'통과' if mt.get('통과') else '걸림'}", flush=True)
            done.append(j)
        except Exception as e: print(f"  배경판 마무리 실패 {j['이름']}: {str(e)[:300]}", flush=True)
    if match:
        bad = [m["id"] for m in match if not m.get("통과")]; blank = [m["id"] for m in match if (m.get("흰빈자리") or 0) >= 0.08]
        remain = [m["id"] for m in match if (m.get("인형색남음") or {}).get("걸림")]
        seam = [m["id"] for m in match if (m.get("세로이음선") or {}).get("걸림")]; hand = [m["id"] for m in match if m.get("손경고")]
        summ = {"검사": len(match), "통과": len(match) - len(bad), "걸림": bad, "인형색남음": remain, "세로이음선": seam, "손없음경고": hand, "흰빈자리8퍼센트이상": blank, "장": match,
                "글": f"배경판 대조: {len(match)}장 중 통과 {len(match) - len(bad)}장" + (f" · 걸림 {', '.join(bad)}" if bad else "") + (f" · 흰 빈 자리 {', '.join(blank)}" if blank else "") + (f" · 인형 색 남음 {', '.join(remain)}" if remain else "") + (f" · 세로 이음선 {', '.join(seam)}" if seam else "") + (f" · 손 없음 경고 {', '.join(hand)}" if hand else "")}
        print("  ── " + summ["글"], flush=True)
        try:
            with open(os.path.join(out_dir, "배경판대조_요약.json"), "w", encoding="utf-8") as f: json.dump(summ, f, ensure_ascii=False, indent=1)
        except Exception: pass
    if done and len({(j.get("배경판") or {}).get("방식") for j in done}) > 1:   # 방식을 섞어 돌린 시험일 때만 비교표
        try: print("  비교표:", ep_compare(done, os.path.join(out_dir, "비교표_배경판방식.png")), flush=True)
        except Exception as e: print("  비교표 실패", str(e)[:200], flush=True)

EP_MODE_ORDER = (("합성", "가: 배경판+인형 합성"), ("참고", "나: 배경판 참고만"), ("흰바탕", "다: 흰 바탕 인물 합성(기본)"))
def ep_compare(jobs, out, cell=(480, 360)):
    """방식별 나란히: 줄 = 컷·씨앗, 칸 = 배경판 | 가 | 나 | 다. 아래에 되돌리기 수치."""
    from PIL import Image, ImageDraw, ImageFont
    rows = {}
    for j in jobs:
        bp = j["배경판"]; cut = j["이름"].split("_")[0]; seed = j.get("seed")
        rows.setdefault((cut, seed), {"배경판": bp.get("배경판")})[bp["방식"]] = j
    font = None
    for fp in (r"C:\Windows\Fonts\malgun.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"):
        if os.path.exists(fp): font = ImageFont.truetype(fp, 18); break
    font = font or ImageFont.load_default()
    cw, ch = cell; top = 34; lab = 26; cols = 1 + len(EP_MODE_ORDER)
    sheet = Image.new("RGB", (cw * cols, top + (ch + lab) * len(rows)), (255, 255, 255)); d = ImageDraw.Draw(sheet)
    for c, name in enumerate(["배경판"] + [n for _, n in EP_MODE_ORDER]): d.text((c * cw + 8, 8), name, fill=(28, 31, 27), font=font)
    for r, ((cut, seed), row) in enumerate(sorted(rows.items(), key=lambda kv: (kv[0][0], kv[0][1] or 0))):
        y = top + r * (ch + lab)
        cells = [(row.get("배경판"), f"{cut} 씨앗 {seed}")] + [((row.get(m) or {}).get("dst"), "") for m, _ in EP_MODE_ORDER]
        for c, (p, note) in enumerate(cells):
            if p and os.path.exists(p): sheet.paste(Image.open(p).convert("RGB").resize((cw, ch), Image.LANCZOS), (c * cw, y))
            else: d.rectangle((c * cw, y, (c + 1) * cw - 1, y + ch - 1), outline=(220, 223, 216)); d.text((c * cw + 8, y + 8), "없음", fill=(107, 112, 103), font=font)
            if c and p:
                try:
                    rec = json.load(open(p[:-4] + ".json", encoding="utf-8")); rv = rec.get("되돌리기")
                    note = (f"밖 색차 {rv['밖평균색차_255']} · 삐짐 {rv['밖변화면적'] * 100:.1f}%" + (" 경고" if rv["경고"] else "")) if rv else ""
                    ff = (rec.get("따름") or {}).get("판정"); note += (" · 따름 " + ff) if ff else ""
                except Exception: pass
            d.text((c * cw + 6, y + ch + 3), note, fill=(28, 31, 27), font=font)
    sheet.save(out); return out

def ep_variants(mjobs, exists=os.path.exists):
    """본 그림이 그려진 뒤의 변형 일감(눈 감음 전부, 입 벌림은 표시된 것만). 1번 그림 = 본 그림, 뼈대 없음."""
    jobs = []
    for j in mjobs:
        if not j["인물항목"] or not exists(j["dst"]): continue
        base = j["dst"][:-4]; w = j["기록"]["인물"]
        jobs.append({"이름": j["이름"] + "_blink", "dst": base + "_blink.png", "ref": j["dst"], "pose": None, "prompt": EP_BLINK, "seed": EP_SEED, "기록": {"인물": w, "뼈대": None, "원본": j["이름"], "방식": "변형"}})
        if j["입벌림"]:
            jobs.append({"이름": j["이름"] + "_open", "dst": base + "_open.png", "ref": j["dst"], "pose": None, "prompt": EP_OPEN, "seed": EP_SEED, "기록": {"인물": w, "뼈대": None, "원본": j["이름"], "방식": "변형"}})
    return jobs

def _ep_revive():
    if not comfy.wait_alive(120):   # 굳었으면 껐다 켜고 다음으로
        import painter; painter.restart_comfy(); time.sleep(5); comfy.start()

READ_RES = 1024     # 읽기 노드의 resolution. 0 이면 참고 그림을 제 크기 그대로(주문서 「읽기크기」)
REF_SHRINK = 0      # 0 이 아니면 배치캔버스에서 인물 기준 그림을 긴 변 이 크기로 줄인 사본을 넣는다(주문서 「인물축소」). 캔버스는 첫째 그림(배치) 크기를 따른다
def _small(path, side):
    """기준 그림을 긴 변 side 로 줄인 사본(32 배수). 2026-11-30 조사: 읽기 노드는 참고 그림마다 같은 크기로 읽으므로 인물 그림이 크면 읽기·그리기가 다 느려진다."""
    if not side or not path or not os.path.exists(path): return path
    from PIL import Image
    d = os.path.join(ART, "임시", "작게"); os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"{os.path.splitext(os.path.basename(path))[0]}_{int(os.path.getmtime(path))}_{side}.png")
    if not os.path.exists(out):
        im = Image.open(path); w, h = im.size; k = side / max(w, h)
        im.resize((max(32, round(w * k / 32) * 32), max(32, round(h * k / 32) * 32)), Image.LANCZOS).save(out)
    return out

def ep_read_plan(j, read_res=None, shrink=None):
    """일감 하나의 (읽기 크기, 인물 기준 그림 줄일 긴 변). 그림 프로그램 없이 계산만.
    배치캔버스: 첫째 그림(배치)이 곧 캔버스라 읽기 크기를 0(제 크기)으로 고정 — 1152×864 가 그대로 캔버스(읽기크기 1024 면 1184×896 으로 바뀌던 것의 근본 수리).
    읽기 노드는 모든 그림에 같은 크기 규칙을 쓰므로, 인물 기준 그림은 「인물축소」(없으면 주문 읽기크기)를 긴 변으로 줄여 넣는다."""
    rr = READ_RES if read_res is None else read_res; sh = REF_SHRINK if shrink is None else shrink
    how = (j.get("기록") or {}).get("방식")
    if how in ("배치캔버스", "흰캔버스"): return 0, (sh or rr or 0)
    if how == "변형": return 0, 0   # 눈 감음·입 벌림: 다 그린 그림이 첫째 그림 — 그 크기 그대로(4:3 이 다시 바뀌지 않게)
    return rr, 0

EP_WARM = "jjwarm21"   # 모델 올리기만 재는 작은 일감의 읽은 결과 이름

def ep_warm(kind, fast=None):
    """모델 올리기 시간을 따로 잰다(2026-11-30: 두 사람 컷 읽기 73초·그리기 62~68초가 모델 올리기와 섞였는지 기록만으로 못 가렸음).
    kind 「읽기」: 256×256 흰 그림 + 짧은 글을 읽음 → 글 읽는 모델 올리기 + 아주 작은 계산. 「그리기」: 그 결과로 256×256 을 4걸음 → 본체 올리기 + 아주 작은 계산.
    이 뒤의 장별 읽기·그리기 초는 모델이 이미 올라간 상태의 순수 시간이다. 실패해도 본 작업은 그대로."""
    t = time.time()
    try:
        if kind == "읽기":
            comfy.run(wf_read21(blank_canvas(256, 256), None, "a plain white square", EP_WARM, res=0), timeout=1800)
        else:
            if not os.path.exists(os.path.join(_cond_dir(), EP_WARM + ".pt")): return None
            comfy.run(wf_draw21(EP_WARM, EP_SEED, fast=fast), timeout=1800)
    except Exception as e:
        print(f"  {kind} 모델 올리기 재기 실패(본 작업은 계속): {str(e)[:200]}", flush=True); return None
    sec = round(time.time() - t, 1); print(f"  {kind} 모델 올리기 {sec:.0f}초 (실행 {comfy.LAST.get('실행초', '-')}초)", flush=True)
    return sec

def _ep_timelog(jobs, label, warm_r, warm_d, t_read, t_draw):
    """묶음마다 시간 기록 한 줄을 결과 폴더 시간기록.jsonl 에 덧붙임: 모델 올리기(읽기·그리기) · 장별 읽기·그리기 · 인물 수·참고 그림 크기."""
    done = [j for j in jobs if j.get("그리기초") is not None or j.get("읽기초")]
    if not done: return
    rows = [{"id": j["이름"], "인물수": 1 + bool(j.get("layout")), "읽기초": j.get("읽기초"), "읽기실행초": j.get("읽기실행초"), "그리기초": j.get("그리기초"),
             "그리기실행초": j.get("그리기실행초"), "캔버스": list(_img_size(j["ref"]) or []), "참고크기": [list(_img_size(x) or []) for x in (j.get("pose"), j.get("layout")) if x]} for j in done]
    rec = {"때": time.strftime("%Y-%m-%d %H:%M:%S"), "묶음": label, "읽기모델올리기초": warm_r, "그리기모델올리기초": warm_d,
           "읽기합초": round(t_read, 1), "그리기합초": round(t_draw, 1), "장": rows}
    try:
        d = os.path.dirname(done[0]["dst"]); os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "시간기록.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception: pass

def ep_mark_same(jobs, exists=os.path.exists):
    """읽은 결과·씨앗이 모두 같은 뒤 장에 「같은작업」 표시 → 그리지 않음. 표시한 수를 돌려줌.
    2026-11-30 B2 빠짐 원인: 같은 작업을 다시 넣으면 그림 프로그램이 기억해 둔 결과만 돌려주고(0.01초) 새 파일을 안 만들어,
    앞 장이 이미 옮겨 간 파일을 찾다가 「지정된 파일을 찾을 수 없습니다」로 실패했다(씨앗 무시 잘못과 겹쳐 나·씨앗 2 만 걸림)."""
    seen, n = {}, 0
    for j in jobs:
        if j.get("실패") or not j.get("key"): continue
        sk = (j["key"], j["seed"])
        if sk in seen and seen[sk] != j["dst"]:
            if not exists(j["dst"]):
                print(f"  {j['이름']}: {os.path.basename(seen[sk])[:-4]} 와 지시·그림·씨앗이 모두 같음 — 같은 그림이 나오므로 그리지 않음(주문의 씨앗을 다르게 줄 것)", flush=True)
            j["같은작업"] = seen[sk]; n += 1
        else: seen.setdefault(sk, j["dst"])
    return n

def _ep_batch(jobs, fast, label):
    """모델 올리기 재기 → 읽기 전부 → comfy.free() → 모델 올리기 재기 → 그리기 전부. 이미 있는 결과는 건너뛰고, 같은 지시문·같은 그림은 읽은 결과를 재사용."""
    t0 = time.time(); n_read = 0; warm_r = warm_d = None
    for j in jobs:
        res, side = ep_read_plan(j); j["읽기크기"] = res
        if j.get("흰캔버스"): blank_canvas(*j["흰캔버스"])   # 빈 흰 캔버스 파일을 처음 한 번 만듦
        if side and not j.get("_줄임"):   # 인물축소는 둘째 인물(pose)·셋째 인물(layout) 기준 그림 둘 다에 적용(2026-11-30 확인)
            j["pose"] = _small(j.get("pose"), side); j["layout"] = _small(j.get("layout"), side); j["_줄임"] = True
            if j.get("덧참고"): j["덧참고"] = [_small(x, BG_REF_SIDE) for x in j["덧참고"]]   # 배경판 참고(B)는 조금 크게
        bp = j.get("배경판") or {}
        if bp.get("방식") == "참고" and not all(x and os.path.exists(x) for x in j.get("덧참고") or [None]):
            print(f"  {j['이름']}: 배경판 없음 — 건너뜀(배경판 그리기가 먼저 돌아야 함) {bp.get('배경판')}", flush=True); j["실패"] = True; continue
        if bp.get("방식") in ("합성", "흰바탕"):
            if bp["방식"] == "합성" and not (bp.get("배경판") and os.path.exists(bp["배경판"])):
                print(f"  {j['이름']}: 배경판 없음 — 건너뜀(배경판 그리기가 먼저 돌아야 함) {bp.get('배경판')}", flush=True); j["실패"] = True; continue
            try:
                k_ = ep_point_canvas(bp["인형층"], bp["캔버스"]) if (bp["방식"] == "흰바탕" and not bp.get("소품만") and ep_feet_in_frame(j.get("배치검수") and {"배치검수": j["배치검수"]} or {})) else None
                if k_: print(f"  {j['이름']}: 점경 캔버스 — 인형 무리를 {k_}배 키워 그림(합성 때 인형 키로 줄여 붙임)", flush=True); j.setdefault("기록", {})["점경캔버스"] = k_
                else: ep_compose(bp.get("배경판") if bp["방식"] == "합성" else None, bp["인형층"], bp["캔버스"])
            except Exception as e: print(f"  {j['이름']}: 합성 캔버스 실패 {str(e)[:200]}", flush=True); j["실패"] = True; continue
        if (j.get("기록") or {}).get("방식") == "배치캔버스" and not j.get("_크기봄"):
            j["_크기봄"] = True; sz = _img_size(j["ref"])
            if sz and node21_size(sz[0], sz[1], 0) != tuple(sz): print(f"  {j['이름']}: 배치 그림 {sz[0]}x{sz[1]} 가 32의 배수가 아님 — 캔버스가 {node21_size(sz[0], sz[1], 0)} 로 바뀜(scene3d 화면을 32 배수로)", flush=True)
        j["key"] = _key(j["prompt"], j["ref"], j.get("pose"), TE, "21", j.get("layout"), res, *(j.get("덧참고") or ()))
        if os.path.exists(j["dst"]): continue
        if os.path.exists(os.path.join(_cond_dir(), j["key"] + ".pt")) and os.path.exists(os.path.join(_cond_dir(), j["key"] + ".lat.pt")): j["읽기초"] = 0.0; continue
        if warm_r is None: warm_r = ep_warm("읽기") or 0.0
        t = time.time()
        try: comfy.run(wf_read21(j["ref"], j.get("pose"), j["prompt"], j["key"], res=j["읽기크기"], layout=j.get("layout"), extra=j.get("덧참고") or ()), timeout=3600); n_read += 1
        except Exception as e:
            print("  읽기 실패", j["이름"], str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True); j["실패"] = True
            _ep_revive(); continue
        j["읽기초"] = round(time.time() - t, 1); j["읽기실행초"] = comfy.LAST.get("실행초")
        print(f"  읽기 {j['이름']} {j['읽기초']:.0f}초 (인물 {1 + bool(j.get('layout'))})", flush=True)
    comfy.free()
    t1 = time.time(); print(f"  ── {label} 읽기 끝: 새로 읽은 것 {n_read}개, {t1 - t0:.0f}초", flush=True); n = 0
    ep_mark_same(jobs)
    for j in jobs:
        if os.path.exists(j["dst"]) or j.get("실패") or j.get("같은작업"): continue
        if warm_d is None: warm_d = ep_warm("그리기", fast) or 0.0
        t = time.time()
        try:
            res = comfy.run(wf_draw21(j["key"], j["seed"], fast=fast), timeout=3600)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs: print("  결과 없음", j["이름"], flush=True); continue
            if not os.path.exists(comfy.out_path(imgs[0])):
                print(f"  {j['이름']}: 그림 프로그램이 새 그림 없이 기억해 둔 결과만 돌려줌(같은 작업) — 건너뜀", flush=True); continue
            os.makedirs(os.path.dirname(j["dst"]), exist_ok=True); shutil.move(comfy.out_path(imgs[0]), j["dst"]); n += 1
            j["그리기초"] = round(time.time() - t, 1); j["그리기실행초"] = comfy.LAST.get("실행초")
            rec = dict(j.get("기록") or {}, 허가=EP_LIC, 지시문=j["prompt"], 기준=j["ref"], 씨앗=j["seed"], 걸음=4 if fast else 25,
                       읽기초=j.get("읽기초"), 그리기초=j["그리기초"], 읽기실행초=j.get("읽기실행초"), 그리기실행초=j.get("그리기실행초"),
                       읽기모델올리기초=warm_r, 그리기모델올리기초=warm_d, 읽기크기=j.get("읽기크기"), 캔버스=list(_img_size(j["dst"]) or []))
            with open(j["dst"][:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
            print(f"  그리기 {j['이름']} {time.time() - t:.0f}초", flush=True)
        except Exception as e:
            print("  그리기 실패", j["이름"], str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
            _ep_revive()
    _ep_timelog(jobs, label, warm_r, warm_d, t1 - t0, time.time() - t1)
    print(f"  ── {label} 끝 {n}장, {time.time() - t1:.0f}초 / 묶음 전체 {time.time() - t0:.0f}초 (모델 올리기: 읽기 {warm_r if warm_r is not None else '-'}초 · 그리기 {warm_d if warm_d is not None else '-'}초)", flush=True)
    return n

def _ep_files(dst):
    b = dst[:-4]; return [dst, b + ".json", b + "_원본.png", b + "_자세.json", b + "_흰바탕.png", b + "_되돌리기전.png", b + "_인물자리.png"]

def _ep_stash(dst, tag, back=False):
    """한 번 그린 결과(그림·기록·원본·자세)를 <id>_<tag>… 로 옮김. back=True 면 되돌림."""
    b = dst[:-4]
    for f in _ep_files(dst):
        g = b + "_" + tag + f[len(b):]
        a, c = (g, f) if back else (f, g)
        if os.path.exists(a): os.replace(a, c)

def _ep_follow(mjobs, fast, order):
    """배치검수가 있는 본 그림: 그린 직후 ① 화면 맞춤(자르기) ② 따름 검사. 어긋나면 씨앗을 바꿔 다시 그리기(기본 2번).
    그래도 어긋나면 어긋난 항목이 가장 적은 판을 남기고 표시만. 사람 찾기는 그림 프로그램에 이미 있는 DWPose(framefit 설명).
    2026-11-30 고침: 예전엔 장마다 「검사 → 내림 → 다시 그리기」라 다시 그리는 장마다 본체를 새로 올렸음(4:3 시험 c01a 그리기 62·68초 중 대부분).
    이제는 돌림마다 「모두 검사 → 어긋난 장을 한 묶음으로 다시 그리기(본체 한 번 올림) → 모두 검사」."""
    todo = [j for j in mjobs if j.get("배치검수") and os.path.exists(j["dst"])]
    if not todo: return 0
    import framefit
    comfy.free()
    n_re = int(order.get("따름재시도", 2)); n_bad = 0; unk = []; ok = []; skip = []
    live = []
    for j in todo:
        if not os.path.exists(j["배치검수"]): print(f"  {j['이름']}: 배치검수 파일 없음 — 건너뜀 {j['배치검수']}", flush=True); unk.append(j["이름"]); continue
        try:
            with open(j["dst"][:-4] + ".json", encoding="utf-8") as f: old = json.load(f)
        except Exception: old = {}
        if old.get("따름") and not order.get("따름다시"): skip.append(j["이름"]); continue   # 이미 검사함(다시 돌 때 두 번 자르지 않게)
        try:   # 따름 실패가 배치 탓인지 가르려고: 3D 배치 자체 검사에 걸린 장은 기록에 표시(2026-11-30 k12e: 배치부터 신랑 얼굴 9%만 보임)
            ck = framefit.load_check(j["배치검수"]); cg = ck.get("검사") or {}
            if cg.get("통과") is False:
                _ep_mark(j["dst"], "배치검사걸림", cg.get("걸림")); print(f"  {j['이름']}: 배치 자체 검사 걸림 — {cg.get('걸림')} (따름 어긋남은 배치 탓일 수 있음)", flush=True)
        except Exception: pass
        j["_tries"] = []; j["_refs"] = {w: _ep_ref(w) for w in j.get("인물들") or [] if os.path.exists(_ep_ref(w))}; live.append(j)

    def check(j, k):
        bp = j.get("배경판") or {}
        white = bp.get("방식") == "흰바탕"
        au = None
        if white:   # 2026-12-01: 합성 전 흰 바탕 그림 검사 — 배경을 그렸거나(인형 둘레 밖 비흰색) 인형 색이 옷에 묻었으면 다시 그릴 대상
            try:
                pre = j["dst"][:-4] + "_흰바탕.png"
                au = ep_white_audit(pre if os.path.exists(pre) else j["dst"], bp, j.get("인물들") or [], j.get("배치검수"), save=j["dst"][:-4] + f"_흰바탕검사{k}.png")
                _ep_mark(j["dst"], "흰바탕검사", au)
                print(f"  흰 바탕 검사 {j['이름']} 시도{k}: 배경 그려짐 {au.get('배경그려짐')} · 인형 색 {au.get('인형색묻음')}" + (f" · 걸림 {au['걸림']}" if au["걸림"] else " · 통과"), flush=True)
            except Exception as e: print(f"  흰 바탕 검사 실패 {j['이름']}: {str(e)[:200]}", flush=True)
        comp_rec = None
        if white:   # 2026-11-30 「다」: 자리·크기는 합성 때 발 닿는 점으로 맞추므로, 합성한 뒤의 그림을 검사(합성 전 흰 그림의 자리 어긋남으로 다시 그리지 않게)
            try:
                feet = ep_feet_in_frame({"배치검수": j["배치검수"]}); ppl0 = None
                if not feet:   # 발이 화면 밖인 컷은 발로 못 맞추므로 예전처럼 머리 크기로 화면 맞춤(자르기)을 먼저 — 찾은 사람(머리)은 합성의 머리 맞춤에 넘김(0330)
                    fr0 = framefit.fit(j["dst"], j["배치검수"], refs=j["_refs"]); ppl0 = fr0.pop("사람", None); _ep_mark(j["dst"], "화면맞춤", fr0)
                if bp.get("배경판") and os.path.exists(bp["배경판"]):
                    r = ep_whitecomp(j["dst"], ep_plate_for(j), bp.get("앞가림"), j["배치검수"], bp, people=ppl0); comp_rec = r
                    print(f"  오려 합성 {j['이름']} 시도{k}: {ep_comp_line(r)}", flush=True)
                else: print(f"  {j['이름']}: 배경판 없음 — 흰 바탕 그대로 검사(배경판 그리기가 먼저 돌아야 함) {bp.get('배경판')}", flush=True)
            except Exception as e: print(f"  오려 합성 실패 {j['이름']}: {str(e)[:300]}", flush=True)
        try: cf = framefit.check(j["dst"], j["배치검수"], j["기록"].get("배치"), refs=j["_refs"], crop=not white, comp=comp_rec)   # 점경 컷은 인물 수·발 자리만(framefit.is_point)
        except Exception as e:
            print("  따름 검사 실패", j["이름"], str(e)[:300], flush=True); j["_tries"].append((0, k, {"판정": "판단 못 함", "까닭": "검사 오류 " + str(e)[:200]})); return False
        fr = cf.get("화면맞춤") or {}
        why = f" · 까닭 {cf.get('까닭')}" if cf.get("판정") == "판단 못 함" else ""
        # 2026-12-01 0330: 경고(한 팔 한 마디 각도·손목은 같은 자리)는 다시 그리지 않고 기록만 — 「다시」는 어긋남만 정함
        print(f"  따름 {j['이름']} 시도{k}: {cf.get('판정')} · 화면 {fr.get('상태')} 확대 {fr.get('확대')} · 어긋남 {cf.get('어긋남') or '-'}{why}"
              + (f" · 경고(다시 안 그림) {cf['경고']}" if cf.get("경고") else ""), flush=True)
        bad = list((au or {}).get("걸림") or [])
        if bad: cf = dict(cf, 다시=True, 흰바탕걸림=bad)
        j["_tries"].append((len(cf.get("어긋남") or []) + 2 * len(bad), k, cf))
        return bool(cf.get("다시"))

    pend = [j for j in live if check(j, 0)]
    for k in range(1, n_re + 1):
        if not pend: break
        redo = []
        for j in pend: _ep_stash(j["dst"], f"시도{k - 1}"); redo.append(dict(j, seed=j["seed"] + 1000 * k))
        _ep_batch(redo, fast, f"씨앗 바꿔 다시 그리기 {k}번째 돌림({len(redo)}장)")
        comfy.free()   # 2026-11-30 고침: 다시 그린 직후 그리기 모델이 그래픽 카드를 차지한 채 자세 인식을 돌려 사람을 못 찾던 것(시도0 만 정상이던 까닭)
        nxt = []
        for j in pend:
            if not os.path.exists(j["dst"]): _ep_stash(j["dst"], f"시도{k - 1}", back=True); continue
            if check(j, k): nxt.append(j)
        pend = nxt
    for j in live:
        tries = j.pop("_tries"); j.pop("_refs", None)
        last = tries[-1][2] if tries else {"판정": "판단 못 함", "까닭": "검사 안 됨"}
        if not last.get("다시") and last.get("판정") == "판단 못 함":   # 판단 못 함은 「어긋남 없음」이 아님 — 따로 센다
            unk.append(j["이름"]); _ep_mark(j["dst"], "따름판단못함", {"까닭": last.get("까닭"), "시도": len(tries)})
        elif not last.get("다시"): ok.append(j["이름"])
        if tries and tries[-1][2].get("다시"):
            n_bad += 1; best = min(tries, key=lambda x: (x[0], x[1]))
            if best[1] != tries[-1][1]:
                _ep_stash(j["dst"], f"시도{tries[-1][1]}"); _ep_stash(j["dst"], f"시도{best[1]}", back=True)
            try:
                with open(j["dst"][:-4] + ".json", encoding="utf-8") as f: rec = json.load(f)
                rec["다시그리기대상"] = {"까닭": best[2].get("어긋남"), "시도": len(tries), "남긴시도": best[1]}
                with open(j["dst"][:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
            except Exception: pass
            print(f"  ── {j['이름']}: {len(tries)}번 그려도 어긋남 — 「다시 그리기 대상」으로 표시(시도{best[1]} 남김)", flush=True)
    summ = ep_follow_summary(len(todo) - len(skip), ok, n_bad, unk)
    if skip: summ["이미검사함"] = skip; summ["글"] += f" · 이미 검사해 건너뜀 {len(skip)}장"
    print("  ── " + summ["글"], flush=True)
    try:
        with open(os.path.join(os.path.dirname(todo[0]["dst"]), "따름검사_요약.json"), "w", encoding="utf-8") as f: json.dump(summ, f, ensure_ascii=False, indent=1)
    except Exception: pass
    return n_bad

# ───────────────────────── 합성만 다시(2026-12-01 본편 3차) ─────────────────────────
# 배경판만 다시 그리고(살림 뼈대·간판·밤 색) 인물은 이미 그린 흰 바탕 그림(<원본 폴더>/<id>_흰바탕.png)을 가져와 합성만 다시 한다.
# 주문 「합성만」: 참 · 「흰바탕가져옴」: [원본 완성 폴더(art_train 기준) …] 앞에서부터 찾음. 항목 「새로그림」: 참이면 그 장만 보통 길(카메라가 바뀐 시점판 k09e 등).
# 원본이 없으면 그리지 않고 「합성만_요약.json」 의 「원본없음」에 적는다(인물 그림을 몰래 새로 그리지 않음).
EP_REUSE_DROP = ("흰바탕합성", "배경판대조", "따름", "흰바탕검사", "다시그리기대상", "따름판단못함", "화면맞춤")

def ep_reuse_white(mjobs, order, art=ART, exists=os.path.exists):
    """→ {"가져옴": [이름], "원본없음": [이름], "새로그림": [이름], "이미있음": [이름]}. 가져온 장은 dst·<id>_흰바탕.png·기록(.json)을 새 폴더에 만듦."""
    items = {g.get("id"): g for g in order.get("그림") or []}
    srcs = [p if _isabs(p) else os.path.join(art, p.replace("/", os.sep)) for p in (order.get("흰바탕가져옴") or [])]
    out = {"가져옴": [], "원본없음": [], "새로그림": [], "이미있음": []}
    for j in mjobs:
        g = items.get(j["이름"]) or {}
        if g.get("새로그림"): j["새로그림"] = True; out["새로그림"].append(j["이름"]); continue
        if exists(j["dst"]): j["가져옴"] = True; out["이미있음"].append(j["이름"]); continue
        name = g.get("원본id") or j["이름"]; found = None
        for d in srcs:
            w = os.path.join(d, name + "_흰바탕.png"); f = os.path.join(d, name + ".png")
            if exists(w): found = (w, os.path.join(d, name + ".json")); break
            rj = _load_json(os.path.join(d, name + ".json")) if exists(f) else None
            if exists(f) and rj is not None and not rj.get("흰바탕합성"): found = (f, os.path.join(d, name + ".json")); break   # 합성 전에 멈춘 장(흰 바탕 그대로)
        if not found: j["원본없음"] = True; out["원본없음"].append(j["이름"]); continue
        os.makedirs(os.path.dirname(j["dst"]), exist_ok=True)
        shutil.copyfile(found[0], j["dst"][:-4] + "_흰바탕.png"); shutil.copyfile(found[0], j["dst"])
        rec = _load_json(found[1]) or {}
        old = {k: rec.pop(k) for k in EP_REUSE_DROP if k in rec}
        rec["가져옴"] = {"흰바탕": found[0], "원본기록": found[1], "원본따름": (old.get("따름") or {}).get("판정"), "때": time.strftime("%Y-%m-%d %H:%M")}
        with open(j["dst"][:-4] + ".json", "w", encoding="utf-8") as fh: json.dump(rec, fh, ensure_ascii=False, indent=1)
        j["가져옴"] = True; out["가져옴"].append(j["이름"])
    return out

def ep_check_only(jobs):
    """합성만 다시 한 장의 따름 검사(기록만 — 다시 그리지 않음). 점경 컷은 인물 수·발 자리만."""
    import framefit
    ok, bad, unk = [], [], []
    for j in jobs:
        if not (j.get("배치검수") and os.path.exists(j["배치검수"]) and os.path.exists(j["dst"])): continue
        try:
            rec = _load_json(j["dst"][:-4] + ".json") or {}
            refs = {w: _ep_ref(w) for w in j.get("인물들") or [] if os.path.exists(_ep_ref(w))}
            cf = framefit.check(j["dst"], j["배치검수"], (j.get("기록") or {}).get("배치"), refs=refs, crop=False, comp=rec.get("흰바탕합성"))
            (bad if cf.get("다시") else unk if cf.get("판정") == "판단 못 함" else ok).append(j["이름"])
            print(f"  따름(기록만) {j['이름']}: {cf.get('판정')}" + (f" · 어긋남 {cf.get('어긋남')}" if cf.get("어긋남") else "") + (" · 점경(인물 수·발 자리만)" if cf.get("점경") else ""), flush=True)
        except Exception as e: unk.append(j["이름"]); print(f"  따름(기록만) 실패 {j['이름']}: {str(e)[:200]}", flush=True)
    return {"따름": ok, "어긋남": bad, "판단못함": unk}

def main_recomp(order, rn, plan, fast, t0):
    """「합성만」 주문: 가져올 수 있는 인물은 가져와 합성만, 「새로그림」 장만 보통 길. 요약은 완성 폴더 합성만_요약.json."""
    got = ep_reuse_white(plan["본"], order)
    print(f"  ── 합성만: 흰 바탕 인물 가져옴 {len(got['가져옴'])}장 · 이미 있음 {len(got['이미있음'])} · 새로 그림 {len(got['새로그림'])} · 원본 없음 {len(got['원본없음'])}"
          + (f" {got['원본없음']}" if got["원본없음"] else ""), flush=True)
    ep_scenery(order, plan["out"])
    fresh = [j for j in plan["본"] if j.get("새로그림")]
    if fresh:
        n = _ep_batch(fresh, fast, "새로 그림(카메라가 바뀐 장)"); print(f"  ── 새로 그림 {n}장", flush=True)
        _ep_follow(fresh, fast, order)
    done = [j for j in plan["본"] if j.get("가져옴") or j.get("새로그림")]
    ep_bg_finish(done, order, plan["out"])
    chk = ep_check_only([j for j in done if j.get("가져옴")]) if order.get("합성뒤검사", True) else None
    summ = dict(got, 따름기록만=chk, 걸린초=round(time.time() - t0, 1),
                글=f"합성만 다시: 가져옴 {len(got['가져옴']) + len(got['이미있음'])} · 새로 그림 {len(got['새로그림'])} · 원본 없음 {len(got['원본없음'])}")
    try:
        with open(os.path.join(plan["out"], "합성만_요약.json"), "w", encoding="utf-8") as fh: json.dump(summ, fh, ensure_ascii=False, indent=1)
    except Exception: pass
    print("  ── " + summ["글"] + f" / 전체 {time.time() - t0:.0f}초", flush=True)

def ep_follow_summary(n, ok, n_bad, unk):
    """따름 검사 끝 집계. 「판단 못 함」은 어긋남 0 으로 치지 않고 따로 센다(2026-11-30: 판단 못 함 2장이 「어긋남 남은 것 0장」으로 보고된 것을 고침)."""
    return {"검사": n, "따름": len(ok), "어긋남남음": n_bad, "판단못함": len(unk), "판단못함목록": list(unk),
            "글": f"따름 검사 끝: {n}장 중 따름 {len(ok)}장 · 어긋남 남은 것 {n_bad}장 · 판단 못 함 {len(unk)}장" + (f"({', '.join(unk)})" if unk else "")}

def _ep_mark(dst, key, val):
    try:
        with open(dst[:-4] + ".json", encoding="utf-8") as f: rec = json.load(f)
    except Exception: rec = {}
    rec[key] = val
    try:
        with open(dst[:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
    except Exception: pass

# 덧칠을 장면 그림에도(2026-11-30): 덧칠 꼬리표(규격서 공통·RT_STYLE)에 「white background, simple background, solo, full body …」가 있어
# 배경 있는 장면에선 배경을 지우거나 구도를 끌고 가 덧칠을 통째로 뺐었음 → 장면이면 그 꼬리표만 빼고(윤곽 붙잡기는 그대로) 빼는 말에 흰 배경을 넣음.
RT_SCENE_DROP = ("white background", "simple background", "plain white background", "plain background", "full body", "standing", "front view")
RT_SCENE_NEG_DROP = ("gradient background", "colored background", "cropped", "white background", "simple background")
RT_TWO_POS_DROP = ("solo", "1girl", "1boy")
RT_TWO_NEG_DROP = ("2girls", "2boys", "multiple girls", "multiple boys")

def rt_scene(pos, neg, n=1):
    """장면용 덧칠 지시어·빼는 말. n: 한 장의 인물 수."""
    def cut(text, drop): return ", ".join(t for t in (x.strip() for x in (text or "").split(",")) if t and t.lower() not in drop and "white background" not in t.lower())
    pos = cut(pos, RT_SCENE_DROP + (RT_TWO_POS_DROP if n > 1 else ()))
    neg = cut(neg, RT_SCENE_NEG_DROP + (RT_TWO_NEG_DROP if n > 1 else ()))
    return pos, (neg + ", " if neg else "") + "white background, simple background, blank background"

def _ep_retouch(mjobs, rd):
    """본 그림(2.1) → 우리 모델 덧칠. 원본은 완성\\덧칠전\\ 에 두고 완성 그림을 덧칠본으로 바꾼다. 변형(눈·입)은 이 뒤에 덧칠본에서 만든다
    (덧칠 전 그림에서 변형을 만들거나 변형을 따로 덧칠하면 눈·입 말고 다른 곳이 달라져 깜빡일 때 화면이 떤다)."""
    import painter
    todo = []
    for j in mjobs:
        if not os.path.exists(j["dst"]): continue
        if not j["인물항목"] and not rd.get("소품도"): continue
        who = j.get("인물들") or [j["기록"].get("인물")]
        hit = [w for w in who if w in (rd.get("제외") or [])]   # 덧칠하지 않고 원래 그림을 유지할 인물(예: 새댁)
        mode = "전체"
        if hit:
            if len(hit) == len(who): continue   # 제외 인물만 나오는 장 — 원래대로
            mode = rd.get("함께제외") or "가림"   # 두 사람 장: 가림(기본, 제외 인물 자리만 원본 유지) · 낮은세기 · 건너뜀
            if mode == "건너뜀": print(f"  {j['이름']}: {hit} 이(가) 함께 있어 덧칠 건너뜀", flush=True); continue
        rec = {}
        try:
            with open(j["dst"][:-4] + ".json", encoding="utf-8") as f: rec = json.load(f)
        except Exception: pass
        if rec.get("덧칠"): continue
        todo.append((j, rec, mode, hit, who))
    if not todo: print("  ── 덧칠할 것 없음", flush=True); return 0
    R = painter.rules(); S = (R.get("단계") or {}).get(rd.get("단계") or "완성") or {"steps": 28, "cfg": 5.0}
    pos0, neg = rt_prompts(rd, R)
    print("  2.1 내리기:", "됨" if comfy.free() else "실패(그대로 진행)", flush=True)
    try: lora = rt_loras(rd, R)
    except Exception as e: print("  학습 파일 준비 실패", str(e)[:300], flush=True); return 0
    s = float(rd.get("세기", 0.45)); t0 = time.time(); n = 0
    for j, rec, mode, hit, who in todo:
        dst = j["dst"]; keep = os.path.join(os.path.dirname(dst), "덧칠전"); os.makedirs(keep, exist_ok=True)
        src = os.path.join(keep, os.path.basename(dst))
        shutil.copyfile(dst, src)   # 덧칠 안 된 것만 여기 옴 → 늘 지금 그림으로(다시 그린 판이 옛 사본에 밀리지 않게)
        pos, ng = pos0 + rt_extra(rd, src), neg
        if j.get("배경"): pos, ng = rt_scene(pos, ng, len(who))
        sj, kname = s, None
        if mode == "가림":
            import framefit
            from PIL import Image
            W, H = Image.open(src).size
            mp = framefit.keep_mask(rec.get("따름") or {}, hit, W, H, os.path.join(keep, os.path.basename(dst)[:-4] + "_가림.png"))
            if not mp: print(f"  {j['이름']}: {hit} 자리를 못 찾아 가림을 못 만듦 — 덧칠 안 함(따름 검사 기록 필요)", flush=True); continue
            kname = comfy.to_input(mp)
        elif mode == "낮은세기": sj = float(rd.get("함께세기", 0.35))
        t = time.time()
        try:
            inp = comfy.to_input(src)
            out_, pos, frec = _rt_run(lambda fv, p_=pos: wf_retouch(inp, p_, ng, lora, sj, rd.get("씨앗") or RT_SEED, S, R, rd.get("선잡기"), keep=kname, fast=fv), src, R)
            if not out_: print("  덧칠 결과 없음", j["이름"], flush=True); continue
            shutil.copyfile(out_, dst); n += 1
            rec.update({"덧칠": sj, "덧칠지시어": pos, "덧칠빼는말": ng, "덧칠선잡기": rd.get("선잡기"), "덧칠전": src, "덧칠방식": mode, "덧칠제외인물": hit,
                        "덧칠빠른판": frec.get("빠른판"), "덧칠느린판되돌림": frec.get("느린판되돌림"), "덧칠걸음": frec.get("걸음"), "덧칠걸린초": round(time.time() - t, 1)})
            with open(dst[:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
            print(f"  덧칠 {j['이름']} {time.time() - t:.0f}초", flush=True)
        except Exception as e:
            print("  덧칠 실패", j["이름"], str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
            _ep_revive()
    comfy.free()
    print(f"  ── 덧칠 끝 {n}장, {time.time() - t0:.0f}초", flush=True)
    return n

def _retouch_on(order):
    """2026-12-04 00:07 감독: 「덧칠」: {"세기": 0} 도 참(빈 dict 아님)이라 덧칠 단계가 장마다 약 16초 돌았다(1화 200장 ≈ 50분).
    덧칠은 12-03 폐지 → 확정값(설정\\확정값.json 「덧칠」)이 0 이면 주문에 세기가 적혀 있어도 건너뛴다. 일부러 시험할 때만 "시험값고정": true."""
    rt = order.get("덧칠")
    if not rt: return False
    st = rt.get("세기", 0.35) if isinstance(rt, dict) else rt
    try: st = float(st or 0)
    except Exception: st = 0.0
    if st <= 0: print("  ── 덧칠 세기 0 — 덧칠 단계 건너뜀", flush=True); return False
    if not order.get("시험값고정"):
        try:
            fx = json.load(open(os.path.join(ART, "설정", "확정값.json"), encoding="utf-8")).get("덧칠")
            if fx is not None and float(fx) <= 0: print(f"  ── 확정값 덧칠 0(폐지) — 주문 세기 {st} 무시, 덧칠 단계 건너뜀", flush=True); return False
        except Exception: pass
    return True


def main_episode(rn):
    """한 화의 그림 주문을 통째로: ① 기준 없는 인물의 기준 후보 ② 본 그림 ③ 눈 감음·입 벌림 변형. 결과는 결과\\<회차>_평가용\\."""
    path = os.path.join(ART, "주문", rn + ".json")
    if not os.path.exists(path): print("  주문 파일 없음:", path, flush=True); return
    with open(path, encoding="utf-8") as f: order = json.load(f)
    global READ_RES, REF_SHRINK
    if order.get("읽기크기") is not None: READ_RES = int(order["읽기크기"])
    if order.get("인물축소"): REF_SHRINK = int(order["인물축소"])
    t0 = time.time()
    ep_import_refs(order)   # 본편 4차: 설정표 앞모습 → 규격서\인물\엄마_가안.png(승인 전 가안)
    plan = ep_plan(order, rn)
    if not os.path.exists(_ep_ref("sae")): print("  새댁 기준 그림 없음 — 멈춤:", _ep_ref("sae"), flush=True); return
    os.makedirs(plan["out"], exist_ok=True); os.makedirs(plan["cand"], exist_ok=True)
    only = bool(order.get("기준만"))
    if only and not plan["후보"]: print("  기준이 이미 다 있음 — 할 일 없음", flush=True); return
    import art_setup
    ex = art_setup.step_qwen21_fast(); fast = ex.get("4걸음")
    print(f"  4걸음 학습 파일: {fast or '없음(25걸음)'}", flush=True)
    if order.get("걸음") and int(order["걸음"]) == 4 and not fast:
        print("  주문서 「걸음」 4 인데 4걸음 학습 파일이 없음 — 멈춤(25걸음으로 몰래 바꾸지 않음)", flush=True); return
    _put_node()
    if not comfy.start(): return
    for w in plan["기준없음"]: print(f"  {w}: 기준 없음 — 후보 {int(order.get('장수') or 3)}장 → {plan['cand']}", flush=True)
    if only:
        _ep_batch(plan["후보"], fast, "기준 후보"); print(f"  ── 기준만 끝 {time.time() - t0:.0f}초 (골라서 규격서\\인물\\<인물>_기준.png 로 넣을 것)", flush=True); return
    for gid in plan["건너뜀"]: print(f"  {gid}: 기준 없음 — 건너뜀", flush=True)
    if order.get("합성만"): main_recomp(order, rn, plan, fast, t0); return   # 2026-12-01 본편 3차: 배경판만 다시 + 흰 바탕 인물 가져와 합성만
    ep_scenery(order, plan["out"])   # 사람·소품 없는 풍경 컷: 배경판이 곧 열쇠 그림(큐원 안 거침)
    t1 = time.time(); n = _ep_batch(plan["후보"] + plan["본"], fast, "본 그림")
    print(f"  ── 본 그림 끝 {n}장, {time.time() - t1:.0f}초", flush=True)
    _ep_follow(plan["본"], fast, order)   # 배치검수가 있는 장만: 화면 맞춤 → 따름 검사 → 어긋나면 씨앗 바꿔 2번까지
    ep_bg_finish(plan["본"], order, plan["out"])   # 배경판 방식: 되돌리기(A)·오려 합성(C)·비교표 — 화면 맞춤(자르기) 뒤에 해야 배경판과 자리가 맞음
    if _retouch_on(order): _ep_retouch(plan["본"], order["덧칠"])
    if order.get("변형끔"): print(f"  ── 변형 끔 / 전체 {time.time() - t0:.0f}초", flush=True); return
    t2 = time.time(); n2 = _ep_batch(ep_variants(plan["본"]), fast, "변형 그림")
    print(f"  ── 변형 그림 끝 {n2}장, {time.time() - t2:.0f}초 / 전체 {time.time() - t0:.0f}초", flush=True)

def ep_scenery(order, out, art=ART):
    """주문 「풍경」[{id, 배경판, (배경판공유·배경카메라)}] → 완성 폴더의 <id>.png 로 배경판 복사(공유 판이면 이 컷 카메라로 비틀어). 만든 수."""
    n = 0
    for it in order.get("풍경") or []:
        dst = os.path.join(out, it["id"] + ".png")
        if os.path.exists(dst): continue
        ap = lambda q: (q if _isabs(q) else os.path.join(art, q)) if q else None
        plate = ap(it.get("배경판"))
        if not (plate and os.path.exists(plate)): print(f"  풍경 {it['id']}: 배경판 없음 — 건너뜀 {plate}", flush=True); continue
        sh = it.get("배경판공유") or {}
        if sh.get("원판카메라") and it.get("배경카메라") and os.path.exists(ap(sh["원판카메라"])) and os.path.exists(ap(it["배경카메라"])):
            import bg_orders; bg_orders.warp_plate(plate, ap(sh["원판카메라"]), ap(it["배경카메라"]), dst)
        else: shutil.copyfile(plate, dst)
        _ep_mark(dst, "풍경", {"배경판": plate, "허가": EP_LIC}); n += 1
        print(f"  풍경 {it['id']}: 배경판을 열쇠 그림으로", flush=True)
    return n

def check_episode(order_path, rn="점검"):
    """그림 프로그램 없이 지시문 조립만 점검(새댁 기준·뼈대는 있다고, 다른 인물 기준은 없다고 가정 → 후보와 본 그림 둘 다 보임)."""
    with open(order_path, encoding="utf-8") as f: order = json.load(f)
    ex = lambda p: p.endswith("sae_기준.png") or p.endswith("_45.png")
    p = ep_plan(order, rn, exists=ex)
    for j in p["후보"]:
        if j["이름"].endswith("_후보1"): print(f"[후보] {j['기록']['인물']} | {j['prompt']}")
    p2 = ep_plan(order, rn, exists=lambda q: True)   # 모든 기준이 있다고 치고 본 그림 전부
    for j in p2["본"]: print(f"[본] {j['이름']} | 뼈대={os.path.basename(j['pose']) if j['pose'] else '-'} | {j['prompt']}")
    for j in ep_variants(p2["본"], exists=lambda q: True): print(f"[변형] {j['이름']}")
    print("건너뜀(기준 없을 때):", p["건너뜀"])


# ── 덧칠(2026-11-30) ─ 2.1 이 그린 새 인물 기준 후보를 우리 그림 모델로 약하게 한 번 더 지나가게(그림 → 그림) ─────────
# 원인: 2.1 후보는 생김새는 다른 사람으로 잘 바뀌지만 선이 가늘고 눈·색면이 새댁 그림체(굵은 먹선·세로로 긴 큰 눈·평평한 색면)와 다름.
# 그래서 painter.py 와 같은 체크포인트·그림체 학습 파일·표본기 설정으로, 입력 그림을 원래 크기 그대로 밑그림 삼아 낮은 세기로 덧그린다.
# 인물 학습 파일(새댁)은 붙이지 않는다 — 붙이면 새신랑·엄마 얼굴이 새댁으로 바뀜.
# 주문 D:\art_train\주문\<회차>.json = {"그림": [입력 png 전체 경로, ...], "세기": [0.3, 0.45, 0.6], "지시어": "...", "빼는말": "...",
#                                     (선택) "씨앗": 20003, "학습파일": painter 주문서와 같은 형식, "단계": "완성"}
# 결과 D:\art_train\결과\<회차>_평가용\완성\<입력이름>_세기NN.png (+ 같은 이름 .json)
RT_STYLE = ("thick bold black outlines, 1990s retro anime cel style, large glossy eyes with big white highlights, "
            "flat saturated colors, plain white background")
RT_SEED = 20003
RT_CHAR = ("sae", "saechar", "인물학습")   # 인물 학습 파일로 보이는 이름은 덧칠에서 뺀다

def rt_prompts(order, R):
    """지시어·빼는 말. 비우면 painter 의 그림체 지시어(공통 + 그림자 + 품질) 사이에 레트로 꼬리표를 더한 것."""
    if order.get("지시어"): pos = order["지시어"]
    else:
        sh = (R.get("그림자") or {}).get(R.get("그림자_기본") or "없음", "")
        pos = ", ".join(x.strip(" ,") for x in (R.get("공통", ""), RT_STYLE, sh, R.get("공통_뒤", "")) if x and x.strip(" ,"))
    return pos, order.get("빼는말") or R.get("빼는말", "")

def rt_loras(order, R, resolve=None):
    """painter 와 같은 그림체 학습 파일: 주문서 「학습파일」이 있으면 그것, 없으면 사람 그림 기본(규격서 기본학습파일_인물, 비었으면 채택.txt).
    resolve: (주문, 채택 판) → [(파일, 세기)] — 점검 때는 그림 프로그램 폴더를 건드리지 않게 바꿔 끼움."""
    import painter
    if resolve is None: resolve = lambda o: painter.lora_list(o, painter.lora_name(), R)
    o = {"학습파일": order["학습파일"]} if "학습파일" in order else {"인물": ["덧칠"]}   # 「인물」은 사람 그림 기본값을 고르기 위한 표시일 뿐(인물 지시어·참고는 안 씀)
    use = resolve(o)
    drop = [n for n, _ in use if any(k in n.lower() for k in RT_CHAR)]
    if drop: print("  인물 학습 파일로 보여 뺌:", drop, flush=True)
    return [(n, w) for n, w in use if n not in drop]

def wf_retouch(img, pos, neg, lora, denoise, seed, S, R, hold=None, keep=None, fast=None):
    """img: 그림 프로그램 입력 이름(comfy.to_input 결과). 원래 크기 그대로 VAEEncode → KSampler(denoise=세기).
    keep: 가림 그림 입력 이름(흰색 = 원본 유지, 예: 두 사람 장의 새댁 자리). 그 밖만 다시 그리고(잠재 가림) 끝에 원본을 가림대로 덮음."""
    import painter
    if lora:   # painter.workflow 와 같게 학습 파일 부름말을 맨 앞에
        pre = ", ".join(t for t in dict.fromkeys(painter.trig_of(n) for n, _ in lora) if t)
        if pre: pos = pre + ", " + pos
    wf = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": comfy.CKPT}},
          "2": {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": ["1", 1]}},
          "3": {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": ["1", 1]}},
          "17": {"class_type": "LoadImage", "inputs": {"image": img}},
          "19": {"class_type": "VAEEncode", "inputs": {"pixels": ["17", 0], "vae": ["1", 2]}},
          "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["19", 0],
                "seed": int(seed), "steps": S["steps"], "cfg": S["cfg"], "sampler_name": R.get("표본기", "euler_ancestral"),
                "scheduler": R.get("일정", "normal"), "denoise": float(denoise)}},
          "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
          "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": "jj/retouch"}}}
    m, c = ["1", 0], ["1", 1]
    for i, (n, w) in enumerate(lora):   # painter.workflow 와 같은 번호(8, 20, 21 …)로 차례로 겹침
        k = "8" if i == 0 else str(19 + i)
        wf[k] = {"class_type": "LoraLoader", "inputs": {"model": m, "clip": c, "lora_name": n, "strength_model": w, "strength_clip": w}}
        m, c = [k, 0], [k, 1]
    wf["2"]["inputs"]["clip"] = c; wf["3"]["inputs"]["clip"] = c; wf["5"]["inputs"]["model"] = m
    if hold:   # 선잡기: 입력 그림의 윤곽선만 뽑아 붙잡고(모양 유지) 세기를 높여 우리 모델이 선을 제 손으로 다시 긋게 함
        wf["40"] = {"class_type": "AnimeLineArtPreprocessor", "inputs": {"image": ["17", 0], "resolution": 1024}}
        wf["41"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": comfy.UNION}}
        cn = ["41", 0]
        if comfy.has_node("SetUnionControlNetType"):
            wf["42"] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["41", 0], "type": "canny/lineart/anime_lineart/mlsd"}}; cn = ["42", 0]
        wf["43"] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["2", 0], "negative": ["3", 0], "control_net": cn, "image": ["40", 0],
                    "strength": float(hold.get("세기", 0.5)), "start_percent": 0.0, "end_percent": float(hold.get("끝", 0.6))}}
        wf["5"]["inputs"]["positive"] = ["43", 0]; wf["5"]["inputs"]["negative"] = ["43", 1]
    if keep:   # 기본 노드만: 가림 읽기 → 뒤집어 「다시 그릴 곳」 → 잠재 가림 → 그린 뒤 원본을 가림대로 덮어 제외 인물은 픽셀 그대로
        wf["50"] = {"class_type": "LoadImage", "inputs": {"image": keep}}
        wf["51"] = {"class_type": "ImageToMask", "inputs": {"image": ["50", 0], "channel": "red"}}
        wf["52"] = {"class_type": "InvertMask", "inputs": {"mask": ["51", 0]}}
        wf["53"] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": ["19", 0], "mask": ["52", 0]}}
        wf["5"]["inputs"]["latent_image"] = ["53", 0]
        wf["54"] = {"class_type": "ImageCompositeMasked", "inputs": {"destination": ["6", 0], "source": ["17", 0], "x": 0, "y": 0,
                    "resize_source": False, "mask": ["51", 0]}}
        wf["7"]["inputs"]["images"] = ["54", 0]
    if fast: painter.apply_fast(wf, fast)   # 2026-12-01 빠른판(규격서 「빠른판」·채택 파일 「덧칠」): 8걸음 + 걸음 줄이기 학습 파일
    return wf, pos

def _rt_run(make, src, R):
    """make(빠른판 설정 또는 None) → (wf, pos). 덧칠도 빠른판이 채택됐으면 빠른판으로 그리고, 입력 대비 선따름·색 이탈·채도 검사에
    걸리면 그 장만 느린판(28걸음)으로 한 번 더 → (결과 파일 경로 또는 None, 지시어, 기록)."""
    import painter
    fv = painter.fast_conf(R, "덧칠")
    def go(v):
        wf, pos = make(v); res = comfy.run(wf, timeout=1800)
        imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
        return (comfy.out_path(imgs[0]) if imgs else None), pos, wf["5"]["inputs"]["steps"]
    out, pos, st = go(fv)
    rec = {"빠른판": fv["이름"] if fv else None, "걸음": st, "실행초": comfy.LAST.get("실행초")}
    if out and fv and (fv.get("되돌림") or {}).get("켬", True):
        ok, why, val = painter.fast_check({}, out, fv, src=src); rec["빠른판점검"] = val
        if not ok:
            print(f"  덧칠 빠른판 기준 미달 {why} — 느린판으로 다시", flush=True)
            out, pos, st = go(None); rec.update({"빠른판": None, "느린판되돌림": why, "걸음": st, "실행초": comfy.LAST.get("실행초")})
    return out, pos, rec

def rt_extra(order, src):
    """인물별 덧붙임 지시(주문 "추가": {"파일 이름 앞머리": "지시"}). 나이·머리색처럼 인물마다 달라야 하는 것(눈썹 색·숱 등)을 공통 지시어에 섞지 않으려고."""
    base = os.path.basename(src)
    return "".join(", " + v for k, v in (order.get("추가") or {}).items() if base.startswith(k) and v)

def rt_plan(order, rn, art=ART):
    """(입력, 세기, 저장 경로) 목록. 파일은 만들지 않는다."""
    out = os.path.join(art, "결과", rn + "_평가용", "완성")
    jobs = []
    for src in order.get("그림") or []:
        base = os.path.splitext(os.path.basename(src))[0]
        for s in order.get("세기") or [0.3, 0.45, 0.6]:
            jobs.append((src, float(s), os.path.join(out, f"{base}_세기{int(round(float(s) * 100)):02d}.png")))
    return out, jobs

def main_retouch(rn):
    import painter
    path = os.path.join(ART, "주문", rn + ".json")
    if not os.path.exists(path): print("  주문 파일 없음:", path, flush=True); return
    with open(path, encoding="utf-8") as f: order = json.load(f)
    R = painter.rules()
    S = (R.get("단계") or {}).get(order.get("단계") or "완성") or {"steps": 28, "cfg": 5.0}
    out, jobs = rt_plan(order, rn); os.makedirs(out, exist_ok=True)
    pos0, neg = rt_prompts(order, R)
    if not comfy.start(): return
    print("  2.1 내리기:", "됨" if comfy.free() else "실패(그대로 진행)", flush=True)
    try: lora = rt_loras(order, R)
    except Exception as e: print("  학습 파일 준비 실패", str(e)[:300], flush=True); return
    print(f"  체크포인트 {comfy.CKPT} · 학습 파일 {lora or '없음'} · 표본기 {R.get('표본기', 'euler_ancestral')}/{R.get('일정', 'normal')} "
          f"· 걸음 {S['steps']} · 안내 {S['cfg']} · {len(jobs)}장", flush=True)
    t0 = time.time(); n = 0
    for src, s, dst in jobs:
        if os.path.exists(dst): continue
        if not os.path.exists(src): print("  입력 없음:", src, flush=True); continue
        t = time.time()
        try:
            inp = comfy.to_input(src)
            out_, pos, frec = _rt_run(lambda fv: wf_retouch(inp, pos0 + rt_extra(order, src), neg, lora, s, order.get("씨앗") or RT_SEED, S, R, order.get("선잡기"), fast=fv), src, R)
            if not out_: print("  결과 없음", os.path.basename(dst), flush=True); continue
            shutil.move(out_, dst); n += 1
            with open(dst[:-4] + ".json", "w", encoding="utf-8") as f:
                json.dump({"방식": "덧칠", "입력": src, "세기": s, "지시어": pos, "빼는말": neg, "체크포인트": comfy.CKPT, "학습파일": lora,
                           "표본기": R.get("표본기", "euler_ancestral"), "일정": R.get("일정", "normal"), "걸음": S["steps"], "안내": S["cfg"],
                           "씨앗": int(order.get("씨앗") or RT_SEED), "허가": "입력은 " + EP_LIC + " 그림 — 결과도 평가용", "걸린초": round(time.time() - t, 1),
                           "빠른판": frec.get("빠른판"), "느린판되돌림": frec.get("느린판되돌림"), "걸음_실제": frec.get("걸음"), "실행초": frec.get("실행초")},
                          f, ensure_ascii=False, indent=1)
            print(f"  덧칠 {os.path.basename(dst)} {time.time() - t:.0f}초", flush=True)
        except Exception as e:
            print("  덧칠 실패", os.path.basename(dst), str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
            _ep_revive()
    print(f"  ── 덧칠 끝 {n}장, {time.time() - t0:.0f}초 → {out}", flush=True)

def check_retouch(order_path, rules_path=None, rn="점검"):
    """그림 프로그램 없이 조립만 점검: 일감 목록과 첫 일감의 작업 흐름 JSON 을 찍는다."""
    import painter
    with open(order_path, encoding="utf-8") as f: order = json.load(f)
    R = json.load(open(rules_path, encoding="utf-8")) if rules_path else painter.rules()
    S = (R.get("단계") or {}).get(order.get("단계") or "완성") or {"steps": 28, "cfg": 5.0}
    out, jobs = rt_plan(order, rn)
    pos0, neg = rt_prompts(order, R)
    fake = lambda o: [("jj_style_test.safetensors", 0.8)] + ([("sae_char_test.safetensors", 0.7)] if "인물" in o else [])   # 인물 학습 파일이 빠지는지도 봄
    lora = rt_loras(order, R, resolve=fake)
    for src, s, dst in jobs: print(f"[일감] {os.path.basename(src)} 세기 {s} → {dst}")
    wf, _ = wf_retouch("jj/" + os.path.basename(jobs[0][0]), pos0, neg, lora, jobs[0][1], order.get("씨앗") or RT_SEED, S, R)
    print(json.dumps(wf, ensure_ascii=False, indent=1))
    return wf

def main(rn="판17_큐원"):
    import art_setup
    if not os.path.exists(art_setup.QWDONE):
        if comfy.alive():   # 그림 프로그램을 새 판으로 올리려면 먼저 끔
            import painter; painter.restart_comfy(); time.sleep(5)
        art_setup.step_qwen21()
    if not comfy.start(): return
    ref = os.path.join(ART, "규격서", "인물", "sae_기준.png")
    out = os.path.join(ART, "결과", rn + "_평가용", "완성"); os.makedirs(out, exist_ok=True)
    for name, pose, what in TESTS:
        for tag, lw in (("일관성", 1.0), ("없음", 0.0)) if name in ("화남", "달리기") else (("일관성", 1.0),):
            dst = os.path.join(out, f"{rn}-새댁-{name}-{tag}.png")
            if os.path.exists(dst): continue
            pp = os.path.join(ART, pose)
            prompt = f"{what}, matching the stick-figure pose in <image2>. {KEEP}" if os.path.exists(pp) else f"{what}. {KEEP}"
            t = time.time()
            try:
                res = comfy.run(wf_edit(ref, pp if os.path.exists(pp) else None, prompt, 20003, lw), timeout=3600)
                imgs = [x for n in res.values() for x in (n.get("images") or [])]
                if not imgs: print("  결과 없음", name); continue
                shutil.move(comfy.out_path(imgs[0]), dst)
                json.dump({"지시어": prompt, "뼈대": pose, "일관성학습": lw, "걸린초": round(time.time() - t, 1), "허가": "Qwen Research License — 평가용"},
                          open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                print(f"  {name}-{tag} {time.time() - t:.0f}초", flush=True)
            except Exception as e: print("  실패", name, str(e)[:300], flush=True)

def self_test():
    """그림 프로그램 없이: 인형 색 이름·신발 규칙·90년대 마감·장면 덧칠 꼬리표·가림 작업 흐름·화그림 일감 조립."""
    import tempfile
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and c
    _rd = tempfile.mkdtemp(prefix="갈래_"); os.makedirs(os.path.join(_rd, "주문"))
    json.dump({"걸음": 4, "그림": [{"id": "s01_tape_measure_정면", "인물": "소품"}]}, open(os.path.join(_rd, "주문", "큐원소품_2_4화_첫장.json"), "w", encoding="utf-8"))
    json.dump([{"id": "p1"}], open(os.path.join(_rd, "주문", "옛판.json"), "w", encoding="utf-8"))
    must(_route("큐원소품_2_4화_첫장", _rd) == "main_episode" and _route("s01L본편_화그림", _rd) == "main_episode" and _route("옛판", _rd) == "main"
         and _route("판17_큐원", _rd) == "main" and _route("판17_2511몰", _rd) == "main_batch" and _route("x_걸음비교", _rd) == "main_steps21",
         "갈래: 주문서가 화그림 주문(「그림」 목록)이면 이름에 「화그림」이 없어도 화그림 갈래(12-02 새댁 표정 시험으로 빠짐 재발 막기)")
    fr = ("Close-up of her face. Background: a small real estate office with a desk. Framing rule: keep this exact shot size; crop the picture tightly as described, "
          "the legs and feet are outside the frame and must not be shown; do not pull the camera back to a full body view.")
    a = ep_canvas({"인물": "sin", "지시문": fr}, False)
    must("flat blue figure with the character from <image2>" in a and "orange-red" not in a, "신랑 혼자: 파랑 = <image2>")
    must("must not be shown" in a and "Footwear rule" not in a, "배치캔버스: 발이 안 잡히는 화면은 신발 글 없이 화면 크기 지키기만(2026-11-30 전신으로 물러남 재발 방지)")
    must(a.endswith(EP_RETRO), "배치캔버스 끝에 90년대 마감")
    b = ep_canvas({"인물": "sae", "함께": "sin", "지시문": "Two-shot in the living room."}, True)
    must("flat orange-red figure with the character from <image2> and the flat blue figure with the character from <image3>" in b, "두 사람: 주황빨강 → <image2>, 파랑 → <image3>")
    c = ep_canvas({"인물": "엄마", "함께": "통장", "지시문": "x."}, True)
    must("flat purple figure" in c and "flat green figure" in c, "엄마 보라·통장 연두")
    must(not ep_canvas({"인물": "sae", "지시문": "x.", "_레트로끔": True}, False).endswith(EP_RETRO), "레트로끔이면 뺌")
    must(ep_prompt({"인물": "sae", "장면": True, "지시문": "x."}, False).endswith(EP_RETRO) and ep_prompt({"인물": "sae", "함께": "sin", "지시문": "x."}, True).endswith(EP_RETRO), "EP_SCENE·EP_TOGETHER 끝에 90년대 마감")
    must(EP_RETRO not in ep_prompt({"인물": "sae", "지시문": "x."}, False), "흰 바탕 단독 그림엔 안 붙임")
    pos, neg = rt_scene("solo, full body, standing, front view, white background, simple background, retro artstyle, 1990s (style), thick black outlines, plain white background",
                        "lowres, 2girls, multiple boys, gradient background, colored background, cropped, gradient", 2)
    must("white background" not in pos and "solo" not in pos and "retro artstyle" in pos and "1990s (style)" in pos, f"장면 덧칠 지시어: {pos}")
    must("2girls" not in neg and "colored background" not in neg and "gradient" in neg and neg.endswith("blank background"), f"장면 덧칠 빼는 말: {neg}")
    must(ep_has_bg(a) and not ep_has_bg(ep_prompt({"인물": "sae", "지시문": "x."}, False)), "배경 있는 장면 판별")
    R = {"표본기": "euler_ancestral", "일정": "normal"}
    wf, _ = wf_retouch("jj/a.png", "p", "n", [], 0.7, 1, {"steps": 28, "cfg": 5.0}, R, {"세기": 0.65, "끝": 0.75} if False else None, keep="jj/a_가림.png")
    must(wf["5"]["inputs"]["latent_image"] == ["53", 0] and wf["7"]["inputs"]["images"] == ["54", 0] and wf["54"]["inputs"]["mask"] == ["51", 0], "가림 덧칠 작업 흐름(잠재 가림 + 원본 덮기)")
    order = {"그림": [{"id": "c01a", "인물": "sae", "함께": "sin", "지시문": fr, "배치": "/x/c01a_배치.png", "배치캔버스": True, "배치검수": "/x/c01a_검수.json"}]}
    global ART
    _art0 = ART; ART = tempfile.mkdtemp(prefix="qart_")   # 대표 컴퓨터의 규격서(인물 「그림고정」 등)에 흔들리지 않게 빈 폴더로
    try:
        pl = ep_plan(order, "점검", art=ART, exists=lambda q: True)
    finally: ART = _art0
    j = pl["본"][0]
    why = [f"{k}={v!r}" for k, v, want in (("배치검수", j.get("배치검수"), "/x/c01a_검수.json"), ("인물들", j.get("인물들"), ["sae", "sin"]), ("배경", j.get("배경"), True)) if v != want]
    must(not why, "화그림 일감에 배치검수·인물들·배경 표시" + (f" — 다른 값: {'; '.join(why)} (파이썬 {sys.version.split()[0]}, {os.name})" if why else ""))
    pl2 = ep_plan(dict(order, 레트로끔=True), "점검", exists=lambda q: True)
    must(EP_RETRO in j["prompt"] and EP_RETRO not in pl2["본"][0]["prompt"], "주문서 「레트로끔」")
    # 4:3 캔버스(2026-11-30): 1152×864 배치 그림이 그대로 캔버스가 되는가
    must(node21_size(1152, 864, 1024) == (1184, 896), "원인 재현: 읽기크기 1024 면 1152×864 가 1184×896 으로 바뀜(ComfyUI 계산)")
    must(node21_size(1152, 864, 0) == (1152, 864) and node21_size(832, 1248, 0) == (832, 1248), "읽기크기 0 이면 32 배수 캔버스는 그대로")
    for rr, sh in ((1024, 0), (1024, 512), (0, 512), (0, 0)):
        res, side = ep_read_plan(j, rr, sh)
        must(res == 0 and node21_size(1152, 864, res) == (1152, 864) and side == (sh or rr), f"배치캔버스는 주문 읽기크기 {rr}·인물축소 {sh} 와 상관없이 1152×864 캔버스(인물 줄임 {side})")
    must(ep_read_plan({"기록": {"방식": "변형"}}, 1024, 512) == (0, 0), "눈 감음·입 벌림 변형도 그린 그림 크기 그대로")
    must(ep_read_plan({"기록": {}}, 1024, 512) == (1024, 0), "배치 없는 그림은 주문 읽기크기 그대로")
    must(fit_1mp(1152, 864) == (1152, 864) and fit_1mp(832, 1248) == (832, 1248), "2511 경로: 32 배수 약 100만 화소는 맞추기 없이 그대로")
    w2, h2 = fit_1mp(1000, 750)
    must(w2 % 32 == 0 and h2 % 32 == 0, f"2511 경로: 다른 크기는 32 배수로 맞춤 {w2}x{h2}(옛 100만 화소 노드는 1182×887 같은 크기를 냄)")
    ko = {"인물축소": 512, "그림": [{"id": "sae_w1", "인물": "sae", "흰캔버스": [1024, 1024], "지시문": "Draw the character from <image2> as a tiny chibi."},
                                    {"id": "통장_w1", "인물": "통장", "흰캔버스": [1024, 1024], "지시문": "x."}]}
    pk = ep_plan(ko, "점검", exists=lambda q: "통장" not in q)
    kj = pk["본"][0] if pk["본"] else {}
    must(len(pk["본"]) == 1 and kj["ref"].endswith("흰_1024x1024.png") and kj["pose"].endswith(("sae_기준.png", "sae_큐원기준.png")) and kj["prompt"].endswith(EP_BLANK)
         and not pk["후보"] and pk["건너뜀"] == ["통장_w1"], "흰캔버스: 첫째 = 빈 흰 1024 캔버스, 둘째 = 인물 기준, 기준 없으면 후보를 뽑지 않고 건너뜀")
    must(ep_read_plan(kj, 1024, 512) == (0, 512) and node21_size(1024, 1024, 0) == (1024, 1024), "흰캔버스: 캔버스 1024×1024 그대로, 인물 기준은 512 로 줄임")
    sm = ep_follow_summary(2, [], 0, ["c01a_43", "c03b_43"])
    must(sm["판단못함"] == 2 and sm["따름"] == 0 and "판단 못 함 2장" in sm["글"], f"따름 검사 집계: 판단 못 함을 어긋남 0 으로 치지 않고 따로 셈 — {sm['글']}")
    import inspect
    src = inspect.getsource(_ep_follow)
    must(src.index("_ep_batch(redo") < src.index("comfy.free()   # 2026-11-30 고침") < src.index("if check(j, k)"), "다시 그린 직후 메모리를 비우고 자세 인식")
    must(src.count("_ep_batch(") == 1 and "for j in pend: _ep_stash" in src, "따름 다시 그리기는 돌림마다 한 묶음(본체를 장마다 다시 올리지 않음)")
    # 2026-11-30 4:3 시험 고침: 함께 목록 · 안경 고정 · 사진 낱말 · 인형 색
    lo = {"그림": [{"id": "k02e", "인물": "엄마", "함께": ["통장"], "지시문": "x.", "배치": "/x/a.png", "배치캔버스": True}]}
    lj = ep_plan(lo, "점검", exists=lambda q: True)["본"][0]
    must(lj["layout"] and lj["layout"].endswith("통장_기준.png") and "<image3>" in lj["prompt"], "함께가 목록([\"통장\"])이어도 둘째 인물 기준 그림이 들어감")
    sin = ep_canvas({"인물": "sin", "지시문": "Chest-up shot of the man. Background: the stained wall of an old apartment building, softly blurred street."}, False)
    must("round thin-rimmed" in sin and "never without" in sin and sin.index("round thin-rimmed") < sin.index("Finish it"), "새신랑이 나오면 둥근 테 고정 문장(기준 그림보다 앞섬)")
    must("stained wall" not in sin and "blurred" not in sin and "simplified painted" in sin, f"배경 사진 낱말을 그린 그림 낱말로: {sin[:200]}")
    must("round thin-rimmed" not in ep_canvas({"인물": "sae", "지시문": "x."}, False), "새신랑이 없는 장엔 안경 문장 없음")
    must("blurry price-like label" in ep_unphoto("a plain blurry price-like label"), "글자를 못 읽게 하는 흐림은 그대로")
    must("must not look like a photograph" in EP_RETRO and "no lens blur" in EP_RETRO, "레트로 꼬리: 배경도 손그림 포스터컬러 배경판·사진 금지")
    import tempfile
    tf = os.path.join(tempfile.mkdtemp(), "k10b_검수.json")
    with open(tf, "w", encoding="utf-8") as f: json.dump({"관절": {"엄마": {"색": [232, 92, 64]}}}, f)
    must(ep_doll_color("엄마", {"배치검수": tf}) == "orange-red" and ep_doll_color("엄마") == "purple", "인형 색은 배치 검수에 실제 칠한 색이 먼저(엄마가 주황빨강으로 칠해진 장)")
    must(ep_prompt({"인물": "sin", "고침": "make the glasses square"}, False).startswith("Keep everything in <image1>"), "기준 그림 한 군데 고치기(고침)")
    ok = self_test_bg() and ok
    print("자체 검사", "통과" if ok else "실패")
    return ok

def self_test_bg():
    """배경판 2단계(가·나·다) — 지시문·일감 조립, 합성 캔버스, 되돌리기, 오려 합성, 비교표, 덧붙임 참고 자리."""
    import tempfile
    import numpy as np
    from PIL import Image
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    say = ("Waist-up two-shot, eye level: the man from <image1> with round glasses stands at the left; the woman from <image2> sits at the right. "
           "Background: a dim living room before dawn. Framing rule: keep this exact shot size; crop tightly as described, the lower body is outside the frame and must not be shown; do not pull the camera back to a full body view.")
    base = {"인물": "sin", "함께": ["sae"], "지시문": say, "배치검수": "/x/k12e_검수.json", "배경판": "/x/판.png", "씨앗": 40001}
    order = {"그림": [dict(base, id="k12e_A1", 배경판방식="합성", 인형층="/x/k12e_인형층.png", 인형마스크="/x/k12e_인형마스크.png", 소품상자=True, 되돌리기={"넓힘비율": 0.03}),
                      dict(base, id="k12e_B1", 배경판방식="참고", 배치="/x/k12e_배치.png", 배치캔버스=True),
                      dict(base, id="k12e_C1", 배경판방식="흰바탕", 인형층="/x/k12e_인형층.png", 앞가림="/x/k12e_앞가림.png")]}
    pl = ep_plan(order, "점검", art="/art", exists=lambda q: True); J = {j["이름"]: j for j in pl["본"]}
    a, b, c = J.get("k12e_A1", {}), J.get("k12e_B1", {}), J.get("k12e_C1", {})
    must(len(pl["본"]) == 3 and not pl["건너뜀"], "가·나·다 세 일감")
    must(a["ref"].endswith("k12e_A1_합성캔버스.png") and a["pose"].endswith("sin_기준.png") and a["layout"].endswith("sae_기준.png"), "가: 첫째 = 합성 캔버스, 둘째·셋째 = 두 인물 기준")
    must("Background:" not in a["prompt"] and "living room" not in a["prompt"] and "Keep the background of <image1> exactly as it is" in a["prompt"], "가: 지시문의 Background 문장을 빼고 「배경은 그대로」")
    must("flat blue figure with the character from <image2> and the flat orange-red figure with the character from <image3>" in a["prompt"], "가: 신랑(파랑) → <image2>, 새댁(주황빨강) → <image3>")
    must("into a phone, drawn" in ep_canvas(dict(order["그림"][0], 소품상자="a phone"), True), "소품 이름 글")
    must(EP_PROPS in a["prompt"] and "round thin-rimmed" in a["prompt"] and "never without" in a["prompt"], "가: 소품 노랑 상자 문장 · 둥근 테 고정 문장")
    must("The background is a hand-painted" not in a["prompt"] and "Turn the plain boxes" not in a["prompt"], "가: 배경을 새로 그리라는 문장 없음")
    must(a["배경판"]["방식"] == "합성" and a["배경판"]["인형마스크"] == "/x/k12e_인형마스크.png", "가: 되돌리기 정보")
    must(b["ref"] == "/x/k12e_배치.png" and b["덧참고"] == ["/x/판.png"] and "<image4> is the finished hand-painted background board" in b["prompt"] and "Background:" not in b["prompt"], "나: 회색 배치 캔버스 + 배경판 <image4>")
    must(c["ref"].endswith("k12e_C1_흰바탕캔버스.png") and "the background stays pure white everywhere" in c["prompt"], "다: 흰 바탕 + 인형층 캔버스")
    must(ep_read_plan(a, 1024, 512) == (0, 512) and ep_read_plan(c, 1024, 512) == (0, 512), "가·다: 캔버스 제 크기, 인물 512")
    h0 = comfy.to_input; comfy.to_input = lambda p: "jj/" + os.path.basename(p)
    try:
        wf = wf_read21("/x/c.png", "/x/1.png", "p", "k", res=0, layout="/x/2.png", extra=["/x/판.png"])
        must(wf["6"]["inputs"]["images.image_4"] == ["40", 0] and wf["40"]["inputs"]["image"] == "jj/판.png", "나: 배경판이 넷째 참고 자리")
    finally: comfy.to_input = h0
    # 합성 · 되돌리기 · 오려 합성 · 비교표(작은 그림으로)
    d = tempfile.mkdtemp(prefix="qbg_"); W, H = 320, 240
    yy, xx = np.mgrid[0:H, 0:W]
    plate = np.stack([xx * 255 // W, yy * 255 // H, np.full((H, W), 180)], -1).astype(np.uint8); Image.fromarray(plate).save(os.path.join(d, "판.png"))
    lay = np.zeros((H, W, 4), np.uint8); lay[60:200, 100:160] = (52, 104, 214, 255); Image.fromarray(lay, "RGBA").save(os.path.join(d, "층.png"))
    msk = np.where(lay[..., 3] > 0, 255, 0).astype(np.uint8); Image.fromarray(msk).save(os.path.join(d, "마스크.png"))
    cv = ep_compose(os.path.join(d, "판.png"), os.path.join(d, "층.png"), os.path.join(d, "캔버스.png"))
    cva = np.asarray(Image.open(cv)); must((cva[100, 130] == (52, 104, 214)).all() and (cva[10, 10] == plate[10, 10]).all(), "합성 캔버스: 인형 자리는 인형, 밖은 배경판")
    res = plate.astype(int).copy() + 6; res[50:210, 90:170] = (200, 60, 60); res[5:45, 5:65] = 0   # 인물 + 큐원이 배경을 살짝·한 군데 크게 바꿈
    dst = os.path.join(d, "k12e_A1.png"); Image.fromarray(np.clip(res, 0, 255).astype(np.uint8)).save(dst)
    with open(dst[:-4] + ".json", "w", encoding="utf-8") as f: json.dump({}, f)
    r = ep_revert(dst, os.path.join(d, "판.png"), os.path.join(d, "마스크.png"), 0.03, 6, 0.05)
    out = np.asarray(Image.open(dst)).astype(int)
    must(np.abs(out[5:45, 5:65] - plate[5:45, 5:65]).max() <= 1 and np.abs(out[230, 10] - plate[230, 10]).max() <= 1, "되돌리기: 마스크 밖은 배경판 원본")
    must((out[130, 130] == (200, 60, 60)).all(), "되돌리기: 인물 자리는 큐원 결과")
    must((out[200 + 8, 130] == (200, 60, 60)).all(), "되돌리기: 발 아래 그림자 여유(아래로 늘림) 안은 큐원 결과")
    must(r["경고"] and r["밖변화면적"] > 0 and os.path.exists(dst[:-4] + "_되돌리기전.png") and json.load(open(dst[:-4] + ".json", encoding="utf-8")).get("되돌리기"), f"되돌리기 기록·경고 {r}")
    r2 = ep_revert(dst, os.path.join(d, "판.png"), os.path.join(d, "마스크.png"), 0.03, 6, 0.05)
    must(r2["밖변화면적"] == r["밖변화면적"], "되돌리기를 두 번 돌려도 되돌리기 전 그림에서 다시 셈")
    wd = os.path.join(d, "k12e_C1.png"); wimg = np.full((H, W, 3), 255, np.uint8); wimg[60:200, 100:160] = (200, 60, 60); Image.fromarray(wimg).save(wd)
    fr = np.zeros((H, W), np.uint8); fr[150:180, 100:160] = 255; Image.fromarray(fr).save(os.path.join(d, "앞가림.png"))   # 무릎 높이 가구(발은 보임)
    ck = os.path.join(d, "검수.json"); json.dump({"화면": [W, H], "인물": {"sin": {"발": [130, 200], "발화면안": True, "머리폭px": 40}}}, open(ck, "w", encoding="utf-8"))
    import cutout; m0 = cutout.MODEL; cutout.MODEL = "/없음"
    try: rc = ep_whitecomp(wd, os.path.join(d, "판.png"), os.path.join(d, "앞가림.png"), ck)
    finally: cutout.MODEL = m0
    wo = np.asarray(Image.open(wd)).astype(int)
    must(np.abs(wo[100, 130] - (200, 60, 60)).max() <= 2 and np.abs(wo[170, 130] - plate[170, 130]).max() <= 2 and np.abs(wo[10, 10] - plate[10, 10]).max() <= 2,
         "다: 인물은 위에, 앞가림 자리와 밖은 배경판")
    must(rc["그림자"] == 1 and wo[201, 112].sum() < plate[201, 112].astype(int).sum() and wo[200, 112].sum() <= plate[200, 112].astype(int).sum() + 3, "다: 발밑 그림자 한 단계")
    jobs = [{"이름": "k12e_A1", "seed": 40001, "dst": dst, "배경판": {"방식": "합성", "배경판": os.path.join(d, "판.png")}},
            {"이름": "k12e_C1", "seed": 40001, "dst": wd, "배경판": {"방식": "흰바탕", "배경판": os.path.join(d, "판.png")}}]
    cp = ep_compare(jobs, os.path.join(d, "비교표.png"), cell=(160, 120))
    must(Image.open(cp).size == (160 * 4, 34 + 120 + 26), "비교표: 배경판 | 가 | 나 | 다, 컷·씨앗마다 한 줄")
    return self_test_da() and ok

def self_test_da():
    """「다」 확정판: 기본 방식 · 씨앗 · 같은 작업 · 방향 문장 · 소품 컷 · 발 닿는 점 맞춤 · 바닥 위 그림자 · 경고."""
    import tempfile
    import numpy as np
    from PIL import Image
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    must(ep_bg_mode({"배경판": "p.png"}) == "흰바탕" and ep_bg_mode({"배경판": "p.png", "배경판방식": "가"}) == "합성"
         and ep_bg_mode({"배경판": "p.png", "배경판방식": "참고"}) == "참고" and ep_bg_mode({}) is None and ep_bg_mode({"배경판": "p", "배경판방식": "끔"}) is None,
         "배경판이 있으면 고르지 않아도 「다」, 가·나는 고를 때만, 끔이면 옛 방식")
    d = tempfile.mkdtemp(prefix="qda_"); W, H = 320, 240
    ck = os.path.join(d, "k04a_검수.json")
    json.dump({"화면": [W, H], "지평선": {"화면y": 100}, "카메라": {"세로화각": 46.0, "기울기": 0.0},
               "인물": {"sae": {"머리꼭대기": [80, 60], "발": [80, 200], "발화면안": True, "머리폭px": 30, "화면점유": 0.08, "머리가운데": [80, 72], "카메라와시선각": 150.0},
                        "sin": {"머리꼭대기": [230, 40], "발": [230, 210], "발화면안": True, "머리폭px": 32, "화면점유": 0.1, "머리가운데": [230, 53], "카메라와시선각": 152.0}},
               "관절": {"sae": {"색": [232, 92, 64], "점": {"1": [80, 90], "10": [86, 198], "13": [74, 198]}}, "sin": {"색": [52, 104, 214], "점": {"1": [230, 75], "10": [236, 208], "13": [224, 208]}}},
               "검사": {"통과": True, "걸림": []}}, open(ck, "w", encoding="utf-8"))
    base = {"인물": "sae", "함께": ["sin"], "지시문": "Two people from behind.", "배경판": "/x/판.png", "인형층": "/x/k04a_인형층.png", "배치검수": ck}
    order = {"그림": [dict(base, id="k04a_1", 씨앗=40001), dict(base, id="k04a_2", 씨앗=40002)]}
    pl = ep_plan(order, "점검", art="/art", exists=lambda q: True)["본"]
    must([j["seed"] for j in pl] == [40001, 40002], f"배치캔버스 일감도 주문 씨앗을 씀(옛 판은 둘 다 {EP_SEED})")
    must(all(j["배경판"]["방식"] == "흰바탕" and j["배경판"]["바닥마스크"].endswith("k04a_바닥마스크.png") and j["배경판"]["배경카메라"].endswith("k04a_배경카메라.json")
             and j["배경판"]["인형전체마스크"].endswith("k04a_인형전체마스크.png") for j in pl), "다 일감: 바닥마스크·배경카메라·인형전체마스크를 인형층 옆에서 찾음")
    pr = pl[0]["prompt"]
    must("flat orange-red figure is seen from directly behind" in pr and "flat blue figure is seen from directly behind" in pr and "the background stays pure white everywhere" in pr,
         "방향 문장: 뒤로 선 인형마다(카메라와시선각 150도)")
    must("seen from directly behind" not in ep_plan(dict(order, 방향문장끔=True), "점검", art="/art", exists=lambda q: True)["본"][0]["prompt"], "주문 「방향문장끔」이면 뺌(확인 시험 한 가지 변수)")
    ck2 = os.path.join(d, "k12e_검수.json"); c2 = json.load(open(ck, encoding="utf-8")); c2["검사"] = {"통과": False, "걸림": ["sin 카메라에 뒤통수·이마만 보임"]}
    json.dump(c2, open(ck2, "w", encoding="utf-8"))
    f2 = ep_facing(dict(base, 배치검수=ck2))
    must("orange-red figure" in f2 and "blue figure" not in f2, "배치 자체 검사에 걸린 인물은 방향 문장을 안 붙임(배치 탓)")
    sp = ep_plan({"그림": [{"id": "k12a", "인물": "소품", "소품상자": True, "지시문": "A laptop on the table.", "배경판": "/x/판.png", "인형층": "/x/k12a_인형층.png"}]}, "점검", art="/art", exists=lambda q: True)["본"][0]
    must("Turn each yellow box into the object" in sp["prompt"] and "no people at all" in sp["prompt"] and sp["배경판"]["소품만"] and not sp["인물항목"], "사람 없는 소품 컷: 노랑 상자만 소품으로, 흰 바탕")
    jj = [{"이름": "a", "key": "k1", "seed": 1, "dst": "/x/a.png"}, {"이름": "b", "key": "k1", "seed": 1, "dst": "/x/b.png"}, {"이름": "c", "key": "k1", "seed": 2, "dst": "/x/c.png"}]
    must(ep_mark_same(jj, exists=lambda q: False) == 1 and jj[1].get("같은작업") == "/x/a.png" and not jj[2].get("같은작업"), "같은 읽은 결과·같은 씨앗 장은 그리지 않고 표시(B2 실패 재발 방지)")
    # 0330 의상 대장 5절 안팎: 주문 「안팎」이 신발 문장을 정함(인물 설정의 실내화 꼬리표는 그대로 두고 덮어씀)
    gE = dict(base, 배치검수=ck, 안팎="현관(신발 신은 채)"); sE = ep_canvas_feet("Two people.", gE, ep_life_place(gE))
    must("still standing on the entrance step" in sE and "white sneakers" in sE and "pink soft indoor slippers" not in sE, f"현관(신발 신은 채): 바깥 신발 문장 — {sE[-160:]}")
    gO = dict(base, 배치검수=ck, 안팎="바깥"); sO = ep_canvas_feet("Two people.", gO, ep_life_place(gO))
    must("outdoor shoes" in sO and "white sneakers" in sO, "바깥: 바깥 신발 문장")
    gI = dict(base, 배치검수=ck, 안팎="실내", 생활장소="집밖"); sI = ep_canvas_feet("Two people.", gI, ep_life_place(gI))
    must("pink soft indoor slippers" in sI and "sneakers" not in sI, "실내: 「생활장소」·바깥 카메라보다 「안팎」이 먼저 — 실내화 문장")
    must(ep_side_place("해당 없음") is None and ep_side_place("현관") == "현관", "안팎 「해당 없음」은 건너뜀, 그냥 「현관」은 생활 규칙 현관(양말)")
    must(_ep_files("/x/k.png")[4].endswith("_흰바탕.png"), "다시 그릴 때 흰바탕 원본도 함께 옮김(옛 합성 원본이 새 그림을 가리지 않게)")
    # 발 닿는 점 맞춤: 흰 그림의 두 사람이 인형보다 왼쪽·작게 그려짐 → 발이 3D 닿는 점으로, 키가 인형 높이로
    yy, xx = np.mgrid[0:H, 0:W]
    plate = np.stack([np.full((H, W), 200), np.full((H, W), 180), np.full((H, W), 150)], -1).astype(np.uint8); plate[120:] = (120, 125, 130)   # 위 벽, 아래(120~) 바닥
    Image.fromarray(plate).save(os.path.join(d, "판.png"))
    fl = np.zeros((H, W), np.uint8); fl[120:] = 255; Image.fromarray(fl).save(os.path.join(d, "k04a_바닥마스크.png"))
    full = np.zeros((H, W), np.uint8); full[60:201, 70:91] = 255; full[40:211, 218:243] = 255; Image.fromarray(full).save(os.path.join(d, "k04a_인형전체마스크.png"))
    json.dump({"화면": [W, H], "세로화각": 46.0, "기울기": 0.0, "숙임각": -1.0,
               "발닿는점": {"sae": {"오른발": {"점": [86, 200], "판정": "바닥 위"}, "왼발": {"점": [74, 200], "판정": "바닥 위"}},
                         "sin": {"오른발": {"점": [236, 210], "판정": "바닥 위"}, "왼발": {"점": [224, 210], "판정": "바닥 위"}, "앉음": False}}},
              open(os.path.join(d, "k04a_배경카메라.json"), "w", encoding="utf-8"))
    wimg = np.full((H, W, 3), 255, np.uint8); wimg[70:181, 55:71] = (200, 60, 60); wimg[60:200, 205:221] = (60, 90, 200)   # 새댁 110줄(인형 141)·왼쪽으로, 신랑 140줄(인형 171)·위로 그려짐
    wd = os.path.join(d, "k04a_1.png"); Image.fromarray(wimg).save(wd)
    bp = {"인형전체마스크": os.path.join(d, "k04a_인형전체마스크.png"), "바닥마스크": os.path.join(d, "k04a_바닥마스크.png"), "배경카메라": os.path.join(d, "k04a_배경카메라.json")}
    import cutout; m0 = cutout.MODEL; cutout.MODEL = "/없음"
    try: r = ep_whitecomp(wd, os.path.join(d, "판.png"), None, ck, bp)
    finally: cutout.MODEL = m0
    o = np.asarray(Image.open(wd)).astype(int)
    red = (np.abs(o - (200, 60, 60)).sum(-1) < 40); blue = (np.abs(o - (60, 90, 200)).sum(-1) < 40)
    ry, rx = np.nonzero(red); by, bx = np.nonzero(blue)
    must(abs(ry.max() - 200) <= 2 and abs(rx.mean() - 80) <= 3 and abs(by.max() - 210) <= 2 and abs(bx.mean() - 230) <= 3,
         f"발바닥(가장 아래 줄)이 3D 발 닿는 점으로: 새댁 아래 {ry.max()}·가운데 {rx.mean():.0f}(목표 200·80), 신랑 {by.max()}·{bx.mean():.0f}(210·230)")
    must(abs((ry.max() - ry.min()) - 140) <= 4 and abs((by.max() - by.min()) - 170) <= 4, f"키는 인형 전체 마스크 높이로: 새댁 {ry.max() - ry.min()}(140) · 신랑 {by.max() - by.min()}(170)")
    sh = (np.abs(o - plate.astype(int) * 0.8).sum(-1) < 6) & ~red & ~blue
    must(sh[195:215, 60:100].any() and sh[200:220, 210:250].any() and not sh[:120].any(), "그림자: 두 사람 발밑 바닥에만(벽 쪽 0)")
    must(r["바닥마스크"] and r["배경카메라"] and not r["경고"] and all(v["바닥판정"] == "바닥 위" for v in r["인물"].values()), f"기록: {ep_comp_line(r)}")
    # 벽 쪽으로 번지는 그림자 막기 · 바닥 밖 경고
    json.dump({"화면": [W, H], "발닿는점": {"sae": {"가운데": {"점": [80, 110], "판정": "바닥 밖"}}, "sin": {"오른발": {"점": [236, 210], "판정": "바닥 위"}}}},
              open(os.path.join(d, "k04a_배경카메라.json"), "w", encoding="utf-8"))
    cutout.MODEL = "/없음"
    try: r2 = ep_whitecomp(wd, os.path.join(d, "판.png"), None, ck, bp)
    finally: cutout.MODEL = m0
    o2 = np.asarray(Image.open(wd)).astype(int)
    sh2 = (np.abs(o2 - plate.astype(int) * 0.8).sum(-1) < 6)
    must(any("바닥마스크 밖" in w for w in r2["경고"]) and not sh2[:120].any(), f"발 닿는 점이 바닥 밖이면 경고, 그림자는 벽으로 안 번짐 — {r2['경고']}")
    must(os.path.exists(wd[:-4] + "_흰바탕.png") and np.array_equal(np.asarray(Image.open(wd[:-4] + "_흰바탕.png")), wimg), "다시 돌아도 흰바탕 원본에서 새로 합성")
    # 바닥마스크·배경카메라가 없으면 건너뛰고 알림(검수 「발」로 맞춤)
    cutout.MODEL = "/없음"
    try: r3 = ep_whitecomp(wd, os.path.join(d, "판.png"), None, ck, {})
    finally: cutout.MODEL = m0
    must(any("바닥마스크 없음" in w for w in r3["경고"]) and any("배경카메라.json 없음" in w for w in r3["경고"]) and all(v.get("근거", "").startswith("검수 발") for v in r3["인물"].values()),
         "3D 새 출력이 없으면 알리고 검수 「발」로 맞춤")
    cutout.MODEL = "/없음"   # 바닥마스크만 없고 인형 전체 마스크는 있음 → 맨 아래 줄을 발 닿는 점으로(지시된 대체 규칙)
    try: r5 = ep_whitecomp(wd, os.path.join(d, "판.png"), None, ck, {"인형전체마스크": bp["인형전체마스크"]})
    finally: cutout.MODEL = m0
    o5 = np.asarray(Image.open(wd)).astype(int); b5y, b5x = np.nonzero(np.abs(o5 - (60, 90, 200)).sum(-1) < 40)
    must(any("인형 전체 마스크 맨 아래 줄" in w for w in r5["경고"]) and abs(b5y.max() - 210) <= 2 and abs(b5x.mean() - 230) <= 3
         and any(v.get("근거", "").startswith("인형전체마스크") for v in r5["인물"].values()), f"바닥마스크 없으면 인형 전체 마스크 맨 아래 줄로 맞추고 알림(신랑 아래 {b5y.max()}·{b5x.mean():.0f})")
    # 앉은 사람·발이 화면 밖: 그대로 두고 표시
    c3 = json.load(open(ck, encoding="utf-8")); c3["인물"]["sin"]["발화면안"] = False; c3["인물"]["sae"]["발화면안"] = False
    ck3 = os.path.join(d, "k12e_검수2.json"); json.dump(c3, open(ck3, "w", encoding="utf-8"))
    cutout.MODEL = "/없음"
    try: r4 = ep_whitecomp(wd, os.path.join(d, "판.png"), None, ck3, {})
    finally: cutout.MODEL = m0
    o4 = np.asarray(Image.open(wd)).astype(int); r4y, r4x = np.nonzero(np.abs(o4 - (200, 60, 60)).sum(-1) < 40)
    must(all(v["맞춤"].startswith("머리 자리") for v in r4["인물"].values()) and r4["그림자"] == 0 and abs(r4x.mean() - 80) <= 3 and abs(r4y.min() - 57) <= 3,
         f"0330 발이 화면 밖인 컷: 사람별 덩어리를 인형 머리 자리로 옮기고 그림자는 안 그림(새댁 가운데 {r4x.mean():.0f}·꼭대기 {r4y.min()}) {[v['맞춤'] for v in r4['인물'].values()]}")
    cutout.MODEL = "/없음"
    try: r4o = ep_whitecomp(wd, os.path.join(d, "판.png"), None, ck3, {"옛오리기": True})
    finally: cutout.MODEL = m0
    must(all("발이 화면 밖" in v["맞춤"] for v in r4o["인물"].values()), "주문 「옛오리기」면 옛 길(그대로 두고 머리 크기 화면 맞춤에 맡김)")
    wb = np.full((H, W, 3), 255, np.uint8); wb[100:H, 55:71] = (200, 60, 60); wb[60:200, 205:221] = (60, 90, 200)   # 새댁이 화면 아래 끝에 걸침(허리 컷)
    wbd = os.path.join(d, "k12e_b.png"); Image.fromarray(wb).save(wbd)
    cutout.MODEL = "/없음"
    try: rb = ep_whitecomp(wbd, os.path.join(d, "판.png"), None, ck3, {})
    finally: cutout.MODEL = m0
    ob_ = np.asarray(Image.open(wbd)).astype(int); by_, bx_ = np.nonzero(np.abs(ob_ - (200, 60, 60)).sum(-1) < 40)
    must(by_.max() >= H - 2 and abs(bx_.mean() - 80) <= 3 and os.path.exists(wbd[:-4] + "_인물자리.png"),
         f"아래 끝에 걸친 사람은 위로 떠오르지 않고(맨 아래 {by_.max()}) 옆으로만 머리 자리에 맞춤(가운데 {bx_.mean():.0f}) · 인물자리 그림 남김")
    mt_ = ep_plate_match(wbd, os.path.join(d, "판.png"), {"인형전체마스크": bp["인형전체마스크"]})
    lg = np.zeros((4, 4, 4), np.float32); lg[..., :3] = (230, 200, 170); lg[..., 3] = 255
    tg_ = _people_grade(lg, "/x/s01L-배경-식탁-동트기전-k12e.png", {}, 4, 4); tn_ = _people_grade(lg.copy(), "/x/s01L-배경-식탁-낮-k12e.png", {}, 4, 4)
    must(tg_ == "동트기전" and lg[0, 0, :3].mean() < 0.8 * 200 and lg[0, 0, 2] > lg[0, 0, 0] - 40 and tn_ is None, f"인물 층도 배경판 이름의 시간대로 같은 색 기울임(동트기 전 {lg[0, 0, :3]}), 낮은 그대로")
    must(mt_.get("인물자리뺌") and mt_.get("통과"), f"배경판 대조는 합성한 인물 자리를 뺌(인형 둘레 밖으로 나간 몸을 어긋남으로 안 셈) {mt_}")
    # 2026-12-01 k04a 고침: 흰 바탕 단계 지시문에서 장소를 지움 · 인형 둘레 밖 버림 · 배경 그려짐·인형 색 묻음 검사 · 최종 배경판 대조
    k04 = ("Full-body shot from behind, slightly low angle: the woman from <image1> and the man from <image2> stand side by side with their backs to us on a pavement and tilt their heads far back, "
           "looking up at a very old gray four-story apartment building with stained walls, a cracked entrance and a leaning balcony railing. Pale pastel colors. "
           "Gaze: both look up at the top floors of the building, nobody looks at the camera. Framing rule: show the full figure(s) head to toe inside the frame; do not crop the legs.")
    st = ep_strip_place(k04)
    must(not re.search(r"pavement|building|balcony|stained|entrance", st) and "tilt their heads far back, looking up." in st and "nobody looks at the camera" in st and "Framing rule" in st,
         f"흰 바탕 단계: 장소 묘사를 지우고 인물·시선·화면 문장은 남김 — {st}")
    must(ep_strip_place("Gaze: her eyes look down at the small passbook character on the desk out of frame.") == "Gaze: her eyes look down at the small passbook character out of frame.",
         "시선 대상(인물)은 남기고 받침 가구만 지움")
    pw = ep_plan({"그림": [dict(base, id="k04a_w", 지시문=k04)]}, "점검", art="/art", exists=lambda q: True)["본"][0]["prompt"]
    must("pavement" not in pw.split("Draw only")[0] and "This picture has no place at all" in pw and "no building" in pw and "only position markers" in pw
         and "orange-red and blue" in pw, "흰 바탕 지시문: 장소 없음 강제 + 인형 색(주황빨강·파랑)은 표시일 뿐")
    pk = ep_plan({"그림": [dict(base, id="k12e_w", 지시문="Waist-up two-shot.", 소품상자="a thin laptop open on the table, a phone")]}, "점검", art="/art", exists=lambda q: True)["본"][0]["prompt"]
    must("on the table" not in pk and "a thin laptop open, a phone" in pk and "no table, no desk, no tablecloth" in pk, "소품 문장: 받침 가구(on the table)를 빼고 물건만")
    pg = ep_plan({"그림": [dict(base, id="k12e_g", 지시문="Waist-up two-shot.", 소품상자="a black smartphone with a dark screen", 소품상자색="gray")]}, "점검", art="/art", exists=lambda q: True)["본"][0]["prompt"]
    must("flat gray boxes into a black smartphone" in pg and "not gray" in pg and "yellow" not in pg.split("Turn the small")[1][:200] and "both sleeves and cuffs is cream" in pg,
         "사람이 든 소품: 회색 상자 문장 + 색은 글로 · 새댁 의상 고정(양 소매 크림)")
    must("round thin-rimmed glasses" in ep_canvas({"인물": "sin", "지시문": "the man with square horn-rimmed glasses smiles."}, False)
         and "square horn-rimmed" not in ep_canvas({"인물": "sin", "지시문": "the man with square horn-rimmed glasses smiles."}, False), "옛 지시문의 사각 뿔테를 둥근 테로(대표 정정)")
    # 2026-12-01 0020 재시험 고침: 바깥 컷 신발(장소 낱말을 지우기 전에 장소를 정함) · 흰 바탕 단계 효과 낱말 빼기
    json.dump({"야외": True}, open(os.path.join(d, "밖_배경카메라.json"), "w", encoding="utf-8"))
    pw2 = ep_canvas(dict(base, 지시문=("Full-body shot from behind: the woman from <image1> and the man from <image2> stand on a pavement looking up at an old building. "
                                                       "Framing rule: show the full figure(s) head to toe inside the frame; do not crop the legs."), 배경카메라=os.path.join(d, "밖_배경카메라.json")), True)
    must("Footwear rule" in pw2 and "outdoors" in pw2 and "white sneakers" in pw2 and "slippers;" not in pw2 and "pavement" not in pw2.split("Footwear")[0],
         "바깥 컷(배경카메라 야외): 장소 낱말을 지워도 신발 규칙은 바깥(운동화)")
    cs_ = json.load(open(ck, encoding="utf-8")); [v.update(화면점유=0.017) for v in cs_["인물"].values()]; cks = os.path.join(d, "k04a_원경검수.json"); json.dump(cs_, open(cks, "w", encoding="utf-8"))
    must(ep_feet_in_frame({"배치검수": cks}) is True, "원경(사람마다 화면의 1.7%)도 발이 화면 안이면 신발 규칙 대상")
    must("outdoors" in ep_canvas(dict(base, 지시문="Full-body shot: the woman from <image1> stands on a pavement in front of an old apartment building. Framing rule: show the full figure(s) head to toe inside the frame.", 배경카메라=None), True),
         "배경카메라가 없어도 지우기 전 지시문 낱말로 바깥 판정")
    ks = ("Waist-up two-shot, eye level: the man from <image1> with round glasses stands at the left holding a smartphone out toward the woman with a hopeful wide-eyed grin and sparkles around him; "
          "the woman from <image2> sits at the right with her chin on her hand.")
    t, fx = ep_strip_fx(ks)
    must("sparkle" not in t and "with a hopeful wide-eyed grin;" in t and fx == ["and sparkles around him"], f"흰 바탕 단계: 효과 낱말(반짝이) 빼고 기록 — {t[:160]} / {fx}")
    # 인형 둘레 밖 버림: 흰 그림에 인형에서 먼 곳(왼쪽 위)에 회색 「건물」을 그림 → 최종 그림 그 자리는 배경판
    bimg = wimg.copy(); bimg[0:50, 0:60] = (120, 120, 120); bimg[60:200, 214:218] = (232, 92, 64)   # 건물 + 신랑 소매에 인형 주황빨강
    bd = os.path.join(d, "k04a_b.png"); Image.fromarray(bimg).save(bd)
    lay = np.zeros((H, W, 4), np.uint8); lay[60:201, 70:91] = (232, 92, 64, 255); lay[40:211, 218:243] = (52, 104, 214, 255); lay[150:160, 150:170] = (232, 168, 36, 255)   # 소품 상자
    Image.fromarray(lay, "RGBA").save(os.path.join(d, "k04a_인형층.png"))
    bpk = dict(bp, 인형층=os.path.join(d, "k04a_인형층.png"))
    json.dump({"화면": [W, H], "세로화각": 46.0, "발닿는점": {"sae": {"가운데": {"점": [80, 200], "판정": "바닥 위"}}, "sin": {"가운데": {"점": [230, 210], "판정": "바닥 위"}}}},
              open(os.path.join(d, "k04a_배경카메라.json"), "w", encoding="utf-8"))
    kr = ep_keep_region(bpk, W, H)
    must(kr is not None and kr[155, 160] and not kr[10, 10] and kr[100, 80], "남길 영역 = 인형 전체 마스크 ∪ 인형층(소품 상자 포함), 넓힘")
    au = ep_white_audit(bd, bpk, ["sae", "sin"], ck, save=os.path.join(d, "k04a_b_흰바탕검사0.png"))
    must(any("배경 그려짐" in x for x in au["걸림"]) and any("인형 색 묻음" in x for x in au["걸림"]), f"흰 바탕 검사: 배경 그려짐·인형 색 묻음을 잡음 — {au}")
    must(os.path.exists(os.path.join(d, "k04a_b_흰바탕검사0.png")) and au.get("자리그림"), "걸린 장은 「어디가」 그림(빨강 인형 색·파랑 둘레 밖)을 남김")
    cimg = np.full((H, W, 3), 255, np.uint8); cimg[70:181, 55:71] = (120, 180, 150); cimg[60:200, 205:221] = (150, 190, 120)   # 옷이 인형 색과 다른 깨끗한 그림
    Image.fromarray(cimg).save(os.path.join(d, "k04a_clean.png"))
    au0 = ep_white_audit(os.path.join(d, "k04a_clean.png"), bpk, ["sae", "sin"], ck)
    must(not au0["걸림"], f"깨끗한 흰 바탕 그림은 통과 — {au0}")
    cutout.MODEL = "/없음"
    try: rb = ep_whitecomp(bd, os.path.join(d, "판.png"), None, ck, bpk)
    finally: cutout.MODEL = m0
    ob = np.asarray(Image.open(bd)).astype(int)
    must((np.abs(ob[0:40, 0:50] - plate[0:40, 0:50].astype(int)).max() <= 1) and rb["버린면적"] > 0.02 and any("버림" in w for w in rb["경고"]),
         f"인형 둘레 밖에 그린 건물은 버리고 배경판(버린 면적 {rb['버린면적']})")
    pm = ep_plate_match(bd, os.path.join(d, "판.png"), bpk)
    must(pm["통과"] and pm["밖같음"] >= 0.99, f"최종 대조: 인형 둘레 밖 = 배경판 {pm}")
    Image.fromarray(bimg).save(os.path.join(d, "k04a_c.png"))   # 합성이 빠진 그림(흰 바탕·건물 그대로)
    pm2 = ep_plate_match(os.path.join(d, "k04a_c.png"), os.path.join(d, "판.png"), bpk)
    must(pm2["통과"] is False and pm2["흰빈자리"] > 0.08, f"합성이 빠진 장은 대조에서 걸림(k04a 재발 감지) {pm2}")
    # 2026-12-01 0110 k04a 재현: 인형은 화면 20%, 큐원은 사람을 70% 크기로 온전히 그림 → 사람별 덩어리를 통째로 줄여 발 닿는 점에(머리까지)
    full2 = np.zeros((H, W), np.uint8); full2[150:201, 75:86] = 255; full2[150:211, 225:236] = 255; Image.fromarray(full2).save(os.path.join(d, "작은_인형전체마스크.png"))
    lay2 = np.zeros((H, W, 4), np.uint8); lay2[150:201, 75:86] = (232, 92, 64, 255); lay2[150:211, 225:236] = (52, 104, 214, 255); Image.fromarray(lay2, "RGBA").save(os.path.join(d, "작은_인형층.png"))
    c5 = json.load(open(ck, encoding="utf-8"))
    c5["인물"]["sae"].update({"머리꼭대기": [80, 150], "발": [80, 200], "머리폭px": 10, "머리가운데": [80, 155], "화면점유": 0.01}); c5["인물"]["sin"].update({"머리꼭대기": [230, 150], "발": [230, 210], "머리폭px": 10, "머리가운데": [230, 155], "화면점유": 0.01})
    c5["관절"]["sae"]["점"] = {"1": [80, 160], "10": [82, 199], "13": [78, 199]}; c5["관절"]["sin"]["점"] = {"1": [230, 160], "10": [232, 209], "13": [228, 209]}
    ck5 = os.path.join(d, "작은_검수.json"); json.dump(c5, open(ck5, "w", encoding="utf-8"))
    json.dump({"화면": [W, H], "발닿는점": {"sae": {"가운데": {"점": [80, 200], "판정": "바닥 위"}}, "sin": {"가운데": {"점": [230, 210], "판정": "바닥 위"}}}}, open(os.path.join(d, "작은_배경카메라.json"), "w", encoding="utf-8"))
    big = np.full((H, W, 3), 255, np.uint8)
    big[30:200, 40:90] = (230, 220, 190); big[30:60, 50:80] = (120, 80, 50)      # 새댁: 크림 몸 + 갈색 머리(위 30줄)
    big[20:210, 170:230] = (150, 200, 140); big[20:55, 180:220] = (20, 20, 20)  # 새신랑: 연두 몸 + 검은 머리
    big[0:10, 0:320] = (90, 90, 90)                                              # 위 띠: 건물 같은 잡물(두 모서리에 걸침)
    bgd = os.path.join(d, "k04a_큰.png"); Image.fromarray(big).save(bgd)
    bp5 = {"인형전체마스크": os.path.join(d, "작은_인형전체마스크.png"), "인형층": os.path.join(d, "작은_인형층.png"), "바닥마스크": bp["바닥마스크"], "배경카메라": os.path.join(d, "작은_배경카메라.json")}
    au5 = ep_white_audit(bgd, bp5, ["sae", "sin"], ck5)
    must(au5.get("사람덩어리") == 2 and 0.02 < au5["배경그려짐"] < 0.06, f"흰 바탕 검사: 크게 그린 사람 두 덩어리는 배경으로 안 세고 위 띠 잡물(4%)만 셈 {au5}")
    cutout.MODEL = "/없음"
    try: r5b = ep_whitecomp(bgd, os.path.join(d, "판.png"), None, ck5, bp5)
    finally: cutout.MODEL = m0
    o5b = np.asarray(Image.open(bgd)).astype(int)
    hair = np.abs(o5b - (120, 80, 50)).sum(-1) < 60; blk = np.abs(o5b - (20, 20, 20)).sum(-1) < 40
    hy, hx = np.nonzero(hair); ky_, kx_ = np.nonzero(blk)
    must(len(hy) and len(ky_) and abs(hy.min() - 150) <= 4 and abs(ky_.min() - 150) <= 4 and abs(hx.mean() - 80) <= 8 and abs(kx_.mean() - 230) <= 8 and not (np.abs(o5b[5, 150] - (90, 90, 90)).sum() < 10),
         f"크게 그린 사람을 통째로 줄여 머리까지 인형 자리에(새댁 머리 위 {hy.min() if len(hy) else None}, 신랑 {ky_.min() if len(ky_) else None} · 목표 150), 위 띠 잡물은 버림 — {ep_comp_line(r5b)}")
    must(all("사람별" in v["맞춤"] and v["배율"] < 0.4 for v in r5b["인물"].values()) and any("경고만" in w for w in r5b["경고"]), "배율 한도(0.75)로 자르지 않고 경고만")
    kpc = ep_point_canvas(os.path.join(d, "작은_인형층.png"), os.path.join(d, "점경캔버스.png"))
    pc = np.asarray(Image.open(os.path.join(d, "점경캔버스.png")).convert("RGB")); nw = np.nonzero((pc.min(-1) < 250).any(1))[0]
    must(kpc and kpc > 1.5 and ((nw[-1] - nw[0] + 1) / H > 0.4) and abs(nw[-1] - 0.9 * H) < 3 and ep_point_canvas(os.path.join(d, "k04a_인형층.png"), os.path.join(d, "x.png")) is None,
         f"점경 캔버스: 작은 인형 무리(화면 25%)를 {kpc}배 키워(가로 92% 한도) 발 90% 줄에, 큰 인형은 그대로")
    sd = os.path.join(d, "완성"); os.makedirs(sd, exist_ok=True)
    must(ep_scenery({"풍경": [{"id": "k02a", "배경판": os.path.join(d, "판.png")}, {"id": "k02b", "배경판": "/없음.png"}]}, sd) == 1
         and os.path.exists(os.path.join(sd, "k02a.png")), "풍경 컷: 배경판이 곧 열쇠 그림, 판이 없으면 건너뜀")
    # 2026-12-01 0330 합성 1 재현: 휴대폰 모서리 옆 흰 바탕 조각을 인물 분리가 사람으로 잡음 + 반투명 가장자리에 흰 바탕이 섞임
    fw = np.full((120, 120, 3), 255, np.uint8); fa = np.zeros((120, 120), np.float32)
    fw[20:100, 30:60] = (30, 30, 40); fa[20:100, 30:60] = 1.0                    # 휴대폰(검정)
    fa[30:50, 60:72] = 1.0                                                        # 흰 조각(마스크만 사람, 색은 흰 바탕)
    fw[70:90, 40:50] = (250, 250, 250)                                            # 휴대폰 안쪽 흰 화면 반사(검정 테 안) — 지켜야 함
    fw[20:100, 29] = (128, 128, 133); fa[20:100, 29] = 0.5                        # 반투명 가장자리(검정 50% + 흰 50%)
    a2, im2, npx = _white_fringe(fa, Image.fromarray(fw))
    r2 = np.asarray(im2).astype(int)
    must(npx >= 200 and a2[40, 66] == 0 and a2[80, 45] == 1.0 and abs(r2[50, 29] - np.array([1, 1, 11])).max() <= 4,
         f"흰 테 깎기: 바깥에 이어진 흰 조각 {npx}px 를 투명으로, 검정 테 안 흰 화면은 지킴, 반투명 가장자리 색은 흰 바탕을 뺀 원래 색({r2[50, 29].tolist()})")
    fs = np.zeros((120, 160), np.float32); fs[30:110, 20:150] = 1.0; fsh = np.full((120, 160, 3), 255, np.uint8); fsh[30:110, 20:150] = (60, 60, 60)
    fsh[100:110, 30:60] = (252, 252, 252)                                         # 아래 끝 흰 운동화(외곽선 끊김)
    a3, _i3, _n3 = _white_fringe(fs, Image.fromarray(fsh))
    must(a3[105, 40] == 1.0, "흰 테 깎기: 덩어리 아래 6%(흰 운동화)는 깎지 않음")
    # 2026-12-01 0330: 붙은 두 사람(내민 팔 끝 휴대폰이 옆 사람에 닿음)을 뼈대 가까운 쪽으로 나눔 — 휴대폰이 내민 사람 쪽에 남음
    cm = np.zeros((200, 300), bool); cm[40:200, 40:110] = True; cm[80:95, 110:200] = True; cm[70:110, 200:215] = True; cm[40:200, 215:280] = True
    pp = [{"점": {1: (75, 60), 2: (55, 70), 5: (95, 70), 6: (150, 88), 7: (205, 88), 8: (60, 150), 11: (90, 150), 0: (75, 45)}},
          {"점": {1: (247, 60), 2: (225, 70), 5: (270, 70), 8: (235, 150), 11: (260, 150), 0: (247, 45), 3: (222, 120)}}]
    sp = _skel_split(cm, pp, 2)
    must(sp is not None and sp[0][90, 205] and sp[0][88, 160] and sp[1][150, 250], "뼈대 나눔: 휴대폰(팔 끝)은 내민 사람 덩어리에(가운데 기둥 자르기면 휴대폰이 잘림)")
    # 2026-12-01 본편 3차 「합성만」: 흰 바탕 인물을 원본 폴더에서 가져오고(합성한 장은 _흰바탕.png, 합성 전에 멈춘 장은 본 그림), 새로그림 장만 그림
    rd = tempfile.mkdtemp(prefix="합성만_"); s1 = os.path.join(rd, "결과", "s01L본편_화그림_평가용", "완성"); s2 = os.path.join(rd, "결과", "s01L본편1_화그림_평가용", "완성")
    nw = os.path.join(rd, "결과", "s01L본편3_화그림_평가용", "완성")
    for d_ in (s1, s2): os.makedirs(d_, exist_ok=True)
    Image.new("RGB", (8, 6), (255, 255, 255)).save(os.path.join(s1, "k05a_흰바탕.png")); Image.new("RGB", (8, 6), (9, 9, 9)).save(os.path.join(s1, "k05a.png"))
    json.dump({"흰바탕합성": {"x": 1}, "따름": {"판정": "따름"}, "씨앗": 7}, open(os.path.join(s1, "k05a.json"), "w", encoding="utf-8"))
    Image.new("RGB", (8, 6), (250, 250, 250)).save(os.path.join(s2, "k05c.png")); json.dump({"씨앗": 3}, open(os.path.join(s2, "k05c.json"), "w", encoding="utf-8"))
    jobs = [{"이름": k, "dst": os.path.join(nw, k + ".png")} for k in ("k05a", "k05c", "k10z", "k09e_시점")]
    od = {"흰바탕가져옴": ["결과/s01L본편_화그림_평가용/완성", "결과/s01L본편1_화그림_평가용/완성"], "그림": [{"id": "k09e_시점", "새로그림": True}]}
    rr = ep_reuse_white(jobs, od, art=rd)
    r5 = json.load(open(os.path.join(nw, "k05a.json"), encoding="utf-8"))
    must(rr["가져옴"] == ["k05a", "k05c"] and rr["원본없음"] == ["k10z"] and rr["새로그림"] == ["k09e_시점"]
         and np.asarray(Image.open(os.path.join(nw, "k05a.png")))[0, 0, 0] == 255 and os.path.exists(os.path.join(nw, "k05c_흰바탕.png"))
         and "흰바탕합성" not in r5 and r5["씨앗"] == 7 and r5["가져옴"]["원본따름"] == "따름",
         f"합성만: 합성한 장은 _흰바탕.png 를, 합성 전 장은 본 그림을 가져오고(옛 합성·따름 기록은 지움), 원본 없는 장은 그리지 않고 적음 {rr}")
    return self_test_cast() and ok

def self_test_cast():
    """본편 4차(2026-12-01): 그림 번호 뒤바뀜 · 인형층에 있는데 주문에 없는 사람(함께/안그림·지운 사본) · 인형 색 남음 · 엄마 기준 가안 · 의상 대장 신발."""
    import tempfile
    import numpy as np
    from PIL import Image
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    k03f = ("Full-body shot. The man from <image2> with round glasses stands in the center; the woman from <image1> stands smaller at the far left edge. "
            "Gaze: the man looks at his wife.")
    fx, chg = ep_fix_refs(k03f, ["sin", "sae"])
    must(chg == {"<image2>": "<image1>", "<image1>": "<image2>"} and "The man from <image1>" in fx and "the woman from <image2>" in fx, f"k03f: 인물 sin·함께 sae 인데 글이 남자=<image2> → 번호를 차례에 맞춤 {chg}")
    must(ep_fix_refs("the woman from <image1> and the man from <image2>", ["sae", "sin"])[1] is None
         and ep_fix_refs("Over the man's shoulder: the woman from <image1> fills the right; the man from <image2> at the left.", ["sae", "sin"])[1] is None,
         "차례가 맞으면 그대로(「over the man's shoulder」 같은 앞 낱말에 안 걸림)")
    ck = {"화면": [320, 240], "인물": {"sin": {"화면점유": 0.30, "보이는비율": 1.0}, "sae": {"화면점유": 0.047, "보이는비율": 1.0}, "통장": {"화면점유": 0.0, "보이는비율": 0.0}}}
    c1 = ep_cast({"인물": "sin", "지시문": "Close-up of the man. He looks at the small passbook character out of frame."}, ck)
    must(c1["안그림"] == ["sae"] and c1["함께"] == [] , f"k01b: 화면 끝에 조금 걸친 새댁(4.7%)·지시문에 없음 → 안그림, 화면 밖 통장은 셈하지 않음 {c1}")
    c2 = ep_cast({"인물": "sae", "지시문": "Close-up of the woman's profile."}, {"인물": {"sae": {"화면점유": 0.26}, "sin": {"화면점유": 0.108, "보이는비율": 1.0}}})
    must(c2["함께"] == ["sin"] and not c2["안그림"], f"k06d: 화면 10.8% 새신랑 → 함께에 넣음 {c2}")
    c3 = ep_cast({"인물": "sae", "함께": ["sin"], "지시문": "the woman from <image1> and the man from <image2>. Background: a desk with a tiny passbook character."},
                 {"인물": {"sae": {"화면점유": 0.2}, "sin": {"화면점유": 0.2}, "통장": {"화면점유": 0.017, "보이는비율": 1.0}}})
    must(c3["안그림"] == ["통장"] and c3["함께"] == ["sin"] and "자리(둘)" in c3["기록"][0], f"k06g: 지시문에 나와도 기준 그림 자리가 차면 안그림 {c3['기록']}")
    must(ep_mentions("her eyes look up at her mother who is out of frame", "엄마") is False and ep_mentions("the mother points", "엄마"), "화면 밖이라고 적은 조각의 인물은 「나옴」으로 안 셈")
    # 지운 사본: 두 인형(주황빨강 왼쪽, 파랑 오른쪽 끝) → 파랑만 지움
    d = tempfile.mkdtemp(prefix="인형지움_"); W, H = 320, 240
    L = np.zeros((H, W, 4), np.uint8); L[40:220, 60:140] = (232, 92, 64, 255); L[30:80, 75:125] = (110, 60, 40, 255); L[60:200, 280:320] = (52, 104, 214, 255); L[60:90, 285:315] = (240, 200, 180, 255)
    Image.fromarray(L, "RGBA").save(os.path.join(d, "k01b_인형층.png"))
    M = (L[..., 3] > 0).astype(np.uint8) * 255; Image.fromarray(M).save(os.path.join(d, "k01b_인형마스크.png")); Image.fromarray(M).save(os.path.join(d, "k01b_인형전체마스크.png"))
    ckf = {"화면": [W, H], "인물": {"sin": {"화면점유": 0.19, "발화면안": False}, "sae": {"화면점유": 0.05, "발화면안": True}},
           "관절": {"sin": {"색": [232, 92, 64], "점": {"0": [100, 50], "1": [100, 90], "8": [90, 180], "11": [110, 180]}}, "sae": {"색": [52, 104, 214], "점": {"0": [300, 70], "1": [300, 100], "8": [295, 190], "11": [305, 190]}}},
           "발닿는점": {"sae": {"가운데": {"점": [300, 200]}}}, "시선": {"sae→sin": 1.0, "sin→sae": 2.0}}
    json.dump(ckf, open(os.path.join(d, "k01b_검수.json"), "w", encoding="utf-8")); json.dump({"발닿는점": {"sae": {}, "sin": {}}}, open(os.path.join(d, "k01b_배경카메라.json"), "w", encoding="utf-8"))
    g = {"id": "k01b", "인물": "sin", "인형층": os.path.join(d, "k01b_인형층.png"), "인형마스크": os.path.join(d, "k01b_인형마스크.png"), "배치검수": os.path.join(d, "k01b_검수.json")}
    er = ep_erase_cast(g, "k01b", ["sae"], art=d)
    L2 = np.asarray(Image.open(er["인형층"])); M2 = np.asarray(Image.open(er["인형전체마스크"])); c2_ = json.load(open(er["배치검수"], encoding="utf-8"))
    must(L2[100, 300, 3] == 0 and L2[70, 300, 3] == 0 and L2[100, 100, 3] == 255 and L2[50, 100, 3] == 255 and M2[100, 300] == 0 and M2[100, 100] == 255
         and "sae" not in c2_["인물"] and "sae" not in c2_["관절"] and c2_["시선"] == {} and "sae" not in json.load(open(er["배경카메라"], encoding="utf-8"))["발닿는점"],
         "안그림 사본: 그 사람 인형(몸·머리)만 인형층·마스크에서 지우고 검수·배경카메라에서 항목을 뺌")
    os.makedirs(os.path.join(d, "규격서", "인물"), exist_ok=True)
    for w_ in ("sae", "sin"): Image.new("RGB", (8, 8), (255, 255, 255)).save(os.path.join(d, "규격서", "인물", w_ + "_기준.png"))
    order = {"그림": [dict(g, 지시문="Close-up of the man.", 배경판=os.path.join(d, "판.png"))]}
    pj = ep_plan(order, "점검", art=d)["본"][0]
    must(pj["배경판"]["인형층"].endswith(os.path.join("인형지움", "k01b_인형층.png")) and pj["배치검수"].endswith(os.path.join("인형지움", "k01b_검수.json"))
         and pj["기록"]["안그림"] == ["sae"] and pj["인물들"] == ["sin"], "일감 조립: 주문에 「안그림」이 없어도 인형층을 보고 스스로 지운 사본을 씀")
    # 인형 색 남음: 파스텔로 밝아진 남은 인형(243,150,109)은 잡고, 크림 스웨터·갈색 머리는 안 잡음
    a = np.full((H, W, 3), 255, np.uint8); a[40:200, 20:110] = (243, 150, 109); a[40:200, 160:260] = (239, 227, 200); a[20:60, 170:250] = (107, 74, 53)
    r1 = ep_doll_remain(a); a[40:200, 20:110] = 255; r2 = ep_doll_remain(a)
    must(r1["걸림"] and r1["색"] == "sae" and not r2["걸림"], f"인형 색 남음: 밝아진 주황 인형 덩어리 {r1['최대덩어리']} 잡음, 크림 니트·갈색 머리만 있으면 통과 {r2['최대덩어리']}")
    a[40:200, 20:110] = (164, 113, 198); r3 = ep_doll_remain(a); a[40:200, 20:110] = (205, 190, 230); r4 = ep_doll_remain(a)
    must(r3["걸림"] and r3["색"] == "엄마" and not r4["걸림"], "보라 인형(164,113,198)은 잡고 엄마 연보라 재킷(205,190,230)은 안 잡음")
    au = ep_white_audit(_tmp_img(d, "w.png", np.where(np.arange(W)[None, :, None] < 110, np.array([243, 150, 109], np.uint8), np.uint8(255)).repeat(H, 0)), {}, ["sae"], None)
    must(any("인형 색 남음" in x for x in au["걸림"]), "흰 바탕 검사에 「인형 색 남음」 걸림 → 씨앗 바꿔 다시 그림")
    # 엄마 기준: 옛 엄마_기준.png(회색 머리 후보)는 안 씀, 가안 → 승인본 차례
    rd = tempfile.mkdtemp(prefix="엄마기준_"); pdir = os.path.join(rd, "규격서", "인물"); os.makedirs(pdir)
    Image.new("RGB", (4, 4)).save(os.path.join(pdir, "엄마_기준.png"))
    must(_ep_ref("엄마", rd).endswith("엄마_가안.png"), "옛 엄마_기준.png 가 있어도 쓰지 않음(가안 자리를 가리킴)")
    os.makedirs(os.path.join(rd, "결과", "설정_eomma", "완성")); Image.new("RGB", (4, 4), (1, 2, 3)).save(os.path.join(rd, "결과", "설정_eomma", "완성", "설정-eomma-01.png"))
    got = ep_import_refs({"기준가져오기": [{"그림": "결과/설정_eomma/완성/설정-eomma-01.png", "이름": "엄마_가안.png"}]}, art=rd)
    must(got == ["엄마_가안.png"] and _ep_ref("엄마", rd).endswith("엄마_가안.png") and os.path.exists(_ep_ref("엄마", rd)), "설정표 앞모습 → 규격서\\인물\\엄마_가안.png")
    Image.new("RGB", (4, 4)).save(os.path.join(pdir, "eomma_기준.png"))
    must(_ep_ref("엄마", rd).endswith("eomma_기준.png"), "대표 승인본 eomma_기준.png 를 넣으면 가안 대신 그것")
    pl = ep_plan({"그림": [{"id": "k10b", "인물": "엄마", "지시문": "x."}]}, "점검", art=tempfile.mkdtemp(), exists=lambda q: q.endswith("sae_기준.png"))
    must(not pl["후보"] and "k10b" in pl["건너뜀"], "엄마 기준이 없으면 큐원 기준 후보를 뽑지 않고 그 장을 건너뜀")
    must("never wears glasses" in ep_look("엄마", art=tempfile.mkdtemp()) and "jet black" in ep_looks({"인물": "sae", "함께": ["엄마"]}), "엄마 고정 설정 문장(안경 없음·검은 올림머리)")
    # 신발: 주문 「신발」(의상 대장 벌의 지시어_신발)이 생활규칙보다 먼저
    ckj = os.path.join(d, "발_검수.json"); json.dump({"화면": [W, H], "인물": {"sin": {"발화면안": True, "화면점유": 0.1}, "엄마": {"발화면안": True, "화면점유": 0.1}}}, open(ckj, "w", encoding="utf-8"))
    gS = {"인물": "엄마", "함께": ["sin"], "배치검수": ckj, "안팎": "실내", "신발": {"엄마": "no shoes, pantyhose", "sin": "black slippers"}}
    sS = ep_canvas_feet("Two people.", gS, ep_life_place(gS))
    # 세로 이음선·손 붙이기·손 검사·글자 문장
    mm = np.zeros((H, W), bool); mm[40:220, 100:180] = True
    yy, xx = np.mgrid[0:H, 0:W]; me = ((xx - 140) ** 2 / 60 ** 2 + (yy - 130) ** 2 / 90 ** 2) <= 1
    must(ep_seam_check(mm)["걸림"] and not ep_seam_check(me)["걸림"], "세로 이음선: 자로 자른 세로 가장자리는 걸림, 그린 몸 둘레는 통과")
    im_ = np.full((H, W, 3), 255, np.uint8); im_[60:200, 100:160] = (239, 227, 200); im_[120:140, 165:180] = (250, 214, 190)
    body = np.zeros((H, W), bool); body[60:200, 100:160] = True; al_ = body.astype(np.float32)
    a2_, n2_ = ep_skin_attach(Image.fromarray(im_), al_, [({"id": "sae"}, body, "머리")], W)
    must(n2_ == 300 and body[130, 170] and a2_[130, 170] == 1.0, "손 붙이기: 소매 곁에 떨어진 살색 조각(손)을 사람 덩어리에 붙임")
    hc_ = ep_hand_check(im_, {"화면": [W, H], "관절": {"sae": {"점": {"4": [172, 130], "7": [60, 130]}}}, "인물": {"sae": {"화면점유": 0.1}}})
    must(hc_["봄"] == 2 and hc_["없음"] == ["sae 왼손"], f"손 검사: 손목 둘레에 살색이 없으면 「손 없음」 {hc_}")
    must("no letters, no numbers" in ep_canvas({"인물": "소품", "소품상자": True, "지시문": "A contract paper.", "배경판": "/x/p.png"}, False), "삽입 컷: 종이·화면은 빈 면(글자는 편집에서 얹음)")
    must("the mother wears no shoes, pantyhose" in sS and "the man wears black slippers" in sS and "older woman" not in sS, f"실내: 의상 대장 신발 낱말 — {sS[-140:]}")
    return ok

def _route(rn, art=None):
    """요청 이름 → 돌릴 갈래 함수 이름. 2026-12-02 14시: 「큐원소품_2_4화_첫장」(이름에 「화그림」 없음)이 맨 끝 기본 갈래(main, 새댁 표정 시험 8종)로
    빠져 소품 대신 새댁 그림 10장이 나왔다. 뿌리: 갈래를 이름 글자로만 골랐음 → 이제 주문\\<이름>.json 이 화그림 주문(「그림」 목록)이면
    이름과 상관없이 main_episode. 이름으로 고르던 다른 시험 갈래(걸음비교·속도·몰아·2511·고침)는 그대로, 기본 갈래만 주문서 내용을 먼저 본다."""
    if "화그림" in rn: return "main_episode"
    for key, fn in (("걸음비교", "main_steps21"), ("속도", "main_speed21"), ("몰아", "main_batch21"), ("2511몰", "main_batch"), ("고침", "main_fix"), ("2511", "main2511")):
        if key in rn: return fn
    try:
        with open(os.path.join(art or ART, "주문", rn + ".json"), encoding="utf-8") as f: od = json.load(f)
        if isinstance(od, dict) and isinstance(od.get("그림"), list): return "main_episode"
    except Exception: pass
    return "main"

def _tmp_img(d, name, arr):
    from PIL import Image
    p = os.path.join(d, name); Image.fromarray(arr).save(p); return p

if __name__ == "__main__":
    _rn = sys.argv[1] if len(sys.argv) > 1 else "판17_큐원"
    if _rn == "자체검사": sys.exit(0 if self_test() else 1)
    if _rn.startswith("검수_"):   # 감시를 다시 띄우지 않고도 검수를 돌리려고 같은 작업 이름을 빌림. 「검수_<결과 폴더>」 또는 「검수_<결과 폴더>@<모델>」
        import inspector; _f, _, _m = _rn[3:].partition("@"); inspector.main(_f, _m or inspector.MODEL); sys.exit(0)
    if _rn.startswith("덧칠"): main_retouch(_rn); sys.exit(0)   # 「화그림」보다 앞: 2.1 기준 후보를 우리 그림체로 약하게 덧그림
    _fn = _route(_rn)
    if _fn == "main_episode" and "화그림" not in _rn: print(f"  주문\\{_rn}.json 이 화그림 주문(「그림」 목록)이라 이름에 「화그림」이 없어도 화그림 갈래로 감(새댁 표정 시험으로 빠지지 않게)", flush=True)
    globals()[_fn](_rn)
    if _fn == "main_episode":   # 2026-12-03 23:50 감독: 그림 서버가 모델을 못 올려 0장인데도 종료 값 0(「성공」)으로 끝나 줄이 다음으로 넘어간 일(9_경량_q5_인물·시운전 첫 번)
        try:   # → 주문한 그림이 결과 폴더에 한 장도 없으면 종료 값 3 — 줄(art_jobs)이 「실패」로 적고 바로 한 번 다시, 또 실패면 판단필요
            import glob as _gl
            _o = json.load(open(os.path.join(ART, "주문", _rn + ".json"), encoding="utf-8"))
            _ids = [g.get("id") for g in (_o.get("그림") or []) if isinstance(g, dict) and g.get("id")]
            _dir = os.path.join(ART, "결과", _rn + "_평가용")
            _have = [i for i in _ids if _gl.glob(os.path.join(_dir, "**", _gl.escape(i) + "*.png"), recursive=True)]
            if _ids and not _have:
                print(f"  ✗ 주문 {len(_ids)}장 중 결과 0장 — 실패로 끝냄(종료 값 3). 그림 서버 기록을 볼 것", flush=True); sys.exit(3)
            if _ids and len(_have) < len(_ids): print(f"  ! 주문 {len(_ids)}장 중 {len(_have)}장만 있음", flush=True)
        except SystemExit: raise
        except Exception as _ex: print(f"  0장 검사 못 함: {_ex}", flush=True)
