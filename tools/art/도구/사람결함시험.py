# -*- coding: utf-8 -*-
r"""사람 결함 검출 시험(물방울 검출 HADM, 공개 연구 코드) — 그림결함검사 항목으로 연결하기 「전에」 우리 그림에서 짚는 자리·오탐을 잰다(2026-12-01 기술 감독).

대표 지시: 결함 그림 3장(03-4 k03d · 03-5 k03e · 03-6 k03f) + 좋은 그림 1장(03-1 k03a) 으로 짚는 자리와 오탐을 그림·표로 만든다.
쓸 만할 때만 그림결함검사 항목으로 잇는다(기본 꺼짐, 합격선으로 켬). 지금은 연결하지 않는다 — 이 도구는 시험만.

무엇을 하나
  두 모델: 지역(얼굴·몸통·팔·다리·손·발 6갈래 「어긋남」 상자) · 전체(6부위 「없음」·「더 있음」 12갈래 상자). 입력은 jpg, 1024 로 맞춤.
  우리 결함과의 대응: 비틀린 팔 → 지역 「팔」·「손」 · 세 번째 형체 → 전체 「~ 더 있음」 · 메운 흔적(배경) → 사람만 보므로 대상 아님(표에 그대로 적음).
장치(3060 은 그림 줄이 쉴 때만, 1050 에는 올리지 않음)
  자동: 본 줄이 쉼(요청\진행중.json 없음 + 요청\ 에 기다리는 요청 없음)이 30초 간격 두 번 맞고, 그림 프로그램 메모리를 내린(/free) 뒤
        3060 남은 기억이 6GB 이상이면 3060(자식 프로세스에 3060 고유번호만 보이게). 아니면 CPU(계산 줄 2, 유휴 우선순위, xformers 끔).
  도는 동안 본 줄에 요청이 생기면 자식을 바로 끊고(방해 금지) CPU 로 이어 돎 — 기록에 남김.
설치(창 없이, 대표 컴퓨터 D 드라이브 <작업폴더>\도구환경\hadm)
  파이썬 3.10(py 실행기, 없으면 공식 누겟 묶음 압축 풀기) → 가상 환경 → torch 1.12.1+cu116 · torchvision 0.13.1+cu116(약 2.4GB) · timm 0.5.4 ·
  fvcore · iopath · omegaconf · pycocotools · opencv · einops · scipy · 그 밖 → 공개 저장소 압축(github codeload) 풀기 →
  검출 C 확장 빌드 시도(MSVC 빌드 도구가 없으면 실패) → 실패하면 추론에 안 쓰는 C 확장 자리에 「부르면 오류」 대역 _C.py 를 둠 →
  무게 파일 2개(드롭박스 공개 주소, 각 1GB 대 추정) → <작업폴더>\모델\hadm\. 결과 <작업폴더>\기록\사람결함시험_설치.json.
  윈도에서 막히는 자리(정직하게): ① C 확장 빌드(MSVC) — 대역으로 넘김 ② xformers 0.0.18 윈도 판 없음 — 설정으로 끔(xattn 거짓)
  ③ requirements 의 deepspeed·triton·apex 윈도 설치 불가 — 추론에 안 씀, 깔지 않음 ④ 드롭박스가 막히면 무게 파일 없음 → 시험 못 함.
시험 결과: <작업폴더>\기록\사람결함시험\<시각>\ 표.md · 결과.json · <그림>_짚음.jpg(긴변 768, 상자·갈래·점수)
  표: 그림 · 결함표시(나쁨/좋음) · 장치 · 걸린 초 · 지역 상자 수(점수 ≥0.3 / ≥0.5) · 전체 상자 수 · 가장 높은 3개(갈래·점수) · 우리 검사 판정(맞추기 결과가 있으면)

쓰는 법(창 없이 · 기록 <작업폴더>\기록\사람결함시험.txt · 잠금 <작업폴더>\기록\사람결함시험.lock)
  python 사람결함시험.py 설치
  python 사람결함시험.py 시험 [s01L_컷그리기1201_223558] [--장치 자동|3060|cpu] [--그림 k03a-k03d-k03e-k03f] [--나쁨 k03d-k03e-k03f]
  python 사람결함시험.py 자체검사      ← 모델 없이: 그림 고르기·장치 판단·결과 읽기·표·짚음 그림
  둘째 줄 요청 {"작업": "사람결함설치"} · {"작업": "사람결함시험"}(처리 장치 줄 — 3060 은 위 조건일 때만 자식이 씀)
인증 키·비밀값은 다루지 않는다. 결과는 참고용 — 제작물에 쓰지 않는다. 쓸 만하면 원리(부위별 상자 검출)를 우리식으로 다시 만든다.
"""
import glob, json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = os.name == "nt"
NOWIN = 0x08000000
IDLE, BELOW = 0x00000040, 0x00004000
REPO_ZIP = "https://codeload.github.com/wangkaihong/HADM/zip/refs/heads/main"
WEIGHTS = {"지역": ("https://www.dropbox.com/scl/fi/zwasvod906x1akzinnj3i/HADM-L_0249999.pth?rlkey=bqz5517tm8yt8l6ngzne4xejx&dl=1", "HADM-L_0249999.pth",
                    "projects/ViTDet/configs/eva2_o365_to_coco/demo_local.py"),
           "전체": ("https://www.dropbox.com/scl/fi/bzj1m8p4cvm2vg4mai6uj/HADM-G_0249999.pth?rlkey=813x6wraigivc6qx02aut9p2r&dl=1", "HADM-G_0249999.pth",
                    "projects/ViTDet/configs/eva2_o365_to_coco/demo_global.py")}
