# -*- coding: utf-8 -*-
r"""디스크 양보 (2026-12-03 21:15 감독) — 일꾼(에이전트)들의 파일 뒤지기가 하드디스크를 독차지해 그림 줄이 느려지는 것을 막는다.

까닭: 21:10 디스크 대기 줄 4~8. 재 보니 그리기·합성이 아니라 일꾼 6명의 에이전트 프로그램이 초당 2천~2천7백 번씩 D: 를 읽고 있었다
(파일 찾기·글 찾기). 하드디스크는 한 번에 한 곳만 읽으므로 그림 줄의 모델 읽기·합성 저장이 뒤로 밀렸다.
하는 일: 「SDK작업띄우기」로 띄운 일꾼과 그 아래 프로그램 전부를 디스크 순위 「아주 낮음」+ 처리 순위 「낮음」으로 내린다(멈추지 않음).
그림 줄(art_jobs, ComfyUI)은 건드리지 않아 먼저 읽는다. 쓰기: python 디스크양보.py [되돌림]
"""
import ctypes, csv, io, json, subprocess, sys, time
from ctypes import wintypes
k32 = ctypes.WinDLL("kernel32", use_last_error=True); nt = ctypes.WinDLL("ntdll")
k32.OpenProcess.restype = wintypes.HANDLE; k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]; k32.CloseHandle.argtypes = [wintypes.HANDLE]
nt.NtSetInformationProcess.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]


def 목록():
    raw = subprocess.run("wmic process get ProcessId,ParentProcessId,Name,CommandLine /format:csv", capture_output=True, text=True, shell=True, encoding="cp949", errors="replace", timeout=60).stdout
    return [r for r in csv.DictReader(io.StringIO(raw.strip())) if (r.get("ProcessId") or "").isdigit()]


def 일꾼아래(ps):
    kids = {}
    for r in ps: kids.setdefault(r["ParentProcessId"], []).append(r)
    roots = [r for r in ps if "SDK작업띄우기.py" in (r.get("CommandLine") or "")]
    out, todo = [], list(roots)
    while todo:
        r = todo.pop(); out.append(r); todo += kids.get(r["ProcessId"], [])
    return out


def 내리기(pid, 되돌림=False):
    h = k32.OpenProcess(0x0200 | 0x1000, False, int(pid))  # 정보 설정 + 제한 조회
    if not h: return False
    io_ = ctypes.c_ulong(2 if 되돌림 else 0)  # 0 아주 낮음, 2 보통
    a = nt.NtSetInformationProcess(h, 33, ctypes.byref(io_), 4)
    b = k32.SetPriorityClass(h, 0x20 if 되돌림 else 0x4000)  # 보통 / 보통보다 낮음
    k32.CloseHandle(h); return a == 0 and bool(b)


if __name__ == "__main__":
    back = "되돌림" in sys.argv[1:]
    t = 일꾼아래(목록())
    res = [(r["Name"], r["ProcessId"], 내리기(r["ProcessId"], back)) for r in t]
    s = {"때": time.strftime("%H:%M:%S"), "되돌림": back, "대상": len(res), "성공": sum(1 for x in res if x[2]), "목록": res}
    json.dump(s, open(r"D:\art_train\기록\디스크양보.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: s[k] for k in ("대상", "성공")}, ensure_ascii=False))
