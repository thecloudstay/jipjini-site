# -*- coding: utf-8 -*-
r"""곁자원 측정 — 5초마다 그래픽 카드 두 장(사용률·메모리)·본체 메모리·처리 장치, 그리고 그림 서버 기록의
「Prompt executed in N seconds」 새 줄(장당 시간)을 시각과 함께 적는다(2026-12-03 곁자원채우기).

  pythonw 곁자원측정.py <기록폴더> [최대시간]     ← <기록폴더>\표본.jsonl 에 한 줄씩
  지금 하는 일 이름: <기록폴더>\지금일.txt 의 내용을 각 표본 「일」 칸에 넣음(일별로 나눠 셈)
  멈춤: <기록폴더>\측정멈춤 파일이 생기면 끝남. 읽기만 하고 아무것도 바꾸지 않는다.
"""
import ctypes, json, os, re, subprocess, sys, time

OUT = sys.argv[1]; MAXH = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0
LOG = r"C:\comfy\ComfyUI_windows_portable\자동실행_기록.txt"
NOWIN = 0x08000000
PAT = re.compile(rb"Prompt executed in ([0-9.]+) seconds")


class MS(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong), ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong),
                ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong), ("e", ctypes.c_ulonglong)]


def ram():
    m = MS(); m.dwLength = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return round((m.ullTotalPhys - m.ullAvailPhys) / 2**30, 2)


class FT(ctypes.Structure): _fields_ = [("lo", ctypes.c_ulong), ("hi", ctypes.c_ulong)]
def _ft(f): return (f.hi << 32) | f.lo
_prev = [None]
def cpu():
    i, k, u = FT(), FT(), FT(); ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u))
    cur = (_ft(i), _ft(k) + _ft(u)); p = _prev[0]; _prev[0] = cur
    if not p: return None
    idle, tot = cur[0] - p[0], cur[1] - p[1]
    return round(100.0 * (1 - idle / tot), 1) if tot else None


def gpus():
    try:
        t = subprocess.run(["nvidia-smi", "--query-gpu=index,name,utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15, creationflags=NOWIN).stdout
        r = {}
        for ln in t.strip().splitlines():
            c = [x.strip() for x in ln.split(",")]
            r["3060" if "3060" in c[1] else ("1050" if "1050" in c[1] else c[0])] = {"사용률": float(c[2]), "MB": float(c[3])}
        return r
    except Exception: return {}


def main():
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "표본.jsonl"); stop = os.path.join(OUT, "측정멈춤"); job = os.path.join(OUT, "지금일.txt")
    try: off = os.path.getsize(LOG)
    except OSError: off = 0
    t0 = time.time(); cpu()
    while time.time() - t0 < MAXH * 3600 and not os.path.exists(stop):
        time.sleep(5)
        new = []
        try:
            sz = os.path.getsize(LOG)
            if sz < off: off = 0
            if sz > off:
                with open(LOG, "rb") as f: f.seek(off); b = f.read(sz - off)
                off = sz; new = [float(x) for x in PAT.findall(b)]
        except OSError: pass
        try: name = open(job, encoding="utf-8").read().strip()
        except OSError: name = ""
        g = gpus()
        rec = {"t": time.strftime("%H:%M:%S"), "초": round(time.time()), "일": name, "램GB": ram(), "CPU": cpu(),
               "3060": g.get("3060"), "1050": g.get("1050")}
        if new: rec["장당초"] = new
        with open(out, "a", encoding="utf-8") as f: f.write(json.dumps(rec, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
