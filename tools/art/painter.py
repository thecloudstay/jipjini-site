# -*- coding: utf-8 -*-
r"""작화원 — 주문서를 그림생성 프로그램에 넣어 그린다(초안·완성 두 단계, 같은 씨앗).

  python painter.py <회차> [초안|완성] [id목록파일]

읽는 것 : D:\art_train\주문\<회차>.json  (작업표 형식, 여러 건의 목록)
          D:\art_train\규격서\지시어.json · 규격서\인물\<id>.json
          D:\art_train\학습\채택.txt (있으면 그 학습 파일을 덧붙여 그림. 대표가 채택한 판만 적힘)
내놓는 것: D:\art_train\결과\<회차>\<단계>\<주문id>.png + 같은 이름 .json(지시어·씨앗·설정 기록)
"""
import json, os, shutil, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy

ART = r"D:\art_train"

def load(p, d=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return d

def rules(): return load(os.path.join(ART, "규격서", "지시어.json"), {})

def person(pid): return load(os.path.join(ART, "규격서", "인물", pid + ".json"), {}) or {}

# 상황에 따른 몸 반응(2026-11-30 대표 「상황별 조건에 따른 신체 움직임 변화」) — 지시어에 상황 낱말이 있으면 몸 꼬리표를 더함
SITU_BODY = (("rain", "hunched shoulders, holding umbrella, wet hair"), ("cold", "arms crossed, shivering, hunched shoulders, visible breath"),
             ("hot", "fanning self, sweat, tired"), ("carrying", "carrying box, leaning back, bent knees"), ("tired", "slouching, drooping shoulders, half-closed eyes"),
             ("hurry", "leaning forward, motion lines, looking at watch"), ("wind", "hand on own hair, leaning into wind"),
             ("heavy", "struggling, bent knees, clenched teeth"), ("phone", "holding phone, looking at phone"), ("scared", "hands up, cowering, trembling"))
EMO_BODY = {"자세/화남_45.png": "clenched hands, leaning forward, stomping", "자세/놀람_45.png": "hands up, leaning back, step back",
            "자세/당황_45.png": "hands on own cheeks, knees together, shy", "자세/기쁨_45.png": "v, hand on hip, contrapposto",
            "자세/슬픔_45.png": "hands on own face, slouching, head down", "자세/졸림_45.png": "stretching, arm up, yawning"}
ACTION_FACE = (("running", "determined, open mouth, panting, sweat"), ("kick", "determined, shouting, v-shaped eyebrows"),
               ("punch", "determined, shouting, v-shaped eyebrows"), ("jump", "excited, open mouth, smile"),
               ("sweep", "focused, closed mouth"), ("wind", "squinting, hand on own hair"), ("teacup", "relaxed, gentle smile"))
EMO_POSE = ((("화남", "격노", "angry"), "자세/화남_45.png"), (("놀람", "충격", "놀란눈", "surprised"), "자세/놀람_45.png"),
            (("당황", "홍조", "embarrassed", "blush"), "자세/당황_45.png"), (("웃음", "뿌듯", "윙크", "의기양양", "smile", "one eye closed"), "자세/기쁨_45.png"),
            (("울상", "걱정눈", "crying", "sad"), "자세/슬픔_45.png"), (("졸림", "졸린눈", "sleepy"), "자세/졸림_45.png"))
AUTO_POSE = (("teacup", "자세/차마시기_45.png"), ("sitting", "자세/앉기_45.png"), ("running", "자세/달리기_45.png"),
             ("from side", "자세/옆걷기_45.png"), ("walking", "자세/옆걷기_45.png"), ("waving", "자세/손흔들기_45.png"))

def auto_pose(o):
    """2026-11-30 대표 「성장해 버림」(판13): 뼈대 없이 그리면 그림 모델 기본 비율(어른 7~8등신)로 돌아감.
    인물 그림에 자세가 없으면 지시어를 보고 4.5등신 뼈대를 골라 건다(없으면 서기)."""
    if not o.get("인물") or o.get("자세") == "없음": return o
    if o.get("자세") and os.path.exists(os.path.join(ART, o["자세"])): return o
    t = (o.get("지시어_추가") or "").lower()
    pick = next((f for k, f in AUTO_POSE if k in t), None)
    if not pick:   # 동작이 없으면 감정에 맞는 연기 자세(얼굴만 화나고 몸은 차렷이던 부조화 고침)
        ex = o.get("표정") or ""; fk = " ".join(o.get("_표정학습") or [])
        pick = next((f for keys, f in EMO_POSE if any(k in ex or k in fk or k in t for k in keys)), "자세/서기_45.png")
    if os.path.exists(os.path.join(ART, pick)): o = dict(o, 자세=pick, 제어종류="openpose")
    return o

def prompt_of(o, R):
    # 판 8: 그림 모델 권장 순서 — 인물 꼬리표 → 공통 그림체 → 표정·자세 → 품질 꼬리표(공통_뒤)
    com = o.get("공통") or R.get("공통", "")
    if o.get("자세") and "서기" not in o["자세"]:   # 앉기·걷기 뼈대인데 공통의 「서 있음·정면」이 남아 자세와 싸우던 것
        com = ", ".join(t for t in com.split(", ") if t.strip() not in ("standing", "front view"))
    parts = [person(pid).get("지시어", "") for pid in o.get("인물") or []] + [com]   # 사람이 아닌 그림(동물·식물·소품)은 주문서의 「공통」으로 바꿔 씀
    for pid in o.get("인물") or []:
        p = person(pid)
        for fld, dic in (("표정", "표정"), ("자세", "자세"), ("몸짓", "자세")):
            v = o.get(fld)
            if fld == "표정" and o.get("_표정학습"): continue   # 2026-11-30: 기본 표정의 「입 다문」이 말하는 입 학습 파일을 이겨 입이 안 바뀌던 원인
            if fld == "표정" and o.get("자세") in EMO_BODY and isinstance(p.get(dic), dict) and v in p[dic]:
                parts.append(", ".join(x for x in p[dic][v].split(", ") if x not in ("arms at sides", "relaxed hands"))); continue
            if fld == "표정" and v in (None, "기본"):   # 2026-11-30 대표 「달리는데 얼굴이 평화로움 — 움직임에 따른 감정」
                t = (o.get("지시어_추가") or "").lower()
                act = next((f for k, f in ACTION_FACE if k in t), None)
                if act: parts.append(act); continue
            if v and isinstance(p.get(dic), dict) and v in p[dic]: parts.append(p[dic][v])
    for k in o.get("_표정학습") or []:   # 표정·입 학습 파일마다 맞는 꼬리표를 함께(학습 파일만으로는 약함)
        if FACE_TAGS.get(k): parts.append(FACE_TAGS[k])
    if o.get("자세") in EMO_BODY: parts.append(EMO_BODY[o["자세"]])
    _t = (o.get("지시어_추가") or "").lower()
    parts += [b for k, b in SITU_BODY if k in _t]
    for k in ("표정_꼬리표", "몸짓_꼬리표", "구도_꼬리표", "배경_꼬리표", "지시어_추가"):
        if o.get(k): parts.append(o[k])
    try:   # 일상·소품 동작 뼈대를 쓰면 손에 든 물건 꼬리표를 함께(뼈대만으로는 물건이 안 그려짐)
        import mocap45
        src = str(o.get("자세") or "") + json.dumps(o.get("인형") or "", ensure_ascii=False)
        for name, tag in mocap45.PROPS.items():
            if name in src and o.get("소품말", True): parts.append(tag); break
    except Exception: pass
    parts.append((R.get("그림자") or {}).get(o.get("그림자") or R.get("그림자_기본") or "없음", ""))   # 판 9: 기본값은 규격서(그림자_기본)
    parts.append(R.get("공통_뒤", ""))   # 판 8: 그림 모델 권장 순서(인물 → 그림체 → 품질 꼬리표 맨 뒤)
    neg = [R.get("빼는말", "")]
    for pid in o.get("인물") or []:
        P = person(pid); neg += P["빼는말_그림"] if "빼는말_그림" in P else P.get("금지꼬리표", [])   # 판11: 긴 금지 목록이 눈썹·머리색을 바꿔, 그릴 때는 짧은 목록만
    # 원인 가르기용: 주문서가 지시어·빼는 말을 통째로 정하면 그대로 씀(옛 판을 글자 그대로 되살려 한 가지씩만 바꿔 보기)
    return (o.get("지시어_통째") or ", ".join(x.strip(" ,") for x in parts if x),
            o.get("빼는말_통째") or ", ".join(x.strip(" ,") for x in neg if x))

# 2026-11-30 대표 「이걸 더해서 쓰자」: 공개 학습 파일(허가 확인한 것만). 주문서에 「공개:이름」으로 적으면 처음 한 번 받아 둔다.
NTC = "https://huggingface.co/ntc-ai/SDXL-LoRA-slider.{}/resolve/main/{}.safetensors"
HOT = "https://huggingface.co/JujoHotaru/lora/resolve/main/sdxl/{}.safetensors"
def _ntc(slug, word, w=2.0): return (NTC.format(slug, word.replace(" ", "%20")), "open_ntc_" + slug.replace("-", "_") + ".safetensors", word, "MIT", w)
def _hot(fn, w=1.0): return (HOT.format(fn), "open_hot_" + fn + ".safetensors", "", "MIT", w)   # 십조형 표정 모음: 부름말 없음
# 이름: (주소, 저장 이름, 부름말, 허가, 권장 세기). 허가를 확인한 것만(MIT·openrail++). 2026-11-30 대표 「다 받아서 적용」
OPEN = {
    # 그림체
    "90s슬라이더": _ntc("90s-anime", "90s anime"),
    "셀채색": ("https://huggingface.co/strkyyy/anime-cel-shaded/resolve/main/anime-cel-shaded.safetensors",
             "open_cel_shaded.safetensors", "4n1mec3l", "openrail++", 0.85),
    "90년대레트로": ("https://huggingface.co/strkyyy/anime-90s-retro/resolve/main/anime-90s-retro.safetensors",
                 "open_90s_retro.safetensors", "4n1m390s", "openrail++", 0.85),
    # 몸짓·움직임
    "동작장면": _ntc("action-shot", "action shot"),
    "역동몸": _ntc("dynamic-anatomy", "dynamic anatomy"),
    "당당한자세": _ntc("striking-a-confident-pose", "striking a confident pose"),
    "움직임흐림": _ntc("motion-blur", "motion blur"),
    "손바로": _ntc("nice-hands", "nice hands"),
    # 음영·채광·날씨
    "영화조명": _ntc("cinematic-lighting-with-moody-ambiance", "cinematic lighting with moody ambiance"),
    "명암대비": _ntc("Chiaroscuro", "Chiaroscuro"),
    "창빛": _ntc("looking-out-of-the-window", "looking out of the window"),
    "비": _ntc("raining", "raining"),
    "얼굴밝힘": _hot("facelightup_xl_v20"),
    "밤장면": _hot("darkness_xl_v20"),
    # 표정(눈)
    "놀란눈": _hot("hotarueye_xl_surprised_v30"),
    "감은눈": _hot("hotarueye_xl_closed1_v20"),
    "윙크": _hot("wink1_left_xl_v20"),
    "졸린눈": _hot("hotarueye_xl_sleepy_v20"),
    "걱정눈": _hot("worriedeyes_xl_v10"),
    "실눈": _hot("hotarueye_xl_jitome1_v20"),
    "찡그린눈": _hot("hotarueye_xl_comic01_v20_ill"),
    # 표정(얼굴)
    "홍조": _hot("yudedako_xl_type1_v20"),
    "격노": _hot("gekioko_xl_v20"),
    "질림": _hot("paleface_xl_v20"),
    "의기양양": _hot("doyagao_xl_v20"),
    # 입 모양(말하는 입 — 움직이는 만화 입 맞추기용 아·이·우·에·오)
    "입_아": _hot("talkmouth_xl_A_type1_v20"), "입_이": _hot("talkmouth_xl_I_type1_v20"),
    "입_우": _hot("talkmouth_xl_U_type1_v20"), "입_에": _hot("talkmouth_xl_E_type1_v20"),
    "입_오": _hot("talkmouth_xl_O_type1_v20"),
    "크게벌린입": _hot("widemouth1_xl_v20"), "동그란입": _hot("hotarumouth_xl_circle1_v20"),
    "이악문입": _hot("clenchedteeth1_xl_v10"),
}
TRIG = {v[1]: v[2] for v in OPEN.values()}
# 2026-11-30 소품·동물 전용 학습 파일(도구/소품벌크.py, 이름이 「소품_」으로 시작)은 부름말 「jjprop」 — 우리 그림체 판(jjstyle)과 섞이지 않게
OWN_TRIG = (("소품", "jjprop"),)
def trig_of(n):
    if n in TRIG: return TRIG[n]
    b = os.path.basename(str(n))
    return next((t for k, t in OWN_TRIG if b.startswith(k)), "jjstyle")
FACE_TAGS = {"입_아": "open mouth, talking", "입_이": "parted lips, clenched teeth, talking", "입_우": "pursed lips, small mouth, talking",
             "입_에": "open mouth, wide mouth, talking", "입_오": "open mouth, :o, talking", "크게벌린입": "wide open mouth",
             "동그란입": ":o", "이악문입": "clenched teeth", "놀란눈": "surprised, wide-eyed", "감은눈": "closed eyes",
             "윙크": "one eye closed", "졸린눈": "half-closed eyes, sleepy", "걱정눈": "worried", "실눈": "narrowed eyes",
             "찡그린눈": ">_<", "홍조": "blush", "격노": "angry", "질림": "pale face", "의기양양": "smug"}
FACE_KEYS = ("놀란눈", "감은눈", "윙크", "졸린눈", "걱정눈", "실눈", "찡그린눈", "홍조", "격노", "질림", "의기양양", "얼굴밝힘",
             "입_아", "입_이", "입_우", "입_에", "입_오", "크게벌린입", "동그란입", "이악문입")

def _fetch_open(key, d):
    import urllib.request
    url, fn, trig, lic, _w = OPEN[key]
    dst = os.path.join(d, fn)
    if os.path.exists(dst) and os.path.getsize(dst) > 1_000_000: return fn
    tmp = dst + ".part"
    print("  공개 학습 파일 받는 중:", key, flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "jj-art/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f: shutil.copyfileobj(r, f, 1 << 20)
    with open(tmp, "rb") as f:   # 받은 것이 진짜 학습 파일(safetensors)인지 머리만 확인
        n = int.from_bytes(f.read(8), "little"); head = f.read(1)
    if not (0 < n < 50_000_000 and head == b"{"):
        os.remove(tmp); raise RuntimeError("받은 파일이 학습 파일 형식이 아님: " + key)
    os.replace(tmp, dst)
    open(os.path.join(ART, "학습", "공개모델_허가.txt"), "a", encoding="utf-8").write(
        f"{time.strftime('%Y-%m-%d %H:%M')}\t{key}\t{fn}\t{lic}\t{url}\t{os.path.getsize(dst)}\n")
    return fn

def lora_name(p=""):
    p = p or os.environ.get("JJ_LORA", "")   # 새 판 비교 시험용(주문서의 「학습파일」 또는 환경 변수). 평소에는 대표가 채택한 판만
    if not p:
        try: p = open(os.path.join(ART, "학습", "채택.txt"), encoding="utf-8").read().strip()
        except Exception: return None
    d = os.path.join(comfy.COMFY, "models", "loras"); os.makedirs(d, exist_ok=True)
    if p.startswith("공개:") and p[3:] in OPEN: return _fetch_open(p[3:], d)
    if p.startswith("연구:"):   # 연구용(허가 미확인·비상업) 학습 파일 — 연구용 회차에서만(paint 가 막음)
        n = os.path.join("연구용", f"연구_{p[3:]}.safetensors")
        return n if os.path.exists(os.path.join(d, n)) else None
    if not os.path.exists(p): return None
    name = os.path.basename(p)
    if not os.path.exists(os.path.join(d, name)): shutil.copyfile(p, os.path.join(d, name))
    return name

def lora_list(o, default, R):
    """주문서 「학습파일」: 비우면 끔, 하나면 그것, [[파일, 세기], ...] 목록이면 차례로 겹쳐 씀(2026-11-30 우리 판 + 공개 판 섞기)."""
    v = o.get("학습파일")
    if v == "": return []
    if v is None:   # 2026-11-30 대표 채택: 주문서에 없으면 규격서 기본(사람 그림 · 사물/동물/배경 그림 따로)
        v = R.get("기본학습파일_인물" if o.get("인물") else "기본학습파일_사물") or None
    if isinstance(v, list):
        out = []
        for it in v:
            a, b = (it, None) if isinstance(it, str) else (it[0], it[1] if len(it) > 1 else None)
            n = lora_name(a)
            if b is None: b = OPEN[a[3:]][4] if a.startswith("공개:") and a[3:] in OPEN else 0.8
            if n: out.append((n, float(b)))
        return out
    n = lora_name(v) if v else default
    return [(n, float(o.get("학습파일세기") or R.get("학습파일세기", 0.8)))] if n else []

def workflow(o, stage, R, lora):
    S = (R.get("단계") or {}).get(stage) or {"w": 832, "h": 1216, "steps": 28, "cfg": 5.0}
    if o.get("크기"):   # 2026-11-30 크레딧 스티커(동물·소품 768×768): 주문 한 건만 그림 크기를 바꿈(32 배수로 맞춤). 걸음·안내 세기는 단계 값 그대로
        w, h = (list(o["크기"]) + [None])[:2]; S = dict(S, w=max(256, round(int(w) / 32) * 32), h=max(256, round(int(h or w) / 32) * 32))
    pos, neg = prompt_of(o, R)
    lora = lora or []
    if lora:   # 학습 파일을 쓸 때는 학습 때 붙인 부름말을 맨 앞에(공개 판은 그 판의 부름말)
        pre = ", ".join(t for t in dict.fromkeys(trig_of(n) for n, _ in lora) if t)
        if pre: pos = pre + ", " + pos
    wf = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": comfy.CKPT}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": S["w"], "height": S["h"], "batch_size": 1}},
        "5": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["2", 0], "negative": ["3", 0], "latent_image": ["4", 0],
              "seed": int(o.get("씨앗") or 0), "steps": S["steps"], "cfg": S["cfg"], "sampler_name": R.get("표본기", "euler_ancestral"),
              "scheduler": R.get("일정", "normal"), "denoise": 1.0}},
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"images": ["6", 0], "filename_prefix": f"jj/{o['id']}_{stage}"}},
    }
    m, c = ["1", 0], ["1", 1]
    for i, (n, w) in enumerate(lora):   # 학습 파일을 차례로 겹침(8, 20, 21 …)
        k = "8" if i == 0 else str(19 + i)
        wf[k] = {"class_type": "LoraLoader", "inputs": {"model": m, "clip": c, "lora_name": n, "strength_model": w, "strength_clip": w}}
        m, c = [k, 0], [k, 1]
    if lora:
        wf["2"]["inputs"]["clip"] = c; wf["3"]["inputs"]["clip"] = c; wf["5"]["inputs"]["model"] = m
    fl = o.get("_얼굴학습") or []
    if (fl or o.get("인물")) and o.get("얼굴고침", True) and comfy.has_node("FaceDetailer") and comfy.has_node("UltralyticsDetectorProvider"):
        fm, fc = m, c
        for i, (n, w) in enumerate(fl):   # 표정 학습 파일은 몸 전체가 아니라 얼굴 고쳐 그리기에만(2026-11-30: 표정마다 골격·얼굴 규격이 바뀌던 원인)
            k = str(50 + i)
            wf[k] = {"class_type": "LoraLoader", "inputs": {"model": fm, "clip": fc, "lora_name": n, "strength_model": w, "strength_clip": w}}
            fm, fc = [k, 0], [k, 1]
        wf["40"] = {"class_type": "UltralyticsDetectorProvider", "inputs": {"model_name": "bbox/face_yolov8m.pt"}}
        wf["43"] = {"class_type": "CLIPTextEncode", "inputs": {"text": pos, "clip": fc}}
        wf["44"] = {"class_type": "CLIPTextEncode", "inputs": {"text": neg, "clip": fc}}
        wf["42"] = {"class_type": "FaceDetailer", "inputs": {"image": ["6", 0], "model": fm, "clip": fc, "vae": ["1", 2],
                    "positive": ["43", 0], "negative": ["44", 0], "bbox_detector": ["40", 0],
                    "seed": int(o.get("씨앗") or 0), "steps": S["steps"], "cfg": S["cfg"], "sampler_name": R.get("표본기", "euler_ancestral"),
                    "scheduler": R.get("일정", "normal"), "denoise": float(o.get("얼굴고침세기", 0.5)), "guide_size": 512, "guide_size_for": True,
                    "max_size": 1024, "feather": 5, "noise_mask": True, "force_inpaint": True, "bbox_threshold": 0.5, "bbox_dilation": 10,
                    "bbox_crop_factor": 3.0, "drop_size": 10, "wildcard": "", "cycle": 1}}
        wf["7"]["inputs"]["images"] = ["42", 0]
    # 2026-11-30: 참고 어댑터 고칠 때 이 자세 제어 묶음을 실수로 지워 판15부터 뼈대가 안 걸렸음 — 되살림
    # 2026-11-30 판18: 인형 색 그림을 밑그림으로 0.58·0.68 세기로 덧그리면 인형 모양이 그대로 남음(윤곽선·얼굴·슬리퍼 사라짐).
    # 기본은 인형에서 뼈대·깊이만 받아 처음부터 그리고(세기 1), 밑그림 덧그리기는 「인형세기」를 1보다 작게 줄 때만.
    if o.get("_인형색") and os.path.exists(o["_인형색"]) and float(o.get("인형세기", 1.0)) < 1.0:
        wf["17"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(o["_인형색"])}}
        wf["18"] = {"class_type": "ImageScale", "inputs": {"image": ["17", 0], "upscale_method": "lanczos", "width": S["w"], "height": S["h"], "crop": "center"}}
        wf["19"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["18", 0], "vae": ["1", 2]}}
        wf["5"]["inputs"]["latent_image"] = ["19", 0]
        wf["5"]["inputs"]["denoise"] = float(o.get("인형세기", 1.0))   # 클수록 그림체가 세지고 인형 모양은 덜 남음
    pose = o.get("자세")
    if pose and pose != "없음":   # 자세 뼈대 그림(자세선)이 있으면 자세 제어
        p = pose if os.path.isabs(pose) else os.path.join(ART, pose)
        if os.path.exists(p) and os.path.exists(os.path.join(comfy.COMFY, "models", "controlnet", comfy.UNION)):
            wf["10"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(p)}}
            wf["11"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": comfy.UNION}}
            cn = ["11", 0]
            if comfy.has_node("SetUnionControlNetType"):
                wf["12"] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["11", 0], "type": o.get("제어종류", "openpose")}}
                cn = ["12", 0]
            wf["13"] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["2", 0], "negative": ["3", 0], "control_net": cn,
                        "image": ["10", 0], "strength": float(o.get("자세세기", R.get("자세세기", 0.6))), "start_percent": 0.0, "end_percent": float(R.get("자세끝", 0.8)),
                        "vae": ["1", 2]}}
            wf["5"]["inputs"]["positive"] = ["13", 0]; wf["5"]["inputs"]["negative"] = ["13", 1]
            dp = p[:-4] + "_깊이.png"   # 4.5등신 마네킹 깊이 — 머리 크기·몸 두께까지 붙잡음(2026-11-30 「등신 배율이 무너진다」)
            if os.path.exists(dp) and o.get("마네킹", R.get("마네킹_기본", False)):
                wf["14"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(dp)}}
                dcn = ["11", 0]
                if comfy.has_node("SetUnionControlNetType"):
                    wf["15"] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["11", 0], "type": "depth"}}; dcn = ["15", 0]
                wf["16"] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": ["13", 0], "negative": ["13", 1], "control_net": dcn,
                            "image": ["14", 0], "strength": float(R.get("마네킹세기", 0.45)), "start_percent": 0.0,
                            "end_percent": float(R.get("마네킹끝", 0.6)), "vae": ["1", 2]}}
                wf["5"]["inputs"]["positive"] = ["16", 0]; wf["5"]["inputs"]["negative"] = ["16", 1]
    add_controls(wf, o, R)   # 2026-11-30 배경판: 주문서 「깊이」「윤곽」 조건(자세 없이도)
    # 그림 참고 어댑터(여러 장 겹치기) — 2026-11-30 대표 「옷·주먹·신발까지 그림마다 달라짐, 외형 유지력」(판14)
    refs = o.get("참고들")
    if refs is None and o.get("참고그림"):
        refs = [{"그림": o["참고그림"], "방식": o.get("참고방식", "전신"), "세기": o.get("참고세기", 0.6)}]
    if refs is None and o.get("인물"):
        P = person(o["인물"][0]); refs = P.get("참고들") or ([{"그림": P["참고그림"], "방식": P.get("참고방식", "얼굴"), "세기": P.get("참고세기", 0.5)}] if P.get("참고그림") else [])
    if refs and comfy.has_node("IPAdapterAdvanced"):
        cur = wf["5"]["inputs"]["model"]
        wf["32"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors"}}
        for i, r in enumerate(refs):
            rp = r["그림"] if os.path.isabs(r["그림"]) else os.path.join(ART, r["그림"])
            if not os.path.exists(rp): continue
            face = r.get("방식") == "얼굴"; k = 60 + i * 3
            wf[str(k)] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(rp)}}
            wf[str(k + 1)] = {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file":
                              "ip-adapter-plus-face_sdxl_vit-h.safetensors" if face else "ip-adapter-plus_sdxl_vit-h.safetensors"}}
            wf[str(k + 2)] = {"class_type": "IPAdapterAdvanced", "inputs": {"model": cur, "ipadapter": [str(k + 1), 0], "image": [str(k), 0],
                              "clip_vision": ["32", 0], "weight": float(r.get("세기", 0.5)), "weight_type": "linear", "combine_embeds": "concat",
                              "start_at": 0.0, "end_at": float(r.get("끝", 0.8)), "embeds_scaling": "V only"}}
            cur = [str(k + 2), 0]
        wf["5"]["inputs"]["model"] = cur
        if "42" in wf:   # 얼굴 고침 단계도 같은 참고를 받게(얼굴만 다시 그릴 때 참고가 빠지면 얼굴이 다시 흔들림)
            wf["50" if "50" in wf else "42"]["inputs"]["model"] = cur
    # 2026-11-30 우리식 참고 토큰: 큐원 그림 고치기 공개 코드에서 읽은 원리(기준 그림 잠재 토큰을 잡음 없이 이어 붙여 주의로 베끼게 함)를
    # 우리 그림 모델에 옮김(jj_ref_node.py). 주문서 「참고토큰」: {"그림": 경로(없으면 인물 기준 그림), "어디": "output", "시작": 0, "끝": 1}
    rt = o.get("참고토큰")
    if rt and comfy.has_node("JJRefTokens"):
        rt = rt if isinstance(rt, dict) else {}
        rp = rt.get("그림") or (os.path.join("규격서", "인물", o["인물"][0] + "_기준.png") if o.get("인물") else None)
        rp = rp if (rp and os.path.isabs(rp)) else (os.path.join(ART, rp) if rp else None)
        if rp and os.path.exists(rp):
            wf["70"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(rp)}}
            wf["71"] = {"class_type": "ImageScale", "inputs": {"image": ["70", 0], "upscale_method": "lanczos", "width": S["w"], "height": S["h"], "crop": "center"}}
            wf["72"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["71", 0], "vae": ["1", 2]}}
            wf["73"] = {"class_type": "JJRefTokens", "inputs": {"model": wf["5"]["inputs"]["model"], "reference": ["72", 0], "latent": wf["5"]["inputs"]["latent_image"],
                        "where": rt.get("어디", "output"), "start": float(rt.get("시작", 0.0)), "end": float(rt.get("끝", 1.0)),
                        "cond_only": bool(rt.get("지시어쪽만", True))}}
            wf["5"]["inputs"]["model"] = ["73", 0]; wf["5"]["inputs"]["latent_image"] = ["73", 1]
            wf["74"] = {"class_type": "LatentFromBatch", "inputs": {"samples": ["5", 0], "batch_index": 0, "length": 1}}   # 기준 그림 칸은 버리고 그린 그림만
            wf["6"]["inputs"]["samples"] = ["74", 0]
    return wf, pos, neg