PY310_URL = "https://www.nuget.org/api/v2/package/python/3.10.11"
TORCH = ["torch==1.12.1+cu116", "torchvision==0.13.1+cu116", "--extra-index-url", "https://download.pytorch.org/whl/cu116"]
PKGS = ["timm==0.5.4", "fvcore", "iopath", "omegaconf", "hydra-core", "pycocotools", "opencv-python", "einops", "scipy", "matplotlib", "tabulate",
        "termcolor", "yacs", "cloudpickle", "tqdm", "Pillow==9.5.0", "numpy<1.24", "black", "packaging", "mmcv==1.7.1"]
# 모델이 내는 갈래 이름(저장소의 영어 분류명) → 우리말
KO = {"face": "얼굴", "torso": "몸통", "arm": "팔", "leg": "다리", "hand": "손", "feet": "발"}
GPU_NEED_MB = 6000
CPU_THREADS = 2


def _load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _dump(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True); tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d
def _kw(prio=BELOW): return {"creationflags": NOWIN | prio} if WIN else {}


def art():
    e = os.environ.get("JJ_ART")
    if e: return e
    return (_load(os.path.join(HERE, "옮길곳.json"), {}) or {}).get("작업폴더") or r"D:\art_train"


def rec_dir():
    r = os.path.join(art(), "기록")
    if not WIN and "\\" in r: r = os.path.join(tempfile.gettempdir(), "사람결함시험_기록")
    return r


def env_dir(): return os.path.join(art(), "도구환경")
def hadm_py(): return os.path.join(env_dir(), "hadm", "Scripts" if WIN else "bin", "python.exe" if WIN else "python")
def hadm_src(): return os.path.join(env_dir(), "HADM")
def wdir(): return os.path.join(art(), "모델", "hadm")


def log(msg):
    try:
        p = os.path.join(rec_dir(), "사람결함시험.txt"); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception: pass


class Lock:
    def __init__(self): self.p = os.path.join(rec_dir(), "사람결함시험.lock")

    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        if os.path.exists(self.p) and time.time() - os.path.getmtime(self.p) > 7200: os.remove(self.p)
        try: fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError: raise SystemExit("이미 도는 중(잠금) — 이번은 건너뜀")
        os.write(fd, str(os.getpid()).encode()); os.close(fd); return self

    def __exit__(self, *e):
        try: os.remove(self.p)
        except OSError: pass


# ───────────────────────── 설치 ─────────────────────────
def _get(url, dst, least):
    if os.path.exists(dst) and os.path.getsize(dst) >= least: return "있음"
    os.makedirs(os.path.dirname(dst), exist_ok=True); tmp = dst + ".받는중"
    req = urllib.request.Request(url, headers={"User-Agent": "art-lane/1"})
    with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b: break
            f.write(b)
    n = os.path.getsize(tmp)
    if n < least: os.remove(tmp); raise RuntimeError(f"크기 {n} 가 너무 작음(막힘·로그인 화면일 수 있음)")
    os.replace(tmp, dst); return f"받음 {n}"


