# -*- coding: utf-8 -*-
r"""라마 메우기 — 가림 자리를 둘레 결·선을 이어 메운다(공개 큰 구멍 메우기 모델 LaMa 의 ONNX 512 판, 2026-12-01 기술 감독).

쓰는 곳(합격선.json 결함.라마 의 스위치로 켜고 끔. 꺼져 있거나 못 돌면 부른 쪽이 예전 동작으로 물러남)
  ① 컷그리기요청 prep — 뼈대 컷 셀에 인형이 찍혀 있는 갈래(밑그림확인 「세트만」 거짓)에서만 「둘레 색 메우기」 대신.
     지금 처방(인형 없는 원지도를 그대로 밑그림으로)이 먼저다. 그 갈래는 이 도구를 부르지 않는다.
  ② 컷그리기요청 defects — 배경 층이 구멍·테두리 항목으로 「걸림」일 때, 인형 자리만 메워 고친 뒤 다시 잰다. 걸림이 풀리면 그 그림을 쓰고,
     안 풀리면 원본으로 되돌려 예전처럼 다시 그린다.

장치(대표 지시 2026-12-01: 3060 은 쓰지 않는다)
  1050 길   : nvidia-smi 에서 이름에 「1050」이 든 카드의 고유번호만 보이게 한 자식 프로세스(CUDA 실행 공급자, 기억 한도 1.6GB).
              → 3060 은 자식에게 아예 보이지 않음. 번호 차례가 바뀌어도 같은 카드.
  DML 길    : 위가 안 되면(공급자 없음·만들기 실패·기억 모자람) 같은 1050 을 다이렉트엑스 길로. DXGI 어댑터 목록에서 이름에 「1050」이 든
              어댑터 번호를 골라 DirectML 실행 공급자에 줌(설치 때 만든 따로 환경 도구환경\라마dml 의 파이썬 — onnxruntime-directml).
  처리 장치 : 둘 다 안 되면 CPU(계산 줄 2개, 우선순위 「유휴」) — 기록에 「CPU 로 물러남 + 까닭」을 남김.
  1050 잠금 : <작업폴더>\기록\그래픽1050.lock(pid·시각). 둘째 줄이 1050 일을 돌리는 중(둘째요청\진행중.json 의 줄 1050)이면 기다렸다가
              (기본 120초) 그래도 바쁘면 CPU 로. 둘째 줄(second_lane.device_for)도 이 잠금이 살아 있으면 1050 일을 CPU 로 돌림.

모델: Carve/LaMa-ONNX 의 lama_fp32.onnx(입력 512×512 고정) → <작업폴더>\모델\라마\lama_fp32.onnx
      입력 이름·꼴은 실행 때 세션에서 읽어 맞춤(채널 3 = 그림 0~1, 채널 1 = 가림 1=메울 자리). 출력 범위(0~1 또는 0~255)도 값으로 판단.
큰 그림: 가림 상자 둘레로 여유(기본 35%)를 둔 조각만 512 로 줄여 메우고, 원래 크기로 되돌려 가림 자리만(가장자리 2화소 부드럽게) 붙임.

쓰는 법(창 없이 · 기록 <작업폴더>\기록\라마메우기.txt)
  python 라마메우기.py 설치          ← 모델 받기(약 200MB) + 1050 길 확인 + 안 되면 DML 따로 환경 만들기(파이썬 3.10 누겟 묶음, 창 없음)
  python 라마메우기.py 재기          ← 1050 · DML · CPU 길마다 512 한 장: 세션 만들기 초·첫 장 초·이어 3장 평균 초·1050 기억 최대·늘어난 양(nvidia-smi 0.5초 표본)
                                       → <작업폴더>\기록\라마메우기_재기.json
  python 라마메우기.py 장치          ← 1050 고유번호·DXGI 번호·공급자 목록
  python 라마메우기.py 메우기 <그림> <가림> <출력> [--장치 1050|dml|cpu] [--넓힘 n]   (내부: 자식 프로세스 몫)
  python 라마메우기.py 자체검사       ← 모델 없이 가짜 세션으로 조각 자르기·붙이기·물러섬·잠금
  미술팀 요청: 둘째 줄 {"작업": "라마설치"} · {"작업": "라마재기"} (본 줄을 막지 않음)
다른 도구에서: fill_file(그림, 가림, 출력, 쓰임) → {"됨": 참/거짓, "장치", "초", "까닭"} · enabled(쓰임) · settings()
인증 키·비밀값은 다루지 않는다. 작가·작품·캐릭터 이름을 쓰지 않는다. 모델 결과는 시험·우리 그림 손질용.
"""
import glob, json, os, shutil, subprocess, sys, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
WIN = os.name == "nt"
NOWIN = 0x08000000
IDLE, BELOW = 0x00000040, 0x00004000
MODEL_URL = "https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx"
MODEL_MIN = 150_000_000
PY310_URL = "https://www.nuget.org/api/v2/package/python/3.10.11"   # 공식 파이썬 누겟 묶음(설치 창 없이 압축만 풂)
SIDE = 512
DEFAULT = {"켬": False, "밑그림메우기": True, "배경고치기": True, "장치": ["1050", "dml", "cpu"], "cpu_줄수": 2, "1050_대기초": 120,
           "1050_기억한도MB": 1600, "한장_한도초": 240, "여유비": 0.35, "넓힘": 3,
           "고치기_항목": ["구멍_결무늬비", "구멍_세트선따름", "테두리선비", "테두리_선끊김비"], "고치기_넓힘": 6, "dml_파이썬": ""}