# 배경판 그리기(2026-11-30 art/배경/_s01L_연결설계.md P1): scene3d_bg.py 의 배경 전용 깊이·윤곽을 조건으로 건다.
# 지금까지 깊이는 「자세」 옆 _깊이.png + 마네킹 켰을 때만 걸렸음 → 주문서 「깊이」「윤곽」 {"그림", "세기", "끝"} 이 있으면 자세와 상관없이 같은 유니온 제어망으로.
# 윤곽 그림은 검은 바탕 흰 선(윤곽 조건 입력 형식). 경로가 상대면 D:\art_train 기준(P5).
CTRL_TYPE = {"깊이": "depth", "윤곽": "canny/lineart/anime_lineart/mlsd"}   # ComfyUI comfy/cldm/control_types.py UNION_CONTROLNET_TYPES 이름 그대로
CTRL_DEF = {"깊이": (0.7, 0.75), "윤곽": (0.35, 0.5)}

def art_path(p): return p if (not p or os.path.isabs(p)) else os.path.join(ART, p.replace("/", os.sep))

def add_controls(wf, o, R, exists=os.path.exists, union_ok=None):
    """주문서 「깊이」「윤곽」 조건을 이어 붙인다. 붙인 종류 목록을 돌려줌(기록용). 그림 파일이 없으면 건너뛰고 알림."""
    if union_ok is None: union_ok = os.path.exists(os.path.join(comfy.COMFY, "models", "controlnet", comfy.UNION))
    done = []
    for i, k in enumerate(("깊이", "윤곽")):
        c = o.get(k)
        if not c: continue
        c = c if isinstance(c, dict) else {"그림": c}
        p = art_path(c.get("그림"))
        if not (p and exists(p)): print(f"  {o.get('id')}: {k} 조건 그림 없음 — 건너뜀 {p}", flush=True); continue
        if not union_ok: print("  유니온 제어망 없음 — 조건 없이 그림", flush=True); break
        b = 80 + i * 4
        if "11" not in wf: wf["11"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": comfy.UNION}}
        wf[str(b)] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(p)}}
        cn = ["11", 0]
        if comfy.has_node("SetUnionControlNetType"):
            wf[str(b + 1)] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["11", 0], "type": CTRL_TYPE[k]}}; cn = [str(b + 1), 0]
        s0, e0 = CTRL_DEF[k]
        wf[str(b + 2)] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": wf["5"]["inputs"]["positive"], "negative": wf["5"]["inputs"]["negative"],
                          "control_net": cn, "image": [str(b), 0], "strength": float(c.get("세기", s0)), "start_percent": float(c.get("시작", 0.0)),
                          "end_percent": float(c.get("끝", e0)), "vae": ["1", 2]}}
        wf["5"]["inputs"]["positive"] = [str(b + 2), 0]; wf["5"]["inputs"]["negative"] = [str(b + 2), 1]
        done.append(k)
    return done