def _run(cmd, timeout=3600, cwd=None, env=None):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env, **_kw(IDLE))
    return p.returncode, ((p.stdout or "") + (p.stderr or ""))[-600:]


def _safe_extract(zp, dst):
    with zipfile.ZipFile(zp) as z:
        root = os.path.abspath(dst)
        for n in z.namelist():
            t = os.path.abspath(os.path.join(dst, n))
            if not t.startswith(root + os.sep) and t != root: raise RuntimeError(f"압축 안 경로가 밖을 가리킴: {n}")
        z.extractall(dst)


STUB = '''# 사람결함시험 설치가 둔 대역: 검출 C 확장을 빌드하지 못했을 때(윈도 MSVC 없음). 추론(ViTDet + 계단식 상자)은 C 확장을 안 쓴다.
# 평가(COCO 빠른 평가)·변형 합성곱·회전 상자를 부르면 그때 오류를 낸다.
def __getattr__(name):
    raise RuntimeError("detectron2 C 확장 없음(대역): " + name)
'''


def install():
    out = {"시각": time.strftime("%Y-%m-%d %H:%M:%S"), "단계": {}}
    S = out["단계"]

    def step(k, f):
        try: S[k] = f(); log(f"설치 {k}: {str(S[k])[:200]}")
        except Exception as e: S[k] = f"실패 {type(e).__name__} {str(e)[:300]}"; log(f"설치 {k} 실패 {e}")
        return not str(S[k]).startswith("실패")
    py = hadm_py()

    def base_py():
        if os.path.exists(py): return "가상 환경 있음"
        for cand in (["py", "-3.10"],):
            try:
                if subprocess.run(cand + ["-c", "import venv"], capture_output=True, timeout=60, **_kw()).returncode == 0:
                    rc, t = _run(cand + ["-m", "venv", os.path.dirname(os.path.dirname(py))], 600); return f"py -3.10 → 가상 환경 {rc}"
            except Exception: pass
        zp = os.path.join(env_dir(), "python310.nupkg"); _get(PY310_URL, zp, 5_000_000)
        d = os.path.join(env_dir(), "파이썬310")
        if not os.path.exists(os.path.join(d, "tools", "python.exe")): _safe_extract(zp, d)
        rc, t = _run([os.path.join(d, "tools", "python.exe"), "-m", "venv", os.path.dirname(os.path.dirname(py))], 600)
        if rc: raise RuntimeError(t)
        return "누겟 파이썬 3.10 → 가상 환경"
    if not step("파이썬", base_py): return _end(out)

    def pip_torch():
        rc, t = _run([py, "-m", "pip", "install", "-q", "--upgrade", "pip"], 600)
        rc, t = _run([py, "-m", "pip", "install", "-q"] + TORCH, 7200)
        if rc: raise RuntimeError(t)
        return "torch 1.12.1+cu116"
    step("토치", pip_torch)

    def pip_rest():
        bad = []
        for p in PKGS:
            rc, t = _run([py, "-m", "pip", "install", "-q", p], 1800)
            if rc: bad.append(p)
        return "전부" if not bad else f"일부 실패 {bad}"
    step("꾸러미", pip_rest)

    def src():
        if os.path.exists(os.path.join(hadm_src(), "tools", "lazyconfig_train_net.py")): return "있음"
        zp = os.path.join(env_dir(), "HADM.zip"); _get(REPO_ZIP, zp, 1_000_000)
        tmp = os.path.join(env_dir(), "HADM_풂"); shutil.rmtree(tmp, ignore_errors=True); _safe_extract(zp, tmp)
        inner = [os.path.join(tmp, x) for x in os.listdir(tmp)][0]; shutil.rmtree(hadm_src(), ignore_errors=True); shutil.move(inner, hadm_src())
        shutil.rmtree(tmp, ignore_errors=True); return "풂"
    if not step("코드", src): return _end(out)

    def build():
        e = dict(os.environ, FORCE_CUDA="0")
        rc, t = _run([py, "-m", "pip", "install", "-q", "--no-build-isolation", "-e", "."], 3600, cwd=hadm_src(), env=e)
        if rc == 0: return "C 확장 빌드됨"
        stub = os.path.join(hadm_src(), "detectron2", "_C.py")
        if not glob.glob(os.path.join(hadm_src(), "detectron2", "_C*.pyd")) and not os.path.exists(stub):
            open(stub, "w", encoding="utf-8").write(STUB)
        return f"빌드 실패 → 대역 _C.py (까닭 끝부분: {t[-160:]})"
    step("빌드", build)
    for k, (url, fn, _) in WEIGHTS.items():
        step(f"무게_{k}", lambda url=url, fn=fn: _get(url, os.path.join(wdir(), fn), 200_000_000))

    def imp():
        rc, t = _run([py, "-c", "import torch, detectron2.config, detectron2.modeling; print(torch.__version__, torch.cuda.is_available())"], 600,
                     cwd=hadm_src(), env=dict(os.environ, PYTHONPATH=hadm_src()))
        if rc: raise RuntimeError(t)
        return t.strip()[-120:]
    step("불러오기", imp)
    return _end(out)


