# -*- coding: utf-8 -*-
r"""요청 처리기(art_jobs.py) 줄 나눔 규칙 — 2026-12-01 가동률 47.6% 실측 뒤.

까닭: art_jobs 가 일을 한 줄로 하나씩만 돌려, 블렌더 계산(뼈대시험·세트찍기, 처리 장치 위주) 중에는 3060 이 14% 로 놀고,
      3060 으로 그릴 때는 블렌더 일이 기다렸다. 일이 쓰는 자원이 다르면 동시에, 같으면 하나씩.

줄 세 개(줄마다 한 번에 하나)
  그림   : RTX 3060 을 쓰는 일 전부(그리기·학습·영상·큐원·채점·묶음·회차 …). 진행 표시는 예전 그대로 요청\진행중.json
           (관제창·배달부·상비 일감 공급·자원순찰이 이 파일을 보므로 이름을 바꾸지 않는다)
  계산   : 블렌더·처리 장치 위주(실행 → 뼈대시험·세트찍기 …). 진행 표시 요청\줄\계산.json
  가벼운 : 받기·설치·조사(네트워크·디스크). 진행 표시 요청\줄\가벼운.json
  1050 을 쓰는 일(꼬리표 채점·깊이·확대·얼굴)은 이미 둘째 줄(second_lane.py, 둘째요청\)이 혼자 맡는다 → 이 처리기는 1050 을 쓰지 않는다.
  계산·가벼운 줄의 자식에게는 CUDA_VISIBLE_DEVICES 를 비워 3060·1050 계산 장치를 아예 안 보이게 한다
  (블렌더 EEVEE 는 화면 카드의 OpenGL 로 그리므로 영향 없음 — 그 몫은 아래 3060 예산으로 잡는다).

안전장치
  ① 본체 메모리(40GB): 다른 줄이 돌고 있을 때만 잰다. 새 일 예산 + 막 시작한(5분 안) 일들의 예산 ≤ 지금 남은 메모리 − 여유 4GB.
     혼자 도는 경우는 예전과 같이 재지 않고 시작(기존 동작을 바꾸지 않음).
  ② 3060 메모리(12GB): 돌고 있는 일들의 예산 합 + 새 일 예산 ≤ 12288 − 512MB. 그리고 그림 줄이 도는 중에 3060 을 조금이라도 쓰는 계산 일을
     시작할 때는 nvidia-smi(15초 한도)로 실제 남은 양 ≥ 필요 + 300MB 를 한 번 더 본다.
  ③ 그림 줄 우선: 그림 줄 맨 앞 요청이 3060 예산 때문에 막혔으면, 계산 줄은 3060 을 쓰는 새 일을 시작하지 않는다(굶김 막기).
  ④ 「뒤에」: ["요청이름", …] — 그 요청들이 줄에 있거나 도는 중이면 기다림(줄이 갈라져 생기는 앞뒤 뒤바뀜 막기).
  ⑤ 곁줄(도구\곁줄.py, 2026-12-01 22:05 겹쳐 그리기 사고 뒤): 곁줄이 3060 으로 상비 그리기를 돌리는 동안(상비요청\곁줄.json)은
     「그림 줄이 3060 을 쓰는 중」으로 본다 — 처리기는 그림 줄에 새 일을 띄우지 않고, 상비 공급은 그림 줄 일을 옮기지 않는다.
     안전장치: 표시가 120초(SIDE_STALE) 넘게 갱신이 없거나(순찰·곁줄이 멈춤) 표시의 painter 가 끝났으면 없는 것으로 본다(갇히지 않게).
     판정 함수는 side_lane() 하나 — 처리기(art_jobs.py)와 상비 공급(standby_feed.py)이 같이 씀.
규칙 유지: 줄 안에서는 「먼저」 → 수정 시각 순, 낮은 순위(인물학습밤·인물비교밤)는 그림 줄의 다른 요청이 없고 그림 줄이 3분 빈 뒤에만,
           끼어들기는 그 요청이 속한 줄의 일만 끝낸다.
표준 라이브러리만 쓴다. 인증 키·비밀값은 다루지 않는다.
"""
import os, re, subprocess