def paint(round_name, stage="초안", only=None):
    orders = load(os.path.join(ART, "주문", round_name + ".json"), [])
    if isinstance(orders, dict): orders = orders.get("주문", [])
    if only: orders = [o for o in orders if o["id"] in only]
    if not orders: print("주문이 없습니다:", round_name); return 0
    try:   # 우리식 참고 토큰 노드를 그림 프로그램에 넣어 둠(바뀌었으면 껐다 켬)
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jj_ref_node.py"); dst = os.path.join(comfy.COMFY, "custom_nodes", "jj_ref_node.py")
        if os.path.exists(src) and (not os.path.exists(dst) or open(src, "rb").read() != open(dst, "rb").read()):
            shutil.copyfile(src, dst); restart_comfy(); time.sleep(5); print("  참고 토큰 노드를 넣고 그림 프로그램을 다시 켬", flush=True)
    except Exception as e: print("  참고 토큰 노드 넣기 실패", str(e)[:150])
    import threading
    ipt = threading.Thread(target=_ip_setup, daemon=True); ipt.start()   # 2026-11-30 대표 「지금깔아」
    if not comfy.start(): return 0
    R = rules(); lora = lora_name()
    out = os.path.join(ART, "결과", round_name, stage); os.makedirs(out, exist_ok=True)
    done = 0
    for o in orders:
        dst = os.path.join(out, o["id"] + ".png")
        if os.path.exists(dst): continue
        if o.get("인형"):   # 2026-11-30 히나히마 방식: 3D 인형(4.5등신·동작 기록)으로 몸을 정하고 그 위에 우리 레트로 2D 그림체를 입힘
            try:
                import doll3d
                d = o["인형"]; ddir = os.path.join(ART, "인형", round_name); os.makedirs(ddir, exist_ok=True)
                if d.get("연구자료"):   # 반다이남코 동작 자료(CC BY-NC 4.0) — 연구용 회차(이름에 「연구용」)에서만 허용, 상업 결과물에 섞지 않음
                    if "연구용" not in round_name: raise RuntimeError("연구용 자료는 회차 이름에 「연구용」이 있어야 씀(상업 결과물 분리)")
                    pre = doll3d.from_bvh(os.path.join(ART, "연구용_반다이남코", d["연구자료"] + ".bvh"), int(d.get("칸", 60)),
                                          float(d.get("각도", 0)), os.path.join(ddir, o["id"]), float(d.get("과장", 0)))
                elif d.get("동작묶음"):   # 공개 3D 동작(검격·마법·활 등, 블렌더로 뽑은 JSON)
                    pre = doll3d.from_json(os.path.join(ART, "동작자료", "칸", d["동작묶음"] + ".json"), int(d.get("칸", 6)),
                                           float(d.get("각도", 0)), os.path.join(ddir, o["id"]), float(d.get("과장", 0)))
                else:
                    pre = doll3d.from_bvh(os.path.join(ART, "자세", "동작_원본", d.get("동작기록", "13_01") + ".bvh"), int(d.get("칸", 30)),
                                          float(d.get("각도", 0)), os.path.join(ddir, o["id"]), float(d.get("과장", 0)))
                o = dict(o, 자세=pre + ".png", 제어종류="openpose", _인형색=pre + "_색.png")
            except Exception as e: print("  3D 인형 실패", o["id"], str(e)[:200])
        o = auto_pose(o)
        v = o.get("학습파일")
        fk = [it if isinstance(it, str) else it[0] for it in v] if isinstance(v, list) else []
        o = dict(o, _표정학습=[k[3:] for k in fk if k.startswith("공개:") and k[3:] in FACE_KEYS])
        if "연구:" in json.dumps(o.get("학습파일") or "", ensure_ascii=False) and "연구용" not in round_name:
            print("  연구용 학습 파일은 회차 이름에 「연구용」이 있어야 씀(상업 결과물 분리)", o["id"]); continue
        try:
            use = lora_list(o, lora, R)   # 주문서에서 시험 판 지정·끄기·겹치기
            fn = {OPEN[k][1] for k in FACE_KEYS}
            o = dict(o, _얼굴학습=[x for x in use if x[0] in fn] if comfy.has_node("FaceDetailer") else [])
            if o["_얼굴학습"]: use = [x for x in use if x[0] not in fn]
        except Exception as e: print("  학습 파일 준비 실패", o["id"], str(e)[:200]); continue
        wf, pos, neg = workflow(o, stage, R, use)
        t = time.time(); ratio = None; tries = 0; cm = None
        while True:
            try:
                res = comfy.run(wf)
            except Exception as e:
                print("  그리기 실패", o["id"], str(e)[:200]); imgs = None; break
            imgs = [x for n in res.values() for x in (n.get("images") or [])]
            if not imgs: print("  결과 없음", o["id"]); break
            shutil.move(comfy.out_path(imgs[0]), dst)
            for pid in (o.get("인물") or [])[:1]:   # 2026-11-30 대표 「그림마다 색 톤이 조금씩 다르다」
                sw = os.path.join(ART, "규격서", "인물", pid + "_색견본.png")
                if os.path.exists(sw) and o.get("색맞춤", True):
                    try: color_match(dst, sw); cm = True
                    except Exception as e: cm = False; print("  색 맞추기 실패", str(e)[:120])
            # 2026-11-30 대표 「등신 배율이 무너진다」: 뼈대는 모두 같은 4.5등신 크기라 얼굴 높이(그림 높이 대비)가 기준 그림과 같아야 함.
            # 벗어나면(±15%) 씨앗을 바꿔 최대 2번 다시 그림. 재는 도구가 없으면 기록만 남기고 넘어감.
            ratio = head_check(o, dst)
            if ratio is None or abs(ratio - 1) <= 0.15 or tries >= 2: break
            tries += 1; print(f"  얼굴 크기 기준 대비 {ratio:.2f}배 — 다시 그림 {tries}", flush=True)
            for k in ("5", "42"):
                if k in wf and "seed" in wf[k]["inputs"]: wf[k]["inputs"]["seed"] += 1000 * tries
        if not imgs: continue
        json.dump({"주문": o, "단계": stage, "지시어": pos, "빼는말": neg, "학습파일": use, "걸린초": round(time.time() - t, 1),
                   "얼굴고침": "42" in wf, "참고": [wf[k]["inputs"]["weight"] for k in wf if wf[k]["class_type"] == "IPAdapterAdvanced"],
                   "자세뼈대": (o.get("자세") if "13" in wf else None), "마네킹": "16" in wf, "참고토큰": (wf["73"]["inputs"]["where"] if "73" in wf else None),
                   "배경조건": [k for k, n in (("깊이", "82"), ("윤곽", "86")) if n in wf],
                   "색맞춤": cm, "얼굴크기_기준대비": (round(ratio, 3) if ratio else None), "다시그림": tries},   # 무엇이 실제로 걸렸는지 남김(원인 추적용)
                  open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        done += 1
        print(f"  {done}. {o['id']} ({stage}) {time.time() - t:.0f}초")
    fetch_all()   # 2026-11-30: 그린 뒤 빠진 공개 학습 파일을 마저 받아 둔다(다음 회차에 바로 쓰게)
    ipt.join()
    if _IP["새로"]: restart_comfy(); print("  그림 프로그램을 껐음 — 다음 그리기 때 참고 어댑터를 읽어 켜짐", flush=True)
    return done

def _lab(rgb):
    import numpy as np
    c = rgb / 255.0; c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    xyz = c @ np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]]).T
    xyz /= np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], 1)