def _end(out):
    out["준비됨"] = ready()[0]; _dump(os.path.join(rec_dir(), "사람결함시험_설치.json"), out)
    print(json.dumps(out, ensure_ascii=False)); return 0 if out["준비됨"] else 1


def ready():
    miss = [n for n, p in (("파이썬", hadm_py()), ("코드", os.path.join(hadm_src(), "tools", "lazyconfig_train_net.py")))
            if not os.path.exists(p)] + [f"무게_{k}" for k, (_, fn, _) in WEIGHTS.items() if not os.path.exists(os.path.join(wdir(), fn))]
    return not miss, miss


# ───────────────────────── 장치 ─────────────────────────
def smi():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.total,memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=20, **_kw()).stdout
    except Exception: return []
    out = []
    for ln in (o or "").strip().splitlines():
        c = [x.strip() for x in ln.split(",")]
        try: out.append({"uuid": c[1], "이름": c[2], "전체MB": int(float(c[3])), "쓰는MB": int(float(c[4]))})
        except (IndexError, ValueError): pass
    return out


def card_3060(cards):
    for c in cards:
        if "3060" in c["이름"]: return c
    return None


def main_busy(A=None):
    q = os.path.join(A or art(), "요청")
    if os.path.exists(os.path.join(q, "진행중.json")): return True
    try: return any(f.endswith(".json") and f not in ("진행중.json", "감시중.json") for f in os.listdir(q))
    except FileNotFoundError: return False


def comfy_free():
    try:
        req = urllib.request.Request("http://127.0.0.1:8188/free", data=json.dumps({"unload_models": True, "free_memory": True}).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=60).read(); return True
    except Exception: return False


def choose(want="자동", A=None, cards_fn=smi, busy_fn=main_busy, free_fn=comfy_free, wait=30):
    """→ ("3060", 카드) 또는 ("cpu", 까닭)."""
    if want == "cpu": return "cpu", "지정"
    c = card_3060(cards_fn())
    if not c: return "cpu", "3060 못 찾음"
    if busy_fn(A): return "cpu", "그림 줄이 일하는 중"
    time.sleep(wait)
    if busy_fn(A): return "cpu", "그림 줄이 일하는 중(두 번째 확인)"
    free_fn(); time.sleep(3 if wait else 0)
    c = card_3060(cards_fn()) or c; left = c["전체MB"] - c["쓰는MB"]
    if left < GPU_NEED_MB: return "cpu", f"3060 남은 기억 {left}MB < {GPU_NEED_MB}MB"
    return "3060", c


# ───────────────────────── 시험 ─────────────────────────
def pick_images(rn, keys, A=None):
    d = os.path.join(A or art(), "결과", rn, "완성"); out = []
    for k in keys:
        for p in sorted(glob.glob(os.path.join(d, f"*{k}*.png"))):
            b = os.path.basename(p)
            if any(x in b for x in ("_라마전", "_짚음", "_눈검수", "비교판")): continue
            out.append((k, p))
    return out


