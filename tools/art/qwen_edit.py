# -*- coding: utf-8 -*-
r"""큐원 그림 2.1 — 기준 그림 한 장을 놓고 「자세·표정만 바꿔」 그리기(같은 인물 유지). ★ 평가용

2026-11-30 대표 「그냥 적용해 2.1」.
이용 허가 주의: Qwen-Image-2.1 은 큐원 연구 허가(연구·평가 목적만). 판매·광고 등 상업 쓰임은 알리바바에 따로 상업 허가를 받아야 함.
→ 결과는 D:\art_train\결과\<회차>_평가용\ 에만 두고, 상업 결과물 파이프라인(painter.py)과 섞지 않는다.
   상업 쓰임이 필요하면 같은 방식을 아파치 2.0 인 큐원 그림 고치기 2511 로 돌리거나 상업 허가를 받는다.
애니 일관성 학습 파일(WarmBloodAban/Qwen-Image-2.1-LoRAs, 아파치 2.0)을 겹쳐 씀.

  python qwen_edit.py [회차]      → 기준 그림(규격서\인물\sae_기준.png) × 4.5등신 뼈대 자세들
"""
import json, os, shutil, sys, time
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

def wf_edit2511(ref, pose, prompt, seed, diff, fast=True, res=1024, extra=()):
    """큐원 그림 고치기 2511(아파치 2.0, 상업 가능). 기준 그림(1번)과 뼈대(2번)를 함께 넣고 글로 바꿀 것을 말한다."""
    LT = "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors"
    fast = fast and os.path.exists(os.path.join(comfy.COMFY, "models", "loras", LT))
    wf = {"1": {"class_type": "UNETLoader", "inputs": {"unet_name": diff, "weight_dtype": "default"}},
          "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image", "device": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}},
          "14": {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": ["4", 0], "upscale_method": "lanczos", "megapixels": 1.0}},
          "15": {"class_type": "VAEEncode", "inputs": {"pixels": ["14", 0], "vae": ["3", 0]}}}
    if comfy.has_node("ImageScaleToTotalPixels") is False: wf.pop("14"); wf["15"]["inputs"]["pixels"] = ["4", 0]
    img = {"image1": ["14", 0] if "14" in wf else ["4", 0]}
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
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}},
          "14": {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": ["4", 0], "upscale_method": "lanczos", "megapixels": 1.0}}}
    img = {"image1": ["14", 0]}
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
          "14": {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": ["4", 0], "upscale_method": "lanczos", "megapixels": 1.0}},
          "15": {"class_type": "VAEEncode", "inputs": {"pixels": ["14", 0], "vae": ["3", 0]}},
          "21": {"class_type": "JJLoadCond", "inputs": {"name": key}},
          "17": {"class_type": "FluxKontextMultiReferenceLatentMethod", "inputs": {"conditioning": ["21", 0], "reference_latents_method": "index_timestep_zero"}},
          "10": {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": LT, "strength_model": 1.0}}}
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

def wf_read21(ref, pose, prompt, key, res=1024, te=None, layout=None):
    wf = {"2": {"class_type": "CLIPLoader", "inputs": {"clip_name": te or TE, "type": "qwen_image", "device": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}}}
    enc = {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, "negative_prompt": "", "resolution": res, "images.image_1": ["4", 0]}
    if pose:
        wf["5"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(pose)}}; enc["images.image_2"] = ["5", 0]
    if layout:   # scene3d.py 배치 안내 그림(입체 배치 → 2D 씌우기)
        wf["7"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(layout)}}; enc[f"images.image_{3 if pose else 2}"] = ["7", 0]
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

def _ep_ref(who, art=ART): return os.path.join(art, "규격서", "인물", f"{who}_기준.png")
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
              "Replace the flat orange-red figure with the character from <image2>{second}: same face, hairstyle, clothes and colors, same art style, line weight and flat cel coloring as <image2>. "
              "Turn the plain boxes, walls and floor grid into the room described above. Do not zoom out, do not show more of the body than <image1> shows, "
              "do not leave any flat colored shapes or grid lines, no extra people, no text.")
