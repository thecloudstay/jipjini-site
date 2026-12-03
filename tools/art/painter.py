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
try: import 걸음표   # 그림 종류별 걸음 한 자리(2026-12-02 정9)
except Exception: 걸음표 = None
STEPS_PERSON = getattr(걸음표, "인물표정", 28)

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
    drop = {x.strip().lower() for x in o.get("인물지시어_뺌") or []}   # 고침 2026-12-02(03-6): 뼈대 자세와 싸우는 인물 기본 낱말(예: 팔 든 컷의 「hands in pockets」)을 이 주문에서만 뺌
    def _pw(pid):
        t = person(pid).get("지시어", "")
        return ", ".join(x for x in t.split(", ") if x.strip().lower() not in drop) if drop else t
    parts = [_pw(pid) for pid in o.get("인물") or []] + [com]   # 사람이 아닌 그림(동물·식물·소품)은 주문서의 「공통」으로 바꿔 씀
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
    if o.get("빼는말_추가"): neg.append(o["빼는말_추가"])   # 고침 2026-12-02(03-6): 배우 층 인원 밖 사람 막기(기본 빼는 말 뒤에 덧붙임)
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
    if v is None and o.get("종류") == "배경": return []   # 2026-12-01: 배경판은 기본 끔(규격서 기본 「공개:셀채색」 = 허가대장 13번 확인 필요, 본편 1차 k04a 끈 판 ≒ 켠 판)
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

STEPS_MIN, STEPS_MAX = 8, 60

def order_steps(o):
    """주문 「걸음」(2026-12-01 세트·배경 속도 채택 — 값은 걸음표.py 한 자리, 2026-12-02) → 그리기 걸음 수 또는 None(단계 값 그대로).
    인물이 있는 주문(얼굴 고침이 붙는 인물·얼굴·표정판)에는 쓰지 않는다: 그 그림은 속도시험(사람 없는 세트 4장)으로 확인하지 않았고,
    얼굴 고침(42)도 단계 걸음을 그대로 쓴다. 값은 8~60 으로 묶음."""
    v = o.get("걸음")
    if v is None or isinstance(v, bool): return None
    if o.get("인물") or o.get("_얼굴학습") or o.get("종류") == "인물층": return None
    try: v = int(v)
    except Exception: return None
    return max(STEPS_MIN, min(STEPS_MAX, v))

def workflow(o, stage, R, lora):
    S = (R.get("단계") or {}).get(stage) or {"w": 832, "h": 1216, "steps": STEPS_PERSON, "cfg": 5.0}
    if o.get("크기"):   # 2026-11-30 크레딧 스티커(동물·소품 768×768): 주문 한 건만 그림 크기를 바꿈(32 배수로 맞춤). 걸음·안내 세기는 단계 값 그대로
        w, h = (list(o["크기"]) + [None])[:2]; S = dict(S, w=max(256, round(int(w) / 32) * 32), h=max(256, round(int(h or w) / 32) * 32))
    pos, neg = prompt_of(o, R)
    st_ = order_steps(o)
    if st_: S = dict(S, steps=st_)   # 그리기(5)만 — 얼굴 고침은 인물 주문에만 붙고, 인물 주문은 order_steps 가 None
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
    ci = o.get("색밑그림")   # 2026-12-01 0230 배경판 색이 제멋대로(0110 식탁: 올리브 벽·보라 냉장고) → 3D 가 장소 색표로 칠한 배경색 그림을 밑그림으로
    cp_ = art_path(ci.get("그림") if isinstance(ci, dict) else ci) if ci else None
    if cp_ and os.path.exists(cp_) and "17" not in wf:
        wf["17"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(cp_)}}
        wf["18"] = {"class_type": "ImageScale", "inputs": {"image": ["17", 0], "upscale_method": "lanczos", "width": S["w"], "height": S["h"], "crop": "center"}}
        wf["19"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["18", 0], "vae": ["1", 2]}}
        wf["5"]["inputs"]["latent_image"] = ["19", 0]
        wf["5"]["inputs"]["denoise"] = float((ci.get("세기") if isinstance(ci, dict) else None) or 0.8)
    elif ci: print(f"  {o.get('id')}: 색 밑그림 없음 — 색 고정 없이 그림 {cp_}", flush=True)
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

# ── 빠른판(2026-12-01 대표 「가장 적합한 것 바로 적용」) ─────────────────────────────────────────
# 걸음 줄이기 학습 파일(Hyper-SDXL-8steps-CFG-lora, CreativeML Open RAIL++-M)을 그림 모델 바로 뒤에 모델 쪽만 붙이고
# 걸음·안내 세기·표본기를 그 파일 권장값으로 바꾼다. 안내 세기 5 를 지키는 판이라 빼는 말이 그대로 먹는다.
# 켜지는 조건: 규격서 「빠른판」에 후보가 있고, D:\art_train\규격서\빠른판_채택.json 의 「단계」에 그 단계 이름이 있을 때.
# 채택 파일은 고정 시험(도구\빠른그리기시험.py)이 기준(28걸음)과 나란히 그려 통과했을 때만 쓴다. 지우면 곧바로 느린판.
# 주문서 「빠른판」: false 면 그 주문만 끔. 환경 변수 JJ_SLOW=1 이면 모두 끔.
# 부름말(jjstyle) 붙는 학습 파일 목록에 넣지 않고 모델 쪽 노드로 따로 붙인다(지시어가 기준판과 글자 하나 다르지 않게).
FAST_ADOPT = os.path.join(ART, "규격서", "빠른판_채택.json")

def fast_conf(R, stage, o=None, adopt=None):
    """이 단계에 빠른판을 쓰나 → 후보 설정(이름·되돌림 기준 포함) 또는 None."""
    F = R.get("빠른판") or {}
    if os.environ.get("JJ_SLOW") or not F.get("후보"): return None
    if o is not None and o.get("빠른판") is False: return None
    A = (load(FAST_ADOPT, {}) or {}) if adopt is None else adopt
    name = (A.get("단계") or {}).get(stage)
    v = (F.get("후보") or {}).get(name) if name else None
    if not v: return None
    if adopt is None and v.get("학습파일") and not os.path.exists(os.path.join(comfy.COMFY, "models", "loras", v["학습파일"])):
        print("  빠른판 학습 파일 없음 — 느린판으로", v["학습파일"], flush=True); return None
    return dict(v, 이름=name, 되돌림=dict(F.get("느린판_되돌림") or {}, **(A.get("되돌림기준") or {})))

def apply_fast(wf, v):
    """작업도에 빠른판을 입힌다: 그림 모델 바로 뒤에 걸음 줄이기 학습 파일(모델 쪽만) + 그리기·얼굴 고침의 걸음·안내·표본기."""
    if not v: return wf
    if v.get("학습파일"):
        wf["90"] = {"class_type": "LoraLoaderModelOnly", "inputs": {"model": ["1", 0], "lora_name": v["학습파일"], "strength_model": float(v.get("세기", 1.0))}}
        for k, n in wf.items():   # 그림 모델 출력 0번(모델)을 받던 곳을 모두 학습 파일 뒤로(학습 파일·참고 어댑터·참고 토큰·얼굴 고침이 그 위에 겹침)
            if k == "90": continue
            for kk, val in list(n["inputs"].items()):
                if val == ["1", 0]: n["inputs"][kk] = ["90", 0]
    if v.get("NAG"):   # 정규화 주의 안내: 안내 1.0 에서도 빼는 말이 먹게 모델을 한 번 더 감쌈(그림 프로그램 기본 노드 NAGuidance)
        g = v["NAG"]; top = ["90", 0] if "90" in wf else ["1", 0]
        wf["91"] = {"class_type": "NAGuidance", "inputs": {"model": top, "nag_scale": float(g.get("nag_scale", 5.0)), "nag_alpha": float(g.get("nag_alpha", 0.5)), "nag_tau": float(g.get("nag_tau", 1.5))}}
        for k, n in wf.items():
            if k == "91": continue
            for kk, val in list(n["inputs"].items()):
                if val == top: n["inputs"][kk] = ["91", 0]
    for k in ("5", "42"):
        if k in wf:
            wf[k]["inputs"].update({"steps": int(v["steps"]), "cfg": float(v["cfg"]), "sampler_name": v.get("표본기", "ddim"), "scheduler": v.get("일정", "sgm_uniform")})
    return wf