def _rgb(lab):
    import numpy as np
    fy = (lab[:, 0] + 16) / 116; fx = fy + lab[:, 1] / 500; fz = fy - lab[:, 2] / 200
    f = np.stack([fx, fy, fz], 1); xyz = np.where(f ** 3 > 0.008856, f ** 3, (f - 16 / 116) / 7.787) * np.array([0.95047, 1.0, 1.08883])
    c = xyz @ np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]]).T
    c = np.where(c > 0.0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055, 12.92 * c)
    return np.clip(c * 255, 0, 255)

_HC = {}
def _face_h(path):
    """애니 얼굴 찾기(공개 lbpcascade_animeface, MIT)로 가장 큰 얼굴의 높이 ÷ 그림 높이."""
    import cv2
    if "c" not in _HC:
        x = os.path.join(ART, "학습", "lbpcascade_animeface.xml")
        if not os.path.exists(x):
            import urllib.request; os.makedirs(os.path.dirname(x), exist_ok=True)
            urllib.request.urlretrieve("https://raw.githubusercontent.com/nagadomi/lbpcascade_animeface/master/lbpcascade_animeface.xml", x)
        _HC["c"] = cv2.CascadeClassifier(x)
    g = cv2.equalizeHist(cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2GRAY))
    f = [h for (_, y, _, h) in _HC["c"].detectMultiScale(g, 1.05, 2, minSize=(24, 24)) if y < g.shape[0] * 0.5]   # 머리는 그림 위쪽 절반
    return max(f) / g.shape[0] if f else None   # 판16 시험: 기준 1.02, 기쁨 1.20(머리 커짐)·슬픔 1.17 을 잡아냄

