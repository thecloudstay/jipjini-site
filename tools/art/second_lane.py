# -*- coding: utf-8 -*-
r"""둘째 줄 — 본 줄(RTX 3060 12GB, 그림 그리기)과 동시에 돌면서 방해하지 않는 일을 GTX 1050 과 처리 장치(CPU)에 맡긴다.

2026-12-01 대표 「내 컴퓨터 자원을 24시간 365일 꽉 채워 돌릴 것」 — 상비 대장에 1050 일이 하나도 없고, 그림 그리는 동안 처리 장치도 대부분 놀았다.
작업 스케줄러 「미술팀\둘째줄」이 5분마다 창 없이(pythonw) 깨운다. art_jobs.py(본 줄)는 건드리지 않는다.

  pythonw second_lane.py              ← 한 번 보고 끝남(진행 중이 없으면 요청 하나를 창 없이 띄움)
  python  second_lane.py 상태         ← 줄에 남은 요청·진행 중·장치 측정·최근 끝난 작업
  python  second_lane.py 장치         ← 지금 고를 그래픽 카드(이름·기억 용량·남은 용량)
  python  second_lane.py 자체검사     ← 임시 폴더로 흉내(대표 컴퓨터·그래픽 카드 없이)
  (내부) second_lane.py 돌기 <이름>   ← 요청 하나를 실제로 돌리는 쪽. 끝나면 다음 요청을 바로 띄움

요청: D:\art_train\둘째요청\<이름>.json   예) {"작업": "채점", "회차": "설정_sae", "단계": "완성"}
  공통 칸: "먼저": true(맨 앞) · "있어야": "결과/설정_sae/완성/*.png"(작업 폴더 기준 글롭 — 없으면 건너뛰고 다음 요청)
          · "최소장수": 그 글롭이 이만큼 모여야 시작 · "한도분": 이 분을 넘기면 끊음(기본은 종류별)
          · "차례": [요청, 요청, …] 여러 작은 일을 한 요청으로 차례대로
줄 나눔(장치는 실행 때 정함 — 번호를 박지 않음)
  처리 장치만 : 움직임영상 · 입체배치(3D 세트·각도 시험) · 검사일괄 · 붙임그림 · 영상인코딩 · 인쇄물 · 하늘 · 윤곽 · 모델받기 · 라마설치 · 사람결함설치 · 사람결함시험
  1050       : 채점(꼬리표 모델 wd-vit-tagger-v3) · 깊이(Depth Anything V2 Small) · 확대(Real-ESRGAN 애니 6B) · 얼굴(face_yolov8m) · 라마재기
               라마 메우기(컷그리기요청 안에서 잠깐)가 <작업폴더>\기록\그래픽1050.lock 을 쥐고 있으면 1050 일도 처리 장치로 돈다(겹치지 않게).
               nvidia-smi 로 이름에 「1050」이 든 카드(없으면 둘 이상일 때 기억 용량이 가장 작은 카드)를 골라 그 카드의 고유번호(UUID)만
               CUDA_VISIBLE_DEVICES 로 보이게 한다. 남은 기억 용량이 일감 필요량 + 여유 300MB 보다 작으면 처리 장치로 내려 돈다.
  본 줄 전용  : 그리기·큐원·학습·인물학습·영상(완 2.2)·움직임판·회차·묶음·첫시험 → 둘째 줄에 오면 불량으로 빼고 「본 줄로」 기록
본 줄을 느리게 하지 않는 장치
  처리 장치 일은 「유휴」 우선순위(IDLE_PRIORITY_CLASS), 1050 일은 「보통 아래」(1050 에 일을 대 주는 몫만). 계산 줄 수는 코어 수 − 2.
  본체 남은 메모리가 3GB 아래면 시작하지 않고 기다림(큐원·영상 모델이 본체 메모리를 크게 씀). 게임 중이면 본 줄과 같이 쉼.
기록: 둘째요청\기록\<이름>.txt(작업 출력) · 둘째요청\끝난작업.jsonl(장치·걸린 시간·결과 코드·산출 수) · 둘째요청\실행기록.txt(깨울 때마다 한 줄, 2000줄)
잠금: 둘째요청\잠금.lock(깨우기 겹침 막기, 10분 지나면 죽은 잠금) · 진행중.json(한 번에 하나 — 돌리는 쪽이 살아 있으면 새로 안 띄움)
인증 키·비밀값은 다루지 않는다. 표준 라이브러리만 쓴다(일감 도구는 그림 프로그램의 파이썬으로 따로 띄움).
"""
import glob, json, os, re, shutil, subprocess, sys, time

ART = os.environ.get("JJ_ART", r"D:\art_train")
CODE = os.path.dirname(os.path.abspath(__file__))
EPY = os.environ.get("JJ_EPY", r"C:\comfy\ComfyUI_windows_portable\python_embeded\python.exe")
WIN = os.name == "nt"
NOWIN = 0x08000000                     # CREATE_NO_WINDOW
DETACH = 0x00000008 | 0x00000200       # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
IDLE, BELOW = 0x00000040, 0x00004000   # 우선순위: 유휴 · 보통 아래
LOCK_STALE = 600
MIN_RAM_MB = 3072
GPU_MARGIN_MB = 300
SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,60}$")
PART = re.compile(r"^[0-9A-Za-z가-힣_\-\.\*]{1,80}$")
MAIN_ONLY = {"그리기", "큐원", "학습", "인물학습", "영상", "움직임판", "회차", "묶음", "묶음다시", "묶음주문", "첫시험", "학습자료", "그림프로그램점검"}