def ep_canvas(g, two):
    say = (g.get("지시문") or "").strip().replace("<image2>", "<image3>").replace("<image1>", "<image2>").replace("the reference images", "<image2> and <image3>").replace("the reference image", "<image2>")
    return say + EP_CANVAS1.format(second=" and the flat blue figure with the character from <image3>" if two else "")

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
    if g.get("장면") and not g.get("함께"):   # 한 인물을 배경까지 한 장면으로(영상용 열쇠 그림): 흰 바탕 지시를 붙이지 않는다
        return say + EP_SCENE
    if g.get("함께"):   # 두 인물을 한 그림에: 1번 그림 = 이 항목의 인물 기준, 2번 그림 = 「함께」 인물 기준(뼈대 자리를 씀). 지시문에서 <image1>·<image2> 로 부른다
        return say + EP_SHOT.get(g.get("구도") or "", "") + EP_TOGETHER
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

def ep_plan(order, rn, art=ART, exists=os.path.exists):
    """주문 → (기준 후보 일감, 본 그림 일감, 변형 일감 만들 정보, 건너뛴 것, 기준 없는 인물). 파일은 만들지 않는다."""
    root = os.path.join(art, "결과", rn + "_평가용"); out = os.path.join(root, "완성"); cand = os.path.join(root, "기준후보")
    items = order.get("그림") or []; sae = _ep_ref("sae", art)
    first = {}
    for g in items:
        w = g.get("인물")
        if w and w not in EP_NOPERSON and w not in first: first[w] = g
    redo = set(order.get("기준다시") or [])   # 기준이 있어도 후보를 다시 뽑을 인물(본 그림은 건너뜀)
    missing = [w for w in first if w in redo or not exists(_ep_ref(w, art))]
    cjobs = []
    for w in missing:
        p = ep_cand_prompt(first[w])
        for i in range(1, int(order.get("장수") or 3) + 1):
            nm = f"{w}_{'바꿈' if w in redo else ''}후보{i}"; stand = _ep_pose("서기", art); stand = stand if (w not in EP_THING and exists(stand)) else None   # 다시 뽑는 인물은 이름을 달리해 옛 후보를 덮지 않고, 「이미 있음」으로 건너뛰지도 않게
            cjobs.append({"이름": nm, "dst": os.path.join(cand, nm + ".png"), "ref": sae, "pose": stand, "prompt": p,
                          "seed": EP_SEED + i, "기록": {"인물": w, "종류": "기준후보", "원래항목": first[w].get("id")}})
    mjobs, skipped = [], []
    for g in items:
        w = g.get("인물"); gid = g.get("id")
        if not gid: continue
        if w in EP_NOPERSON: ref, pose = sae, None
        else:
            if w in missing: skipped.append(gid); continue
            ref = _ep_ref(w, art); pp = _ep_ref(g["함께"], art) if g.get("함께") else _ep_pose(g.get("자세"), art); pose = pp if (pp and exists(pp)) else None
        lay = g.get("배치"); lay = (lay if os.path.isabs(lay) else os.path.join(art, lay)) if lay else None; lay = lay if (lay and exists(lay)) else None
        if lay and not g.get("함께"): pose = None   # 몸·자세는 배치 그림 안에 이미 있음(2D 뼈대와 겹치면 서로 다툼)
        if lay and g.get("배치캔버스"):   # 배치 그림을 「고칠 그림」(첫째 자리)으로, 인물 기준 그림은 둘째·셋째 자리로(2026-11-30: 셋째 참고 자리로 넣었더니 구도를 안 따름)
            two = bool(g.get("함께")) and bool(pose)
            mjobs.append({"이름": gid, "dst": os.path.join(out, gid + ".png"), "ref": lay, "pose": ref, "layout": pose if two else None, "prompt": ep_canvas(g, two),
                          "seed": EP_SEED, "인물항목": w not in EP_NOPERSON, "입벌림": bool(g.get("입벌림변형")), "기록": {"인물": w, "배치": lay, "방식": "배치캔버스"}})
            continue
        mjobs.append({"이름": gid, "dst": os.path.join(out, gid + ".png"), "ref": ref, "pose": pose, "layout": lay, "prompt": ep_prompt(g, bool(pose), bool(lay)),
                      "seed": EP_SEED, "인물항목": w not in EP_NOPERSON, "입벌림": bool(g.get("입벌림변형")), "기록": {"인물": w, "뼈대": pose, "배치": lay}})
    return {"out": out, "cand": cand, "후보": cjobs, "본": mjobs, "건너뜀": skipped, "기준없음": missing}