LANES = ("그림", "계산", "가벼운")
RAM_TOTAL_MB = 40 * 1024
RAM_RESERVE_MB = 4096
RAMP_SEC = 300                 # 시작 뒤 이 초 안의 일은 아직 메모리를 다 안 잡았다고 보고 예산을 더함
V3060_MB = 12288
V3060_MARGIN_MB = 512
SMI_MARGIN_MB = 300
NOGPU_ENV = {"CUDA_VISIBLE_DEVICES": ""}
BELOW_NORMAL = 0x00004000

# 작업 → (줄, 본체 메모리 예산 MB, 3060 예산 MB). 표에 없는 작업은 그림 줄(예전처럼 하나씩 — 가장 안전한 쪽)
JOBS = {
    "첫시험": ("그림", 6000, 10000), "그리기": ("그림", 6000, 10000), "회차": ("그림", 6000, 10000),
    "채점": ("그림", 4000, 3000), "묶음주문": ("그림", 6000, 10000), "묶음": ("그림", 6000, 10000), "묶음다시": ("그림", 6000, 10000),
    "학습자료": ("그림", 6000, 4000), "학습": ("그림", 16000, 11700), "인물학습": ("그림", 16000, 11700),
    "인물학습밤": ("그림", 16000, 11700), "인물비교밤": ("그림", 8000, 10000), "큐원": ("그림", 20000, 11700),
    "영상": ("그림", 20000, 11700), "그림프로그램점검": ("그림", 2000, 10000), "자세모음": ("그림", 4000, 4000),
    "연구자료받기": ("가벼운", 1500, 0), "눈모델조사": ("가벼운", 1500, 0), "본즈시드받기": ("가벼운", 1500, 0),
    "스타일걷기받기": ("가벼운", 1500, 0), "연구동작받기": ("가벼운", 1500, 0), "동작도구설치": ("가벼운", 2000, 0),
    "영상모델받기": ("가벼운", 2000, 0),
}
# 「실행」 도구\<파일>.py → (줄, 메모리, 3060). 블렌더 EEVEE 가 화면 카드(3060)에 잡는 몫을 3060 예산으로 둔다
TOOLS = {
    "뼈대시험": ("계산", 6000, 1500), "세트찍기": ("계산", 8000, 1500),
    "조정적용": ("계산", 4000, 500),  # 2026-12-02: 표에 없어 기본값(그림 줄 3060 10000MB)으로 가는 바람에 3060이 바쁠 때 번번이 밀렸다 — 실제론 PIL 자르기 위주, 가끔 작은 확대 모델만 씀
    "가구자산받기": ("가벼운", 2000, 0), "묶음받기": ("가벼운", 2000, 0),
    # 2026-12-02 효4: 처리 장치만 쓰는 도구(그래픽 카드·그림 프로그램을 안 부름 — 가져오는 모듈로 확인)를 그림 줄에서 뺌.
    #   예전엔 표에 없어 모두 그림 줄(3060 예산 10000)로 가서 판정·검사·주문 만들기가 3060 을 잡았다.
    #   주의: 막 그린 그림을 재는 검사를 따로 넣을 때는 「뒤에」: [그리기 요청] 을 붙일 것(줄이 달라 그리기와 동시에 돌 수 있음).
    #   컷그리기요청·세트일괄은 판정이 그리기 뒤에 같은 줄에서 차례로 돌아야 하므로 그림 줄 그대로(표에 안 넣음).
    "그림결함검사": ("계산", 4000, 0), "같은카메라검사": ("계산", 3000, 0), "따름검사": ("계산", 3000, 0), "중간점검": ("계산", 4000, 0),
    "검사일괄": ("계산", 4000, 0), "입층만들기": ("계산", 3000, 0), "동작배치": ("계산", 3000, 0), "눈입합성": ("계산", 4000, 0),
    "시사조립": ("계산", 4000, 1),
    "공정표": ("가벼운", 1500, 0), "공정우선순위": ("가벼운", 1500, 0), "주문서점검": ("가벼운", 1000, 0), "시사컷표만들기": ("가벼운", 1000, 0),
    "본편주문": ("가벼운", 1500, 0), "본편3주문": ("가벼운", 1500, 0), "상비주문": ("가벼운", 1000, 0), "둘째주문": ("가벼운", 1000, 0),
    "움직임주문": ("가벼운", 2000, 0),
}
DEFAULT = ("그림", 6000, 10000)
SIDE_NAME = "곁줄.json"        # 상비요청\ 안 곁줄 표시(곁줄.py 가 painter 를 띄울 때 쓰고, 순찰이 부를 때마다 수정 시각을 고치고, 끝나면 지움)
SIDE_STALE = 120               # 이 초 넘게 갱신 없는 곁줄 표시 — painter 번호가 살아 있으면 그래도 도는 것으로 봄(아래 SIDE_MAX 까지)
SIDE_MAX = 3 * 3600            # 2026-12-02 효5: 갱신이 없어도 painter 가 살아 있으면 시작 뒤 이 초까지는 「3060 쓰는 중」(겹쳐 그리기 막기)
SIDE_BUDGET = JOBS["그리기"]    # 곁줄은 상비 「그리기」 하나 → 다른 줄 예산 계산에는 그림 줄의 그리기로 넣음
_SAFE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")