def edges_of(path, size=None):
    """칠한 그림의 경계(밝기 기울기 위 12%, 18 이상) — 도구\\같은카메라검사.py background() 와 같은 셈."""
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("L")
    if size: im = im.resize(size)
    g = np.asarray(im).astype(np.float32)
    gx = np.zeros_like(g); gy = np.zeros_like(g); gx[:, 1:-1] = g[:, 2:] - g[:, :-2]; gy[1:-1, :] = g[2:, :] - g[:-2, :]
    mag = np.hypot(gx, gy); return mag > max(18.0, np.percentile(mag, 88))

def line_follow(ref_edges, painted, dist=6):
    """기준 선(참/거짓 배열) 가운데 칠한 그림 경계가 dist 화소 안에 있는 비율(같은카메라검사 「세트선따름」과 같은 셈)."""
    H, W = ref_edges.shape
    near = edges_of(painted, (W, H))
    for _ in range(dist):
        n2 = near.copy(); n2[1:, :] |= near[:-1, :]; n2[:-1, :] |= near[1:, :]; n2[:, 1:] |= near[:, :-1]; n2[:, :-1] |= near[:, 1:]; near = n2
    return float((ref_edges & near).sum()) / max(1, int(ref_edges.sum()))

def cond_edges(path):
    """윤곽 조건 그림(검은 바탕 흰 선) → 선 배열."""
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(path).convert("L")) > 0

def grid_de(a, b, n=16):
    """두 그림을 n×n 칸 평균 색으로 줄여 칸마다 Lab 색 차(ΔE76)의 평균 — 같은 자리 색이 얼마나 벗어났나(작은 어긋남에는 둔함)."""
    import numpy as np
    from PIL import Image
    A = np.asarray(Image.open(a).convert("RGB").resize((n, n), Image.BOX)).reshape(-1, 3).astype(float)
    B = np.asarray(Image.open(b).convert("RGB").resize((n, n), Image.BOX)).reshape(-1, 3).astype(float)
    return float(np.linalg.norm(_lab(A) - _lab(B), axis=1).mean())

def sat_of(path):
    """흰 바탕·검은 선을 뺀 칠한 면의 평균 채도(채점원 color_scores 와 같은 범위)."""
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("RGB"); a = np.asarray(im.resize((256, max(1, int(256 * im.height / im.width)))))
    rgb = a.reshape(-1, 3); body = (rgb.min(1) < 235) & (rgb.max(1) > 70)
    if body.sum() < 300: return 0.0
    return float((np.asarray(Image.fromarray(a).convert("HSV")).reshape(-1, 3)[body, 1] / 255.0).mean())

def faces_of(path):
    """애니 얼굴 수(lbpcascade_animeface). 잴 수 없으면 None."""
    try:
        import cv2
        _face_h(path)   # 얼굴 찾기 틀을 읽어 둠
        g = cv2.equalizeHist(cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2GRAY))
        return int(len(_HC["c"].detectMultiScale(g, 1.05, 3, minSize=(32, 32))))
    except Exception as e:
        print("  얼굴 수 재기 실패", str(e)[:120], flush=True); return None

def fast_check(o, path, v, src=None):
    """빠른판으로 그린 한 장이 되돌림 기준을 넘는가 → (통과, 걸린 까닭 목록, 잰 값).
    그리기: 얼굴 여럿(인물 수보다 많음)·세트 선따름(윤곽 조건)·색 이탈(색 밑그림 대비)·채도 넘침(탄 그림).
    덧칠(src 를 주면): 입력 그림 선따름·입력 대비 색 이탈·채도 넘침."""
    T = (v or {}).get("되돌림") or {}
    why, val = [], {}
    try:
        if src:
            val["선따름"] = round(line_follow(edges_of(src), path), 3)
            val["색이탈"] = round(grid_de(path, src), 2)
            if val["선따름"] < float(T.get("덧칠_선따름_최소", 0.6)): why.append(f"입력 선따름 {val['선따름']} < {T.get('덧칠_선따름_최소', 0.6)}")
            if val["색이탈"] > float(T.get("덧칠_색이탈_최대", 12)): why.append(f"입력 대비 색 이탈 {val['색이탈']} > {T.get('덧칠_색이탈_최대', 12)}")
        else:
            n = len(o.get("인물") or [])
            if n and T.get("얼굴여럿", True):
                f = faces_of(path); val["얼굴수"] = f
                if f is not None and f > n: why.append(f"얼굴 {f}개(인물 {n})")
            e = o.get("윤곽"); e = e.get("그림") if isinstance(e, dict) else e
            if e and os.path.exists(art_path(e)):
                val["선따름"] = round(line_follow(cond_edges(art_path(e)), path), 3)
                if val["선따름"] < float(T.get("선따름_최소", 0.55)): why.append(f"세트 선따름 {val['선따름']} < {T.get('선따름_최소', 0.55)}")
            c = o.get("색밑그림"); c = c.get("그림") if isinstance(c, dict) else c
            if c and os.path.exists(art_path(c)):
                val["색이탈"] = round(grid_de(path, art_path(c)), 2)
                if val["색이탈"] > float(T.get("색이탈_최대", 18)): why.append(f"색 밑그림 대비 색 이탈 {val['색이탈']} > {T.get('색이탈_최대', 18)}")
        val["채도"] = round(sat_of(path), 3)
        if val["채도"] > float(T.get("채도_최대", 0.5)): why.append(f"채도 {val['채도']} > {T.get('채도_최대', 0.5)}(탄 그림)")
    except Exception as e:
        val["재기실패"] = str(e)[:150]   # 잴 수 없으면 막지 않음(느린판으로 돌리면 시간만 듦) — 기록만
    return not why, why, val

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
        if str(b + 2) in wf: done.append(k); continue   # 2026-12-01: 이미 붙인 조건은 다시 안 붙임(두 번 붙이면 82↔86 이 서로를 가리키는 고리가 됨)
        if "11" not in wf: wf["11"] = {"class_type": "ControlNetLoader", "inputs": {"control_net_name": comfy.UNION}}
        wf[str(b)] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(p)}}
        cn = ["11", 0]
        if comfy.has_node("SetUnionControlNetType"):
            wf[str(b + 1)] = {"class_type": "SetUnionControlNetType", "inputs": {"control_net": ["11", 0], "type": CTRL_TYPE[k]}}; cn = [str(b + 1), 0]
        s0, e0 = CTRL_DEF[k]
        if k == "깊이" and not (c.get("시험값고정") or o.get("시험값고정")):
            # 2026-12-03 23:40 대표 「세기 0.5 끝 0.5 로 하기로 했는데 왜 또 자기 마음대로」 — 확정값을 깊이제어시험 한 길에만 걸어 두어
            # 다른 길(일꾼이 직접 만든 주문·장면흐름 등)은 옛 값으로 그릴 수 있었다. 그림 서버에 넘기기 바로 앞, 마지막 관문에서 확정값을 건다.
            try:
                sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "도구"))
                import 확정값 as _F
                _g = {"깊이세기": c.get("세기", s0), "깊이시작": c.get("시작", 0.0), "깊이끝": c.get("끝", e0)}
                _s, _a, _e, _why = _F.깊이맞춤(_g, p)
                c = dict(c, 세기=_s, 시작=_a, 끝=_e)
                if _why:
                    print(f"  ★ {o.get('id')}: {_why}", flush=True)
                    try:   # 확정을 어긴 주문이 들어왔다는 뜻 — 감독이 누가 옛 값을 냈는지 바로 찾도록 대장에 남김(자원순찰이 읽어 텔레그램)
                        with open(r"D:\art_train\기록\확정값위반.jsonl", "a", encoding="utf-8") as _f:
                            _f.write(json.dumps({"때": time.strftime("%m-%d %H:%M:%S"), "그림": o.get("id"), "고침": _why}, ensure_ascii=False) + "\n")
                    except Exception: pass
            except Exception as ex:
                print(f"  {o.get('id')}: 확정값 못 읽음 {ex}", flush=True)
        wf[str(b + 2)] = {"class_type": "ControlNetApplyAdvanced", "inputs": {"positive": wf["5"]["inputs"]["positive"], "negative": wf["5"]["inputs"]["negative"],
                          "control_net": cn, "image": [str(b), 0], "strength": float(c.get("세기", s0)), "start_percent": float(c.get("시작", 0.0)),
                          "end_percent": float(c.get("끝", e0)), "vae": ["1", 2]}}
        wf["5"]["inputs"]["positive"] = [str(b + 2), 0]; wf["5"]["inputs"]["negative"] = [str(b + 2), 1]
        done.append(k)
    return done

