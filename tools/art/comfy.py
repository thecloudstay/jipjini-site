# -*- coding: utf-8 -*-
r"""그림생성 프로그램(컴피유아이) 다루기 — 창 없이 켜기, 작업 넣기, 끝날 때까지 기다리기, 결과 파일 찾기.
노드 입력 이름이 판마다 조금씩 달라서, 켜진 프로그램에 노드 설명(/object_info)을 물어 빠진 필수 입력은 기본값으로 채운다.
"""
import json, os, subprocess, time, urllib.request, uuid

APP = r"C:\comfy\ComfyUI_windows_portable"
PY = os.path.join(APP, "python_embeded", "python.exe")
COMFY = os.path.join(APP, "ComfyUI")
URL = "http://127.0.0.1:8188"
CKPT = "animagine-xl-4.0.safetensors"
UNION = "union_sdxl.safetensors"
NOWIN = 0x08000000 if os.name == "nt" else 0
_info = {}

def _req(path, data=None, timeout=30):
    req = urllib.request.Request(URL + path, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")

def alive():
    try: _req("/system_stats", timeout=3); return True
    except Exception: return False

def start(wait=240):
    """켜져 있지 않으면 창 없이 켠다. 이미 켜져 있으면 그대로 쓴다."""
    if alive(): return True
    if not os.path.exists(PY): print("그림생성 프로그램이 설치되어 있지 않습니다:", PY); return False
    log = open(os.path.join(APP, "자동실행_기록.txt"), "a", encoding="utf-8")
    env = dict(os.environ)
    big = gpu_uuid("big")          # 카드가 둘이면 큰 카드(3060)만 쓴다. 작은 카드(1050)는 평면도 학습 몫
    if big: env["CUDA_VISIBLE_DEVICES"] = big
    subprocess.Popen([PY, "-s", os.path.join(COMFY, "main.py"), "--windows-standalone-build", "--listen", "127.0.0.1",
                      "--port", "8188", "--disable-auto-launch"], cwd=APP, stdout=log, stderr=log, creationflags=NOWIN, env=env)
    t = time.time()
    while time.time() - t < wait:
        if alive(): return True
        time.sleep(3)
    print("그림생성 프로그램이 켜지지 않았습니다. 기록:", os.path.join(APP, "자동실행_기록.txt")); return False

def node_info(cls):
    if cls not in _info:
        try: _info[cls] = _req("/object_info/" + cls).get(cls, {})
        except Exception: _info[cls] = {}
    return _info[cls]

def has_node(cls): return bool(node_info(cls))

def fill(wf):
    """작업도의 노드마다 빠진 필수 입력을 기본값으로 채운다(판 차이 흡수)."""
    for n in wf.values():
        req = (node_info(n["class_type"]).get("input") or {}).get("required") or {}
        for k, spec in req.items():
            if k in n["inputs"]: continue
            typ = spec[0] if spec else None
            opt = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            if isinstance(typ, list) and typ: n["inputs"][k] = typ[0]
            elif "default" in opt: n["inputs"][k] = opt["default"]
    return wf

def wait_alive(wait=300):
    """그림 프로그램이 대답할 때까지 기다린다(모델을 올리느라 잠깐 굳는 일이 있음). 끝내 대답이 없으면 False."""
    t = time.time()
    while time.time() - t < wait:
        if alive(): return True
        time.sleep(5)
    return False

def free():
    """올라가 있는 모델을 내려 메모리를 비운다(읽기 묶음과 그리기 묶음 사이)."""
    try: _req("/free", {"unload_models": True, "free_memory": True}, timeout=60); return True
    except Exception: return False

def log_tail(n=25):
    """그림 프로그램 기록의 끝 n줄(오류 원인을 작업 기록에 같이 남기려고)."""
    try:
        with open(os.path.join(APP, "자동실행_기록.txt"), "rb") as f:
            f.seek(0, 2); f.seek(max(0, f.tell() - 6000)); return "\n".join(f.read().decode("utf-8", "replace").splitlines()[-n:])
    except Exception as e: return "기록을 읽지 못함: " + str(e)[:100]

LAST = {}   # 마지막 run 의 시간 나눔(줄 기다림·실제 실행) — 2026-11-30 두 사람 컷 73초 원인 추적용
def timing(h, t_sent):
    """작업 기록(history)의 상태 메시지 시각(밀리초)으로 줄 기다림·실행 시간을 나눈다. 못 읽으면 빈 값."""
    ts = {}
    for m in ((h or {}).get("status") or {}).get("messages") or []:
        try:
            if isinstance(m, (list, tuple)) and len(m) > 1 and isinstance(m[1], dict) and m[1].get("timestamp"): ts.setdefault(m[0], m[1]["timestamp"] / 1000.0)
        except Exception: pass
    a, b = ts.get("execution_start"), ts.get("execution_success")
    out = {}
    if a: out["줄기다림초"] = round(max(0.0, a - t_sent), 1)
    if a and b: out["실행초"] = round(b - a, 1)
    return out

def run(wf, timeout=1800):
    """작업도를 넣고 끝날 때까지 기다린 뒤, 출력 노드별 결과 목록을 돌려준다.
    2026-11-30: 무거운 모델을 올리는 동안 프로그램이 30초 넘게 대답을 못 해 「timed out」으로 실패한 일이 있어, 기다리는 중의 대답 없음은 실패로 치지 않는다."""
    body = {"prompt": fill(wf), "client_id": uuid.uuid4().hex}
    pid = None
    for _ in range(3):
        try: pid = _req("/prompt", body, timeout=120).get("prompt_id"); break
        except Exception as e:
            if "HTTP Error 4" in str(e): raise
            if not wait_alive(300): raise RuntimeError("그림 프로그램이 대답하지 않음")
    if not pid: raise RuntimeError("작업을 넣지 못함")
    t = time.time()
    while time.time() - t < timeout:
        try: h = _req("/history/" + pid, timeout=60).get(pid)
        except Exception: time.sleep(5); continue
        if h and (h.get("status") or {}).get("completed", True) and h.get("outputs") is not None:
            st = (h.get("status") or {}).get("status_str")
            if st == "error": raise RuntimeError("작업 오류: " + json.dumps(h.get("status"), ensure_ascii=False)[:400])
            LAST.clear(); LAST.update(timing(h, t))
            return h["outputs"]
        time.sleep(1)
    raise TimeoutError("작업 시간이 넘음")

def out_path(item):
    """결과 항목({filename, subfolder, type}) → 실제 파일 경로."""
    base = os.path.join(COMFY, item.get("type", "output"))
    return os.path.join(base, item.get("subfolder", ""), item["filename"])

def to_input(src):
    """그림을 그림생성 프로그램의 입력 폴더로 복사하고, 불러오기 노드에 쓸 이름을 돌려준다."""
    import shutil
    d = os.path.join(COMFY, "input", "jj"); os.makedirs(d, exist_ok=True)
    name = os.path.basename(src); shutil.copyfile(src, os.path.join(d, name))
    return "jj/" + name

def gpu_mem_gb():
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True,
                           text=True, timeout=20, creationflags=NOWIN).stdout.strip().splitlines()
        return max(int(x) for x in o) / 1024 if o else 0
    except Exception:
        return 0