def to_jpg(src, dst):
    from PIL import Image
    im = Image.open(src)
    if im.mode in ("RGBA", "LA"):
        bg = Image.new("RGB", im.size, (255, 255, 255)); bg.paste(im, mask=im.getchannel("A")); im = bg
    im.convert("RGB").save(dst, quality=95)


def run_model(kind, dev, card, inp, outd, guard=None):
    """HADM 저장소의 추론 명령을 자식으로(창 없이). 3060 이면 그 카드만 보이게. guard() 가 참이 되면 바로 끊음."""
    url, fn, cfg = WEIGHTS[kind]
    env = dict(os.environ, PYTHONPATH=hadm_src(), DETECTRON2_DATASETS="datasets", PYTHONIOENCODING="utf-8")
    ov = [f"train.init_checkpoint={os.path.join(wdir(), fn)}", f"inference.input_dir={inp}", f"inference.output_dir={outd}",
          "train.model_ema.enabled=False", "model.backbone.net.xattn=False"]
    if dev == "3060": env.update(CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=card["uuid"]); ov.append("train.device=cuda")
    else: env.update(CUDA_VISIBLE_DEVICES="-1", OMP_NUM_THREADS=str(CPU_THREADS), MKL_NUM_THREADS=str(CPU_THREADS)); ov.append("train.device=cpu")
    cmd = [hadm_py(), "-u", os.path.join("tools", "lazyconfig_train_net.py"), "--num-gpus", "1", "--inference", "--config-file", cfg] + ov
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=hadm_src(), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **_kw(BELOW if dev == "3060" else IDLE))
    tail, stop = [], {"끊김": False}

    def reader():
        for ln in p.stdout: tail.append(ln.rstrip()); del tail[:-40]
    th = threading.Thread(target=reader, daemon=True); th.start()
    while p.poll() is None:
        if guard and guard():
            p.kill(); stop["끊김"] = True; break
        if time.time() - t0 > 5400: p.kill(); tail.append("90분 넘음 — 끊음"); break
        time.sleep(2)
    p.wait(); th.join(5)
    js = sorted(glob.glob(os.path.join(outd, "*", "output.json")), key=os.path.getmtime)
    return {"코드": p.returncode, "초": round(time.time() - t0, 1), "끊김": stop["끊김"], "결과": _load(js[-1]) if js else None, "끝줄": tail[-8:]}


def summarize(res, names, bad, ours=None, th=(0.3, 0.5)):
    """res: {"지역": output.json, "전체": output.json} → 그림별 줄."""
    rows = []
    for key, src, jpg in names:
        b_ = os.path.basename(src); lay = "배경" if "배경" in b_ else ("배우" if "배우" in b_ else "합본")
        row = {"그림": key, "층": lay, "파일": b_, "결함표시": "나쁨" if key in bad else "좋음", "상자": []}
        for kind in ("지역", "전체"):
            o = ((res.get(kind) or {}).get("결과") or {}).get(os.path.basename(jpg)) or {}
            for b, s, c in zip(o.get("bbox", []), o.get("score", []), o.get("class", [])):
                row["상자"].append({"모델": kind, "갈래": ko(c), "점수": round(float(s), 3), "상자": [int(v) for v in b]})
        for kind in ("지역", "전체"):
            for t in th: row[f"{kind}_{t}"] = sum(1 for x in row["상자"] if x["모델"] == kind and x["점수"] >= t)
        row["상자"].sort(key=lambda x: -x["점수"]); row["위3"] = [f"{x['모델']}·{x['갈래']} {x['점수']}" for x in row["상자"][:3]]
        row["우리"] = (ours or {}).get(key)
        rows.append(row)
    return rows


def ko(c):
    c = str(c)
    for pre, k in (("human with extra ", "더 있음"), ("human missing ", "없음")):
        if c.startswith(pre): return f"{KO.get(c[len(pre):], c[len(pre):])} {k}"
    return f"{KO.get(c, c)} 어긋남"