def lane_of(j):
    """요청 → (줄, 메모리MB, 3060MB). 요청의 「줄」 칸은 「실행」의 표에 없는 도구에만, 3060 을 안 쓰는 쪽으로만 허용(그림 → 계산·가벼운 낮춤은 선언 책임)."""
    j = j or {}
    w = j.get("작업")
    if w == "실행":
        f = str(j.get("파일") or "")
        if f in TOOLS: return TOOLS[f]
        want = j.get("줄")
        if want in ("계산", "가벼운"):
            ram = int(j.get("메모리MB") or 6000); v = int(j.get("3060MB") or (1500 if want == "계산" else 0))
            return (want, max(500, min(ram, 30000)), max(0, min(v, 4000)))
        return DEFAULT
    return JOBS.get(w, DEFAULT)


def pid_alive(pid):
    """프로세스가 살아 있나. 윈도는 OpenProcess·GetExitCodeProcess(바깥 프로그램을 안 불러 매달릴 일이 없음), 그 밖은 os.kill(pid, 0)."""
    try: pid = int(pid)
    except Exception: return False
    if pid <= 0: return False
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32; h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
            if not h: return False
            code = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
            return bool(ok) and code.value == 259   # STILL_ACTIVE
        except Exception: return False
    try: os.kill(pid, 0); return True
    except Exception: return False


def side_lane(path, now=None, alive=None):
    """곁줄이 3060 으로 그리는 중인가 → (표시 dict 또는 None, 까닭).
    path = 상비요청\곁줄.json. 살아 있다고 보는 조건: 파일이 있고 · 수정 시각이 SIDE_STALE(120초) 안 · 표시의 pid 가 살아 있음.
    120초 넘게 갱신이 없으면(곁줄 일감·순찰이 죽음) 또는 pid 가 끝났으면 None — 표시 파일은 지우지 않는다(정리는 곁줄.py 몫)."""
    import json, time
    now = time.time() if now is None else now
    try: age = now - os.path.getmtime(path)
    except OSError: return None, "곁줄 표시 없음"
    try:
        with open(path, encoding="utf-8") as f: s = json.load(f)
    except Exception: s = None
    if not isinstance(s, dict): return None, "곁줄 표시를 못 읽음 — 없는 것으로 봄"
    up = (alive or pid_alive)(s.get("pid"))
    if age > SIDE_STALE:
        # 효5(2026-12-02): 순찰이 배달부(170초)·공급(60초)·재기(30초)를 도는 동안은 곁줄 표시가 120초 넘게 안 고쳐질 수 있다.
        # 그때 painter 가 살아 있는데 죽은 것으로 보면 처리기가 겹쳐 그림(22:05 사고 길) → 살아 있는 번호로 판정, 시작 뒤 SIDE_MAX 넘으면 무시(매달림 대비).
        try: t0 = float(s.get("시작초"))
        except Exception: t0 = None
        if up and t0 is not None and now - t0 < SIDE_MAX:
            return dict(s, 나이초=round(age, 1)), f"곁줄이 3060 을 쓰는 중({s.get('이름')} · 갱신 {age:.0f}초 전이나 painter 살아 있음)"
        return None, f"곁줄 표시 {age:.0f}초째 갱신 없음(>{SIDE_STALE}초) — 죽은 것으로 보고 무시({s.get('이름')})"
    if not up: return None, f"곁줄 painter 끝남(정리 전) — 무시({s.get('이름')})"
    return dict(s, 나이초=round(age, 1)), f"곁줄이 3060 을 쓰는 중({s.get('이름')} · 갱신 {age:.0f}초 전)"