def head_check(o, path):
    """기준 그림 대비 얼굴 크기 배율(1이 같음). 인물 그림이 아니거나 잴 수 없으면 None."""
    if not o.get("인물") or o.get("등신검사") is False: return None
    ref = os.path.join(ART, "규격서", "인물", o["인물"][0] + "_기준.png")
    try:
        if ref not in _HC: _HC[ref] = _face_h(ref) if os.path.exists(ref) else None
        r, me = _HC[ref], _face_h(path)
        return me / r if (r and me) else None
    except Exception as e:
        print("  얼굴 크기 재기 실패", str(e)[:120]); return None

def color_match(path, swatch, amount=0.7):
    """그림 전체 색 톤을 색 견본에 맞춘다(색 옮기기 업계 기본 방식: 명도·색 좌표의 평균·퍼짐을 견본에 맞춤).
    덩어리마다 옮기는 방식은 얼굴이 노랗게 되는 등 엉뚱한 짝을 맺어 버렸다(2026-11-30 시험). 선·흰 바탕은 빼고 잰다."""
    import numpy as np
    from PIL import Image
    im = np.asarray(Image.open(path).convert("RGB")).astype(float)
    ref = np.asarray(Image.open(swatch).convert("RGB")).reshape(-1, 3).astype(float)
    keep = lambda a: (a.mean(1) > 60) & (a.min(1) < 235)
    R = _lab(ref[keep(ref)][::3]); flat = im.reshape(-1, 3); m = keep(flat)
    S = _lab(flat[m]); mu_s, sd_s = S.mean(0), S.std(0) + 1e-6; mu_r, sd_r = R.mean(0), R.std(0) + 1e-6
    # 2026-11-30 판16: 색 좌표(a·b)의 평균까지 옮기면 그림 구성에 따라 색이 번짐(스웨터가 많은 장은 견본 쪽 초록으로 끌려 민트가 됨).
    # 그래서 색상(빛깔)은 그대로 두고 밝기 평균·퍼짐과 진하기(채도) 크기만 견본에 맞춘다.
    T = S.copy()
    T[:, 0] = (S[:, 0] - mu_s[0]) * (sd_r[0] / sd_s[0]) + mu_r[0]
    cs = np.hypot(S[:, 1], S[:, 2]).mean() + 1e-6; cr = np.hypot(R[:, 1], R[:, 2]).mean()
    T[:, 1:] = S[:, 1:] * np.clip(cr / cs, 0.7, 1.3)
    flat[m] = _rgb(S + amount * (T - S))
    Image.fromarray(flat.reshape(im.shape).astype("uint8")).save(path)