def paths(art=None):
    a = art or ART; L = os.path.join(a, "둘째요청")
    return {"art": a, "lane": L, "done": os.path.join(L, "끝"), "bad": os.path.join(L, "불량"), "logs": os.path.join(L, "기록"),
            "running": os.path.join(L, "진행중.json"), "lock": os.path.join(L, "잠금.lock"), "jsonl": os.path.join(L, "끝난작업.jsonl"),
            "runlog": os.path.join(L, "실행기록.txt"), "state": os.path.join(L, "상태.json")}


def _now(): return time.strftime("%Y-%m-%d %H:%M:%S")


def _append(p, line):
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f: f.write(_now() + " " + line + "\n")
    except Exception: pass


def _trim(p, keep=2000):
    try:
        if os.path.getsize(p) < 400_000: return
        lines = open(p, encoding="utf-8", errors="replace").read().splitlines()[-keep:]
        open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    except Exception: pass


def _jload(p, d=None):
    try: return json.load(open(p, encoding="utf-8-sig"))
    except Exception: return d


def _jsave(p, j):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"; json.dump(j, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, p)


# ───────────────────────── 장치 재기 ─────────────────────────
def parse_smi(text):
    """nvidia-smi --query-gpu=index,uuid,name,memory.total,memory.used --format=csv,noheader,nounits → 카드 목록."""
    out = []
    for ln in (text or "").strip().splitlines():
        c = [x.strip() for x in ln.split(",")]
        if len(c) < 5: continue
        try: out.append({"번호": int(c[0]), "uuid": c[1], "이름": c[2], "전체MB": int(float(c[3])), "쓰는MB": int(float(c[4]))})
        except ValueError: continue
    return out