def side_budget(s, now=None):
    """곁줄을 다른 줄 예산 계산에 넣을 꼴 — 그림 줄의 그리기 하나로 봄."""
    import time
    _, ram, v = SIDE_BUDGET
    t = s.get("시작초")
    try: t = float(t)
    except Exception: t = time.time() if now is None else now   # 시작 시각을 모르면 막 시작한 것으로 봄(처리기 _budget 과 같은 안전 쪽)
    return {"줄": "그림", "메모리": ram, "3060": v, "시작초": t}


def running_file(req, lane):
    return os.path.join(req, "진행중.json") if lane == "그림" else os.path.join(req, "줄", lane + ".json")


def lane_env(lane, base):
    e = dict(base)
    if lane != "그림": e.update(NOGPU_ENV)
    return e


def lane_flags(lane, flags):
    return flags | (BELOW_NORMAL if (lane != "그림" and os.name == "nt") else 0)


def free_ram_mb():
    """남은 본체 메모리(MB). 못 재면 None(그때는 재지 않은 것으로 보고 막지 않음 — 혼자 돌던 예전과 같음)."""
    try:
        if os.name == "nt":
            import ctypes
            class M(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong), ("avail", ctypes.c_ulonglong),
                            ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("x", ctypes.c_ulonglong)]
            m = M(); m.l = ctypes.sizeof(M)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)): return int(m.avail // 1048576)
            return None
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"): return int(line.split()[1]) // 1024
    except Exception: pass
    return None


def free_3060_mb():
    """3060 남은 메모리(MB). nvidia-smi 15초 한도·창 없음. 못 재면 None."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                             timeout=15, creationflags=0x08000000 if os.name == "nt" else 0).stdout
        for line in out.splitlines():
            if "3060" in line: return int(line.rsplit(",", 1)[1].strip())
    except Exception: pass
    return None


def fits(lane, need, running, now, ram=None, smi=None, blocked_3060=False):
    """새 일을 지금 시작해도 되나 → (참/거짓, 까닭).
    need = (줄, 메모리, 3060) · running = [{"줄", "메모리", "3060", "시작초"}] (다른 줄에서 도는 일들)
    ram/smi = 재는 함수(시험에서 바꿔 끼움)."""
    _, ram_need, v_need = need
    if not running: return True, "혼자"                        # 예전과 같음
    v_sum = sum(int(r.get("3060") or 0) for r in running) + v_need
    if v_need and v_sum > V3060_MB - V3060_MARGIN_MB: return False, f"3060 예산 넘음({v_sum}MB)"
    if lane != "그림" and v_need and blocked_3060: return False, "그림 줄이 3060 을 기다리는 중 — 양보"
    ram_fn = ram or free_ram_mb
    avail = ram_fn()
    if avail is not None:
        ramp = sum(int(r.get("메모리") or 0) for r in running if now - float(r.get("시작초") or 0) < RAMP_SEC)
        if ram_need + ramp > avail - RAM_RESERVE_MB: return False, f"본체 메모리 부족(남음 {avail}MB, 필요 {ram_need}+{ramp}MB)"
    if lane != "그림" and v_need and any(r.get("줄") == "그림" for r in running):
        fr = (smi or free_3060_mb)()
        if fr is not None and fr < v_need + SMI_MARGIN_MB: return False, f"3060 실제 남음 {fr}MB 부족"
    return True, "동시"


def deps_waiting(j, pending_names, running_names):
    """「뒤에」 칸의 요청 중 아직 줄에 있거나 도는 것."""
    deps = j.get("뒤에") or []
    if isinstance(deps, str): deps = [deps]
    return [d for d in deps if _SAFE.match(str(d)) and (str(d) in pending_names or str(d) in running_names)]


# ───── 2026-12-01 공정표·선점(대표 「보조 일감이 주공정을 기다리게 하지 말 것」 · 「전체 공정표를 미리 줄 세움」) ─────
# 줄 우선순위(같은 줄 안에서 위가 먼저):
#   0 새치기 주공정 — 공정 도중 새로 생긴 주공정 일(컷그리기·세트일괄의 그리기·판정·다시 그리기, 뼈대·조립 재촬영 등, 「새치기」: true)
#   1 공정표 순서 주공정 — 도구\공정표.py 가 미리 세운 요청(「공정」 칸), 「준비됨」이 만족될 때만 돎
#   2 그 밖의 보통 요청(사람·총감독이 넣은 것)
#   3 보조 — 상비 줄에서 옮긴 요청(이름 「상비_」, 공정우선순위 점수 순으로 상비 공급이 옮김)
#   4 곁가지 — 낮은 순위(인물학습밤·인물비교밤)
# 선점: 0·1 의 「지금 돌 수 있는」 요청이 있는 줄에서 보조(상비_)가 돌면 끝내고(자식까지, 창 없이) 상비 공급이 0_ 을 붙여 되돌림.
#       곁줄(상비 painter)도 같은 규칙. 곁가지(밤 학습)는 예전 그대로 멈춤 표시로 저장 지점에서 물러나게 함.
MAIN_TOOLS = ("컷그리기요청", "세트일괄", "뼈대시험", "시사조립", "세트찍기", "공정표")
MAIN_ROUND = re.compile(r"컷그리기|세트일괄|^s\d+L_세트")   # 1화 공정 그리기 회차(컷그리기·세트일괄·세트찍기 주문)
LOW_TASKS = ("인물학습밤", "인물비교밤")
RANK_NAME = {0: "새치기 주공정", 1: "공정표 주공정", 2: "보통", 3: "보조(상비)", 4: "곁가지"}


def is_aux(name, j):
    return str(name or "").startswith("상비_")


def is_main(name, j):
    j = j or {}
    if is_aux(name, j) or j.get("작업") in LOW_TASKS: return False
    if j.get("공정") or j.get("새치기"): return True
    if j.get("작업") == "실행" and str(j.get("파일") or "") in MAIN_TOOLS: return True
    return j.get("작업") == "그리기" and bool(MAIN_ROUND.search(str(j.get("회차") or "")))


def rank(name, j):
    j = j or {}
    if is_aux(name, j): return 3
    if j.get("작업") in LOW_TASKS: return 4
    if is_main(name, j): return 1 if j.get("공정") and not j.get("새치기") else 0
    return 2


def _walk(d, key):
    for k in str(key).split("."):
        if not isinstance(d, dict) or k not in d: return None, False
        d = d[k]
    return d, True


def prereq(j, art, now=None):
    """「준비됨」 조건(앞 단계 결과 파일)이 모두 만족되나 → (참/거짓, 까닭).
    조건 하나 = {"파일": art 기준 상대 경로, "칸": "가.나"(있으면 그 값이 참·있음), "값": 같아야 할 값, "이후": 이 초 이후에 고쳐진 파일만}.
    파일 이름 「*」 는 그 폴더의 아무 파일(맨 나중 것). 경로에 「..」·절대 경로는 거부(만족 안 함)."""
    import glob as _g, json as _j
    for c in (j or {}).get("준비됨") or []:
        rel = str(c.get("파일") or "")
        if not rel or os.path.isabs(rel) or ".." in rel.replace("\\", "/").split("/"): return False, f"준비됨 경로 거부 {rel}"
        ps = sorted(_g.glob(os.path.join(art, rel)), key=os.path.getmtime) if "*" in rel else [os.path.join(art, rel)]
        p = ps[-1] if ps else None
        if not p or not os.path.exists(p): return False, f"기다림: {rel} 없음"
        if c.get("이후") and os.path.getmtime(p) < float(c["이후"]): return False, f"기다림: {rel} 가 공정표를 세운 뒤에 안 생김"
        if c.get("칸"):
            try: d = _j.load(open(p, encoding="utf-8"))
            except Exception: return False, f"기다림: {rel} 못 읽음"
            v, has = _walk(d, c["칸"])
            if "값" in c:
                if v != c["값"]: return False, f"기다림: {rel} {c['칸']}={v}"
            elif not (has and v): return False, f"기다림: {rel} {c['칸']} 없음"
    return True, "준비됨"
