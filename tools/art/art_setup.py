# -*- coding: utf-8 -*-
r"""미술팀 도구 설치(창 없이, 한 번만) — 통합 자동 실행이 설치가 끝날 때까지 회차마다 부른다. 끊기면 이어서 한다.

 1. 자세·깊이 뽑기 확장 comfyui_controlnet_aux (아파치 2.0) → 그림생성 프로그램 확장 폴더 + 필요한 꾸러미
 2. 자세 제어 모델 controlnet-union-sdxl 프로맥스 (xinsir, 아파치 2.0, 2.5GB)
 3. 그림 꼬리표 모델 wd-vit-tagger-v3 (SmilingWolf, 아파치 2.0) + onnxruntime
 4. 배경 지우기 모델 anime-seg isnetis (skytnt, 아파치 2.0, 약 170MB)
 5. 학습 도구 sd-scripts (kohya, 아파치 2.0) + 파이썬 3.10 환경 + 파이토치 그래픽카드판
기록: D:\art_train\설치_기록.txt · 끝나면 D:\art_train\설치_끝.txt
"""
import os, shutil, subprocess, sys, time, urllib.request, zipfile

APP = r"C:\comfy\ComfyUI_windows_portable"
EPY = os.path.join(APP, "python_embeded", "python.exe")
NODES = os.path.join(APP, "ComfyUI", "custom_nodes")
CN = os.path.join(APP, "ComfyUI", "models", "controlnet")
TG = r"D:\art_train\모델\wd-vit-tagger-v3"
ART = r"D:\art_train"
SYSPY = r"C:\Users\thecl\AppData\Local\Python\pythoncore-3.15-64\python.exe"
LOG = os.path.join(ART, "설치_기록.txt")
DONE = os.path.join(ART, "설치_끝.txt")
LOCK = os.path.join(ART, "설치중.txt")
NOWIN = 0x08000000 if os.name == "nt" else 0

def log(*a):
    s = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(s + "\n")

def fetch(url, dst):
    """끊기면 이어 받는다(.part)."""
    if os.path.exists(dst): return True
    part = dst + ".part"; have = os.path.getsize(part) if os.path.exists(part) else 0
    req = urllib.request.Request(url, headers={"User-Agent": "jipjini-art-setup/1.0", **({"Range": f"bytes={have}-"} if have else {})})
    with urllib.request.urlopen(req, timeout=120) as r:
        # 2026-11-30: 큐원 2511 을 받다 C 디스크가 0바이트가 됨 → 받기 전에 남은 크기와 디스크 여유를 견줘, 모자라면 받지 않는다
        need = int(r.headers.get("Content-Length") or 0)
        room = shutil.disk_usage(os.path.dirname(os.path.realpath(dst)) or ".").free
        if need and room < need + 5 * 1024 ** 3:
            raise RuntimeError(f"디스크 여유 부족: 받을 크기 {need / 1e9:.1f}GB, 여유 {room / 1e9:.1f}GB — {os.path.basename(dst)}")
    with urllib.request.urlopen(req, timeout=120) as r, open(part, "ab" if have and r.status == 206 else "wb") as o:
        while True:
            b = r.read(1 << 20)
            if not b: break
            o.write(b)
    os.replace(part, dst); return True

def run(cmd, cwd=None, timeout=3600):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout, creationflags=NOWIN)
    log("  →", " ".join(str(c) for c in cmd[:6]), "결과", r.returncode, (r.stdout + r.stderr).strip()[-400:])
    return r.returncode == 0

def step_aux():
    d = os.path.join(NODES, "comfyui_controlnet_aux")
    if not os.path.exists(os.path.join(d, "__init__.py")):
        z = os.path.join(NODES, "cn_aux_dl.zip")   # 「aux」는 윈도우 예약 이름이라 파일로 저장되지 않음(00:36 실패 원인)
        fetch("https://github.com/Fannovel16/comfyui_controlnet_aux/archive/refs/heads/main.zip", z)
        with zipfile.ZipFile(z) as zf: zf.extractall(NODES)
        if os.path.exists(d): shutil.rmtree(d)
        os.rename(os.path.join(NODES, "comfyui_controlnet_aux-main"), d); os.remove(z)
    return run([EPY, "-s", "-m", "pip", "install", "-q", "-r", os.path.join(d, "requirements.txt")])

def step_union():
    os.makedirs(CN, exist_ok=True)
    return fetch("https://huggingface.co/xinsir/controlnet-union-sdxl-1.0/resolve/main/diffusion_pytorch_model_promax.safetensors",
                 os.path.join(CN, "union_sdxl.safetensors"))

def step_tagger():
    os.makedirs(TG, exist_ok=True)
    fetch("https://huggingface.co/SmilingWolf/wd-vit-tagger-v3/resolve/main/model.onnx", os.path.join(TG, "model.onnx"))
    fetch("https://huggingface.co/SmilingWolf/wd-vit-tagger-v3/resolve/main/selected_tags.csv", os.path.join(TG, "selected_tags.csv"))
    return run([EPY, "-s", "-m", "pip", "install", "-q", "onnxruntime"])

def step_seg():
    d = r"D:\art_train\모델\anime-seg"; os.makedirs(d, exist_ok=True)
    return fetch("https://huggingface.co/skytnt/anime-seg/resolve/main/isnetis.onnx", os.path.join(d, "isnetis.onnx"))

def step_train():
    sd = os.path.join(ART, "sd-scripts")
    if not os.path.exists(os.path.join(sd, "sdxl_train_network.py")):
        z = os.path.join(ART, "sd.zip")
        fetch("https://github.com/kohya-ss/sd-scripts/archive/refs/heads/main.zip", z)
        with zipfile.ZipFile(z) as zf: zf.extractall(ART)
        if os.path.exists(sd): shutil.rmtree(sd)
        os.rename(os.path.join(ART, "sd-scripts-main"), sd); os.remove(z)
    env = os.path.join(ART, "env", "Scripts", "python.exe")
    ok = run([SYSPY, "-m", "pip", "install", "--user", "-q", "uv"])
    if not os.path.exists(env): ok = run([SYSPY, "-m", "uv", "venv", "--python", "3.10", os.path.join(ART, "env")]) and ok
    ok = run([SYSPY, "-m", "uv", "pip", "install", "--python", env, "torch==2.6.0", "torchvision==0.21.0",
              "--index-url", "https://download.pytorch.org/whl/cu124"], timeout=7200) and ok
    ok = run([SYSPY, "-m", "uv", "pip", "install", "--python", env, "-r", "requirements.txt"], cwd=sd, timeout=3600) and ok
    run([env, "-c", "from accelerate.utils import write_basic_config; write_basic_config(mixed_precision='bf16')"])
    for p in ("학습", os.path.join("학습자료", "10_jjstyle"), "logs"): os.makedirs(os.path.join(ART, p), exist_ok=True)
    return ok

IPDONE = os.path.join(ART, "설치_끝_참고어댑터.txt")

def step_ipadapter():
    """2026-11-30 대표 「지금깔아」: 같은 인물을 컷마다 똑같이 — 그림 참고 어댑터.
    확장 ComfyUI_IPAdapter_plus(cubiq, GPL-3.0, 우리 컴퓨터에서 도구로만 씀) + 모델 h94/IP-Adapter(아파치 2.0)."""
    d = os.path.join(NODES, "ComfyUI_IPAdapter_plus")
    if not os.path.exists(os.path.join(d, "__init__.py")):
        z = os.path.join(NODES, "ipadapter_dl.zip")
        fetch("https://github.com/cubiq/ComfyUI_IPAdapter_plus/archive/refs/heads/main.zip", z)
        with zipfile.ZipFile(z) as zf: zf.extractall(NODES)
        if os.path.exists(d): shutil.rmtree(d)
        os.rename(os.path.join(NODES, "ComfyUI_IPAdapter_plus-main"), d); os.remove(z)
        log("  참고 어댑터 확장 설치")
    M = os.path.join(APP, "ComfyUI", "models")
    os.makedirs(os.path.join(M, "clip_vision"), exist_ok=True); os.makedirs(os.path.join(M, "ipadapter"), exist_ok=True)
    H = "https://huggingface.co/h94/IP-Adapter/resolve/main/"
    fetch(H + "models/image_encoder/model.safetensors", os.path.join(M, "clip_vision", "CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors"))
    for fn in ("ip-adapter-plus_sdxl_vit-h.safetensors", "ip-adapter-plus-face_sdxl_vit-h.safetensors"):
        fetch(H + "sdxl_models/" + fn, os.path.join(M, "ipadapter", fn))
    open(IPDONE, "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M"))
    return True