def gpu_uuid(want="big"):
    """카드가 둘 이상이면 메모리가 큰(big)/작은(small) 카드의 고유번호. 하나면 빈 값."""
    try:
        o = subprocess.run(["nvidia-smi", "--query-gpu=memory.total,uuid", "--format=csv,noheader,nounits"], capture_output=True,
                           text=True, timeout=20, creationflags=NOWIN).stdout
        g = sorted((int(a.strip()), b.strip()) for a, b in (l.split(",", 1) for l in o.strip().splitlines() if "," in l))
        # 12-13: 설정\카드배치.json 「그림」 카드가 꽂혀 있으면 big 은 늘 그 카드, 「큐원」 전용 카드는 그림 쪽에서 뺀다(3060 두 장 대비)
        try: 배치 = json.load(open(os.path.join(r"D:\art_train", "설정", "카드배치.json"), encoding="utf-8-sig"))
        except Exception: 배치 = {}
        if want == "big" and 배치.get("그림") in [u for _, u in g]: return 배치["그림"]
        if 배치.get("큐원") in [u for _, u in g]:
            g = [x for x in g if x[1] != 배치["큐원"]]
            return (g[-1] if want == "big" else g[0])[1] if g else ""
        return "" if len(g) < 2 else (g[-1] if want == "big" else g[0])[1]
    except Exception:
        return ""
