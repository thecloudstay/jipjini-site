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
    "가구자산받기": ("가벼운", 2000, 0), "묶음받기": ("가벼운", 2000, 0),
}
DEFAULT = ("그림", 6000, 10000)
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