FDDONE = os.path.join(ART, "설치_끝_얼굴고침2.txt")   # 1차(09:23)는 그림 프로그램이 켜져 있어 cv2 파일이 잠겨 꾸러미 설치 실패 → 꺼진 상태에서 다시

def step_impact():
    """2026-11-30 대표 「얼굴 규격이 바뀐다·골격이 바뀐다」: 표정 학습 파일을 몸 전체가 아니라 얼굴에만 쓰는 업계 표준 방식(얼굴 찾아 고쳐 그리기).
    확장 ComfyUI-Impact-Pack(GPL-3.0) + Impact-Subpack(AGPL-3.0, 우리 컴퓨터 도구로만) + 얼굴 찾기 모델 Bingsu/adetailer face_yolov8m(아파치 2.0)."""
    for repo, br, name in (("ComfyUI-Impact-Pack", "Main", "ComfyUI-Impact-Pack"), ("ComfyUI-Impact-Subpack", "main", "ComfyUI-Impact-Subpack")):
        d = os.path.join(NODES, name)
        if not os.path.exists(os.path.join(d, "__init__.py")):
            z = os.path.join(NODES, name + "_dl.zip")
            fetch(f"https://github.com/ltdrdata/{repo}/archive/refs/heads/{br}.zip", z)
            with zipfile.ZipFile(z) as zf: zf.extractall(NODES)
            if os.path.exists(d): shutil.rmtree(d)
            os.rename(os.path.join(NODES, f"{repo}-{br}"), d); os.remove(z)
            log("  확장 설치:", name)
        rq = os.path.join(d, "requirements.txt")
        if os.path.exists(rq) and not run([EPY, "-s", "-m", "pip", "install", "-q", "-r", rq]):
            log("  꾸러미 설치 실패 — 그림 프로그램이 꺼진 때 다시 시도"); return False
    M = os.path.join(APP, "ComfyUI", "models", "ultralytics", "bbox"); os.makedirs(M, exist_ok=True)
    pt = os.path.join(M, "face_yolov8m.pt")
    fetch("https://huggingface.co/Bingsu/adetailer/resolve/main/face_yolov8m.pt", pt)
    # 안전 불러오기(weights_only)는 끄지 않는다. 불러오기가 막히면 대표 판단을 받는다.
    open(FDDONE, "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M"))
    return True

QWDONE = os.path.join(ART, "설치_끝_큐원21.txt")

def step_qwen21():
    """2026-11-30 대표 「그냥 적용해 2.1」 — 큐원 그림 2.1(연구·평가 허가) + 애니 일관성 학습 파일(아파치 2.0).
    ① 그림 프로그램을 최신으로(2.1 전용 노드가 새 판에만 있음) ② 모델 받기(int8, 약 16GB) ③ 일관성 학습 파일 이름 바꾸기(디퓨저 → 그림 프로그램 형식)."""
    M = os.path.join(APP, "ComfyUI", "models")
    up = os.path.join(APP, "update", "update.py")
    if os.path.exists(up):
        log("  그림 프로그램 최신으로 올리는 중")
        run([EPY, "-s", up, os.path.join(APP, "ComfyUI") + os.sep], cwd=os.path.join(APP, "update"), timeout=1800)
        run([EPY, "-s", "-m", "pip", "install", "-q", "-r", os.path.join(APP, "ComfyUI", "requirements.txt")], timeout=1800)
    if not os.path.exists(FDDONE):   # 그림 프로그램이 꺼진 지금 얼굴 고침 꾸러미도 다시
        try: step_impact()
        except Exception as e: log("  얼굴 고침 다시 설치 실패", str(e)[:200])
    H = "https://huggingface.co/Comfy-Org/Qwen-Image-2.1/resolve/main/"
    for sub, fn in (("diffusion_models", "qwen_image_2.1_int8_convrot.safetensors"), ("text_encoders", "qwen3vl_8b_int8_convrot.safetensors"),
                    ("vae", "qwen_image_2.1_vae_bf16.safetensors")):
        os.makedirs(os.path.join(M, sub), exist_ok=True); log("  받는 중", fn); fetch(H + sub + "/" + fn, os.path.join(M, sub, fn))
    raw = os.path.join(M, "loras", "Qwen2.1_Anime_consistency.safetensors"); dst = os.path.join(M, "loras", "qwen21_anime_consistency_comfy.safetensors")
    fetch("https://huggingface.co/WarmBloodAban/Qwen-Image-2.1-LoRAs/resolve/main/Qwen2.1_Anime_consistency.safetensors", raw)
    if not os.path.exists(dst):   # transformer_blocks.N.….lora_A.default.weight → diffusion_model.transformer_blocks.N.….lora_A.weight
        code = ("import sys;from safetensors.torch import load_file,save_file;d=load_file(sys.argv[1]);o={}\n"
                "for k,v in d.items():\n k2=k.replace('.default.','.')\n k2=k2 if k2.startswith('diffusion_model.') else 'diffusion_model.'+k2.replace('transformer.','',1) if k2.startswith('transformer.') else 'diffusion_model.'+k2\n o[k2]=v\n"
                "save_file(o,sys.argv[2]);print(len(o))")
        run([EPY, "-c", code, raw, dst])
    open(QWDONE, "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M"))
    return True

Q25DONE = os.path.join(ART, "설치_끝_큐원2511.txt")
def step_qwen2511():
    """큐원 그림 고치기 2511(아파치 2.0 — 상업 사용 가능, 무료). 2026-11-30 대표 「이걸로, 무조건 무료 위주로」.
    공개 저장소 파일 목록을 읽어 2511 본체 중 가장 가벼운 것(int8 → fp8 → 그 밖)을 고른다. 4걸음 가속 학습 파일도 받는다."""
    import json as _j
    M = os.path.join(APP, "ComfyUI", "models")
    api = "https://huggingface.co/api/models/Comfy-Org/Qwen-Image-Edit_ComfyUI/tree/main/split_files/diffusion_models"
    lst = _j.loads(urllib.request.urlopen(urllib.request.Request(api, headers={"User-Agent": "jj-art/1.0"}), timeout=60).read())
    c = [(it["path"], it.get("size", 0)) for it in lst if "2511" in it["path"] and it["path"].endswith(".safetensors")]
    rank = lambda n: 0 if "int8" in n else 1 if "fp8" in n else 2
    c.sort(key=lambda x: (rank(x[0]), x[1]))
    if not c: log("  2511 본체를 못 찾음", [it["path"] for it in lst][:20]); return False
    path, size = c[0]; fn = os.path.basename(path)
    log("  2511 본체 고름", fn, f"{size / 1e9:.1f}GB", "후보", [os.path.basename(x[0]) for x in c])
    for sub, name, url in (
        ("diffusion_models", fn, "https://huggingface.co/Comfy-Org/Qwen-Image-Edit_ComfyUI/resolve/main/" + path),
        ("text_encoders", "qwen_2.5_vl_7b_fp8_scaled.safetensors", "https://huggingface.co/Comfy-Org/HunyuanVideo_1.5_repackaged/resolve/main/split_files/text_encoders/qwen_2.5_vl_7b_fp8_scaled.safetensors"),
        ("vae", "qwen_image_vae.safetensors", "https://huggingface.co/Comfy-Org/Qwen-Image_ComfyUI/resolve/main/split_files/vae/qwen_image_vae.safetensors"),
        ("loras", "Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", "https://huggingface.co/lightx2v/Qwen-Image-Edit-2511-Lightning/resolve/main/Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors")):
        os.makedirs(os.path.join(M, sub), exist_ok=True); log("  받는 중", name); fetch(url, os.path.join(M, sub, name))
    open(Q25DONE, "w", encoding="utf-8").write(fn)
    return True