def smi_text():
    try:
        return subprocess.run(["nvidia-smi", "--query-gpu=index,uuid,name,memory.total,memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=20, creationflags=NOWIN if WIN else 0).stdout
    except Exception: return ""


def pick_small(cards):
    """둘째 줄 카드: 이름에 1050 이 든 카드, 없으면 둘 이상일 때 기억 용량이 가장 작은 카드. 하나뿐이면(본 줄 카드) None."""
    for c in cards:
        if "1050" in c["이름"]: return c
    # 12-13: 설정\카드배치.json 의 「그림」·「큐원」 카드는 둘째 줄이 집지 않는다(1050 자리에 새 3060 을 꽂아도 안 겹침)
    try: 배치 = json.load(open(os.path.join(r"D:\art_train", "설정", "카드배치.json"), encoding="utf-8-sig"))
    except Exception: 배치 = {}
    if len(cards) < 2: return None
    if 배치.get("그림") or 배치.get("큐원"):
        남 = [c for c in cards if c["uuid"] not in (배치.get("그림"), 배치.get("큐원"))]
        return min(남, key=lambda c: c["전체MB"]) if 남 else None
    if len(cards) >= 2: return min(cards, key=lambda c: c["전체MB"])
    return None


def free_ram_mb():
    try:
        if WIN:
            import ctypes
            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = MS(); m.dwLength = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return int(m.ullAvailPhys / 2**20)
        for ln in open("/proc/meminfo"):
            if ln.startswith("MemAvailable:"): return int(ln.split()[1]) // 1024
    except Exception: pass
    return None


def lama_lock_alive(art=None):
    r"""라마메우기(컷그리기요청 안에서 1050 을 잠깐 씀)가 쥔 1050 잠금 <작업폴더>\기록\그래픽1050.lock 이 살아 있나(주인 pid 살아 있고 15분 안)."""
    j = _jload(os.path.join(art or ART, "기록", "그래픽1050.lock"))
    return bool(isinstance(j, dict) and _alive(j.get("pid")) and time.time() - float(j.get("시각초") or 0) < 900)


def device_for(kind, need_mb, cards, art=None):
    """→ (환경 덧붙임, 장치 글, 우선순위 깃발)."""
    th = str(max(1, (os.cpu_count() or 4) - 2))
    env = {"OMP_NUM_THREADS": th, "MKL_NUM_THREADS": th, "OPENBLAS_NUM_THREADS": th, "NUMEXPR_NUM_THREADS": th, "JJ_THREADS": th,
           "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1", "JJ_LANE": "둘째"}
    cpu = dict(env, CUDA_VISIBLE_DEVICES="-1", JJ_DEVICE="cpu", JJ_TAGGER_GPU="0")
    if kind != "1050": return cpu, "처리 장치", IDLE
    c = pick_small(cards)
    if not c: return cpu, "처리 장치(1050 못 찾음)", IDLE
    if lama_lock_alive(art): return cpu, "처리 장치(1050 을 라마 메우기가 쓰는 중 — 그래픽1050.lock)", IDLE
    free = c["전체MB"] - c["쓰는MB"]
    if free < need_mb + GPU_MARGIN_MB:
        return cpu, f"처리 장치({c['이름']} 남은 {free}MB < 필요 {need_mb}+{GPU_MARGIN_MB}MB)", IDLE
    # 장치 고유번호로 고르므로 번호 차례(빠른 차례·PCI 차례)가 바뀌어도 같은 카드. 보이는 카드는 하나라 안쪽 번호는 0
    return dict(env, CUDA_DEVICE_ORDER="PCI_BUS_ID", CUDA_VISIBLE_DEVICES=c["uuid"], JJ_DEVICE="cuda", JJ_TAGGER_GPU="0"), \
        f"{c['이름']}(전체 {c['전체MB']}MB·남은 {free}MB)", BELOW


# ───────────────────────── 일감 표 ─────────────────────────
def _name(v):
    v = str(v or "")
    if not SAFE.match(v): raise ValueError(f"이름 형식 아님: {v[:40]}")
    return v


def _rel(P, v, must=False):
    """작업 폴더 기준 상대 경로 → 절대 경로. 작업 폴더 밖·「..」 은 막음."""
    s = str(v or "").replace("\\", "/").strip("/")
    parts = [x for x in s.split("/") if x]
    if not parts or any(x in (".", "..") or not PART.match(x) for x in parts): raise ValueError(f"경로 형식 아님: {s[:60]}")
    p = os.path.join(P["art"], *parts)
    if must and not os.path.exists(p): raise ValueError(f"없음: {s}")
    return p


def _py(*a): return [EPY if os.path.exists(EPY) else sys.executable, "-u"] + [str(x) for x in a]
def _tool(n): return os.path.join(CODE, "도구", n + ".py")
def _code(n): return os.path.join(CODE, n)


def _b_score(j, P):
    rn, st = _name(j.get("회차")), _name(j.get("단계") or "완성")
    return _py(_code("scorer.py"), rn, st), os.path.join(P["art"], "결과", rn)

def _b_depth(mode):
    def b(j, P):
        src, dst = _rel(P, j.get("입력"), True), _rel(P, j.get("출력"))
        return _py(_tool("깊이윤곽"), mode, src, dst), dst
    return b

def _b_up(j, P):
    src, dst = _rel(P, j.get("입력"), True), _rel(P, j.get("출력"))
    return _py(_tool("작은확대"), src, dst, str(int(j.get("배", 2)))), dst

def _b_face(j, P):
    src = _rel(P, j.get("입력"), True)
    return _py(_tool("얼굴찾기"), src), src

def _b_motion(j, P):
    rn = _name(j.get("회차")); return _py(_code("layer_motion.py"), "영상", rn), os.path.join(P["art"], "결과", rn + "_평가용")

def _b_scene(j, P):
    src, dst = _rel(P, j.get("배치"), True), _rel(P, j.get("출력"))
    cmd = _py(_code("scene3d_bg.py"), src, dst)
    if j.get("장"): cmd += ["--장", ",".join(_name(x) for x in j["장"])]
    if j.get("야외"): cmd += ["--야외"]
    return cmd, dst

def _b_check(j, P):
    what = j.get("폴더") or "전체"
    if what != "전체": _rel(P, os.path.join("결과", what), True)
    return _py(_tool("검사일괄"), what, _name(j.get("단계") or "완성"), str(int(j.get("한도분", 50)) - 5)), os.path.join(P["art"], "결과")

def _b_sheet(j, P):
    out = _rel(P, j.get("출력"))
    if j.get("폴더"): _rel(P, j["폴더"])
    if j.get("고름") and not re.match(r"^[0-9A-Za-z가-힣_\-\.\*]{1,40}$", str(j["고름"])): raise ValueError("고름 형식 아님")
    arg = json.dumps({k: v for k, v in j.items() if not k.startswith("_") and k not in ("작업", "있어야", "최소장수", "한도분", "먼저")}, ensure_ascii=False)
    return _py(_tool("붙임그림"), arg), os.path.dirname(out)

def _b_enc(j, P):
    src, dst = _rel(P, j.get("입력"), True), _rel(P, j.get("출력"))
    return _py(_tool("영상묶기"), src, dst, str(int(j.get("초당칸", 24)))), os.path.dirname(dst)

def _b_sky(j, P):
    dst = _rel(P, j.get("출력")); cmd = _py(_code("sky_gen.py"), "그리기", "--출력", dst)
    for k in ("시간대", "날씨", "방위", "화각", "올려보기", "크기", "씨앗", "날짜"):
        if k in j:
            v = str(j[k])
            if not re.match(r"^[0-9A-Za-z가-힣_\-\.x]{1,20}$", v): raise ValueError(f"{k} 형식 아님")
            cmd += ["--" + k, v]
    return cmd, os.path.dirname(dst)

def _b_print(j, P):
    root = os.path.abspath(os.path.join(CODE, "..", ".."))
    rn = _name(j.get("화") or "s01L")
    if not os.path.exists(os.path.join(root, "art", "인쇄물", rn + "_글.json")):
        raise ValueError(f"인쇄물 글 파일이 코드 두 단계 위 art\\인쇄물\\{rn}_글.json 에 없음(저장소 사본이 있어야 함)")
    cmd = _py(_code("print_gen.py"), "찍기", "--화", rn)
    if j.get("말"): cmd += ["--말", _name(j["말"])]
    return cmd, os.path.join(root, "art", "인쇄물", rn)

def _b_lama(what):
    def b(j, P): return _py(_tool("라마메우기"), what), os.path.join(P["art"], "모델", "라마")
    return b

def _b_hadm(what):
    def b(j, P):
        cmd = _py(_tool("사람결함시험"), what)
        if what == "시험" and j.get("회차"): cmd.append(_name(j["회차"]))
        if what == "시험" and j.get("장치") in ("자동", "cpu"): cmd += ["--장치", j["장치"]]
        return cmd, os.path.join(P["art"], "기록", "사람결함시험")
    return b

def _b_models(j, P):
    return _py(_tool("둘째모델받기")), os.path.join(P["art"], "모델")


# 작업 → (줄, 1050 필요 MB, 기본 한도분, 만드는 함수)
JOBS = {
    "채점": ("1050", 1500, 60, _b_score),
    "깊이": ("1050", 900, 120, _b_depth("깊이")),
    "확대": ("1050", 1000, 180, _b_up),
    "얼굴": ("1050", 900, 60, _b_face),
    "윤곽": ("처리", 0, 60, _b_depth("윤곽")),
    "움직임영상": ("처리", 0, 120, _b_motion),
    "입체배치": ("처리", 0, 60, _b_scene),
    "검사일괄": ("처리", 0, 55, _b_check),
    "붙임그림": ("처리", 0, 30, _b_sheet),
    "영상인코딩": ("처리", 0, 60, _b_enc),
    "하늘": ("처리", 0, 10, _b_sky),
    "인쇄물": ("처리", 0, 30, _b_print),
    "모델받기": ("처리", 0, 60, _b_models),
    "라마설치": ("처리", 0, 60, _b_lama("설치")),     # 2026-12-01 라마 메우기 모델(약 200MB)·DML 따로 환경 — 그래픽 카드 안 씀
    "라마재기": ("1050", 1700, 20, _b_lama("재기")),  # 1050·DML·CPU 길마다 한 장 초·기억 → 기록\라마메우기_재기.json
    "사람결함설치": ("처리", 0, 240, _b_hadm("설치")),   # 물방울 검출(HADM) 시험 환경 — 토치 약 2.4GB·무게 2개
    "사람결함시험": ("처리", 0, 120, _b_hadm("시험")),   # CPU 로 돎. 3060 은 그림 줄이 쉬고 비었을 때만 자식이 씀(그림 줄 시작하면 즉시 끊음)
}


def plan(j, P):
    """요청 → {"줄", "필요MB", "한도분", "명령": [(명령, 산출 폴더)]}. 못 하면 ValueError(까닭)."""
    if not isinstance(j, dict) or not j.get("작업"): raise ValueError("읽을 수 없음·「작업」 없음")
    w = j["작업"]
    if w == "차례":
        subs = j.get("차례") or []
        if not subs or len(subs) > 200: raise ValueError("차례가 비었거나 200개 넘음")
        ps = []
        for s in subs:
            if isinstance(s, dict) and s.get("작업") == "차례": raise ValueError("차례 안에 차례는 안 됨")
            ps.append(plan(dict(s, _요청파일=j.get("_요청파일")), P))
        kind = "1050" if any(p["줄"] == "1050" for p in ps) else "처리"
        return {"줄": kind, "필요MB": max(p["필요MB"] for p in ps), "한도분": int(j.get("한도분") or min(600, sum(p["한도분"] for p in ps))),
                "명령": [c for p in ps for c in p["명령"]]}
    if w in MAIN_ONLY: raise ValueError(f"「{w}」는 본 줄(RTX 3060) 전용 — 본 줄 요청 폴더(요청\\)로")
    if w not in JOBS: raise ValueError(f"허용되지 않은 작업 「{w}」")
    kind, need, lim, build = JOBS[w]
    cmd, out = build(j, P)
    return {"줄": kind, "필요MB": need, "한도분": int(j.get("한도분") or lim), "명령": [(cmd, out)]}


# ───────────────────────── 줄 보기(5분마다) ─────────────────────────
def queue(P):
    try: names = [f for f in os.listdir(P["lane"]) if f.endswith(".json") and f not in ("진행중.json", "상태.json")]
    except FileNotFoundError: return []
    def key(f):
        j = _jload(os.path.join(P["lane"], f), {}) or {}
        try: t = os.path.getmtime(os.path.join(P["lane"], f))
        except OSError: t = 0
        return (0 if j.get("먼저") else 1, t, f)
    return sorted(names, key=key)


def _ready(j, P):
    pat = j.get("있어야")
    if not pat: return True, ""
    try: g = _rel(P, pat)
    except ValueError as e: return True, ""     # 형식 오류는 plan 에서 불량 처리
    n = len(glob.glob(g)); need = int(j.get("최소장수") or 1)
    return n >= need, f"「{pat}」 {n}/{need}"


def _bad(P, name, why):
    os.makedirs(P["bad"], exist_ok=True)
    try: shutil.move(os.path.join(P["lane"], name), os.path.join(P["bad"], name))
    except Exception: pass
    _append(P["runlog"], f"불량 빼냄 {name} — {why}")


def _alive(pid):
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if WIN:
        try:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)
            if not h: return False
            code = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
            return bool(ok) and code.value == 259
        except Exception: return False
    try:
        os.kill(pid, 0)
        try:   # 끝났지만 거두지 않은 자식(좀비)은 죽은 것으로
            st = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0]
            return st != "Z"
        except Exception: return True
    except Exception: return False