def fetch_all():
    """빠진 공개 학습 파일을 모두 받는다(하나가 실패해도 나머지는 계속)."""
    d = os.path.join(comfy.COMFY, "models", "loras"); os.makedirs(d, exist_ok=True)
    ok = bad = 0
    for k in OPEN:
        try: _fetch_open(k, d); ok += 1
        except Exception as e: bad += 1; print("  받기 실패", k, str(e)[:150], flush=True)
    print(f"공개 학습 파일: 있음 {ok} · 실패 {bad}")

_IP = {"새로": False}
def _ip_setup():
    """그림 참고 어댑터가 아직 없으면 깐다(그리는 동안 뒤에서 받음)."""
    try:
        import art_setup
        if not os.path.exists(art_setup.IPDONE):
            print("  그림 참고 어댑터 받는 중(그리는 동안 뒤에서)", flush=True)
            art_setup.step_ipadapter(); _IP["새로"] = True
        if False:   # 얼굴 고침 꾸러미는 그림 프로그램이 확실히 꺼진 때(큐원 설치 단계)에만 깐다 — 그리면서 깔면 cv2 가 잠겨 실패
            print("  얼굴 고침 도구 받는 중", flush=True)
            if art_setup.step_impact(): _IP["새로"] = True
            print("  얼굴 고침 도구 받기 끝", flush=True)
    except Exception as e: print("  참고 어댑터 설치 실패", str(e)[:200], flush=True)