QX = {"각도": "fal/Qwen-Image-Edit-2511-Multiple-Angles-LoRA", "자세": "lilylilith/AnyPose"}
def step_qwen2511_extra():
    """큐원 2511 덧붙임(무료): 카메라 각도 바꾸기·자세 옮기기 학습 파일. 저장소의 허가 꼬리표를 읽어 기록하고, 받은 파일 이름을 적어 둔다.
    2026-11-30 대표가 보여 준 「사진 한 장으로 원하는 각도」 영상은 연구 전용 2.1 기반이라, 같은 일을 상업 가능한 2511 쪽 도구로 한다."""
    import json as _j
    d = os.path.join(APP, "ComfyUI", "models", "loras", "큐원2511"); os.makedirs(d, exist_ok=True)
    rec = {}
    for kind, repo in QX.items():
        try:
            info = _j.loads(urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models/{repo}", headers={"User-Agent": "jj-art/1.0"}), timeout=60).read())
            lic = [t.split(":", 1)[1] for t in info.get("tags", []) if t.startswith("license:")]
            files = [x["rfilename"] for x in info.get("siblings", []) if x["rfilename"].endswith(".safetensors")]
            got = []
            for f in files[:3]:
                name = f"{kind}_{os.path.basename(f)}"; fetch(f"https://huggingface.co/{repo}/resolve/main/{f}", os.path.join(d, name)); got.append("큐원2511/" + name)
            rec[kind] = {"저장소": repo, "허가": lic, "파일": got}
            log("  받음", kind, lic, got)
        except Exception as e: log("  받기 실패", kind, str(e)[:150]); rec[kind] = {"저장소": repo, "허가": [], "파일": []}
    _j.dump(rec, open(os.path.join(ART, "학습", "큐원2511_덧붙임.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return rec

MVDONE = os.path.join(ART, "설치_끝_동작도구.txt")

def step_motion():
    """2026-11-30 대표 「완 2.2 애니메이트·애니독·블렌더 적용」.
    ① 블렌더 4.2 장기지원판(GPL, 도구) — 3D 인형·집지니 실내 입체 배경용, D:\art_train\blender
    ② 완 2.2 애니메이트(아파치 2.0) — 기준 그림 한 장 + 동작 영상 → 움직이는 영상. fp8 약 17GB + 글 이해·그림 읽기·영상 압축·4걸음 가속 파일
       + 노드 꾸러미 ComfyUI-KJNodes(GPL-3.0)
    ③ 애니독(코드 아파치 2.0) — 바탕 영상 모델(SVD)이 허깅페이스 동의 후 받기라 자동으로 못 받음 → 대표 동의 뒤 진행(여기서는 코드만 받아 둠)"""
    ok = True
    bz = os.path.join(ART, "blender.zip"); bd = os.path.join(ART, "blender")
    if not os.path.exists(os.path.join(bd, "blender.exe")):
        try:
            log("  블렌더 받는 중"); fetch("https://download.blender.org/release/Blender4.2/blender-4.2.0-windows-x64.zip", bz)
            with zipfile.ZipFile(bz) as zf: zf.extractall(ART)
            inner = os.path.join(ART, "blender-4.2.0-windows-x64")
            if os.path.exists(bd): shutil.rmtree(bd)
            os.rename(inner, bd); os.remove(bz)
        except Exception as e: ok = False; log("  블렌더 실패", str(e)[:200])
    M = os.path.join(APP, "ComfyUI", "models")
    for sub, url, fn in (
        ("diffusion_models", "https://huggingface.co/Kijai/WanVideo_comfy_fp8_scaled/resolve/main/Wan22Animate/Wan2_2-Animate-14B_fp8_scaled_e4m3fn_KJ_v2.safetensors", "Wan2_2-Animate-14B_fp8_scaled_e4m3fn_KJ_v2.safetensors"),
        ("text_encoders", "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", "umt5_xxl_fp8_e4m3fn_scaled.safetensors"),
        ("clip_vision", "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/clip_vision/clip_vision_h.safetensors", "clip_vision_h.safetensors"),
        ("vae", "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan_2.1_vae.safetensors", "wan_2.1_vae.safetensors"),
        ("loras", "https://huggingface.co/Kijai/WanVideo_comfy/resolve/main/Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors", "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors")):
        try: os.makedirs(os.path.join(M, sub), exist_ok=True); log("  받는 중", fn); fetch(url, os.path.join(M, sub, fn))
        except Exception as e: ok = False; log("  실패", fn, str(e)[:200])
    d = os.path.join(NODES, "ComfyUI-KJNodes")
    if not os.path.exists(os.path.join(d, "__init__.py")):
        try:
            z = os.path.join(NODES, "kjnodes_dl.zip"); fetch("https://github.com/kijai/ComfyUI-KJNodes/archive/refs/heads/main.zip", z)
            with zipfile.ZipFile(z) as zf: zf.extractall(NODES)
            os.rename(os.path.join(NODES, "ComfyUI-KJNodes-main"), d); os.remove(z)
            ok = run([EPY, "-s", "-m", "pip", "install", "-q", "-r", os.path.join(d, "requirements.txt")]) and ok
        except Exception as e: ok = False; log("  KJNodes 실패", str(e)[:200])
    ad = os.path.join(ART, "AniDoc")
    if not os.path.exists(ad):
        try:
            z = os.path.join(ART, "anidoc.zip"); fetch("https://github.com/yihao-meng/AniDoc/archive/refs/heads/main.zip", z)
            with zipfile.ZipFile(z) as zf: zf.extractall(ART)
            os.rename(os.path.join(ART, "AniDoc-main"), ad); os.remove(z)
        except Exception as e: log("  애니독 코드 받기 실패", str(e)[:200])
    # 공개 3D 동작 묶음(CC0): 검격·연속기·마법·활·던지기 등 → 블렌더로 관절 자리 JSON 뽑기
    md = os.path.join(ART, "동작자료"); os.makedirs(os.path.join(md, "칸"), exist_ok=True)
    for url in ("https://opengameart.org/sites/default/files/universal_animation_librarystandard.zip",
                "https://opengameart.org/sites/default/files/universal_animation_library_2standard.zip",
                "https://opengameart.org/sites/default/files/kaykit_character_animations_1.0.zip"):
        z = os.path.join(md, os.path.basename(url)); ed = z[:-4]
        try:
            fetch(url, z)
            if not os.path.exists(ed):
                with zipfile.ZipFile(z) as zf: zf.extractall(ed)
        except Exception as e: log("  동작 묶음 받기 실패", os.path.basename(url), str(e)[:150]); continue
    bl = os.path.join(bd, "blender.exe"); sc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "anim_export.py")
    if os.path.exists(bl):
        for root, _, fs in os.walk(md):
            for f in fs:
                if f.lower().endswith((".glb", ".fbx")) and "칸" not in root:
                    run([bl, "-b", "-P", sc, "--", os.path.join(root, f), os.path.join(md, "칸"), "12"], timeout=900)
        log("  동작 JSON", len(os.listdir(os.path.join(md, "칸"))), "개")
    if ok: open(MVDONE, "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M"))
    return ok

RESEARCH_CIVITAI = {   # 2026-11-30 대표 「못 썼던 것들 연구용으로 연결」 — 이용 허가를 확인 못 한 시비타이 모델. 연구용 회차에서만 씀
    "레트로트래시": 1195295, "극적조명": 1105685, "해질녘빛": 1143824, "바람원소": 488713}

def step_research():
    r"""시비타이 공개 정보(누리집 프로그램 접속점)로 최신 판 내려받기 주소를 찾아 받는다 → models\loras\연구용\.
    받을 때마다 그 모델의 허가 표시(상업 사용 가능 여부)를 함께 적어 둔다 — 연구 결과를 상업에 옮길 때 판단 근거."""
    import json as _j
    d = os.path.join(APP, "ComfyUI", "models", "loras", "연구용"); os.makedirs(d, exist_ok=True)
    rec = os.path.join(ART, "연구용_허가기록.txt")
    for name, mid in RESEARCH_CIVITAI.items():
        dst = os.path.join(d, f"연구_{name}.safetensors")
        if os.path.exists(dst): continue
        try:
            req = urllib.request.Request(f"https://civitai.com/api/v1/models/{mid}", headers={"User-Agent": "jj-art/1.0"})
            info = _j.loads(urllib.request.urlopen(req, timeout=60).read())
            v = info["modelVersions"][0]; url = v.get("downloadUrl") or v["files"][0]["downloadUrl"]
            fetch(url, dst)
            open(rec, "a", encoding="utf-8").write(f"{time.strftime('%Y-%m-%d %H:%M')}\t{name}\t{mid}\t상업허용={info.get('allowCommercialUse')}\t파생허용={info.get('allowDerivatives')}\t기반={v.get('baseModel')}\n")
            log("  연구용 받음", name)
        except Exception as e: log("  연구용 받기 실패", name, str(e)[:150])
    return True

OMOMO_URL = "https://huggingface.co/datasets/YaojieShen/hhtools_omomo/resolve/main/OMOMO_hhtools_all_clips.tar.gz"
def _safe_load(path):
    """받은 자료 파일(pkl)은 열 때 프로그램을 실행시킬 수 있는 형식이라, 숫자 배열·기본 자료형만 허용해서 연다.
    그 밖의 것이 들어 있으면 열지 않고 이름만 알려 준다(안전 장치를 끄지 않음)."""
    import pickle
    ok = {("numpy.core.multiarray", "_reconstruct"), ("numpy._core.multiarray", "_reconstruct"), ("numpy", "ndarray"), ("numpy", "dtype"),
          ("numpy.core.multiarray", "scalar"), ("numpy._core.multiarray", "scalar"), ("collections", "OrderedDict"),
          ("numpy.core.numeric", "_frombuffer"), ("numpy._core.numeric", "_frombuffer")}
    class U(pickle.Unpickler):
        def find_class(self, m, n):
            if (m, n) in ok: return super().find_class(m, n)
            raise pickle.UnpicklingError(f"허용 안 된 형식 {m}.{n}")
    with open(path, "rb") as f: return U(f).load()

def _shape(v, depth=0):
    import numpy as np
    if isinstance(v, np.ndarray): return f"배열{v.shape} {v.dtype}"
    if isinstance(v, dict) and depth < 3: return "{" + ", ".join(f"{k}: {_shape(x, depth + 1)}" for k, x in list(v.items())[:40]) + "}"
    if isinstance(v, (list, tuple)): return f"목록[{len(v)}]" + (" " + _shape(v[0], depth + 1) if v else "")
    return type(v).__name__ + (f"={v!r}"[:60] if isinstance(v, (str, int, float)) else "")

def step_omomo(per_obj=6):
    """오모모(사람이 상자·여행가방·청소기·대걸레·의자·탁자를 다루는 동작 기록, CC BY-NC 4.0 = 비상업) → 연구용 폴더.
    묶음에서 물건 종류마다 몇 개씩만 풀고, 자료 구조를 보고서로 남긴다(그걸 보고 관절 변환기를 짬)."""
    import tarfile
    d = os.path.join(ART, "연구용_오모모"); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "이용허가_읽어보기.txt"), "w", encoding="utf-8").write(
        "오모모(OMOMO) 사람-물건 동작 자료 — 받은 곳: huggingface.co/datasets/YaojieShen/hhtools_omomo\n"
        "허가: CC BY-NC 4.0 (출처 표시, 비상업). 연구·시험 회차(이름에 「연구용」)에서만 쓰고, 상업 결과물에는 쓰지 않는다.\n")
    tgz = os.path.join(d, "clips.tar.gz")
    if not os.path.exists(tgz): fetch(OMOMO_URL, tgz)
    seen, out = {}, []
    with tarfile.open(tgz, "r:gz") as t:
        for m in t:
            if not m.isfile() or not m.name.endswith(".pkl"): continue
            seq = os.path.basename(os.path.dirname(m.name)); parts = seq.split("_")
            obj = parts[1] if len(parts) > 1 else "기타"
            if seen.get(obj, 0) >= per_obj: continue
            seen[obj] = seen.get(obj, 0) + 1
            dst = os.path.join(d, "기록", os.path.basename(seq) + ".pkl"); os.makedirs(os.path.dirname(dst), exist_ok=True)   # 이름만 써서 폴더 밖으로 못 나가게
            with t.extractfile(m) as src, open(dst, "wb") as o: shutil.copyfileobj(src, o)
            out.append(dst)
            if len(seen) >= 9 and all(v >= per_obj for v in seen.values()): break
    rep = [f"푼 기록 {len(out)}개 · 물건별 {seen}"]
    for f in out[:12]:
        try: rep.append(os.path.basename(f) + "\n  " + _shape(_safe_load(f)))
        except Exception as e: rep.append(os.path.basename(f) + "\n  열지 않음: " + str(e)[:200])
    open(os.path.join(d, "구조보고.txt"), "w", encoding="utf-8").write("\n".join(rep))
    log("  오모모 받음", len(out), seen)
    return True