# ───────────────────────── 공통 ─────────────────────────
def _load(p, d=None):
    try:
        with open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return d


def _dump(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True); tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def _arg(a, k, d=None): return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def art():
    e = os.environ.get("JJ_ART")
    if e: return e
    return (_load(os.path.join(HERE, "옮길곳.json"), {}) or {}).get("작업폴더") or r"D:\art_train"


def rec_dir():
    r = os.path.join(art(), "기록")
    if not WIN and "\\" in r: r = os.path.join(tempfile.gettempdir(), "라마메우기_기록")
    return r


def model_path():
    p = os.path.join(art(), "모델", "라마", "lama_fp32.onnx")
    if not WIN and "\\" in p: p = os.path.join(tempfile.gettempdir(), "라마메우기_모델", "lama_fp32.onnx")
    return os.environ.get("JJ_LAMA_MODEL") or p


def log(msg):
    try:
        p = os.path.join(rec_dir(), "라마메우기.txt"); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception: pass


def settings(path=None):
    """합격선.json 결함.라마 (없으면 기본값 — 기본은 꺼짐)."""
    for p in ([path] if path else []) + [os.path.join(HERE, "합격선.json"), os.path.join(REPO, "art", "점검", "합격선.json")]:
        d = _load(p) if p else None
        if d and isinstance((d.get("결함") or {}).get("라마"), dict):
            s = dict(DEFAULT); s.update({k: v for k, v in d["결함"]["라마"].items() if not k.startswith("_")}); s["_출처"] = p; return s
    s = dict(DEFAULT); s["_출처"] = "기본값(합격선에 결함.라마 없음 — 꺼짐)"; return s


def enabled(use, S=None):
    """use: 「밑그림메우기」 또는 「배경고치기」. 전체 스위치와 그 쓰임 스위치가 모두 참이고 모델 파일이 있어야 참."""
    S = S or settings()
    return bool(S.get("켬") and S.get(use) and os.path.exists(model_path()))


def _kw(prio=BELOW):
    return {"creationflags": NOWIN | prio} if WIN else {}


def _alive(pid):
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if WIN:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not h: return False
        code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259
    try: os.kill(pid, 0); return True
    except OSError: return False


# ───────────────────────── 1050 잠금 ─────────────────────────
def lock_path(): return os.path.join(rec_dir(), "그래픽1050.lock")


def lock_alive(p=None):
    """1050 잠금이 살아 있나(둘째 줄이 부름). 주인 pid 가 죽었거나 15분 넘은 잠금은 죽은 잠금."""
    p = p or lock_path(); j = _load(p)
    if not isinstance(j, dict): return False
    return _alive(j.get("pid")) and time.time() - float(j.get("시각초") or 0) < 900


def lane_busy_1050():
    if os.environ.get("JJ_LANE") == "둘째": return False   # 둘째 줄이 띄운 「라마재기」 자신 — 줄의 1050 몫을 이미 받음
    r = _load(os.path.join(art(), "둘째요청", "진행중.json"))
    return bool(isinstance(r, dict) and r.get("줄") == "1050" and _alive(r.get("pid")) and "CUDA_VISIBLE_DEVICES" in (r.get("환경") or {})
                and (r.get("환경") or {}).get("CUDA_VISIBLE_DEVICES") not in ("-1", ""))


class Lock1050:
    def __init__(self, wait): self.wait = wait; self.p = lock_path(); self.got = False; self.why = ""

    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True); t0 = time.time()
        while True:
            if os.path.exists(self.p) and not lock_alive(self.p):
                try: os.remove(self.p)
                except OSError: pass
            if not lane_busy_1050():
                try:
                    fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    os.write(fd, json.dumps({"pid": os.getpid(), "시각초": time.time(), "누가": "라마메우기"}).encode()); os.close(fd)
                    self.got = True; return self
                except FileExistsError: self.why = "다른 1050 일이 잠금을 쥠"
            else: self.why = "둘째 줄이 1050 일을 돌리는 중"
            if time.time() - t0 >= self.wait: return self
            time.sleep(5)

    def __exit__(self, *e):
        if self.got:
            try: os.remove(self.p)
            except OSError: pass