def judge(rows, core=("k03f",)):
    """쓸 만한가(연결 제안 기준). 이 모델은 사람만 본다 → 나쁜 그림 중 「사람 층」(배우 층 또는 층 표시 없는 합본)만 짚음 대상.
    핵심(기본 03-6 k03f — 우리 검사가 전 항목 정상으로 놓친 세 번째 형체·팔)의 사람 층을 ≥0.5 로 짚고, 좋은 그림 어디에도 ≥0.5 상자가 없어야 함.
    03-4·03-5 배경 층(메운 흔적)은 대상 아님 — 표에는 그대로 적되 판정에 넣지 않음."""
    person = lambda r: r.get("층") in ("배우", "합본")
    bad = [r for r in rows if r["결함표시"] == "나쁨" and person(r)]; good = [r for r in rows if r["결함표시"] == "좋음"]
    hit_ = lambda r: r["지역_0.5"] + r["전체_0.5"] > 0
    hit = sum(1 for r in bad if hit_(r)); fp = sum(1 for r in good if hit_(r))
    key = [r for r in bad if r["그림"] in core]; key_hit = bool(key) and all(hit_(r) for r in key)
    use = key_hit and fp == 0
    return {"나쁜그림_짚음": f"{hit}/{len(bad)}(사람 층만)", "핵심_짚음": f"{'예' if key_hit else '아니오'}({','.join(core)})", "좋은그림_오탐": f"{fp}/{len(good)}", "연결제안": use,
            "판정": "쓸 만함 — 그림결함검사 보조 항목으로 연결 제안(기본 꺼짐)" if use else "아직 아님 — 연결하지 않음(원리만 참고)"}


def draw(src, row, dst, n=768):
    from PIL import Image, ImageDraw
    im = Image.open(src).convert("RGB"); W, H = im.size; s = min(1.0, n / float(max(W, H)))
    im = im.resize((max(1, int(W * s)), max(1, int(H * s)))); dr = ImageDraw.Draw(im)
    for x in row["상자"]:
        if x["점수"] < 0.3: continue
        b = [int(v * s) for v in x["상자"]]; col = (220, 40, 40) if x["모델"] == "지역" else (40, 90, 220)
        dr.rectangle(b, outline=col, width=3 if x["점수"] >= 0.5 else 1)
        dr.text((b[0] + 3, max(0, b[1] - 12)), f"{x['점수']:.2f}", fill=col)
    dr.text((6, 6), f"{row['그림']} {row['결함표시']}", fill=(0, 0, 0))
    im.save(dst, quality=85)


def table_md(rows, J, meta):
    L = [f"# 사람 결함 검출 시험 — {meta['회차']} ({meta['시각']})", "",
         f"장치 {meta['장치']} · 까닭 {meta['장치까닭']} · 지역 {meta.get('지역초')}초 · 전체 {meta.get('전체초')}초", "",
         f"판정: {J['판정']} (핵심 {J['핵심_짚음']} · 나쁜 그림 짚음 {J['나쁜그림_짚음']} · 좋은 그림 오탐 {J['좋은그림_오탐']})", "",
         "| 그림 | 층 | 결함표시 | 지역 ≥0.3 | 지역 ≥0.5 | 전체 ≥0.3 | 전체 ≥0.5 | 가장 높은 3개 | 우리 검사 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['그림']} | {r['층']} | {r['결함표시']} | {r['지역_0.3']} | {r['지역_0.5']} | {r['전체_0.3']} | {r['전체_0.5']} | {'; '.join(r['위3']) or '-'} | {r.get('우리') or '-'} |")
    L += ["", "그림: <그림>_짚음.jpg — 빨강 = 지역(부위 어긋남), 파랑 = 전체(부위 없음·더 있음). 굵은 선 = 점수 0.5 이상.",
          "배경 메운 흔적(03-4·03-5)은 이 모델의 대상이 아님(사람만 봄) — 배경은 그림결함검사 몫."]
    return "\n".join(L) + "\n"


def ours_of(rn, A=None):
    j = _load(os.path.join(A or art(), "기록", "그림결함검사", f"{rn}_결함표.json")) or {}
    out = {}
    for r in j.get("결과") or []:
        k = r.get("그림번호")
        if k: out[k] = (out.get(k, "") + " " if k in out else "") + f"{r.get('층')}:{r.get('판정')}"
    return out