def _kill_tree(pid):
    try:
        if WIN:
            subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"], capture_output=True, timeout=30, creationflags=NOWIN)
        else:
            import signal
            try: os.killpg(int(pid), signal.SIGKILL)
            except Exception: os.kill(int(pid), signal.SIGKILL)
    except Exception: pass


def _spawn_runner(P, name, prio):
    args = [sys.executable, os.path.abspath(__file__), "돌기", name]
    env = dict(os.environ, JJ_ART=P["art"])
    if WIN:
        pr = subprocess.Popen(args, cwd=CODE, env=env, creationflags=DETACH | NOWIN | prio, close_fds=True,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        pr = subprocess.Popen(args, cwd=CODE, env=env, start_new_session=True, close_fds=True,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return pr.pid


def _game_rest(P):
    if os.path.exists(os.path.join(P["art"], "게임중에도_그림.txt")): return False
    try:
        sys.path.insert(0, CODE); import game_check
        return bool(game_check.flag_on())
    except Exception: return False


def tick(P, spawn=None, cards=None, ram=None):
    """한 번 보고 → 결과 글. 진행 중이 없고 자원이 되면 요청 하나를 띄움."""
    for k in ("lane", "done", "logs"): os.makedirs(P[k], exist_ok=True)
    r = _jload(P["running"])
    if r is not None:
        lim = float(r.get("한도분", 120)) * 60 + 600
        if _alive(r.get("pid")):
            if time.time() - float(r.get("시작초", time.time())) <= lim: return f"진행 중 {r.get('이름')} ({r.get('장치')})"
            _kill_tree(r["pid"]); r["정리"] = "한도를 10분 넘겨 돌리는 쪽째 끝냄"
        else: r.setdefault("정리", "돌리는 쪽이 기록 없이 끝남(꺼짐·재부팅)")
        r["끝난때"] = _now(); r.pop("환경", None)
        _append_jsonl(P, r)
        try: os.remove(P["running"])
        except Exception: pass
    if _game_rest(P): return "게임 중이라 쉼"
    ram = free_ram_mb() if ram is None else ram
    if ram is not None and ram < MIN_RAM_MB: return f"본체 남은 메모리 {ram}MB < {MIN_RAM_MB}MB — 본 줄 우선, 기다림"
    waits = []
    for name in queue(P):
        p = os.path.join(P["lane"], name)
        j = _jload(p)
        if not isinstance(j, dict): _bad(P, name, "읽을 수 없음"); continue
        ok, why = _ready(j, P)
        if not ok: waits.append(f"{name}({why})"); continue
        base = name[:-5]
        dst = os.path.join(P["done"], name)
        try:
            pl = plan(dict(j, _요청파일=dst), P)
        except (ValueError, KeyError, TypeError) as e:
            _bad(P, name, str(e)); continue
        if cards is None: cards = parse_smi(smi_text())
        env, dev, prio = device_for(pl["줄"], pl["필요MB"], cards, P["art"])
        if os.path.exists(dst): os.remove(dst)
        shutil.move(p, dst)
        rec = {"이름": base, "요청": j, "줄": pl["줄"], "장치": dev, "한도분": pl["한도분"], "시작": _now(), "시작초": time.time(),
               "환경": env, "우선순위": prio, "pid": 0}
        _jsave(P["running"], rec)
        pid = (spawn or _spawn_runner)(P, base, prio)
        rec["pid"] = pid; _jsave(P["running"], rec)
        return f"시작 {base} · {pl['줄']} 줄 · {dev}"
    if waits:
        st = _jload(P["state"], {}) or {}
        if st.get("기다림") != waits[:5]:
            st["기다림"] = waits[:5]; _jsave(P["state"], st); _append(P["runlog"], "조건 기다림: " + ", ".join(waits[:5]))
        return f"조건 기다림 {len(waits)}건"
    return "줄 비었음"


def _append_jsonl(P, r):
    try:
        with open(P["jsonl"], "a", encoding="utf-8") as f: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    except Exception: pass


def _count_new(out, t0):
    n = 0
    for root, _, files in os.walk(out) if out and os.path.isdir(out) else []:
        for f in files:
            try:
                if os.path.getmtime(os.path.join(root, f)) >= t0 - 1: n += 1
            except OSError: pass
    return n


def run_job(P, name, chain=True):
    """요청 하나를 돌림(돌기). 끝나면 기록을 남기고 진행중.json 을 지우고 다음을 띄움."""
    r = _jload(P["running"], {}) or {}
    if r.get("이름") != name: return "진행중.json 이 이 요청이 아님"
    r["pid"] = os.getpid(); _jsave(P["running"], r)
    j = _jload(os.path.join(P["done"], name + ".json"), {}) or {}
    pl = plan(dict(j, _요청파일=os.path.join(P["done"], name + ".json")), P)
    env = dict(os.environ, **(r.get("환경") or {}))
    deadline = time.time() + pl["한도분"] * 60
    lf = open(os.path.join(P["logs"], name + ".txt"), "a", encoding="utf-8")
    lf.write(f"=== {_now()} 시작 {json.dumps(j, ensure_ascii=False)} · 장치 {r.get('장치')}\n"); lf.flush()
    codes, made, why = [], 0, ""
    for cmd, out in pl["명령"]:
        t0 = time.time()
        lf.write(f"--- {_now()} {' '.join(os.path.basename(c) if i < 2 else c for i, c in enumerate(cmd))}\n"); lf.flush()
        kw = dict(cwd=CODE, env=env, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, close_fds=True)
        if WIN: kw["creationflags"] = NOWIN | int(r.get("우선순위") or IDLE)
        else: kw["start_new_session"] = True
        pr = subprocess.Popen(cmd, **kw)
        try: code = pr.wait(timeout=max(5, deadline - time.time()))
        except subprocess.TimeoutExpired:
            _kill_tree(pr.pid); pr.wait(30); code = -9; why = f"한도 {pl['한도분']}분 넘겨 끊음"
        codes.append(code); made += _count_new(out, t0)
        if code == -9: break
    lf.write(f"=== {_now()} 끝 결과 코드 {codes} · 새 파일 {made}개 {why}\n"); lf.close()
    verdict = "성공" if codes and all(c == 0 for c in codes) and made > 0 else ("산출 없음" if codes and all(c == 0 for c in codes) else "실패")
    r.update({"끝난때": _now(), "걸린초": round(time.time() - float(r.get("시작초", time.time())), 1), "결과코드": codes,
              "새파일": made, "판정": verdict, "정리": why or verdict})
    r.pop("환경", None)
    _append_jsonl(P, r)
    try: os.remove(P["running"])
    except Exception: pass
    _append(P["runlog"], f"끝 {name} · {verdict} · {r['걸린초']:.0f}초 · 새 파일 {made}개 · {r.get('장치')}")
    if chain: return run(P["art"])     # 5분을 기다리지 않고 다음 요청
    return verdict


def run(art=None, **kw):
    P = paths(art); os.makedirs(P["lane"], exist_ok=True)
    try:
        if os.path.exists(P["lock"]) and time.time() - os.path.getmtime(P["lock"]) > LOCK_STALE: os.remove(P["lock"])
        fd = os.open(P["lock"], os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd)
    except FileExistsError:
        _append(P["runlog"], "다른 둘째 줄 실행이 보는 중 — 끝냄"); return "다른 실행이 보는 중"
    try:
        try: res = tick(P, **kw)
        except Exception as e: res = f"오류 {type(e).__name__}: {str(e)[:200]}"
        _append(P["runlog"], res); _trim(P["runlog"])
        return res
    finally:
        try: os.remove(P["lock"])
        except Exception: pass


def status(art=None):
    P = paths(art); q = queue(P)
    print(f"둘째 줄 요청 {len(q)}개"); [print("  ", n) for n in q[:40]]
    r = _jload(P["running"])
    print("진행 중:", (f"{r.get('이름')} · {r.get('장치')} · {r.get('시작')}" if r else "없음"))
    cards = parse_smi(smi_text()); c = pick_small(cards)
    print("둘째 줄 카드:", (f"{c['이름']} 전체 {c['전체MB']}MB 쓰는 {c['쓰는MB']}MB" if c else "없음(처리 장치만)"), "· 본체 남은 메모리", free_ram_mb(), "MB")
    try:
        for ln in open(P["jsonl"], encoding="utf-8").read().splitlines()[-8:]:
            x = json.loads(ln); print(f"  {x.get('끝난때')} {x.get('이름')} {x.get('판정') or x.get('정리')} {x.get('걸린초', '')}초 {x.get('장치')}")
    except Exception: pass


# ───────────────────────── 자체 검사 ─────────────────────────
def self_test():
    import tempfile, threading
    global EPY
    ok = True
    def must(c, m):
        nonlocal ok; print(("  통과 " if c else "  실패 ") + m); ok = ok and bool(c)
    d = tempfile.mkdtemp(prefix="lane2_"); P = paths(d); os.makedirs(P["lane"])
    w = lambda n, j: json.dump(j, open(os.path.join(P["lane"], n), "w", encoding="utf-8"), ensure_ascii=False)
    SMI = ("0, GPU-aaaa, NVIDIA GeForce RTX 3060, 12288, 9000\n1, GPU-bbbb, NVIDIA GeForce GTX 1050, 2048, 120\n")
    cards = parse_smi(SMI)
    must(pick_small(cards)["uuid"] == "GPU-bbbb", "nvidia-smi 이름으로 1050 을 고름(번호가 아닌 고유번호)")
    must(pick_small(parse_smi("0, GPU-z, NVIDIA GeForce GTX 1050, 2048, 0\n1, GPU-y, NVIDIA GeForce RTX 3060, 12288, 0"))["uuid"] == "GPU-z", "카드 번호 차례가 바뀌어도 같은 카드")
    must(pick_small(parse_smi("0, GPU-a, NVIDIA GeForce RTX 3060, 12288, 0")) is None, "카드가 3060 하나면 둘째 줄 카드 없음")
    e, dev, pr = device_for("1050", 1500, cards)
    must(e["CUDA_VISIBLE_DEVICES"] == "GPU-bbbb" and e["JJ_TAGGER_GPU"] == "0" and pr == BELOW, "1050 일: 1050 만 보이게·꼬리표 장치 0·보통 아래 우선순위")
    e, dev, pr = device_for("1050", 1900, cards)
    must(e["CUDA_VISIBLE_DEVICES"] == "-1" and "처리 장치" in dev, "1050 남은 용량이 모자라면 처리 장치로 내려 돎(2GB 판)")
    e, dev, pr = device_for("1050", 1500, parse_smi("0, GPU-a, X 3060, 12288, 0\n1, GPU-b, NVIDIA GeForce GTX 1050 Ti, 4096, 3000"))
    must(e["CUDA_VISIBLE_DEVICES"] == "-1", "1050 을 다른 쪽이 쓰는 중(남은 용량 부족)이면 처리 장치")
    e, dev, pr = device_for("처리", 0, cards)
    must(e["CUDA_VISIBLE_DEVICES"] == "-1" and pr == IDLE and int(e["OMP_NUM_THREADS"]) >= 1, "처리 장치 일: 그래픽 카드 숨김·유휴 우선순위·계산 줄 제한")
    os.makedirs(os.path.join(d, "기록"), exist_ok=True); lk = os.path.join(d, "기록", "그래픽1050.lock")
    _jsave(lk, {"pid": os.getpid(), "시각초": time.time(), "누가": "라마메우기"})
    e, dev, pr = device_for("1050", 900, cards, d)
    must(e["CUDA_VISIBLE_DEVICES"] == "-1" and "라마" in dev, "라마 메우기가 1050 잠금을 쥐면 1050 일도 처리 장치(겹치지 않음)")
    _jsave(lk, {"pid": 999999, "시각초": time.time()})
    must(device_for("1050", 900, cards, d)[0]["CUDA_VISIBLE_DEVICES"] == "GPU-bbbb", "죽은 라마 잠금은 무시")
    os.remove(lk)
    must(plan({"작업": "라마재기"}, P)["줄"] == "1050" and plan({"작업": "라마설치"}, P)["줄"] == "처리", "라마설치(처리)·라마재기(1050) 요청")
    must(plan({"작업": "사람결함시험", "회차": "s01L_컷그리기1201_223558"}, P)["명령"][0][0][-2:] == ["시험", "s01L_컷그리기1201_223558"], "사람결함시험 요청(처리 줄)")
    # 불량: 본 줄 전용·모르는 작업·경로 탈출
    w("a_큐원.json", {"작업": "큐원", "회차": "x"}); w("b_모름.json", {"작업": "지우기"}); w("c_탈출.json", {"작업": "깊이", "입력": "../밖", "출력": "x"})
    spawned = []
    sp = lambda P_, n, p: spawned.append((n, p)) or os.getpid()
    r = run(d, spawn=sp, cards=cards, ram=99999)
    must(sorted(os.listdir(P["bad"])) == ["a_큐원.json", "b_모름.json", "c_탈출.json"] and not spawned, "본 줄 전용·모르는 작업·작업 폴더 밖 경로는 불량으로 뺌")
    must("본 줄" in open(P["runlog"], encoding="utf-8").read(), "본 줄 전용 까닭을 기록")
    # 조건 기다림 → 다음 요청, 먼저
    os.makedirs(os.path.join(d, "결과", "설정_x", "완성"))
    w("d_채점.json", {"작업": "채점", "회차": "설정_x", "단계": "완성", "있어야": "결과/설정_x/완성/*.png", "최소장수": 2})
    w("e_하늘.json", {"작업": "하늘", "시간대": "낮", "출력": "하늘/시험.png"})
    w("f_먼저.json", {"작업": "하늘", "시간대": "밤", "출력": "하늘/먼저.png", "먼저": True})
    r = run(d, spawn=sp, cards=cards, ram=99999)
    must(spawned and spawned[-1][0] == "f_먼저", "「먼저」 요청이 맨 앞")
    rr = _jload(P["running"])
    must(rr and rr["줄"] == "처리" and rr["환경"]["CUDA_VISIBLE_DEVICES"] == "-1", "진행중.json 에 줄·장치 환경")
    r = run(d, spawn=sp, cards=cards, ram=99999)
    must(r.startswith("진행 중") and len(spawned) == 1, "진행 중이면 새로 안 띄움(한 번에 하나)")
    open(P["lock"], "w").close()
    must(run(d, spawn=sp, cards=cards, ram=99999) == "다른 실행이 보는 중", "잠금이 있으면 바로 끝남")
    os.utime(P["lock"], (time.time() - LOCK_STALE - 5,) * 2)
    must(run(d, spawn=sp, cards=cards, ram=99999) != "다른 실행이 보는 중", "10분 넘은 죽은 잠금은 치움")
    # 돌리는 쪽이 죽음 → 정리
    rr = _jload(P["running"]); rr["pid"] = 99999999; _jsave(P["running"], rr)
    r = run(d, spawn=sp, cards=cards, ram=99999)
    must("e_하늘" in r and "기록 없이" in open(P["jsonl"], encoding="utf-8").read(), "돌리는 쪽이 죽었으면 기록하고 다음 요청(조건 안 찬 채점은 건너뜀)")
    must(os.path.exists(os.path.join(P["lane"], "d_채점.json")), "조건이 안 찬 요청은 줄에 남음")
    os.remove(P["running"])
    # 메모리 부족이면 기다림
    w("g_하늘.json", {"작업": "하늘", "출력": "하늘/g.png"})
    must("기다림" in run(d, spawn=sp, cards=cards, ram=1000), "본체 남은 메모리가 3GB 아래면 시작 안 함")
    # 조건이 차면 1050 일로 시작
    for i in range(2): open(os.path.join(d, "결과", "설정_x", "완성", f"{i}.png"), "wb").close()
    os.remove(os.path.join(P["lane"], "g_하늘.json"))
    r = run(d, spawn=sp, cards=cards, ram=99999)
    must("d_채점" in r and "1050" in r and _jload(P["running"])["환경"]["CUDA_VISIBLE_DEVICES"] == "GPU-bbbb", "조건이 차면 채점이 1050 으로 시작")
    os.remove(P["running"])
    # 실제 돌리기: 가짜 도구로 산출·한도·차례
    fake = os.path.join(d, "가짜.py")
    open(fake, "w", encoding="utf-8").write("import sys,os,time\nos.makedirs(sys.argv[1],exist_ok=True)\ntime.sleep(float(sys.argv[2]))\nopen(os.path.join(sys.argv[1],'a.txt'),'w').write(os.environ.get('CUDA_VISIBLE_DEVICES',''))\n")
    JOBS["_시험"] = ("처리", 0, 1, lambda j, P_: ([sys.executable, fake, os.path.join(P_["art"], "산출", j["칸"]), str(j.get("초", 0))], os.path.join(P_["art"], "산출", j["칸"])))
    try:
        def go(name, j, lim=None):
            json.dump(j, open(os.path.join(P["done"], name + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
            e, dev, pr = device_for("처리", 0, cards)
            _jsave(P["running"], {"이름": name, "요청": j, "장치": dev, "한도분": 1, "시작초": time.time(), "환경": e, "우선순위": pr})
            return run_job(P, name, chain=False)
        must(go("h", {"작업": "_시험", "칸": "h"}) == "성공" and open(os.path.join(d, "산출", "h", "a.txt")).read() == "-1", "돌리기: 산출 확인·처리 장치 일엔 그래픽 카드 숨김")
        must(not os.path.exists(P["running"]) and '"판정": "성공"' in open(P["jsonl"], encoding="utf-8").read(), "끝나면 진행중.json 지우고 끝난작업.jsonl 에 판정")
        must(go("i", {"작업": "차례", "차례": [{"작업": "_시험", "칸": "i1"}, {"작업": "_시험", "칸": "i2"}]}) == "성공"
             and os.path.exists(os.path.join(d, "산출", "i2", "a.txt")), "차례: 작은 일 여러 개를 한 요청으로")
        JOBS["_시험"] = ("처리", 0, 0.02, JOBS["_시험"][3])
        t = time.time(); v = go("k", {"작업": "_시험", "칸": "k", "초": 30})
        must(v == "실패" and time.time() - t < 20 and "한도" in open(os.path.join(P["logs"], "k.txt"), encoding="utf-8").read(), "한도를 넘기면 끊고 기록")
    finally: JOBS.pop("_시험", None)
    must(plan({"작업": "채점", "회차": "설정_x"}, P)["줄"] == "1050" and plan({"작업": "검사일괄"}, P)["줄"] == "처리", "줄 나눔: 채점=1050, 검사일괄=처리 장치")
    shutil.rmtree(d, ignore_errors=True)
    print("자체 검사", "통과" if ok else "실패")
    return ok


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["자체검사"]: sys.exit(0 if self_test() else 1)
    elif a[:1] == ["상태"]: status()
    elif a[:1] == ["장치"]:
        cs = parse_smi(smi_text()); print(cs); print("둘째 줄 카드:", pick_small(cs))
    elif a[:1] == ["돌기"] and len(a) > 1: run_job(paths(), a[1])
    else: print(run())
