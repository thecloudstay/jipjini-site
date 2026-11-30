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

def prompt_of(o, R):
    # 판 8: 그림 모델 권장 순서 — 인물 꼬리표 → 공통 그림체 → 표정·자세 → 품질 꼬리표(공통_뒤)
    parts = [person(pid).get("지시어", "") for pid in o.get("인물") or []] + [o.get("공통") or R.get("공통", "")]   # 사람이 아닌 그림(동물·식물·소품)은 주문서의 「공통」으로 바꿔 씀
    for pid in o.get("인물") or []:
        p = person(pid)
        for fld, dic in (("표정", "표정"), ("자세", "자세"), ("몸짓", "자세")):
            v = o.get(fld)
            if v and isinstance(p.get(dic), dict) and v in p[dic]: parts.append(p[dic][v])
    for k in ("표정_꼬리표", "몸짓_꼬리표", "구도_꼬리표", "배경_꼬리표", "지시어_추가"):
        if o.get(k): parts.append(o[k])
    parts.append((R.get("그림자") or {}).get(o.get("그림자") or R.get("그림자_기본") or "없음", ""))   # 판 9: 기본값은 규격서(그림자_기본)
    parts.append(R.get("공통_뒤", ""))   # 판 8: 그림 모델 권장 순서(인물 → 그림체 → 품질 꼬리표 맨 뒤)
    neg = [R.get("빼는말", "")]
    for pid in o.get("인물") or []:
        neg += person(pid).get("금지꼬리표", [])
    return ", ".join(x.strip(" ,") for x in parts if x), ", ".join(x.strip(" ,") for x in neg if x)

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
    pos, neg = prompt_of(o, R)
    lora = lora or []
    if lora:   # 학습 파일을 쓸 때는 학습 때 붙인 부름말을 맨 앞에(공개 판은 그 판의 부름말)
        pre = ", ".join(t for t in dict.fromkeys(TRIG.get(n, "jjstyle") for n, _ in lora) if t)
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
    ref = o.get("참고그림")   # 2026-11-30: 그림 참고 어댑터 — 설정표 그림을 주면 같은 인물로 그림
    if ref and comfy.has_node("IPAdapterAdvanced"):
        rp = ref if os.path.isabs(ref) else os.path.join(ART, ref)
        if os.path.exists(rp):
            face = o.get("참고방식") == "얼굴"
            wf["30"] = {"class_type": "LoadImage", "inputs": {"image": comfy.to_input(rp)}}
            wf["31"] = {"class_type": "IPAdapterModelLoader", "inputs": {"ipadapter_file":
                        "ip-adapter-plus-face_sdxl_vit-h.safetensors" if face else "ip-adapter-plus_sdxl_vit-h.safetensors"}}
            wf["32"] = {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors"}}
            wf["33"] = {"class_type": "IPAdapterAdvanced", "inputs": {"model": m, "ipadapter": ["31", 0], "image": ["30", 0],
                        "clip_vision": ["32", 0], "weight": float(o.get("참고세기", 0.6)), "weight_type": "linear",
                        "combine_embeds": "concat", "start_at": 0.0, "end_at": float(o.get("참고끝", 0.8)), "embeds_scaling": "V only"}}
            wf["5"]["inputs"]["model"] = ["33", 0]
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
                        "image": ["10", 0], "strength": float(R.get("자세세기", 0.6)), "start_percent": 0.0, "end_percent": float(R.get("자세끝", 0.8)),
                        "vae": ["1", 2]}}
            wf["5"]["inputs"]["positive"] = ["13", 0]; wf["5"]["inputs"]["negative"] = ["13", 1]
    return wf, pos, neg

def paint(round_name, stage="초안", only=None):
    orders = load(os.path.join(ART, "주문", round_name + ".json"), [])
    if isinstance(orders, dict): orders = orders.get("주문", [])
    if only: orders = [o for o in orders if o["id"] in only]
    if not orders: print("주문이 없습니다:", round_name); return 0
    import threading
    ipt = threading.Thread(target=_ip_setup, daemon=True); ipt.start()   # 2026-11-30 대표 「지금깔아」
    if not comfy.start(): return 0
    R = rules(); lora = lora_name()
    out = os.path.join(ART, "결과", round_name, stage); os.makedirs(out, exist_ok=True)
    done = 0
    for o in orders:
        dst = os.path.join(out, o["id"] + ".png")
        if os.path.exists(dst): continue
        try: use = lora_list(o, lora, R)   # 주문서에서 시험 판 지정·끄기·겹치기
        except Exception as e: print("  학습 파일 준비 실패", o["id"], str(e)[:200]); continue
        wf, pos, neg = workflow(o, stage, R, use)
        t = time.time()
        try:
            res = comfy.run(wf)
        except Exception as e:
            print("  그리기 실패", o["id"], str(e)[:200]); continue
        imgs = [x for n in res.values() for x in (n.get("images") or [])]
        if not imgs: print("  결과 없음", o["id"]); continue
        shutil.move(comfy.out_path(imgs[0]), dst)
        json.dump({"주문": o, "단계": stage, "지시어": pos, "빼는말": neg, "학습파일": use, "걸린초": round(time.time() - t, 1)},
                  open(dst[:-4] + ".json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        done += 1
        print(f"  {done}. {o['id']} ({stage}) {time.time() - t:.0f}초")
    fetch_all()   # 2026-11-30: 그린 뒤 빠진 공개 학습 파일을 마저 받아 둔다(다음 회차에 바로 쓰게)
    ipt.join()
    if _IP["새로"]: restart_comfy(); print("  그림 프로그램을 껐음 — 다음 그리기 때 참고 어댑터를 읽어 켜짐", flush=True)
    return done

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
        if os.path.exists(art_setup.IPDONE): return
        print("  그림 참고 어댑터 받는 중(그리는 동안 뒤에서)", flush=True)
        art_setup.step_ipadapter(); _IP["새로"] = True
        print("  그림 참고 어댑터 받기 끝", flush=True)
    except Exception as e: print("  참고 어댑터 설치 실패", str(e)[:200], flush=True)

def restart_comfy():
    """새 확장을 읽히려면 그림 프로그램을 껐다 켜야 한다. 다음 그리기 때 저절로 켜진다."""
    if os.name != "nt": return
    import subprocess
    ps = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ?{ $_.CommandLine -like '*ComfyUI\\main.py*' } | %{ Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=60, creationflags=0x08000000)

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "받기": fetch_all(); sys.exit(0)
    rn = sys.argv[1] if len(sys.argv) > 1 else "고정시험"
    st = sys.argv[2] if len(sys.argv) > 2 else "초안"
    ids = set(open(sys.argv[3], encoding="utf-8").read().split()) if len(sys.argv) > 3 else None
    print("그린 장수:", paint(rn, st, ids))