# ── 벽·바닥 구분(2026-11-30 대표 「배경의 벽과 바닥을 구분한 뒤, 인물은 바닥에 서 있어야 함」) ─────────────────
# 원인: 첫 배경판(아파트 앞)은 벽과 바닥이 같은 살구색 한 면이라 「다」 합성에서 인물이 벽 앞 허공에 선 것처럼 보였다.
# ① 지시어에 벽·바닥 재질과 색을 따로 적는다: 3D 배경카메라.json 「재질」 → 주문 「재질」 → 설정표(art/배경/<장소>.md 의 「- 벽:」「- 바닥:」 줄) 순.
# ② 바닥마스크가 있으면 윤곽 조건 그림에 벽바닥 경계선(3픽셀)을 더해 선이 살아 있게 한다(3D 「_벽바닥경계.png」, 없으면 바닥마스크 윗가장자리).
# ③ 그린 뒤 경계 양쪽 띠의 색 차(Lab 거리)를 재 BG_WF_MIN 밑이면 씨앗을 바꿔 1번 더 그린다(주문 「벽바닥다시」).
BG_WF_MIN = 10.0
BG_EDGE_W = 3

def _bg_sib(o, suf):
    """깊이 그림(…_배경깊이.png) 옆의 같은 컷 3D 출력 경로."""
    d = o.get("깊이"); d = d.get("그림") if isinstance(d, dict) else d
    if d and str(d).endswith("_배경깊이.png"): return art_path(str(d)[:-len("_배경깊이.png")] + suf)
    return None

def bg_material(o, exists=os.path.exists):
    """(재질 사전, 근거). 배경카메라.json 「재질」 → 주문 「재질」 → 설정표 md → (None, None)."""
    cp = art_path(o.get("배경카메라")) if o.get("배경카메라") else _bg_sib(o, "_배경카메라.json")
    if cp and exists(cp):
        m = (load(cp, {}) or {}).get("재질")
        if m: return m, "배경카메라"
    if o.get("재질"): return o["재질"], "주문"
    try:
        import bg_orders
        pl = o.get("장소") or (o.get("id", "").split("-")[2] if o.get("id", "").count("-") >= 3 else None)
        nm = bg_orders.PLACE_MD.get(pl, pl)
        here = os.path.dirname(os.path.abspath(__file__))
        for d in (os.path.join(ART, "배경"), os.path.join(ART, "규격서", "배경"), os.path.join(here, "..", "..", "art", "배경")):
            p = os.path.join(d, f"{nm}.md")
            if nm and exists(p):
                m = bg_orders.material_from_md(open(p, encoding="utf-8").read())
                if m: return m, "설정표 " + p
    except Exception as e: print("  설정표 재질 읽기 실패", str(e)[:120], flush=True)
    return None, None

def bg_edge(o, out_dir=None, exists=os.path.exists):
    """윤곽 조건 그림 + 벽바닥 경계선 → 새 그림 경로(없으면 None). 검은 바탕 흰 선."""
    import numpy as np
    from PIL import Image
    c = o.get("윤곽"); src = art_path((c.get("그림") if isinstance(c, dict) else c) if c else None)
    if not (src and exists(src)): return None, "윤곽 그림 없음"
    ep = art_path(o.get("벽바닥경계")) if o.get("벽바닥경계") else _bg_sib(o, "_벽바닥경계.png")
    fp = art_path(o.get("바닥마스크")) if o.get("바닥마스크") else _bg_sib(o, "_바닥마스크.png")
    E = np.asarray(Image.open(src).convert("L"))
    H, W = E.shape
    if ep and exists(ep): line = np.asarray(Image.open(ep).convert("L").resize((W, H), Image.NEAREST)) > 127; why = "3D 경계선"
    elif fp and exists(fp):
        m = np.asarray(Image.open(fp).convert("L").resize((W, H), Image.NEAREST)) > 127
        line = np.zeros_like(m); line[1:] |= m[1:] & ~m[:-1]; line[:, 1:] |= m[:, 1:] & ~m[:, :-1]; line[:, :-1] |= m[:, :-1] & ~m[:, 1:]; why = "바닥마스크 가장자리"
    else: return None, "바닥마스크·경계선 없음 — 윤곽 그대로"
    if E.mean() > 127: E = 255 - E   # 흰 바탕 검은 선이면 뒤집어 맞춤
    k = BG_EDGE_W // 2; g = line.copy()
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1): g |= np.roll(np.roll(line, dy, 0), dx, 1)
    out = np.maximum(E, np.where(g, 255, 0).astype(np.uint8))
    d = out_dir or os.path.join(ART, "임시", "윤곽경계"); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, f"{o.get('id', 'bg')}_윤곽경계.png"); Image.fromarray(out).save(p)
    return p, why

def bg_prep(o, exists=os.path.exists, out_dir=None):
    """배경판 주문 → 재질 문장을 지시어에 더하고, 윤곽 조건 그림을 경계선 더한 판으로 바꾼 주문(원래 주문은 그대로)."""
    o = dict(o)
    if o.get("재질문장", True):
        m, why = bg_material(o, exists)
        try:
            import bg_orders; say = bg_orders.material_say(m, o.get("지시어_추가") or "") if m else ""
        except Exception as e: say = ""; print("  재질 문장 실패", str(e)[:120], flush=True)
        if say:
            o["지시어_추가"] = ((o.get("지시어_추가") or "").rstrip() + say).strip(); o["_재질근거"] = why
        else: print(f"  {o.get('id')}: 벽·바닥 재질을 못 찾음(배경카메라.json 「재질」·주문 「재질」·설정표) — 재질 문장 없이 그림", flush=True)
    if o.get("하늘문장", True):   # 2026-12-01 대표 「외부 환경 — 날씨나 다른 아파트로 채워야」: 바깥은 하늘·옆 동·먼 단지로 꽉, 실내는 창밖을 시간대에 맞게
        try:
            import bg_orders
            cp = art_path(o.get("배경카메라")) if o.get("배경카메라") else _bg_sib(o, "_배경카메라.json")
            out_ = bool((load(cp, {}) or {}).get("야외")) if (cp and exists(cp)) else ("Exterior" in (o.get("지시어_추가") or ""))
            sk = bg_orders.sky_say(o, out_, o.get("지시어_추가") or "")
            if sk and sk.strip() not in (o.get("지시어_추가") or ""):
                o["지시어_추가"] = ((o.get("지시어_추가") or "").rstrip() + sk).strip(); o["_하늘"] = "바깥" if out_ else "창밖"
                if o.get("빼는말_통째") and "blank sky" not in o["빼는말_통째"]: o["빼는말_통째"] = o["빼는말_통째"].rstrip(", ") + ", blank white sky, empty white area, white background"
            o["_야외"] = out_
        except Exception as e: print("  하늘 문장 실패", str(e)[:120], flush=True)
    try:
        p, why = bg_edge(o, out_dir, exists)
        if p:
            c = o.get("윤곽"); o["윤곽"] = dict(c, 그림=p) if isinstance(c, dict) else {"그림": p}
        o["_경계"] = why
        if not p: print(f"  {o.get('id')}: {why}", flush=True)
    except Exception as e: print("  벽바닥 경계선 실패", str(e)[:150], flush=True)
    return o

def bg_floor_check(o, path, band=24):
    """그린 배경판에서 벽바닥 경계 바로 위·아래 띠의 평균색 Lab 거리. 바닥마스크가 없거나 경계가 없으면 None."""
    try:
        import numpy as np
        from PIL import Image
        fp = art_path(o.get("바닥마스크")) if o.get("바닥마스크") else _bg_sib(o, "_바닥마스크.png")
        if not (fp and os.path.exists(fp)) or not os.path.exists(path): return None
        im = np.asarray(Image.open(path).convert("RGB")).astype(float); H, W = im.shape[:2]
        m = np.asarray(Image.open(fp).convert("L").resize((W, H), Image.NEAREST)) > 127
        has = m.any(0); top = m.argmax(0)
        up, dn = [], []
        for x in np.nonzero(has)[0][::4]:
            y = int(top[x])
            if y < band + 2 or y > H - band - 2: continue
            up.append(im[y - band - 2:y - 2, x]); dn.append(im[y + 2:y + band + 2, x])
        if len(up) < 10: return None
        a, b = _lab(np.concatenate(up)).mean(0), _lab(np.concatenate(dn)).mean(0)
        return float(np.linalg.norm(a - b))
    except Exception as e:
        print("  벽바닥 색 차 재기 실패", str(e)[:120], flush=True); return None