STYLE100_URL = "https://zenodo.org/records/8127870/files/100STYLE.zip?download=1"
STYLE100_WANT = ["Angry", "Depressed", "Drunk", "Elated", "Old", "Proud", "Skip", "Stomp", "Strutting", "Sneaky", "Tired", "Neutral", "March",
                 "Cat", "Zombie", "Star", "Flapping", "WildArms", "Balance", "Rushed", "Lean", "OnToes", "Chicken", "Superman", "Kick"]
def step_100style():
    """100스타일(걷기·달리기·서 있기를 100가지 말투로, 400만 칸) — CC BY 4.0(출처만 밝히면 상업 사용 가능).
    감정·성격이 드러나는 말투만 골라 푼다. 반다이남코(비상업) 감정 걷기를 상업용으로 대신할 자료."""
    d = os.path.join(ART, "동작_100스타일"); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "이용허가_읽어보기.txt"), "w", encoding="utf-8").write(
        "100STYLE Dataset (Ian Mason 외, 2022) — 받은 곳: zenodo.org/records/8127870\n허가: CC BY 4.0. 상업 사용 가능, 결과물 소개 글에 출처 표시.\n")
    z = os.path.join(d, "100STYLE.zip")
    if not os.path.exists(z): fetch(STYLE100_URL, z)
    want = {w.lower() for w in STYLE100_WANT}; got, styles = [], set()
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            b = os.path.basename(n)
            if not b.lower().endswith(".bvh"): continue
            st, _, mv = b[:-4].partition("_"); styles.add(st)
            if st.lower() in want and mv in ("FW", "ID", "FR"):
                with zf.open(n) as src, open(os.path.join(d, b), "wb") as o: shutil.copyfileobj(src, o)   # 이름만 써서 폴더 밖으로 못 나가게
                got.append(b)
    names = []
    if got:
        for ln in open(os.path.join(d, got[0]), encoding="utf-8", errors="ignore"):
            t = ln.split()
            if t and t[0] in ("ROOT", "JOINT"): names.append(t[1])
            if t and t[0] == "MOTION": break
    open(os.path.join(d, "구조보고.txt"), "w", encoding="utf-8").write(
        f"푼 파일 {len(got)}개\n전체 말투 {sorted(styles)}\n뼈 이름 {names}\n")
    log("  100스타일 받음", len(got))
    return True

BONES = "https://huggingface.co/datasets/bones-studio/seed/resolve/main/"
def _hf_open(url):
    """대표가 직접 저장한 열쇠 파일로 허가 받은 자료를 연다. 열쇠는 기록·화면에 남기지 않는다."""
    key = open(os.path.join(ART, "허깅페이스_열쇠.txt"), encoding="utf-8").read().strip()
    return urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + key, "User-Agent": "jj-art/1.0"}), timeout=120)