def test(a):
    rn = a[1] if len(a) > 1 and not a[1].startswith("--") else "s01L_컷그리기1201_223558"
    keys = [x for x in str(_arg(a, "--그림", "k03a-k03d-k03e-k03f")).split("-") if x]
    bad = set(x for x in str(_arg(a, "--나쁨", "k03d-k03e-k03f")).split("-") if x)
    ok, miss = ready()
    if not ok: print(f"설치 안 됨: {miss} — 사람결함시험 설치"); log(f"시험 못 함 — 설치 안 됨 {miss}"); return 2
    imgs = pick_images(rn, keys)
    if not imgs: print("시험 그림 없음"); return 2
    out = os.path.join(rec_dir(), "사람결함시험", time.strftime("%m%d_%H%M%S")); inp = os.path.join(out, "입력"); os.makedirs(inp)
    names = []
    for k, p in imgs:
        j = os.path.join(inp, os.path.splitext(os.path.basename(p))[0] + ".jpg"); to_jpg(p, j); names.append((k, p, j))
    dev, why = choose(_arg(a, "--장치", "자동"))
    card = why if dev == "3060" else None; why = "그림 줄 쉼·3060 비움" if dev == "3060" else why
    meta = {"회차": rn, "시각": time.strftime("%Y-%m-%d %H:%M:%S"), "장치": dev, "장치까닭": why}; log(f"시험 시작 {rn} {len(names)}장 {dev} ({why})")
    res = {}
    for kind in ("지역", "전체"):
        guard = (lambda: main_busy()) if dev == "3060" else None
        r = run_model(kind, dev, card, inp, os.path.join(out, kind), guard)
        if r["끊김"]:
            log(f"{kind}: 그림 줄이 일을 받아 3060 시험을 끊음 → CPU 로 이어 돎"); meta["장치까닭"] += f" → {kind} 도중 그림 줄 시작, CPU 로 바꿈"
            dev = "cpu"; r = run_model(kind, "cpu", None, inp, os.path.join(out, kind))
        res[kind] = r; meta[f"{kind}초"] = r["초"]
        if not r["결과"]: log(f"{kind} 결과 없음 코드 {r['코드']} {r['끝줄']}")
    meta["장치"] = dev
    rows = summarize(res, names, bad, ours_of(rn)); J = judge(rows)
    for (k, p, j), row in zip(names, rows): draw(p, row, os.path.join(out, f"{os.path.splitext(os.path.basename(p))[0]}_짚음.jpg"))
    _dump(os.path.join(out, "결과.json"), {"메타": meta, "판정": J, "줄": rows, "모델끝줄": {k: v.get("끝줄") for k, v in res.items()}})
    open(os.path.join(out, "표.md"), "w", encoding="utf-8").write(table_md(rows, J, meta))
    shutil.rmtree(inp, ignore_errors=True)
    line = f"시험 {rn}: {J['판정']} · 핵심 {J['핵심_짚음']} · 나쁜 그림 짚음 {J['나쁜그림_짚음']} · 오탐 {J['좋은그림_오탐']} · {dev} → {out}"
    print(line); log(line); return 0