# ── 인쇄물 붙이기(2026-12-01 본편 1차 k03a 간판 가짜 글자) ─────────────────────────────
# 그림 모델은 빈 간판판만 그리고(bg_orders.plate_fix: 빈 간판 문장 + 글자 빼는 말), 글자는 인쇄물 조판 그림(art/인쇄물/<화>/<id>_<말>.png, 대장 <화>_인쇄물.json)을
# 3D 가 내보낸 간판 면 네 꼭짓점(배경카메라.json 「붙일면」)에 원근 맞춰 붙인다. 가려진 자리는 3D 면 마스크(<id>_붙임_<인쇄물>.png)로 막는다. 시간대 색 기울임도 같게.
PRINT_MIN_PX = 40   # 화면에서 이만큼도 안 보이는 면은 건너뜀

def _persp_coeffs(quad, w, h):
    """화면 네 점(왼위·오른위·오른아래·왼아래) → PIL PERSPECTIVE 계수(출력 화소 → 인쇄물 화소)."""
    import numpy as np
    src = [(0, 0), (w, 0), (w, h), (0, h)]; A, B = [], []
    for (x, y), (u, v) in zip(quad, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return [float(c) for c in np.linalg.solve(np.array(A, float), np.array(B, float))]

def print_file(pid, lang="ko", ep="s01L"):
    """인쇄물 그림 경로(대표 컴퓨터 D:\art_train\인쇄물 → 저장소 art/인쇄물 순)."""
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.join(ART, "인쇄물", ep), os.path.join(here, "..", "..", "art", "인쇄물", ep)):
        p = os.path.join(d, f"{pid}_{lang}.png")
        if os.path.exists(p): return p
    return None

def paste_prints(o, im, cam, cam_path, t=None):
    """배경판(PIL RGB)에 인쇄물을 원근 맞춰 붙임 → (새 그림, 기록 목록)."""
    import numpy as np
    from PIL import Image
    want = (o.get("인쇄물붙이기") or {}) if isinstance(o.get("인쇄물붙이기"), dict) else {}
    faces = [f for f in (cam.get("붙일면") or []) if f.get("인쇄물") in (want.get("면") or []) and (f.get("화소") or 0) >= PRINT_MIN_PX]
    if not faces: return im, []
    W, H = im.size; sw, sh = (cam.get("화면") or [W, H])[:2]; kx, ky = W / float(sw), H / float(sh)
    base = np.asarray(im).astype(np.float32); rec = []
    for f in faces:
        pp = print_file(f["인쇄물"], want.get("언어", "ko"), o.get("화", "s01L"))
        if not pp: rec.append({"인쇄물": f["인쇄물"], "붙임": False, "까닭": "인쇄물 그림 없음"}); continue
        pr = Image.open(pp).convert("RGBA"); pw, ph = pr.size
        quad = [(x * kx, y * ky) for x, y in f["네꼭짓점"]]
        wp = pr.transform((W, H), Image.PERSPECTIVE, _persp_coeffs(quad, pw, ph), resample=Image.BICUBIC)
        a = np.asarray(wp).astype(np.float32); al = a[..., 3] / 255.0
        mp = os.path.join(os.path.dirname(cam_path), f["마스크"]) if (cam_path and f.get("마스크")) else None
        if mp and os.path.exists(mp):
            m = np.asarray(Image.open(mp).convert("L").resize((W, H), Image.NEAREST)) > 127
            from PIL import ImageFilter
            m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 127   # 면 가장자리 한 화소 넉넉히
            al = al * m
        rgb = a[..., :3]
        if t:
            try:
                import bg_orders; rgb = bg_orders.grade_arr(rgb, t)
            except Exception: pass
        k = (al * float(o.get("인쇄물진하기", 0.96)))[..., None]
        base = rgb * k + base * (1 - k)
        rec.append({"인쇄물": f["인쇄물"], "붙임": True, "화소": int((al > 0.5).sum()), "보임": f.get("보임"), "그림": os.path.basename(pp)})
    return Image.fromarray(np.clip(base + 0.5, 0, 255).astype(np.uint8)), rec

def paste_only(o, dst):
    """주문 「원판붙임」(art_train 기준 경로)의 판을 dst 로 옮겨 인쇄물만 붙임(색 기울임·하늘은 원판에 이미 있음). → 기록."""
    from PIL import Image
    import bg_orders
    src = art_path(o["원판붙임"])
    if not os.path.exists(src): return {"붙임": False, "까닭": f"원판 없음 {src} — 그리지 않음(다시 그리려면 주문에서 「원판붙임」을 뺌)"}
    cp = art_path(o.get("배경카메라")) if o.get("배경카메라") else _bg_sib(o, "_배경카메라.json")
    cam = load(cp, {}) if (cp and os.path.exists(cp)) else {}
    t = bg_orders.time_of(o)
    im, pr = paste_prints(o, Image.open(src).convert("RGB"), cam, cp, t if bg_orders.TIME_GRADE.get(bg_orders.TIME_ALIAS.get(t, t)) else None)
    os.makedirs(os.path.dirname(dst), exist_ok=True); im.save(dst)
    rec = {"주문": o, "원판": src, "마무리": {"인쇄물": pr}, "다시그림": 0}
    with open(dst[:-4] + ".json", "w", encoding="utf-8") as f: json.dump(rec, f, ensure_ascii=False, indent=1)
    return {"붙임": True, "인쇄물": [x.get("인쇄물") for x in pr if x.get("붙임")]}