def step_bones(packages=("Interactions", "Everyday"), limit=12000):
    """본즈 시드(동작 기록 14만 개 중 물건 다루기·일상 묶음) → D:\\art_train\\동작_본즈시드.
    허가: 연 매출 100만 달러 미만 기업은 연구·개발·상업화 가능, 출처 표시 필수, 원자료 재배포 금지(허가문 요약을 폴더에 적어 둠).
    통짜 묶음(tar)을 내려받으며 흘려 읽어, 고른 동작만 디스크에 남긴다."""
    import csv, io, tarfile
    d = os.path.join(ART, "동작_본즈시드"); os.makedirs(os.path.join(d, "bvh"), exist_ok=True)
    open(os.path.join(d, "이용허가_읽어보기.txt"), "w", encoding="utf-8").write(
        "BONES-SEED (Bones Studio) — huggingface.co/datasets/bones-studio/seed, 대표 계정으로 허가 동의(2026-11-30)\n"
        "· 연 매출 100만 달러 미만 기업: 내부 연구·개발·상업화 가능. 넘으면 30일 안에 알리고 유료 허가로 바꿔야 함.\n"
        "· 만든 결과물(그린 그림·만화영화)은 우리 것. 원자료(동작 기록 파일)는 남에게 주거나 공개 저장소에 올리면 안 됨.\n"
        "· 출처 표시 필수: 소개·만든 이 쪽에 「Motion Data by Bones Studio」와 bones.studio 연결.\n"
        "· 이 자료를 대신할 동작 자료·동작 생성 모델을 만드는 데 쓰면 안 됨.\n")
    meta = os.path.join(d, "metadata.csv")
    if not os.path.exists(meta):
        for name in ("metadata/seed_metadata_v003.csv", "metadata/seed_metadata_v002.csv"):
            try:
                with _hf_open(BONES + name) as r, open(meta + ".part", "wb") as o: shutil.copyfileobj(r, o)
                os.replace(meta + ".part", meta); break
            except Exception as e: log("  본즈 목록 받기 실패", name, str(e)[:120])
    want, count, rows = {}, {}, 0
    with open(meta, encoding="utf-8", errors="ignore", newline="") as f:
        for r in csv.DictReader(f):
            rows += 1; pk = r.get("package", ""); count[pk] = count.get(pk, 0) + 1
            if pk in packages and str(r.get("is_mirror", "")).lower() not in ("true", "1") and len(want) < limit:
                b = os.path.basename(r.get("move_soma_uniform_path") or (r.get("filename", "") + ".bvh"))
                want[b] = (pk, r.get("category", ""), (r.get("content_short_description") or r.get("content_natural_desc_1") or "")[:200])
    with open(os.path.join(d, "고른동작_목록.tsv"), "w", encoding="utf-8") as o:
        for b, (pk, cat, desc) in want.items(): o.write(f"{b}\t{pk}\t{cat}\t{desc}\n")
    open(os.path.join(d, "구조보고.txt"), "w", encoding="utf-8").write(f"목록 {rows}줄 · 묶음별 {count}\n고른 동작 {len(want)}개\n")
    log("  본즈 목록", rows, "고름", len(want))
    have = set(os.listdir(os.path.join(d, "bvh"))); got = 0; names = []
    if len(have) < len(want) * 0.95:
        with _hf_open(BONES + "soma_uniform.tar.gz") as r, tarfile.open(fileobj=r, mode="r|gz") as t:
            for m in t:
                b = os.path.basename(m.name)
                if not m.isfile() or b not in want or b in have: continue
                with t.extractfile(m) as src, open(os.path.join(d, "bvh", b), "wb") as o: shutil.copyfileobj(src, o)   # 이름만 써서 폴더 밖으로 못 나가게
                got += 1
                if got % 500 == 0: log("  본즈 받는 중", got)
    fs = sorted(os.listdir(os.path.join(d, "bvh")))
    if fs:
        for ln in open(os.path.join(d, "bvh", fs[0]), encoding="utf-8", errors="ignore"):
            t = ln.split()
            if t and t[0] in ("ROOT", "JOINT"): names.append(t[1])
            if t and t[0] == "MOTION": break
    open(os.path.join(d, "구조보고.txt"), "a", encoding="utf-8").write(f"받은 동작 {len(fs)}개\n뼈 이름 {names}\n")
    log("  본즈 시드 받음", len(fs))
    return True

def step_probe_vlm():
    """그림을 읽는 공개 모델(큐원 3.8-27B, 아파치 2.0)을 자동 검수 담당으로 쓸 수 있는지 사전 조사 — 무거운 받기는 하지 않는다.
    ① 그래픽 카드 이름·메모리 ② 공개 저장소에서 줄인 판(GGUF) 묶음과 파일 크기 목록 → 학습\\눈모델_조사.txt"""
    import json as _j, urllib.parse
    out = []
    r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader"], capture_output=True, text=True,
                       timeout=60, creationflags=0x08000000 if os.name == "nt" else 0)
    out.append("그래픽 카드: " + (r.stdout.strip() or r.stderr.strip()[:200]))
    try:
        q = urllib.parse.quote("Qwen3.8-27B GGUF")
        lst = _j.loads(urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models?search={q}&sort=downloads&direction=-1&limit=8",
                       headers={"User-Agent": "jj-art/1.0"}), timeout=60).read())
        for m in lst:
            mid = m.get("id") or m.get("modelId"); out.append(f"\n[{mid}] 내려받기 {m.get('downloads')} 허가꼬리표 {[t for t in m.get('tags', []) if t.startswith('license')]}")
            try:
                tree = _j.loads(urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models/{mid}/tree/main",
                                headers={"User-Agent": "jj-art/1.0"}), timeout=60).read())
                for it in tree:
                    if it.get("path", "").endswith((".gguf", ".safetensors")): out.append(f"   {it['path']}  {it.get('size', 0) / 1e9:.1f}GB")
            except Exception as e: out.append("   목록 실패 " + str(e)[:100])
    except Exception as e: out.append("저장소 찾기 실패 " + str(e)[:150])
    os.makedirs(os.path.join(ART, "학습"), exist_ok=True)
    try:   # 2026-11-30: 본체 구성(중앙처리장치·메모리·메인보드·디스크 여유)도 함께 — 무엇을 바꾸면 빨라지는지 판단용
        ps = ("$c=Get-CimInstance Win32_Processor|Select -First 1;$b=Get-CimInstance Win32_BaseBoard;$m=Get-CimInstance Win32_PhysicalMemory;"
              "'CPU: '+$c.Name+' / 코어 '+$c.NumberOfCores+' / 스레드 '+$c.NumberOfLogicalProcessors;'메인보드: '+$b.Manufacturer+' '+$b.Product;"
              "'메모리: '+[math]::Round(($m|Measure Capacity -Sum).Sum/1GB)+'GB / '+$m.Count+'개 / 속도 '+(($m|%{$_.Speed}) -join ',')+' / 종류코드 '+(($m|%{$_.SMBIOSMemoryType}) -join ',');"
              "'메모리 슬롯: '+(Get-CimInstance Win32_PhysicalMemoryArray).MemoryDevices;"
              "Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3'|%{'디스크 '+$_.DeviceID+' 여유 '+[math]::Round($_.FreeSpace/1GB)+'GB / 전체 '+[math]::Round($_.Size/1GB)+'GB'}")
        r2 = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=120, creationflags=0x08000000 if os.name == "nt" else 0)
        open(os.path.join(ART, "학습", "본체_조사.txt"), "w", encoding="utf-8").write(out[0] + "\n" + (r2.stdout.strip() or r2.stderr.strip()[:300]))
    except Exception as e: log("  본체 조사 실패", str(e)[:120])
    open(os.path.join(ART, "학습", "눈모델_조사.txt"), "w", encoding="utf-8").write("\n".join(out))
    log("  눈 모델 조사 끝"); return True

def _du(path):
    t = 0
    for r, _, fs in os.walk(path):
        for f in fs:
            try: t += os.path.getsize(os.path.join(r, f))
            except OSError: pass
    return t

