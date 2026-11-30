# -*- coding: utf-8 -*-
"""
캐글 공책(스크립트형 커널) 안에서 도는 「캐글 그림 일꾼」 — draw_prepare.py 캐글 이 EXPECT_RUN·DEADLINE_SEC 을 채워 올린다.

엔진: 그림 프로그램(ComfyUI)을 공책 안에서 창 없이 띄우고, 대표 컴퓨터와 같은 painter.py 로 같은 작업도(json)를 만들어 넣는다.
      → 같은 주문·같은 씨앗이면 대표 컴퓨터와 구도·색이 같은 그림(정밀도 차이로 픽셀 단위 미세 차이만).
흐름: 카드 확인 → 붙은 데이터셋에서 이번 실행 판 찾기(run.json 이름 대조) → 코드·묶음 풀기
     → 그림 프로그램 설치(대표 컴퓨터 판에 맞춤) → 모델 받기(공개 주소)·우리 학습 파일 복사 → 공개 학습 파일 미리 받기
     → 카드마다 일꾼 하나(그림 프로그램 하나, 포트 8188+카드번호)에 일을 번갈아 나눠 동시에 그림
     → 결과 그림·기록을 /kaggle/working/out 에(result.zip · 결과.json · 못그림.txt · kernel_log.txt)
스스로 끝내기: 시작부터 DEADLINE_SEC - 10분이 되기 전에 새 장을 시작하지 않음. 못 그린 장은 못그림.txt(다음 실행이 이어 그림).
저장: 그림 프로그램·모델(약 10~14GB)은 /kaggle/tmp(남지 않음), 결과만 /kaggle/working/out(20GB 한도 안).

점검(그래픽 카드 없이): JJ_KAGGLE_ROOT=<가짜 루트> JJ_DRY=1 python3 draw_main.py  → 설치·모델 받기를 건너뛰고 가짜 그림 프로그램으로 흐름만.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path

EXPECT_RUN = "__RUN_NAME__"
DEADLINE_SEC = 10800
T0 = time.time()
ROOT = Path(os.environ.get("JJ_KAGGLE_ROOT", "/kaggle"))
WORK = ROOT / "working"
OUT = WORK / "out"
TMP = ROOT / "tmp"
CODE = TMP / "code"
ART = TMP / "art"
CUI = TMP / "ComfyUI"
MARGIN = 600
DRY = os.environ.get("JJ_DRY") == "1"
COMFY_GIT = "https://github.com/Comfy-Org/ComfyUI"
MODELS = {   # 그림 프로그램 models 아래 경로: 공개 주소 (이름은 대표 컴퓨터 comfy.py 상수와 같게)
    "checkpoints/animagine-xl-4.0.safetensors": "https://huggingface.co/cagliostrolab/animagine-xl-4.0/resolve/main/animagine-xl-4.0.safetensors",
    "controlnet/union_sdxl.safetensors": "https://huggingface.co/xinsir/controlnet-union-sdxl-1.0/resolve/main/diffusion_pytorch_model_promax.safetensors",
}
PERSON_MODELS = {
    "clip_vision/CLIP-ViT-H-14-laion2B-s32B-b79K.safetensors": "https://huggingface.co/h94/IP-Adapter/resolve/main/models/image_encoder/model.safetensors",
    "ipadapter/ip-adapter-plus_sdxl_vit-h.safetensors": "https://huggingface.co/h94/IP-Adapter/resolve/main/sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors",
    "ipadapter/ip-adapter-plus-face_sdxl_vit-h.safetensors": "https://huggingface.co/h94/IP-Adapter/resolve/main/sdxl_models/ip-adapter-plus-face_sdxl_vit-h.safetensors",
    "ultralytics/bbox/face_yolov8m.pt": "https://huggingface.co/Bingsu/adetailer/resolve/main/face_yolov8m.pt",
}
NODES_PERSON = (("https://github.com/cubiq/ComfyUI_IPAdapter_plus", "ComfyUI_IPAdapter_plus"),
                ("https://github.com/ltdrdata/ComfyUI-Impact-Pack", "ComfyUI-Impact-Pack"),
                ("https://github.com/ltdrdata/ComfyUI-Impact-Subpack", "ComfyUI-Impact-Subpack"))
NODES_LINE = (("https://github.com/Fannovel16/comfyui_controlnet_aux", "comfyui_controlnet_aux"),)
CHECK_LIC = {"open_cel_shaded.safetensors": "공개:셀채색(허가대장 13 확인 필요)", "open_90s_retro.safetensors": "공개:90년대레트로(허가대장 14 확인 필요)"}
_LOCK = threading.Lock()


def log(msg, who="본"):
    line = f"[{time.strftime('%H:%M:%S')}][{who}] {msg}"
    print(line, flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with _LOCK, open(OUT / "kernel_log.txt", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def sh(cmd, cwd=None, check=True, timeout=3600):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout)
    if r.returncode != 0:
        log(f"명령 실패({r.returncode}): {' '.join(map(str, cmd))[:200]}\n{(r.stdout + r.stderr)[-1500:]}")
        if check:
            raise RuntimeError("명령 실패: " + str(cmd[:4]))
    return r


# ───────────────────────── 준비 ─────────────────────────
def gpus():
    if DRY:
        return ["가짜 카드 0", "가짜 카드 1"]
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True, timeout=60)
        return [x.strip() for x in q.stdout.splitlines() if x.strip()]
    except Exception:
        return []


def find_run():
    for rj in sorted((ROOT / "input").rglob("run.json")):
        try:
            d = json.loads(rj.read_text(encoding="utf-8"))
        except Exception:
            continue
        if d.get("name") == EXPECT_RUN:
            return rj.parent, d
        log(f"다른 실행의 자료 판: {d.get('name')} ({rj})")
    return None, None


def unpack(src):
    shutil.rmtree(ART, ignore_errors=True)
    ART.mkdir(parents=True)
    z = src / "bundle.zip"
    if z.is_file():
        with zipfile.ZipFile(z) as zf:
            for info in zf.infolist():
                m = info.filename.replace("\\", "/")
                parts = Path(m).parts
                if m.endswith("/") or m.startswith("/") or ".." in parts:
                    continue
                dst = (ART / m[4:]) if m.startswith("art/") else (ART / m)
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(zf.read(info))
    elif (src / "bundle").is_dir():                  # 캐글이 압축을 미리 풀어 둔 경우
        b = src / "bundle"
        shutil.copytree(b / "art", ART, dirs_exist_ok=True) if (b / "art").is_dir() else None
        shutil.copy2(b / "작업.json", ART / "작업.json")
    else:
        raise SystemExit("bundle.zip 없음")
    (ART / "학습").mkdir(exist_ok=True)
    (ART / "임시").mkdir(exist_ok=True)
    CODE.mkdir(parents=True, exist_ok=True)
    for p in src.glob("*.py"):
        shutil.copy2(p, CODE / p.name)
    return json.loads((ART / "작업.json").read_text(encoding="utf-8"))


def needs(job):
    s = json.dumps(job, ensure_ascii=False)
    person = any(o.get("인물") for o in job.get("주문") or [])
    line = job.get("종류") == "덧칠" and bool((job.get("덧칠") or {}).get("선잡기"))
    return person, line


def install_comfy(ver, person, line):
    t = time.time()
    if not (CUI / "main.py").exists():
        sh(["git", "clone", "-q", COMFY_GIT, str(CUI)], timeout=900)
    used = "기본 가지 최신"
    if ver:
        r = sh(["git", "-C", str(CUI), "checkout", "-q", f"v{ver}"], check=False)
        used = f"v{ver}(대표 컴퓨터와 같은 판)" if r.returncode == 0 else f"v{ver} 없음 → 기본 가지 최신"
    commit = sh(["git", "-C", str(CUI), "rev-parse", "--short", "HEAD"]).stdout.strip()
    import importlib.metadata as md
    pins = []
    for pkg in ("torch", "torchvision", "torchaudio"):
        try:
            pins.append(f"{pkg}=={md.version(pkg)}")
        except md.PackageNotFoundError:
            pass
    cons = TMP / "constraints.txt"
    cons.write_text("\n".join(pins) + "\n", encoding="utf-8")
    sh([sys.executable, "-m", "pip", "install", "-q", "-c", str(cons), "-r", "requirements.txt"], cwd=CUI, timeout=1800)
    extra = list(NODES_PERSON if person else ()) + list(NODES_LINE if line else ())
    for url, name in extra:
        d = CUI / "custom_nodes" / name
        if not d.exists():
            sh(["git", "clone", "-q", "--depth", "1", url, str(d)], timeout=600)
        if (d / "requirements.txt").exists():
            sh([sys.executable, "-m", "pip", "install", "-q", "-c", str(cons), "-r", "requirements.txt"], cwd=d, check=False, timeout=1800)
    if (CODE / "jj_ref_node.py").exists():
        shutil.copy2(CODE / "jj_ref_node.py", CUI / "custom_nodes" / "jj_ref_node.py")
    log(f"그림 프로그램 설치 {time.time() - t:.0f}초 · {used} · 커밋 {commit} · 묶은 판 {', '.join(pins)} · 확장 {[n for _, n in extra] or '없음'}")
    return {"판": used, "커밋": commit, "torch": pins}


def fetch(url, dst):
    if dst.exists() and dst.stat().st_size > 1000:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    part = dst.with_suffix(dst.suffix + ".part")
    sh(["curl", "-sSfL", "--retry", "4", "-o", str(part), url], timeout=3600)
    part.replace(dst)


def get_models(person, fp):
    t = time.time()
    M = CUI / "models"
    want = dict(MODELS, **(PERSON_MODELS if person else {}))
    th = [threading.Thread(target=fetch, args=(u, M / rel)) for rel, u in want.items()]
    [x.start() for x in th]
    [x.join() for x in th]
    check = {}
    for rel in want:
        p = M / rel
        if not p.exists():
            raise RuntimeError("모델 받기 실패: " + rel)
        if fp.get(p.name):        # 대표 컴퓨터 지문이 있으면 같은 파일인지 대조
            import hashlib
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for b in iter(lambda: f.read(8 << 20), b""):
                    h.update(b)
            check[p.name] = "같음" if h.hexdigest() == fp[p.name] else "다름(대표 컴퓨터 파일과 다름 — 그림이 달라질 수 있음)"
    gb = sum((M / r).stat().st_size for r in want) / 2**30
    log(f"모델 받기 {time.time() - t:.0f}초 · {len(want)}개 {gb:.1f}GB · 지문 대조 {check or '지문 없음(대조 안 함)'}")
    return check


def own_loras(job, run):
    """붙은 비공개 학습 파일 데이터셋에서 우리 학습 파일을 그림 프로그램 loras 로. (있음, 없음, 지문)"""
    d = CUI / "models" / "loras"
    d.mkdir(parents=True, exist_ok=True)
    found, fp = {}, {}
    for p in (ROOT / "input").rglob("*.safetensors"):
        found.setdefault(p.name, p)
    for p in (ROOT / "input").rglob("지문.json"):
        try:
            fp = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    have, miss = [], []
    want = job.get("우리학습파일") or []
    if any(n not in found for n in want) and fp.get("우리"):    # 캐글이 한글 파일 이름을 바꿔 올렸을 때: 지문(sha256)으로 짝 찾기
        import hashlib
        by_hash = {}
        for p in set(found.values()):
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for b in iter(lambda: f.read(8 << 20), b""):
                    h.update(b)
            by_hash[h.hexdigest()] = p
        for n in want:
            if n not in found and fp["우리"].get(n) in by_hash:
                found[n] = by_hash[fp["우리"][n]]
    for n in want:
        if n in found:
            if not (d / n).exists():
                shutil.copy2(found[n], d / n)
            have.append(n)
        else:
            miss.append(n)
    log(f"우리 학습 파일: 있음 {have or '없음'} · 캐글에 없음 {miss or '없음'}")
    return have, miss, fp


# ───────────────────────── 일꾼(카드 하나) ─────────────────────────
def comfy_flags():
    try:
        h = subprocess.run([sys.executable, "main.py", "--help"], cwd=CUI, capture_output=True, text=True, timeout=300).stdout
    except Exception:
        h = ""
    return h


def start_comfy(k, wdir):
    port = 8188 + k
    for sub in ("input", "output", "temp", "user"):
        (wdir / sub).mkdir(parents=True, exist_ok=True)
    if not (wdir / "models").exists():
        os.symlink(CUI / "models", wdir / "models")
    hp = (TMP / "comfy_help.txt").read_text(encoding="utf-8") if (TMP / "comfy_help.txt").exists() else ""
    cmd = [sys.executable, "main.py", "--listen", "127.0.0.1", "--port", str(port), "--disable-auto-launch",
           "--input-directory", str(wdir / "input"), "--output-directory", str(wdir / "output")]
    for flag, val in (("--temp-directory", str(wdir / "temp")), ("--user-directory", str(wdir / "user")), ("--preview-method", "none")):
        if flag in hp:
            cmd += [flag, val]
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(k))
    lg = open(wdir / "자동실행_기록.txt", "a", encoding="utf-8")
    return subprocess.Popen(cmd, cwd=CUI, stdout=lg, stderr=lg, env=env), f"http://127.0.0.1:{port}"


def setup_modules(k, wdir, url, mode, adopted, miss_log):
    """painter·comfy 를 이 공책의 경로로 맞춘다(작업도 만드는 코드는 대표 컴퓨터와 같은 것을 그대로)."""
    sys.path.insert(0, str(CODE))
    import comfy
    import painter
    comfy.COMFY = str(wdir)          # models(연결) · input · output 이 이 일꾼 자리
    comfy.APP = str(wdir)
    comfy.URL = url
    painter.ART = str(ART)
    orig = painter.lora_name

    def lora_name(p=""):
        p = p or adopted
        if not p:
            return None
        if p.startswith("공개:"):
            if mode == "모두끔":
                miss_log.add(p + "(모두끔)")
                return None
            return orig(p)
        if p.startswith("연구:"):
            return None
        base = p.replace("\\", "/").rsplit("/", 1)[-1]
        if mode in ("우리것끔", "모두끔"):
            miss_log.add(base + "(끔)")
            return None
        if (Path(comfy.COMFY) / "models" / "loras" / base).exists():
            return base
        miss_log.add(base)
        return None
    painter.lora_name = lora_name
    if DRY:
        fake_comfy(comfy, wdir)
    return comfy, painter


def fake_comfy(comfy, wdir):
    """점검용 가짜 그림 프로그램: 작업도를 받아 회색 그림을 저장."""
    from PIL import Image
    comfy.has_node = lambda c: c in ("SetUnionControlNetType",)
    state = {"n": 0}

    def run(wf, timeout=0):
        s = next(n for n in wf.values() if n["class_type"] == "KSampler")
        lat = wf[s["inputs"]["latent_image"][0]]
        w, h = lat["inputs"].get("width", 512), lat["inputs"].get("height", 512)
        state["n"] += 1
        fn = f"fake_{state['n']:05d}.png"
        (wdir / "output").mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (w, h), (128 + state["n"] % 40, 128, 128)).save(wdir / "output" / fn)
        (wdir / "작업도_마지막.json").write_text(json.dumps(wf, ensure_ascii=False), encoding="utf-8")
        time.sleep(0.2)
        return {"7": {"images": [{"filename": fn, "subfolder": "", "type": "output"}]}}
    comfy.run = run


def draw_order(o, stage, R, comfy, painter, default_lora, dst, rn, miss_log):
    """painter.paint 의 한 장 그리기와 같은 순서(자세 자동 → 배경 벽·바닥 → 학습 파일 → 작업도 → 그리기 → 검사·다시 그림 → 기록)."""
    before = set(miss_log)
    o = painter.auto_pose(o)
    if o.get("종류") == "배경" or (not o.get("인물") and o.get("깊이")):
        o = painter.bg_prep(o, out_dir=str(ART / "임시" / "윤곽경계"))
    v = o.get("학습파일")
    fk = [it if isinstance(it, str) else it[0] for it in v] if isinstance(v, list) else []
    o = dict(o, _표정학습=[k[3:] for k in fk if k.startswith("공개:") and k[3:] in painter.FACE_KEYS])
    if "연구:" in json.dumps(o.get("학습파일") or "", ensure_ascii=False):
        raise RuntimeError("연구용 학습 파일은 캐글에서 쓰지 않음")
    use = painter.lora_list(o, default_lora, R)
    fn = {painter.OPEN[k][1] for k in painter.FACE_KEYS}
    o = dict(o, _얼굴학습=[x for x in use if x[0] in fn] if comfy.has_node("FaceDetailer") else [])
    if o["_얼굴학습"]:
        use = [x for x in use if x[0] not in fn]
    wf, pos, neg = painter.workflow(o, stage, R, use)
    t = time.time(); ratio = None; tries = 0; cm = None; wfd = None; wtries = 0; imgs = None
    while True:
        res = comfy.run(wf)
        imgs = [x for n in res.values() for x in (n.get("images") or [])]
        if not imgs:
            raise RuntimeError("결과 없음")
        shutil.move(comfy.out_path(imgs[0]), dst)
        for pid in (o.get("인물") or [])[:1]:
            sw = os.path.join(painter.ART, "규격서", "인물", pid + "_색견본.png")
            if os.path.exists(sw) and o.get("색맞춤", True):
                try:
                    painter.color_match(dst, sw); cm = True
                except Exception:
                    cm = False
        ratio = painter.head_check(o, dst)
        wfd = painter.bg_floor_check(o, dst)
        if wfd is not None and wfd < painter.BG_WF_MIN and wtries < int(o.get("벽바닥다시", 1)):
            wtries += 1
            wf["5"]["inputs"]["seed"] += 1000 * (wtries + 5); os.remove(dst); continue
        if ratio is None or abs(ratio - 1) <= 0.15 or tries >= 2:
            break
        tries += 1
        for k in ("5", "42"):
            if k in wf and "seed" in wf[k]["inputs"]:
                wf[k]["inputs"]["seed"] += 1000 * tries
    sec = round(time.time() - t, 1)
    rec = {"주문": o, "단계": stage, "지시어": pos, "빼는말": neg, "학습파일": use, "걸린초": sec,
           "얼굴고침": "42" in wf, "참고": [wf[k]["inputs"]["weight"] for k in wf if wf[k]["class_type"] == "IPAdapterAdvanced"],
           "자세뼈대": (o.get("자세") if "13" in wf else None), "마네킹": "16" in wf, "참고토큰": (wf["73"]["inputs"]["where"] if "73" in wf else None),
           "배경조건": [k for k, n in (("깊이", "82"), ("윤곽", "86")) if n in wf],
           "재질근거": o.get("_재질근거"), "벽바닥경계": o.get("_경계"), "벽바닥색차": (round(wfd, 1) if wfd is not None else None), "벽바닥다시": wtries,
           "색맞춤": cm, "얼굴크기_기준대비": (round(ratio, 3) if ratio else None), "다시그림": tries,
           "그린곳": "캐글 T4", "실행": EXPECT_RUN, "빠진학습파일": sorted(set(miss_log) - before),
           "허가확인필요": [CHECK_LIC[n] for n, _ in use if n in CHECK_LIC]}
    Path(dst[:-4] + ".json").write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return sec, rec


def retouch_one(item, order, R, S, comfy, painter, lora, dst):
    import qwen_edit as Q
    src, s = item
    pos0, neg = Q.rt_prompts(order, R)
    sp = str(ART / src)
    wf, pos = Q.wf_retouch(comfy.to_input(sp), pos0 + Q.rt_extra(order, sp), neg, lora, s, order.get("씨앗") or Q.RT_SEED, S, R, order.get("선잡기"))
    t = time.time()
    res = comfy.run(wf, timeout=1800)
    imgs = [x for nn in res.values() for x in (nn.get("images") or [])]
    if not imgs:
        raise RuntimeError("결과 없음")
    shutil.move(comfy.out_path(imgs[0]), dst)
    sec = round(time.time() - t, 1)
    Path(dst[:-4] + ".json").write_text(json.dumps({
        "방식": "덧칠", "입력": src, "세기": s, "지시어": pos, "빼는말": neg, "체크포인트": comfy.CKPT, "학습파일": lora,
        "표본기": R.get("표본기", "euler_ancestral"), "일정": R.get("일정", "normal"), "걸음": S["steps"], "안내": S["cfg"],
        "씨앗": int(order.get("씨앗") or Q.RT_SEED), "걸린초": sec, "그린곳": "캐글 T4", "실행": EXPECT_RUN,
        "허가확인필요": [CHECK_LIC[n] for n, _ in lora if n in CHECK_LIC]}, ensure_ascii=False, indent=1), encoding="utf-8")
    return sec


def worker(k):
    who = f"카드{k}"
    share = json.loads((TMP / f"몫_{k}.json").read_text(encoding="utf-8"))
    job = json.loads((ART / "작업.json").read_text(encoding="utf-8"))
    stop = float(share["stop"])
    wdir = TMP / f"w{k}"
    recf = OUT / f"기록_{k}.jsonl"
    miss = set()
    proc = None
    if not DRY:
        proc, url = start_comfy(k, wdir)
    else:
        url = f"http://127.0.0.1:{8188 + k}"
        (wdir / "output").mkdir(parents=True, exist_ok=True); (wdir / "input").mkdir(parents=True, exist_ok=True)
        if not (wdir / "models").exists():
            (CUI / "models" / "loras").mkdir(parents=True, exist_ok=True)
            os.symlink(CUI / "models", wdir / "models")
    comfy, painter = setup_modules(k, wdir, url, share["mode"], job.get("채택") or "", miss)
    if not DRY:
        t = time.time()
        while time.time() - t < 600 and not comfy.alive():
            if proc.poll() is not None:
                log("그림 프로그램이 꺼짐 — 기록 끝:\n" + comfy.log_tail(40), who); return
            time.sleep(3)
        if not comfy.alive():
            log("그림 프로그램이 10분 안에 켜지지 않음", who); return
        log(f"그림 프로그램 켜짐 {time.time() - t:.0f}초 ({url})", who)
    R = json.loads((ART / "규격서" / "지시어.json").read_text(encoding="utf-8")) if (ART / "규격서" / "지시어.json").exists() else {}
    stage = job.get("단계", "완성")
    outdir = OUT / "완성" / job["결과자리"]
    outdir.mkdir(parents=True, exist_ok=True)
    times = []
    items = share["items"]
    if job["종류"] == "덧칠":
        import qwen_edit as Q
        order = job["덧칠"]
        S = (R.get("단계") or {}).get(order.get("단계") or stage) or {"steps": 28, "cfg": 5.0}
        lora = Q.rt_loras(order, R)
    else:
        default_lora = painter.lora_name()
    for i, it in enumerate(items):
        avg = (sum(times) / len(times)) if times else 150
        if time.time() + max(avg * 1.5, 60) > stop:
            rest = [x["id"] if isinstance(x, dict) else x[2] for x in items[i:]]
            with open(OUT / f"못그림_{k}.txt", "w", encoding="utf-8") as f:
                f.write("\n".join(rest) + "\n")
            log(f"시간 한도 — {len(rest)}장 남기고 멈춤", who)
            break
        iid = it["id"] if isinstance(it, dict) else it[2]
        try:
            if job["종류"] == "덧칠":
                dst = str(outdir / (iid + ".png"))
                sec = retouch_one((it[0], it[1]), order, R, S, comfy, painter, lora, dst)
                rec = {}
            else:
                dst = str(outdir / (iid + ".png"))
                sec, rec = draw_order(dict(it), stage, R, comfy, painter, default_lora, dst, job["회차"], miss)
            times.append(sec)
            line = {"id": iid, "카드": k, "걸린초": sec, "실행초": dict(comfy.LAST).get("실행초") if hasattr(comfy, "LAST") else None,
                    "다시그림": rec.get("다시그림"), "벽바닥다시": rec.get("벽바닥다시"), "빠진학습파일": rec.get("빠진학습파일")}
            log(f"{i + 1}/{len(items)} {iid} {sec:.0f}초", who)
        except Exception as e:
            line = {"id": iid, "카드": k, "실패": str(e)[:400]}
            log(f"실패 {iid}: {str(e)[:300]}", who)
            if not DRY and not comfy.alive():
                log("그림 프로그램 기록 끝:\n" + comfy.log_tail(30), who)
                break
        with open(recf, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    with open(OUT / f"빠진학습파일_{k}.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(miss)) + "\n")
    if proc:
        proc.terminate()


# ───────────────────────── 본(나누기·살피기·정리) ─────────────────────────
def result(state, **kw):
    d = {"run": EXPECT_RUN, "state": state, "minutes": round((time.time() - T0) / 60, 1)}
    d.update(kw)
    (OUT / "결과.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "result.json").write_text(json.dumps({"state": state}, ensure_ascii=False), encoding="utf-8")   # 자동 작업이 상태만 읽음
    log("결과: " + json.dumps({k: v for k, v in d.items() if k not in ("장",)}, ensure_ascii=False)[:1500])


def mem_watch(n, peak, stop_ev):
    while not stop_ev.is_set():
        try:
            q = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=30).stdout
            for ln in q.splitlines():
                i, m = [x.strip() for x in ln.split(",")]
                peak[int(i)] = max(peak.get(int(i), 0), int(m))
        except Exception:
            pass
        stop_ev.wait(10)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    marks = {}
    log(f"시작: {EXPECT_RUN} · 스스로 끝내기 {DEADLINE_SEC // 60}분{' · 점검(가짜)' if DRY else ''}")
    names = gpus()
    if not names:
        (OUT / "GPU_NONE.txt").write_text("그래픽 카드 없음 — 휴대폰 인증 필요 가능성\n", encoding="utf-8")
        result("그래픽카드없음"); sys.exit(3)
    log("그래픽 카드: " + ", ".join(names))
    src, run = find_run()
    if src is None:
        result("자료판불일치"); sys.exit(5)
    job = unpack(src)
    person, line = needs(job)
    os.environ["HF_HOME"] = str(TMP / "hf")
    os.environ["PYTHONUTF8"] = "1"
    marks["풀기"] = round(time.time() - T0)
    info, check, have, miss = {}, {}, [], []
    if not DRY:
        free = shutil.disk_usage(TMP).free / 2**30
        log(f"임시 자리 남은 공간 {free:.0f}GB")
        if free < 25:
            result("공간부족", free_gb=round(free, 1)); sys.exit(4)
        info = install_comfy(job.get("comfy판"), person, line)
        (TMP / "comfy_help.txt").write_text(comfy_flags(), encoding="utf-8")
        marks["설치"] = round(time.time() - T0)
    else:
        (CUI / "models" / "controlnet").mkdir(parents=True, exist_ok=True)
        (CUI / "models" / "controlnet" / "union_sdxl.safetensors").write_bytes(b"0")   # 가짜: 조건 연결까지 점검
    have, miss, fp = own_loras(job, run)
    if not DRY:
        check = get_models(person, fp.get("공개") or {})
        marks["모델"] = round(time.time() - T0)
    mode = run.get("학습파일모드") or "그대로"
    # 공개 학습 파일은 일꾼이 동시에 받다 겹치지 않게 여기서 미리 받음
    sys.path.insert(0, str(CODE))
    import comfy as _c
    import painter as _p
    _c.COMFY = str(CUI); _p.ART = str(ART)
    keys = set()
    for o in (job.get("주문") or []) + ([job["덧칠"]] if job.get("덧칠") else []):
        for it in (o.get("학습파일") if isinstance(o.get("학습파일"), list) else [o.get("학습파일")]):
            n = it if isinstance(it, str) else (it[0] if it else "")
            if n and str(n).startswith("공개:"):
                keys.add(n[3:])
    R = json.loads((ART / "규격서" / "지시어.json").read_text(encoding="utf-8")) if (ART / "규격서" / "지시어.json").exists() else {}
    for o in job.get("주문") or []:
        if "학습파일" in o:
            continue
        for it in R.get("기본학습파일_인물" if o.get("인물") else "기본학습파일_사물") or []:
            n = it if isinstance(it, str) else it[0]
            if str(n).startswith("공개:"):
                keys.add(n[3:])
    if mode != "모두끔" and not DRY:
        for key in sorted(keys):
            if key in _p.OPEN:
                try:
                    _p._fetch_open(key, str(CUI / "models" / "loras"))
                except Exception as e:
                    log(f"공개 학습 파일 받기 실패 {key}: {str(e)[:200]}")
    log(f"공개 학습 파일 {sorted(keys) or '없음'} · 학습 파일 방식 {mode}")
    # 일 나누기: 번갈아(장마다 시간이 비슷하게 섞이도록)
    if job["종류"] == "덧칠":
        o = job["덧칠"]
        items = [(g, float(s), f"{Path(g).stem}_세기{int(round(float(s) * 100)):02d}") for g in o["그림"] for s in o.get("세기") or [0.45]]
    else:
        items = job["주문"]
    n = max(1, min(len(names), 2, len(items)))
    stop = T0 + DEADLINE_SEC - MARGIN
    for k in range(n):
        (TMP / f"몫_{k}.json").write_text(json.dumps({"items": items[k::n], "stop": stop, "mode": mode}, ensure_ascii=False), encoding="utf-8")
    peak, ev = {}, threading.Event()
    if not DRY:
        threading.Thread(target=mem_watch, args=(n, peak, ev), daemon=True).start()
    procs = []
    for k in range(n):
        procs.append(subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "일꾼", str(k)], env=dict(os.environ)))
        if k + 1 < n and not DRY:
            time.sleep(45)       # 두 그림 프로그램이 바탕 모델(6.9GB)을 같은 때 일반 메모리에 올리지 않게
    marks["그리기시작"] = round(time.time() - T0)
    for p in procs:
        p.wait()
    ev.set()
    # 모으기
    recs = []
    for f in sorted(OUT.glob("기록_*.jsonl")):
        recs += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
    done = {r["id"] for r in recs if "실패" not in r}
    fails = [r for r in recs if "실패" in r]
    all_ids = [x["id"] if isinstance(x, dict) else x[2] for x in items]
    left = [i for i in all_ids if i not in done and i not in {r["id"] for r in fails}]
    (OUT / "못그림.txt").write_text("\n".join(left) + ("\n" if left else ""), encoding="utf-8")
    missing = set()
    for f in OUT.glob("빠진학습파일_*.txt"):
        missing |= {x for x in f.read_text(encoding="utf-8").splitlines() if x}
    secs = [r["걸린초"] for r in recs if "걸린초" in r]
    per = {}
    for r in recs:
        if "걸린초" in r:
            per.setdefault(r["카드"], []).append(r["걸린초"])
    z = OUT / "result.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:
        for p in sorted((OUT / "완성").rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(OUT / "완성").as_posix())
    shutil.rmtree(OUT / "완성", ignore_errors=True)
    for p in WORK.iterdir():
        if p != OUT:
            shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
    draw_min = (time.time() - T0 - marks["그리기시작"]) / 60
    state = "끝" if not left and not fails else ("시간한도로끊김" if left else "일부실패")
    result(state, 회차=job["회차"], 단계=job.get("단계"), 종류=job["종류"], 결과자리=job["결과자리"], 카드=names[:n],
           주문장수=len(items), 그린장수=len(done), 실패=fails, 못그림=left,
           장당초_평균=round(sum(secs) / len(secs), 1) if secs else None,
           카드별=[{"카드": k, "장수": len(v), "평균초": round(sum(v) / len(v), 1), "최대메모리MB": peak.get(k)} for k, v in sorted(per.items())],
           시간당장수=round(len(done) / draw_min * 60, 1) if draw_min > 0 and done else None,
           고정시간초=marks, 그림프로그램=info, 지문대조=check, 우리학습파일_있음=have, 우리학습파일_없음=miss,
           빠진학습파일=sorted(missing), 학습파일모드=mode, 집으로=job.get("집으로"),
           허가확인필요=sorted({v for k, v in CHECK_LIC.items() if (CUI / "models" / "loras" / k).exists()}),
           결과MB=round(z.stat().st_size / 2**20))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "일꾼":
        worker(int(sys.argv[2]))
    else:
        main()