def bg_finish(o, dst):
    """(2026-12-01 0230) 배경판 저장 직후: ① 시간대 색 기울임(bg_orders.grade) ② 하늘을 셀풍 하늘 생성기로 갈아 끼움(sky_gen).
    원인(0110 k04a 오후인데 하늘이 어두운 녹색·검정): 하늘 색을 그림 모델에 맡김. 바깥 = 깊이 0 자리.
    0330 고침: 실내 = 배경색 그림의 창 유리 전체(옛 「위쪽 45%」는 아래 절반을 그림 모델의 파랑·꽃무늬로 남겼음) + 창 앞 물체(수도꼭지 등) 지킴 + 아래쪽 맞은편 동(sky_gen.창_하늘).
    색 기울임은 창빛 지도(창 쪽만 덜 어둡게)와 함께 — 0230 값은 약해서 동트기 전 방이 대낮처럼 보였음(bg_orders.TIME_GRADE 설명).
    주문 「색보정」「하늘붙이기」「맞은편동」 이 거짓이면 끔. → 기록 사전."""
    rec = {}
    try:
        import bg_orders, numpy as np
        from PIL import Image
        t = bg_orders.time_of(o); im = Image.open(dst).convert("RGB")
        cp = art_path(o.get("배경카메라")) if o.get("배경카메라") else _bg_sib(o, "_배경카메라.json")
        cam = load(cp, {}) if (cp and os.path.exists(cp)) else {}
        out_ = bool(cam.get("야외")) if cam else bool(o.get("_야외"))
        win, front, cimg = None, None, None
        if not out_:   # 실내: 창 유리 자리(3D 배경색 그림의 창 색)
            ci = o.get("색밑그림"); cp2 = art_path(ci.get("그림") if isinstance(ci, dict) else ci) if ci else _bg_sib(o, "_배경색.png")
            if not (cp2 and os.path.exists(cp2)): cp2 = _bg_sib(o, "_배경색.png")   # 「색밑그림끔」 비교판도 창 자리는 3D 배경색 그림에서
            if cp2 and os.path.exists(cp2):
                import sky_gen
                cimg = Image.open(cp2).convert("RGB").resize(im.size, Image.NEAREST)
                win = np.asarray(sky_gen.하늘마스크_색(cimg)) > 127
                if win.any(): front = sky_gen.창_앞물체(cimg, win, 넓힘=max(2, im.size[0] // 280))
                else: win = None
        if o.get("색보정", True) and bg_orders.TIME_GRADE.get(t):
            glow = bg_orders.window_glow(win) if win is not None else None
            im = bg_orders.grade(im, t, glow); rec["색보정"] = t; rec["창빛"] = glow is not None
        if o.get("하늘붙이기", True):
            import sky_gen
            m = None
            if out_:
                dp = o.get("깊이"); dp = art_path(dp.get("그림") if isinstance(dp, dict) else dp)
                if dp and os.path.exists(dp): m = np.asarray(sky_gen.하늘마스크_깊이(dp)) > 127; rec["하늘자리"] = "깊이 0"
            else: m = win
            if m is not None and m.mean() > 0.002 and cam.get("자리"):
                if m.shape != (im.size[1], im.size[0]): m = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(im.size, Image.NEAREST)) > 127
                방위, 올려, 화각 = sky_gen.카메라_하늘값(dict(cam, 크기=tuple(cam.get("화면") or im.size)))
                sky, 층, _info = sky_gen.하늘(t, o.get("날씨") or "맑음", 방위, 화각, 올려, im.size, 씨앗=int(o.get("씨앗") or 1))
                if out_: im = sky_gen.paste_sky(im, m, sky, 층=None)
                else:
                    im, r2 = sky_gen.창_하늘(im, m, sky, t, int(o.get("씨앗") or 1), front, 맞은편동=o.get("맞은편동", True)); rec.update(r2)
                rec.update({"하늘": t, "하늘면적": round(float(m.mean()), 4)})
            elif m is None: rec["하늘"] = "자리 없음(깊이·배경색 그림 없음)"
        if o.get("인쇄물붙이기") and cam:   # 2026-12-01 간판 글자: 인쇄물 조판 그림을 3D 간판 면에 원근 맞춰
            im, pr = paste_prints(o, im, cam, cp, t if bg_orders.TIME_GRADE.get(bg_orders.TIME_ALIAS.get(t, t)) else None)
            rec["인쇄물"] = pr
        im.save(dst)
    except Exception as e: rec["실패"] = str(e)[:200]; print("  배경판 마무리(색 보정·하늘) 실패", o.get("id"), str(e)[:200], flush=True)
    return rec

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
        if o.get("원판붙임"):   # 2026-12-01 본편 3차: 이미 통과한 판(k04a)은 다시 그리지 않고 인쇄물만 붙임
            r_ = paste_only(o, dst)
            print(f"  {o['id']}: 원판에 인쇄물만 붙임 {r_}", flush=True); done += bool(r_.get("붙임")); continue
        o = auto_pose(o)
        if o.get("종류") == "배경" or (not o.get("인물") and o.get("깊이")):
            o = bg_prep(o)   # 2026-11-30 대표 「벽과 바닥을 구분」: 재질 문장 · 윤곽에 벽바닥 경계선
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
        fv = fast_conf(R, stage, o); slow_why = None; fval = None   # 2026-12-01 빠른판(채택됐을 때만) — 걸리면 그 장만 느린판으로 다시
        over = None
        if fv:
            ost = order_steps(o)
            if ost and int(fv.get("steps") or 0) != ost:   # 2026-12-02 정9: 빠른판이 주문 걸음을 덮으면 말없이 넘기지 않고 기록(우선순위 빠른판 > 주문 > 단계 — 걸음표.py)
                over = f"주문 걸음 {ost} → 빠른판 {fv['이름']} {fv.get('steps')}걸음"; print(f"  {o['id']}: {over}", flush=True)
            apply_fast(wf, fv)
        # 2026-12-01 선점 안전: 그리는 한 장은 결과\<회차>\<단계>\_그리는중\<id>.png 에서 받고·마무리·검사하고, 끝나면 한 번에 완성 자리로 옮김.
        # 예전에는 완성 자리(dst)에 먼저 놓고 색 보정·하늘을 덮어써서, 도중에 끝나면(선점·강제 종료) 덜 된 그림이 완성으로 남아 다시 돌 때 건너뛰었음.
        work = os.path.join(out, "_그리는중", o["id"] + ".png"); os.makedirs(os.path.dirname(work), exist_ok=True)
        if os.path.exists(work): os.remove(work)   # 끊긴 앞 실행이 남긴 반쪽 — 버리고 새로 그림
        t = time.time(); ratio = None; tries = 0; cm = None; wfd = None; wtries = 0; blank = None; btries = 0
        while True:
            try:
                res = comfy.run(wf)
            except Exception as e:
                print("  그리기 실패", o["id"], str(e)[:200]); imgs = None; break
            imgs = [x for n in res.values() for x in (n.get("images") or [])]
            if not imgs: print("  결과 없음", o["id"]); break
            shutil.move(comfy.out_path(imgs[0]), work)
            if fv and slow_why is None and (fv.get("되돌림") or {}).get("켬", True):   # 마무리(색 보정·하늘) 전의 날 그림으로 잼 — 시험 때와 같은 자리
                ok_, why_, fval = fast_check(o, work, fv)
                if not ok_:
                    slow_why = why_; print(f"  {o['id']}: 빠른판 {fv['이름']} 기준 미달 {why_} — 느린판으로 다시 그림", flush=True)
                    os.remove(work); wf, pos, neg = workflow(o, stage, R, use); tries = wtries = btries = 0; continue
            fin = bg_finish(o, work) if (o.get("종류") == "배경" or (not o.get("인물") and o.get("깊이"))) else None
            for pid in (o.get("인물") or [])[:1]:   # 2026-11-30 대표 「그림마다 색 톤이 조금씩 다르다」
                sw = os.path.join(ART, "규격서", "인물", pid + "_색견본.png")
                if os.path.exists(sw) and o.get("색맞춤", True):
                    try: color_match(work, sw); cm = True
                    except Exception as e: cm = False; print("  색 맞추기 실패", str(e)[:120])
            # 2026-11-30 대표 「등신 배율이 무너진다」: 뼈대는 모두 같은 4.5등신 크기라 얼굴 높이(그림 높이 대비)가 기준 그림과 같아야 함.
            # 벗어나면(±15%) 씨앗을 바꿔 최대 2번 다시 그림. 재는 도구가 없으면 기록만 남기고 넘어감.
            ratio = head_check(o, work)
            wfd = bg_floor_check(o, work)   # 배경판: 벽바닥 경계 양쪽 색 차(바닥마스크가 있을 때만)
            if wfd is not None and wfd < BG_WF_MIN and wtries < int(o.get("벽바닥다시", 1)):
                wtries += 1; print(f"  벽·바닥 색 차 {wfd:.1f} < {BG_WF_MIN} (벽과 바닥이 한 색) — 씨앗 바꿔 다시 그림 {wtries}", flush=True)
                wf["5"]["inputs"]["seed"] += 1000 * (wtries + 5); os.remove(work); continue
            if o.get("종류") == "배경" or (not o.get("인물") and o.get("깊이")):   # 2026-12-01: 흰 빈 자리(빈 하늘·창) 검사 — 넓게 이어진 흰 칸이 8% 이상이면 씨앗 바꿔 다시
                try:
                    import bg_orders; blank = bg_orders.blank_ratio(work)
                    if blank >= float(o.get("빈자리한도", bg_orders.BLANK_MAX)) and btries < int(o.get("빈자리다시", 2)):
                        btries += 1; print(f"  흰 빈 자리 {blank * 100:.1f}% ≥ {float(o.get('빈자리한도', bg_orders.BLANK_MAX)) * 100:.0f}% — 씨앗 바꿔 다시 그림 {btries}", flush=True)
                        wf["5"]["inputs"]["seed"] += 1000 * (btries + 20); os.remove(work); continue
                except Exception as e: print("  빈 자리 재기 실패", str(e)[:120], flush=True)
            if ratio is None or abs(ratio - 1) <= 0.15 or tries >= 2: break
            tries += 1; print(f"  얼굴 크기 기준 대비 {ratio:.2f}배 — 다시 그림 {tries}", flush=True)
            for k in ("5", "42"):
                if k in wf and "seed" in wf[k]["inputs"]: wf[k]["inputs"]["seed"] += 1000 * tries
        if not imgs: continue
        os.replace(work, dst)   # 다 된 그림만 완성 자리로(같은 드라이브 안 이름 바꾸기 — 반쪽 파일이 생기지 않음)
        json.dump({"주문": o, "단계": stage, "지시어": pos, "빼는말": neg, "학습파일": use, "걸린초": round(time.time() - t, 1),
                   "얼굴고침": "42" in wf, "참고": [wf[k]["inputs"]["weight"] for k in wf if wf[k]["class_type"] == "IPAdapterAdvanced"],
                   "자세뼈대": (o.get("자세") if "13" in wf else None), "마네킹": "16" in wf, "참고토큰": (wf["73"]["inputs"]["where"] if "73" in wf else None),
                   "배경조건": [k for k, n in (("깊이", "82"), ("윤곽", "86")) if n in wf],
                   "재질근거": o.get("_재질근거"), "벽바닥경계": o.get("_경계"), "벽바닥색차": (round(wfd, 1) if wfd is not None else None), "벽바닥다시": wtries, "빈자리": (round(blank, 4) if blank is not None else None), "빈자리다시": btries, "하늘문장": o.get("_하늘"), "씨앗_실제": wf["5"]["inputs"]["seed"],
                   "색밑그림": (wf["5"]["inputs"]["denoise"] if "19" in wf else None), "마무리": fin,
                   "색맞춤": cm, "얼굴크기_기준대비": (round(ratio, 3) if ratio else None), "다시그림": tries,
                   "빠른판": (fv["이름"] if fv and not slow_why else None), "느린판되돌림": slow_why, "빠른판점검": fval,
                   "걸음": wf["5"]["inputs"]["steps"], "걸음덮음": (over if fv and not slow_why else None), "실행초": comfy.LAST.get("실행초")},   # 무엇이 실제로 걸렸는지 남김(원인 추적용)
                  open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        done += 1
        print(f"  {done}. {o['id']} ({stage}) {time.time() - t:.0f}초" + (f" · 빠른판 {fv['이름']}" if fv and not slow_why else (" · 느린판 되돌림" if slow_why else "")))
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
        # 2026-12-01 대표 컴퓨터에서만 「조건이 차례로 이어짐」 실패 — 원인: workflow() 가 안에서 add_controls 를 진짜 파일 검사로 부름.
        # 작업 공간엔 D:\art_train\입체\…\k12e_배경깊이.png·유니온 제어망이 없어 건너뛰고, 대표 컴퓨터엔 있어 먼저 붙은 뒤 검사가 한 번 더 붙여 82↔86 고리가 됨(comfy.py 판 차이 아님).
        # → 검사는 조건 없는 주문으로 작업도를 만들고 붙임 + add_controls 는 이미 붙은 조건을 다시 안 붙임(아래 「두 번 불러도 같음」).
        oc = {k: v for k, v in o.items() if k not in ("깊이", "윤곽")}
        wf, pos, neg = workflow(oc, "완성", R, [])
        must(wf["4"]["inputs"]["width"] == 1152 and wf["4"]["inputs"]["height"] == 864, "배경판 크기 1152×864")
        # 2026-12-01 세트·배경 걸음 20(속도시험 채택): 주문 「걸음」은 인물 없는 그림에만, 인물·얼굴·표정판은 단계 걸음(28) 그대로
        must(wf["5"]["inputs"]["steps"] == 28, "주문에 걸음이 없으면 단계 걸음(28)")
        wf20, _p, _n = workflow(dict(oc, 걸음=20), "완성", R, [])
        must(wf20["5"]["inputs"]["steps"] == 20 and wf20["4"]["inputs"]["width"] == 1152, "세트·배경 주문 걸음 20 이 그리기에 걸림(크기는 그대로)")
        must(order_steps({"걸음": 20, "인물": ["sae"]}) is None and order_steps({"걸음": 20, "종류": "인물층"}) is None
             and order_steps({"걸음": 20, "_얼굴학습": [("x", 1.0)]}) is None, "인물·인물층·표정 학습 주문에는 걸음을 안 씀(28 유지)")
        must(order_steps({"걸음": 3}) == STEPS_MIN and order_steps({"걸음": "x"}) is None and order_steps({"걸음": True}) is None and order_steps({}) is None,
             "걸음 값 검사(8~60, 글자·참거짓 무시)")
        got = add_controls(wf, o, R, exists=lambda p: True, union_ok=True)
        must(got == ["깊이", "윤곽"], f"깊이·윤곽 둘 다 붙음 {got}")
        must(wf["81"]["inputs"]["type"] == "depth" and wf["85"]["inputs"]["type"] == "canny/lineart/anime_lineart/mlsd", "유니온 종류 이름")
        must(wf["5"]["inputs"]["positive"] == ["86", 0] and wf["86"]["inputs"]["positive"] == ["82", 0] and wf["82"]["inputs"]["positive"] == ["2", 0], "조건이 차례로 이어짐(지시어 → 깊이 → 윤곽 → 그리기)")
        must(wf["82"]["inputs"]["strength"] == 0.7 and wf["86"]["inputs"]["end_percent"] == 0.5, "주문서 세기·끝")
        again = add_controls(wf, o, R, exists=lambda p: True, union_ok=True)
        must(again == ["깊이", "윤곽"] and wf["82"]["inputs"]["positive"] == ["2", 0] and wf["5"]["inputs"]["positive"] == ["86", 0], "두 번 불러도 같음(대표 컴퓨터처럼 파일이 있어 workflow 안에서 먼저 붙은 경우)")
        must(lora_list({"종류": "배경", "인물": []}, None, {"기본학습파일_사물": "공개:셀채색"}) == [] and lora_list({"인물": []}, None, {}) == [],
             "배경판은 학습 파일 기본 끔(공개:셀채색 허가대장 13번 확인 전)")
        must(wf["80"]["inputs"]["image"].endswith("k12e_배경깊이.png") and art_path("a/b.png") == os.path.join(ART, "a", "b.png"), "상대 경로는 D:\\art_train 기준")
        wf2, _, _ = workflow({"id": "x", "인물": [], "공통": "a"}, "완성", R, [])
        must(add_controls(wf2, {"id": "x"}, R, exists=lambda p: True, union_ok=True) == [] and "82" not in wf2, "조건 없는 주문은 그대로")
        wf3, _, _ = workflow(dict(o, 깊이={"그림": "없음.png"}, 윤곽=None), "완성", R, [])
        must(add_controls(wf3, dict(o, 깊이={"그림": "없음.png"}, 윤곽=None), R, exists=lambda p: False, union_ok=True) == [], "그림이 없으면 건너뜀")
        must("42" not in wf, "인물 없는 배경판은 얼굴 고침 안 함")
        # 벽·바닥 구분(2026-11-30): 재질 문장 · 윤곽에 경계선 · 그린 뒤 색 차
        import tempfile
        import numpy as np
        from PIL import Image
        d = tempfile.mkdtemp(prefix="pbg_"); W, H = 320, 240
        Image.fromarray(np.zeros((H, W), np.uint8)).save(os.path.join(d, "k04a_배경윤곽.png"))
        fm = np.zeros((H, W), np.uint8); fm[150:] = 255; Image.fromarray(fm).save(os.path.join(d, "k04a_바닥마스크.png"))
        json.dump({"재질": {"벽": {"재질": "크림색 미장 상가 벽(옆 건물은 붉은 벽돌)", "색": "크림·살구색", "색값": [222, 196, 164]},
                            "바닥": {"재질": "회색 아스팔트 주차장 + 건물 앞 회백색 보도블록", "색": "중간 회색", "색값": [128, 130, 134]}}},
                  open(os.path.join(d, "k04a_배경카메라.json"), "w", encoding="utf-8"))
        ob = {"id": "s01L-배경-아파트앞-오후-k04a", "종류": "배경", "인물": [], "지시어_추가": "the front of an old apartment.",
              "깊이": {"그림": os.path.join(d, "k04a_배경깊이.png")}, "윤곽": {"그림": os.path.join(d, "k04a_배경윤곽.png"), "세기": 0.35}}
        o2 = bg_prep(ob, out_dir=d)
        must("Walls and floor must be clearly different" in o2["지시어_추가"] and "asphalt" in o2["지시어_추가"] and o2["_재질근거"] == "배경카메라", f"재질 문장(배경카메라.json 「재질」): {o2['지시어_추가'][-160:]}")
        e = np.asarray(Image.open(o2["윤곽"]["그림"]))
        must(o2["_경계"] == "바닥마스크 가장자리" and e[150, 100] == 255 and e[149, 100] == 255 and e[100, 100] == 0 and o2["윤곽"]["세기"] == 0.35, "윤곽 조건 그림에 벽바닥 경계선(바닥마스크 윗가장자리, 3픽셀)")
        must(ob["윤곽"]["그림"].endswith("k04a_배경윤곽.png"), "원래 주문은 그대로")
        o3 = bg_prep(dict(ob, id="s01L-배경-없는곳-낮-x", 깊이={"그림": "/없음/x_배경깊이.png"}, 윤곽={"그림": "/없음/x_배경윤곽.png"}), out_dir=d)
        must("Walls and floor" not in o3["지시어_추가"] and o3["윤곽"]["그림"] == "/없음/x_배경윤곽.png", "재질·바닥마스크를 못 찾으면 알리고 그대로")
        o4 = bg_prep(dict(ob, 깊이={"그림": "/없음/x_배경깊이.png"}, 장소="아파트앞", 재질={"벽": {"재질": "?", "색": "따뜻한 베이지"}, "바닥": {"재질": "?", "색": "회청색"}}), out_dir=d)
        must("warm beige wall" in o4["지시어_추가"] and o4["_재질근거"] == "주문", "배경카메라에 없으면 주문 「재질」")
        cj = json.load(open(os.path.join(d, "k04a_배경카메라.json"), encoding="utf-8")); cj["야외"] = True
        json.dump(cj, open(os.path.join(d, "k04a_배경카메라.json"), "w", encoding="utf-8"))
        o5 = bg_prep(dict(ob, 빼는말_통째="people"), out_dir=d)
        must("late-afternoon sky" in o5["지시어_추가"] and "neighboring apartment blocks" in o5["지시어_추가"] and "blank white sky" in o5["빼는말_통째"] and o5["_하늘"] == "바깥",
             "바깥 판(배경카메라 「야외」): 시간대 하늘·옆 동·먼 단지 문장 + 빼는 말에 빈 하늘")
        o6 = bg_prep(dict(ob, id="s01L-배경-식탁-동트기전-k12e", 지시어_추가="kitchen, aluminum sash window", 깊이={"그림": "/없음/x_배경깊이.png"}), out_dir=d)
        must("Through the window" in o6["지시어_추가"] and "pre-dawn" in o6["지시어_추가"] and o6["_하늘"] == "창밖", "실내 판: 창밖을 시간대(동트기 전) 하늘·맞은편 동으로")
        same = np.full((H, W, 3), (225, 195, 160), np.uint8); Image.fromarray(same).save(os.path.join(d, "같은색.png"))
        two = same.copy(); two[150:] = (130, 132, 138); Image.fromarray(two).save(os.path.join(d, "다른색.png"))
        a1, a2 = bg_floor_check(ob, os.path.join(d, "같은색.png")), bg_floor_check(ob, os.path.join(d, "다른색.png"))
        must(a1 is not None and a1 < BG_WF_MIN <= a2, f"벽·바닥 색 차: 한 색 {a1:.1f}(다시 그림) · 다른 색 {a2:.1f}")
        # 2026-12-01 0230: 색 밑그림 · 시간대 색 기울임 · 하늘 갈아 끼우기
        Image.fromarray(np.full((H, W, 3), (204, 210, 180), np.uint8)).save(os.path.join(d, "k04a_배경색.png"))
        wfc, _p, _n = workflow(dict(ob, 색밑그림={"그림": os.path.join(d, "k04a_배경색.png"), "세기": 0.8}), "완성", {"단계": {"완성": {"w": 320, "h": 240, "steps": 4, "cfg": 5}}}, [])
        must("19" in wfc and wfc["5"]["inputs"]["latent_image"] == ["19", 0] and wfc["5"]["inputs"]["denoise"] == 0.8, "배경판 색 밑그림: 밑그림 잠재 + 잡음 제거 0.8")
        dep = np.full((H, W), 120, np.uint8); dep[:60] = 0; Image.fromarray(dep).save(os.path.join(d, "k04a_배경깊이.png"))
        cj["자리"] = [5.7, 3.5, 0.9]; cj["보는점"] = [5.7, 6.1, 1.4]; cj["세로화각"] = 48.0; cj["화면"] = [W, H]
        json.dump(cj, open(os.path.join(d, "k04a_배경카메라.json"), "w", encoding="utf-8"))
        Image.fromarray(np.full((H, W, 3), (20, 60, 40), np.uint8)).save(os.path.join(d, "판.png"))   # 어두운 녹색 하늘(0110 k04a)
        fr = bg_finish(dict(ob, 씨앗=3), os.path.join(d, "판.png"))
        fa = np.asarray(Image.open(os.path.join(d, "판.png"))).astype(int)
        must(fr.get("하늘자리") == "깊이 0" and fa[20, 160, 2] > 150 and fa[20, 160].mean() > 120 and abs(fa[200, 160] - np.array([20, 60, 40]) * 1.0).max() < 25 and fr.get("색보정") == "오후",
             f"배경판 마무리: 오후 색 기울임 + 깊이 0 자리를 셀풍 하늘로(위 {fa[20, 160]}, 아래 {fa[200, 160]}) {fr}")
        import bg_orders
        # 2026-12-01 0330: 실내 창 유리 전체 하늘 + 수도꼭지 지킴 + 맞은편 동 · 동트기 전 색 기울임은 창 쪽만 덜 어둡게
        bc = np.zeros((H, W, 3), np.uint8); bc[:] = (184, 189, 162); bc[40:150, 80:240] = (190, 214, 230); bc[110:150, 158:166] = (130, 133, 138)
        Image.fromarray(bc).save(os.path.join(d, "k12e_배경색.png"))
        ci_ = dict(cj); ci_.pop("야외", None); ci_["야외"] = False; json.dump(ci_, open(os.path.join(d, "k12e_배경카메라.json"), "w", encoding="utf-8"))
        pl = np.zeros((H, W, 3), np.uint8); pl[:] = (111, 151, 116); pl[40:150, 80:240] = (90, 160, 220); pl[110:150, 158:166] = (120, 120, 125)
        Image.fromarray(pl).save(os.path.join(d, "판2.png"))
        oi = dict(ob, id="s01L-배경-식탁-동트기전-k12e", 씨앗=3, 깊이={"그림": os.path.join(d, "k12e_배경깊이.png")}, 배경카메라=os.path.join(d, "k12e_배경카메라.json"),
                  색밑그림={"그림": os.path.join(d, "k12e_배경색.png"), "세기": 0.8})
        fr2 = bg_finish(oi, os.path.join(d, "판2.png")); f2 = np.asarray(Image.open(os.path.join(d, "판2.png"))).astype(int)
        must(fr2.get("하늘자리") == "창 유리 전체" and abs(f2[140, 90] - np.array([90, 160, 220])).sum() > 30 and abs(f2[130, 162] - np.asarray(bg_orders.grade(Image.fromarray(np.full((1, 1, 3), (120, 120, 125), np.uint8)), "동트기전", np.ones((1, 1), np.float32)))[0, 0].astype(int)).sum() < 30,
             f"실내 판: 창 아래쪽까지 그림 모델의 파랑이 남지 않음({f2[140, 90]}) · 수도꼭지 남음({f2[130, 162]}) {fr2}")
        must(fr2.get("창빛") and f2[230, 300].mean() < 0.75 * pl[230, 300].mean() and f2[155, 160].mean() > f2[230, 300].mean(),
             f"실내 동트기 전: 창에서 먼 벽은 어둡게({f2[230, 300]}), 창 바로 아래는 덜 어둡게({f2[155, 160]})")
        # 2026-12-01 간판: 인쇄물을 3D 면 네 꼭짓점에 원근 맞춰 붙이고, 가려진 자리(면 마스크 밖)는 안 붙임
        pv = np.zeros((40, 100, 4), np.uint8); pv[..., :3] = (62, 108, 110); pv[..., 3] = 255; pv[10:30, 20:80, :3] = (240, 236, 220)
        os.makedirs(os.path.join(d, "인쇄물", "s01L"), exist_ok=True); Image.fromarray(pv, "RGBA").save(os.path.join(d, "인쇄물", "s01L", "간판_시험_ko.png"))
        fm2 = np.zeros((H, W), np.uint8); fm2[50:110, 60:260] = 255; fm2[50:110, 200:260] = 0   # 오른쪽 끝은 앞 물체에 가림
        Image.fromarray(fm2).save(os.path.join(d, "k03a_붙임_간판_시험.png"))
        camp = {"화면": [W, H], "붙일면": [{"인쇄물": "간판_시험", "네꼭짓점": [[60, 50], [260, 50], [260, 110], [60, 110]], "마스크": "k03a_붙임_간판_시험.png", "화소": 9000, "보임": 0.7}]}
        g0 = globals()["print_file"]; globals()["print_file"] = lambda pid, lang="ko", ep="s01L": os.path.join(d, "인쇄물", "s01L", f"{pid}_{lang}.png")
        try: pim, prc = paste_prints({"인쇄물붙이기": {"면": ["간판_시험"]}}, Image.fromarray(np.full((H, W, 3), 128, np.uint8)), camp, os.path.join(d, "k03a_배경카메라.json"))
        finally: globals()["print_file"] = g0
        pa = np.asarray(pim).astype(int)
        must(prc and prc[0]["붙임"] and pa[80, 130].mean() > 200 and abs(pa[52, 70] - np.array([62, 108, 110])).max() < 20 and pa[80, 230].mean() == 128 and pa[150, 130].mean() == 128,
             f"인쇄물 붙이기: 간판 면 안 글자 칸 밝게 {pa[80, 130]}, 가장자리 판 색 {pa[52, 70]}, 가린 자리·면 밖은 그대로")
        must(_persp_coeffs([(0, 0), (10, 0), (10, 5), (0, 5)], 10, 5)[0] == 1.0 or abs(_persp_coeffs([(0, 0), (10, 0), (10, 5), (0, 5)], 10, 5)[0] - 1.0) < 1e-9, "원근 계수: 같은 크기 네모는 그대로")
        # 2026-12-01 빠른판: 채택 파일이 있을 때만 켜짐 · 모델 출력을 받던 곳이 모두 학습 파일 뒤로 · 그리기·얼굴 고침 걸음 바뀜 · 되돌림 검사
        RF = dict(R, 빠른판={"후보": {"H8C": {"학습파일": "Hyper-SDXL-8steps-CFG-lora.safetensors", "세기": 1.0, "steps": 8, "cfg": 5.0, "표본기": "ddim", "일정": "sgm_uniform"}},
                            "느린판_되돌림": {"켬": True, "채도_최대": 0.5}})
        must(fast_conf(RF, "완성", {}, adopt={}) is None and fast_conf(RF, "완성", {}, adopt={"단계": {"초안": "H8C"}}) is None, "채택 파일에 단계가 없으면 느린판")
        fv = fast_conf(RF, "완성", {}, adopt={"단계": {"완성": "H8C"}, "되돌림기준": {"채도_최대": 0.42}})
        must(fv and fv["이름"] == "H8C" and fv["되돌림"]["채도_최대"] == 0.42 and fast_conf(RF, "완성", {"빠른판": False}, adopt={"단계": {"완성": "H8C"}}) is None,
             "채택되면 켜짐 · 시험이 잰 되돌림 기준이 규격서 값보다 앞섬 · 주문서로 끌 수 있음")
        wfx = {"1": {"class_type": "CheckpointLoaderSimple", "inputs": {}}, "8": {"class_type": "LoraLoader", "inputs": {"model": ["1", 0], "clip": ["1", 1]}},
               "62": {"class_type": "IPAdapterAdvanced", "inputs": {"model": ["8", 0]}}, "5": {"class_type": "KSampler", "inputs": {"model": ["62", 0], "steps": 28, "cfg": 5.0}},
               "42": {"class_type": "FaceDetailer", "inputs": {"model": ["1", 0], "steps": 28, "cfg": 5.0}}}
        apply_fast(wfx, fv)
        must(STEPS_PERSON == 28 and (걸음표 is None or 걸음표.세트배경 == 20), "정9: 걸음 한 자리(걸음표.py) — 세트·배경 20 · 인물·표정 28")
        must(wfx["90"]["inputs"]["model"] == ["1", 0] and wfx["8"]["inputs"]["model"] == ["90", 0] and wfx["8"]["inputs"]["clip"] == ["1", 1] and wfx["42"]["inputs"]["model"] == ["90", 0],
             "걸음 줄이기 학습 파일은 그림 모델 바로 뒤(모델만), 글 해석기는 그대로")
        must(wfx["5"]["inputs"]["steps"] == 8 and wfx["42"]["inputs"]["steps"] == 8 and wfx["5"]["inputs"]["sampler_name"] == "ddim" and wfx["5"]["inputs"]["scheduler"] == "sgm_uniform" and wfx["5"]["inputs"]["cfg"] == 5.0,
             "그리기·얼굴 고침 모두 8걸음·ddim·sgm_uniform·안내 5")
        hot = np.zeros((64, 64, 3), np.uint8); hot[:] = (255, 0, 0); Image.fromarray(hot).save(os.path.join(d, "탄.png"))
        ok1, why1, _v = fast_check({"인물": []}, os.path.join(d, "탄.png"), fv)
        ok2, _w, _v2 = fast_check({"인물": []}, os.path.join(d, "같은색.png"), fv)
        must(not ok1 and "채도" in why1[0] and ok2, f"되돌림 검사: 탄 그림은 걸림 {why1}, 보통 그림은 통과")
        eg = np.zeros((H, W), np.uint8); eg[:, 100] = 255; eg[120, :] = 255; Image.fromarray(eg).save(os.path.join(d, "선.png"))
        pt = np.full((H, W, 3), 230, np.uint8); pt[:, 99:102] = 20; pt[119:122, :] = 20; Image.fromarray(pt).save(os.path.join(d, "칠.png"))
        must(line_follow(cond_edges(os.path.join(d, "선.png")), os.path.join(d, "칠.png")) > 0.95 and line_follow(cond_edges(os.path.join(d, "선.png")), os.path.join(d, "같은색.png")) < 0.05,
             "선따름: 선을 따른 그림 ≈1, 민 그림 ≈0")
        # 2026-12-01 선점 안전: 그리는 한 장은 _그리는중\ 에서만 다루고 다 된 뒤 한 번에 완성 자리로(도중에 끝나도 덜 된 그림이 완성으로 남지 않음)
        import inspect; ps = inspect.getsource(paint); lp = ps[ps.index("while True:"):ps.index("os.replace(work, dst)")]
        must("shutil.move(comfy.out_path(imgs[0]), work)" in ps and "dst" not in lp and ps.index("os.replace(work, dst)") < ps.index('open(dst[:-4] + ".json"')
             and "if os.path.exists(dst): continue" in ps, "그리는 중 파일은 임시 자리, 끝난 뒤 이름 바꾸기 · 완성 자리에 있으면 건너뜀(선점 뒤 이어 그리기 손실 없음)")
    finally: comfy.has_node, comfy.to_input = h0, t0
    p0 = globals()["person"]   # 2026-12-02(03-6): 팔 든 컷에서 인물 기본 낱말 빼기 · 빼는 말 덧붙임
    globals()["person"] = lambda pid: {"지시어": "1boy, adult man, (round glasses:1.2), hands in pockets", "빼는말_그림": ["hat"]}
    try:
        pp, nn = prompt_of({"인물": ["rang"], "공통": "white background", "인물지시어_뺌": ["hands in pockets"], "몸짓_꼬리표": "arms up",
                            "구도_꼬리표": "1boy", "빼는말_추가": "extra person"}, {"빼는말": "x"})
        must("hands in pockets" not in pp and "arms up" in pp and "round glasses" in pp and nn.endswith("extra person"), f"인물 낱말 빼기·빼는 말 덧붙임: {pp[:80]} / {nn}")
        pq, _ = prompt_of({"인물": ["rang"], "공통": "white background"}, {"빼는말": "x"})
        must("hands in pockets" in pq, "뺄 낱말이 없으면 인물 지시어 그대로")
    finally: globals()["person"] = p0
    print("자체 검사", "통과" if ok else "실패")
    return ok

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "자체검사": sys.exit(0 if self_test() else 1)
    if len(sys.argv) > 1 and sys.argv[1] == "받기": fetch_all(); sys.exit(0)
    rn = sys.argv[1] if len(sys.argv) > 1 else "고정시험"
    st = sys.argv[2] if len(sys.argv) > 2 else "초안"
    ids = set(open(sys.argv[3], encoding="utf-8").read().split()) if len(sys.argv) > 3 else None
    print("그린 장수:", paint(rn, st, ids))