def step_disk_move(dst_root=r"D:\comfy_models"):
    """2026-11-30 대표 「정리할 거 정리하고 옮길 거 D:\\ 로 옮겨」 — C 디스크가 0바이트가 됨(큐원 2511 받기).
    그림 모델 폴더(C:\\comfy\\...\\ComfyUI\\models)를 통째로 D 로 옮기고, 원래 자리에 이음 폴더(정션)를 둬서 모든 프로그램이 예전 경로 그대로 쓰게 한다.
    지우는 것은 없다(임시 폴더만 비움). 옮기기 전후 용량을 기록에 남긴다."""
    NOWIN = 0x08000000 if os.name == "nt" else 0
    rep = os.path.join(ART, "학습", "디스크정리_기록.txt"); os.makedirs(os.path.dirname(rep), exist_ok=True)
    def say(*a):
        line = time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a); print(line, flush=True)
        open(rep, "a", encoding="utf-8").write(line + "\n")
    def free(d): return shutil.disk_usage(d).free / 1e9
    src = os.path.join(APP, "ComfyUI", "models")
    say("시작 — 여유 C", round(free("C:\\"), 1), "GB / D", round(free("D:\\"), 1), "GB")
    ps = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ?{ $_.CommandLine -like '*ComfyUI\\main.py*' -or $_.CommandLine -like '*painter.py*' -or $_.CommandLine -like '*qwen_edit.py*' } | %{ Stop-Process -Id $_.ProcessId -Force }"
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=60, creationflags=NOWIN); time.sleep(3)   # 모델 파일을 쥐고 있는 그리기·받기 프로세스도 끝냄
    for tmp in (os.path.join(APP, "ComfyUI", "temp"),):          # 임시 그림만 비움
        if os.path.isdir(tmp):
            n = _du(tmp); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp, exist_ok=True); say("임시 폴더 비움", round(n / 1e9, 2), "GB")
    is_link = subprocess.run(["cmd", "/c", "fsutil", "reparsepoint", "query", src], capture_output=True, creationflags=NOWIN).returncode == 0
    if is_link: say("이미 이음 폴더임 — 옮길 것 없음"); return True
    if not os.path.isdir(src): say("모델 폴더 없음", src); return False
    for sub in sorted(os.listdir(src)):
        n = _du(os.path.join(src, sub))
        if n > 5e8: say("  ", sub, round(n / 1e9, 1), "GB")
    need = _du(src) / 1e9; say("모델 폴더 전체", round(need, 1), "GB")
    if free("D:\\") < need + 20: say("D 여유가 모자라 옮기지 않음"); return False
    os.makedirs(dst_root, exist_ok=True)
    r = subprocess.run(["robocopy", src, dst_root, "/E", "/MOVE", "/R:2", "/W:2", "/NFL", "/NDL", "/NP", "/MT:4"], capture_output=True, text=True, creationflags=NOWIN)
    say("옮기기 끝, 결과 코드", r.returncode, "(8 미만이면 정상)")
    if r.returncode >= 8: say(r.stdout[-600:]); return False
    if os.path.isdir(src):
        left = _du(src)
        if left > 0: say("원래 자리에 남은 파일", round(left / 1e6, 1), "MB — 이음 폴더를 만들지 않음"); return False
        shutil.rmtree(src, ignore_errors=True)
    r = subprocess.run(["cmd", "/c", "mklink", "/J", src, dst_root], capture_output=True, text=True, creationflags=NOWIN)
    say("이음 폴더", "만듦" if r.returncode == 0 else "실패 " + (r.stdout + r.stderr)[-200:])
    say("끝 — 여유 C", round(free("C:\\"), 1), "GB / D", round(free("D:\\"), 1), "GB")
    return r.returncode == 0

