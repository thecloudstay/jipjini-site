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

def wf_read21(ref, pose, prompt, key, res=1024, te=None):
    wf = {"2": {"class_type": "CLIPLoader", "inputs": {"clip_name": te or TE, "type": "qwen_image", "device": "default"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": VAE}},
          "4": {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(ref)}}}
    enc = {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, "negative_prompt": "", "resolution": res, "images.image_1": ["4", 0]}
    if pose:
        wf["5"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(pose)}}; enc["images.image_2"] = ["5", 0]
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
    main_steps21(_rn) if "걸음비교" in _rn else main_speed21(_rn) if "속도" in _rn else main_batch21(_rn) if "몰아" in _rn else main_batch(_rn) if "2511몰" in _rn else main_fix(_rn) if "고침" in _rn else main2511(_rn) if "2511" in _rn else main(_rn)