# ───────────────────────── 자체검사(모델 없이) ─────────────────────────
def selftest():
    from PIL import Image
    bad = []

    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    d = tempfile.mkdtemp(prefix="사람결함_"); os.environ["JJ_ART"] = d
    rn = "s01L_컷그리기1201_223558"; cd = os.path.join(d, "결과", rn, "완성"); os.makedirs(cd)
    for k in ("k03a", "k03d", "k03e", "k03f"):
        for lay in ("배경", "배우"): Image.new("RGB", (640, 480), (200, 200, 200)).save(os.path.join(cd, f"{rn}-03-x-{k}-{lay}.png"))
    Image.new("RGB", (10, 10)).save(os.path.join(cd, f"{rn}-03-x-k03d-배경_라마전.png"))
    imgs = pick_images(rn, ["k03a", "k03d", "k03e", "k03f"])
    must(len(imgs) == 8 and not any("_라마전" in p for _, p in imgs), f"그림 고르기 8장(보관본 뺌) ({len(imgs)})")
    must(not ready()[0] and "무게_지역" in ready()[1], "설치 안 됨을 알아봄")
    cards = lambda: [{"uuid": "GPU-b", "이름": "NVIDIA GeForce GTX 1050", "전체MB": 2048, "쓰는MB": 100},
                     {"uuid": "GPU-a", "이름": "NVIDIA GeForce RTX 3060", "전체MB": 12288, "쓰는MB": 11200}]
    must(choose("자동", d, cards, lambda A: True, lambda: True, 0)[0] == "cpu", "그림 줄이 일하면 CPU")
    must("남은 기억" in choose("자동", d, cards, lambda A: False, lambda: True, 0)[1], "3060 기억이 안 비면(그림 프로그램 11.2GB) CPU")
    freed = lambda: [dict(c, 쓰는MB=500) if "3060" in c["이름"] else c for c in cards()]
    dv, cc = choose("자동", d, freed, lambda A: False, lambda: True, 0)
    must(dv == "3060" and cc["uuid"] == "GPU-a", "쉼 + 비움이면 3060(이름으로 고름, 1050 아님)")
    must(choose("cpu", d, freed, lambda A: False, lambda: True, 0)[0] == "cpu", "지정하면 CPU")
    names = [(k, p, os.path.splitext(os.path.basename(p))[0] + ".jpg") for k, p in imgs if p.endswith("-배우.png")]
    loc = {os.path.basename(j): {"bbox": [[100, 100, 200, 220]], "score": [0.71], "class": ["arm"]} for k, p, j in names if k == "k03f"}
    loc.update({os.path.basename(j): {"bbox": [[50, 60, 90, 120]], "score": [0.35], "class": ["hand"]} for k, p, j in names if k == "k03a"})
    glo = {os.path.basename(j): {"bbox": [[300, 100, 380, 300]], "score": [0.62], "class": ["human with extra torso"]} for k, p, j in names if k in ("k03d", "k03e")}
    rows = summarize({"지역": {"결과": loc}, "전체": {"결과": glo}}, names, {"k03d", "k03e", "k03f"}, {"k03f": "배우:걸림"})
    R = {r["그림"]: r for r in rows}
    must(R["k03f"]["지역_0.5"] == 1 and R["k03f"]["위3"][0].startswith("지역·팔 어긋남"), f"갈래 이름 우리말·점수 문턱 ({R['k03f']['위3']})")
    must(R["k03e"]["위3"][0].startswith("전체·몸통 더 있음") and R["k03a"]["지역_0.3"] == 1 and R["k03a"]["지역_0.5"] == 0, "전체 모델 갈래 · 좋은 그림 약한 상자는 0.5 아래")
    J = judge(rows); must(J["연결제안"] and J["좋은그림_오탐"] == "0/1" and J["나쁜그림_짚음"].startswith("3/3"), f"연결 제안 기준(핵심 03-6 사람 층) ({J})")
    J3 = judge(summarize({"전체": {"결과": glo}}, names, {"k03d", "k03e", "k03f"}))
    must(not J3["연결제안"] and J3["핵심_짚음"].startswith("아니오"), "핵심 03-6 을 못 짚으면 다른 그림을 짚어도 연결 안 함")
    J2 = judge(summarize({"지역": {"결과": dict(loc, **{os.path.basename(names[0][2]): {"bbox": [[1, 1, 9, 9]], "score": [0.9], "class": ["face"]}})}}, names, {"k03d", "k03e", "k03f"}))
    must(not J2["연결제안"], "좋은 그림에 오탐이 있거나 나쁜 그림을 못 짚으면 연결 안 함")
    o = os.path.join(d, "짚음.jpg"); draw(names[3][1], R[names[3][0]], o); must(os.path.exists(o) and max(Image.open(o).size) <= 768, "짚음 그림(긴변 768)")
    md = table_md(rows, J, {"회차": rn, "시각": "x", "장치": "cpu", "장치까닭": "지정"}); must("| k03f | 배우 | 나쁨 |" in md and "배우:걸림" in md, "표 + 우리 검사 열")
    must(ko("human missing feet") == "발 없음", "갈래 이름 바꾸기")
    shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}: {bad}"); return 1 if bad else 0


def main(a):
    if not a: print(__doc__); return 2
    if a[0] == "자체검사": return selftest()
    if a[0] not in ("설치", "시험"): print(__doc__); return 2
    with Lock():
        return install() if a[0] == "설치" else test(a)


if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except SystemExit: raise
    except Exception as e:
        log(f"오류 {type(e).__name__} {e}"); print(f"오류 {type(e).__name__} {e}"); sys.exit(1)