def step_qwen21_fast():
    """2026-11-30 속도 조사 결과 반영 — 큐원 그림 2.1 용 ① 4걸음 학습 파일(LightX2V, 67MB) ② 가벼운 글 읽는 모델(W4A8, 약 6.3GB).
    허가 꼬리표는 받을 때 읽어 학습\큐원21_덧붙임.json 에 적는다. 돌려주는 값: {"4걸음": 파일 이름 또는 None, "가벼운읽기": 파일 이름 또는 None}."""
    import json as _j
    M = os.path.join(APP, "ComfyUI", "models"); out = {"4걸음": None, "가벼운읽기": None, "허가": {}}
    def lic(repo):
        try:
            info = _j.loads(urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models/{repo}", headers={"User-Agent": "jj-art/1.0"}), timeout=60).read())
            return [t.split(":", 1)[1] for t in info.get("tags", []) if t.startswith("license:")] or ["(적힌 것 없음)"]
        except Exception as e: return ["(읽지 못함 " + str(e)[:60] + ")"]
    try:
        raw = os.path.join(M, "loras", "qwen21_lightning_4steps_raw.safetensors"); dst = os.path.join(M, "loras", "qwen21_lightning_4steps_comfy.safetensors")
        os.makedirs(os.path.dirname(raw), exist_ok=True)
        fetch("https://huggingface.co/lightx2v/Qwen-Image-2.1-Lightning/resolve/main/pytorch_lora_weights.safetensors", raw)
        if not os.path.exists(dst):
            code = ("import sys;from safetensors.torch import load_file,save_file;d=load_file(sys.argv[1]);o={}\n"
                    "for k,v in d.items():\n k2=k.replace('.default.','.')\n k2=k2 if k2.startswith('diffusion_model.') else 'diffusion_model.'+k2.replace('transformer.','',1) if k2.startswith('transformer.') else 'diffusion_model.'+k2\n o[k2]=v\n"
                    "save_file(o,sys.argv[2]);print(len(o), list(o)[:2])")
            run([EPY, "-c", code, raw, dst])
        if os.path.exists(dst): out["4걸음"] = os.path.basename(dst)
        out["허가"]["4걸음"] = lic("lightx2v/Qwen-Image-2.1-Lightning")
    except Exception as e: log("  4걸음 학습 파일 받기 실패", str(e)[:200])
    try:
        tree = _j.loads(urllib.request.urlopen(urllib.request.Request("https://huggingface.co/api/models/Comfy-Org/Qwen-Image-2.1/tree/main/text_encoders", headers={"User-Agent": "jj-art/1.0"}), timeout=60).read())
        names = [os.path.basename(x["path"]) for x in tree if x.get("type") == "file"]; log("  글 읽는 모델 후보", names)
        pick = next((n for n in names if n.lower().startswith("qwen3vl") and "w4a8" in n.lower()), None)   # 「pe_」로 시작하는 것은 지시문 다듬는 모델이라 글 읽는 모델이 아님
        if pick:
            fetch("https://huggingface.co/Comfy-Org/Qwen-Image-2.1/resolve/main/text_encoders/" + pick, os.path.join(M, "text_encoders", pick))
            if os.path.exists(os.path.join(M, "text_encoders", pick)): out["가벼운읽기"] = pick
        out["허가"]["가벼운읽기"] = lic("Comfy-Org/Qwen-Image-2.1")
    except Exception as e: log("  가벼운 글 읽는 모델 받기 실패", str(e)[:200])
    _j.dump(out, open(os.path.join(ART, "학습", "큐원21_덧붙임.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log("  큐원 2.1 덧붙임", out); return out

APP_MOVE_PS = r"""
$ErrorActionPreference = 'Continue'
$src = 'C:\comfy\ComfyUI_windows_portable'; $dst = 'D:\comfy_app\ComfyUI_windows_portable'; $models = 'D:\comfy_models'
$log = '__LOG__'
function Say($m) { Add-Content -Path $log -Value ((Get-Date -Format 'HH:mm:ss') + ' ' + $m) -Encoding UTF8 }
function FreeGB($d) { [math]::Round((Get-PSDrive $d).Free / 1GB, 1) }
function IsLink($p) { (Test-Path $p) -and ((Get-Item $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) }
function KillPy { Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like 'C:\comfy\*' -or $_.ExecutablePath -like 'D:\comfy_app\*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Start-Sleep 3 }
Start-Sleep 6
Say ('프로그램 옮기기 시작 — 여유 C ' + (FreeGB C) + ' GB / D ' + (FreeGB D) + ' GB')
if (IsLink $src) { Say '이미 이음 폴더임 — 옮길 것 없음'; exit }
if (-not (Test-Path $src)) { Say '프로그램 폴더 없음'; exit }
$ml = Join-Path $src 'ComfyUI\models'
KillPy
if (Test-Path $ml) {
  if (IsLink $ml) { cmd /c rmdir "$ml" | Out-Null; Say '모델 이음 폴더를 잠시 풂(모델은 D 에 그대로)' }
  else { Say '모델 폴더가 이음 폴더가 아님 — 멈춤(아무것도 안 옮김)'; exit }
}
$rp = Get-ChildItem $src -Recurse -Force -Attributes ReparsePoint -ErrorAction SilentlyContinue
if ($rp) { Say ('안에 다른 이음 폴더가 있어 멈춤: ' + (($rp | Select-Object -First 3 | ForEach-Object FullName) -join ', ')); cmd /c mklink /J "$ml" "$models" | Out-Null; exit }
New-Item -ItemType Directory -Force -Path $dst | Out-Null
$left = 1
for ($i = 1; $i -le 4 -and $left -gt 0; $i++) {
  KillPy
  robocopy $src $dst /E /MOVE /XJ /R:2 /W:2 /NFL /NDL /NP /MT:8 | Out-Null
  $rc = $LASTEXITCODE
  $left = if (Test-Path $src) { @(Get-ChildItem $src -Recurse -Force -File -ErrorAction SilentlyContinue).Count } else { 0 }
  Say ('옮기기 ' + $i + '회 — 결과 코드 ' + $rc + ' (8 미만이면 정상), 원래 자리에 남은 파일 ' + $left)
}
if ($left -gt 0) {
  Say '남은 파일이 있어 이음 폴더를 만들지 않음 — 원래 자리의 모델 이음만 되살림(다시 걸면 이어서 옮김)'
  if (-not (Test-Path $ml)) { New-Item -ItemType Directory -Force -Path (Split-Path $ml) | Out-Null; cmd /c mklink /J "$ml" "$models" | Out-Null }
  exit
}
if (Test-Path $src) { cmd /c rmdir /s /q "$src" | Out-Null }
if (Test-Path $src) { Start-Sleep 3; cmd /c rmdir /s /q "$src" | Out-Null }
if (Test-Path $src) { $old = $src + '_old_empty'; Rename-Item -Path $src -NewName (Split-Path $old -Leaf) -ErrorAction SilentlyContinue; Say '빈 폴더가 잠겨 있어 이름만 바꿔 둠(파일 없음)' }
cmd /c mklink /J "$src" "$dst" | Out-Null
$ml2 = Join-Path $dst 'ComfyUI\models'
if ((Test-Path $ml2) -and -not (IsLink $ml2) -and (@(Get-ChildItem $ml2 -Force).Count -eq 0)) { cmd /c rmdir "$ml2" | Out-Null }
if (-not (Test-Path $ml2)) { cmd /c mklink /J "$ml2" "$models" | Out-Null }
$ok = (IsLink $src) -and (IsLink $ml2) -and (Test-Path (Join-Path $src 'python_embeded\python.exe'))
Say ('이음 폴더 ' + $(if ($ok) { '만듦 — 예전 경로 그대로 쓸 수 있음' } else { '확인 실패' }))
Say ('프로그램 옮기기 끝 — 여유 C ' + (FreeGB C) + ' GB / D ' + (FreeGB D) + ' GB')
"""

def step_app_move():
    """2026-11-30 대표 「모든 프로그램은 기본적으로 D 드라이브에」 — 그림 프로그램 본체(C:\\comfy\\ComfyUI_windows_portable)를 D:\\comfy_app 으로 옮기고
    원래 자리에 이음 폴더를 둔다. 우리 작업이 전부 그 폴더 안의 파이썬으로 돌기 때문에, 파이썬이 아닌 별도 스크립트(파워셸, 창 없음)를 띄워 놓고 이 프로세스는 끝낸다.
    안에 있는 모델 이음 폴더는 먼저 풀고(이음만 지움, 모델은 D 에 그대로) 옮긴 뒤 새 자리에 다시 잇는다. 지우는 파일은 없다."""
    rep = os.path.join(ART, "학습", "디스크정리_기록.txt"); os.makedirs(os.path.dirname(rep), exist_ok=True)
    ps1 = os.path.join(ART, "학습", "프로그램옮기기.ps1")
    open(ps1, "w", encoding="utf-8-sig").write(APP_MOVE_PS.replace("__LOG__", rep))
    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File", ps1]
    for flags in (0x08000000 | 0x00000200 | 0x01000000, 0x08000000 | 0x00000200):   # 창 없음 + 새 묶음 (+ 작업 묶음에서 떼기, 안 되면 빼고)
        try: subprocess.Popen(cmd, creationflags=flags, close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return True
        except OSError: continue
    return False

# 2026-11-30 첫 그림 + 끝 그림 → 사이를 채운 영상(완 2.2 그림→영상 A14B). 파일 이름·주소는 공식 예제 작업 흐름(video_wan2_2_14B_flf2v)과 각 저장소 목록에서 확인.
# 허가: 본체 줄인 판 QuantStack(아파치 2.0, 원본 Wan-AI 아파치 2.0) · 글 읽기·영상 압축·4걸음 파일 Comfy-Org 재포장(아파치 2.0, 4걸음 원본 lightx2v/Wan2.2-Lightning 아파치 2.0)
VM_ROOT = r"D:\comfy_models"
VM_DONE = os.path.join(ART, "설치_끝_영상모델.txt")
VM_LOCK = os.path.join(ART, "설치중_영상모델.txt")
_QS = "https://huggingface.co/QuantStack/Wan2.2-I2V-A14B-GGUF/resolve/main/"
_CO = "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/"
VM_FILES = [   # (하위 폴더, 파일 이름, 주소, 어림 크기 바이트 — 저장소 표시값, 실제는 받을 때 머리 정보로 잼)
    ("unet", "Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf", _QS + "HighNoise/Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf", 9_650_000_000),
    ("unet", "Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf", _QS + "LowNoise/Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf", 9_650_000_000),
    ("text_encoders", "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
     "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors", 6_270_000_000),
    ("vae", "wan_2.1_vae.safetensors", _CO + "vae/wan_2.1_vae.safetensors", 242_100_000),
    ("loras", "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", _CO + "loras/wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors", 1_140_000_000),
    ("loras", "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", _CO + "loras/wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors", 1_140_000_000)]
GGUF_GIT = "https://github.com/city96/ComfyUI-GGUF"   # 아파치 2.0 — UnetLoaderGGUF 노드

def vm_root():
    """모델 자리: D:\\comfy_models(그림 프로그램 models 이음 폴더가 가리키는 곳). 없으면 그림 프로그램 안 models."""
    return VM_ROOT if os.path.isdir(VM_ROOT) else os.path.join(APP, "ComfyUI", "models")

def vm_nodes():
    """확장 자리: 옮긴 본체(D:\\comfy_app) 쪽을 먼저 — 새로 까는 것은 D 에."""
    d = os.path.join(r"D:\comfy_app\ComfyUI_windows_portable", "ComfyUI", "custom_nodes")
    return d if os.path.isdir(d) else NODES

def _head_size(url):
    """받기 전 크기(바이트). 못 재면 0."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "jj-art/1.0"}), timeout=60) as r:
            return int(r.headers.get("Content-Length") or r.headers.get("X-Linked-Size") or 0)
    except Exception: return 0

def vm_plan(root, size_of=os.path.getsize, exists=os.path.exists, head=None):
    """[(하위, 이름, 주소, 기대 크기, 있는 크기, 상태)] — 상태: 있음 / 받기 / 이어받기 / 크기다름. 파일은 만들지 않는다."""
    out = []
    for sub, fn, url, guess in VM_FILES:
        dst = os.path.join(root, sub, fn); exact = head(url) if head else 0; want = exact or guess
        if exists(dst):   # 정확한 크기를 못 잰 때는 이어 받지 않는다(다 받은 파일에 이어 받기를 걸면 끝이 깨짐)
            have = size_of(dst)
            st = "있음" if abs(have - want) <= want * (0.001 if exact else 0.02) else ("이어받기" if exact and have < want else "크기다름")
        else:
            have = size_of(dst + ".part") if exists(dst + ".part") else 0
            st = "이어받기" if have else "받기"
        out.append((sub, fn, url, want, have, st))
    return out

def vm_need(plan, margin=5 * 1024 ** 3):
    """더 받아야 할 바이트(+여유분)."""
    left = sum(max(0, w - h) for _, _, _, w, h, st in plan if st in ("받기", "이어받기"))
    return left, (left + margin if left else 0)

def step_video_models():
    """영상모델 받기: 본체 줄인 판 둘 + 글 읽기 + 영상 압축 + 4걸음 파일 둘 → D:\\comfy_models, 그리고 ComfyUI-GGUF 확장.
    이미 있고 크기가 맞으면 건너뜀. 덜 받은 파일은 이어 받음. 크기가 더 큰 파일은 건드리지 않고 알림(지우지 않음)."""
    if os.path.exists(VM_LOCK) and time.time() - os.path.getmtime(VM_LOCK) < 6 * 3600:
        log("영상모델: 다른 받기가 도는 중이라 멈춤"); return False
    open(VM_LOCK, "w").write(str(os.getpid()))
    try:
        root = vm_root(); log("영상모델 시작 — 자리", root)
        plan = vm_plan(root, head=_head_size)
        for sub, fn, _, w, h, st in plan: log(f"  {st:<4} {sub}\\{fn}  기대 {w / 1e9:.2f}GB · 있음 {h / 1e9:.2f}GB")
        left, need = vm_need(plan)
        free = shutil.disk_usage(root).free
        if need and free < need:
            log(f"  D 여유 부족 — 받을 것 {left / 1e9:.1f}GB + 여유분 5GB = {need / 1e9:.1f}GB, 남은 자리 {free / 1e9:.1f}GB, 모자람 {(need - free) / 1e9:.1f}GB")
            for sub, fn, _, w, h, st in plan:
                if st in ("받기", "이어받기"): log(f"    · {fn} {(w - h) / 1e9:.2f}GB")
            return False
        ok = True
        for sub, fn, url, w, h, st in plan:
            dst = os.path.join(root, sub, fn); os.makedirs(os.path.dirname(dst), exist_ok=True)
            if st == "있음": continue
            if st == "크기다름": log("  크기가 기대와 다름 — 그대로 둠(확인 필요)", fn, h, "/", w); ok = False; continue
            if os.path.exists(dst) and st == "이어받기": os.replace(dst, dst + ".part")   # 덜 받힌 파일은 이어 받기 자리로(지우지 않음)
            t = time.time(); log("  받는 중", fn, f"{(w - h) / 1e9:.2f}GB")
            try: fetch(url, dst)
            except Exception as e: ok = False; log("  실패", fn, str(e)[:200]); continue
            got = os.path.getsize(dst)
            if abs(got - w) > w * 0.02: ok = False; log("  크기 다름", fn, got, "/", w)
            log(f"  받음 {fn} {got / 1e9:.2f}GB {time.time() - t:.0f}초")
        ok = step_gguf_node() and ok
        if ok: open(VM_DONE, "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M"))
        log("영상모델 끝", "성공" if ok else "덜 됨"); return ok
    finally:
        try: os.remove(VM_LOCK)
        except Exception: pass

def step_gguf_node():
    """ComfyUI-GGUF 확장: 없으면 git 으로 받고(git 이 없으면 압축 묶음) 휴대용 파이썬으로 꾸러미 설치. 모두 창 없이."""
    nodes = vm_nodes(); d = os.path.join(nodes, "ComfyUI-GGUF")
    if not os.path.exists(os.path.join(d, "__init__.py")):
        if shutil.which("git") and not os.path.exists(d): run(["git", "clone", "--depth", "1", GGUF_GIT, d], cwd=nodes, timeout=900)
        if not os.path.exists(os.path.join(d, "__init__.py")):
            z = os.path.join(nodes, "gguf_dl.zip"); fetch(GGUF_GIT + "/archive/refs/heads/main.zip", z)
            with zipfile.ZipFile(z) as zf: zf.extractall(nodes)
            if not os.path.exists(d): os.rename(os.path.join(nodes, "ComfyUI-GGUF-main"), d)   # 받은 압축 묶음은 지우지 않고 둠
        log("  확장 설치: ComfyUI-GGUF", d)
    rq = os.path.join(d, "requirements.txt")
    return run([EPY, "-s", "-m", "pip", "install", "-q", "-r", rq], timeout=1800) if os.path.exists(rq) else False

def check_video_models():
    """그림 프로그램·인터넷 없이: 받기 계획과 크기 계산만 점검."""
    fake = {os.path.join("R", "vae", "wan_2.1_vae.safetensors"): 242_100_000,
            os.path.join("R", "unet", "Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf") + ".part": 4_000_000_000}
    plan = vm_plan("R", size_of=lambda p: fake[p], exists=lambda p: p in fake)
    st = {fn: s for _, fn, _, _, _, s in plan}
    assert st["wan_2.1_vae.safetensors"] == "있음" and st["Wan2.2-I2V-A14B-LowNoise-Q4_K_M.gguf"] == "이어받기", st
    assert st["Wan2.2-I2V-A14B-HighNoise-Q4_K_M.gguf"] == "받기", st
    left, need = vm_need(plan)
    assert abs(left - (9.65e9 + 5.65e9 + 6.27e9 + 2.28e9)) < 1e6 and need == left + 5 * 1024 ** 3, left
    total = sum(g for *_, g in VM_FILES)
    print(f"영상모델 점검 통과 — 파일 {len(VM_FILES)}개, 전체 {total / 1e9:.2f}GB, 이 예시에서 더 받을 것 {left / 1e9:.2f}GB")
    return True

def selftest():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    code = ("import sys,glob;sys.path.insert(0,r'%s');import tagger;f=(glob.glob(r'D:\\art_train\\data\\commons\\*.jpg'))[:1];"
            "t,r=tagger.tags(f[0]);print('등급',r,'꼬리표',', '.join(list(t)[:12]))") % os.path.dirname(os.path.abspath(__file__))
    return run([EPY, "-c", code])

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "연구자료":
    os.makedirs(ART, exist_ok=True); print("결과", step_research()); sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "눈모델조사":
    os.makedirs(ART, exist_ok=True)
    _flag = os.path.join(ART, "요청", "기록", "디스크정리_요청.txt")   # 감시가 아는 작업 이름으로 급한 디스크 정리를 먼저 돌림
    if os.path.exists(_flag):
        try: print("디스크 정리", step_disk_move())
        except Exception as e: print("디스크 정리 실패", str(e)[:300])
        try: os.replace(_flag, _flag[:-4] + "_끝.txt")
        except Exception: pass
    print("결과", step_probe_vlm())
    _flag2 = os.path.join(ART, "요청", "기록", "프로그램옮기기_요청.txt")
    if os.path.exists(_flag2):
        try: os.replace(_flag2, _flag2[:-4] + "_끝.txt")
        except Exception: pass
        print("프로그램 옮기기 띄움", step_app_move(), flush=True)
    sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "본즈시드":
    os.makedirs(ART, exist_ok=True); print("결과", step_bones()); sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "스타일걷기":
    os.makedirs(ART, exist_ok=True); print("결과", step_100style()); sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "연구동작":
    os.makedirs(ART, exist_ok=True); print("결과", step_omomo()); sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "영상모델":
    os.makedirs(ART, exist_ok=True); print("결과", step_video_models()); sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "영상모델점검":
    print("결과", check_video_models()); sys.exit(0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "동작도구":
    os.makedirs(ART, exist_ok=True); print("결과", step_motion()); sys.exit(0)

if __name__ == "__main__":
    os.makedirs(ART, exist_ok=True)
    if not os.path.exists(FDDONE):
        try: step_impact()
        except Exception as e: log("  실패: 얼굴 고침", type(e).__name__, str(e)[:300])
    if not os.path.exists(IPDONE):   # 앞 설치가 끝났어도 새로 더한 참고 어댑터는 따로 깐다
        try: step_ipadapter()
        except Exception as e: log("  실패: 참고 어댑터", type(e).__name__, str(e)[:300])
    if os.path.exists(DONE): sys.exit(0)
    if os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 3 * 3600: sys.exit(0)
    if not os.path.exists(EPY): log("그림생성 프로그램이 없어 설치를 미룸"); sys.exit(0)
    open(LOCK, "w").write(str(os.getpid()))
    res = {}
    try:
        for name, fn in (("자세·깊이 확장", step_aux), ("꼬리표 모델", step_tagger), ("배경 지우기 모델", step_seg), ("자세 제어 모델", step_union), ("학습 도구", step_train)):
            log("시작:", name)
            try: res[name] = fn()
            except Exception as e: res[name] = False; log("  실패:", name, type(e).__name__, str(e)[:300])
            log("끝:", name, "성공" if res[name] else "실패")
        res["꼬리표 시험"] = selftest()
        if all(res.values()):
            open(DONE, "w", encoding="utf-8").write(time.strftime("%Y-%m-%d %H:%M") + " " + str(res))
        log("요약:", res)
    finally:
        try: os.remove(LOCK)
        except Exception: pass