def restart_comfy():
    """새 확장을 읽히려면 그림 프로그램을 껐다 켜야 한다. 다음 그리기 때 저절로 켜진다."""
    if os.name != "nt": return
    import subprocess
    ps = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ?{ $_.CommandLine -like '*ComfyUI\\main.py*' } | %{ Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=60, creationflags=0x08000000)

def self_test():
    """그림 프로그램 없이: 배경판 주문(깊이·윤곽 조건, 1152×864, 인물 없음)의 작업도 조립."""
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    h0, t0 = comfy.has_node, comfy.to_input
    comfy.has_node = lambda c: c == "SetUnionControlNetType"; comfy.to_input = lambda p: "jj/" + os.path.basename(p)
    try:
        R = {"단계": {"완성": {"w": 832, "h": 1216, "steps": 28, "cfg": 5.0}}, "빼는말": "x"}
        o = {"id": "배경-k12e", "인물": [], "크기": [1152, 864], "공통": "scenery, no humans", "빼는말_통째": "people",
             "깊이": {"그림": "입체/s01L/식탁/k12e_배경깊이.png", "세기": 0.7, "끝": 0.75}, "윤곽": {"그림": "입체/s01L/식탁/k12e_배경윤곽.png", "세기": 0.35, "끝": 0.5}}
        wf, pos, neg = workflow(o, "완성", R, [])
        must(wf["4"]["inputs"]["width"] == 1152 and wf["4"]["inputs"]["height"] == 864, "배경판 크기 1152×864")
        got = add_controls(wf, o, R, exists=lambda p: True, union_ok=True)
        must(got == ["깊이", "윤곽"], f"깊이·윤곽 둘 다 붙음 {got}")
        must(wf["81"]["inputs"]["type"] == "depth" and wf["85"]["inputs"]["type"] == "canny/lineart/anime_lineart/mlsd", "유니온 종류 이름")
        must(wf["5"]["inputs"]["positive"] == ["86", 0] and wf["86"]["inputs"]["positive"] == ["82", 0] and wf["82"]["inputs"]["positive"] == ["2", 0], "조건이 차례로 이어짐(지시어 → 깊이 → 윤곽 → 그리기)")
        must(wf["82"]["inputs"]["strength"] == 0.7 and wf["86"]["inputs"]["end_percent"] == 0.5, "주문서 세기·끝")
        must(wf["80"]["inputs"]["image"].endswith("k12e_배경깊이.png") and art_path("a/b.png") == os.path.join(ART, "a", "b.png"), "상대 경로는 D:\\art_train 기준")
        wf2, _, _ = workflow({"id": "x", "인물": [], "공통": "a"}, "완성", R, [])
        must(add_controls(wf2, {"id": "x"}, R, exists=lambda p: True, union_ok=True) == [] and "82" not in wf2, "조건 없는 주문은 그대로")
        wf3, _, _ = workflow(dict(o, 깊이={"그림": "없음.png"}, 윤곽=None), "완성", R, [])
        must(add_controls(wf3, dict(o, 깊이={"그림": "없음.png"}, 윤곽=None), R, exists=lambda p: False, union_ok=True) == [], "그림이 없으면 건너뜀")
        must("42" not in wf, "인물 없는 배경판은 얼굴 고침 안 함")
    finally: comfy.has_node, comfy.to_input = h0, t0
    print("자체 검사", "통과" if ok else "실패")
    return ok

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "자체검사": sys.exit(0 if self_test() else 1)
    if len(sys.argv) > 1 and sys.argv[1] == "받기": fetch_all(); sys.exit(0)
    rn = sys.argv[1] if len(sys.argv) > 1 else "고정시험"
    st = sys.argv[2] if len(sys.argv) > 2 else "초안"
    ids = set(open(sys.argv[3], encoding="utf-8").read().split()) if len(sys.argv) > 3 else None
    print("그린 장수:", paint(rn, st, ids))