def ep_variants(mjobs, exists=os.path.exists):
    """본 그림이 그려진 뒤의 변형 일감(눈 감음 전부, 입 벌림은 표시된 것만). 1번 그림 = 본 그림, 뼈대 없음."""
    jobs = []
    for j in mjobs:
        if not j["인물항목"] or not exists(j["dst"]): continue
        base = j["dst"][:-4]; w = j["기록"]["인물"]
        jobs.append({"이름": j["이름"] + "_blink", "dst": base + "_blink.png", "ref": j["dst"], "pose": None, "prompt": EP_BLINK, "seed": EP_SEED, "기록": {"인물": w, "뼈대": None, "원본": j["이름"]}})
        if j["입벌림"]:
            jobs.append({"이름": j["이름"] + "_open", "dst": base + "_open.png", "ref": j["dst"], "pose": None, "prompt": EP_OPEN, "seed": EP_SEED, "기록": {"인물": w, "뼈대": None, "원본": j["이름"]}})
    return jobs

def _ep_revive():
    if not comfy.wait_alive(120):   # 굳었으면 껐다 켜고 다음으로
        import painter; painter.restart_comfy(); time.sleep(5); comfy.start()

def _ep_batch(jobs, fast, label):
    """읽기 전부 → comfy.free() → 그리기 전부. 이미 있는 결과는 건너뛰고, 같은 지시문·같은 그림은 읽은 결과를 재사용."""
    t0 = time.time(); n_read = 0
    for j in jobs:
        j["key"] = _key(j["prompt"], j["ref"], j.get("pose"), TE, "21", j.get("layout"))
        if os.path.exists(j["dst"]): continue
        if os.path.exists(os.path.join(_cond_dir(), j["key"] + ".pt")) and os.path.exists(os.path.join(_cond_dir(), j["key"] + ".lat.pt")): j["읽기초"] = 0.0; continue
        t = time.time()
        try: comfy.run(wf_read21(j["ref"], j.get("pose"), j["prompt"], j["key"], layout=j.get("layout")), timeout=3600); n_read += 1
        except Exception as e:
            print("  읽기 실패", j["이름"], str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True); j["실패"] = True
            _ep_revive(); continue
        j["읽기초"] = round(time.time() - t, 1); print(f"  읽기 {j['이름']} {j['읽기초']:.0f}초", flush=True)
    comfy.free()
    t1 = time.time(); print(f"  ── {label} 읽기 끝: 새로 읽은 것 {n_read}개, {t1 - t0:.0f}초", flush=True); n = 0
    for j in jobs:
        if os.path.exists(j["dst"]) or j.get("실패"): continue
        t = time.time()
        try:
            res = comfy.run(wf_draw21(j["key"], j["seed"], fast=fast), timeout=3600)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs: print("  결과 없음", j["이름"], flush=True); continue
            os.makedirs(os.path.dirname(j["dst"]), exist_ok=True); shutil.move(comfy.out_path(imgs[0]), j["dst"]); n += 1
            rec = dict(j.get("기록") or {}, 허가=EP_LIC, 지시문=j["prompt"], 기준=j["ref"], 씨앗=j["seed"], 걸음=4 if fast else 25,
                       읽기초=j.get("읽기초"), 그리기초=round(time.time() - t, 1))
            with open(j["dst"][:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
            print(f"  그리기 {j['이름']} {time.time() - t:.0f}초", flush=True)
        except Exception as e:
            print("  그리기 실패", j["이름"], str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
            _ep_revive()
    print(f"  ── {label} 끝 {n}장, {time.time() - t1:.0f}초 / 묶음 전체 {time.time() - t0:.0f}초", flush=True)
    return n

def _ep_retouch(mjobs, rd):
    """본 그림(2.1) → 우리 모델 덧칠. 원본은 완성\\덧칠전\\ 에 두고 완성 그림을 덧칠본으로 바꾼다. 변형(눈·입)은 이 뒤에 덧칠본에서 만든다
    (덧칠 전 그림에서 변형을 만들거나 변형을 따로 덧칠하면 눈·입 말고 다른 곳이 달라져 깜빡일 때 화면이 떤다)."""
    import painter
    todo = []
    for j in mjobs:
        if not os.path.exists(j["dst"]): continue
        if not j["인물항목"] and not rd.get("소품도"): continue
        if j["기록"].get("인물") in (rd.get("제외") or []): continue   # 덧칠하지 않고 원래 그림을 유지할 인물(예: 새댁)
        rec = {}
        try:
            with open(j["dst"][:-4] + ".json", encoding="utf-8") as f: rec = json.load(f)
        except Exception: pass
        if rec.get("덧칠"): continue
        todo.append((j, rec))
    if not todo: print("  ── 덧칠할 것 없음", flush=True); return 0
    R = painter.rules(); S = (R.get("단계") or {}).get(rd.get("단계") or "완성") or {"steps": 28, "cfg": 5.0}
    pos0, neg = rt_prompts(rd, R)
    print("  2.1 내리기:", "됨" if comfy.free() else "실패(그대로 진행)", flush=True)
    try: lora = rt_loras(rd, R)
    except Exception as e: print("  학습 파일 준비 실패", str(e)[:300], flush=True); return 0
    s = float(rd.get("세기", 0.45)); t0 = time.time(); n = 0
    for j, rec in todo:
        dst = j["dst"]; keep = os.path.join(os.path.dirname(dst), "덧칠전"); os.makedirs(keep, exist_ok=True)
        src = os.path.join(keep, os.path.basename(dst))
        if not os.path.exists(src): shutil.copyfile(dst, src)
        t = time.time()
        try:
            wf, pos = wf_retouch(comfy.to_input(src), pos0 + rt_extra(rd, src), neg, lora, s, rd.get("씨앗") or RT_SEED, S, R, rd.get("선잡기"))
            res = comfy.run(wf, timeout=1800)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs: print("  덧칠 결과 없음", j["이름"], flush=True); continue
            shutil.copyfile(comfy.out_path(imgs[0]), dst); n += 1
            rec.update({"덧칠": s, "덧칠지시어": pos, "덧칠선잡기": rd.get("선잡기"), "덧칠전": src})
            with open(dst[:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
            print(f"  덧칠 {j['이름']} {time.time() - t:.0f}초", flush=True)
        except Exception as e:
            print("  덧칠 실패", j["이름"], str(e)[:500], flush=True); print("  [그림 프로그램 기록 끝]\n" + comfy.log_tail(), flush=True)
            _ep_revive()
    comfy.free()
    print(f"  ── 덧칠 끝 {n}장, {time.time() - t0:.0f}초", flush=True)
    return n

def main_episode(rn):
    """한 화의 그림 주문을 통째로: ① 기준 없는 인물의 기준 후보 ② 본 그림 ③ 눈 감음·입 벌림 변형. 결과는 결과\\<회차>_평가용\\."""
    path = os.path.join(ART, "주문", rn + ".json")
    if not os.path.exists(path): print("  주문 파일 없음:", path, flush=True); return
    with open(path, encoding="utf-8") as f: order = json.load(f)
    t0 = time.time()
    plan = ep_plan(order, rn)
    if not os.path.exists(_ep_ref("sae")): print("  새댁 기준 그림 없음 — 멈춤:", _ep_ref("sae"), flush=True); return
    os.makedirs(plan["out"], exist_ok=True); os.makedirs(plan["cand"], exist_ok=True)
    only = bool(order.get("기준만"))
    if only and not plan["후보"]: print("  기준이 이미 다 있음 — 할 일 없음", flush=True); return
    import art_setup
    ex = art_setup.step_qwen21_fast(); fast = ex.get("4걸음")
    print(f"  4걸음 학습 파일: {fast or '없음(25걸음)'}", flush=True)
    _put_node()
    if not comfy.start(): return
    for w in plan["기준없음"]: print(f"  {w}: 기준 없음 — 후보 {int(order.get('장수') or 3)}장 → {plan['cand']}", flush=True)
    if only:
        _ep_batch(plan["후보"], fast, "기준 후보"); print(f"  ── 기준만 끝 {time.time() - t0:.0f}초 (골라서 규격서\\인물\\<인물>_기준.png 로 넣을 것)", flush=True); return
    for gid in plan["건너뜀"]: print(f"  {gid}: 기준 없음 — 건너뜀", flush=True)
    t1 = time.time(); n = _ep_batch(plan["후보"] + plan["본"], fast, "본 그림")
    print(f"  ── 본 그림 끝 {n}장, {time.time() - t1:.0f}초", flush=True)
    if order.get("덧칠"): _ep_retouch(plan["본"], order["덧칠"])
    if order.get("변형끔"): print(f"  ── 변형 끔 / 전체 {time.time() - t0:.0f}초", flush=True); return
    t2 = time.time(); n2 = _ep_batch(ep_variants(plan["본"]), fast, "변형 그림")
    print(f"  ── 변형 그림 끝 {n2}장, {time.time() - t2:.0f}초 / 전체 {time.time() - t0:.0f}초", flush=True)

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

def wf_retouch(img, pos, neg, lora, denoise, seed, S, R, hold=None):
    """img: 그림 프로그램 입력 이름(comfy.to_input 결과). 원래 크기 그대로 VAEEncode → KSampler(denoise=세기)."""
    import painter
    if lora:   # painter.workflow 와 같게 학습 파일 부름말을 맨 앞에
        pre = ", ".join(t for t in dict.fromkeys(painter.TRIG.get(n, "jjstyle") for n, _ in lora) if t)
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
    return wf, pos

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
            wf, pos = wf_retouch(comfy.to_input(src), pos0 + rt_extra(order, src), neg, lora, s, order.get("씨앗") or RT_SEED, S, R, order.get("선잡기"))
            res = comfy.run(wf, timeout=1800)
            imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
            if not imgs: print("  결과 없음", os.path.basename(dst), flush=True); continue
            shutil.move(comfy.out_path(imgs[0]), dst); n += 1
            with open(dst[:-4] + ".json", "w", encoding="utf-8") as f:
                json.dump({"방식": "덧칠", "입력": src, "세기": s, "지시어": pos, "빼는말": neg, "체크포인트": comfy.CKPT, "학습파일": lora,
                           "표본기": R.get("표본기", "euler_ancestral"), "일정": R.get("일정", "normal"), "걸음": S["steps"], "안내": S["cfg"],
                           "씨앗": int(order.get("씨앗") or RT_SEED), "허가": "입력은 " + EP_LIC + " 그림 — 결과도 평가용", "걸린초": round(time.time() - t, 1)},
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

if __name__ == "__main__":
    _rn = sys.argv[1] if len(sys.argv) > 1 else "판17_큐원"
    if _rn.startswith("검수_"):   # 감시를 다시 띄우지 않고도 검수를 돌리려고 같은 작업 이름을 빌림. 「검수_<결과 폴더>」 또는 「검수_<결과 폴더>@<모델>」
        import inspector; _f, _, _m = _rn[3:].partition("@"); inspector.main(_f, _m or inspector.MODEL); sys.exit(0)
    if _rn.startswith("덧칠"): main_retouch(_rn); sys.exit(0)   # 「화그림」보다 앞: 2.1 기준 후보를 우리 그림체로 약하게 덧그림
    main_episode(_rn) if "화그림" in _rn else main_steps21(_rn) if "걸음비교" in _rn else main_speed21(_rn) if "속도" in _rn else main_batch21(_rn) if "몰아" in _rn else main_batch(_rn) if "2511몰" in _rn else main_fix(_rn) if "고침" in _rn else main2511(_rn) if "2511" in _rn else main(_rn)