# ───────────────────────── 장치 찾기 ─────────────────────────
def smi_cards():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.total,memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=20, **_kw()).stdout
    except Exception: return []
    out = []
    for ln in (o or "").strip().splitlines():
        c = [x.strip() for x in ln.split(",")]
        if len(c) >= 5:
            try: out.append({"번호": int(c[0]), "uuid": c[1], "이름": c[2], "전체MB": int(float(c[3])), "쓰는MB": int(float(c[4]))})
            except ValueError: pass
    return out


def card_1050(cards=None):
    for c in cards if cards is not None else smi_cards():
        if "1050" in c["이름"]: return c
    return None


def dxgi_adapters():
    """DXGI 어댑터 [(번호, 이름, 전용기억MB)] — DirectML 실행 공급자의 device_id 는 이 차례(EnumAdapters1)."""
    if not WIN: return []
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]

    class DESC1(ctypes.Structure):
        _fields_ = [("Description", ctypes.c_wchar * 128), ("VendorId", ctypes.c_uint), ("DeviceId", ctypes.c_uint), ("SubSysId", ctypes.c_uint),
                    ("Revision", ctypes.c_uint), ("DedicatedVideoMemory", ctypes.c_size_t), ("DedicatedSystemMemory", ctypes.c_size_t),
                    ("SharedSystemMemory", ctypes.c_size_t), ("LuidLow", ctypes.c_ulong), ("LuidHigh", ctypes.c_long), ("Flags", ctypes.c_uint)]
    iid = GUID(0x770aae78, 0xf26f, 0x4dba, (ctypes.c_ubyte * 8)(0xa8, 0x29, 0x25, 0x3c, 0x83, 0xd1, 0xb3, 0x87))   # IDXGIFactory1
    fac = ctypes.c_void_p()
    try:
        if ctypes.windll.dxgi.CreateDXGIFactory1(ctypes.byref(iid), ctypes.byref(fac)) != 0: return []
    except Exception: return []

    def vcall(obj, idx, restype, *args):
        vt = ctypes.cast(ctypes.cast(obj, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        f = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *[type(a) for a in args])(vt[idx])
        return f(obj, *args)
    out = []
    for i in range(8):
        ad = ctypes.c_void_p()
        if vcall(fac, 12, ctypes.c_long, ctypes.c_uint(i), ctypes.byref(ad)) != 0: break   # IDXGIFactory1::EnumAdapters1
        d = DESC1()
        if vcall(ad, 10, ctypes.c_long, ctypes.byref(d)) == 0:                            # IDXGIAdapter1::GetDesc1
            out.append((i, d.Description, int(d.DedicatedVideoMemory // 2**20)))
        vcall(ad, 2, ctypes.c_ulong)                                                          # Release
    vcall(fac, 2, ctypes.c_ulong)
    return out


def dml_python(S=None):
    S = S or settings()
    for p in (S.get("dml_파이썬"), (_load(os.path.join(rec_dir(), "라마메우기_설치.json"), {}) or {}).get("dml_파이썬"),
              os.path.join(art(), "도구환경", "라마dml", "Scripts", "python.exe")):
        if p and os.path.exists(p): return p
    return None


# ───────────────────────── 자르기·메우기·붙이기 ─────────────────────────
def crop_box(mask, margin, W, H):
    """가림 상자 + 여유 → 정사각에 가까운 조각 상자 [x0, y0, x1, y1](그림 밖은 잘림)."""
    import numpy as np
    ys, xs = np.nonzero(mask)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    side = max(x1 - x0, y1 - y0); side = int(side + 2 * max(16, side * margin)); side = max(side, min(SIDE, W, H))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    bx0 = max(0, min(W - min(side, W), cx - side // 2)); by0 = max(0, min(H - min(side, H), cy - side // 2))
    return [bx0, by0, min(W, bx0 + side), min(H, by0 + side)]


def _io(sess):
    ins = sess.get_inputs(); img = msk = None
    for i in ins:
        sh = list(i.shape or [])
        ch = sh[1] if len(sh) == 4 and isinstance(sh[1], int) else None
        if ch == 1 or "mask" in i.name.lower(): msk = i.name
        elif ch == 3 or img is None: img = i.name
    if img is None or msk is None: raise RuntimeError(f"모델 입력을 못 가림: {[(i.name, i.shape) for i in ins]}")
    return img, msk


def run_lama(sess, rgb, mask):
    """rgb uint8 HxWx3, mask bool HxW → 메운 uint8 HxWx3(가림 자리만 바뀜)."""
    import numpy as np
    from PIL import Image, ImageFilter
    H, W = mask.shape
    if not mask.any(): return rgb.copy()
    S = settings(); b = crop_box(mask, float(S.get("여유비", 0.35)), W, H)
    cr, cm = rgb[b[1]:b[3], b[0]:b[2]], mask[b[1]:b[3], b[0]:b[2]]
    ch, cw = cm.shape
    x = np.asarray(Image.fromarray(cr).resize((SIDE, SIDE), Image.BICUBIC)).astype(np.float32) / 255.0
    m = (np.asarray(Image.fromarray((cm * 255).astype(np.uint8)).resize((SIDE, SIDE), Image.NEAREST)) > 127).astype(np.float32)
    x = x * (1 - m[..., None])                                   # 메울 자리는 비움(LaMa 학습 때와 같은 입력)
    iname, mname = _io(sess)
    y = sess.run(None, {iname: x.transpose(2, 0, 1)[None].astype(np.float32), mname: m[None, None]})[0]
    y = np.asarray(y)[0]
    if y.shape[0] in (1, 3): y = y.transpose(1, 2, 0)
    if y.shape[-1] == 1: y = np.repeat(y, 3, -1)
    y = y * (255.0 if float(np.nanmax(y)) <= 2.0 else 1.0)
    y = np.clip(np.nan_to_num(y), 0, 255).astype(np.uint8)
    back = np.asarray(Image.fromarray(y).resize((cw, ch), Image.BICUBIC)).astype(np.float32)
    a = np.asarray(Image.fromarray((cm * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255.0
    a = np.maximum(a, cm.astype(np.float32))                     # 가림 안은 전부 새 값, 가장자리 2화소만 섞음
    out = rgb.copy(); out[b[1]:b[3], b[0]:b[2]] = np.clip(cr * (1 - a[..., None]) + back * a[..., None], 0, 255).astype(np.uint8)
    return out


def make_session(dev, S=None):
    """자식 프로세스 안에서 부름. dev: 1050 | dml | cpu → (세션, 실제 공급자)."""
    import onnxruntime as ort
    S = S or settings(); so = ort.SessionOptions(); so.log_severity_level = 3
    have = ort.get_available_providers()
    if dev == "1050":
        if "CUDAExecutionProvider" not in have: raise RuntimeError(f"CUDA 실행 공급자 없음({have})")
        try: ort.preload_dlls()                     # CUDA·cuDNN 라이브러리를 먼저 올림(꼬리표 tagger.py 와 같은 방법)
        except Exception:
            try: import torch  # noqa: F401  그림 프로그램 파이썬의 torch 가 가진 라이브러리로 대신
            except Exception: pass
        opt = {"device_id": 0, "gpu_mem_limit": int(S.get("1050_기억한도MB", 1600)) * 2**20, "arena_extend_strategy": "kSameAsRequested",
               "cudnn_conv_algo_search": "HEURISTIC"}
        s = ort.InferenceSession(model_path(), so, providers=[("CUDAExecutionProvider", opt), "CPUExecutionProvider"])
        if s.get_providers()[0] != "CUDAExecutionProvider": raise RuntimeError("CUDA 세션이 CPU 로 떨어짐")
        return s, "CUDA(1050)"
    if dev == "dml":
        if "DmlExecutionProvider" not in have: raise RuntimeError(f"DML 실행 공급자 없음({have})")
        ad = [a for a in dxgi_adapters() if "1050" in a[1]]
        if not ad: raise RuntimeError("DXGI 어댑터 중 1050 없음")
        so.enable_mem_pattern = False; so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        s = ort.InferenceSession(model_path(), so, providers=[("DmlExecutionProvider", {"device_id": ad[0][0]}), "CPUExecutionProvider"])
        if s.get_providers()[0] != "DmlExecutionProvider": raise RuntimeError("DML 세션이 CPU 로 떨어짐")
        return s, f"DML(1050, 어댑터 {ad[0][0]})"
    n = int(S.get("cpu_줄수", 2)); so.intra_op_num_threads = n; so.inter_op_num_threads = 1
    return ort.InferenceSession(model_path(), so, providers=["CPUExecutionProvider"]), f"CPU({n}줄)"


def _child_fill(a):
    """자식: 메우기 <그림> <가림> <출력> --장치 d [--넓힘 n] [--결과 json] [--반복 k]."""
    import numpy as np
    from PIL import Image
    img, msk, out = a[1], a[2], a[3]; dev = _arg(a, "--장치", "cpu"); grow_n = int(_arg(a, "--넓힘", "0")); res = _arg(a, "--결과")
    rep = int(_arg(a, "--반복", "1")); r = {"장치요청": dev}
    try:
        t0 = time.time(); sess, used = make_session(dev); r["세션초"] = round(time.time() - t0, 2); r["장치"] = used
        im = Image.open(img); alpha = im.getchannel("A") if im.mode in ("RGBA", "LA") else None
        rgb = np.asarray(im.convert("RGB")); H, W = rgb.shape[:2]
        m = np.asarray(Image.open(msk).convert("L").resize((W, H), Image.NEAREST)) > 127
        for _ in range(grow_n):
            g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; m = g
        ts = []
        for _ in range(max(1, rep)):
            t1 = time.time(); o = run_lama(sess, rgb, m); ts.append(round(time.time() - t1, 3))
        r["장당초"] = ts; r["메운비"] = round(float(m.mean()), 4)
        oi = Image.fromarray(o)
        if alpha is not None: oi.putalpha(alpha)
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); tmp = out + ".tmp.png"; oi.save(tmp); os.replace(tmp, out)
        r["됨"] = True
    except Exception as e:
        r["됨"] = False; r["까닭"] = f"{type(e).__name__} {str(e)[:200]}"
    if res: _dump(res, r)
    print(json.dumps(r, ensure_ascii=False)); return 0 if r["됨"] else 1


def _spawn(py, dev, img, msk, out, grow_n, env_add, timeout, prio, rep=1):
    res = os.path.join(tempfile.mkdtemp(prefix="라마_"), "결과.json")
    env = dict(os.environ); env.update(env_add); env["PYTHONIOENCODING"] = "utf-8"
    cmd = [py, "-u", os.path.abspath(__file__), "메우기", img, msk, out, "--장치", dev, "--넓힘", str(grow_n), "--결과", res, "--반복", str(rep)]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, **_kw(prio))
        r = _load(res) or {"됨": False, "까닭": f"자식 결과 없음(코드 {p.returncode}) {(p.stderr or '')[-200:]}"}
    except subprocess.TimeoutExpired: r = {"됨": False, "까닭": f"{timeout}초 넘음"}
    except Exception as e: r = {"됨": False, "까닭": f"{type(e).__name__} {e}"[:200]}
    shutil.rmtree(os.path.dirname(res), ignore_errors=True)
    return r


def fill_file(img, msk, out, use="밑그림메우기", S=None, grow_n=None, rep=1, only=None):
    r"""메우기 한 장. 1050(CUDA) → 1050(DML) → CPU 차례. 반환 {"됨", "장치", "초", "까닭들"}. 모두 실패하면 됨 거짓(부른 쪽이 예전 동작)."""
    S = S or settings(); grow_n = int(S.get("넓힘", 3) if grow_n is None else grow_n)
    if not os.path.exists(model_path()): return {"됨": False, "까닭": f"모델 없음 {model_path()} — 라마메우기 설치"}
    order = only or list(S.get("장치") or ["1050", "dml", "cpu"]); why = []; t0 = time.time(); lim = int(S.get("한장_한도초", 240))
    gpu = [d for d in order if d in ("1050", "dml")]
    c = card_1050() if gpu else None
    if gpu and c is None: why.append("nvidia-smi 에 1050 없음")
    if gpu and (c or WIN):
        with Lock1050(int(S.get("1050_대기초", 120))) as L:
            if not L.got: why.append(f"1050 못 잡음({L.why})")
            else:
                for d in gpu:
                    if d == "1050":
                        if c is None: continue
                        r = _spawn(sys.executable, "1050", img, msk, out, grow_n,
                                   {"CUDA_DEVICE_ORDER": "PCI_BUS_ID", "CUDA_VISIBLE_DEVICES": c["uuid"]}, lim, BELOW, rep)
                    else:
                        py = dml_python(S)
                        if not py: why.append("DML 따로 환경 없음(설치 안 됨)"); continue
                        r = _spawn(py, "dml", img, msk, out, grow_n, {"CUDA_VISIBLE_DEVICES": "-1"}, lim, BELOW, rep)
                    if r.get("됨"):
                        r.update(초=round(time.time() - t0, 2), 까닭들=why); log(f"{use} {os.path.basename(img)} {r.get('장치')} {r['초']}초"); return r
                    why.append(f"{d}: {r.get('까닭')}")
    if "cpu" in order:
        r = _spawn(sys.executable, "cpu", img, msk, out, grow_n, {"CUDA_VISIBLE_DEVICES": "-1", "OMP_NUM_THREADS": str(S.get("cpu_줄수", 2))}, lim * 2, IDLE, rep)
        r.update(초=round(time.time() - t0, 2), 까닭들=why)
        if r.get("됨"):
            if gpu: r["물러남"] = "CPU 로 물러남 — " + " / ".join(why)
            log(f"{use} {os.path.basename(img)} {r.get('장치')} {r['초']}초" + (f" (물러남: {' / '.join(why)})" if gpu else "")); return r
        why.append(f"cpu: {r.get('까닭')}")
    log(f"{use} {os.path.basename(img)} 실패 — {' / '.join(why)}")
    return {"됨": False, "까닭": " / ".join(why), "초": round(time.time() - t0, 2)}


# ───────────────────────── 설치·재기 ─────────────────────────
def _get(url, dst, least):
    import urllib.request
    os.makedirs(os.path.dirname(dst), exist_ok=True); tmp = dst + ".받는중"
    req = urllib.request.Request(url, headers={"User-Agent": "art-lane/1"})
    with urllib.request.urlopen(req, timeout=180) as r, open(tmp, "wb") as f:
        while True:
            b = r.read(1 << 20)
            if not b: break
            f.write(b)
    if os.path.getsize(tmp) < least: os.remove(tmp); raise RuntimeError(f"크기 {os.path.getsize(tmp)} 가 너무 작음")
    os.replace(tmp, dst)


def _providers(py):
    try:
        o = subprocess.run([py, "-c", "import onnxruntime as o;print(o.__version__, o.get_available_providers())"], capture_output=True,
                           text=True, timeout=120, **_kw()).stdout.strip()
        return o or "onnxruntime 없음"
    except Exception as e: return f"못 봄 {type(e).__name__}"


def install():
    out = {"시각": time.strftime("%Y-%m-%d %H:%M:%S"), "모델": model_path()}
    mp = model_path()
    if os.path.exists(mp) and os.path.getsize(mp) >= MODEL_MIN: out["모델받기"] = "있음"
    else:
        try: _get(MODEL_URL, mp, MODEL_MIN); out["모델받기"] = f"받음 {os.path.getsize(mp)}"
        except Exception as e: out["모델받기"] = f"실패 {type(e).__name__} {str(e)[:150]}"
        open(os.path.join(os.path.dirname(mp), "출처.txt"), "a", encoding="utf-8").write(
            f"{time.strftime('%Y-%m-%d')} lama_fp32.onnx ← {MODEL_URL}\n  코드 Apache-2.0(advimman/lama). 가중치 이용 조건은 원문에 없음(불분명) — 시험·손질용\n")
    out["본파이썬_공급자"] = _providers(sys.executable)
    c = card_1050(); out["1050"] = c
    # DML 따로 환경 — 1050 CUDA 길이 안 될 때의 둘째 길(onnxruntime-gpu 와 한 환경에 같이 못 깔아서 따로)
    env = os.path.join(art(), "도구환경", "라마dml"); py = os.path.join(env, "Scripts", "python.exe")
    if WIN and not os.path.exists(py):
        try:
            base = None
            for cand in (["py", "-3.10"], ["py", "-3.11"], ["py", "-3.12"]):
                try:
                    if subprocess.run(cand + ["-c", "import venv"], capture_output=True, timeout=60, **_kw()).returncode == 0: base = cand; break
                except Exception: continue
            if base is None:   # 누겟 묶음(압축 파일)으로 파이썬 3.10 을 창 없이 풂
                import zipfile
                zp = os.path.join(art(), "도구환경", "python310.nupkg"); _get(PY310_URL, zp, 5_000_000)
                dst = os.path.join(art(), "도구환경", "파이썬310")
                with zipfile.ZipFile(zp) as z:
                    for n in z.namelist():
                        if n.startswith("tools/") and ".." not in n: z.extract(n, dst)
                base = [os.path.join(dst, "tools", "python.exe")]
            subprocess.run(base + ["-m", "venv", env], capture_output=True, timeout=600, **_kw())
            p = subprocess.run([py, "-m", "pip", "install", "-q", "onnxruntime-directml", "numpy", "pillow"], capture_output=True, text=True,
                               timeout=1800, **_kw())
            out["DML환경"] = "만듦" if p.returncode == 0 else f"pip 실패 {(p.stderr or '')[-200:]}"
        except Exception as e: out["DML환경"] = f"실패 {type(e).__name__} {str(e)[:150]}"
    elif os.path.exists(py): out["DML환경"] = "있음"
    else: out["DML환경"] = "윈도 아님"
    if os.path.exists(py): out["dml_파이썬"] = py; out["DML환경_공급자"] = _providers(py)
    try: out["DXGI"] = dxgi_adapters()
    except Exception as e: out["DXGI"] = f"못 봄 {e}"
    _dump(os.path.join(rec_dir(), "라마메우기_설치.json"), out); log(f"설치 {json.dumps(out, ensure_ascii=False)[:400]}")
    print(json.dumps(out, ensure_ascii=False)); return 0 if os.path.exists(mp) else 1


class _Peak:
    """1050 기억 사용(nvidia-smi, 0.5초마다)의 최대와 시작값."""
    def __init__(self, uuid): self.uuid = uuid; self.vram = 0; self.base = None; self.stop = False; self.th = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self.stop:
            if self.uuid:
                try:
                    o = subprocess.run(["nvidia-smi", "--id=" + self.uuid, "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                       capture_output=True, text=True, timeout=10, **_kw()).stdout.strip()
                    v = int(float(o.splitlines()[0])); self.base = v if self.base is None else self.base; self.vram = max(self.vram, v)
                except Exception: pass
            time.sleep(0.5)

    def __enter__(self): self.th.start(); time.sleep(1.0); return self

    def __exit__(self, *e): self.stop = True; self.th.join(3)


def measure(a):
    import numpy as np
    from PIL import Image
    if not os.path.exists(model_path()): print("모델 없음 — 설치 먼저"); return 2
    d = tempfile.mkdtemp(prefix="라마재기_"); W = H = SIDE
    yy, xx = np.mgrid[0:H, 0:W]; img = np.stack([(xx * 255 // W), (yy * 255 // H), ((xx // 32 + yy // 32) % 2) * 200], -1).astype(np.uint8)
    img[(xx % 64) < 2] = 30; img[(yy % 64) < 2] = 30
    m = np.zeros((H, W), np.uint8); m[140:400, 190:330] = 255
    ip, mp = os.path.join(d, "시험.png"), os.path.join(d, "가림.png"); Image.fromarray(img).save(ip); Image.fromarray(m).save(mp)
    c = card_1050(); res = {"시각": time.strftime("%Y-%m-%d %H:%M:%S"), "1050": c, "크기": SIDE, "길": []}
    devs = ["1050", "dml", "cpu"]
    if os.environ.get("JJ_LANE") == "둘째" and os.environ.get("CUDA_VISIBLE_DEVICES") == "-1":
        devs = ["cpu"]; res["메모"] = "둘째 줄이 1050 을 주지 않음(남은 기억 부족·다른 1050 일) — CPU 만 잼. 1050 이 빌 때 다시"
    for dev in devs:
        with _Peak(c["uuid"] if c and dev != "cpu" else None) as pk:
            r = fill_file(ip, mp, os.path.join(d, f"결과_{dev}.png"), "재기", grow_n=0, rep=4, only=[dev])
        t = r.get("장당초") or []
        res["길"].append({"길": dev, "됨": r.get("됨"), "장치": r.get("장치"), "까닭": r.get("까닭") or r.get("까닭들"),
                         "세션초": r.get("세션초"), "첫장초": t[0] if t else None, "이어3장평균초": round(sum(t[1:]) / max(1, len(t[1:])), 3) if len(t) > 1 else None,
                         "1050기억_최대MB": pk.vram or None, "1050기억_늘어난MB": (pk.vram - pk.base) if pk.base is not None and pk.vram else None})
    _dump(os.path.join(rec_dir(), "라마메우기_재기.json"), res)
    line = " · ".join(f"{x['길']} {'됨' if x['됨'] else '안됨'} {x.get('장치') or ''} 첫장 {x.get('첫장초')}초 이어 {x.get('이어3장평균초')}초 기억 {x.get('1050기억_늘어난MB')}MB" for x in res["길"])
    log("재기 " + line); print(line)
    shutil.rmtree(d, ignore_errors=True); return 0


# ───────────────────────── 자체검사(모델 없이) ─────────────────────────
class _FakeIn:
    def __init__(self, n, s): self.name, self.shape = n, s


class _FakeSess:
    """LaMa 흉내: 가림 자리를 둘레 평균 색으로(값 범위 0~255 출력) — 자르기·꼴·붙이기만 본다."""
    def get_inputs(self): return [_FakeIn("image", [1, 3, 512, 512]), _FakeIn("mask", [1, 1, 512, 512])]

    def run(self, _, feed):
        import numpy as np
        x, m = feed["image"][0], feed["mask"][0, 0]
        keep = m < 0.5; mean = x[:, keep].mean(1) if keep.any() else np.zeros(3)
        y = np.where(m[None] > 0.5, mean[:, None, None], x) * 255.0
        return [y[None].astype(np.float32)]


def selftest():
    import numpy as np
    from PIL import Image
    bad = []

    def must(c, m): print(("통과 " if c else "실패 ") + m, flush=True); c or bad.append(m)
    d = tempfile.mkdtemp(prefix="라마검사_"); os.environ["JJ_ART"] = d
    rgb = np.full((600, 900, 3), (200, 210, 220), np.uint8); rgb[:, ::40] = (30, 30, 30)
    m = np.zeros((600, 900), bool); m[200:420, 380:470] = True
    b = crop_box(m, 0.35, 900, 600)
    must(b[0] <= 380 and b[2] >= 470 and b[1] <= 200 and b[3] >= 420 and b[2] <= 900 and b[3] <= 600, f"조각 상자가 가림을 품고 그림 안 ({b})")
    o = run_lama(_FakeSess(), rgb, m)
    must(o.shape == rgb.shape and (o[~_grow(m, 3)] == rgb[~_grow(m, 3)]).all(), "가림 밖(가장자리 3화소 너머)은 한 화소도 안 바뀜")
    must(abs(int(o[300, 420].astype(int).sum()) - int(rgb[300, 420].astype(int).sum())) < 60, f"가림 안은 둘레 값으로 메워짐({o[300, 420]})")
    must((run_lama(_FakeSess(), rgb, np.zeros_like(m)) == rgb).all(), "가림이 없으면 그대로")
    must(_io(_FakeSess()) == ("image", "mask"), "입력 이름을 꼴로 가림")
    # 스위치 · 모델 없음 → 물러섬
    S = dict(DEFAULT); S["켬"] = True
    must(not enabled("밑그림메우기", S), "모델 파일이 없으면 켜도 거짓(부른 쪽이 예전 동작)")
    must(not enabled("밑그림메우기", dict(DEFAULT)), "기본값은 꺼짐")
    ip, mp = os.path.join(d, "a.png"), os.path.join(d, "m.png"); Image.fromarray(rgb).save(ip); Image.fromarray((m * 255).astype(np.uint8)).save(mp)
    r = fill_file(ip, mp, os.path.join(d, "o.png"), S=S)
    must(not r["됨"] and "모델 없음" in r["까닭"], f"모델 없으면 됨 거짓 + 까닭 ({r['까닭'][:40]})")
    # 1050 잠금: 살아 있는 잠금 → 못 잡음, 죽은 잠금 → 치우고 잡음
    os.makedirs(rec_dir(), exist_ok=True)
    _dump(lock_path(), {"pid": os.getpid(), "시각초": time.time()})
    with Lock1050(0) as L: must(not L.got, "살아 있는 1050 잠금이 있으면 못 잡음(→ CPU)")
    must(lock_alive(), "둘째 줄이 볼 잠금 살아 있음")
    _dump(lock_path(), {"pid": 999999, "시각초": time.time()})
    with Lock1050(0) as L: must(L.got and lock_alive(), "죽은 잠금은 치우고 잡음")
    must(not os.path.exists(lock_path()), "끝나면 잠금 풂")
    os.makedirs(os.path.join(d, "둘째요청"), exist_ok=True)
    _dump(os.path.join(d, "둘째요청", "진행중.json"), {"줄": "1050", "pid": os.getpid(), "환경": {"CUDA_VISIBLE_DEVICES": "GPU-x"}})
    with Lock1050(0) as L: must(not L.got and "둘째 줄" in L.why, "둘째 줄이 1050 일 중이면 안 잡음")
    # 가짜 모델로 자식 프로세스 전체 흐름(CPU 길) — onnxruntime 이 있을 때만
    try:
        import onnxruntime  # noqa: F401
        print("참고 onnxruntime 있음 — 실제 모델 시험은 대표 컴퓨터에서 「재기」")
    except ImportError: print("참고 onnxruntime 없음(샌드박스) — 자식 흐름은 대표 컴퓨터 「재기」로 확인")
    shutil.rmtree(d, ignore_errors=True)
    print("시험", "전부 통과" if not bad else f"실패 {len(bad)}: {bad}"); return 1 if bad else 0


def _grow(m, n):
    m = m.copy()
    for _ in range(n):
        g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; m = g
    return m


def main(a):
    if not a: print(__doc__); return 2
    c = a[0]
    if c == "자체검사": return selftest()
    if c == "메우기" and len(a) >= 4: return _child_fill(a)
    if c == "설치": return install()
    if c == "재기": return measure(a)
    if c == "장치":
        print(json.dumps({"1050": card_1050(), "DXGI": dxgi_adapters(), "본파이썬_공급자": _providers(sys.executable), "dml_파이썬": dml_python(),
                          "1050잠금": lock_alive(), "설정": settings()}, ensure_ascii=False)); return 0
    print(__doc__); return 2


if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except SystemExit: raise
    except Exception as e:
        log(f"오류 {type(e).__name__} {e}"); print(f"오류 {type(e).__name__} {e}"); sys.exit(1)
